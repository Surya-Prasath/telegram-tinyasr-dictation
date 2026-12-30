"""Own an X11 global shortcut only for the lifetime of this process."""
import re
import sys
import threading
from Xlib import X, XK, display, error

MODIFIERS = {'control': X.ControlMask, 'ctrl': X.ControlMask, 'shift': X.ShiftMask,
             'alt': X.Mod1Mask, 'super': X.Mod4Mask}


def parse(binding):
    parts = re.findall(r'<([^>]+)>', binding)
    key = re.sub(r'<[^>]+>', '', binding).strip()
    if not key or not parts:
        raise ValueError('Expected an accelerator such as <Control>space')
    mods = 0
    for part in parts:
        if part.lower() not in MODIFIERS:
            raise ValueError(f'Unsupported shortcut modifier: {part}')
        mods |= MODIFIERS[part.lower()]
    symbol = XK.string_to_keysym(key)
    if not symbol:
        raise ValueError(f'Unknown shortcut key: {key}')
    return symbol, mods


def main(binding):
    symbol, mods = parse(binding)
    d = display.Display()
    root = d.screen().root
    code = d.keysym_to_keycode(symbol)
    if not code:
        raise ValueError('Shortcut key is not available in the current keyboard layout')
    errors = []
    def on_error(err, request):
        errors.append(err)
    for locks in (0, X.LockMask, X.Mod2Mask, X.LockMask | X.Mod2Mask):
        root.grab_key(code, mods | locks, False, X.GrabModeAsync, X.GrabModeAsync, onerror=on_error)
    d.sync()
    if errors:
        raise RuntimeError('Could not register shortcut; another application may be using it')
    print('READY', flush=True)
    def watch_parent():
        sys.stdin.read()
        d.close()
        import os
        os._exit(0)
    threading.Thread(target=watch_parent, daemon=True).start()
    while True:
        event = d.next_event()
        if event.type == X.KeyPress:
            print('TOGGLE', flush=True)


if __name__ == '__main__':
    try:
        main(sys.argv[1])
    except (ValueError, RuntimeError, error.XError) as exc:
        print(str(exc), file=sys.stderr, flush=True)
        sys.exit(1)
