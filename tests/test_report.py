"""Tests for HTML report generation."""

from src.ratios import RatioResult
from src.report import _classify_value, generate_report


class TestClassifyValue:
    def test_good_margin(self):
        assert _classify_value("Gross Margin", 0.3) == "val-good"

    def test_bad_margin(self):
        assert _classify_value("Net Margin", -0.1) == "val-bad"

    def test_good_leverage(self):
        assert _classify_value("Debt-to-Equity", 0.5) == "val-good"

    def test_bad_leverage(self):
        assert _classify_value("Debt-to-Equity", 3.0) == "val-bad"

    def test_none_value(self):
        assert _classify_value("ROE", None) == "val-na"


class TestGenerateReport:
    def test_generates_html(self):
        ratios = [
            RatioResult("Gross Margin", 0.4, "Profitability", "GP/Rev", "Higher is better"),
            RatioResult("Debt-to-Equity", 0.8, "Leverage", "D/E", "Lower is better"),
        ]
        html = generate_report({"AAPL": ratios, "MSFT": ratios})
        assert "<!DOCTYPE html>" in html
        assert "AAPL" in html
        assert "MSFT" in html

    def test_contains_all_tickers(self):
        ratios = [
            RatioResult("ROE", 0.2, "Profitability", "NI/Eq", "Higher is better"),
        ]
        html = generate_report({"AAPL": ratios, "GOOG": ratios, "AMZN": ratios})
        assert "AAPL" in html
        assert "GOOG" in html
        assert "AMZN" in html

    def test_saves_to_file(self, tmp_path):
        ratios = [
            RatioResult("ROA", 0.1, "Profitability", "NI/TA", "Higher is better"),
        ]
        output = str(tmp_path / "test_report.html")
        generate_report({"AAPL": ratios, "MSFT": ratios}, output_path=output)
        assert (tmp_path / "test_report.html").exists()
        content = (tmp_path / "test_report.html").read_text()
        assert "AAPL" in content
