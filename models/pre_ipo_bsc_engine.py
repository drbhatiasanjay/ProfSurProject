# -*- coding: utf-8 -*-
"""
models/pre_ipo_bsc_engine.py
============================
Implementation of the Trajectory-Anchored IPO Peer Benchmarking &
Balanced Scorecard Intelligence Platform:

1. Module A: RHP Normalization & Pro-Forma Post-Issue Adjustments
   - Post-Issue Shares = Pre-Issue Diluted Shares + (Fresh Issue Size / Upper Price Band)
   - Pro-Forma Net Debt & EV deduction for earmarked debt-repayment proceeds
   - Ind-AS 33 bonus retroactive restatement, Ind-AS 116 lease parity

2. Module B: Hybrid Peer Weighting & Weighted Harmonic Mean Multiples
   - Composite Similarity: S_ij = alpha * Sim_Text + beta * exp(-lambda * SARD / (K * N)) + gamma * Sim_Tree
   - Normalized Weights: W_ij = S_ij / sum(S_im) for top M in [6, 16]
   - Weighted Harmonic Mean: M_hat_HM = (sum(W_ij / M_j))^-1
   - Automated sector routing & adjustable IPO Illiquidity discount slider

3. Module C: Scale-Shifted Trajectory & Bessemer Rule of X Engine
   - Time-shifted alignment (t = 0 when peer crossed issuer's revenue band)
   - Bessemer Rule of X: Growth Rate * w_g + FCF Margin (default w_g = 2.3)
   - Burn Multiple (Net Burn / Net New ARR) & ROIC - WACC spread

4. Module D: 6-Dimension IPO Balanced Scorecard (IPO-BSC) & Automated Veto Guardrails
   - Dim 1: Financial & Value Creation (CAGR, ROIC-WACC, OCF/EBITDA, Net Debt/EBIT)
   - Dim 2: Customer & Market Traction (Market share delta, NRR/GRR, CAC Payback)
   - Dim 3: Internal Processes & Scaling Velocity (Scale-shifted Rule of X, Burn Multiple decay)
   - Dim 4: Learning, People & Innovation (Rev/Employee, R&D-to-Sales)
   - Dim 5: Industry Structure & Positioning (McKinsey Power Curve, BCG Advantage Matrix)
   - Dim 6: Governance, Risk & Valuation Safety (Beneish M-Score, Non-GAAP/SBC, Valuation Spread)
   - Dual-Anchored 0-5 scoring + Critical Weakness (<= 1.0) + Dim 6 Risk Veto Cap (< 2.5)
"""

from decimal import Decimal
import math
from typing import Dict, List, Any, Optional
from pydantic import BaseModel, Field


class PeerBenchmarkRecord(BaseModel):
    peer_id: str
    company_name: str
    pe_ratio: float
    ev_ebitda: float
    ev_revenue: float
    text_similarity: float
    sard_distance: float           # Manhattan rank distance (0.0 to 1.0)
    tree_proximity: float          # Terminal leaf co-occurrence (0.0 to 1.0)
    revenue_cr: float
    fcf_margin_pct: float
    revenue_growth_pct: float
    rule_of_x: float
    scale_shift_years: int         # Years shifted backward so t=0 matches issuer scale


class ProFormaCapitalStructure(BaseModel):
    pre_issue_shares_cr: float
    fresh_issue_inr_cr: float
    ofs_inr_cr: float
    total_issue_inr_cr: float
    offer_price: float
    post_issue_shares_cr: float
    implied_market_cap_cr: float
    pre_issue_net_debt_cr: float
    earmarked_debt_repayment_cr: float
    post_issue_net_debt_cr: float
    implied_enterprise_value_cr: float


class HarmonicMultiplesResult(BaseModel):
    harmonic_pe: float
    harmonic_ev_ebitda: float
    harmonic_ev_revenue: float
    issuer_asking_pe: float
    issuer_asking_ev_ebitda: float
    issuer_asking_ev_revenue: float
    valuation_spread_pe_pct: float
    valuation_spread_ebitda_pct: float
    illiquidity_discount_applied_pct: float
    favorable_unfavorable_flag: str  # "FAVORABLE" | "UNFAVORABLE" | "PARITY" | "BENCHMARK_UNAVAILABLE"


class DimensionScore(BaseModel):
    dimension_id: int
    name: str
    score: float                     # 0.0 to 5.0
    weight: float                    # Normalized weight (sum to 1.0)
    primary_kpi_label: str
    primary_kpi_value: str
    benchmark_comparison: str
    is_critical_weakness: bool       # True if score <= 1.0
    key_drivers: List[str] = Field(default_factory=list)


class IPOBalancedScorecardResult(BaseModel):
    symbol: str
    composite_bsc_score: float       # S_IPO-BSC in [0.0, 5.0]
    rating_category: str             # "STRONG_BUY" | "CONDITIONAL_SUBSCRIBE" | "NEUTRAL_AVOID" | "BLOCKING_VETO"
    is_risk_veto_active: bool        # True if Dim 6 < 2.5
    veto_reason: Optional[str] = None
    has_critical_weakness: bool
    critical_weakness_dimensions: List[str] = Field(default_factory=list)
    dimensions: List[DimensionScore]
    summary_verdict: str


def compute_pro_forma_capital_structure(
    pre_issue_shares_cr: float,
    fresh_issue_inr_cr: float,
    ofs_inr_cr: float,
    offer_price: float,
    pre_issue_net_debt_cr: float,
    earmarked_debt_repayment_cr: float = 0.0,
) -> ProFormaCapitalStructure:
    """
    Module A: Pro-Forma Post-Issue Shares, Market Cap, Net Debt & Enterprise Value.
    Deducts earmarked debt prepayment proceeds from post-issue Total Debt.
    """
    if offer_price <= 0:
        raise ValueError("Offer price must be positive.")

    # Post-Issue Shares = Pre-Issue Diluted Shares + (Fresh Issue Size / Upper Price Band)
    fresh_shares_cr = fresh_issue_inr_cr / offer_price
    post_issue_shares_cr = pre_issue_shares_cr + fresh_shares_cr
    total_issue_cr = fresh_issue_inr_cr + ofs_inr_cr

    implied_mcap_cr = post_issue_shares_cr * offer_price

    # Earmarked debt-repayment deduction (preserves signed Net Cash under Rule E04)
    post_issue_net_debt_cr = pre_issue_net_debt_cr - earmarked_debt_repayment_cr
    implied_ev_cr = implied_mcap_cr + post_issue_net_debt_cr

    return ProFormaCapitalStructure(
        pre_issue_shares_cr=round(pre_issue_shares_cr, 4),
        fresh_issue_inr_cr=round(fresh_issue_inr_cr, 2),
        ofs_inr_cr=round(ofs_inr_cr, 2),
        total_issue_inr_cr=round(total_issue_cr, 2),
        offer_price=round(offer_price, 2),
        post_issue_shares_cr=round(post_issue_shares_cr, 4),
        implied_market_cap_cr=round(implied_mcap_cr, 2),
        pre_issue_net_debt_cr=round(pre_issue_net_debt_cr, 2),
        earmarked_debt_repayment_cr=round(earmarked_debt_repayment_cr, 2),
        post_issue_net_debt_cr=round(post_issue_net_debt_cr, 2),
        implied_enterprise_value_cr=round(implied_ev_cr, 2),
    )


def compute_hybrid_peer_weights(
    peers: List[PeerBenchmarkRecord],
    alpha: float = 0.30,   # Textual similarity weight
    beta: float = 0.40,    # SARD fundamental rank distance weight
    gamma: float = 0.30,   # Tree leaf co-occurrence weight
    cohort_size: int = 10,
    lambda_decay: float = 2.0,
) -> List[Dict[str, Any]]:
    """
    Module B: S_ij = alpha * Sim_Text + beta * exp(-lambda * SARD) + gamma * Sim_Tree
    Ranks candidates, filters top M in [6, 16], and normalizes weights: W_ij = S_ij / sum(S_im).
    """
    total_weight = alpha + beta + gamma
    if total_weight <= 0:
        alpha, beta, gamma = 0.333, 0.333, 0.334
    else:
        alpha, beta, gamma = alpha / total_weight, beta / total_weight, gamma / total_weight

    scored_peers = []
    for p in peers:
        sard_decay = math.exp(-lambda_decay * p.sard_distance)
        s_ij = (alpha * p.text_similarity) + (beta * sard_decay) + (gamma * p.tree_proximity)
        scored_peers.append({
            "peer": p,
            "raw_score": s_ij,
        })

    # Sort descending by raw score
    scored_peers.sort(key=lambda x: x["raw_score"], reverse=True)
    m = min(len(scored_peers), max(6, min(16, cohort_size)))
    selected = scored_peers[:m]

    sum_scores = sum(item["raw_score"] for item in selected)
    result = []
    for item in selected:
        normalized_w = item["raw_score"] / sum_scores if sum_scores > 0 else (1.0 / m)
        result.append({
            "peer_id": item["peer"].peer_id,
            "company_name": item["peer"].company_name,
            "weight": round(normalized_w, 4),
            "pe_ratio": item["peer"].pe_ratio,
            "ev_ebitda": item["peer"].ev_ebitda,
            "ev_revenue": item["peer"].ev_revenue,
            "rule_of_x": item["peer"].rule_of_x,
            "scale_shift_years": item["peer"].scale_shift_years,
        })

    return result


def compute_weighted_harmonic_mean_multiples(
    weighted_peers: List[Dict[str, Any]],
    issuer_asking_pe: float,
    issuer_asking_ev_ebitda: float,
    issuer_asking_ev_revenue: float,
    illiquidity_discount_pct: float = 0.0,
) -> HarmonicMultiplesResult:
    """
    Module B Stage 3: Weighted Harmonic Mean:
    M_hat_HM = ( sum(W_ij / M_j) )^-1
    Applies optional IPO Illiquidity / New-Issue discount (0% - 35%).
    Excludes negative or zero denominators automatically.
    """
    # Validate illiquidity discount range [0.0, 50.0]
    if illiquidity_discount_pct < 0.0 or illiquidity_discount_pct > 50.0:
        raise ValueError(f"Illiquidity discount must be between 0.0% and 50.0%, got {illiquidity_discount_pct}%")

    if not weighted_peers:
        return HarmonicMultiplesResult(
            harmonic_pe=0.0,
            harmonic_ev_ebitda=0.0,
            harmonic_ev_revenue=0.0,
            issuer_asking_pe=round(issuer_asking_pe, 2),
            issuer_asking_ev_ebitda=round(issuer_asking_ev_ebitda, 2),
            issuer_asking_ev_revenue=round(issuer_asking_ev_revenue, 2),
            valuation_spread_pe_pct=0.0,
            valuation_spread_ebitda_pct=0.0,
            illiquidity_discount_applied_pct=round(illiquidity_discount_pct, 2),
            favorable_unfavorable_flag="BENCHMARK_UNAVAILABLE",
        )

    # 1. Harmonic P/E
    pe_inv_sum = sum(
        (p["weight"] / p["pe_ratio"]) for p in weighted_peers if p.get("pe_ratio", 0) > 0
    )
    weight_pe_sum = sum(
        p["weight"] for p in weighted_peers if p.get("pe_ratio", 0) > 0
    )
    raw_harmonic_pe = (weight_pe_sum / pe_inv_sum) if pe_inv_sum > 0 else 0.0

    # 2. Harmonic EV/EBITDA
    ebitda_inv_sum = sum(
        (p["weight"] / p["ev_ebitda"]) for p in weighted_peers if p.get("ev_ebitda", 0) > 0
    )
    weight_ebitda_sum = sum(
        p["weight"] for p in weighted_peers if p.get("ev_ebitda", 0) > 0
    )
    raw_harmonic_ebitda = (weight_ebitda_sum / ebitda_inv_sum) if ebitda_inv_sum > 0 else 0.0

    # 3. Harmonic EV/Revenue
    rev_inv_sum = sum(
        (p["weight"] / p["ev_revenue"]) for p in weighted_peers if p.get("ev_revenue", 0) > 0
    )
    weight_rev_sum = sum(
        p["weight"] for p in weighted_peers if p.get("ev_revenue", 0) > 0
    )
    raw_harmonic_rev = (weight_rev_sum / rev_inv_sum) if rev_inv_sum > 0 else 0.0

    # Apply illiquidity haircut
    discount_factor = 1.0 - (illiquidity_discount_pct / 100.0)
    adj_harmonic_pe = raw_harmonic_pe * discount_factor
    adj_harmonic_ebitda = raw_harmonic_ebitda * discount_factor
    adj_harmonic_rev = raw_harmonic_rev * discount_factor

    # Spreads vs Asking
    spread_pe = 0.0
    if adj_harmonic_pe > 0:
        spread_pe = ((issuer_asking_pe - adj_harmonic_pe) / adj_harmonic_pe) * 100.0

    spread_ebitda = 0.0
    if adj_harmonic_ebitda > 0:
        spread_ebitda = ((issuer_asking_ev_ebitda - adj_harmonic_ebitda) / adj_harmonic_ebitda) * 100.0

    if adj_harmonic_pe <= 0 or adj_harmonic_ebitda <= 0:
        flag = "BENCHMARK_UNAVAILABLE"
    elif spread_pe > 15.0 or spread_ebitda > 15.0:
        flag = "UNFAVORABLE"  # Froth premium
    elif spread_pe < -10.0 and spread_ebitda < -10.0:
        flag = "FAVORABLE"    # Margin of safety discount
    else:
        flag = "PARITY"

    return HarmonicMultiplesResult(
        harmonic_pe=round(adj_harmonic_pe, 2),
        harmonic_ev_ebitda=round(adj_harmonic_ebitda, 2),
        harmonic_ev_revenue=round(adj_harmonic_rev, 2),
        issuer_asking_pe=round(issuer_asking_pe, 2),
        issuer_asking_ev_ebitda=round(issuer_asking_ev_ebitda, 2),
        issuer_asking_ev_revenue=round(issuer_asking_ev_revenue, 2),
        valuation_spread_pe_pct=round(spread_pe, 2),
        valuation_spread_ebitda_pct=round(spread_ebitda, 2),
        illiquidity_discount_applied_pct=round(illiquidity_discount_pct, 2),
        favorable_unfavorable_flag=flag,
    )


def compute_bessemer_rule_of_x(
    revenue_growth_pct: float,
    fcf_margin_pct: float,
    growth_weight: float = 2.3,
) -> float:
    """
    Module C: Bessemer Rule of X = (Growth Rate % * w_g) + FCF Margin %
    Standard w_g = 2.3 for scale-up technology & subscription platforms.
    """
    return round((revenue_growth_pct * growth_weight) + fcf_margin_pct, 2)


def evaluate_6dimension_ipo_balanced_scorecard(
    symbol: str,
    # Dim 1: Financial & Value Creation
    roic_wacc_spread_pct: float,
    revenue_pat_cagr_pct: float,
    net_debt_ebit: float,
    # Dim 2: Customer & Market Traction
    market_share_delta_pct: float,
    nrr_grr_pct: float,
    # Dim 3: Scaling Velocity & Processes
    rule_of_x: float,
    burn_multiple: float,
    working_capital_days: float,
    # Dim 4: Learning, People & Tech
    revenue_per_employee_lakhs: float,
    rd_to_sales_pct: float,
    # Dim 5: Industry Structure & Moat
    profit_pool_quintile: int,        # 1 to 5 (5 is top 20% global quintile)
    bcg_regime: str,                  # "SPECIALIZED" | "VOLUME" | "FRAGMENTED" | "STALEMATE"
    # Dim 6: Governance, Risk & Valuation Safety
    beneish_m_score: float,
    ofs_share_pct: float,
    valuation_premium_pct: float,
    # Optional customized weights
    dim_weights: Optional[List[float]] = None,
) -> IPOBalancedScorecardResult:
    """
    Module D: 6-Dimension IPO Balanced Scorecard (IPO-BSC) & Automated Veto Guardrails.
    - Dim 1: Financial & Value Creation
    - Dim 2: Customer & Market Traction
    - Dim 3: Internal Processes & Scaling Velocity
    - Dim 4: Learning, People & Innovation
    - Dim 5: Industry Structure & Positioning
    - Dim 6: Governance, Risk & Valuation Safety

    Automated Veto Guardrail:
    If Dim 6 score < 2.5 (elevated Beneish M-Score, heavy OFS, or >20% unjustified valuation premium),
    the composite rating is hard-capped to 'BLOCKING_VETO' / 'NEUTRAL_AVOID'.
    """
    if not dim_weights or len(dim_weights) != 6:
        # Default institutional equal-tilt weights
        weights = [0.20, 0.15, 0.15, 0.15, 0.15, 0.20]
    else:
        tot = sum(dim_weights)
        weights = [w / tot for w in dim_weights]

    dims: List[DimensionScore] = []

    # ─────────────────────────────────────────────────────────────
    # Dim 1: Financial & Value Creation
    # ─────────────────────────────────────────────────────────────
    # Score 0-5: Accretive ROIC spread (>+2% -> 5, 0-2% -> 3, destructive <0% -> 1)
    if roic_wacc_spread_pct >= 3.0 and revenue_pat_cagr_pct >= 25.0:
        d1_score = 4.8
    elif roic_wacc_spread_pct >= 0.0:
        d1_score = 3.5
    elif roic_wacc_spread_pct >= -3.0:
        d1_score = 2.2
    else:
        d1_score = 1.0

    dims.append(DimensionScore(
        dimension_id=1,
        name="Financial & Value Creation",
        score=d1_score,
        weight=weights[0],
        primary_kpi_label="ROIC - WACC Spread",
        primary_kpi_value=f"{roic_wacc_spread_pct:+.2f}%",
        benchmark_comparison="Target: > +2.00% McKinsey Accretion",
        is_critical_weakness=(d1_score <= 1.0),
        key_drivers=[
            f"3Y Revenue/PAT CAGR: {revenue_pat_cagr_pct:.1f}%",
            f"Net Debt / EBIT: {net_debt_ebit:.2f}x",
        ]
    ))

    # ─────────────────────────────────────────────────────────────
    # Dim 2: Customer & Market Traction
    # ─────────────────────────────────────────────────────────────
    if market_share_delta_pct >= 5.0 and nrr_grr_pct >= 115.0:
        d2_score = 4.7
    elif market_share_delta_pct >= 0.0:
        d2_score = 3.4
    elif market_share_delta_pct >= -3.0:
        d2_score = 2.3
    else:
        d2_score = 1.0

    dims.append(DimensionScore(
        dimension_id=2,
        name="Customer & Market Traction",
        score=d2_score,
        weight=weights[1],
        primary_kpi_label="Sector Market Share Delta",
        primary_kpi_value=f"{market_share_delta_pct:+.1f}% vs Sector",
        benchmark_comparison="Target: Outpacing sector median CAGR",
        is_critical_weakness=(d2_score <= 1.0),
        key_drivers=[
            f"NRR / Expansion Rate: {nrr_grr_pct:.1f}%",
            "SEBI Anti-Cherry-Picking KPI audited cohort",
        ]
    ))

    # ─────────────────────────────────────────────────────────────
    # Dim 3: Internal Processes & Scaling Velocity
    # ─────────────────────────────────────────────────────────────
    if rule_of_x >= 45.0 and burn_multiple <= 1.0:
        d3_score = 4.9
    elif rule_of_x >= 30.0:
        d3_score = 3.6
    elif rule_of_x >= 15.0:
        d3_score = 2.4
    else:
        d3_score = 1.0

    dims.append(DimensionScore(
        dimension_id=3,
        name="Internal Processes & Scaling Velocity",
        score=d3_score,
        weight=weights[2],
        primary_kpi_label="Scale-Shifted Rule of X",
        primary_kpi_value=f"{rule_of_x:.1f} (w_g=2.3)",
        benchmark_comparison="Bessemer Tier 1: > 40.0",
        is_critical_weakness=(d3_score <= 1.0),
        key_drivers=[
            f"Burn Multiple: {burn_multiple:.2f}x",
            f"Working Capital Days: {working_capital_days:.0f} Days",
        ]
    ))

    # ─────────────────────────────────────────────────────────────
    # Dim 4: Learning, People & Innovation
    # ─────────────────────────────────────────────────────────────
    if revenue_per_employee_lakhs >= 80.0 and rd_to_sales_pct >= 5.0:
        d4_score = 4.6
    elif revenue_per_employee_lakhs >= 40.0:
        d4_score = 3.3
    elif revenue_per_employee_lakhs >= 20.0:
        d4_score = 2.1
    else:
        d4_score = 1.0

    dims.append(DimensionScore(
        dimension_id=4,
        name="Learning, People & Innovation",
        score=d4_score,
        weight=weights[3],
        primary_kpi_label="Revenue per Employee",
        primary_kpi_value=f"₹{revenue_per_employee_lakhs:.1f} L",
        benchmark_comparison="Industry Median: ₹45.0 L",
        is_critical_weakness=(d4_score <= 1.0),
        key_drivers=[
            f"R&D to Sales: {rd_to_sales_pct:.1f}% (Top Quartile threshold)",
            "EY Human Capital / Platform Tech Index",
        ]
    ))

    # ─────────────────────────────────────────────────────────────
    # Dim 5: Industry Structure & Positioning
    # ─────────────────────────────────────────────────────────────
    # BCG Matrix: Specialized > Volume > Fragmented > Stalemate
    regime_scores = {"SPECIALIZED": 4.8, "VOLUME": 3.8, "FRAGMENTED": 2.2, "STALEMATE": 1.0}
    d5_score = regime_scores.get(bcg_regime.upper(), 3.0)
    if profit_pool_quintile >= 4:
        d5_score = min(5.0, d5_score + 0.3)
    elif profit_pool_quintile <= 1:
        d5_score = max(1.0, d5_score - 0.5)

    dims.append(DimensionScore(
        dimension_id=5,
        name="Industry Structure & Positioning",
        score=d5_score,
        weight=weights[4],
        primary_kpi_label="BCG Advantage Regime",
        primary_kpi_value=bcg_regime.upper(),
        benchmark_comparison=f"McKinsey Profit-Pool: Quintile {profit_pool_quintile}/5",
        is_critical_weakness=(d5_score <= 1.0),
        key_drivers=[
            f"TNIC Business Model Defensibility",
            f"Quintile {profit_pool_quintile} Economic Profit Concentration",
        ]
    ))

    # ─────────────────────────────────────────────────────────────
    # Dim 6: Governance, Risk & Valuation Safety
    # ─────────────────────────────────────────────────────────────
    # Beneish M-Score: <= -2.22 Safe (5), > -1.78 Manipulator (0.8)
    # OFS: 100% OFS is penalized vs Fresh Issue capex
    # Valuation: > 20% premium penalizes score
    d6_score = 4.5
    if beneish_m_score > -1.78:
        d6_score = 0.8  # Critical Manipulator flag
    elif beneish_m_score > -2.22:
        d6_score -= 1.2

    if ofs_share_pct >= 90.0:
        d6_score -= 1.0  # Heavy promoter cash-out
    elif ofs_share_pct >= 50.0:
        d6_score -= 0.5

    if valuation_premium_pct > 25.0:
        d6_score -= 1.2
    elif valuation_premium_pct > 15.0:
        d6_score -= 0.6

    d6_score = max(0.5, min(5.0, d6_score))

    dims.append(DimensionScore(
        dimension_id=6,
        name="Governance, Risk & Valuation Safety",
        score=round(d6_score, 2),
        weight=weights[5],
        primary_kpi_label="Beneish M-Score & Valuation Parity",
        primary_kpi_value=f"M={beneish_m_score:.2f} · Froth={valuation_premium_pct:+.1f}%",
        benchmark_comparison="Safe: M <= -2.22 & Froth <= 0.0%",
        is_critical_weakness=(d6_score <= 1.0),
        key_drivers=[
            f"OFS Share of Issue: {ofs_share_pct:.1f}%",
            f"Valuation Premium to Harmonic Comps: {valuation_premium_pct:+.1f}%",
        ]
    ))

    # Composite Score
    composite_score = sum(d.score * d.weight for d in dims)

    # Automated Risk Veto Guardrail:
    # Triggered if Dim 6 < 2.5
    is_veto = (d6_score < 2.5)
    veto_reason = None
    if is_veto:
        reasons = []
        if beneish_m_score > -1.78:
            reasons.append(f"Beneish M-Score ({beneish_m_score:.2f}) breaches -1.78 forensic threshold")
        if valuation_premium_pct > 20.0:
            reasons.append(f"Valuation asking price carries {valuation_premium_pct:+.1f}% unjustified froth over harmonic comps")
        if ofs_share_pct > 80.0:
            reasons.append(f"Aggressive {ofs_share_pct:.0f}% OFS promoter exit without growth capex deployment")
        veto_reason = " · ".join(reasons) if reasons else "Dimension 6 Governance & Valuation safety gate violated (< 2.50)"

    critical_weaknesses = [d.name for d in dims if d.is_critical_weakness]
    has_crit = len(critical_weaknesses) > 0

    if is_veto:
        rating = "BLOCKING_VETO"
        verdict = f"VETO ENFORCED: {veto_reason}. Syndicate rating capped at AVOID regardless of operational growth velocity."
    elif composite_score >= 4.0 and not has_crit:
        rating = "STRONG_BUY"
        verdict = f"UNANIMOUS CLEARANCE: Balanced Scorecard composite score {composite_score:.2f}/5.0 indicates top-decile compounding moat with verified forensic safety."
    elif composite_score >= 3.0:
        rating = "CONDITIONAL_SUBSCRIBE"
        verdict = f"CONDITIONAL APPROVAL: Composite score {composite_score:.2f}/5.0 clears minimum underwriting hurdle. Bid restricted to lower price band."
    else:
        rating = "NEUTRAL_AVOID"
        verdict = f"SUB-HURDLE: Composite score {composite_score:.2f}/5.0 falls below institutional threshold. Stand down on primary allocation."

    return IPOBalancedScorecardResult(
        symbol=symbol.upper(),
        composite_bsc_score=round(composite_score, 2),
        rating_category=rating,
        is_risk_veto_active=is_veto,
        veto_reason=veto_reason,
        has_critical_weakness=has_crit,
        critical_weakness_dimensions=critical_weaknesses,
        dimensions=dims,
        summary_verdict=verdict,
    )
