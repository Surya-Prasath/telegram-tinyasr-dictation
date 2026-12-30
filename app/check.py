"""Check configured assets locally; optionally compare with upstream revisions."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.config import load_config
from engine.tinyasr.backend import Engine

PINNED_ENGINE = 'c2e03f26442ab2e4b9e14c3919a85eede2f86d84'
HF_API = 'https://huggingface.co/api/models/TelegramMessenger/TinyASR/tree/main/models?recursive=true&expand=true'


def fetch_json(url):
    request = urllib.request.Request(url, headers={'User-Agent': 'tinyasr-dictation-preflight', 'Accept': 'application/json'})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def local_check():
    config, profile = load_config(ROOT / 'config.json')
    engine = Engine(ROOT / profile['library'], ROOT / profile['model'], ROOT / profile['vad'],
                    profile['language'], profile['threads'], profile['beam'])
    try:
        if profile.get('language_mode', 'fixed') == 'auto':
            engine.enable_detection(ROOT / profile['detection_model'], ROOT / profile['vad'],
                                    profile['detection_candidates'], profile['threads'])
            for language in profile['detection_candidates']:
                session = engine.new_session(language)
                engine.free_session(session)
        else:
            session = engine.new_session()
            engine.free_session(session)
    finally:
        engine.close()
    print(f"PASS: profile {config['active_profile']!r}: engine API, model, VAD and configured language(s) loaded")
    print('NOTE: this does not test recognition accuracy, microphone, shortcut or typing.')
    return profile


def upstream_check(profile):
    status = 0
    try:
        latest = fetch_json('https://api.github.com/repos/dkaraush/tinyasr/commits/main')['sha']
        print('Upstream engine: ' + ('same as CI pin' if latest == PINNED_ENGINE else 'upstream changed since CI pin; review and test before updating'))
        print(f'  CI pin: {PINNED_ENGINE}\n  latest: {latest}')
        print('  The CI pin is not proof of the installed library revision.')
    except (OSError, ValueError, KeyError) as exc:
        print(f'WARNING: could not check engine updates: {exc}')
        status = 1
    try:
        entries = fetch_json(HF_API)
        by_name = {Path(item['path']).name: item for item in entries if item.get('type') == 'file'}
        keys = ['model', 'vad']
        if profile.get('language_mode', 'fixed') == 'auto':
            keys.append('detection_model')
        for key in keys:
            path = ROOT / profile[key]
            item = by_name.get(path.name)
            oid = item.get('lfs', {}).get('oid') if item else None
            if not oid:
                print(f'UNKNOWN: {key} ({path.name}): no matching upstream LFS checksum; custom or uncompressed files cannot be compared')
                continue
            with path.open('rb') as file:
                digest = hashlib.sha256()
                for chunk in iter(lambda: file.read(1024 * 1024), b''):
                    digest.update(chunk)
            print(f'{key} ({path.name}): ' + ('matches upstream' if digest.hexdigest() == oid.removeprefix('sha256:') else 'differs from upstream; review and test before replacing'))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f'WARNING: could not check model updates: {exc}')
        status = 1
    return status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--online', action='store_true', help='also compare upstream engine and model files (requires network)')
    args = parser.parse_args()
    try:
        profile = local_check()
    except Exception as exc:
        print(f'FAIL: compatibility check: {exc}', file=sys.stderr)
        return 1
    return upstream_check(profile) if args.online else 0


if __name__ == '__main__':
    sys.exit(main())
