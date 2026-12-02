"""Tests for financial ratio computation."""

import pytest

from src.filings import FinancialMetrics
from src.ratios import RatioResult, _safe_div, compute_ratios, format_ratio


class TestSafeDiv:
    def test_normal_division(self):
        assert _safe_div(10, 5) == 2.0

    def test_zero_denominator(self):
        assert _safe_div(10, 0) is None

    def test_none_numerator(self):
        assert _safe_div(None, 5) is None

    def test_none_denominator(self):
        assert _safe_div(10, None) is None


class TestFormatRatio:
    def test_percentage(self):
        assert format_ratio(0.253) == "25.3%"

    def test_non_percentage(self):
        assert format_ratio(1.5, as_pct=False) == "1.50"

    def test_none(self):
        assert format_ratio(None) == "N/A"

    def test_negative(self):
        assert format_ratio(-0.05) == "-5.0%"


class TestComputeRatios:
    @pytest.fixture
    def mock_metrics(self):
        return FinancialMetrics(
            ticker="TEST",
            company_name="Test Corp",
            filing_type="10-K",
            filing_date="2024-10-30",
            period_end="2024-09-30",
            revenue=100_000,
            net_income=18_000,
            operating_income=25_000,
            gross_profit=40_000,
            total_assets=500_000,
            total_liabilities=200_000,
            stockholders_equity=300_000,
            current_assets=150_000,
            current_liabilities=80_000,
            operating_cash_flow=30_000,
            capital_expenditures=10_000,
            free_cash_flow=20_000,
        )

    def test_returns_12_ratios(self, mock_metrics):
        ratios = compute_ratios(mock_metrics)
        assert len(ratios) == 12

    def test_all_ratios_are_ratio_results(self, mock_metrics):
        ratios = compute_ratios(mock_metrics)
        assert all(isinstance(r, RatioResult) for r in ratios)

    def test_gross_margin(self, mock_metrics):
        ratios = compute_ratios(mock_metrics)
        gm = next(r for r in ratios if r.name == "Gross Margin")
        assert gm.value == pytest.approx(0.4)

    def test_net_margin(self, mock_metrics):
        ratios = compute_ratios(mock_metrics)
        nm = next(r for r in ratios if r.name == "Net Margin")
        assert nm.value == pytest.approx(0.18)

    def test_roe(self, mock_metrics):
        ratios = compute_ratios(mock_metrics)
        roe = next(r for r in ratios if r.name == "ROE")
        assert roe.value == pytest.approx(0.06)

    def test_current_ratio(self, mock_metrics):
        ratios = compute_ratios(mock_metrics)
        cr = next(r for r in ratios if r.name == "Current Ratio")
        assert cr.value == pytest.approx(1.875)

    def test_categories_present(self, mock_metrics):
        ratios = compute_ratios(mock_metrics)
        categories = {r.category for r in ratios}
        assert categories == {"Profitability", "Leverage", "Liquidity", "Efficiency"}

    def test_handles_empty_metrics(self):
        empty = FinancialMetrics(
            ticker="EMPTY",
            company_name="Empty Corp",
            filing_type="10-K",
            filing_date="2024-01-01",
            period_end="2023-12-31",
        )
        ratios = compute_ratios(empty)
        assert len(ratios) == 12
        assert all(r.value is None for r in ratios)

    def test_fcf_margin(self, mock_metrics):
        ratios = compute_ratios(mock_metrics)
        fcf = next(r for r in ratios if r.name == "FCF Margin")
        assert fcf.value == pytest.approx(0.2)

    def test_debt_to_equity(self, mock_metrics):
        ratios = compute_ratios(mock_metrics)
        de = next(r for r in ratios if r.name == "Debt-to-Equity")
        assert de.value == pytest.approx(0.6667, rel=1e-3)
