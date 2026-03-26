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
    monkeypatch.setattr(h, "get_now", lambda: fake_now)
    ts = datetime(2026, 3, 10, tzinfo=timezone.utc)
    names = scope_names(ts)
    assert "all" in names
    assert "year" in names
    assert "month" in names


def test_scope_names_past_year(monkeypatch):
    import ai_usage.helpers as h
    fake_now = datetime(2026, 3, 26, tzinfo=timezone.utc)
    monkeypatch.setattr(h, "get_now", lambda: fake_now)
    ts = datetime(2025, 6, 10, tzinfo=timezone.utc)
    names = scope_names(ts)
    assert names == ["all"]


def test_safe_json_for_html():
    result = safe_json_for_html({"key": "<script>alert('xss')</script>"})
    assert "<" not in result
    assert ">" not in result
    assert "\\u003c" in result
