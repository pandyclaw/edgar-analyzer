# edgar-analyzer

![CI](https://github.com/pandyclaw/edgar-analyzer/actions/workflows/ci.yml/badge.svg)

SEC EDGAR filing analyzer — extract financial metrics from 10-K/10-Q filings, compute key ratios, and generate side-by-side company comparison reports.

```
edgar-analyzer compare AAPL MSFT GOOG
```

```
           Financial Ratio Comparison
┏━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━┳━━━━━━━┳━━━━━━━┓
┃ Ratio              ┃   AAPL ┃  MSFT ┃  GOOG ┃
┡━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━╇━━━━━━━╇━━━━━━━┩
│ Profitability      │        │       │       │
│   Gross Margin     │  48.8% │ 67.9% │   N/A │
│   Operating Margin │  33.0% │ 46.8% │ 32.0% │
│   Net Margin       │  27.6% │ 40.3% │ 32.8% │
│   ROE              │ 117.9% │ 30.2% │ 31.8% │
│   ROA              │  32.7% │ 17.6% │ 22.2% │
│                    │        │       │       │
│ Leverage           │        │       │       │
│   Debt-to-Equity   │   2.61 │  0.71 │  0.43 │
│   Debt-to-Assets   │   0.72 │  0.42 │  0.30 │
│                    │        │       │       │
│ Liquidity          │        │       │       │
│   Current Ratio    │   1.02 │  1.23 │  2.01 │
│                    │        │       │       │
│ Efficiency         │        │       │       │
│   Asset Turnover   │   1.18 │  0.44 │  0.68 │
│   FCF Margin       │  28.4% │ 20.2% │ 18.2% │
└────────────────────┴────────┴───────┴───────┘
```

Also generates a styled HTML comparison report with color-coded values and best-in-class highlighting.

## Why this exists

Equity research screening starts with the same tedious process: pull SEC filings, extract the income statement, compute margins and ratios, then compare across companies. This tool automates that entire workflow into a single CLI command.

## Install

```bash
git clone https://github.com/pandyclaw/edgar-analyzer.git
cd edgar-analyzer
pip install -e .
```

Requires Python 3.11+. No API keys — SEC EDGAR is free and public.

## Usage

**Compare companies:**

```bash
# Annual filings (10-K)
edgar-analyzer compare AAPL MSFT GOOG

# Quarterly filings (10-Q)
edgar-analyzer compare AAPL MSFT -f 10-Q

# Custom output path
edgar-analyzer compare AAPL MSFT -o my_report.html
```

**Single company ratios:**

```bash
edgar-analyzer ratios AAPL
edgar-analyzer ratios TSLA -f 10-Q
```

## Ratios Computed

| Category | Ratio | Formula |
|----------|-------|---------|
| Profitability | Gross Margin | Gross Profit / Revenue |
| Profitability | Operating Margin | Operating Income / Revenue |
| Profitability | Net Margin | Net Income / Revenue |
| Profitability | ROE | Net Income / Shareholders' Equity |
| Profitability | ROA | Net Income / Total Assets |
| Leverage | Debt-to-Equity | Total Liabilities / Shareholders' Equity |
| Leverage | Debt-to-Assets | Total Liabilities / Total Assets |
| Liquidity | Current Ratio | Current Assets / Current Liabilities |
| Liquidity | Quick Ratio | (Current Assets - Inventory) / Current Liabilities |
| Efficiency | Asset Turnover | Revenue / Total Assets |
| Efficiency | FCF Margin | Free Cash Flow / Revenue |
| Efficiency | FCF Yield | Free Cash Flow / Total Assets |

## Architecture

```
src/
  cli.py       # Click CLI — compare and ratios commands
  filings.py   # SEC EDGAR data extraction via edgartools
  ratios.py    # Financial ratio computation (12 ratios, 4 categories)
  report.py    # Jinja2 HTML report with dark theme and color coding
  db.py        # DuckDB storage for historical comparison
```

All financial data is sourced from SEC EDGAR XBRL filings via [edgartools](https://github.com/dgunning/edgartools). Computed ratios are stored in a local DuckDB database for historical queries.

## Limitations

- Gross profit extraction depends on XBRL label matching — some companies (e.g., Alphabet) use non-standard labels and may show N/A
- Quick Ratio is approximated as Current Ratio when inventory data isn't available in XBRL
- SEC EDGAR requires a User-Agent header; the tool uses a default identity

## License

MIT
