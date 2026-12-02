"""CLI interface for edgar-analyzer.

Usage:
    edgar-analyzer compare AAPL MSFT GOOG     # Side-by-side ratio comparison
    edgar-analyzer ratios AAPL                 # Single company ratios
    edgar-analyzer trend AAPL                  # Multi-year trend analysis
    edgar-analyzer insiders AAPL               # Insider trading analysis
    edgar-analyzer heatmap AAPL MSFT GOOG      # Visual ratio heatmap
"""

from __future__ import annotations

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from src.charts import render_heatmap, render_insider_timeline, render_trend_chart
from src.db import store_ratios
from src.filings import get_latest_metrics
from src.insiders import get_insider_trades
from src.ratios import compute_ratios, format_ratio
from src.report import generate_report
from src.scoring import altman_z_score, dupont_decomposition, piotroski_fscore
from src.segments import get_revenue_segments
from src.trends import get_multi_year_metrics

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


def _cagr_color(val: float | None) -> str:
    return "green" if (val or 0) > 0 else "red"


@click.group()
def main():
    """SEC EDGAR research tool — financial analysis, trends, insider trading."""
    pass


# ---------------------------------------------------------------------------
# compare (existing, unchanged)
# ---------------------------------------------------------------------------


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
    """Compare financial ratios across multiple companies."""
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


# ---------------------------------------------------------------------------
# ratios (existing, unchanged)
# ---------------------------------------------------------------------------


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
    """Show financial ratios for a single company."""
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


# ---------------------------------------------------------------------------
# trend (NEW)
# ---------------------------------------------------------------------------


@main.command()
@click.argument("ticker")
def trend(ticker: str):
    """Multi-year financial trend analysis with charts.

    Example: edgar-analyzer trend AAPL
    """
    ticker = ticker.upper()
    console.print(f"[blue]Analyzing {ticker} multi-year trends...[/blue]\n")

    analysis = get_multi_year_metrics(ticker)

    # Summary panel
    cagr_rev = f"{analysis.revenue_cagr:.1%}" if analysis.revenue_cagr else "N/A"
    cagr_ni = f"{analysis.net_income_cagr:.1%}" if analysis.net_income_cagr else "N/A"
    console.print(
        Panel(
            f"[bold]{analysis.company_name}[/bold] ({analysis.ticker})\n\n"
            f"Revenue CAGR: [{_cagr_color(analysis.revenue_cagr)}]{cagr_rev}[/]\n"
            f"Net Income CAGR: [{_cagr_color(analysis.net_income_cagr)}]{cagr_ni}[/]\n"
            f"Margin trend: {analysis.margin_trend}\n"
            f"Leverage trend: {analysis.leverage_trend}",
            title="Trend Summary",
            border_style="blue",
        )
    )

    # Year-by-year table
    table = Table(title="Annual Financials", show_header=True, header_style="bold")
    table.add_column("Year")
    table.add_column("Revenue", justify="right")
    table.add_column("Net Income", justify="right")
    table.add_column("Op Margin", justify="right")
    table.add_column("Net Margin", justify="right")
    table.add_column("FCF", justify="right")
    table.add_column("EPS", justify="right")
    table.add_column("D/E", justify="right")

    for y in analysis.years:
        rev = f"${y.revenue / 1e9:.1f}B" if y.revenue else "N/A"
        ni = f"${y.net_income / 1e9:.1f}B" if y.net_income else "N/A"
        opm = f"{y.operating_income / y.revenue:.1%}" if y.operating_income and y.revenue else "N/A"
        nm = f"{y.net_income / y.revenue:.1%}" if y.net_income and y.revenue else "N/A"
        fcf = f"${y.free_cash_flow / 1e9:.1f}B" if y.free_cash_flow else "N/A"
        eps = f"${y.eps:.2f}" if y.eps else "N/A"
        de = (
            f"{y.total_liabilities / y.stockholders_equity:.2f}"
            if y.total_liabilities and y.stockholders_equity
            else "N/A"
        )

        table.add_row(y.year, rev, ni, opm, nm, fcf, eps, de)

    console.print(table)

    # Generate and save chart
    chart_path = f"reports/{ticker}_trend.png"
    render_trend_chart(analysis, save_path=chart_path)
    console.print(f"\n[green]Trend chart saved to {chart_path}[/green]")


# ---------------------------------------------------------------------------
# insiders (NEW)
# ---------------------------------------------------------------------------


@main.command()
@click.argument("ticker")
@click.option("--months", "-m", default=12, help="Months of history (default: 12)")
def insiders(ticker: str, months: int):
    """Analyze insider trading activity from Form 4 filings.

    Example: edgar-analyzer insiders AAPL
    """
    ticker = ticker.upper()
    console.print(f"[blue]Parsing Form 4 filings for {ticker} (last {months} months)...[/blue]\n")

    analysis = get_insider_trades(ticker, months=months)

    console.print(f"[bold]{analysis.company_name}[/bold] — {len(analysis.trades)} insider trades\n")

    # Sentiment summary
    table = Table(title="Insider Sentiment", show_header=True, header_style="bold")
    table.add_column("Window")
    table.add_column("Buys", justify="right")
    table.add_column("Sells", justify="right")
    table.add_column("Net Value", justify="right")
    table.add_column("Signal")

    for s in [analysis.sentiment_3m, analysis.sentiment_6m, analysis.sentiment_12m]:
        net_color = "green" if s.net_value > 0 else "red" if s.net_value < 0 else "dim"
        signal_color = (
            "green" if s.signal == "NET BUY" else "red" if s.signal == "NET SELL" else "dim"
        )
        table.add_row(
            s.window_label,
            f"{s.total_buys} (${s.buy_value / 1e6:.1f}M)",
            f"{s.total_sells} (${s.sell_value / 1e6:.1f}M)",
            f"[{net_color}]${s.net_value / 1e6:+.1f}M[/{net_color}]",
            f"[{signal_color}]{s.signal}[/{signal_color}]",
        )

    console.print(table)

    # Largest trades
    if analysis.trades:
        console.print()
        top = Table(title="Largest Transactions", show_header=True, header_style="bold")
        top.add_column("Date")
        top.add_column("Insider")
        top.add_column("Position", style="dim")
        top.add_column("Type")
        top.add_column("Value", justify="right")
        top.add_column("Shares", justify="right")
        top.add_column("Price", justify="right")
        top.add_column("10b5-1")

        sorted_trades = sorted(analysis.trades, key=lambda t: t.value, reverse=True)
        for t in sorted_trades[:10]:
            type_color = "green" if t.transaction_type == "buy" else "red"
            top.add_row(
                t.date,
                t.insider_name,
                t.position,
                f"[{type_color}]{t.transaction_type.upper()}[/{type_color}]",
                f"${t.value / 1e6:.2f}M",
                f"{t.shares:,.0f}",
                f"${t.price_per_share:.2f}",
                "Yes" if t.is_10b5_1 else "",
            )

        console.print(top)

    # Clusters
    if analysis.clusters:
        console.print()
        console.print("[yellow]Trading Clusters Detected:[/yellow]")
        for c in analysis.clusters:
            console.print(
                f"  {c['date']}: {c['count']}× {c['direction']} "
                f"(${c['total_value'] / 1e6:.1f}M) by {', '.join(c['insiders'][:3])}"
            )

    # Save chart
    chart_path = f"reports/{ticker}_insiders.png"
    render_insider_timeline(analysis, save_path=chart_path)
    console.print(f"\n[green]Insider timeline saved to {chart_path}[/green]")


# ---------------------------------------------------------------------------
# heatmap (NEW)
# ---------------------------------------------------------------------------


@main.command()
@click.argument("tickers", nargs=-1, required=True)
@click.option("--output", "-o", default=None, help="Output PNG file path")
def heatmap(tickers: tuple[str, ...], output: str | None):
    """Generate a z-scored financial ratio heatmap.

    Example: edgar-analyzer heatmap AAPL MSFT GOOG AMZN META
    """
    if len(tickers) < 2:
        console.print("[red]Need at least 2 tickers.[/red]")
        raise SystemExit(1)

    company_ratios = {}

    for ticker in tickers:
        ticker = ticker.upper()
        console.print(f"[blue]Fetching {ticker}...[/blue]")
        try:
            metrics = get_latest_metrics(ticker)
            company_ratios[ticker] = compute_ratios(metrics)
            console.print(f"  [green]✓[/green] {metrics.company_name}")
        except Exception as e:
            console.print(f"  [red]✗ {ticker}: {e}[/red]")

    if len(company_ratios) < 2:
        console.print("[red]Need at least 2 successful fetches.[/red]")
        raise SystemExit(1)

    output_path = output or f"reports/heatmap_{'_'.join(company_ratios.keys())}.png"
    render_heatmap(company_ratios, save_path=output_path)
    console.print(f"\n[green]Heatmap saved to {output_path}[/green]")


# ---------------------------------------------------------------------------
# fundamentals (NEW)
# ---------------------------------------------------------------------------


@main.command()
@click.argument("ticker")
def fundamentals(ticker: str):
    """DuPont decomposition + Piotroski F-score.

    Example: edgar-analyzer fundamentals AAPL
    """
    ticker = ticker.upper()
    console.print(f"[blue]Analyzing {ticker} fundamentals...[/blue]\n")

    metrics = get_latest_metrics(ticker)

    # DuPont decomposition
    dupont = dupont_decomposition(metrics)

    console.print(
        Panel(
            f"[bold]DuPont Analysis[/bold] — {metrics.company_name}\n\n"
            f"ROE = Net Margin × Asset Turnover × Equity Multiplier\n"
            f"    = {_fmt_pct(dupont.net_margin)} × "
            f"{_fmt_ratio(dupont.asset_turnover)} × "
            f"{_fmt_ratio(dupont.equity_multiplier)}\n"
            f"    = {_fmt_pct(dupont.reconstructed_roe)}\n\n"
            f"Primary driver: {dupont.primary_driver}",
            title="DuPont Decomposition",
            border_style="blue",
        )
    )

    table = Table(show_header=True, header_style="bold")
    table.add_column("Component")
    table.add_column("Value", justify="right")
    table.add_column("Meaning")

    table.add_row(
        "Net Margin",
        _fmt_pct(dupont.net_margin),
        "How much profit per dollar of revenue",
    )
    table.add_row(
        "Asset Turnover",
        _fmt_ratio(dupont.asset_turnover),
        "Revenue generated per dollar of assets",
    )
    table.add_row(
        "Equity Multiplier",
        _fmt_ratio(dupont.equity_multiplier),
        "Total assets per dollar of equity (leverage)",
    )
    table.add_row(
        "ROE",
        _fmt_pct(dupont.roe),
        "Return on shareholders' equity",
    )

    console.print(table)

    # Piotroski F-score (without prior year for now)
    fscore = piotroski_fscore(metrics)

    color = "green" if fscore.total >= 7 else "yellow" if fscore.total >= 4 else "red"
    console.print()
    console.print(
        Panel(
            f"[bold {color}]{fscore.total}/9[/bold {color}] — {fscore.assessment}\n",
            title="Piotroski F-Score",
            border_style=color,
        )
    )

    sig_table = Table(show_header=True, header_style="bold")
    sig_table.add_column("Signal")
    sig_table.add_column("Pass", justify="center")

    for name, passed in fscore.signals.items():
        icon = "[green]✓[/green]" if passed else "[red]✗[/red]"
        sig_table.add_row(name, icon)

    console.print(sig_table)

    # Altman Z-score
    z = altman_z_score(metrics)
    z_color = "green" if z.zone == "Safe" else "yellow" if z.zone == "Grey" else "red"
    z_val = f"{z.z_score:.2f}" if z.z_score else "N/A"
    console.print()
    console.print(
        Panel(
            f"[bold {z_color}]{z_val}[/bold {z_color}] — {z.zone} Zone\n\n"
            f"Z = 1.2×X1 + 1.4×X2 + 3.3×X3 + 0.6×X4 + 1.0×X5\n"
            f"X1 (WC/TA): {_fmt_ratio(z.x1)}  "
            f"X2 (RE/TA): {_fmt_ratio(z.x2)}  "
            f"X3 (EBIT/TA): {_fmt_ratio(z.x3)}\n"
            f"X4 (Eq/TL): {_fmt_ratio(z.x4)}  "
            f"X5 (Rev/TA): {_fmt_ratio(z.x5)}",
            title="Altman Z-Score",
            border_style=z_color,
        )
    )


# ---------------------------------------------------------------------------
# segments (NEW)
# ---------------------------------------------------------------------------


@main.command()
@click.argument("ticker")
def segments(ticker: str):
    """Revenue segmentation by product and geography.

    Example: edgar-analyzer segments AAPL
    """
    ticker = ticker.upper()
    console.print(f"[blue]Extracting revenue segments for {ticker}...[/blue]\n")

    analysis = get_revenue_segments(ticker)

    console.print(
        f"[bold]{analysis.company_name}[/bold] — "
        f"FY {analysis.year} — "
        f"Total Revenue: ${(analysis.total_revenue or 0) / 1e9:.1f}B\n"
    )

    if analysis.product_segments:
        table = Table(title="Revenue by Product/Service", show_header=True, header_style="bold")
        table.add_column("Segment")
        table.add_column("Revenue", justify="right")
        table.add_column("% of Total", justify="right")
        table.add_column("", justify="left")

        for s in analysis.product_segments:
            pct = f"{s.pct_of_total:.1%}" if s.pct_of_total else "—"
            bar_width = int((s.pct_of_total or 0) * 30)
            bar = "[blue]" + "█" * bar_width + "[/blue]"
            table.add_row(s.name, f"${s.revenue / 1e9:.1f}B", pct, bar)

        console.print(table)
        console.print()

    if analysis.geo_segments:
        table = Table(title="Revenue by Geography", show_header=True, header_style="bold")
        table.add_column("Region")
        table.add_column("Revenue", justify="right")
        table.add_column("% of Total", justify="right")
        table.add_column("", justify="left")

        for s in analysis.geo_segments:
            pct = f"{s.pct_of_total:.1%}" if s.pct_of_total else "—"
            bar_width = int((s.pct_of_total or 0) * 30)
            bar = "[green]" + "█" * bar_width + "[/green]"
            table.add_row(s.name, f"${s.revenue / 1e9:.1f}B", pct, bar)

        console.print(table)

    if not analysis.product_segments and not analysis.geo_segments:
        console.print("[dim]No segment data available in XBRL filings.[/dim]")


# ---------------------------------------------------------------------------
# report (NEW — comprehensive single-company tear sheet)
# ---------------------------------------------------------------------------


@main.command()
@click.argument("ticker")
@click.option("--output", "-o", default=None, help="Output HTML file path")
def report(ticker: str, output: str | None):
    """Generate a comprehensive equity research report.

    Combines all analyses into a single HTML tear sheet:
    ratios, trends, insider activity, DuPont, Piotroski, Altman Z, segments.

    Example: edgar-analyzer report AAPL
    """
    ticker = ticker.upper()
    console.print(f"[blue]Generating comprehensive report for {ticker}...[/blue]")

    # Gather all data
    console.print("  Fetching financials...")
    metrics = get_latest_metrics(ticker)
    ratios = compute_ratios(metrics)

    console.print("  Analyzing trends...")
    trends = get_multi_year_metrics(ticker)

    console.print("  Parsing insider trades...")
    insider = get_insider_trades(ticker, months=12, max_filings=30)

    console.print("  Computing scores...")
    dupont = dupont_decomposition(metrics)
    fscore = piotroski_fscore(metrics)
    z = altman_z_score(metrics)

    console.print("  Extracting segments...")
    segs = get_revenue_segments(ticker)

    console.print("  Generating charts...")
    trend_chart = render_trend_chart(trends)
    insider_chart = render_insider_timeline(insider)

    # Build the HTML report
    from src.report_full import generate_full_report

    output_path = output or f"reports/{ticker}_report.html"
    generate_full_report(
        ticker=ticker,
        company_name=metrics.company_name,
        metrics=metrics,
        ratios=ratios,
        trends=trends,
        insider=insider,
        dupont=dupont,
        fscore=fscore,
        z_score=z,
        segments=segs,
        trend_chart_b64=trend_chart,
        insider_chart_b64=insider_chart,
        output_path=output_path,
    )

    console.print(f"\n[green]Full report saved to {output_path}[/green]")
    console.print("[dim]Open in a browser to view.[/dim]")


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def _fmt_pct(val: float | None) -> str:
    return f"{val:.1%}" if val is not None else "N/A"


def _fmt_ratio(val: float | None) -> str:
    return f"{val:.2f}x" if val is not None else "N/A"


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
