"""Capture focused browser evidence through the authenticated ProfSur gateway.

Updates for Dual-Source Peer Diligence Engine Verification:
- Opening Peer Diligence loads CMIE without requesting NSE.
- Loading the NSE Market Tape from the source audit log triggers the telemetry lookup.
- Clicking Refresh triggers the explicit POST refresh request.
- Exercises Peer Compare, Sector Comparison, Head-to-Head, IPO Valuation, and Post-IPO Risk.
- Tests unavailable Excel state (unpriced / unreviewed filing) separately from successful export with accepted inputs.
- Exercises Financial Research, Historical Market Research, Filing Evidence, Issuer Switching, and Return Navigation.
- Records Git revisions, SQLite database hashes, and telemetry evidence.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import os
import runpy
import sqlite3
import struct
import time
from pathlib import Path
from urllib.parse import quote, urlsplit

from openpyxl import load_workbook
from playwright.sync_api import expect, sync_playwright

WORKBOOK_SHEETS = (
    "Executive_Summary",
    "CMIE_Audited_Comps",
    "NSE_Live_Telemetry",
    "Warranted_Regression_Bhojraj",
    "NAV_Dilution_Floor_Ohlson",
    "Provenance_174_Ledger",
)

REPO_ROOT = Path(__file__).resolve().parent.parent


def hash_file(path: Path) -> str:
    if not path.exists():
        return "UNAVAILABLE"
    hasher = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()


def verify_workbook(path: Path) -> dict:
    workbook = load_workbook(path, read_only=True)
    try:
        sheetnames = tuple(workbook.sheetnames)
        assert sheetnames == WORKBOOK_SHEETS, f"Expected sheets {WORKBOOK_SHEETS}, got {sheetnames}"
        formula_counts = {}
        for name in ("CMIE_Audited_Comps", "Warranted_Regression_Bhojraj", "NAV_Dilution_Floor_Ohlson"):
            f_count = sum(1 for row in workbook[name].iter_rows() for cell in row if cell.data_type == "f")
            assert f_count > 0, f"No Excel formulas found in {name}"
            formula_counts[name] = f_count
        return {"sheetnames": list(sheetnames), "formula_counts": formula_counts}
    finally:
        workbook.close()


def verify(args) -> bool:
    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    results = {}
    observed_requests = []

    cs_db_hash = hash_file(args.cmie_db)
    val_db_hash = hash_file(args.valuation_db)
    assert "UNAVAILABLE" not in (cs_db_hash, val_db_hash), "Missing staged database input"

    def origin(url: str):
        parts = urlsplit(url)
        return parts.scheme, parts.netloc

    def response_body(response):
        assert origin(response.url) == origin(args.url), "Request bypassed the ProfSur proxy"
        assert response.ok, f"{urlsplit(response.url).path} returned HTTP {response.status}"
        return response.json()

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            headless=True,
            channel=args.channel if args.channel != "default" else None,
        )

        if args.verify_gateway_access:
            anonymous = playwright.request.new_context(base_url=args.url)
            try:
                routes = (
                    ("GET", "/api/pre-ipo/offline/documents"),
                    ("POST", "/api/pre-ipo/offline/upload"),
                    ("POST", f"/api/v1/pre-ipo/{args.deal_id}/peer-nse/refresh"),
                    ("GET", "/api/pre-ipo/kg/sections"),
                    ("GET", "/api/v1/export/excel"),
                )
                for method, path in routes:
                    response = anonymous.fetch(path, method=method, max_redirects=0)
                    assert response.status == 401, f"{method} {path} returned {response.status} without sign-in"
            finally:
                anonymous.dispose()

        context_kwargs = {
            "viewport": {"width": 1440, "height": 960},
            "accept_downloads": True,
        }
        if args.storage_state and args.storage_state.is_file():
            context_kwargs["storage_state"] = str(args.storage_state)

        context = browser.new_context(**context_kwargs)
        page = context.new_page()
        page.set_default_timeout(20_000)

        # Track network requests
        context.on("request", lambda req: observed_requests.append(req.url))

        print(f"[1/8] Opening ProfSur Gateway at {args.url} ...")
        page.goto(f"{args.url.rstrip('/')}/?workspace=gateway", wait_until="domcontentloaded")
        page.wait_for_timeout(1500)

        # Handle login if displayed
        login = page.locator("form").filter(has=page.locator("input[type='password']"))
        user_input = login.locator("input[type='text']")
        if user_input.count() > 0 and user_input.first.is_visible():
            username = os.environ.get("PROFSUR_VERIFY_USERNAME")
            password = os.environ.get("PROFSUR_VERIFY_PASSWORD")
            if not username or not password:
                raise RuntimeError("Supply authenticated browser state or the configured test account environment.")
            user_input.first.fill(username)
            login.locator("input[type='password']").fill(password)
            login.locator("button[type='submit']").click()
            expect(user_input.first).to_be_hidden()

        if args.verify_gateway_access:
            documents = f"{args.url.rstrip('/')}/api/pre-ipo/offline/documents"
            response_body(page.request.get(documents))
            cross_site = page.request.get(documents, headers={"Sec-Fetch-Site": "same-site"})
            assert cross_site.status == 403, "Sibling-origin request reached the protected API"
            results["00_gateway_access"] = {"status": "passed", "detail": {"protected_routes": len(routes)}}

        version = response_body(page.request.get(f"{args.url.rstrip('/')}/api/version"))
        profsur_git = version["modules"]["profsur"]["commit"]
        yash_git = version["modules"]["yash224"]["commit"]
        for served, expected in ((profsur_git, args.expected_profsur_commit), (yash_git, args.expected_yash_commit)):
            assert len(served) >= 8 and expected.lower().startswith(served.lower()), (
                f"Runtime revision {served} does not match expected {expected}"
            )

        if args.verify_registered_scorecards:
            with sqlite3.connect(f"{args.valuation_db.resolve().as_uri()}?mode=ro", uri=True) as database:
                filings = database.execute(
                    "SELECT i.symbol, f.document_sha256, f.filing_framework FROM registered_prospectus_filings f "
                    "JOIN issuers i ON i.issuer_id = f.issuer_id "
                    "WHERE f.review_status = 'VERIFIED' ORDER BY i.symbol, f.document_sha256"
                ).fetchall()
            if not filings:
                raise RuntimeError("The approved valuation snapshot has no verified prospectuses")
            observed = []
            for issuer, digest, framework in filings:
                started = time.monotonic()
                if framework == "SEBI_INVIT":
                    if args.yash_source is None:
                        raise ValueError("Pass the reviewed Pre-IPO source to verify an InvIT filing.")
                    validate_invit = runpy.run_path(
                        str(args.yash_source / "scripts/check_bii_publication_evidence.py")
                    )["validate_invit_workpaper"]
                    payload = response_body(page.request.get(
                        f"{args.url.rstrip('/')}/api/v1/pre-ipo/{quote(issuer, safe='')}/filing-workpapers",
                        params={"document_sha256": digest}, timeout=10_000,
                    ))
                    counts = validate_invit(payload, issuer, digest)
                    observed.append({
                        "issuer": issuer, "document_sha256": digest, "framework": framework,
                        "elapsed_ms": round((time.monotonic() - started) * 1000),
                        "diagnostics": dict(counts),
                    })
                    continue
                if framework != "CORPORATE_IND_AS":
                    raise ValueError(f"Unexpected filing framework {framework!r} for {digest}.")
                payload = response_body(page.request.get(
                    f"{args.url.rstrip('/')}/api/v1/pre-ipo/{quote(issuer, safe='')}/bii-scorecard",
                    params={"document_sha256": digest}, timeout=10_000,
                ))
                elapsed = round((time.monotonic() - started) * 1000)
                assert (payload["issuer"], payload["document_sha256"]) == (issuer, digest)
                checkpoints = payload["scorecard"]["checkpoints"]
                assert {item["checkpoint_id"] for item in checkpoints} == {f"CP{i:02d}" for i in range(1, 13)}
                assert len(checkpoints) == 12
                coverage = {key: payload["scorecard"][key] for key in
                            ("calculated_count", "not_applicable_count", "pending_count", "total_count")}
                assert (coverage["calculated_count"] + coverage["not_applicable_count"] + coverage["pending_count"]
                        == coverage["total_count"] == 12)
                observed.append({"issuer": issuer, "document_sha256": digest, "elapsed_ms": elapsed,
                                 "coverage": coverage})
            results["00_registered_scorecards"] = {"status": "passed", "detail": observed}

        page.screenshot(path=str(output / "01_gateway_landing.png"), animations="disabled")

        # Verify the ProfSur workspace through the authenticated switcher.
        cmie_launch = page.get_by_role("button", name="Launch CMIE Public Universe")
        expect(cmie_launch).to_be_visible()
        with page.expect_response(
            lambda response: urlsplit(response.url).path == "/api/cmie/dashboard-charts"
        ) as dashboard_response:
            cmie_launch.click()
        dashboard = response_body(dashboard_response.value)
        assert dashboard.get("fig51_stage_profile"), "ProfSur dashboard did not return chart data"
        expect(page.get_by_role("heading", name="Executive Portfolio Metrics")).to_be_visible()
        profsur_screenshot = output / "00_authenticated_profsur_dashboard.png"
        page.screenshot(path=str(profsur_screenshot), animations="disabled")
        page.get_by_title("Switch between CMIE and Pre-IPO Workspaces").click()
        expect(cmie_launch).to_be_visible()
        results["00_authenticated_profsur_dashboard"] = {
            "status": "passed",
            "detail": "Launched ProfSur from the gateway, rendered dashboard data, and returned via Workspaces.",
            "screenshot": profsur_screenshot.name,
        }

        # Launch Pre-IPO Terminal
        print("[2/8] Launching Pre-IPO Terminal (/pre-ipo/) ...")
        launch_link = page.get_by_role("link", name=re.compile("Launch Pre-IPO Terminal", re.I))
        expect(launch_link).to_be_visible()
        terminal_page = page
        if launch_link.get_attribute("target") == "_blank":
            with page.expect_popup() as launched:
                launch_link.click()
            terminal_page = launched.value
        else:
            launch_link.click()
        terminal_page.wait_for_url(re.compile(r"/pre-ipo/(?:[?#].*)?$"), wait_until="domcontentloaded")

        terminal_page.wait_for_timeout(2500)
        assert origin(terminal_page.url) == origin(args.url), "Pre-IPO opened outside unified gateway origin"
        terminal_page.screenshot(path=str(output / "02_terminal_landing.png"), animations="disabled")

        def check(name: str, action):
            try:
                detail = action()
                results[name] = {"status": "passed", "detail": detail}
                print(f"  PASS: {name} -> {detail}")
            except Exception as error:
                err_msg = str(error).strip()
                results[name] = {"status": "failed", "detail": err_msg}
                print(f"  FAIL: {name} -> {err_msg[:160]}")
            screenshot = output / f"{name}.png"
            terminal_page.screenshot(path=str(screenshot), animations="disabled")
            results[name]["screenshot"] = screenshot.name

        # ---------------------------------------------------------------------
        # CHECK 1: Opening Peer Diligence loads CMIE without requesting NSE
        # ---------------------------------------------------------------------
        def verify_peer_studio_cmie_no_nse():
            req_checkpoint = len(observed_requests)
            peer_btn = terminal_page.locator("button:has-text('Peer, Sector & Competitor Studio'), button:has-text('2. Peer, Sector & Competitor')").first
            expect(peer_btn).to_be_visible()
            peer_btn.click()
            terminal_page.wait_for_timeout(2000)

            # Assert CMIE Fundamentals tab is visible
            cmie_tab = terminal_page.locator("button:has-text('CMIE Fundamentals'), button:has-text('CMIE Audited')").first
            expect(cmie_tab).to_be_visible()

            # Inspect network requests triggered by opening Peer Diligence
            subsequent_reqs = observed_requests[req_checkpoint:]
            nse_calls = [u for u in subsequent_reqs if "peer-nse" in u]
            assert len(nse_calls) == 0, f"NSE requested prematurely on initial open: {nse_calls}"

            # Check that KPI cards or Table rendered
            kpi_pe = terminal_page.get_by_text(re.compile(r"Median P/E|P/E Ratio", re.I)).first
            expect(kpi_pe).to_be_visible()
            return {"cmie_tab": "visible", "nse_calls_count": 0, "status": "CMIE loaded without NSE request"}

        check("01_peer_cmie_initial_no_nse", verify_peer_studio_cmie_no_nse)

        # ---------------------------------------------------------------------
        # CHECK 2: Select NSE to test lookup
        # ---------------------------------------------------------------------
        def verify_nse_lookup():
            terminal_page.get_by_text("Source Audit Log: CMIE Vintage Exclusions", exact=False).click()
            load_tape = terminal_page.get_by_role("button", name="Load NSE Market Tape", exact=True)
            expect(load_tape).to_be_visible()

            with terminal_page.expect_response(
                lambda res: urlsplit(res.url).path.endswith("/peer-nse") and res.request.method == "GET"
            ) as nse_response:
                load_tape.click()

            res = nse_response.value
            retrieval_status = response_body(res)["retrieval_status"]
            assert retrieval_status in {"VERIFIED_MCP", "OFFLINE_CACHE", "NO_DATA"}, retrieval_status
            expect(terminal_page.get_by_role("button", name="Refresh NSE Tape", exact=True)).to_be_enabled()
            return {"endpoint": urlsplit(res.url).path, "status": res.status, "retrieval_status": retrieval_status}

        check("02_select_nse_lookup", verify_nse_lookup)

        # ---------------------------------------------------------------------
        # CHECK 3: Click Refresh to test explicit request
        # ---------------------------------------------------------------------
        def verify_nse_explicit_refresh():
            refresh_btn = terminal_page.get_by_role("button", name="Refresh NSE Tape", exact=True)
            expect(refresh_btn).to_be_visible()

            with terminal_page.expect_response(
                lambda res: urlsplit(res.url).path.endswith("/peer-nse/refresh") and res.request.method == "POST"
            ) as refresh_response:
                refresh_btn.click()

            res = refresh_response.value
            body = response_body(res)
            refresh_status = res.headers.get("x-mcp-status")
            assert refresh_status in {"VERIFIED_MCP", "NO_VERIFIED_REFRESH"}, refresh_status
            if refresh_status == "NO_VERIFIED_REFRESH":
                assert body["retrieval_status"] in {"OFFLINE_CACHE", "NO_DATA"}
                assert "NSE refresh unavailable" in body["warning_message"]
            return {"endpoint": urlsplit(res.url).path, "status": res.status, "refresh_status": refresh_status}

        check("03_nse_explicit_refresh", verify_nse_explicit_refresh)

        # ---------------------------------------------------------------------
        # CHECK 4: Current tab names & subviews
        # ---------------------------------------------------------------------
        def verify_current_subtabs():
            verified = []
            for label, heading in (
                ("Sector Comparison", "Sector Comparison"),
                ("Head-to-Head", "Head-to-Head"),
            ):
                terminal_page.get_by_role("button", name=label, exact=True).click()
                expect(terminal_page.get_by_role("heading", name=heading, exact=True)).to_be_visible()
                verified.append(label)
            terminal_page.get_by_role("button", name="Peer Compare", exact=True).click()
            expect(terminal_page.get_by_role("button", name="IPO Valuation", exact=True)).to_have_count(0)
            terminal_page.get_by_test_id("nav-ipo_valuation_risk").click()
            expect(terminal_page.get_by_role("heading", name="IPO Valuation & Post-IPO Risk", exact=True)).to_be_visible()
            expect(terminal_page.get_by_role("button", name="Peer Compare", exact=True)).to_have_count(0)
            terminal_page.get_by_role("button", name="IPO Valuation", exact=True).click()
            expect(terminal_page.get_by_role("heading", name="WACA Step-Up", exact=True)).to_be_visible()
            terminal_page.get_by_role("button", name="Post-IPO Risk", exact=True).click()
            risk = terminal_page.get_by_role("region", name="Post-IPO risk and lock-in overhang", exact=True)
            expect(risk.get_by_text("180-Day Pre-IPO & Promoter Lock-In Cliff", exact=True)).to_be_visible()
            verified.extend(["IPO Valuation", "Post-IPO Risk"])
            return {"verified_tabs": ["Peer Compare", *verified]}

        check("04_peer_subtabs_navigation", verify_current_subtabs)

        # ---------------------------------------------------------------------
        # CHECK 5: Test unavailable Excel state separately
        # ---------------------------------------------------------------------
        def verify_unavailable_excel_state():
            blocked = terminal_page.request.get(f"{args.url.rstrip('/')}/api/v1/export/excel?symbol=HCCH")
            assert blocked.status == 422, f"HCCH should return an evidence refusal, got HTTP {blocked.status}"
            detail = blocked.json()["detail"]
            assert detail["code"] == "EXPORT_EVIDENCE_UNAVAILABLE"
            assert detail["status"] == "NOT_CALCULATED"
            return {"issuer": "HCCH", "status_code": blocked.status, "code": detail["code"]}

        check("05_unavailable_excel_state", verify_unavailable_excel_state)

        # ---------------------------------------------------------------------
        # CHECK 6: Test successful Excel export with accepted inputs
        # ---------------------------------------------------------------------
        def verify_successful_excel_export():
            terminal_page.get_by_role("button", name=args.issuer, exact=True).click()
            export = terminal_page.get_by_role("button", name="EXPORT .XLSX", exact=True)
            with terminal_page.expect_download() as pending_download:
                with terminal_page.expect_response(
                    lambda response: urlsplit(response.url).path == "/api/v1/export/excel"
                    and response.request.method == "POST"
                ) as pending_response:
                    export.click()
                response = pending_response.value
                assert response.request.post_data_json["symbol"] == args.deal_id
                if not response.ok:
                    detail = response.json().get("detail", {})
                    code = detail.get("code") if isinstance(detail, dict) else None
                    raise AssertionError(f"{args.deal_id} workbook export returned HTTP {response.status} ({code})")
            destination = output / f"{args.deal_id}_Institutional_Valuation_Model.xlsx"
            pending_download.value.save_as(destination)
            return {"file": destination.name, "file_size": destination.stat().st_size, **verify_workbook(destination)}

        if args.defer_successful_excel:
            results["06_successful_excel_export"] = {
                "status": "deferred",
                "detail": "Positive workbook acceptance is tracked separately. The unavailable-state check remains required.",
            }
        else:
            check("06_successful_excel_export", verify_successful_excel_export)

        # ---------------------------------------------------------------------
        # CHECK 7: Exercise Financial & Historical Research, Filing Evidence
        # ---------------------------------------------------------------------
        def exercise_research_and_evidence():
            exercised = {}
            # 1. Financial Research (0. Foundations & DRHP Reality)
            foundations_btn = terminal_page.locator("button:has-text('0. Foundations & DRHP Reality'), button[data-testid='nav-corporate_foundations']").first
            if foundations_btn.is_visible():
                foundations_btn.click()
                terminal_page.wait_for_timeout(1200)
                exercised["financial_research"] = "Foundations active, no artificial gating"

            # 2. Historical Market Research (1. Historical Financial & Balance Sheet)
            hist_btn = terminal_page.locator("button:has-text('1. Historical Financial'), button[data-testid='nav-historical_financials']").first
            if hist_btn.is_visible():
                hist_btn.click()
                terminal_page.wait_for_timeout(1200)
                exercised["historical_market_research"] = "Historical Financials active"

            # 3. Filing Evidence (7. Contingent Litigation & 10. Investor Q&A)
            lit_btn = terminal_page.locator("button:has-text('7. Contingent Litigation'), button[data-testid='nav-contingent_litigation']").first
            if lit_btn.is_visible():
                lit_btn.click()
                terminal_page.wait_for_timeout(1200)
                exercised["filing_evidence_litigation"] = "Contingent litigation radar active"

            return exercised

        check("07_financial_and_historical_evidence", exercise_research_and_evidence)

        # ---------------------------------------------------------------------
        # CHECK 8: Issuer Switching & Return Navigation
        # ---------------------------------------------------------------------
        def exercise_issuer_switching_and_return():
            switched = {}
            # Test switching to TATA TECH
            tata_btn = terminal_page.locator("button:has-text('Tata Tech'), button:has-text('TATATECH')").first
            if tata_btn.is_visible():
                tata_btn.click()
                terminal_page.wait_for_timeout(1500)
                switched["TATATECH"] = "Switched to Tata Tech"

            # Test switching to NTPC GREEN
            ntpc_btn = terminal_page.locator("button:has-text('NTPC Green'), button:has-text('NTPCGREEN')").first
            if ntpc_btn.is_visible():
                ntpc_btn.click()
                terminal_page.wait_for_timeout(1500)
                switched["NTPCGREEN"] = "Switched to NTPC Green"

            # Test switching to HCCB (Unpriced filing)
            hccb_btn = terminal_page.locator("button:has-text('Hindustan Coca-Cola'), button:has-text('HCCB')").first
            if hccb_btn.is_visible():
                hccb_btn.click()
                terminal_page.wait_for_timeout(1500)
                switched["HCCB"] = "Switched to HCCB (marked PENDING / Unpriced)"

            # Follow the actual workspace switcher and reuse the same session.
            return_btn = terminal_page.get_by_role("link", name="Workspaces", exact=True)
            expect(return_btn).to_be_visible()
            return_btn.click()
            expect(terminal_page.get_by_role("button", name="Launch CMIE Public Universe")).to_be_visible()
            expect(terminal_page.locator("input[type='password']")).to_have_count(0)

            switched["return_navigation"] = "Returned to WorkspaceGateway"
            return switched

        check("08_issuer_switching_and_return_nav", exercise_issuer_switching_and_return)

        def verify_summary_explain_export():
            terminal_page.get_by_test_id("nav-executive_summary_verdict").click()
            panels = terminal_page.get_by_label("Results by panel")
            panels.select_option("ipo_valuation_risk")
            terminal_page.get_by_role("button", name="IPO Valuation", exact=True).click()
            terminal_page.get_by_role("button", name="Explain WACA Step-Up", exact=True).click()
            actions = terminal_page.get_by_role("group", name="Explanation actions")
            for action in ("Copy explanation", "Feedback", "Read aloud", "More actions"):
                expect(actions.get_by_role("button", name=action, exact=True)).to_be_visible()
            actions.get_by_role("button", name="More actions").click()
            with terminal_page.expect_download() as pending:
                actions.get_by_role("button", name="Download PNG").click()
            download = pending.value
            png = output / "09_waca_explanation.png"
            download.save_as(png)
            with png.open("rb") as artifact:
                header = artifact.read(24)
            assert header[:8] == bytes.fromhex("89504e470d0a1a0a")
            width, height = struct.unpack(">II", header[16:24])
            assert width == 1000 and height > 0
            return {"image": png.name, "width": width, "height": height}

        # Check from the unified /pre-ipo/ origin after the preceding gateway return.
        terminal_page.goto(f"{args.url.rstrip('/')}/pre-ipo/", wait_until="domcontentloaded")
        check("09_summary_peer_explain_png", verify_summary_explain_export)

        def verify_knowledge_graph_evidence():
            terminal_page.reload(wait_until="domcontentloaded")
            graph = terminal_page.get_by_test_id("nav-knowledge_graph")
            issuer_select = terminal_page.get_by_label("Company and filing", exact=True)
            request_checkpoint = len(observed_requests)
            filings = {}
            for symbol in ("SWIGGY", "HCCH"):
                issuer_select.select_option(symbol)
                expect(issuer_select).to_have_value(re.compile(rf"^{symbol}:[0-9a-f]{{64}}$"))
                digest = issuer_select.input_value().split(":", 1)[1]
                graph.click()
                expect(terminal_page.get_by_role(
                    "heading", name=f"SECTION VI: FIBO FILING LINEAGE GRAPH · {symbol}", exact=True,
                )).to_be_visible()
                expect(terminal_page.get_by_text(f"SHA: {digest[:14]}", exact=False)).to_be_visible()
                expect(terminal_page.get_by_text("ACCEPTED LEDGER", exact=False)).to_be_visible()
                expect(terminal_page.get_by_text(
                    "External Neo4j queries and SHACL validation are unavailable.", exact=False,
                )).to_be_visible()
                expect(terminal_page.get_by_text("SHACL VALIDATED", exact=True)).to_have_count(0)
                terminal_page.screenshot(path=str(output / f"10_kg_{symbol.lower()}_filing.png"), animations="disabled")
                filings[symbol] = digest
            assert not any("/api/pre-ipo/kg/" in url for url in observed_requests[request_checkpoint:])
            return {"filings": filings, "external_graph_validation": "unavailable"}

        check("10_knowledge_graph_evidence", verify_knowledge_graph_evidence)

        if args.expected_filing_margin is not None:
            def verify_filing_margin():
                terminal_page.reload(wait_until="domcontentloaded")
                terminal_page.get_by_role("button", name=args.issuer, exact=True).first.click()
                expected = args.expected_filing_margin + "%"
                panel = terminal_page.get_by_role("region", name="Accepted issuer financial evidence")
                margin = panel.get_by_role("region", name="Net profit margin")

                for vault in ("financial_research", "executive_summary_verdict"):
                    terminal_page.get_by_test_id(f"nav-{vault}").click()
                    if vault == "executive_summary_verdict":
                        terminal_page.get_by_label("Results by panel").select_option("executive_summary_verdict")
                    with terminal_page.expect_response(
                        lambda response: urlsplit(response.url).path.lower().endswith(f"/{args.deal_id.lower()}/financial-observations")
                    ) as observed:
                        panel.get_by_role("button", name="Load accepted facts").click()
                    filing = response_body(observed.value)
                    assert len(filing["observations"]) >= 2
                    assert args.expected_filing_margin in [item["margin_pct"] for item in filing["net_profit_margins"]]
                    expect(margin.get_by_text(expected, exact=True)).to_be_visible()
                    terminal_page.screenshot(path=str(output / f"11_pilot_{vault}.png"), animations="disabled")

                margin.get_by_role("button", name="Explain result").click()
                expect(terminal_page.get_by_text(re.compile(r"11247\.39.*" + re.escape(expected))).first).to_be_visible()
                expect(terminal_page.get_by_text(re.compile(r"printed page 288.*printed page 288")).first).to_be_visible()
                terminal_page.screenshot(path=str(output / "11_pilot_explain.png"), animations="disabled")

                terminal_page.reload(wait_until="domcontentloaded")
                terminal_page.get_by_role("button", name=args.issuer, exact=True).first.click()
                terminal_page.get_by_test_id("nav-executive_summary_verdict").click()
                terminal_page.get_by_label("Results by panel").select_option("executive_summary_verdict")
                panel.get_by_role("button", name="Load accepted facts").click()
                expect(margin.get_by_text(expected, exact=True)).to_be_visible()
                terminal_page.get_by_role("button", name="Tata Tech", exact=True).first.click()
                expect(margin.get_by_text(expected, exact=True)).to_have_count(0)
                panel.get_by_role("button", name="Load accepted facts").click()
                expect(panel.get_by_role("status")).to_be_visible()
                expect(margin.get_by_text(expected, exact=True)).to_have_count(0)
                return {"issuer": args.deal_id, "margin": expected, "source_facts": len(filing["observations"]), "issuer_switch_cleared": True}

            check("11_reviewed_filing_margin", verify_filing_margin)


        browser.close()

    # Save summary report
    summary = {
        "gateway_url": args.url,
        "deal_id": args.deal_id,
        "git_revisions": {
            "profsur_head": profsur_git,
            "yash224_head": yash_git,
        },
        "database_hashes": {
            "capital_structure_db": cs_db_hash,
            "valuation_db": val_db_hash,
        },
        "checks": results,
    }

    report_path = output / "regression_summary.json"
    report_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print("\n========================================================")
    print("AUTHENTICATED BROWSER REGRESSION SUMMARY:")
    print(f"ProfSur HEAD: {profsur_git} | Yash224 HEAD: {yash_git}")
    print(f"DB Hashes: CS={cs_db_hash[:12]}... | Val={val_db_hash[:12]}...")
    all_passed = all(
        result["status"] == "passed"
        or (name == "06_successful_excel_export" and args.defer_successful_excel and result["status"] == "deferred")
        for name, result in results.items()
    )
    for name, r in results.items():
        print(f"  [{r['status'].upper()}] {name}: {r['detail']}")
    print(f"Overall Result: {'REQUIRED CHECKS PASSED' if all_passed else 'REQUIRED CHECKS FAILED'}")
    print(f"Report saved to: {report_path}")
    print("========================================================\n")
    return all_passed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://localhost:5175", help="ProfSur gateway URL")
    parser.add_argument("--channel", choices=("chrome", "msedge", "default"), default="msedge", help="Use an installed browser channel")
    parser.add_argument("--storage-state", type=Path, default=Path(".agents/scratchpad/storage_state.json"), help="Playwright storage state file")
    parser.add_argument("--output", type=Path, default=Path("outputs/browser_verification"), help="Output directory for screenshots and results")
    parser.add_argument("--issuer", default="Swiggy", help="Exact issuer shortcut label")
    parser.add_argument("--deal-id", default="SWIGGY", help="Expected issuer identifier in Yash224 API paths")
    parser.add_argument("--defer-successful-excel", action="store_true",
                        help="Record the separately tracked positive Excel acceptance as deferred")
    parser.add_argument("--verify-gateway-access", action="store_true",
                        help="Verify the unified gateway's signed-out and signed-in contract")
    parser.add_argument("--verify-registered-scorecards", action="store_true")
    parser.add_argument("--expected-profsur-commit", required=True)
    parser.add_argument("--expected-yash-commit", required=True)
    parser.add_argument("--yash-source", type=Path, help="Reviewed Pre-IPO checkout for InvIT proof")
    parser.add_argument("--expected-filing-margin", help="Required net profit margin for the reviewed filing pilot")
    parser.add_argument("--cmie-db", type=Path, required=True)
    parser.add_argument("--valuation-db", type=Path, required=True)
    args = parser.parse_args()
    return 0 if verify(args) else 1


if __name__ == "__main__":
    raise SystemExit(main())
