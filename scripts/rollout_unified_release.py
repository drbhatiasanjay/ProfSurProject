"""Roll out a previously rehearsed, immutable unified container on Cloud Run."""

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from urllib.request import urlopen
from hashlib import sha256
from pathlib import Path

from scripts.unified_release_checks import (
    CLOUD_ROUTES,
    ROUTES,
    RouteProbeError,
    file_sha256,
    measure_paired_baseline,
    observe,
)
from scripts.verify_prebuilt_release import linux_descriptor


def deployed_image_matches(image: str, reported: str, linux_amd64: str | None) -> bool:
    repository, digest = image.rsplit("@", 1)
    if linux_amd64 is None:
        return reported.rsplit("@", 1)[-1] == digest
    return reported in (image, f"{repository}@{linux_amd64}")


def cloud(*args: str, project: str, region: str) -> dict:
    executable = shutil.which("gcloud.cmd" if os.name == "nt" else "gcloud")
    if not executable:
        raise FileNotFoundError("Google Cloud CLI was not found on PATH.")
    result = subprocess.run(
        [executable, "run", *args, "--project", project, "--region", region, "--format=json", "--quiet"],
        check=True, text=True, capture_output=True, timeout=600,
    )
    return json.loads(result.stdout)


def cloud_startup_health(revision: dict):
    probe = revision["spec"]["containers"][0].get("startupProbe", {}).get("httpGet", {})
    conditions = {c["type"]: c.get("status") for c in revision["status"]["conditions"]}
    if probe.get("path") != "/healthz" or probe.get("port") != 8080:
        raise RuntimeError("Cloud Run revision is missing the expected gateway startup probe")
    if conditions.get("ContainerHealthy") != "True" or conditions.get("Ready") != "True":
        raise RuntimeError("Cloud Run revision has not passed the gateway startup probe")
    return {"path": probe["path"], "port": probe["port"], "status": "passed"}


def traffic(service: dict) -> dict[str, int]:
    return {x["revisionName"]: x["percent"] for x in service["status"]["traffic"] if x.get("percent", 0)}


def restored_version(url, revision):
    observed = None
    for attempt in range(3):
        try:
            with urlopen(url.rstrip("/") + "/api/version", timeout=5) as response:
                observed = json.load(response)["bundle"]["revision_suffix"]
            if revision == f"profsur-yash224-unified-{observed}":
                return {"status": "verified", "observed_suffix": observed}
        except (OSError, ValueError, KeyError, TypeError):
            pass
        if attempt < 2:
            time.sleep(2)
    return {"status": "unverified", "observed_suffix": observed}


def cloud_request_latency(project, revision, url, route, window):
    executable = shutil.which("gcloud.cmd" if os.name == "nt" else "gcloud")
    query = (
        f'resource.type="cloud_run_revision" AND resource.labels.revision_name="{revision}" AND '
        f'logName="projects/{project}/logs/run.googleapis.com%2Frequests" AND '
        f'httpRequest.requestUrl={json.dumps(url.rstrip("/") + route)} AND httpRequest.requestMethod="GET" AND '
        f'timestamp >= "{window["started_at"]}" AND timestamp <= "{window["ended_at"]}"'
    )
    try:
        if not executable:
            raise FileNotFoundError("gcloud")
        response = subprocess.run(
            [executable, "logging", "read", query, "--project", project, "--limit=1000", "--format=json"],
            check=True, capture_output=True, text=True, timeout=20,
        )
        latencies, statuses = [], {}
        for row in json.loads(response.stdout):
            request = row["httpRequest"]
            status = str(request["status"])
            statuses[status] = statuses.get(status, 0) + 1
            if "latency" in request:
                latencies.append(float(request["latency"].removesuffix("s")) * 1000)
        latencies.sort()
        count = len(latencies)
        return {"samples": count, "http_status_counts": statuses,
                "status": "measured" if count >= 40 else "insufficient_or_delayed",
                "p95_ms": round(latencies[math.ceil(.95 * count) - 1], 2) if count >= 40 else None}
    except (OSError, subprocess.SubprocessError, ValueError, TypeError, KeyError) as error:
        return {"status": "unavailable", "error_type": type(error).__name__}


def cloud_replay_mode(stable_policy: str | None, policy: str, requested: bool) -> str:
    return "full" if requested or stable_policy != policy else "smoke"


def rollout_stages(*, promote: bool, profile: str) -> list[tuple[int, int]]:
    if not promote:
        return [(0, 0)]
    if profile == "prototype":
        return [(0, 0), (100, 900)]
    return [(0, 0), (5, 600), (25, 600), (100, 900)]


def baseline_limits(baseline, stable, revision, image):
    limits = {name: config[2] for name, config in ROUTES.items()}
    if baseline["revision"] != stable or baseline.get("errors"):
        raise ValueError("Performance baseline is for a different stable revision or contains failed observations.")
    paired = baseline.get("measurement") == "interleaved_http"
    if paired and (baseline.get("candidate_revision") != revision or baseline.get("candidate_image") != image):
        raise ValueError("Paired performance baseline does not match the candidate revision and image.")
    readiness = "cloud_run_startup_probe"
    for name, limit in limits.items():
        if name == "readiness" and (paired or name not in baseline["routes"]):
            continue
        reference = baseline["routes"].get(name, {})
        if (
            name == "readiness"
            and reference.get("availability") == "legacy_not_exposed"
            and reference.get("path") == ROUTES[name][0]
            and reference.get("http_status") == 404
            and 40 <= reference.get("samples", 0)
        ):
            readiness = "absolute_only_legacy_route_unavailable"
            continue
        p95 = reference.get("p95_ms", 0)
        if reference.get("samples", 0) < 40 or type(p95) not in (int, float) or not math.isfinite(p95) or p95 <= 0:
            raise ValueError(f"Missing credible stable baseline for {name}")
        limits[name] = min(limit, max(100, p95 * 1.25))
    if paired:
        for name in CLOUD_ROUTES:
            reference = baseline["candidate_routes"].get(name, {})
            p95 = reference.get("p95_ms", 0)
            if reference.get("samples", 0) < 40 or type(p95) not in (int, float) or not math.isfinite(p95) or p95 <= 0:
                raise ValueError(f"Missing credible canary baseline for {name}")
            if limits[name] < p95:
                raise RuntimeError(f"{name} canary p95 {p95} ms exceeds {limits[name]} ms before traffic changes")
    return limits, readiness


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--region", required=True)
    parser.add_argument("--image", required=True)
    parser.add_argument("--version", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--auth-dsn-secret", help="Secret Manager name and pinned version for the shared auth DSN")
    parser.add_argument("--cloud-sql-instance", help="Optional Cloud SQL instance connection name")
    parser.add_argument("--runtime-service-account", help="Least-privilege Cloud Run runtime identity")
    parser.add_argument("--profile", choices=("prototype", "shared"), default="shared")
    parser.add_argument("--full-cloud-checks", action="store_true")
    parser.add_argument("--read-only-review", action="store_true")
    parser.add_argument("--prebuilt-index", action="store_true",
                        help="Verify the pinned OCI index for a prebuilt read-only canary")
    parser.add_argument("--canary-receipt", type=Path)
    parser.add_argument("--verify-canary", action="store_true",
                        help="Run signed-in checks and record the promotion receipt in this script")
    parser.add_argument("--publication-evidence", type=Path,
                        help="Approved Pre-IPO publication evidence for a script-verified canary")
    parser.add_argument("--promote", action="store_true")
    parser.add_argument("--all-public-roles", action="store_true",
                        help="Verify all active test profiles after promotion")
    parser.add_argument("--baseline", type=Path,
                        help="Reuse a measured stable baseline. Omit to compare stable and canary before promotion.")
    parser.add_argument("--public-yash-source", type=Path)
    parser.add_argument("--public-valuation-db", type=Path)
    parser.add_argument("--review-supplement", type=Path)
    args = parser.parse_args()
    if args.prebuilt_index and not args.read_only_review:
        parser.error("Prebuilt index verification requires a read-only canary.")
    if args.read_only_review and (args.promote or args.verify_canary):
        parser.error("Read-only review uses the protected zero-traffic workflow and cannot be promoted.")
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
    if (args.promote or args.verify_canary) and not all(os.environ.get(key) for key in (
        "PROFSUR_ROLE_TEST_PASSWORDS", "PROFSUR_VERIFY_USERNAME", "PROFSUR_VERIFY_PASSWORD",
    )):
        parser.error("Signed-in verification requires role and dedicated browser credentials.")
    if not args.promote and args.profile == "shared" and not re.fullmatch(
        r"[A-Za-z0-9_-]+:[1-9][0-9]*", args.auth_dsn_secret or "",
    ):
        parser.error("A pinned --auth-dsn-secret version is required for the canary")
    linux_amd64 = linux_descriptor(args.image) if args.prebuilt_index else None
    version = json.loads(args.version.read_text(encoding="utf-8"))
    bundle = version["bundle"]
    review_args = []
    if args.promote or args.verify_canary:
        pins = bundle["release_inputs"].get("reviewed_evidence")
        if pins:
            if not args.review_supplement or not args.review_supplement.is_file() or (
                file_sha256(args.review_supplement) != pins["supplement_sha256"]
            ):
                parser.error("Signed-in verification requires the rehearsed review supplement.")
            review_args = ["--review-supplement", str(args.review_supplement)]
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
    policy = f"{args.profile}-review-v1" if args.read_only_review else f"{args.profile}-v1"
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
            or canary_proof.get("cloud_replay") != "full"
        ):
            raise ValueError("Canary receipt does not establish full zero-traffic verification for this rollout.")
    receipt = {
        "image": args.image, "revision": revision, "stable": stable, "policy": policy,
        "read_only_review": args.read_only_review,
        "cloud_replay": canary_proof["cloud_replay"] if args.promote else mode,
        "observations": [], "status": "pending",
    }
    args.receipt.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    tag = "candidate-" + sha256(suffix.encode("ascii")).hexdigest()[:12]
    canary_exists = any(
        item.get("revisionName") == revision and item.get("tag") == tag
        for item in current["status"]["traffic"]
    )
    if not args.promote and not canary_exists:
        review_env = f"PROFSUR_REVIEW_ONLY={int(args.read_only_review)}"
        if args.profile == "prototype":
            auth_flags = [
                "--update-env-vars", f"PROFSUR_REQUIRE_SHARED_AUTH=0,{review_env}",
                "--remove-secrets", "PROFSUR_AUTH_DSN",
                "--clear-cloudsql-instances", "--max-instances", "1",
            ]
        else:
            auth_flags = [
                "--update-env-vars", f"PROFSUR_REQUIRE_SHARED_AUTH=1,{review_env}",
                "--update-secrets", f"PROFSUR_AUTH_DSN={args.auth_dsn_secret}",
                "--max-instances", "default",
            ]
            if args.cloud_sql_instance:
                auth_flags.extend(("--set-cloudsql-instances", args.cloud_sql_instance))
            else:
                auth_flags.append("--clear-cloudsql-instances")
        if args.runtime_service_account:
            auth_flags.extend(("--service-account", args.runtime_service_account))
        cloud(
            "deploy", service, "--image", args.image,
            "--revision-suffix", suffix, "--no-traffic", "--tag", tag,
            "--update-labels", f"integrated-release-policy={policy}",
            *auth_flags,
            "--startup-probe=httpGet.path=/healthz,httpGet.port=8080,periodSeconds=5,failureThreshold=30",
            **target,
        )
    deployed = cloud("revisions", "describe", revision, **target)
    reported_image = deployed["status"]["imageDigest"]
    if not deployed_image_matches(args.image, reported_image, linux_amd64):
        raise RuntimeError("Cloud Run revision digest differs from the rehearsed image")
    if linux_amd64 is not None:
        receipt["linux_amd64_descriptor"] = linux_amd64
        receipt["cloud_run_image"] = reported_image
    if args.runtime_service_account and deployed["spec"].get("serviceAccountName") != args.runtime_service_account:
        raise RuntimeError("Cloud Run revision runtime identity differs from the requested identity")
    metadata = deployed["metadata"]
    if metadata.get("labels", {}).get("integrated-release-policy") != policy:
        raise RuntimeError("Cloud Run revision release profile differs from the rehearsal")
    auth_env = {entry["name"]: entry for entry in deployed["spec"]["containers"][0].get("env", [])}
    if auth_env.get("PROFSUR_REVIEW_ONLY", {}).get("value", "0") != str(int(args.read_only_review)):
        raise RuntimeError("Cloud Run revision does not enforce the requested review mode")
    if args.profile == "prototype":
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
    receipt["public_url"] = state["status"]["url"]
    receipt["traffic_before"] = prior
    traffic_changed = False
    expected = prior
    probe_profile = {"read_only_review": True} if args.read_only_review else {}
    try:
        limits = {name: config[2] for name, config in ROUTES.items()}
        if args.baseline:
            baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
        elif args.promote:
            cloud_startup_health(deployed)
            baseline = measure_paired_baseline(
                state["status"]["url"], canary, stable, revision, args.image, version
            )
            baseline_file = args.receipt.with_suffix(".baseline.json")
            baseline_file.write_text(json.dumps(baseline, indent=2) + "\n", encoding="utf-8")
        else:
            baseline = None
        if baseline is not None:
            limits, receipt["readiness_baseline"] = baseline_limits(baseline, stable, revision, args.image)
            receipt["performance_baseline"] = baseline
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
            receipt["cloud_startup_health"] = cloud_startup_health(
                cloud("revisions", "describe", revision, **target)
            )
            window = {"started_at": datetime.now(timezone.utc).isoformat()}
            try:
                metrics = observe(
                    probe_url, version, samples=40, concurrency=7, duration=seconds,
                    cloud_run=True, **probe_profile,
                )
            except RouteProbeError as error:
                receipt["failed_route"] = error.details
                raise
            finally:
                window["ended_at"] = datetime.now(timezone.utc).isoformat()
                receipt["last_probe"] = {**window, "url": probe_url, "traffic_percent": percent}
            receipt["observations"].append({"traffic_percent": percent, "metrics": metrics, **window})
            for name, result in metrics.items():
                limit = limits[name]
                if result["p95_ms"] > limit:
                    receipt["failed_route"] = {"name": name, "path": ROUTES[name][0],
                        **result, "limit_ms": limit,
                        "stable_p95_ms": (baseline or {}).get("routes", {}).get(name, {}).get("p95_ms")}
                    raise RuntimeError(
                        f"{name} p95 exceeded {limit} ms at {percent}% traffic (measured {result['p95_ms']} ms)"
                    )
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
                "--output", str(args.receipt.parent / "canary-filings"), "--verify-exports", *review_args,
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
            receipt["public_roles_expected"] = 5 if args.all_public_roles else 1
            role_scope = () if args.all_public_roles else ("--account", "skumar")
            subprocess.run(
                [sys.executable, str(Path(__file__).with_name("verify_unified_roles.py")),
                 "--url", public, *role_scope, "--output", str(args.receipt.parent / "public-roles")],
                check=True, timeout=420 if args.all_public_roles else 240,
            )
            subprocess.run(
                [sys.executable, str(Path(__file__).with_name("verify_integrated_filings.py")),
                 "--url", public, "--version", str(args.version),
                 "--yash-source", str(args.public_yash_source),
                 "--valuation-db", str(args.public_valuation_db),
                 "--output", str(args.receipt.parent / "public-filings"), "--smoke", "--verify-exports", *review_args],
                check=True, timeout=900,
            )
            receipt["public_verification"] = "passed"
        receipt["status"] = "promoted" if args.promote else "canary_verified"
    except (Exception, KeyboardInterrupt) as error:
        receipt["status"] = "failed"
        receipt["failure"] = {"type": type(error).__name__, "reason": str(error)}
        if traffic_changed:
            recovery = {"requested_revision": stable, "attempted_traffic": expected}
            receipt["rollback"] = recovery
            try:
                serving = traffic(describe())
                recovery["traffic_at_failure"] = serving
                if serving != prior:
                    if serving != expected:
                        raise RuntimeError("Rollback requires operator reconciliation of unexpected traffic")
                    cloud("services", "update-traffic", service, "--to-revisions", f"{stable}=100", **target)
                    for _ in range(30):
                        serving = traffic(describe())
                        recovery["observed_traffic"] = serving
                        if serving == prior:
                            break
                        time.sleep(2)
                    else:
                        raise RuntimeError("Rollback traffic did not converge")
                recovery["observed_traffic"] = serving
                receipt["status"] = "traffic_rolled_back"
                recovery["public_version"] = restored_version(receipt["public_url"], stable)
            except Exception as recovery_error:
                recovery["error"] = {"type": type(recovery_error).__name__, "reason": str(recovery_error)}
            recovery["verified"] = (
                recovery.get("observed_traffic") == prior
                and recovery.get("public_version", {}).get("status") == "verified"
            )
            args.receipt.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
            if "failed_route" in receipt:
                probe = receipt["last_probe"]
                receipt["cloud_run_request_latency"] = cloud_request_latency(
                    args.project, revision, probe["url"], receipt["failed_route"]["path"], probe
                )
        raise
    finally:
        args.receipt.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
