"""Write a release handoff from checked artifacts, including incomplete runs."""

import argparse
import json
import subprocess
from pathlib import Path


def read_artifact(root: Path, relative: str):
    path = root / relative
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return None


def stage(present, passed):
    return "passed" if passed else "failed" if present else "unverified"


def handoff(root: Path) -> dict:
    version = read_artifact(root, "version.json") or {}
    canary = read_artifact(root, "canary.json") or {}
    promotion = read_artifact(root, "promotion.json") or {}
    result = {
        "paired_commits": {name: data.get("commit") for name, data in version.get("modules", {}).items()},
        "release_identity": version.get("bundle"),
        "data_object_generations": read_artifact(root, "storage-generations.json"),
        "canary_image": canary.get("image"),
        "canary_url": canary.get("canary_url"),
        "cloud_replay": canary.get("cloud_replay"),
        "checks": {},
    }
    if canary.get("read_only_review") or read_artifact(root, "read-only-profile.json"):
        review = read_artifact(root, "read-only-verification.json")
        passed = isinstance(review, dict) and review.get("status") == "READ_ONLY_REVIEW_VERIFIED"
        confirmed = canary.get("read_only_review_verified") is True
        result["checks"]["read_only_review"] = {
            "status": stage(review is not None, passed and (not canary or confirmed)),
            "artifact": "read-only-verification.json",
        }
        result["promotion_eligible"] = False
        if not confirmed:
            result["canary_url"] = None
    for destination in ("local", "canary", "public"):
        relative = f"{destination}-filings/summary.json"
        browser = read_artifact(root, relative)
        passed = (
            isinstance(browser, dict)
            and browser.get("filings", 0) > 0
            and isinstance(browser.get("scorecards_in_browser"), int)
            and isinstance(browser.get("invit_filings_verified", 0), int)
            and browser["scorecards_in_browser"] + browser.get("invit_filings_verified", 0) == browser["filings"]
            and browser.get("screens_with_failures") == 0
            and browser.get("api_failures") == []
            and browser.get("screen_http_findings") == []
            and not browser.get("exports", {}).get("failed")
            and (browser.get("product_smoke") or {}).get("status") != "failed"
        )
        early_failure = f"{destination}-filings/gate-failure.json"
        failed_before_replay = read_artifact(root, early_failure)
        result["checks"][f"{destination}_filings"] = {
            "status": stage(browser is not None or failed_before_replay is not None, passed and not failed_before_replay),
            "mode": browser.get("mode") if isinstance(browser, dict) else None,
            "artifact": early_failure if failed_before_replay else relative,
        }
    for phase in ("local", "local-cross-instance", "restart", "canary", "public"):
        expected_count = 1 if phase == "restart" or (
            phase == "canary" and canary.get("cloud_replay") == "smoke"
        ) else promotion.get("public_roles_expected", 1) if phase == "public" else 5
        relative = f"{phase}-roles/role-access.json"
        roles = read_artifact(root, relative)
        passed = (
            isinstance(roles, list)
            and len(roles) == expected_count
            and len({account.get("account") for account in roles}) == expected_count
            and all(account.get("status") == "passed" for account in roles)
        )
        result["checks"][f"{phase}_roles"] = {"status": stage(roles is not None, passed), "artifact": relative}
    result["live_status"] = (
        "live_verified" if promotion.get("status") == "promoted" and promotion.get("public_verification") == "passed"
        else promotion.get("status", "unverified")
    )
    result["serving_revision"] = promotion.get("revision") if result["live_status"] == "live_verified" else None
    result["rollback"] = promotion.get("rollback")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    args.evidence.mkdir(parents=True, exist_ok=True)
    result = handoff(args.evidence)
    result["checkout_commit"] = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    result["checkout_dirty"] = bool(subprocess.check_output(["git", "status", "--porcelain"], text=True).strip())
    (args.evidence / "handoff.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
