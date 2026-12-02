import asyncio
import importlib.util
import sys
import tempfile
import unittest
from contextlib import asynccontextmanager
from pathlib import Path

from test_match import DAY, KEY, fixture


@asynccontextmanager
async def session(path):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(command=sys.executable, args=[
        "-m", "transit_reconcile", "--db", str(path), "serve",
    ])
    async with asyncio.timeout(20), stdio_client(params) as (reader, writer):
        async with ClientSession(reader, writer) as client:
            await client.initialize()
            yield client


@unittest.skipUnless(importlib.util.find_spec("mcp"), "MCP support is optional.")
class McpTests(unittest.IsolatedAsyncioTestCase):
    async def test_rejects_transport_type_coercion(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "catalog.duckdb"
            fixture(path)
            async with session(path) as client:
                requests = (
                    ("list_ambiguous", {"day": DAY, "limit": True}),
                    ("list_ambiguous", {"day": DAY, "limit": "2"}),
                    ("explain_trip", {"day": DAY, "event_key": KEY, "masked": 0}),
                )
                for tool, arguments in requests:
                    with self.subTest(tool=tool, arguments=arguments):
                        self.assertTrue((await client.call_tool(tool, arguments)).isError)
                result = await client.call_tool("explain_trip", {"day": DAY, "event_key": KEY, "masked": True})
                self.assertFalse(result.isError)
                self.assertIsNone(result.structuredContent["exact_trip_id"])

    async def test_missing_catalog_uses_a_stable_error_without_local_path(self):
        from mcp.shared.exceptions import McpError

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "private-local-catalog.duckdb"
            async with session(path) as client:
                result = await client.call_tool("list_ambiguous", {"day": DAY})
                self.assertTrue(result.isError)
                self.assertEqual(result.structuredContent, {"error": "The local catalog could not be read."})
                with self.assertRaises(McpError) as error:
                    await client.read_resource("transit://catalog/manifest")
                self.assertNotIn(str(path), str(error.exception))
                self.assertIn("The local catalog could not be read.", str(error.exception))
