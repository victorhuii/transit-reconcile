# Blue Line held-out recovery results

Transit Reconcile queried **1,267 masked trip groups across four held-out service dates**. Each reference is the original archived GTFS-RT trip ID when it exists in that day's pinned archived schedule. Agreement measures recovery of the source ID on these rows.

| Method | Correct | Issued | Precision | Coverage |
| --- | ---: | ---: | ---: | ---: |
| Exact ID only, masked | 0 | 0 | Undefined | 0.0% |
| Nearest scheduled origin departure | 409 | 1,264 | 32.4% | 99.8% |
| Nearest scheduled time at the same stop | 409 | 1,264 | 32.4% | 99.8% |
| Ordered alignment without deferral | 949 | 1,264 | 75.1% | 99.8% |
| Ordered alignment with exploratory deferral | 902 | 1,121 | 80.5% | 88.5% |

The nearest methods produced equal aggregate counts on this cohort. On the same 1,121 queries issued by the exploratory policy, both nearest baselines recovered 363 IDs. The candidate pool included the reference on 1,131 of 1,267 queries. An unmasked exact lookup would recover all 1,267 by cohort definition. The exploratory policy is the existing 240-second residual cap and 35-second margin. No point in the declared grid reached the development target of 90% precision. The best measured development precision was 69.1% on 606 issued candidates out of 1,363 eligible queries, so these are provisional review candidates. [Locked policy](policy.json) · [Raw aggregate results](results.json)

| Date | Eligible | Candidates issued | Correct among issued |
| --- | ---: | ---: | ---: |
| 2026-10-30 | 302 | 239 | 111 |
| 2026-11-01 | 280 | 264 | 253 |
| 2026-11-06 | 395 | 338 | 270 |
| 2026-11-08 | 290 | 280 | 268 |

The weakest day, October 30, was **46.4%** correct among issued candidates. The strongest two dates were about **95.8%** and **95.7%**. The spread is evidence against a single precision claim for a future service day. Sparse observations, overlapping service, and scheduled times within one headway of a different trip can mislead the model.

## Natural unmatched groups

Of **152** original IDs absent from the selected schedule on these dates, **151** had the provider's ADDED prefix. The same heuristic produced 81 provisional candidates. It deferred the other 71 due to 30 empty pools, 26 sparse cases, eight close competitor cases, and seven residual failures. A unique provider-schedule fingerprint could be recovered for 97 cases. All 81 provisional candidates had such a fingerprint and differed from it. Only one of those 81 fingerprint IDs was inside the ranker's candidate pool. An archived assignment and a bounded approach-time search evaluate different evidence. These counts measure disagreement with the inferred assignment. They cannot establish which service actually ran. [Fingerprint protocol](README.md)

## Inspect real cases

Take the day and event key from `selected_examples` in [results.json](results.json), then run `python3 -m transit_reconcile explain --day DATE --event KEY`. Add `--masked` to replay the masked experiment.

- **Recovery.** On October 30, nearest at the observed anchor selected trip `78879428`. Alignment across the full stop evidence recovered the archived trip `78879414`.
- **Wrong provisional suggestion.** An October 30 group's reported trip was `78879339`. Nearest selected `78879364` and ordered alignment selected `78879383`. The score threshold and margin let the wrong choice through.
- **Natural ambiguity.** An October 30 group with no original ID in the pinned schedule produced close candidates and was deferred.

## Run conditions

The measured release benchmark used macOS 15.7.3 arm64, Python 3.14.2 and DuckDB 1.4.4. It used one process and the local cached files. Across all 1,419 held-out groups, the per-group ranking p95 was approximately **0.71 ms** after loading a day's schedule. Per-day wall time was **0.13–0.26 s**, including loading and reference comparison. The benchmark took **0.83 s** in total at approximately **116 MB** peak RSS. Timings describe this bounded catalog. They exclude acquisition, MCP startup and any hosted network. The same frozen data reproduced all non-timing results on a second run. [Reproduce](README.md)
