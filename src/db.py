"""DuckDB storage for financial metrics.

Stores extracted metrics and computed ratios in a local DuckDB database
for SQL-based analysis and historical comparison.
"""

from __future__ import annotations

from pathlib import Path

import duckdb

from src.ratios import RatioResult

DB_PATH = Path("data/edgar.duckdb")


def get_connection() -> duckdb.DuckDBPyConnection:
    """Get a DuckDB connection, creating the database and tables if needed."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = duckdb.connect(str(DB_PATH))
    _init_tables(conn)
    return conn


def _init_tables(conn: duckdb.DuckDBPyConnection) -> None:
    """Create tables if they don't exist."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS filings (
            ticker VARCHAR NOT NULL,
            company_name VARCHAR,
            filing_type VARCHAR NOT NULL,
            filing_date DATE NOT NULL,
            period_end DATE NOT NULL,
            fetched_at TIMESTAMP DEFAULT current_timestamp,
            PRIMARY KEY (ticker, filing_type, period_end)
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS ratios (
            ticker VARCHAR NOT NULL,
            period_end DATE NOT NULL,
            filing_type VARCHAR NOT NULL,
            ratio_name VARCHAR NOT NULL,
            ratio_value DOUBLE,
            category VARCHAR,
            formula VARCHAR,
            PRIMARY KEY (ticker, period_end, ratio_name)
        )
    """)


def store_ratios(
    ticker: str,
    period_end: str,
    filing_type: str,
    company_name: str,
    filing_date: str,
    ratios: list[RatioResult],
) -> None:
    """Store filing metadata and computed ratios."""
    conn = get_connection()

    # Upsert filing
    conn.execute(
        """
        INSERT OR REPLACE INTO filings (ticker, company_name, filing_type, filing_date, period_end)
        VALUES (?, ?, ?, ?, ?)
        """,
        [ticker, company_name, filing_type, filing_date, period_end],
    )

    # Upsert ratios
    for r in ratios:
        conn.execute(
            """
            INSERT OR REPLACE INTO ratios
                (ticker, period_end, filing_type, ratio_name, ratio_value, category, formula)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [ticker, period_end, filing_type, r.name, r.value, r.category, r.formula],
        )

    conn.close()


def query_comparison(tickers: list[str]) -> list[dict]:
    """Query the most recent ratios for multiple companies.

    Returns a list of dicts with ticker, ratio_name, ratio_value, category.
    """
    conn = get_connection()

    placeholders = ", ".join(["?"] * len(tickers))
    result = conn.execute(
        f"""
        WITH latest AS (
            SELECT ticker, MAX(period_end) as max_period
            FROM ratios
            GROUP BY ticker
        )
        SELECT r.ticker, r.ratio_name, r.ratio_value, r.category, r.period_end
        FROM ratios r
        JOIN latest l ON r.ticker = l.ticker AND r.period_end = l.max_period
        WHERE r.ticker IN ({placeholders})
        ORDER BY r.category, r.ratio_name, r.ticker
        """,
        tickers,
    ).fetchall()

    conn.close()

    return [
        {
            "ticker": row[0],
            "ratio_name": row[1],
            "ratio_value": row[2],
            "category": row[3],
            "period_end": row[4],
        }
        for row in result
    ]
