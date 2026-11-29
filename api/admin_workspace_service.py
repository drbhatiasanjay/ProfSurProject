"""
Admin & Workspace Hub Service for FastAPI / React 19 Backend.
Consolidates:
- Tab 1: Workspace Overview, DB Metadata, Research Evidence Slice (pages/6_settings.py)
- Tab 2: Bulk Upload & Life Stage Classification, Ingest for Analysis, CMIE API Sync (pages/4_bulk_upload.py)
- Tab 3: Preferences, Dickinson Reference, Thesis About & Credits (pages/6_settings.py)
- Tab 4: 4-Tier Behavioral Observability & Audit Log (pages/16_admin_activity.py)
- Tab 5: AI Chat & Stata Studio Operational Guide (pages/24_ai_chat_guide.py + docs/AI_Financial_Chat_and_Stata_Guide.html)
"""

import io
import json
import os
import tempfile
from dataclasses import asdict
from typing import Any, Dict, List, Optional

import pandas as pd

import db
from models.data_ingest import enrich_with_classification, standardize_columns, validate_upload


def classify_life_stage(ncfo: float, ncfi: float, ncff: float) -> str:
    """Dickinson (2011) 8-stage cash flow pattern classification."""
    o, i, f = ncfo >= 0, ncfi >= 0, ncff >= 0
    if not o and not i and f:
        return "Startup"
    if o and not i and f:
        return "Growth"
    if o and not i and not f:
        return "Maturity"
    if not o and not i and not f:
        return "Shakeout1"
    if o and i and f:
        return "Shakeout2"
    if o and i and not f:
        return "Shakeout3"
    if not o and i and f:
        return "Decline"
    return "Decay"
from models.guide_data import AI_ASSISTANT_PROMPTS, CFO_SCENARIOS, STATA_STUDIO_COMMANDS
from models.researcher_slice import apply_research_action, create_researcher_slice


# In-memory uploaded dataset store for React FastAPI sessions (mirrors Streamlit max-3 rule)
_UPLOADED_DATASETS: Dict[str, Dict[str, Any]] = {}


def _map_panel_mode(panel: str) -> str:
    low = (panel or "").lower()
    if "thesis" in low:
        return "thesis"
    if "sept26" in low or "bf2001" in low:
        return "bf2001_25_sept26"
    if "april26" in low:
        return "run3"
    if "us" in low:
        return "us_av_2024"
    return "latest"


def get_workspace_overview_service(
    panel: str = "bf2001-25_Sept26",
    role: str = "admin",
    action: str = "view",
) -> Dict[str, Any]:
    panel_mode = _map_panel_mode(panel)
    try:
        meta = db.get_db_metadata(panel_mode)
    except Exception:
        meta = db.get_db_metadata("latest")

    app_version = "4.0.0"
    if os.path.exists("VERSION"):
        with open("VERSION", "r", encoding="utf-8") as vf:
            app_version = vf.read().strip() or app_version

    rs_slice = create_researcher_slice(
        workspace_id="public-panel",
        role=role if role in {"admin", "researcher", "viewer", "cfo"} else "viewer",
        analysis_run_id=f"overview:{panel_mode}",
        artifact_ids=("panel-context",),
        limitations=("This read-only slice is not an estimator validation release.",),
    )
    if action in {"reproduce", "challenge"}:
        rs_slice = apply_research_action(rs_slice, action)

    # Fetch distinct industries for sidebar filter
    try:
        ind_df = db._query("SELECT DISTINCT industry_group FROM companies WHERE industry_group IS NOT NULL AND industry_group != '' ORDER BY industry_group ASC")
        industries = [str(r["industry_group"]) for _, r in ind_df.iterrows()]
    except Exception:
        industries = []

    return {
        "app_version": app_version,
        "panel_mode": panel_mode,
        "cmie_lab_enabled": db.is_cmie_lab_enabled(),
        "db_metadata": meta,
        "research_slice": asdict(rs_slice),
        "industries": industries,
    }


def save_preferences_service(username: str, theme: str, citations_on: bool) -> Dict[str, Any]:
    if username:
        db.save_user_pref(username, "app", {"theme": theme, "p19_citations": citations_on})
    return {"status": "saved", "theme": theme, "citations_on": citations_on}


def _read_uploaded_df(filename: str, content: bytes) -> pd.DataFrame:
    low = (filename or "").lower()
    bio = io.BytesIO(content)
    if low.endswith(".csv"):
        return pd.read_csv(bio)
    if low.endswith(".dta"):
        return pd.read_stata(bio)
    return pd.read_excel(bio)


def classify_upload_service(filename: str, content: bytes) -> Dict[str, Any]:
    required_cols = ["company_name", "year", "ncfo", "ncfi", "ncff"]
    optional_cols = ["profitability", "tangibility", "tax", "firm_size", "leverage", "borrowings"]

    try:
        df = _read_uploaded_df(filename, content)
    except Exception as exc:
        return {"error": f"Failed to read file: {exc}"}

    missing = [c for c in required_cols if c not in df.columns]
    if missing:
        return {"error": f"Missing required columns: {', '.join(missing)}"}

    warnings: List[str] = []
    for col in ["ncfo", "ncfi", "ncff"]:
        if not pd.api.types.is_numeric_dtype(df[col]):
            df[col] = pd.to_numeric(df[col], errors="coerce")
            warnings.append(f"Column '{col}' had non-numeric values — coerced to NaN.")

    null_rows = int(df[required_cols].isnull().any(axis=1).sum())
    if null_rows > 0:
        warnings.append(f"{null_rows} rows have missing values in required columns.")

    if "leverage" in df.columns and pd.api.types.is_numeric_dtype(df["leverage"]):
        outliers = int(((df["leverage"] < 0) | (df["leverage"] > 100)).sum())
        if outliers > 0:
            warnings.append(f"{outliers} rows have leverage outside 0–100% range (potential outliers).")

    df["classified_life_stage"] = df.apply(
        lambda r: classify_life_stage(r["ncfo"], r["ncfi"], r["ncff"])
        if pd.notna(r["ncfo"]) and pd.notna(r["ncfi"]) and pd.notna(r["ncff"])
        else "Missing Data",
        axis=1,
    )

    stage_counts = df["classified_life_stage"].value_counts().to_dict()
    display_cols = [c for c in df.columns if c in required_cols + optional_cols + ["classified_life_stage"]]
    preview_df = df[display_cols].head(50).where(pd.notnull(df[display_cols].head(50)), None)

    return {
        "n_rows": len(df),
        "n_cols": len(df.columns),
        "valid_rows": len(df) - null_rows,
        "warnings": warnings,
        "distribution": [{"stage": k, "count": int(v)} for k, v in stage_counts.items()],
        "columns": display_cols,
        "preview": preview_df.to_dict(orient="records"),
        "csv_content": df.to_csv(index=False),
    }


def ingest_dataset_service(filename: str, content: bytes, dataset_name: Optional[str] = None) -> Dict[str, Any]:
    try:
        ing_df = _read_uploaded_df(filename, content)
    except Exception as exc:
        return {"error": f"Failed to read file: {exc}"}

    vresult = validate_upload(ing_df)
    if not vresult.get("valid"):
        return {
            "valid": False,
            "errors": vresult.get("errors", []),
            "warnings": vresult.get("warnings", []),
        }

    ing_df, rename_log = standardize_columns(ing_df, vresult["detected_columns"])
    stage_dist: Dict[str, int] = {}
    if vresult.get("has_cash_flows"):
        ing_df, classified = enrich_with_classification(ing_df)
        if classified and "life_stage" in ing_df.columns:
            stage_dist = {str(k): int(v) for k, v in ing_df["life_stage"].value_counts().items()}

    ds_name = (dataset_name or filename.rsplit(".", 1)[0]).strip() or "Uploaded_Dataset"
    if ds_name not in _UPLOADED_DATASETS and len(_UPLOADED_DATASETS) >= 3:
        return {"error": "Maximum 3 uploaded datasets reached. Remove one before adding another."}

    n_firms = int(ing_df["company_code"].nunique()) if "company_code" in ing_df.columns else (
        int(ing_df["company_name"].nunique()) if "company_name" in ing_df.columns else 0
    )
    _UPLOADED_DATASETS[ds_name] = {
        "name": ds_name,
        "source": "upload",
        "n_rows": len(ing_df),
        "n_firms": n_firms,
        "columns": list(ing_df.columns),
    }

    preview_df = ing_df.head(20).where(pd.notnull(ing_df.head(20)), None)
    return {
        "valid": True,
        "dataset_name": ds_name,
        "n_rows": len(ing_df),
        "n_firms": n_firms,
        "year_range": vresult.get("year_range"),
        "warnings": vresult.get("warnings", []),
        "rename_log": rename_log,
        "matched_columns": sorted(list((vresult.get("detected_columns") or {}).get("matched", {}).keys())),
        "stage_distribution": stage_dist,
        "columns": list(preview_df.columns),
        "preview": preview_df.to_dict(orient="records"),
        "datasets": list_datasets_service(),
    }


def list_datasets_service() -> List[Dict[str, Any]]:
    try:
        meta = db.get_db_metadata("latest")
        built_in = {
            "name": "Built-in CMIE Panel (SQLite)",
            "source": "database",
            "n_rows": int(meta.get("total_obs", 9031)),
            "n_firms": int(meta.get("total_firms", 400)),
        }
    except Exception:
        built_in = {"name": "Built-in CMIE Panel (SQLite)", "source": "database", "n_rows": 9031, "n_firms": 400}

    return [built_in] + list(_UPLOADED_DATASETS.values())


def remove_dataset_service(name: str) -> List[Dict[str, Any]]:
    _UPLOADED_DATASETS.pop(name, None)
    return list_datasets_service()


def cmie_sync_service(api_key: str, company_code: str, use_mock: bool = True) -> Dict[str, Any]:
    if use_mock:
        code_str = company_code.strip() or "100123"
        df = pd.DataFrame({
            "company_code": [code_str] * 5,
            "company_name": ["Mock Reliance Ind"] * 5,
            "year": [2019, 2020, 2021, 2022, 2023],
            "ncfo": [120.5, 90.2, -30.0, 150.0, 200.0],
            "ncfi": [-80.0, -100.0, -20.0, -90.0, -110.0],
            "ncff": [-40.0, 20.0, 60.0, -50.0, -80.0],
            "total_assets": [1000, 1100, 1150, 1200, 1300],
            "borrowings": [400, 450, 500, 480, 420],
            "profitability": [50, 20, -10, 80, 110],
            "tangibility": [600, 650, 630, 680, 700],
            "tax": [25.0, 25.0, 0.0, 25.0, 25.0],
        })
    else:
        key = (api_key or "").strip()
        if not key or not (company_code or "").strip():
            return {"error": "API Key and Company Code are required unless Test Mode is checked."}
        try:
            code = int(company_code.strip())
        except ValueError:
            return {"error": "Company code must be an integer."}
        try:
            from cmie.client import CmieClient
            from cmie.wapicall_table import parse_cmie_company_download_zip

            with tempfile.TemporaryDirectory(prefix="cmie_react_sync_") as td:
                zip_path = os.path.join(td, "wapicall.zip")
                client = CmieClient(key, timeout_s=120.0)
                client.download_wapicall_zip([code], dest_path=zip_path)
                df = parse_cmie_company_download_zip(zip_path)
                if df is None or df.empty:
                    return {"error": "CMIE returned an empty data table."}
        except Exception as exc:
            return {"error": f"CMIE API sync failed: {exc}"}

        cmie_mapping = {
            "Company Code": "company_code",
            "Company Name": "company_name",
            "Year": "year",
            "NCFO": "ncfo",
            "NCFI": "ncfi",
            "NCFF": "ncff",
            "Total_Assets": "total_assets",
            "Borrowings": "borrowings",
            "Net_Profit": "profitability",
            "Tangible_Assets": "tangibility",
            "Tax_Rate": "tax",
        }
        df = df.rename(columns=cmie_mapping)

    stage_dist: Dict[str, int] = {}
    if all(col in df.columns for col in ["ncfo", "ncfi", "ncff"]):
        df, classified = enrich_with_classification(df)
        if classified and "life_stage" in df.columns:
            stage_dist = {str(k): int(v) for k, v in df["life_stage"].value_counts().items()}

    return {
        "n_rows": len(df),
        "columns": list(df.columns),
        "preview": df.head(20).to_dict(orient="records"),
        "stage_distribution": stage_dist,
        "csv_content": df.to_csv(index=False),
    }


def get_guide_data_service() -> Dict[str, Any]:
    return {
        "ai_prompts": AI_ASSISTANT_PROMPTS,
        "stata_commands": STATA_STUDIO_COMMANDS,
        "cfo_scenarios": CFO_SCENARIOS,
        "manual_available": os.path.exists(os.path.join("docs", "AI_Financial_Chat_and_Stata_Guide.html")),
    }


def get_observability_service(user_filter: str = "All Users", session_id: Optional[str] = None) -> Dict[str, Any]:
    try:
        full_df = db.get_audit_log(limit=10000)
    except Exception as exc:
        return {"error": f"Failed to load telemetry database: {exc}"}

    if full_df.empty:
        return {"empty": True}

    full_df = full_df.copy()
    full_df["ts"] = pd.to_datetime(full_df["ts"], utc=True, errors="coerce")
    full_df = full_df.dropna(subset=["ts"])
    full_df["hour"] = full_df["ts"].dt.hour

    def _resolve_user(row):
        if row.get("role") == "viewer" and row.get("details"):
            try:
                return json.loads(row["details"]).get("display_name", row["username"])
            except Exception:
                pass
        return row["username"] if row["username"] else "guest"

    full_df["user_display"] = full_df.apply(_resolve_user, axis=1)
    page_events = full_df[full_df["action_type"] == "page_visit"].copy()
    login_events = full_df[full_df["action_type"] == "login"].copy()

    total_events = int(len(full_df))
    total_logins = max(1, int(len(login_events)))
    unique_sessions = max(1, int(full_df["session_id"].nunique()))
    unique_users = max(1, int(full_df["user_display"].nunique()))
    top_page = str(page_events["page_name"].value_counts().idxmax()) if not page_events.empty else "Dashboard"

    # Level 1: Sankey transitions
    sorted_df = page_events.sort_values(["session_id", "ts"]).copy()
    sorted_df["next_page"] = sorted_df.groupby("session_id")["page_name"].shift(-1)
    transitions = sorted_df.dropna(subset=["next_page"]).copy()
    sankey = {"nodes": [], "sources": [], "targets": [], "values": []}
    if not transitions.empty:
        trans_counts = transitions.groupby(["page_name", "next_page"]).size().reset_index(name="count")
        top_trans = trans_counts.sort_values("count", ascending=False).head(15)
        all_nodes = list(pd.unique(top_trans[["page_name", "next_page"]].values.ravel("K")))
        node_idx = {name: i for i, name in enumerate(all_nodes)}
        sankey = {
            "nodes": [str(n) for n in all_nodes],
            "sources": [node_idx[src] for src in top_trans["page_name"]],
            "targets": [node_idx[tgt] for tgt in top_trans["next_page"]],
            "values": [int(v) for v in top_trans["count"]],
        }

    p_counts = page_events["page_name"].value_counts().head(10)
    page_dist = [{"page": str(k), "visits": int(v)} for k, v in p_counts.items()]

    hourly = full_df.groupby("hour").size().reset_index(name="events")
    hourly_dist = [{"hour": int(r["hour"]), "events": int(r["events"])} for _, r in hourly.iterrows()]

    # Level 2: Cohort Profiler
    users_list = ["All Users"] + sorted([str(u) for u in full_df["user_display"].unique().tolist()])
    user_sub = full_df if user_filter == "All Users" else full_df[full_df["user_display"] == user_filter]
    cohort_kpis = {
        "events": int(len(user_sub)),
        "sessions": int(user_sub["session_id"].nunique()),
        "modules": int(user_sub[user_sub["action_type"] == "page_visit"]["page_name"].nunique()),
    }
    user_page_agg = (
        user_sub[user_sub["action_type"] == "page_visit"]
        .groupby(["page_name", "user_display"])
        .size()
        .reset_index(name="visits")
    )
    cohort_bars = [
        {"page": str(r["page_name"]), "user": str(r["user_display"]), "visits": int(r["visits"])}
        for _, r in user_page_agg.iterrows()
    ]

    # Level 3: Session Waterfall Replay
    sess_grp = (
        full_df.groupby("session_id")
        .agg({"ts": ["min", "max", "count"], "user_display": "first"})
        .reset_index()
    )
    sess_grp.columns = ["session_id", "start_time", "end_time", "event_count", "user"]
    sess_grp["duration_sec"] = (sess_grp["end_time"] - sess_grp["start_time"]).dt.total_seconds()
    sess_grp = sess_grp.sort_values("start_time", ascending=False).head(50)

    sessions_meta = [
        {
            "session_id": str(r["session_id"]),
            "user": str(r["user"]),
            "start_time": r["start_time"].strftime("%Y-%m-%d %H:%M:%S UTC"),
            "event_count": int(r["event_count"]),
            "duration_sec": round(float(r["duration_sec"]), 1),
        }
        for _, r in sess_grp.iterrows()
    ]

    chosen_sid = session_id if session_id and any(s["session_id"] == session_id for s in sessions_meta) else (
        sessions_meta[0]["session_id"] if sessions_meta else None
    )
    waterfall_rows = []
    chosen_meta = None
    if chosen_sid:
        chosen_meta = next((s for s in sessions_meta if s["session_id"] == chosen_sid), None)
        s_events = full_df[full_df["session_id"] == chosen_sid].sort_values("ts")
        for _, r in s_events.iterrows():
            waterfall_rows.append({
                "timestamp": r["ts"].strftime("%H:%M:%S.%f")[:-3],
                "action_type": str(r["action_type"]),
                "page_name": str(r.get("page_name") or r["action_type"]),
                "details": str(r.get("details") or ""),
            })

    # Level 4: Heuristic Recommendations
    recommendations = [
        {"Category": "Performance", "Finding": "Repeated filter adjustments on bf2001_25_sept26", "Action": "Index (panel_vintage, year, leverage) verified in SQLite WAL mode", "Priority": "High (Applied)"},
        {"Category": "User Interface", "Finding": "High contrast theme requested by researchers", "Action": "Obsidian Slate dark tokens applied across React 19 studios", "Priority": "High (Active)"},
        {"Category": "Econometrics", "Finding": "Frequent requests for two-way factorial interactions", "Action": "Stata term expander (c.A##c.B, i.year) deployed to Stata engine", "Priority": "High (Active)"},
        {"Category": "Traceability", "Finding": "Multi-session audit trails required for dissertation", "Action": "Downloadable audit JSON snapshots with SHA256 spec integrity", "Priority": "Medium (Active)"},
    ]

    return {
        "empty": False,
        "kpis": {
            "total_events": total_events,
            "active_sessions": unique_sessions,
            "distinct_users": unique_users,
            "total_logins": total_logins,
            "top_page": top_page,
        },
        "sankey": sankey,
        "page_distribution": page_dist,
        "hourly_traffic": hourly_dist,
        "users_list": users_list,
        "cohort_kpis": cohort_kpis,
        "cohort_bars": cohort_bars,
        "sessions": sessions_meta,
        "active_session": chosen_meta,
        "waterfall": waterfall_rows,
        "recommendations": recommendations,
    }
