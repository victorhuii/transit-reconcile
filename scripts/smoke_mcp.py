import argparse
import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from transit_reconcile.service import explain_trip


async def smoke(db, day, key):
    params = StdioServerParameters(command=sys.executable, args=[
        "-m", "transit_reconcile", "--db", str(db.resolve()), "serve"
    ])
    expected = explain_trip(db, day, key)
    async with asyncio.timeout(25), stdio_client(params) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            version = (await session.initialize()).protocolVersion
            tools = sorted(tool.name for tool in (await session.list_tools()).tools)
            if tools != ["explain_trip", "list_ambiguous"]:
                raise RuntimeError("Unexpected tool discovery result.")
            trip = await session.call_tool("explain_trip", {"day": day, "event_key": key})
            if trip.isError or trip.structuredContent != expected:
                raise RuntimeError("Trip result differs from local API.")
            page = await session.call_tool("list_ambiguous", {"day": day, "limit": 2})
            if page.isError or page.structuredContent["snapshot"] != expected["snapshot"]:
                raise RuntimeError("Unexpected ambiguity result.")
            uri = f"transit://snapshot/{expected['snapshot']}/day/{day}/trip/{key}"
            resource = await session.read_resource(uri)
            if json.loads(resource.contents[0].text) != expected:
                raise RuntimeError("Trip resource differs from local API.")
            invalid = await session.call_tool("explain_trip", {"day": day, "event_key": "bad"})
            if not invalid.isError:
                raise RuntimeError("Invalid input did not return an error.")
            return {"protocol": version, "tools": tools, "snapshot": expected["snapshot"],
                    "trip_status": expected["status"], "ambiguity_rows": len(page.structuredContent["events"])}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", type=Path, default=Path("data/catalog.duckdb"))
    parser.add_argument("--day", required=True)
    parser.add_argument("--event", required=True)
    args = parser.parse_args()
    print(json.dumps(asyncio.run(smoke(args.db, args.day, args.event)), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
