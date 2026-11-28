import unittest

from ajimee import romaji


class RomanizationTests(unittest.TestCase):
    def test_standard_readings(self):
        self.assertEqual(romaji('カイギニイキマシタ'), 'kaiginiikimashita')
        self.assertEqual(romaji('ホンヲヨンデ'), 'honnwoyonnde')
        self.assertEqual(romaji('ミンナニ'), 'minnnani')
        self.assertEqual(romaji('マッテクダサイ'), 'mattekudasai')

    def test_foreign_syllables(self):
        self.assertEqual(romaji('ジェットコースター'), 'jettoko-suta-')
        self.assertEqual(romaji('プロデューサー'), 'purodhu-sa-')
        self.assertEqual(romaji('ヴィッツ'), 'vittsu')
        self.assertEqual(romaji('チェックイン'), 'chekkuinn')

    def test_unsupported_input_is_not_guessed(self):
        with self.assertRaises(KeyError):
            romaji('Ａ')


if __name__ == '__main__':
    unittest.main()
