# edgar-analyzer

![CI](https://github.com/pandyclaw/edgar-analyzer/actions/workflows/ci.yml/badge.svg)

SEC EDGAR research tool for equity analysis. Pulls financial data directly from XBRL filings — multi-year trends, insider trading, ratio comparisons, and visual heatmaps.

**[Try the web version →](https://anthonyshi.com/projects/edgar)** — analyze any ticker in your browser.

Also available as a Python CLI with 8 commands and a Streamlit dashboard.

## Commands

### `compare` — Side-by-side ratio comparison

```
$ edgar-analyzer compare AAPL MSFT GOOG

           Financial Ratio Comparison
┏━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━┳━━━━━━━┳━━━━━━━┓
┃ Ratio              ┃   AAPL ┃  MSFT ┃  GOOG ┃
┡━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━╇━━━━━━━╇━━━━━━━┩
│ Profitability      │        │       │       │
│   Operating Margin │  33.0% │ 46.8% │ 32.0% │
│   Net Margin       │  27.6% │ 40.3% │ 32.8% │
│   ROE              │ 117.9% │ 30.2% │ 31.8% │
│   ROA              │  32.7% │ 17.6% │ 22.2% │
│ Leverage           │        │       │       │
│   Debt-to-Equity   │   2.61 │  0.71 │  0.43 │
│ Efficiency         │        │       │       │
│   FCF Margin       │  28.4% │ 20.2% │ 18.2% │
└────────────────────┴────────┴───────┴───────┘
```

Also generates a styled dark-theme HTML report.

### `trend` — Multi-year financial trends

```
$ edgar-analyzer trend AAPL

╭──────────── Trend Summary ────────────╮
│ Apple Inc. (AAPL)                     │
│                                       │
│ Revenue CAGR: 10.7%                   │
│ Net Income CAGR: 18.7%               │
│ Margin trend: stable                  │
│ Leverage trend: stable                │
╰───────────────────────────────────────╯

              Annual Financials
┃ Year   ┃ Revenue ┃ Net Income ┃ Op Margin ┃ EPS   ┃
│ FY2026 │ $478.8B │   $132.2B  │    33.0%  │ $8.98 │
│ FY2025 │ $416.2B │   $112.0B  │    32.0%  │ $7.61 │
│ FY2024 │ $391.0B │    $93.7B  │    31.5%  │ $6.37 │
```

Generates matplotlib charts: revenue/income bars, margin trends, EPS trajectory.

### `insiders` — Insider trading analysis

```
$ edgar-analyzer insiders AAPL

Apple Inc. — 41 insider trades

                 Insider Sentiment
┃ Window    ┃ Buys      ┃ Sells        ┃ Net Value ┃ Signal   ┃
│ 3 months  │ 0 ($0.0M) │ 36 ($168.4M) │  -$168.4M │ NET SELL │
│ 6 months  │ 0 ($0.0M) │ 41 ($170.2M) │  -$170.2M │ NET SELL │
│ 12 months │ 0 ($0.0M) │ 41 ($170.2M) │  -$170.2M │ NET SELL │

Trading Clusters Detected:
  2026-10-05: 11x SELL ($88.6M) by Tim Cook, Deirdre O'Brien, John Ternus
  2026-11-12: 4x SELL ($33.5M) by Arthur Levinson, Jennifer Newstead
```

Parses Form 4 filings for buy/sell activity, net sentiment scoring (3/6/12M windows), cluster detection (coordinated trades within 7 days), and 10b5-1 plan flagging.

### `heatmap` — Visual ratio comparison

```
$ edgar-analyzer heatmap AAPL MSFT GOOG AMZN META
```

Generates a z-scored heatmap (companies x ratios) showing relative financial strength. Green = above average, red = below.

## Install

```bash
git clone https://github.com/pandyclaw/edgar-analyzer.git
cd edgar-analyzer
pip install -e .
```

Requires Python 3.11+. No API keys — SEC EDGAR is free and public.

## Data Sources

All data comes directly from SEC EDGAR XBRL filings via [edgartools](https://github.com/dgunning/edgartools):

- **10-K/10-Q financials** — income statement, balance sheet, cash flow (3-4 fiscal years per filing)
- **Form 4 insider transactions** — names, positions, buy/sell, shares, prices, 10b5-1 flags
- **Company facts** — 500+ XBRL concepts with full history
- **TTM metrics** — trailing twelve months revenue and net income

## Architecture

```
src/
  cli.py         # Click CLI — 5 commands (compare, ratios, trend, insiders, heatmap)
  filings.py     # EDGAR data extraction via edgartools
  ratios.py      # 12 financial ratios across 4 categories
  trends.py      # Multi-year growth rates, CAGR, margin trajectories
  insiders.py    # Form 4 parsing, sentiment scoring, cluster detection
  charts.py      # Bloomberg-style dark theme matplotlib charts
  report.py      # Jinja2 HTML report generation
  db.py          # DuckDB storage for historical comparison
```

## Ratios

| Category | Metrics |
|----------|---------|
| Profitability | Gross Margin, Operating Margin, Net Margin, ROE, ROA |
| Leverage | Debt-to-Equity, Debt-to-Assets |
| Liquidity | Current Ratio, Quick Ratio |
| Efficiency | Asset Turnover, FCF Margin, FCF Yield |

## License

MIT
