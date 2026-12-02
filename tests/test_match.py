import json
import tempfile
import unittest
from pathlib import Path

from transit_reconcile.match import Observation, Schedule, ScheduledStop, Trip, align, decide, rank
from transit_reconcile.service import explain_trip, list_ambiguous
from transit_reconcile.storage import SCHEMA, connect, snapshot_id

DAY = "2026-11-08"
KEY = "f" * 64
SHA = "1" * 64
OBS = "2" * 64


def planned(trip_id, stops):
    return Trip(trip_id, 0, stops[0][1], SHA, 2, tuple(
        ScheduledStop(stop, epoch, epoch, index + 2) for index, (stop, epoch) in enumerate(stops)
    ))


def fixture(path):
    manifest = {
        "route": "Blue", "schedules": {"fixture": {"sha256": SHA, "url": "fixture.zip"}},
        "days": [{"date": DAY, "observation": {"sha256": OBS, "url": "fixture.parquet"}}],
    }
    with connect(path, read_only=False) as connection:
        connection.execute(SCHEMA)
        connection.execute("INSERT INTO metadata VALUES (?,?)", [snapshot_id(manifest), json.dumps(manifest)])
        connection.execute("INSERT INTO day VALUES (?, 'test', ?, ?)", [DAY, SHA, OBS])
        connection.execute("INSERT INTO trip VALUES (?, 'right', 0, 95, ?, 2)", [DAY, SHA])
        connection.execute("INSERT INTO stop VALUES (?, 'right', 1, 'A', 95, 95, 2),"
                           "(?, 'right', 2, 'B', 200, 200, 3)", [DAY, DAY])
        connection.execute("INSERT INTO observation VALUES (?, ?, 'A', 100, 0),"
                           "(?, ?, 'B', 200, 1),(?, ?, 'B', 200, 2)", [DAY, KEY, DAY, KEY, DAY, KEY])
        connection.execute("INSERT INTO offline_reference VALUES (?, ?, 'right', 'A', 95, 95, 0)", [DAY, KEY])
        for row, key in enumerate(("a", "b", "c"), start=10):
            connection.execute("INSERT INTO offline_reference VALUES (?, ?, ?, NULL, NULL, NULL, ?)",
                               [DAY, key * 64, f"extra-{key}", row])
    return snapshot_id(manifest)


class MatchTests(unittest.TestCase):
    def test_stop_alignment_prefers_ordered_schedule_over_nearest_anchor(self):
        right = planned("right", [("A", 164), ("B", 220), ("C", 300)])
        wrong = planned("wrong", [("A", 150), ("C", 180), ("B", 250)])
        observed = (Observation("A", 150, 0), Observation("B", 220, 1), Observation("C", 300, 2))
        ranked = rank(Schedule([right, wrong]), observed)
        self.assertEqual([item["trip_id"] for item in ranked], ["right", "wrong"])
        self.assertEqual(ranked[1]["nearest_seconds"], 0)
        self.assertEqual(decide(ranked), "candidate")

    def test_repeated_stop_is_used_at_most_once_and_best_alignment_wins(self):
        observed = (Observation("A", 102, 0), Observation("A", 204, 1), Observation("B", 300, 2))
        schedule = planned("right", [("A", 205), ("B", 300)])
        self.assertEqual([item.source_row for item, _ in align(observed, schedule.stops)], [1, 2])

    def test_close_and_sparse_events_are_deferred(self):
        schedule = Schedule([planned("a", [("A", 100), ("B", 200)]),
                             planned("b", [("A", 100), ("B", 200)])])
        observed = (Observation("A", 100, 0), Observation("B", 200, 1))
        ranking = rank(schedule, observed)
        self.assertEqual([item["trip_id"] for item in ranking], ["a", "b"])
        self.assertEqual(decide(ranking), "close_competitors")
        self.assertEqual(decide(rank(schedule, observed[:1])), "insufficient_stop_evidence")
        self.assertEqual(decide(rank(schedule, (Observation("other", 100, 0),))), "no_candidate")

    def test_snapshot_bound_evidence_and_pagination(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "catalog.duckdb"
            snapshot = fixture(path)
            exact = explain_trip(path, DAY, KEY, snapshot)
            self.assertEqual(exact["exact_trip_id"], "right")
            self.assertEqual(exact["exact_source"]["url"], "fixture.zip")
            self.assertEqual(exact["observation_count"], 2)
            self.assertEqual(exact["candidates"][0]["matches"][1]["observation_row"], 1)
            masked = explain_trip(path, DAY, KEY, snapshot, True)
            self.assertEqual(masked["status"], "candidate")
            self.assertIsNone(masked["exact_trip_id"])
            first = list_ambiguous(path, DAY, limit=2)
            second = list_ambiguous(path, DAY, cursor=first["next_cursor"])
            self.assertEqual([event["event_key"][0] for event in first["events"] + second["events"]], list("abc"))
            self.assertIsNone(second["next_cursor"])
            with self.assertRaisesRegex(ValueError, "different date or snapshot"):
                list_ambiguous(path, "2026-11-07", cursor=first["next_cursor"])
            with self.assertRaisesRegex(ValueError, "Snapshot differs"):
                explain_trip(path, DAY, KEY, "bad")
