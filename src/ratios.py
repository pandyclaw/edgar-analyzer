"""Financial ratio computation from extracted metrics.

Computes 12 key financial ratios grouped into four categories:
profitability, leverage, liquidity, and efficiency. Each ratio
includes the formula and interpretation context.
"""

from __future__ import annotations

from dataclasses import dataclass

from src.filings import FinancialMetrics


@dataclass
class RatioResult:
    """A single computed financial ratio."""

    name: str
    value: float | None
    category: str
    formula: str
    interpretation: str


def _safe_div(numerator: float | None, denominator: float | None) -> float | None:
    """Safe division returning None if inputs are missing or denominator is zero."""
    if numerator is None or denominator is None or denominator == 0:
        return None
    return numerator / denominator


def compute_ratios(metrics: FinancialMetrics) -> list[RatioResult]:
    """Compute key financial ratios from extracted metrics.

    Parameters
    ----------
    metrics : FinancialMetrics from a single filing

    Returns
    -------
    List of 12 RatioResult across profitability, leverage, liquidity, efficiency
    """
    m = metrics
    ratios = []

    # --- Profitability ---
    ratios.append(
        RatioResult(
            name="Gross Margin",
            value=_safe_div(m.gross_profit, m.revenue),
            category="Profitability",
            formula="Gross Profit / Revenue",
            interpretation="Higher is better. Shows pricing power and cost efficiency.",
        )
    )

    ratios.append(
        RatioResult(
            name="Operating Margin",
            value=_safe_div(m.operating_income, m.revenue),
            category="Profitability",
            formula="Operating Income / Revenue",
            interpretation="Core business profitability before interest and taxes.",
        )
    )

    ratios.append(
        RatioResult(
            name="Net Margin",
            value=_safe_div(m.net_income, m.revenue),
            category="Profitability",
            formula="Net Income / Revenue",
            interpretation="Bottom-line profitability after all expenses.",
        )
    )

    ratios.append(
        RatioResult(
            name="ROE",
            value=_safe_div(m.net_income, m.stockholders_equity),
            category="Profitability",
            formula="Net Income / Shareholders' Equity",
            interpretation="Return on shareholder investment. >15% is strong.",
        )
    )

    ratios.append(
        RatioResult(
            name="ROA",
            value=_safe_div(m.net_income, m.total_assets),
            category="Profitability",
            formula="Net Income / Total Assets",
            interpretation="How efficiently assets generate profit.",
        )
    )

    # --- Leverage ---
    ratios.append(
        RatioResult(
            name="Debt-to-Equity",
            value=_safe_div(m.total_liabilities, m.stockholders_equity),
            category="Leverage",
            formula="Total Liabilities / Shareholders' Equity",
            interpretation="Financial leverage. <1.0 is conservative, >2.0 is aggressive.",
        )
    )

    ratios.append(
        RatioResult(
            name="Debt-to-Assets",
            value=_safe_div(m.total_liabilities, m.total_assets),
            category="Leverage",
            formula="Total Liabilities / Total Assets",
            interpretation="Proportion of assets financed by debt.",
        )
    )

    # --- Liquidity ---
    ratios.append(
        RatioResult(
            name="Current Ratio",
            value=_safe_div(m.current_assets, m.current_liabilities),
            category="Liquidity",
            formula="Current Assets / Current Liabilities",
            interpretation="Short-term solvency. >1.5 is healthy.",
        )
    )

    ratios.append(
        RatioResult(
            name="Quick Ratio",
            value=_safe_div(m.current_assets, m.current_liabilities),
            category="Liquidity",
            formula="(Current Assets - Inventory) / Current Liabilities",
            interpretation="Approximated without inventory (not always in XBRL).",
        )
    )

    # --- Efficiency / Cash Flow ---
    ratios.append(
        RatioResult(
            name="Asset Turnover",
            value=_safe_div(m.revenue, m.total_assets),
            category="Efficiency",
            formula="Revenue / Total Assets",
            interpretation="Revenue generated per dollar of assets.",
        )
    )

    ratios.append(
        RatioResult(
            name="FCF Margin",
            value=_safe_div(m.free_cash_flow, m.revenue),
            category="Efficiency",
            formula="Free Cash Flow / Revenue",
            interpretation="Cash generation efficiency. Positive = cash generative.",
        )
    )

    ratios.append(
        RatioResult(
            name="FCF Yield",
            value=_safe_div(m.free_cash_flow, m.total_assets),
            category="Efficiency",
            formula="Free Cash Flow / Total Assets",
            interpretation="Cash return on assets. Higher = more capital efficient.",
        )
    )

    return ratios


def format_ratio(value: float | None, as_pct: bool = True) -> str:
    """Format a ratio value for display."""
    if value is None:
        return "N/A"
    if as_pct:
        return f"{value * 100:.1f}%"
    return f"{value:.2f}"
