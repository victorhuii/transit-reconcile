# Architecture

```mermaid
flowchart LR
 A[Historical MBTA GTFS] --> C[DuckDB service-day partitions]
 B[Archived observations] --> C
 C --> D[Route direction and time candidates]
 D --> E[Observed stop order and timing]
 E --> F[Ranked evidence and deferral]
 F --> G[Local CLI and read-only MCP]
 F --> H[Public recorded walkthrough]
 C --> I[Offline held-out evaluator]
```

Pin input objects by hash and resolve the service schedule in effect on each date. Keep local data, row provenance and provider-derived labels separate from the serving feature allowlist. Treat GTFS times as service-day offsets and normalize in America/New_York, including offsets beyond midnight and daylight-saving transitions.

Start with exact observed IDs when genuinely available. For masked or missing IDs, search bounded departures and score the order and timing of independently observed stops. Keep close alternatives and show an explicit defer reason when evidence is inadequate. Preserve source locators and record decisions without assigning unsupported meaning to absent observations.

Use whole service dates for development and test. Compare on identical candidate sets where applicable, report precision at coverage and distinguish the masked recovery task from natural unexplained cases. Start with local Python, DuckDB and stdio MCP. Cloudflare Pages serves recorded evidence from a fixed asset allowlist. The live CLI and MCP use the local read-only catalog. [Deployment](DEPLOYMENT.md)


## Serving path

The deployed local engine uses eight service dates for the MBTA Blue Line. DuckDB stores a snapshot digest, pinned source receipts, active schedule memberships, and the projected observation allowlist. Raw files and assignment-derived labels stay local. The program builds a replacement catalog beside the previous file and publishes it with an atomic rename after completing the transaction. [Data and field lineage](docs/DATA.md)

The archive provides the route cohort and groups events by native trip ID. Masked ranking takes a day, stop IDs and vehicle-position approach timestamps. It never receives the observed trip ID, provider direction or matched-schedule fields. The predictor searches both directions in a sorted per-stop index, using scheduled arrivals within 20 minutes of the first observation at that stop. A dynamic program builds a one-to-one monotone stop alignment, maximizing matches and minimizing absolute residual for ties. It ranks by mean absolute residual plus a penalty proportional to unmatched observations. Close, sparse and high-residual cases defer.

Known original IDs can resolve to active trips in operational mode. Inferred candidates remain provisional. A result includes the selected snapshot, sorted competitors and row locators. The service never infers cancellations from absent stops. `explain_trip` and `list_ambiguous` share the Python logic with the CLI. They run only over the pinned local catalog. A cursor binds the snapshot, date and last event key. The item resource returns the operational evidence as JSON.

## Recorded review

The exporter executes the local CLI against four fixed cases selected by the benchmark. Evaluation references remain a separate display field. The browser plots actual aligned residuals and exposes both source locators. The benchmark retains its issued-only and coverage denominators. Cases include one wrong suggestion and one genuinely unresolved event. The public build contains projected excerpts and measured aggregates. [Walkthrough](demo/README.md)

## Why these components

| Choice | Trade-off |
| --- | --- |
| Versioned static GTFS and LAMP Parquet | The archives give the evaluator historical inputs and source row locators. LAMP provides the event grouping and some fields can combine different vehicle-position packets. This design cannot test raw packet grouping. |
| DuckDB with local atomic publication | Its native Parquet reader avoids a separate ETL service. A rebuilt catalog activates as a unit. The serving path trusts the local catalog directory and has no remote writer. |
| Per-stop time window plus ordered alignment | The sorted time index bounds the candidate pool. Python dynamic programming handles repeated and skipped stops with inspectable scoring. An incorrect or missing anchor can keep the reference out of the pool. |
| Explicit deferral | A threshold separates review candidates from low-evidence events. No measured development point met the 90% target, so the release keeps every inferred candidate provisional. |
| Local stdio MCP and static Pages demo | The installed SDK carries structured evidence without a network service. The demo gives reviewers a hosted entry point using pinned recordings. Arbitrary queries require the local catalog. |

The evaluation isolates masked-ID recovery on four whole held-out dates. It reports issued-only precision and coverage separately, compares competing methods on the same pool and keeps the natural cohort's weak provider fingerprints outside the ranker. The [benchmark report](benchmark/RESULTS.md) shows per-day performance and failure cases. The [engineering audit](AUDIT.md) independently verifies catalog rows, the scorer and release behavior.

The [worked example](WALKTHROUGH.md) traces one public case from GTFS and Parquet through candidate selection, residual scoring, source provenance and MCP tool responses.
