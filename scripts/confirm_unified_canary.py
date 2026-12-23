"""Seal the rollout receipt after signed-in checks on the zero-traffic revision."""

import json
import sys
from pathlib import Path

from scripts.rollout_unified_release import traffic


def confirm_zero_traffic(receipt: dict, service: dict) -> None:
    if receipt["status"] != "canary_verified":
        raise ValueError("Cloud Run verification did not pass")
    active = traffic(service)
    if (
        active != {receipt["stable"]: 100}
        or active != receipt["traffic_before"]
        or receipt["revision"] in active
    ):
        raise ValueError("Production traffic changed during canary verification")
    if not any(
        entry.get("revisionName") == receipt["revision"]
        and entry.get("url") == receipt["canary_url"]
        and entry.get("tag")
        and not entry.get("percent", 0)
        for entry in service["status"]["traffic"]
    ):
        raise ValueError("The verified canary is no longer available at its zero-traffic tag")


if __name__ == "__main__":
    target = Path(sys.argv[1])
    proof = json.loads(target.read_text(encoding="utf-8"))
    confirm_zero_traffic(proof, json.load(sys.stdin))
    proof["cloud_browser_verified"] = True
    target.write_text(json.dumps(proof, indent=2) + "\n", encoding="utf-8")
