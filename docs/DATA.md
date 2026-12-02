# Data and field lineage

Data provided by MassDOT and the MBTA. Transit Reconcile is an independent portfolio project. The project fetches official archives for local use and publishes measured aggregates and selected evidence, with attribution. The dataset lock records bytes, SHA-256, date range, schedule version and source URL per object. [MBTA Developers](https://www.mbta.com/developers) · [MassDOT developer license](https://github.com/mbta/gtfs-documentation/blob/master/developers-license-agreement.pdf) · [Source lock](../transit_reconcile/dataset.json)

## Cohort and provenance

The cohort uses native `route_id = Blue` from eight LAMP subway performance files and the three corresponding MBTA archived GTFS ZIPs. The route field scopes the study. The matcher considers both directions and never uses provider direction. Archived GTFS date ranges select the period and calendar exceptions activate the correct service IDs. MBTA may correct the historical archive, so this is a comparison to the published corrected schedule, with no claim that each file is exactly what riders saw on that date. [LAMP download index](https://performancedata.mbta.com/) · [MBTA GTFS archive details](https://github.com/mbta/gtfs-documentation/blob/master/reference/gtfs-archive.md)

| Split | Whole service dates |
| --- | --- |
| Development | 2026-10-29, 2026-10-31, 2026-11-05, 2026-11-07 |
| Test | 2026-10-30, 2026-11-01, 2026-11-06, 2026-11-08 |

Stop time records store the original CSV record number, with the header as record 1, and the source ZIP digest. Observation evidence preserves the zero-based physical Parquet row index and partition digest. Service times follow GTFS elapsed time measured from noon minus 12 hours in America/New_York; a service day can continue past 24:00. [GTFS schedule reference](https://gtfs.org/documentation/schedule/reference/)

## Features and references

| Source field | Use |
| --- | --- |
| `move_timestamp` | Earliest archived GTFS-RT incoming or in-transit vehicle-position status for the stop. Acts as an approach-time proxy. |
| `stop_id` | Exported stop ID on LAMP's trip and parent-station event. LAMP can update it from a stopped-at vehicle position, which may be a different packet from the approach timestamp. Sequencing uses observed approach timestamps. |
| `service_date`, `route_id` | Day partition and scope. Scope and grouping are provided by the archive, so this cannot evaluate route discovery or grouping raw vehicle packets. |
| `trip_id` | Groups source stop rows within a service day. The reconciliation inputs for masked recovery retain only timestamps and stop IDs; reference IDs are read separately. |
| `stop_timestamp` | Excluded. LAMP coalesces a vehicle-position stopped timestamp with a trip-update arrival estimate. |
| `scheduled_*` | Excluded from prediction. A weak offline reference can reconstruct a unique archived schedule assignment from these aligned stop times. Direct `static_trip_id_guess` and exact flags are absent from these daily files. |
| Remaining fields | Excluded, including `start_time`, direction, provider sequence, inferred station IDs, vehicle IDs, headways, travel and dwell time. |

Reading the LAMP SQL confirms the daily export selects original event stop and move fields and joins scheduled fields through the provider guess. Its cohort already reflects provider grouping, revenue filtering and versions. A retained vehicle-position approach timestamp is a historical signal, not ground truth for an arrival or cancellation. [Pinned LAMP export](https://github.com/mbta/lamp/blob/d9d461d84f94516d48526053e248081b9fe16a80/src/lamp_py/performance_manager/flat_file.py#L264-L332) · [Pinned event update](https://github.com/mbta/lamp/blob/d9d461d84f94516d48526053e248081b9fe16a80/src/lamp_py/performance_manager/l0_gtfs_rt_events.py#L336-L405)
