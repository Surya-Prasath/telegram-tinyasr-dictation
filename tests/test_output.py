import unittest
from types import SimpleNamespace
from app.output import Output


class OutputTests(unittest.TestCase):
    def setUp(self):
        self.calls = []

        self.desktop = SimpleNamespace(type_text=lambda text: self.calls.append(('type', text)),
                                       copy_text=lambda text: self.calls.append(('copy', text)))

    def test_stream(self):
        out = Output('stream', self.desktop)
        out.commit(['Hello,', 'world.'])
        out.commit(['Next', 'sentence.'])
        self.assertTrue(out.finish())
        self.assertEqual(self.calls, [('type', 'Hello, world.'), ('type', ' Next sentence.')])

    def test_complete(self):
        out = Output('complete', self.desktop)
        out.commit(['Hello,'])
        out.commit(['world.'])
        self.assertEqual(self.calls, [])
        self.assertTrue(out.finish())
        self.assertEqual(self.calls[0], ('type', 'Hello, world.'))
        self.assertEqual(len(self.calls), 1)

    def test_clipboard(self):
        out = Output('clipboard', self.desktop)
        out.commit(['Hello,', 'world.'])
        self.assertEqual(self.calls, [])
        self.assertTrue(out.finish())
        self.assertEqual(self.calls[0], ('copy', 'Hello, world.'))

    def test_empty_and_invalid(self):
        for mode in ('stream', 'complete', 'clipboard'):
            self.assertFalse(Output(mode, self.desktop).finish())
        self.assertEqual(self.calls, [])
        with self.assertRaises(ValueError):
            Output('other', self.desktop)

    def test_remove_punctuation(self):
        out = Output('complete', self.desktop, punctuation='remove')
        out.commit(['Hello,', "world's", 'end!'])
        out.finish()
        self.assertEqual(self.calls, [('type', 'Hello worlds end')])


if __name__ == '__main__':
    unittest.main()
