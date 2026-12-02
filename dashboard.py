"""Interactive equity research dashboard.

Run: streamlit run dashboard.py
"""

import pandas as pd
import streamlit as st

from src.charts import render_heatmap, render_insider_timeline, render_trend_chart
from src.filings import get_latest_metrics
from src.insiders import get_insider_trades
from src.ratios import compute_ratios
from src.scoring import altman_z_score, dupont_decomposition, piotroski_fscore
from src.segments import get_revenue_segments
from src.trends import get_multi_year_metrics

# -- Page config --
st.set_page_config(
    page_title="EDGAR Analyzer",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# -- Professional dark theme CSS --
st.markdown(
    """
<style>
    @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600&family=Inter:wght@400;500;600&display=swap');

    .stApp { background-color: #09090b; font-family: 'Inter', sans-serif; }
    .stSidebar { background-color: #0f0f11; border-right: 1px solid #1e1e22; }
    .stSidebar .stMarkdown h1 { font-size: 1.1rem; }

    /* Metric cards */
    [data-testid="stMetricValue"] {
        font-family: 'JetBrains Mono', monospace;
        font-size: 1.5rem !important;
    }
    [data-testid="stMetricLabel"] {
        font-size: 0.65rem !important;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        color: #71717a !important;
    }

    /* Tabs */
    .stTabs [data-baseweb="tab-list"] { gap: 2px; border-bottom: 1px solid #1e1e22; }
    .stTabs [data-baseweb="tab"] {
        padding: 8px 20px; font-size: 0.75rem; font-weight: 500;
        background-color: transparent; border-radius: 4px 4px 0 0;
        color: #71717a;
    }
    .stTabs [aria-selected="true"] {
        background-color: #18181b !important;
        color: #e4e4e7 !important;
        border: 1px solid #27272a; border-bottom: none;
    }

    /* Data tables */
    .stDataFrame { border: 1px solid #1e1e22; border-radius: 6px; }

    /* Custom metric card */
    .metric-card {
        background: #111113; border: 1px solid #1e1e22;
        border-radius: 8px; padding: 16px;
    }
    .metric-card .label {
        font-size: 0.6rem; text-transform: uppercase;
        letter-spacing: 0.1em; color: #52525b; margin-bottom: 4px;
    }
    .metric-card .value {
        font-family: 'JetBrains Mono', monospace;
        font-size: 1.1rem; font-weight: 600;
    }
    .good { color: #22c55e; }
    .bad { color: #ef4444; }
    .warn { color: #eab308; }
    .neutral { color: #a1a1aa; }
    .blue { color: #3b82f6; }

    /* Ratio grid */
    .ratio-grid {
        display: grid; grid-template-columns: 1fr 1fr;
        gap: 2px; margin: 8px 0;
    }
    .ratio-row {
        display: flex; justify-content: space-between; align-items: center;
        padding: 8px 12px; background: #111113;
        border-bottom: 1px solid #1a1a1e;
        font-size: 0.8rem;
    }
    .ratio-row:hover { background: #18181b; }
    .ratio-name { color: #a1a1aa; }
    .ratio-value {
        font-family: 'JetBrains Mono', monospace;
        font-weight: 600; font-size: 0.85rem;
    }

    /* Section headers */
    .section-header {
        font-size: 0.65rem; text-transform: uppercase;
        letter-spacing: 0.12em; color: #3b82f6;
        border-bottom: 1px solid #1e1e22;
        padding-bottom: 6px; margin: 20px 0 12px 0;
    }

    /* Score badge */
    .score-badge {
        display: inline-block; padding: 4px 12px;
        border-radius: 4px; font-family: 'JetBrains Mono', monospace;
        font-weight: 600; font-size: 1.2rem;
    }
    .score-green { background: #052e16; color: #22c55e; border: 1px solid #15803d; }
    .score-yellow { background: #422006; color: #eab308; border: 1px solid #a16207; }
    .score-red { background: #450a0a; color: #ef4444; border: 1px solid #b91c1c; }

    /* Signal row */
    .signal-row {
        display: flex; justify-content: space-between;
        padding: 4px 0; font-size: 0.8rem; color: #a1a1aa;
        border-bottom: 1px solid #0f0f11;
    }

    /* Bar chart for segments */
    .seg-bar {
        height: 14px; border-radius: 2px;
        background: linear-gradient(90deg, #3b82f6, #2563eb);
    }

    /* Hide streamlit branding */
    #MainMenu { visibility: hidden; }
    footer { visibility: hidden; }
    header { visibility: hidden; }
</style>
""",
    unsafe_allow_html=True,
)


def _ratio_color(name: str, value: float | None) -> str:
    """Return CSS class for a ratio value."""
    if value is None:
        return "neutral"
    if name in {"Debt-to-Equity", "Debt-to-Assets"}:
        return "good" if value < 1.0 else "bad" if value > 2.0 else "neutral"
    if value > 0.20:
        return "good"
    if value < 0:
        return "bad"
    return "neutral"


def _fmt(value: float | None, pct: bool = True) -> str:
    if value is None:
        return "N/A"
    return f"{value:.1%}" if pct else f"{value:.2f}"


# ============================================================
# SIDEBAR
# ============================================================
st.sidebar.markdown("# 📊 EDGAR Analyzer")
st.sidebar.caption("SEC filing analysis for any public company")

ticker = st.sidebar.text_input("Ticker", value="AAPL", max_chars=10).strip().upper()

st.sidebar.markdown("---")
st.sidebar.markdown("**Compare Companies**")
compare_tickers = st.sidebar.text_input(
    "Tickers (comma-separated)",
    value="AAPL, MSFT, GOOG",
    help="Enter 2-6 tickers for side-by-side comparison",
)
compare_list = [t.strip().upper() for t in compare_tickers.split(",") if t.strip()]

analysis_mode = st.sidebar.radio(
    "Mode",
    ["Single Company", "Multi-Company Comparison"],
    index=0,
)

st.sidebar.markdown("---")
st.sidebar.markdown(
    "<small>[GitHub](https://github.com/pandyclaw/edgar-analyzer) · "
    "Built by [Anthony Shi](https://github.com/pandyclaw)</small>",
    unsafe_allow_html=True,
)


# ============================================================
# SINGLE COMPANY
# ============================================================
if analysis_mode == "Single Company":
    try:
        with st.spinner(f"Fetching {ticker} from SEC EDGAR..."):
            metrics = get_latest_metrics(ticker)

        # Header
        st.markdown(
            f"<h1 style='margin-bottom:0'>{ticker}</h1>"
            f"<p style='color:#52525b;font-size:0.8rem;margin-top:4px'>"
            f"{metrics.company_name} · {metrics.filing_type} · "
            f"Filed {metrics.filing_date} · Period ending {metrics.period_end}</p>",
            unsafe_allow_html=True,
        )

        # Key metrics
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Revenue", f"${(metrics.revenue or 0) / 1e9:,.1f}B")
        c2.metric("Net Income", f"${(metrics.net_income or 0) / 1e9:,.1f}B")
        c3.metric("Free Cash Flow", f"${(metrics.free_cash_flow or 0) / 1e9:,.1f}B")
        c4.metric("Total Assets", f"${(metrics.total_assets or 0) / 1e9:,.1f}B")

        st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)

        # Tabs
        tabs = st.tabs(["Ratios", "Trends", "DuPont & Scores", "Segments", "Insiders"])

        # --- RATIOS ---
        with tabs[0]:
            ratios = compute_ratios(metrics)
            pct_ratios = {
                "Gross Margin", "Operating Margin", "Net Margin",
                "ROE", "ROA", "FCF Margin", "FCF Yield",
            }

            # Group by category
            categories: dict[str, list] = {}
            for r in ratios:
                categories.setdefault(r.category, []).append(r)

            col1, col2 = st.columns(2)
            for i, (cat, cat_ratios) in enumerate(categories.items()):
                col = col1 if i % 2 == 0 else col2
                with col:
                    st.markdown(
                        f"<div class='section-header'>{cat}</div>",
                        unsafe_allow_html=True,
                    )
                    for r in cat_ratios:
                        is_pct = r.name in pct_ratios
                        val = _fmt(r.value, pct=is_pct)
                        color = _ratio_color(r.name, r.value)
                        st.markdown(
                            f"<div class='ratio-row'>"
                            f"<span class='ratio-name'>{r.name}</span>"
                            f"<span class='ratio-value {color}'>{val}</span>"
                            f"</div>",
                            unsafe_allow_html=True,
                        )

        # --- TRENDS ---
        with tabs[1]:
            with st.spinner("Analyzing multi-year trends..."):
                trends = get_multi_year_metrics(ticker)

            c1, c2, c3 = st.columns(3)
            rev_cagr = trends.revenue_cagr
            ni_cagr = trends.net_income_cagr
            c1.metric(
                "Revenue CAGR",
                f"{rev_cagr:.1%}" if rev_cagr else "N/A",
                delta=f"{'▲' if (rev_cagr or 0) > 0 else '▼'}" if rev_cagr else None,
            )
            c2.metric(
                "Net Income CAGR",
                f"{ni_cagr:.1%}" if ni_cagr else "N/A",
                delta=f"{'▲' if (ni_cagr or 0) > 0 else '▼'}" if ni_cagr else None,
            )
            c3.metric("Margin Trend", trends.margin_trend.capitalize())

            if trends.years:
                rows = []
                for y in trends.years:
                    rows.append({
                        "Year": y.year,
                        "Revenue ($B)": round(y.revenue / 1e9, 1) if y.revenue else None,
                        "Net Income ($B)": round(y.net_income / 1e9, 1) if y.net_income else None,
                        "Op Margin": f"{y.operating_income / y.revenue:.1%}"
                        if y.operating_income and y.revenue else "—",
                        "FCF ($B)": round(y.free_cash_flow / 1e9, 1) if y.free_cash_flow else None,
                        "EPS": f"${y.eps:.2f}" if y.eps else "—",
                        "D/E": f"{y.total_liabilities / y.stockholders_equity:.2f}"
                        if y.total_liabilities and y.stockholders_equity else "—",
                    })
                st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

            render_trend_chart(trends, save_path="/tmp/trend_chart.png")
            st.image("/tmp/trend_chart.png", use_container_width=True)

        # --- DUPONT & SCORES ---
        with tabs[2]:
            dupont = dupont_decomposition(metrics)
            fscore = piotroski_fscore(metrics)
            z = altman_z_score(metrics)

            # DuPont section
            st.markdown("<div class='section-header'>DuPont Decomposition</div>", unsafe_allow_html=True)
            st.markdown(
                "<p style='color:#71717a;font-size:0.8rem'>"
                "ROE = Net Margin × Asset Turnover × Equity Multiplier</p>",
                unsafe_allow_html=True,
            )
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Net Margin", _fmt(dupont.net_margin))
            c2.metric("Asset Turnover", _fmt(dupont.asset_turnover, pct=False) + "x")
            c3.metric("Equity Multiplier", _fmt(dupont.equity_multiplier, pct=False) + "x")
            c4.metric("ROE", _fmt(dupont.reconstructed_roe))

            st.markdown("<div style='height:16px'></div>", unsafe_allow_html=True)

            # Piotroski + Altman side by side
            col_p, col_z = st.columns(2)

            with col_p:
                st.markdown(
                    "<div class='section-header'>Piotroski F-Score</div>",
                    unsafe_allow_html=True,
                )
                score_class = (
                    "score-green" if fscore.total >= 7
                    else "score-yellow" if fscore.total >= 4
                    else "score-red"
                )
                st.markdown(
                    f"<div class='score-badge {score_class}'>"
                    f"{fscore.total}/9</div>"
                    f"<span style='color:#71717a;margin-left:8px;font-size:0.85rem'>"
                    f"{fscore.assessment}</span>",
                    unsafe_allow_html=True,
                )
                st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)
                for name, passed in fscore.signals.items():
                    icon = "✓" if passed else "✗"
                    color = "good" if passed else "bad"
                    st.markdown(
                        f"<div class='signal-row'>"
                        f"<span>{name}</span>"
                        f"<span class='{color}'>{icon}</span>"
                        f"</div>",
                        unsafe_allow_html=True,
                    )

            with col_z:
                st.markdown(
                    "<div class='section-header'>Altman Z-Score</div>",
                    unsafe_allow_html=True,
                )
                z_class = (
                    "score-green" if z.zone == "Safe"
                    else "score-yellow" if z.zone == "Grey"
                    else "score-red"
                )
                z_val = f"{z.z_score:.2f}" if z.z_score else "N/A"
                st.markdown(
                    f"<div class='score-badge {z_class}'>{z_val}</div>"
                    f"<span style='color:#71717a;margin-left:8px;font-size:0.85rem'>"
                    f"{z.zone} Zone</span>",
                    unsafe_allow_html=True,
                )
                st.markdown(
                    "<div style='margin-top:12px;font-size:0.75rem;color:#52525b'>"
                    "Z > 2.99 → Safe<br>1.81 – 2.99 → Grey<br>Z < 1.81 → Distress<br><br>"
                    "Z = 1.2×(WC/TA) + 1.4×(RE/TA) + 3.3×(EBIT/TA) + 0.6×(Eq/TL) + 1.0×(Rev/TA)"
                    "</div>",
                    unsafe_allow_html=True,
                )

        # --- SEGMENTS ---
        with tabs[3]:
            with st.spinner("Extracting segments..."):
                segs = get_revenue_segments(ticker)

            if segs.product_segments:
                st.markdown(
                    "<div class='section-header'>Revenue by Product / Service</div>",
                    unsafe_allow_html=True,
                )
                for s in segs.product_segments:
                    pct = s.pct_of_total or 0
                    pct_str = f"{pct:.1%}" if pct else "—"
                    bar_width = int(pct * 300)
                    st.markdown(
                        f"<div class='ratio-row'>"
                        f"<span class='ratio-name' style='min-width:160px'>{s.name}</span>"
                        f"<div class='seg-bar' style='width:{bar_width}px'></div>"
                        f"<span class='ratio-value neutral' style='min-width:70px;text-align:right'>"
                        f"${s.revenue / 1e9:.1f}B</span>"
                        f"<span style='color:#52525b;min-width:50px;text-align:right;"
                        f"font-size:0.75rem'>{pct_str}</span>"
                        f"</div>",
                        unsafe_allow_html=True,
                    )

            if segs.geo_segments:
                st.markdown(
                    "<div class='section-header'>Revenue by Geography</div>",
                    unsafe_allow_html=True,
                )
                for s in segs.geo_segments:
                    pct = s.pct_of_total or 0
                    pct_str = f"{pct:.1%}" if pct else "—"
                    bar_width = int(pct * 300)
                    st.markdown(
                        f"<div class='ratio-row'>"
                        f"<span class='ratio-name' style='min-width:200px'>{s.name}</span>"
                        f"<div class='seg-bar' style='width:{bar_width}px;"
                        f"background:linear-gradient(90deg,#22c55e,#16a34a)'></div>"
                        f"<span class='ratio-value neutral' style='min-width:70px;text-align:right'>"
                        f"${s.revenue / 1e9:.1f}B</span>"
                        f"<span style='color:#52525b;min-width:50px;text-align:right;"
                        f"font-size:0.75rem'>{pct_str}</span>"
                        f"</div>",
                        unsafe_allow_html=True,
                    )

            if not segs.product_segments and not segs.geo_segments:
                st.info("No segment data available in XBRL filings for this company.")

        # --- INSIDERS ---
        with tabs[4]:
            try:
                with st.spinner("Parsing Form 4 filings..."):
                    insider = get_insider_trades(ticker, months=12, max_filings=20)

                s12 = insider.sentiment_12m
                c1, c2, c3, c4 = st.columns(4)
                c1.metric("Trades", str(len(insider.trades)))
                c2.metric("Buy Volume", f"${s12.buy_value / 1e6:.1f}M")
                c3.metric("Sell Volume", f"${s12.sell_value / 1e6:.1f}M")

                signal_class = (
                    "score-green" if s12.signal == "NET BUY"
                    else "score-red" if s12.signal == "NET SELL"
                    else "score-yellow"
                )
                c4.markdown(
                    f"<div style='margin-top:28px'>"
                    f"<div class='score-badge {signal_class}'>{s12.signal}</div></div>",
                    unsafe_allow_html=True,
                )

                if insider.trades:
                    rows = []
                    sorted_trades = sorted(insider.trades, key=lambda t: t.value, reverse=True)
                    for t in sorted_trades[:15]:
                        rows.append({
                            "Date": t.date,
                            "Insider": t.insider_name,
                            "Position": t.position,
                            "Type": t.transaction_type.upper(),
                            "Value ($M)": round(t.value / 1e6, 2),
                            "Shares": f"{t.shares:,.0f}",
                            "Price": f"${t.price_per_share:.2f}",
                            "10b5-1": "✓" if t.is_10b5_1 else "",
                        })
                    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

                render_insider_timeline(insider, save_path="/tmp/insider_chart.png")
                st.image("/tmp/insider_chart.png", use_container_width=True)

                if insider.clusters:
                    st.markdown(
                        "<div class='section-header'>Trading Clusters Detected</div>",
                        unsafe_allow_html=True,
                    )
                    for c in insider.clusters:
                        names = ", ".join(c["insiders"][:3])
                        st.markdown(
                            f"<div class='ratio-row'>"
                            f"<span class='ratio-name'>{c['date']}</span>"
                            f"<span class='{'bad' if c['direction']=='SELL' else 'good'}'>"
                            f"{c['count']}× {c['direction']}</span>"
                            f"<span class='neutral'>${c['total_value']/1e6:.1f}M — {names}</span>"
                            f"</div>",
                            unsafe_allow_html=True,
                        )
            except Exception as e:
                st.warning(f"Insider data unavailable: {e}")

    except Exception as e:
        st.error(f"Error analyzing {ticker}: {e}")


# ============================================================
# MULTI-COMPANY COMPARISON
# ============================================================
elif analysis_mode == "Multi-Company Comparison":
    st.markdown("<h1>Company Comparison</h1>", unsafe_allow_html=True)

    if len(compare_list) < 2:
        st.warning("Enter at least 2 tickers to compare.")
        st.stop()

    company_data = {}
    progress = st.progress(0, text="Fetching data...")

    for i, t in enumerate(compare_list[:6]):
        try:
            progress.progress((i + 1) / len(compare_list), text=f"Fetching {t}...")
            m = get_latest_metrics(t)
            company_data[t] = {"metrics": m, "ratios": compute_ratios(m)}
        except Exception as e:
            st.warning(f"Could not fetch {t}: {e}")

    progress.empty()

    if len(company_data) < 2:
        st.error("Need at least 2 successful fetches.")
        st.stop()

    tickers = list(company_data.keys())

    # Key metrics
    st.markdown("<div class='section-header'>Key Metrics</div>", unsafe_allow_html=True)
    rows = []
    for t in tickers:
        m = company_data[t]["metrics"]
        rows.append({
            "Ticker": t,
            "Company": m.company_name,
            "Revenue ($B)": round((m.revenue or 0) / 1e9, 1),
            "Net Income ($B)": round((m.net_income or 0) / 1e9, 1),
            "FCF ($B)": round((m.free_cash_flow or 0) / 1e9, 1),
            "Assets ($B)": round((m.total_assets or 0) / 1e9, 1),
        })
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    # Ratio comparison
    st.markdown("<div class='section-header'>Financial Ratios</div>", unsafe_allow_html=True)
    pct_ratios = {
        "Gross Margin", "Operating Margin", "Net Margin",
        "ROE", "ROA", "FCF Margin", "FCF Yield",
    }
    first_ratios = company_data[tickers[0]]["ratios"]
    ratio_rows = []
    for r in first_ratios:
        row = {"Ratio": r.name}
        for t in tickers:
            matching = [x for x in company_data[t]["ratios"] if x.name == r.name]
            val = matching[0].value if matching else None
            is_pct = r.name in pct_ratios
            row[t] = _fmt(val, pct=is_pct)
        ratio_rows.append(row)
    st.dataframe(pd.DataFrame(ratio_rows), use_container_width=True, hide_index=True)

    # Heatmap
    st.markdown("<div class='section-header'>Relative Strength Heatmap</div>", unsafe_allow_html=True)
    company_ratios = {t: company_data[t]["ratios"] for t in tickers}
    render_heatmap(company_ratios, save_path="/tmp/heatmap.png")
    st.image("/tmp/heatmap.png", use_container_width=True)

    # Scoring
    st.markdown("<div class='section-header'>Fundamental Scores</div>", unsafe_allow_html=True)
    score_rows = []
    for t in tickers:
        m = company_data[t]["metrics"]
        d = dupont_decomposition(m)
        f = piotroski_fscore(m)
        z = altman_z_score(m)
        score_rows.append({
            "Ticker": t,
            "ROE (DuPont)": _fmt(d.reconstructed_roe),
            "Piotroski": f"{f.total}/9 ({f.assessment})",
            "Altman Z": f"{z.z_score:.2f} ({z.zone})" if z.z_score else "N/A",
        })
    st.dataframe(pd.DataFrame(score_rows), use_container_width=True, hide_index=True)
