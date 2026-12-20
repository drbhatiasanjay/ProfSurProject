# Unified Platform Release Ledger & Compilation Telemetry

## 20 December 2026 integrated GCP production release · v2026.12.20-1735

Cloud Run promoted the verified image without MCP to **100% production traffic** in `us-east1`. The monitored traffic window ran from 18:16:10 to 18:31:10 UTC. The previous production revision, `profsur-yash224-unified-r20261219-121940-0c73ccdf`, is the rollback reference. [Live integrated gateway](https://profsur-yash224-unified-qhzom2yadq-ue.a.run.app)

| Release input | Verified identity |
| --- | --- |
| Serving revision | `profsur-yash224-unified-r20261220-173520-d6a488fb` |
| Image digest | `sha256:e8e99b7c4d0ab442ef89db7a9d5221302e179c3afae42b45ea4b71b800b41eee` |
| ProfSurProject | `d6a488fb6cfd193d4a4fc7696115db976320cac5` |
| Yash224 | `199415417d85de59d212be6aec0e18f28d701e94` |
| Valuation database | Generation `1797774707507641`, SHA-256 `e14926c44b3d01c71dda2d0437b6fe1684c1c373cb09f52371e7dfb2dc9e7694` |
| CMIE database | Generation `1797775271534236`, SHA-256 `de3f8c2d5bcc77d251e7c395ba3317ee9c60cd2112f109505117855248cbdcd0` |
| Publication evidence | Generation `1797788033364337`, SHA-256 `f27bf302255614e534f224ace0526431fcd825ccce72c9a6cfb72d3630bb4e3a` |

The zero-traffic canary passed five signed-in role checks, 513 screens across 19 filings, the InvIT-specific replay, and the authenticated workspace round trip. It verified 55 supported exports and recorded 16 expected evidence-based refusals. The first promotion attempt stopped on a baseline request timeout before traffic moved. The retry passed monitoring, public researcher sign-in, and six public smoke screens across two filing versions. [Release run](https://github.com/drbhatiasanjay/ProfSurProject/actions/runs/50657484973) · [Canary proof](https://github.com/drbhatiasanjay/ProfSurProject/actions/runs/50657484973/artifacts/17378884489) · [Production proof](https://github.com/drbhatiasanjay/ProfSurProject/actions/runs/50657484973/artifacts/17381790327)

### Lessons carried into the next release

| Lesson from the rollout | Safeguard for the next release |
| --- | --- |
| Docker assigned a new loopback port after restart. The readiness check kept calling the old port. | Resolve the mapped port after every restart. The early rehearsal then checks readiness and signs in through the remapped port. |
| Browser checks used retired peer and issuer controls. The Cloud Run workspace return rendered after the original assertion timed out. | Exercise the current picker, peer tape controls and filing lineage. Wait for same-origin navigation and the authenticated launcher. Run these checks and a filing smoke replay before the exhaustive local replay. |
| A late failure forced another build and replay. The promotion baseline later timed out before traffic moved. | Keep immutable build and verified canary checkpoints and preserve diagnostics by attempt. After checking the stable and tagged endpoints, rerun only the failed promotion job against the same digest and measure a fresh baseline. |
| The original rollout checked browser results and the traffic split at separate points. | Recheck Cloud Run traffic after the full signed-in canary replay, require a full receipt for production approval, and verify the public revision and database after the monitored cutover. |

See [Resume a release](UNIFIED_RELEASE_CHECKLIST.md#resume-a-release) for the job order, runner setup, artifact retention, and retry procedure.

## 19 December 2026 integrated GCP production release · v2026.12.19-1219

The script promoted `profsur-yash224-unified-r20261219-121940-0c73ccdf` to **100% production traffic** on Cloud Run in `tempproject-462219`, `us-east1`. Cloud Run traffic and public `/api/version` independently confirmed the serving revision. The prior 100% revision, `profsur-yash224-unified-r20261219-091350-2dc76031`, is the rollback reference. [Live integrated gateway](https://profsur-yash224-unified-qhzom2yadq-ue.a.run.app)

- **Exact runnable Linux amd64 image** `us-east1-docker.pkg.dev/tempproject-462219/cloud-run-source-deploy/profsur-yash224-unified@sha256:2010d32dd236aeb6f02b297e7ba325cc6e231614751e0063e5c89e9d15ca615d`. The local Linux manifest, registry manifest, and Cloud Run revision matched.
- **Packaged sources** ProfSurProject `0c73ccdf7fb03a9c4cf1dc50bf38e3061fd3442b` and Yash224 `e789a5dc60618f488c087a8636c002b4e2e6c845`. The tested ProfSur source tree matched the release merge at `093427ff8fe7060070c1c6331e08c97976afb462`. The verifier-only follow-up merged at `339bb1ff572c98d23a5ed23a4da6fb6219f99de6`. [Release PR](https://github.com/drbhatiasanjay/ProfSurProject/pull/11) · [Verifier PR](https://github.com/drbhatiasanjay/ProfSurProject/pull/12)
- **Packaged data** Valuation SHA-256 `9e04ac0d5c59fb5951300aec211afdc7ce856c639d4fd4559bb9395e043f649c` and CMIE SHA-256 `36403ead20f5ba0e57a9878c49a76e995f2c7943ed10ac8eb3a663a88ac10f91`. Both matched the rehearsed image, and publication evidence revalidated against the unchanged Yash224 commit and valuation snapshot.

### Measured timings

| Step | Duration |
| --- | ---: |
| Local staging, including both frontend builds and input checks | 44.71 s |
| Cached local Docker build | 37.52 s |
| Artifact Registry upload and Linux manifest verification | 25.68 s |
| Cloud Run revision creation to the first observed Ready condition on the canary | 29.84 s |
| First zero-traffic route probe | 15.51 s |
| Production observation at 100% traffic, 13:10:36–13:25:40 UTC | 15 min 03.48 s |
| Production promotion and verification, including the fresh paired baseline and live browser checks | 23 min 31.46 s |

The promotion baseline sampled each route 96 times per revision. At 100% traffic, each monitored route received 167 samples. Client p95 was 516 ms for ProfSur and Pre-IPO and ranged from 515 to 562 ms across all monitored routes. The release stayed on the promoted revision through the full monitoring window.

### Verification results

The exact local image passed both workspace flows and a restart sign-in check. The zero-traffic canary retry passed 11 filings and 297 screens with no remaining browser or API failures. It verified 33 exports and recorded eight expected evidence-gated refusals. A separate final stress-workpaper replay passed all 11 filings and 112 subpanel interactions.

| Active profile | Role | Live sign-in | Live ProfSur | Live Pre-IPO and return to ProfSur |
| --- | --- | --- | --- | --- |
| `drbhatia` | Admin | Passed | Passed | Passed |
| `profsurkumar` | Researcher | Passed | Passed | Passed |
| `skumar` | Researcher | Passed | Passed | Passed |
| `sbhatia` | Viewer | Passed | Passed | Passed |
| `guest` | Viewer | Passed | Passed | Passed |

The live smoke check also passed all six screens. It verified the three Foodlink filing versions and Change History, Waaree's EV/EBITDA benchmark across three Peer Studio tabs, and valid Diagnostic Draft downloads from both browser export controls. Statutory export requests for the tested incomplete filing returned the expected evidence refusal.

### Lessons from the canary retries

- Wait for the resolved econometric navigation before collecting tab selectors. Waaree's loading controls were replaced during the first replay, and a similar transient on HCCH passed on isolated retry. The final verifier requires the loaded controls and passed the stress-workpaper view across all 11 filings.
- Before using either Excel export control, wait until the UI confirms the intended verified filing. The first targeted runs timed out waiting for an export response. The corrected run captured an expected statutory refusal and a successful Diagnostic Draft response from each control, then inspected the downloaded workbooks.
- Preserve the first failure receipts and recheck on the same immutable digest. The browser-verifier fixes reused the tagged image at 0% traffic. Before requesting promotion, independently confirm both the Cloud Run traffic split and the production version endpoint. The public version read timed out initially and matched the stable revision on retry.

Evidence directory `C:/Users/hemas/.codex/visualizations/2026/11/26/01a217a7-ca79-7500-8ebb-9a0c2dee15a8/release-0c73/`. The first canary attempt is in `canary.json`, the successful replay in `canary-retry/`, and the final targeted checks in `resolved-stress-all-filings/` and `canary-product-final/`. The `production-promotion/` receipts contain the paired baseline, traffic observations, five live role results, screenshots, and final version and digest confirmation.

## 19 December 2026 earlier integrated GCP production release

At the end of this earlier rollout, Cloud Run `profsur-yash224-unified` in `us-east1` served 100% of production traffic on `profsur-yash224-unified-r20261219-091350-2dc76031`. The rollback reference for that rollout was `profsur-yash224-unified-r20261209-033600-dab00020`.

ProfSurProject commit `2dc7603180344345ff86bde84e3f15dab75682dd` and Yash224 commit `e789a5dc60618f488c087a8636c002b4e2e6c845` are packaged in `us-east1-docker.pkg.dev/tempproject-462219/cloud-run-source-deploy/profsur-yash224-unified@sha256:9fcd068f873cbc40c9f952c50e631095b6afff107d0ad9e1c45c071add77d7c1`. The valuation snapshot digest is `9e04ac0d5c59fb5951300aec211afdc7ce856c639d4fd4559bb9395e043f649c` and the CMIE snapshot digest is `36403ead20f5ba0e57a9878c49a76e995f2c7943ed10ac8eb3a663a88ac10f91`. The live version manifest and 8 served frontend file hashes matched the tested release.

The zero-traffic canary checked 11 filings and 297 screens with no screen failures. The audit reconciled 1,097 accepted source amounts, verified 132 checkpoint outcomes, and recalculated 326 formulas across 11 Excel workbooks with zero formula errors. Eight source records remained explicitly withheld with reasons.

The first promotion rolled back on the ProfSur latency comparison. The retry used 96 paired measurements per route with the same absolute and relative limits. The production monitoring and live browser verification passed after the retry. All five active profiles signed in, opened ProfSur and Pre-IPO, and signed out. The production content smoke check covered 6 screens.

The receipt directory contains the immutable canary and production traffic receipts, the measured baseline, and the live role screenshots.

## 1 December 2026 right-panel and econometric verification

Yash224 commit 59b18f44e944a12930d5e66320d8e19fc69a28f5 was verified locally with the ProfSur gateway and Knowledge Graph overlay. The browser ran 290 screen and tab checks across seven issuers, covered all 24 sidebar destinations, all 11 Econometric Lab tabs per issuer, and all Swiggy Executive Summary selectors. HCCH Knowledge Graph validation was verified. The Econometrics API returned diagnostics for registered issuers without legacy workpapers.

Swiggy had 54 populated catalogue fields out of 174 after enforcing source-definition matching. The other model inputs and provider coverage remain open. The full Yash224 Python suite passed 304 tests. The browser and API reports are in C:/Users/hemas/AppData/Local/Temp/preipo-full-right-panel-verify/right-panel-audit/. The new source changes have local verification. The previous revision entries identify the last verified GCP deployments.

## 1 December 2026 Pre-IPO defect fixes and local verification

Yash224 source commit d15b5d052a0ec875ee3f5c741506e95567e2fe43 contains the reviewed fixes. The local browser used the integrated ProfSur gateway, the existing verified runtime and KG overlay, and the new Pre-IPO bundle. This run verified source integration before release packaging.

| Component | Local verification | GCP |
| --- | --- | --- |
| ProfSurProject | Gateway authentication and workspace launch verified. | Earlier deployment entries record the last verified canary and production revision. |
| Pre-IPO (Yash224) | Verified all 24 sidebar destinations, filing selection isolation, source labels, Dickinson, annual revenue growth, adjusted EBITDA margin, offer reconciliation, Executive Summary, and Explain. Ninety-two targeted Python tests and three frontend gate tests passed. | The source fixes await a packaged cloud release. |
| Knowledge Graph | Verified HCCH validation and the per-issuer unavailable state through the gateway. | The previous KG revision remains the last verified deployment. |

Browser evidence is under C:/Users/hemas/AppData/Local/Temp/preipo-merge-verification-dist/evidence and C:/Users/hemas/AppData/Local/Temp/preipo-six-issuer-profsur-stage/browser. Pending items include full valuation and econometric coverage, reviewed final filing ingestion, eligible CMIE and NSE evidence, and the separately deferred Excel integrity work. Build dependency and bundle-size warnings were observed.

## 1 December 2026 six-issuer local verification

The verified local gateway was http://127.0.0.1:53819/. ProfSur and KG use commit 162b0e6d6a6bac012235b1760aac59194fdd4617 and Yash224 uses a49c58bb1408d32e631a45a6a48944b092fbc6f1. The local image ID is sha256:ae6a4219d296d17a06dac1e94fb9a719514eef19fb09a0e2527bb6d9765b2d17.

| Component | Local evidence | GCP status |
| --- | --- | --- |
| ProfSurProject | Gateway authentication, dashboard, workspace switching, and route parity passed. The packaged CMIE snapshot is SHA-256 2b6a12bf09ff358f0ebf5f4650e8ff6accfb2c2219e5bed0dcccfdfcc81fa6fa. | This candidate was built for local verification. |
| Pre-IPO (Yash224) | All six issuers showed source-reconciled financial results. The packaged valuation snapshot contains 28 financial observations and 15 offer disclosures across the six issuers. All 1,044 catalogue rows rendered and Swiggy retained 61 populated fields. The valuation snapshot is SHA-256 971fff605d5180b216e87eb39e84b85659f8f2490133baf25b090171be3a1c77. | Release remains open for full evidence reconciliation, eligible CMIE and NSE data, and authorization for the exact cloud upload. |
| Knowledge Graph | Authenticated browser checks verified HCCH evidence and the unavailable state for an unsupported issuer. | No new revision was deployed for this candidate. |

The source-cell preflight located matching cells for 310 of 344 recovery rows. Thirty-four remain unresolved and the outstanding rows have no publication claim in this candidate. The packaged CMIE database produced zero eligible medians. The NSE bridge is unconfigured and all six issuers return NO_DATA. Successful Excel export remains deferred.

Browser reports, screenshots, and the provider audit are under C:/Users/hemas/AppData/Local/Temp/preipo-six-issuer-profsur-stage/. The last recorded zero-traffic canary from the earlier run is profsur-yash224-unified-r20261201-122924-baf1d81c. The last recorded production revision is profsur-yash224-unified-r20261129-1148-050f435.

## 1 December 2026 Verified Unified Candidate & Zero-Traffic GCP Canary

### Verified Container Candidate (Local)

| Component | Baseline / Commit / Digest | Verified Scope |
| --- | --- | --- |
| ProfSurProject | `codex/profsur-unified-exec` at `baf1d81c807b41acfb7d583bc0d2d7486d6853ac` (ancestor `f4b7c903`) | 30 pytest checks passed (`test_route_parity.py`, `test_unified_yash_source.py`, `test_pre_ipo_kg_api.py`, `test_pre_ipo_kg_shacl.py`, `test_auth.py`). |
| Pre-IPO (`Yash224`) | `codex/preipo-release-isolated` at `e9c902283eb5edad64c352c52148e12ab2725b55` (ancestor `1758603`) | 91 pytest checks passed across 11 suites; `npm run build` (`tsc && vite build`) + 3 Node TAP checks passed. |
| Shared Terminal UI | `@shared/terminal-ui` tarball SHA-256 `001b2c57d8ddbc99cba7e93ce43435351c21a432e6fcada0240ac8defb4a3d95` | Portable `./node_modules/@shared/terminal-ui/src` resolution in `vite.config.ts` and `tsconfig.json`. |
| Databases | `valuation.db` SHA-256 `34d110ad67a8cf94d2d854551b07d36d7ade5fd67b1a71e739c1a75539bf3937`; `capital_structure.db` SHA-256 `31bf487868d8d9a74e2d21086a522e2ff46a340b8ff42ac28351c699d70dd5b1` | Migrations `008`/`009` applied on disposable DB; 55 Swiggy financial observations (53 newly grounded + FY24 rev ₹11,247.39 cr / loss ₹2,350.243 cr / margin -20.8959%) + 6 capital flow disclosures; `TATA_TECH` linked to CMIE `248188`. |
| E2E & Container Regression | Image `us-east1-docker.pkg.dev/tempproject-462219/cloud-run-source-deploy/profsur-yash224-unified:canary-20261201` (`v2026.12.01-1218`) | Swiggy UI catalogue: 61/174 `verified_value` (39 Track 1 + 22 Track 2), 28 `inapplicable_or_undisclosed_in_rhp`, 16 `external_provider_unavailable` (`nse.*`), 69 `missing_or_unreviewed_source`, 0 defects; Foundations/Executive Summary parity (₹44,990M gross, 175,087,863 OFS shares, ₹31,622M subtotal), Explain PNG (222,718 B), Tata Tech (14.1371% p. 278), KG (`HCCH` `SHACL VALIDATED` vs Swiggy unavailable), Waaree (1,113 native candidates, 20 Docling pages with 10 mapped attributes, replay idempotency) passed. Container Edge harness (`http://127.0.0.1:18082`) reported `REQUIRED CHECKS PASSED` (12 checks passed; `06_successful_excel_export` deferred). |

### Zero-Traffic GCP Canary vs Held Production

| Environment | Cloud Run Revision / Traffic | Artifact Digest / Endpoint |
| --- | --- | --- |
| Canary (`candidate` tag) | `profsur-yash224-unified-r20261201-122924-baf1d81c` — **0% traffic** | Index `sha256:7acd29c061a739adde3ebf1676c9af0bf70d048f10ab42e142bc4f4c3d19ef01` (revision `sha256:d7444560c97727a186f44b46556d748aaa1c0edf4d8d3066413cb8c1d4feba95`), `https://candidate---profsur-yash224-unified-qhzom2yadq-ue.a.run.app` (verified `200` on `/`, `/pre-ipo/`, `/api/version`; `401` fail-closed on protected APIs; Playwright UI passed). |
| Production (`release-050f435` tag, Held) | `profsur-yash224-unified-r20261129-1148-050f435` — **100% traffic** | Promotion and `master` merges remain held pending explicit release authorization and resolution of open external blockers below. |

Open blockers held explicitly (no fabrication or fallback): Swiggy absent from `capital_structure.db` / `CMIE_PROWESS_DX_V2024` vintage unavailable (`CMIE_VINTAGE_UNAVAILABLE`); `PRE_IPO_NSE_BRIDGE_ENDPOINT` not configured (`NO_DATA` / `X-MCP-Status: NO_VERIFIED_REFRESH`); `06_successful_excel_export` and API sign-in redesign remain deferred.

Evidence paths: `C:/Users/hemas/AppData/Local/Temp/preipo-unified-release-20261201/e2e_evidence/local_e2e_report.json`, `swiggy_174_screen_results.csv`, and `container_harness/regression_summary.json`.

## 1 December 2026 local merge and release status

| Component | Local verification | GCP |
| --- | --- | --- |
| ProfSurProject | Isolated gateway login and workspace switch verified. Application build uses 5389f6c3. Three ProfSur route-parity checks passed. | Last recorded production revision is profsur-yash224-unified-r20261129-1148-050f435. |
| Pre-IPO (Yash224) | Fixes merged locally at 1758603. Swiggy displayed 4 of 174 ledger fields. Accepted financial results loaded on first open. Reviewed offer disclosures matched Foundations and Executive Summary. RHP replay and the Waaree locator regression passed. | Candidate upload and deployment pending source-data reconciliation and database upload authorization. |
| Knowledge Graph | Prior integrated verification checked Holdings evidence and the unavailable state for unsupported issuers. ProfSur harness commit 0ec89553 includes that verification. | No new KG revision is recorded for this merge. |

The local verification gateway for this run was http://127.0.0.1:49867/. It used an isolated container with the tested frontend overlaid. The local merge is a source milestone. Full Swiggy panel parity, filings reconciliation, and verified CMIE and NSE coverage are open. Excel integrity remains deferred.

Browser results are in `C:/Users/hemas/AppData/Local/Temp/preipo-catalogue-verification/swiggy-local-source-to-panel.json` and `swiggy-local-174-screen-results.csv` in the same folder. The Waaree replay is recorded in `waaree-recheck.json`.

## Earlier Pre-IPO local candidate

Authenticated local verification covered 640 screen and tab observations across 24 screens and eight issuer selections. The split Peer Diligence and IPO Valuation & Post-IPO Risk views passed navigation and Executive Summary checks. The Swiggy pilot showed 44,990.00 INR million in estimated gross fresh proceeds, up to 175,087,863 offer-for-sale shares, and a 31,622.00 INR million subtotal of four reviewed uses across Foundations, Executive Summary, and Explain. The Tata FY23 margin regression passed. The backend recorded 264 passes and three deferred Excel failures.

This local candidate used a disposable reviewed database and a container with mounted candidate files. The production deployment entry below identifies the traffic-serving release. ProfSur full staging now checks the expected HCCH evidence refusal and explicitly identifies the revision for promotion. Production rollout awaits a pinned build, live NSE verification, and an authenticated zero-traffic canary.

## Pre-IPO four-filing candidate verification

Local verification on a disposable ProfSur unified candidate opened the exact uploaded filing for Tata Technologies, Waaree Energies, Foodlink, and Airpro. Peer requests stayed scoped to the selected issuer. Explicit NSE Refresh surfaced the provider gap and preserved the saved snapshot in all four cases.

The candidate indexed PDF sections but lacked the Docling runtime for structured extraction. Positive accepted offer calculations, a successful live NSE refresh, complete Executive Summary result parity, and the separate Peer screens are open. The production release entry below continues to identify the traffic-serving image. This candidate run did not promote a GCP revision.

Visual evidence and test results are in `outputs/ipo-filing-intake/FOUR_DOSSIER_REGRESSION.md` in the Codex Yash224 worktree.

This ledger maintains the permanent, auditable record of all compilations, releases, environments (Local Development vs. GCP Cloud Run), server telemetry, and change logs across **ProfSur**, **Pre-IPO Diligence Terminal (Yash224)**, and the **FIBO Knowledge Graph Studio**.

---

## 1. Quick Reference: Environment Endpoints Matrix

| Attribute | Local Development | GCP Cloud Run (Production) |
| :--- | :--- | :--- |
| **Primary Gateway** | `http://localhost:5175/` | `https://profsur-yash224-unified-qhzom2yadq-ue.a.run.app/` |
| **ProfSur Workspace** | `http://localhost:5175/?workspace=cmie` | `https://profsur-yash224-unified-qhzom2yadq-ue.a.run.app/?workspace=cmie` |
| **Pre-IPO Terminal** | `http://localhost:5175/pre-ipo/` (or `:5174`) | `https://profsur-yash224-unified-qhzom2yadq-ue.a.run.app/pre-ipo/` |
| **FastAPI Backend** | `http://localhost:8000` | Port 8080 (internal container proxy) |
| **Pre-IPO Backend** | `http://localhost:8011` | Port 8011 (internal container proxy) |
| **Telemetry Endpoint** | `http://localhost:8000/api/version` | `https://profsur-yash224-unified-qhzom2yadq-ue.a.run.app/api/version` |
| **Pre-IPO Telemetry** | `http://localhost:8011/api/version` | `https://profsur-yash224-unified-qhzom2yadq-ue.a.run.app/api/pre-ipo/version` |
| **Health Check** | `http://localhost:8000/api/health` | `https://profsur-yash224-unified-qhzom2yadq-ue.a.run.app/api/health` |
| **GCP Region** | Localhost (Windows) | `us-east1` (South Carolina) |
| **Container Spec** | Native Windows Node.js + Python | 2 vCPU, 4 GiB RAM, 80 concurrency |
| **Cache Policy** | Vite HMR / dev reload | `Cache-Control: no-store` on HTML; immutable 1yr on `/assets/` |

---

## 2. Master Compilation & Release Ledger Table

| Release ID / Tag | Date & UTC Time | ProfSur Commit | Yash224 Commit | Cloud Run Revision & Live URL | SQLite Integrity (SHA-256) | Key Highlights |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`v2026.11.27-1859`**<br>`(v4.2.0-prod)` | 2026-11-27 18:59:00 UTC | `fcdc027e` | `71739a7` | `profsur-yash224-unified-r20261127-185900-fcdc027e`<br>[Open Live Production](https://profsur-yash224-unified-qhzom2yadq-ue.a.run.app) | `b97d1126fe56...`<br>(34 Tables Verified) | 🚀 Multi-module version telemetry UI on Login & Gateway<br>🚀 100% Traffic cutover on Cloud Run with pure-POSIX canary<br>⚡ Dual-engine `/api/version` contract (ProfSur + Yash224 + KG) |
| **`v4.2.0-rc1`** | 2026-11-27 14:16:00 UTC | `9a12c84` | `c30d92e` | `profsur-yash224-unified-00007-opt`<br>[Open Archived Gateway](https://profsur-yash224-unified-qhzom2yadq-ue.a.run.app) | `26b3e34b...`<br>(34 Tables Verified) | 🚀 Datacenter-native Cloud Build pipeline ($\le 2.5$ min)<br>🚀 Live NSE Peer Sector benchmarks & market snapshot<br>🛠️ Fixed 404 proxy rewrites on sub-path `/pre-ipo/` |
| **`v4.1.5-unified`** | 2026-11-27 10:53:06 UTC | `6075708` | `8c14a2b` | `profsur-yash224-unified-00006-spt`<br>[Open Archived Gateway](https://profsur-yash224-unified-qhzom2yadq-ue.a.run.app) | `26b3e34b...`<br>(34 Tables Verified) | 🚀 Unified Dual-Engine Docker container (ProfSur + Yash224)<br>🛠️ Single-port 8080 routing via Nginx reverse proxy<br>⚡ GCS SQLite hydration for instant container startup |
| **`v4.1.0-sec`** | 2026-11-26 16:45:00 UTC | `b4918e2` | `N/A` | `profsur-unified-00003-sec` | `26b3e34b...`<br>(34 Tables Verified) | 🚀 Enterprise RBAC Authentication (bcrypt 12 rounds)<br>🚀 Executive Command Gateway switch cards<br>🛠️ Mobile/Tablet viewport responsive hardening |
| **`v4.0.0-rc1`** | 2026-11-25 12:00:00 UTC | `4e190f1` | `N/A` | `profsur-unified-00001-init` | `26b3e34b...`<br>(34 Tables Verified) | 🚀 Complete React 19 + Tailwind v4 migration from Streamlit<br>🚀 FastAPI asynchronous analytical endpoints<br>🚀 CMIE 34T capital structure SQLite database integration |

---

## 3. Compilation Detail Logs

### Compilation `v2026.11.27-1859` (Revision `profsur-yash224-unified-r20261127-185900-fcdc027e`)
- **Release Target:** GCP Cloud Run Production (`100% Traffic Promoted`) & Local Development
- **UTC Timestamp:** 2026-11-27 18:59:00 UTC
- **Git Commits:** ProfSur `fcdc027e` · Yash224 `71739a7`
- **Module Versions:**
  - **ProfSur Analytical Core:** `v4.2.0` (34 Tables · 4,892 Public Companies)
  - **Pre-IPO Terminal (Yash224):** `v3.5.2` (NSE Live Peer Feeds · 12 Valuation Engines)
  - **FIBO Knowledge Graph:** `v2.4.0` (84 Ontology Lineages · 25 Cypher Templates)
- **Local Endpoints:**
  - Frontend: `http://localhost:5175/` (Vite dev server)
  - Backend: `http://localhost:8000/api/version` (FastAPI)
  - Pre-IPO Terminal: `http://localhost:5174/` or embedded route
- **GCP Production Endpoints:**
  - Service URL: `https://profsur-yash224-unified-qhzom2yadq-ue.a.run.app/`
  - Version Telemetry API: `https://profsur-yash224-unified-qhzom2yadq-ue.a.run.app/api/version`
  - Pre-IPO Terminal: `https://profsur-yash224-unified-qhzom2yadq-ue.a.run.app/pre-ipo/`
  - Container Image: `us-east1-docker.pkg.dev/tempproject-462219/cloud-run-source-deploy/profsur-yash224-unified:latest`
- **🚀 New Features Added:**
  1. **Multi-Module Telemetry Engine:** Dynamic resolution of Git commits, build timestamps, and live SQLite database SHA-256 checksums exposed via `/api/version`.
  2. **AuthCard Stacked Telemetry Footer:** Displays environment pill (`[LOCAL DEV]` vs `[GCP CLOUD RUN]`), global release ID (`v2026.11.27-1859`), git commit hash (`rev fcdc027e`), and 3-engine stacked rows:
     - `ProfSur CMIE Engine`: `v4.2.0 · 34T`
     - `Pre-IPO Diligence`: `v3.5.2 · NSE Live`
     - `FIBO Knowledge Graph`: `v2.4.0 · 84 Lineages`
  3. **Workspace Gateway Dedicated Version Badges:**
     - Option A Card displays `v4.2.0 · 27 Nov 2026 10:53 UTC` with DB baseline (34 Tables, SHA-256 `b97d1126fe56...`).
     - Option B Card displays `v3.5.2 · 27 Nov 2026 20:04 UTC`.
     - FIBO Knowledge Graph sub-panel displays `v2.4.0 · 84 Lineages · 25 Queries`.
     - Footer telemetry pill displays `v2026.11.27-1859 · rev fcdc027e · us-east1`.
  4. **Live Header Version Badges:** Persistent live version chips in `UnifiedTopHeader.tsx` (`PROFSUR v4.2.0`) and `HeaderTicker.tsx` (`YASH224 v3.5.2`).
- **🛠️ Fixes & Edge Cases Addressed:**
  1. **POSIX-Native Cloud Build Canary Smoke Test:** Replaced Python dependency inside `cloudsdktool/cloud-sdk` with pure POSIX `gcloud ... format="value(status.traffic.url)"` and `grep` pipeline.
  2. **Statutory Smoke Test Endpoint Selection:** Routed canary smoke verification to active `/api/pre-ipo/kg/sections` endpoint instead of intentionally unverified `market-status` endpoint.
  3. **Nginx SPA Cache Invalidation:** Injected `Cache-Control: "no-store, no-cache, must-revalidate"` headers for `index.html` and `/pre-ipo/index.html` in Nginx to eliminate stale browser caching after deployments.
  4. **Cloud Run Revision Suffix Rule Compliance:** Implemented strict lowercase DNS-safe revision names `rYYYYMMDD-HHMMSS-<commit>` avoiding uppercase letters, periods, and collision on rapid redeploys.
  5. **TypeScript Strict Type Invariants:** Replaced unstable Vite `define` globals with strictly typed `ImportMetaEnv` in `vite-env.d.ts` and runtime API fallback hook `useVersionTelemetry()`.
- **⚡ Performance & Quality Improvements:**
  1. In-memory caching for SQLite DB SHA-256 computation to avoid redundant disk I/O on repeated telemetry calls.
  2. Zero-warning TypeScript build compliance in `frontend-react` (`npm run build` in 3.43s) and `frontend` (`npm run build` in 1.14s).
  3. Cloud Run build and canary deploy completed in 291.6s on `E2_HIGHCPU_8`.

---

### Visual Verification Artifacts

| Environment | Screen | Artifact Link | Key Visual Checks Verified |
| :--- | :--- | :--- | :--- |
| **GCP Cloud Run** | Login Screen | [live_gcp_01_login_version_telemetry.png](file:///C:/Users/hemas/.gemini/antigravity/brain/39c9b03e-6b5a-47b3-83c4-3db901ffb031/live_gcp_01_login_version_telemetry.png) | `[GCP CLOUD RUN]` teal pill, `v2026.11.27-1859`, `rev fcdc027e`, 3-engine stacked breakdown |
| **GCP Cloud Run** | Executive Gateway | [live_gcp_02_gateway_version_telemetry.png](file:///C:/Users/hemas/.gemini/antigravity/brain/39c9b03e-6b5a-47b3-83c4-3db901ffb031/live_gcp_02_gateway_version_telemetry.png) | Option A `v4.2.0 · 27 Nov 2026 10:53 UTC`, 34 Tables, Option B `v3.5.2`, KG `v2.4.0 · 84 Lineages` |
| **GCP Cloud Run** | Pre-IPO Terminal | [live_gcp_03_pre_ipo_terminal.png](file:///C:/Users/hemas/.gemini/antigravity/brain/39c9b03e-6b5a-47b3-83c4-3db901ffb031/live_gcp_03_pre_ipo_terminal.png) | NTPC Green Energy deal dossier, live Sankey diagram, SEBI statutory compliance |
| **Local Dev** | Login Screen | [local_01_login_version_telemetry.png](file:///C:/Users/hemas/.gemini/antigravity/brain/39c9b03e-6b5a-47b3-83c4-3db901ffb031/local_01_login_version_telemetry.png) | `[LOCAL DEV]` amber pill, git commit hash, 3-engine stacked breakdown |
| **Local Dev** | Executive Gateway | [local_02_gateway_version_telemetry.png](file:///C:/Users/hemas/.gemini/antigravity/brain/39c9b03e-6b5a-47b3-83c4-3db901ffb031/local_02_gateway_version_telemetry.png) | Option A `v4.2.0`, 34 Tables, Option B `v3.5.2`, KG `v2.4.0 · 84 Lineages` |
| **Local Dev** | Pre-IPO Terminal (via Gateway) | [local_04_pre_ipo_via_gateway_click.png](file:///C:/Users/hemas/.gemini/antigravity/brain/39c9b03e-6b5a-47b3-83c4-3db901ffb031/local_04_pre_ipo_via_gateway_click.png) | Option B click launches Pre-IPO Terminal on `:5175/pre-ipo/` without login fallback |

## 4. Unified release verification on 29 November 2026

The v2026.11.29-1108 candidate used ProfSur runtime commit 8de4a68f and Pre-IPO commit 30f13c6. Its image digest was sha256:327415f7235cb88dc93070c70f1e2bac9b78dffc3ecfaced6773858700911675. The image remains a historical candidate. Cloud Run retained the preceding production revision at 100% traffic while the Knowledge Graph dependency was corrected.

| Component | Local verification | GCP verification |
| --- | --- | --- |
| ProfSurProject | Authenticated gateway and Financial Research passed in Edge. The staged CMIE database matched the canonical SHA-256. Annual financial and ownership keys passed the read-only baseline checks. | Gateway and version checks passed for revision profsur-yash224-unified-r20261129-1108-8de4a68 at zero production traffic. |
| Knowledge Graph | CI found that the image omitted PySHACL. ProfSur commit 7a43b8ea pins the validator in the shared build and CI recipe. Its focused local dependency and API regression run passed 22 tests. | The first candidate was held at zero traffic. The replacement image must demonstrate that the statutory shapes load inside the image and pass the Cloud Run smoke checks. |
| Pre-IPO (Yash224) | Passed the authenticated checks for CMIE-first Peer Diligence, explicit NSE lookup and refresh, peer tabs, evidence and historical research, issuer switching, Executive Summary and Explain PNG. Workbook success is deferred. The unavailable workbook check passed. | Edge verified Peer Diligence, Executive Summary and Explain on the same zero-traffic candidate. Unavailable workbook generation returned HTTP 422 with EXPORT_EVIDENCE_UNAVAILABLE. |

Release evidence is recorded in the workspace under outputs/unified-release-v2026.11.29-1108. The Excel follow-up is in docs/YASH224_EXCEL_EXPORT_DEFERRED_DEFECTS.md on ProfSur master. Both commits have been published. The ProfSur release-only CI guard kept the two legacy Cloud Run deploy commands out of the unified rollout.

The unified gateway exposes both runtime revisions in GET /api/version. The live evidence checks use GET /api/pre-ipo/offline/documents. The older ledger's /api/health and /api/pre-ipo/version paths return 404 on the unified gateway.

### Repeatable release procedure

1. Use the existing scripts/deploy_unified_gcp.py with --full --skip-deploy, a new staging directory, and the explicit reviewed Yash224 worktree and Git commit. Supply a reviewed valuation snapshot and use a disposable copy of the CMIE database. Keep both source revisions recorded.
2. Run the CMIE baseline checker and the existing ProfSur authenticated Edge verifier against the resulting image. Archive the version response and staged database hashes with the screenshots. The flag --defer-successful-excel is release-specific. Its report must still include a passing unavailable Excel assertion.
3. Require the same image digest on the tagged Cloud Run candidate. Hold the existing production revision at 100% while verifying the gateway, both served revisions, Peer Diligence, Explain, and the Knowledge Graph statutory gate. Test that an unrelated issuer is rejected.
4. Run the active ProfSur CI workflow, including the shared statutory graph dependency and the route contract. Promote the exact tested Cloud Run revision after required checks pass. Verify its traffic and capture production screenshots. Keep the preceding production revision in the ledger for rollback.

The deploy command's --canary-only mode requires --full. The default fast path can restore database copies from GCS and can automatically promote. Use the verified image digest for an equivalent cloud rollout.


### Production release v2026.11.29-1148

The verified image is live with 100% production traffic in us-east1. [Unified platform](https://profsur-yash224-unified-qhzom2yadq-ue.a.run.app)

| Component | Local Edge and build | GCP production Edge |
| --- | --- | --- |
| ProfSurProject | Commit 050f4351. Authenticated gateway, Financial Research and issuer navigation passed. The staged CMIE input matched the canonical SHA-256 and the read-only annual baseline check passed. | The gateway rendered and /api/version reported this release and the expected ProfSur and Pre-IPO commits. |
| Knowledge Graph | The pinned PySHACL dependency loaded. Concurrent cold-start HTTP requests returned matching graph data and valid HCCH audit results. Edge confirmed the HCCB shortcut reaches the HCCH benchmark, another issuer shows unavailable evidence, and an injected audit failure shows unavailable with no passing badge. | The HCCH audit returned HTTP 200 and the graph displayed its validated badge. Swiggy returned HTTP 422 with KG_EVIDENCE_UNAVAILABLE and displayed the unavailable state. |
| Pre-IPO (Yash224) | Commit 53983a74. CMIE-first Peer Diligence, explicit NSE lookup and refresh, peer subtabs, filing evidence, Executive Summary, and the Explain PNG passed. Workbook success is deferred. | The current Peer Diligence and Explain views rendered. The guarded Excel request returned HTTP 422 with EXPORT_EVIDENCE_UNAVAILABLE. |

- Cloud Run revision `profsur-yash224-unified-r20261129-1148-050f435`. Previous production revision for rollback `profsur-yash224-unified-r20261127-185900-fcdc027e`.
- Image `us-east1-docker.pkg.dev/tempproject-462219/cloud-run-source-deploy/profsur-yash224-unified@sha256:cf4095300d0934f3fdc3f03b95674708f8593405ed84a1c7f0f82fd57f635f67`. This was the same image used for local, GCP canary and GCP production verification.
- Canonical CMIE SHA-256 `94afce3973a5302232d0c58b75401a3198d82d5b3d438cd91160280013d09ec4`. Staged valuation SQLite SHA-256 `48776b2d6cc3c5d4d9b986b3c0ae4264198932e909b2d57a9244c002e69b76e1`.
- Nine required authenticated local checks passed. The positive workbook check was explicitly deferred. The production browser evidence covers the public gateway and terminal surfaces. [Passing ProfSur CI](https://github.com/drbhatiasanjay/ProfSurProject/actions/runs/46259289866)
- Evidence folder `C:/Users/hemas/.codex/worktrees/yash224-evidence-methodology/Yash224/outputs/unified-release-v2026.11.29-1148` contains the local, canary and production reports and screenshots. The checked-in ProfSur automation contains the fresh-stage source checks, shared runtime dependencies, explicit canary mode, and Knowledge Graph browser regression. The rollout left the separate legacy Cloud Run deployments out of scope.

#### Full workspace switching verification

Edge verified the complete sequence on the exact production image running in a disposable local container. One successful login opened the gateway. Launch CMIE Public Universe rendered the ProfSur dashboard from the live dashboard-charts response. Workspaces returned to the gateway, which launched Pre-IPO. The Pre-IPO Workspaces link returned to the authenticated gateway without another login. Ten required checks passed and one positive Excel check remained deferred. The local release evidence includes screenshots of all four screens. The production browser run verified public gateway and terminal surfaces.
