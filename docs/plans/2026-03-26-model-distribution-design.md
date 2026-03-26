# Model-Specific Distribution — Design

## Goal

Show per-model cost breakdown and per-model token usage over time in the HTML dashboard.

## Data Sources

### Claude
- `stats-cache.json` has `dailyModelTokens` with `tokensByModel` per day — gives per-model daily granularity.
- `stats-cache.json` has `modelUsage` with `inputTokens`/`outputTokens` per model — gives all-time input/output split per model.
- Already exposed: `tokens_by_model` (all-time totals) in `ProviderResult.metadata`.
- Not yet exposed: per-model daily breakdown, per-model input/output split.

### Copilot
- `model_counter` counts messages per model (not tokens) — collected but only `favorite_model` is exposed.
- No per-model daily token data available.

## Changes

### 1. `providers/claude.py`
- Store per-model daily data in metadata as `daily_tokens_by_model`: `{date_str: {model: count}}`.
- Store per-model input/output from `modelUsage` in metadata as `model_input_output`: `{model: {input: int, output: int}}`.

### 2. `providers/copilot.py`
- Expose `model_counter` dict in metadata as `model_counts` (message counts, not tokens).

### 3. `output/html.py`
- Pass `claude.daily_tokens_by_model` to template data under `claude.daily_tokens_by_model`.
- Pass `claude.model_input_output` to template data under `claude.model_input_output`.
- Pass `copilot.model_counts` to template data under `copilot.model_counts`.

### 4. `templates/dashboard.html`

#### Enhanced "Model Breakdown" doughnut
- Merge Claude `tokens_by_model` + Copilot `model_counts` into one chart.
- Prefix labels: strip `claude-`/`copilot/` for readability.
- Tooltip: show tokens (Claude) or messages (Copilot) with appropriate label.

#### New "Cost by Model" horizontal bar chart
- Claude models: apply `MODEL_PRICING` rates using per-model input/output split from `model_input_output`. Fall back to `output_input_ratio` if input/output split unavailable.
- Copilot models: proportional share of total Copilot cost based on message count.
- Sorted descending by cost.

#### New "Model Token Timeline" stacked bar chart
- Uses `claude.daily_tokens_by_model` data.
- One stacked bar per day, one color per model.
- Claude-only; title: "Model Token Timeline (Claude)".
- Respects scope filter (month/year/all).

### 5. Chart grid layout
- Expand from 2x2 to 2x3 grid. New charts go in the third row.
