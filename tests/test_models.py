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
