import json
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb

from .schedule import read_schedule
from .sources import canonical_path, document_hash, source_objects, verify

SCHEMA = """
CREATE TABLE metadata(snapshot VARCHAR PRIMARY KEY, manifest JSON NOT NULL);
CREATE TABLE day(day VARCHAR PRIMARY KEY, partition VARCHAR NOT NULL, schedule_digest VARCHAR NOT NULL,
                observation_digest VARCHAR NOT NULL);
CREATE TABLE trip(day VARCHAR NOT NULL, trip_id VARCHAR NOT NULL, direction INTEGER NOT NULL,
                 departure BIGINT NOT NULL, source_digest VARCHAR NOT NULL, source_row INTEGER NOT NULL,
                 PRIMARY KEY(day, trip_id));
CREATE TABLE stop(day VARCHAR NOT NULL, trip_id VARCHAR NOT NULL, sequence INTEGER NOT NULL,
                 stop_id VARCHAR NOT NULL, arrival BIGINT NOT NULL, departure BIGINT NOT NULL,
                 source_row INTEGER NOT NULL, PRIMARY KEY(day, trip_id, sequence));
CREATE TABLE observation(day VARCHAR NOT NULL, event_key VARCHAR NOT NULL, stop_id VARCHAR NOT NULL,
                        epoch BIGINT NOT NULL, source_row BIGINT NOT NULL, PRIMARY KEY(day, source_row));
CREATE TABLE offline_reference(day VARCHAR NOT NULL, event_key VARCHAR NOT NULL, reported_trip_id VARCHAR NOT NULL,
                              stop_id VARCHAR, scheduled_arrival INTEGER, scheduled_departure INTEGER,
                              source_row BIGINT NOT NULL, PRIMARY KEY(day, source_row));
CREATE INDEX observation_event ON observation(day,event_key);
CREATE INDEX stop_lookup ON stop(day,stop_id,arrival);
"""


def connect(path, read_only=True):
    return duckdb.connect(str(path), read_only=read_only, config={"threads": 1})


def snapshot_id(manifest):
    return document_hash({"dataset": manifest, "projection": 1})


def metadata(connection):
    row = connection.execute("SELECT snapshot, manifest FROM metadata").fetchone()
    if row is None:
        raise ValueError("Catalog has no manifest.")
    snapshot, raw = row
    manifest = json.loads(raw)
    if snapshot != snapshot_id(manifest):
        raise ValueError("Catalog manifest changed.")
    return snapshot, manifest


def build(path, cache, manifest):
    for spec in source_objects(manifest):
        verify(canonical_path(cache, spec), spec)
    path.parent.mkdir(mode=0o700, exist_ok=True, parents=True)
    with TemporaryDirectory(dir=path.parent) as directory:
        staged = Path(directory) / "catalog.duckdb"
        with connect(staged, read_only=False) as connection:
            connection.execute("BEGIN TRANSACTION")
            connection.execute(SCHEMA)
            connection.execute("INSERT INTO metadata VALUES (?, ?)", [snapshot_id(manifest), json.dumps(manifest)])
            for key, spec in manifest["schedules"].items():
                days = [item["date"] for item in manifest["days"] if item["schedule"] == key]
                schedule = list(read_schedule(canonical_path(cache, spec), spec, days, manifest["route"]))
                connection.executemany("INSERT INTO trip VALUES (?, ?, ?, ?, ?, ?)", [trip for trip, _ in schedule])
                connection.executemany("INSERT INTO stop VALUES (?, ?, ?, ?, ?, ?, ?)",
                                       [row for _, stops in schedule for row in stops])
            for item in manifest["days"]:
                load_observations(connection, cache, item, manifest)
            connection.execute("COMMIT")
            connection.execute("CHECKPOINT")
        staged.chmod(0o600)
        staged.replace(path)
    return snapshot_id(manifest)


def load_observations(connection, cache, item, manifest):
    day, spec = item["date"], item["observation"]
    source = canonical_path(cache, spec)
    schedule_digest = manifest["schedules"][item["schedule"]]["sha256"]
    connection.execute("INSERT INTO day VALUES (?, ?, ?, ?)", [day, item["split"], schedule_digest, spec["sha256"]])
    if connection.execute("SELECT count(*) FROM read_parquet(?) WHERE service_date IS DISTINCT FROM ?",
                          [str(source), int(day.replace("-", ""))]).fetchone()[0]:
        raise ValueError("Observation file contains a different service date.")
    connection.execute(
        """CREATE TEMP TABLE staged_events AS
           SELECT ? AS day, sha256(? || ':' || trip_id) AS event_key, trip_id, stop_id,
                  move_timestamp, scheduled_arrival_time, scheduled_departure_time, file_row_number
           FROM read_parquet(?, file_row_number=true)
           WHERE route_id = ? AND trip_id IS NOT NULL AND trip_id <> ''
           """, [day, day, str(source), manifest["route"]])
    connection.execute("INSERT INTO offline_reference SELECT day,event_key,trip_id,stop_id,"
                       "scheduled_arrival_time,scheduled_departure_time,file_row_number FROM staged_events")
    connection.execute("INSERT INTO observation SELECT day,event_key,stop_id,move_timestamp,file_row_number "
                       "FROM staged_events WHERE stop_id IS NOT NULL AND stop_id <> '' AND move_timestamp > 0")
    connection.execute("DROP TABLE staged_events")


def summary(connection):
    snapshot, manifest = metadata(connection)
    rows = connection.execute(
        """SELECT day.day, partition, (SELECT count(*) FROM trip WHERE trip.day=day.day),
                   (SELECT count(*) FROM observation WHERE observation.day=day.day),
                   (SELECT count(DISTINCT event_key) FROM offline_reference WHERE offline_reference.day=day.day)
           FROM day ORDER BY day.day"""
    ).fetchall()
    return {"snapshot": snapshot, "route": manifest["route"], "days": [
        dict(zip(("date", "split", "scheduled_trips", "observed_move_rows", "reported_trip_groups"), row, strict=True))
        for row in rows
    ]}
