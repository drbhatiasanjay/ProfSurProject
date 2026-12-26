"""Build and verify the unified dependency image without deployment credentials."""

import argparse
import hashlib
import json
import platform
import subprocess
import time
from pathlib import Path


def run(command: list[str], log: Path, timings: dict[str, float]) -> None:
    start = time.monotonic()
    print(f"{log.stem} started", flush=True)
    try:
        with log.open("w", encoding="utf-8") as stream:
            subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, check=True)
    finally:
        timings[log.stem] = round(time.monotonic() - start, 2)
        print(f"{log.stem} completed in {timings[log.stem]} seconds. See {log}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", default="profsur-unified-base:local")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model-seed", type=Path, help="Optional directory of previously downloaded public model files")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    context = Path(__file__).resolve().parents[1] / "config/unified-base"
    seed_args = ["--build-context", f"model_seed={args.model_seed.resolve(strict=True)}"] if args.model_seed else []
    iid = output / "image.txt"
    receipt = {
        "status": "failed",
        "platform": "linux/amd64",
        "runner": platform.platform(),
        "builder": subprocess.check_output(["docker", "buildx", "version"], text=True).strip(),
        "model_seed_used": bool(seed_args),
        "inputs": {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in context.iterdir() if path.name in {
                "Dockerfile", ".dockerignore", "build-requirements.lock", "requirements.lock",
                "models.json", "fetch_models.py", "smoke.py",
            }
        },
        "timings": {},
    }
    try:
        run(
            ["docker", "buildx", "build", "--platform", "linux/amd64", "--load", "--progress", "plain",
             "--iidfile", str(iid), "--tag", args.tag, *seed_args, str(context)],
            output / "dependency-build.log", receipt["timings"],
        )
        receipt["image"] = iid.read_text(encoding="utf-8").strip()
        run(
            ["docker", "run", "--rm", "--pull", "never", "--network", "none", "--cpus", "2", "--memory", "4g",
             receipt["image"], "python", "/opt/unified-base/smoke.py"],
            output / "offline-smoke.log", receipt["timings"],
        )
        receipt["status"] = "passed"
    finally:
        (output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
