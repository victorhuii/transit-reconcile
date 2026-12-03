# Transit Reconcile

Match archived MBTA Blue Line observations to the schedule in effect on each service date. A candidate comes with competing trips, stop-by-stop timing differences, and the original source records. The engine defers when stop evidence is sparse, timings are far apart, or two candidates score too closely.

**[Open the recorded demo](https://transit-reconcile.pages.dev/)** · [Trace a real trip](WALKTHROUGH.md) · [Benchmark](benchmark/RESULTS.md) · [Portfolio evidence](docs/PORTFOLIO.md)

[![Transit Reconcile with ranked candidates, an observed stop sequence, and a chart of timing differences](docs/screenshots/desktop.png)](https://transit-reconcile.pages.dev/)

The browser demo replays four archived queries, including a recovered ID, an incorrect provisional match, and a naturally unresolved trip. Run the local CLI or MCP server to query other events from the eight captured dates. [Mobile capture](docs/screenshots/mobile.png) · [Deployment](DEPLOYMENT.md)

## Results on four held-out service dates

| Method | Correct / issued | Precision | Coverage |
| --- | ---: | ---: | ---: |
| Nearest schedule at the observed stop | 409 / 1,264 | 32.4% | 99.8% |
| Ordered stop alignment | 949 / 1,264 | 75.1% | 99.8% |
| Ordered alignment with deferral | 902 / 1,121 | 80.5% | 88.5% |

Coverage uses all 1,267 eligible groups. The benchmark hides the original trip ID during ranking and compares predictions with that ID afterward. Eligible groups already have an archived ID present in the active GTFS schedule. The 90% development precision target was missed, and the weakest held-out date scored 111/239 (46.4%) among issued candidates with deferral.

Naturally unmatched groups have no verified assignment. The 81 provisional suggestions in that cohort disagreed with their reconstructed provider fingerprints, which are weak comparisons. Results cover one line and eight dates, using upstream groupings of historical observations. [Method and failure cases](benchmark/RESULTS.md) · [Independent reproduction](AUDIT.md)

## How it works

1. **Pin inputs.** Validate historical GTFS ZIPs and LAMP Parquet files by hash, apply the correct service calendars, and build a replacement DuckDB catalog before publishing it locally.
2. **Retrieve candidates.** Find scheduled arrivals within 20 minutes of the first observed stop across both directions from a sorted per-stop index.
3. **Align stops.** Use dynamic programming to pair stops in order. Rank by the mean absolute timing residual plus a penalty for unmatched observations.
4. **Return evidence.** Share one read-only query path between the CLI and MCP. Each result includes the catalog snapshot, residuals and source record locators.

DuckDB reads the provider's Parquet directly. The Python ranker makes scoring inspectable and runs on a small local dataset. Static Pages hosting publishes only selected records and aggregate results. [Architecture and design choices](ARCHITECTURE.md)

## Run locally

Use Python 3.11+ from the repository root.

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install '.[mcp]'
python3 -m transit_reconcile fetch
python3 -m transit_reconcile build
python3 -m transit_reconcile status
python3 -m unittest discover -s tests -v
```

Use the [walkthrough](WALKTHROUGH.md) to run a recorded query and verify its source rows. The [deployment guide](DEPLOYMENT.md) includes an MCP client configuration and clean wheel install. Source archives and the catalog stay local. Fetch requires the published bytes to match the pinned manifest.

Data provided by MassDOT and the MBTA. [Source files, field lineage and developer terms](docs/DATA.md) · [Research](RESEARCH.md) · [Roadmap](ROADMAP.md)
