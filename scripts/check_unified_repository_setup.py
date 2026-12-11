"""Report whether GitHub is ready to dispatch the protected integrated release."""
from __future__ import annotations

import argparse
import json
import re
import subprocess

WORKFLOW = ".github/workflows/unified-release.yml"
RUNNER_LABELS = {"self-hosted", "linux", "unified-release"}
COMMON_VARIABLES = {"UNIFIED_PROJECT", "UNIFIED_REGION", "YASH_REPOSITORY"}
COMMON_SECRETS = {"YASH_READ_TOKEN", "PROFSUR_VERIFY_USERNAME", "PROFSUR_VERIFY_PASSWORD",
                  "PROFSUR_ROLE_TEST_PASSWORDS"}
CANARY_VARIABLES = COMMON_VARIABLES | {
    "CMIE_OBJECT_GENERATION", "CMIE_SHA256", "VALUATION_OBJECT_GENERATION", "VALUATION_SHA256",
    "BII_RELEASE_EVIDENCE_OBJECT_GENERATION", "BII_RELEASE_EVIDENCE_SHA256",
    "SHARED_UI_PATH", "SHARED_UI_SHA256", "UNIFIED_BASE_IMAGE", "UNIFIED_IMAGE_REPOSITORY",
    "UNIFIED_LOCAL_RUNTIME_ENV",
}


def github(path):
    response = subprocess.run(["gh", "api", path], capture_output=True, text=True,
                              encoding="utf-8", timeout=30)
    if response.returncode:
        raise ValueError(f"GitHub did not return the required release metadata for {path}.")
    return json.loads(response.stdout)


def names(path, key):
    return {row["name"] for row in github(path + "?per_page=100")[key]}


def readiness(repository, profile="prototype"):
    repo = "repos/" + repository
    workflows = github(repo + "/actions/workflows?per_page=100")["workflows"]
    published = any(row["path"] == WORKFLOW and row["state"] == "active" for row in workflows)
    runners = github(repo + "/actions/runners?per_page=100")["runners"]
    online = sum(row["status"] == "online" and RUNNER_LABELS <= {
        label["name"].lower() for label in row["labels"]
    } for row in runners)
    environments = {row["name"]: row for row in github(repo + "/environments?per_page=100")["environments"]}
    common_vars = names(repo + "/actions/variables", "variables")
    common_secrets = names(repo + "/actions/secrets", "secrets")
    checks = {}
    for name, required in (
        ("unified-canary", CANARY_VARIABLES | ({"UNIFIED_AUTH_DSN_SECRET"} if profile == "shared" else set())),
        ("unified-production", COMMON_VARIABLES | {"UNIFIED_STABLE_BASELINE"}),
    ):
        if name not in environments:
            checks[name] = {"exists": False}
            continue
        base = repo + "/environments/" + name
        policies = github(base + "/deployment-branch-policies?per_page=100")["branch_policies"]
        branches = {(row["name"], row.get("type", "branch")) for row in policies}
        reviewer_gate = any(rule["type"] == "required_reviewers" and rule.get("reviewers")
                            for rule in environments[name]["protection_rules"])
        checks[name] = {
            "exists": True,
            "master_only": branches == {("master", "branch")},
            "required_reviewers": reviewer_gate,
            "missing_variables": sorted(required - (common_vars | names(base + "/variables", "variables"))),
            "missing_secrets": sorted(COMMON_SECRETS - (common_secrets | names(base + "/secrets", "secrets"))),
        }
    ready = published and online > 0 and all(
        item["exists"] and item["master_only"] and not item["missing_variables"] and not item["missing_secrets"]
        for item in checks.values()
    ) and checks["unified-production"]["required_reviewers"]
    return {"status": "READY" if ready else "BLOCKED", "workflow_published": published,
            "online_release_runners": online, "environments": checks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True, help="GitHub repository OWNER/NAME")
    parser.add_argument("--profile", choices=("prototype", "shared"), default="prototype")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+", args.repository):
        parser.error("Use GitHub OWNER/NAME.")
    try:
        check = readiness(args.repository, args.profile)
    except (ValueError, KeyError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Cannot verify release setup: {error}\n")
    print(json.dumps(check, indent=2))
    return check["status"] != "READY"


if __name__ == "__main__":
    raise SystemExit(main())
