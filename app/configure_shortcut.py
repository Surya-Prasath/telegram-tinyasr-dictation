"""Update an existing GNOME shortcut belonging to this app, after checking conflicts."""
import ast
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.config import load_config

SCHEMA = 'org.gnome.settings-daemon.plugins.media-keys'
CUSTOM = SCHEMA + '.custom-keybinding:'
COMMAND = f'/usr/bin/python3 {ROOT}/app/main.py'


def get(schema, key):
    return ast.literal_eval(subprocess.check_output(['gsettings', 'get', schema, key], text=True))


def main():
    config, _ = load_config(ROOT / 'config.json')
    binding = config.get('shortcut', '<Control>space')
    paths = get(SCHEMA, 'custom-keybindings')
    ours = []
    for path in paths:
        schema = CUSTOM + path
        command, existing = get(schema, 'command'), get(schema, 'binding')
        if command == COMMAND:
            ours.append(schema)
        elif existing.casefold() == binding.casefold():
            raise RuntimeError(f'Shortcut is already assigned to {get(schema, "name")!r}; no changes made')
    if len(ours) != 1:
        raise RuntimeError('Expected one existing TinyASR GNOME shortcut. Set one up in GNOME Settings first; no changes made.')
    # GNOME's built-in media and window-manager bindings may use the shortcut too.
    for schema in ('org.gnome.desktop.wm.keybindings', SCHEMA):
        values = subprocess.check_output(['gsettings', 'list-recursively', schema], text=True)
        if binding.casefold() in values.casefold():
            raise RuntimeError(f'Shortcut may conflict with a binding in {schema}; no changes made')
    subprocess.run(['gsettings', 'set', ours[0], 'binding', binding], check=True)
    print(f'Set TinyASR shortcut to {binding}')


if __name__ == '__main__':
    try:
        main()
    except (OSError, subprocess.CalledProcessError, ValueError, RuntimeError) as exc:
        raise SystemExit(str(exc))
