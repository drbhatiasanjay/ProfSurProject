"""
Service layer for Remaining React 19 Studios (0, 15, 17, 18):
- Studio 0: Overview metadata & panel KPIs
- Studio 15: Interaction Effects & Moderation (Cross-Term & Stage Moderation OLS)
- Studio 17: Board Deck Studio (13-Topic Analytical Deck & Debt Strategy Board Deck + PPTX)
- Studio 18: Company Navigator (Ego Graph, Peer Cluster, Stage Map, Timeline + Node Detail)
"""

from __future__ import annotations

import json
import math
from typing import Any, Dict, List, Optional, Tuple

import networkx as nx
import numpy as np
import pandas as pd
import plotly.graph_objects as go

import db
import graph_builder as gb
from models import board_export as be
from models import debt_board as dbd
from models import interaction as mi
from models import pptx_generator as pg


# ── Helpers ──────────────────────────────────────────────────────────────────

def _safe_float(val: Any) -> Optional[float]:
    if val is None:
        return None
    try:
        f = float(val)
        return None if (math.isnan(f) or math.isinf(f)) else f
    except (TypeError, ValueError):
        return None


def _df_to_records(df: Optional[pd.DataFrame]) -> List[Dict[str, Any]]:
    if df is None or df.empty:
        return []
    out = df.copy()
    for col in out.columns:
        if pd.api.types.is_float_dtype(out[col]):
            out[col] = out[col].apply(lambda v: None if pd.isna(v) else round(float(v), 4))
    return json.loads(out.to_json(orient="records", date_format="iso"))


def _fig_to_dict(fig: Optional[go.Figure]) -> Optional[Dict[str, Any]]:
    if fig is None:
        return None
    return json.loads(fig.to_json())


def _load_filtered_panel(
    panel_mode: str = "thesis",
    year_min: int = 2001,
    year_max: int = 2025,
) -> pd.DataFrame:
    mode = "thesis" if "thesis" in (panel_mode or "").lower() else "full"
    filters = (
        ("dataset_mode", mode),
        ("year_min", int(year_min)),
        ("year_max", int(year_max)),
    )
    df = db.get_panel_data(filters)
    if df is None or df.empty:
        df = db.get_panel_data((("dataset_mode", "thesis"),))
    return df


def _attach_company_names(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty or "company_name" in df.columns:
        return df
    comp_df = db.get_companies()
    if comp_df is not None and not comp_df.empty and "company_code" in comp_df.columns:
        name_col = "company_name" if "company_name" in comp_df.columns else ("name" if "name" in comp_df.columns else None)
        if name_col is not None:
            mapping = comp_df.set_index("company_code")[name_col].to_dict()
            out = df.copy()
            out["company_name"] = out["company_code"].map(mapping).fillna(out["company_code"].astype(str))
            return out
    return df


def _resolve_company_bundle(company_code: str) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, Any], pd.DataFrame, pd.DataFrame]:
    full_panel = db.get_panel_data((("dataset_mode", "full"),))
    if full_panel is None or full_panel.empty:
        full_panel = db.get_panel_data((("dataset_mode", "thesis"),))
    full_panel = _attach_company_names(full_panel)
    code_str = str(company_code).strip()
    company_df = full_panel[full_panel["company_code"].astype(str) == code_str].sort_values("year").copy()
    if company_df.empty:
        first_code = str(full_panel["company_code"].iloc[0])
        company_df = full_panel[full_panel["company_code"].astype(str) == first_code].sort_values("year").copy()
        code_str = first_code

    code_int = int(code_str) if code_str.isdigit() else code_str
    detail = db.get_company_detail(code_int)
    info = dict(detail) if isinstance(detail, dict) else {}
    info.setdefault("code", code_str)
    info.setdefault("company_code", code_str)
    if "company_name" not in info or info["company_name"] is None:
        info["company_name"] = str(company_df["company_name"].iloc[-1]) if "company_name" in company_df.columns else code_str
    if "name" not in info or info["name"] is None:
        info["name"] = info["company_name"]
    if "industry" not in info or info["industry"] is None:
        info["industry"] = str(company_df["industry_group"].iloc[-1]) if "industry_group" in company_df.columns else "Manufacturing"
    info["current_stage"] = str(company_df["life_stage"].iloc[-1]) if "life_stage" in company_df.columns else "Maturity"

    peers_df = db.get_company_peers(code_int, full_panel) if isinstance(code_int, int) else pd.DataFrame()
    if peers_df is None or peers_df.empty:
        ind = info.get("industry")
        peers_df = full_panel[
            (full_panel["industry_group"] == ind) & (full_panel["company_code"].astype(str) != code_str)
        ].copy()

    stage_summary = (
        full_panel.groupby("life_stage", as_index=False)
        .agg(
            n_obs=("leverage", "count"),
            mean_leverage=("leverage", "mean"),
            median_leverage=("leverage", "median"),
            mean_profitability=("profitability", "mean"),
            mean_tangibility=("tangibility", "mean"),
        )
        if "life_stage" in full_panel.columns
        else pd.DataFrame()
    )
    return full_panel, company_df, info, peers_df, stage_summary


# ── Studio 0: Overview Parity ────────────────────────────────────────────────

def get_overview_context_service(
    panel: str = "bf2001-25_Sept26",
    year_min: int = 2001,
    year_max: int = 2025,
    life_stage: str = "All",
) -> Dict[str, Any]:
    mode = "thesis" if "thesis" in (panel or "").lower() else "full"
    filters: List[Tuple[str, Any]] = [
        ("dataset_mode", mode),
        ("year_min", int(year_min)),
        ("year_max", int(year_max)),
    ]
    if life_stage and life_stage != "All":
        filters.append(("life_stages", (life_stage,)))
    df = db.get_panel_data(tuple(filters))
    n_obs = int(len(df)) if df is not None else 0
    n_firms = int(df["company_code"].nunique()) if df is not None and not df.empty else 0
    min_yr = int(df["year"].min()) if df is not None and not df.empty else year_min
    max_yr = int(df["year"].max()) if df is not None and not df.empty else year_max
    return {
        "n_obs": n_obs,
        "n_firms": n_firms,
        "year_min": min_yr,
        "year_max": max_yr,
        "active_vintage": panel.upper() if panel else "BF2001_25_SEPT26",
    }


# ── Studio 15: Interaction Effects & Moderation ──────────────────────────────

def get_cross_term_service(
    panel_mode: str = "thesis",
    center: bool = True,
    year_min: int = 2001,
    year_max: int = 2025,
) -> Dict[str, Any]:
    df = _load_filtered_panel(panel_mode, year_min, year_max)
    res = mi.run_cross_term_ols(df, center=center)
    slopes_df = mi.simple_slopes(res, n_points=60)

    # Build Simple Slopes Plotly Figure
    fig = go.Figure()
    palette = {
        "-1 SD": ("#38BDF8", "rgba(56, 189, 248, 0.12)"),
        "Mean": ("#A855F7", "rgba(168, 85, 247, 0.12)"),
        "+1 SD": ("#10B981", "rgba(16, 185, 129, 0.12)"),
    }
    if slopes_df is not None and not slopes_df.empty:
        level_col = "tang_level" if "tang_level" in slopes_df.columns else "level"
        x_col = "profitability" if "profitability" in slopes_df.columns else slopes_df.columns[0]
        y_col = "predicted_leverage" if "predicted_leverage" in slopes_df.columns else ("pred_leverage" if "pred_leverage" in slopes_df.columns else slopes_df.columns[-1])
        for lvl, grp in slopes_df.groupby(level_col, sort=False):
            grp = grp.sort_values(x_col)
            line_color, fill_color = palette.get(str(lvl), ("#38BDF8", "rgba(56,189,248,0.12)"))
            if "ci_upper" in grp.columns and "ci_lower" in grp.columns:
                fig.add_trace(
                    go.Scatter(
                        x=list(grp[x_col]) + list(grp[x_col])[::-1],
                        y=list(grp["ci_upper"]) + list(grp["ci_lower"])[::-1],
                        fill="toself",
                        fillcolor=fill_color,
                        line=dict(color="rgba(255,255,255,0)"),
                        showlegend=False,
                        hoverinfo="skip",
                    )
                )
            fig.add_trace(
                go.Scatter(
                    x=grp[x_col],
                    y=grp[y_col],
                    mode="lines",
                    name=f"Tangibility: {lvl}",
                    line=dict(color=line_color, width=2.8),
                )
            )
    fig.update_layout(
        title="Simple Slopes: Profitability × Tangibility on Leverage (95% CI)",
        xaxis_title="Profitability (ROA)",
        yaxis_title="Predicted Leverage (Total Debt / Total Assets)",
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(15,23,42,0.5)",
        margin=dict(l=50, r=20, t=50, b=50),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )

    coef_df = res["coef_table"].copy()
    coef_df = coef_df.rename(
        columns={
            "Variable": "term",
            "Coefficient": "coef",
            "Std Error": "se",
            "t-stat": "t_stat",
            "p-value": "p_value",
            "CI Lower": "ci_lower",
            "CI Upper": "ci_upper",
        }
    )
    if "stars" not in coef_df.columns and "p_value" in coef_df.columns:
        coef_df["stars"] = coef_df["p_value"].apply(
            lambda p: "***" if p < 0.01 else ("**" if p < 0.05 else ("*" if p < 0.1 else ""))
        )
    inter_row = coef_df[coef_df["term"].astype(str).str.contains("prof_x_tang|×|:", case=False, regex=True)]
    inter_coef = _safe_float(inter_row["coef"].iloc[0]) if not inter_row.empty else None
    inter_pval = _safe_float(inter_row["p_value"].iloc[0]) if not inter_row.empty else None

    r2 = _safe_float(res.get("r_squared"))
    adj_r2 = _safe_float(res.get("adj_r_squared"))
    f_stat = _safe_float(res.get("f_stat"))
    f_pval = _safe_float(res.get("f_pvalue"))
    n_obs = int(res.get("n_obs", 0))
    n_firms = int(res.get("n_firms", 0))

    sig_txt = "statistically significant" if (inter_pval is not None and inter_pval < 0.05) else "not statistically significant at the 5% level"
    b_str = f"{inter_coef:.4f}" if inter_coef is not None else "N/A"
    p_str = f"{inter_pval:.4f}" if inter_pval is not None else "N/A"
    apa_citation = (
        f"An HC1-robust OLS moderation model (N = {n_obs:,} firm-years across {n_firms} enterprises; "
        f"R² = {r2:.3f}, F = {f_stat:.2f}, p = {f_pval:.4f}) tested whether asset tangibility moderates the "
        f"profitability–leverage relationship. The Profitability × Tangibility interaction term (β = {b_str}, "
        f"p = {p_str}) was {sig_txt}, indicating that collateralizable assets {'buffer' if (inter_coef or 0) > 0 else 'amplify'} "
        f"pecking-order debt reduction among profitable firms."
    )
    latex_snippet = (
        "\\begin{equation}\n"
        "\\text{Leverage}_{it} = \\beta_0 + \\beta_1 \\text{Profitability}_{it} + \\beta_2 \\text{Tangibility}_{it} "
        "+ \\beta_3 (\\text{Profitability}_{it} \\times \\text{Tangibility}_{it}) + \\mathbf{X}'_{it}\\gamma + \\varepsilon_{it}\n"
        "\\end{equation}"
    )

    insights = [
        f"Interaction term β₃ = {b_str} (p = {p_str}) across N = {n_obs:,} observations ({n_firms} firms).",
        f"Model explains {(r2 or 0) * 100:.1f}% of leverage variance (Adj. R² = {(adj_r2 or 0) * 100:.1f}%).",
        "Simple slopes at -1 SD, Mean, and +1 SD of Tangibility illustrate how collateral capacity shifts the slope of retained earnings.",
    ]
    actions = [
        "High-tangibility firms can sustain higher target debt ratios even during high-profitability cycles without triggering distress discounts.",
        "Asset-light firms should prioritize internal cash-flow retention (Pecking Order) as profitability rises.",
    ]

    return {
        "kpis": {
            "n_obs": n_obs,
            "n_firms": n_firms,
            "r_squared": r2,
            "adj_r_squared": adj_r2,
            "f_stat": f_stat,
            "f_pvalue": f_pval,
            "interaction_coef": inter_coef,
            "interaction_pval": inter_pval,
        },
        "coefficients": _df_to_records(coef_df),
        "simple_slopes_fig": _fig_to_dict(fig),
        "apa_citation": apa_citation,
        "latex_snippet": latex_snippet,
        "interpretation": {"insights": insights, "actions": actions},
    }


def get_stage_moderation_service(
    panel_mode: str = "thesis",
    reference_stage: str = "Maturity",
    center: bool = True,
    year_min: int = 2001,
    year_max: int = 2025,
) -> Dict[str, Any]:
    df = _load_filtered_panel(panel_mode, year_min, year_max)
    res = mi.run_stage_moderation_ols(df, reference_stage=reference_stage, center=center)
    marg_df = res["marginal_df"].copy()

    # Build RdYlGn Annotated Heatmap
    stage_col = "stage" if "stage" in marg_df.columns else "life_stage"
    sig_col = "sig" if "sig" in marg_df.columns else "stars"
    stages = list(marg_df[stage_col].unique()) if stage_col in marg_df.columns else []
    variables = list(marg_df["variable"].unique()) if "variable" in marg_df.columns else []
    z_mat = []
    text_mat = []
    for var in variables:
        row_z = []
        row_t = []
        for stg in stages:
            sub = marg_df[(marg_df["variable"] == var) & (marg_df[stage_col] == stg)]
            if sub.empty:
                row_z.append(0.0)
                row_t.append("—")
            else:
                val = _safe_float(sub["marginal_effect"].iloc[0])
                stars = str(sub[sig_col].iloc[0]) if sig_col in sub.columns else ""
                row_z.append(val if val is not None else 0.0)
                row_t.append(f"{val:.3f}{stars}" if val is not None else "—")
        z_mat.append(row_z)
        text_mat.append(row_t)

    heatmap_fig = go.Figure(
        data=go.Heatmap(
            z=z_mat,
            x=stages,
            y=variables,
            text=text_mat,
            texttemplate="%{text}",
            colorscale="RdYlGn",
            zmid=0.0,
            colorbar=dict(title="Marginal Slope"),
        )
    )
    heatmap_fig.update_layout(
        title=f"Stage-Specific Marginal Effects (Reference Stage: {reference_stage})",
        xaxis_title="Dickinson Life Stage",
        yaxis_title="Capital Structure Determinant",
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(15,23,42,0.5)",
        margin=dict(l=90, r=20, t=50, b=50),
    )

    # Pre-build per-variable error-bar charts for instant client switching
    error_bar_by_var: Dict[str, Any] = {}
    for var in variables:
        sub = marg_df[marg_df["variable"] == var].copy()
        err_vals = [1.96 * (_safe_float(s) or 0.0) for s in sub["se"]] if "se" in sub.columns else [0.0] * len(sub)
        eb_fig = go.Figure(
            data=go.Bar(
                x=sub[stage_col],
                y=sub["marginal_effect"],
                error_y=dict(type="data", array=err_vals, visible=True, color="#E2E8F0"),
                marker_color=["#10B981" if (v or 0) >= 0 else "#F43F5E" for v in sub["marginal_effect"]],
            )
        )
        eb_fig.add_hline(y=0, line_dash="dash", line_color="#94A3B8")
        eb_fig.update_layout(
            title=f"Marginal Effect of {var} Across Life Stages (±1.96 SE)",
            xaxis_title="Dickinson Life Stage",
            yaxis_title="Marginal Effect on Leverage",
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(15,23,42,0.5)",
            margin=dict(l=50, r=20, t=50, b=50),
        )
        error_bar_by_var[str(var)] = _fig_to_dict(eb_fig)

    r2 = _safe_float(res.get("r_squared"))
    adj_r2 = _safe_float(res.get("adj_r_squared"))
    f_stat = _safe_float(res.get("f_stat"))
    f_pval = _safe_float(res.get("f_pvalue"))
    n_obs = int(res.get("n_obs", 0))
    n_firms = int(res.get("n_firms", 0))

    insights = [
        f"Stage moderation model estimated on N = {n_obs:,} firm-years ({n_firms} enterprises) with {reference_stage} as base stage.",
        f"Model R² = {(r2 or 0) * 100:.1f}% (Adj. R² = {(adj_r2 or 0) * 100:.1f}%, F = {(f_stat or 0):.2f}).",
        "Delta-method marginal slopes reveal heterogeneous sensitivity of leverage to profitability, tangibility, and size across Dickinson stages.",
    ]
    actions = [
        "Benchmark capital structure policies against stage-specific marginal slopes rather than pooled cross-sectional averages.",
        "Monitor transitions from Growth to Maturity where tangibility collateral effects typically strengthen.",
    ]

    return {
        "kpis": {
            "n_obs": n_obs,
            "n_firms": n_firms,
            "r_squared": r2,
            "adj_r_squared": adj_r2,
            "f_stat": f_stat,
            "f_pvalue": f_pval,
            "reference_stage": reference_stage,
        },
        "coefficients": _df_to_records(res["coef_table"]),
        "marginal_effects": _df_to_records(marg_df),
        "heatmap_fig": _fig_to_dict(heatmap_fig),
        "variables": [str(v) for v in variables],
        "error_bar_by_var": error_bar_by_var,
        "interpretation": {"insights": insights, "actions": actions},
    }


# ── Studio 17: Board Deck Generator ──────────────────────────────────────────

def get_board_companies_service(panel_mode: str = "full") -> List[Dict[str, Any]]:
    df = _attach_company_names(_load_filtered_panel(panel_mode, 2001, 2025))
    if df is None or df.empty:
        return []
    latest = df.sort_values("year").groupby("company_code", as_index=False).last()
    counts = df.groupby("company_code")["year"].count().to_dict()
    rows = []
    for _, r in latest.iterrows():
        code = str(r["company_code"])
        rows.append(
            {
                "company_code": code,
                "company_name": str(r.get("company_name") or code),
                "industry": str(r.get("industry_group") or "Manufacturing"),
                "current_stage": str(r.get("life_stage") or "Maturity"),
                "years_count": int(counts.get(r["company_code"], 0)),
            }
        )
    rows.sort(key=lambda x: x["company_name"])
    return rows


def get_analytical_preview_service(
    company_code: str,
    selected_topics: Optional[List[int]] = None,
    include_ai: bool = False,
) -> Dict[str, Any]:
    full_panel, company_df, info, peers_df, stage_summary = _resolve_company_bundle(company_code)
    topics = selected_topics if selected_topics is not None else list(be.TOPIC_LABELS.keys())

    # Executive KPIs + 5-yr sparklines
    recent5 = company_df.tail(5)
    latest_row = company_df.iloc[-1]
    lev = _safe_float(latest_row.get("leverage"))
    prof = _safe_float(latest_row.get("profitability"))
    tang = _safe_float(latest_row.get("tangibility"))

    kpis = {
        "company_name": info["company_name"],
        "company_code": info["code"],
        "industry": info["industry"],
        "current_stage": info["current_stage"],
        "latest_year": int(latest_row["year"]) if "year" in latest_row else 2025,
        "leverage": lev,
        "profitability": prof,
        "tangibility": tang,
        "sparkline_years": [int(y) for y in recent5["year"].tolist()] if "year" in recent5.columns else [],
        "sparkline_leverage": [_safe_float(v) for v in recent5["leverage"].tolist()] if "leverage" in recent5.columns else [],
        "sparkline_profitability": [_safe_float(v) for v in recent5["profitability"].tolist()] if "profitability" in recent5.columns else [],
        "sparkline_tangibility": [_safe_float(v) for v in recent5["tangibility"].tolist()] if "tangibility" in recent5.columns else [],
    }

    built_topics = []
    for tid in topics:
        builder = be.TOPIC_BUILDERS.get(int(tid))
        if builder is None:
            continue
        try:
            sec = builder(company_df, info, peers_df, full_panel, stage_summary)
            ai_text = None
            if include_ai and hasattr(be, "build_topic_ai_narrative"):
                try:
                    ai_text = be.build_topic_ai_narrative(int(tid), sec, info)
                except Exception:
                    ai_text = None
            built_topics.append(
                {
                    "topic_id": int(tid),
                    "label": be.TOPIC_LABELS.get(int(tid), f"Topic {tid}"),
                    "title": sec.get("title", be.TOPIC_LABELS.get(int(tid), "")),
                    "tables": [_df_to_records(t) for t in sec.get("tables", []) if isinstance(t, pd.DataFrame) and not t.empty],
                    "figs": [_fig_to_dict(f) for f in sec.get("figs", []) if f is not None],
                    "insights": sec.get("insights", []),
                    "actions": sec.get("actions", []),
                    "ai_narrative": ai_text,
                }
            )
        except Exception as exc:
            built_topics.append(
                {
                    "topic_id": int(tid),
                    "label": be.TOPIC_LABELS.get(int(tid), f"Topic {tid}"),
                    "title": be.TOPIC_LABELS.get(int(tid), f"Topic {tid}"),
                    "tables": [],
                    "figs": [],
                    "insights": [f"Topic unavailable ({type(exc).__name__}): {exc}"],
                    "actions": [],
                    "ai_narrative": None,
                }
            )

    return {
        "kpis": kpis,
        "topic_labels": {str(k): v for k, v in be.TOPIC_LABELS.items()},
        "topics": built_topics,
    }


def export_analytical_pptx_service(
    company_code: str,
    selected_topics: Optional[List[int]] = None,
) -> Tuple[bytes, List[str]]:
    full_panel, company_df, info, peers_df, stage_summary = _resolve_company_bundle(company_code)
    topics_list = selected_topics if selected_topics is not None else list(be.TOPIC_LABELS.keys())
    selected_dict = {int(tid): True for tid in topics_list if int(tid) in be.TOPIC_LABELS}
    warnings: List[str] = []
    data = pg.build(company_df, info, peers_df, full_panel, stage_summary, selected_dict, warnings=warnings)
    return data, warnings


def get_debt_strategy_preview_service(
    company_code: str,
    applied_scenario: Optional[Dict[str, Any]] = None,
    appendix_topics: Optional[List[int]] = None,
) -> Dict[str, Any]:
    full_panel, company_df, info, peers_df, stage_summary = _resolve_company_bundle(company_code)
    pack = dbd.build_debt_board(company_df, info, peers_df, applied_scenario)
    if applied_scenario and applied_scenario.get("scenario_type", "funding") == "funding":
        purpose = applied_scenario.get("purpose", "Funding plan")
        pack["sections"][1]["insights"].insert(0, f"Funding purpose: {purpose}")

    for tid in (appendix_topics or []):
        tid_int = int(tid)
        if tid_int not in be.TOPIC_BUILDERS:
            continue
        try:
            sec = be.TOPIC_BUILDERS[tid_int](company_df, info, peers_df, full_panel, stage_summary)
            sec = dict(sec, title=f"Appendix | {be.TOPIC_LABELS[tid_int]}", provenance=pack["provenance"])
        except Exception as exc:
            sec = dict(
                title=f"Appendix | {be.TOPIC_LABELS[tid_int]}",
                figs=[],
                tables=[],
                insights=[f"Analysis unavailable ({type(exc).__name__})."],
                actions=["Resolve before using this appendix."],
            )
        pack["sections"].append(sec)

    def _serialize_section(sec: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "title": sec.get("title", ""),
            "tables": [_df_to_records(t) for t in sec.get("tables", []) if isinstance(t, pd.DataFrame) and not t.empty],
            "figs": [_fig_to_dict(f) for f in sec.get("figs", []) if f is not None],
            "insights": sec.get("insights", []),
            "actions": sec.get("actions", []),
        }

    fact_indices = [0, 2, 3, 4, 5, 6]
    result_indices = [1, 7, 8, 9]
    fact_sections = [_serialize_section(pack["sections"][i]) for i in fact_indices if i < len(pack["sections"])]
    result_sections = [_serialize_section(pack["sections"][i]) for i in result_indices if i < len(pack["sections"])]
    result_sections.extend([_serialize_section(s) for s in pack["sections"][10:]])

    latest_borrowings = _safe_float(company_df.iloc[-1].get("borrowings")) if not company_df.empty else None
    return {
        "company_name": info["company_name"],
        "company_code": info["code"],
        "latest_borrowings": latest_borrowings,
        "provenance": pack.get("provenance", ""),
        "generated_at": pack.get("generated_at", ""),
        "total_sections": len(pack["sections"]),
        "fact_sections": fact_sections,
        "result_sections": result_sections,
    }


def export_debt_strategy_pptx_service(
    company_code: str,
    applied_scenario: Optional[Dict[str, Any]] = None,
    appendix_topics: Optional[List[int]] = None,
) -> Tuple[bytes, List[str]]:
    full_panel, company_df, info, peers_df, stage_summary = _resolve_company_bundle(company_code)
    pack = dbd.build_debt_board(company_df, info, peers_df, applied_scenario)
    if applied_scenario and applied_scenario.get("scenario_type", "funding") == "funding":
        pack["sections"][1]["insights"].insert(0, f"Funding purpose: {applied_scenario.get('purpose', 'Funding plan')}")
    for tid in (appendix_topics or []):
        tid_int = int(tid)
        if tid_int in be.TOPIC_BUILDERS:
            try:
                sec = be.TOPIC_BUILDERS[tid_int](company_df, info, peers_df, full_panel, stage_summary)
                sec = dict(sec, title=f"Appendix | {be.TOPIC_LABELS[tid_int]}", provenance=pack["provenance"])
                pack["sections"].append(sec)
            except Exception:
                pass
    warnings: List[str] = []
    data = pg.build_sections(info, pack["sections"], warnings=warnings)
    return data, warnings


def get_debt_prefs_service(username: str, company_code: str) -> Dict[str, Any]:
    if not username:
        return {}
    prefs = db.load_user_prefs(username, "board_deck") or {}
    return prefs.get("companies", {}).get(str(company_code), {})


def save_debt_prefs_service(username: str, company_code: str, company_prefs: Dict[str, Any]) -> Dict[str, Any]:
    if not username:
        return {"status": "skipped"}
    prefs = db.load_user_prefs(username, "board_deck") or {}
    companies = dict(prefs.get("companies", {}))
    companies[str(company_code)] = company_prefs
    prefs = dict(prefs, companies=companies)
    db.save_user_pref(username, "board_deck", prefs)
    return {"status": "saved"}


# ── Studio 18: Company Navigator ─────────────────────────────────────────────

def get_navigator_stats_service() -> Dict[str, Any]:
    try:
        return gb.get_graph_stats()
    except Exception:
        return {"total_nodes": 0, "total_edges": 0}


def _build_filtered_graph(year: int) -> Tuple[pd.DataFrame, nx.Graph]:
    full_panel = db.get_panel_data((("dataset_mode", "full"),))
    if full_panel is None or full_panel.empty:
        full_panel = db.get_panel_data((("dataset_mode", "thesis"),))
    full_panel = _attach_company_names(full_panel)
    filtered = full_panel[full_panel["year"] <= int(year)].copy() if "year" in full_panel.columns else full_panel.copy()
    if filtered.empty:
        filtered = full_panel.copy()
    G_full = gb.build_knowledge_graph(filtered)
    return filtered, G_full


def _serialize_nx_graph(G: nx.Graph, full_panel: pd.DataFrame, default_node_id: Optional[str] = None) -> Dict[str, Any]:
    if len(G.nodes) == 0:
        return {"nodes": [], "edges": [], "default_node_id": None}
    pos = nx.spring_layout(G, seed=42, k=1.2 / max(1, math.sqrt(len(G.nodes))))
    nodes = []
    for nid, attrs in G.nodes(data=True):
        x, y = pos.get(nid, (0.0, 0.0))
        panel_info = gb.get_cfo_node_panel(G, nid, full_panel)
        nodes.append(
            {
                "id": str(nid),
                "label": str(attrs.get("label") or attrs.get("name") or nid),
                "node_type": str(attrs.get("node_type") or attrs.get("type") or "company"),
                "color": str(attrs.get("color") or "#38BDF8"),
                "size": float(attrs.get("size") or 16),
                "x": round(float(x), 4),
                "y": round(float(y), 4),
                "detail": json.loads(json.dumps(panel_info, default=str)),
            }
        )
    edges = []
    for u, v, attrs in G.edges(data=True):
        edges.append(
            {
                "source": str(u),
                "target": str(v),
                "label": str(attrs.get("label") or attrs.get("relation") or ""),
                "weight": float(attrs.get("weight") or 1.0),
            }
        )
    chosen = default_node_id if default_node_id and any(n["id"] == default_node_id for n in nodes) else (nodes[0]["id"] if nodes else None)
    return {"nodes": nodes, "edges": edges, "default_node_id": chosen}


def get_navigator_graph_service(
    company_code: str,
    view_mode: str = "ego",
    year: int = 2024,
) -> Dict[str, Any]:
    full_panel, G_full = _build_filtered_graph(year)
    _, company_df, info, peers_df, stage_summary = _resolve_company_bundle(company_code)
    code_str = info["code"]
    stage_name = info["current_stage"]

    if view_mode == "ego":
        G_sub = gb.build_cfo_ego_graph(G_full, code_str, peers_df, company_df, stage_summary)
        return {"view_mode": "ego", **_serialize_nx_graph(G_sub, full_panel, default_node_id=f"company:{code_str}")}

    if view_mode == "peer_cluster":
        G_sub = gb.build_peer_cluster_graph(G_full, stage_name, full_panel, focal_code=code_str, n=40)
        return {"view_mode": "peer_cluster", **_serialize_nx_graph(G_sub, full_panel, default_node_id=f"company:{code_str}")}

    if view_mode == "stage_map":
        G_sub = gb.build_stage_map_graph(G_full, full_panel)
        return {"view_mode": "stage_map", **_serialize_nx_graph(G_sub, full_panel, default_node_id=f"stage:{stage_name}")}

    # Timeline mode
    cdf = company_df.sort_values("year").copy()
    fig = go.Figure()
    if not cdf.empty:
        fig.add_trace(
            go.Scatter(
                x=cdf["year"],
                y=cdf["leverage"] * 100.0 if cdf["leverage"].max() <= 1.5 else cdf["leverage"],
                name="Leverage (%)",
                mode="lines+markers",
                line=dict(color="#38BDF8", width=3),
                yaxis="y",
            )
        )
        if "profitability" in cdf.columns:
            fig.add_trace(
                go.Scatter(
                    x=cdf["year"],
                    y=cdf["profitability"] * 100.0 if cdf["profitability"].abs().max() <= 1.5 else cdf["profitability"],
                    name="Profitability (%)",
                    mode="lines+markers",
                    line=dict(color="#10B981", width=2.5, dash="dot"),
                    yaxis="y2",
                )
            )
    fig.update_layout(
        title=f"{info['company_name']} — Multi-Year Leverage & Profitability Trajectory",
        xaxis_title="Fiscal Year",
        yaxis=dict(title="Leverage (%)", side="left"),
        yaxis2=dict(title="Profitability (%)", side="right", overlaying="y"),
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(15,23,42,0.5)",
        margin=dict(l=55, r=55, t=50, b=45),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )

    transitions = []
    prev_stage = None
    for _, row in cdf.iterrows():
        stg = str(row.get("life_stage") or "Unknown")
        if prev_stage is not None and stg != prev_stage:
            transitions.append(
                {
                    "year": int(row["year"]),
                    "from_stage": prev_stage,
                    "to_stage": stg,
                    "leverage": _safe_float(row.get("leverage")),
                    "profitability": _safe_float(row.get("profitability")),
                }
            )
        prev_stage = stg

    return {
        "view_mode": "timeline",
        "company_name": info["company_name"],
        "company_code": code_str,
        "current_stage": stage_name,
        "industry": info["industry"],
        "fig": _fig_to_dict(fig),
        "transitions": transitions,
        "history": _df_to_records(cdf[["year", "life_stage", "leverage", "profitability", "tangibility"]].tail(15))
        if all(c in cdf.columns for c in ["year", "life_stage", "leverage", "profitability", "tangibility"])
        else [],
    }
