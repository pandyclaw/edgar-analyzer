"""Insider trading analysis from SEC Form 4 filings.

Parses Form 4 filings to extract insider buy/sell activity,
compute net sentiment scores, and detect trading clusters.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from edgar import Company, set_identity

set_identity("edgar-analyzer research@example.com")


@dataclass
class InsiderTrade:
    """A single insider transaction."""

    date: str
    insider_name: str
    position: str
    transaction_type: str  # "buy" or "sell"
    shares: float
    value: float
    price_per_share: float
    is_10b5_1: bool = False


@dataclass
class InsiderSentiment:
    """Aggregate insider sentiment over a time window."""

    window_label: str  # e.g., "3 months"
    total_buys: int = 0
    total_sells: int = 0
    buy_value: float = 0
    sell_value: float = 0
    net_shares: float = 0
    net_value: float = 0

    @property
    def signal(self) -> str:
        if self.net_value > 0:
            return "NET BUY"
        elif self.net_value < 0:
            return "NET SELL"
        return "NEUTRAL"


@dataclass
class InsiderAnalysis:
    """Full insider trading analysis for a company."""

    ticker: str
    company_name: str
    trades: list[InsiderTrade] = field(default_factory=list)
    sentiment_3m: InsiderSentiment = field(default_factory=lambda: InsiderSentiment("3 months"))
    sentiment_6m: InsiderSentiment = field(default_factory=lambda: InsiderSentiment("6 months"))
    sentiment_12m: InsiderSentiment = field(default_factory=lambda: InsiderSentiment("12 months"))
    clusters: list[dict] = field(default_factory=list)


def get_insider_trades(ticker: str, months: int = 12, max_filings: int = 50) -> InsiderAnalysis:
    """Analyze insider trading from Form 4 filings.

    Parameters
    ----------
    ticker : Stock ticker
    months : How many months of history to analyze
    max_filings : Maximum Form 4 filings to parse (rate limit protection)

    Returns
    -------
    InsiderAnalysis with trades, sentiment, and cluster detection
    """
    company = Company(ticker)
    f4_filings = company.get_filings(form="4")

    cutoff = datetime.now() - timedelta(days=months * 30)
    trades: list[InsiderTrade] = []

    for i in range(min(max_filings, len(f4_filings))):
        filing = f4_filings[i]
        filing_date = datetime.strptime(str(filing.filing_date), "%Y-%m-%d")
        if filing_date < cutoff:
            break

        try:
            obj = filing.obj()
            activities = obj.get_transaction_activities()
            if not activities:
                continue

            for activity in activities:
                is_buy = activity.transaction_type in ("purchase", "buy")
                is_sell = activity.transaction_type in ("sale", "sell")
                if not (is_buy or is_sell):
                    continue

                is_10b5_1 = "10b5-1" in (activity.footnotes_text or "").lower()

                trades.append(
                    InsiderTrade(
                        date=str(filing.filing_date),
                        insider_name=obj.insider_name or "Unknown",
                        position=obj.position or "",
                        transaction_type="buy" if is_buy else "sell",
                        shares=float(activity.shares or 0),
                        value=float(activity.value or 0),
                        price_per_share=float(activity.price_per_share or 0),
                        is_10b5_1=is_10b5_1,
                    )
                )
        except Exception:
            continue

    # Compute sentiment for each window
    now = datetime.now()
    windows = [
        (3, InsiderSentiment("3 months")),
        (6, InsiderSentiment("6 months")),
        (12, InsiderSentiment("12 months")),
    ]

    for m, sentiment in windows:
        window_cutoff = now - timedelta(days=m * 30)
        for t in trades:
            trade_date = datetime.strptime(t.date, "%Y-%m-%d")
            if trade_date < window_cutoff:
                continue

            if t.transaction_type == "buy":
                sentiment.total_buys += 1
                sentiment.buy_value += t.value
                sentiment.net_shares += t.shares
                sentiment.net_value += t.value
            else:
                sentiment.total_sells += 1
                sentiment.sell_value += t.value
                sentiment.net_shares -= t.shares
                sentiment.net_value -= t.value

    # Detect clusters (multiple insiders trading same direction within 7 days)
    clusters = _find_clusters(trades)

    return InsiderAnalysis(
        ticker=ticker.upper(),
        company_name=company.name,
        trades=trades,
        sentiment_3m=windows[0][1],
        sentiment_6m=windows[1][1],
        sentiment_12m=windows[2][1],
        clusters=clusters,
    )


def _find_clusters(trades: list[InsiderTrade], window_days: int = 7) -> list[dict]:
    """Find clusters of same-direction insider trades within a time window."""
    if len(trades) < 2:
        return []

    clusters = []
    sorted_trades = sorted(trades, key=lambda t: t.date)

    i = 0
    while i < len(sorted_trades):
        cluster_trades = [sorted_trades[i]]
        j = i + 1

        while j < len(sorted_trades):
            d1 = datetime.strptime(sorted_trades[i].date, "%Y-%m-%d")
            d2 = datetime.strptime(sorted_trades[j].date, "%Y-%m-%d")
            if (d2 - d1).days <= window_days:
                cluster_trades.append(sorted_trades[j])
                j += 1
            else:
                break

        # Only report clusters with 3+ trades in the same direction
        if len(cluster_trades) >= 3:
            buys = [t for t in cluster_trades if t.transaction_type == "buy"]
            sells = [t for t in cluster_trades if t.transaction_type == "sell"]

            if len(buys) >= 3:
                names = list({t.insider_name for t in buys})
                clusters.append(
                    {
                        "date": cluster_trades[0].date,
                        "direction": "BUY",
                        "count": len(buys),
                        "insiders": names,
                        "total_value": sum(t.value for t in buys),
                    }
                )
            if len(sells) >= 3:
                names = list({t.insider_name for t in sells})
                clusters.append(
                    {
                        "date": cluster_trades[0].date,
                        "direction": "SELL",
                        "count": len(sells),
                        "insiders": names,
                        "total_value": sum(t.value for t in sells),
                    }
                )

        i = j if j > i + 1 else i + 1

    return clusters
