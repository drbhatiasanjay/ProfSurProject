#!/bin/bash
set -euo pipefail

export PROFSUR_CAPITAL_STRUCTURE_DB=/app/profsur_app/capital_structure.db
export APP_ENV=production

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

python - <<'PY'
import time
from urllib.request import urlopen

deadline = time.monotonic() + 120
for port in (8000, 8011):
    while True:
        try:
            with urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as response:
                if response.status == 200:
                    break
        except OSError:
            pass
        if time.monotonic() >= deadline:
            raise SystemExit(f"Backend on port {port} did not pass its HTTP health check")
        time.sleep(0.5)
PY

nginx -g 'daemon off;' &
workers+=("$!")
wait -n "${workers[@]}"
exit 1