import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from transit_reconcile.schedule import EASTERN, active_services, gtfs_seconds, service_start
from transit_reconcile.sources import allowed, canonical_path, verify


class IngestionTests(unittest.TestCase):
    def test_gtfs_noon_anchor_on_fall_transition(self):
        self.assertEqual(service_start("2026-11-01") + gtfs_seconds("12:00:00"),
                         int(datetime(2026, 11, 1, 12, tzinfo=EASTERN).timestamp()))
        self.assertEqual(service_start("2026-10-31") + gtfs_seconds("25:00:00"),
                         int(datetime(2026, 11, 1, 1, tzinfo=EASTERN).timestamp()))
        self.assertEqual(service_start("2026-03-08") + gtfs_seconds("12:00:00"),
                         int(datetime(2026, 3, 8, 12, tzinfo=EASTERN).timestamp()))
        with self.assertRaises(ValueError):
            gtfs_seconds("10:60:00")

    def test_calendar_exception_overrides(self):
        calendar = [(2, {"service_id": "regular", "start_date": "20261001", "end_date": "20261130",
                         "sunday": "1"})]
        changes = [(2, {"service_id": "regular", "date": "20261101", "exception_type": "2"}),
                   (3, {"service_id": "replacement", "date": "20261101", "exception_type": "1"})]
        self.assertEqual(active_services("2026-11-01", calendar, changes), {"replacement"})
        with self.assertRaises(ValueError):
            active_services("2026-11-01", calendar, changes + [(4, changes[0][1] | {"exception_type": "1"})])

    def test_fetch_source_boundary_and_verification(self):
        allowed("https://cdn.mbta.com/archive/20261103.zip")
        for invalid in ["https://cdn.mbta.com.evil.test/archive/20261103.zip",
                        "http://cdn.mbta.com/archive/20261103.zip",
                        "https://cdn.mbta.com/archive/20261103.zip?query=1"]:
            with self.assertRaises(ValueError):
                allowed(invalid)
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            lock = {"sha256": "0" * 64, "url": "fixture", "bytes": 4}
            file = canonical_path(root, lock)
            file.write_bytes(b"data")
            with self.assertRaises(ValueError):
                verify(file, lock)
            with self.assertRaises(ValueError):
                canonical_path(root, lock | {"sha256": "../../outside"})
