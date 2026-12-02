# Deployment

The [public Blue Line trip review](https://transit-reconcile.pages.dev/) serves four archived cases and benchmark evidence on Cloudflare Pages. The live engine uses a local DuckDB catalog built from pinned sources. A query runs through the Python CLI or a read-only MCP subprocess over stdio. The public walkthrough reads its two JSON files from the same origin.

| Component | Runtime |
| --- | --- |
| Recorded walkthrough | Cloudflare Pages free tier |
| Source acquisition and validation | Local Python with the packaged source manifest |
| Catalog, queries and evaluation | Local DuckDB and Python |
| MCP | Local stdio subprocess using the official Python SDK |

Direct Upload fits a small, versioned bundle. A hosted live service would require a supported DuckDB runtime, persistent catalog snapshots, a remote transport, request limits and an access policy. Python Workers use an HTTP handler model that differs from the shipped stdio process. The current deployment uses an existing Cloudflare account, its `pages.dev` hostname and no paid services. [Pages Direct Upload](https://developers.cloudflare.com/pages/get-started/direct-upload/) · [Python Workers runtime](https://developers.cloudflare.com/workers/languages/python/)

## Install the local wheel

From the repository root, build the wheel and install it in a clean virtual environment.

```sh
python3 -m pip wheel --no-deps --wheel-dir dist .
python3 -m venv .venv-release
. .venv-release/bin/activate
python3 -m pip install 'dist/transit_reconcile-0.1.0-py3-none-any.whl[mcp]'
transit-reconcile fetch
transit-reconcile build
transit-reconcile status
python3 scripts/smoke_mcp.py --day 2026-10-29 \
  --event d5eab0f5a40d5ba20eca3d5b500c661d83dd275e2d85eca392fbf39dfcfc394d
```

Omit the `[mcp]` extra for CLI-only use. Run `fetch` on the first setup. If the locked source bytes are already cached, skip that step. Use `--cache /absolute/path/to/sources` and `--db /absolute/path/to/catalog.duckdb` before the subcommand to set explicit paths. The installed package includes the pinned source manifest. Keep raw inputs and the catalog in a local directory with access restricted to the account running the service. [Data terms and lineage](docs/DATA.md)

A client accepting an MCP server map can launch the installed server with absolute paths.

```json
{
  "mcpServers": {
    "transit-reconcile": {
      "command": "/absolute/path/to/.venv-release/bin/python3",
      "args": ["-m", "transit_reconcile", "--db", "/absolute/path/to/data/catalog.duckdb", "serve"]
    }
  }
}
```

The MCP smoke test checks protocol negotiation, tool discovery, `explain_trip` parity with the local service, `list_ambiguous`, trip resource parity and invalid input. The clean-wheel verification rebuilt the real eight-day catalog from the pinned cache and ran the smoke test outside the source checkout.

## Publish and verify

```sh
python3 -m demo.bundle dist/pages
npx wrangler@4.169.1 pages deploy dist/pages --project-name transit-reconcile --branch main
curl -fsS -I https://transit-reconcile.pages.dev/
curl -fsS -o /dev/null https://transit-reconcile.pages.dev/recorded.json
```

Use a fresh output directory. The bundler copies exactly the HTML, CSS, JavaScript, recorded evidence, benchmark JSON and the Pages `_headers` configuration. Keep Cloudflare credentials in Wrangler's authenticated environment. The header policy allows same-origin scripts, styles and requests, and blocks framing and content sniffing. Non-asset requests serve the index fallback. [Pages response headers](https://developers.cloudflare.com/pages/configuration/headers/)

The public release was verified in Chrome at desktop and mobile widths. Every public asset matched the staged bytes over HTTPS. The [CI workflow](.github/workflows/checks.yml) installs the package, checks the CLI outside the source tree and runs the offline Python, JavaScript and bundle checks. Deployments run manually and require only the staged bundle.
