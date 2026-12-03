# Trace a Blue Line trip

On October 30, 2026, the closest schedule at the observed anchor stop was trip `78879428`. Matching twelve ordered stops recovered trip `78879414`, the original archive ID held out from the scorer. The [recorded demo](https://transit-reconcile.pages.dev/) opens on this case.

## 1. Query the pinned catalog

Follow [local setup](README.md#run-locally) first. From the repository root, capture the masked result as JSON.

```sh
event=09fc8843fcd30d9b39f8d153922480fd493ac0b16a68ef2fcd61bc4c97f7ec7d
python3 -m transit_reconcile explain --day 2026-10-30 --event "$event" --masked > /tmp/transit-trip.json
python3 - <<'PY'
import json
from pathlib import Path

result = json.loads(Path("/tmp/transit-trip.json").read_text())
assert result["exact_trip_id"] is None
print(result["status"], result["observation_count"], result["candidate_count"])
for candidate in result["candidates"]:
    print(candidate["trip_id"], candidate["score_seconds"], candidate["nearest_seconds"])
PY
```

The output shows `candidate 12 7`. The engine returns the top three of the seven candidates.

| Trip | Alignment score (s) | Anchor residual magnitude (s) |
| --- | ---: | ---: |
| `78879414` | 76.833 | 346 |
| `78879396` | 280.833 | 646 |
| `78879428` | 326.833 | 46 |

## 2. Follow the scoring

The [source lock](transit_reconcile/dataset.json) selects a versioned MBTA GTFS ZIP and a LAMP subway performance partition for the service date. [Schedule ingestion](transit_reconcile/schedule.py#L50) applies `calendar.txt` and `calendar_dates.txt`, then interprets stop times as elapsed seconds from the GTFS service-day origin. The October 30 observation partition comes from LAMP's historical processing of GTFS Realtime vehicle positions. The matcher sees a stop ID and approach-time proxy for each observation. Provider trip IDs are held out of masked ranking. [Field lineage](docs/DATA.md)

[Candidate selection](transit_reconcile/match.py#L48) searches a 20-minute window on either side of the first observed approach. [Alignment](transit_reconcile/match.py#L80) can skip stops on either side. It first maximizes the number of equal stop IDs paired in order and breaks ties by lower total absolute timing error. Final score is mean absolute residual plus 240 seconds times the unmatched fraction. Trip `78879414` matches all twelve observations, so its score is the mean residual magnitude alone. Its large first residual explains why the same-stop baseline prefers `78879428`.

[Deferral](transit_reconcile/match.py#L125) requires at least two aligned stops, at least 70% observation coverage, a mean residual magnitude of at most 240 seconds and a lead over the runner-up of more than 35 seconds when there is a runner-up. This case passes. The demo also shows a wrong provisional candidate that passed those checks. [Evaluation results](benchmark/RESULTS.md)

## 3. Verify the first stop in the source archives

The first matched pair links stop `70059` at Parquet row `22209` (zero-based) to GTFS `stop_times.txt` record `1989200` (including the header). Its signed residual is `-346` seconds. Read both pinned files directly from the cache.

```sh
python3 - <<'PY'
import csv
import json
from io import TextIOWrapper
from itertools import islice
from pathlib import Path
from zipfile import ZipFile

import duckdb

result = json.loads(Path("/tmp/transit-trip.json").read_text())
candidate = result["candidates"][0]
match = candidate["matches"][0]
cache = Path("data/sources")
with duckdb.connect() as database:
    observation = database.execute(
        "SELECT stop_id, move_timestamp FROM read_parquet(?, file_row_number=true) WHERE file_row_number=?",
        [str(cache / result["observation_source"]["sha256"]), match["observation_row"]],
    ).fetchone()
with ZipFile(cache / candidate["source"]["sha256"]) as archive:
    with TextIOWrapper(archive.open("stop_times.txt"), encoding="utf-8-sig", newline="") as stream:
        offset = match["stop_times_record"] - 2
        stop = next(islice(csv.DictReader(stream), offset, offset + 1))
assert observation == (match["stop_id"], match["observation_epoch"])
assert (stop["trip_id"], stop["stop_id"]) == (candidate["trip_id"], match["stop_id"])
print(observation, stop["arrival_time"], match["residual_seconds"])
PY
```

The [query service](transit_reconcile/service.py#L14) attaches source URLs to catalog digests. These locators trace the projected records back to the original archives. LAMP can take the stop ID from a later vehicle-position packet than the approach timestamp, so the pair describes an archived stop event.

## 4. Run the same service over MCP

The official Python MCP client calls the local stdio process and checks its tool and resource responses against the Python service.

```sh
python3 -m scripts.smoke_mcp --day 2026-10-30 --event "$event"
```

The smoke test negotiates protocol `2025-11-25`, discovers `explain_trip` and `list_ambiguous`, and checks the trip URI. It runs in operational mode and returns `exact_id` for this archived event. To reproduce the masked ranking in an MCP host, call `explain_trip` with the same date and event key and a JSON Boolean `"masked": true`. The evidence resource returns the operational result. [Server definitions](transit_reconcile/mcp_server.py#L28) · [Client configuration](DEPLOYMENT.md#install-the-local-wheel)

Data provided by MassDOT and the MBTA. [Source terms](docs/DATA.md)
