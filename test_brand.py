import unittest

from brand import NAME, mark, mark_page


class BrandTest(unittest.TestCase):
    def test_visible_mentions(self):
        self.assertEqual(mark('<h1>InvestorAce</h1>'), f'<h1>{NAME}</h1>')
        self.assertEqual(mark('by InvestorAce.'), f'by {NAME}.')
        self.assertEqual(mark('InvestorAce-Modellband'), f'{NAME}-Modellband')
        self.assertEqual(mark(mark('InvestorAce')), NAME)

    def test_code_and_identity_untouched(self):
        for s in ('root.InvestorAceAssessment', 'github.com/Usubillaga/InvestorAce/issues', 'InvestorAce.github.io',
                  'InvestorAce research bot research@example.com', 'InvestorAce/1.0', 'investorace-x', 'InvestorAce-report'):
            self.assertEqual(mark(s), s)

    def test_page_types(self):
        self.assertEqual(mark_page('a.html', b'InvestorAce'), NAME.encode())
        self.assertEqual(mark_page('a.js', "t='InvestorAce'"), f"t='{NAME}'")
        self.assertEqual(mark_page('a.json', '{"x":"InvestorAce"}'), '{"x":"InvestorAce"}')
        self.assertEqual(mark_page('a.png', b'InvestorAce'), b'InvestorAce')


if __name__ == '__main__':
    unittest.main()
