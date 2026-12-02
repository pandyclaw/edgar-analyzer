"""Revenue segmentation analysis.

Extracts product/service and geographic revenue breakdowns from
XBRL dimensional data in income statements. Shows where a company's
revenue comes from and how the mix is shifting.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from edgar import Company, set_identity

from src.filings import _safe_float

set_identity("edgar-analyzer research@example.com")


@dataclass
class Segment:
    """A single revenue segment (product or geography)."""

    name: str
    revenue: float
    pct_of_total: float | None = None


@dataclass
class SegmentAnalysis:
    """Revenue segmentation for a company."""

    ticker: str
    company_name: str
    total_revenue: float | None
    product_segments: list[Segment] = field(default_factory=list)
    geo_segments: list[Segment] = field(default_factory=list)
    year: str = ""


def get_revenue_segments(ticker: str) -> SegmentAnalysis:
    """Extract product and geographic revenue breakdowns from XBRL.

    Parameters
    ----------
    ticker : Stock ticker (e.g., "AAPL")

    Returns
    -------
    SegmentAnalysis with product and geographic segment breakdowns
    """
    company = Company(ticker)
    fin = company.get_financials()
    inc = fin.income_statement().to_dataframe()

    # Find the most recent FY column
    fy_cols = [c for c in inc.columns if "(FY)" in str(c)]
    if not fy_cols:
        return SegmentAnalysis(ticker=ticker.upper(), company_name=company.name, total_revenue=None)

    col = sorted(fy_cols, reverse=True)[0]
    year = col.split(" (")[0]

    # Total revenue (non-dimensional)
    total_mask = (
        inc["label"].str.lower().str.contains("revenue|net sales", na=False)
        & (inc["dimension"] == False)  # noqa: E712
    )
    total_rows = inc[total_mask]
    total_revenue = _safe_float(total_rows.iloc[0][col]) if not total_rows.empty else None

    # Extract ALL dimensional revenue rows — any row with a dimension that has revenue data
    dim_mask = (
        inc["dimension"] == True  # noqa: E712
    )
    dim_rows = inc[dim_mask]

    product_segments: list[Segment] = []
    geo_segments: list[Segment] = []

    seen_labels = set()
    for _, row in dim_rows.iterrows():
        label = str(row.get("dimension_member_label", row.get("label", "Unknown")))
        dim_label = str(row.get("dimension_label", ""))
        # Only take revenue rows (not cost or operating income breakdowns)
        row_label = str(row.get("label", "")).lower()
        if not any(k in row_label for k in ["revenue", "net sales", label.lower()]):
            continue
        value = _safe_float(row.get(col))

        if value is None or value <= 0 or label in seen_labels:
            continue
        seen_labels.add(label)

        # Strip "Operating segments - " prefix
        clean_label = label.replace("Operating segments - ", "")

        pct = value / total_revenue if total_revenue and total_revenue > 0 else None

        segment = Segment(name=clean_label, revenue=value, pct_of_total=pct)

        # Classify: product/service vs geographic
        if "ProductOrService" in dim_label:
            product_segments.append(segment)
        elif "Segment" in dim_label or "Consolidation" in dim_label:
            geo_segments.append(segment)

    # Sort by revenue descending
    product_segments.sort(key=lambda s: s.revenue, reverse=True)
    geo_segments.sort(key=lambda s: s.revenue, reverse=True)

    return SegmentAnalysis(
        ticker=ticker.upper(),
        company_name=company.name,
        total_revenue=total_revenue,
        product_segments=product_segments,
        geo_segments=geo_segments,
        year=year,
    )
