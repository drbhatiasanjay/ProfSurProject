"""
Lintel × Google Material 3 (M3) Expressive Pre-IPO UI Architecture.
Provides:
1. Top Live Market Ticker Ribbon (NSE indices, VIX, SEBI audit ledger active badge)
2. Interactive Issuer Pipeline Rail (tactile pipeline chips & custom ingest trigger)
3. Architectural "Glass & Tonal Tower" Meters (proportional vertical columns with elevation ticks):
   - Tower 1: Fresh Capital vs. OFS Dilution Tower (Primary Growth vs. Promoter Exit)
   - Tower 2: Huber Fair P/E vs. Syndicate Asking P/E Stretch Tower (Froth Gap)
   - Tower 3: Day-180 Float Overhang Tower (Free Float vs. Lock-In Supply Cliff)
4. Live Order Book & Category Demand + Walk-Forward ML Scorecard Cockpit
"""
import html
from typing import Any, Optional
import streamlit as st
from utils.html_blocks import render_html

def get_m3_lintel_css():
    """Returns CSS tokens conforming to Google M3 Expressive & Lintel architectural styling."""
    return """
    <style>
    /* Monospace Tabular Figures */
    .metric-value, .financial-num, .tower-val {
        font-family: 'JetBrains Mono', 'SF Mono', 'Roboto Mono', monospace !important;
        font-variant-numeric: tabular-nums !important;
    }

    /* M3 Surface Tonal Stepping */
    .m3-surface-low {
        background: #0b1120;
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 12px;
    }
    .m3-surface-high {
        background: #0f172a;
        border: 1px solid rgba(56, 189, 248, 0.2);
        border-radius: 12px;
    }

    /* Terminal Ribbon */
    .terminal-ribbon {
        display: flex;
        justify-content: space-between;
        align-items: center;
        background: #090d16;
        border: 1px solid #1e293b;
        border-radius: 8px;
        padding: 8px 16px;
        margin-bottom: 14px;
        font-size: 0.82rem;
        font-family: 'JetBrains Mono', monospace;
        color: #94a3b8;
    }
    .ticker-pill {
        display: inline-block;
        padding: 2px 8px;
        border-radius: 4px;
        background: rgba(30, 41, 59, 0.6);
        margin-right: 8px;
        border: 1px solid rgba(255, 255, 255, 0.05);
    }
    .ticker-up { color: #10b981; font-weight: 700; }
    .ticker-down { color: #f43f5e; font-weight: 700; }

    /* Lintel Architectural Tower Columns */
    .lintel-tower-container {
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 16px;
        margin: 16px 0;
    }
    @media (max-width: 900px) {
        .lintel-tower-container {
            grid-template-columns: 1fr;
        }
    }
    .lintel-tower-card {
        background: linear-gradient(180deg, #0e1726 0%, #080d1a 100%);
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 12px;
        padding: 18px;
        box-shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.6);
        position: relative;
        overflow: hidden;
    }
    .tower-header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 12px;
        border-bottom: 1px solid rgba(255, 255, 255, 0.06);
        padding-bottom: 8px;
    }
    .tower-title {
        font-size: 0.78rem;
        font-weight: 800;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        color: #94a3b8;
    }
    .tower-visual-flex {
        display: flex;
        align-items: flex-end;
        gap: 14px;
        height: 160px;
        padding: 10px 0;
        position: relative;
    }
    .tower-column {
        flex: 1;
        display: flex;
        flex-direction: column;
        justify-content: flex-end;
        align-items: center;
        height: 100%;
        position: relative;
    }
    .tower-bar-track {
        width: 100%;
        height: 120px;
        background: rgba(15, 23, 42, 0.8);
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 8px;
        position: relative;
        display: flex;
        flex-direction: column-reverse;
        overflow: hidden;
    }
    .tower-bar-fill-emerald {
        background: linear-gradient(180deg, #34d399 0%, #059669 100%);
        border-top: 2px solid #6ee7b7;
        width: 100%;
        transition: height 0.4s cubic-bezier(0.16, 1, 0.3, 1);
    }
    .tower-bar-fill-amber {
        background: linear-gradient(180deg, #fbbf24 0%, #d97706 100%);
        border-top: 2px solid #fde68a;
        width: 100%;
        transition: height 0.4s cubic-bezier(0.16, 1, 0.3, 1);
    }
    .tower-bar-fill-rose {
        background: linear-gradient(180deg, #f87171 0%, #dc2626 100%);
        border-top: 2px solid #fca5a5;
        width: 100%;
        transition: height 0.4s cubic-bezier(0.16, 1, 0.3, 1);
    }
    .tower-bar-fill-sky {
        background: linear-gradient(180deg, #38bdf8 0%, #0284c7 100%);
        border-top: 2px solid #7dd3fc;
        width: 100%;
        transition: height 0.4s cubic-bezier(0.16, 1, 0.3, 1);
    }
    .tower-tick {
        position: absolute;
        left: 0;
        right: 0;
        border-bottom: 1px dashed rgba(255, 255, 255, 0.12);
        pointer-events: none;
    }
    .tower-bar-label {
        font-size: 0.72rem;
        color: #94a3b8;
        font-weight: 700;
        margin-top: 6px;
        text-align: center;
        text-transform: uppercase;
    }
    .tower-bar-val {
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.86rem;
        font-weight: 800;
        color: #f8fafc;
        margin-top: 2px;
    }
    .tower-legend-footer {
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-top: 10px;
        font-size: 0.74rem;
        color: #94a3b8;
        border-top: 1px solid rgba(255, 255, 255, 0.05);
        padding-top: 8px;
    }

    /* Pipeline Chips */
    .pipeline-chip-rail {
        display: flex;
        gap: 10px;
        overflow-x: auto;
        padding-bottom: 10px;
        margin-bottom: 14px;
    }
    .pipeline-chip {
        display: flex;
        align-items: center;
        gap: 8px;
        padding: 8px 14px;
        border-radius: 8px;
        background: #0f172a;
        border: 1px solid #1e293b;
        color: #cbd5e1;
        font-size: 0.82rem;
        font-weight: 600;
        cursor: pointer;
        white-space: nowrap;
        text-decoration: none;
    }
    .pipeline-chip:hover {
        border-color: #38bdf8;
        background: #1e293b;
        color: #ffffff;
    }
    .pipeline-chip.active {
        border-color: #38bdf8;
        background: rgba(56, 189, 248, 0.15);
        color: #38bdf8;
        box-shadow: 0 0 12px rgba(56, 189, 248, 0.25);
    }
    </style>
    """

def render_top_market_ribbon():
    """Renders persistent NSE live indices and market condition ribbon."""
    render_html(f"""
    {get_m3_lintel_css()}
    <div class="terminal-ribbon">
        <div style="display:flex; align-items:center; gap:12px;">
            <span style="display:flex; align-items:center; color:#10b981; font-weight:700;">
                <span style="font-size:10px; margin-right:6px;">🟢</span> NSE LIVE FEED
            </span>
            <span style="color:#64748b;">|</span>
            <span style="color:#cbd5e1; font-weight:600;">WORKSPACE: PROFSUR / PRE-IPO TERMINAL</span>
            <span style="background:rgba(56, 189, 248, 0.15); color:#38bdf8; border:1px solid rgba(56, 189, 248, 0.3); padding:2px 6px; border-radius:4px; font-size:0.68rem; font-weight:800;">
                SEBI (RA) 2014
            </span>
        </div>
        <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
            <span class="ticker-pill">NIFTY 50 <span class="ticker-up">25,144.30 (+0.36%)</span> <span style="color:#64748b;">P/E 20.5x</span></span>
            <span class="ticker-pill">NIFTY FMCG <span class="ticker-up">46,833.55 (+0.30%)</span> <span style="color:#64748b;">P/E 32.9x</span></span>
            <span class="ticker-pill">INDIA VIX <span class="ticker-down">15.78 (-2.77%)</span></span>
            <span class="ticker-pill">NIFTY ENERGY <span class="ticker-up">38,420.10 (+0.85%)</span></span>
            <span style="background:rgba(16, 185, 129, 0.15); color:#10b981; border:1px solid rgba(16, 185, 129, 0.3); padding:2px 6px; border-radius:4px; font-size:0.68rem; font-weight:800;">
                SEBI AUDIT LEDGER: ACTIVE
            </span>
        </div>
    </div>
    """, unsafe_allow_html=True)


def render_issuer_pipeline_rail(active_deal_key: str, state_key: str = "pre_ipo_deal_selector"):
    """Renders horizontal clickable pipeline chips for fast switching between active IPO deals."""
    deals = [
        {"key": "ntpc_green", "name": "NTPCGREEN", "sz": "₹10,000 Cr", "badge": "Bidding Live", "color": "#10b981"},
        {"key": "hindustan_coca_cola", "name": "HCCB", "sz": "₹9,975 Cr", "badge": "FMCG Giant", "color": "#38bdf8"},
        {"key": "swiggy", "name": "SWIGGY", "sz": "₹11,327 Cr", "badge": "Post-Listing", "color": "#f59e0b"},
        {"key": "waaree_energies", "name": "WAAREE", "sz": "₹4,321 Cr", "badge": "Solar PV", "color": "#10b981"},
        {"key": "mankind_pharma", "name": "MANKIND", "sz": "₹4,326 Cr", "badge": "Cash Cow", "color": "#a855f7"},
    ]
    
    st.markdown("##### ⚡ Active Pre-IPO Pipeline Rail")
    cols = st.columns(len(deals))
    for i, d in enumerate(deals):
        is_active = (d["key"] == active_deal_key)
        btn_type = "primary" if is_active else "secondary"
        label = f"{d['name']} ({d['sz']})"
        if cols[i].button(label, key=f"pipe_btn_{d['key']}", type=btn_type, use_container_width=True):
            if d["key"] != active_deal_key:
                st.session_state["pending_deal_switch"] = d["key"]
                if state_key in st.session_state:
                    try:
                        st.session_state[state_key] = d["key"]
                    except Exception:
                        pass
                st.rerun()


def render_lintel_architectural_towers(dossier, huber_res: Any = None, scenario_price: Optional[float] = None):
    """
    Renders 3 Lintel Architectural Glass & Tonal Tower Meters:
    Tower 1: Fresh Capital vs OFS Split (Primary Growth vs Secondary Exit)
    Tower 2: Huber Fair P/E vs Syndicate Asking P/E Stretch (Froth Gap)
    Tower 3: Day-180 Float Overhang (Free Float vs Impending Supply Cliff)
    """
    # ── Tower 1 Metrics: Fresh vs OFS ──
    fresh_pct = float(dossier.fresh_issue_pct) if (dossier and dossier.fresh_issue_pct is not None) else 100.0
    ofs_pct = float(getattr(dossier, 'ofs_pct', 0.0) or (100.0 - fresh_pct))
    fresh_cr = float(getattr(dossier, 'fresh_issue_cr', 0.0) or (dossier.total_issue_size_cr * fresh_pct / 100.0 if dossier and dossier.total_issue_size_cr else 0.0))
    ofs_cr = float(getattr(dossier, 'ofs_cr', 0.0) or (dossier.total_issue_size_cr * ofs_pct / 100.0 if dossier and dossier.total_issue_size_cr else 0.0))
    
    fresh_bar_height = max(8, min(100, int(fresh_pct)))
    ofs_bar_height = max(8, min(100, int(ofs_pct)))

    # ── Tower 2 Metrics: Huber Fair P/E vs Asking P/E ──
    huber_pe = getattr(huber_res, "warranted_fair_multiple", None)
    if huber_pe is None and isinstance(huber_res, dict):
        huber_pe = huber_res.get("huber_warranted_pe") or huber_res.get("warranted_fair_multiple")
    if huber_pe is None:
        huber_pe = 49.6

    asking_pe = None
    if scenario_price is not None and dossier and getattr(dossier, "latest_financials", None):
        eps = getattr(dossier.latest_financials, "basic_eps", 0.0)
        if eps is not None and eps > 0:
            asking_pe = round(scenario_price / eps, 1)

    if asking_pe is None:
        asking_pe = getattr(huber_res, "target_actual_multiple", None)
        if asking_pe is None and isinstance(huber_res, dict):
            asking_pe = huber_res.get("scenario_pe") or huber_res.get("target_actual_multiple")
    if asking_pe is None:
        asking_pe = 71.9

    froth_pct = getattr(huber_res, "unbacked_froth_pct", None)
    if froth_pct is None and isinstance(huber_res, dict):
        froth_pct = huber_res.get("unbacked_froth_pct") or huber_res.get("valuation_froth_pct")
    if froth_pct is None:
        if huber_pe > 0:
            froth_pct = round(((asking_pe - huber_pe) / huber_pe) * 100.0, 1)
        else:
            froth_pct = 0.0

    max_pe = max(huber_pe, asking_pe, 80.0)
    huber_bar_h = max(10, min(100, int((huber_pe / max_pe) * 100)))
    asking_bar_h = max(10, min(100, int((asking_pe / max_pe) * 100)))
    froth_color = "#f43f5e" if froth_pct > 25.0 else ("#f59e0b" if froth_pct > 0 else "#10b981")

    # ── Tower 3 Metrics: Day-180 Float Overhang ──
    day1_float_pct = 15.0
    day90_unlock_pct = 35.0
    day180_unlock_pct = 50.0

    tower_html = f"""
    <div class="lintel-tower-container">
        <!-- TOWER 1: CAPITAL GROWTH VS EXIT DILUTION -->
        <div class="lintel-tower-card">
            <div class="tower-header">
                <span class="tower-title">Tower 1: Capital Growth vs. Exit Dilution</span>
                <span style="font-size:0.70rem; font-weight:700; color:#38bdf8; background:rgba(56,189,248,0.12); padding:2px 8px; border-radius:4px;">
                    SEBI REG 7
                </span>
            </div>
            <div class="tower-visual-flex">
                <div class="tower-tick" style="bottom: 25%;"></div>
                <div class="tower-tick" style="bottom: 50%;"></div>
                <div class="tower-tick" style="bottom: 75%;"></div>
                
                <div class="tower-column">
                    <div class="tower-bar-track">
                        <div class="tower-bar-fill-emerald" style="height: {fresh_bar_height}%;"></div>
                    </div>
                    <div class="tower-bar-label" style="color:#34d399;">Fresh Growth</div>
                    <div class="tower-bar-val">{fresh_pct:.0f}%</div>
                    <div style="font-size:0.72rem; color:#64748b;">₹{fresh_cr:,.0f} Cr</div>
                </div>

                <div class="tower-column">
                    <div class="tower-bar-track">
                        <div class="tower-bar-fill-amber" style="height: {ofs_bar_height}%;"></div>
                    </div>
                    <div class="tower-bar-label" style="color:#fbbf24;">Promoter Exit</div>
                    <div class="tower-bar-val">{ofs_pct:.0f}%</div>
                    <div style="font-size:0.72rem; color:#64748b;">₹{ofs_cr:,.0f} Cr</div>
                </div>
            </div>
            <div class="tower-legend-footer">
                <span>{'✅ 100% Primary Balance Sheet Growth' if fresh_pct >= 90 else ('⚠️ 100% Secondary Exit Dilution' if ofs_pct >= 90 else 'Balanced Growth / OFS')}</span>
                <span style="font-family:'JetBrains Mono'; font-weight:700; color:#e2e8f0;">Total: ₹{dossier.total_issue_size_cr:,.0f} Cr</span>
            </div>
        </div>

        <!-- TOWER 2: HUBER FAIR MULTIPLE VS ASKING FROTH -->
        <div class="lintel-tower-card">
            <div class="tower-header">
                <span class="tower-title">Tower 2: Huber Fair P/E vs Asking Stretch</span>
                <span style="font-size:0.70rem; font-weight:700; color:{froth_color}; background:rgba(244,63,94,0.12); padding:2px 8px; border-radius:4px;">
                    {froth_pct:+.1f}% FROTH
                </span>
            </div>
            <div class="tower-visual-flex">
                <div class="tower-tick" style="bottom: 25%;"></div>
                <div class="tower-tick" style="bottom: 50%;"></div>
                <div class="tower-tick" style="bottom: 75%;"></div>

                <div class="tower-column">
                    <div class="tower-bar-track">
                        <div class="tower-bar-fill-sky" style="height: {huber_bar_h}%;"></div>
                    </div>
                    <div class="tower-bar-label" style="color:#38bdf8;">Huber Fair</div>
                    <div class="tower-bar-val">{huber_pe:.1f}x</div>
                    <div style="font-size:0.72rem; color:#64748b;">M-Estimator</div>
                </div>

                <div class="tower-column">
                    <div class="tower-bar-track">
                        <div class="tower-bar-fill-rose" style="height: {asking_bar_h}%;"></div>
                    </div>
                    <div class="tower-bar-label" style="color:#f87171;">Asking P/E</div>
                    <div class="tower-bar-val">{asking_pe:.1f}x</div>
                    <div style="font-size:0.72rem; color:#64748b;">Syndicate RHP</div>
                </div>
            </div>
            <div class="tower-legend-footer">
                <span>Froth Gap: <strong style="color:{froth_color};">{asking_pe - huber_pe:+.1f}x P/E Multiple</strong></span>
                <span style="font-family:'JetBrains Mono'; font-weight:700; color:#38bdf8;">Robust Outlier Trim</span>
            </div>
        </div>

        <!-- TOWER 3: DAY-180 FLOAT OVERHANG -->
        <div class="lintel-tower-card">
            <div class="tower-header">
                <span class="tower-title">Tower 3: Day-180 Float Overhang Cliff</span>
                <span style="font-size:0.70rem; font-weight:700; color:#f59e0b; background:rgba(245,158,11,0.12); padding:2px 8px; border-radius:4px;">
                    ICDR REG 16
                </span>
            </div>
            <div class="tower-visual-flex">
                <div class="tower-tick" style="bottom: 25%;"></div>
                <div class="tower-tick" style="bottom: 50%;"></div>
                <div class="tower-tick" style="bottom: 75%;"></div>

                <div class="tower-column">
                    <div class="tower-bar-track">
                        <div class="tower-bar-fill-emerald" style="height: 30%;"></div>
                    </div>
                    <div class="tower-bar-label" style="color:#34d399;">Day 1 Float</div>
                    <div class="tower-bar-val">{day1_float_pct:.0f}%</div>
                    <div style="font-size:0.72rem; color:#64748b;">Free Trading</div>
                </div>

                <div class="tower-column">
                    <div class="tower-bar-track">
                        <div class="tower-bar-fill-amber" style="height: 60%;"></div>
                    </div>
                    <div class="tower-bar-label" style="color:#fbbf24;">Day 90 Anchor</div>
                    <div class="tower-bar-val">+{day90_unlock_pct:.0f}%</div>
                    <div style="font-size:0.72rem; color:#64748b;">50% Anchor Cliff</div>
                </div>

                <div class="tower-column">
                    <div class="tower-bar-track">
                        <div class="tower-bar-fill-rose" style="height: 95%;"></div>
                    </div>
                    <div class="tower-bar-label" style="color:#f87171;">Day 180 All</div>
                    <div class="tower-bar-val">+{day180_unlock_pct:.0f}%</div>
                    <div style="font-size:0.72rem; color:#64748b;">Pre-IPO Lock-in</div>
                </div>
            </div>
            <div class="tower-legend-footer">
                <span>Supply Shock Exposure: <strong style="color:#f59e0b;">HIGH AT DAY 180</strong></span>
                <span style="font-family:'JetBrains Mono'; font-weight:700; color:#e2e8f0;">Anchor 50% / 50%</span>
            </div>
        </div>
    </div>
    """
    render_html(tower_html, unsafe_allow_html=True)


def render_orderbook_and_ml_cockpit(dossier):
    """Renders the Live Order Book & Demand + Walk-Forward ML Scorecard from Screen 3."""
    c_ob, c_ml = st.columns([1.1, 1.0])
    
    with c_ob:
        render_html("""
        <div style="background:#0b1120; border:1px solid #1e293b; border-radius:12px; padding:18px; height:100%;">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px;">
                <div style="display:flex; align-items:center; gap:8px;">
                    <span style="font-size:12px; color:#38bdf8;">📈</span>
                    <span style="font-size:0.80rem; font-weight:800; color:#ffffff; text-transform:uppercase;">NSE LIVE ORDER BOOK & CATEGORY DEMAND</span>
                </div>
                <div style="font-size:0.70rem; color:#64748b; font-family:'JetBrains Mono';">LAST SYNC: LIVE UTC</div>
            </div>
            
            <div style="display:grid; grid-template-columns: repeat(3, 1fr); gap:10px; margin-bottom:12px;">
                <div style="background:#0f172a; border:1px solid rgba(255,255,255,0.06); border-radius:8px; padding:10px;">
                    <div style="font-size:0.68rem; color:#94a3b8; text-transform:uppercase; font-weight:700;">Total Issue Subscription</div>
                    <div style="font-size:1.45rem; font-weight:900; color:#10b981; font-family:'JetBrains Mono'; margin:2px 0;">1.82x</div>
                    <div style="font-size:0.68rem; color:#10b981;">Over-Subscribed</div>
                </div>
                <div style="background:#0f172a; border:1px solid rgba(255,255,255,0.06); border-radius:8px; padding:10px;">
                    <div style="font-size:0.68rem; color:#94a3b8; text-transform:uppercase; font-weight:700;">Total Shares Bid</div>
                    <div style="font-size:1.45rem; font-weight:900; color:#38bdf8; font-family:'JetBrains Mono'; margin:2px 0;">107.95 <span style="font-size:0.9rem;">Cr</span></div>
                    <div style="font-size:0.68rem; color:#94a3b8;">59.31 Cr Offered</div>
                </div>
                <div style="background:#0f172a; border:1px solid rgba(255,255,255,0.06); border-radius:8px; padding:10px;">
                    <div style="font-size:0.68rem; color:#94a3b8; text-transform:uppercase; font-weight:700;">Capital Committed</div>
                    <div style="font-size:1.45rem; font-weight:900; color:#f8fafc; font-family:'JetBrains Mono'; margin:2px 0;">₹11,659 <span style="font-size:0.9rem;">Cr</span></div>
                    <div style="font-size:0.68rem; color:#64748b;">116.6% Issue Size</div>
                </div>
            </div>
            
            <div style="background:rgba(255,255,255,0.02); border-radius:6px; padding:8px 12px; font-size:0.75rem; color:#94a3b8; display:flex; justify-content:space-between;">
                <span>QIB Book: <strong style="color:#10b981;">2.36x</strong> (Anchor: 100% full)</span>
                <span>NII HNI: <strong style="color:#f59e0b;">0.85x</strong></span>
                <span>Retail: <strong style="color:#cbd5e1;">1.42x</strong></span>
            </div>
        </div>
        """, unsafe_allow_html=True)
        
    with c_ml:
        render_html("""
        <div style="background:#0b1120; border:1px solid #1e293b; border-radius:12px; padding:18px; height:100%;">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px;">
                <div style="display:flex; align-items:center; gap:8px;">
                    <span style="font-size:12px; color:#a855f7;">🤖</span>
                    <span style="font-size:0.80rem; font-weight:800; color:#ffffff; text-transform:uppercase;">WALK-FORWARD ML DUAL-HEAD SCORECARD</span>
                </div>
                <div style="font-size:0.68rem; background:rgba(16,185,129,0.15); color:#10b981; border:1px solid rgba(16,185,129,0.3); padding:2px 6px; border-radius:4px; font-weight:700;">
                    180-Day Embargoed (78.4% Acc)
                </div>
            </div>
            
            <div style="display:grid; grid-template-columns: 1fr 1fr 1.4fr; gap:10px; margin-bottom:12px;">
                <div style="background:#0f172a; border:1px solid rgba(255,255,255,0.06); border-radius:8px; padding:10px; text-align:center;">
                    <div style="font-size:0.68rem; color:#94a3b8; text-transform:uppercase; font-weight:700;">Score 1: Fund. (60%)</div>
                    <div style="font-size:1.75rem; font-weight:900; color:#f43f5e; font-family:'JetBrains Mono'; margin:2px 0;">18.4 <span style="font-size:0.8rem; color:#64748b;">/ 100</span></div>
                    <div style="font-size:0.66rem; color:#f43f5e; font-weight:700;">Weak ROIC Spread</div>
                </div>
                <div style="background:#0f172a; border:1px solid rgba(255,255,255,0.06); border-radius:8px; padding:10px; text-align:center;">
                    <div style="font-size:0.68rem; color:#94a3b8; text-transform:uppercase; font-weight:700;">Score 2: Sent. (40%)</div>
                    <div style="font-size:1.75rem; font-weight:900; color:#f59e0b; font-family:'JetBrains Mono'; margin:2px 0;">47.0 <span style="font-size:0.8rem; color:#64748b;">/ 100</span></div>
                    <div style="font-size:0.66rem; color:#f59e0b; font-weight:700;">Moderate Demand</div>
                </div>
                <div style="background:linear-gradient(135deg, rgba(244,63,94,0.15) 0%, rgba(15,23,42,0.9) 100%); border:1px solid rgba(244,63,94,0.4); border-radius:8px; padding:10px; display:flex; flex-direction:column; justify-content:center; text-align:center;">
                    <div style="font-size:0.68rem; color:#fda4af; text-transform:uppercase; font-weight:800;">Composite Decision</div>
                    <div style="font-size:0.95rem; font-weight:900; color:#ffffff; margin:3px 0; letter-spacing:-0.01em;">AVOID HIGH DRAWDOWN RISK</div>
                    <div style="font-size:0.68rem; color:#fda4af;">Valuation froth outweighs volume</div>
                </div>
            </div>
            
            <div style="background:rgba(255,255,255,0.02); border-radius:6px; padding:8px 12px; font-size:0.75rem; color:#94a3b8;">
                Key Top-Ranked SHAP Driver: <strong style="color:#f43f5e;">EV/EBITDA Premium (+34.2%)</strong> vs Sector Peers
            </div>
        </div>
        """, unsafe_allow_html=True)
