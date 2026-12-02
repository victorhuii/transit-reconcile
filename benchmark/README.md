# Day-held-out benchmark

The eight-day split is fixed in the dataset lock. The four development dates choose an ambiguity policy before any held-out outcome is opened. The predeclared grid tries residual caps of 120, 180, 240 or 360 seconds and margins of 0, 15, 35, 60, 90, 120 or 180 seconds. Require at least 100 issued candidates and 90% precision on development, maximizing coverage under that requirement. The frozen policy records every operating point. No point met the target. The default 240/35 exploratory point is reported as a diagnostic and remains a provisional ranking cue.

An eligible masked query has a native trip ID present in its active archived schedule. The scorer sees only the event stop IDs and approach timestamps. The ID appears only in the evaluation reference. Trips with no usable approach observations remain in the denominator. Direction, provider times and provider-built sequence remain excluded. Compare the exact-ID-only method after masking, nearest origin departure within the common candidate pool, nearest scheduled time at the same anchor stop, and ordered stop alignment. All methods use the same active schedule and time-window candidate pool where applicable. The shared-issued subset compares exact same queries accepted by the heuristic. It controls the denominator, but subset selection can favor the heuristic and is not global accuracy. [Input field lineage](../docs/DATA.md)

Natural cases are original IDs absent from the pinned schedule, including but not restricted to ADDED-prefixed IDs. The daily export has no direct provider guess. An offline fingerprint intersecting schedule choices that exactly reproduce at least two distinct exported stop-time tuples gives a weak comparison when only one trip is compatible. Agreement measures agreement with that inferred archive assignment and does not establish the correct trip. Excluded rows and ambiguous fingerprints are counted. A missing scheduled event does not establish cancellation.

```sh
python3 -m benchmark.evaluate train --output artifacts/rebuilt-policy.json
cmp benchmark/policy.json artifacts/rebuilt-policy.json
python3 -m benchmark.evaluate test --output artifacts/rebuilt-results.json
```

Measure per-case ranking time with the day's loaded schedules in memory, and per-day wall time including loading, ranking and weak comparison. Record process peak RSS separately. Elapsed values vary and are not deterministic.
