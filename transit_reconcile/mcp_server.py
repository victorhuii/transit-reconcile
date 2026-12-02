import json

from duckdb import Error as CatalogError
from mcp.server.fastmcp import FastMCP
from mcp.types import CallToolResult, TextContent, ToolAnnotations
from pydantic import StrictBool, StrictInt

from .service import explain_trip, list_ambiguous
from .storage import connect, summary

CATALOG_ERROR = "The local catalog could not be read."


def tool_result(operation, *args):
    try:
        payload = operation(*args)
        failed = False
    except ValueError as error:
        payload = {"error": str(error)}
        failed = True
    except CatalogError:
        payload = {"error": CATALOG_ERROR}
        failed = True
    return CallToolResult(isError=failed, structuredContent=payload,
                          content=[TextContent(type="text", text=json.dumps(payload, sort_keys=True))])


def create_server(db):
    server = FastMCP("Transit Reconcile")
    annotations = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)

    @server.tool(name="explain_trip", annotations=annotations)
    def explain_tool(day: str, event_key: str, snapshot: str | None = None, masked: StrictBool = False) -> CallToolResult:
        return tool_result(explain_trip, db, day, event_key, snapshot, masked)

    @server.tool(name="list_ambiguous", annotations=annotations)
    def list_tool(day: str, limit: StrictInt = 10, cursor: str | None = None, snapshot: str | None = None) -> CallToolResult:
        return tool_result(list_ambiguous, db, day, limit, cursor, snapshot)

    @server.resource("transit://catalog/manifest", mime_type="application/json")
    def catalog_resource() -> str:
        try:
            with connect(db) as connection:
                return json.dumps(summary(connection), sort_keys=True)
        except CatalogError:
            raise ValueError(CATALOG_ERROR) from None

    @server.resource("transit://snapshot/{snapshot}/day/{day}/trip/{event_key}", mime_type="application/json")
    def trip_resource(snapshot: str, day: str, event_key: str) -> str:
        try:
            return json.dumps(explain_trip(db, day, event_key, snapshot), sort_keys=True)
        except CatalogError:
            raise ValueError(CATALOG_ERROR) from None

    return server


def serve(db):
    create_server(db).run()
