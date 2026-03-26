# AI Usage Dashboard

Track GitHub Copilot, Claude Code, and MAI Telemetry usage from local caches. Estimates billing costs (USD + configurable local currency) and generates dashboards in multiple output formats.

## Installation

```bash
git clone <repo-url> && cd copilot-usage
pip install -e ".[dev]"
```

Requires Python 3.9+. No API keys needed — all data is read from local caches.

## Usage

```bash
# Rich terminal summary (default)
ai-usage

# Interactive HTML dashboard (opens in browser)
ai-usage --html

# Machine-readable JSON to stdout
ai-usage --json

# CSV files (billing.csv + usage.csv written to ~/.ai-usage/)
ai-usage --csv
```

### CLI Flags

| Flag | Description |
|------|-------------|
| `--html` | Generate an HTML dashboard and open it in the browser |
| `--json` | Output raw JSON to stdout |
| `--csv` | Write CSV files to `~/.ai-usage/` |
| `--scope SCOPE` | Filter to a single scope: `month`, `year`, or `all` |
| `--providers LIST` | Comma-separated provider list (default: `copilot,claude,mai`) |
| `--no-open` | Write HTML file but don't open the browser |
| `--config PATH` | Path to TOML config file (default: `~/.ai-usage/config.toml`) |

## Configuration

Create `~/.ai-usage/config.toml` to override defaults:

```toml
[general]
local_currency = "INR"
fx_fallback_rate = 85.0
providers = ["copilot", "claude", "mai"]

[copilot]
enterprise_seat_usd_per_month = 39.0
premium_request_usd = 0.04
included_requests_per_month = 1000.0
gpt54_xhigh_multiplier = 50.0

[claude]
output_input_ratio = 0.12
# Optional explicit rate overrides (auto-detected from favorite model by default)
# input_usd_per_mtok = 5.0
# output_usd_per_mtok = 25.0
```

Configuration priority: CLI flags > environment variables > TOML file > defaults.

### Environment Variables

For backward compatibility, these environment variables are also supported:

| Variable | Config equivalent |
|----------|------------------|
| `COPILOT_ENTERPRISE_SEAT_USD_PER_MONTH` | `copilot.enterprise_seat_usd_per_month` |
| `COPILOT_PREMIUM_REQUEST_USD` | `copilot.premium_request_usd` |
| `COPILOT_ENTERPRISE_INCLUDED_REQUESTS_PER_MONTH` | `copilot.included_requests_per_month` |
| `COPILOT_GPT54_XHIGH_MULTIPLIER` | `copilot.gpt54_xhigh_multiplier` |
| `CLAUDE_OPUS46_INPUT_USD_PER_MTOK` | `claude.input_usd_per_mtok` |
| `CLAUDE_OPUS46_OUTPUT_USD_PER_MTOK` | `claude.output_usd_per_mtok` |
| `CLAUDE_OUTPUT_INPUT_RATIO` | `claude.output_input_ratio` |
| `USD_INR_FALLBACK_30D` | `general.fx_fallback_rate` |

## Supported Providers

- **copilot** — GitHub Copilot. Reads CLI sessions (`~/.copilot/session-state/`) and VS Code state databases/session files.
- **claude** — Claude Code. Reads `~/.claude/stats-cache.json` and per-session token data from `~/.claude/usage-data/session-meta/`.
- **mai** — MAI Telemetry. Reads lines-of-code metrics from the VS Code MAI extension cache.

## How It Works

1. **Collect** — Each provider reads its local cache files (no network calls for data).
2. **Bill** — Billing is estimated using configurable pricing tables. Claude model pricing is auto-detected from your most-used model. FX rates are fetched from `frankfurter.app` (with a fallback).
3. **Render** — Results are formatted as a terminal table, HTML dashboard, JSON, or CSV.

## Development

```bash
pip install -e ".[dev]"
pytest
```

## License

MIT
