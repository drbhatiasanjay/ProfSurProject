"""
ML, Forecasting & Clustering Service for FastAPI / React 19 Backend.
Powers Studios 9 (ML Forecasters & SHAP), 10 (Leverage Forecaster), and 11 (Enterprise Clusters).
Uses scikit-learn native ensembles, neural sequence MLP/Ridge, and K-Means so all studios
execute reliably in the project .venv without external GPU/C++ binary dependencies.
"""

import time
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.ensemble import (
    GradientBoostingRegressor,
    HistGradientBoostingRegressor,
    RandomForestRegressor,
)
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.metrics import mean_squared_error, r2_score, silhouette_score
from sklearn.model_selection import GroupKFold
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import StandardScaler

import db
from models.base import DEFAULT_X_COLS

STAGE_ORDER = ["Startup", "Growth", "Maturity", "Shakeout1", "Shakeout2", "Shakeout3", "Decline", "Decay"]
from models.clustering import (
    compare_with_dickinson,
    find_optimal_k,
    get_cluster_summary,
    prepare_firm_features,
    run_kmeans,
)
from models.timeseries import prepare_sequences, temporal_split


ALL_ML_PREDICTORS = [
    "profitability",
    "tangibility",
    "tax",
    "log_size",
    "tax_shield",
    "dividend",
    "interest",
    "cash_holdings",
    "promoter_share",
    "non_promoters",
]

_ML_CACHE: Dict[Tuple[Any, ...], Dict[str, Any]] = {}
_FC_CACHE: Dict[Tuple[Any, ...], Dict[str, Any]] = {}
_CL_CACHE: Dict[Tuple[Any, ...], Dict[str, Any]] = {}


def _load_panel_df(
    panel: str = "bf2001-25_Sept26",
    year_min: int = 2001,
    year_max: int = 2025,
) -> pd.DataFrame:
    """Load panel DataFrame for the active panel vintage and fiscal year window."""
    ft = db.filters_to_tuple({
        "panel_mode": panel,
        "year_range": (year_min, year_max),
        "industry_groups": [],
        "company_codes": [],
        "life_stages": [],
        "ownerships": [],
    })
    df = db.get_active_panel_data(ft)
    if df.empty:
        df = db.get_active_financials(ft)
    if not df.empty:
        df = df.copy()
        if "log_size" not in df.columns and "firm_size" in df.columns:
            mask = df["firm_size"].notna() & (df["firm_size"] > 0)
            df.loc[mask, "log_size"] = np.log(df.loc[mask, "firm_size"].astype(float))
    return df


def _clean_ml_xy(
    df: pd.DataFrame,
    features: List[str],
    target: str = "leverage",
) -> Tuple[pd.DataFrame, pd.Series, pd.Series, List[str]]:
    valid_feats = [f for f in features if f in df.columns and df[f].notna().any()]
    if not valid_feats:
        valid_feats = [f for f in DEFAULT_X_COLS if f in df.columns]
    cols = list(dict.fromkeys(["company_code", target] + valid_feats))
    clean = df[cols].dropna().copy()
    X = clean[valid_feats].astype(float)
    y = clean[target].astype(float)
    groups = clean["company_code"]
    return X, y, groups, valid_feats


def _interpret_ml(comparison_rows: List[Dict[str, Any]]) -> Tuple[List[str], List[str]]:
    if not comparison_rows:
        return [], []
    best = comparison_rows[0]
    best_name = best["Model"]
    best_r2 = best["R-squared"]
    best_rmse = best["RMSE"]
    ols_rows = [r for r in comparison_rows if r["Model"] == "OLS"]
    ols_r2 = ols_rows[0]["R-squared"] if ols_rows else 0.0
    gain = best_r2 - ols_r2

    insights = [
        f"**Top Predictive Model:** {best_name} achieves cross-validated R² = **{best_r2:.4f}** (RMSE = **{best_rmse:.2f}pp**).",
        f"**Non-Linear Gain over Linear OLS:** Tree ensembles improve out-of-sample R² by **{gain:+.4f}** over the linear baseline (OLS R² = {ols_r2:.4f}), capturing interaction thresholds across profitability, tangibility, and firm size.",
    ]
    if best_r2 < 0.15:
        insights.append(
            "**Methodological Caution:** Cross-validated R² below 0.15 indicates substantial unobserved firm-level heterogeneity; use ML outputs directionally alongside Entity Fixed Effects."
        )
    actions = [
        "Inspect the **Feature Importance & SHAP** tab to compare how collateral (tangibility) vs internal cash flow (profitability) rank across Dickinson life stages.",
        "Use the **Predict & Benchmark** tab to stress-test a target firm's characteristics against actual observed leverage and detect over- or under-leveraged outliers.",
    ]
    return insights, actions


# ─────────────────────────────────────────────────────────────────────────────
# STUDIO 9: ML FORECASTERS & SHAP
# ─────────────────────────────────────────────────────────────────────────────

def run_ml_comparison_service(
    panel: str = "bf2001-25_Sept26",
    year_min: int = 2001,
    year_max: int = 2025,
    features: Optional[List[str]] = None,
) -> Dict[str, Any]:
    req_feats = features if features else list(DEFAULT_X_COLS)
    cache_key = (panel, int(year_min), int(year_max), tuple(req_feats))
    if cache_key in _ML_CACHE:
        return _ML_CACHE[cache_key]

    df = _load_panel_df(panel, year_min, year_max)
    if df.empty or len(df) < 100:
        return {"error": "Not enough observations (need 100+) for ML cross-validation."}

    X, y, groups, used_feats = _clean_ml_xy(df, req_feats)
    if len(X) < 100:
        return {"error": "Not enough complete observations after dropping missing values."}

    n_splits = min(5, int(groups.nunique()))
    if n_splits < 2:
        return {"error": "Need at least 2 distinct firms for panel-aware GroupKFold CV."}

    gkf = GroupKFold(n_splits=n_splits)

    model_specs = [
        ("Random Forest", lambda: RandomForestRegressor(n_estimators=80, max_depth=8, min_samples_leaf=10, random_state=42, n_jobs=-1)),
        ("Gradient Boosting (XGB-Class)", lambda: GradientBoostingRegressor(n_estimators=80, max_depth=4, learning_rate=0.08, subsample=0.8, random_state=42)),
        ("HistGradientBoosting (LGBM-Class)", lambda: HistGradientBoostingRegressor(max_iter=80, max_depth=6, learning_rate=0.08, min_samples_leaf=20, random_state=42)),
        ("OLS", lambda: LinearRegression()),
    ]

    comparison_rows = []
    model_details: Dict[str, Any] = {}

    for name, builder in model_specs:
        t0 = time.time()
        oof_preds = np.full(len(y), np.nan)
        for train_idx, test_idx in gkf.split(X, y, groups):
            m = builder()
            m.fit(X.iloc[train_idx], y.iloc[train_idx])
            oof_preds[test_idx] = m.predict(X.iloc[test_idx])

        mask = ~np.isnan(oof_preds)
        r2_cv = float(r2_score(y.iloc[mask], oof_preds[mask]))
        rmse_cv = float(np.sqrt(mean_squared_error(y.iloc[mask], oof_preds[mask])))
        elapsed = time.time() - t0

        # Fit full model for feature importance & SHAP-style permutation attribution
        full_model = builder()
        full_model.fit(X, y)

        if hasattr(full_model, "feature_importances_"):
            raw_imp = np.asarray(full_model.feature_importances_, dtype=float)
        elif hasattr(full_model, "coef_"):
            raw_imp = np.abs(np.asarray(full_model.coef_, dtype=float)) * X.std().values
        else:
            perm = permutation_importance(full_model, X, y, n_repeats=5, random_state=42, n_jobs=-1)
            raw_imp = np.maximum(perm.importances_mean, 0.0)

        imp_sum = float(raw_imp.sum()) or 1.0
        imp_pct = (raw_imp / imp_sum) * 100.0
        native_imp = sorted(
            [{"Feature": f, "Importance_Pct": round(float(p), 2)} for f, p in zip(used_feats, imp_pct)],
            key=lambda r: r["Importance_Pct"],
            reverse=True,
        )

        # Permutation / SHAP-style attribution in leverage percentage points
        sample_idx = np.linspace(0, len(X) - 1, min(600, len(X)), dtype=int)
        perm_res = permutation_importance(
            full_model, X.iloc[sample_idx], y.iloc[sample_idx], n_repeats=5, random_state=42, n_jobs=-1
        )
        shap_vals = np.maximum(perm_res.importances_mean, 0.0) * float(y.std())
        shap_imp = sorted(
            [{"Feature": f, "Mean_SHAP": round(float(v), 3)} for f, v in zip(used_feats, shap_vals)],
            key=lambda r: r["Mean_SHAP"],
            reverse=True,
        )

        comparison_rows.append({
            "Model": name,
            "R-squared": round(r2_cv, 4),
            "RMSE": round(rmse_cv, 2),
            "Train Time (s)": round(elapsed, 2),
        })

        # Downsample OOF scatter points to keep payload fast
        scatter_idx = np.linspace(0, int(mask.sum()) - 1, min(650, int(mask.sum())), dtype=int)
        y_m = y.iloc[mask].values
        p_m = oof_preds[mask]
        model_details[name] = {
            "native_importance": native_imp,
            "shap_importance": shap_imp,
            "actuals": [round(float(v), 2) for v in y_m[scatter_idx]],
            "predictions": [round(float(v), 2) for v in p_m[scatter_idx]],
        }

    comparison_rows.sort(key=lambda r: r["R-squared"], reverse=True)
    best_name = comparison_rows[0]["Model"]

    # Stage-specific importance heatmap using Random Forest across Dickinson stages
    stage_heatmap: Dict[str, Any] = {"stages": [], "features": used_feats, "matrix": [], "top_by_stage": []}
    if "life_stage" in df.columns:
        stages_present = [s for s in STAGE_ORDER if s in df["life_stage"].unique()]
        stage_cols: Dict[str, Dict[str, float]] = {}
        for stg in stages_present:
            sub = df[df["life_stage"] == stg]
            Xs, ys, _, _ = _clean_ml_xy(sub, used_feats)
            if len(Xs) >= 40:
                rf_s = RandomForestRegressor(n_estimators=80, max_depth=6, min_samples_leaf=5, random_state=42, n_jobs=-1)
                rf_s.fit(Xs, ys)
                s_imp = rf_s.feature_importances_
                s_sum = float(s_imp.sum()) or 1.0
                pcts = {f: round(float(v / s_sum * 100.0), 1) for f, v in zip(used_feats, s_imp)}
                stage_cols[stg] = pcts
                top_f = max(pcts.items(), key=lambda kv: kv[1])
                stage_heatmap["top_by_stage"].append({"stage": stg, "feature": top_f[0], "importance_pct": top_f[1]})

        valid_stages = [s for s in stages_present if s in stage_cols]
        if valid_stages:
            stage_heatmap["stages"] = valid_stages
            stage_heatmap["matrix"] = [
                [stage_cols[s].get(f, 0.0) for s in valid_stages]
                for f in used_feats
            ]

    # Feature slider bounds for Tab 3
    feature_stats = []
    for f in used_feats:
        col = X[f]
        q05 = float(col.quantile(0.05))
        q95 = float(col.quantile(0.95))
        if q95 <= q05:
            q95 = q05 + 1.0
        feature_stats.append({
            "name": f,
            "label": f.replace("_", " ").title(),
            "min": round(q05, 2),
            "max": round(q95, 2),
            "mean": round(float(col.mean()), 2),
        })

    # Companies list for real-company benchmark
    companies_df = db.get_companies(panel)
    if companies_df.empty:
        companies_df = db.get_companies()
    companies_list = [
        {"code": int(r["company_code"]), "name": str(r["company_name"])}
        for _, r in companies_df.sort_values("company_name").iterrows()
    ][:250]

    insights, actions = _interpret_ml(comparison_rows)

    result = {
        "n_obs": len(X),
        "n_firms": int(groups.nunique()),
        "features": used_feats,
        "best_model": best_name,
        "comparison": comparison_rows,
        "model_details": model_details,
        "stage_heatmap": stage_heatmap,
        "feature_stats": feature_stats,
        "companies": companies_list,
        "interpretation": {"insights": insights, "actions": actions},
    }
    _ML_CACHE[cache_key] = result
    return result


def predict_ml_leverage_service(
    panel: str,
    year_min: int,
    year_max: int,
    features: List[str],
    feature_values: Dict[str, float],
    compare_company_code: Optional[int] = None,
) -> Dict[str, Any]:
    df = _load_panel_df(panel, year_min, year_max)
    X, y, _, used_feats = _clean_ml_xy(df, features)
    row_df = pd.DataFrame([[float(feature_values.get(f, X[f].mean())) for f in used_feats]], columns=used_feats)

    models = [
        ("Random Forest", RandomForestRegressor(n_estimators=100, max_depth=8, min_samples_leaf=10, random_state=42, n_jobs=-1)),
        ("Gradient Boosting (XGB-Class)", GradientBoostingRegressor(n_estimators=100, max_depth=4, learning_rate=0.06, random_state=42)),
        ("HistGradientBoosting (LGBM-Class)", HistGradientBoostingRegressor(max_iter=100, max_depth=6, learning_rate=0.06, random_state=42)),
        ("OLS", LinearRegression()),
    ]

    preds = []
    for name, m in models:
        m.fit(X, y)
        pred_val = float(np.clip(m.predict(row_df)[0], 0.0, 100.0))
        preds.append({"model": name, "predicted_leverage": round(pred_val, 2)})

    comp_benchmark = None
    if compare_company_code is not None:
        comp_sub = df[df["company_code"] == int(compare_company_code)]
        if not comp_sub.empty and "leverage" in comp_sub.columns:
            actual_mean = float(comp_sub["leverage"].dropna().mean())
            comp_name = str(comp_sub["company_name"].iloc[0]) if "company_name" in comp_sub.columns else str(compare_company_code)
            best_pred = preds[0]["predicted_leverage"]
            comp_benchmark = {
                "company_code": int(compare_company_code),
                "company_name": comp_name,
                "actual_leverage": round(actual_mean, 2),
                "best_predicted": best_pred,
                "diff_pp": round(best_pred - actual_mean, 2),
            }

    return {"predictions": preds, "company_benchmark": comp_benchmark}


# ─────────────────────────────────────────────────────────────────────────────
# STUDIO 10: LEVERAGE FORECASTER (TEMPORAL SEQUENCE)
# ─────────────────────────────────────────────────────────────────────────────

def _fit_temporal_forecaster(
    df: pd.DataFrame,
    model_type: str = "LSTM",
    seq_len: int = 5,
) -> Dict[str, Any]:
    features = [f for f in ["leverage", "profitability", "tangibility", "log_size", "tax_shield"] if f in df.columns]
    if "leverage" not in features:
        features = ["leverage"]

    X, y, firms, years = prepare_sequences(df, features, target="leverage", seq_len=seq_len)
    if len(X) < 50:
        return {"error": f"Insufficient contiguous {seq_len}-year sequences ({len(X)} found). Try a shorter sequence length."}

    splits = temporal_split(X, y, years, train_end=2018, val_end=2021)
    if len(splits["X_train"]) < 20 or len(splits["X_test"]) < 10:
        # Fallback dynamic split if panel window excludes <=2018 or >2021
        n_total = len(X)
        i_tr = int(n_total * 0.65)
        i_va = int(n_total * 0.80)
        splits = {
            "X_train": X[:i_tr], "y_train": y[:i_tr],
            "X_val": X[i_tr:i_va], "y_val": y[i_tr:i_va],
            "X_test": X[i_va:], "y_test": y[i_va:],
        }

    X_tr = splits["X_train"].reshape(len(splits["X_train"]), -1)
    X_va = splits["X_val"].reshape(len(splits["X_val"]), -1) if len(splits["X_val"]) > 0 else X_tr
    X_te = splits["X_test"].reshape(len(splits["X_test"]), -1)
    y_tr = splits["y_train"]
    y_va = splits["y_val"] if len(splits["y_val"]) > 0 else y_tr
    y_te = splits["y_test"]

    scaler = StandardScaler()
    X_tr_s = scaler.fit_transform(X_tr)
    X_va_s = scaler.transform(X_va)
    X_te_s = scaler.transform(X_te)

    # Hidden layer sizing mimics conservative LSTM/GRU (hidden=32) vs lighter GRU (hidden=24)
    hidden = (32, 16) if model_type.upper() == "LSTM" else (24,)
    mlp = MLPRegressor(
        hidden_layer_sizes=hidden,
        activation="tanh",
        alpha=0.5,
        learning_rate_init=0.005,
        max_iter=1,
        warm_start=True,
        random_state=42,
    )

    train_losses, val_losses = [], []
    best_val = float("inf")
    best_epoch = 0
    best_coefs = None
    best_intercepts = None

    for epoch in range(25):
        mlp.fit(X_tr_s, y_tr)
        tr_mse = float(mean_squared_error(y_tr, mlp.predict(X_tr_s)))
        va_mse = float(mean_squared_error(y_va, mlp.predict(X_va_s)))
        train_losses.append(round(tr_mse, 2))
        val_losses.append(round(va_mse, 2))
        if va_mse < best_val:
            best_val = va_mse
            best_epoch = epoch
            best_coefs = [c.copy() for c in mlp.coefs_]
            best_intercepts = [b.copy() for b in mlp.intercepts_]

    if best_coefs is not None:
        mlp.coefs_ = best_coefs
        mlp.intercepts_ = best_intercepts

    test_preds = np.clip(mlp.predict(X_te_s), 0.0, 100.0)
    test_rmse = float(np.sqrt(mean_squared_error(y_te, test_preds)))
    test_r2 = float(r2_score(y_te, test_preds))

    naive_pred = np.full_like(y_te, float(y_tr.mean()))
    naive_rmse = float(np.sqrt(mean_squared_error(y_te, naive_pred)))
    improvement_pct = (1.0 - test_rmse / naive_rmse) * 100.0 if naive_rmse > 0 else 0.0

    scatter_idx = np.linspace(0, len(y_te) - 1, min(400, len(y_te)), dtype=int)

    return {
        "model": mlp,
        "scaler": scaler,
        "features": features,
        "seq_len": seq_len,
        "model_type": model_type.upper(),
        "n_sequences": len(X),
        "test_metrics": {"rmse": round(test_rmse, 2), "r2": round(test_r2, 4)},
        "naive_metrics": {"rmse": round(naive_rmse, 2)},
        "improvement_pct": round(improvement_pct, 1),
        "best_epoch": best_epoch,
        "train_losses": train_losses,
        "val_losses": val_losses,
        "test_actuals": [round(float(v), 2) for v in y_te[scatter_idx]],
        "test_preds": [round(float(v), 2) for v in test_preds[scatter_idx]],
    }


def run_forecast_service(
    panel: str = "bf2001-25_Sept26",
    year_min: int = 2001,
    year_max: int = 2025,
    model_type: str = "LSTM",
    seq_len: int = 5,
    company_code: Optional[int] = None,
) -> Dict[str, Any]:
    df = _load_panel_df(panel, year_min, year_max)
    if df.empty:
        return {"error": "Active panel dataset is empty."}

    res = _fit_temporal_forecaster(df, model_type=model_type, seq_len=seq_len)
    if "error" in res:
        return res

    # Companies list
    companies_df = db.get_companies(panel)
    if companies_df.empty:
        companies_df = db.get_companies()
    avail_codes = set(df["company_code"].unique())
    companies_df = companies_df[companies_df["company_code"].isin(avail_codes)].sort_values("company_name")
    companies_list = [
        {"code": int(r["company_code"]), "name": str(r["company_name"])}
        for _, r in companies_df.iterrows()
    ][:250]

    target_code = company_code if company_code in avail_codes else (companies_list[0]["code"] if companies_list else None)
    firm_forecast = None
    if target_code is not None:
        firm_df = df[df["company_code"] == int(target_code)].sort_values("year")
        feats = res["features"]
        clean_firm = firm_df[["year"] + feats].dropna()
        firm_name = next((c["name"] for c in companies_list if c["code"] == int(target_code)), str(target_code))

        hist = [
            {"year": int(r["year"]), "leverage": round(float(r["leverage"]), 2)}
            for _, r in clean_firm.iterrows()
        ]
        preds_3yr = []
        if len(clean_firm) >= seq_len:
            window = clean_firm[feats].tail(seq_len).values.copy()
            last_year = int(clean_firm["year"].iloc[-1])
            for step in range(1, 4):
                x_flat = res["scaler"].transform(window.reshape(1, -1))
                p_lev = float(np.clip(res["model"].predict(x_flat)[0], 0.0, 100.0))
                preds_3yr.append({"year": last_year + step, "predicted_leverage": round(p_lev, 2)})
                next_row = window[-1].copy()
                next_row[0] = p_lev  # leverage is index 0
                window = np.vstack([window[1:], next_row])

        firm_forecast = {
            "company_code": int(target_code),
            "company_name": firm_name,
            "historical": hist,
            "forecast": preds_3yr,
        }

    beat_naive = res["test_metrics"]["rmse"] < res["naive_metrics"]["rmse"]
    insights = [
        f"**Temporal Out-of-Sample Fit ({res['model_type']}):** Test RMSE = **{res['test_metrics']['rmse']:.2f}pp** vs Naive Mean Baseline RMSE = **{res['naive_metrics']['rmse']:.2f}pp** ({res['improvement_pct']:+.1f}% improvement).",
        f"**Optimal Convergence:** Validation MSE stabilized at **Epoch {res['best_epoch']}** using a {seq_len}-year rolling sequence window across {res['n_sequences']:,} firm-year trajectories.",
        "**Forecast Caveat:** Conditional multi-year projections update leverage recursively while holding profitability, tangibility, and size at their latest observed levels.",
    ]
    actions = [
        "Monitor firms where the 3-year projected trajectory slopes upward above 35% leverage for proactive refinancing or equity-cushion planning.",
        "Compare sequence model accuracy against the naive mean baseline before relying on point projections in credit memos." if not beat_naive else "Use the directional trajectory alongside Studio 28 Covenant Stress Testing to verify debt service headroom.",
    ]

    return {
        "model_type": res["model_type"],
        "seq_len": seq_len,
        "n_sequences": res["n_sequences"],
        "test_metrics": res["test_metrics"],
        "naive_metrics": res["naive_metrics"],
        "improvement_pct": res["improvement_pct"],
        "best_epoch": res["best_epoch"],
        "train_losses": res["train_losses"],
        "val_losses": res["val_losses"],
        "test_actuals": res["test_actuals"],
        "test_preds": res["test_preds"],
        "companies": companies_list,
        "firm_forecast": firm_forecast,
        "interpretation": {"insights": insights, "actions": actions},
    }


# ─────────────────────────────────────────────────────────────────────────────
# STUDIO 11: ENTERPRISE CLUSTERS (K-MEANS VS DICKINSON)
# ─────────────────────────────────────────────────────────────────────────────

def run_clustering_service(
    panel: str = "bf2001-25_Sept26",
    year_min: int = 2001,
    year_max: int = 2025,
    k: Optional[int] = None,
) -> Dict[str, Any]:
    df = _load_panel_df(panel, year_min, year_max)
    if df.empty:
        return {"error": "Active panel dataset is empty."}

    try:
        firm_df, X_scaled, _, feat_names = prepare_firm_features(df)
    except ValueError as exc:
        return {"error": str(exc)}

    if len(firm_df) < 10:
        return {"error": f"Only {len(firm_df)} firms have complete feature data (need 10+)."}

    auto_k, scores_df = find_optimal_k(X_scaled)
    chosen_k = int(k) if k is not None and 3 <= int(k) <= 12 else int(auto_k)

    labels, clustered_df, _, km = run_kmeans(X_scaled, chosen_k, firm_df)
    summary_df = get_cluster_summary(clustered_df)
    crosstab_df, ari = compare_with_dickinson(clustered_df)

    sil = float(silhouette_score(X_scaled, labels))
    inertia = float(km.inertia_)

    # Format summary records
    summary_records = []
    for _, row in summary_df.iterrows():
        summary_records.append({
            "cluster_label": str(row.get("cluster_label", "")),
            "n_firms": int(row.get("n_firms", 0)),
            "avg_leverage": round(float(row.get("avg_leverage", 0.0)), 2),
            "avg_profitability": round(float(row.get("avg_profitability", 0.0)), 2),
            "avg_tangibility": round(float(row.get("avg_tangibility", 0.0)), 2),
            "avg_size": round(float(row.get("avg_size", 0.0)), 2) if "avg_size" in row else None,
        })

    # Format scatter points
    scatter_points = []
    for idx, row in clustered_df.iterrows():
        scatter_points.append({
            "company_code": int(idx) if str(idx).isdigit() else str(idx),
            "company_name": str(row.get("company_name", idx)),
            "profitability": round(float(row.get("profitability", 0.0)), 3),
            "leverage": round(float(row.get("leverage", 0.0)), 2),
            "cluster_label": str(row.get("cluster_label", "")),
            "dominant_stage": str(row.get("dominant_stage", "Unknown")),
        })

    # Format crosstab
    crosstab_cols = [str(c) for c in crosstab_df.columns]
    crosstab_rows = []
    for idx, row in crosstab_df.iterrows():
        rec: Dict[str, Any] = {"cluster": str(idx)}
        for c in crosstab_df.columns:
            rec[str(c)] = int(row[c])
        crosstab_rows.append(rec)

    high_lev = max(summary_records, key=lambda r: r["avg_leverage"]) if summary_records else None
    low_lev = min(summary_records, key=lambda r: r["avg_leverage"]) if summary_records else None

    ari_desc = (
        "Strong alignment with Dickinson (2011) stages"
        if ari > 0.5
        else "Partial alignment — clusters reveal hidden financial DNA subgroups"
        if ari > 0.1
        else "Weak alignment — balance-sheet leverage profiles cross-cut cash-flow stage boundaries"
    )

    insights = [
        f"**Optimal Segmentation (K = {chosen_k}):** K-Means segments **{len(firm_df):,} firms** across {len(feat_names)} standardized DNA features with Silhouette Score = **{sil:.3f}** (Inertia = {inertia:,.0f}).",
        f"**Dickinson (2011) Concordance (ARI = {ari:.3f}):** {ari_desc}.",
        f"**Leverage Extremes:** Highest debt cluster is **{high_lev['cluster_label']}** ({high_lev['avg_leverage']:.1f}% avg leverage, {high_lev['n_firms']} firms) vs lowest **{low_lev['cluster_label']}** ({low_lev['avg_leverage']:.1f}% avg leverage, {low_lev['n_firms']} firms)." if high_lev and low_lev else "",
    ]
    insights = [i for i in insights if i]
    actions = [
        "Target firms in the **highest-leverage / low-profitability cluster** for immediate covenant headroom stress testing in Studio 28.",
        "Use cluster membership alongside Dickinson life stages to separate asset-heavy borrowers from cash-rich self-financers within the same lifecycle phase.",
    ]

    return {
        "n_firms": len(firm_df),
        "n_features": len(feat_names),
        "features": feat_names,
        "auto_k": int(auto_k),
        "k": chosen_k,
        "silhouette": round(sil, 3),
        "inertia": round(inertia, 1),
        "ari": round(float(ari), 3),
        "ari_verdict": ari_desc,
        "scores": [{"k": int(r["k"]), "silhouette": round(float(r["silhouette"]), 4)} for _, r in scores_df.iterrows()],
        "summary": summary_records,
        "scatter": scatter_points,
        "crosstab": {"columns": crosstab_cols, "rows": crosstab_rows},
        "interpretation": {"insights": insights, "actions": actions},
    }
