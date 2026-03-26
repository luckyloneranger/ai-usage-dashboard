# Dashboard Visualization Upgrade Design

**Date:** 2026-03-26
**Status:** Approved

## Goal

Add 4 Chart.js visualizations to the HTML dashboard: cost trend, model breakdown, token timeline, and spend forecast. Use daily-level data granularity.

## Decisions

- **Library:** Chart.js (~60KB) inlined in the template — no CDN, works offline
- **Approach:** Add charts below existing panels (Approach A — overlay)
- **Data granularity:** Daily (derived from Claude's dailyActivity/dailyModelTokens)
- **Scope-aware:** Charts filter by Month/Year/All scope toggle
- **Theme-aware:** Charts re-render on dark/light toggle

## Data Pipeline Changes

1. **models.py** — Add `daily: dict[str, UsageBucket]` to ProviderResult (default empty dict)
2. **claude.py** — Collect daily-level data (already iterates dailyActivity/dailyModelTokens per day, just need to also store per-day buckets alongside monthly)
3. **copilot.py** — Derive daily data from session timestamps
4. **html.py** — Pass daily data + per-model token breakdown to template via `_build_template_data()`

## Chart Panels (2x2 grid below existing layout)

| Chart | Type | X-axis | Y-axis | Data source |
|-------|------|--------|--------|-------------|
| Cost Trend | Line (area fill) | Dates | USD | Daily tokens × pricing rates |
| Model Breakdown | Doughnut | N/A | Tokens | tokensByModel aggregated |
| Token Timeline | Stacked bar | Dates | Tokens | Daily input + output tokens |
| Spend Forecast | Line + dashed projection | Dates | USD | Last 7 days extrapolated to month end |

## Colors

- Copilot: `--orange` (#e05a00 light / #ff9f5a dark)
- Claude: `--violet` (#7c3aed light / #b799ff dark)
- Combined/Forecast: `--cyan` (#0891b2 light / #56d7ef dark)
- Model colors: derived from palette per model

## Template Layout

```
[Hero Banner]
[Billing Panel | Usage Panel]   ← existing
[Cost Trend    | Model Split ]  ← new
[Token Timeline| Forecast    ]  ← new
```

## Interactions

- Scope toggle (Month/Year/All) filters chart date range
- Theme toggle destroys + recreates Chart.js instances with new palette
- Hover tooltips on all charts
- Forecast shows "At this rate: ~$X/month" annotation
