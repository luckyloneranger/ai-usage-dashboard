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
    """Fetch 30-day average USD->target rate. Returns dict with rate + metadata."""
    if target_currency.upper() == "USD":
        return {"rate": 1.0, "source": "identity", "used_fallback": False}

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
        values = [day[currency] for day in payload.get("rates", {}).values() if currency in day]
        if values:
            return {"rate": sum(values) / len(values), "source": "frankfurter.app", "used_fallback": False}
    except Exception:
        pass
    return {"rate": fallback, "source": "fallback", "used_fallback": True}
