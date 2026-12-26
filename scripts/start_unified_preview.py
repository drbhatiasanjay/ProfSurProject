"""Launch the reviewed integrated image and print its URL after gated verification."""

import argparse
import re
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True, help="Local image ID or registry image pinned by digest")
    parser.add_argument("--version", type=Path, required=True)
    parser.add_argument("--yash-source", type=Path, required=True)
    parser.add_argument("--valuation-db", type=Path, required=True)
    parser.add_argument("--review-supplement", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--runtime-env", type=Path)
    parser.add_argument("--verify-exports", action="store_true")
    parser.add_argument("--memory", default="4g", help="Match the target Cloud Run memory limit")
    parser.add_argument("--port", type=int, default=0, help="Loopback port, or zero to allocate one")
    parser.add_argument("--startup-timeout-seconds", type=int, default=180, help="Backend readiness deadline")
    args = parser.parse_args()
    if not re.fullmatch(r"(?:[^@\s]+@)?sha256:[0-9a-f]{64}", args.image):
        parser.error("Supply an immutable local image ID or registry digest")
    if not 0 <= args.port <= 65535:
        parser.error("Invalid port")
    if args.startup_timeout_seconds <= 0:
        parser.error("The startup timeout must be positive")
    for path in (args.version, args.valuation_db, args.review_supplement, args.runtime_env):
        if path and not path.is_file():
            parser.error(f"Required input is not a file: {path}")

    options = ["--env-file", str(args.runtime_env)] if args.runtime_env else []
    options.extend(["--env", f"UNIFIED_STARTUP_TIMEOUT_SECONDS={args.startup_timeout_seconds}"])
    binding = f"127.0.0.1:{args.port if args.port else ''}:8080"
    container = subprocess.check_output(
        ["docker", "run", "--rm", "-d", "--cpus", "2", "--memory", args.memory,
         "-p", binding, *options, args.image], text=True, timeout=150,
    ).strip()
    verified = False
    try:
        address = subprocess.check_output(["docker", "port", container, "8080/tcp"], text=True, timeout=10).strip()
        if not re.fullmatch(r"127\.0\.0\.1:\d+", address):
            raise RuntimeError("The preview must use a single loopback binding")
        base = f"http://{address}"
        deadline = time.monotonic() + args.startup_timeout_seconds + 10
        while True:
            try:
                with urlopen(base + "/healthz", timeout=2) as ready:
                    if ready.status == 200:
                        break
            except (URLError, TimeoutError):
                if time.monotonic() >= deadline:
                    raise RuntimeError("The gateway or one of its backends did not become ready") from None
                time.sleep(1)
        verification = Path(__file__).with_name("verify_integrated_filings.py")
        command = [sys.executable, str(verification), "--url", base, "--version", str(args.version),
                   "--yash-source", str(args.yash_source), "--valuation-db", str(args.valuation_db),
                   "--output", str(args.output)]
        if args.verify_exports:
            command.append("--verify-exports")
        if args.review_supplement:
            command.extend(("--review-supplement", str(args.review_supplement)))
        subprocess.run(command, check=True, timeout=1200)
        verified = True
        print(f"Verified integrated preview: {base}/")
        print(f"Container: {container}")
    finally:
        if not verified:
            subprocess.run(["docker", "stop", container], check=False, timeout=35)


if __name__ == "__main__":
    main()
