# Dashboard Visualization Upgrade Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add 4 Chart.js visualizations (cost trend, model breakdown, token timeline, spend forecast) with daily granularity to the HTML dashboard.

**Architecture:** Extend ProviderResult with a `daily` dict, collect daily data in Claude/Copilot providers, pass daily + per-model data to the template, inline Chart.js and render 4 chart panels below existing layout.

**Tech Stack:** Chart.js 4.x (inlined), existing Jinja2 template, Python dataclasses

---

### Task 1: Add `daily` field to ProviderResult

**Files:**
- Modify: `src/ai_usage/models.py`
- Modify: `tests/test_models.py`

**Step 1: Update ProviderResult**

Add `daily` field after `monthly`:
```python
@dataclass(frozen=True)
class ProviderResult:
    provider_name: str
    metadata: dict
    summary: dict[str, UsageBucket]
    monthly: dict[str, UsageBucket]
    daily: dict[str, UsageBucket] = field(default_factory=dict)
    billing_summary: list[BillingEstimate] = field(default_factory=list)
    billing_monthly: list[BillingEstimate] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
```

Note: `billing_summary` and `billing_monthly` also need `field(default_factory=list)` since `daily` with a default must come before them (frozen dataclass ordering rule).

**Step 2: Add test**

In `tests/test_models.py`, add:
```python
def test_provider_result_with_daily():
    r = ProviderResult(
        provider_name="test",
        metadata={},
        summary={"all": UsageBucket(sessions=1, tokens=100)},
        monthly={},
        daily={"2026-03-20": UsageBucket(sessions=1, tokens=50)},
    )
    assert "2026-03-20" in r.daily
    assert r.daily["2026-03-20"].tokens == 50
```

**Step 3: Run tests, commit**

Run: `pytest -v`
Commit: `feat: add daily field to ProviderResult`

---

### Task 2: Collect daily data in Claude provider

**Files:**
- Modify: `src/ai_usage/providers/claude.py`
- Modify: `tests/fixtures/stats-cache.json`
- Modify: `tests/test_provider_claude.py`

**Step 1: Update fixture to have distinct dates**

The existing `tests/fixtures/stats-cache.json` already has two dates (2026-03-20, 2026-03-21). Just verify it's suitable.

**Step 2: Add daily data collection to `collect()`**

In `claude.py`, add a `daily_data` dict alongside `monthly_data`. In the `dailyActivity` loop, also populate `daily_data` keyed by date string (YYYY-MM-DD). In the `dailyModelTokens` loop, also populate daily tokens. Also store per-model token breakdown in metadata.

After the existing `monthly_data` aggregation, add:
```python
daily_data: dict[str, dict] = {}
```

In the `dailyActivity` loop, after updating `monthly_data`, add:
```python
day_key = ts.strftime("%Y-%m-%d")
if day_key not in daily_data:
    daily_data[day_key] = _empty_monthly()
d = daily_data[day_key]
d["sessions"] += int(row.get("sessionCount") or 0)
d["messages"] += int(row.get("messageCount") or 0)
d["tool_calls"] += int(row.get("toolCallCount") or 0)
d["active_days"] = 1
```

In the `dailyModelTokens` loop, after updating `monthly_data`, add:
```python
day_key = ts.strftime("%Y-%m-%d")
if day_key not in daily_data:
    daily_data[day_key] = _empty_monthly()
daily_data[day_key]["tokens"] += tc
```

Also collect per-model token totals in metadata:
```python
metadata["tokens_by_model"] = dict(models)
```

Build `daily` dict before the return:
```python
daily = {}
for key, d in sorted(daily_data.items()):
    daily[key] = UsageBucket(
        sessions=d["sessions"],
        tokens=d["tokens"],
        messages=d["messages"],
        tool_calls=d["tool_calls"],
        active_days=d["active_days"],
        favorite_model=favorite,
    )
```

Pass `daily=daily` to the ProviderResult constructor.

**Step 3: Add test**

In `tests/test_provider_claude.py`, add:
```python
def test_claude_daily_data():
    provider = ClaudeProvider()
    result = provider.collect(
        stats_cache_path=FIXTURES / "stats-cache.json",
        session_meta_path=FIXTURES / "session-meta",
    )
    assert len(result.daily) == 2  # two dates in fixture
    assert "2026-03-20" in result.daily
    assert result.daily["2026-03-20"].tokens == 50_000_000
    assert result.metadata.get("tokens_by_model") is not None
```

**Step 4: Run tests, commit**

Run: `pytest -v`
Commit: `feat: collect daily data and per-model tokens in Claude provider`

---

### Task 3: Collect daily data in Copilot provider

**Files:**
- Modify: `src/ai_usage/providers/copilot.py`
- Modify: `tests/test_provider_copilot.py`

**Step 1: Add daily tracking**

In the `collect()` method, add a `daily_data` dict. Whenever a timestamp is processed (in CLI sessions, VS Code sessions), derive `day_key = ts.strftime("%Y-%m-%d")` and track sessions/messages per day.

Build the `daily` dict before returning, same pattern as claude.py. Pass `daily=daily` to ProviderResult.

**Step 2: Add test**

```python
def test_copilot_daily_data():
    provider = CopilotProvider()
    result = provider.collect(
        cli_session_path=Path("/nonexistent"),
        vscode_session_dirs=[FIXTURES / "copilot-sessions"],
        vscode_state_db_paths=[],
    )
    assert len(result.daily) >= 1
```

**Step 3: Run tests, commit**

Run: `pytest -v`
Commit: `feat: collect daily data in Copilot provider`

---

### Task 4: Pass daily + per-model data to HTML template

**Files:**
- Modify: `src/ai_usage/output/html.py`

**Step 1: Update `_build_template_data()`**

Add daily data sections to copilot, claude, and combined sections. For each provider, add a `daily` array:

```python
# In copilot section:
copilot_daily = []
if copilot_pr:
    for key in sorted(copilot_pr.daily):
        b = copilot_pr.daily[key]
        copilot_daily.append({"date": key, "sessions": b.sessions, "tokens": b.tokens, "messages": b.messages})

# In claude section:
claude_daily = []
if claude_pr:
    for key in sorted(claude_pr.daily):
        b = claude_pr.daily[key]
        claude_daily.append({"date": key, "sessions": b.sessions, "tokens": b.tokens, "messages": b.messages, "tool_calls": b.tool_calls})
```

Add `daily` arrays to each provider's output dict and add combined daily. Also add `tokens_by_model` from claude metadata.

In the returned dict, add to the `claude` section:
```python
"daily": claude_daily,
"tokens_by_model": claude_pr.metadata.get("tokens_by_model", {}) if claude_pr else {},
```

Add to `copilot` section:
```python
"daily": copilot_daily,
```

Add combined daily:
```python
"combined": {
    ...existing...,
    "daily": combined_daily,
}
```

**Step 2: Run tests, commit**

Run: `pytest -v`
Commit: `feat: pass daily and per-model data to HTML template`

---

### Task 5: Download and inline Chart.js

**Files:**
- Create: `src/ai_usage/templates/chartjs.min.js`
- Modify: `src/ai_usage/templates/dashboard.html`

**Step 1: Download Chart.js 4.x minified**

```bash
curl -o src/ai_usage/templates/chartjs.min.js https://cdn.jsdelivr.net/npm/chart.js@4.4.7/dist/chart.umd.min.js
```

**Step 2: Include in template**

In `dashboard.html`, add a second `<script>` tag before the main data/render script that reads the Chart.js file. Since we're using Jinja2, we can use an include or just inline it.

For simplicity, add at the top of the `<script>` section:
```html
<script>{% include 'chartjs.min.js' %}</script>
```

Or inline it directly. The Jinja2 `FileSystemLoader` already points to the templates dir.

**Step 3: Verify Chart.js loads**

Run the server: `python -m ai_usage --html --no-open`
Open http://localhost:9120 in browser, check console for `Chart` object.

**Step 4: Commit**

Commit: `chore: inline Chart.js 4.x for dashboard visualizations`

---

### Task 6: Add chart panels to dashboard template

**Files:**
- Modify: `src/ai_usage/templates/dashboard.html`

This is the largest task. Add the 4 chart panels and the `renderCharts()` function.

**Step 1: Add CSS for chart panels**

After the existing `@media` queries but before `</style>`, add:
```css
.charts-grid {
    grid-column: 1 / -1;
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 16px;
}
.chart-panel {
    background: color-mix(in srgb, var(--bg-card) 94%, transparent);
    border: 1px solid var(--border);
    border-radius: 18px;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    box-shadow: 0 18px 44px rgba(17, 24, 39, 0.05);
}
[data-theme="dark"] .chart-panel {
    background: linear-gradient(180deg, rgba(16, 24, 35, 0.95), rgba(11, 18, 28, 0.99));
    border-color: rgba(65, 79, 97, 0.72);
    box-shadow: 0 24px 50px rgba(0, 0, 0, 0.30);
}
.chart-panel .chart-head {
    padding: 14px 20px 10px;
    border-bottom: 1px solid var(--border);
    display: flex;
    justify-content: space-between;
    align-items: center;
}
.chart-panel .chart-title {
    font-family: 'DM Mono', monospace;
    font-size: 10px;
    color: var(--text-3);
    text-transform: uppercase;
    letter-spacing: 1.5px;
}
.chart-panel .chart-body {
    padding: 16px 20px;
    flex: 1;
    position: relative;
    min-height: 250px;
}
.forecast-annotation {
    font-family: 'DM Mono', monospace;
    font-size: 11px;
    color: var(--cyan);
    margin-top: 8px;
    text-align: center;
}
@media (max-width: 1180px) {
    .charts-grid { grid-template-columns: 1fr; }
}
```

**Step 2: Add chart HTML panels in the render() function**

After the closing `</div>` of the existing `.main` grid (after the Usage panel), add inside the template literal:

```javascript
<div class="charts-grid">
  <div class="chart-panel">
    <div class="chart-head"><span class="chart-title">Cost Trend · ${sl(currentScope)}</span></div>
    <div class="chart-body"><canvas id="costTrendChart"></canvas></div>
  </div>
  <div class="chart-panel">
    <div class="chart-head"><span class="chart-title">Token Usage by Model</span></div>
    <div class="chart-body"><canvas id="modelBreakdownChart"></canvas></div>
  </div>
  <div class="chart-panel">
    <div class="chart-head"><span class="chart-title">Token Usage Timeline · ${sl(currentScope)}</span></div>
    <div class="chart-body"><canvas id="tokenTimelineChart"></canvas></div>
  </div>
  <div class="chart-panel">
    <div class="chart-head"><span class="chart-title">Spend Forecast</span></div>
    <div class="chart-body"><canvas id="forecastChart"></canvas><div class="forecast-annotation" id="forecastLabel"></div></div>
  </div>
</div>
```

**Step 3: Add `renderCharts()` function**

After the `render()` function, add a `renderCharts()` function that creates all 4 Chart.js instances. Call it at the end of `render()`.

The function should:
1. Destroy any existing chart instances (stored in a global array)
2. Get theme colors from CSS variables
3. Filter daily data based on current scope
4. Create each chart

Key implementation details:

**Cost Trend Chart:**
```javascript
function renderCharts() {
    // Destroy previous instances
    chartInstances.forEach(c => c.destroy());
    chartInstances = [];

    const style = getComputedStyle(document.documentElement);
    const orange = style.getPropertyValue('--orange').trim();
    const violet = style.getPropertyValue('--violet').trim();
    const cyan = style.getPropertyValue('--cyan').trim();
    const text2 = style.getPropertyValue('--text-2').trim();
    const text3 = style.getPropertyValue('--text-3').trim();
    const border = style.getPropertyValue('--border').trim();

    // Filter daily data by scope
    const claudeDaily = (d.claude && d.claude.daily) || [];
    const copilotDaily = (d.copilot && d.copilot.daily) || [];
    // ... filter by scope dates ...

    // Chart 1: Cost Trend
    // Chart 2: Model Breakdown
    // Chart 3: Token Timeline
    // Chart 4: Forecast
}
```

For the **forecast**: take the last 7 days of actual spend, compute average daily spend, extrapolate to end of month. Show "At this rate: ~$X/month" below the chart.

**Step 4: Call renderCharts() in render()**

At the end of the `render()` function (before the closing `}`), add:
```javascript
setTimeout(renderCharts, 0);
```

The `setTimeout` ensures the DOM is updated before Chart.js tries to find the canvas elements.

**Step 5: Run the server and verify**

```bash
python -m ai_usage --html
```

All 4 charts should render with real data, respond to scope/theme toggles.

**Step 6: Commit**

Commit: `feat: add 4 Chart.js visualization panels to dashboard`

---

### Task 7: Update tests and verify

**Files:**
- Modify: `tests/test_integration.py`

**Step 1: Add integration test for daily data in HTML**

```python
def test_html_output_contains_daily_data(tmp_path):
    cfg = Config(providers=["claude"], local_currency="USD")
    result = run_pipeline(cfg, overrides={
        "claude": {
            "stats_cache_path": FIXTURES / "stats-cache.json",
            "session_meta_path": FIXTURES / "session-meta",
        },
    })
    from ai_usage.output.html import render_html
    path = render_html(result, output_path=tmp_path / "dashboard.html", config=cfg)
    content = path.read_text()
    assert "costTrendChart" in content
    assert "modelBreakdownChart" in content
    assert "Chart" in content  # Chart.js is inlined
```

**Step 2: Run full test suite**

Run: `pytest -v`
All tests must pass.

**Step 3: Commit**

Commit: `test: add integration test for chart visualizations`
