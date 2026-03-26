# Refactor: Modular Package for Cross-Platform AI Usage Dashboard

**Date:** 2026-03-26
**Status:** Approved

## Goal

Refactor the single-file `copilot-usage-dashboard.py` into a distributable Python package that users can clone from GitHub and run on any OS to track their AI tool usage (tokens, sessions, billing).

## Decisions

- **Distribution:** GitHub clone + `pip install -e .` or `python -m ai_usage`
- **Architecture:** Modular package with pluggable providers (Approach A)
- **Dependencies:** External deps allowed (click, rich, Jinja2, tomli)
- **Output formats:** Terminal (default), HTML, JSON, CSV
- **Config:** TOML file (`~/.ai-usage/config.toml`) + env vars + CLI flags (priority: CLI > env > file > defaults)
- **Currency:** User-configurable local currency (not hardcoded to INR)
- **Data model:** Frozen dataclasses instead of raw dicts

## Package Structure

```
ai-usage-dashboard/
├── pyproject.toml
├── README.md
├── CLAUDE.md
├── src/ai_usage/
│   ├── __init__.py
│   ├── __main__.py              # python -m ai_usage entry point
│   ├── cli.py                   # click CLI: ai-usage [--html|--json|--csv|--scope|--providers]
│   ├── config.py                # TOML + env var + defaults loading → frozen Config dataclass
│   ├── models.py                # UsageBucket, BillingEstimate, ProviderResult, DashboardResult
│   ├── providers/
│   │   ├── __init__.py
│   │   ├── base.py              # Provider protocol
│   │   ├── copilot.py           # CopilotProvider (CLI + VS Code merged internally)
│   │   ├── claude.py            # ClaudeProvider (stats-cache + session-meta merged internally)
│   │   └── mai.py               # MAITelemetryProvider (lines generated/removed)
│   ├── billing/
│   │   ├── __init__.py
│   │   ├── engine.py            # orchestrates billing across providers
│   │   ├── fx.py                # currency conversion (frankfurter.app + fallback)
│   │   └── pricing.py           # CLAUDE_MODEL_PRICING table, detect_claude_pricing()
│   ├── output/
│   │   ├── __init__.py
│   │   ├── html.py              # Jinja2-based HTML renderer
│   │   ├── json_out.py          # JSON to stdout
│   │   ├── terminal.py          # rich tables/panels
│   │   └── csv_out.py           # CSV export to directory
│   └── templates/
│       └── dashboard.html       # Jinja2 template (extracted from inline HTML_TEMPLATE)
└── tests/
    ├── conftest.py              # shared fixtures
    ├── fixtures/                 # sample data files
    │   ├── stats-cache.json
    │   ├── session-meta/
    │   └── copilot-sessions/
    ├── test_providers.py
    ├── test_billing.py
    ├── test_config.py
    └── test_output.py
```

## Provider System

Protocol-based. Each provider implements:

```python
class Provider(Protocol):
    name: str
    def collect(self) -> ProviderData
    def estimate_billing(self, data: ProviderData, fx_rate: float) -> BillingData
```

Providers resolve their own OS-specific paths internally. Enabled/disabled via config `providers = ["copilot", "claude", "mai"]`.

## Configuration

File at `~/.ai-usage/config.toml`:

```toml
[general]
local_currency = "INR"
fx_fallback_rate = 91.99
providers = ["copilot", "claude", "mai"]

[copilot]
enterprise_seat_usd_per_month = 39.0
premium_request_usd = 0.04
included_requests_per_month = 1000
gpt54_xhigh_multiplier = 50

[claude]
output_input_ratio = 0.12
```

Priority: CLI flags > env vars > config file > defaults. Existing env vars (e.g., `COPILOT_ENTERPRISE_SEAT_USD_PER_MONTH`) remain supported for backward compat.

Uses `tomllib` (Python 3.11+) with `tomli` fallback for 3.9-3.10.

## Output Renderers

Each implements `render(result: DashboardResult, config: Config) -> str | None`.

| Renderer | Default? | Library | Notes |
|---|---|---|---|
| Terminal | Yes | rich | Color-coded tables, summary panels |
| HTML | --html | Jinja2 | Self-contained file, light/dark theme, scope toggle |
| JSON | --json | stdlib | Pretty-printed to stdout |
| CSV | --csv dir/ | stdlib csv | One CSV per section written to directory |

## Data Model

Frozen dataclasses: `UsageBucket`, `BillingEstimate`, `ProviderResult`, `DashboardResult`. Replaces all raw dict passing.

## FX

`billing/fx.py` fetches from `frankfurter.app` for any ISO 4217 currency. Session-cached. Falls back to config rate.

## Testing

Fixture-based — sample JSON files mimicking real local caches. No real filesystem access needed. Unit tests per provider, integration test for full pipeline.

## CLI Interface

```bash
ai-usage                          # terminal summary (default)
ai-usage --html                   # HTML dashboard
ai-usage --json                   # JSON to stdout
ai-usage --csv output/            # CSV export
ai-usage --html --no-open         # HTML without browser
ai-usage --scope month            # scope filter
ai-usage --providers copilot      # single provider
```
