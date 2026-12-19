"""Roll out a previously rehearsed, immutable unified container on Cloud Run."""

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from scripts.unified_release_checks import ROUTES, file_sha256, observe


def cloud(*args: str, project: str, region: str) -> dict:
    result = subprocess.run(
        ["gcloud", "run", *args, "--project", project, "--region", region, "--format=json", "--quiet"],
        check=True, text=True, capture_output=True, timeout=600,
    )
    return json.loads(result.stdout)


def traffic(service: dict) -> dict[str, int]:
    return {x["revisionName"]: x["percent"] for x in service["status"]["traffic"] if x.get("percent", 0)}


def cloud_replay_mode(stable_policy: str | None, policy: str, requested: bool) -> str:
    return "full" if requested or stable_policy != policy else "smoke"


def rollout_stages(*, promote: bool, profile: str) -> list[tuple[int, int]]:
    if not promote:
        return [(0, 0)]
    if profile == "prototype":
        return [(0, 0), (100, 900)]
    return [(0, 0), (5, 600), (25, 600), (100, 900)]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--region", required=True)
    parser.add_argument("--image", required=True)
    parser.add_argument("--version", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--auth-dsn-secret", help="Secret Manager name and pinned version for the shared auth DSN")
    parser.add_argument("--cloud-sql-instance", help="Optional Cloud SQL instance connection name")
    parser.add_argument("--profile", choices=("prototype", "shared"), default="shared")
    parser.add_argument("--full-cloud-checks", action="store_true")
    parser.add_argument("--canary-receipt", type=Path)
    parser.add_argument("--verify-canary", action="store_true",
                        help="Run signed-in checks and record the promotion receipt in this script")
    parser.add_argument("--publication-evidence", type=Path,
                        help="Approved Pre-IPO publication evidence for a script-verified canary")
    parser.add_argument("--promote", action="store_true")
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--public-yash-source", type=Path)
    parser.add_argument("--public-valuation-db", type=Path)
    args = parser.parse_args()
    if args.promote and args.verify_canary:
        parser.error("Verify the zero-traffic canary before requesting promotion.")
    if args.verify_canary and args.publication_evidence is None:
        parser.error("Script-only canary verification requires approved publication evidence.")
    if args.promote and args.canary_receipt is None:
        parser.error("Production promotion requires the verified canary receipt.")
    if (args.promote or args.verify_canary) and not (args.public_yash_source and args.public_valuation_db):
        parser.error("Signed-in verification requires pinned source and valuation data.")
    if not re.fullmatch(r"[^@\s]+@sha256:[0-9a-f]{64}", args.image):
        parser.error("Supply the rehearsed Artifact Registry image digest")
    if args.promote and args.baseline is None:
        parser.error("Promotion requires the independently measured stable performance baseline")
    if (args.promote or args.verify_canary) and not all(os.environ.get(key) for key in (
        "PROFSUR_ROLE_TEST_PASSWORDS", "PROFSUR_VERIFY_USERNAME", "PROFSUR_VERIFY_PASSWORD",
    )):
        parser.error("Signed-in verification requires role and dedicated browser credentials.")
    if not args.promote and args.profile == "shared" and not re.fullmatch(
        r"[A-Za-z0-9_-]+:[1-9][0-9]*", args.auth_dsn_secret or "",
    ):
        parser.error("A pinned --auth-dsn-secret version is required for the canary")
    version = json.loads(args.version.read_text(encoding="utf-8"))
    bundle = version["bundle"]
    if args.promote or args.verify_canary:
        expected_db = bundle["release_inputs"]["databases"]["valuation"]["sha256"]
        if file_sha256(args.public_valuation_db) != expected_db:
            parser.error("Signed-in verification requires the rehearsed valuation snapshot.")
        public_commit = subprocess.check_output(
            ["git", "-C", str(args.public_yash_source), "rev-parse", "HEAD"],
            text=True, timeout=20,
        ).strip()
        if public_commit != version["modules"]["yash224"]["commit"]:
            parser.error("Signed-in verification requires the rehearsed Pre-IPO source revision.")
    if args.verify_canary:
        subprocess.run(
            [sys.executable, "-m", "scripts.check_bii_publication_evidence",
             "--evidence", str(args.publication_evidence.resolve(strict=True)),
             "--database", str(args.public_valuation_db.resolve(strict=True)),
             "--yash-commit", public_commit, "--valuation-sha256", expected_db],
            cwd=args.public_yash_source, check=True, timeout=120,
        )
    suffix = bundle["revision_suffix"]
    if not re.fullmatch(r"r\d{8}-\d{6}-[0-9a-f]{8}", suffix):
        parser.error("Invalid staged revision suffix")
    service = "profsur-yash224-unified"
    revision = f"{service}-{suffix}"
    target = {"project": args.project, "region": args.region}
    def describe() -> dict:
        return cloud("services", "describe", service, **target)

    current = describe()
    prior = traffic(current)
    if len(prior) != 1 or list(prior.values()) != [100] or revision in prior:
        raise RuntimeError(f"Expected one distinct stable revision at 100%, found {prior}")
    stable = next(iter(prior))
    policy = f"{args.profile}-v1"
    stable_revision = cloud("revisions", "describe", stable, **target)
    stable_policy = stable_revision.get("metadata", {}).get("labels", {}).get("integrated-release-policy")
    mode = cloud_replay_mode(stable_policy, policy, args.full_cloud_checks)
    if args.promote:
        canary_proof = json.loads(args.canary_receipt.read_text(encoding="utf-8"))
        if (
            canary_proof.get("status") != "canary_verified"
            or canary_proof.get("cloud_browser_verified") is not True
            or canary_proof.get("image") != args.image
            or canary_proof.get("revision") != revision
            or canary_proof.get("stable") != stable
            or canary_proof.get("policy") != policy
            or canary_proof.get("cloud_replay") not in ("full", mode)
        ):
            raise ValueError("Canary receipt does not establish browser verification for this rollout.")
    limits = {name: config[2] for name, config in ROUTES.items()}
    readiness_baseline = "relative_and_absolute"
    if args.baseline:
        baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
        if baseline["revision"] != stable:
            raise ValueError("Performance baseline was collected against a different stable revision")
        if baseline.get("errors"):
            raise ValueError("Performance baseline has failed route observations")
        for name, limit in limits.items():
            reference = baseline["routes"][name]
            if (
                name == "readiness"
                and reference.get("availability") == "legacy_not_exposed"
                and reference.get("path") == ROUTES[name][0]
                and reference.get("http_status") == 404
                and reference["samples"] >= 40
            ):
                readiness_baseline = "absolute_only_legacy_route_unavailable"
                continue
            if reference["samples"] < 40 or not reference.get("p95_ms", 0) > 0:
                raise ValueError(f"Missing credible stable baseline for {name}")
            limits[name] = min(limit, max(100, reference["p95_ms"] * 1.25))
    receipt = {
        "image": args.image, "revision": revision, "stable": stable, "policy": policy,
        "cloud_replay": canary_proof["cloud_replay"] if args.promote else mode,
        "observations": [], "status": "pending",
    }
    if args.promote:
        receipt["readiness_baseline"] = readiness_baseline
    args.receipt.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    tag = f"candidate-{suffix}"
    canary_exists = any(
        item.get("revisionName") == revision and item.get("tag") == tag
        for item in current["status"]["traffic"]
    )
    if not args.promote and not canary_exists:
        if args.profile == "prototype":
            auth_flags = [
                "--update-env-vars", "PROFSUR_REQUIRE_SHARED_AUTH=0",
                "--remove-secrets", "PROFSUR_AUTH_DSN",
                "--clear-cloudsql-instances", "--max-instances", "1",
            ]
        else:
            auth_flags = [
                "--update-env-vars", "PROFSUR_REQUIRE_SHARED_AUTH=1",
                "--update-secrets", f"PROFSUR_AUTH_DSN={args.auth_dsn_secret}",
                "--max-instances", "default",
            ]
            if args.cloud_sql_instance:
                auth_flags.extend(("--set-cloudsql-instances", args.cloud_sql_instance))
            else:
                auth_flags.append("--clear-cloudsql-instances")
        cloud(
            "deploy", service, "--image", args.image,
            "--revision-suffix", suffix, "--no-traffic", "--tag", tag,
            "--update-labels", f"integrated-release-policy={policy}",
            *auth_flags,
            "--startup-probe=httpGet.path=/healthz,httpGet.port=8080,periodSeconds=5,failureThreshold=30",
            **target,
        )
    deployed = cloud("revisions", "describe", revision, **target)
    if deployed["status"]["imageDigest"].rsplit("@", 1)[-1] != args.image.rsplit("@", 1)[-1]:
        raise RuntimeError("Cloud Run revision digest differs from the rehearsed image")
    metadata = deployed["metadata"]
    if metadata.get("labels", {}).get("integrated-release-policy") != policy:
        raise RuntimeError("Cloud Run revision release profile differs from the rehearsal")
    if args.profile == "prototype":
        auth_env = {entry["name"]: entry for entry in deployed["spec"]["containers"][0].get("env", [])}
        annotations = metadata.get("annotations", {})
        if (
            auth_env.get("PROFSUR_REQUIRE_SHARED_AUTH", {}).get("value") != "0"
            or "PROFSUR_AUTH_DSN" in auth_env
            or annotations.get("autoscaling.knative.dev/maxScale") != "1"
            or annotations.get("run.googleapis.com/cloudsql-instances")
        ):
            raise RuntimeError("Prototype revision requires single-instance SQLite authentication")
    state = describe()
    if traffic(state) != prior:
        raise RuntimeError("Serving traffic changed while preparing the canary")
    canary = next(item["url"] for item in state["status"]["traffic"]
                  if item.get("tag") == tag and item.get("revisionName") == revision)
    receipt["canary_url"] = canary
    traffic_changed = False
    expected = prior
    try:
        for percent, seconds in rollout_stages(promote=args.promote, profile=args.profile):
            if traffic(describe()) != expected:
                raise RuntimeError("Traffic changed outside this release")
            if percent:
                expected = {revision: percent}
                if percent < 100:
                    expected[stable] = 100 - percent
                traffic_changed = True
                split = ",".join(f"{name}={amount}" for name, amount in expected.items())
                cloud("services", "update-traffic", service, "--to-revisions", split, **target)
                for _ in range(30):
                    if traffic(describe()) == expected:
                        break
                    time.sleep(2)
                else:
                    raise RuntimeError(f"Traffic did not converge to {expected}")
            probe_url = describe()["status"]["url"] if percent == 100 else canary
            metrics = observe(probe_url, version, samples=40, concurrency=7, duration=seconds)
            receipt["observations"].append({"traffic_percent": percent, "metrics": metrics})
            for name, result in metrics.items():
                limit = limits[name]
                if result["p95_ms"] > limit:
                    raise RuntimeError(f"{name} p95 exceeded {limit} ms at {percent}% traffic")
        if args.verify_canary:
            role_command = [
                sys.executable, "-m", "scripts.verify_unified_roles",
                "--url", canary, "--output", str(args.receipt.parent / "canary-roles"),
            ]
            filing_command = [
                sys.executable, "-m", "scripts.verify_integrated_filings",
                "--url", canary, "--version", str(args.version),
                "--yash-source", str(args.public_yash_source),
                "--valuation-db", str(args.public_valuation_db),
                "--output", str(args.receipt.parent / "canary-filings"), "--verify-exports",
            ]
            if mode == "smoke":
                role_command.extend(("--account", "skumar"))
                filing_command.append("--smoke")
            subprocess.run(role_command, check=True, timeout=420)
            subprocess.run(filing_command, check=True, timeout=1200)
            if traffic(describe()) != prior:
                raise RuntimeError("Serving traffic changed during zero-traffic canary verification")
            receipt["cloud_browser_verified"] = True
        if args.promote:
            public = describe()["status"]["url"]
            subprocess.run(
                [sys.executable, str(Path(__file__).with_name("verify_unified_roles.py")),
                 "--url", public, "--account", "skumar", "--output", str(args.receipt.parent / "public-roles")],
                check=True, timeout=240,
            )
            subprocess.run(
                [sys.executable, str(Path(__file__).with_name("verify_integrated_filings.py")),
                 "--url", public, "--version", str(args.version),
                 "--yash-source", str(args.public_yash_source),
                 "--valuation-db", str(args.public_valuation_db),
                 "--output", str(args.receipt.parent / "public-filings"), "--smoke", "--verify-exports"],
                check=True, timeout=900,
            )
            receipt["public_verification"] = "passed"
        receipt["status"] = "promoted" if args.promote else "canary_verified"
    except (Exception, KeyboardInterrupt):
        receipt["status"] = "failed"
        if traffic_changed:
            serving = traffic(describe())
            if serving != prior:
                if serving != expected:
                    raise RuntimeError("Rollback requires operator reconciliation of unexpected traffic")
                cloud("services", "update-traffic", service, "--to-revisions", f"{stable}=100", **target)
                for _ in range(30):
                    if traffic(describe()) == prior:
                        receipt["status"] = "traffic_rolled_back"
                        break
                    time.sleep(2)
                else:
                    raise RuntimeError("Rollback traffic did not converge")
        raise
    finally:
        args.receipt.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
