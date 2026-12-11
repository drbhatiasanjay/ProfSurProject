"""Assemble a unified ProfSur and Yash224 container from reviewed inputs."""

from __future__ import annotations

import argparse
import filecmp
import json
from hashlib import sha256
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

# Ensure repo root is on sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.deploy_config import (
    GCLOUD_BIN,
    get_repo_root,
    query_service_url,
    resolve_gcp_project,
    resolve_gcp_region,
    resolve_platform_paths,
    verify_cmie_db_integrity,
)
from scripts.unified_release_checks import database_identity, file_sha256, verify_version

CANARY_TAG = "candidate"


def run(
    cmd: list[str] | str,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    shell: bool = False,
) -> subprocess.CompletedProcess[str]:
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    label = cmd if isinstance(cmd, str) else " ".join(cmd)
    print(f"\n>>> {label}", flush=True)
    res = subprocess.run(cmd, cwd=cwd, env=merged_env, shell=shell, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Command failed ({res.returncode}): {label}")
    return res


def sync_dir(src: Path, dst: Path) -> None:
    """Safely synchronize a directory without breaking active locks."""
    dst.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        src,
        dst,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(
            "__pycache__",
            "*.pyc",
            ".pytest_cache",
            "node_modules",
            ".venv",
            ".env",
            "secrets*.toml",
            "*.duckdb",
            "*.duckdb.wal",
        ),
    )


def sync_profsur_to_candidate(profsur_src: Path, cand_dst: Path) -> None:
    print(f"[sync] Synchronizing latest ProfSurProject code from {profsur_src} -> {cand_dst}...", flush=True)
    for folder in ("api", "models", "cmie", "components", "data", "utils"):
        src = profsur_src / folder
        if src.exists():
            sync_dir(src, cand_dst / folder)

    fe_src = profsur_src / "frontend-react" / "src"
    cand_fe_src = cand_dst / "frontend-react" / "src"
    if fe_src.exists():
        sync_dir(fe_src, cand_fe_src)
    for runtime_file in ("auth.py", "db.py", "graph_bridge.py", "graph_builder.py", "helpers.py", "load_to_db.py"):
        shutil.copy2(profsur_src / runtime_file, cand_dst / runtime_file)
    for build_file in ("package.json", "package-lock.json", "vite.config.ts", "tsconfig.json", "index.html"):
        shutil.copy2(fe_src.parent / build_file, cand_fe_src.parent / build_file)
    print("  [sync] ProfSurProject synchronization complete.")


def sync_yash_to_candidate(yash_src: Path, cand_dst: Path) -> None:
    """Synchronize latest committed code from Yash224 to yash224_candidate."""
    if not yash_src.exists():
        print(f"Warning: Yash224 source directory not found at {yash_src}, skipping sync.")
        return

    print(f"[sync] Synchronizing latest Yash224 code from {yash_src} -> {cand_dst}...", flush=True)

    # 1. Sync backend modules
    for folder in ("api", "models", "backend_engine", "data"):
        src = yash_src / folder
        if src.exists():
            sync_dir(src, cand_dst / folder)

    # 2. Sync frontend src and tests
    yash_fe_src = yash_src / "frontend" / "src"
    cand_fe_src = cand_dst / "frontend" / "src"
    if yash_fe_src.exists():
        sync_dir(yash_fe_src, cand_fe_src)

    yash_fe_tests = yash_src / "frontend" / "tests"
    cand_fe_tests = cand_dst / "frontend" / "tests"
    if yash_fe_tests.exists():
        sync_dir(yash_fe_tests, cand_fe_tests)

    for name in ("package.json", "package-lock.json", "vite.config.ts", "tsconfig.json", "index.html"):
        shutil.copy2(yash_fe_src.parent / name, cand_fe_src.parent / name)

    # 3. Ensure HeaderTicker.tsx has the clean dynamic gateway link with zero hardcoded URLs
    ticker_file = cand_fe_src / "components" / "HeaderTicker.tsx"
    if ticker_file.exists():
        ticker_txt = ticker_file.read_text(encoding="utf-8")
        clean_fn = """  const getWorkspaceUrl = (): string => {
    const envUrl = (import.meta as any).env?.VITE_GATEWAY_URL;
    if (envUrl) return envUrl;
    return '/?workspace=gateway';
  };"""
        ticker_txt = re.sub(
            r"const getWorkspaceUrl = \(\): string => \{[\s\S]*?\n  \};",
            clean_fn.strip(),
            ticker_txt,
        )
        ticker_file.write_text(ticker_txt, encoding="utf-8")
        print("  [patch] Injected clean dynamic gateway link into HeaderTicker.tsx")

    # 4. Overlay FIBO Knowledge Graph Studio and 13 KG components from ProfSurProject
    profsur_root = Path(__file__).resolve().parent.parent
    profsur_kg_vault = profsur_root / "frontend" / "src" / "components" / "vaults" / "KnowledgeGraphStudioVault.tsx"
    profsur_kg_dir = profsur_root / "frontend" / "src" / "components" / "vaults" / "kg"

    cand_vaults_dir = cand_fe_src / "components" / "vaults"
    cand_kg_dir = cand_vaults_dir / "kg"

    if profsur_kg_vault.exists():
        shutil.copy2(profsur_kg_vault, cand_vaults_dir / "KnowledgeGraphStudioVault.tsx")
        print("  [kg-overlay] Overlaid KnowledgeGraphStudioVault.tsx (1106 lines) from ProfSurProject")

    if profsur_kg_dir.exists():
        cand_kg_dir.mkdir(parents=True, exist_ok=True)
        sync_dir(profsur_kg_dir, cand_kg_dir)
        print("  [kg-overlay] Overlaid 13 FIBO KG components from ProfSurProject/frontend/src/components/vaults/kg")

    # 5. Ensure terminal.ts has bi-temporal and KG types
    types_file = cand_fe_src / "types" / "terminal.ts"
    if types_file.exists():
        types_txt = types_file.read_text(encoding="utf-8")
        if "TemporalGraphDiffResult" not in types_txt:
            profsur_types_file = profsur_root / "frontend" / "src" / "types" / "terminal.ts"
            if profsur_types_file.exists():
                profsur_types_txt = profsur_types_file.read_text(encoding="utf-8")
                # Extract Milestone 19 block
                m19_idx = profsur_types_txt.find("// MILESTONE 19: BI-TEMPORAL KNOWLEDGE GRAPH CONTRACTS")
                if m19_idx != -1:
                    m19_block = profsur_types_txt[m19_idx:]
                    types_file.write_text(types_txt + "\n\n" + m19_block, encoding="utf-8")
                    print("  [kg-overlay] Appended Milestone 19 Bi-Temporal types to types/terminal.ts")

    # 6. Ensure dataService.ts has full KG API functions and interfaces
    ds_file = cand_fe_src / "services" / "dataService.ts"
    if ds_file.exists():
        ds_txt = ds_file.read_text(encoding="utf-8")
        if "TemporalGraphDiffResult" not in ds_txt:
            ds_txt = "import type { TemporalGraphMutation, TemporalGraphDiffResult } from '../types/terminal';\n" + ds_txt
        if "simulateContagion" not in ds_txt:
            profsur_ds_file = profsur_root / "frontend" / "src" / "services" / "dataService.ts"
            if profsur_ds_file.exists():
                profsur_ds_txt = profsur_ds_file.read_text(encoding="utf-8")
                fn_idx = profsur_ds_txt.find("// Milestone 14: Cross-Section Contagion & Shock Simulation Engine")
                if fn_idx != -1:
                    fn_block = profsur_ds_txt[fn_idx:]
                    ds_txt = ds_txt + "\n\n" + fn_block
                    print("  [kg-overlay] Appended full Milestone 14-19 KG client suite to services/dataService.ts")
        ds_file.write_text(ds_txt, encoding="utf-8")

    # 7. Wire KnowledgeGraphStudioVault into App.tsx (replace KNOWLEDGE_GRAPH_SOURCE_UNAVAILABLE)
    cand_app_file = cand_fe_src / "App.tsx"
    if cand_app_file.exists():
        app_txt = cand_app_file.read_text(encoding="utf-8")
        if "TerminalErrorBoundary" not in app_txt:
            app_txt = "import { TerminalErrorBoundary } from './components/shared/TerminalErrorBoundary';\n" + app_txt
        if "KnowledgeGraphStudioVault" not in app_txt:
            app_txt = "import { KnowledgeGraphStudioVault } from './components/vaults/KnowledgeGraphStudioVault';\n" + app_txt
        
        # Replace fallback placeholder with full KG view
        kg_target = re.search(r"\{(?P<panel_view>contentView|activeView) === 'knowledge_graph' \? \([\s\S]*?\) : \(", app_txt)
        if kg_target and "KNOWLEDGE_GRAPH_SOURCE_UNAVAILABLE" in kg_target.group(0):
            kg_replacement = """{activeView === 'knowledge_graph' ? (
            <main ref={mainScrollRef} className="flex-1 p-3 lg:p-4 overflow-y-auto min-h-0 h-full flex flex-col bg-[#070B11]">
              <div className="w-full flex-1 flex flex-col space-y-3 min-h-0">
                <div className="rounded-xl border border-indigo-500/40 bg-gradient-to-r from-indigo-950/70 via-[#0E1522] to-cyan-950/60 p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3 shadow-lg shrink-0">
                  <div className="flex items-center gap-3">
                    <div className="w-8 h-8 rounded-lg bg-indigo-600/30 border border-indigo-500/60 flex items-center justify-center text-indigo-300 font-mono font-bold text-xs">
                      KG
                    </div>
                    <div>
                      <div className="text-xs font-bold font-mono text-slate-100 flex items-center gap-2">
                        <span>SECTION VI: FIBO KNOWLEDGE GRAPH &amp; ONTOLOGY WORKBENCH</span>
                        <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-950 text-emerald-400 border border-emerald-800 font-bold">FULL-PAGE VIEW</span>
                        <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-indigo-950 text-indigo-300 border border-indigo-800">PORT 5173 ONLINE</span>
                      </div>
                      <div className="text-[11px] text-slate-400 font-mono">
                        Dual Persona Studio · 25 Cypher Queries · 84 Canonical Formula Lineages · In-App PDF Bounding Box Drawer
                      </div>
                    </div>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <a
                      href="?vault=knowledge_graph"
                      className="px-3.5 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-mono text-xs font-bold flex items-center gap-1.5 transition-all shadow-md cursor-pointer"
                      title="Open Dedicated Knowledge Graph Studio Canvas"
                    >
                      <span>Open KG Studio Canvas</span>
                      <span>↗</span>
                    </a>
                  </div>
                </div>
                <div className="flex-1 min-h-[780px] w-full flex flex-col">
                  <TerminalErrorBoundary fallbackTitle="FIBO Knowledge Graph Studio">
                    <KnowledgeGraphStudioVault issuerSymbol={selectedSymbol} />
                  </TerminalErrorBoundary>
                </div>
              </div>
            </main>
          ) : ("""
            kg_replacement = kg_replacement.replace("activeView ===", f"{kg_target['panel_view']} ===", 1)
            app_txt = app_txt.replace(kg_target.group(0), kg_replacement, 1)
            cand_app_file.write_text(app_txt, encoding="utf-8")
            print("  [kg-overlay] Replaced placeholder with full KnowledgeGraphStudioVault in App.tsx")

    # 8. Copy missing backend KG models & version telemetry to candidate
    profsur_models = profsur_root / "models"
    cand_models = cand_dst / "models"
    for pyfile in yash_backend_overlays(profsur_models):
        if pyfile.exists():
            dst_target = cand_models / pyfile.name
            if not dst_target.exists():
                shutil.copy2(pyfile, dst_target)
                print(f"  [kg-overlay] Added candidate model: {pyfile.name}")

    # 9. Ensure candidate frontend has typed vite-env.d.ts
    cand_vite_env = cand_fe_src / "vite-env.d.ts"
    cand_vite_env.write_text(
        '/// <reference types="vite/client" />\n\n'
        'interface ImportMetaEnv {\n'
        '  readonly VITE_BUNDLE_VERSION?: string;\n'
        '  readonly VITE_BUNDLE_BUILT_AT?: string;\n'
        '  readonly VITE_BUNDLE_COMMIT?: string;\n'
        '  readonly VITE_PROFSUR_VERSION?: string;\n'
        '  readonly VITE_YASH_VERSION?: string;\n'
        '  readonly VITE_KG_VERSION?: string;\n'
        '  readonly VITE_GATEWAY_URL?: string;\n'
        '  readonly VITE_PRE_IPO_URL?: string;\n'
        '}\n\n'
        'interface ImportMeta {\n'
        '  readonly env: ImportMetaEnv;\n'
        '}\n',
        encoding="utf-8",
    )

    # 10. Inject live version chip into Yash224 HeaderTicker.tsx
    if ticker_file.exists():
        t_src = ticker_file.read_text(encoding="utf-8")
        if "YASH224 v3.5.2" not in t_src:
            badge_code = (
                '<div className="hidden sm:flex items-center gap-1.5 px-2 py-0.5 rounded bg-emerald-950/70 border border-emerald-700/50 font-mono text-[10px] text-emerald-300">\n'
                '            <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />\n'
                '            <span>YASH224 v3.5.2</span>\n'
                '          </div>\n\n          <button\n            onClick={onRefresh}'
            )
            t_src = t_src.replace('<button\n            onClick={onRefresh}', badge_code)
            ticker_file.write_text(t_src, encoding="utf-8")
            print("  [patch] Injected YASH224 v3.5.2 version chip into candidate HeaderTicker.tsx")

    print("  [sync] Yash224 synchronization complete.")


def preflight(
    project: str,
    profsur_candidate: Path,
    yash_candidate: Path,
    stage_dir: Path,
    yash_val_db: Path,
    skip_deploy: bool = False,
) -> None:
    print("[1/6] Running pre-flight checks...", flush=True)
    db_file = profsur_candidate / "capital_structure.db"
    for required in (
        db_file,
        yash_val_db,
        stage_dir / "Dockerfile",
        stage_dir / "nginx.conf",
        stage_dir / "start.sh",
    ):
        if not required.exists():
            raise FileNotFoundError(f"Missing required artifact: {required}")

    # Validate CMIE database integrity dynamically
    db_stat = verify_cmie_db_integrity(db_file)
    print(f"  OK CMIE DB integrity: {db_stat['table_count']} tables, SHA256: {db_stat['sha256'][:16]}...")

    # Validate route parity contract between config/routes.json, vite.config.ts, and nginx.conf
    repo_root = get_repo_root()
    parity_manifest = repo_root / "config" / "routes.json"
    if not parity_manifest.is_file():
        raise FileNotFoundError(f"Missing canonical routing manifest: {parity_manifest}")
    else:
        parity_check = subprocess.run(
            [sys.executable, "-m", "pytest", "tests/test_route_parity.py", "-q"],
            cwd=str(repo_root),
            env={**os.environ, "PROFSUR_STAGED_NGINX": str((stage_dir / "nginx.conf").resolve())},
            capture_output=True,
            text=True,
        )
        if parity_check.returncode != 0:
            raise RuntimeError(f"Route parity contract verification failed:\n{parity_check.stdout}\n{parity_check.stderr}")
        print("  OK Local/Production route parity contract verified.")

    if not skip_deploy:
        auth = subprocess.run(
            [GCLOUD_BIN, "auth", "print-access-token", "--project", project],
            capture_output=True,
            text=True,
        )
        if auth.returncode != 0 or not auth.stdout.strip():
            raise RuntimeError("gcloud credentials expired or missing. Run gcloud auth login and retry.")

    # Run Yash224 view gate unit tests
    test_file = yash_candidate / "frontend" / "tests" / "researchViewGate.test.mjs"
    if test_file.exists():
        run(
            "node --experimental-strip-types --test tests/researchViewGate.test.mjs",
            cwd=yash_candidate / "frontend",
            shell=True,
        )


def shared_ui_sha256(source: Path) -> str:
    """Hash the staged manifest and source tree in path order."""
    if not (source / "package.json").is_file() or not (source / "src" / "index.ts").is_file():
        raise ValueError(f"Missing shared terminal UI package inputs: {source}")
    digest = sha256()
    files = [source / "package.json", *(item for item in (source / "src").rglob("*") if item.is_file())]
    for file in sorted(files, key=lambda item: item.relative_to(source).as_posix()):
        digest.update(file.relative_to(source).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(sha256(file.read_bytes()).digest())
    return digest.hexdigest()


def stage_shared_ui(source: Path, frontend: Path, expected_sha256: str) -> None:
    if shared_ui_sha256(source) != expected_sha256.lower():
        raise ValueError("Shared terminal UI does not match the reviewed SHA-256.")
    root = frontend.resolve()
    package = root / "node_modules" / "@shared" / "terminal-ui"
    if package.resolve() != package:
        raise ValueError("Shared terminal UI needs private candidate dependencies.")
    if not package.exists():
        package.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(source / "src", package / "src")
        shutil.copy2(source / "package.json", package / "package.json")
    if shared_ui_sha256(package) != expected_sha256.lower():
        raise ValueError("Staged shared terminal UI differs from the reviewed package. Use a fresh stage.")
    print(f"  OK shared terminal UI: {expected_sha256.lower()} [{package}]")


def build_frontends(
    profsur_candidate: Path,
    yash_candidate: Path,
    version_env: dict[str, str] | None = None,
) -> None:
    for frontend in (profsur_candidate / "frontend-react", yash_candidate / "frontend"):
        dependencies = frontend.resolve() / "node_modules"
        if not dependencies.is_dir() or dependencies.resolve() != dependencies:
            raise ValueError(f"Install private frontend dependencies in {dependencies}")
    print("[2/6] Building ProfSur (/) and Yash224 (/pre-ipo/) frontends in parallel...", flush=True)
    import concurrent.futures

    profsur_env = {"VITE_PRE_IPO_URL": "/pre-ipo/"}
    yash_env = {"VITE_GATEWAY_URL": "/?workspace=gateway"}
    if version_env:
        profsur_env.update(version_env)
        yash_env.update(version_env)

    npm = "npm.cmd" if os.name == "nt" else "npm"
    npx = "npx.cmd" if os.name == "nt" else "npx"

    def build_profsur():
        t0 = time.time()
        run(
            f"{npm} run build",
            cwd=profsur_candidate / "frontend-react",
            env=profsur_env,
            shell=True,
        )
        print(f"  OK ProfSur frontend built in {time.time() - t0:.1f}s")

    def build_yash():
        t0 = time.time()
        run(
            f"{npx} tsc --noEmit && {npx} vite build --base=/pre-ipo/ --configLoader runner",
            cwd=yash_candidate / "frontend",
            env=yash_env,
            shell=True,
        )
        print(f"  OK Yash224 frontend built in {time.time() - t0:.1f}s")

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        f1 = executor.submit(build_profsur)
        f2 = executor.submit(build_yash)
        f1.result()
        f2.result()


def stage_bundle(
    stage_dir: Path,
    profsur_candidate: Path,
    yash_candidate: Path,
    yash_val_db: Path,
    telemetry_data: dict[str, Any] | None = None,
    fast_mode: bool = True,
) -> None:
    print(f"[3/6] Staging unified bundle into {stage_dir} (fast_mode={fast_mode})...", flush=True)
    profsur_app = stage_dir / "profsur_app"
    yash_app = stage_dir / "yash224_app"
    www_root = stage_dir / "www" / "root"
    www_preipo = stage_dir / "www" / "pre-ipo"

    profsur_app.mkdir(parents=True, exist_ok=True)
    yash_app.mkdir(parents=True, exist_ok=True)

    for folder in ("api", "models", "cmie", "components", "data", "utils"):
        src = profsur_candidate / folder
        if src.exists():
            sync_dir(src, profsur_app / folder)

    for py_file in profsur_candidate.glob("*.py"):
        shutil.copy2(py_file, profsur_app / py_file.name)

    for folder in ("api", "models", "backend_engine", "data"):
        src = yash_candidate / folder
        if src.exists():
            sync_dir(src, yash_app / folder)

    # Write version.json into stage context for runtime container endpoints
    if telemetry_data:
        import json
        v_json_str = json.dumps(telemetry_data, indent=2)
        (stage_dir / "version.json").write_text(v_json_str, encoding="utf-8")
        (profsur_app / "version.json").write_text(v_json_str, encoding="utf-8")
        (yash_app / "version.json").write_text(v_json_str, encoding="utf-8")
        print(f"  [version] Written version.json ({telemetry_data['bundle']['release_id']}) to staging targets.")

    if fast_mode:
        print("  [fast-mode] Static CMIE database (capital_structure.db, ~150MB) will be restored in Cloud Build.")
        # Only unlink static 150MB capital_structure.db to save upload bandwidth
        cs_db = profsur_app / "capital_structure.db"
        if cs_db.exists():
            cs_db.unlink()
        # Ensure dynamic valuation.db is staged locally so fresh schemas and tables deploy immediately
        if yash_val_db.exists():
            shutil.copy2(yash_val_db, yash_app / "data" / "valuation.db")
            print(f"  [fast-mode] Dynamic pre-IPO database staged from {yash_val_db} ({yash_val_db.stat().st_size / (1024*1024):.1f} MB).")
    else:
        shutil.copy2(profsur_candidate / "capital_structure.db", profsur_app / "capital_structure.db")
        shutil.copy2(yash_val_db, yash_app / "data" / "valuation.db")

    # Clean heavyweight ML weights from staged bundle to keep upload lightweight (~48MB vs 1.2GB)
    docling_dir = yash_app / "data" / "docling-models"
    if docling_dir.exists():
        shutil.rmtree(docling_dir, ignore_errors=True)

    sync_dir(profsur_candidate / "frontend-react" / "dist", www_root)
    sync_dir(yash_candidate / "frontend" / "dist", www_preipo)


def deploy_cloud_run(
    project: str,
    region: str,
    service: str,
    stage_dir: Path,
    canary: bool,
    rev_suffix: str = "",
    fast_mode: bool = True,
    image_digest: str | None = None,
) -> str:
    print(f"[4/6] Deploying {service} in {region} ({'canary' if canary else 'direct'}, fast_mode={fast_mode})...", flush=True)
    cloudbuild_file = stage_dir / "cloudbuild.yaml"

    if image_digest is not None:
        if not re.fullmatch(r"[^@\s]+@sha256:[0-9a-f]{64}", image_digest):
            raise ValueError(f"Expected immutable Artifact Registry digest (<repo/image>@sha256:...), got: {image_digest}")
        cmd = [
            GCLOUD_BIN,
            "run",
            "deploy",
            service,
            "--image",
            image_digest,
            "--region",
            region,
            "--project",
            project,
            "--port",
            "8080",
            "--memory",
            "2Gi",
            "--cpu",
            "2",
            "--quiet",
        ]
        if rev_suffix:
            cmd.extend(["--revision-suffix", rev_suffix])
        if canary:
            cmd.extend(["--no-traffic", "--tag", CANARY_TAG])
        run(cmd, cwd=stage_dir)
    elif fast_mode and cloudbuild_file.exists():
        print("  [fast-build] Submitting datacenter-native build & deploy via Cloud Build (E2_HIGHCPU_8)...", flush=True)
        subst_str = f"_REGION={region},_SERVICE_NAME={service},_CANARY_TAG={CANARY_TAG}"
        if rev_suffix:
            subst_str += f",_REVISION_SUFFIX={rev_suffix}"
        build_cmd = [
            GCLOUD_BIN,
            "builds",
            "submit",
            "--config",
            "cloudbuild.yaml",
            f"--substitutions={subst_str}",
            "--region",
            region,
            "--project",
            project,
            ".",
        ]
        run(build_cmd, cwd=stage_dir)
        print("  [fast-build] Datacenter execution graph completed (build -> push -> canary -> smoke -> promote).")
    else:
        cmd = [
            GCLOUD_BIN,
            "run",
            "deploy",
            service,
            "--source",
            ".",
            "--region",
            region,
            "--project",
            project,
            "--port",
            "8080",
            "--memory",
            "2Gi",
            "--cpu",
            "2",
            "--quiet",
        ]
        if rev_suffix:
            cmd.extend(["--revision-suffix", rev_suffix])
        if canary:
            cmd.extend(["--no-traffic", "--tag", CANARY_TAG])
        run(cmd, cwd=stage_dir)

    target_tag = CANARY_TAG if (canary and not (fast_mode and cloudbuild_file.exists())) else None
    return query_service_url(service, project, region, tag=target_tag)


def smoke_test(base_url: str, telemetry: dict) -> None:
    print(f"[5/6] Running HTTP + Playwright smoke tests against {base_url}...", flush=True)
    for path, expected in (
        ("/healthz", 200),
        ("/", 200),
        ("/pre-ipo/", 200),
        ("/api/version", 200),
        ("/api/pre-ipo/offline/documents", 401),
        ("/api/v1/pre-ipo/SWIGGY/peer-nse", 401),
        ("/api/pre-ipo/kg/sections", 401),
        ("/api/v1/export/excel", 401),
    ):
        url = f"{base_url.rstrip('/')}{path}"
        try:
            with urllib.request.urlopen(url, timeout=45) as response:
                status = response.status
                if path == "/api/version":
                    verify_version(json.load(response), telemetry)
        except urllib.error.HTTPError as exc:
            status = exc.code
        if status != expected:
            raise RuntimeError(f"Smoke check failed: {path} returned HTTP {status}, expected {expected}")
        print(f"  OK HTTP {status} {path}")

    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        chrome_path = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
        launch_kwargs = {"headless": True}
        if os.path.exists(chrome_path):
            launch_kwargs["executable_path"] = chrome_path
        browser = p.chromium.launch(**launch_kwargs)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.goto(f"{base_url.rstrip('/')}/pre-ipo/", wait_until="networkidle", timeout=45000)
        page.wait_for_timeout(1000)
        print("  OK Playwright UI check passed.")
        browser.close()


def promote_traffic(project: str, region: str, service: str, revision: str) -> None:
    print(f"[6/6] Promoting 100% traffic to {revision} on {service}...", flush=True)
    run(
        [
            GCLOUD_BIN,
            "run",
            "services",
            "update-traffic",
            service,
            "--to-revisions",
            f"{revision}=100",
            "--region",
            region,
            "--project",
            project,
            "--quiet",
        ]
    )


def require_reviewed_yash_source(source: Path, expected_commit: str) -> str:
    """Bind build inputs to a full Git commit before touching either candidate."""
    if not re.fullmatch(r"(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})", expected_commit):
        raise ValueError("Supply the full reviewed Yash224 Git commit hash.")
    git = ["git", "--no-optional-locks", "-C", str(source)]
    try:
        head = subprocess.check_output([*git, "rev-parse", "HEAD"], text=True, timeout=15).strip()
        if head.lower() != expected_commit.lower():
            raise ValueError(f"Yash224 source {source} is at {head}. Expected {expected_commit}.")
        dirty = subprocess.check_output(
            [
                *git, "status", "--porcelain", "--untracked-files=all", "--",
                "api", "models", "backend_engine", "data", "frontend/src", "frontend/tests",
                "frontend/vite.config.ts", "frontend/tsconfig.json", "frontend/package.json",
                "frontend/package-lock.json", "frontend/index.html",
            ],
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError(f"Could not verify the Yash224 source at {source}.") from exc
    if dirty:
        raise ValueError(f"Yash224 has changes in reviewed build inputs at {source}:\n{dirty.rstrip()}")
    if not (source / "api" / "server.py").is_file():
        raise ValueError(f"Yash224 API entry point is missing from {source}.")
    return head


def yash_backend_overlays(models: Path) -> list[Path]:
    return [*sorted(models.glob("pre_ipo_*.py")), models / "version_telemetry.py"]


def verify_staged_yash_source(
    source: Path, staged_app: Path, profsur_models: Path | None = None
) -> None:
    """Bind staged Python and SQL to the reviewed checkout, excluding runtime data."""
    folders = ("api", "models", "backend_engine", "data")
    tracked = subprocess.check_output(
        ["git", "-C", str(source), "ls-files", "-z", "--", *folders], timeout=15
    )
    expected = {
        Path(os.fsdecode(name)) for name in tracked.split(b"\0")
        if Path(os.fsdecode(name)).suffix in {".py", ".sql"}
    }
    inputs = {path: source / path for path in expected}
    if profsur_models is not None:
        for overlay in yash_backend_overlays(profsur_models):
            if overlay.is_file():
                inputs.setdefault(Path("models") / overlay.name, overlay)
    actual = {
        path.relative_to(staged_app)
        for folder in folders
        for path in (staged_app / folder).rglob("*")
        if path.suffix in {".py", ".sql"} and path.is_file()
    }
    for path, origin in sorted(inputs.items()):
        if path not in actual or not filecmp.cmp(origin, staged_app / path, shallow=False):
            raise RuntimeError(f"Staged Yash224 {path.as_posix()} differs from the reviewed source.")
    if extra := actual - inputs.keys():
        names = ", ".join(path.as_posix() for path in sorted(extra))
        raise RuntimeError(f"Unexpected Yash224 Python or SQL in stage: {names}")


def verify_staged_frontend(dist: Path, staged: Path) -> None:
    """Reject residual or changed assets before packaging the site."""
    expected = {path.relative_to(dist) for path in dist.rglob("*") if path.is_file()}
    actual = {path.relative_to(staged) for path in staged.rglob("*") if path.is_file()}
    if not expected or expected != actual:
        raise RuntimeError(f"Staged frontend {staged} has missing or unexpected files.")
    for path in sorted(expected):
        if not filecmp.cmp(dist / path, staged / path, shallow=False):
            raise RuntimeError(f"Staged frontend {staged / path} differs from the build.")


def main() -> int:
    paths = resolve_platform_paths()
    repo_root = get_repo_root()
    yash_source_default = repo_root.parent / "Yash224"

    parser = argparse.ArgumentParser(description="Unified ProfSur + Yash224 Cloud Run deployment (Zero-Hardcoding)")
    parser.add_argument("--project", default=None, help="GCP project (auto-discovered if unset)")
    parser.add_argument("--region", default=None, help="GCP region (auto-discovered if unset)")
    parser.add_argument("--service", default=os.environ.get("CLOUD_RUN_SERVICE", "profsur-yash224-unified"))
    parser.add_argument("--profsur-candidate", type=Path, default=paths["profsur_candidate"])
    parser.add_argument("--yash-candidate", type=Path, default=paths["yash_candidate"])
    parser.add_argument("--yash-source", type=Path, default=yash_source_default)
    parser.add_argument(
        "--yash-commit",
        default=os.environ.get("YASH224_EXPECTED_COMMIT"),
        required=not os.environ.get("YASH224_EXPECTED_COMMIT"),
        help="Full reviewed Yash224 Git commit hash",
    )
    parser.add_argument("--profsur-commit", required=True)
    parser.add_argument("--shared-ui-source", type=Path, required=True)
    parser.add_argument("--cmie-db", type=Path, required=True)
    parser.add_argument("--cmie-db-sha256", required=True)
    parser.add_argument("--valuation-db-sha256", required=True)
    parser.add_argument("--base-image", required=True)
    parser.add_argument("--shared-ui-sha256", required=True)
    parser.add_argument("--stage-dir", type=Path, default=paths["unified_stage_dir"])
    parser.add_argument("--yash-valuation-db", type=Path, default=paths["yash_valuation_db"])
    parser.add_argument("--sync-yash", action="store_true", default=True, help="Sync Yash224 to candidate first")
    parser.add_argument("--no-sync-yash", action="store_false", dest="sync_yash")
    parser.add_argument("--skip-deploy", action="store_true", help="Run preflight, builds, and staging only")
    release_mode = parser.add_mutually_exclusive_group()
    release_mode.add_argument("--no-canary", action="store_true", help="Deploy directly to 100%% traffic without canary")
    release_mode.add_argument("--canary-only", action="store_true", help="Deploy a tagged revision at zero traffic")
    parser.add_argument("--fast", action="store_true", default=False, help="Accelerated build: restore DBs from GCS in Cloud Build and use E2_HIGHCPU_8")
    parser.add_argument("--full", action="store_false", dest="fast", help="Full slow build: upload all databases locally")
    parser.add_argument("--image-digest", default=None, help="Immutable Artifact Registry digest (<repo/image>@sha256:...) to deploy without rebuilding")
    args = parser.parse_args()
    if not re.fullmatch(r"[^@\s]+@sha256:[0-9a-f]{64}", args.base_image):
        parser.error("Supply an immutable --base-image digest.")
    if args.fast:
        parser.error("Release staging requires the full approved database snapshots.")
    if not args.skip_deploy:
        parser.error("Use --skip-deploy to stage. The integrated release workflow deploys the rehearsed image.")
    if args.fast and not args.skip_deploy:
        parser.error("Live releases require the full staged inputs. Use --full for deployment.")
    if not args.skip_deploy and not args.canary_only:
        parser.error("Unified deployment requires --full --canary-only.")
    if not args.sync_yash:
        parser.error("The reviewed build requires syncing Yash224 from the selected source.")
    yash_source = args.yash_source.resolve()
    try:
        yash_commit = require_reviewed_yash_source(yash_source, args.yash_commit)
        git = ["git", "--no-optional-locks", "-C", str(repo_root)]
        profsur_head = subprocess.check_output([*git, "rev-parse", "HEAD"], text=True, timeout=15).strip()
        if profsur_head.lower() != args.profsur_commit.lower():
            raise ValueError(f"ProfSur source is at {profsur_head}. Expected {args.profsur_commit}.")
        if subprocess.check_output([*git, "status", "--porcelain"], text=True, timeout=30).strip():
            raise ValueError("ProfSur source must be clean for a pinned unified release.")
        candidates = [path.resolve() for path in (args.profsur_candidate, args.yash_candidate, args.stage_dir)]
        for index, candidate in enumerate(candidates):
            if any(candidate.is_relative_to(other) or other.is_relative_to(candidate) for other in candidates[:index]):
                raise ValueError("ProfSur, Yash224 and bundle staging directories must be separate.")

            for source in (repo_root.resolve(), yash_source):
                if candidate.resolve().is_relative_to(source) or source.is_relative_to(candidate.resolve()):
                    raise ValueError("Release staging paths must be separate from both source checkouts.")
        for directory in candidates:
            if directory.exists() and any(directory.iterdir()):
                raise ValueError(f"Use an empty release directory: {directory}")
            if any(path.resolve().is_relative_to(directory) for path in
                   (args.cmie_db, args.yash_valuation_db, args.shared_ui_source)):
                raise ValueError("Release inputs must sit outside the writable staging directories.")
        if shared_ui_sha256(args.shared_ui_source) != args.shared_ui_sha256.lower():
            raise ValueError("Shared terminal UI does not match the reviewed SHA-256.")
        database_inputs = {
            "cmie": database_identity(args.cmie_db, args.cmie_db_sha256.lower()),
            "valuation": database_identity(args.yash_valuation_db, args.valuation_db_sha256.lower()),
        }
    except ValueError as exc:
        parser.error(str(exc))

    project = resolve_gcp_project(args.project)
    region = resolve_gcp_region(args.region)

    if args.service != "profsur-yash224-unified":
        parser.error("The unified release must target profsur-yash224-unified.")
    if not args.skip_deploy:
        run(
            [GCLOUD_BIN, "run", "services", "describe", args.service,
             "--project", project, "--region", region, "--format=value(metadata.name)"]
        )

    print(f"Deploying Unified Service: {args.service}")
    print(f"Target Project: {project} | Region: {region}")
    print(f"ProfSur Candidate: {args.profsur_candidate}")
    print(f"Yash224 Candidate: {args.yash_candidate}")
    print(f"Reviewed Yash224: {yash_source} at {yash_commit}")
    print(f"Stage Directory:   {args.stage_dir}")

    start = time.time()

    # Step 0: Synchronize both repos to candidates
    sync_profsur_to_candidate(repo_root, args.profsur_candidate)
    sync_yash_to_candidate(yash_source, args.yash_candidate)
    shutil.copy2(args.cmie_db, args.profsur_candidate / "capital_structure.db")
    args.stage_dir.mkdir(parents=True, exist_ok=True)

    # Resolve release telemetry and dynamic DNS-safe revision suffix
    from datetime import datetime, timezone
    from models.version_telemetry import get_version_telemetry
    now_utc = datetime.now(timezone.utc)
    rev_suffix = f"r{now_utc.strftime('%Y%m%d-%H%M%S')}-{profsur_head[:8]}"

    telemetry = get_version_telemetry(yash_commit=yash_commit)
    telemetry["modules"]["profsur"]["commit"] = profsur_head
    telemetry["modules"]["kg"]["commit"] = profsur_head
    telemetry["bundle"]["revision_suffix"] = rev_suffix
    telemetry["bundle"]["built_at_utc"] = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
    telemetry["bundle"]["environment"] = "local" if args.skip_deploy else "production"
    telemetry["bundle"]["shared_ui_sha256"] = args.shared_ui_sha256.lower()
    telemetry["bundle"]["release_inputs"] = {
        "databases": database_inputs,
        "base_image": args.base_image,
        "startup_sha256": file_sha256(repo_root / "config" / "unified-start.sh"),
        "nginx_sha256": file_sha256(repo_root / "config" / "unified.nginx.conf"),
        "dockerfile_sha256": file_sha256(repo_root / "config" / "unified.Dockerfile"),
        "requirements_sha256": file_sha256(repo_root / "config" / "unified-runtime-requirements.txt"),
    }

    version_env = {
        "VITE_APP_ENV": "production",
        "VITE_BUNDLE_VERSION": telemetry["bundle"]["release_id"],
        "VITE_BUNDLE_BUILT_AT": telemetry["bundle"]["built_at_utc"],
        "VITE_BUNDLE_COMMIT": telemetry["modules"]["profsur"]["commit"],
        "VITE_PROFSUR_VERSION": telemetry["modules"]["profsur"]["version"],
        "VITE_YASH_VERSION": telemetry["modules"]["yash224"]["version"],
        "VITE_KG_VERSION": telemetry["modules"]["kg"]["version"],
    }
    print(f"[version] Resolved fresh release: {telemetry['bundle']['release_id']} (rev suffix: {rev_suffix})")

    shutil.copy2(repo_root / "config" / "unified.Dockerfile", args.stage_dir / "Dockerfile")
    shutil.copy2(repo_root / "config" / "unified.nginx.conf", args.stage_dir / "nginx.conf")
    shutil.copy2(repo_root / "config" / "unified-start.sh", args.stage_dir / "start.sh")
    shutil.copy2(repo_root / "config" / "unified-runtime-requirements.txt", args.stage_dir)
    preflight(project, args.profsur_candidate, args.yash_candidate, args.stage_dir, args.yash_valuation_db, skip_deploy=args.skip_deploy)
    npm = "npm.cmd" if os.name == "nt" else "npm"
    for frontend in (args.profsur_candidate / "frontend-react", args.yash_candidate / "frontend"):
        run(f"{npm} ci --no-audit --no-fund", cwd=frontend, shell=True)
    stage_shared_ui(args.shared_ui_source, args.yash_candidate / "frontend", args.shared_ui_sha256)
    build_frontends(args.profsur_candidate, args.yash_candidate, version_env=version_env)
    preipo_dist = args.yash_candidate / "frontend" / "dist"
    index = preipo_dist / "index.html"
    entries = sorted(set(re.findall(r'(?:src|href)="(/pre-ipo/assets/[^"?#]+)"', index.read_text(encoding="utf-8"))))
    if not entries or not any(path.endswith(".js") for path in entries):
        raise RuntimeError("Pre-IPO build did not produce an entry script under /pre-ipo/assets/")
    telemetry["bundle"]["release_inputs"]["frontends"] = {
        "profsur": {"index_sha256": file_sha256(args.profsur_candidate / "frontend-react" / "dist" / "index.html")},
        "preipo": {
            "index_sha256": file_sha256(index),
            "entry_assets": {path: file_sha256(preipo_dist / path.removeprefix("/pre-ipo/")) for path in entries},
        },
    }
    stage_bundle(
        args.stage_dir,
        args.profsur_candidate,
        args.yash_candidate,
        args.yash_valuation_db,
        telemetry_data=telemetry,
        fast_mode=args.fast,
    )
    require_reviewed_yash_source(yash_source, yash_commit)
    if (
        subprocess.check_output([*git, "rev-parse", "HEAD"], text=True, timeout=15).strip() != profsur_head
        or subprocess.check_output([*git, "status", "--porcelain"], text=True, timeout=30).strip()
    ):
        raise RuntimeError("ProfSur source changed during unified staging.")
    verify_staged_yash_source(yash_source, args.stage_dir / "yash224_app", repo_root / "models")
    for key, relative in (
        ("cmie", "profsur_app/capital_structure.db"),
        ("valuation", "yash224_app/data/valuation.db"),
    ):
        if file_sha256(args.stage_dir / relative) != database_inputs[key]["sha256"]:
            raise RuntimeError(f"{key} database snapshot changed during staging.")
    verify_staged_frontend(
        args.profsur_candidate / "frontend-react" / "dist", args.stage_dir / "www" / "root"
    )
    verify_staged_frontend(
        args.yash_candidate / "frontend" / "dist", args.stage_dir / "www" / "pre-ipo"
    )

    print(f"\nStaging completed in {time.time() - start:.1f}s.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
