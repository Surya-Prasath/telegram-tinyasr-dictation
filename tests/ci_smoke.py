"""Download pinned test assets and exercise the built runtime end to end."""
import hashlib
from pathlib import Path
import struct
import sys
import tempfile
import urllib.request
import wave

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from engine.tinyasr.backend import Engine

ASSETS = {
    'model.gz': ('https://huggingface.co/TelegramMessenger/TinyASR/resolve/0b8ad96c026b90e3d47e20fa2b3d7b0c87a68239/models/en-ru-uk.tzf.gz', '5215d4e6c90b9c119f1267862d83833ba5b6ea9c28c5df4ebefe4265e26f2f53'),
    'vad.gz': ('https://huggingface.co/TelegramMessenger/TinyASR/resolve/0b8ad96c026b90e3d47e20fa2b3d7b0c87a68239/models/silero_vad.onnx.gz', '4f4fd094f7d05a852d037c5c190c91fd2c0b87047f4f788da63ad7322e7fbc13'),
    'speech.wav': ('https://raw.githubusercontent.com/ggml-org/whisper.cpp/c331e9ca30b539cb5104150cabd654b6d6cd011c/samples/jfk.wav', '59dfb9a4acb36fe2a2affc14bacbee2920ff435cb13cc314a08c13f66ba7860e'),
}


def main(library):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        for name, (url, expected) in ASSETS.items():
            with urllib.request.urlopen(url, timeout=120) as response:
                data = response.read()
            if hashlib.sha256(data).hexdigest() != expected:
                raise ValueError(f'Checksum mismatch for {name}')
            (root / name).write_bytes(data)
        with wave.open(str(root / 'speech.wav'), 'rb') as wav:
            if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) != (1, 2, 16000):
                raise ValueError('Unexpected sample format')
            audio = wav.readframes(wav.getnframes())
        samples = struct.unpack(f'<{len(audio) // 2}h', audio)
        audio = struct.pack(f'<{len(samples)}f', *(sample / 32768 for sample in samples))
        engine = Engine(library, root / 'model.gz', root / 'vad.gz', 'en', 2, 4)
        session = engine.new_session()
        words = []
        try:
            for start in range(0, len(audio), 6400):
                for event in engine.push(session, audio[start:start + 6400]):
                    if event['type'] == 'commit':
                        words.extend(word['text'] for word in event['words'])
            for event in engine.finish(session):
                if event['type'] == 'commit':
                    words.extend(word['text'] for word in event['words'])
        finally:
            engine.free_session(session)
            engine.close()
        text = ' '.join(words)
        print('Transcription:', text)
        if 'fellow americans' not in text.lower() or 'your country' not in text.lower():
            raise AssertionError('English transcription does not contain expected phrases')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('usage: python tests/ci_smoke.py /path/to/native/library')
    main(Path(sys.argv[1]).resolve())
