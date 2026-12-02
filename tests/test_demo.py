import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class DemoTests(unittest.TestCase):
    def test_recorded_public_outcomes_match_benchmark_examples(self):
        recorded = json.loads((ROOT / "demo/recorded.json").read_text())
        report = json.loads((ROOT / "demo/benchmark.json").read_text())
        reference = {entry["event_key"]: entry for entry in report["selected_examples"].values()}
        self.assertEqual(recorded["snapshot"], report["snapshot"])
        self.assertEqual((ROOT / "demo/benchmark.json").read_bytes(),
                         (ROOT / "benchmark/results.json").read_bytes())
        self.assertEqual(len(recorded["examples"]), len(reference))
        for example in recorded["examples"]:
            result = example["output"]
            expected = reference[result["event_key"]]
            self.assertEqual(result["status"], expected["status"])
            self.assertEqual(result["candidates"][0]["trip_id"], expected["best"])
            self.assertEqual(example["evaluation_reference"], expected["reference"])
            self.assertEqual(example["nearest"], expected["nearest_same_stop"])
            self.assertEqual(result["mode"], "masked" if expected["route_mode"] == "masked" else "operational")
            self.assertNotIn("exact_trip_id", result)

    def test_aligned_evidence_keeps_order_and_row_locators(self):
        recorded = json.loads((ROOT / "demo/recorded.json").read_text())
        for example in recorded["examples"]:
            result = example["output"]
            rows = {row["source_row"]: (index, row) for index, row in enumerate(result["observations"])}
            for candidate in result["candidates"]:
                positions = []
                for match in candidate["matches"]:
                    position, source_row = rows[match["observation_row"]]
                    self.assertEqual(source_row["stop_id"], match["stop_id"])
                    self.assertEqual(source_row["epoch"], match["observation_epoch"])
                    self.assertEqual(match["observation_epoch"] - match["schedule_epoch"], match["residual_seconds"])
                    self.assertGreater(match["stop_times_record"], 1)
                    self.assertIn(match["stop_id"], recorded["stop_names"])
                    positions.append(position)
                self.assertEqual(positions, sorted(set(positions)))
