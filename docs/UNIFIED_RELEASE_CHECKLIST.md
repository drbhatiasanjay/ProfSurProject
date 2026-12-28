# Integrated ProfSur and Pre-IPO release checklist

The **Integrated release** workflow pairs the current ProfSur master with an explicit full Yash224 master SHA. It stages both apps, checks the reviewed database snapshots, rehearses one image locally, and deploys that image by digest to a tagged Cloud Run revision at zero service traffic. The workflow has a separate production environment for traffic promotion.

## Read-only review canary

Use `read_only_review=true` for an authenticated evidence review. Use `promote=false` and `prebuilt=false`. The workflow validates the normal source and data pins, rehearses a freshly built image, and requires the same signed-in review check on the eventual zero-traffic tag. Its proof is separate from statutory publication proof and cannot authorize production promotion.

- Reviewers use the Provenance Evidence Ledger, verified PDF links, and diagnostic IDF. The gateway rejects statutory exports and unlisted research API actions for every role. Sign-in and sign-out still manage sessions through the chosen authentication profile.
- Use the normal integrated environment for admin approvals, ingestion, peer refreshes, or edits. An admin visiting the review tag can inspect evidence and run the same diagnostic downloads as a viewer.
- The release proof checks the protected routes, registered PDF sources and diagnostic downloads while signed in as a viewer and an admin. It verifies that statutory requests and research mutations are denied at the gateway.

## Prebuilt prototype canary

Use the explicit `prebuilt` input for an already-published OCI index. This mode requires `profile=prototype`, `full_cloud_checks=true` and `promote=false`. It uses the same protected master workflow and release environment.

- Set `UNIFIED_PREBUILT_IMAGE` in `unified-canary` to the approved digest in `UNIFIED_IMAGE_REPOSITORY`. Set `UNIFIED_PREBUILT_MANIFEST_OBJECT_GENERATION` and `UNIFIED_PREBUILT_MANIFEST_SHA256` to the exact immutable release-input manifest. The manifest binds the embedded version hash and the four data and evidence object generations.
- Set `UNIFIED_PREBUILT_PROFSUR_COMMIT` and `UNIFIED_PREBUILT_YASH_COMMIT` to the bundled source SHAs and dispatch with that bundled Yash224 SHA. Set `UNIFIED_PREBUILT_YASH_VALIDATOR_COMMIT` to the reviewed current Yash224 master containing the publication validator. Both bundled commits must be ancestors of their respective current masters. Validate publication against the bundled Yash224 SHA and the exact valuation snapshot. The separate protected publication object and SHA pins remain required.
- Review the prebuilt checkpoint receipt, including the protected workflow SHA, validator SHA, bundled commits, image digest and passing publication output. The workflow checks the pinned OCI index, verifies the four downloaded and embedded inputs, and rehearses the same image digest before the tagged zero-traffic canary.

## Configure the release runner

- Use an isolated Linux amd64 runner labelled `unified-release` with Docker, Python and the release test dependencies, Node 24, Playwright Chromium and browser libraries, Git, and an authenticated Google Cloud CLI. Restrict the runner to trusted jobs. Give the canary identity read access to the approved database objects, write access to the release registry, and permission to deploy the canary to the intended service. Scope production traffic mutation to the production environment identity.
- A runner that accepts multiple jobs can serve the release jobs in sequence. When using one-job JIT runners, register a fresh runner for each scheduled job, including a promotion retry. The next job can wait for its runner without losing the successful checkpoints.
- Restrict the `unified-canary` and `unified-production` environments to master. Configure required production approval before enabling promotion. Set `UNIFIED_PROJECT` and `UNIFIED_REGION` in both environments, and set `UNIFIED_IMAGE_REPOSITORY` and `UNIFIED_BASE_IMAGE` in canary. Pin the base image by digest.
- Set `YASH_REPOSITORY` and the read-only `YASH_READ_TOKEN` secret. Set `CMIE_OBJECT_GENERATION` and `VALUATION_OBJECT_GENERATION` to reviewed `gs://...#generation` objects. Set `CMIE_SHA256` and `VALUATION_SHA256` to the matching snapshot digests. Create consistent SQLite backups before upload. Keep the data snapshots out of Git and workflow artifacts.
- Set `PREIPO_REVIEW_SUPPLEMENT_OBJECT_GENERATION` and `PREIPO_REVIEW_PROVENANCE_OBJECT_GENERATION` to the approved generation-qualified objects, with matching `PREIPO_REVIEW_SUPPLEMENT_SHA256` and `PREIPO_REVIEW_PROVENANCE_SHA256`. Both files must reference the approved valuation snapshot. The provenance notes must also reference the supplement hash. The build packages the reviewed bytes with the image and checks their hashes again at startup.
- Provide `SHARED_UI_PATH` and `SHARED_UI_SHA256` for the reviewed shared frontend package. Configure a runner-local `UNIFIED_LOCAL_RUNTIME_ENV` file with the integrated runtime configuration. Supply approved signed-in local/canary browser states or the dedicated test account through the workflow secrets. The browser must verify the gateway session and open the protected Pre-IPO UI.
- Publish that same reviewed package as the Yash224 release asset `terminal-ui.tar.gz` with `package.json` and `src/` at the archive root. Configure Yash224's `SHARED_UI_RELEASE` tag and `SHARED_UI_ARCHIVE_SHA256` before requiring its frontend check. The archive digest covers the package transfer and the integrated build independently checks the unpacked package digest.
- Configure the `PROFSUR_ROLE_TEST_PASSWORDS` environment secret as a JSON map for `drbhatia` (admin), `profsurkumar` and `skumar` (researchers), and `sbhatia` and `guest` (viewers). Each account must be active in the approved authentication store. The release job uses the real sign-in form with a fresh browser per account and verifies both workspaces, access to a verified filing, and session revocation locally and on the tagged canary.
- Configure a shared PostgreSQL authentication store before attempting a multi-instance release. Use `PROFSUR_AUTH_DSN` in the runner's private runtime environment file. Set `UNIFIED_AUTH_DSN_SECRET` to the pinned Secret Manager reference `name:version` and, for Cloud SQL socket connectivity, set `UNIFIED_CLOUD_SQL_INSTANCE` to the approved connection name. Both rehearsal replicas and the Cloud Run canary require the shared store in the shared profile. The default prototype profile uses single-instance SQLite authentication and verifies sign-in and filing access after a local restart.
- Migrate only from an approved, closed account database backup using `python -m scripts.import_shared_auth_accounts --snapshot <backup> --sha256 <approved-checksum>` with the DSN provided securely through the environment. Account identity, role, password hash, and lockout state are preserved. Existing sessions and verification challenges expire at cutover so users can sign in with the shared store. Reconcile account counts and role access and rotate shared demo passwords before public rollout.
- For the nightly audit, configure the read-only `unified-audit` environment, the public gateway URL, the approved version and valuation objects as generation-qualified GCS URIs, and a dedicated researcher account. The audit downloads the independently approved receipt before checking runtime hashes and replaying registered views each night. Keep GitHub failure notifications enabled for the release owners.
- Promotion measures a fresh production and canary baseline using the same release runner. Keep its output with the promotion receipt.

## Run and retain the checks

### Script-only release

- Start with clean, pinned ProfSur and Yash224 checkouts. Run `python -m scripts.deploy_unified_gcp --skip-deploy` with explicit candidate and stage paths, the approved snapshots, and `--review-supplement`, `--review-supplement-sha256`, `--review-provenance`, and `--review-provenance-sha256`. Run the Pre-IPO publication evidence validator against the pinned commit and valuation database before building a release image.
- Build the staged Dockerfile once for `linux/amd64`, using an approved base digest and an existing Docker build cache. Push to the approved Artifact Registry target and resolve the runnable Linux amd64 manifest digest. Keep the reviewed stage version receipt with that digest. Record separate stage, build, and push times.
- Launch the registry digest with `python -m scripts.start_unified_preview`, the matching version, approved database and source, and `--verify-exports`. Use the Cloud Run memory limit. Verify roles separately and do the profile-specific restart or replica check before canary.
- Run `python -m scripts.rollout_unified_release` with the candidate registry digest, version, receipt, project, region, `--profile prototype` (or the approved shared profile), `--verify-canary`, `--publication-evidence`, `--public-yash-source`, and `--public-valuation-db`. Use `--full-cloud-checks` whenever the candidate will be promoted. The script validates the publication evidence before contacting Cloud Run, verifies the candidate with zero serving traffic, and creates browser proof after both signed-in checks pass. Rerunning the same revision and digest reuses its tagged canary.
- After approval, run the same script with `--promote`, the signed-in `--canary-receipt`, and a separate production `--receipt`. Reuse the same digest, version, profile, source checkout, and valuation snapshot. Add `--all-public-roles` when the release requires a live check of every active profile. The default checks the researcher round trip and targeted filing and export smoke tests.

1. Pass CI on both masters. Publish and pin the reconciled databases after replaying the migrations and verifying counts, required columns and filing hashes against the reviewed source ledger.
2. Dispatch **Integrated release** from ProfSur master with the reviewed Yash224 SHA and promotion off for the first rehearsal. Check the version receipt for the paired SHAs, database and schema hashes, base image, shared UI, Nginx and startup script. Check that the production stable revision retains 100% traffic.
3. Review the signed-in local and tagged canary screenshots, and attach the per-filing accounting and navigation replay before approving production. Verify the workpaper and supported exports against the same filing evidence. The browser pilot by itself does not establish all-filing, all-tab financial parity.
4. For production, request promotion in the workflow and approve its production environment only after reviewing the evidence. The prototype switches once to 100% and observes the public gateway for at least fifteen minutes. The shared profile also observes 5% and 25% for at least ten minutes each. Both profiles restore the prior explicit revision if a monitored check fails. Confirm the service URL independently serves the released pair.
5. Record the workflow run, immutable image digest, serving revision and traffic, database generations, known evidence exclusions and browser artifacts in the release register.

Keep the stable revision from the canary receipt available before promotion. If the promotion runner is interrupted, verify current traffic and restore that recorded revision using Cloud Run's revision traffic controls. Verify the public URL after restoration.

## Local preview entry point

Run `python scripts/start_unified_preview.py` with the reviewed image digest, independently generated version receipt, paired Yash224 checkout, valuation database, runtime environment file, and output directory. The command exposes a loopback address, checks the runtime identity including the actual Pre-IPO assets, and prints the shareable URL after the signed-in content replay passes. A failed candidate container is removed by Docker. For an existing local preview, run `scripts/verify_integrated_filings.py` with the same inputs and the existing URL.

For a targeted replay against a running gateway, use the same reviewed inputs and let the verifier sign in with the approved test account supplied through its environment.

```powershell
python -m scripts.verify_integrated_filings --url $GatewayUrl --version $VersionJson --yash-source $YashSource --valuation-db $ValuationDb --review-supplement $ReviewSupplement --output $ReceiptDirectory --smoke --verify-exports
```

Keep `summary.json`, `runtime-identity.json`, and both product screenshots. The smoke checks confirm Foodlink's registered versions and reviewed change history, Waaree's eligible benchmark across three tabs, and watermarked Diagnostic Draft downloads from both Excel controls. Use the full replay for the local candidate and when the cloud replay policy changes or a broader cloud run is requested.

## Input reuse and local timing

When calling `python -m scripts.deploy_unified_gcp --skip-deploy` with the reviewed source, database, and asset pins, add `--compare-version $PreviousVersionJson` to compare against a prior reviewed staging manifest. Keep the adjacent `<stage name>.local-stage.json` with the local image build receipt. It records input validation, checkout sync, dependency install, frontend build, and staging verification separately. Measure Docker build and startup separately. Cloud upload, build, readiness, and verification require their own measured receipts.

Use the comparison to avoid re-acquiring unchanged inputs. An unchanged Yash224 commit and valuation snapshot make a prior publication packet eligible for revalidation with `scripts.check_bii_publication_evidence`. A change to either requires fresh evidence. Reuse the reviewed CMIE snapshot or shared UI artifact only after verifying its pinned hash. Retry a previously rehearsed image using the recorded immutable digest and its matching verification receipt. Matching source and data pins alone cannot identify a built image.

## Performance policy

- Before switching traffic, promotion alternates 96 sample batches between the production and tagged canary URLs. Both use the same public routes, request timeout and runner. Each batch checks the stable revision and the candidate release identity through the version API. A different revision or any failed route blocks the cutover.
- Keep the measured baseline beside the production receipt as `<receipt stem>.baseline.json`. The same absolute and relative limits apply to the paired comparison and monitored cutover. For each route the limit is the lower of its absolute cap and 125% of stable p95, with a 100 ms floor on the relative limit. Keep the first failed receipt and measure a fresh baseline before retrying an unchanged canary.
- Cloud Run reports gateway startup through the revision's configured HTTP `/healthz` probe and healthy container condition. Check those conditions separately from the public route measurements. A public `/healthz` 404 was generated before the 19 December requests reached the container. Local rehearsals still verify HTTP 200 directly on the startup route.
- If a promotion check fails, preserve the failed receipt. Check `rollback.observed_traffic` and `rollback.public_version`; `rollback.verified` requires them to agree on the prior revision. An unavailable or disagreeing public version needs operator verification even when Cloud Run traffic has converged. The original failure and route details remain in the receipt. Cloud Run request telemetry is advisory and may arrive after the rollback. When available, compare the candidate revision's request latency with the client measurement for the same route and time window.


The anonymous gateway probe runs at least 40 observations per route, up to seven concurrent requests, and rejects unexpected HTTP responses. Initial absolute p95 limits are 1,000 ms for readiness, 2,000 ms for UI entry pages and 2,500 ms for version and protected-route checks. Promotion also uses the stricter of the absolute limit and 125% of the stable revision p95, with a 100 ms lower bound on the relative limit. The local release job records time to readiness with a 120-second budget and captures a resource snapshot. The signed-in probe records coverage and response time for each registered filing scorecard. Review these separately from cold-start distributions, export load and production revision telemetry.

## Pre-IPO publication evidence gate

The build job requires `BII_RELEASE_EVIDENCE_OBJECT_GENERATION` and `BII_RELEASE_EVIDENCE_SHA256` in the protected canary environment. Upload the approved JSON as a generation-qualified object and pin its SHA-256. The gate checks the exact Yash224 commit and valuation database before building or pushing an image.

The JSON holds `yash_commit`, `valuation_sha256`, `extraction`, `layout`, `scorecards`, `navigation`, and `screens`. The extraction, scorecard, and navigation entries contain the strict replay receipts. The layout receipt also records the matching `source_run_id` and `accepted_db_sha256`. `layout.pages` has one entry per extraction exception with `sha256`, `physical_page`, `disposition`, `reason`, and `source_locator`. A disposition is `RECONCILED`, `EXCLUDED`, or `REVIEW_REQUIRED`. `screens.reviews` has one entry per filing hash and view with `document_sha256`, `view`, `disposition` (`CLEAR` or `REVIEW_REQUIRED`), and `reason`. Keep these decisions with the source and visual evidence. A passing navigation script alone cannot clear a financial status review.

Run `python scripts/check_bii_publication_evidence.py --evidence <json> --database <db> --yash-commit <full-sha> --valuation-sha256 <sha256>` in Yash224 before dispatch. The protected workflow repeats the check against the pinned object. Keep work-in-progress review packets separate from the approved object.

### Resume a release

1. **Build and pin the release image** checks the publication evidence and uploads the image digest, version manifest and object generations as a build checkpoint.
2. **Rehearse the pinned image locally** restores the pinned inputs, verifies authenticated startup, runs the profile's restart or cross-instance check, and checks the gateway round trip and a targeted filing replay before the full local filing and role checks.
3. **Verify the zero-traffic Cloud Run canary** reuses the rehearsed digest. A run requesting promotion always verifies all roles, the full filing and export replay, and the authenticated browser suite on the tagged revision. The job checks live traffic again before it publishes the verified receipt.
4. **Promote the verified revision** downloads the build checkpoint and the verified canary receipt by artifact ID. It requires production approval, measures the paired baseline, monitors the traffic switch, and verifies the public gateway with rollback protection.

Use **Re-run failed jobs** in the same workflow run to reuse successful checkpoints. A promotion retry downloads the same digest and receipt and measures a fresh baseline. The artifact names contain the attempt number so failed diagnostics remain available. Start a new run when a reviewed master commit or an approved input needs to change. Retain the build, rehearsal, canary and production artifacts with the release register.

Canary-only runs may use the smoke replay when the serving release policy matches. Select **Full cloud checks** for authentication, routing or schema changes. A smoke receipt cannot authorize production promotion.

The standalone job requires an explicit deploy_standalone workflow dispatch. Routine master pushes run CI, and the protected Integrated release workflow owns integrated traffic changes. When publishing this change, confirm the merge does not run the legacy deploy job.

### GitHub configuration preflight

Run `python scripts/check_unified_repository_setup.py --repository drbhatiasanjay/ProfSurProject` before dispatch. It checks the published workflow, online runner labels, exact master-only policies and required production reviewers. It reports missing variable and secret names and exits with a nonzero status when setup is incomplete. It prints no variable or secret values.

The canary and production environments are restricted to the master branch. Production requires repository-owner review. Use an approved isolated runner for this public repository. Configure the approved data generation identifiers and verification credentials in the environments before dispatch. The release workflow keeps the existing serving revision in place while testing the zero-traffic canary.
