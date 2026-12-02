import argparse
import json
from pathlib import Path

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
    args = parser.parse_args()
    manifest = load_manifest()
    if args.command == "fetch":
        fetch(args.cache, manifest)
        result = {"cache": str(args.cache)}
    elif args.command == "build":
        result = {"snapshot": build(args.db, args.cache, manifest)}
    else:
        with connect(args.db) as connection:
            result = summary(connection)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
