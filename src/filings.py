"""Fetch and parse SEC EDGAR filings via edgartools.

Uses edgartools' built-in financial metric extractors for reliable
data extraction from 10-K and 10-Q XBRL filings.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from edgar import Company, set_identity

# SEC requires a User-Agent identifying the requester
set_identity("edgar-analyzer research@example.com")

FilingType = Literal["10-K", "10-Q"]


@dataclass
class FinancialMetrics:
    """Key financial metrics extracted from a single filing."""

    ticker: str
    company_name: str
    filing_type: FilingType
    filing_date: str
    period_end: str

    # Income statement
    revenue: float | None = None
    net_income: float | None = None
    operating_income: float | None = None
    gross_profit: float | None = None

    # Balance sheet
    total_assets: float | None = None
    total_liabilities: float | None = None
    stockholders_equity: float | None = None
    current_assets: float | None = None
    current_liabilities: float | None = None

    # Cash flow
    operating_cash_flow: float | None = None
    capital_expenditures: float | None = None
    free_cash_flow: float | None = None


def _safe_float(val) -> float | None:
    """Convert a value to float, returning None on failure."""
    if val is None:
        return None
    try:
        return float(val)
    except (ValueError, TypeError):
        return None


def _extract_gross_profit(fin) -> float | None:
    """Extract gross profit from the income statement DataFrame."""
    try:
        inc = fin.income_statement()
        df = inc.to_dataframe()
        mask = df["label"].astype(str).str.lower().str.contains("gross", na=False)
        matches = df[mask]
        if not matches.empty:
            value_cols = [c for c in matches.columns if "(FY)" in c or "(Q" in c]
            if value_cols:
                return _safe_float(matches.iloc[0][value_cols[0]])
    except Exception:
        pass
    return None


def get_company(ticker: str) -> Company:
    """Look up a company by ticker symbol."""
    return Company(ticker)


def get_latest_metrics(ticker: str, filing_type: FilingType = "10-K") -> FinancialMetrics:
    """Fetch the most recent filing and extract key financial metrics.

    Parameters
    ----------
    ticker : Stock ticker (e.g., "AAPL")
    filing_type : "10-K" (annual) or "10-Q" (quarterly)

    Returns
    -------
    FinancialMetrics with income statement, balance sheet, and cash flow data
    """
    company = get_company(ticker)
    filings = company.get_filings(form=filing_type)
    latest = filings[0]
    filing_obj = latest.obj()
    fin = filing_obj.financials

    return FinancialMetrics(
        ticker=ticker.upper(),
        company_name=company.name,
        filing_type=filing_type,
        filing_date=str(latest.filing_date),
        period_end=str(latest.period_of_report),
        # Income statement
        revenue=_safe_float(fin.get_revenue()),
        net_income=_safe_float(fin.get_net_income()),
        operating_income=_safe_float(fin.get_operating_income()),
        gross_profit=_extract_gross_profit(fin),
        # Balance sheet
        total_assets=_safe_float(fin.get_total_assets()),
        total_liabilities=_safe_float(fin.get_total_liabilities()),
        stockholders_equity=_safe_float(fin.get_stockholders_equity()),
        current_assets=_safe_float(fin.get_current_assets()),
        current_liabilities=_safe_float(fin.get_current_liabilities()),
        # Cash flow
        operating_cash_flow=_safe_float(fin.get_operating_cash_flow()),
        capital_expenditures=_safe_float(fin.get_capital_expenditures()),
        free_cash_flow=_safe_float(fin.get_free_cash_flow()),
    )


def get_income_dataframe(ticker: str, filing_type: FilingType = "10-K"):
    """Get the income statement as a DataFrame for detailed analysis."""
    company = get_company(ticker)
    filings = company.get_filings(form=filing_type)
    latest = filings[0]
    filing_obj = latest.obj()
    return filing_obj.financials.income_statement().to_dataframe()
