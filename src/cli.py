"""CLI interface for edgar-analyzer.

Usage:
    edgar-analyzer compare AAPL MSFT GOOG
    edgar-analyzer compare AAPL MSFT --filing-type 10-Q --output report.html
    edgar-analyzer ratios AAPL
"""

from __future__ import annotations

import click
from rich.console import Console
from rich.table import Table

from src.db import store_ratios
from src.filings import get_latest_metrics
from src.ratios import compute_ratios, format_ratio
from src.report import generate_report

console = Console()

PCT_RATIOS = {
    "Gross Margin",
    "Operating Margin",
    "Net Margin",
    "ROE",
    "ROA",
    "FCF Margin",
    "FCF Yield",
}


@click.group()
def main():
    """SEC EDGAR filing analyzer — financial metrics and company comparisons."""
    pass


@main.command()
@click.argument("tickers", nargs=-1, required=True)
@click.option(
    "--filing-type",
    "-f",
    default="10-K",
    type=click.Choice(["10-K", "10-Q"]),
    help="Filing type (default: 10-K annual)",
)
@click.option("--output", "-o", default=None, help="Output HTML file path")
def compare(tickers: tuple[str, ...], filing_type: str, output: str | None):
    """Compare financial ratios across multiple companies.

    Example: edgar-analyzer compare AAPL MSFT GOOG
    """
    if len(tickers) < 2:
        console.print("[red]Need at least 2 tickers to compare.[/red]")
        raise SystemExit(1)

    company_ratios = {}

    for ticker in tickers:
        ticker = ticker.upper()
        console.print(f"[blue]Fetching {filing_type} for {ticker}...[/blue]")

        try:
            metrics = get_latest_metrics(ticker, filing_type=filing_type)
            ratios = compute_ratios(metrics)
            company_ratios[ticker] = ratios

            store_ratios(
                ticker=ticker,
                period_end=metrics.period_end,
                filing_type=filing_type,
                company_name=metrics.company_name,
                filing_date=metrics.filing_date,
                ratios=ratios,
            )

            console.print(
                f"  [green]✓[/green] {metrics.company_name} "
                f"({metrics.filing_date}, period ending {metrics.period_end})"
            )
        except Exception as e:
            console.print(f"  [red]✗ Error fetching {ticker}: {e}[/red]")
            continue

    if len(company_ratios) < 2:
        console.print("[red]Need at least 2 successful fetches to compare.[/red]")
        raise SystemExit(1)

    _print_comparison_table(company_ratios)

    output_path = output or f"reports/{'_vs_'.join(company_ratios.keys())}.html"
    generate_report(company_ratios, filing_type=filing_type, output_path=output_path)
    console.print(f"\n[green]Report saved to {output_path}[/green]")


@main.command()
@click.argument("ticker")
@click.option(
    "--filing-type",
    "-f",
    default="10-K",
    type=click.Choice(["10-K", "10-Q"]),
    help="Filing type (default: 10-K annual)",
)
def ratios(ticker: str, filing_type: str):
    """Show financial ratios for a single company.

    Example: edgar-analyzer ratios AAPL
    """
    ticker = ticker.upper()
    console.print(f"[blue]Fetching {filing_type} for {ticker}...[/blue]")

    metrics = get_latest_metrics(ticker, filing_type=filing_type)
    computed = compute_ratios(metrics)

    store_ratios(
        ticker=ticker,
        period_end=metrics.period_end,
        filing_type=filing_type,
        company_name=metrics.company_name,
        filing_date=metrics.filing_date,
        ratios=computed,
    )

    console.print(
        f"[green]{metrics.company_name}[/green] — {filing_type} "
        f"filed {metrics.filing_date} (period ending {metrics.period_end})\n"
    )

    table = Table(show_header=True, header_style="bold")
    table.add_column("Category", style="dim")
    table.add_column("Ratio")
    table.add_column("Value", justify="right")
    table.add_column("Formula", style="dim")

    current_category = None
    for r in computed:
        cat_display = r.category if r.category != current_category else ""
        current_category = r.category

        is_pct = r.name in PCT_RATIOS
        val_str = format_ratio(r.value, as_pct=is_pct)

        if r.value is not None and r.value > 0.15:
            val_str = f"[green]{val_str}[/green]"
        elif r.value is not None and r.value < 0:
            val_str = f"[red]{val_str}[/red]"

        table.add_row(cat_display, r.name, val_str, r.formula)

    console.print(table)


def _print_comparison_table(company_ratios: dict[str, list]) -> None:
    """Print a rich comparison table to the terminal."""
    tickers = list(company_ratios.keys())

    table = Table(title="Financial Ratio Comparison", show_header=True, header_style="bold")
    table.add_column("Ratio", style="bold")
    for ticker in tickers:
        table.add_column(ticker, justify="right")

    first_ratios = list(company_ratios.values())[0]
    current_category = None

    for ratio in first_ratios:
        if ratio.category != current_category:
            if current_category is not None:
                table.add_row(*[""] * (len(tickers) + 1))
            table.add_row(f"[blue]{ratio.category}[/blue]", *[""] * len(tickers))
            current_category = ratio.category

        values = []
        for ticker in tickers:
            matching = [r for r in company_ratios[ticker] if r.name == ratio.name]
            val = matching[0].value if matching else None
            is_pct = ratio.name in PCT_RATIOS
            values.append(format_ratio(val, as_pct=is_pct))

        table.add_row(f"  {ratio.name}", *values)

    console.print()
    console.print(table)


if __name__ == "__main__":
    main()
