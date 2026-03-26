# AI Usage Dashboard

Track GitHub Copilot, Claude Code, and MAI Telemetry usage from local caches. Estimates billing costs (USD + configurable local currency) and generates dashboards with Chart.js visualizations.

## Installation

```bash
git clone https://github.com/luckyloneranger/ai-usage-dashboard.git
cd ai-usage-dashboard
pip install -e ".[dev]"
```

Requires Python 3.9+. No API keys needed — all data is read from local caches.

## Usage

```bash
# Rich terminal summary (default)
ai-usage

# Live HTML dashboard with charts (opens in browser, refreshes on reload)
ai-usage --html

# Machine-readable JSON to stdout
ai-usage --json

# CSV files (billing.csv + usage.csv)
ai-usage --csv output/

# Static HTML file
ai-usage --html-file report.html
```

### CLI Flags

| Flag | Description |
|------|-------------|
| `--html` | Start a live dashboard server at localhost:9120 (data refreshes on reload) |
| `--html-file PATH` | Write a static HTML dashboard file to PATH |
| `--json` | Output raw JSON to stdout |
| `--csv DIR` | Write CSV files (billing.csv + usage.csv) to DIR |
| `--scope SCOPE` | Filter to a single scope: `month`, `year`, or `all` |
| `--providers LIST` | Comma-separated provider list (default: `copilot,claude,mai`) |
| `--port PORT` | Port for the dashboard server (default: 9120) |
| `--no-open` | Don't open browser automatically |
| `--config PATH` | Path to TOML config file (default: `~/.ai-usage/config.toml`) |

## Dashboard

The HTML dashboard (`--html`) includes:

- **Summary panels** — billing, sessions, tokens for Copilot and Claude
- **Cost Trend** — daily spending line chart
- **Model Breakdown** — token usage by model across providers (doughnut chart)
- **Token Timeline** — daily token consumption by provider (stacked bar chart)
- **Spend Forecast** — projected monthly cost based on recent usage
- **Cost by Model** — estimated cost per model (horizontal bar chart)
- **Model Token Timeline** — daily token usage per Claude model (stacked bar chart)
- **Dark/Light theme** toggle and **Month/Year/All** scope filter

## Supported Editors

Data is automatically collected from all installed VS Code variants:

- VS Code (stable)
- VS Code Insiders
- Cursor
- VSCodium
- Windsurf
- Flatpak installs (Linux)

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

| Variable | Description |
|----------|-------------|
| `VSCODE_GLOBAL_STORAGE` | Override VS Code data directory (skips multi-editor scan) |
| `CLAUDE_HOME` | Override Claude data directory (default: `~/.claude`) |
| `COPILOT_SESSION_DIR` | Override Copilot CLI session directory |
| `COPILOT_ENTERPRISE_SEAT_USD_PER_MONTH` | Copilot seat cost |
| `COPILOT_PREMIUM_REQUEST_USD` | Copilot premium request cost |
| `CLAUDE_OPUS46_INPUT_USD_PER_MTOK` | Claude input token rate |
| `CLAUDE_OPUS46_OUTPUT_USD_PER_MTOK` | Claude output token rate |
| `CLAUDE_OUTPUT_INPUT_RATIO` | Fallback output:input ratio |
| `USD_INR_FALLBACK_30D` | Fallback FX rate |

## How It Works

1. **Collect** — Providers scan local caches across all installed editors (no network calls for data).
2. **Bill** — Billing is estimated using configurable pricing tables. Claude model pricing is auto-detected. FX rates are fetched from `frankfurter.app` (with fallback).
3. **Render** — Results are formatted as terminal tables, a live Chart.js dashboard, JSON, or CSV.

## Development

```bash
pip install -e ".[dev]"
pytest
```

## License

MIT
