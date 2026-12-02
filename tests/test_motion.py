import unittest
from frame_order.config import Config
from frame_order.budget import Budget
from tests.fixtures import ImageStore, texture, shifted


class MotionTests(unittest.TestCase):
    def scorer(self, positions):
        from frame_order.motion import MotionScorer
        base = texture()
        config = Config()
        return MotionScorer(ImageStore([shifted(base, x) for x in positions], config), config, Budget(30))

    def test_constant_translation_is_smooth_and_reversible(self):
        scorer = self.scorer([0, 3, 6])
        evidence = scorer.score(0, 1, 2)
        self.assertGreater(evidence.smoothness, 0.9)
        self.assertGreater(evidence.confidence, 0.3)
        self.assertAlmostEqual(evidence.contribution, evidence.confidence * (2 * evidence.smoothness - 1))
        self.assertEqual(evidence, scorer.score(2, 1, 0))

    def test_bounce_has_confident_poor_smoothness(self):
        evidence = self.scorer([0, 4, 0]).score(0, 1, 2)
        self.assertLess(evidence.smoothness, 0.2)
        self.assertGreater(evidence.confidence, 0.3)

    def test_missing_tracks_has_zero_confidence(self):
        from frame_order.motion import MotionScorer
        import numpy as np
        config = Config()
        scorer = MotionScorer(ImageStore([np.zeros((100, 100), np.uint8)] * 3, config), config, Budget(10))
        self.assertEqual(scorer.score(0, 1, 2).confidence, 0)

    def test_track_reuse(self):
        scorer = self.scorer([0, 2, 4, 6])
        scorer.score(0, 1, 2)
        before = scorer.track_computations
        scorer.score(0, 1, 3)
        self.assertEqual(scorer.track_computations - before, 1)

    def test_interrupted_score_is_unavailable(self):
        scorer = self.scorer([0, 2, 4])
        scorer.budget = Budget(0)
        self.assertIsNone(scorer.score(0, 1, 2))
