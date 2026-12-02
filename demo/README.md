# Recorded Blue Line trip review

```sh
python3 -m http.server 8000 --bind 127.0.0.1 --directory demo
```

Open http://127.0.0.1:8000 and select one of the four recorded cases. The first shows recovery of an exact held-out ID when the nearest same-stop candidate differs. The next two show a close deferral and a wrong issued candidate. The natural case has no exact reference in the active schedule.

The rank panel shows the three candidates returned by the engine. The nearest baseline is reported separately because it can rank outside those three. Select a candidate to plot each matched approach-time residual in observed order. Open the stop table for the exact timestamps, original Parquet row number and GTFS stop-times record. Times are displayed in America/New_York. The plotted residuals are based on vehicle approach, which is an arrival proxy. Stop names are display-only labels selected from the pinned GTFS archive.

From the repository root with the audited catalog and pinned inputs present, recapture the evidence using the installed CLI.

```sh
python3 -m demo.export
cp benchmark/results.json demo/benchmark.json
```

The exporter validates the selected sample's status and top ID against the benchmark. For masked cases, the held-out reference is attached separately from CLI output. It labels the evaluation comparison without influencing the candidate result. Recorded elapsed time includes a local CLI process launch. Benchmark rank times use the conditions in the benchmark report. The separate natural cohort's schedule fingerprints are weak judgments.

Data provided by MassDOT and the MBTA. The demo publishes a small selection of observed and scheduled timing evidence and measured aggregates. Original files, the DuckDB catalog and local inputs stay outside the public bundle. [Data terms and field lineage](../docs/DATA.md) · [Desktop](../docs/screenshots/desktop.png) · [Mobile](../docs/screenshots/mobile.png)
