"""Tests for DuPont decomposition and Piotroski F-score."""

import pytest

from src.filings import FinancialMetrics
from src.scoring import PiotroskiScore, dupont_decomposition, piotroski_fscore


@pytest.fixture
def healthy_company():
    return FinancialMetrics(
        ticker="GOOD",
        company_name="Healthy Corp",
        filing_type="10-K",
        filing_date="2024-10-30",
        period_end="2024-09-30",
        revenue=100_000,
        net_income=15_000,
        operating_income=20_000,
        gross_profit=40_000,
        total_assets=200_000,
        total_liabilities=80_000,
        stockholders_equity=120_000,
        current_assets=50_000,
        current_liabilities=30_000,
        operating_cash_flow=20_000,
        capital_expenditures=5_000,
        free_cash_flow=15_000,
    )


class TestDuPont:
    def test_decomposition(self, healthy_company):
        d = dupont_decomposition(healthy_company)
        assert d.net_margin == pytest.approx(0.15)
        assert d.asset_turnover == pytest.approx(0.5)
        assert d.equity_multiplier == pytest.approx(1.6667, rel=1e-3)
        assert d.reconstructed_roe == pytest.approx(0.125)

    def test_roe_matches(self, healthy_company):
        d = dupont_decomposition(healthy_company)
        assert d.roe == pytest.approx(d.reconstructed_roe, rel=1e-3)

    def test_none_metrics(self):
        empty = FinancialMetrics(
            ticker="X",
            company_name="X",
            filing_type="10-K",
            filing_date="2024-01-01",
            period_end="2023-12-31",
        )
        d = dupont_decomposition(empty)
        assert d.net_margin is None
        assert d.reconstructed_roe is None


class TestPiotroski:
    def test_healthy_score(self, healthy_company):
        score = piotroski_fscore(healthy_company)
        assert score.total >= 3  # At least profitability signals pass
        assert score.signals["Positive Net Income"] is True
        assert score.signals["Positive Operating CF"] is True
        assert score.signals["CF > Net Income"] is True

    def test_assessment_strong(self):
        assert PiotroskiScore.assess(8) == "Strong"

    def test_assessment_moderate(self):
        assert PiotroskiScore.assess(5) == "Moderate"

    def test_assessment_weak(self):
        assert PiotroskiScore.assess(2) == "Weak"
