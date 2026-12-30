#!/usr/bin/env python3
import fcntl
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import threading
import platform
import time

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
from engine.tinyasr.backend import Engine
from app.output import MODES, Output, WindowWriter
from app.config import load_config
if platform.system() != 'Linux':
    raise SystemExit('Desktop integration currently supports Linux/X11 only; Windows and macOS adapters are not implemented yet.')
from app.platforms import linux_x11 as desktop
STATE = Path(os.environ.get('XDG_RUNTIME_DIR', '/tmp')) / ('tinyasr-dictation-' + str(os.getuid()))
STATE.mkdir(mode=0o700, exist_ok=True)
SOCKET = STATE / 'stream.sock'
NOTIFICATIONS = 'all'
INDICATOR = None

def indicator_status(status):
    if INDICATOR and INDICATOR.poll() is None:
        try:
            INDICATOR.stdin.write(status + '\n')
            INDICATOR.stdin.flush()
        except (BrokenPipeError, OSError):
            pass

def notify(title, message):
    error = 'error' in title.lower()
    if NOTIFICATIONS == 'all' or (NOTIFICATIONS == 'errors' and error):
        desktop.notify(title, message)

def daemon():
    global NOTIFICATIONS, INDICATOR
    desktop.check_available()
    config, profile = load_config(BASE / 'config.json')
    NOTIFICATIONS = config.get('notifications', 'all')
    try:
        INDICATOR = desktop.start_indicator()
        indicator_status('starting')
    except OSError:
        pass
    output_mode = config.get('output_mode', 'stream')
    if output_mode not in MODES:
        raise ValueError(f'Invalid output_mode: {output_mode!r}')
    engine = Engine(BASE / profile['library'], BASE / profile['model'], BASE / profile['vad'],
                    profile['language'], profile['threads'], profile['beam'])
    auto = profile.get('language_mode', 'fixed') == 'auto'
    if auto:
        engine.enable_detection(BASE / profile['detection_model'], BASE / profile['vad'],
                                profile['detection_candidates'], profile['threads'])
    recording = None
    thread = None
    def run_session(rec, session, writer, focus_stop):
        output = Output(output_mode, punctuation=config.get('punctuation', 'model'), writer=writer)
        pending = bytearray()
        def events(raw):
            if not raw:
                return
            for event in raw:
                if event['type'] == 'commit':
                    output.commit([word['text'] for word in event['words']])
        try:
            while True:
                data = rec.stdout.read(6400)
                if not data:
                    break
                if auto and session is None:
                    pending.extend(data)
                    if len(pending) < int(profile.get('detection_seconds', 3) * 16000 * 4):
                        continue
                    detection = engine.detect(pending)
                    if detection is None:
                        if len(pending) >= 30 * 16000 * 4:
                            raise RuntimeError('No speech detected for language identification.')
                        continue
                    language, probability = detection
                    session = engine.new_session(language)
                    notify('TinyASR', f'Detected {language} (confidence {probability:.0%}).')
                    events(engine.push(session, bytes(pending)))
                    pending.clear()
                    continue
                events(engine.push(session, data))
            if auto and session is None and pending:
                detection = engine.detect(pending)
                if detection:
                    session = engine.new_session(detection[0])
                    events(engine.push(session, bytes(pending)))
            if session is not None:
                events(engine.finish(session))
            if focus_stop.is_set():
                notify('TinyASR stopped', 'Window changed; listening stopped. Uninserted text was discarded.')
            elif not output.finish():
                notify('TinyASR', 'No speech detected.')
            elif output_mode == 'clipboard':
                notify('TinyASR', 'Transcription copied to clipboard.')
            elif writer and writer.pending:
                notify('TinyASR stopped', 'Window changed; listening stopped. Uninserted text was discarded.')
            else:
                notify('TinyASR', 'Dictation finished.')
        except Exception as exc:
            notify('TinyASR error', str(exc)[:200])
        finally:
            if writer:
                writer.close()
            if session is not None:
                engine.free_session(session)
            rec.stdout.close()
            rec.wait()
            indicator_status('ready')

    SOCKET.unlink(missing_ok=True)
    with socket.socket(socket.AF_UNIX) as server:
        server.bind(str(SOCKET))
        os.chmod(SOCKET, 0o600)
        server.listen(4)
        hotkey = desktop.start_hotkey(config.get('shortcut', '<Control>space'))
        if hotkey.stdout.readline().strip() != 'READY':
            reason = hotkey.stderr.read().strip() or 'Unknown hotkey error'
            raise RuntimeError(reason)
        def watch_hotkey():
            for line in hotkey.stdout:
                if line.strip() == 'TOGGLE':
                    toggle()
            notify('TinyASR error', 'Shortcut listener stopped; restart the application.')
        threading.Thread(target=watch_hotkey, daemon=True).start()
        indicator_status('ready')
        notify('TinyASR', 'Streaming model ready.')
        while True:
            conn, _ = server.accept()
            with conn:
                conn.recv(32)
                if recording is not None and recording.poll() is None:
                    recording.terminate()
                    recording = None
                    indicator_status('finishing')
                    notify('TinyASR', 'Finishing transcription…')
                elif thread and thread.is_alive():
                    notify('TinyASR', 'Still finishing the previous transcription.')
                else:
                    try:
                        writer = WindowWriter(desktop)
                    except Exception as exc:
                        notify('TinyASR error', str(exc))
                        continue
                    try:
                        session = None if auto else engine.new_session()
                    except Exception as exc:
                        if writer:
                            writer.guard.close()
                        notify('TinyASR error', str(exc))
                        continue
                    try:
                        recording = desktop.capture(config.get('microphone', 'default'))
                    except Exception:
                        if writer:
                            writer.guard.close()
                        if session is not None:
                            engine.free_session(session)
                        raise
                    current_recording = recording
                    focus_stop = threading.Event()
                    if writer:
                        def monitor_window():
                            while current_recording.poll() is None:
                                try:
                                    if writer.guard.changed():
                                        focus_stop.set()
                                        current_recording.terminate()
                                        indicator_status('finishing')
                                        notify('TinyASR stopped', 'Window changed; listening stopped.')
                                        return
                                except Exception:
                                    focus_stop.set()
                                    if current_recording.poll() is None:
                                        current_recording.terminate()
                                    return
                                time.sleep(0.1)
                        threading.Thread(target=monitor_window, daemon=True).start()
                    thread = threading.Thread(target=run_session, args=(recording, session, writer, focus_stop), daemon=True)
                    thread.start()
                    indicator_status('listening')
                    notify('TinyASR', 'Listening and transcribing — press your shortcut again to stop.')

def toggle():
    try:
        with socket.socket(socket.AF_UNIX) as client:
            client.connect(str(SOCKET))
            client.sendall(b'toggle')
    except OSError:
        notify('TinyASR', 'Model is not ready yet. Please try again shortly.')

if __name__ == '__main__':
    if sys.argv[1:] == ['--daemon']:
        with (STATE / 'daemon.lock').open('w') as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                sys.exit(0)
            try:
                daemon()
            except Exception as exc:
                notify('TinyASR error', str(exc)[:200])
                raise
    else:
        toggle()
