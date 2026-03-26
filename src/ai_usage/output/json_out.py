"""JSON output renderer."""

from __future__ import annotations

import json
from dataclasses import asdict

from ai_usage.models import DashboardResult


def render_json(result: DashboardResult) -> str:
    data = {
        "generated_at": result.generated_at.isoformat(),
        "fx_rate": result.fx_rate,
        "local_currency": result.local_currency,
        "warnings": result.warnings,
        "providers": [
            {
                "name": p.provider_name,
                "metadata": p.metadata,
                "summary": {k: asdict(v) for k, v in p.summary.items()},
                "monthly": {k: asdict(v) for k, v in p.monthly.items()},
                "billing_summary": [asdict(b) for b in p.billing_summary],
                "billing_monthly": [asdict(b) for b in p.billing_monthly],
            }
            for p in result.providers
        ],
        "combined_billing": [asdict(b) for b in result.combined_billing],
    }
    return json.dumps(data, indent=2, default=str)
