import unittest


class EvaluationTests(unittest.TestCase):
    def test_reversal_is_correct(self):
        from tools.evaluate import adjacency_recovery, full_match
        ids = {0:'a',1:'b',2:'c'}
        self.assertEqual(adjacency_recovery((0,1,2), (2,1,0), ids), 1)
        self.assertTrue(full_match((0,1,2), (2,1,0), ids))

    def test_duplicate_content_preserves_counts(self):
        from tools.evaluate import adjacency_recovery, full_match
        ids = {0:'a',1:'b',2:'b',3:'c'}
        self.assertAlmostEqual(adjacency_recovery((0,1,2,3), (0,1,3,2), ids), 2/3)
        self.assertTrue(full_match((0,1,2,3), (0,2,1,3), ids))

    def test_invalid_filename_permutation_rejected(self):
        from tools.evaluate import adjacency_recovery
        with self.assertRaises(ValueError):
            adjacency_recovery((0,1,2), (0,1,1), {0:'a',1:'b',2:'c'})

    def test_empty_and_single_frame(self):
        from tools.evaluate import adjacency_recovery, full_match
        self.assertIsNone(adjacency_recovery((), (), {}))
        self.assertIsNone(adjacency_recovery((0,), (0,), {0:'a'}))
        self.assertTrue(full_match((), (), {}))

    def test_split_has_disjoint_sources(self):
        from tools.evaluate import validate_splits
        with self.assertRaises(ValueError):
            validate_splits([{'source':'same', 'split':'tuning'}, {'source':'same', 'split':'heldout'}])

    def test_continuation_recall_uses_unoccupied_neighbors(self):
        from tools.benchmark import candidate_recall
        from tests.test_objective import FakeStore
        next_recall, both_recall = candidate_recall(FakeStore(), list(range(6)), 1)
        self.assertEqual(next_recall, 1)
        self.assertEqual(both_recall, 0)

    def test_bounce_turn_has_distinct_neighbors(self):
        import tempfile
        from pathlib import Path
        from tools.make_synthetic import generate
        from tools.evaluate import content_id
        with tempfile.TemporaryDirectory() as directory:
            names = generate(Path(directory)/'bounce', 'bounce', 30, 5)
            ids = [content_id(Path(directory)/'bounce'/name) for name in names]
            self.assertNotEqual(ids[14], ids[15])
            self.assertNotEqual(ids[15], ids[16])

    def test_equivalent_bit_depths_have_same_content_id(self):
        import cv2
        import numpy as np
        import tempfile
        from pathlib import Path
        from tools.evaluate import content_id
        with tempfile.TemporaryDirectory() as directory:
            small = Path(directory)/'8.png'
            large = Path(directory)/'16.png'
            cv2.imwrite(str(small), np.full((4,4),128,np.uint8))
            cv2.imwrite(str(large), np.full((4,4),32896,np.uint16))
            self.assertEqual(content_id(small), content_id(large))
            cv2.imwrite(str(large), np.full((4,4),32897,np.uint16))
            self.assertNotEqual(content_id(small), content_id(large))
