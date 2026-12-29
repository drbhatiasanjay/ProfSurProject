import hashlib
import json
import subprocess
import sys

import pytest

from scripts import rollout_unified_release as rollout
from scripts.confirm_unified_canary import confirm_zero_traffic


@pytest.mark.parametrize("reported", ["index", "amd64", "arm64", "unrelated", "other_repository"])
def test_prebuilt_cloud_digest_matches_the_pinned_index(monkeypatch, reported):
    repository = "registry.example/releases/unified"
    amd64 = "sha256:" + "a" * 64
    arm64 = "sha256:" + "b" * 64
    raw = json.dumps({"manifests": [
        {"digest": amd64, "platform": {"os": "linux", "architecture": "amd64"}},
        {"digest": arm64, "platform": {"os": "linux", "architecture": "arm64"}},
    ]}).encode()
    image = f"{repository}@sha256:{hashlib.sha256(raw).hexdigest()}"

    def inspect_index(command):
        assert command == ["docker", "buildx", "imagetools", "inspect", "--raw", image]
        return raw

    monkeypatch.setattr(subprocess, "check_output", inspect_index)
    resolved = {
        "index": image,
        "amd64": f"{repository}@{amd64}",
        "arm64": f"{repository}@{arm64}",
        "unrelated": f"{repository}@sha256:" + "c" * 64,
        "other_repository": f"registry.example/other/unified@{amd64}",
    }[reported]
    assert rollout.deployed_image_matches(image, resolved, rollout.linux_descriptor(image)) == (
        reported in {"index", "amd64"}
    )
    if reported == "amd64":
        assert not rollout.deployed_image_matches(image, resolved, None)


@pytest.mark.parametrize("failure", ["wrong_index", "ambiguous_platform"])
def test_prebuilt_cloud_digest_rejects_invalid_index_evidence(monkeypatch, failure):
    descriptor = {"digest": "sha256:" + "a" * 64, "platform": {"os": "linux", "architecture": "amd64"}}
    raw = json.dumps({"manifests": [descriptor, descriptor]}).encode()
    digest = "d" * 64 if failure == "wrong_index" else hashlib.sha256(raw).hexdigest()
    monkeypatch.setattr(subprocess, "check_output", lambda command: raw)
    message = "OCI index bytes differ" if failure == "wrong_index" else "one linux/amd64 descriptor"
    with pytest.raises(ValueError, match=message):
        rollout.linux_descriptor(f"registry.example/releases/unified@sha256:{digest}")


@pytest.mark.parametrize("changed", [None, "status", "stable", "traffic", "tag", "url"])
def test_receipt_is_sealed_only_while_the_verified_tag_has_zero_traffic(changed):
    proof = {
        "status": "pending" if changed == "status" else "canary_verified",
        "stable": "stable", "revision": "candidate",
        "traffic_before": {"stable": 100},
        "canary_url": "https://canary.example",
    }
    service = {"status": {"traffic": [
        {"revisionName": "other" if changed == "stable" else "stable",
         "percent": 95 if changed == "traffic" else 100},
        {"revisionName": "candidate", "tag": None if changed == "tag" else "candidate-tag",
         "percent": 5 if changed == "traffic" else 0,
         "url": "https://other.example" if changed == "url" else "https://canary.example"},
    ]}}
    if changed is None:
        confirm_zero_traffic(proof, service)
    else:
        with pytest.raises(ValueError):
            confirm_zero_traffic(proof, service)


@pytest.mark.parametrize("visual_status", [
    "passed", "all_roles", "failed", "wrong_snapshot", "legacy_readiness", "legacy_readiness_5xx",
    "legacy_readiness_slow", "wrong_canary", "prototype", "prototype_wrong_cap",
    "canary_replay", "canary_replay_failure", "paired", "paired_slow", "paired_stale", "smoke_only",
])
def test_public_visual_gate_controls_promotion_and_rollback(monkeypatch, tmp_path, visual_status):
    source = tmp_path / "yash"
    source.mkdir()
    database = tmp_path / "valuation.db"
    database.write_bytes(b"approved-test-data")
    sha = hashlib.sha256(database.read_bytes()).hexdigest()
    commit = "a" * 40
    suffix = "r20261209-121314-aaaaaaaa"
    stable = "stable-revision"
    revision = f"profsur-yash224-unified-{suffix}"
    digest = "registry/image@sha256:" + "d" * 64
    version = tmp_path / "version.json"
    version.write_text(json.dumps({
        "bundle": {"revision_suffix": suffix, "release_inputs": {
            "databases": {"valuation": {"sha256": sha if visual_status != "wrong_snapshot" else "x" * 64}}}},
        "modules": {"yash224": {"commit": commit}},
    }), encoding="utf-8")
    baseline = tmp_path / "baseline.json"
    routes = {key: {"samples": 40, "p95_ms": 100} for key in rollout.ROUTES}
    if visual_status.startswith("legacy_readiness"):
        routes["readiness"] = {"availability": "legacy_not_exposed", "path": "/healthz",
                               "samples": 40, "http_status": 503 if visual_status == "legacy_readiness_5xx" else 404}
    baseline.write_text(json.dumps({"revision": stable, "routes": routes}), encoding="utf-8")
    receipt = tmp_path / "receipt.json"
    canary_replay = visual_status.startswith("canary_replay")
    prototype = visual_status.startswith("prototype") or canary_replay
    profile = "prototype" if prototype else "shared"
    proof = tmp_path / "canary.json"
    proof.write_text(json.dumps({
        "status": "canary_verified", "cloud_browser_verified": visual_status != "wrong_canary",
        "image": digest, "revision": revision, "stable": stable, "policy": f"{profile}-v1",
        "cloud_replay": "smoke" if visual_status == "smoke_only" else "full",
    }), encoding="utf-8")
    publication = tmp_path / "publication.json"
    publication.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", [
        "rollout", "--verify-canary" if canary_replay else "--promote",
        "--project", "test-project", "--region", "test-region",
        "--image", digest, "--version", str(version),
        *(("--baseline", str(baseline)) if not visual_status.startswith("paired") else ()),
        "--receipt", str(receipt), "--public-yash-source", str(source),
        "--public-valuation-db", str(database), "--profile", profile, "--canary-receipt", str(proof),
        "--publication-evidence", str(publication),
        *(("--all-public-roles",) if visual_status == "all_roles" else ()),
    ])
    for name in ("PROFSUR_ROLE_TEST_PASSWORDS", "PROFSUR_VERIFY_USERNAME", "PROFSUR_VERIFY_PASSWORD"):
        monkeypatch.setenv(name, "test-only")
    serving = {stable: 100}
    events = []

    def cloud(*args, **kwargs):
        if args[:2] == ("services", "describe"):
            return {"status": {"url": "https://public.example", "traffic": [
                *[{"revisionName": key, "percent": value} for key, value in serving.items()],
                {"revisionName": revision, "tag": "candidate-" + hashlib.sha256(suffix.encode("ascii")).hexdigest()[:12], "url": "https://canary.example"},
            ]}}
        if args[:2] == ("revisions", "describe"):
            return {
                "status": {"imageDigest": digest, "conditions": [
                    {"type": "ContainerHealthy", "status": "True"}, {"type": "Ready", "status": "True"}
                ]},
                "metadata": {
                    "labels": {"integrated-release-policy": f"{profile}-v1"}
                    if args[-1] == revision or visual_status == "smoke_only" else {},
                    "annotations": {"autoscaling.knative.dev/maxScale":
                                    "2" if visual_status == "prototype_wrong_cap" else "1"},
                },
                "spec": {"containers": [{
                    "env": [{"name": "PROFSUR_REQUIRE_SHARED_AUTH", "value": "0"}],
                    "startupProbe": {"httpGet": {"path": "/healthz", "port": 8080}},
                }]},
            }
        if args[:2] == ("services", "update-traffic"):
            serving.clear()
            serving.update({rev: int(pct) for rev, pct in
                            (part.split("=") for part in args[-1].split(","))})
            events.append(("traffic", dict(serving)))
            return {}
        raise AssertionError(f"Unexpected cloud call {args}")

    def browser(command, **kwargs):
        if canary_replay:
            assert "--smoke" not in command
            events.append(("canary", command[2]))
            if visual_status == "canary_replay_failure" and command[2].endswith("verify_integrated_filings"):
                raise subprocess.CalledProcessError(1, command)
            return
        events.append(("browser", command[1]))
        if command[1].endswith("verify_integrated_filings.py"):
            assert "--smoke" in command
        if command[1].endswith("verify_unified_roles.py"):
            if visual_status == "all_roles":
                assert "--account" not in command
            else:
                assert command[command.index("--account") + 1] == "skumar"
        if visual_status == "failed" and command[1].endswith("verify_integrated_filings.py"):
            raise subprocess.CalledProcessError(1, command)

    def paired(public_url, canary_url, measured_stable, candidate, image, _version):
        assert serving == {stable: 100}
        assert (public_url, canary_url) == ("https://public.example", "https://canary.example")
        assert (measured_stable, candidate, image) == (stable, revision, digest)
        medians = {name: {"samples": 96, "p95_ms": 100} for name in rollout.CLOUD_ROUTES}
        candidate_routes = dict(medians)
        if visual_status == "paired_slow":
            candidate_routes["profsur"] = {"samples": 96, "p95_ms": 126}
        return {
            "revision": stable, "candidate_revision": revision,
            "candidate_image": "other" if visual_status == "paired_stale" else digest,
            "measurement": "interleaved_http", "routes": medians, "candidate_routes": candidate_routes,
        }

    monkeypatch.setattr(rollout, "measure_paired_baseline", paired)
    monkeypatch.setattr(rollout, "cloud", cloud)
    monkeypatch.setattr(rollout, "restored_version", lambda *_: {"status": "verified"})
    monkeypatch.setattr(rollout, "observe", lambda *args, **kwargs: {
        key: {"p95_ms": 1001 if visual_status == "legacy_readiness_slow" and key == "readiness" else 100}
        for key in rollout.ROUTES})
    monkeypatch.setattr(rollout.subprocess, "check_output", lambda *args, **kwargs: commit + "\n")
    monkeypatch.setattr(rollout.subprocess, "run", browser)
    if canary_replay:
        if visual_status == "canary_replay_failure":
            with pytest.raises(subprocess.CalledProcessError):
                rollout.main()
        else:
            rollout.main()
        assert serving == {stable: 100}
        assert events == [("canary", "scripts.check_bii_publication_evidence"),
                          ("canary", "scripts.verify_unified_roles"),
                          ("canary", "scripts.verify_integrated_filings")]
        recorded = json.loads(receipt.read_text(encoding="utf-8"))
        assert recorded.get("cloud_browser_verified", False) == (visual_status == "canary_replay")
    elif visual_status == "wrong_snapshot":
        with pytest.raises(SystemExit) as error:
            rollout.main()
        assert error.value.code == 2 and events == [] and not receipt.exists()
    elif visual_status in {"wrong_canary", "smoke_only"}:
        with pytest.raises(ValueError, match="Canary receipt"):
            rollout.main()
        assert events == []
    elif visual_status == "prototype_wrong_cap":
        with pytest.raises(RuntimeError, match="single-instance SQLite"):
            rollout.main()
        assert events == []
    elif visual_status == "legacy_readiness_5xx":
        with pytest.raises(ValueError, match="Missing credible stable baseline for readiness"):
            rollout.main()
        assert events == []
    elif visual_status == "legacy_readiness_slow":
        with pytest.raises(RuntimeError, match="readiness p95 exceeded 1000 ms"):
            rollout.main()
        assert events == [] and serving == {stable: 100}
    elif visual_status in ("paired_slow", "paired_stale"):
        with pytest.raises((RuntimeError, ValueError), match="before traffic changes|does not match"):
            rollout.main()
        assert serving == {stable: 100} and events == []
        recorded = json.loads(receipt.read_text(encoding="utf-8"))
        assert recorded["status"] == "failed" and recorded["failure"]["reason"]
    elif visual_status == "failed":
        with pytest.raises(subprocess.CalledProcessError):
            rollout.main()
        assert events[-1] == ("traffic", {stable: 100})
        assert json.loads(receipt.read_text(encoding="utf-8"))["status"] == "traffic_rolled_back"
    else:
        rollout.main()
        assert serving == {revision: 100}
        if prototype:
            assert [item for item in events if item[0] == "traffic"] == [("traffic", {revision: 100})]
        assert events[-1][0] == "browser" and events[-1][1].endswith("verify_integrated_filings.py")
        recorded = json.loads(receipt.read_text(encoding="utf-8"))
        assert recorded["public_verification"] == "passed"
        if visual_status == "paired":
            assert recorded["performance_baseline"]["measurement"] == "interleaved_http"
            assert receipt.with_suffix(".baseline.json").is_file()
        assert recorded["readiness_baseline"] == (
            "absolute_only_legacy_route_unavailable" if visual_status == "legacy_readiness"
            else "cloud_run_startup_probe"
        )


@pytest.mark.parametrize(("stable_policy", "requested", "expected"), [
    (None, False, "full"),
    ("prototype-v1", False, "smoke"),
    ("shared-v1", False, "full"),
    ("prototype-v1", True, "full"),
])
def test_first_cloud_replay_policy(stable_policy, requested, expected):
    assert rollout.cloud_replay_mode(stable_policy, "prototype-v1", requested) == expected


def test_prototype_only_cuts_over_once():
    assert rollout.rollout_stages(promote=True, profile="prototype") == [(0, 0), (100, 900)]
    assert rollout.rollout_stages(promote=True, profile="shared") == [
        (0, 0), (5, 600), (25, 600), (100, 900),
    ]


def test_cloud_startup_health_requires_the_configured_probe_and_healthy_container():
    revision = {
        "spec": {"containers": [{"startupProbe": {"httpGet": {"path": "/healthz", "port": 8080}}}]},
        "status": {"conditions": [
            {"type": "Ready", "status": "True"},
            {"type": "ContainerHealthy", "status": "False"},
        ]},
    }
    with pytest.raises(RuntimeError, match="has not passed"):
        rollout.cloud_startup_health(revision)
    revision["status"]["conditions"][1]["status"] = "True"
    assert rollout.cloud_startup_health(revision) == {"path": "/healthz", "port": 8080, "status": "passed"}
    revision["spec"]["containers"][0]["startupProbe"]["httpGet"]["path"] = "/api/version"
    with pytest.raises(RuntimeError, match="missing the expected"):
        rollout.cloud_startup_health(revision)
