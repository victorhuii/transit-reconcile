import re
from bisect import bisect_left, bisect_right
from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import date
from statistics import mean

WINDOW_SECONDS = 1200
UNMATCHED_PENALTY_SECONDS = 240
DEFAULT_MAX_RESIDUAL = 240
DEFAULT_MIN_MARGIN = 35


@dataclass(frozen=True)
class Observation:
    stop_id: str
    epoch: int
    source_row: int


@dataclass(frozen=True)
class ScheduledStop:
    stop_id: str
    arrival: int
    departure: int
    source_row: int


@dataclass(frozen=True)
class Trip:
    trip_id: str
    direction: int
    departure: int
    source_digest: str
    source_row: int
    stops: tuple[ScheduledStop, ...]


class Schedule:
    def __init__(self, trips):
        self.trips = {trip.trip_id: trip for trip in trips}
        by_stop = defaultdict(list)
        for trip in self.trips.values():
            for stop in trip.stops:
                by_stop[stop.stop_id].append((stop.arrival, trip.trip_id))
        self.by_stop = {stop: sorted(entries) for stop, entries in by_stop.items()}

    def candidates(self, observations):
        if not observations:
            return []
        anchor = observations[0]
        times = self.by_stop.get(anchor.stop_id, [])
        first = bisect_left(times, anchor.epoch - WINDOW_SECONDS, key=lambda entry: entry[0])
        last = bisect_right(times, anchor.epoch + WINDOW_SECONDS, key=lambda entry: entry[0])
        return [self.trips[trip_id] for trip_id in sorted({trip_id for _, trip_id in times[first:last]})]


def load_schedule(connection, day):
    stops = defaultdict(list)
    for trip_id, stop_id, arrival, departure, source_row in connection.execute(
            "SELECT trip_id,stop_id,arrival,departure,source_row FROM stop WHERE day=? ORDER BY trip_id,sequence",
            [day]).fetchall():
        stops[trip_id].append(ScheduledStop(stop_id, arrival, departure, source_row))
    return Schedule(Trip(*row, tuple(stops[row[0]])) for row in connection.execute(
        "SELECT trip_id,direction,departure,source_digest,source_row FROM trip WHERE day=?", [day]).fetchall())


def load_observations(connection, day, event_key=None):
    sql = "SELECT event_key,stop_id,epoch,source_row FROM observation WHERE day=?"
    params = [day]
    if event_key is not None:
        sql += " AND event_key=?"
        params.append(event_key)
    rows = defaultdict(dict)
    for key, stop, epoch, source_row in connection.execute(sql + " ORDER BY epoch,source_row", params).fetchall():
        rows[key].setdefault((stop, epoch), Observation(stop, epoch, source_row))
    return {key: tuple(items.values()) for key, items in rows.items()}


def align(observations, scheduled):
    table = [[(0, 0, ())] * (len(scheduled) + 1)]
    for observed_index, observation in enumerate(observations):
        prior = table[-1]
        row = [(0, 0, ())]
        for stop_index, stop in enumerate(scheduled):
            options = [prior[stop_index + 1], row[-1]]
            if stop.stop_id == observation.stop_id:
                count, cost, path = prior[stop_index]
                options.append((count + 1, cost + abs(observation.epoch - stop.arrival),
                                path + ((observed_index, stop_index),)))
            row.append(max(options, key=lambda entry: (entry[0], -entry[1])))
        table.append(row)
    return [(observations[i], scheduled[j]) for i, j in table[-1][-1][2]]


def score(trip, observations):
    matches = align(observations, trip.stops)
    residual = mean(abs(observation.epoch - stop.arrival) for observation, stop in matches)
    coverage = len(matches) / len(observations)
    anchor = observations[0]
    nearest = min(abs(anchor.epoch - stop.arrival) for stop in trip.stops if stop.stop_id == anchor.stop_id)
    return {
        "trip_id": trip.trip_id,
        "direction": trip.direction,
        "source": {"sha256": trip.source_digest, "member": "trips.txt", "record": trip.source_row},
        "score_seconds": round(residual + (1 - coverage) * UNMATCHED_PENALTY_SECONDS, 3),
        "mean_absolute_error_seconds": round(residual, 3),
        "coverage": coverage,
        "nearest_seconds": nearest,
        "origin_seconds": abs(anchor.epoch - trip.departure),
        "matches": [
            {"stop_id": observation.stop_id, "observation_epoch": observation.epoch,
             "schedule_epoch": stop.arrival, "residual_seconds": observation.epoch - stop.arrival,
             "observation_row": observation.source_row, "stop_times_record": stop.source_row}
            for observation, stop in matches
        ],
    }


def rank(schedule, observations):
    return sorted((score(trip, observations) for trip in schedule.candidates(observations)),
                  key=lambda item: (item["score_seconds"], item["trip_id"]))


def decide(ranked, max_residual=DEFAULT_MAX_RESIDUAL, min_margin=DEFAULT_MIN_MARGIN):
    if not ranked:
        return "no_candidate"
    best = ranked[0]
    if len(best["matches"]) < 2 or best["coverage"] < 0.7:
        return "insufficient_stop_evidence"
    if best["mean_absolute_error_seconds"] > max_residual:
        return "timing_residual"
    if len(ranked) > 1 and ranked[1]["score_seconds"] - best["score_seconds"] <= min_margin:
        return "close_competitors"
    return "candidate"


def validate_day(day):
    if not isinstance(day, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
        raise ValueError("Use a service date in YYYY-MM-DD format.")
    date.fromisoformat(day)


def validate_key(key):
    if not isinstance(key, str) or not re.fullmatch(r"[0-9a-f]{64}", key):
        raise ValueError("Use a 64-character hexadecimal event key.")


def explain_day(connection, day, key, schedule, masked=False):
    item = connection.execute("SELECT observation_digest FROM day WHERE day=?", [day]).fetchone()
    if item is None:
        raise ValueError("Service date is outside this catalog.")
    observations = load_observations(connection, day, key).get(key, ())
    reference_field = "1" if masked else "reported_trip_id"
    references = connection.execute(
        f"SELECT DISTINCT {reference_field} FROM offline_reference WHERE day=? AND event_key=?", [day, key]
    ).fetchall()
    if not references:
        raise ValueError("Event is outside this catalog.")
    if len(references) != 1:
        raise ValueError("Event has conflicting reported IDs.")
    reported = references[0][0]
    return explain_group(day, key, item[0], schedule, observations, None if masked else reported, masked)


def explain_group(day, key, digest, schedule, observations, reported, masked=False):
    ranked = rank(schedule, observations)
    reason = decide(ranked)
    exact = schedule.trips.get(reported)
    return {
        "date": day, "event_key": key, "mode": "masked" if masked else "operational",
        "status": "exact_id" if exact else reason,
        "exact_trip_id": exact.trip_id if exact else None,
        "exact_source": {"sha256": exact.source_digest, "member": "trips.txt", "record": exact.source_row}
                        if exact else None,
        "candidate_count": len(ranked),
        "observation_source": {"sha256": digest, "row_base": 0, "field": "move_timestamp"},
        "observations": [asdict(entry) for entry in observations[:50]],
        "observation_count": len(observations),
        "candidates": ranked[:3],
    }
