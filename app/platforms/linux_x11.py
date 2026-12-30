"""Linux/X11 desktop integration."""
import os
import subprocess
from pathlib import Path


def check_available():
    if not os.environ.get('DISPLAY') or os.environ.get('XDG_SESSION_TYPE') == 'wayland':
        raise RuntimeError('The desktop adapter currently requires a Linux X11 session.')


def notify(title, message):
    subprocess.run(['notify-send', title, message], check=False)


def start_indicator():
    script = Path(__file__).with_name('indicator.py')
    return subprocess.Popen(['/usr/bin/python3', str(script)], stdin=subprocess.PIPE,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, text=True)


def capture(microphone='default'):
    command = ['parec', '--format=float32le', '--rate=16000', '--channels=1']
    if microphone != 'default':
        command.append('--device=' + microphone)
    return subprocess.Popen(command,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)


def type_text(text):
    subprocess.run(['xdotool', 'type', '--clearmodifiers', '--delay', '1', '--', text], check=True)


def copy_text(text):
    subprocess.run(['xclip', '-selection', 'clipboard'], input=text, text=True, check=True)
