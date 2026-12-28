# Shared by the protected Integrated release jobs.

assert_master_heads() {
  local yash_auth profsur_auth
  local yash_master="$YASH_COMMIT"
  if [[ "${PREBUILT:-false}" == true ]]; then
    [[ "$YASH_VALIDATOR_COMMIT" =~ ^[0-9a-f]{40}$ ]]
    yash_master="$YASH_VALIDATOR_COMMIT"
  fi
  yash_auth="$(printf '%s' "x-access-token:$YASH_READ_TOKEN" | base64 -w0)"
  profsur_auth="$(printf '%s' "x-access-token:$PROFSUR_READ_TOKEN" | base64 -w0)"
  [[ "$(git -c "http.https://github.com/.extraheader=AUTHORIZATION: basic $yash_auth" \
    ls-remote "https://github.com/$YASH_REPOSITORY.git" refs/heads/master | cut -f1)" == "$yash_master" ]]
  [[ "$(git -c "http.https://github.com/.extraheader=AUTHORIZATION: basic $profsur_auth" \
    ls-remote origin refs/heads/master | cut -f1)" == "$GITHUB_SHA" ]]
}

checkout_yash() {
  local auth
  [[ "$YASH_COMMIT" =~ ^[0-9a-f]{40}$ && "$YASH_REPOSITORY" =~ ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ ]]
  assert_master_heads
  auth="$(printf '%s' "x-access-token:$YASH_READ_TOKEN" | base64 -w0)"
  git -c "http.https://github.com/.extraheader=AUTHORIZATION: basic $auth" \
    clone --branch master --single-branch "https://github.com/$YASH_REPOSITORY.git" "$work/yash"
  if [[ "${PREBUILT:-false}" == true ]]; then
    [[ "$(git -C "$work/yash" rev-parse HEAD)" == "$YASH_VALIDATOR_COMMIT" ]]
    git -C "$work/yash" merge-base --is-ancestor "$YASH_COMMIT" "$YASH_VALIDATOR_COMMIT"
    if [[ "${1:-}" == with-validator ]]; then
      git -C "$work/yash" worktree add --detach "$work/yash-validator" "$YASH_VALIDATOR_COMMIT"
    fi
    git -C "$work/yash" checkout --detach "$YASH_COMMIT"
  fi
  [[ "$(git -C "$work/yash" rev-parse HEAD)" == "$YASH_COMMIT" ]]
}

load_release_inputs() {
  read -r image < "$inputs/image.txt"
  [[ "$image" =~ ^[^@[:space:]]+@sha256:[0-9a-f]{64}$ ]]
  bundled_profsur="$GITHUB_SHA"
  if [[ "${PREBUILT:-false}" == true ]]; then
    python scripts/verify_prebuilt_release.py checkpoint "$inputs"
    bundled_profsur="$PREBUILT_PROFSUR_COMMIT"
  fi
  python - "$inputs/version.json" "$bundled_profsur" "$YASH_COMMIT" <<'PY'
import json
import sys
from pathlib import Path

version = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
if [version["modules"][key]["commit"] for key in ("profsur", "yash224")] != sys.argv[2:]:
    raise SystemExit("Build checkpoint does not match the dispatched source commits")
PY
  checkout_yash
  restore_database VALUATION_OBJECT valuation "$work/valuation.db"
  restore_review_supplement
}

restore_database() {
  local object sha
  object="$(python -c 'import json, sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])' \
    "$inputs/storage-generations.json" "$1")"
  [[ "$object" =~ ^gs://.+#[0-9]+$ ]]
  sha="$(python -c 'import json, sys; print(json.load(open(sys.argv[1]))["bundle"]["release_inputs"]["databases"][sys.argv[2]]["sha256"])' \
    "$inputs/version.json" "$2")"
  [[ "$sha" =~ ^[0-9a-f]{64}$ ]]
  gcloud storage cp "$object" "$3"
  printf '%s  %s\n' "$sha" "$3" | sha256sum -c -
}

verify_browser() {
  python scripts/verify_profsur_yash224_browser.py --url "$1" --channel default \
    --storage-state "$2" --output "$3" --verify-gateway-access --verify-registered-scorecards --defer-successful-excel \
    --expected-profsur-commit "$bundled_profsur" --expected-yash-commit "$YASH_COMMIT" \
    --cmie-db "$work/cmie.db" --valuation-db "$work/valuation.db" --yash-source "$work/yash"
}

restore_review_supplement() {
  local object sha
  object="$(python -c 'import json, sys; print(json.load(open(sys.argv[1]))["REVIEW_SUPPLEMENT_OBJECT"])' "$inputs/storage-generations.json")"
  sha="$(python -c 'import json, sys; print(json.load(open(sys.argv[1]))["bundle"]["release_inputs"]["reviewed_evidence"]["supplement_sha256"])' "$inputs/version.json")"
  [[ "$object" =~ ^gs://.+#[0-9]+$ && "$sha" =~ ^[0-9a-f]{64}$ ]]
  gcloud storage cp "$object" "$work/review-supplement.json"
  printf '%s  %s\n' "$sha" "$work/review-supplement.json" | sha256sum -c -
}

verify_filings() {
  local url="$1" output="$2"
  shift 2
  python scripts/verify_integrated_filings.py --url "$url" --version "$inputs/version.json" \
    --yash-source "$work/yash" --valuation-db "$work/valuation.db" --review-supplement "$work/review-supplement.json" \
    --output "$output" --verify-exports "$@"
}

verify_review_canary() {
  python scripts/verify_read_only_review.py --url "$1" --version "$inputs/version.json" \
    --valuation-db "$work/valuation.db" --output "$2"
}
