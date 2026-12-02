"""Chart generation for financial analysis.

Produces matplotlib charts:
- Multi-year trend lines (revenue, margins, EPS)
- Company comparison heatmaps (z-scored ratios)
- Insider trading timelines
"""

from __future__ import annotations

import base64
import io
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns

from src.insiders import InsiderAnalysis
from src.ratios import RatioResult
from src.trends import TrendAnalysis

matplotlib.use("Agg")

# Bloomberg-inspired dark theme
DARK_BG = "#0d1117"
SURFACE = "#161b22"
GRID = "#21262d"
TEXT = "#e6edf3"
MUTED = "#8b949e"
GREEN = "#3fb950"
RED = "#f85149"
BLUE = "#58a6ff"
YELLOW = "#d29922"


def _apply_dark_theme():
    """Apply Bloomberg-style dark theme to matplotlib."""
    plt.rcParams.update(
        {
            "figure.facecolor": DARK_BG,
            "axes.facecolor": SURFACE,
            "axes.edgecolor": GRID,
            "axes.labelcolor": MUTED,
            "text.color": TEXT,
            "xtick.color": MUTED,
            "ytick.color": MUTED,
            "grid.color": GRID,
            "grid.alpha": 0.5,
            "font.family": "monospace",
            "font.size": 9,
        }
    )


def _fig_to_base64(fig) -> str:
    """Convert a matplotlib figure to a base64-encoded PNG string."""
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight", facecolor=fig.get_facecolor())
    buf.seek(0)
    encoded = base64.b64encode(buf.read()).decode("utf-8")
    plt.close(fig)
    return encoded


def _fig_to_file(fig, path: str):
    """Save a matplotlib figure to a file."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)


def render_trend_chart(analysis: TrendAnalysis, save_path: str | None = None) -> str:
    """Render multi-year trend chart: revenue + margins + EPS.

    Returns base64-encoded PNG string. Optionally saves to file.
    """
    _apply_dark_theme()

    years_data = list(reversed(analysis.years))  # Oldest first for x-axis
    labels = [y.year for y in years_data]

    fig, axes = plt.subplots(1, 3, figsize=(14, 4))
    fig.suptitle(
        f"{analysis.ticker} — Financial Trends", color=TEXT, fontsize=12, fontweight="bold"
    )

    # Revenue & Net Income (bar chart)
    ax = axes[0]
    revenues = [y.revenue / 1e9 if y.revenue else 0 for y in years_data]
    net_incomes = [y.net_income / 1e9 if y.net_income else 0 for y in years_data]
    x = np.arange(len(labels))
    width = 0.35
    ax.bar(x - width / 2, revenues, width, color=BLUE, alpha=0.8, label="Revenue")
    ax.bar(x + width / 2, net_incomes, width, color=GREEN, alpha=0.8, label="Net Income")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=7)
    ax.set_title("Revenue & Net Income ($B)", fontsize=9, color=MUTED)
    ax.legend(fontsize=7, facecolor=SURFACE, edgecolor=GRID)
    ax.grid(axis="y", alpha=0.3)

    # Margins (line chart)
    ax = axes[1]
    op_margins = []
    net_margins = []
    for y in years_data:
        op_margins.append(
            y.operating_income / y.revenue * 100 if y.operating_income and y.revenue else None
        )
        net_margins.append(y.net_income / y.revenue * 100 if y.net_income and y.revenue else None)

    if any(v is not None for v in op_margins):
        ax.plot(labels, op_margins, color=BLUE, marker="o", markersize=4, label="Operating")
    if any(v is not None for v in net_margins):
        ax.plot(labels, net_margins, color=GREEN, marker="o", markersize=4, label="Net")
    ax.set_title("Margins (%)", fontsize=9, color=MUTED)
    ax.legend(fontsize=7, facecolor=SURFACE, edgecolor=GRID)
    ax.grid(axis="y", alpha=0.3)

    # EPS (line chart)
    ax = axes[2]
    eps_values = [y.eps if y.eps else None for y in years_data]
    if any(v is not None for v in eps_values):
        ax.plot(labels, eps_values, color=YELLOW, marker="s", markersize=4, linewidth=2)
        ax.fill_between(labels, 0, eps_values, alpha=0.1, color=YELLOW)
    ax.set_title("EPS ($)", fontsize=9, color=MUTED)
    ax.grid(axis="y", alpha=0.3)

    fig.tight_layout()

    if save_path:
        _fig_to_file(fig, save_path)
        return ""
    return _fig_to_base64(fig)


def render_heatmap(
    company_ratios: dict[str, list[RatioResult]],
    save_path: str | None = None,
) -> str:
    """Render a z-scored ratio comparison heatmap.

    Companies as rows, ratios as columns. Color indicates relative strength
    within each metric (green = strong, red = weak).

    Returns base64-encoded PNG string.
    """
    _apply_dark_theme()

    tickers = list(company_ratios.keys())
    if not tickers:
        return ""

    ratio_names = [r.name for r in company_ratios[tickers[0]]]
    data = []
    for ticker in tickers:
        row = []
        for r in company_ratios[ticker]:
            row.append(r.value if r.value is not None else float("nan"))
        data.append(row)

    arr = np.array(data)

    # Z-score each column (ratio) for relative comparison
    with np.errstate(invalid="ignore"):
        means = np.nanmean(arr, axis=0)
        stds = np.nanstd(arr, axis=0)
        stds[stds == 0] = 1
        z_scored = (arr - means) / stds

    fig, ax = plt.subplots(figsize=(max(10, len(ratio_names) * 0.8), max(3, len(tickers) * 0.6)))

    # Custom annotations: show actual values, color by z-score
    annot = []
    for i, ticker in enumerate(tickers):
        row = []
        for j, r in enumerate(company_ratios[ticker]):
            if r.value is None:
                row.append("N/A")
            elif abs(r.value) < 1:
                row.append(f"{r.value:.1%}")
            else:
                row.append(f"{r.value:.2f}")
        annot.append(row)

    sns.heatmap(
        z_scored,
        annot=annot,
        fmt="",
        xticklabels=ratio_names,
        yticklabels=tickers,
        cmap="RdYlGn",
        center=0,
        linewidths=0.5,
        linecolor=GRID,
        cbar_kws={"label": "Relative Strength (z-score)", "shrink": 0.8},
        ax=ax,
    )

    ax.set_title("Financial Ratio Comparison — Relative Strength", fontsize=11, color=TEXT, pad=12)
    ax.tick_params(axis="x", rotation=45, labelsize=8)
    ax.tick_params(axis="y", rotation=0, labelsize=9)

    fig.tight_layout()

    if save_path:
        _fig_to_file(fig, save_path)
        return ""
    return _fig_to_base64(fig)


def render_insider_timeline(
    analysis: InsiderAnalysis,
    save_path: str | None = None,
) -> str:
    """Render insider trading timeline: buys (green) vs sells (red).

    Circle size proportional to transaction value.

    Returns base64-encoded PNG string.
    """
    _apply_dark_theme()

    if not analysis.trades:
        return ""

    fig, ax = plt.subplots(figsize=(12, 4))

    for trade in analysis.trades:
        color = GREEN if trade.transaction_type == "buy" else RED
        size = max(20, min(500, trade.value / 50000))
        y = 1 if trade.transaction_type == "buy" else -1
        alpha = 0.4 if trade.is_10b5_1 else 0.8  # Dimmer for planned trades

        ax.scatter(trade.date, y, s=size, c=color, alpha=alpha, edgecolors="none")

    ax.axhline(y=0, color=GRID, linewidth=0.5)
    ax.set_yticks([-1, 0, 1])
    ax.set_yticklabels(["Sells", "", "Buys"], fontsize=9)
    ax.set_title(f"{analysis.ticker} — Insider Trading Activity", fontsize=11, color=TEXT)

    # Rotate x labels
    plt.xticks(rotation=45, fontsize=7)
    ax.grid(axis="x", alpha=0.2)

    # Sentiment summary
    s = analysis.sentiment_12m
    buys = f"{s.total_buys} buys (${s.buy_value / 1e6:.1f}M)"
    sells = f"{s.total_sells} sells (${s.sell_value / 1e6:.1f}M)"
    summary = f"12M: {buys} | {sells} | {s.signal}"
    ax.text(
        0.5,
        -0.25,
        summary,
        transform=ax.transAxes,
        ha="center",
        fontsize=8,
        color=MUTED,
    )

    fig.tight_layout()

    if save_path:
        _fig_to_file(fig, save_path)
        return ""
    return _fig_to_base64(fig)
