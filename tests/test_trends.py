"""Tests for multi-year trend analysis."""

import pytest

from src.trends import TrendAnalysis, YearMetrics, _compute_cagr, _yoy_growth


class TestCAGR:
    def test_positive_growth(self):
        assert _compute_cagr(100, 200, 3) == pytest.approx(0.2599, rel=1e-2)

    def test_no_growth(self):
        assert _compute_cagr(100, 100, 3) == pytest.approx(0.0)

    def test_none_start(self):
        assert _compute_cagr(None, 200, 3) is None

    def test_zero_start(self):
        assert _compute_cagr(0, 200, 3) is None

    def test_zero_years(self):
        assert _compute_cagr(100, 200, 0) is None


class TestYoYGrowth:
    def test_positive(self):
        assert _yoy_growth(120, 100) == pytest.approx(0.2)

    def test_negative(self):
        assert _yoy_growth(80, 100) == pytest.approx(-0.2)

    def test_none(self):
        assert _yoy_growth(None, 100) is None

    def test_zero_prior(self):
        assert _yoy_growth(100, 0) is None


class TestYearMetrics:
    def test_defaults_are_none(self):
        m = YearMetrics(year="2024")
        assert m.revenue is None
        assert m.eps is None

    def test_with_values(self):
        m = YearMetrics(year="2024", revenue=1e9, net_income=1e8)
        assert m.revenue == 1e9


class TestTrendAnalysis:
    def test_margin_trends(self):
        a = TrendAnalysis(
            ticker="TEST",
            company_name="Test",
            years=[],
            margin_trend="expanding",
        )
        assert a.margin_trend == "expanding"
