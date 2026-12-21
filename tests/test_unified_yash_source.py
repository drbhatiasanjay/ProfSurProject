import sqlite3
import subprocess
from hashlib import sha256
from pathlib import Path

import pytest

from models import version_telemetry
from scripts.deploy_unified_gcp import (
    YASH_PEER_RUNTIME_FILES,
    copy_yash_peer_runtime,
    require_reviewed_yash_source,
    verify_staged_frontend,
    verify_staged_yash_source,
)


def _git(root: Path, *args: str) -> str:
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()


@pytest.fixture
def reviewed_source(tmp_path):
    root = tmp_path / "reviewed"
    (root / "api").mkdir(parents=True)
    (root / "api/server.py").write_text("app = 'reviewed'\n", encoding="utf-8")
    _git(root, "init", "-q")
    _git(root, "add", "api/server.py")
    _git(root, "-c", "user.name=Test", "-c", "user.email=test@example.test", "commit", "-qm", "fixture")
    return root, _git(root, "rev-parse", "HEAD")


def test_requires_expected_clean_yash_checkout(reviewed_source):
    root, commit = reviewed_source
    assert require_reviewed_yash_source(root, commit) == commit
    with pytest.raises(ValueError, match="Expected"):
        require_reviewed_yash_source(root, "0" * len(commit))
    with pytest.raises(ValueError, match="full reviewed"):
        require_reviewed_yash_source(root, commit[:7])
    (root / "api/extra.py").touch()
    with pytest.raises(ValueError, match="changes in reviewed build inputs"):
        require_reviewed_yash_source(root, commit)


def test_stage_checks_the_actual_backend_bytes(reviewed_source, tmp_path):
    root, _ = reviewed_source
    staged = tmp_path / "candidate"
    (staged / "api").mkdir(parents=True)
    server = staged / "api/server.py"
    server.write_text("app = 'old data'\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="differs"):
        verify_staged_yash_source(root, staged)
    server.write_bytes((root / "api/server.py").read_bytes())
    verify_staged_yash_source(root, staged)
    (staged / "api/legacy.py").touch()
    with pytest.raises(RuntimeError, match="Unexpected Yash224"):
        verify_staged_yash_source(root, staged)


def test_stage_packages_only_reviewed_peer_runtime_files(reviewed_source, tmp_path):
    root, _ = reviewed_source
    staged = tmp_path / "bundle"
    (staged / "api").mkdir(parents=True)
    (staged / "api/server.py").write_bytes((root / "api/server.py").read_bytes())
    for tree in (root, staged):
        (tree / "backend_engine").mkdir()
        (tree / "backend_engine/peer_refresh.py").touch()
    (root / "scripts").mkdir()
    for path in YASH_PEER_RUNTIME_FILES:
        (root / path).write_text(path, encoding="utf-8")
    (root / "scripts/offline_only.py").touch()
    _git(root, "add", "backend_engine/peer_refresh.py", *YASH_PEER_RUNTIME_FILES)
    copy_yash_peer_runtime(root, staged)
    verify_staged_yash_source(root, staged)
    assert not (staged / "scripts/offline_only.py").exists()

    (staged / "scripts/cmie_peer_fields.json").write_text("stale", encoding="utf-8")
    with pytest.raises(RuntimeError, match="cmie_peer_fields.json differs"):
        verify_staged_yash_source(root, staged)


def test_stage_rejects_stale_frontend_assets(tmp_path):
    dist, staged = tmp_path / "dist", tmp_path / "staged"
    for directory in (dist, staged):
        directory.mkdir()
        (directory / "index.html").write_text("current", encoding="utf-8")
    verify_staged_frontend(dist, staged)
    (staged / "old.js").touch()
    with pytest.raises(RuntimeError, match="unexpected files"):
        verify_staged_frontend(dist, staged)


def test_explicit_yash_revision_generates_fresh_telemetry(tmp_path, monkeypatch):
    (tmp_path / "version.json").write_text(
        '{"bundle":{"release_id":"stale"},"modules":{"yash224":{"commit":"stale"}}}',
        encoding="utf-8",
    )
    monkeypatch.setattr(version_telemetry, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(version_telemetry, "get_git_commit", lambda path: "0123456789")
    assert version_telemetry.get_version_telemetry()["modules"]["yash224"]["commit"] == "stale"
    reviewed = "e" * 40
    cmie_db = tmp_path / "candidate.db"
    with sqlite3.connect(cmie_db) as connection:
        connection.execute("CREATE TABLE observations (id INTEGER PRIMARY KEY)")
    connection.close()
    telemetry = version_telemetry.get_version_telemetry(yash_commit=reviewed, cmie_db=cmie_db)
    assert telemetry["modules"]["yash224"]["commit"] == reviewed
    assert telemetry["modules"]["profsur"]["db_baseline"] == {
        "tables": 1,
        "sha256": sha256(cmie_db.read_bytes()).hexdigest()[:16],
    }


def test_deploy_cloud_run_supports_immutable_image_digest(tmp_path, monkeypatch):
    from scripts import deploy_unified_gcp

    recorded = []
    monkeypatch.setattr(deploy_unified_gcp, "run", lambda cmd, cwd=None: recorded.append((cmd, cwd)))
    monkeypatch.setattr(deploy_unified_gcp, "query_service_url", lambda *a, **kw: "https://canary---svc.a.run.app")

    with pytest.raises(ValueError, match="immutable Artifact Registry digest"):
        deploy_unified_gcp.deploy_cloud_run(
            "proj", "us-east1", "profsur-yash224-unified", tmp_path, canary=True, image_digest="not-a-digest"
        )

    digest = f"us-east1-docker.pkg.dev/proj/repo/img@sha256:{'a' * 64}"
    url = deploy_unified_gcp.deploy_cloud_run(
        "proj", "us-east1", "profsur-yash224-unified", tmp_path, canary=True, rev_suffix="r1", image_digest=digest
    )
    assert url == "https://canary---svc.a.run.app"
    cmd, _ = recorded[0]
    assert "--image" in cmd and digest in cmd
    assert "--source" not in cmd
    assert "--no-traffic" in cmd and "--tag" in cmd
