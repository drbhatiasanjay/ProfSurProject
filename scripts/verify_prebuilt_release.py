"""Verify a protected prebuilt release and emit the existing checkpoint inputs."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import tarfile
from pathlib import Path


SHA256 = re.compile(r"[0-9a-f]{64}")
COMMIT = re.compile(r"[0-9a-f]{40}")
OBJECT = re.compile(r"gs://[^\s#]+#[0-9]+")
READ_ONLY_PROFILE = {"profile": "read_only_review", "statutory_publication": "not_requested"}

FILES = {
    "CMIE": ("cmie.db", "/app/profsur_app/capital_structure.db"),
    "VALUATION": ("valuation.db", "/app/yash224_app/data/valuation.db"),
    "PREIPO_REVIEW_SUPPLEMENT": ("review-supplement.json", "/app/reviewed-evidence/supplement.json"),
    "PREIPO_REVIEW_PROVENANCE": ("review-provenance.json", "/app/reviewed-evidence/provenance.json"),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def file_hash(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def commit_pins(env):
    return {
        "workflow": env["GITHUB_SHA"],
        "profsur": env["PREBUILT_PROFSUR_COMMIT"],
        "yash": env["YASH_COMMIT"],
        "validator": env["YASH_VALIDATOR_COMMIT"],
    }


def verify_manifest(manifest_path, work, env):
    expected = env["PREBUILT_MANIFEST_SHA256"]
    require(
        SHA256.fullmatch(expected) and file_hash(manifest_path) == expected,
        "Prebuilt release manifest does not match its protected SHA-256.",
    )
    manifest = json.loads(manifest_path.read_bytes())
    expected_profile = "read_only_review" if env.get("READ_ONLY_REVIEW") == "true" else "statutory_publication"
    require(
        manifest.get("review_profile", "statutory_publication") == expected_profile,
        "Prebuilt release manifest does not match the requested review profile.",
    )
    pins = commit_pins(env)
    require(all(COMMIT.fullmatch(sha) for sha in pins.values()), "Prebuilt commit pins must be full Git SHAs.")
    require(
        manifest["profsur"] == pins["profsur"]
        and manifest["preipo"] == pins["yash"] == env["PREBUILT_YASH_COMMIT"],
        "Prebuilt source commits differ from the protected source pins.",
    )
    image = manifest["image"]
    repository = env["IMAGE_REPOSITORY"]
    require(
        re.fullmatch(r"[a-z0-9.-]+-docker\.pkg\.dev/[a-z0-9-]+/[a-z0-9-]+/[a-z0-9._/-]+", repository)
        and re.fullmatch(re.escape(repository) + r"@sha256:[0-9a-f]{64}", image)
        and image == env["PREBUILT_IMAGE"],
        "Prebuilt image must be the protected digest in the configured Artifact Registry repository.",
    )
    require(SHA256.fullmatch(manifest["version_sha256"]), "Prebuilt release is missing its embedded version pin.")

    # The frozen 52017 manifest uses PowerShell's array wrapper.
    rows = manifest["inputs"]
    if isinstance(rows, dict) and set(rows) == {"value", "Count"} and rows["Count"] == len(rows["value"]):
        rows = rows["value"]
    require(isinstance(rows, list), "Prebuilt release requires an immutable input list.")
    entries = {row["variable"]: row for row in rows}
    require(len(rows) == len(FILES) and set(entries) == FILES.keys(), "Prebuilt release must pin all four inputs exactly once.")
    for key, (filename, _) in FILES.items():
        row = entries[key]
        binding = key.removeprefix("PREIPO_")
        digest = row["sha256"]
        generation = row["generation"]
        require(
            OBJECT.fullmatch(generation)
            and generation == env[f"{binding}_OBJECT"]
            and SHA256.fullmatch(digest)
            and digest == env[f"{binding}_SHA256"]
            and type(row["bytes"]) is int
            and (work / filename).stat().st_size == row["bytes"]
            and file_hash(work / filename) == digest,
            f"Prebuilt {key} does not match its protected object generation and downloaded bytes.",
        )
    require(
        manifest["base_image"] == env["BASE_IMAGE"] and manifest["shared_ui_sha256"] == env["SHARED_UI_SHA256"],
        "Prebuilt release base or shared UI differs from the protected pins.",
    )
    return manifest, entries


def linux_descriptor(image):
    raw = subprocess.check_output(["docker", "buildx", "imagetools", "inspect", "--raw", image])
    require(hashlib.sha256(raw).hexdigest() == image.split("@sha256:")[1], "Registry OCI index bytes differ from the pinned digest.")
    index = json.loads(raw)
    descriptors = [
        row for row in index.get("manifests", [])
        if row.get("platform", {}).get("architecture") == "amd64" and row.get("platform", {}).get("os") == "linux"
    ]
    require(len(descriptors) == 1, "The pinned image must include one linux/amd64 descriptor.")
    digest = descriptors[0]["digest"]
    require(re.fullmatch(r"sha256:[0-9a-f]{64}", digest), "Invalid linux/amd64 descriptor digest.")
    return digest


def image_file(container, path, *, read_bytes=False):
    with subprocess.Popen(["docker", "cp", f"{container}:{path}", "-"], stdout=subprocess.PIPE) as copy:
        with tarfile.open(fileobj=copy.stdout, mode="r|*") as archive:
            item = archive.next()
            require(item and item.isfile() and item.name == Path(path).name, f"Expected a regular embedded file at {path}.")
            with archive.extractfile(item) as stream:
                if read_bytes:
                    require(item.size < 1024 * 1024, "Embedded version exceeds the metadata size limit.")
                    value = stream.read()
                else:
                    value = hashlib.file_digest(stream, "sha256").hexdigest()
            require(archive.next() is None, f"Unexpected archive entries at {path}.")
        # Drain Docker's archive trailer before waiting for its exit status.
        for _ in iter(lambda: copy.stdout.read(65536), b""):
            pass
        require(copy.wait() == 0, f"Could not read embedded file {path}.")
    return value


def verify_embedded_release(manifest, entries):
    image = manifest["image"]
    descriptor = linux_descriptor(image)
    if "linux_amd64_manifest" in manifest:
        require(descriptor == manifest["linux_amd64_manifest"], "Prebuilt linux/amd64 descriptor differs from the manifest.")
    subprocess.run(["docker", "pull", "--platform", "linux/amd64", image], check=True)
    container = subprocess.check_output(["docker", "create", "--platform", "linux/amd64", image], text=True).strip()
    require(re.fullmatch(r"[0-9a-f]{64}", container), "Docker did not identify the disposable inspection container.")
    try:
        version_bytes = image_file(container, "/app/version.json", read_bytes=True)
        require(
            hashlib.sha256(version_bytes).hexdigest() == manifest["version_sha256"],
            "Embedded version bytes do not match the prebuilt manifest.",
        )
        version = json.loads(version_bytes)
        bundle = version["bundle"]
        modules = version["modules"]
        release = bundle["release_inputs"]
        require(
            bundle["release_id"] == manifest["release_id"]
            and bundle["shared_ui_sha256"] == manifest["shared_ui_sha256"]
            and release["base_image"] == manifest["base_image"]
            and modules["profsur"]["commit"] == manifest["profsur"]
            and modules["yash224"]["commit"] == manifest["preipo"],
            "Embedded release identity differs from the prebuilt manifest.",
        )
        version_hashes = {
            "CMIE": release["databases"]["cmie"]["sha256"],
            "VALUATION": release["databases"]["valuation"]["sha256"],
            "PREIPO_REVIEW_SUPPLEMENT": release["reviewed_evidence"]["supplement_sha256"],
            "PREIPO_REVIEW_PROVENANCE": release["reviewed_evidence"]["provenance_sha256"],
        }
        for key, (_, path) in FILES.items():
            require(
                version_hashes[key] == entries[key]["sha256"] == image_file(container, path),
                f"Embedded {key} bytes differ from the pinned release input.",
            )
    finally:
        subprocess.run(["docker", "rm", "-v", container], check=True, stdout=subprocess.DEVNULL)
    return version_bytes, descriptor


def verify_publication(proof):
    evidence = json.loads(proof.read_bytes())
    require(
        evidence["status"] == "PASS" and evidence.get("source_readback", {}).get("status") == "PASS",
        "A passing publication proof is required before emitting a prebuilt checkpoint.",
    )
    return file_hash(proof)


def verify_release_proof(proof, env):
    if env.get("READ_ONLY_REVIEW") == "true":
        profile = proof / "read-only-profile.json"
        require(
            json.loads(profile.read_bytes()) == READ_ONLY_PROFILE,
            "A read-only profile proof is required before emitting a prebuilt review checkpoint.",
        )
        return {"review_profile": "read_only_review", "read_only_profile_sha256": file_hash(profile)}
    return {
        "publication_gate_sha256": verify_publication(proof / "pre-ipo-publication-gate.json"),
        "publication_object": env["RELEASE_EVIDENCE_OBJECT"],
        "publication_sha256": env["RELEASE_EVIDENCE_SHA256"],
    }


def build_checkpoint(manifest_path, work, proof, env):
    release_proof = verify_release_proof(proof, env)
    manifest, entries = verify_manifest(manifest_path, work, env)
    version_bytes, descriptor = verify_embedded_release(manifest, entries)
    (proof / "version.json").write_bytes(version_bytes)
    (proof / "image.txt").write_text(manifest["image"] + "\n", encoding="utf-8")
    receipt = {
        "commits": commit_pins(env),
        "manifest_sha256": env["PREBUILT_MANIFEST_SHA256"],
        "manifest_generation": env["PREBUILT_MANIFEST_OBJECT"],
        "image": manifest["image"],
        "linux_amd64_descriptor": descriptor,
        "version_sha256": manifest["version_sha256"],
        **release_proof,
        "storage_generations_sha256": file_hash(proof / "storage-generations.json"),
    }
    (proof / "prebuilt-intake.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")


def verify_checkpoint(proof, env):
    receipt = json.loads((proof / "prebuilt-intake.json").read_bytes())
    release_proof = verify_release_proof(proof, env)
    require(
        receipt["commits"] == commit_pins(env)
        and receipt["manifest_sha256"] == env["PREBUILT_MANIFEST_SHA256"]
        and receipt["manifest_generation"] == env["PREBUILT_MANIFEST_OBJECT"]
        and receipt["image"] == (proof / "image.txt").read_text(encoding="utf-8").strip() == env["PREBUILT_IMAGE"]
        and receipt["version_sha256"] == file_hash(proof / "version.json")
        and all(receipt.get(key) == value for key, value in release_proof.items())
        and receipt["storage_generations_sha256"] == file_hash(proof / "storage-generations.json"),
        "The prebuilt release checkpoint differs from its protected pins or publication proof.",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="mode", required=True)
    intake = commands.add_parser("intake")
    intake.add_argument("manifest", type=Path)
    intake.add_argument("work", type=Path)
    intake.add_argument("proof", type=Path)
    checkpoint = commands.add_parser("checkpoint")
    checkpoint.add_argument("proof", type=Path)
    args = parser.parse_args()
    try:
        if args.mode == "intake":
            build_checkpoint(args.manifest, args.work, args.proof, os.environ)
        else:
            verify_checkpoint(args.proof, os.environ)
    except (KeyError, ValueError, TypeError, OSError, tarfile.TarError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Prebuilt release rejected: {error}\n")


if __name__ == "__main__":
    main()
