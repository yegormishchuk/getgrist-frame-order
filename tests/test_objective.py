import unittest
from dataclasses import replace
from frame_order.budget import Budget
from frame_order.config import Config
from frame_order.motion import MotionEvidence


class FakeStore:
    names = ['0', '1', '2', '3', '4', '5']
    config = Config()

    def distance(self, a, b):
        return abs(a - b) / 10

    def nearest(self, a, unused, k):
        return sorted((x for x in unused if x != a), key=lambda x: (self.distance(a, x), x))[:k]


class FakeScorer:
    config = Config()

    def score(self, a, b, c):
        return MotionEvidence(1.0 if b * 2 == a + c else 0.0, 1.0, (abs(b-a) + abs(c-b)) / 20)


class ObjectiveTests(unittest.TestCase):
    def test_reversal_and_fragment_scores(self):
        from frame_order.search import evaluate_order, join_fragments
        store, scorer = FakeStore(), FakeScorer()
        order = join_fragments(((0, 1), (2, 3)), scorer, store, Budget(10))
        objective = evaluate_order(order, scorer, Budget(10))
        self.assertEqual(objective, evaluate_order(order[::-1], scorer, Budget(10)))
        self.assertEqual(objective.triples, 2)
        self.assertGreater(objective.motion, 1.9)

    def test_interrupted_objective_is_unavailable(self):
        from frame_order.search import evaluate_order
        self.assertIsNone(evaluate_order((0, 1, 2), FakeScorer(), Budget(0)))

    def test_all_centers_and_distinct_neighbors(self):
        from frame_order.search import starting_triples
        triples = list(starting_triples(FakeStore(), FakeScorer(), set(range(6)), replace(Config(), exhaustive_threshold=0, neighbors=2), Budget(10)))
        self.assertEqual({order[1] for _, order in triples}, set(range(6)))
        self.assertTrue(all(len(set(order)) == 3 for _, order in triples))

    def test_shortlist_skips_used_frames(self):
        self.assertEqual(FakeStore().nearest(2, {0, 5}, 2), [0, 5])

    def test_canonical_merges_reverse_only(self):
        from frame_order.search import canonical
        self.assertEqual(canonical((0, 1, 2)), canonical((2, 1, 0)))
        self.assertNotEqual(canonical((0, 2, 1)), canonical((0, 1, 2)))

    def test_thumbnail_fallback_joins_are_observable(self):
        from frame_order.search import join_fragments
        class NoMotion(FakeScorer):
            thumbnail_fallback_joins = 0
            def score(self,a,b,c):
                return MotionEvidence(0.5,0,0)
        scorer = NoMotion()
        join_fragments(((0,),(1,),(2,)), scorer, FakeStore(), Budget(10))
        self.assertEqual(scorer.thumbnail_fallback_joins, 2)
