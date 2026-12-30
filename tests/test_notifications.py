import unittest
from app.notifications import duration_ms


class NotificationPolicyTests(unittest.TestCase):
    def test_durations(self):
        self.assertEqual(duration_ms('TinyASR stopped'), 1000)
        self.assertEqual(duration_ms('TinyASR error'), 4000)
        self.assertEqual(duration_ms('TinyASR'), 1200)


if __name__ == '__main__':
    unittest.main()
