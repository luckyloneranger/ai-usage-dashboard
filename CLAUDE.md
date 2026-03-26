# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Python package that collects GitHub Copilot, Claude Code, and MAI Telemetry usage data from local caches, estimates billing costs (USD + local currency), and renders output as a terminal table, live HTML dashboard, JSON, or CSV.

## Commands

```bash
pip install -e ".[dev]"     # install package + dev deps (pytest)
ai-usage                     # run the CLI (terminal output by default)
ai-usage --html              # start live dashboard server at localhost:9120
ai-usage --html-file out.html  # write static HTML file
ai-usage --json              # JSON to stdout
ai-usage --csv output/       # CSV files to directory
pytest                       # run tests
```

## Architecture

Package root: `src/ai_usage/`

```
src/ai_usage/
  __init__.py          # version
  __main__.py          # python -m ai_usage entry point
  cli.py               # Click CLI (--html, --html-file, --json, --csv, --scope, --providers, --port, --no-open, --config)
  config.py            # Config dataclass, TOML + env var + CLI override loading
  helpers.py           # Timestamp parsing, scope logic, HTML escaping
  models.py            # UsageBucket, BillingEstimate, ProviderResult, DashboardResult
  paths.py             # Cross-platform path resolution (VS Code, Claude, Copilot CLI)
  pipeline.py          # Pipeline orchestrator — collect, bill, combine
  billing/
    engine.py          # Combined billing aggregation across providers
    pricing.py         # Claude MODEL_PRICING table, detect_pricing()
    fx.py              # USD->local currency FX via frankfurter.app
  providers/
    base.py            # Provider protocol (collect + estimate_billing)
    copilot.py         # CopilotProvider — CLI sessions + VS Code state DBs
    claude.py          # ClaudeProvider — stats-cache.json + session-meta
    mai.py             # MAITelemetryProvider — VS Code extension cache
  output/
    server.py          # Local HTTP server for live dashboard (--html)
    html.py            # Jinja2 static HTML renderer (--html-file)
    terminal.py        # Rich tables (default)
    json_out.py        # JSON renderer
    csv_out.py         # CSV renderer
  templates/
    dashboard.html     # Jinja2 HTML template
```

## Key Patterns

- Config priority: CLI flags > env vars > TOML (`~/.ai-usage/config.toml`) > defaults.
- Cross-platform paths in `paths.py` — auto-resolves data dirs for macOS, Windows, Linux. Override via `VSCODE_GLOBAL_STORAGE`, `CLAUDE_HOME`, `COPILOT_SESSION_DIR` env vars.
- All timestamps normalized to UTC. `parse_ts()` for ISO, `ts_from_ms()` for JS milliseconds. `get_now()` instead of module-level constant.
- Providers implement the `Provider` protocol: `collect()` returns `ProviderResult`, `estimate_billing()` returns `list[BillingEstimate]`.
- Scopes: `month` (current), `year` (current), `all` (lifetime). Monthly breakdown keyed as `YYYY-MM`.
- `--html` starts a live server that re-collects data on each page reload. `--html-file` writes a static file.
- Runtime deps: click, rich, Jinja2, tomli (Python <3.11).
