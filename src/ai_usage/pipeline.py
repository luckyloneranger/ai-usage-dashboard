"""Pipeline orchestrator — collects data, estimates billing, produces DashboardResult."""

from __future__ import annotations

from datetime import datetime, timezone

from ai_usage.billing.engine import combine_billing
from ai_usage.billing.fx import fetch_fx_rate
from ai_usage.config import Config
from ai_usage.models import SCOPES, DashboardResult, ProviderResult
from ai_usage.providers.claude import ClaudeProvider
from ai_usage.providers.copilot import CopilotProvider
from ai_usage.providers.mai import MAITelemetryProvider

PROVIDER_REGISTRY: dict[str, type] = {
    "copilot": CopilotProvider,
    "claude": ClaudeProvider,
    "mai": MAITelemetryProvider,
}


def run_pipeline(
    config: Config,
    overrides: dict[str, dict] | None = None,
) -> DashboardResult:
    overrides = overrides or {}
    warnings: list[str] = []

    fx_info = fetch_fx_rate(
        config.local_currency,
        fallback=config.fx_fallback_rate,
    )
    fx_rate = fx_info["rate"]
    if fx_info.get("used_fallback"):
        warnings.append(f"Using fallback FX rate for {config.local_currency}: {fx_rate}")

    # Collect from each provider
    results: list[ProviderResult] = []
    provider_billing: dict[str, list] = {}

    for name in config.providers:
        cls = PROVIDER_REGISTRY.get(name)
        if cls is None:
            warnings.append(f"Unknown provider: {name}")
            continue

        provider = cls()
        kwargs = overrides.get(name, {})
        raw_result = provider.collect(**kwargs)
        billing = provider.estimate_billing(raw_result, fx_rate=fx_rate, config=config)

        # Separate scope-level vs monthly billing
        scope_billing = [b for b in billing if b.scope in SCOPES]
        monthly_billing = [b for b in billing if b.scope not in SCOPES]

        enriched = ProviderResult(
            provider_name=raw_result.provider_name,
            metadata=raw_result.metadata,
            summary=raw_result.summary,
            monthly=raw_result.monthly,
            daily=raw_result.daily,
            billing_summary=scope_billing,
            billing_monthly=monthly_billing,
            warnings=raw_result.warnings,
        )
        results.append(enriched)
        provider_billing[name] = scope_billing
        warnings.extend(raw_result.warnings)

    combined = combine_billing(provider_billing, config.local_currency)

    return DashboardResult(
        providers=results,
        combined_billing=combined,
        generated_at=datetime.now(timezone.utc),
        warnings=warnings,
        fx_rate=fx_rate,
        local_currency=config.local_currency,
    )
