"""HTML dashboard renderer using Jinja2."""

from __future__ import annotations

import webbrowser
from dataclasses import asdict
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from ai_usage.helpers import safe_json_for_html
from ai_usage.models import DashboardResult

TEMPLATE_DIR = Path(__file__).parent.parent / "templates"


def render_html(
    result: DashboardResult,
    output_path: Path | None = None,
    open_browser: bool = False,
) -> Path:
    if output_path is None:
        output_path = Path.home() / "ai-usage-dashboard.html"

    env = Environment(loader=FileSystemLoader(str(TEMPLATE_DIR)), autoescape=False)
    template = env.get_template("dashboard.html")

    # Build the data structure the template JS expects
    data = _build_template_data(result)
    data_json = safe_json_for_html(data)

    html = template.render(data_json=data_json)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")

    if open_browser:
        webbrowser.open(output_path.as_uri())

    return output_path


def _build_template_data(result: DashboardResult) -> dict:
    """Build the nested dict structure the dashboard JS expects."""
    providers_data = {}
    for p in result.providers:
        providers_data[p.provider_name] = {
            "metadata": p.metadata,
            "summary": {k: asdict(v) for k, v in p.summary.items()},
            "monthly": {k: asdict(v) for k, v in p.monthly.items()},
            "billing_summary": [asdict(b) for b in p.billing_summary],
            "billing_monthly": [asdict(b) for b in p.billing_monthly],
        }

    return {
        "generated_at": result.generated_at.isoformat(),
        "warnings": result.warnings,
        "fx_rate": result.fx_rate,
        "local_currency": result.local_currency,
        "providers": providers_data,
        "combined_billing": [asdict(b) for b in result.combined_billing],
    }
