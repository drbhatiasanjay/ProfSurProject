# -*- coding: utf-8 -*-
"""
models/pre_ipo_database.py
==========================
Single-Source-of-Truth (SSOT) Relational SQLite Database Manager.
Executes analytical SQL Common Table Expressions (CTEs) & window functions.
Enforces transaction safety per AGENTS.md directives.
"""

import sqlite3
import os
import pandas as pd
from typing import Optional


DEFAULT_DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "valuation.db")
SCHEMA_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "schema.sql")
SEED_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "seed_data.sql")


def get_db_connection(db_path: str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """Creates a sqlite3 connection with standard row factories."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_database(db_path: str = DEFAULT_DB_PATH, schema_file: str = SCHEMA_PATH, seed_file: Optional[str] = SEED_PATH) -> sqlite3.Connection:
    """Initializes the database schema and loads seed data with transaction safety."""
    conn = get_db_connection(db_path)
    
    # Read schema and execute commands
    with open(schema_file, "r", encoding="utf-8") as f:
        schema_sql = f.read()
    conn.executescript(schema_sql)

    if seed_file and os.path.exists(seed_file):
        with open(seed_file, "r", encoding="utf-8") as f:
            seed_sql = f.read()
        conn.executescript(seed_sql)

    return conn


def compute_momentum_ctes(conn: sqlite3.Connection) -> pd.DataFrame:
    """
    Executes analytical CTE using LAG() OVER window functions to derive
    YoY growth, EBITDA margins, and cash conversion ratios.
    """
    query = """
    WITH historical_momentum AS (
        SELECT 
            i.symbol,
            f.fiscal_period,
            f.period_type,
            f.revenue_ops_cr,
            f.ebitda_cr,
            f.operating_cash_flow_cr,
            LAG(f.revenue_ops_cr, 1) OVER (
                PARTITION BY f.issuer_id, f.period_type 
                ORDER BY f.period_end_date
            ) AS prev_rev,
            LAG(f.ebitda_cr, 1) OVER (
                PARTITION BY f.issuer_id, f.period_type 
                ORDER BY f.period_end_date
            ) AS prev_ebitda
        FROM financial_statements f
        JOIN issuers i ON f.issuer_id = i.issuer_id
    )
    SELECT 
        symbol,
        fiscal_period,
        period_type,
        revenue_ops_cr,
        ebitda_cr,
        ROUND((revenue_ops_cr - prev_rev) * 100.0 / prev_rev, 2) AS yoy_rev_growth_pct,
        ROUND((ebitda_cr - prev_ebitda) * 100.0 / prev_ebitda, 2) AS yoy_ebitda_growth_pct,
        ROUND(ebitda_cr * 100.0 / revenue_ops_cr, 2) AS ebitda_margin_pct,
        ROUND(operating_cash_flow_cr * 100.0 / ebitda_cr, 2) AS cfo_to_ebitda_conversion_pct
    FROM historical_momentum;
    """
    return pd.read_sql_query(query, conn)
