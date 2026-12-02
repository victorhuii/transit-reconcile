import argparse
import csv
import hashlib
import io
import json
from collections import defaultdict
from datetime import date, datetime, time
from functools import cache
from pathlib import Path
from zipfile import ZipFile
from zoneinfo import ZoneInfo

import duckdb

WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def verify_source(root, spec):
    path = root / spec["sha256"]
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != spec["sha256"] or path.stat().st_size != spec["bytes"]:
        raise ValueError("Source does not match the pinned digest and size.")
    return path


def gtfs_archive(path, route):
    with ZipFile(path) as archive:
        tables = {}
        for name in ("feed_info", "calendar", "calendar_dates", "trips"):
            with archive.open(f"{name}.txt") as file:
                tables[name] = list(enumerate(csv.DictReader(io.TextIOWrapper(file, encoding="utf-8-sig")), 2))
        trips = {row["trip_id"]: (record, row)
                 for record, row in tables.pop("trips") if row["route_id"] == route}
        stops = defaultdict(list)
        with archive.open("stop_times.txt") as file:
            rows = csv.DictReader(io.TextIOWrapper(file, encoding="utf-8-sig"))
            for record, row in enumerate(rows, 2):
                if row["trip_id"] in trips:
                    stops[row["trip_id"]].append((int(row["stop_sequence"]), row["stop_id"],
                                                 row["arrival_time"], row["departure_time"], record))
    return tables, trips, stops


def seconds(value):
    hours, minutes, seconds = (int(part) for part in value.split(":"))
    return hours * 3600 + minutes * 60 + seconds


def schedule_for(day, archive, spec):
    now = date.fromisoformat(day)
    key = now.strftime("%Y%m%d")
    noon = datetime.combine(now, time(12), ZoneInfo("America/New_York"))
    epoch = int(noon.timestamp()) - 12 * 3600
    tables, trips, stops = archive
    feed = tables["feed_info"][0][1]
    if not spec["start"] <= key <= spec["end"] or feed["feed_version"] != spec["feed_version"]:
        raise ValueError("Archive does not apply to the service date.")
    service = {row["service_id"] for _, row in tables["calendar"]
               if row[WEEKDAYS[now.weekday()]] == "1" and row["start_date"] <= key <= row["end_date"]}
    for _, row in tables["calendar_dates"]:
        if row["date"] == key:
            if row["exception_type"] == "1":
                service.add(row["service_id"])
            else:
                service.discard(row["service_id"])
    trip_rows, stop_rows = [], []
    for trip_id, (record, trip) in sorted(trips.items()):
        if trip["service_id"] in service:
            ordered = sorted(stops[trip_id])
            trip_rows.append((trip_id, int(trip["direction_id"]), epoch + seconds(ordered[0][3]),
                              spec["sha256"], record))
            stop_rows.extend((trip_id, seq, stop, epoch + seconds(arrival), epoch + seconds(departure), locator)
                             for seq, stop, arrival, departure, locator in ordered)
    return trip_rows, stop_rows


def score_stops(observations, stops):
    @cache
    def suffix(i, j):
        if i == len(observations) or j == len(stops):
            return 0, 0
        candidates = [suffix(i + 1, j), suffix(i, j + 1)]
        if observations[i][0] == stops[j][0]:
            n, cost = suffix(i + 1, j + 1)
            candidates.append((n + 1, cost + abs(observations[i][1] - stops[j][1])))
        return min(candidates, key=lambda result: (-result[0], result[1]))

    matches, cost = suffix(0, 0)
    suffix.cache_clear()
    return matches, round(cost / matches, 3), round(cost / matches + 240 * (1 - matches / len(observations)), 3)


def masked_results(origin, stop_rows, observed, labels):
    schedule = defaultdict(list)
    for trip, _, stop, arrival, _, _ in stop_rows:
        schedule[trip].append((stop, arrival))
    anchors = defaultdict(list)
    for trip, stops in schedule.items():
        for stop, arrival in stops:
            anchors[stop].append((trip, arrival))
    counts = dict.fromkeys(("eligible", "pool_reference", "issued", "nearest_same_stop_correct",
                            "nearest_origin_correct", "alignment_correct", "policy_issued", "policy_correct"), 0)
    for label in labels:
        if label not in schedule:
            continue
        counts["eligible"] += 1
        stops = list(dict.fromkeys(observed[label]))
        if not stops:
            continue
        first_stop, timestamp = stops[0]
        candidates = {}
        for trip, arrival in anchors[first_stop]:
            delta = abs(timestamp - arrival)
            if delta <= 1200:
                candidates[trip] = min(delta, candidates.get(trip, delta))
        if not candidates:
            continue
        counts["pool_reference"] += label in candidates
        counts["issued"] += 1
        counts["nearest_same_stop_correct"] += min(candidates, key=lambda trip: (candidates[trip], trip)) == label
        counts["nearest_origin_correct"] += min(candidates, key=lambda trip: (abs(timestamp - origin[trip]), trip)) == label
        ranked = []
        for trip in candidates:
            matches, residual, score = score_stops(stops, schedule[trip])
            ranked.append((score, trip, matches, residual))
        ranked.sort()
        score, best, matches, residual = ranked[0]
        counts["alignment_correct"] += best == label
        if matches >= 2 and matches / len(stops) >= 0.7 and residual <= 240 and (
                len(ranked) == 1 or ranked[1][0] - score > 35):
            counts["policy_issued"] += 1
            counts["policy_correct"] += best == label
    return counts


def crosscheck(db, cache_root, dataset):
    schedules = {key: gtfs_archive(verify_source(cache_root, spec), dataset["route"])
                 for key, spec in dataset["schedules"].items()}
    check = {"files_verified": len(schedules), "source_files_bytes": sum(
        spec["bytes"] for spec in dataset["schedules"].values()), "days": {}}
    with duckdb.connect(str(db), read_only=True) as connection:
        for item in dataset["days"]:
            day = item["date"]
            source = verify_source(cache_root, item["observation"])
            check["files_verified"] += 1
            check["source_files_bytes"] += item["observation"]["bytes"]
            trips, stops = schedule_for(day, schedules[item["schedule"]], dataset["schedules"][item["schedule"]])
            raw = connection.execute(
                """SELECT trip_id, stop_id, move_timestamp, service_date, route_id, file_row_number,
                          scheduled_arrival_time, scheduled_departure_time
                FROM read_parquet(?, file_row_number=true) ORDER BY move_timestamp NULLS LAST, file_row_number""",
                [str(source)],
            ).fetchall()
            groups, references, observations = defaultdict(list), {}, {}
            for label, stop, timestamp, actual_day, route, row, arrival, departure in raw:
                if actual_day != int(day.replace("-", "")):
                    raise ValueError("Unexpected observation date.")
                if route != dataset["route"] or not label:
                    continue
                event = hashlib.sha256(f"{day}:{label}".encode()).hexdigest()
                references[row] = (event, label, stop, arrival, departure)
                if stop and timestamp is not None and timestamp > 0:
                    observations[row] = (event, stop, timestamp)
                    groups[label].append((stop, timestamp))
            actual_trips = connection.execute(
                "SELECT trip_id,direction,departure,source_digest,source_row FROM trip WHERE day=? ORDER BY trip_id",
                [day],
            ).fetchall()
            actual_stops = connection.execute(
                "SELECT trip_id,sequence,stop_id,arrival,departure,source_row FROM stop WHERE day=? ORDER BY trip_id,sequence",
                [day],
            ).fetchall()
            for table, expected, columns in (
                    ("observation", observations, "event_key,stop_id,epoch"),
                    ("offline_reference", references,
                     "event_key,reported_trip_id,stop_id,scheduled_arrival,scheduled_departure")):
                actual = connection.execute(f"SELECT source_row,{columns} FROM {table} WHERE day=?", [day]).fetchall()
                if {row: tuple(value) for row, *value in actual} != expected:
                    raise ValueError(f"{day} {table} differs from raw archive rows.")
            if trips != actual_trips or stops != actual_stops:
                raise ValueError(f"{day} schedule differs from raw archive records.")
            day_summary = {"scheduled_trips": len(trips), "scheduled_stop_times": len(stops),
                           "reference_rows": len(references), "observation_rows": len(observations)}
            if item["split"] == "test":
                day_summary["masked"] = masked_results({trip[0]: trip[2] for trip in trips}, stops, groups,
                                                       sorted({record[1] for record in references.values()}))
            check["days"][day] = day_summary
    keys = tuple(check["days"][next(item["date"] for item in dataset["days"] if item["split"] == "test")]["masked"])
    check["test_totals"] = {key: sum(day["masked"][key] for day in check["days"].values() if "masked" in day)
                           for key in keys}
    return check


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", type=Path, default=Path("data/catalog.duckdb"))
    parser.add_argument("--cache", type=Path, default=Path("data/sources"))
    parser.add_argument("--dataset", type=Path, default=Path("transit_reconcile/dataset.json"))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = json.dumps(crosscheck(args.db, args.cache, json.loads(args.dataset.read_text())),
                        indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report)
    else:
        print(report, end="")


if __name__ == "__main__":
    main()
