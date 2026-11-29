import unittest

from audit_variants import signature


class VariantIdentityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            from sudachipy import dictionary
        except ModuleNotFoundError as exc:
            raise unittest.SkipTest('variant audit requires the isolated Sudachi environment') from exc
        cls.tokenizer = dictionary.Dictionary(dict='core').create()

    def sig(self, text):
        return signature(self.tokenizer, text)

    def test_common_spellings(self):
        self.assertEqual(self.sig('物を揃える'), self.sig('ものをそろえる'))
        self.assertEqual(self.sig('時に出かける'), self.sig('ときに出かける'))

    def test_homophones_keep_semantic_difference(self):
        for a, b in [('机を移す', '机を写す'), ('機械を使う', '機会を使う'),
                     ('鉢を置く', '蜂を置く'), ('来ています', '着ています')]:
            with self.subTest(a=a, b=b):
                self.assertNotEqual(self.sig(a), self.sig(b))

    def test_inflection_and_unknowns(self):
        self.assertNotEqual(self.sig('行った'), self.sig('行く'))
        self.assertIsNone(self.sig('QZXPU'))
