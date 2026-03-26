from datetime import datetime, timezone
from pathlib import Path

from ai_usage.models import BillingEstimate, DashboardResult, ProviderResult, UsageBucket
from ai_usage.output.html import render_html


def _make_result():
    provider = ProviderResult(
        provider_name="test",
        metadata={"favorite_model": "test-model"},
        summary={"all": UsageBucket(sessions=5, tokens=1000, messages=20)},
        monthly={"2026-03": UsageBucket(sessions=5, tokens=1000, messages=20)},
        billing_summary=[BillingEstimate(scope="all", est_input_tokens=800, est_output_tokens=200, total_usd=10.0, total_local=920.0, local_currency="INR")],
        billing_monthly=[BillingEstimate(scope="2026-03", est_input_tokens=800, est_output_tokens=200, total_usd=10.0, total_local=920.0, local_currency="INR")],
    )
    return DashboardResult(
        providers=[provider],
        combined_billing=[BillingEstimate(scope="all", est_input_tokens=800, est_output_tokens=200, total_usd=10.0, total_local=920.0, local_currency="INR")],
        generated_at=datetime(2026, 3, 26, tzinfo=timezone.utc),
        warnings=[],
        fx_rate=92.0,
        local_currency="INR",
    )


def _make_result_with_model_data():
    """DashboardResult with Claude and Copilot providers containing model distribution metadata."""
    claude_pr = ProviderResult(
        provider_name="claude",
        metadata={
            "favorite_model": "claude-opus-4-6",
            "tokens_by_model": {"claude-opus-4-6": 50_000_000},
            "daily_tokens_by_model": {"2026-03-20": {"claude-opus-4-6": 50_000_000}},
            "model_input_output": {"claude-opus-4-6": {"input": 70_000_000, "output": 8_400_000}},
        },
        summary={"all": UsageBucket(sessions=3, tokens=50_000_000, messages=10)},
        monthly={"2026-03": UsageBucket(sessions=3, tokens=50_000_000, messages=10)},
        billing_summary=[BillingEstimate(scope="all", est_input_tokens=70_000_000, est_output_tokens=8_400_000, total_usd=560.0, total_local=51520.0, local_currency="INR")],
        billing_monthly=[BillingEstimate(scope="2026-03", est_input_tokens=70_000_000, est_output_tokens=8_400_000, total_usd=560.0, total_local=51520.0, local_currency="INR")],
    )
    copilot_pr = ProviderResult(
        provider_name="copilot",
        metadata={
            "sources": [],
            "recently_used_models": [],
            "note": "",
            "favorite_model": "copilot/gpt-5.4",
            "model_counts": {"copilot/gpt-5.4": 42, "copilot/claude-sonnet": 10},
        },
        summary={"all": UsageBucket(sessions=2, tokens=500, messages=52)},
        monthly={"2026-03": UsageBucket(sessions=2, tokens=500, messages=52)},
        billing_summary=[BillingEstimate(scope="all", est_input_tokens=0, est_output_tokens=0, total_usd=5.0, total_local=460.0, local_currency="INR")],
        billing_monthly=[BillingEstimate(scope="2026-03", est_input_tokens=0, est_output_tokens=0, total_usd=5.0, total_local=460.0, local_currency="INR")],
    )
    return DashboardResult(
        providers=[claude_pr, copilot_pr],
        combined_billing=[BillingEstimate(scope="all", est_input_tokens=70_000_000, est_output_tokens=8_400_000, total_usd=565.0, total_local=51980.0, local_currency="INR")],
        generated_at=datetime(2026, 3, 26, tzinfo=timezone.utc),
        warnings=[],
        fx_rate=92.0,
        local_currency="INR",
    )


def test_template_data_includes_model_distribution():
    """Verify new model distribution fields are passed to template."""
    from ai_usage.output.html import _build_template_data
    result = _make_result_with_model_data()
    data = _build_template_data(result, None)
    # Claude model data
    assert "daily_tokens_by_model" in data["claude"]
    assert "model_input_output" in data["claude"]
    assert data["claude"]["daily_tokens_by_model"] == {"2026-03-20": {"claude-opus-4-6": 50_000_000}}
    assert data["claude"]["model_input_output"] == {"claude-opus-4-6": {"input": 70_000_000, "output": 8_400_000}}
    # Copilot model data
    assert "model_counts" in data["copilot"]
    assert data["copilot"]["model_counts"] == {"copilot/gpt-5.4": 42, "copilot/claude-sonnet": 10}


def test_html_output(tmp_path):
    result = _make_result()
    path = render_html(result, output_path=tmp_path / "dashboard.html")
    assert path.exists()
    content = path.read_text()
    assert "<!DOCTYPE html>" in content
    assert "AI Usage" in content
