"""Tests for insider trading analysis."""

from src.insiders import InsiderSentiment, InsiderTrade, _find_clusters


class TestInsiderSentiment:
    def test_net_buy_signal(self):
        s = InsiderSentiment("3 months", total_buys=5, total_sells=2, net_value=1e6)
        assert s.signal == "NET BUY"

    def test_net_sell_signal(self):
        s = InsiderSentiment("3 months", total_buys=1, total_sells=5, net_value=-2e6)
        assert s.signal == "NET SELL"

    def test_neutral_signal(self):
        s = InsiderSentiment("3 months", net_value=0)
        assert s.signal == "NEUTRAL"


class TestClusterDetection:
    def test_no_trades(self):
        assert _find_clusters([]) == []

    def test_no_cluster(self):
        trades = [
            InsiderTrade("2026-01-01", "A", "CEO", "sell", 100, 10000, 100),
            InsiderTrade("2026-03-01", "B", "CFO", "sell", 100, 10000, 100),
        ]
        assert _find_clusters(trades) == []

    def test_sell_cluster(self):
        trades = [
            InsiderTrade("2026-01-01", "A", "CEO", "sell", 1000, 100000, 100),
            InsiderTrade("2026-01-02", "B", "CFO", "sell", 500, 50000, 100),
            InsiderTrade("2026-01-03", "C", "COO", "sell", 800, 80000, 100),
        ]
        clusters = _find_clusters(trades, window_days=7)
        assert len(clusters) == 1
        assert clusters[0]["direction"] == "SELL"
        assert clusters[0]["count"] == 3
