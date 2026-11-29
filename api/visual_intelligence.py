"""Bounded company-level annual observations for the listed-equity charts."""

import sqlite3
from contextlib import closing
from inspect import signature
from math import isfinite

import db

ANNUAL_FIELDS = (
    "pbit",
    "pbt",
    "interest_amt",
    "borrowings",
    "cash_holdings",
    "leverage",
    "ncfo",
    "ncfi",
    "ncff",
)


def _number(value):
    return float(value) if isinstance(value, (int, float)) and isfinite(value) else None


def annual_company_metrics(company_code, vintages, year_min, year_max):
    """Keep the stored source file, row vintage and unrounded reported values."""
    placeholders = ",".join("?" for _ in vintages)
    with closing(db.get_connection()) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            f"SELECT year,vintage,source_file,{','.join(ANNUAL_FIELDS)} FROM financials "
            f"WHERE company_code=? AND year BETWEEN ? AND ? AND vintage IN ({placeholders}) "
            "ORDER BY year,vintage",
            (company_code, year_min, year_max, *vintages),
        ).fetchall()
    observations = []
    for row in rows:
        values = {field: _number(row[field]) if row["source_file"] else None for field in ANNUAL_FIELDS}
        interest = values["interest_amt"]
        pbit, pbt = values["pbit"], values["pbt"]
        difference = None if pbit is None or pbt is None or interest is None else pbt - (pbit - interest)
        observations.append(
            {
                "year": row["year"],
                "vintage": row["vintage"],
                "source_file": row["source_file"],
                "values": values,
                "pbt_reconciliation": _number(difference),
            }
        )
    return observations


def annual_peer_cohort(company_code, vintages, year_min, year):
    """Compare peers using reported classifications and a single vintage and fiscal year."""
    import numpy as np

    placeholders = ",".join("?" for _ in vintages)
    with closing(db.get_connection()) as conn, conn:
        conn.row_factory = sqlite3.Row
        conn.execute("BEGIN")
        if (
            not conn.execute(
                "SELECT count(*) FROM sqlite_schema WHERE name IN ('cmie_company_classification','cmie_annual_source')"
            ).fetchone()[0]
            == 2
        ):
            return None
        target = conn.execute(
            "SELECT g.industry_group,g.vintage,s.source_file FROM cmie_company_classification g "
            "JOIN cmie_annual_source s ON s.vintage=g.vintage AND s.field='industry_group' "
            f"WHERE g.company_code=? AND g.year=? AND g.vintage IN ({placeholders}) "
            "AND trim(g.industry_group)<>'' AND trim(s.source_file)<>'' "
            "AND trim(s.source_column)<>'' AND length(s.sha256)=64 AND lower(s.sha256) NOT GLOB '*[^0-9a-f]*'",
            (company_code, year, *vintages),
        ).fetchone()
        if target is None:
            return None
        vintage = target["vintage"]
        cohort_rows = conn.execute(
            "SELECT f.company_code,c.company_name,f.leverage,f.source_file "
            "FROM cmie_company_classification g JOIN financials f USING (company_code,year,vintage) "
            "JOIN companies c USING (company_code) "
            "WHERE g.year=? AND g.vintage=? AND g.industry_group=? "
            "ORDER BY f.company_code",
            (year, vintage, target["industry_group"]),
        ).fetchall()
        cohort = [
            {
                "company_code": row["company_code"],
                "company_name": row["company_name"],
                "value": _number(row["leverage"]),
            }
            for row in cohort_rows
            if row["source_file"] and _number(row["leverage"]) is not None
        ]
        focal = next((row for row in cohort if row["company_code"] == company_code), None)
        peers = [row for row in cohort if row["company_code"] != company_code]
        percentiles = (
            np.quantile([row["value"] for row in peers], [0.10, 0.25, 0.50, 0.75, 0.90]).tolist() if peers else []
        )

        selected = [company_code, *[row["company_code"] for row in peers[:4]]]
        comparison = conn.execute(
            "SELECT company_code,year,pbit FROM financials "
            f"WHERE vintage=? AND year BETWEEN ? AND ? AND company_code IN ({','.join('?' for _ in selected)}) "
            "AND trim(source_file)<>'' ORDER BY company_code,year",
            (vintage, year_min, year, *selected),
        ).fetchall()
    reported = {code: {} for code in selected}
    for row in comparison:
        reported[row["company_code"]][row["year"]] = _number(row["pbit"])
    first_common = next(
        (
            fy
            for fy in range(year_min, year)
            if all(reported[code].get(fy) is not None and reported[code][fy] > 0 for code in selected)
        ),
        None,
    )
    rebased = []
    if (
        first_common is not None
        and len(selected) > 1
        and any(row["company_code"] == company_code for row in cohort_rows)
    ):
        names = {row["company_code"]: row["company_name"] for row in cohort_rows}
        for code in selected:
            base = reported[code][first_common]
            rebased.append(
                {
                    "company_code": code,
                    "company_name": names[code],
                    "values": [
                        _number(100 * reported[code][fy] / base) if reported[code].get(fy) is not None else None
                        for fy in range(first_common, year + 1)
                    ],
                }
            )
    return {
        "industry_group": target["industry_group"],
        "classification_source": target["source_file"],
        "vintage": vintage,
        "year": year,
        "focal": focal,
        "peers": peers,
        "percentiles": percentiles,
        "base_year": first_common,
        "rebased": rebased,
    }


def serial_diagnostics(rows):
    """Estimate lag diagnostics on a single contiguous annual series."""
    import numpy as np
    from statsmodels.tsa.stattools import acf, pacf

    if not rows:
        return None
    ordered = sorted(rows, key=lambda row: row["year"])
    if len({row["year"] for row in ordered}) != len(ordered):
        return None
    last = ordered[-1]
    recent = []
    for row in reversed(ordered):
        if (
            row["year"] != last["year"] - len(recent)
            or row["vintage"] != last["vintage"]
            or _number(row["value"]) is None
        ):
            break
        recent.append(row)
    recent.reverse()
    values = np.asarray([row["value"] for row in recent])
    if len(values) < 8 or np.ptp(values) == 0:
        return None
    nlags = min(8, len(values) // 2 - 1)
    return_options = {"result_object": False} if "result_object" in signature(acf).parameters else {}
    acf_values, acf_ci = acf(values, nlags=nlags, alpha=0.05, fft=False, bartlett_confint=True, **return_options)
    pacf_values, pacf_ci = pacf(values, nlags=nlags, alpha=0.05, method="ywm")

    def lags(estimates, intervals):
        return [
            {
                "lag": lag,
                "value": _number(estimate),
                "lower": _number(low - estimate),
                "upper": _number(high - estimate),
            }
            for lag, (estimate, (low, high)) in enumerate(zip(estimates, intervals, strict=True))
            if lag
        ]

    return {
        "vintage": last["vintage"],
        "observations": recent,
        "acf": lags(acf_values, acf_ci),
        "pacf": lags(pacf_values, pacf_ci),
    }


def leverage_diagnostics(rows):
    """Fit an independent AR(1) benchmark and publish its prediction intervals."""
    from statsmodels.tsa.ar_model import AutoReg

    result = serial_diagnostics(
        [{"year": row["year"], "vintage": row["vintage"], "value": row["values"]["leverage"]} for row in rows]
    )
    if result is None:
        return None
    observations = result["observations"]
    prediction = (
        AutoReg([row["value"] for row in observations], lags=1)
        .fit()
        .get_prediction(start=len(observations), end=len(observations) + 2)
    )
    last_year = observations[-1]["year"]
    intervals = {level: prediction.conf_int(alpha=(100 - level) / 100) for level in (50, 80, 95)}
    result["forecast"] = [
        {
            "year": last_year + step + 1,
            "value": _number(estimate),
            "intervals": {
                str(level): [_number(value) for value in interval[step]] for level, interval in intervals.items()
            },
        }
        for step, estimate in enumerate(prediction.predicted_mean)
    ]
    return result


def workbench_residual_diagnostics(frame, fitted, company_code, panel):
    """Use the fitted model's residual index to identify the company's annual series."""
    result = fitted.get("result_obj")
    if result is None:
        return None
    company_rows = frame.loc[frame["company_code"] == company_code]
    if company_rows["year"].duplicated().any() or ("vintage" not in company_rows and panel == "latest"):
        return None
    residuals = getattr(result, "resids", None)
    if residuals is not None:
        if company_code not in residuals.index.get_level_values("company_code"):
            return None
        residuals = residuals.xs(company_code, level="company_code")
        company_rows = company_rows.set_index("year", drop=False)
    else:
        residuals = result.resid
    if not residuals.index.is_unique or not company_rows.index.is_unique:
        return None
    rows = []
    for key in company_rows.index.intersection(residuals.index):
        row = company_rows.loc[key]
        rows.append(
            {
                "year": int(row["year"]),
                "vintage": str(row["vintage"]) if "vintage" in row else panel,
                "value": _number(residuals.loc[key]),
            }
        )
    return serial_diagnostics(rows)
