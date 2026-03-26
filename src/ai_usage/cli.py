"""Click CLI entry point."""

from __future__ import annotations

from pathlib import Path

import click

from ai_usage import __version__
from ai_usage.config import load_config
from ai_usage.pipeline import run_pipeline


@click.command()
@click.option("--html", is_flag=True, help="Start local dashboard server (refreshes on reload)")
@click.option("--html-file", type=click.Path(), default=None, help="Write static HTML file to path")
@click.option("--json", "json_out", is_flag=True, help="Output JSON to stdout")
@click.option("--csv", "csv_dir", type=click.Path(), default=None, help="Export CSV to directory")
@click.option("--scope", type=click.Choice(["month", "year", "all"]), default=None, help="Filter to scope")
@click.option("--providers", type=str, default=None, help="Comma-separated provider list")
@click.option("--port", type=int, default=9120, help="Port for dashboard server (default: 9120)")
@click.option("--no-open", is_flag=True, help="Don't open browser automatically")
@click.option("--config", "config_path", type=click.Path(exists=False), default=None, help="Config file path")
@click.version_option(version=__version__)
def main(
    html: bool,
    html_file: str | None,
    json_out: bool,
    csv_dir: str | None,
    scope: str | None,
    providers: str | None,
    port: int,
    no_open: bool,
    config_path: str | None,
) -> None:
    """AI Usage Dashboard — track Copilot & Claude Code usage with billing estimates."""
    cli_overrides = {}
    if providers:
        cli_overrides["providers"] = [p.strip() for p in providers.split(",")]
    if scope:
        cli_overrides["scope"] = scope

    cfg = load_config(
        config_path=Path(config_path) if config_path else None,
        cli_overrides=cli_overrides if cli_overrides else None,
    )

    if html:
        from ai_usage.output.server import serve
        serve(cfg, port=port, open_browser=not no_open)
    elif html_file:
        click.echo("Collecting data...", err=True)
        result = run_pipeline(cfg)
        from ai_usage.output.html import render_html
        path = render_html(result, output_path=Path(html_file), open_browser=not no_open, config=cfg)
        click.echo(f"Dashboard written to: {path}", err=True)
    elif json_out:
        click.echo("Collecting data...", err=True)
        result = run_pipeline(cfg)
        from ai_usage.output.json_out import render_json
        click.echo(render_json(result))
    elif csv_dir:
        click.echo("Collecting data...", err=True)
        result = run_pipeline(cfg)
        from ai_usage.output.csv_out import render_csv
        out = render_csv(result, output_dir=Path(csv_dir))
        click.echo(f"CSV files written to: {out}", err=True)
    else:
        click.echo("Collecting data...", err=True)
        result = run_pipeline(cfg)
        from ai_usage.output.terminal import render_terminal
        render_terminal(result, scope=scope)
