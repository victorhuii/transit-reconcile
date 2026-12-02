import csv
from collections import defaultdict
from datetime import date, datetime
from io import TextIOWrapper
from zipfile import ZipFile
from zoneinfo import ZoneInfo

EASTERN = ZoneInfo("America/New_York")
WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def service_start(day):
    noon = datetime.combine(date.fromisoformat(day), datetime.min.time().replace(hour=12), EASTERN)
    return int(noon.timestamp()) - 43200


def gtfs_seconds(value):
    hour, minute, second = map(int, value.split(":"))
    if not (0 <= hour < 72 and 0 <= minute < 60 and 0 <= second < 60):
        raise ValueError(f"Invalid GTFS time: {value}")
    return hour * 3600 + minute * 60 + second


def archive_rows(archive, name):
    metadata = archive.getinfo(name)
    if metadata.file_size > 210 * 1024 * 1024:
        raise ValueError("Archive member exceeds the decompression limit.")
    with TextIOWrapper(archive.open(metadata), encoding="utf-8-sig", newline="") as stream:
        yield from enumerate(csv.DictReader(stream), start=2)


def active_services(day, calendar, exceptions):
    raw_day = day.replace("-", "")
    weekday = WEEKDAYS[date.fromisoformat(day).weekday()]
    active = {row["service_id"] for _, row in calendar
              if row["start_date"] <= raw_day <= row["end_date"] and row[weekday] == "1"}
    changes = {}
    for _, row in exceptions:
        if row["date"] != raw_day:
            continue
        service, change = row["service_id"], row["exception_type"]
        if change not in ("1", "2") or (service in changes and changes[service] != change):
            raise ValueError("Conflicting or unsupported GTFS calendar exception.")
        changes[service] = change
    return (active - {key for key, value in changes.items() if value == "2"}) | {
        key for key, value in changes.items() if value == "1"
    }


def read_schedule(path, spec, days, route):
    with ZipFile(path) as archive:
        info = list(archive_rows(archive, "feed_info.txt"))
        if len(info) != 1:
            raise ValueError("Expected one GTFS feed metadata record.")
        info = info[0][1]
        if (info["feed_version"], info["feed_start_date"], info["feed_end_date"]) != (
                spec["feed_version"], spec["start"], spec["end"]):
            raise ValueError("GTFS archive version does not match the pinned manifest.")
        calendar = list(archive_rows(archive, "calendar.txt"))
        exceptions = list(archive_rows(archive, "calendar_dates.txt"))
        trips = {}
        for offset, row in archive_rows(archive, "trips.txt"):
            if row["route_id"] != route:
                continue
            trip_id = row["trip_id"]
            if trip_id in trips or row["direction_id"] not in ("0", "1"):
                raise ValueError("Invalid route trip metadata.")
            trips[trip_id] = (row["service_id"], int(row["direction_id"]), offset)

        stops = defaultdict(list)
        for offset, row in archive_rows(archive, "stop_times.txt"):
            trip_id = row["trip_id"]
            if trip_id not in trips:
                continue
            stops[trip_id].append((int(row["stop_sequence"]), row["stop_id"], gtfs_seconds(row["arrival_time"]),
                                   gtfs_seconds(row["departure_time"]), offset))

    for trip in trips:
        stops[trip].sort()
        sequence = stops[trip]
        if not sequence or len({stop[0] for stop in sequence}) != len(sequence):
            raise ValueError("Missing or duplicated scheduled stop sequence.")
        if any(stop[2] > stop[3] for stop in sequence) or any(
                previous[3] > current[2] for previous, current in zip(sequence, sequence[1:])):
            raise ValueError("Scheduled stop times are out of order.")

    for day in days:
        if not spec["start"] <= day.replace("-", "") <= spec["end"]:
            raise ValueError("Service day falls outside pinned feed range.")
        epoch = service_start(day)
        active = active_services(day, calendar, exceptions)
        for trip_id, (service, direction, trip_offset) in sorted(trips.items()):
            if service in active:
                yield (day, trip_id, direction, epoch + stops[trip_id][0][3], spec["sha256"], trip_offset), [
                    (day, trip_id, sequence, stop, epoch + arrival, epoch + departure, row)
                    for sequence, stop, arrival, departure, row in stops[trip_id]
                ]
