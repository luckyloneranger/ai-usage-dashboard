# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Python package that collects GitHub Copilot, Claude Code, and MAI Telemetry usage data from local caches, estimates billing costs (USD + local currency), and renders output as a terminal table, live HTML dashboard with Chart.js visualizations, JSON, or CSV.

## Commands

```bash
pip install -e ".[dev]"          # install package + dev deps
ai-usage                          # terminal summary (default)
ai-usage --html                   # live dashboard server at localhost:9120
ai-usage --html --port 8080       # custom port
ai-usage --html-file report.html  # write static HTML file
ai-usage --json                   # JSON to stdout
ai-usage --csv output/            # CSV files to directory
pytest                            # run tests
```

## Architecture

Package root: `src/ai_usage/`

```
src/ai_usage/
  cli.py               # Click CLI entry point
  config.py            # Config dataclass, TOML + env var + CLI override loading
  helpers.py           # Timestamp parsing, scope logic, HTML escaping
  models.py            # UsageBucket, BillingEstimate, ProviderResult, DashboardResult
  paths.py             # Cross-platform path resolution, multi-editor scanning
  pipeline.py          # Pipeline orchestrator — collect, bill, combine
  billing/
    engine.py          # Combined billing aggregation across providers
    pricing.py         # Claude MODEL_PRICING table, detect_pricing()
    fx.py              # USD->local currency FX via frankfurter.app (returns dict)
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
    csv_out.py         # CSV renderer (utf-8-sig for Excel)
  templates/
    dashboard.html     # Jinja2 HTML template with Chart.js visualizations
    chartjs.min.js     # Chart.js 4.x (inlined in template)
```

## Key Patterns

- Config priority: CLI flags > env vars > TOML (`~/.ai-usage/config.toml`) > defaults.
- `paths.py` scans all VS Code variants (Code, Insiders, Cursor, VSCodium, Windsurf, Flatpak). `all_vscode_global_storages()` returns every found path. Claude always uses `~/.claude` on all platforms.
- Providers implement the `Provider` protocol: `collect()` returns `ProviderResult` with `summary`, `monthly`, and `daily` dicts. `estimate_billing()` returns `list[BillingEstimate]`.
- `--html` starts a live server that re-collects data on each page reload. `--html-file` writes a static file.
- HTML dashboard includes 4 Chart.js panels: cost trend, model breakdown, token timeline, spend forecast.
- `fx.py` returns a dict `{"rate": float, "source": str, "used_fallback": bool}`.
- Runtime deps: click, rich, Jinja2, tomli (Python <3.11).
