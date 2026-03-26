# Model-Specific Distribution Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Show per-model cost breakdown and per-model token timeline in the HTML dashboard.

**Architecture:** Expose per-model granular data already collected by Claude and Copilot providers through `output/html.py` to the template. Add two new Chart.js panels (Cost by Model bar chart, Model Token Timeline stacked bar) and enhance the existing Model Breakdown doughnut to include Copilot models.

**Tech Stack:** Python (providers + html renderer), JavaScript/Chart.js (dashboard template)

---

### Task 1: Expose per-model daily tokens and input/output split from Claude provider

**Files:**
- Modify: `src/ai_usage/providers/claude.py:76-97` (dailyModelTokens + modelUsage loops)
- Test: `tests/test_provider_claude.py`

**Step 1: Write the failing test**

Add to `tests/test_provider_claude.py`:

```python
def test_claude_daily_tokens_by_model():
    provider = ClaudeProvider()
    result = provider.collect(
        stats_cache_path=FIXTURES / "stats-cache.json",
        session_meta_path=FIXTURES / "session-meta",
    )
    dtbm = result.metadata.get("daily_tokens_by_model")
    assert dtbm is not None
    assert "2026-03-20" in dtbm
    assert dtbm["2026-03-20"]["claude-opus-4-6"] == 50_000_000


def test_claude_model_input_output():
    provider = ClaudeProvider()
    result = provider.collect(
        stats_cache_path=FIXTURES / "stats-cache.json",
        session_meta_path=FIXTURES / "session-meta",
    )
    mio = result.metadata.get("model_input_output")
    assert mio is not None
    assert "claude-opus-4-6" in mio
    assert mio["claude-opus-4-6"]["input"] == 70_000_000
    assert mio["claude-opus-4-6"]["output"] == 8_400_000
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_provider_claude.py::test_claude_daily_tokens_by_model tests/test_provider_claude.py::test_claude_model_input_output -v`
Expected: FAIL

**Step 3: Write minimal implementation**

In `src/ai_usage/providers/claude.py`, add `daily_tokens_by_model: dict[str, dict[str, int]] = {}` and `model_input_output: dict[str, dict[str, int]] = {}` to the locals at the top of `collect()`.

Inside the `dailyModelTokens` loop (line ~83), after `models[model] += tc`, add:

```python
if day_key not in daily_tokens_by_model:
    daily_tokens_by_model[day_key] = {}
if model not in daily_tokens_by_model[day_key]:
    daily_tokens_by_model[day_key][model] = 0
daily_tokens_by_model[day_key][model] += tc
```

Inside the `modelUsage` loop (line ~95), change to:

```python
for model_name, usage in stats.get("modelUsage", {}).items():
    inp = int(usage.get("inputTokens") or 0)
    out = int(usage.get("outputTokens") or 0)
    all_time_input += inp
    all_time_output += out
    model_input_output[model_name] = {"input": inp, "output": out}
```

After the existing `metadata["tokens_by_model"]` line (line ~128), add:

```python
metadata["daily_tokens_by_model"] = daily_tokens_by_model
metadata["model_input_output"] = model_input_output
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_provider_claude.py -v`
Expected: ALL PASS

**Step 5: Commit**

```bash
git add src/ai_usage/providers/claude.py tests/test_provider_claude.py
git commit -m "feat: expose per-model daily tokens and input/output split from Claude provider"
```

---

### Task 2: Expose Copilot model counts in metadata

**Files:**
- Modify: `src/ai_usage/providers/copilot.py:232-233`
- Test: `tests/test_provider_copilot.py`

**Step 1: Write the failing test**

Add to `tests/test_provider_copilot.py`:

```python
def test_copilot_model_counts():
    provider = CopilotProvider()
    result = provider.collect(
        cli_session_path=Path("/nonexistent"),
        vscode_session_dirs=[FIXTURES / "copilot-sessions"],
        vscode_state_db_paths=[],
    )
    mc = result.metadata.get("model_counts")
    assert mc is not None
    assert "copilot/gpt-5.4" in mc
    assert mc["copilot/gpt-5.4"] >= 1
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_provider_copilot.py::test_copilot_model_counts -v`
Expected: FAIL

**Step 3: Write minimal implementation**

In `src/ai_usage/providers/copilot.py`, after the `metadata["favorite_model"] = favorite` line (line ~233), add:

```python
metadata["model_counts"] = dict(model_counter)
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_provider_copilot.py -v`
Expected: ALL PASS

**Step 5: Commit**

```bash
git add src/ai_usage/providers/copilot.py tests/test_provider_copilot.py
git commit -m "feat: expose Copilot model counts in provider metadata"
```

---

### Task 3: Pass new model data through html.py to template

**Files:**
- Modify: `src/ai_usage/output/html.py:252-293`
- Test: `tests/test_output_html.py`

**Step 1: Write the failing test**

Add to `tests/test_output_html.py`:

```python
def test_template_data_includes_model_distribution(sample_result, sample_config):
    """Verify new model distribution fields are passed to template."""
    from ai_usage.output.html import _build_template_data
    data = _build_template_data(sample_result, sample_config)
    # Claude model data
    assert "daily_tokens_by_model" in data["claude"]
    assert "model_input_output" in data["claude"]
    # Copilot model data
    assert "model_counts" in data["copilot"]
```

Note: If `sample_result` / `sample_config` fixtures don't exist in this test file, check `tests/test_output_html.py` for existing fixtures and adapt. The test needs a `DashboardResult` with Claude and Copilot providers that have the new metadata fields.

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_output_html.py::test_template_data_includes_model_distribution -v`
Expected: FAIL

**Step 3: Write minimal implementation**

In `src/ai_usage/output/html.py`, in the `_build_template_data` function:

After line 258 (`claude_tokens_by_model = claude_pr.metadata.get("tokens_by_model", {})`), add:

```python
claude_daily_tokens_by_model = claude_pr.metadata.get("daily_tokens_by_model", {})
claude_model_input_output = claude_pr.metadata.get("model_input_output", {})
```

Add defaults before the `if claude_pr:` block:

```python
claude_daily_tokens_by_model = {}
claude_model_input_output = {}
```

In the `copilot` section of the return dict (line ~284), add:

```python
"model_counts": copilot_pr.metadata.get("model_counts", {}) if copilot_pr else {},
```

In the `claude` section of the return dict (line ~293), add:

```python
"daily_tokens_by_model": claude_daily_tokens_by_model,
"model_input_output": claude_model_input_output,
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_output_html.py -v`
Expected: ALL PASS

**Step 5: Commit**

```bash
git add src/ai_usage/output/html.py tests/test_output_html.py
git commit -m "feat: pass model distribution data through to dashboard template"
```

---

### Task 4: Enhance Model Breakdown doughnut to include Copilot models

**Files:**
- Modify: `src/ai_usage/templates/dashboard.html:680-689`

**Step 1: Update the doughnut chart code**

Replace the Model Breakdown doughnut section (lines 680-689) with:

```javascript
// 2. Model Breakdown (Doughnut) — Claude tokens + Copilot message counts
const modelCtx=document.getElementById('modelBreakdownChart');
if(modelCtx){
  const claudeTbm=(d.claude&&d.claude.tokens_by_model)||{};
  const copilotMc=(d.copilot&&d.copilot.model_counts)||{};
  const combined={};
  for(const[m,v]of Object.entries(claudeTbm))combined[m]=(combined[m]||0)+v;
  for(const[m,v]of Object.entries(copilotMc))combined[m]=(combined[m]||0)+v;
  const modelNames=Object.keys(combined);
  const modelValues=Object.values(combined);
  const palette=[violet,orange,cyan,green,'#f59e0b','#ec4899','#8b5cf6','#06b6d4'];
  const bgColors=modelNames.map((_,i)=>palette[i%palette.length]);
  chartInstances.push(new Chart(modelCtx,{type:'doughnut',data:{labels:modelNames.map(n=>n.replace('claude-','').replace('copilot/','')),datasets:[{data:modelValues,backgroundColor:bgColors,borderWidth:0}]},options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{position:'right',labels:{color:text2,font:{family:'DM Mono',size:10},padding:12}},tooltip:{callbacks:{label:ctx=>{const v=ctx.parsed;const name=modelNames[ctx.dataIndex]||'';const unit=name.startsWith('copilot')?'msgs':'tokens';return ' '+fmtTok(v)+' '+unit;}}}}}}));
}
```

**Step 2: Manually test**

Reload dashboard at `http://localhost:9120` and verify both Claude and Copilot models appear in the doughnut.

**Step 3: Commit**

```bash
git add src/ai_usage/templates/dashboard.html
git commit -m "feat: include Copilot models in Model Breakdown doughnut"
```

---

### Task 5: Add Cost by Model horizontal bar chart

**Files:**
- Modify: `src/ai_usage/templates/dashboard.html` (add canvas in chart grid + render logic)

**Step 1: Add canvas element**

In the charts grid section (after the forecast chart panel, before the closing `</div>` of `charts-grid`, around line 612), add:

```html
<div class="chart-panel">
  <div class="chart-head"><span class="chart-title">Cost by Model</span></div>
  <div class="chart-body"><canvas id="costByModelChart"></canvas></div>
</div>
```

**Step 2: Add chart rendering logic**

After the forecast chart code block (after the closing `}` of the forecast section, around line 740), add:

```javascript
// 5. Cost by Model (Horizontal Bar)
const cbmCtx=document.getElementById('costByModelChart');
if(cbmCtx){
  const mio=(d.claude&&d.claude.model_input_output)||{};
  const claudeTbm=(d.claude&&d.claude.tokens_by_model)||{};
  const copilotMc=(d.copilot&&d.copilot.model_counts)||{};
  const PRICING={'claude-opus-4':[5,25],'claude-opus':[15,75],'claude-sonnet-4':[3,15],'claude-sonnet-3-7':[3,15],'claude-sonnet-3-5':[3,15],'claude-sonnet':[3,15],'claude-haiku-4':[0.8,4],'claude-haiku':[0.25,1.25],'claude-3-opus':[15,75],'claude-3-5-sonnet':[3,15],'claude-3-haiku':[0.25,1.25]};
  function getRate(m){const ml=m.toLowerCase();for(const[f,r]of Object.entries(PRICING)){if(ml.includes(f))return r;}return[5,25];}
  const costEntries=[];
  // Claude models
  for(const[model,tokens]of Object.entries(claudeTbm)){
    const rates=getRate(model);
    let inp,out;
    if(mio[model]){inp=mio[model].input;out=mio[model].output;}
    else{inp=tokens;out=tokens*ratio;}
    const cost=(inp/1e6)*rates[0]+(out/1e6)*rates[1];
    costEntries.push({name:model.replace('claude-',''),cost,provider:'claude'});
  }
  // Copilot models — proportional share of total copilot cost
  const totalCopMsgs=Object.values(copilotMc).reduce((a,b)=>a+b,0);
  const copBill=fs((d.copilot&&d.copilot.billing)||[],'all');
  const totalCopUsd=copBill.total_usd_est||0;
  if(totalCopMsgs>0){
    for(const[model,count]of Object.entries(copilotMc)){
      const cost=(count/totalCopMsgs)*totalCopUsd;
      costEntries.push({name:model.replace('copilot/',''),cost,provider:'copilot'});
    }
  }
  costEntries.sort((a,b)=>b.cost-a.cost);
  const cbmLabels=costEntries.map(e=>e.name);
  const cbmData=costEntries.map(e=>e.cost);
  const cbmColors=costEntries.map(e=>e.provider==='claude'?violet:orange);
  chartInstances.push(new Chart(cbmCtx,{type:'bar',data:{labels:cbmLabels,datasets:[{data:cbmData,backgroundColor:cbmColors,borderRadius:3}]},options:{indexAxis:'y',responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false},tooltip:{callbacks:{label:ctx=>'$'+ctx.parsed.x.toFixed(2)}}},scales:{x:{ticks:{color:tickColor,font:{family:'DM Mono',size:9},callback:v=>'$'+v.toLocaleString()},grid:{color:gridColor,lineWidth:0.5}},y:{ticks:{color:text2,font:{family:'DM Mono',size:10}},grid:{display:false}}}}}));
}
```

**Step 3: Manually test**

Reload dashboard. Verify horizontal bars show cost per model, Claude models in violet, Copilot in orange.

**Step 4: Commit**

```bash
git add src/ai_usage/templates/dashboard.html
git commit -m "feat: add Cost by Model horizontal bar chart"
```

---

### Task 6: Add Model Token Timeline stacked bar chart

**Files:**
- Modify: `src/ai_usage/templates/dashboard.html` (add canvas + render logic)

**Step 1: Add canvas element**

In the charts grid (after the Cost by Model panel), add:

```html
<div class="chart-panel">
  <div class="chart-head"><span class="chart-title">Model Token Timeline (Claude) &middot; ${sl(currentScope)}</span></div>
  <div class="chart-body"><canvas id="modelTokenTimelineChart"></canvas></div>
</div>
```

**Step 2: Add chart rendering logic**

After the Cost by Model chart code, add:

```javascript
// 6. Model Token Timeline (Claude — stacked bar by model per day)
const mttCtx=document.getElementById('modelTokenTimelineChart');
if(mttCtx){
  const dtbm=(d.claude&&d.claude.daily_tokens_by_model)||{};
  const allModels=new Set();
  const filteredDates=Object.keys(dtbm).filter(inScope).sort();
  filteredDates.forEach(dt=>{Object.keys(dtbm[dt]||{}).forEach(m=>allModels.add(m));});
  const modelList=[...allModels];
  const palette2=[violet,orange,cyan,green,'#f59e0b','#ec4899','#8b5cf6','#06b6d4'];
  const datasets=modelList.map((model,i)=>({
    label:model.replace('claude-',''),
    data:filteredDates.map(dt=>(dtbm[dt]&&dtbm[dt][model])||0),
    backgroundColor:palette2[i%palette2.length]+'cc',
    borderRadius:2
  }));
  const labels=filteredDates.map(dt=>{const p=dt.split('-');return p[2]+'/'+p[1];});
  chartInstances.push(new Chart(mttCtx,{type:'bar',data:{labels,datasets},options:{...commonOpts,plugins:{...commonOpts.plugins,tooltip:{callbacks:{label:ctx=>ctx.dataset.label+': '+fmtTok(ctx.parsed.y)}}},scales:{...commonOpts.scales,x:{...commonOpts.scales.x,stacked:true},y:{...commonOpts.scales.y,stacked:true,ticks:{...commonOpts.scales.y.ticks,callback:v=>fmtTok(v)}}}}}));
}
```

**Step 3: Manually test**

Reload dashboard. Verify stacked bars show daily token usage per Claude model, respecting the scope filter.

**Step 4: Commit**

```bash
git add src/ai_usage/templates/dashboard.html
git commit -m "feat: add Model Token Timeline stacked bar chart"
```

---

### Task 7: Update chart grid layout to 2x3

**Files:**
- Modify: `src/ai_usage/templates/dashboard.html` (CSS for `.charts-grid`)

**Step 1: Find and update the CSS**

The `.charts-grid` class likely has `grid-template-columns: 1fr 1fr` (2 columns). Update if needed to ensure 6 panels display in a 2x3 grid. If the existing CSS already uses a flexible grid, this may need no change — verify visually.

**Step 2: Manually test**

Reload. Verify all 6 charts display in a 2-column, 3-row grid.

**Step 3: Commit (if changes needed)**

```bash
git add src/ai_usage/templates/dashboard.html
git commit -m "style: adjust chart grid for 6 panels"
```

---

### Task 8: Run full test suite

**Step 1: Run all tests**

Run: `pytest -v`
Expected: ALL PASS

**Step 2: Fix any failures**

If anything fails, fix and re-run.

**Step 3: Final commit if needed**

```bash
git commit -m "fix: address test failures from model distribution feature"
```
