import re

from .match import explain_day, explain_group, load_observations, load_schedule, validate_day, validate_key
from .storage import connect, metadata


def pinned(connection, expected):
    instance, manifest = metadata(connection)
    if expected is not None and expected != instance:
        raise ValueError("Snapshot differs from this catalog.")
    return instance, manifest


def explain_trip(path, day, event_key, snapshot=None, masked=False):
    validate_day(day)
    validate_key(event_key)
    if type(masked) is not bool:
        raise ValueError("Masked mode must be a boolean.")
    with connect(path) as connection:
        instance, manifest = pinned(connection, snapshot)
        detail = explain_day(connection, day, event_key, load_schedule(connection, day), masked)
        assets = [item["observation"] for item in manifest["days"]] + list(manifest["schedules"].values())
        urls = {item["sha256"]: item["url"] for item in assets}
    for evidence in [detail["observation_source"], detail["exact_source"],
                     *(entry["source"] for entry in detail["candidates"])]:
        if evidence:
            evidence["url"] = urls[evidence["sha256"]]
    detail["snapshot"] = instance
    return detail


def list_ambiguous(path, day, limit=10, cursor=None, snapshot=None):
    validate_day(day)
    if type(limit) is not int or not 1 <= limit <= 20:
        raise ValueError("Limit must be an integer from 1 to 20.")
    with connect(path) as connection:
        instance, _ = pinned(connection, snapshot)
        last = ""
        if cursor is not None:
            if not isinstance(cursor, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}:[0-9a-f]{64}:[0-9a-f]{64}", cursor):
                raise ValueError("Invalid page cursor.")
            cursor_day, cursor_snapshot, last = cursor.split(":")
            if day != cursor_day or instance != cursor_snapshot:
                raise ValueError("Page cursor belongs to a different date or snapshot.")
        selected = connection.execute("SELECT observation_digest FROM day WHERE day=?", [day]).fetchone()
        if selected is None:
            raise ValueError("Service date is outside this catalog.")
        references = connection.execute(
            """SELECT DISTINCT event_key,reported_trip_id FROM offline_reference
               WHERE day=? AND event_key>? ORDER BY event_key""", [day, last]
        ).fetchall()
        schedule = load_schedule(connection, day)
        observations = load_observations(connection, day)
        results, visited = [], 0
        for key, reported in references:
            visited += 1
            if reported in schedule.trips:
                continue
            detail = explain_group(day, key, selected[0], schedule, observations.get(key, ()), None)
            if detail["status"] != "candidate":
                results.append({key: detail[key] for key in ("event_key", "status", "candidate_count", "observation_count")})
                if len(results) == limit:
                    break
    next_cursor = f"{day}:{instance}:{references[visited - 1][0]}" if visited < len(references) else None
    return {"snapshot": instance, "date": day, "route": "Blue", "events": results, "next_cursor": next_cursor}
