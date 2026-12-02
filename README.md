# Transit Reconcile

Reconcile observed MBTA Blue Line trips against versioned schedules and expose the evidence behind each match or deferral.

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install '.[mcp]'
python3 -m transit_reconcile fetch
python3 -m transit_reconcile build
python3 -m transit_reconcile status
python3 -m unittest discover -s tests -v
```

Data provided by MassDOT and the MBTA. Original Parquet and GTFS files remain in the ignored `data/sources/` directory. Fetch verifies checksums against the eight-day source lock. The published archive may change and the build fails closed on a mismatch.

[Data and field lineage](docs/DATA.md) · [Research](RESEARCH.md) · [Architecture](ARCHITECTURE.md) · [Deployment](DEPLOYMENT.md) · [Roadmap](ROADMAP.md)


## Recorded trip review

Compare four archived cases. Select a candidate to inspect stop order, timing residuals and source rows. [Open the hosted review](https://transit-reconcile.pages.dev/) · [Run locally](demo/README.md) · [Desktop screenshot](docs/screenshots/desktop.png) · [Mobile screenshot](docs/screenshots/mobile.png)

## Inspect trip evidence

```sh
python3 -m transit_reconcile ambiguous --day 2026-10-29 --limit 3
python3 -m transit_reconcile explain --day 2026-10-29 \
  --event d5eab0f5a40d5ba20eca3d5b500c661d83dd275e2d85eca392fbf39dfcfc394d --masked
python3 -m scripts.smoke_mcp --day 2026-10-29 \
  --event d5eab0f5a40d5ba20eca3d5b500c661d83dd275e2d85eca392fbf39dfcfc394d
```

Run `python3 -m transit_reconcile serve` as a stdio subprocess with the built catalog and optional MCP dependencies available. Tool `explain_trip` accepts a date, event key, optional snapshot and masked flag. `list_ambiguous` accepts a date, optional limit, cursor and snapshot. `transit://catalog/manifest` lists available service dates. `transit://snapshot/{snapshot}/day/{day}/trip/{event_key}` returns trip evidence.


## Measured results

On 1,267 masked query groups from four held-out service days, ordered alignment recovered 949 of 1,264 issued IDs. Nearest scheduled time at the same stop recovered 409 of the same 1,264. Development calibration did not achieve the 90% precision target. The release exposes provisional candidates and their evidence for review. [Benchmark report](benchmark/RESULTS.md) · [Reproduce](benchmark/README.md)
