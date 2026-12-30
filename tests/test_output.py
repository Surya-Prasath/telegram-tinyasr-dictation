import unittest
from types import SimpleNamespace
from app.output import Output, SafeWriter, WindowWriter
import time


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

    def test_buffer_until_editable(self):
        ready = [False]
        inserted = []
        def insert(text):
            if not ready[0]:
                return False
            inserted.append(text)
            return True
        writer = SafeWriter(SimpleNamespace(insert_focused_text=insert))
        writer.type_text('hello')
        self.assertTrue(writer.has_pending())
        ready[0] = True
        deadline = time.monotonic() + 2
        while writer.has_pending() and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertEqual(inserted, ['hello'])

    def test_pending_clipboard_fallback(self):
        desktop = SimpleNamespace(insert_focused_text=lambda text: False,
                                  copy_text=lambda text: self.calls.append(('copy', text)))
        writer = SafeWriter(desktop)
        writer.type_text('unplaced words')
        self.assertTrue(writer.copy_pending())
        self.assertEqual(self.calls, [('copy', 'unplaced words')])
        self.assertFalse(writer.has_pending())

    def test_window_switch_buffers_remaining_text(self):
        changed = [False]
        guard = SimpleNamespace(changed=lambda: changed[0], close=lambda: None)
        desktop = SimpleNamespace(watch_active_window=lambda: guard,
                                  type_text=lambda text: self.calls.append(('type', text)),
                                  copy_text=lambda text: self.calls.append(('copy', text)))
        writer = WindowWriter(desktop)
        writer.type_text('before')
        changed[0] = True
        writer.type_text(' after')
        changed[0] = False
        writer.type_text(' later')
        writer.copy_pending()
        self.assertEqual(self.calls, [('type', 'before'), ('copy', ' after later')])


if __name__ == '__main__':
    unittest.main()
