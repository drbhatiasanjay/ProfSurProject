import hashlib
import json

import pytest

from scripts import verify_prebuilt_release
from scripts.verify_prebuilt_release import FILES, build_checkpoint, commit_pins, verify_checkpoint, verify_manifest


def make_pins(tmp_path):
    repository = "us-east1-docker.pkg.dev/project/private/image"
    env = {
        "IMAGE_REPOSITORY": repository,
        "PREBUILT_IMAGE": f"{repository}@sha256:{'a' * 64}",
        "GITHUB_SHA": "b" * 40,
        "PREBUILT_PROFSUR_COMMIT": "c" * 40,
        "PREBUILT_YASH_COMMIT": "d" * 40,
        "YASH_COMMIT": "d" * 40,
        "YASH_VALIDATOR_COMMIT": "e" * 40,
        "PREBUILT_MANIFEST_OBJECT": "gs://private/manifest.json#1",
        "RELEASE_EVIDENCE_OBJECT": "gs://private/evidence.json#2",
        "RELEASE_EVIDENCE_SHA256": "f" * 64,
        "BASE_IMAGE": f"{repository}-base@sha256:{'1' * 64}",
        "SHARED_UI_SHA256": "2" * 64,
    }
    rows = []
    for key, (filename, _) in FILES.items():
        payload = filename.encode()
        (tmp_path / filename).write_bytes(payload)
        binding = key.removeprefix("PREIPO_")
        env[f"{binding}_SHA256"] = hashlib.sha256(payload).hexdigest()
        env[f"{binding}_OBJECT"] = f"gs://private/{filename}#3"
        rows.append({
            "variable": key,
            "sha256": env[f"{binding}_SHA256"],
            "generation": env[f"{binding}_OBJECT"],
            "bytes": len(payload),
        })
    manifest = {
        "profsur": env["PREBUILT_PROFSUR_COMMIT"],
        "preipo": env["PREBUILT_YASH_COMMIT"],
        "image": env["PREBUILT_IMAGE"],
        "base_image": env["BASE_IMAGE"],
        "shared_ui_sha256": env["SHARED_UI_SHA256"],
        "version_sha256": "3" * 64,
        "inputs": {"value": rows, "Count": 4},
    }
    return env, manifest


def pin_manifest(tmp_path, manifest, env):
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    env["PREBUILT_MANIFEST_SHA256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    return path


def test_prebuilt_manifest_allows_an_explicitly_pinned_older_bundled_commit(tmp_path):
    env, manifest = make_pins(tmp_path)
    path = pin_manifest(tmp_path, manifest, env)
    verified, _ = verify_manifest(path, tmp_path, env)
    assert verified["profsur"] != env["GITHUB_SHA"]
    assert verified["profsur"] == env["PREBUILT_PROFSUR_COMMIT"]
    manifest["profsur"] = env["GITHUB_SHA"]
    path = pin_manifest(tmp_path, manifest, env)
    with pytest.raises(ValueError, match="protected source pins"):
        verify_manifest(path, tmp_path, env)


def test_prebuilt_rejects_cross_repository_digest_even_if_configured(tmp_path):
    env, manifest = make_pins(tmp_path)
    env["PREBUILT_IMAGE"] = manifest["image"] = manifest["image"].replace("/private/", "/different/")
    path = pin_manifest(tmp_path, manifest, env)
    with pytest.raises(ValueError, match="configured Artifact Registry repository"):
        build_checkpoint(path, tmp_path, passing_proof(tmp_path), env)


def passing_proof(work):
    proof = work / "proof"
    proof.mkdir()
    (proof / "pre-ipo-publication-gate.json").write_text(
        '{"status":"PASS","source_readback":{"status":"PASS"}}', encoding="utf-8"
    )
    return proof


def test_prebuilt_rejects_drifted_download_before_creating_checkpoint(tmp_path):
    env, manifest = make_pins(tmp_path)
    path = pin_manifest(tmp_path, manifest, env)
    filename = FILES["VALUATION"][0]
    (tmp_path / filename).write_bytes(b"X" * len(filename))
    proof = passing_proof(tmp_path)
    with pytest.raises(ValueError, match="VALUATION.*downloaded bytes"):
        build_checkpoint(path, tmp_path, proof, env)
    assert not (proof / "image.txt").exists()


def test_failed_publication_cannot_emit_checkpoint(tmp_path):
    proof = tmp_path / "proof"
    proof.mkdir()
    (proof / "pre-ipo-publication-gate.json").write_text('{"status":"BLOCKED"}', encoding="utf-8")
    with pytest.raises(ValueError, match="passing publication proof"):
        build_checkpoint(tmp_path / "no-manifest", tmp_path, proof, {})
    assert not (proof / "image.txt").exists()


def test_downstream_prebuilt_checkpoint_is_bound_to_both_source_commits_and_gate(tmp_path):
    env, manifest = make_pins(tmp_path)
    pin_manifest(tmp_path, manifest, env)
    proof = passing_proof(tmp_path)
    image = env["PREBUILT_IMAGE"]
    (proof / "image.txt").write_text(image + "\n", encoding="utf-8")
    (proof / "version.json").write_text("{}", encoding="utf-8")
    (proof / "storage-generations.json").write_text("{}", encoding="utf-8")
    receipt = {
        "commits": commit_pins(env),
        "manifest_sha256": env["PREBUILT_MANIFEST_SHA256"],
        "manifest_generation": env["PREBUILT_MANIFEST_OBJECT"],
        "image": image,
        "version_sha256": hashlib.sha256((proof / "version.json").read_bytes()).hexdigest(),
        "publication_gate_sha256": hashlib.sha256((proof / "pre-ipo-publication-gate.json").read_bytes()).hexdigest(),
        "publication_object": env["RELEASE_EVIDENCE_OBJECT"],
        "publication_sha256": env["RELEASE_EVIDENCE_SHA256"],
        "storage_generations_sha256": hashlib.sha256((proof / "storage-generations.json").read_bytes()).hexdigest(),
    }
    (proof / "prebuilt-intake.json").write_text(json.dumps(receipt), encoding="utf-8")
    verify_checkpoint(proof, env)
    with pytest.raises(ValueError, match="protected pins"):
        verify_checkpoint(proof, {**env, "YASH_VALIDATOR_COMMIT": "1" * 40})
    with pytest.raises(ValueError, match="protected pins"):
        verify_checkpoint(proof, {**env, "PREBUILT_IMAGE": image.replace("a" * 64, "4" * 64)})


def test_read_only_prebuilt_binds_profile_and_needs_no_publication_proof(tmp_path, monkeypatch):
    env, manifest = make_pins(tmp_path)
    env["READ_ONLY_REVIEW"] = "true"
    manifest["review_profile"] = "read_only_review"
    manifest["version_sha256"] = hashlib.sha256(b"{}").hexdigest()
    del env["RELEASE_EVIDENCE_OBJECT"], env["RELEASE_EVIDENCE_SHA256"]
    manifest_path = pin_manifest(tmp_path, manifest, env)
    proof = tmp_path / "proof"
    proof.mkdir()
    profile = proof / "read-only-profile.json"
    profile.write_text('{"profile":"read_only_review","statutory_publication":"not_requested"}', encoding="utf-8")
    (proof / "storage-generations.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(verify_prebuilt_release, "verify_embedded_release", lambda *_: (b"{}", "sha256:" + "9" * 64))

    build_checkpoint(manifest_path, tmp_path, proof, env)
    verify_checkpoint(proof, env)
    receipt = json.loads((proof / "prebuilt-intake.json").read_bytes())
    assert receipt["review_profile"] == "read_only_review"
    assert "publication_gate_sha256" not in receipt
    profile.write_text('{}', encoding="utf-8")
    with pytest.raises(ValueError, match="read-only profile proof"):
        verify_checkpoint(proof, env)


@pytest.mark.parametrize("review_mode,manifest_profile", [
    ("true", "statutory_publication"),
    ("false", "read_only_review"),
])
def test_prebuilt_cannot_switch_publication_profiles(tmp_path, review_mode, manifest_profile):
    env, manifest = make_pins(tmp_path)
    env["READ_ONLY_REVIEW"] = review_mode
    manifest["review_profile"] = manifest_profile
    path = pin_manifest(tmp_path, manifest, env)
    with pytest.raises(ValueError, match="requested review profile"):
        verify_manifest(path, tmp_path, env)


def test_statutory_prebuilt_rejects_read_only_profile_without_publication_pass(tmp_path):
    env, manifest = make_pins(tmp_path)
    path = pin_manifest(tmp_path, manifest, env)
    proof = passing_proof(tmp_path)
    (proof / "pre-ipo-publication-gate.json").write_text('{"status":"BLOCKED"}', encoding="utf-8")
    (proof / "read-only-profile.json").write_text(
        '{"profile":"read_only_review","statutory_publication":"not_requested"}', encoding="utf-8"
    )
    with pytest.raises(ValueError, match="passing publication proof"):
        build_checkpoint(path, tmp_path, proof, env)
    assert not (proof / "image.txt").exists()
