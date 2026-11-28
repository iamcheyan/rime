import itertools
import unittest

try:
    import numpy as np
    from aster_probe import beam_decode
except ModuleNotFoundError as exc:
    if exc.name not in {'numpy', 'onnxruntime'}:
        raise
    raise unittest.SkipTest('Aster probe requires the isolated ONNX environment') from exc


class PrefixBeamTests(unittest.TestCase):
    def test_matches_exhaustive_ctc_alignment(self):
        probs = np.array([[.23, .63, .14], [.54, .34, .12], [.21, .55, .24]])
        scores = {}
        for path in itertools.product(range(3), repeat=len(probs)):
            text = tuple(k for k, _ in itertools.groupby(path) if k)
            scores[text] = scores.get(text, 0) + np.prod([probs[i, k] for i, k in enumerate(path)])
        expected = sorted(scores, key=scores.get, reverse=True)
        actual = beam_decode(np.log(probs), blank=0, width=8, step=3)
        self.assertEqual(actual[:5], expected[:5])
        self.assertIn((1, 1), actual[:5])
