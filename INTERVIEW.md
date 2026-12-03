# Transit Reconcile interview guide

## 30-second pitch

Transit analysts need to match movement records to the schedule that applied on the day. A nearest-time join can pick an adjacent trip. I built a local DuckDB pipeline that loads historical MBTA schedules, ranks trips by their ordered stop evidence, and shows which source records support each suggestion. On four held-out service days, it recovered 949 of 1,264 issued masked IDs. Nearest-time matching recovered 409 on the same pool. [Results](benchmark/RESULTS.md)

## Two-minute recruiter demo

1. Open the recorded demo and select the recovered October 30 case. Compare the nearest-time candidate, `78879428`, with the alignment candidate, `78879414`, then inspect the observed stop times.
2. Select the wrong suggestion. The archived reference was `78879339`, while alignment ranked `78879383` first. Explain why a small residual and a margin can still admit a wrong match.
3. Select the naturally ambiguous case. Show the close competitors and the deferral. Explain that the archive provides no independently confirmed assignment for this case. [Demo](https://transit-reconcile.pages.dev/) · [Worked cases](benchmark/RESULTS.md#inspect-real-cases)

## Five-minute technical walkthrough

| Time | What to demonstrate |
| --- | --- |
| 0:00–1:00 | Pin the 11 input objects and map each of the eight service dates to its archived GTFS version. Explain service offsets above 24 hours and the noon-minus-12-hour clock across the fall transition. [Inputs](docs/DATA.md) · [Clock and calendar logic](transit_reconcile/schedule.py) |
| 1:00–2:00 | Explain how the build stages a DuckDB catalog. Each schedule and movement record carries a source checksum and locator. Walk through the fields eligible for the masked predictor. [Catalog](transit_reconcile/storage.py) · [Field lineage](docs/DATA.md) |
| 2:00–3:00 | Build a candidate window from the first available stop and time. Align matched stops monotonically and combine coverage with timing residuals. Inspect the two candidates, their scores, and their matching rows. [Matcher](transit_reconcile/match.py) · [Worked query](WALKTHROUGH.md) |
| 3:00–4:00 | Explain the masked test and why exact lookup issues zero matches in that setup. Compare ordered alignment and nearest time on identical issued queries. Show the spread across dates and the missed development target. [Protocol](benchmark/README.md) · [Results](benchmark/RESULTS.md) |
| 4:00–5:00 | Run the SDK smoke test and show the CLI or MCP evidence packet. Explain strict validation, stable tool errors, and the use of allowlisted recorded outputs on Pages. [MCP smoke test](scripts/smoke_mcp.py) · [Deployment](DEPLOYMENT.md) |

On the installed local catalog, the following runs the featured masked case and the official-client smoke test. Activate the environment and build the catalog first if needed. [Setup](README.md)

```sh
event=09fc8843fcd30d9b39f8d153922480fd493ac0b16a68ef2fcd61bc4c97f7ec7d
python3 -m transit_reconcile explain --day 2026-10-30 --event "$event" --masked
python3 -m scripts.smoke_mcp --day 2026-10-30 --event "$event"
```

## Technical questions

**What is the project’s contribution?** It makes each match inspectable at the calendar, candidate, stop, and source-record levels. The benchmark compares a stronger ranker with two direct time baselines on the same held-out query cohort. [Research](RESEARCH.md) · [Benchmark](benchmark/RESULTS.md)

**How does matching work?** The active schedule comes from the archived feed and service calendar for that date. Candidate retrieval searches nearby scheduled times at the observed anchor stop. Ordered alignment checks sequence consistency before ranking using temporal residuals and overlap. Sparse evidence, large residuals and close competitors can cause deferral. [Schedule](transit_reconcile/schedule.py) · [Matching](transit_reconcile/match.py)

**How did you prevent leakage?** Hold out entire dates. Strip the archived trip ID from masked queries and keep provider-derived direction, sequence, scheduled times, and weak assignment fingerprints out of scoring. The original trip ID is a reference only when it exists in that day's pinned archive. The task assumes LAMP already grouped observations, and dates can share schedule versions. [Audit cross-check](benchmark/crosscheck.py) · [Evaluation limits](AUDIT.md)

**What does the policy actually achieve?** It recovered 902 of 1,121 issued matches, or 80.5% precision at 88.5% coverage on the test cohort. Among issued cases, the weakest test day was 111/239 correct. The 90% development target was missed. Natural disagreements compare against an inferred provider assignment with no adjudicated truth. [Policy and results](benchmark/RESULTS.md)

**Where does it fail and how would you debug it?** First check whether the reference entered the candidate pool. A bad anchor can exclude it before alignment. If it was included, inspect the matched pairs, skipped stops, residual, and margin. Reproduce a failure using the pinned day and validate any new change on other dates. [Failure cases](benchmark/RESULTS.md#inspect-real-cases) · [Workbench guide](WALKTHROUGH.md)

**Why DuckDB and MCP?** DuckDB gives the local archive a compact analytical store and lets ingestion project only the needed fields. MCP lets an external client call the same decision path and inspect evidence without giving it direct database access. A host can use the returned evidence as retrieval context. [Architecture](ARCHITECTURE.md) · [MCP adapter](transit_reconcile/mcp_server.py)

**What would production require?** Independently labeled unmatched groups, tests across additional lines and service periods, freshness checks, monitored ingestion, access controls, and concurrent load tests. A live matching service would also need an explicit review workflow and automated regression checks by route and time. The current free Pages demo serves archived outputs, and arbitrary queries run locally. [Audit](AUDIT.md) · [Deployment](DEPLOYMENT.md)
