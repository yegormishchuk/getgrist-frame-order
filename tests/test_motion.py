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

    def test_empty_pair_cache_is_bounded(self):
        from frame_order.motion import MotionScorer
        import numpy as np
        config = Config(memory_mib=1)
        scorer = MotionScorer(ImageStore([np.zeros((8,8), np.uint8)] * 1000, config), config, Budget(20))
        for other in range(1,1000):
            scorer.pair_tracks(0,other)
        self.assertLess(len(scorer.pairs), 200)
        self.assertLessEqual(scorer.pair_bytes, scorer.cache_limit)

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

    def test_small_mover_on_textured_background(self):
        from frame_order.motion import MotionScorer
        base = texture()
        sprite = texture(8, 32)
        def frame(x):
            image = base.copy()
            image[48:80, x:x+32] = sprite
            return image
        config = Config()
        scorer = MotionScorer(ImageStore([frame(40), frame(43), frame(46), frame(40)], config), config, Budget(10))
        smooth = scorer.score(0,1,2)
        bounce = scorer.score(0,1,3)
        self.assertGreater(smooth.smoothness, bounce.smoothness + 0.01)
        self.assertGreater(bounce.confidence, 0.3)
