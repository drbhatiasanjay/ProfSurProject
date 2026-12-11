import json
import sqlite3
import sys
from shutil import copy2

import pytest

from scripts.unified_release_checks import database_identity, file_sha256, verify_version
from scripts import rollout_unified_release as rollout
from scripts.write_release_handoff import handoff


def test_approved_database_records_exact_snapshot_and_schema(tmp_path):
    path = tmp_path / "valuation.db"
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE filings (sha256 TEXT PRIMARY KEY)")
        connection.execute("PRAGMA user_version = 2")
    digest = file_sha256(path)
    approved = database_identity(path, digest)
    copied = tmp_path / "copy.db"
    copy2(path, copied)
    assert database_identity(copied, digest) == approved
    assert approved["user_version"] == 2
    with sqlite3.connect(copied) as connection:
        connection.execute("ALTER TABLE filings ADD COLUMN extra TEXT")
    with pytest.raises(ValueError, match="approved snapshot"):
        database_identity(copied, digest)
    assert database_identity(copied, file_sha256(copied))["schema_sha256"] != approved["schema_sha256"]
    path.with_suffix(".db-wal").touch()
    with pytest.raises(ValueError, match="closed backup snapshot"):
        database_identity(path, digest)


def test_live_version_cannot_pass_with_same_commits_and_wrong_snapshot():
    expected = {
        "modules": {name: {"commit": "a" * 40} for name in ("profsur", "yash224", "kg")},
        "bundle": {"revision_suffix": "r-reviewed", "shared_ui_sha256": "b" * 64,
                   "release_inputs": {"valuation": "c" * 64}},
    }
    verify_version(expected, expected)
    changed = {**expected, "bundle": {**expected["bundle"], "release_inputs": {"valuation": "d" * 64}}}
    with pytest.raises(ValueError, match="release_inputs"):
        verify_version(changed, expected)


def test_partial_handoff_cannot_claim_public_verification(tmp_path):
    (tmp_path / "promotion.json").write_text(
        json.dumps({"status": "promoted", "revision": "candidate"}), encoding="utf-8"
    )
    filing = tmp_path / "local-filings"
    filing.mkdir()
    (filing / "gate-failure.json").write_text(
        json.dumps({"status": "failed", "check": "Unexpected release ID"}), encoding="utf-8"
    )
    report = handoff(tmp_path)
    assert report["serving_revision"] is None
    assert report["live_status"] != "live_verified"
    assert report["checks"]["local_filings"]["status"] == "failed"
    assert report["checks"]["canary_filings"]["status"] == "unverified"


def test_failed_progressive_probe_restores_exact_prior_revision(tmp_path, monkeypatch):
    stable, suffix = "profsur-yash224-unified-stable", "r20261208-120000-aaaaaaaa"
    revision = f"profsur-yash224-unified-{suffix}"
    digest = f"example/image@sha256:{'b' * 64}"
    version = tmp_path / "version.json"
    valuation = tmp_path / "valuation.db"
    valuation.write_bytes(b"reviewed test snapshot")
    yash = tmp_path / "yash"
    yash.mkdir()
    commit = "a" * 40
    version.write_text(json.dumps({
        "bundle": {"revision_suffix": suffix, "release_inputs": {
            "databases": {"valuation": {"sha256": rollout.file_sha256(valuation)}}}},
        "modules": {"yash224": {"commit": commit}},
    }), encoding="utf-8")
    monkeypatch.setattr(rollout.subprocess, "check_output", lambda *args, **kwargs: commit + "\n")
    baseline = tmp_path / "baseline.json"
    baseline.write_text(json.dumps({
        "revision": stable,
        "routes": {name: {"samples": 40, "p95_ms": 50} for name in rollout.ROUTES},
    }), encoding="utf-8")
    receipt = tmp_path / "receipt.json"
    monkeypatch.setenv("PROFSUR_ROLE_TEST_PASSWORDS", "{}")
    monkeypatch.setenv("PROFSUR_VERIFY_USERNAME", "test")
    monkeypatch.setenv("PROFSUR_VERIFY_PASSWORD", "test")
    monkeypatch.setattr(sys, "argv", [
        "rollout", "--project", "test-project", "--region", "us-east1",
        "--image", digest, "--version", str(version), "--receipt", str(receipt),
        "--baseline", str(baseline), "--promote",
        "--public-yash-source", str(yash), "--public-valuation-db", str(valuation),
    ])
    canary = tmp_path / "canary.json"
    canary.write_text(json.dumps({
        "image": digest, "revision": revision, "stable": stable, "policy": "shared-v1",
        "cloud_replay": "full", "cloud_browser_verified": True, "status": "canary_verified",
    }), encoding="utf-8")
    sys.argv.extend(("--canary-receipt", str(canary)))
    splits = []
    state = {stable: 100}

    def cloud(*args, **_target):
        if args[:2] == ("revisions", "describe"):
            return {"status": {"imageDigest": digest},
                    "metadata": {"labels": {"integrated-release-policy": "shared-v1"}}}
        if args[:2] == ("services", "update-traffic"):
            split = dict(part.split("=") for part in args[-1].split(","))
            state.clear()
            state.update({name: int(percent) for name, percent in split.items()})
            splits.append(state.copy())
            return {}
        return {"status": {"traffic": [
            *({"revisionName": name, "percent": percent} for name, percent in state.items()),
            {"revisionName": revision, "tag": f"candidate-{suffix}", "url": "https://canary.example"},
        ]}}

    def observe(_url, _version, *, samples, concurrency, duration):
        if duration:
            raise ValueError("Candidate backend returned HTTP 503")
        return {"readiness": {"samples": samples, "p95_ms": 50, "limit_ms": 1000}}

    monkeypatch.setattr(rollout, "cloud", cloud)
    monkeypatch.setattr(rollout, "observe", observe)
    with pytest.raises(ValueError, match="503"):
        rollout.main()
    assert splits == [{revision: 5, stable: 95}, {stable: 100}]
    assert json.loads(receipt.read_text(encoding="utf-8"))["status"] == "traffic_rolled_back"
