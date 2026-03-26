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
    result = fetch_fx_rate("XYZ", fallback=42.0, timeout=0.001)
    assert result["rate"] == 42.0
    assert result["used_fallback"] is True


def test_fx_usd_to_usd():
    result = fetch_fx_rate("USD", fallback=1.0)
    assert result["rate"] == 1.0
    assert result["used_fallback"] is False
