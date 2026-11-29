"""Centralized, dynamic deployment configuration helper.

Strictly zero-hardcoding:
- Auto-discovers repo root, candidates, and staging directories dynamically.
- Auto-discovers GCP project and region from CLI, env vars, or gcloud config.
- Queries service URLs dynamically from Cloud Run APIs.
- Performs SQLite database validation using CMIE baseline integrity rules.
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
from pathlib import Path
from typing import Any

GCLOUD_BIN = shutil.which("gcloud") or shutil.which("gcloud.cmd") or "gcloud"


def get_repo_root() -> Path:
    """Return the absolute Path to the ProfSurProject repository root."""
    return Path(__file__).resolve().parent.parent


def get_gcloud_config_value(property_name: str) -> str:
    """Read a property value from active gcloud config."""
    try:
        res = subprocess.run(
            [GCLOUD_BIN, "config", "get-value", property_name],
            capture_output=True,
            text=True,
            check=False,
        )
        val = res.stdout.strip()
        if val and "(unset)" not in val.lower() and "error" not in val.lower():
            return val
    except Exception:
        pass
    return ""


def resolve_gcp_project(cli_arg: str | None = None) -> str:
    """Resolve active GCP project from CLI, environment, or gcloud config."""
    if cli_arg and cli_arg.strip():
        return cli_arg.strip()

    env_val = os.environ.get("GCP_PROJECT") or os.environ.get("GOOGLE_CLOUD_PROJECT")
    if env_val and env_val.strip():
        return env_val.strip()

    cfg_val = get_gcloud_config_value("project")
    if cfg_val:
        return cfg_val

    raise ValueError(
        "GCP Project is not configured. Please supply --project <PROJECT_ID>, "
        "set the GCP_PROJECT environment variable, or run 'gcloud config set project <PROJECT_ID>'."
    )


def resolve_gcp_region(cli_arg: str | None = None, default: str = "us-east1") -> str:
    """Resolve active GCP region from CLI, environment, gcloud config, or default."""
    if cli_arg and cli_arg.strip():
        return cli_arg.strip()

    env_val = os.environ.get("GCP_REGION") or os.environ.get("CLOUD_RUN_REGION")
    if env_val and env_val.strip():
        return env_val.strip()

    cfg_val = get_gcloud_config_value("run/region")
    if cfg_val:
        return cfg_val

    return default


def resolve_platform_paths() -> dict[str, Path]:
    """Resolve workspace and candidate directory paths dynamically."""
    root = get_repo_root()
    parent = root.parent

    profsur_candidate = Path(
        os.environ.get("PROFSUR_CANDIDATE_DIR")
        or (parent / "Platform_Candidates" / "profsur_candidate")
    )
    yash_candidate = Path(
        os.environ.get("YASH_CANDIDATE_DIR")
        or (parent / "Platform_Candidates" / "yash224_candidate")
    )
    unified_stage_dir = Path(
        os.environ.get("GCP_UNIFIED_STAGE_DIR")
        or (parent / "Platform_Candidates" / "gcp_unified_deploy")
    )
    yash_valuation_db = Path(
        os.environ.get("YASH_VALUATION_DB")
        or (parent / "Yash224" / "data" / "valuation.db")
    )
    profsur_stage_dir = Path(
        os.environ.get("PROFSUR_STAGE_DIR")
        or (parent / "Platform_Candidates" / "profsur_react_stage")
    )

    return {
        "repo_root": root,
        "profsur_candidate": profsur_candidate,
        "yash_candidate": yash_candidate,
        "unified_stage_dir": unified_stage_dir,
        "yash_valuation_db": yash_valuation_db,
        "profsur_stage_dir": profsur_stage_dir,
    }


def query_service_url(
    service_name: str,
    project: str,
    region: str,
    tag: str | None = None,
) -> str:
    """Query live Cloud Run service URL dynamically via gcloud CLI."""
    cmd = [
        GCLOUD_BIN,
        "run",
        "services",
        "describe",
        service_name,
        "--region",
        region,
        "--project",
        project,
        "--format",
        "json",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    svc = json.loads(res.stdout)

    if tag:
        for entry in svc.get("status", {}).get("traffic", []):
            if entry.get("tag") == tag and entry.get("url"):
                return entry["url"]

    url = svc.get("status", {}).get("url")
    if not url:
        raise RuntimeError(f"Could not retrieve status.url for service '{service_name}'")
    return url


def verify_cmie_db_integrity(db_path: Path) -> dict[str, Any]:
    """Verify CMIE database integrity and row constraints dynamically."""
    if not db_path.exists():
        raise FileNotFoundError(f"Database file does not exist: {db_path}")

    import hashlib

    hasher = hashlib.sha256()
    with open(db_path, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    current_sha256 = hasher.hexdigest()

    conn = sqlite3.connect(str(db_path))
    try:
        cur = conn.cursor()
        cur.execute("PRAGMA integrity_check;")
        integrity = cur.fetchall()
        if not integrity or integrity[0][0] != "ok":
            raise ValueError(f"SQLite PRAGMA integrity_check failed for {db_path}: {integrity}")

        # Check core CMIE tables: financials and ownership
        for table in ("financials", "ownership"):
            coverage = cur.execute(
                f"SELECT vintage, COUNT(*), MIN(year), MAX(year) FROM {table} GROUP BY vintage ORDER BY vintage"
            ).fetchall()
            if not coverage:
                raise ValueError(f"CMIE table '{table}' has no vintage coverage")

            missing, orphans = cur.execute(
                "SELECT COUNT(CASE WHEN f.company_code IS NULL OR f.year IS NULL "
                "OR TRIM(COALESCE(f.vintage, '')) = '' THEN 1 END), "
                "COUNT(CASE WHEN f.company_code IS NOT NULL AND c.company_code IS NULL "
                f"THEN 1 END) FROM {table} AS f LEFT JOIN companies AS c "
                "ON c.company_code = f.company_code"
            ).fetchone()

            if missing > 0:
                raise ValueError(f"CMIE table '{table}' has {missing} rows with null/missing keys")
            if orphans > 0:
                raise ValueError(f"CMIE table '{table}' has {orphans} orphaned records not in companies")

            duplicates = cur.execute(
                f"SELECT COUNT(*) FROM (SELECT 1 FROM {table} GROUP BY company_code, year, vintage HAVING COUNT(*) > 1)"
            ).fetchone()[0]
            if duplicates > 0:
                raise ValueError(f"CMIE table '{table}' has {duplicates} duplicate key groups")

        cur.execute("SELECT count(*) FROM sqlite_master WHERE type='table';")
        table_count = cur.fetchone()[0]
    finally:
        conn.close()

    return {
        "path": str(db_path),
        "sha256": current_sha256,
        "table_count": table_count,
        "integrity": "ok",
    }
