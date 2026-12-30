"""Exercise the engine on raw 16 kHz mono float32 little-endian audio."""
from pathlib import Path
import sys

root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root))
from engine.tinyasr.backend import Engine
from app.config import load_config

if len(sys.argv) != 2:
    raise SystemExit('usage: python3 tests/test_engine.py audio.f32')
_, profile = load_config(root / 'config.json')
engine = Engine(root / profile['library'], root / profile['model'], root / profile['vad'],
                profile['language'], profile['threads'], profile['beam'])
session = engine.new_session()
words = []
try:
    with open(sys.argv[1], 'rb') as audio:
        while data := audio.read(6400):
            for event in engine.push(session, data):
                if event['type'] == 'commit':
                    words.extend(w['text'] for w in event['words'])
    for event in engine.finish(session):
        if event['type'] == 'commit':
            words.extend(w['text'] for w in event['words'])
    print(' '.join(words))
finally:
    engine.free_session(session)
    engine.close()
