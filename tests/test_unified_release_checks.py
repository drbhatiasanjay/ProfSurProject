import json
import sqlite3
import sys
from hashlib import sha256
from io import BytesIO
from shutil import copy2
from urllib.error import HTTPError

import pytest

from scripts.unified_release_checks import database_identity, file_sha256, verify_version
from scripts import rollout_unified_release as rollout
from scripts import unified_release_checks as release_checks
from scripts.write_release_handoff import handoff


def test_startup_retries_a_connection_reset(tmp_path, monkeypatch):
    version = tmp_path / "version.json"
    version.write_text("{}", encoding="utf-8")
    output = tmp_path / "performance.json"
    attempts = []

    def health_probe(url, *, timeout):
        attempts.append((url, timeout))
        if len(attempts) == 1:
            raise ConnectionResetError("starting")
        return BytesIO()

    monkeypatch.setattr(
        sys, "argv",
        ["probe", "--url", "http://localhost", "--version", str(version),
         "--output", str(output), "--startup-budget-seconds", "120"],
    )
    monkeypatch.setattr(release_checks, "urlopen", health_probe)
    monkeypatch.setattr(release_checks.time, "sleep", lambda _seconds: None)
    monkeypatch.setattr(release_checks, "observe", lambda *_args: {})

    release_checks.main()

    assert len(attempts) == 2
    assert output.is_file()
    receipt = json.loads(output.with_suffix(".startup.json").read_text(encoding="utf-8"))
    assert receipt["budget_ms"] == 120_000


def test_review_probe_requires_forbidden_export(monkeypatch):
    def forbidden(request, **_kwargs):
        raise HTTPError(request.full_url, 403, "Review only", {}, BytesIO())

    monkeypatch.setattr(release_checks, "urlopen", forbidden)
    assert release_checks.probe_route(
        "http://localhost", "protected_export", lambda actual: None, read_only_review=True,
    ) >= 0
    with pytest.raises(release_checks.RouteProbeError, match="expected 401"):
        release_checks.probe_route("http://localhost", "protected_export", lambda actual: None)


def test_read_only_canary_cannot_be_promoted(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", [
        "rollout", "--project", "fixture", "--region", "fixture", "--image", "fixture",
        "--version", "version.json", "--receipt", "receipt.json", "--read-only-review", "--promote",
    ])
    with pytest.raises(SystemExit) as error:
        rollout.main()
    assert error.value.code == 2
    assert "cannot be promoted" in capsys.readouterr().err


def test_review_handoff_requires_zero_traffic_confirmation(tmp_path):
    path = tmp_path / "canary.json"
    receipt = {"canary_url": "https://review.invalid", "read_only_review": True}
    path.write_text(json.dumps(receipt), encoding="utf-8")
    (tmp_path / "read-only-verification.json").write_text(
        json.dumps({"status": "READ_ONLY_REVIEW_VERIFIED"}), encoding="utf-8",
    )
    assert handoff(tmp_path)["canary_url"] is None
    path.write_text(json.dumps({**receipt, "read_only_review_verified": True}), encoding="utf-8")
    verified = handoff(tmp_path)
    assert verified["canary_url"] == receipt["canary_url"]
    assert verified["checks"]["read_only_review"]["status"] == "passed"
    assert verified["promotion_eligible"] is False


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


@pytest.mark.parametrize(("invit_filings", "expected"), [(0, "failed"), (1, "passed")])
def test_handoff_counts_verified_invit_filings_separately(tmp_path, invit_filings, expected):
    filing = tmp_path / "canary-filings"
    filing.mkdir()
    (filing / "summary.json").write_text(json.dumps({
        "filings": 19,
        "scorecards_in_browser": 18,
        "invit_filings_verified": invit_filings,
        "screens_with_failures": 0,
        "api_failures": [],
        "screen_http_findings": [],
    }), encoding="utf-8")
    assert handoff(tmp_path)["checks"]["canary_filings"]["status"] == expected


@pytest.mark.parametrize(("changed", "expected"), [
    ("", "eligible_for_revalidation"),
    ("profsur", "eligible_for_revalidation"),
    ("cmie", "eligible_for_revalidation"),
    ("yash224", "refresh_required"),
    ("valuation", "refresh_required"),
])
def test_release_input_comparison(changed, expected):
    from copy import deepcopy
    from scripts.unified_release_checks import release_input_comparison

    previous = {
        "modules": {name: {"commit": "a" * 40} for name in ("profsur", "yash224")},
        "bundle": {"shared_ui_sha256": "a" * 64, "release_inputs": {
            "base_image": f"example/image@sha256:{'a' * 64}",
            "databases": {name: {"sha256": "a" * 64} for name in ("cmie", "valuation")},
            **{f"{name}_sha256": "a" * 64 for name in ("startup", "nginx", "dockerfile", "requirements")},
        }},
    }
    candidate = deepcopy(previous)
    if changed in candidate["modules"]:
        candidate["modules"][changed]["commit"] = "b" * 40
    elif changed:
        candidate["bundle"]["release_inputs"]["databases"][changed]["sha256"] = "b" * 64
    result = release_input_comparison(previous, candidate)
    assert result["changed_inputs"] == ([changed] if changed else [])
    assert result["publication_evidence"] == expected
    assert result["image_reuse"] == "exact_digest_and_receipt_required"
    with pytest.raises(ValueError, match="all release input pins"):
        release_input_comparison({}, candidate)


@pytest.mark.parametrize("version_matches", [True, False])
def test_failed_progressive_probe_restores_exact_prior_revision(tmp_path, monkeypatch, version_matches):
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
            return {"status": {"imageDigest": digest, "conditions": [
                    {"type": "Ready", "status": "True"}, {"type": "ContainerHealthy", "status": "True"},
                    ]},
                    "metadata": {"labels": {"integrated-release-policy": "shared-v1"}},
                    "spec": {"containers": [{"startupProbe": {"httpGet": {"path": "/healthz", "port": 8080}}}]}}
        if args[:2] == ("services", "update-traffic"):
            split = dict(part.split("=") for part in args[-1].split(","))
            state.clear()
            state.update({name: int(percent) for name, percent in split.items()})
            splits.append(state.copy())
            return {}
        return {"status": {"url": "https://public.example", "traffic": [
            *({"revisionName": name, "percent": percent} for name, percent in state.items()),
            {"revisionName": revision, "tag": "candidate-" + sha256(suffix.encode("ascii")).hexdigest()[:12], "url": "https://canary.example"},
        ]}}

    def observe(_url, _version, *, samples, concurrency, duration, cloud_run):
        assert cloud_run is True
        if duration:
            raise rollout.RouteProbeError("readiness", 200, observed_status=503)
        return {"readiness": {"samples": samples, "p95_ms": 50, "limit_ms": 1000}}

    monkeypatch.setattr(rollout, "cloud", cloud)
    monkeypatch.setattr(rollout, "observe", observe)
    def public_version(url, revision):
        assert url == "https://public.example"
        assert revision == stable and state == {stable: 100}
        return {"status": "verified" if version_matches else "unverified"}

    monkeypatch.setattr(rollout, "restored_version", public_version)
    monkeypatch.setattr(rollout.shutil, "which", lambda _: None)
    with pytest.raises(ValueError, match="503"):
        rollout.main()
    assert splits == [{revision: 5, stable: 95}, {stable: 100}]
    recorded = json.loads(receipt.read_text(encoding="utf-8"))
    assert recorded["status"] == "traffic_rolled_back"
    assert recorded["failed_route"]["observed_status"] == 503
    assert recorded["rollback"]["verified"] is version_matches
    assert recorded["cloud_run_request_latency"]["status"] == "unavailable"


def test_paired_baseline_interleaves_hosts_and_rejects_unexpected_stable(monkeypatch):
    from scripts import unified_release_checks as checks

    suffix = "r20261219-091350-aaaaaaaa"
    stable = f"profsur-yash224-unified-{suffix}"
    candidate = {
        "bundle": {"revision_suffix": "r20261220-091350-bbbbbbbb", "shared_ui_sha256": "c"},
        "modules": {module: {"commit": "x"} for module in ("profsur", "yash224", "kg")},
    }
    candidate["bundle"]["release_inputs"] = {"databases": "example"}
    observed = []

    def probe(url, name, verify):
        if name == "version":
            observed.append(url)
            verify(candidate if url == "candidate" else {"bundle": {"revision_suffix": suffix}})
        return 50 if url == "candidate" else 60

    monkeypatch.setattr(checks, "PAIRED_SAMPLES", 2)
    monkeypatch.setattr(checks.time, "sleep", lambda delay: None)
    monkeypatch.setattr(checks, "probe_route", probe)
    args = ("stable", "candidate", stable, "new-revision", "image", candidate)
    pair = checks.measure_paired_baseline(*args)
    assert observed == ["stable", "candidate", "candidate", "stable"]
    assert set(pair["routes"]) == set(checks.CLOUD_ROUTES)
    assert pair["routes"]["profsur"]["samples"] == 2
    assert pair["candidate_routes"]["profsur"]["p95_ms"] == 50
    with pytest.raises(ValueError, match="pinned baseline revision"):
        checks.measure_paired_baseline("stable", "candidate", "wrong-stable", *args[3:])
