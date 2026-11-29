from collections import Counter
import unittest

from particle_rank_probe import frames, select


class ParticleRankTests(unittest.TestCase):
    def test_extracts_case_particle_and_normalized_verb(self):
        tokens = [('機械', '名詞', '普通名詞'), ('を', '助詞', '格助詞'),
                  ('動かす', '動詞', '一般'), ('ます', '助動詞', '*')]
        self.assertEqual(list(frames(tokens)), [('機械', 'を', '動かす')])

    def test_does_not_jump_across_unrelated_tokens(self):
        tokens = [('駅', '名詞', '普通名詞'), ('に', '助詞', '格助詞'),
                  ('すぐ', '副詞', '*'), ('着く', '動詞', '一般')]
        self.assertEqual(list(frames(tokens)), [])

    def test_evidence_can_override_one_argument_but_not_two(self):
        old, new = ('機会', 'を', '動かす'), ('機械', 'を', '動かす')
        both = ('機械', 'を', '買う')
        signatures = {'head': (old,), 'alternate': (new,), 'different': (both,)}
        mass = {'head': .6, 'alternate': .4, 'different': .5}
        self.assertEqual(select(list(mass), mass, signatures, Counter({new: 7, both: 100})), 'head')
        self.assertEqual(select(list(mass), mass, signatures, Counter({new: 8, both: 100})), 'alternate')
