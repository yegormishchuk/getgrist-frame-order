import unittest
from dataclasses import replace
from frame_order.budget import Budget
from frame_order.config import Config
from tests.test_objective import FakeStore, FakeScorer


class SearchTests(unittest.TestCase):
    def test_search_grows_both_ends_and_refines(self):
        from frame_order.search import reconstruct, evaluate_order, refine
        store, scorer = FakeStore(), FakeScorer()
        scorer.store = store
        budget = Budget(5)
        initial = (0, 1, 3, 2, 4, 5)
        result = reconstruct(store, scorer, Config(), budget, initial)
        self.assertIn(result, [(0, 1, 2, 3, 4, 5), (5, 4, 3, 2, 1, 0)])
        refined = refine(initial, scorer, store, Config(), Budget(5))
        self.assertCountEqual(refined, range(6))
        self.assertGreaterEqual(evaluate_order(refined, scorer, Budget(5)).rank, evaluate_order(initial, scorer, Budget(5)).rank)

    def test_deadline_preserves_incumbent(self):
        from frame_order.search import reconstruct
        initial = (4, 2, 1, 3, 0, 5)
        self.assertEqual(reconstruct(FakeStore(), FakeScorer(), Config(), Budget(0), initial), initial)

    def test_no_seed_returns_complete_fallback(self):
        from frame_order.search import reconstruct
        from frame_order.motion import MotionEvidence
        class NoMotion(FakeScorer):
            def score(self, a, b, c):
                return MotionEvidence(0.5, 0, 0)
        initial = (0, 1, 2, 3, 4, 5)
        self.assertCountEqual(reconstruct(FakeStore(), NoMotion(), Config(), Budget(5), initial), initial)

    def test_fragment_after_tracking_loss(self):
        from frame_order.search import reconstruct
        from frame_order.motion import MotionEvidence
        class Cuts(FakeScorer):
            def score(self, a, b, c):
                if max(a,b,c) <= 2 or min(a,b,c) >= 3:
                    return super().score(a,b,c)
                return MotionEvidence(0.5, 0, 0)
        scorer = Cuts()
        store = FakeStore()
        scorer.store = store
        result = reconstruct(store, scorer, Config(), Budget(5), (0, 3, 1, 4, 2, 5))
        self.assertCountEqual(result, range(6))
        self.assertTrue(any(result[i:i+3] in ((0,1,2),(2,1,0)) for i in range(4)))

    def test_deadline_during_scoring_preserves_incumbent(self):
        from frame_order.search import reconstruct
        clock = [0.0]
        class Interrupted(FakeScorer):
            def score(self, a, b, c):
                clock[0] += 1.0
                return super().score(a,b,c)
        initial = (4,2,1,3,0,5)
        result = reconstruct(FakeStore(), Interrupted(), Config(), Budget(3, clock=lambda: clock[0]), initial)
        self.assertEqual(result, initial)

    def test_completed_improvement_survives_later_interruption(self):
        from frame_order.search import reconstruct
        class ThreeFrames(FakeStore):
            names = ['0','1','2']
        class Interrupted(FakeScorer):
            calls = 0
            def score(self, a,b,c):
                self.calls += 1
                if self.calls >= 6:
                    return None
                return super().score(a,b,c)
        self.assertIn(reconstruct(ThreeFrames(), Interrupted(), Config(), Budget(10), (0,2,1)), [(0,1,2),(2,1,0)])

    def test_refinement_only_scores_changed_triples(self):
        from frame_order.search import refine
        class Counting(FakeScorer):
            calls = 0
            def score(self,a,b,c):
                self.calls += 1
                return super().score(a,b,c)
        scorer = Counting()
        scorer.store = FakeStore()
        result = refine(tuple(range(30)), scorer, scorer.store, replace(Config(), refinement_passes=1), Budget(20))
        self.assertEqual(result, tuple(range(30)))
        self.assertLess(scorer.calls, 8000)
