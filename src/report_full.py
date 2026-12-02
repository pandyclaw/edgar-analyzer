"""Comprehensive single-company equity research report.

Generates a full HTML tear sheet combining:
- Company profile and key metrics
- Financial ratios with color-coded values
- Multi-year trend charts (embedded)
- DuPont decomposition
- Piotroski F-score
- Altman Z-score
- Revenue segmentation
- Insider trading activity with timeline chart
"""

from __future__ import annotations

from pathlib import Path

from jinja2 import Template

from src.filings import FinancialMetrics
from src.insiders import InsiderAnalysis
from src.ratios import RatioResult, format_ratio
from src.scoring import AltmanZScore, DuPontDecomposition, PiotroskiScore
from src.segments import SegmentAnalysis
from src.trends import TrendAnalysis

FULL_REPORT = Template("""\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{ ticker }} — Equity Research Report</title>
<style>
  :root {
    --bg: #09090b; --surface: #111113; --card: #18181b;
    --border: #27272a; --text: #e4e4e7; --muted: #71717a;
    --green: #22c55e; --red: #ef4444; --blue: #3b82f6;
    --yellow: #eab308; --mono: 'JetBrains Mono', 'SF Mono', monospace;
  }
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body {
    font-family: -apple-system, BlinkMacSystemFont, 'Inter', sans-serif;
    background: var(--bg); color: var(--text);
    max-width: 1000px; margin: 0 auto; padding: 2rem;
  }
  .header { margin-bottom: 2rem; border-bottom: 1px solid var(--border); padding-bottom: 1rem; }
  .header h1 { font-size: 1.5rem; font-weight: 600; }
  .header .sub { color: var(--muted); font-size: 0.8rem; margin-top: 0.25rem; }
  .section { margin-bottom: 2rem; }
  .section h2 {
    font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.1em;
    color: var(--blue); margin-bottom: 0.75rem;
    border-bottom: 1px solid var(--border); padding-bottom: 0.5rem;
  }
  .grid { display: grid; gap: 0.75rem; }
  .grid-2 { grid-template-columns: 1fr 1fr; }
  .grid-3 { grid-template-columns: 1fr 1fr 1fr; }
  .grid-4 { grid-template-columns: repeat(4, 1fr); }
  .metric {
    background: var(--card); border: 1px solid var(--border);
    border-radius: 6px; padding: 0.75rem;
  }
  .metric .label { font-size: 0.6rem; text-transform: uppercase;
    letter-spacing: 0.08em; color: var(--muted); margin-bottom: 0.25rem; }
  .metric .value { font-family: var(--mono); font-size: 1rem; }
  .good { color: var(--green); }
  .bad { color: var(--red); }
  .neutral { color: var(--text); }
  .warn { color: var(--yellow); }
  table { width: 100%; border-collapse: collapse; font-size: 0.8rem; }
  th, td { padding: 0.4rem 0.75rem; border-bottom: 1px solid var(--border); }
  th { text-align: left; color: var(--muted); font-weight: 500;
    font-size: 0.65rem; text-transform: uppercase; letter-spacing: 0.05em; }
  td { font-family: var(--mono); }
  td.right { text-align: right; }
  .signal-pass { color: var(--green); }
  .signal-fail { color: var(--red); }
  .chart-container { margin: 1rem 0; }
  .chart-container img { width: 100%; border-radius: 6px; }
  .bar { display: inline-block; height: 12px; border-radius: 2px; }
  .bar-blue { background: var(--blue); }
  .bar-green { background: var(--green); }
  footer {
    margin-top: 2rem; padding-top: 1rem;
    border-top: 1px solid var(--border);
    color: var(--muted); font-size: 0.7rem;
  }
  footer a { color: var(--blue); text-decoration: none; }
  @media (max-width: 640px) {
    .grid-2, .grid-3, .grid-4 { grid-template-columns: 1fr; }
  }
</style>
</head>
<body>

<div class="header">
  <h1>{{ company_name }}</h1>
  <div class="sub">
    {{ ticker }} · {{ filing_type }} · Period ending {{ period_end }}
    · Filed {{ filing_date }}
  </div>
</div>

<!-- Key Metrics -->
<div class="section">
  <h2>Key Metrics</h2>
  <div class="grid grid-4">
    <div class="metric">
      <div class="label">Revenue</div>
      <div class="value">${{ "{:,.0f}".format((revenue or 0) / 1e9) }}B</div>
    </div>
    <div class="metric">
      <div class="label">Net Income</div>
      <div class="value">${{ "{:,.0f}".format((net_income or 0) / 1e9) }}B</div>
    </div>
    <div class="metric">
      <div class="label">Free Cash Flow</div>
      <div class="value">${{ "{:,.0f}".format((fcf or 0) / 1e9) }}B</div>
    </div>
    <div class="metric">
      <div class="label">Total Assets</div>
      <div class="value">${{ "{:,.0f}".format((total_assets or 0) / 1e9) }}B</div>
    </div>
  </div>
</div>

<!-- Financial Ratios -->
<div class="section">
  <h2>Financial Ratios</h2>
  <table>
    <thead>
      <tr><th>Ratio</th><th>Value</th><th>Category</th></tr>
    </thead>
    <tbody>
    {% for r in ratios %}
      <tr>
        <td>{{ r.name }}</td>
        <td class="right {{ r.css }}">{{ r.formatted }}</td>
        <td style="color: var(--muted)">{{ r.category }}</td>
      </tr>
    {% endfor %}
    </tbody>
  </table>
</div>

<!-- Trend Chart -->
{% if trend_chart_b64 %}
<div class="section">
  <h2>Multi-Year Trends</h2>
  <div class="grid grid-3">
    <div class="metric">
      <div class="label">Revenue CAGR</div>
      <div class="value {{ 'good' if (rev_cagr or 0) > 0 else 'bad' }}">
        {{ "{:.1%}".format(rev_cagr) if rev_cagr else "N/A" }}
      </div>
    </div>
    <div class="metric">
      <div class="label">Net Income CAGR</div>
      <div class="value {{ 'good' if (ni_cagr or 0) > 0 else 'bad' }}">
        {{ "{:.1%}".format(ni_cagr) if ni_cagr else "N/A" }}
      </div>
    </div>
    <div class="metric">
      <div class="label">Margin Trend</div>
      <div class="value">{{ margin_trend }}</div>
    </div>
  </div>
  <div class="chart-container">
    <img src="data:image/png;base64,{{ trend_chart_b64 }}" alt="Trend chart">
  </div>
</div>
{% endif %}

<!-- DuPont Decomposition -->
<div class="section">
  <h2>DuPont Analysis</h2>
  <div class="grid grid-4">
    <div class="metric">
      <div class="label">Net Margin</div>
      <div class="value">{{ "{:.1%}".format(dupont_margin) if dupont_margin else "N/A" }}</div>
    </div>
    <div class="metric">
      <div class="label">Asset Turnover</div>
      <div class="value">{{ "{:.2f}x".format(dupont_turnover) if dupont_turnover else "N/A" }}</div>
    </div>
    <div class="metric">
      <div class="label">Equity Multiplier</div>
      <div class="value">{{ "{:.2f}x".format(dupont_multiplier) if dupont_multiplier else "N/A" }}</div>
    </div>
    <div class="metric">
      <div class="label">ROE (Reconstructed)</div>
      <div class="value good">{{ "{:.1%}".format(dupont_roe) if dupont_roe else "N/A" }}</div>
    </div>
  </div>
</div>

<!-- Scoring -->
<div class="section">
  <h2>Fundamental Scoring</h2>
  <div class="grid grid-2">
    <div class="metric">
      <div class="label">Piotroski F-Score</div>
      <div class="value {{ 'good' if fscore_total >= 7 else 'warn' if fscore_total >= 4 else 'bad' }}">
        {{ fscore_total }}/9 — {{ fscore_assessment }}
      </div>
      <table style="margin-top: 0.5rem; font-size: 0.7rem;">
        {% for name, passed in fscore_signals.items() %}
        <tr>
          <td>{{ name }}</td>
          <td class="right {{ 'signal-pass' if passed else 'signal-fail' }}">
            {{ "✓" if passed else "✗" }}
          </td>
        </tr>
        {% endfor %}
      </table>
    </div>
    <div class="metric">
      <div class="label">Altman Z-Score</div>
      <div class="value {{ 'good' if z_zone == 'Safe' else 'warn' if z_zone == 'Grey' else 'bad' }}">
        {{ "{:.2f}".format(z_score) if z_score else "N/A" }} — {{ z_zone }}
      </div>
      <div style="margin-top: 0.5rem; font-size: 0.7rem; color: var(--muted);">
        Z = 1.2×X1 + 1.4×X2 + 3.3×X3 + 0.6×X4 + 1.0×X5<br>
        >2.99 Safe · 1.81-2.99 Grey · <1.81 Distress
      </div>
    </div>
  </div>
</div>

<!-- Revenue Segments -->
{% if product_segments %}
<div class="section">
  <h2>Revenue Segmentation</h2>
  <table>
    <thead><tr><th>Segment</th><th>Revenue</th><th>% of Total</th><th></th></tr></thead>
    <tbody>
    {% for s in product_segments %}
    <tr>
      <td>{{ s.name }}</td>
      <td class="right">${{ "{:,.1f}".format(s.revenue / 1e9) }}B</td>
      <td class="right">{{ "{:.1%}".format(s.pct) if s.pct else "—" }}</td>
      <td><div class="bar bar-blue" style="width: {{ (s.pct or 0) * 200 }}px"></div></td>
    </tr>
    {% endfor %}
    </tbody>
  </table>
</div>
{% endif %}

<!-- Insider Activity -->
{% if insider_trades > 0 %}
<div class="section">
  <h2>Insider Trading (12 Months)</h2>
  <div class="grid grid-3">
    <div class="metric">
      <div class="label">Total Buys</div>
      <div class="value good">{{ insider_buys }} (${{ "{:,.1f}".format(insider_buy_value / 1e6) }}M)</div>
    </div>
    <div class="metric">
      <div class="label">Total Sells</div>
      <div class="value bad">{{ insider_sells }} (${{ "{:,.1f}".format(insider_sell_value / 1e6) }}M)</div>
    </div>
    <div class="metric">
      <div class="label">Net Signal</div>
      <div class="value {{ 'good' if insider_signal == 'NET BUY' else 'bad' if insider_signal == 'NET SELL' else '' }}">
        {{ insider_signal }}
      </div>
    </div>
  </div>
  {% if insider_chart_b64 %}
  <div class="chart-container">
    <img src="data:image/png;base64,{{ insider_chart_b64 }}" alt="Insider timeline">
  </div>
  {% endif %}
</div>
{% endif %}

<footer>
  Generated by <a href="https://github.com/pandyclaw/edgar-analyzer">edgar-analyzer</a>.
  Data sourced from SEC EDGAR XBRL filings. Not investment advice.
</footer>

</body>
</html>
""")

PCT_RATIOS = {
    "Gross Margin", "Operating Margin", "Net Margin",
    "ROE", "ROA", "FCF Margin", "FCF Yield",
}


def generate_full_report(
    ticker: str,
    company_name: str,
    metrics: FinancialMetrics,
    ratios: list[RatioResult],
    trends: TrendAnalysis,
    insider: InsiderAnalysis,
    dupont: DuPontDecomposition,
    fscore: PiotroskiScore,
    z_score: AltmanZScore,
    segments: SegmentAnalysis,
    trend_chart_b64: str,
    insider_chart_b64: str,
    output_path: str,
) -> None:
    """Generate and save a comprehensive HTML research report."""

    # Format ratios for template
    formatted_ratios = []
    for r in ratios:
        is_pct = r.name in PCT_RATIOS
        formatted = format_ratio(r.value, as_pct=is_pct)
        if r.value is None:
            css = "neutral"
        elif r.name in {"Debt-to-Equity", "Debt-to-Assets"}:
            css = "good" if r.value < 1.0 else "bad" if r.value > 2.0 else "neutral"
        elif r.value > 0.15:
            css = "good"
        elif r.value < 0:
            css = "bad"
        else:
            css = "neutral"
        formatted_ratios.append({
            "name": r.name,
            "formatted": formatted,
            "category": r.category,
            "css": css,
        })

    # Format segments
    product_segs = [
        {"name": s.name, "revenue": s.revenue, "pct": s.pct_of_total}
        for s in segments.product_segments
    ]

    s12 = insider.sentiment_12m

    html = FULL_REPORT.render(
        ticker=ticker,
        company_name=company_name,
        filing_type=metrics.filing_type,
        period_end=metrics.period_end,
        filing_date=metrics.filing_date,
        revenue=metrics.revenue,
        net_income=metrics.net_income,
        fcf=metrics.free_cash_flow,
        total_assets=metrics.total_assets,
        ratios=formatted_ratios,
        trend_chart_b64=trend_chart_b64,
        rev_cagr=trends.revenue_cagr,
        ni_cagr=trends.net_income_cagr,
        margin_trend=trends.margin_trend,
        dupont_margin=dupont.net_margin,
        dupont_turnover=dupont.asset_turnover,
        dupont_multiplier=dupont.equity_multiplier,
        dupont_roe=dupont.reconstructed_roe,
        fscore_total=fscore.total,
        fscore_assessment=fscore.assessment,
        fscore_signals=fscore.signals,
        z_score=z_score.z_score,
        z_zone=z_score.zone,
        product_segments=product_segs,
        insider_trades=len(insider.trades),
        insider_buys=s12.total_buys,
        insider_sells=s12.total_sells,
        insider_buy_value=s12.buy_value,
        insider_sell_value=s12.sell_value,
        insider_signal=s12.signal,
        insider_chart_b64=insider_chart_b64,
    )

    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html)
