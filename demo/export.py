import argparse
import csv
import io
import json
import subprocess
import sys
from pathlib import Path
from time import perf_counter
from zipfile import ZipFile

CASES = {
    "sequence_recovers_nearest_miss": "Ordered stops recover the match",
    "masked_close_competitors": "Close candidates trigger review",
    "issued_wrong_reference": "An issued candidate is wrong",
    "natural_close_competitors": "Naturally unresolved trip",
}


def export(root):
    report = json.loads((root / "benchmark/results.json").read_text())
    examples = []
    stops, schedules = set(), set()
    for key, title in CASES.items():
        choice = report["selected_examples"][key]
        args = ["explain", "--day", choice["date"], "--event", choice["event_key"]]
        if choice["route_mode"] == "masked":
            args.append("--masked")
        start = perf_counter()
        result = json.loads(subprocess.check_output(
            [sys.executable, "-m", "transit_reconcile", *args], cwd=root, timeout=20,
        ))
        elapsed = (perf_counter() - start) * 1000
        if (result["snapshot"] != report["snapshot"] or result["status"] != choice["status"]
                or result["candidates"][0]["trip_id"] != choice["best"] or result["exact_trip_id"]):
            raise ValueError("catalog output disagrees with benchmark example")
        stops.update(row["stop_id"] for row in result["observations"])
        schedules.update(rank["source"]["sha256"] for rank in result["candidates"])
        examples.append({
            "title": title, "evaluation_reference": choice["reference"], "nearest": choice["nearest_same_stop"],
            "local_cli_ms": round(elapsed, 2),
            "output": {key: result[key] for key in ("date", "event_key", "mode", "status", "candidate_count",
                                                   "observation_count", "observation_source", "observations",
                                                   "candidates")},
        })
    names = {}
    for digest in sorted(schedules):
        with ZipFile(root / "data/sources" / digest) as archive, archive.open("stops.txt") as source:
            for row in csv.DictReader(io.TextIOWrapper(source, encoding="utf-8-sig", newline="")):
                if row["stop_id"] in stops:
                    names[row["stop_id"]] = row["stop_name"]
    return {"snapshot": report["snapshot"], "examples": examples, "stop_names": names}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path, default=Path("demo/recorded.json"))
    args = parser.parse_args()
    args.output.write_text(json.dumps(export(args.root), ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n")
