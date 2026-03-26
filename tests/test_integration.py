"""Integration tests — full pipeline with all providers using fixtures."""

import json
from pathlib import Path

from ai_usage.config import Config
from ai_usage.output.csv_out import render_csv
from ai_usage.output.json_out import render_json
from ai_usage.output.html import render_html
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
    # Verify CSV content
    billing_content = (tmp_path / "billing.csv").read_text()
    assert "claude" in billing_content
    assert "scope" in billing_content


def test_full_pipeline_html_output(tmp_path):
    cfg = Config(providers=["claude"], local_currency="USD")
    result = run_pipeline(cfg, overrides={
        "claude": {
            "stats_cache_path": FIXTURES / "stats-cache.json",
            "session_meta_path": FIXTURES / "session-meta",
        },
    })
    path = render_html(result, output_path=tmp_path / "dashboard.html")
    assert path.exists()
    content = path.read_text()
    assert "<!DOCTYPE html>" in content


def test_full_pipeline_no_providers():
    cfg = Config(providers=[])
    result = run_pipeline(cfg)
    assert len(result.providers) == 0
    assert len(result.combined_billing) >= 1
    # All combined billing should be zero
    for b in result.combined_billing:
        assert b.total_usd == 0.0


def test_full_pipeline_unknown_provider():
    cfg = Config(providers=["nonexistent"])
    result = run_pipeline(cfg)
    assert len(result.providers) == 0
    assert any("Unknown provider" in w for w in result.warnings)
