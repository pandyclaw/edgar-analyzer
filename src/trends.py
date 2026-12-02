"""Multi-year financial trend analysis.

Extracts 3-5 years of financials from EDGAR XBRL, computes:
- Revenue/net income/FCF growth rates (YoY and CAGR)
- Margin trajectories (gross, operating, net)
- EPS growth
- Leverage trajectory
"""

from __future__ import annotations

from dataclasses import dataclass, field

from edgar import Company, set_identity

from src.filings import _safe_float

set_identity("edgar-analyzer research@example.com")


@dataclass
class YearMetrics:
    """Financial metrics for a single fiscal year."""

    year: str
    revenue: float | None = None
    net_income: float | None = None
    operating_income: float | None = None
    gross_profit: float | None = None
    total_assets: float | None = None
    total_liabilities: float | None = None
    stockholders_equity: float | None = None
    operating_cash_flow: float | None = None
    free_cash_flow: float | None = None
    shares_outstanding: float | None = None
    eps: float | None = None


@dataclass
class TrendAnalysis:
    """Multi-year trend analysis for a company."""

    ticker: str
    company_name: str
    years: list[YearMetrics] = field(default_factory=list)
    revenue_cagr: float | None = None
    net_income_cagr: float | None = None
    margin_trend: str = ""  # "expanding", "contracting", "stable"
    leverage_trend: str = ""


def _extract_row(df, label_pattern: str, col: str) -> float | None:
    """Extract a value from a financial statement DataFrame."""
    mask = df["label"].astype(str).str.lower().str.contains(label_pattern.lower(), na=False)
    # Filter out dimensional/segment breakdowns
    if "dimension" in df.columns:
        mask = mask & (df["dimension"] == False)  # noqa: E712
    matches = df[mask]
    if matches.empty:
        return None
    val = matches.iloc[0].get(col)
    return _safe_float(val)


def _compute_cagr(start: float | None, end: float | None, years: int) -> float | None:
    """Compute compound annual growth rate."""
    if start is None or end is None or start <= 0 or years <= 0:
        return None
    return (end / start) ** (1 / years) - 1


def _yoy_growth(current: float | None, prior: float | None) -> float | None:
    """Compute year-over-year growth rate."""
    if current is None or prior is None or prior == 0:
        return None
    return (current - prior) / abs(prior)


def get_multi_year_metrics(ticker: str) -> TrendAnalysis:
    """Extract multi-year financial metrics from EDGAR.

    Uses the income statement, balance sheet, and cash flow statement
    DataFrames which contain 3-4 fiscal year columns.

    Parameters
    ----------
    ticker : Stock ticker (e.g., "AAPL")

    Returns
    -------
    TrendAnalysis with per-year metrics and computed growth rates
    """
    company = Company(ticker)
    fin = company.get_financials()

    income_df = fin.income_statement().to_dataframe()
    balance_df = fin.balance_sheet().to_dataframe()
    cashflow_df = fin.cash_flow_statement().to_dataframe()

    # Find fiscal year columns (e.g., "FY 2026", "2026-09-26 (FY)")
    year_cols = [c for c in income_df.columns if "FY" in str(c) or "(FY)" in str(c)]
    year_cols = sorted(year_cols, reverse=True)  # Most recent first

    years: list[YearMetrics] = []
    for col in year_cols[:5]:  # Up to 5 years
        # Extract year label
        year_label = col.split("(")[0].strip() if "(" in col else col.replace("FY ", "")

        revenue = _extract_row(income_df, "revenue|net sales", col)
        net_income = _extract_row(income_df, "net income", col)
        operating_income = _extract_row(income_df, "operating income", col)
        gross_profit = _extract_row(income_df, "gross", col)

        total_assets = _extract_row(balance_df, "total assets", col)
        total_liab = _extract_row(balance_df, "total liabilities", col)
        equity = _extract_row(balance_df, "stockholders", col)

        ocf = _extract_row(cashflow_df, "operating", col)
        capex = _extract_row(cashflow_df, "capital expenditure|purchase of property", col)
        fcf = (ocf or 0) + (capex or 0) if ocf else None  # capex is negative

        shares = _safe_float(fin.get_shares_outstanding_diluted())
        eps = None
        if net_income is not None and shares and shares > 0:
            eps = net_income / shares

        years.append(
            YearMetrics(
                year=year_label,
                revenue=revenue,
                net_income=net_income,
                operating_income=operating_income,
                gross_profit=gross_profit,
                total_assets=total_assets,
                total_liabilities=total_liab,
                stockholders_equity=equity,
                operating_cash_flow=ocf,
                free_cash_flow=fcf,
                shares_outstanding=shares,
                eps=eps,
            )
        )

    # Compute CAGRs (oldest to newest)
    n = len(years)
    rev_cagr = None
    ni_cagr = None
    if n >= 2:
        rev_cagr = _compute_cagr(years[-1].revenue, years[0].revenue, n - 1)
        ni_cagr = _compute_cagr(years[-1].net_income, years[0].net_income, n - 1)

    # Margin trend
    margin_trend = "stable"
    if n >= 3:
        margins = []
        for y in years:
            if y.operating_income and y.revenue and y.revenue > 0:
                margins.append(y.operating_income / y.revenue)
        if len(margins) >= 3:
            recent = sum(margins[:2]) / 2
            older = sum(margins[-2:]) / 2
            if recent > older + 0.02:
                margin_trend = "expanding"
            elif recent < older - 0.02:
                margin_trend = "contracting"

    # Leverage trend
    leverage_trend = "stable"
    if n >= 3:
        de_ratios = []
        for y in years:
            if y.total_liabilities and y.stockholders_equity and y.stockholders_equity > 0:
                de_ratios.append(y.total_liabilities / y.stockholders_equity)
        if len(de_ratios) >= 3:
            recent_de = sum(de_ratios[:2]) / 2
            older_de = sum(de_ratios[-2:]) / 2
            if recent_de > older_de + 0.2:
                leverage_trend = "increasing"
            elif recent_de < older_de - 0.2:
                leverage_trend = "decreasing"

    return TrendAnalysis(
        ticker=ticker.upper(),
        company_name=company.name,
        years=years,
        revenue_cagr=rev_cagr,
        net_income_cagr=ni_cagr,
        margin_trend=margin_trend,
        leverage_trend=leverage_trend,
    )
