"""Linux/X11 desktop integration."""
import os
import re
import subprocess
import threading
from pathlib import Path
from app.notifications import duration_ms


def check_available():
    if not os.environ.get('DISPLAY') or os.environ.get('XDG_SESSION_TYPE') == 'wayland':
        raise RuntimeError('The desktop adapter currently requires a Linux X11 session.')


_notification_lock = threading.Lock()
_notification_id = 0
_notification_timer = None


def notify(title, message):
    """Replace the previous message and explicitly close it shortly afterwards."""
    global _notification_id, _notification_timer
    timeout = duration_ms(title)
    with _notification_lock:
        if _notification_timer:
            _notification_timer.cancel()
        try:
            result = subprocess.run(
                ['gdbus', 'call', '--session', '--dest', 'org.freedesktop.Notifications',
                 '--object-path', '/org/freedesktop/Notifications', '--method',
                 'org.freedesktop.Notifications.Notify', 'TinyASR', str(_notification_id),
                 '', title, message, '[]', '{}', str(timeout)],
                capture_output=True, text=True, check=True, timeout=2)
            match = re.search(r'uint32\s+(\d+)', result.stdout)
            if not match:
                raise ValueError('Notification service returned no ID')
            _notification_id = int(match.group(1))
        except (OSError, ValueError, subprocess.SubprocessError):
            _notification_id = 0
            return

        def close(notification_id):
            global _notification_id
            with _notification_lock:
                if _notification_id != notification_id:
                    return
                try:
                    subprocess.run(['gdbus', 'call', '--session', '--dest', 'org.freedesktop.Notifications',
                                    '--object-path', '/org/freedesktop/Notifications', '--method',
                                    'org.freedesktop.Notifications.CloseNotification', str(notification_id)],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2, check=False)
                except (OSError, subprocess.SubprocessError):
                    pass
                _notification_id = 0
        _notification_timer = threading.Timer(timeout / 1000, close, args=(_notification_id,))
        _notification_timer.daemon = True
        _notification_timer.start()


def start_indicator():
    script = Path(__file__).with_name('indicator.py')
    return subprocess.Popen(['/usr/bin/python3', str(script)], stdin=subprocess.PIPE,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, text=True)


def start_hotkey(binding):
    script = Path(__file__).with_name('hotkey.py')
    return subprocess.Popen(['/usr/bin/python3', str(script), binding], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, bufsize=1)


def capture(microphone='default'):
    command = ['parec', '--format=float32le', '--rate=16000', '--channels=1']
    if microphone != 'default':
        command.append('--device=' + microphone)
    return subprocess.Popen(command,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)


def type_text(text):
    subprocess.run(['xdotool', 'type', '--clearmodifiers', '--delay', '1', '--', text], check=True)


def watch_active_window():
    from Xlib import X, display
    d = display.Display()
    root = d.screen().root
    atom = d.intern_atom('_NET_ACTIVE_WINDOW')
    root.change_attributes(event_mask=X.PropertyChangeMask)
    d.sync()
    def active():
        prop = root.get_full_property(atom, X.AnyPropertyType)
        return int(prop.value[0]) if prop and len(prop.value) else None
    initial = active()
    if not initial:
        d.close()
        raise RuntimeError('Cannot identify the active window')

    class Guard:
        switched = False
        lock = threading.Lock()
        def changed(self):
            with self.lock:
                while d.pending_events():
                    event = d.next_event()
                    if event.type == X.PropertyNotify and event.atom == atom:
                        self.switched = True
                if active() != initial:
                    self.switched = True
                return self.switched
        def close(self):
            with self.lock:
                d.close()
    return Guard()


def insert_focused_text(text):
    """Isolate AT-SPI failures from the dictation process."""
    try:
        result = subprocess.run(['/usr/bin/python3', str(Path(__file__).with_name('insert_text.py'))],
                                input=text, text=True, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, timeout=3, check=False)
        return result.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _insert_focused_text(text):
    """Insert only in a focused, non-password editable AT-SPI text object."""
    import gi
    gi.require_version('Atspi', '2.0')
    from gi.repository import Atspi
    Atspi.init()
    desktop = Atspi.get_desktop(0)
    def focused(node, depth=0):
        if depth > 32:
            return None
        try:
            state = node.get_state_set()
            if state.contains(Atspi.StateType.FOCUSED) and state.contains(Atspi.StateType.EDITABLE):
                if node.get_role() == Atspi.Role.PASSWORD_TEXT:
                    return None
                return node
            for index in range(node.get_child_count()):
                found = focused(node.get_child_at_index(index), depth + 1)
                if found:
                    return found
        except Exception:
            return None
        return None
    target = focused(desktop)
    if not target:
        return False
    text_iface = target.get_text_iface()
    edit_iface = target.get_editable_text_iface()
    if not text_iface or not edit_iface:
        return False
    offset = text_iface.get_caret_offset()
    if offset < 0:
        return False
    return bool(edit_iface.insert_text(offset, text, len(text.encode('utf-8'))))


def copy_text(text):
    subprocess.run(['xclip', '-selection', 'clipboard'], input=text, text=True, check=True)
