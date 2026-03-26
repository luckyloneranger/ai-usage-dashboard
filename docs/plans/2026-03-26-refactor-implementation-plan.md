# Modular Package Refactor — Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Refactor `copilot-usage-dashboard.py` into a modular Python package (`ai_usage`) with pluggable providers, multiple output formats, config file support, and cross-platform paths.

**Architecture:** Provider protocol collects usage data → billing engine estimates costs → output renderers format results. Config loaded from TOML file + env vars + CLI flags. Frozen dataclasses throughout.

**Tech Stack:** Python 3.9+, click (CLI), rich (terminal output), Jinja2 (HTML), tomli/tomllib (config), pytest (tests)

---

### Task 1: Project Scaffolding & Package Setup

**Files:**
- Create: `pyproject.toml`
- Create: `src/ai_usage/__init__.py`
- Create: `src/ai_usage/__main__.py`
- Create: `src/ai_usage/providers/__init__.py`
- Create: `src/ai_usage/billing/__init__.py`
- Create: `src/ai_usage/output/__init__.py`
- Create: `src/ai_usage/templates/` (empty dir)
- Create: `tests/__init__.py`
- Create: `tests/conftest.py`

**Step 1: Create pyproject.toml**

```toml
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "ai-usage-dashboard"
version = "0.1.0"
description = "Track AI tool usage (GitHub Copilot, Claude Code) with billing estimates"
readme = "README.md"
requires-python = ">=3.9"
license = "MIT"
dependencies = [
    "click>=8.0",
    "rich>=13.0",
    "Jinja2>=3.1",
    "tomli>=2.0; python_version < '3.11'",
]

[project.optional-dependencies]
dev = [
    "pytest>=7.0",
    "pytest-tmp-files>=0.0.2",
]

[project.scripts]
ai-usage = "ai_usage.cli:main"

[tool.hatch.build.targets.wheel]
packages = ["src/ai_usage"]

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["src"]
```

**Step 2: Create directory structure and __init__.py files**

```bash
mkdir -p src/ai_usage/providers src/ai_usage/billing src/ai_usage/output src/ai_usage/templates tests/fixtures/session-meta tests/fixtures/copilot-sessions
```

`src/ai_usage/__init__.py`:
```python
"""AI Usage Dashboard — track Copilot & Claude Code usage with billing estimates."""

__version__ = "0.1.0"
```

`src/ai_usage/__main__.py`:
```python
from ai_usage.cli import main

main()
```

All other `__init__.py` files: empty.

`tests/conftest.py`:
```python
"""Shared test fixtures."""

from pathlib import Path

import pytest

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def fixtures_dir():
    return FIXTURES_DIR
```

**Step 3: Install in dev mode and verify**

Run: `pip install -e ".[dev]"`
Expected: Installs successfully.

Run: `python -m ai_usage --help`
Expected: Fails with `ModuleNotFoundError` for `ai_usage.cli` (not created yet). This confirms the package is importable.

**Step 4: Commit**

```bash
git add pyproject.toml src/ tests/
git commit -m "chore: scaffold package structure with pyproject.toml"
```

---

### Task 2: Data Models

**Files:**
- Create: `src/ai_usage/models.py`
- Create: `tests/test_models.py`

**Step 1: Write the failing test**

`tests/test_models.py`:
```python
from ai_usage.models import UsageBucket, BillingEstimate, ProviderResult, DashboardResult
from datetime import datetime, timezone


def test_usage_bucket_defaults():
    b = UsageBucket(sessions=5, tokens=1000)
    assert b.sessions == 5
    assert b.tokens == 1000
    assert b.messages == 0
    assert b.tool_calls == 0
    assert b.active_days == 0
    assert b.favorite_model is None


def test_usage_bucket_is_frozen():
    b = UsageBucket(sessions=1, tokens=100)
    try:
        b.sessions = 2
        assert False, "Should have raised FrozenInstanceError"
    except AttributeError:
        pass


def test_billing_estimate():
    e = BillingEstimate(
        scope="month",
        est_input_tokens=1_000_000.0,
        est_output_tokens=120_000.0,
        total_usd=17.0,
        total_local=1564.0,
        local_currency="INR",
    )
    assert e.scope == "month"
    assert e.total_usd == 17.0
    assert e.local_currency == "INR"


def test_usage_bucket_add():
    a = UsageBucket(sessions=3, tokens=100, messages=10)
    b = UsageBucket(sessions=2, tokens=50, messages=5)
    c = a + b
    assert c.sessions == 5
    assert c.tokens == 150
    assert c.messages == 15


def test_provider_result_creation():
    r = ProviderResult(
        provider_name="test",
        metadata={},
        summary={"all": UsageBucket(sessions=1, tokens=100)},
        monthly={},
        billing_summary=[],
        billing_monthly=[],
        warnings=[],
    )
    assert r.provider_name == "test"


def test_dashboard_result_creation():
    d = DashboardResult(
        providers=[],
        combined_billing=[],
        generated_at=datetime.now(timezone.utc),
        warnings=[],
        fx_rate=91.99,
        local_currency="INR",
    )
    assert d.fx_rate == 91.99
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_models.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'ai_usage.models'`

**Step 3: Write implementation**

`src/ai_usage/models.py`:
```python
"""Data models for AI usage tracking."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


SCOPES = ("month", "year", "all")


@dataclass(frozen=True)
class UsageBucket:
    """Aggregated usage stats for a scope or month."""

    sessions: int
    tokens: int
    messages: int = 0
    tool_calls: int = 0
    active_days: int = 0
    favorite_model: str | None = None

    def __add__(self, other: UsageBucket) -> UsageBucket:
        return UsageBucket(
            sessions=self.sessions + other.sessions,
            tokens=self.tokens + other.tokens,
            messages=self.messages + other.messages,
            tool_calls=self.tool_calls + other.tool_calls,
            active_days=self.active_days + other.active_days,
            favorite_model=self.favorite_model or other.favorite_model,
        )


@dataclass(frozen=True)
class BillingEstimate:
    """Cost estimate for a scope or month."""

    scope: str
    est_input_tokens: float
    est_output_tokens: float
    total_usd: float
    total_local: float
    local_currency: str = "USD"


@dataclass(frozen=True)
class ProviderResult:
    """Collected and billed data from a single provider."""

    provider_name: str
    metadata: dict
    summary: dict[str, UsageBucket]
    monthly: dict[str, UsageBucket]
    billing_summary: list[BillingEstimate]
    billing_monthly: list[BillingEstimate]
    warnings: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class DashboardResult:
    """Complete result ready for rendering."""

    providers: list[ProviderResult]
    combined_billing: list[BillingEstimate]
    generated_at: datetime
    warnings: list[str]
    fx_rate: float
    local_currency: str
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_models.py -v`
Expected: All 6 tests PASS

**Step 5: Commit**

```bash
git add src/ai_usage/models.py tests/test_models.py
git commit -m "feat: add data models (UsageBucket, BillingEstimate, ProviderResult, DashboardResult)"
```

---

### Task 3: Helpers Module

**Files:**
- Create: `src/ai_usage/helpers.py`
- Create: `tests/test_helpers.py`

**Step 1: Write the failing test**

`tests/test_helpers.py`:
```python
from datetime import datetime, timezone
from ai_usage.helpers import parse_ts, ts_from_ms, month_key, scope_names, safe_json_for_html


def test_parse_ts_iso_z():
    dt = parse_ts("2026-03-15T10:30:00Z")
    assert dt.year == 2026
    assert dt.month == 3
    assert dt.tzinfo is not None


def test_parse_ts_iso_offset():
    dt = parse_ts("2026-03-15T10:30:00+05:30")
    assert dt is not None


def test_parse_ts_none():
    assert parse_ts(None) is None
    assert parse_ts("") is None
    assert parse_ts("garbage") is None


def test_ts_from_ms():
    # 2026-01-01T00:00:00Z in ms
    dt = ts_from_ms(1767225600000)
    assert dt.year == 2026
    assert dt.month == 1


def test_ts_from_ms_none():
    assert ts_from_ms(None) is None
    assert ts_from_ms(0) is None


def test_month_key():
    dt = datetime(2026, 3, 15, tzinfo=timezone.utc)
    assert month_key(dt) == "2026-03"


def test_scope_names_current_month(monkeypatch):
    import ai_usage.helpers as h
    fake_now = datetime(2026, 3, 26, tzinfo=timezone.utc)
    monkeypatch.setattr(h, "NOW", fake_now)
    ts = datetime(2026, 3, 10, tzinfo=timezone.utc)
    names = scope_names(ts)
    assert "all" in names
    assert "year" in names
    assert "month" in names


def test_scope_names_past_year(monkeypatch):
    import ai_usage.helpers as h
    fake_now = datetime(2026, 3, 26, tzinfo=timezone.utc)
    monkeypatch.setattr(h, "NOW", fake_now)
    ts = datetime(2025, 6, 10, tzinfo=timezone.utc)
    names = scope_names(ts)
    assert names == ["all"]


def test_safe_json_for_html():
    result = safe_json_for_html({"key": "<script>alert('xss')</script>"})
    assert "<" not in result
    assert ">" not in result
    assert "\\u003c" in result
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_helpers.py -v`
Expected: FAIL with `ModuleNotFoundError`

**Step 3: Write implementation**

`src/ai_usage/helpers.py`:
```python
"""Shared utility functions — timestamp parsing, scope logic, HTML escaping."""

from __future__ import annotations

import json
from datetime import datetime, timezone

NOW = datetime.now(timezone.utc)


def parse_ts(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        if value.endswith("Z"):
            value = value[:-1] + "+00:00"
        dt = datetime.fromisoformat(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def ts_from_ms(ms: int | None) -> datetime | None:
    if not ms:
        return None
    try:
        return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc)
    except Exception:
        return None


def month_key(ts: datetime) -> str:
    return f"{ts.year:04d}-{ts.month:02d}"


def scope_names(ts: datetime) -> list[str]:
    names = ["all"]
    if ts.year == NOW.year:
        names.append("year")
    if ts.year == NOW.year and ts.month == NOW.month:
        names.append("month")
    return names


def month_keys_for_scope(monthly_keys: list[str], scope: str) -> list[str]:
    if scope == "month":
        key = f"{NOW.year:04d}-{NOW.month:02d}"
        return [key] if key in monthly_keys else []
    if scope == "year":
        prefix = f"{NOW.year:04d}-"
        return [key for key in monthly_keys if key.startswith(prefix)]
    return list(monthly_keys)


def safe_json_for_html(value: object) -> str:
    return (
        json.dumps(value)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_helpers.py -v`
Expected: All 9 tests PASS

**Step 5: Commit**

```bash
git add src/ai_usage/helpers.py tests/test_helpers.py
git commit -m "feat: add helpers module (timestamp parsing, scope logic, HTML escaping)"
```

---

### Task 4: Config System

**Files:**
- Create: `src/ai_usage/config.py`
- Create: `tests/test_config.py`
- Create: `tests/fixtures/config.toml`

**Step 1: Write the failing test**

`tests/fixtures/config.toml`:
```toml
[general]
local_currency = "EUR"
fx_fallback_rate = 0.92
providers = ["copilot", "claude"]

[copilot]
enterprise_seat_usd_per_month = 39.0

[claude]
output_input_ratio = 0.15
```

`tests/test_config.py`:
```python
from pathlib import Path
from ai_usage.config import Config, load_config

FIXTURES = Path(__file__).parent / "fixtures"


def test_default_config():
    cfg = Config()
    assert cfg.local_currency == "USD"
    assert cfg.providers == ["copilot", "claude", "mai"]
    assert cfg.copilot_enterprise_seat_usd_per_month == 39.0
    assert cfg.claude_output_input_ratio == 0.12


def test_load_from_toml():
    cfg = load_config(config_path=FIXTURES / "config.toml")
    assert cfg.local_currency == "EUR"
    assert cfg.fx_fallback_rate == 0.92
    assert cfg.providers == ["copilot", "claude"]
    assert cfg.claude_output_input_ratio == 0.15


def test_env_var_override(monkeypatch):
    monkeypatch.setenv("COPILOT_ENTERPRISE_SEAT_USD_PER_MONTH", "59")
    cfg = load_config(config_path=FIXTURES / "config.toml")
    assert cfg.copilot_enterprise_seat_usd_per_month == 59.0


def test_cli_override():
    cfg = load_config(
        config_path=FIXTURES / "config.toml",
        cli_overrides={"local_currency": "GBP", "providers": ["claude"]},
    )
    assert cfg.local_currency == "GBP"
    assert cfg.providers == ["claude"]


def test_missing_config_file_uses_defaults():
    cfg = load_config(config_path=Path("/nonexistent/config.toml"))
    assert cfg.local_currency == "USD"
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_config.py -v`
Expected: FAIL with `ModuleNotFoundError`

**Step 3: Write implementation**

`src/ai_usage/config.py`:
```python
"""Configuration loading: CLI flags > env vars > TOML file > defaults."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

if sys.version_info >= (3, 11):
    import tomllib
else:
    try:
        import tomli as tomllib
    except ImportError:
        tomllib = None  # type: ignore[assignment]

DEFAULT_CONFIG_PATH = Path.home() / ".ai-usage" / "config.toml"

# Mapping: env var name -> (config field name, type)
_ENV_VARS: dict[str, tuple[str, type]] = {
    "COPILOT_ENTERPRISE_SEAT_USD_PER_MONTH": ("copilot_enterprise_seat_usd_per_month", float),
    "COPILOT_PREMIUM_REQUEST_USD": ("copilot_premium_request_usd", float),
    "COPILOT_ENTERPRISE_INCLUDED_REQUESTS_PER_MONTH": ("copilot_included_requests_per_month", float),
    "COPILOT_GPT54_XHIGH_MULTIPLIER": ("copilot_gpt54_xhigh_multiplier", float),
    "CLAUDE_OPUS46_INPUT_USD_PER_MTOK": ("claude_input_usd_per_mtok", float),
    "CLAUDE_OPUS46_OUTPUT_USD_PER_MTOK": ("claude_output_usd_per_mtok", float),
    "CLAUDE_OUTPUT_INPUT_RATIO": ("claude_output_input_ratio", float),
    "USD_INR_FALLBACK_30D": ("fx_fallback_rate", float),
}


@dataclass
class Config:
    """Application configuration with sensible defaults."""

    # General
    local_currency: str = "USD"
    fx_fallback_rate: float = 85.0
    providers: list[str] = field(default_factory=lambda: ["copilot", "claude", "mai"])

    # Copilot billing
    copilot_enterprise_seat_usd_per_month: float = 39.0
    copilot_premium_request_usd: float = 0.04
    copilot_included_requests_per_month: float = 1000.0
    copilot_gpt54_xhigh_multiplier: float = 50.0

    # Claude billing
    claude_output_input_ratio: float = 0.12
    claude_input_usd_per_mtok: float | None = None
    claude_output_usd_per_mtok: float | None = None

    # Runtime (set by CLI, not from config file)
    scope: str | None = None
    output_format: str = "terminal"
    output_path: str | None = None
    no_open: bool = False


def load_config(
    config_path: Path | None = None,
    cli_overrides: dict | None = None,
) -> Config:
    """Load config with priority: cli_overrides > env vars > TOML file > defaults."""
    cfg = Config()
    path = config_path or DEFAULT_CONFIG_PATH

    # Layer 1: TOML file
    if path.exists() and tomllib is not None:
        with open(path, "rb") as f:
            data = tomllib.load(f)
        general = data.get("general", {})
        copilot = data.get("copilot", {})
        claude = data.get("claude", {})
        _apply_section(cfg, general, {
            "local_currency": str, "fx_fallback_rate": float, "providers": list,
        })
        _apply_section(cfg, copilot, {
            "enterprise_seat_usd_per_month": ("copilot_enterprise_seat_usd_per_month", float),
            "premium_request_usd": ("copilot_premium_request_usd", float),
            "included_requests_per_month": ("copilot_included_requests_per_month", float),
            "gpt54_xhigh_multiplier": ("copilot_gpt54_xhigh_multiplier", float),
        })
        _apply_section(cfg, claude, {
            "output_input_ratio": ("claude_output_input_ratio", float),
            "input_usd_per_mtok": ("claude_input_usd_per_mtok", float),
            "output_usd_per_mtok": ("claude_output_usd_per_mtok", float),
        })

    # Layer 2: Environment variables
    for env_name, (field_name, cast) in _ENV_VARS.items():
        val = os.environ.get(env_name)
        if val is not None:
            setattr(cfg, field_name, cast(val))

    # Layer 3: CLI overrides
    if cli_overrides:
        for key, value in cli_overrides.items():
            if hasattr(cfg, key) and value is not None:
                setattr(cfg, key, value)

    return cfg


def _apply_section(cfg: Config, data: dict, mapping: dict) -> None:
    for toml_key, target in mapping.items():
        if toml_key not in data:
            continue
        if isinstance(target, tuple):
            field_name, cast = target
        else:
            field_name = toml_key
            cast = target
        setattr(cfg, field_name, cast(data[toml_key]))
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_config.py -v`
Expected: All 5 tests PASS

**Step 5: Commit**

```bash
git add src/ai_usage/config.py tests/test_config.py tests/fixtures/config.toml
git commit -m "feat: add config system (TOML file + env vars + CLI overrides)"
```

---

### Task 5: Pricing & FX Modules

**Files:**
- Create: `src/ai_usage/billing/pricing.py`
- Create: `src/ai_usage/billing/fx.py`
- Create: `tests/test_billing.py`

**Step 1: Write the failing test**

`tests/test_billing.py`:
```python
from ai_usage.billing.pricing import detect_pricing, MODEL_PRICING
from ai_usage.billing.fx import fetch_fx_rate


def test_detect_opus_4():
    in_r, out_r = detect_pricing("claude-opus-4-6")
    assert in_r == 5.0
    assert out_r == 25.0


def test_detect_sonnet_4():
    in_r, out_r = detect_pricing("claude-sonnet-4-6")
    assert in_r == 3.0
    assert out_r == 15.0


def test_detect_haiku():
    in_r, out_r = detect_pricing("claude-haiku-4-5")
    assert in_r == 0.8
    assert out_r == 4.0


def test_detect_unknown_falls_back():
    in_r, out_r = detect_pricing("some-unknown-model")
    # Falls back to default (opus 4 rates)
    assert in_r == 5.0
    assert out_r == 25.0


def test_detect_none():
    in_r, out_r = detect_pricing(None)
    assert in_r == 5.0


def test_fx_fallback():
    rate = fetch_fx_rate("XYZ", fallback=42.0, timeout=0.001)
    # Unknown currency or timeout → fallback
    assert rate == 42.0


def test_fx_usd_to_usd():
    rate = fetch_fx_rate("USD", fallback=1.0)
    assert rate == 1.0
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_billing.py -v`
Expected: FAIL with `ModuleNotFoundError`

**Step 3: Write pricing.py**

`src/ai_usage/billing/pricing.py`:
```python
"""Claude model pricing table and detection."""

from __future__ import annotations

# model_name_fragment -> (input $/MTok, output $/MTok)
MODEL_PRICING: dict[str, tuple[float, float]] = {
    "claude-opus-4":     (5.0,  25.0),
    "claude-opus":       (15.0, 75.0),
    "claude-sonnet-4":   (3.0,  15.0),
    "claude-sonnet-3-7": (3.0,  15.0),
    "claude-sonnet-3-5": (3.0,  15.0),
    "claude-sonnet":     (3.0,  15.0),
    "claude-haiku-4":    (0.8,  4.0),
    "claude-haiku":      (0.25, 1.25),
    "claude-3-opus":     (15.0, 75.0),
    "claude-3-5-sonnet": (3.0,  15.0),
    "claude-3-haiku":    (0.25, 1.25),
}

DEFAULT_RATES = (5.0, 25.0)  # Opus 4.x


def detect_pricing(model_name: str | None) -> tuple[float, float]:
    """Return (input_usd_per_mtok, output_usd_per_mtok) for a model name."""
    if not model_name:
        return DEFAULT_RATES
    ml = model_name.lower()
    for fragment, rates in MODEL_PRICING.items():
        if fragment in ml:
            return rates
    return DEFAULT_RATES
```

**Step 4: Write fx.py**

`src/ai_usage/billing/fx.py`:
```python
"""Currency conversion — fetches FX rate from frankfurter.app with fallback."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from urllib.request import urlopen


def fetch_fx_rate(
    target_currency: str,
    fallback: float,
    timeout: float = 10.0,
) -> dict:
    """Fetch 30-day average USD→target rate. Returns dict with rate + metadata."""
    if target_currency.upper() == "USD":
        return {
            "rate": 1.0,
            "source": "identity",
            "used_fallback": False,
        }

    now = datetime.now(timezone.utc)
    end_date = (now - timedelta(days=1)).date()
    start_date = end_date - timedelta(days=29)
    currency = target_currency.upper()
    url = (
        f"https://api.frankfurter.app/{start_date.isoformat()}"
        f"..{end_date.isoformat()}?from=USD&to={currency}"
    )
    try:
        with urlopen(url, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
        values = [
            day[currency]
            for day in payload.get("rates", {}).values()
            if currency in day
        ]
        if values:
            return {
                "rate": sum(values) / len(values),
                "source": "frankfurter.app",
                "window_start": str(start_date),
                "window_end": str(end_date),
                "used_fallback": False,
            }
    except Exception:
        pass

    return {
        "rate": fallback,
        "source": "fallback",
        "used_fallback": True,
    }
```

**Step 5: Run test to verify it passes**

Run: `pytest tests/test_billing.py -v`
Expected: All 7 tests PASS

**Step 6: Commit**

```bash
git add src/ai_usage/billing/pricing.py src/ai_usage/billing/fx.py tests/test_billing.py
git commit -m "feat: add billing pricing detection and FX rate fetching"
```

---

### Task 6: Provider Protocol & Claude Provider

**Files:**
- Create: `src/ai_usage/providers/base.py`
- Create: `src/ai_usage/providers/claude.py`
- Create: `tests/fixtures/stats-cache.json`
- Create: `tests/fixtures/session-meta/session1.json`
- Create: `tests/test_provider_claude.py`

**Step 1: Create test fixtures**

`tests/fixtures/stats-cache.json`:
```json
{
  "lastComputedDate": "2026-03-25",
  "firstSessionDate": "2026-02-27T09:05:33.315Z",
  "dailyActivity": [
    {
      "date": "2026-03-20",
      "sessionCount": 3,
      "messageCount": 150,
      "toolCallCount": 42
    },
    {
      "date": "2026-03-21",
      "sessionCount": 2,
      "messageCount": 80,
      "toolCallCount": 20
    }
  ],
  "dailyModelTokens": [
    {
      "date": "2026-03-20",
      "tokensByModel": {"claude-opus-4-6": 50000000}
    },
    {
      "date": "2026-03-21",
      "tokensByModel": {"claude-opus-4-6": 30000000}
    }
  ],
  "modelUsage": {
    "claude-opus-4-6": {
      "inputTokens": 70000000,
      "outputTokens": 8400000
    }
  }
}
```

`tests/fixtures/session-meta/session1.json`:
```json
{
  "start_time": "2026-03-20T10:00:00Z",
  "input_tokens": 45000000,
  "output_tokens": 5400000
}
```

**Step 2: Write the failing test**

`tests/test_provider_claude.py`:
```python
from pathlib import Path
from ai_usage.providers.claude import ClaudeProvider
from ai_usage.config import Config

FIXTURES = Path(__file__).parent / "fixtures"


def test_claude_collect(monkeypatch):
    provider = ClaudeProvider()
    result = provider.collect(
        stats_cache_path=FIXTURES / "stats-cache.json",
        session_meta_path=FIXTURES / "session-meta",
    )
    assert result.provider_name == "claude"
    assert "all" in result.summary
    assert result.summary["all"].sessions == 5  # 3 + 2
    assert result.summary["all"].tokens == 80_000_000  # 50M + 30M
    assert result.summary["all"].messages == 230  # 150 + 80


def test_claude_collect_missing_cache():
    provider = ClaudeProvider()
    result = provider.collect(
        stats_cache_path=Path("/nonexistent/stats-cache.json"),
        session_meta_path=Path("/nonexistent/session-meta"),
    )
    assert result.provider_name == "claude"
    assert result.summary["all"].sessions == 0


def test_claude_estimate_billing():
    provider = ClaudeProvider()
    result = provider.collect(
        stats_cache_path=FIXTURES / "stats-cache.json",
        session_meta_path=FIXTURES / "session-meta",
    )
    cfg = Config()
    billing = provider.estimate_billing(result, fx_rate=91.99, config=cfg)
    assert len(billing) > 0
    # All-time billing should have a positive USD estimate
    all_bill = next(b for b in billing if b.scope == "all")
    assert all_bill.total_usd > 0
```

**Step 3: Run test to verify it fails**

Run: `pytest tests/test_provider_claude.py -v`
Expected: FAIL with `ModuleNotFoundError`

**Step 4: Write provider base protocol**

`src/ai_usage/providers/base.py`:
```python
"""Provider protocol — interface all providers implement."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from ai_usage.config import Config
from ai_usage.models import BillingEstimate, ProviderResult


@runtime_checkable
class Provider(Protocol):
    name: str

    def collect(self, **kwargs) -> ProviderResult: ...

    def estimate_billing(
        self, result: ProviderResult, fx_rate: float, config: Config
    ) -> list[BillingEstimate]: ...
```

**Step 5: Write Claude provider**

`src/ai_usage/providers/claude.py`:
```python
"""Claude Code provider — reads stats-cache.json and session-meta."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from ai_usage.billing.pricing import detect_pricing
from ai_usage.config import Config
from ai_usage.helpers import month_key, month_keys_for_scope, parse_ts, scope_names
from ai_usage.models import SCOPES, BillingEstimate, ProviderResult, UsageBucket

STALE_CACHE_DAYS = 7


class ClaudeProvider:
    name = "claude"

    def collect(
        self,
        stats_cache_path: Path | None = None,
        session_meta_path: Path | None = None,
    ) -> ProviderResult:
        if stats_cache_path is None:
            stats_cache_path = Path.home() / ".claude" / "stats-cache.json"
        if session_meta_path is None:
            session_meta_path = Path.home() / ".claude" / "usage-data" / "session-meta"

        sessions = {s: 0 for s in SCOPES}
        messages = {s: 0 for s in SCOPES}
        tool_calls = {s: 0 for s in SCOPES}
        active_days = {s: 0 for s in SCOPES}
        tokens = {s: 0 for s in SCOPES}
        models: Counter = Counter()
        monthly_data: dict[str, dict] = {}
        metadata: dict = {}
        warnings: list[str] = []

        all_time_input = 0
        all_time_output = 0

        if stats_cache_path.exists():
            try:
                stats = json.loads(stats_cache_path.read_text(encoding="utf-8"))
                metadata["cache_last_computed"] = stats.get("lastComputedDate")
                metadata["first_session_date"] = stats.get("firstSessionDate")

                for row in stats.get("dailyActivity", []):
                    ts = parse_ts(row.get("date"))
                    if ts is None:
                        continue
                    key = month_key(ts)
                    if key not in monthly_data:
                        monthly_data[key] = _empty_monthly()
                    for s in scope_names(ts):
                        sessions[s] += int(row.get("sessionCount") or 0)
                        messages[s] += int(row.get("messageCount") or 0)
                        tool_calls[s] += int(row.get("toolCallCount") or 0)
                        active_days[s] += 1
                    m = monthly_data[key]
                    m["sessions"] += int(row.get("sessionCount") or 0)
                    m["messages"] += int(row.get("messageCount") or 0)
                    m["tool_calls"] += int(row.get("toolCallCount") or 0)
                    m["active_days"] += 1

                for row in stats.get("dailyModelTokens", []):
                    ts = parse_ts(row.get("date"))
                    if ts is None:
                        continue
                    key = month_key(ts)
                    if key not in monthly_data:
                        monthly_data[key] = _empty_monthly()
                    for model, count in (row.get("tokensByModel") or {}).items():
                        tc = int(count or 0)
                        for s in scope_names(ts):
                            tokens[s] += tc
                        monthly_data[key]["tokens"] += tc
                        models[model] += tc

                for usage in stats.get("modelUsage", {}).values():
                    all_time_input += int(usage.get("inputTokens") or 0)
                    all_time_output += int(usage.get("outputTokens") or 0)

            except Exception as exc:
                warnings.append(f"Failed to parse Claude stats-cache: {exc}")

        # Session meta (per-session token breakdown)
        sm_input = {s: 0 for s in SCOPES}
        sm_output = {s: 0 for s in SCOPES}
        sm_monthly: dict[str, dict] = {}
        if session_meta_path.exists():
            for f in session_meta_path.glob("*.json"):
                try:
                    payload = json.loads(f.read_text(encoding="utf-8"))
                except Exception:
                    continue
                ts = parse_ts(payload.get("start_time"))
                if ts is None:
                    continue
                inp = int(payload.get("input_tokens") or 0)
                out = int(payload.get("output_tokens") or 0)
                for s in scope_names(ts):
                    sm_input[s] += inp
                    sm_output[s] += out
                key = month_key(ts)
                if key not in sm_monthly:
                    sm_monthly[key] = {"input": 0, "output": 0}
                sm_monthly[key]["input"] += inp
                sm_monthly[key]["output"] += out

        favorite = models.most_common(1)[0][0] if models else None
        metadata["favorite_model"] = favorite
        metadata["all_time_input_tokens"] = all_time_input
        metadata["all_time_output_tokens"] = all_time_output
        metadata["session_meta_input"] = sm_input
        metadata["session_meta_output"] = sm_output
        metadata["session_meta_monthly"] = sm_monthly

        # Detect suspicious output ratio
        total = all_time_input + all_time_output
        suspicious = total > 10000 and all_time_output < total * 0.001
        metadata["suspicious_output_ratio"] = suspicious
        if suspicious:
            warnings.append(
                "Claude stats-cache outputTokens is undercounted — "
                "output estimated as a ratio of input."
            )

        summary = {}
        for s in SCOPES:
            summary[s] = UsageBucket(
                sessions=sessions[s],
                tokens=tokens[s],
                messages=messages[s],
                tool_calls=tool_calls[s],
                active_days=active_days[s],
                favorite_model=favorite,
            )

        monthly = {}
        for key, m in sorted(monthly_data.items()):
            monthly[key] = UsageBucket(
                sessions=m["sessions"],
                tokens=m["tokens"],
                messages=m["messages"],
                tool_calls=m["tool_calls"],
                active_days=m["active_days"],
                favorite_model=favorite,
            )

        return ProviderResult(
            provider_name=self.name,
            metadata=metadata,
            summary=summary,
            monthly=monthly,
            billing_summary=[],
            billing_monthly=[],
            warnings=warnings,
        )

    def estimate_billing(
        self,
        result: ProviderResult,
        fx_rate: float,
        config: Config,
    ) -> list[BillingEstimate]:
        meta = result.metadata
        suspicious = meta.get("suspicious_output_ratio", False)
        favorite_model = meta.get("favorite_model")

        # Determine pricing rates
        if config.claude_input_usd_per_mtok is not None:
            in_rate = config.claude_input_usd_per_mtok
        else:
            in_rate, _ = detect_pricing(favorite_model)
        if config.claude_output_usd_per_mtok is not None:
            out_rate = config.claude_output_usd_per_mtok
        else:
            _, out_rate = detect_pricing(favorite_model)

        ratio = config.claude_output_input_ratio
        sm_input = meta.get("session_meta_input", {})
        sm_output = meta.get("session_meta_output", {})
        sm_monthly = meta.get("session_meta_monthly", {})
        all_time_input = meta.get("all_time_input_tokens", 0)
        all_time_output = meta.get("all_time_output_tokens", 0)

        estimates: list[BillingEstimate] = []

        # Monthly estimates
        monthly_keys = sorted(result.monthly.keys())
        monthly_estimates: dict[str, BillingEstimate] = {}
        for key in monthly_keys:
            bucket = result.monthly[key]
            sm = sm_monthly.get(key)
            if sm and (sm["input"] + sm["output"]) > 0:
                ei, eo = float(sm["input"]), float(sm["output"])
            elif suspicious:
                ei = float(bucket.tokens)
                eo = float(bucket.tokens * ratio)
            else:
                total = all_time_input + all_time_output
                if total > 0:
                    ei = float(bucket.tokens * all_time_input / total)
                    eo = float(bucket.tokens * all_time_output / total)
                else:
                    ei = float(bucket.tokens)
                    eo = float(bucket.tokens * ratio)
            usd = (ei / 1e6) * in_rate + (eo / 1e6) * out_rate
            be = BillingEstimate(
                scope=key,
                est_input_tokens=ei,
                est_output_tokens=eo,
                total_usd=round(usd, 2),
                total_local=round(usd * fx_rate, 2),
                local_currency=config.local_currency,
            )
            monthly_estimates[key] = be

        # Scope summaries
        for scope in SCOPES:
            if scope == "all" and all_time_input > 0 and not suspicious:
                ei = float(all_time_input)
                eo = float(all_time_output)
            elif scope == "all" and suspicious:
                base = float(all_time_input + all_time_output)
                ei = base
                eo = base * ratio
            else:
                keys = month_keys_for_scope(monthly_keys, scope)
                ei = sum(monthly_estimates[k].est_input_tokens for k in keys if k in monthly_estimates)
                eo = sum(monthly_estimates[k].est_output_tokens for k in keys if k in monthly_estimates)

            usd = (ei / 1e6) * in_rate + (eo / 1e6) * out_rate
            estimates.append(BillingEstimate(
                scope=scope,
                est_input_tokens=round(ei, 2),
                est_output_tokens=round(eo, 2),
                total_usd=round(usd, 2),
                total_local=round(usd * fx_rate, 2),
                local_currency=config.local_currency,
            ))

        return estimates + list(monthly_estimates.values())


def _empty_monthly() -> dict:
    return {"sessions": 0, "messages": 0, "tool_calls": 0, "active_days": 0, "tokens": 0}
```

**Step 6: Run test to verify it passes**

Run: `pytest tests/test_provider_claude.py -v`
Expected: All 3 tests PASS

**Step 7: Commit**

```bash
git add src/ai_usage/providers/base.py src/ai_usage/providers/claude.py tests/test_provider_claude.py tests/fixtures/stats-cache.json tests/fixtures/session-meta/
git commit -m "feat: add Claude provider with billing estimation"
```

---

### Task 7: Copilot Provider

**Files:**
- Create: `src/ai_usage/providers/copilot.py`
- Create: `tests/fixtures/copilot-sessions/session1.json`
- Create: `tests/test_provider_copilot.py`

**Step 1: Create test fixture**

`tests/fixtures/copilot-sessions/session1.json`:
```json
{
  "timing": {"startTime": 1742500000000},
  "requests": [
    {"modelId": "copilot/gpt-5.4", "message": "test1"},
    {"modelId": "copilot/claude-sonnet-4.6", "message": "test2"}
  ]
}
```

**Step 2: Write the failing test**

`tests/test_provider_copilot.py`:
```python
from pathlib import Path
from ai_usage.providers.copilot import CopilotProvider
from ai_usage.config import Config

FIXTURES = Path(__file__).parent / "fixtures"


def test_copilot_collect_from_session_files():
    provider = CopilotProvider()
    result = provider.collect(
        cli_session_path=Path("/nonexistent"),
        vscode_session_dirs=[FIXTURES / "copilot-sessions"],
        vscode_state_db_paths=[],
    )
    assert result.provider_name == "copilot"
    assert result.summary["all"].sessions >= 1


def test_copilot_collect_no_data():
    provider = CopilotProvider()
    result = provider.collect(
        cli_session_path=Path("/nonexistent"),
        vscode_session_dirs=[],
        vscode_state_db_paths=[],
    )
    assert result.summary["all"].sessions == 0


def test_copilot_estimate_billing():
    provider = CopilotProvider()
    result = provider.collect(
        cli_session_path=Path("/nonexistent"),
        vscode_session_dirs=[FIXTURES / "copilot-sessions"],
        vscode_state_db_paths=[],
    )
    cfg = Config()
    billing = provider.estimate_billing(result, fx_rate=91.99, config=cfg)
    assert isinstance(billing, list)
```

**Step 3: Run test to verify it fails**

Run: `pytest tests/test_provider_copilot.py -v`
Expected: FAIL with `ModuleNotFoundError`

**Step 4: Write Copilot provider**

`src/ai_usage/providers/copilot.py`:
```python
"""GitHub Copilot provider — reads CLI sessions and VS Code state."""

from __future__ import annotations

import json
import sqlite3
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from ai_usage.config import Config
from ai_usage.helpers import month_key, month_keys_for_scope, parse_ts, scope_names, ts_from_ms
from ai_usage.models import SCOPES, BillingEstimate, ProviderResult, UsageBucket

import platform
import os


def _default_vscode_global_storage() -> Path:
    home = Path.home()
    override = os.environ.get("VSCODE_GLOBAL_STORAGE")
    if override:
        return Path(override)
    system = platform.system()
    if system == "Windows":
        appdata = Path(os.environ.get("APPDATA", home / "AppData" / "Roaming"))
        return appdata / "Code" / "User" / "globalStorage"
    if system == "Darwin":
        return home / "Library" / "Application Support" / "Code" / "User" / "globalStorage"
    xdg = os.environ.get("XDG_CONFIG_HOME", home / ".config")
    return Path(xdg) / "Code" / "User" / "globalStorage"


class CopilotProvider:
    name = "copilot"

    def collect(
        self,
        cli_session_path: Path | None = None,
        vscode_session_dirs: list[Path] | None = None,
        vscode_state_db_paths: list[Path] | None = None,
    ) -> ProviderResult:
        if cli_session_path is None:
            cli_session_path = Path.home() / ".copilot" / "session-state"

        gs = _default_vscode_global_storage()
        if vscode_session_dirs is None:
            vscode_session_dirs = []
            ew = gs / "emptyWindowChatSessions"
            if ew.exists():
                vscode_session_dirs.append(ew)
            ws_root = gs.parent / "workspaceStorage"
            if ws_root.exists():
                for ws in ws_root.iterdir():
                    cp_dir = ws / "GitHub.copilot-chat" / "chat-session-resources"
                    if cp_dir.exists():
                        vscode_session_dirs.append(cp_dir)

        if vscode_state_db_paths is None:
            vscode_state_db_paths = []
            main_db = gs / "state.vscdb"
            if main_db.exists():
                vscode_state_db_paths.append(main_db)
            ws_root = gs.parent / "workspaceStorage"
            if ws_root.exists():
                for ws in ws_root.iterdir():
                    ws_db = ws / "state.vscdb"
                    if ws_db.exists():
                        vscode_state_db_paths.append(ws_db)

        session_ids: dict[str, set[str]] = {s: set() for s in SCOPES}
        premium_reqs = {s: 0 for s in SCOPES}
        asst_msgs = {s: 0 for s in SCOPES}
        asst_tokens = {s: 0 for s in SCOPES}
        model_counter: Counter = Counter()
        monthly_data: dict[str, dict] = {}
        metadata: dict = {"sources": [], "recently_used_models": []}
        warnings: list[str] = []

        # CLI sessions
        if cli_session_path.exists():
            metadata["sources"].append(f"CLI:{cli_session_path}")
            for events in cli_session_path.glob("**/events.jsonl"):
                sid = events.parent.name
                with events.open("r", encoding="utf-8", errors="ignore") as fh:
                    for line in fh:
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            event = json.loads(line)
                        except Exception:
                            continue
                        ts = parse_ts(event.get("timestamp") or event.get("data", {}).get("startTime"))
                        if ts is None:
                            continue
                        key = month_key(ts)
                        if key not in monthly_data:
                            monthly_data[key] = _empty_monthly()
                        for s in scope_names(ts):
                            session_ids[s].add(sid)
                        monthly_data[key]["session_ids"].add(sid)
                        if event.get("type") == "user.message":
                            for s in scope_names(ts):
                                premium_reqs[s] += 1
                            monthly_data[key]["premium_reqs"] += 1
                        elif event.get("type") == "assistant.message":
                            ot = event.get("data", {}).get("outputTokens")
                            model = event.get("data", {}).get("model") or ""
                            for s in scope_names(ts):
                                asst_msgs[s] += 1
                                if isinstance(ot, (int, float)):
                                    asst_tokens[s] += int(ot)
                                if model:
                                    model_counter[model] += 1
                            monthly_data[key]["asst_msgs"] += 1
                            if isinstance(ot, (int, float)):
                                monthly_data[key]["asst_tokens"] += int(ot)

        # VS Code state DBs (session index)
        for db_path in vscode_state_db_paths:
            try:
                conn = sqlite3.connect(str(db_path))
                cur = conn.cursor()
                # Recently used models
                cur.execute("SELECT value FROM ItemTable WHERE key='chatModelRecentlyUsed'")
                row = cur.fetchone()
                if row:
                    try:
                        metadata["recently_used_models"] = json.loads(row[0]) or []
                    except Exception:
                        pass
                # Session index
                cur.execute("SELECT value FROM ItemTable WHERE key='chat.ChatSessionStore.index'")
                row = cur.fetchone()
                if row:
                    store = json.loads(row[0])
                    for entry in (store.get("entries") or {}).values():
                        if entry.get("isEmpty"):
                            continue
                        timing = entry.get("timing") or {}
                        ms = timing.get("startTime") or timing.get("created") or timing.get("lastRequestStarted")
                        ts = ts_from_ms(ms)
                        if ts is None:
                            continue
                        sid = entry.get("sessionId", "")
                        key = month_key(ts)
                        if key not in monthly_data:
                            monthly_data[key] = _empty_monthly()
                        for s in scope_names(ts):
                            session_ids[s].add(sid)
                        monthly_data[key]["session_ids"].add(sid)
                conn.close()
            except Exception:
                pass

        # VS Code session JSON/JSONL files
        for sdir in vscode_session_dirs:
            if not sdir.exists():
                continue
            metadata["sources"].append(f"VSCode:{sdir}")
            for sf in list(sdir.glob("*.json")) + list(sdir.glob("*.jsonl")):
                if sf.is_dir():
                    continue
                try:
                    raw = sf.read_text(encoding="utf-8", errors="ignore")
                    if sf.suffix == ".jsonl":
                        data = None
                        for line in raw.splitlines():
                            line = line.strip()
                            if not line:
                                continue
                            try:
                                obj = json.loads(line)
                                if isinstance(obj, dict) and obj.get("kind") == 0 and isinstance(obj.get("v"), dict):
                                    data = obj["v"]
                                    break
                            except Exception:
                                continue
                        if not data:
                            continue
                    else:
                        data = json.loads(raw)
                except Exception:
                    continue

                requests = data.get("requests") or []
                timing_obj = data.get("timing") if isinstance(data.get("timing"), dict) else {}
                base_ts = (
                    ts_from_ms(data.get("creationDate"))
                    or ts_from_ms(timing_obj.get("startTime"))
                    or datetime.fromtimestamp(sf.stat().st_mtime, tz=timezone.utc)
                )

                sid = sf.stem
                key = month_key(base_ts)
                if key not in monthly_data:
                    monthly_data[key] = _empty_monthly()

                if requests:
                    for req in requests:
                        model = req.get("modelId") or req.get("model") or ""
                        for s in scope_names(base_ts):
                            session_ids[s].add(sid)
                            premium_reqs[s] += 1
                            asst_msgs[s] += 1
                            if model:
                                model_counter[model] += 1
                        monthly_data[key]["session_ids"].add(sid)
                        monthly_data[key]["premium_reqs"] += 1
                        monthly_data[key]["asst_msgs"] += 1
                else:
                    for s in scope_names(base_ts):
                        session_ids[s].add(sid)
                    monthly_data[key]["session_ids"].add(sid)

        if not any(session_ids[s] for s in SCOPES):
            warnings.append("No Copilot session data found.")

        favorite = model_counter.most_common(1)[0][0] if model_counter else None
        metadata["favorite_model"] = favorite

        summary = {}
        for s in SCOPES:
            summary[s] = UsageBucket(
                sessions=len(session_ids[s]),
                tokens=asst_tokens[s],
                messages=asst_msgs[s],
                favorite_model=favorite,
            )

        monthly = {}
        for key in sorted(monthly_data):
            m = monthly_data[key]
            monthly[key] = UsageBucket(
                sessions=len(m["session_ids"]),
                tokens=m["asst_tokens"],
                messages=m["asst_msgs"],
                favorite_model=favorite,
            )

        return ProviderResult(
            provider_name=self.name,
            metadata=metadata,
            summary=summary,
            monthly=monthly,
            billing_summary=[],
            billing_monthly=[],
            warnings=warnings,
        )

    def estimate_billing(
        self,
        result: ProviderResult,
        fx_rate: float,
        config: Config,
    ) -> list[BillingEstimate]:
        estimates: list[BillingEstimate] = []
        monthly_keys = sorted(result.monthly.keys())
        monthly_estimates: dict[str, BillingEstimate] = {}

        for key in monthly_keys:
            bucket = result.monthly[key]
            weighted = bucket.messages * config.copilot_gpt54_xhigh_multiplier
            included = config.copilot_included_requests_per_month if bucket.messages else 0
            overage = max(0.0, weighted - included)
            seat_usd = config.copilot_enterprise_seat_usd_per_month if bucket.messages else 0.0
            overage_usd = overage * config.copilot_premium_request_usd
            total_usd = seat_usd + overage_usd
            monthly_estimates[key] = BillingEstimate(
                scope=key,
                est_input_tokens=0,
                est_output_tokens=float(bucket.tokens),
                total_usd=round(total_usd, 2),
                total_local=round(total_usd * fx_rate, 2),
                local_currency=config.local_currency,
            )

        for scope in SCOPES:
            keys = month_keys_for_scope(monthly_keys, scope)
            total = sum(monthly_estimates[k].total_usd for k in keys if k in monthly_estimates)
            total_local = sum(monthly_estimates[k].total_local for k in keys if k in monthly_estimates)
            estimates.append(BillingEstimate(
                scope=scope,
                est_input_tokens=0,
                est_output_tokens=sum(monthly_estimates[k].est_output_tokens for k in keys if k in monthly_estimates),
                total_usd=round(total, 2),
                total_local=round(total_local, 2),
                local_currency=config.local_currency,
            ))

        return estimates + list(monthly_estimates.values())


def _empty_monthly() -> dict:
    return {"session_ids": set(), "premium_reqs": 0, "asst_msgs": 0, "asst_tokens": 0}
```

**Step 5: Run test to verify it passes**

Run: `pytest tests/test_provider_copilot.py -v`
Expected: All 3 tests PASS

**Step 6: Commit**

```bash
git add src/ai_usage/providers/copilot.py tests/test_provider_copilot.py tests/fixtures/copilot-sessions/
git commit -m "feat: add Copilot provider with CLI and VS Code data collection"
```

---

### Task 8: MAI Telemetry Provider

**Files:**
- Create: `src/ai_usage/providers/mai.py`
- Create: `tests/fixtures/mai-cache/session1.json`
- Create: `tests/test_provider_mai.py`

**Step 1: Create test fixture**

`tests/fixtures/mai-cache/session1.json`:
```json
{
  "lastProcessedTimestamp": 1742500000000,
  "metrics": {
    "linesGenerated": 200,
    "charsGenerated": 8000,
    "linesRemoved": 50,
    "charsRemoved": 2000
  }
}
```

**Step 2: Write the failing test**

`tests/test_provider_mai.py`:
```python
from pathlib import Path
from ai_usage.providers.mai import MAITelemetryProvider

FIXTURES = Path(__file__).parent / "fixtures"


def test_mai_collect():
    provider = MAITelemetryProvider()
    result = provider.collect(cache_dir=FIXTURES / "mai-cache")
    assert result.provider_name == "mai"
    assert result.metadata["lines_generated"] == 200
    assert result.metadata["lines_removed"] == 50


def test_mai_collect_no_data():
    provider = MAITelemetryProvider()
    result = provider.collect(cache_dir=Path("/nonexistent"))
    assert result.metadata["lines_generated"] == 0
```

**Step 3: Run test to verify it fails**

Run: `pytest tests/test_provider_mai.py -v`
Expected: FAIL with `ModuleNotFoundError`

**Step 4: Write MAI provider**

`src/ai_usage/providers/mai.py`:
```python
"""MAI Telemetry provider — reads code-generation metrics from VS Code extension cache."""

from __future__ import annotations

import json
import os
import platform
from pathlib import Path

from ai_usage.config import Config
from ai_usage.helpers import month_key, ts_from_ms
from ai_usage.models import BillingEstimate, ProviderResult, UsageBucket


class MAITelemetryProvider:
    name = "mai"

    def collect(self, cache_dir: Path | None = None) -> ProviderResult:
        if cache_dir is None:
            cache_dir = _default_mai_cache_dir()

        total_lines_gen = 0
        total_chars_gen = 0
        total_lines_rem = 0
        total_chars_rem = 0
        session_count = 0
        monthly: dict[str, UsageBucket] = {}

        if cache_dir.exists():
            for f in cache_dir.glob("*.json"):
                try:
                    d = json.loads(f.read_text(encoding="utf-8", errors="ignore"))
                except Exception:
                    continue
                metrics = d.get("metrics") or {}
                lg = int(metrics.get("linesGenerated") or 0)
                cg = int(metrics.get("charsGenerated") or 0)
                lr = int(metrics.get("linesRemoved") or 0)
                cr = int(metrics.get("charsRemoved") or 0)
                total_lines_gen += lg
                total_chars_gen += cg
                total_lines_rem += lr
                total_chars_rem += cr
                session_count += 1

                ts = ts_from_ms(d.get("lastProcessedTimestamp"))
                if ts:
                    key = month_key(ts)
                    existing = monthly.get(key, UsageBucket(sessions=0, tokens=0))
                    monthly[key] = UsageBucket(
                        sessions=existing.sessions + 1,
                        tokens=existing.tokens + lg,
                    )

        return ProviderResult(
            provider_name=self.name,
            metadata={
                "lines_generated": total_lines_gen,
                "chars_generated": total_chars_gen,
                "lines_removed": total_lines_rem,
                "chars_removed": total_chars_rem,
                "sessions": session_count,
            },
            summary={"all": UsageBucket(sessions=session_count, tokens=total_lines_gen)},
            monthly=monthly,
            billing_summary=[],
            billing_monthly=[],
        )

    def estimate_billing(
        self, result: ProviderResult, fx_rate: float, config: Config
    ) -> list[BillingEstimate]:
        return []  # MAI has no billing


def _default_mai_cache_dir() -> Path:
    home = Path.home()
    system = platform.system()
    if system == "Windows":
        appdata = Path(os.environ.get("APPDATA", home / "AppData" / "Roaming"))
        base = appdata / "Code" / "User" / "globalStorage"
    elif system == "Darwin":
        base = home / "Library" / "Application Support" / "Code" / "User" / "globalStorage"
    else:
        xdg = os.environ.get("XDG_CONFIG_HOME", home / ".config")
        base = Path(xdg) / "Code" / "User" / "globalStorage"
    return base / "mai-engineeringsystems.mai-ai-telemetry" / "claudecode-cache"
```

**Step 5: Run test to verify it passes**

Run: `pytest tests/test_provider_mai.py -v`
Expected: All 2 tests PASS

**Step 6: Commit**

```bash
git add src/ai_usage/providers/mai.py tests/test_provider_mai.py tests/fixtures/mai-cache/
git commit -m "feat: add MAI Telemetry provider for code-generation metrics"
```

---

### Task 9: Output Renderers (JSON, CSV, Terminal)

**Files:**
- Create: `src/ai_usage/output/json_out.py`
- Create: `src/ai_usage/output/csv_out.py`
- Create: `src/ai_usage/output/terminal.py`
- Create: `tests/test_output.py`

**Step 1: Write the failing test**

`tests/test_output.py`:
```python
import json
from datetime import datetime, timezone
from pathlib import Path

from ai_usage.config import Config
from ai_usage.models import BillingEstimate, DashboardResult, ProviderResult, UsageBucket
from ai_usage.output.json_out import render_json
from ai_usage.output.csv_out import render_csv


def _make_result() -> DashboardResult:
    provider = ProviderResult(
        provider_name="test",
        metadata={"favorite_model": "test-model"},
        summary={"all": UsageBucket(sessions=5, tokens=1000, messages=20)},
        monthly={"2026-03": UsageBucket(sessions=5, tokens=1000, messages=20)},
        billing_summary=[
            BillingEstimate(scope="all", est_input_tokens=800, est_output_tokens=200, total_usd=10.0, total_local=920.0, local_currency="INR"),
        ],
        billing_monthly=[
            BillingEstimate(scope="2026-03", est_input_tokens=800, est_output_tokens=200, total_usd=10.0, total_local=920.0, local_currency="INR"),
        ],
    )
    return DashboardResult(
        providers=[provider],
        combined_billing=[
            BillingEstimate(scope="all", est_input_tokens=800, est_output_tokens=200, total_usd=10.0, total_local=920.0, local_currency="INR"),
        ],
        generated_at=datetime(2026, 3, 26, tzinfo=timezone.utc),
        warnings=[],
        fx_rate=92.0,
        local_currency="INR",
    )


def test_json_output():
    result = _make_result()
    output = render_json(result)
    parsed = json.loads(output)
    assert "providers" in parsed
    assert parsed["providers"][0]["name"] == "test"
    assert "combined_billing" in parsed


def test_csv_output(tmp_path):
    result = _make_result()
    render_csv(result, output_dir=tmp_path)
    files = list(tmp_path.glob("*.csv"))
    assert len(files) >= 1
    content = files[0].read_text()
    assert "scope" in content
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_output.py -v`
Expected: FAIL with `ModuleNotFoundError`

**Step 3: Write JSON renderer**

`src/ai_usage/output/json_out.py`:
```python
"""JSON output renderer."""

from __future__ import annotations

import json
from dataclasses import asdict

from ai_usage.models import DashboardResult


def render_json(result: DashboardResult) -> str:
    data = {
        "generated_at": result.generated_at.isoformat(),
        "fx_rate": result.fx_rate,
        "local_currency": result.local_currency,
        "warnings": result.warnings,
        "providers": [
            {
                "name": p.provider_name,
                "metadata": p.metadata,
                "summary": {k: asdict(v) for k, v in p.summary.items()},
                "monthly": {k: asdict(v) for k, v in p.monthly.items()},
                "billing_summary": [asdict(b) for b in p.billing_summary],
                "billing_monthly": [asdict(b) for b in p.billing_monthly],
            }
            for p in result.providers
        ],
        "combined_billing": [asdict(b) for b in result.combined_billing],
    }
    return json.dumps(data, indent=2, default=str)
```

**Step 4: Write CSV renderer**

`src/ai_usage/output/csv_out.py`:
```python
"""CSV output renderer."""

from __future__ import annotations

import csv
from pathlib import Path

from ai_usage.models import DashboardResult


def render_csv(result: DashboardResult, output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)

    # Billing CSV
    billing_path = output_dir / "billing.csv"
    with open(billing_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["provider", "scope", "est_input_tokens", "est_output_tokens", "total_usd", "total_local", "currency"])
        for provider in result.providers:
            for b in provider.billing_summary + provider.billing_monthly:
                writer.writerow([provider.provider_name, b.scope, b.est_input_tokens, b.est_output_tokens, b.total_usd, b.total_local, b.local_currency])
        for b in result.combined_billing:
            writer.writerow(["combined", b.scope, b.est_input_tokens, b.est_output_tokens, b.total_usd, b.total_local, b.local_currency])

    # Usage CSV
    usage_path = output_dir / "usage.csv"
    with open(usage_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["provider", "scope", "sessions", "tokens", "messages", "tool_calls", "active_days", "model"])
        for provider in result.providers:
            for scope, bucket in sorted(provider.summary.items()):
                writer.writerow([provider.provider_name, scope, bucket.sessions, bucket.tokens, bucket.messages, bucket.tool_calls, bucket.active_days, bucket.favorite_model])
            for scope, bucket in sorted(provider.monthly.items()):
                writer.writerow([provider.provider_name, scope, bucket.sessions, bucket.tokens, bucket.messages, bucket.tool_calls, bucket.active_days, bucket.favorite_model])

    return output_dir
```

**Step 5: Write terminal renderer**

`src/ai_usage/output/terminal.py`:
```python
"""Rich terminal output renderer."""

from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from ai_usage.models import DashboardResult


def render_terminal(result: DashboardResult, scope: str | None = None) -> None:
    console = Console()

    if result.warnings:
        for w in result.warnings:
            console.print(f"[yellow]Warning:[/yellow] {w}")
        console.print()

    # Combined billing summary
    table = Table(title="Billing Summary", show_header=True, header_style="bold cyan")
    table.add_column("Scope", style="dim")
    table.add_column("USD", justify="right", style="green")
    table.add_column(result.local_currency, justify="right", style="yellow")
    for b in result.combined_billing:
        if scope and b.scope not in (scope, ):
            continue
        table.add_row(
            b.scope,
            f"${b.total_usd:,.2f}",
            f"{b.total_local:,.0f}",
        )
    console.print(table)
    console.print()

    # Per-provider usage
    for provider in result.providers:
        ptable = Table(title=f"{provider.provider_name.title()} Usage", show_header=True, header_style="bold magenta")
        ptable.add_column("Scope", style="dim")
        ptable.add_column("Sessions", justify="right")
        ptable.add_column("Tokens", justify="right")
        ptable.add_column("Messages", justify="right")
        items = sorted(provider.summary.items())
        if scope:
            items = [(s, b) for s, b in items if s == scope]
        for s, bucket in items:
            ptable.add_row(s, str(bucket.sessions), f"{bucket.tokens:,}", str(bucket.messages))
        console.print(ptable)
        console.print()

    # Per-provider billing
    for provider in result.providers:
        if not provider.billing_summary:
            continue
        btable = Table(title=f"{provider.provider_name.title()} Billing", show_header=True, header_style="bold blue")
        btable.add_column("Scope", style="dim")
        btable.add_column("Input Tokens", justify="right")
        btable.add_column("Output Tokens", justify="right")
        btable.add_column("USD", justify="right", style="green")
        bills = provider.billing_summary
        if scope:
            bills = [b for b in bills if b.scope == scope]
        for b in bills:
            btable.add_row(b.scope, f"{b.est_input_tokens:,.0f}", f"{b.est_output_tokens:,.0f}", f"${b.total_usd:,.2f}")
        console.print(btable)
        console.print()
```

**Step 6: Run test to verify it passes**

Run: `pytest tests/test_output.py -v`
Expected: All 2 tests PASS

**Step 7: Commit**

```bash
git add src/ai_usage/output/json_out.py src/ai_usage/output/csv_out.py src/ai_usage/output/terminal.py tests/test_output.py
git commit -m "feat: add JSON, CSV, and terminal output renderers"
```

---

### Task 10: HTML Output Renderer (Jinja2 Template Extraction)

**Files:**
- Create: `src/ai_usage/templates/dashboard.html`
- Create: `src/ai_usage/output/html.py`
- Modify: `tests/test_output.py` (add HTML test)

**Step 1: Write the failing test**

Add to `tests/test_output.py`:
```python
from ai_usage.output.html import render_html


def test_html_output(tmp_path):
    result = _make_result()
    cfg = Config()
    path = render_html(result, output_path=tmp_path / "dashboard.html")
    assert path.exists()
    content = path.read_text()
    assert "<!DOCTYPE html>" in content
    assert "AI Usage" in content
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_output.py::test_html_output -v`
Expected: FAIL with `ModuleNotFoundError`

**Step 3: Extract HTML template**

Copy the current `HTML_TEMPLATE` from `copilot-usage-dashboard.py` (lines 928-1502) into `src/ai_usage/templates/dashboard.html`, replacing `%%DATA_JSON%%` with `{{ data_json }}` (Jinja2 variable).

The template file is the full HTML from the original source, with only one change: the data injection line.

In the template, change this line:
```javascript
const DATA = %%DATA_JSON%%;
```
to:
```javascript
const DATA = {{ data_json }};
```

**Step 4: Write HTML renderer**

`src/ai_usage/output/html.py`:
```python
"""HTML dashboard renderer using Jinja2."""

from __future__ import annotations

import webbrowser
from dataclasses import asdict
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from ai_usage.helpers import safe_json_for_html
from ai_usage.models import DashboardResult

TEMPLATE_DIR = Path(__file__).parent.parent / "templates"


def render_html(
    result: DashboardResult,
    output_path: Path | None = None,
    open_browser: bool = False,
) -> Path:
    if output_path is None:
        output_path = Path.home() / "ai-usage-dashboard.html"

    env = Environment(loader=FileSystemLoader(str(TEMPLATE_DIR)), autoescape=False)
    template = env.get_template("dashboard.html")

    # Build the data structure the template JS expects
    data = _build_template_data(result)
    data_json = safe_json_for_html(data)

    html = template.render(data_json=data_json)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")

    if open_browser:
        webbrowser.open(output_path.as_uri())

    return output_path


def _build_template_data(result: DashboardResult) -> dict:
    """Build the nested dict structure the dashboard JS expects."""
    providers_data = {}
    for p in result.providers:
        providers_data[p.provider_name] = {
            "metadata": p.metadata,
            "summary": {k: asdict(v) for k, v in p.summary.items()},
            "monthly": {k: asdict(v) for k, v in p.monthly.items()},
            "billing_summary": [asdict(b) for b in p.billing_summary],
            "billing_monthly": [asdict(b) for b in p.billing_monthly],
        }

    return {
        "generated_at": result.generated_at.isoformat(),
        "warnings": result.warnings,
        "fx_rate": result.fx_rate,
        "local_currency": result.local_currency,
        "providers": providers_data,
        "combined_billing": [asdict(b) for b in result.combined_billing],
    }
```

**Step 5: Run test to verify it passes**

Run: `pytest tests/test_output.py -v`
Expected: All 3 tests PASS

**Step 6: Commit**

```bash
git add src/ai_usage/templates/dashboard.html src/ai_usage/output/html.py tests/test_output.py
git commit -m "feat: add HTML dashboard renderer with Jinja2 template"
```

---

### Task 11: Billing Engine & Pipeline Orchestrator

**Files:**
- Create: `src/ai_usage/billing/engine.py`
- Create: `src/ai_usage/pipeline.py`
- Create: `tests/test_pipeline.py`

**Step 1: Write the failing test**

`tests/test_pipeline.py`:
```python
from pathlib import Path
from ai_usage.config import Config
from ai_usage.pipeline import run_pipeline
from ai_usage.models import DashboardResult

FIXTURES = Path(__file__).parent / "fixtures"


def test_pipeline_produces_result():
    cfg = Config(providers=["claude"])
    result = run_pipeline(
        cfg,
        overrides={
            "claude": {
                "stats_cache_path": FIXTURES / "stats-cache.json",
                "session_meta_path": FIXTURES / "session-meta",
            },
        },
    )
    assert isinstance(result, DashboardResult)
    assert len(result.providers) == 1
    assert result.providers[0].provider_name == "claude"
    assert len(result.combined_billing) > 0


def test_pipeline_no_providers():
    cfg = Config(providers=[])
    result = run_pipeline(cfg)
    assert isinstance(result, DashboardResult)
    assert len(result.providers) == 0
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_pipeline.py -v`
Expected: FAIL with `ModuleNotFoundError`

**Step 3: Write billing engine**

`src/ai_usage/billing/engine.py`:
```python
"""Billing engine — combines billing from all providers."""

from __future__ import annotations

from ai_usage.models import SCOPES, BillingEstimate


def combine_billing(
    provider_billing: dict[str, list[BillingEstimate]],
    local_currency: str,
) -> list[BillingEstimate]:
    """Combine billing estimates from all providers into a single list by scope."""
    combined: list[BillingEstimate] = []

    for scope in SCOPES:
        total_usd = 0.0
        total_local = 0.0
        total_input = 0.0
        total_output = 0.0
        for bills in provider_billing.values():
            for b in bills:
                if b.scope == scope:
                    total_usd += b.total_usd
                    total_local += b.total_local
                    total_input += b.est_input_tokens
                    total_output += b.est_output_tokens

        combined.append(BillingEstimate(
            scope=scope,
            est_input_tokens=round(total_input, 2),
            est_output_tokens=round(total_output, 2),
            total_usd=round(total_usd, 2),
            total_local=round(total_local, 2),
            local_currency=local_currency,
        ))

    return combined
```

**Step 4: Write pipeline orchestrator**

`src/ai_usage/pipeline.py`:
```python
"""Pipeline orchestrator — collects data, estimates billing, produces DashboardResult."""

from __future__ import annotations

from datetime import datetime, timezone

from ai_usage.billing.engine import combine_billing
from ai_usage.billing.fx import fetch_fx_rate
from ai_usage.config import Config
from ai_usage.models import DashboardResult, ProviderResult
from ai_usage.providers.claude import ClaudeProvider
from ai_usage.providers.copilot import CopilotProvider
from ai_usage.providers.mai import MAITelemetryProvider

PROVIDER_REGISTRY: dict[str, type] = {
    "copilot": CopilotProvider,
    "claude": ClaudeProvider,
    "mai": MAITelemetryProvider,
}


def run_pipeline(
    config: Config,
    overrides: dict[str, dict] | None = None,
) -> DashboardResult:
    overrides = overrides or {}
    warnings: list[str] = []

    # Fetch FX rate
    fx_info = fetch_fx_rate(
        config.local_currency,
        fallback=config.fx_fallback_rate,
    )
    fx_rate = fx_info["rate"] if isinstance(fx_info, dict) else fx_info
    if isinstance(fx_info, dict) and fx_info.get("used_fallback"):
        warnings.append(f"Using fallback FX rate for {config.local_currency}: {fx_rate}")

    # Collect from each provider
    results: list[ProviderResult] = []
    provider_billing: dict[str, list] = {}

    for name in config.providers:
        cls = PROVIDER_REGISTRY.get(name)
        if cls is None:
            warnings.append(f"Unknown provider: {name}")
            continue

        provider = cls()
        kwargs = overrides.get(name, {})
        raw_result = provider.collect(**kwargs)
        billing = provider.estimate_billing(raw_result, fx_rate=fx_rate, config=config)

        # Separate scope-level vs monthly billing
        from ai_usage.models import SCOPES
        scope_billing = [b for b in billing if b.scope in SCOPES]
        monthly_billing = [b for b in billing if b.scope not in SCOPES]

        enriched = ProviderResult(
            provider_name=raw_result.provider_name,
            metadata=raw_result.metadata,
            summary=raw_result.summary,
            monthly=raw_result.monthly,
            billing_summary=scope_billing,
            billing_monthly=monthly_billing,
            warnings=raw_result.warnings,
        )
        results.append(enriched)
        provider_billing[name] = scope_billing
        warnings.extend(raw_result.warnings)

    combined = combine_billing(provider_billing, config.local_currency)

    return DashboardResult(
        providers=results,
        combined_billing=combined,
        generated_at=datetime.now(timezone.utc),
        warnings=warnings,
        fx_rate=fx_rate,
        local_currency=config.local_currency,
    )
```

**Step 5: Run test to verify it passes**

Run: `pytest tests/test_pipeline.py -v`
Expected: All 2 tests PASS

**Step 6: Commit**

```bash
git add src/ai_usage/billing/engine.py src/ai_usage/pipeline.py tests/test_pipeline.py
git commit -m "feat: add billing engine and pipeline orchestrator"
```

---

### Task 12: CLI Entry Point

**Files:**
- Create: `src/ai_usage/cli.py`
- Modify: `src/ai_usage/__main__.py` (already created in Task 1)

**Step 1: Write cli.py**

`src/ai_usage/cli.py`:
```python
"""Click CLI entry point."""

from __future__ import annotations

import sys
from pathlib import Path

import click

from ai_usage import __version__
from ai_usage.config import load_config
from ai_usage.pipeline import run_pipeline


@click.command()
@click.option("--html", is_flag=True, help="Generate HTML dashboard")
@click.option("--json", "json_out", is_flag=True, help="Output JSON to stdout")
@click.option("--csv", "csv_dir", type=click.Path(), default=None, help="Export CSV to directory")
@click.option("--scope", type=click.Choice(["month", "year", "all"]), default=None, help="Filter to scope")
@click.option("--providers", type=str, default=None, help="Comma-separated provider list")
@click.option("--no-open", is_flag=True, help="Don't open browser (with --html)")
@click.option("--config", "config_path", type=click.Path(exists=False), default=None, help="Config file path")
@click.version_option(version=__version__)
def main(
    html: bool,
    json_out: bool,
    csv_dir: str | None,
    scope: str | None,
    providers: str | None,
    no_open: bool,
    config_path: str | None,
) -> None:
    """AI Usage Dashboard — track Copilot & Claude Code usage with billing estimates."""
    cli_overrides = {}
    if providers:
        cli_overrides["providers"] = [p.strip() for p in providers.split(",")]
    if scope:
        cli_overrides["scope"] = scope

    cfg = load_config(
        config_path=Path(config_path) if config_path else None,
        cli_overrides=cli_overrides if cli_overrides else None,
    )

    click.echo("Collecting data...", err=True)
    result = run_pipeline(cfg)

    if json_out:
        from ai_usage.output.json_out import render_json
        click.echo(render_json(result))
    elif csv_dir:
        from ai_usage.output.csv_out import render_csv
        out = render_csv(result, output_dir=Path(csv_dir))
        click.echo(f"CSV files written to: {out}", err=True)
    elif html:
        from ai_usage.output.html import render_html
        path = render_html(result, open_browser=not no_open)
        click.echo(f"Dashboard written to: {path}", err=True)
    else:
        from ai_usage.output.terminal import render_terminal
        render_terminal(result, scope=scope)
```

**Step 2: Verify CLI works**

Run: `python -m ai_usage --help`
Expected: Shows help text with all options.

Run: `python -m ai_usage --json --providers claude 2>/dev/null | python -m json.tool | head -20`
Expected: Valid JSON output (may have empty data if no local caches).

**Step 3: Commit**

```bash
git add src/ai_usage/cli.py src/ai_usage/__main__.py
git commit -m "feat: add click CLI entry point with all output format options"
```

---

### Task 13: README, CLAUDE.md Update & Final Cleanup

**Files:**
- Create: `README.md`
- Modify: `CLAUDE.md`
- Remove: `copilot-usage-dashboard.py` (old single-file version)
- Remove: `copilot-usage-dashboard.html` (static snapshot)

**Step 1: Write README.md**

Create `README.md` with: project description, installation instructions (`git clone` + `pip install -e .`), usage examples for all 4 output modes, configuration section showing `~/.ai-usage/config.toml` example, list of supported providers, environment variable reference for backward compat.

**Step 2: Update CLAUDE.md**

Update `CLAUDE.md` to reflect the new package structure, new commands (`ai-usage`, `pytest`, `pip install -e ".[dev]"`), and architecture overview.

**Step 3: Run full test suite**

Run: `pytest -v`
Expected: All tests PASS

**Step 4: Remove old files**

```bash
git rm copilot-usage-dashboard.py copilot-usage-dashboard.html
```

**Step 5: Commit**

```bash
git add README.md CLAUDE.md
git commit -m "docs: add README, update CLAUDE.md, remove old single-file version"
```

---

### Task 14: Integration Test

**Files:**
- Create: `tests/test_integration.py`

**Step 1: Write integration test**

`tests/test_integration.py`:
```python
"""Integration test — full pipeline with all providers using fixtures."""

from pathlib import Path

from ai_usage.config import Config
from ai_usage.output.json_out import render_json
from ai_usage.output.csv_out import render_csv
from ai_usage.pipeline import run_pipeline

FIXTURES = Path(__file__).parent / "fixtures"


def test_full_pipeline_all_providers():
    cfg = Config(providers=["claude", "mai"], local_currency="USD")
    result = run_pipeline(cfg, overrides={
        "claude": {
            "stats_cache_path": FIXTURES / "stats-cache.json",
            "session_meta_path": FIXTURES / "session-meta",
        },
        "mai": {
            "cache_dir": FIXTURES / "mai-cache",
        },
    })
    assert len(result.providers) == 2
    assert any(p.provider_name == "claude" for p in result.providers)
    assert any(p.provider_name == "mai" for p in result.providers)

    # JSON output works
    json_str = render_json(result)
    assert '"claude"' in json_str

    # Combined billing is populated
    assert len(result.combined_billing) >= 1
    assert any(b.scope == "all" for b in result.combined_billing)


def test_full_pipeline_json_roundtrip():
    import json
    cfg = Config(providers=["claude"], local_currency="INR", fx_fallback_rate=92.0)
    result = run_pipeline(cfg, overrides={
        "claude": {
            "stats_cache_path": FIXTURES / "stats-cache.json",
            "session_meta_path": FIXTURES / "session-meta",
        },
    })
    parsed = json.loads(render_json(result))
    assert parsed["local_currency"] == "INR"
    assert len(parsed["providers"]) == 1


def test_full_pipeline_csv_output(tmp_path):
    cfg = Config(providers=["claude"])
    result = run_pipeline(cfg, overrides={
        "claude": {
            "stats_cache_path": FIXTURES / "stats-cache.json",
            "session_meta_path": FIXTURES / "session-meta",
        },
    })
    render_csv(result, output_dir=tmp_path)
    assert (tmp_path / "billing.csv").exists()
    assert (tmp_path / "usage.csv").exists()
```

**Step 2: Run all tests**

Run: `pytest -v`
Expected: All tests PASS (models, helpers, config, providers, output, pipeline, integration)

**Step 3: Commit**

```bash
git add tests/test_integration.py
git commit -m "test: add integration tests for full pipeline"
```
