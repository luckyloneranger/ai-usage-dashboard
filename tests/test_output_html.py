from datetime import datetime, timezone
from pathlib import Path

from ai_usage.config import Config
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


def test_html_output(tmp_path):
    result = _make_result()
    path = render_html(result, output_path=tmp_path / "dashboard.html")
    assert path.exists()
    content = path.read_text()
    assert "<!DOCTYPE html>" in content
    assert "AI Usage" in content
