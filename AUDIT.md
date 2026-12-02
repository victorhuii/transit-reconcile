# Transit Reconcile engineering audit

**79/100.** Ordered stop alignment materially improves recovery of masked archive IDs on the tested Blue Line days. It remains a review aid. Its development precision stayed below target, performance varied substantially by day, and naturally unmatched groups have no verified trip assignment.

The review began from the Phase 5 implementation at `15903f7`. The score reflects the project's code, tests, benchmark and deployment evidence. Public review and tool-design guidance informed the criteria. The score is an engineering assessment. [Google code review guidance](https://google.github.io/eng-practices/review/reviewer/looking-for.html) · [Anthropic on tool design](https://www.anthropic.com/research/building-effective-agents)

| Dimension | Score | Evidence and limits |
| --- | ---: | --- |
| Technical engineering depth | 16/20 | Version-aware GTFS ingestion, time normalization, monotone alignment, policy deferral and traceable MCP results form a complete pipeline. |
| Originality and differentiation | 11/15 | Source-level reconciliation and an explicit masked-ID benchmark give the workflow a clear focus. Schedule alignment and timing residuals are established techniques. |
| Real-world industry relevance | 14/15 | Historical MBTA schedules and movement events support a real service review task. Operator adoption and operational impact remain unmeasured. |
| Alignment with SWE and AI infrastructure roles | 12/15 | The project demonstrates data contracts, bounded search, typed tool interfaces and reproducibility. It has no model-quality or remote service evaluation. |
| Evaluation rigor and reproducibility | 8/10 | Fixed date split and shared pools support fair baseline comparisons. Independent source and solver checks matched. The cohort and proxy labels limit generalization. |
| Systems design and scalability | 6/10 | DuckDB ingestion uses staged publication, and per-stop candidate lookup bounds a small local workload. There is no multi-line, concurrent-service or long-term refresh study. |
| Code quality and maintainability | 8/10 | Small modules separate acquisition, serving and measurement. Regression tests now cover SDK input and storage failures. Transitive dependencies remain unlocked. |
| Demonstration and presentation | 4/5 | Published cases show a recovery, a wrong suggestion and ambiguity with source row locators. Live arbitrary queries require the local installation. |

## Findings and fixes

| Severity | Reproduced behavior | Resolution |
| --- | --- | --- |
| Medium | The official client could send a Boolean or a string as a page limit, or an integer as the masking flag. SDK coercion converted these to valid service inputs. | Explicit SDK validators preserve the same types accepted by the service. All three malformed requests now return tool errors. A genuine Boolean masked request still works and suppresses the exact ID. |
| Low | Opening an absent catalog through the SDK could expose an absolute local path in the response. | Tool calls and resource reads use a stable catalog error for DuckDB failures. The authorized local CLI retains diagnostic detail. |
| Medium · accuracy boundary | The development grid never reached 90% precision. Among test dates the provisional policy ranged from 111/239 correct to 253/264 correct among issued candidates. | All inferred candidates remain provisional. A missed anchor can exclude the reference even before scoring. Report per-day counts and keep the target and test results separate. |
| Medium · reference boundary | Weak schedule fingerprints were available for 97 of 152 naturally unmatched groups. The 81 provisional matches with a weak fingerprint all differed, and only one of those fingerprint IDs was in the candidate pool. | Treat the comparison as disagreement between different evidence paths. The archive provides no adjudicated truth for these cases. Missing observations cannot prove cancellation. |
| Low · source lineage | LAMP can update the aggregate stop ID with a later stopped-at vehicle position. A row's move timestamp and stop ID are provider-curated fields and may come from different position packets. | Document the row granularity alongside the exclusion of fallback arrival estimates, schedule-derived fields, provider direction and provider sequence. |

The 11 original tests passed before changes. Two additional tests reproduced the transport issues before the fix and passed afterward. All **13 tests** passed with the optional SDK installed. The tests exercise the actual stdio client, including invalid input, a successful masked call and sanitized storage failures in both tools and resources. [Regression tests](tests/test_mcp.py) · [MCP service](transit_reconcile/mcp_server.py) · [Field lineage](docs/DATA.md)

## Independent reproduction

The cross-check verified all **11 pinned files** (78,066,330 bytes). It independently parsed the versioned GTFS ZIPs, applied the calendars and exceptions, rebuilt the GTFS noon-minus-12-hour clock and checked trip and stop locators. It compared **2,932 scheduled trip/day rows, 35,128 scheduled stop rows, 32,592 approach observations and 32,693 offline reference rows** against the catalog. GTFS elapsed time handles the November fall transition and permits service after midnight. [GTFS time reference](https://gtfs.org/documentation/schedule/reference/) · [Independent check](benchmark/crosscheck.py) · [Checked totals](docs/audit/crosscheck.json)

The independent scorer used a per-stop window scan and a memoized suffix solver. It passed only exported stop IDs and approach times to the solver and used the archived ID for comparison afterward. The ordinary benchmark regenerated the committed development policy byte for byte and all held-out non-timing values matched, including weak agreement and deferral reasons. The protocol was committed before the published test results. [Protocol commit](https://github.com/victorhuii/transit-reconcile/commit/6614aef) · [Benchmark rerun](docs/audit/reproduced-results.json)

| Metric | Independently reproduced |
| --- | ---: |
| Held-out service dates | 4 |
| Eligible masked groups | 1,267 |
| Reference in the candidate pool | 1,131 |
| Nearest same-stop and nearest origin, each | 409/1,264 |
| Ordered alignment before deferral | 949/1,264 |
| Provisional policy | 902/1,121 correct · 1,121/1,267 coverage |

The masked benchmark is conditional on LAMP already grouping the vehicle records and the source ID being present in the corrected historical GTFS. Scheduled fingerprints are built offline and do not enter candidate selection. No result establishes the physical trip's identity. Development and test use disjoint whole service dates but can share schedule versions.

The rerun reported **0.688 ms** per-group p95 after the day schedule loaded, **0.751 s** in-process wall time and **106.9 MB** peak RSS on arm64 macOS, compared with the original **0.714 ms**, **0.829 s** and **116.1 MB**. The ranker was unchanged. These differences reflect repeat-run variability. Measurement excludes data acquisition, MCP startup and hosted latency.

## Release verification and remaining limits

The official SDK negotiated MCP protocol `2025-11-25` and verified discovery, both tools, evidence resource parity and invalid input against the desktop catalog. The SDK emitted a Pydantic settings warning during initialization. It did not block the verified calls. All four recorded cases reproduced exactly except for elapsed time. All five public assets matched the checkout byte for byte. HTTPS returned the expected content security policy and content type safeguards. The audit fixes affect the local tool server and preserve the delivered ranking and browser assets. [Public walkthrough](https://transit-reconcile.pages.dev/) · [Deploy and install](DEPLOYMENT.md)

The catalog directory is a local trust boundary. Import checks source hashes and stages a complete rebuild. Read calls verify the manifest digest. The audit independently checks projected rows against originals. A party with write access to the local catalog can change its contents. The project has no remote query endpoint or managed credentials.

The next evaluation should sample additional service periods and lines, then independently adjudicate some genuinely ambiguous groups. Raw vehicle-message grouping, direct operator confirmation, archived schedule differences across providers, and remote load remain untested. There is no automatic transit decision or live service guarantee.

## Reproduce

Run after the documented setup and source fetch.

```sh
python3 -m benchmark.crosscheck --output artifacts/audit-crosscheck.json
cmp docs/audit/crosscheck.json artifacts/audit-crosscheck.json
python3 -m benchmark.evaluate train --output artifacts/audit-policy.json
cmp benchmark/policy.json artifacts/audit-policy.json
python3 -m benchmark.evaluate test --output artifacts/audit-results.json
python3 -m unittest discover -s tests -v
node --check demo/app.js
```
