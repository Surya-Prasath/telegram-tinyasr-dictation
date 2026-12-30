"""Delivery of committed speech segments, independent of the recognizer."""
from app.platforms import linux_x11
import unicodedata

MODES = ('stream', 'clipboard', 'complete')


class Output:
    def __init__(self, mode, desktop=linux_x11, punctuation='model'):
        if mode not in MODES:
            raise ValueError(f'Invalid output_mode {mode!r}; choose {", ".join(MODES)}')
        self.mode = mode
        self.desktop = desktop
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
        self.desktop.type_text(text)
