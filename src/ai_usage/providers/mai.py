"""MAI Telemetry provider — reads code-generation metrics from VS Code extension cache."""

from __future__ import annotations

import json
import os
import platform
from pathlib import Path

from ai_usage.config import Config
from ai_usage.helpers import month_key, ts_from_ms
from ai_usage.models import BillingEstimate, ProviderResult, UsageBucket


class MAITelemetryProvider:
    name = "mai"

    def collect(self, cache_dir: Path | None = None) -> ProviderResult:
        if cache_dir is None:
            cache_dir = _default_mai_cache_dir()

        total_lines_gen = 0
        total_chars_gen = 0
        total_lines_rem = 0
        total_chars_rem = 0
        session_count = 0
        monthly: dict[str, UsageBucket] = {}

        if cache_dir.exists():
            for f in cache_dir.glob("*.json"):
                try:
                    d = json.loads(f.read_text(encoding="utf-8", errors="ignore"))
                except Exception:
                    continue
                metrics = d.get("metrics") or {}
                lg = int(metrics.get("linesGenerated") or 0)
                cg = int(metrics.get("charsGenerated") or 0)
                lr = int(metrics.get("linesRemoved") or 0)
                cr = int(metrics.get("charsRemoved") or 0)
                total_lines_gen += lg
                total_chars_gen += cg
                total_lines_rem += lr
                total_chars_rem += cr
                session_count += 1

                ts = ts_from_ms(d.get("lastProcessedTimestamp"))
                if ts:
                    key = month_key(ts)
                    existing = monthly.get(key, UsageBucket(sessions=0, tokens=0))
                    monthly[key] = UsageBucket(
                        sessions=existing.sessions + 1,
                        tokens=existing.tokens + lg,
                    )

        return ProviderResult(
            provider_name=self.name,
            metadata={
                "lines_generated": total_lines_gen,
                "chars_generated": total_chars_gen,
                "lines_removed": total_lines_rem,
                "chars_removed": total_chars_rem,
                "sessions": session_count,
            },
            summary={"all": UsageBucket(sessions=session_count, tokens=total_lines_gen)},
            monthly=monthly,
            billing_summary=[],
            billing_monthly=[],
        )

    def estimate_billing(
        self, result: ProviderResult, fx_rate: float, config: Config
    ) -> list[BillingEstimate]:
        return []  # MAI has no billing


def _default_mai_cache_dir() -> Path:
    home = Path.home()
    system = platform.system()
    if system == "Windows":
        appdata = Path(os.environ.get("APPDATA", home / "AppData" / "Roaming"))
        base = appdata / "Code" / "User" / "globalStorage"
    elif system == "Darwin":
        base = home / "Library" / "Application Support" / "Code" / "User" / "globalStorage"
    else:
        xdg = os.environ.get("XDG_CONFIG_HOME", home / ".config")
        base = Path(xdg) / "Code" / "User" / "globalStorage"
    return base / "mai-engineeringsystems.mai-ai-telemetry" / "claudecode-cache"
