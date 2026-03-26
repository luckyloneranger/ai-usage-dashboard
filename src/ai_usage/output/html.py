"""HTML dashboard renderer using Jinja2."""

from __future__ import annotations

import webbrowser
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from ai_usage.helpers import safe_json_for_html
from ai_usage.models import DashboardResult

TEMPLATE_DIR = Path(__file__).parent.parent / "templates"


def render_html(
    result: DashboardResult,
    output_path: Path | None = None,
    open_browser: bool = False,
    config=None,
) -> Path:
    if output_path is None:
        output_path = Path.home() / "ai-usage-dashboard.html"

    env = Environment(loader=FileSystemLoader(str(TEMPLATE_DIR)), autoescape=False)
    template = env.get_template("dashboard.html")

    data = _build_template_data(result, config)
    data_json = safe_json_for_html(data)

    html = template.render(data_json=data_json)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")

    if open_browser:
        try:
            webbrowser.open(output_path.as_uri())
        except Exception:
            import sys
            print(f"Could not open browser. Dashboard saved to: {output_path}", file=sys.stderr)

    return output_path


def _build_template_data(result: DashboardResult, config=None) -> dict:
    """Build the nested dict structure the legacy dashboard JS expects.

    The template JS was written for the old single-file format with arrays
    keyed by scope, specific field names like total_usd_est, total_inr_est,
    assistant_output_tokens, etc.  We translate from the new dataclass model.
    """
    fx_rate = result.fx_rate

    # Find providers by name (may be absent)
    copilot_pr = _find_provider(result, "copilot")
    claude_pr = _find_provider(result, "claude")
    mai_pr = _find_provider(result, "mai")

    # Detect claude model for billing_assumptions
    claude_model = None
    claude_in_rate = 5.0
    claude_out_rate = 25.0
    if claude_pr:
        claude_model = claude_pr.metadata.get("favorite_model")
        # Try to get rates from billing
        from ai_usage.billing.pricing import detect_pricing
        claude_in_rate, claude_out_rate = detect_pricing(claude_model)

    # --- copilot section ---
    copilot_summary = []
    copilot_monthly = []
    copilot_billing = []
    copilot_billing_monthly = []
    copilot_meta = {"sources": [], "recently_used_models": [], "note": ""}
    if copilot_pr:
        copilot_meta = copilot_pr.metadata
        for scope in ("month", "year", "all"):
            b = copilot_pr.summary.get(scope)
            if b:
                copilot_summary.append({
                    "scope": scope,
                    "sessions": b.sessions,
                    "premium_requests_est": b.messages,  # messages used as premium reqs
                    "assistant_messages": b.messages,
                    "assistant_output_tokens": b.tokens,
                    "favorite_model": b.favorite_model,
                })
        for key in sorted(copilot_pr.monthly):
            b = copilot_pr.monthly[key]
            copilot_monthly.append({
                "scope": key,
                "sessions": b.sessions,
                "premium_requests_est": b.messages,
                "assistant_messages": b.messages,
                "assistant_output_tokens": b.tokens,
                "favorite_model": b.favorite_model,
            })
        for be in copilot_pr.billing_summary:
            copilot_billing.append({
                "scope": be.scope,
                "total_usd_est": be.total_usd,
                "total_inr_est": be.total_usd * fx_rate,
                "seat_usd_est": 0,
                "overage_usd_est": 0,
                "weighted_premium_requests_est": 0,
            })
        for be in copilot_pr.billing_monthly:
            copilot_billing_monthly.append({
                "scope": be.scope,
                "total_usd_est": be.total_usd,
                "total_inr_est": be.total_usd * fx_rate,
            })

    # --- claude section ---
    claude_summary = []
    claude_monthly = []
    claude_billing = []
    claude_billing_monthly = []
    claude_meta = {"favorite_model_all_time": claude_model, "note": ""}
    if claude_pr:
        claude_meta = {**claude_pr.metadata, "favorite_model_all_time": claude_model}
        for scope in ("month", "year", "all"):
            b = claude_pr.summary.get(scope)
            if b:
                claude_summary.append({
                    "scope": scope,
                    "sessions": b.sessions,
                    "messages": b.messages,
                    "tool_calls": b.tool_calls,
                    "active_days": b.active_days,
                    "total_tokens": b.tokens,
                    "favorite_model": b.favorite_model,
                })
        for key in sorted(claude_pr.monthly):
            b = claude_pr.monthly[key]
            claude_monthly.append({
                "scope": key,
                "sessions": b.sessions,
                "messages": b.messages,
                "tool_calls": b.tool_calls,
                "active_days": b.active_days,
                "total_tokens": b.tokens,
                "favorite_model": b.favorite_model,
            })
        for be in claude_pr.billing_summary:
            claude_billing.append({
                "scope": be.scope,
                "est_input_tokens": be.est_input_tokens,
                "est_output_tokens": be.est_output_tokens,
                "total_usd_est": be.total_usd,
                "total_inr_est": be.total_usd * fx_rate,
            })
        for be in claude_pr.billing_monthly:
            claude_billing_monthly.append({
                "scope": be.scope,
                "est_input_tokens": be.est_input_tokens,
                "est_output_tokens": be.est_output_tokens,
                "total_usd_est": be.total_usd,
                "total_inr_est": be.total_usd * fx_rate,
            })

    # --- combined section ---
    combined_summary = []
    combined_billing = []
    combined_monthly = []
    combined_billing_monthly = []

    # Build combined summary from copilot + claude
    for scope in ("month", "year", "all"):
        cop_s = _find_in_list(copilot_summary, scope)
        cla_s = _find_in_list(claude_summary, scope)
        cop_sessions = cop_s.get("sessions", 0) if cop_s else 0
        cla_sessions = cla_s.get("sessions", 0) if cla_s else 0
        cop_tokens = cop_s.get("assistant_output_tokens", 0) if cop_s else 0
        cla_tokens = cla_s.get("total_tokens", 0) if cla_s else 0
        combined_summary.append({
            "scope": scope,
            "copilot_sessions": cop_sessions,
            "claude_sessions": cla_sessions,
            "total_sessions": cop_sessions + cla_sessions,
            "copilot_output_tokens": cop_tokens,
            "claude_tokens": cla_tokens,
            "known_tokens_est": cop_tokens + cla_tokens,
        })

    # Build combined billing
    for be in result.combined_billing:
        cop_b = _find_in_list(copilot_billing, be.scope)
        cla_b = _find_in_list(claude_billing, be.scope)
        combined_billing.append({
            "scope": be.scope,
            "copilot_usd_est": cop_b.get("total_usd_est", 0) if cop_b else 0,
            "claude_usd_est": cla_b.get("total_usd_est", 0) if cla_b else 0,
            "total_usd_est": be.total_usd,
            "total_inr_est": be.total_usd * fx_rate,
        })

    # Combined monthly usage
    all_monthly_keys = sorted(
        set(r["scope"] for r in copilot_monthly)
        | set(r["scope"] for r in claude_monthly)
    )
    for key in all_monthly_keys:
        cop_m = _find_in_list(copilot_monthly, key)
        cla_m = _find_in_list(claude_monthly, key)
        cop_sessions = cop_m.get("sessions", 0) if cop_m else 0
        cla_sessions = cla_m.get("sessions", 0) if cla_m else 0
        cop_tokens = cop_m.get("assistant_output_tokens", 0) if cop_m else 0
        cla_tokens = cla_m.get("total_tokens", 0) if cla_m else 0
        combined_monthly.append({
            "scope": key,
            "copilot_sessions": cop_sessions,
            "claude_sessions": cla_sessions,
            "total_sessions": cop_sessions + cla_sessions,
            "copilot_output_tokens": cop_tokens,
            "claude_tokens": cla_tokens,
            "known_tokens_est": cop_tokens + cla_tokens,
        })

    # Combined billing monthly
    cop_bm_keys = {r["scope"] for r in copilot_billing_monthly}
    cla_bm_keys = {r["scope"] for r in claude_billing_monthly}
    for key in sorted(cop_bm_keys | cla_bm_keys):
        cop_bm = _find_in_list(copilot_billing_monthly, key)
        cla_bm = _find_in_list(claude_billing_monthly, key)
        cop_usd = cop_bm.get("total_usd_est", 0) if cop_bm else 0
        cla_usd = cla_bm.get("total_usd_est", 0) if cla_bm else 0
        total = cop_usd + cla_usd
        combined_billing_monthly.append({
            "scope": key,
            "copilot_usd_est": cop_usd,
            "claude_usd_est": cla_usd,
            "total_usd_est": total,
            "total_inr_est": total * fx_rate,
        })

    # --- mai telemetry ---
    mai_data = {"all_time": {"lines_generated": 0, "chars_generated": 0, "lines_removed": 0, "chars_removed": 0, "sessions": 0}, "monthly": []}
    if mai_pr:
        mai_data = {
            "all_time": mai_pr.metadata,
            "monthly": [],
        }

    # --- daily data for charts ---
    copilot_daily = []
    if copilot_pr:
        for key in sorted(copilot_pr.daily):
            b = copilot_pr.daily[key]
            copilot_daily.append({"date": key, "sessions": b.sessions, "tokens": b.tokens, "messages": b.messages})

    claude_daily = []
    claude_tokens_by_model = {}
    claude_daily_tokens_by_model = {}
    claude_model_input_output = {}
    if claude_pr:
        for key in sorted(claude_pr.daily):
            b = claude_pr.daily[key]
            claude_daily.append({"date": key, "sessions": b.sessions, "tokens": b.tokens, "messages": b.messages, "tool_calls": b.tool_calls})
        claude_tokens_by_model = claude_pr.metadata.get("tokens_by_model", {})
        claude_daily_tokens_by_model = claude_pr.metadata.get("daily_tokens_by_model", {})
        claude_model_input_output = claude_pr.metadata.get("model_input_output", {})

    return {
        "metadata": {
            "generated_at": result.generated_at.isoformat().replace("+00:00", "Z"),
            "warnings": result.warnings,
            "billing_assumptions": {
                "copilot_enterprise_seat_usd_per_month": config.copilot_enterprise_seat_usd_per_month if config else 39.0,
                "copilot_premium_request_usd": config.copilot_premium_request_usd if config else 0.04,
                "copilot_enterprise_included_requests_per_month": config.copilot_included_requests_per_month if config else 1000.0,
                "copilot_gpt54_xhigh_multiplier_assumption": config.copilot_gpt54_xhigh_multiplier if config else 50.0,
                "claude_detected_model": claude_model,
                "claude_in_rate_usd_per_mtok": claude_in_rate,
                "claude_out_rate_usd_per_mtok": claude_out_rate,
                "usd_inr_avg_30d": fx_rate,
                "usd_inr_source": "computed",
                "local_currency": config.local_currency if config else "USD",
            },
            "notes": [],
        },
        "copilot": {
            "metadata": copilot_meta,
            "summary": copilot_summary,
            "billing": copilot_billing,
            "monthly": copilot_monthly,
            "billing_monthly": copilot_billing_monthly,
            "daily": copilot_daily,
            "model_counts": copilot_pr.metadata.get("model_counts", {}) if copilot_pr else {},
        },
        "claude": {
            "metadata": claude_meta,
            "summary": claude_summary,
            "billing": claude_billing,
            "monthly": claude_monthly,
            "billing_monthly": claude_billing_monthly,
            "daily": claude_daily,
            "tokens_by_model": claude_tokens_by_model,
            "daily_tokens_by_model": claude_daily_tokens_by_model,
            "model_input_output": claude_model_input_output,
        },
        "combined": {
            "metadata": {"note": "Combined billing"},
            "summary": combined_summary,
            "billing": combined_billing,
            "monthly": combined_monthly,
            "billing_monthly": combined_billing_monthly,
        },
        "mai_telemetry": mai_data,
    }


def _find_provider(result: DashboardResult, name: str):
    for p in result.providers:
        if p.provider_name == name:
            return p
    return None


def _find_in_list(arr: list[dict], scope: str) -> dict | None:
    for item in arr:
        if item.get("scope") == scope:
            return item
    return None
