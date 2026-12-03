# Transit Reconcile résumé bullets

**Recommended for data engineering and information retrieval applications.** This version leads with versioned data and a measured improvement on a clearly defined retrieval task.

## Data engineering and information retrieval

- Built a DuckDB pipeline that joined 32,592 archived MBTA Blue Line movement observations with three versions of GTFS schedules across eight service dates, preserving source checksums and record locators.
- Recovered 949 of 1,264 issued trip IDs on four held-out masked-ID service dates, compared with 409 for nearest-time matching, using ordered stop alignment on the same candidate pool.

## Software and systems engineering

- Built a version-aware transit reconciliation engine with staged DuckDB catalog publication, service-day time normalization, and a local CLI and MCP interface for inspecting ranked trip candidates.
- Added strict type validation and sanitized storage errors to the MCP server, with official-client integration tests for discovery, trip evidence, and invalid requests.

## AI infrastructure and evaluation

- Exposed source-linked trip evidence and paginated ambiguous cases through two read-only MCP tools, returning per-stop timing residuals and deferral reasons for human review.
- Evaluated a selective reconciliation policy against masked archived IDs. The policy issued candidates for 1,121 of 1,267 held-out groups and recovered the reference ID on 902 issued cases, with precision varying by service date.

All recovery metrics describe masked archive-ID recovery. Naturally unmatched trip groups have no independently verified labels. [Benchmark](benchmark/RESULTS.md) · [Audit](AUDIT.md) · [Portfolio evidence](docs/PORTFOLIO.md)
