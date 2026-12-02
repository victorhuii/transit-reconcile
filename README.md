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

[Data and field lineage](docs/DATA.md) · [Research](RESEARCH.md) · [Architecture](ARCHITECTURE.md) · [Roadmap](ROADMAP.md)
