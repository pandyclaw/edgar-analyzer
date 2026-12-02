"""Interactive equity research dashboard.

Run: streamlit run dashboard.py
"""

import matplotlib.pyplot as plt
import streamlit as st

from src.charts import render_heatmap, render_insider_timeline, render_trend_chart
from src.filings import get_latest_metrics
from src.insiders import get_insider_trades
from src.ratios import compute_ratios, format_ratio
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

# -- Dark theme override --
st.markdown(
    """
<style>
    .stApp { background-color: #09090b; }
    .stSidebar { background-color: #111113; }
    [data-testid="stMetricValue"] { font-family: 'JetBrains Mono', monospace; }
    .stTabs [data-baseweb="tab-list"] { gap: 2px; }
    .stTabs [data-baseweb="tab"] {
        padding: 6px 16px; font-size: 0.8rem;
        background-color: #18181b; border-radius: 4px;
    }
</style>
""",
    unsafe_allow_html=True,
)

# -- Sidebar --
st.sidebar.title("📊 EDGAR Analyzer")
st.sidebar.caption("SEC filing analysis for any public company")

ticker = st.sidebar.text_input("Ticker", value="AAPL", max_chars=10).strip().upper()

# Multi-company comparison
st.sidebar.markdown("---")
st.sidebar.subheader("Compare Companies")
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
    "[GitHub](https://github.com/pandyclaw/edgar-analyzer) · "
    "Built by [Anthony Shi](https://github.com/pandyclaw)"
)


# ============================================================
# SINGLE COMPANY MODE
# ============================================================
if analysis_mode == "Single Company":
    st.title(f"{ticker}")

    try:
        with st.spinner(f"Fetching {ticker} from SEC EDGAR..."):
            metrics = get_latest_metrics(ticker)

        st.caption(
            f"{metrics.company_name} · {metrics.filing_type} · "
            f"Filed {metrics.filing_date} · Period ending {metrics.period_end}"
        )

        # -- Key Metrics Row --
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Revenue", f"${(metrics.revenue or 0) / 1e9:,.1f}B")
        c2.metric("Net Income", f"${(metrics.net_income or 0) / 1e9:,.1f}B")
        c3.metric("Free Cash Flow", f"${(metrics.free_cash_flow or 0) / 1e9:,.1f}B")
        c4.metric("Total Assets", f"${(metrics.total_assets or 0) / 1e9:,.1f}B")

        # -- Tabs --
        tabs = st.tabs(
            [
                "Ratios",
                "Trends",
                "DuPont & Scores",
                "Segments",
                "Insiders",
            ]
        )

        # --- Tab 1: Ratios ---
        with tabs[0]:
            ratios = compute_ratios(metrics)
            col1, col2 = st.columns(2)

            pct_ratios = {
                "Gross Margin",
                "Operating Margin",
                "Net Margin",
                "ROE",
                "ROA",
                "FCF Margin",
                "FCF Yield",
            }

            current_cat = None
            current_col = col1
            for r in ratios:
                if r.category != current_cat:
                    current_cat = r.category
                    current_col = col1 if current_cat in ("Profitability", "Liquidity") else col2
                    current_col.markdown(f"**{current_cat}**")

                is_pct = r.name in pct_ratios
                val = format_ratio(r.value, as_pct=is_pct)
                current_col.markdown(f"- {r.name}: `{val}`")

        # --- Tab 2: Trends ---
        with tabs[1]:
            with st.spinner("Analyzing multi-year trends..."):
                trends = get_multi_year_metrics(ticker)

            c1, c2, c3 = st.columns(3)
            c1.metric(
                "Revenue CAGR",
                f"{trends.revenue_cagr:.1%}" if trends.revenue_cagr else "N/A",
            )
            c2.metric(
                "Net Income CAGR",
                f"{trends.net_income_cagr:.1%}" if trends.net_income_cagr else "N/A",
            )
            c3.metric("Margin Trend", trends.margin_trend.capitalize())

            # Year-by-year table
            if trends.years:
                import pandas as pd

                rows = []
                for y in trends.years:
                    rows.append(
                        {
                            "Year": y.year,
                            "Revenue ($B)": f"{y.revenue / 1e9:.1f}" if y.revenue else "—",
                            "Net Income ($B)": f"{y.net_income / 1e9:.1f}" if y.net_income else "—",
                            "Op Margin": f"{y.operating_income / y.revenue:.1%}"
                            if y.operating_income and y.revenue
                            else "—",
                            "EPS": f"${y.eps:.2f}" if y.eps else "—",
                        }
                    )
                st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

            # Trend chart
            render_trend_chart(trends, save_path="/tmp/trend_chart.png")
            st.image("/tmp/trend_chart.png", use_container_width=True)

        # --- Tab 3: DuPont & Scores ---
        with tabs[2]:
            dupont = dupont_decomposition(metrics)
            fscore = piotroski_fscore(metrics)
            z = altman_z_score(metrics)

            st.subheader("DuPont Decomposition")
            st.markdown(
                f"ROE = **Net Margin** × **Asset Turnover** × **Equity Multiplier**  \n"
                f"= `{dupont.net_margin:.1%}` × `{dupont.asset_turnover:.2f}x` × "
                f"`{dupont.equity_multiplier:.2f}x` = "
                f"`{dupont.reconstructed_roe:.1%}`"
                if all(
                    v is not None
                    for v in [dupont.net_margin, dupont.asset_turnover, dupont.equity_multiplier]
                )
                else "Insufficient data"
            )

            c1, c2 = st.columns(2)

            with c1:
                st.subheader("Piotroski F-Score")
                color = "🟢" if fscore.total >= 7 else "🟡" if fscore.total >= 4 else "🔴"
                st.markdown(f"### {color} {fscore.total}/9 — {fscore.assessment}")
                for name, passed in fscore.signals.items():
                    icon = "✅" if passed else "❌"
                    st.markdown(f"- {icon} {name}")

            with c2:
                st.subheader("Altman Z-Score")
                z_val = f"{z.z_score:.2f}" if z.z_score else "N/A"
                z_icon = "🟢" if z.zone == "Safe" else "🟡" if z.zone == "Grey" else "🔴"
                st.markdown(f"### {z_icon} {z_val} — {z.zone} Zone")
                st.caption("Z > 2.99: Safe · 1.81-2.99: Grey · < 1.81: Distress")

        # --- Tab 4: Segments ---
        with tabs[3]:
            with st.spinner("Extracting revenue segments..."):
                segs = get_revenue_segments(ticker)

            if segs.product_segments:
                st.subheader("Revenue by Product/Service")
                import pandas as pd

                rows = [
                    {
                        "Segment": s.name,
                        "Revenue ($B)": round(s.revenue / 1e9, 1),
                        "% of Total": f"{s.pct_of_total:.1%}" if s.pct_of_total else "—",
                    }
                    for s in segs.product_segments
                ]
                st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

                # Bar chart
                fig, ax = plt.subplots(figsize=(8, 3))
                fig.patch.set_facecolor("#09090b")
                ax.set_facecolor("#111113")
                names = [s.name for s in segs.product_segments]
                values = [s.revenue / 1e9 for s in segs.product_segments]
                ax.barh(names, values, color="#3b82f6")
                ax.set_xlabel("Revenue ($B)", color="#71717a")
                ax.tick_params(colors="#71717a")
                ax.invert_yaxis()
                for spine in ax.spines.values():
                    spine.set_color("#27272a")
                st.pyplot(fig)
                plt.close()

            if segs.geo_segments:
                st.subheader("Revenue by Geography")
                import pandas as pd

                rows = [
                    {
                        "Region": s.name,
                        "Revenue ($B)": round(s.revenue / 1e9, 1),
                        "% of Total": f"{s.pct_of_total:.1%}" if s.pct_of_total else "—",
                    }
                    for s in segs.geo_segments
                ]
                st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

        # --- Tab 5: Insiders ---
        with tabs[4]:
            try:
                with st.spinner("Parsing Form 4 filings..."):
                    insider = get_insider_trades(ticker, months=12, max_filings=20)

                st.markdown(f"**{len(insider.trades)} insider trades** in the last 12 months")

                c1, c2, c3 = st.columns(3)
                s = insider.sentiment_12m
                c1.metric("Buys", f"{s.total_buys} (${s.buy_value / 1e6:.1f}M)")
                c2.metric("Sells", f"{s.total_sells} (${s.sell_value / 1e6:.1f}M)")
                c3.metric("Signal", s.signal)

                if insider.trades:
                    # Top trades table
                    import pandas as pd

                    rows = []
                    sorted_trades = sorted(insider.trades, key=lambda t: t.value, reverse=True)
                    for t in sorted_trades[:10]:
                        rows.append(
                            {
                                "Date": t.date,
                                "Insider": t.insider_name,
                                "Type": t.transaction_type.upper(),
                                "Value ($M)": round(t.value / 1e6, 2),
                                "Shares": f"{t.shares:,.0f}",
                                "Price": f"${t.price_per_share:.2f}",
                                "10b5-1": "Yes" if t.is_10b5_1 else "",
                            }
                        )
                    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

                # Insider timeline chart
                render_insider_timeline(insider, save_path="/tmp/insider_chart.png")
                st.image("/tmp/insider_chart.png", use_container_width=True)
            except Exception as e:
                st.warning(f"Insider data unavailable: {e}")

    except Exception as e:
        st.error(f"Error analyzing {ticker}: {e}")


# ============================================================
# MULTI-COMPANY COMPARISON MODE
# ============================================================
elif analysis_mode == "Multi-Company Comparison":
    st.title("Company Comparison")

    if len(compare_list) < 2:
        st.warning("Enter at least 2 tickers to compare.")
        st.stop()

    company_data = {}
    progress = st.progress(0, text="Fetching data...")

    for i, t in enumerate(compare_list):
        try:
            progress.progress((i + 1) / len(compare_list), text=f"Fetching {t}...")
            metrics = get_latest_metrics(t)
            ratios = compute_ratios(metrics)
            company_data[t] = {"metrics": metrics, "ratios": ratios}
        except Exception as e:
            st.warning(f"Could not fetch {t}: {e}")

    progress.empty()

    if len(company_data) < 2:
        st.error("Need at least 2 successful fetches.")
        st.stop()

    tickers = list(company_data.keys())

    # Key metrics comparison
    st.subheader("Key Metrics")
    import pandas as pd

    rows = []
    for t in tickers:
        m = company_data[t]["metrics"]
        rows.append(
            {
                "Ticker": t,
                "Company": m.company_name,
                "Revenue ($B)": round((m.revenue or 0) / 1e9, 1),
                "Net Income ($B)": round((m.net_income or 0) / 1e9, 1),
                "FCF ($B)": round((m.free_cash_flow or 0) / 1e9, 1),
                "Total Assets ($B)": round((m.total_assets or 0) / 1e9, 1),
            }
        )
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    # Ratio comparison table
    st.subheader("Financial Ratios")
    pct_ratios = {
        "Gross Margin",
        "Operating Margin",
        "Net Margin",
        "ROE",
        "ROA",
        "FCF Margin",
        "FCF Yield",
    }

    first_ratios = company_data[tickers[0]]["ratios"]
    ratio_rows = []
    for r in first_ratios:
        row = {"Ratio": r.name, "Category": r.category}
        for t in tickers:
            matching = [x for x in company_data[t]["ratios"] if x.name == r.name]
            val = matching[0].value if matching else None
            is_pct = r.name in pct_ratios
            row[t] = format_ratio(val, as_pct=is_pct)
        ratio_rows.append(row)
    st.dataframe(pd.DataFrame(ratio_rows), use_container_width=True, hide_index=True)

    # Heatmap
    st.subheader("Relative Strength Heatmap")
    company_ratios = {t: company_data[t]["ratios"] for t in tickers}
    render_heatmap(company_ratios, save_path="/tmp/heatmap.png")
    st.image("/tmp/heatmap.png", use_container_width=True)

    # Scoring comparison
    st.subheader("Fundamental Scores")
    score_rows = []
    for t in tickers:
        m = company_data[t]["metrics"]
        d = dupont_decomposition(m)
        f = piotroski_fscore(m)
        z = altman_z_score(m)
        score_rows.append(
            {
                "Ticker": t,
                "ROE (DuPont)": f"{d.reconstructed_roe:.1%}" if d.reconstructed_roe else "N/A",
                "Piotroski": f"{f.total}/9 ({f.assessment})",
                "Altman Z": f"{z.z_score:.2f} ({z.zone})" if z.z_score else "N/A",
            }
        )
    st.dataframe(pd.DataFrame(score_rows), use_container_width=True, hide_index=True)
