import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import readalong as ra

NOTES = """# Title
> Sub

## [A] First section

### Card one
say: Card one. A short intro.
- **Bold** thing → result ((note))
  say: The bold thing gives a result. It has a note.
- Plain line
! A trap
"""


class ParseTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.path = os.path.join(self.tmp, 'notes.md')
        open(self.path, 'w', encoding='utf-8').write(NOTES)

    def test_structure(self):
        doc = ra.parse(self.path)
        self.assertEqual(doc['title'], 'Title')
        self.assertEqual(doc['sections'][0]['chip'], 'A')
        card = doc['sections'][0]['cards'][0]
        self.assertEqual(card['slug'], '01-01-card-one')
        self.assertEqual([i['kind'] for i in card['items']], ['line', 'line', 'trap'])

    def test_spoken_keys_follow_the_lines(self):
        card = ra.parse(self.path)['sections'][0]['cards'][0]
        said = ra.spoken(card)
        self.assertEqual([k for k, _, _ in said], ['h', 'h', '1', '1', '2', '3'])
        self.assertEqual(said[4][1], 'Plain line.')          # no say: -> the line as written

    def test_markup(self):
        self.assertEqual(ra.inline('**a** ==b== `c` ((d)) <x>'),
                         '<b>a</b> <span class="hl">b</span> <span class="m">c</span> <span class="y">d</span> &lt;x&gt;')

    def test_tokens(self):
        self.assertEqual(ra.tokens('TLS costs 1.5 or 256, okay?'),
                         ['t', 'l', 's', 'costs', 'one', 'point', 'five', 'or', 'two', 'hundred', 'fifty', 'six', 'okay'])

    def test_estimate_is_monotonic(self):
        t = ra.estimate(10.0, ['One.', 'Two is longer.', 'Three.'], [(2.0, 2.4), (7.0, 7.3)])
        self.assertEqual(t, sorted(t))
        self.assertEqual(t[0], 0.0)


if __name__ == '__main__':
    unittest.main()
