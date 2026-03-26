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
