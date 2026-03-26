# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Python package that collects GitHub Copilot, Claude Code, and MAI Telemetry usage data from local caches, estimates billing costs (USD + local currency), and renders output as a terminal table, HTML dashboard, JSON, or CSV.

## Commands

```bash
pip install -e ".[dev]"     # install package + dev deps (pytest)
ai-usage                     # run the CLI (terminal output by default)
ai-usage --html              # generate HTML dashboard
ai-usage --json              # JSON to stdout
ai-usage --csv               # CSV files to ~/.ai-usage/
pytest                       # run tests
```

## Architecture

Package root: `src/ai_usage/`

```
src/ai_usage/
  __init__.py          # version
  __main__.py          # python -m ai_usage entry point
  cli.py               # Click CLI (--html, --json, --csv, --scope, --providers, --no-open, --config)
  config.py            # Config dataclass, TOML + env var + CLI override loading
  helpers.py           # Timestamp parsing, scope logic, HTML escaping
  models.py            # UsageBucket, BillingEstimate, ProviderResult, DashboardResult
  billing/
    pricing.py         # Claude MODEL_PRICING table, detect_pricing()
    fx.py              # USD->local currency FX via frankfurter.app
  providers/
    base.py            # Provider protocol (collect + estimate_billing)
    copilot.py         # CopilotProvider — CLI sessions + VS Code state DBs
    claude.py          # ClaudeProvider — stats-cache.json + session-meta
    mai.py             # MAITelemetryProvider — VS Code extension cache
  output/
    terminal.py        # Rich tables
    html.py            # Jinja2 HTML dashboard
    json_out.py        # JSON renderer
    csv_out.py         # CSV renderer
  templates/
    dashboard.html     # Jinja2 HTML template
```

## Key Patterns

- Config priority: CLI flags > env vars > TOML (`~/.ai-usage/config.toml`) > defaults.
- All timestamps normalized to UTC. `parse_ts()` for ISO, `ts_from_ms()` for JS milliseconds.
- Providers implement the `Provider` protocol: `collect()` returns `ProviderResult`, `estimate_billing()` returns `list[BillingEstimate]`.
- Scopes: `month` (current), `year` (current), `all` (lifetime). Monthly breakdown keyed as `YYYY-MM`.
- No external dependencies for data collection. Only stdlib `urllib` for the FX rate API call.
- Runtime deps: click, rich, Jinja2, tomli (Python <3.11).
