from scripts import check_unified_repository_setup as setup


def test_requires_master_only_production_review_and_correct_runner(monkeypatch):
    responses = {
        "repos/test/project/actions/workflows?per_page=100": {
            "workflows": [{"path": setup.WORKFLOW, "state": "active"}],
        },
        "repos/test/project/actions/runners?per_page=100": {
            "runners": [{"status": "online", "labels": [{"name": s} for s in setup.RUNNER_LABELS]}],
        },
        "repos/test/project/environments?per_page=100": {"environments": [
            {"name": "unified-canary", "protection_rules": []},
            {"name": "unified-production", "protection_rules": [
                {"type": "required_reviewers", "reviewers": [{"type": "User"}]},
            ]},
        ]},
        "repos/test/project/actions/variables?per_page=100": {"variables": []},
        "repos/test/project/actions/secrets?per_page=100": {"secrets": []},
    }
    for name, variables in (
        ("unified-canary", setup.CANARY_VARIABLES),
        ("unified-production", setup.COMMON_VARIABLES | {"UNIFIED_STABLE_BASELINE"}),
    ):
        base = f"repos/test/project/environments/{name}"
        responses[base + "/deployment-branch-policies?per_page=100"] = {
            "branch_policies": [{"name": "master", "type": "branch"}],
        }
        responses[base + "/variables?per_page=100"] = {"variables": [{"name": s} for s in variables]}
        responses[base + "/secrets?per_page=100"] = {"secrets": [{"name": s} for s in setup.COMMON_SECRETS]}
    monkeypatch.setattr(setup, "github", responses.__getitem__)
    assert setup.readiness("test/project")["status"] == "READY"

    base = "repos/test/project/environments/unified-production"
    responses[base + "/deployment-branch-policies?per_page=100"]["branch_policies"].append(
        {"name": "master", "type": "tag"}
    )
    responses[base + "/secrets?per_page=100"] = {"secrets": []}
    report = setup.readiness("test/project")
    assert report["status"] == "BLOCKED"
    assert report["environments"]["unified-production"]["master_only"] is False
    assert report["environments"]["unified-production"]["missing_secrets"] == sorted(setup.COMMON_SECRETS)
