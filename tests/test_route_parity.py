"""
Automated Route Parity Contract Tests
Verifies parity between config/routes.json, frontend-react/vite.config.ts, and nginx.conf.
Prevents architectural drift between Local Development and GCP Cloud Run.
"""

import json
import re
from pathlib import Path
import pytest
from scripts.deploy_config import resolve_platform_paths, get_repo_root

def test_routes_manifest_schema():
    repo_root = get_repo_root()
    manifest_path = repo_root / "config" / "routes.json"
    assert manifest_path.exists(), f"Missing canonical routing manifest: {manifest_path}"

    with open(manifest_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    assert "version" in data
    assert "routes" in data
    prefixes = [r["prefix"] for r in data["routes"]]

    # Invariant: Precedence order must be strictly preserved
    assert "/api/pre-ipo/kg" in prefixes
    assert "/api/pre-ipo" in prefixes
    assert "/api/v1/pre-ipo" in prefixes
    assert "/api/v1/export" in prefixes
    assert "/api" in prefixes
    assert "/pre-ipo" in prefixes

    kg_idx = prefixes.index("/api/pre-ipo/kg")
    pre_ipo_idx = prefixes.index("/api/pre-ipo")
    v1_pre_ipo_idx = prefixes.index("/api/v1/pre-ipo")
    v1_export_idx = prefixes.index("/api/v1/export")
    api_idx = prefixes.index("/api")

    assert kg_idx < pre_ipo_idx < api_idx, "Route precedence violated: /api/pre-ipo/kg must precede /api/pre-ipo which must precede /api"
    assert v1_pre_ipo_idx < api_idx, "Route precedence violated: /api/v1/pre-ipo must precede generic /api"
    assert v1_export_idx < api_idx, "Route precedence violated: /api/v1/export must precede generic /api"

def test_vite_proxy_parity():
    repo_root = get_repo_root()
    vite_config_path = repo_root / "frontend-react" / "vite.config.ts"
    assert vite_config_path.exists(), f"Missing Vite config: {vite_config_path}"

    content = vite_config_path.read_text(encoding="utf-8")

    # Assert proxy targets exist in vite.config.ts
    assert "'/api/pre-ipo/kg'" in content or '"/api/pre-ipo/kg"' in content
    assert "'/api/pre-ipo'" in content or '"/api/pre-ipo"' in content
    assert "'/api/v1/pre-ipo'" in content or '"/api/v1/pre-ipo"' in content
    assert "'/api/v1/export'" in content or '"/api/v1/export"' in content
    assert "'/api'" in content or '"/api"' in content
    assert "'/pre-ipo'" in content or '"/pre-ipo"' in content

    # Assert targets
    assert "8000" in content, "ProfSur core backend port (8000) missing from vite proxy"
    assert "8011" in content, "Yash224 canonical backend port (8011) missing from vite proxy"
    assert "5177" in content, "Yash224 candidate UI port (5177) missing from vite proxy"

    # Assert SPA fallback guard is active
    assert "spaFallbackGuard" in content or "502" in content

def test_nginx_production_parity():
    paths = resolve_platform_paths()
    nginx_path = paths["unified_stage_dir"] / "nginx.conf"
    if not nginx_path.exists():
        pytest.skip(f"Nginx unified config not found at {nginx_path}")

    content = nginx_path.read_text(encoding="utf-8")

    # Assert locations exist in nginx.conf
    assert "location /api/pre-ipo/kg/" in content
    assert "location /api/pre-ipo/" in content
    assert "location /api/v1/pre-ipo/" in content
    assert "location /api/v1/export/" in content
    assert "location /api/" in content
    assert "location ^~ /pre-ipo/" in content

    # Assert proxy targets
    assert "proxy_pass http://127.0.0.1:8000;" in content
    assert "proxy_pass http://127.0.0.1:8011;" in content
