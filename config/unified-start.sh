#!/bin/bash
set -euo pipefail

export PROFSUR_CAPITAL_STRUCTURE_DB=/app/profsur_app/capital_structure.db
export APP_ENV=production

case "${PROFSUR_REVIEW_ONLY:-0}" in
    0|1) printf 'set $profsur_review_only %s;\n' "${PROFSUR_REVIEW_ONLY:-0}" > /run/profsur-review-mode.runtime.conf ;;
    *) echo 'PROFSUR_REVIEW_ONLY must be 0 or 1' >&2; exit 1 ;;
esac

export PREIPO_REVIEW_BATCH_FILE=/app/reviewed-evidence/supplement.json
PREIPO_REVIEW_BATCH_SHA256="$(python - <<'REVIEW_PINS'
import hashlib
import json
from pathlib import Path

pins = json.loads(Path("/app/version.json").read_text())["bundle"]["release_inputs"]["reviewed_evidence"]
for key in ("supplement", "provenance"):
    path = Path("/app/reviewed-evidence") / f"{key}.json"
    if hashlib.sha256(path.read_bytes()).hexdigest() != pins[f"{key}_sha256"]:
        raise SystemExit(f"Packaged review {key} SHA-256 mismatch")
print(pins["supplement_sha256"])
REVIEW_PINS
)"
export PREIPO_REVIEW_BATCH_SHA256

workers=()
cleanup() {
    trap - EXIT
    kill "${workers[@]}" 2>/dev/null || true
    wait "${workers[@]}" 2>/dev/null || true
}
trap cleanup EXIT
trap 'exit 143' TERM
trap 'exit 130' INT

(cd /app/profsur_app && exec python -m uvicorn api.server:app --host 127.0.0.1 --port 8000) &
workers+=("$!")
(cd /app/yash224_app && exec python -m uvicorn api.server:app --host 127.0.0.1 --port 8011) &
workers+=("$!")

python - "${workers[@]}" <<'PY'
import os
import sys
import time
from urllib.request import urlopen

try:
    startup_timeout = int(os.environ.get("UNIFIED_STARTUP_TIMEOUT_SECONDS", "180"))
    if startup_timeout <= 0:
        raise ValueError
except ValueError:
    raise SystemExit("UNIFIED_STARTUP_TIMEOUT_SECONDS must be a positive integer")

backends = dict(zip((8000, 8011), map(int, sys.argv[1:]), strict=True))
pending = dict(backends)
deadline = time.monotonic() + startup_timeout
while pending:
    for port, pid in backends.items():
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            raise SystemExit(f"Backend on port {port} exited before gateway startup")
    for port in tuple(pending):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        try:
            with urlopen(f"http://127.0.0.1:{port}/health", timeout=min(2, remaining)) as response:
                if response.status == 200:
                    del pending[port]
                    print(f"Backend on port {port} passed its HTTP health check", flush=True)
        except OSError:
            pass
    if pending:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            ports = ", ".join(map(str, pending))
            raise SystemExit(f"Backend health checks timed out on port(s) {ports}")
        time.sleep(min(0.5, remaining))
PY

nginx -g 'daemon off;' &
workers+=("$!")
wait -n "${workers[@]}"
exit 1
