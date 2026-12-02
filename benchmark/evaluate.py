import argparse
import json
import platform
import resource
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean
from time import perf_counter_ns

import duckdb

from transit_reconcile.match import decide, load_observations, load_schedule, rank
from transit_reconcile.schedule import service_start
from transit_reconcile.sources import document_hash
from transit_reconcile.storage import connect, metadata

GRID = (120, 180, 240, 360)
MARGINS = (0, 15, 35, 60, 90, 120, 180)
PRECISION_TARGET = 0.90
MIN_DEV_MATCHES = 100
DEFAULTS = {"max_residual": 240, "min_margin": 35}
POLICY = Path(__file__).with_name("policy.json")


def provider_index(schedule, day):
    by_signature = defaultdict(set)
    epoch = service_start(day)
    for trip in schedule.trips.values():
        for stop in trip.stops:
            by_signature[(stop.stop_id, stop.arrival - epoch, stop.departure - epoch)].add(trip.trip_id)
    return by_signature


def weak_assignment(index, signature):
    if len({item[0] for item in signature}) < 2:
        return None
    compatible = set.intersection(*(index.get(item, set()) for item in signature))
    if len(compatible) == 1:
        return next(iter(compatible))
    return None


def references(connection, day, include_weak):
    fields = ",stop_id,scheduled_arrival,scheduled_departure" if include_weak else ""
    source = connection.execute(
        f"SELECT DISTINCT event_key,reported_trip_id{fields} FROM offline_reference WHERE day=? ORDER BY event_key",
        [day],
    ).fetchall()
    records = {}
    for key, reported, *stop in source:
        record = records.setdefault(key, (reported, set()))
        if record[0] != reported:
            raise ValueError("Conflicting source labels.")
        if stop and all(value is not None for value in stop):
            record[1].add(tuple(stop))
    return records


def case_rows(connection, day, include_weak=False):
    schedule = load_schedule(connection, day)
    observations = load_observations(connection, day)
    labels = references(connection, day, include_weak)
    weak = provider_index(schedule, day) if include_weak else {}
    for key, (reported, signature) in labels.items():
        observed = observations.get(key, ())
        expected = reported if reported in schedule.trips else None
        if not include_weak and expected is None:
            continue
        started = perf_counter_ns()
        ranked = rank(schedule, observed)
        elapsed = (perf_counter_ns() - started) / 1_000_000
        yield {
            "key": key, "date": day, "expected": expected, "added_prefix": reported.startswith("ADDED-"),
            "weak": weak_assignment(weak, signature) if include_weak and expected is None else None,
            "ranked": ranked, "elapsed_ms": elapsed, "observations": len(observed),
        }


def rate(numerator, denominator):
    return numerator / denominator if denominator else None


def operating_point(rows, thresholds):
    issued = [(row, row["ranked"][0]) for row in rows
              if decide(row["ranked"], **thresholds) == "candidate"]
    correct = sum(row["expected"] == best["trip_id"] for row, best in issued)
    return thresholds | {"correct": correct, "issued": len(issued), "queries": len(rows),
                         "precision": rate(correct, len(issued)), "coverage": rate(len(issued), len(rows))}


def calibrate(rows):
    points = [operating_point(rows, {"max_residual": residual, "min_margin": margin})
              for residual in GRID for margin in MARGINS]
    eligible = [point for point in points if point["issued"] >= MIN_DEV_MATCHES
                and point["precision"] >= PRECISION_TARGET]
    chosen = max(eligible, default=None, key=lambda point: (
        point["issued"], point["precision"], -point["max_residual"], -point["min_margin"]
    ))
    return {"selected": chosen, "target_precision": PRECISION_TARGET, "minimum_issued": MIN_DEV_MATCHES,
            "points": points, "default": operating_point(rows, DEFAULTS)}


def nearest(row, name):
    return min(row["ranked"], key=lambda item: (item[name], item["trip_id"]), default=None)


def quantile(values, probability):
    ordered = sorted(values)
    return round(ordered[int((len(ordered) - 1) * probability + 0.999999)], 6) if ordered else None


def quality(rows, thresholds):
    positive = [row for row in rows if row["expected"] is not None]
    natural = [row for row in rows if row["expected"] is None]
    methods = {
        "exact_id_masked": lambda row: None,
        "nearest_origin_departure": lambda row: nearest(row, "origin_seconds"),
        "nearest_same_stop_time": lambda row: nearest(row, "nearest_seconds"),
        "ordered_stop_alignment": lambda row: row["ranked"][0] if row["ranked"] else None,
    }
    baselines = {}
    for method, select in methods.items():
        answers = [(row, select(row)) for row in positive]
        count = sum(item is not None for _, item in answers)
        correct = sum(item is not None and item["trip_id"] == row["expected"] for row, item in answers)
        baselines[method] = {"correct": correct, "issued": count, "coverage": rate(count, len(positive)),
                             "precision": rate(correct, count)}
    shared = [row for row in positive if decide(row["ranked"], **thresholds) == "candidate"]
    paired = {"queries": len(shared), "methods": {}}
    for method, select in methods.items():
        if method == "exact_id_masked":
            continue
        correct = sum(select(row)["trip_id"] == row["expected"] for row in shared)
        paired["methods"][method] = {"correct": correct, "precision": rate(correct, len(shared))}
    natural_outcomes = Counter()
    threshold_accepted = []
    for row in natural:
        outcome = decide(row["ranked"], **thresholds)
        natural_outcomes[outcome] += 1
        if outcome == "candidate" and row["weak"] is not None:
            threshold_accepted.append(row)
    agreement = sum(row["ranked"][0]["trip_id"] == row["weak"] for row in threshold_accepted)
    reasons = Counter(decide(row["ranked"], **thresholds) for row in positive)
    candidate_count = [len(row["ranked"]) for row in rows]
    return {
        "masked_queries": len(positive),
        "masked_pool_recall_count": sum(any(item["trip_id"] == row["expected"] for item in row["ranked"])
                                        for row in positive),
        "masked_baselines": baselines,
        "shared_issued_subset": paired,
        "masked_operational_exact_id": {"correct_by_cohort_definition": len(positive), "issued": len(positive)},
        "masked_default": operating_point(positive, DEFAULTS),
        "masked_selected": operating_point(positive, thresholds),
        "masked_outcomes": dict(sorted(reasons.items())),
        "natural": {
            "queries": len(natural), "added_prefix": sum(row["added_prefix"] for row in natural),
            "weak_unique_fingerprints": sum(row["weak"] is not None for row in natural),
            "accepted_with_fingerprint": len(threshold_accepted), "agreements": agreement,
            "fingerprint_in_accepted_candidate_pool": sum(
                any(item["trip_id"] == row["weak"] for item in row["ranked"]) for row in threshold_accepted
            ),
            "disagreements": len(threshold_accepted) - agreement, "outcomes": dict(sorted(natural_outcomes.items())),
        },
        "mean_candidates_all_queries": round(mean(candidate_count), 3) if candidate_count else None,
        "p50_rank_ms": quantile([row["elapsed_ms"] for row in rows], 0.50),
        "p95_rank_ms": quantile([row["elapsed_ms"] for row in rows], 0.95),
    }


def cases(rows, thresholds):
    selected = {}
    for row in rows:
        ranked = row["ranked"]
        best = ranked[0] if ranked else None
        anchor = nearest(row, "nearest_seconds")
        decision = decide(ranked, **thresholds)
        if row["expected"] and decision == "candidate" and best["trip_id"] == row["expected"] and (
                anchor["trip_id"] != row["expected"]):
            group = "sequence_recovers_nearest_miss"
        elif row["expected"] and decision == "candidate" and best["trip_id"] != row["expected"]:
            group = "issued_wrong_reference"
        elif row["expected"] is None and decision == "close_competitors":
            group = "natural_close_competitors"
        elif row["expected"] and decision == "close_competitors":
            group = "masked_close_competitors"
        else:
            continue
        selected.setdefault(group, {
            "date": row["date"], "event_key": row["key"], "status": decision,
            "route_mode": "masked" if row["expected"] else "natural",
            "reference": row["expected"], "best": best["trip_id"] if best else None,
            "nearest_same_stop": anchor["trip_id"] if anchor else None,
            "observation_count": row["observations"],
        })
    return selected


def run(path, mode, lock):
    started = time.perf_counter()
    with connect(path) as connection:
        snapshot, manifest = metadata(connection)
        partition = "test" if mode == "test" else "development"
        days = [item["date"] for item in manifest["days"] if item["split"] == partition]
        rows, durations = {}, {}
        for day in days:
            began = time.perf_counter()
            rows[day] = list(case_rows(connection, day, include_weak=mode == "test"))
            durations[day] = round(time.perf_counter() - began, 4)
    pooled = [row for day in days for row in rows[day]]
    if mode == "train":
        return {"snapshot": snapshot, "days": days, "calibration": calibrate(pooled)}
    with lock.open() as stream:
        policy = json.load(stream)
    if policy["snapshot"] != snapshot or policy["days"] != [item["date"] for item in manifest["days"]
                                                           if item["split"] == "development"]:
        raise ValueError("Threshold lock does not match this dataset.")
    selection = policy["calibration"]["selected"]
    thresholds = {key: selection[key] for key in DEFAULTS} if selection else DEFAULTS
    result = quality(pooled, thresholds)
    return {
        "snapshot": snapshot, "days": days, "threshold_lock_digest": document_hash(policy),
        "calibration_met_target": selection is not None,
        "reported_policy": "development_selection" if selection else "exploratory_default",
        "environment": {"platform": platform.platform(), "python": platform.python_version(),
                        "duckdb": duckdb.__version__},
        "results": result, "by_day": {day: quality(items, thresholds) | {"runtime_seconds": durations[day]}
                                      for day, items in rows.items()},
        "selected_examples": cases(pooled, thresholds),
        "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024),
        "wall_seconds": round(time.perf_counter() - started, 4),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("train", "test"))
    parser.add_argument("--db", type=Path, default=Path("data/catalog.duckdb"))
    parser.add_argument("--policy", type=Path, default=POLICY)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = json.dumps(run(args.db, args.mode, args.policy), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(result)
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
