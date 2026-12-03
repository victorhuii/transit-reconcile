# Transit Reconcile

Transit analysts have to decide which scheduled trip fits a set of observed stops before measuring service performance. Transit Reconcile compares archived MBTA Blue Line observations with versioned schedules and shows the stop-by-stop evidence behind each provisional match or deferral.

**Python · DuckDB · GTFS · MCP · Cloudflare Pages**

[Recorded demo](https://transit-reconcile.pages.dev/) · [GitHub](https://github.com/victorhuii/transit-reconcile) · [Architecture](../ARCHITECTURE.md) · [Walkthrough](../WALKTHROUGH.md)

![The Transit Reconcile desktop demo with aligned stop timing and candidate alternatives](screenshots/desktop.png)

## Implementation contributions

- Built a hash-pinned ingestion pipeline covering eight service dates and 32,592 projected approach observations. The catalog retains the historical schedule version and source record locators.
- Implemented a bounded per-stop candidate search, monotone dynamic-programming alignment and explicit deferral for weak or conflicting timing evidence.
- Designed a held-out masked-ID benchmark and compared sequence alignment with nearest-time baselines on the same candidate pool.
- Exposed a read-only CLI and MCP service, and published a recorded browser review covering a recovery, a wrong candidate and two deferrals.

## Measured evidence

On four held-out dates, ordered alignment issued 1,264 candidates and recovered the original archive ID 949 times (75.1%). The nearest same-stop baseline recovered 409 on the same queries (32.4%). With deferral, 902 of 1,121 issued candidates were correct (80.5%), at 88.5% coverage over 1,267 eligible groups. The weakest held-out date had 111 of 239 correct issued candidates. Development precision missed the 90% target. The naturally unmatched groups have no verified assignments, and the archive already groups the observations. [Benchmark and limits](../benchmark/RESULTS.md) · [Independent reproduction](../AUDIT.md)

[Mobile capture](screenshots/mobile.png) · [Deployment verification](../DEPLOYMENT.md)

Data provided by MassDOT and the MBTA. [Terms and attribution](DATA.md)

[Résumé variants](../RESUME.md) · [Interview guide](../INTERVIEW.md)
