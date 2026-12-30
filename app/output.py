"""Delivery of committed speech segments, independent of the recognizer."""
from app.platforms import linux_x11
import unicodedata
import threading
import time

MODES = ('stream', 'clipboard', 'complete')


class SafeWriter:
    """Queue text until a focused editable field can accept it via accessibility."""
    def __init__(self, desktop):
        self.desktop = desktop
        self.pending = ''
        self.lock = threading.Lock()
        self.wakeup = threading.Event()
        threading.Thread(target=self._run, daemon=True).start()

    def type_text(self, text):
        with self.lock:
            self.pending += text
        self.wakeup.set()

    def has_pending(self):
        with self.lock:
            return bool(self.pending)

    def copy_pending(self):
        with self.lock:
            if not self.pending:
                return False
            self.desktop.copy_text(self.pending)
            self.pending = ''
            self.wakeup.clear()
            return True

    def _run(self):
        while True:
            self.wakeup.wait()
            with self.lock:
                text = self.pending
                if not text:
                    self.wakeup.clear()
                    continue
                try:
                    inserted = self.desktop.insert_focused_text(text)
                except Exception:
                    inserted = False
                if inserted:
                    self.pending = self.pending[len(text):]
                    if not self.pending:
                        self.wakeup.clear()
            if not inserted:
                time.sleep(0.5)


class WindowWriter:
    """Type into the original active window until any window switch occurs."""
    def __init__(self, desktop):
        self.desktop = desktop
        self.guard = desktop.watch_active_window()
        self.pending = ''

    def type_text(self, text):
        if self.pending or self.guard.changed():
            self.pending += text
            return
        try:
            self.desktop.type_text(text)
        except Exception:
            self.pending += text

    def copy_pending(self):
        if not self.pending:
            return False
        self.desktop.copy_text(self.pending)
        self.pending = ''
        return True

    def close(self):
        self.guard.close()


class Output:
    def __init__(self, mode, desktop=linux_x11, punctuation='model', writer=None):
        if mode not in MODES:
            raise ValueError(f'Invalid output_mode {mode!r}; choose {", ".join(MODES)}')
        self.mode = mode
        self.desktop = desktop
        self.writer = writer or desktop
        self.punctuation = punctuation
        self.words = []

    def commit(self, words):
        if self.punctuation == 'remove':
            words = [''.join(c for c in word if not unicodedata.category(c).startswith('P')) for word in words]
            words = [word for word in words if word]
        if not words:
            return
        if self.mode == 'stream':
            text = (' ' if self.words else '') + ' '.join(words)
            self._type(text)
        self.words.extend(words)

    def finish(self):
        text = ' '.join(self.words).strip()
        if not text:
            return False
        if self.mode == 'complete':
            self._type(text)
        elif self.mode == 'clipboard':
            self.desktop.copy_text(text)
        return True

    def _type(self, text):
        self.writer.type_text(text)
