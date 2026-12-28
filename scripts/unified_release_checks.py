"""Check the exact inputs and observe the running unified release."""

from __future__ import annotations

import argparse
import json
import math
import re
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from hashlib import sha256
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def file_sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return sha256_stream(stream)


def sha256_stream(stream) -> str:
    digest = sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(block)
    return digest.hexdigest()


def database_identity(path: Path, expected_sha256: str) -> dict:
    path = path.resolve(strict=True)
    for suffix in ("-wal", "-shm", "-journal"):
        if path.with_name(path.name + suffix).exists():
            raise ValueError(f"{path.name} has a SQLite sidecar. Use a closed backup snapshot.")
    if file_sha256(path) != expected_sha256:
        raise ValueError(f"{path.name} does not match the approved snapshot SHA-256")
    with sqlite3.connect(f"{path.as_uri()}?mode=ro&immutable=1", uri=True) as db:
        if db.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
            raise ValueError(f"{path.name} failed SQLite quick_check")
        violation = db.execute("PRAGMA foreign_key_check").fetchone()
        if violation is not None:
            table, _, parent, _ = violation
            raise ValueError(f"{path.name} has a foreign-key violation in {table} referencing {parent}")
        schema = db.execute(
            "SELECT type, name, sql FROM sqlite_schema WHERE sql IS NOT NULL ORDER BY type, name"
        ).fetchall()
        if not any(row[0] == "table" and not row[1].startswith("sqlite_") for row in schema):
            raise ValueError(f"{path.name} has no application tables")
        schema_version = db.execute("PRAGMA user_version").fetchone()[0]
    return {
        "sha256": expected_sha256,
        "schema_sha256": sha256(json.dumps(schema).encode()).hexdigest(),
        "user_version": schema_version,
    }

def release_input_comparison(previous: dict, candidate: dict) -> dict:
    """Compare pinned inputs. Reuse eligibility does not attest to any artifact."""
    def pins(version):
        bundle = version["bundle"]
        inputs = bundle["release_inputs"]
        return {
            **{name: version["modules"][name]["commit"] for name in ("profsur", "yash224")},
            "shared_ui": bundle["shared_ui_sha256"],
            **{name: inputs["databases"][name]["sha256"] for name in ("valuation", "cmie")},
            **{f"review_{key}": value for key, value in inputs.get("reviewed_evidence", {}).items()},
            **{key: inputs[key] for key in (
                "base_image", "startup_sha256", "nginx_sha256", "dockerfile_sha256", "requirements_sha256",
            )},
        }

    try:
        before, after = pins(previous), pins(candidate)
        for values in (before, after):
            for key, value in values.items():
                pattern = (
                    r"[0-9a-f]{40}" if key in ("profsur", "yash224")
                    else r"[^@\s]+@sha256:[0-9a-f]{64}" if key == "base_image"
                    else r"[0-9a-f]{64}"
                )
                if not re.fullmatch(pattern, value):
                    raise ValueError(f"Invalid release pin: {key}")
    except (KeyError, TypeError) as exc:
        raise ValueError("Both manifests must contain all release input pins.") from exc

    changed = sorted(key for key in before.keys() | after.keys() if before.get(key) != after.get(key))
    return {
        "changed_inputs": changed,
        "unchanged_inputs": sorted(after.keys() - set(changed)),
        "publication_evidence": (
            "refresh_required" if {"yash224", "valuation"}.intersection(changed)
            else "eligible_for_revalidation"
        ),
        "image_reuse": "exact_digest_and_receipt_required",
    }


ROUTES = {
    "readiness": ("/healthz", 200, 1000),
    "profsur": ("/", 200, 2000),
    "preipo": ("/pre-ipo/", 200, 2000),
    "version": ("/api/version", 200, 2500),
    "protected_preipo": ("/api/pre-ipo/offline/documents", 401, 2500),
    "protected_kg": ("/api/pre-ipo/kg/sections", 401, 2500),
    "protected_export": ("/api/v1/export/excel", 401, 2500),
}


CLOUD_ROUTES = tuple(name for name in ROUTES if name != "readiness")
PAIRED_SAMPLES = 96

def verify_version(actual: dict, expected: dict) -> None:
    for module in ("profsur", "yash224", "kg"):
        if actual["modules"][module]["commit"] != expected["modules"][module]["commit"]:
            raise ValueError(f"Unexpected running commit for {module}")
    for key in ("revision_suffix", "shared_ui_sha256", "release_inputs"):
        if actual["bundle"][key] != expected["bundle"][key]:
            raise ValueError(f"Unexpected running release identity for {key}")


class RouteProbeError(ValueError):
    def __init__(self, name, expected_status, *, observed_status=None, cause=None):
        self.details = {"name": name, "path": ROUTES[name][0], "expected_status": expected_status}
        if observed_status is not None:
            self.details["observed_status"] = observed_status
            message = f"{name} returned HTTP {observed_status}, expected {expected_status}"
        else:
            self.details["error_type"] = type(cause).__name__
            message = f"{name} probe failed: {cause}"
        super().__init__(message)


def probe_route(url, name, verify, *, read_only_review=False):
    path, expected_status, _ = ROUTES[name]
    if read_only_review and name in {"protected_kg", "protected_export"}:
        expected_status = 403
    started = time.monotonic()
    try:
        with urlopen(Request(url.rstrip("/") + path, headers={"Cache-Control": "no-cache"}), timeout=10) as response:
            status = response.status
            if name == "version":
                verify(json.load(response))
            else:
                response.read()
    except HTTPError as error:
        status = error.code
        error.close()
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise RouteProbeError(name, expected_status, cause=error) from error
    if status != expected_status:
        raise RouteProbeError(name, expected_status, observed_status=status)
    return (time.monotonic() - started) * 1000


def route_summary(latency):
    result = {}
    for name, values in latency.items():
        p95 = sorted(values)[math.ceil(0.95 * len(values)) - 1]
        result[name] = {"samples": len(values), "p95_ms": round(p95, 2), "limit_ms": ROUTES[name][2]}
    return result


def observe(url, expected, samples, concurrency, duration, *, cloud_run=False, read_only_review=False):
    start = time.monotonic()
    names = list(CLOUD_ROUTES if cloud_run else ROUTES)
    latency = {name: [] for name in names}
    profile = {"read_only_review": True} if read_only_review else {}

    def request(name):
        return probe_route(
            url, name, lambda actual: verify_version(actual, expected),
            **profile,
        )

    with ThreadPoolExecutor(max_workers=concurrency) as executor:
        while True:
            for name, elapsed in zip(names, executor.map(request, names), strict=True):
                latency[name].append(elapsed)
            if samples <= len(latency["version"]) and duration <= time.monotonic() - start:
                break
            if duration:
                time.sleep(5)
    return route_summary(latency)


def measure_paired_baseline(public_url, canary_url, stable, revision, image, version):
    """Verify both release identities and measure equivalent public requests before changing traffic."""
    def verify_stable(actual):
        suffix = actual["bundle"]["revision_suffix"]
        if "profsur-yash224-unified-" + suffix != stable:
            raise ValueError("Public gateway is not serving the pinned baseline revision.")

    endpoints = [
        (public_url, verify_stable, {name: [] for name in CLOUD_ROUTES}),
        (canary_url, lambda actual: verify_version(actual, version), {name: [] for name in CLOUD_ROUTES}),
    ]
    with ThreadPoolExecutor(max_workers=7) as executor:
        for index in range(PAIRED_SAMPLES):
            # Alternate the first hostname so latency changes do not favor one revision.
            for url, verify, latency in endpoints if index % 2 == 0 else reversed(endpoints):
                for name, elapsed in zip(
                    CLOUD_ROUTES,
                    executor.map(partial(probe_route, url, verify=verify), CLOUD_ROUTES),
                    strict=True,
                ):
                    latency[name].append(elapsed)
            if index + 1 < PAIRED_SAMPLES:
                time.sleep(2.5)
    return {
        "revision": stable, "candidate_revision": revision, "candidate_image": image,
        "measurement": "interleaved_http", "errors": [],
        "routes": route_summary(endpoints[0][2]), "candidate_routes": route_summary(endpoints[1][2]),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--version", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--samples", type=int, default=40)
    parser.add_argument("--concurrency", type=int, default=7)
    parser.add_argument("--duration", type=int, default=0)
    parser.add_argument("--startup-budget-seconds", type=int, default=0)
    parser.add_argument("--read-only-review", action="store_true")
    args = parser.parse_args()
    if args.samples < 40 or args.concurrency < 1 or min(args.duration, args.startup_budget_seconds) < 0:
        parser.error("Use at least 40 samples, positive concurrency and a nonnegative duration")
    if args.startup_budget_seconds:
        started = time.monotonic()
        deadline = started + args.startup_budget_seconds
        while True:
            try:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError("Both backends did not become ready within the startup budget")
                with urlopen(args.url.rstrip("/") + "/healthz", timeout=min(remaining, 2)):
                    break
            except (URLError, TimeoutError, ConnectionResetError):
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.5)
        elapsed = round((time.monotonic() - started) * 1000)
        args.output.with_suffix(".startup.json").write_text(
            json.dumps({"ready_after_ms": elapsed, "budget_ms": args.startup_budget_seconds * 1000}) + "\n",
            encoding="utf-8",
        )
    profile = {"read_only_review": True} if args.read_only_review else {}
    result = observe(args.url, json.loads(args.version.read_text(encoding="utf-8")),
                      args.samples, args.concurrency, args.duration, **profile)
    if args.baseline:
        baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
        for name, entry in result.items():
            reference = baseline[name]
            if reference["samples"] < 40 or reference["p95_ms"] <= 0:
                raise ValueError(f"Insufficient baseline samples for {name}")
            entry["limit_ms"] = min(entry["limit_ms"], max(100, reference["p95_ms"] * 1.25))
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    failures = [name for name, entry in result.items() if entry["p95_ms"] > entry["limit_ms"]]
    if failures:
        raise SystemExit("Latency budget exceeded: " + ", ".join(failures))


if __name__ == "__main__":
    main()
