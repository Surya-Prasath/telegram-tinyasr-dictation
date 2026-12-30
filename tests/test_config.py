import json
from pathlib import Path
import tempfile
import unittest
from app.config import load_config


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for name in ('library', 'model', 'vad'):
            (self.root / name).touch()
        self.config = {'active_profile': 'english', 'profiles': {'english': {
            'engine': 'tinyasr', 'library': 'library', 'model': 'model', 'vad': 'vad',
            'language': 'en', 'threads': 4, 'beam': 4}}}

    def load(self):
        path = self.root / 'config.json'
        path.write_text(json.dumps(self.config))
        return load_config(path)

    def test_selected_profile(self):
        self.config['profiles']['hindi'] = dict(self.config['profiles']['english'], language='hi')
        self.config['active_profile'] = 'hindi'
        self.assertEqual(self.load()[1]['language'], 'hi')

    def test_missing_profile_and_model(self):
        self.config['active_profile'] = 'unknown'
        with self.assertRaisesRegex(ValueError, 'Unknown active_profile'):
            self.load()
        self.config['active_profile'] = 'english'
        self.config['profiles']['english']['model'] = 'missing'
        with self.assertRaisesRegex(ValueError, 'model file not found'):
            self.load()

    def test_unsupported_engine(self):
        self.config['profiles']['english']['engine'] = 'other'
        with self.assertRaisesRegex(ValueError, 'Unsupported engine'):
            self.load()

    def test_auto_validation(self):
        profile = self.config['profiles']['english']
        profile.update(language_mode='auto', detection_candidates=['en', 'ru'],
                       detection_model='model', detection_seconds=3)
        self.assertEqual(self.load()[1]['language_mode'], 'auto')
        profile['detection_candidates'] = []
        with self.assertRaisesRegex(ValueError, 'detection_candidates'):
            self.load()

    def test_preferences(self):
        for key, value in [('punctuation', 'bad'), ('notifications', 'bad'), ('microphone', '')]:
            self.config[key] = value
            with self.assertRaises(ValueError):
                self.load()
            del self.config[key]


if __name__ == '__main__':
    unittest.main()
