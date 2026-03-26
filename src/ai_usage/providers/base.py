"""Provider protocol — interface all providers implement."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from ai_usage.config import Config
from ai_usage.models import BillingEstimate, ProviderResult


@runtime_checkable
class Provider(Protocol):
    name: str

    def collect(self, **kwargs) -> ProviderResult: ...

    def estimate_billing(
        self, result: ProviderResult, fx_rate: float, config: Config
    ) -> list[BillingEstimate]: ...
