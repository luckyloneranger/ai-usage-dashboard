"""CSV output renderer."""

from __future__ import annotations

import csv
from pathlib import Path

from ai_usage.models import DashboardResult


def render_csv(result: DashboardResult, output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)

    # Billing CSV
    billing_path = output_dir / "billing.csv"
    with open(billing_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["provider", "scope", "est_input_tokens", "est_output_tokens", "total_usd", "total_local", "currency"])
        for provider in result.providers:
            for b in provider.billing_summary + provider.billing_monthly:
                writer.writerow([provider.provider_name, b.scope, b.est_input_tokens, b.est_output_tokens, b.total_usd, b.total_local, b.local_currency])
        for b in result.combined_billing:
            writer.writerow(["combined", b.scope, b.est_input_tokens, b.est_output_tokens, b.total_usd, b.total_local, b.local_currency])

    # Usage CSV
    usage_path = output_dir / "usage.csv"
    with open(usage_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["provider", "scope", "sessions", "tokens", "messages", "tool_calls", "active_days", "model"])
        for provider in result.providers:
            for scope, bucket in sorted(provider.summary.items()):
                writer.writerow([provider.provider_name, scope, bucket.sessions, bucket.tokens, bucket.messages, bucket.tool_calls, bucket.active_days, bucket.favorite_model])
            for scope, bucket in sorted(provider.monthly.items()):
                writer.writerow([provider.provider_name, scope, bucket.sessions, bucket.tokens, bucket.messages, bucket.tool_calls, bucket.active_days, bucket.favorite_model])

    return output_dir
