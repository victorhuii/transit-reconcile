import unittest

from benchmark.evaluate import calibrate, operating_point, weak_assignment


class EvaluateTests(unittest.TestCase):
    def test_missing_ambiguous_and_unique_provider_signatures(self):
        one, two = ("A", 10, 11), ("B", 20, 21)
        index = {one: {"first", "second"}, two: {"second"}}
        self.assertEqual(weak_assignment(index, {one, two}), "second")
        self.assertIsNone(weak_assignment(index, {one}))
        self.assertIsNone(weak_assignment(index, {one, ("C", 30, 31)}))
        self.assertIsNone(weak_assignment(index | {two: {"first", "second"}}, {one, two}))

    def test_deferred_and_wrong_candidates_count_in_correct_denominators(self):
        winner = {"trip_id": "right", "matches": [1, 2], "coverage": 1,
                  "mean_absolute_error_seconds": 5, "score_seconds": 5}
        rows = [{"expected": "right", "ranked": [winner]},
                {"expected": "other", "ranked": [winner]},
                {"expected": "right", "ranked": []}]
        point = operating_point(rows, {"max_residual": 120, "min_margin": 90})
        self.assertEqual((point["correct"], point["issued"], point["queries"]), (1, 2, 3))
        self.assertEqual(point["precision"], 0.5)
        self.assertEqual(point["coverage"], 2 / 3)
        self.assertIsNone(calibrate(rows)["selected"])
