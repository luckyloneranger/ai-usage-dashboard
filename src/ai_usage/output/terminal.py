"""Rich terminal output renderer."""

from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from ai_usage.models import DashboardResult


def render_terminal(result: DashboardResult, scope: str | None = None) -> None:
    console = Console()

    if result.warnings:
        for w in result.warnings:
            console.print(f"[yellow]Warning:[/yellow] {w}")
        console.print()

    # Combined billing summary
    table = Table(title="Billing Summary", show_header=True, header_style="bold cyan")
    table.add_column("Scope", style="dim")
    table.add_column("USD", justify="right", style="green")
    show_local = result.local_currency != "USD"
    if show_local:
        table.add_column(result.local_currency, justify="right", style="yellow")
    for b in result.combined_billing:
        if scope and b.scope not in (scope, ):
            continue
        row = [b.scope, f"${b.total_usd:,.2f}"]
        if show_local:
            row.append(f"{b.total_local:,.0f}")
        table.add_row(*row)
    console.print(table)
    console.print()

    # Per-provider usage
    for provider in result.providers:
        ptable = Table(title=f"{provider.provider_name.title()} Usage", show_header=True, header_style="bold magenta")
        ptable.add_column("Scope", style="dim")
        ptable.add_column("Sessions", justify="right")
        ptable.add_column("Tokens", justify="right")
        ptable.add_column("Messages", justify="right")
        items = sorted(provider.summary.items())
        if scope:
            items = [(s, b) for s, b in items if s == scope]
        for s, bucket in items:
            ptable.add_row(s, str(bucket.sessions), f"{bucket.tokens:,}", str(bucket.messages))
        console.print(ptable)
        console.print()

    # Per-provider billing
    for provider in result.providers:
        if not provider.billing_summary:
            continue
        btable = Table(title=f"{provider.provider_name.title()} Billing", show_header=True, header_style="bold blue")
        btable.add_column("Scope", style="dim")
        btable.add_column("Input Tokens", justify="right")
        btable.add_column("Output Tokens", justify="right")
        btable.add_column("USD", justify="right", style="green")
        bills = provider.billing_summary
        if scope:
            bills = [b for b in bills if b.scope == scope]
        for b in bills:
            btable.add_row(b.scope, f"{b.est_input_tokens:,.0f}", f"{b.est_output_tokens:,.0f}", f"${b.total_usd:,.2f}")
        console.print(btable)
        console.print()
