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
