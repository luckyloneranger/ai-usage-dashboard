"""Claude Code provider — reads stats-cache.json and session-meta."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from ai_usage.billing.pricing import detect_pricing
from ai_usage.config import Config
from ai_usage.helpers import month_key, month_keys_for_scope, parse_ts, scope_names
from ai_usage.models import SCOPES, BillingEstimate, ProviderResult, UsageBucket
from ai_usage.paths import claude_data_dir


class ClaudeProvider:
    name = "claude"

    @staticmethod
    def _normalize_model(name: str) -> str:
        """Normalize model name variants (e.g. 'claude-opus-4.6' -> 'claude-opus-4-6')."""
        return name.replace(".", "-")

    def collect(
        self,
        stats_cache_path: Path | None = None,
        session_meta_path: Path | None = None,
    ) -> ProviderResult:
        if stats_cache_path is None:
            stats_cache_path = claude_data_dir() / "stats-cache.json"
        if session_meta_path is None:
            session_meta_path = claude_data_dir() / "usage-data" / "session-meta"

        sessions = {s: 0 for s in SCOPES}
        messages = {s: 0 for s in SCOPES}
        tool_calls = {s: 0 for s in SCOPES}
        active_days = {s: 0 for s in SCOPES}
        tokens = {s: 0 for s in SCOPES}
        models: Counter = Counter()
        monthly_data: dict[str, dict] = {}
        daily_data: dict[str, dict] = {}
        metadata: dict = {}
        warnings: list[str] = []

        all_time_input = 0
        all_time_output = 0
        daily_tokens_by_model: dict[str, dict[str, int]] = {}
        model_input_output: dict[str, dict[str, int]] = {}

        if stats_cache_path.exists():
            try:
                stats = json.loads(stats_cache_path.read_text(encoding="utf-8"))
                metadata["cache_last_computed"] = stats.get("lastComputedDate")
                metadata["first_session_date"] = stats.get("firstSessionDate")

                for row in stats.get("dailyActivity", []):
                    ts = parse_ts(row.get("date"))
                    if ts is None:
                        continue
                    key = month_key(ts)
                    if key not in monthly_data:
                        monthly_data[key] = _empty_monthly()
                    for s in scope_names(ts):
                        sessions[s] += int(row.get("sessionCount") or 0)
                        messages[s] += int(row.get("messageCount") or 0)
                        tool_calls[s] += int(row.get("toolCallCount") or 0)
                        active_days[s] += 1
                    m = monthly_data[key]
                    m["sessions"] += int(row.get("sessionCount") or 0)
                    m["messages"] += int(row.get("messageCount") or 0)
                    m["tool_calls"] += int(row.get("toolCallCount") or 0)
                    m["active_days"] += 1

                    day_key = ts.strftime("%Y-%m-%d")
                    if day_key not in daily_data:
                        daily_data[day_key] = _empty_monthly()
                    dd = daily_data[day_key]
                    dd["sessions"] += int(row.get("sessionCount") or 0)
                    dd["messages"] += int(row.get("messageCount") or 0)
                    dd["tool_calls"] += int(row.get("toolCallCount") or 0)
                    dd["active_days"] = 1

                for row in stats.get("dailyModelTokens", []):
                    ts = parse_ts(row.get("date"))
                    if ts is None:
                        continue
                    key = month_key(ts)
                    if key not in monthly_data:
                        monthly_data[key] = _empty_monthly()
                    for raw_model, count in (row.get("tokensByModel") or {}).items():
                        model = self._normalize_model(raw_model)
                        tc = int(count or 0)
                        for s in scope_names(ts):
                            tokens[s] += tc
                        monthly_data[key]["tokens"] += tc
                        models[model] += tc

                        day_key = ts.strftime("%Y-%m-%d")
                        if day_key not in daily_tokens_by_model:
                            daily_tokens_by_model[day_key] = {}
                        if model not in daily_tokens_by_model[day_key]:
                            daily_tokens_by_model[day_key][model] = 0
                        daily_tokens_by_model[day_key][model] += tc

                        if day_key not in daily_data:
                            daily_data[day_key] = _empty_monthly()
                        daily_data[day_key]["tokens"] += tc

                for raw_model_name, usage in stats.get("modelUsage", {}).items():
                    model_name = self._normalize_model(raw_model_name)
                    inp = int(usage.get("inputTokens") or 0)
                    out = int(usage.get("outputTokens") or 0)
                    all_time_input += inp
                    all_time_output += out
                    if model_name in model_input_output:
                        model_input_output[model_name]["input"] += inp
                        model_input_output[model_name]["output"] += out
                    else:
                        model_input_output[model_name] = {"input": inp, "output": out}

            except Exception as exc:
                warnings.append(f"Failed to parse Claude stats-cache: {exc}")

        # Session meta (per-session token breakdown)
        sm_input = {s: 0 for s in SCOPES}
        sm_output = {s: 0 for s in SCOPES}
        sm_monthly: dict[str, dict] = {}
        if session_meta_path.exists():
            for f in session_meta_path.glob("*.json"):
                try:
                    payload = json.loads(f.read_text(encoding="utf-8"))
                except Exception:
                    continue
                ts = parse_ts(payload.get("start_time"))
                if ts is None:
                    continue
                inp = int(payload.get("input_tokens") or 0)
                out = int(payload.get("output_tokens") or 0)
                for s in scope_names(ts):
                    sm_input[s] += inp
                    sm_output[s] += out
                key = month_key(ts)
                if key not in sm_monthly:
                    sm_monthly[key] = {"input": 0, "output": 0}
                sm_monthly[key]["input"] += inp
                sm_monthly[key]["output"] += out

        favorite = models.most_common(1)[0][0] if models else None
        metadata["favorite_model"] = favorite
        metadata["tokens_by_model"] = dict(models)
        metadata["daily_tokens_by_model"] = daily_tokens_by_model
        metadata["model_input_output"] = model_input_output
        metadata["all_time_input_tokens"] = all_time_input
        metadata["all_time_output_tokens"] = all_time_output
        metadata["session_meta_input"] = sm_input
        metadata["session_meta_output"] = sm_output
        metadata["session_meta_monthly"] = sm_monthly

        # Detect suspicious output ratio
        total = all_time_input + all_time_output
        suspicious = total > 10000 and all_time_output < total * 0.001
        metadata["suspicious_output_ratio"] = suspicious
        if suspicious:
            warnings.append(
                "Claude stats-cache outputTokens is undercounted — "
                "output estimated as a ratio of input."
            )

        summary = {}
        for s in SCOPES:
            summary[s] = UsageBucket(
                sessions=sessions[s],
                tokens=tokens[s],
                messages=messages[s],
                tool_calls=tool_calls[s],
                active_days=active_days[s],
                favorite_model=favorite,
            )

        monthly = {}
        for key, m in sorted(monthly_data.items()):
            monthly[key] = UsageBucket(
                sessions=m["sessions"],
                tokens=m["tokens"],
                messages=m["messages"],
                tool_calls=m["tool_calls"],
                active_days=m["active_days"],
                favorite_model=favorite,
            )

        daily = {}
        for key, d in sorted(daily_data.items()):
            daily[key] = UsageBucket(
                sessions=d["sessions"],
                tokens=d["tokens"],
                messages=d["messages"],
                tool_calls=d["tool_calls"],
                active_days=d["active_days"],
                favorite_model=favorite,
            )

        if (
            sessions["all"] == 0
            and tokens["all"] == 0
            and not warnings
        ):
            warnings.append("No Claude Code data found. Run 'claude /stats' to generate usage data.")

        return ProviderResult(
            provider_name=self.name,
            metadata=metadata,
            summary=summary,
            monthly=monthly,
            daily=daily,
            billing_summary=[],
            billing_monthly=[],
            warnings=warnings,
        )

    def estimate_billing(
        self,
        result: ProviderResult,
        fx_rate: float,
        config: Config,
    ) -> list[BillingEstimate]:
        meta = result.metadata
        suspicious = meta.get("suspicious_output_ratio", False)
        favorite_model = meta.get("favorite_model")

        # Determine pricing rates
        if config.claude_input_usd_per_mtok is not None:
            in_rate = config.claude_input_usd_per_mtok
        else:
            in_rate, _ = detect_pricing(favorite_model)
        if config.claude_output_usd_per_mtok is not None:
            out_rate = config.claude_output_usd_per_mtok
        else:
            _, out_rate = detect_pricing(favorite_model)

        ratio = config.claude_output_input_ratio
        sm_monthly = meta.get("session_meta_monthly", {})
        all_time_input = meta.get("all_time_input_tokens", 0)
        all_time_output = meta.get("all_time_output_tokens", 0)

        estimates: list[BillingEstimate] = []

        # Monthly estimates
        monthly_keys = sorted(result.monthly.keys())
        monthly_estimates: dict[str, BillingEstimate] = {}
        for key in monthly_keys:
            bucket = result.monthly[key]
            sm = sm_monthly.get(key)
            if sm and (sm["input"] + sm["output"]) > 0:
                ei, eo = float(sm["input"]), float(sm["output"])
            elif suspicious:
                ei = float(bucket.tokens)
                eo = float(bucket.tokens * ratio)
            else:
                total = all_time_input + all_time_output
                if total > 0:
                    ei = float(bucket.tokens * all_time_input / total)
                    eo = float(bucket.tokens * all_time_output / total)
                else:
                    ei = float(bucket.tokens)
                    eo = float(bucket.tokens * ratio)
            usd = (ei / 1e6) * in_rate + (eo / 1e6) * out_rate
            be = BillingEstimate(
                scope=key,
                est_input_tokens=ei,
                est_output_tokens=eo,
                total_usd=round(usd, 2),
                total_local=round(usd * fx_rate, 2),
                local_currency=config.local_currency,
            )
            monthly_estimates[key] = be

        # Scope summaries
        for scope in SCOPES:
            if scope == "all" and all_time_input > 0 and not suspicious:
                ei = float(all_time_input)
                eo = float(all_time_output)
            elif scope == "all" and suspicious:
                base = float(all_time_input + all_time_output)
                ei = base
                eo = base * ratio
            else:
                keys = month_keys_for_scope(monthly_keys, scope)
                ei = sum(monthly_estimates[k].est_input_tokens for k in keys if k in monthly_estimates)
                eo = sum(monthly_estimates[k].est_output_tokens for k in keys if k in monthly_estimates)

            usd = (ei / 1e6) * in_rate + (eo / 1e6) * out_rate
            estimates.append(BillingEstimate(
                scope=scope,
                est_input_tokens=round(ei, 2),
                est_output_tokens=round(eo, 2),
                total_usd=round(usd, 2),
                total_local=round(usd * fx_rate, 2),
                local_currency=config.local_currency,
            ))

        return estimates + list(monthly_estimates.values())


def _empty_monthly() -> dict:
    return {"sessions": 0, "messages": 0, "tool_calls": 0, "active_days": 0, "tokens": 0}
