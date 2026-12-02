import argparse
import json
from pathlib import Path

from .service import explain_trip, list_ambiguous
from .sources import fetch, load_manifest
from .storage import build, connect, summary


def main():
    parser = argparse.ArgumentParser(prog="transit-reconcile")
    parser.add_argument("--db", type=Path, default=Path("data/catalog.duckdb"))
    parser.add_argument("--cache", type=Path, default=Path("data/sources"))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("fetch")
    commands.add_parser("build")
    commands.add_parser("status")
    explain = commands.add_parser("explain")
    explain.add_argument("--day", required=True)
    explain.add_argument("--event", required=True)
    explain.add_argument("--snapshot")
    explain.add_argument("--masked", action="store_true")
    ambiguous = commands.add_parser("ambiguous")
    ambiguous.add_argument("--day", required=True)
    ambiguous.add_argument("--limit", type=int, default=10)
    ambiguous.add_argument("--cursor")
    commands.add_parser("serve")
    args = parser.parse_args()
    manifest = load_manifest()
    if args.command == "fetch":
        fetch(args.cache, manifest)
        result = {"cache": str(args.cache)}
    elif args.command == "build":
        result = {"snapshot": build(args.db, args.cache, manifest)}
    elif args.command == "explain":
        result = explain_trip(args.db, args.day, args.event, args.snapshot, args.masked)
    elif args.command == "ambiguous":
        result = list_ambiguous(args.db, args.day, args.limit, args.cursor)
    elif args.command == "serve":
        from .mcp_server import serve

        serve(args.db)
        return
    else:
        with connect(args.db) as connection:
            result = summary(connection)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
