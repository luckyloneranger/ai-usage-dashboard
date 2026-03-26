# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Single-file Python tool that collects GitHub Copilot and Claude Code usage data from local caches, estimates billing costs (USD + INR), and generates a self-contained HTML dashboard opened in the browser.

Two files:
- `copilot-usage-dashboard.py` — data collection, billing estimation, and HTML generation (1534 lines)
- `copilot-usage-dashboard.html` — a previously-generated dashboard snapshot (static, not a template)

## Running

```bash
python copilot-usage-dashboard.py              # generate dashboard + open in browser
python copilot-usage-dashboard.py --monthly    # include monthly breakdown (default for HTML)
python copilot-usage-dashboard.py --json       # raw JSON to stdout
python copilot-usage-dashboard.py --no-open    # write HTML but don't open browser
```

Output is written to `~/copilot-usage-dashboard.html`. No dependencies beyond the Python 3 standard library.

## Architecture

The Python file follows a pipeline: **Config → Collectors → Combiners → Billing → HTML**.

### Config (lines 29–83)
All constants at the top are overridable via environment variables (e.g., `COPILOT_ENTERPRISE_SEAT_USD_PER_MONTH`, `CLAUDE_OPUS46_INPUT_USD_PER_MTOK`, `USD_INR_FALLBACK_30D`, `CLAUDE_OUTPUT_INPUT_RATIO`). `CLAUDE_MODEL_PRICING` dict maps model name fragments to per-MTok rates.

### Data Collectors
Each collector reads a different local data source and returns a dict with `metadata`, `summary` (by scope: month/year/all), and `monthly` breakdowns:

- **`collect_copilot_cli()`** — reads `~/.copilot/session-state/**/events.jsonl`
- **`collect_copilot_vscode()`** — reads VS Code `state.vscdb` (SQLite), workspace storage, and session JSON/JSONL files. Also reads `chatModelRecentlyUsed` from the SQLite DB.
- **`merge_copilot_sources()`** — deduplicates CLI + VS Code Copilot data by session ID sets
- **`collect_claude_cache()`** — reads `~/.claude/stats-cache.json` (dailyActivity, dailyModelTokens, modelUsage)
- **`collect_claude_session_meta()`** — reads `~/.claude/usage-data/session-meta/*.json` for per-session token breakdowns
- **`collect_mai_telemetry()`** — reads MAI telemetry extension cache for lines-of-code metrics

### Bucket Pattern
Data is aggregated using "bucket" dicts (`new_copilot_bucket()`, `new_claude_bucket()`). Each event is placed into scope buckets (month/year/all) plus a monthly bucket via `scope_names(ts)`.

### Billing Estimation
- **Copilot**: Enterprise seat + premium request overages with a configurable multiplier for GPT-5.4 xhigh requests
- **Claude**: Detects model from `favorite_model_all_time`, looks up pricing in `CLAUDE_MODEL_PRICING`. Handles undercounted `outputTokens` via `suspicious_output_ratio` detection and `CLAUDE_OUTPUT_INPUT_RATIO` fallback.
- **FX**: Fetches 30-day USD/INR average from `frankfurter.app` API, falls back to hardcoded rate

### HTML Dashboard
`HTML_TEMPLATE` (raw string ~570 lines) contains the full dashboard with embedded `%%DATA_JSON%%` placeholder. The template uses vanilla JS with template literals for rendering — no framework. Features light/dark theme toggle and month/year/all scope switcher.

## Key Patterns

- All timestamps normalized to UTC. `parse_ts()` handles ISO format; `ts_from_ms()` handles JS millisecond timestamps.
- `safe_json_for_html()` escapes `<`, `>`, `&` for safe inline `<script>` embedding.
- Copilot sessions are deduplicated using Python sets of session IDs.
- The HTML file is fully self-contained — all CSS inline, no external JS, data embedded as a JSON literal.
