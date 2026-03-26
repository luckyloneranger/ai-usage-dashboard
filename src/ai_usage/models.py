"""Data models for AI usage tracking."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


SCOPES = ("month", "year", "all")


@dataclass(frozen=True)
class UsageBucket:
    """Aggregated usage stats for a scope or month."""

    sessions: int
    tokens: int
    messages: int = 0
    tool_calls: int = 0
    active_days: int = 0
    favorite_model: str | None = None

    def __add__(self, other: UsageBucket) -> UsageBucket:
        return UsageBucket(
            sessions=self.sessions + other.sessions,
            tokens=self.tokens + other.tokens,
            messages=self.messages + other.messages,
            tool_calls=self.tool_calls + other.tool_calls,
            active_days=self.active_days + other.active_days,
            favorite_model=self.favorite_model or other.favorite_model,
        )


@dataclass(frozen=True)
class BillingEstimate:
    """Cost estimate for a scope or month."""

    scope: str
    est_input_tokens: float
    est_output_tokens: float
    total_usd: float
    total_local: float
    local_currency: str = "USD"


@dataclass(frozen=True)
class ProviderResult:
    """Collected and billed data from a single provider."""

    provider_name: str
    metadata: dict
    summary: dict[str, UsageBucket]
    monthly: dict[str, UsageBucket]
    daily: dict[str, UsageBucket] = field(default_factory=dict)
    billing_summary: list[BillingEstimate] = field(default_factory=list)
    billing_monthly: list[BillingEstimate] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class DashboardResult:
    """Complete result ready for rendering."""

    providers: list[ProviderResult]
    combined_billing: list[BillingEstimate]
    generated_at: datetime
    warnings: list[str]
    fx_rate: float
    local_currency: str
