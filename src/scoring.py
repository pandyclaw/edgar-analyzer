"""Fundamental scoring models: DuPont decomposition and Piotroski F-score.

DuPont: Decomposes ROE into three drivers —
  ROE = Net Margin × Asset Turnover × Equity Multiplier

Piotroski F-score: 9-point binary scoring system for fundamental strength.
  Score 0-3 = weak, 4-6 = moderate, 7-9 = strong.
  Used by value investors to filter for quality within cheap stocks.
"""

from __future__ import annotations

from dataclasses import dataclass

from src.filings import FinancialMetrics


@dataclass
class DuPontDecomposition:
    """DuPont analysis: ROE broken into three components."""

    roe: float | None
    net_margin: float | None  # Net Income / Revenue
    asset_turnover: float | None  # Revenue / Total Assets
    equity_multiplier: float | None  # Total Assets / Equity
    reconstructed_roe: float | None  # margin × turnover × multiplier

    @property
    def primary_driver(self) -> str:
        """Identify which component contributes most to ROE."""
        if self.net_margin is None or self.asset_turnover is None or self.equity_multiplier is None:
            return "insufficient data"
        components = {
            "profitability (margin)": abs(self.net_margin),
            "efficiency (turnover)": abs(self.asset_turnover),
            "leverage (multiplier)": abs(self.equity_multiplier - 1),
        }
        return max(components, key=components.get)  # type: ignore[arg-type]


@dataclass
class PiotroskiScore:
    """Piotroski F-score: 9 binary signals for fundamental strength."""

    total: int
    signals: dict[str, bool]
    assessment: str  # "Strong", "Moderate", "Weak"

    @staticmethod
    def assess(score: int) -> str:
        if score >= 7:
            return "Strong"
        elif score >= 4:
            return "Moderate"
        return "Weak"


def dupont_decomposition(metrics: FinancialMetrics) -> DuPontDecomposition:
    """Compute DuPont decomposition from financial metrics.

    ROE = (Net Income / Revenue) × (Revenue / Assets) × (Assets / Equity)
        = Net Margin × Asset Turnover × Equity Multiplier
    """
    m = metrics

    net_margin = None
    if m.net_income is not None and m.revenue and m.revenue > 0:
        net_margin = m.net_income / m.revenue

    asset_turnover = None
    if m.revenue is not None and m.total_assets and m.total_assets > 0:
        asset_turnover = m.revenue / m.total_assets

    equity_multiplier = None
    if m.total_assets is not None and m.stockholders_equity and m.stockholders_equity > 0:
        equity_multiplier = m.total_assets / m.stockholders_equity

    roe = None
    if m.net_income is not None and m.stockholders_equity and m.stockholders_equity > 0:
        roe = m.net_income / m.stockholders_equity

    reconstructed = None
    if net_margin is not None and asset_turnover is not None and equity_multiplier is not None:
        reconstructed = net_margin * asset_turnover * equity_multiplier

    return DuPontDecomposition(
        roe=roe,
        net_margin=net_margin,
        asset_turnover=asset_turnover,
        equity_multiplier=equity_multiplier,
        reconstructed_roe=reconstructed,
    )


def piotroski_fscore(
    current: FinancialMetrics,
    prior: FinancialMetrics | None = None,
) -> PiotroskiScore:
    """Compute Piotroski F-score (0-9) from current and prior year metrics.

    The 9 signals are grouped into three categories:

    Profitability (4 signals):
    1. Positive net income
    2. Positive operating cash flow
    3. ROA improving (vs prior year)
    4. Cash flow > net income (accrual quality)

    Leverage/Liquidity (3 signals):
    5. Leverage decreasing (D/A ratio)
    6. Current ratio improving
    7. No new share issuance (dilution)

    Efficiency (2 signals):
    8. Gross margin improving
    9. Asset turnover improving
    """
    c = current
    p = prior
    signals: dict[str, bool] = {}

    # --- Profitability ---
    signals["Positive Net Income"] = (c.net_income or 0) > 0
    signals["Positive Operating CF"] = (c.operating_cash_flow or 0) > 0

    # ROA improving
    if p and c.net_income and c.total_assets and p.net_income and p.total_assets:
        curr_roa = c.net_income / c.total_assets
        prior_roa = p.net_income / p.total_assets
        signals["ROA Improving"] = curr_roa > prior_roa
    else:
        signals["ROA Improving"] = False

    # Accrual quality: OCF > Net Income
    signals["CF > Net Income"] = (c.operating_cash_flow or 0) > (c.net_income or 0)

    # --- Leverage / Liquidity ---
    # Leverage decreasing
    if p and c.total_liabilities and c.total_assets and p.total_liabilities and p.total_assets:
        curr_da = c.total_liabilities / c.total_assets
        prior_da = p.total_liabilities / p.total_assets
        signals["Leverage Decreasing"] = curr_da < prior_da
    else:
        signals["Leverage Decreasing"] = False

    # Current ratio improving
    if (
        p
        and c.current_assets
        and c.current_liabilities
        and p.current_assets
        and p.current_liabilities
    ):
        curr_cr = c.current_assets / c.current_liabilities
        prior_cr = p.current_assets / p.current_liabilities
        signals["Current Ratio Improving"] = curr_cr > prior_cr
    else:
        signals["Current Ratio Improving"] = False

    # No dilution (placeholder — would need shares outstanding comparison)
    signals["No Share Dilution"] = True  # Default true if we can't check

    # --- Efficiency ---
    # Gross margin improving
    if p and c.gross_profit and c.revenue and p.gross_profit and p.revenue:
        curr_gm = c.gross_profit / c.revenue
        prior_gm = p.gross_profit / p.revenue
        signals["Gross Margin Improving"] = curr_gm > prior_gm
    else:
        signals["Gross Margin Improving"] = False

    # Asset turnover improving
    if p and c.revenue and c.total_assets and p.revenue and p.total_assets:
        curr_at = c.revenue / c.total_assets
        prior_at = p.revenue / p.total_assets
        signals["Asset Turnover Improving"] = curr_at > prior_at
    else:
        signals["Asset Turnover Improving"] = False

    total = sum(1 for v in signals.values() if v)

    return PiotroskiScore(
        total=total,
        signals=signals,
        assessment=PiotroskiScore.assess(total),
    )
