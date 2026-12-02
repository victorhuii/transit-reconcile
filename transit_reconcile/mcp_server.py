import json

from mcp.server.fastmcp import FastMCP
from mcp.types import CallToolResult, TextContent, ToolAnnotations

from .service import explain_trip, list_ambiguous
from .storage import connect, summary


def tool_result(operation, *args):
    try:
        payload = operation(*args)
        failed = False
    except ValueError as error:
        payload = {"error": str(error)}
        failed = True
    return CallToolResult(isError=failed, structuredContent=payload,
                          content=[TextContent(type="text", text=json.dumps(payload, sort_keys=True))])


def create_server(db):
    server = FastMCP("Transit Reconcile")
    annotations = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)

    @server.tool(name="explain_trip", annotations=annotations)
    def explain_tool(day: str, event_key: str, snapshot: str | None = None, masked: bool = False) -> CallToolResult:
        return tool_result(explain_trip, db, day, event_key, snapshot, masked)

    @server.tool(name="list_ambiguous", annotations=annotations)
    def list_tool(day: str, limit: int = 10, cursor: str | None = None, snapshot: str | None = None) -> CallToolResult:
        return tool_result(list_ambiguous, db, day, limit, cursor, snapshot)

    @server.resource("transit://catalog/manifest", mime_type="application/json")
    def catalog_resource() -> str:
        with connect(db) as connection:
            return json.dumps(summary(connection), sort_keys=True)

    @server.resource("transit://snapshot/{snapshot}/day/{day}/trip/{event_key}", mime_type="application/json")
    def trip_resource(snapshot: str, day: str, event_key: str) -> str:
        return json.dumps(explain_trip(db, day, event_key, snapshot), sort_keys=True)

    return server


def serve(db):
    create_server(db).run()
