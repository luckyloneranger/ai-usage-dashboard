"""Billing engine — combines billing from all providers."""

from __future__ import annotations

from ai_usage.models import SCOPES, BillingEstimate


def combine_billing(
    provider_billing: dict[str, list[BillingEstimate]],
    local_currency: str,
) -> list[BillingEstimate]:
    """Combine billing estimates from all providers into a single list by scope."""
    combined: list[BillingEstimate] = []

    for scope in SCOPES:
        total_usd = 0.0
        total_local = 0.0
        total_input = 0.0
        total_output = 0.0
        for bills in provider_billing.values():
            for b in bills:
                if b.scope == scope:
                    total_usd += b.total_usd
                    total_local += b.total_local
                    total_input += b.est_input_tokens
                    total_output += b.est_output_tokens

        combined.append(BillingEstimate(
            scope=scope,
            est_input_tokens=round(total_input, 2),
            est_output_tokens=round(total_output, 2),
            total_usd=round(total_usd, 2),
            total_local=round(total_local, 2),
            local_currency=local_currency,
        ))

    return combined
