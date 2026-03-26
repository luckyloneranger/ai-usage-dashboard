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
