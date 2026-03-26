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
pytest                            # run all tests
pytest tests/test_pipeline.py     # run a single test file
pytest tests/test_pipeline.py::test_pipeline_produces_result -v  # single test
```

## Architecture

Package root: `src/ai_usage/`. Entry point: `cli.py` -> `pipeline.py` -> providers -> output renderers.

### Data Flow

1. `cli.py` parses CLI flags, loads `Config` via `config.py` (priority: CLI > env vars > TOML > defaults)
2. `pipeline.run_pipeline()` orchestrates everything:
   - Fetches FX rate via `billing/fx.py` (frankfurter.app with fallback)
   - Instantiates each provider from `PROVIDER_REGISTRY` and calls `collect()` then `estimate_billing()`
   - Combines billing across providers via `billing/engine.py`
   - Returns a `DashboardResult` (defined in `models.py`)
3. CLI dispatches to the appropriate output renderer (`output/terminal.py`, `output/server.py`, `output/html.py`, `output/json_out.py`, `output/csv_out.py`)

### Provider System

Providers implement the `Provider` protocol (`providers/base.py`): `collect(**kwargs) -> ProviderResult` and `estimate_billing(result, fx_rate, config) -> list[BillingEstimate]`. Each provider is registered in `pipeline.py:PROVIDER_REGISTRY`. To add a new provider: implement the protocol, add it to the registry dict, and add its name to `Config.providers` defaults.

### Key Modules

- `models.py` — All dataclasses are `frozen=True`. `UsageBucket` supports `__add__` for aggregation. `ProviderResult` carries `summary` (scope-keyed), `monthly`, and `daily` dicts of `UsageBucket`.
- `paths.py` — Scans all VS Code variants (Code, Insiders, Cursor, VSCodium, Windsurf, Flatpak) via `all_vscode_global_storages()`. Claude always uses `~/.claude`.
- `billing/pricing.py` — `MODEL_PRICING` table maps model name fragments to (input, output) $/MTok rates. `detect_pricing()` does substring matching, defaulting to Opus 4.x rates.
- `templates/dashboard.html` — Jinja2 template with 6 Chart.js panels (cost trend, model breakdown doughnut, token timeline, spend forecast, cost by model, model token timeline). `chartjs.min.js` is bundled and inlined.

## Key Patterns

- `--html` starts a live server that re-collects data on each page reload. `--html-file` writes a static file once.
- `fx.py` returns a dict `{"rate": float, "source": str, "used_fallback": bool}`.
- CLI uses lazy imports — output renderers are imported inside their respective `if` branches in `cli.py`.
- Claude provider normalizes model names (dots to dashes, e.g. `claude-opus-4.6` -> `claude-opus-4-6`) via `_normalize_model()` to merge variants from `stats-cache.json`.
- Providers expose per-model data in metadata: Claude has `tokens_by_model`, `daily_tokens_by_model`, `model_input_output`; Copilot has `model_counts` (message counts, not tokens).
- Runtime deps: click, rich, Jinja2, tomli (Python <3.11). Build system: hatchling.

## Testing

Tests are in `tests/` with fixtures in `tests/fixtures/`. Providers accept `**kwargs` in `collect()` which allows overriding file paths to point at fixture data instead of real user caches:

```python
result = run_pipeline(cfg, overrides={"claude": {
    "stats_cache_path": FIXTURES / "stats-cache.json",
    "session_meta_path": FIXTURES / "session-meta",
}})
```

This `overrides` dict is passed through `pipeline.run_pipeline()` to each provider's `collect()` call.
