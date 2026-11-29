-- ============================================================================
-- SQL CTEs & WINDOW FUNCTIONS FOR TIME-SERIES AND PEER VALUATION
-- ============================================================================

-- 1. Multi-Period Momentum & Margin Conversion CTE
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

-- 2. Peer Quartiles & Multiple Benchmarking CTE
WITH peer_distribution AS (
    SELECT 
        sector,
        peer_symbol,
        ev_ebitda_multiple,
        PERCENT_RANK() OVER (PARTITION BY sector ORDER BY ev_ebitda_multiple) AS multiple_percentile
    FROM peer_multiples
)
SELECT 
    sector,
    peer_symbol,
    ev_ebitda_multiple,
    ROUND(multiple_percentile * 100.0, 1) AS percentile_rank
FROM peer_distribution;
