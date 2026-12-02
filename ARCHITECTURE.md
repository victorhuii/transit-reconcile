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

Use whole service dates for development and test. Compare on identical candidate sets where applicable, report precision at coverage and distinguish the masked recovery task from natural unexplained cases. Start with local Python, DuckDB and stdio MCP. For public deployment use recorded allowlisted evidence on Cloudflare Pages, with no remote data or query service required.
