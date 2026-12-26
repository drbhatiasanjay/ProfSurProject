"""Replay the registered Pre-IPO content through the signed-in gateway."""

import argparse
import asyncio
import json
import os
import re
import runpy
import sqlite3
import time
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from itertools import islice
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from zipfile import BadZipFile, ZipFile

if __package__:
    from .unified_release_checks import file_sha256
else:
    from unified_release_checks import file_sha256

PATTERN = re.compile(r"not.calculated|not.disclosed|not.applicable|unavailable|insufficient|missing|pending|not.verified|not.extracted|error", re.I)
SMOKE_VIEWS = {"corporate_foundations", "executive_summary_verdict", "pdf_evidence"}
DIAGNOSTIC_EVIDENCE_GAPS = {"VALUATION_RANGE_UNAVAILABLE", "HISTORICAL_PEER_DATA_UNAVAILABLE"}
DEEP_LINK_TABS = {
    "peer_comps": ("peer_matrix", "sector_comparison", "competitor_arena"),
    "ipo_valuation_risk": ("ipo_valuation", "post_ipo_impact"),
}
EXTRAS = {
    "corporate_foundations": ["Capital Flow & Offer Proceeds", "Corporate Engine & Segments",
                              "Industry Landscape & Post-IPO Ripple", "Forensic SWOT & Basis for Price"],
    "peer_comps": ["CMIE Raw", "Audited Annual", "Prospectus Figures", "Offer-Date Multiples", "Yahoo & BSE XBRL"],
}


def invit_screen_heading(view):
    if view in {"pdf_evidence", "provenance_ledger", "methodology_almanac", "excel_model_studio"}:
        return None
    return {
        "corporate_foundations": "InvIT filing foundations",
        "peer_comps": "InvIT peer comparison",
        "ipo_valuation_risk": "InvIT valuation",
    }.get(view, "InvIT executive summary")


def inputs(args):
    with sqlite3.connect(args.valuation_db.resolve().as_uri() + "?mode=ro&immutable=1", uri=True) as database:
        filings = database.execute(
            "SELECT i.symbol, f.document_sha256 FROM registered_prospectus_filings f "
            "JOIN issuers i ON i.issuer_id=f.issuer_id WHERE f.review_status='VERIFIED' "
            "ORDER BY i.symbol, f.publication_date DESC, f.document_sha256"
        ).fetchall()
    sidebar = (args.yash_source / "frontend/src/components/SidebarNav.tsx").read_text(encoding="utf-8")
    routes = sorted(set(re.findall(r"id:\s*'([a-z_0-9]+)'\s+as TerminalView", sidebar)))
    if "executive_summary_verdict" not in routes or not filings:
        raise ValueError("The reviewed source and snapshot must contain the executive summary and registered filings")
    views = [(view, tab) for view in routes for tab in DEEP_LINK_TABS.get(view, ("",))]
    if args.issuer:
        filings = [filing for filing in filings if filing[0] == args.issuer]
    requested_views = set(args.view or ())
    if requested_views - set(routes):
        raise ValueError("Unknown Pre-IPO review views: " + ", ".join(sorted(requested_views - set(routes))))
    if args.smoke:
        counts = Counter(issuer for issuer, _ in filings)
        sample_issuer = max(counts, key=counts.get, default=None)
        if sample_issuer is not None:
            filings = list(islice((filing for filing in filings if filing[0] == sample_issuer), 2))
        if len(filings) < 2:
            raise ValueError("Cloud smoke requires two versions of a verified issuer filing")
        requested_views |= SMOKE_VIEWS
        if requested_views - set(routes):
            raise ValueError("Required cloud smoke views are missing from the reviewed source")
    if requested_views:
        views = [view for view in views if view[0] in requested_views]
    if not filings or not views:
        raise ValueError("The requested inspection has no filings or views")
    return filings, views


def export_identity(kind, content, digest, *, diagnostic=False):
    if kind == "pdf":
        from pypdf import PdfReader

        pages = PdfReader(BytesIO(content)).pages
        text = "\n".join(page.extract_text() or "" for page in pages)
        return digest in text and all(f"CP{i:02d}" in text for i in range(1, 13))
    with ZipFile(BytesIO(content)) as archive:
        prefix = "ppt/slides/slide" if kind == "pptx" else "xl/"
        files = [name for name in archive.namelist() if name.startswith(prefix) and name.endswith(".xml")]
        parts = [archive.read(name) for name in files]
        corpus = b"\n".join(parts)
        if kind == "pptx":
            return digest.encode() in corpus and all(f"CP{i:02d}".encode() in corpus for i in range(1, 13))
        has_formula = re.search(rb"<f(?:\s|>)", corpus) is not None
        draft = b"DIAGNOSTIC DRAFT EXPORT" in corpus
        return digest.encode() in corpus and has_formula and draft == diagnostic


def export_refusal(kind, payload):
    detail = payload.get("detail")
    if not isinstance(detail, dict):
        return None, False
    code = detail.get("code")
    if code == "EXPORT_INTEGRITY_BLOCKED":
        if detail.get("export_mode") != "STATUTORY" or not detail.get("blockers"):
            return None, False
    elif code != "EXPORT_EVIDENCE_UNAVAILABLE":
        return None, False
    reason = detail.get("message") or detail.get("reason")
    diagnostic = code == "EXPORT_INTEGRITY_BLOCKED" or (
        kind == "excel" and detail.get("evidence_status") in DIAGNOSTIC_EVIDENCE_GAPS
    )
    return reason if isinstance(reason, str) and reason.strip() else None, diagnostic


async def product_smoke(context, base, registry, output):
    from playwright.async_api import expect

    async def payload(path, **params):
        response = await context.request.get(base + path, params=params, timeout=15000)
        assert response.ok, (path, response.status)
        return await response.json()

    async def visit(issuer, digest, view):
        query = urlencode({"issuer": issuer, "filing": digest, "view": view})
        await page.goto(f"{base}/pre-ipo/?{query}", wait_until="domcontentloaded")
        await expect(picker).to_have_value(f"{issuer}:{digest}")

    foodlink = [digest for issuer, digest in registry if issuer == "FOODLINK"]
    waaree = [digest for issuer, digest in registry if issuer == "WAAREE"]
    assert len(foodlink) >= 3 and waaree, "The reviewed smoke filings are incomplete"
    page = await context.new_page()
    picker = page.locator("#dossier-filing-picker")
    try:
        await visit("FOODLINK", foodlink[0], "executive_summary_verdict")
        options = await picker.locator('option[value^="FOODLINK:"]').evaluate_all(
            "(options) => options.map(option => option.value)"
        )
        assert set(options) == {f"FOODLINK:{digest}" for digest in foodlink}, "Foodlink filings are missing"
        await picker.select_option(f"FOODLINK:{foodlink[1]}")
        await page.wait_for_url(lambda url: foodlink[1] in url)
        wp = await payload("/api/v1/pre-ipo/FOODLINK/filing-workpapers", document_sha256=foodlink[1])
        assert wp["document_sha256"] == foodlink[1]
        history = await payload("/api/v1/pre-ipo/FOODLINK/filing-history")
        transition = next(item for item in history["transitions"] if
                          item["after"]["document_sha256"] == foodlink[0] and
                          item["before"]["document_sha256"] == foodlink[1])
        await page.get_by_role("button", name="Change History", exact=True).click()
        dialog = page.get_by_role("dialog", name="Change History")
        history_picker = dialog.get_by_label("History view")
        await expect(history_picker).to_be_visible()
        await history_picker.select_option(foodlink[0])
        rows = [row for row in transition["rows"] if row["status"] not in ("UNCHANGED", "SAME_VALUE_IN_FINAL")]
        expected = transition.get("reason") or (rows[0]["label"] if rows else "No changes in the compared reviewed fields.")
        if rows and not transition.get("reason"):
            await expect(dialog.get_by_role("rowheader", name=re.compile(f"^{re.escape(expected)}")).first).to_be_visible()
        else:
            await expect(dialog.get_by_text(expected, exact=True).first).to_be_visible()
        await page.screenshot(path=output / "foodlink-change-history.png")
        await dialog.get_by_role("button", name="Close", exact=True).click()

        digest = waaree[0]
        peers = await payload("/api/v1/pre-ipo/WAAREE/peer-comps", document_sha256=digest)
        assert peers["filing_sha256"] == digest
        metrics = ("ev_ebitda", "pe_ratio", "ebitda_margin_pct")
        available = [(key, peers["medians"][key]["value"]) for key in metrics
                     if peers["medians"][key]["status"] == "CALCULATED"]
        assert available, "Waaree has no eligible benchmark for the smoke check"
        key, median = available[0]
        value = Decimal(median).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
        await visit("WAAREE", digest, "peer_comps")
        for tab in ("Peer Compare", "Sector Comparison", "Head-to-Head"):
            button = page.get_by_role("button", name=tab, exact=True)
            await button.click()
            await expect(button).to_have_attribute("aria-pressed", "true")
            await expect(page.locator(f'[data-peer-benchmark="{key}"]')).to_have_text(
                f"{value}{'%' if key.endswith('_pct') else 'x'}"
            )
        await page.screenshot(path=output / "waaree-peer-benchmark.png")

        async def check_draft(button):
            def export_response(reply):
                return urlsplit(reply.url).path == "/api/v1/export/excel" and reply.request.method == "POST"

            async with page.expect_response(export_response) as statutory:
                await button.click()
            response = await statutory.value
            assert response.request.post_data_json == {
                "symbol": "FOODLINK", "snapshot_hash": foodlink[0], "mode": "statutory",
            }, "Statutory export was sent for a different or unverified filing"
            assert response.status == 422, f"Expected statutory refusal, got HTTP {response.status}"
            assert export_refusal("excel", await response.json())[1], "Statutory refusal offers no Diagnostic Draft"
            draft = page.get_by_role("button", name="Download Diagnostic Draft (.xlsx)")
            async with page.expect_download() as downloaded:
                async with page.expect_response(export_response) as delivered:
                    await draft.click()
            response = await delivered.value
            assert response.ok and response.headers.get("x-export-mode") == "DIAGNOSTIC_DRAFT", (
                f"Invalid Diagnostic Draft response HTTP {response.status}"
            )
            download = await downloaded.value
            assert download.suggested_filename.endswith(".xlsx"), "Incorrect workbook filename"
            assert export_identity("excel", (await download.path()).read_bytes(), foodlink[0], diagnostic=True), (
                "Diagnostic Draft workbook has the wrong filing identity, formulas, or watermark"
            )

        for view, label in (("corporate_foundations", "EXPORT .XLSX"),
                            ("excel_model_studio", "Export .xlsx Workbook")):
            await visit("FOODLINK", foodlink[0], view)
            await expect(page.get_by_text(
                "Final prospectus. Research uses the disclosures for this filing.", exact=True
            )).to_be_visible()
            try:
                await check_draft(page.get_by_role("button", name=label, exact=True))
            except Exception as error:
                raise AssertionError(f"{view} Diagnostic Draft check failed: {error}") from error
        return {"foodlink_versions": len(foodlink), "waaree_benchmark": key, "diagnostic_downloads": 2}
    finally:
        await page.close()


async def main(args):
    from playwright.async_api import async_playwright, expect

    BASE = args.url.rstrip("/")
    OUT = args.output
    FILINGS, VIEWS = inputs(args)
    with sqlite3.connect(args.valuation_db.resolve().as_uri() + "?mode=ro&immutable=1", uri=True) as database:
        frameworks = dict(database.execute(
            "SELECT document_sha256, filing_framework FROM registered_prospectus_filings "
            "WHERE review_status='VERIFIED'"
        ))
    if {frameworks[digest] for _, digest in FILINGS} - {"CORPORATE_IND_AS", "SEBI_INVIT"}:
        raise ValueError("The release contains an unsupported filing framework.")
    invit_filings = {digest for _, digest in FILINGS if frameworks[digest] == "SEBI_INVIT"}
    validate_invit = (
        runpy.run_path(str(args.yash_source / "scripts/check_bii_publication_evidence.py"))[
            "validate_invit_workpaper"
        ]
        if invit_filings else None
    )
    expected = json.loads(args.version.read_text(encoding="utf-8"))
    preview = expected["bundle"].get("local_preview")
    release = expected["bundle"].get("release_inputs")
    expected_db = preview["valuation_db_sha256"] if preview else release["databases"]["valuation"]["sha256"]
    expected_index = preview["preipo_index_sha256"] if preview else release["frontends"]["preipo"]["index_sha256"]
    assert file_sha256(args.valuation_db) == expected_db, "Unexpected valuation snapshot"
    review_pins = (release or {}).get("reviewed_evidence")
    reviewed_rows = {}
    if review_pins or args.review_supplement:
        if not review_pins or not args.review_supplement:
            raise ValueError("The reviewed supplement and its release pin are both required")
        raw = args.review_supplement.read_bytes()
        if sha256(raw).hexdigest() != review_pins["supplement_sha256"]:
            raise ValueError("Unexpected reviewed supplement SHA-256")
        supplement = json.loads(raw)
        if supplement["snapshot_sha256"] != expected_db:
            raise ValueError("Reviewed supplement targets another valuation snapshot")
        for row in supplement["rows"]:
            reviewed_rows.setdefault((row["issuer"], row["filing_sha256"]), []).append(row)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "screens").mkdir(exist_ok=True)
    print(f"Found {len(FILINGS)} filings and {len(VIEWS)} view paths", flush=True)
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        context = await browser.new_context(viewport={"width": 1440, "height": 1000})
        version_response = await context.request.get(BASE + "/api/version")
        assert version_response.ok
        version = await version_response.json()
        assert version["bundle"]["release_id"] == expected["bundle"]["release_id"], "Unexpected release ID"
        for module in ("profsur", "yash224"):
            assert version["modules"][module]["commit"] == expected["modules"][module]["commit"], f"Wrong {module} commit"
        if preview:
            assert version["bundle"]["local_preview"] == preview, "Unexpected local preview provenance"
        else:
            assert version["bundle"]["release_inputs"] == release, "Unexpected release input identities"
            assert version["bundle"]["revision_suffix"] == expected["bundle"]["revision_suffix"], "Wrong revision"
        index = await context.request.get(BASE + "/pre-ipo/")
        assert index.ok
        assert sha256(await index.body()).hexdigest() == expected_index, "Unexpected Pre-IPO entrypoint"
        if release:
            profsur_index = await context.request.get(BASE + "/")
            assert profsur_index.ok and sha256(await profsur_index.body()).hexdigest() == (
                release["frontends"]["profsur"]["index_sha256"]
            ), "Unexpected ProfSur entrypoint"
            for path, digest in release["frontends"]["preipo"]["entry_assets"].items():
                served = await context.request.get(BASE + path)
                assert served.ok and sha256(await served.body()).hexdigest() == digest, f"Wrong asset at {path}"
        (OUT / "runtime-identity.json").write_text(json.dumps(version, indent=2), encoding="utf-8")
        login_page = await context.new_page()
        await login_page.goto(BASE + "/?workspace=gateway", wait_until="domcontentloaded")
        form = login_page.locator("form").filter(has=login_page.locator("input[type=password]"))
        await form.locator("input[type=text]").fill(os.environ["PROFSUR_VERIFY_USERNAME"])
        await form.locator("input[type=password]").fill(os.environ["PROFSUR_VERIFY_PASSWORD"])
        async with login_page.expect_response(lambda r: urlsplit(r.url).path == "/api/auth/login") as login:
            await form.get_by_role("button", name=re.compile("Sign In to Platform")).click()
        response = await login.value
        assert response.ok, response.status
        print("Signed in through the integrated gateway", flush=True)
        session = (await response.json())["token"]
        launcher = login_page.get_by_role("link", name="Launch Pre-IPO Terminal")
        terminal = login_page
        if await launcher.get_attribute("target") == "_blank":
            async with login_page.expect_popup() as popup:
                await launcher.click()
            terminal = await popup.value
        else:
            await launcher.click()
        await terminal.wait_for_url(lambda url: urlsplit(url).path.startswith("/pre-ipo/"), timeout=10000)
        assert urlsplit(terminal.url)[:2] == urlsplit(BASE)[:2], "Unexpected terminal origin"
        await terminal.close()
        if terminal is not login_page:
            await login_page.close()
        checked = []
        scorecards = []
        invit_diagnostics = []
        invit_records = {}
        probes = []
        exports = []
        checkpoint_rows = {}
        lock = asyncio.Semaphore(args.workers)

        async def filing_api(issuer, digest):
            if review_pins:
                response = await context.request.get(
                    BASE + f"/api/v1/pre-ipo/{issuer}/reviewed-calculations",
                    params={"document_sha256": digest}, timeout=30000,
                )
                rows = reviewed_rows.get((issuer, digest), [])
                correct = response.ok and await response.json() == rows
                probes.append({"issuer": issuer, "hash": digest, "api": "reviewed-calculations",
                               "integrated": response.status, "correct_filing": correct, "expected_rows": len(rows)})
            api_checks = ("filing-workpapers", "peer-comps")
            if digest not in invit_filings:
                api_checks = ("bii-scorecard", *api_checks)
            for kind in api_checks:
                path = f"/api/v1/pre-ipo/{issuer}/{kind}?document_sha256={digest}"
                external = await context.request.get(BASE + path, timeout=12000)
                result = {"issuer": issuer, "hash": digest, "api": kind,
                          "integrated": external.status}
                payload = await external.json()
                if args.direct_api:
                    direct = await context.request.get(args.direct_api.rstrip("/") + path, timeout=12000)
                    result.update(direct=direct.status, equal=external.status == direct.status and payload == await direct.json())
                if kind == "bii-scorecard" and external.ok:
                    result["correct_filing"] = payload["issuer"] == issuer and payload["document_sha256"] == digest
                    checkpoint_rows[issuer, digest] = payload["scorecard"]["checkpoints"]
                    scorecards.append({"issuer": issuer, "hash": digest,
                                       **{key: payload["scorecard"][key] for key in
                                          ("calculated_count","pending_count","not_applicable_count","total_count")}})
                if kind == "filing-workpapers" and external.ok and digest in invit_filings:
                    if validate_invit is None:
                        raise ValueError("InvIT verifier is missing from the approved checkout.")
                    counts = validate_invit(payload, issuer, digest)
                    invit_records[digest] = payload["invit"]["diagnostics"]
                    result["correct_filing"] = True
                    invit_diagnostics.append({"issuer": issuer, "hash": digest, "counts": dict(counts)})
                probes.append(result)
            if args.verify_exports:
                formats = ("excel",) if digest in invit_filings else ("pdf", "pptx", "excel")
                for kind in formats:
                    key = "snapshot_hash" if kind == "excel" else "document_sha256"
                    started = time.monotonic()
                    response = await context.request.get(
                        BASE + f"/api/v1/export/{kind}", params={"symbol": issuer, key: digest}, timeout=30000,
                    )
                    result = {"issuer": issuer, "hash": digest, "format": kind, "http": response.status,
                              "elapsed_ms": round((time.monotonic() - started) * 1000)}
                    if response.ok:
                        content = await response.body()
                        try:
                            statutory = kind != "excel" or response.headers.get("x-export-mode") == "STATUTORY"
                            result.update(result="verified" if statutory and export_identity(kind, content, digest) else "failed")
                        except Exception as error:
                            result.update(result="failed", error_type=type(error).__name__)
                    elif response.status == 422:
                        refusal = await response.json()
                        reason, diagnostic = export_refusal(kind, refusal)
                        detail = refusal.get("detail")
                        code = detail.get("code") if isinstance(detail, dict) else None
                        if code == "EXPORT_INTEGRITY_BLOCKED" and (
                            detail.get("issuer") != issuer or detail.get("filing_sha256") != digest
                        ):
                            reason = None
                        result.update(result="evidence_refusal" if reason else "failed", reason=reason, code=code)
                        if diagnostic and reason and digest not in invit_filings:
                            draft = await context.request.get(
                                BASE + f"/api/v1/export/{kind}",
                                params={"symbol": issuer, key: digest, "mode": "diagnostic"},
                                timeout=30000,
                            )
                            try:
                                valid = (
                                    draft.ok and draft.headers.get("x-export-mode") == "DIAGNOSTIC_DRAFT"
                                    and export_identity(kind, await draft.body(), digest, diagnostic=True)
                                )
                            except (BadZipFile, ValueError, OSError):
                                valid = False
                            exports.append({"issuer": issuer, "hash": digest, "format": f"{kind}-diagnostic",
                                            "http": draft.status, "result": "verified" if valid else "failed"})
                    else:
                        result.update(result="failed")
                    exports.append(result)

        async def inspect(issuer, digest, view, tab, attempt=1):
            async with lock:
                page = await context.new_page()
                errors, bad_http, responses = [], [], []
                page.on("pageerror", lambda error: errors.append(str(error)))
                def response_event(response):
                    path = urlsplit(response.url).path
                    if path.startswith("/api/"):
                        responses.append([path, response.status])
                        if response.status >= 500 or response.status in (401, 403, 404):
                            bad_http.append([path, response.status])
                page.on("response", response_event)
                key = f"{issuer}-{digest[:8]}-{view}" + (f"-{tab}" if tab else "")
                screenshot_key = key if attempt == 1 else key + "-retry"
                params = {"view": view, "issuer": issuer, "filing": digest}
                if tab:
                    params["peer_tab"] = tab
                result = {"issuer": issuer, "filing_sha256": digest, "screen": view, "tab": tab,
                          "attempt": attempt, "errors": errors, "unexpected_http": bad_http, "responses": responses, "subpanels": []}
                try:
                    response = await page.goto(BASE + "/pre-ipo/?" + urlencode(params), wait_until="domcontentloaded", timeout=20000)
                    result["http"] = response.status
                    assert response.ok
                    main = page.locator("main:visible").first
                    await main.wait_for(timeout=8000)
                    picker = page.locator("#dossier-filing-picker")
                    await picker.locator(f'option[value="{issuer}:{digest}"]').wait_for(state="attached", timeout=10000)
                    assert await picker.input_value() == f"{issuer}:{digest}"
                    heading = invit_screen_heading(view) if digest in invit_filings else None
                    if heading:
                        pane = main.get_by_role("region", name=heading, exact=True)
                        await pane.get_by_role("heading", name=heading, exact=True).wait_for(timeout=20000)
                        result["framework"] = "SEBI_INVIT"
                        if heading in {"InvIT executive summary", "InvIT valuation"}:
                            diagnostics = invit_records[digest]
                            await expect(pane.get_by_role("article")).to_have_count(len(diagnostics))
                            for diagnostic in diagnostics:
                                card = pane.get_by_role("heading", name=diagnostic["label"], exact=True).locator(
                                    "xpath=ancestor::article"
                                )
                                value = diagnostic["value"]
                                await expect(card).to_contain_text("Not calculated" if value is None else str(value))
                                if diagnostic["status"] == "NOT_CALCULATED":
                                    await expect(card).to_contain_text(diagnostic["explanation"])
                    elif view == "stress_workpapers":
                        # The pre-load view has its own buttons with different labels.
                        await main.get_by_role("button", name="1. Beneish M-Score", exact=True).wait_for(timeout=20000)
                    if view == "executive_summary_verdict" and digest not in invit_filings:
                        await page.get_by_role("button", name="Retail IPO Card", exact=True).click(timeout=7500)
                        table = main.locator("table").filter(has=page.get_by_text("CP01", exact=True))
                        await table.wait_for(timeout=20000)
                        expected_rows = checkpoint_rows[issuer, digest]
                        assert {row["checkpoint_id"] for row in expected_rows} == {f"CP{i:02d}" for i in range(1, 13)}
                        assert await table.locator("tbody tr").count() == len(expected_rows) == 12
                        ids = []
                        for checkpoint in expected_rows:
                            ident = checkpoint["checkpoint_id"]
                            cells = table.locator("tbody tr").filter(has=page.get_by_text(ident, exact=True)).locator("td")
                            assert await cells.count() == 7, ident
                            status = {"NOT_APPLICABLE": "Not applicable", "NOT_CALCULATED": "Pending evidence"}.get(
                                checkpoint["status"], checkpoint["status"]
                            )
                            assert (await cells.nth(5).inner_text()).strip() == status, ident
                            if checkpoint["observed_value"] is not None:
                                assert (await cells.nth(3).inner_text()).strip() == str(checkpoint["observed_value"]), ident
                            assert checkpoint["commentary"] and checkpoint["commentary"] in await cells.nth(6).inner_text(), ident
                            ids.append(ident)
                        result["checkpoints"] = ids
                        await table.scroll_into_view_if_needed()
                    result["headings"] = await main.locator("h1,h2,h3").all_inner_texts()
                    body = await main.inner_text()
                    assert body.strip()
                    result["visible_status_lines"] = sorted(set(line.strip() for line in body.splitlines() if PATTERN.search(line)))
                    image = OUT / "screens" / (screenshot_key + ".png")
                    await page.screenshot(path=image, animations="disabled", timeout=12000)
                    result["screenshot"] = image.name

                    selectors = []
                    for label in EXTRAS.get(view, []):
                        selectors.append((label, main.get_by_role("button", name=label, exact=False).first))
                    for node in await main.get_by_role("tab").all():
                        if await node.is_visible():
                            selectors.append(((await node.inner_text()).strip(), node))
                    if view in {"corporate_foundations", "financial_research", "peer_comps", "ipo_valuation_risk",
                                "stress_workpapers", "market_demand", "huber_studio", "supplementary_attributes"}:
                        existing = {label for label, _ in selectors}
                        pressed = main.locator("button[aria-pressed]:visible")
                        for node in await pressed.all():
                            label = (await node.inner_text()).strip()
                            if label and label not in existing:
                                selectors.append((label, main.get_by_role("button", name=label, exact=True).first))
                                existing.add(label)
                    for index, (label, control) in enumerate(selectors):
                        if not await control.is_visible():
                            continue
                        try:
                            await control.click(timeout=4000)
                            method = "pointer"
                        except Exception:
                            await control.press("Enter", timeout=4000)
                            method = "keyboard"
                        await page.wait_for_timeout(150)
                        screenshot = OUT / "screens" / f"{screenshot_key}-sub{index + 1}.png"
                        await page.screenshot(path=screenshot, animations="disabled", timeout=10000)
                        result["subpanels"].append({"label": label, "input": method, "screenshot": screenshot.name,
                            "headings": (await main.locator("h1,h2,h3").all_inner_texts())[:14]})
                    details = main.locator("details > summary:visible")
                    for index in range(min(await details.count(), 5)):
                        control = details.nth(index)
                        label = (await control.inner_text()).strip()
                        await control.click(timeout=3000)
                        expanded = await control.locator("..").get_attribute("open") is not None
                        if expanded:
                            result["subpanels"].append({"label": label, "expanded": expanded})
                except Exception as exc:
                    result["failure"] = f"{type(exc).__name__}: {str(exc)[:500]}"
                    try:
                        result["failure_visible_text"] = (await page.locator("main:visible").first.inner_text(timeout=1500))[:3000]
                        await page.screenshot(path=OUT / "screens" / f"{screenshot_key}-failure.png", timeout=6000)
                    except Exception as evidence_error:
                        result["failure_capture"] = type(evidence_error).__name__
                finally:
                    if errors or bad_http or result.get("failure"):
                        print("REVIEW", key, result.get("failure"), errors[:1], bad_http[:3], flush=True)
                    checked.append(result)
                    await page.close()
                if len(checked) % 25 == 0:
                    print(f"{len(checked)} screens checked against the integrated gateway", flush=True)

        async def bounded_filing_api(filing):
            async with lock:
                await filing_api(*filing)

        await asyncio.gather(*(bounded_filing_api(filing) for filing in FILINGS))
        print(f"Compared {len(probes)} filing API responses", flush=True)
        await asyncio.gather(*(inspect(issuer, digest, view, tab) for issuer, digest in FILINGS for view, tab in VIEWS))
        initial = checked.copy()
        for run in initial:
            if run.get("failure", "").startswith("TimeoutError:") and not run["errors"] and not run["unexpected_http"]:
                await inspect(run["issuer"], run["filing_sha256"], run["screen"], run["tab"], attempt=2)
        product = None
        if args.smoke and not args.issuer:
            try:
                with sqlite3.connect(args.valuation_db.resolve().as_uri() + "?mode=ro&immutable=1", uri=True) as db:
                    registry = db.execute(
                        "SELECT i.symbol, f.document_sha256 FROM registered_prospectus_filings f "
                        "JOIN issuers i ON i.issuer_id=f.issuer_id WHERE f.review_status='VERIFIED' "
                        "ORDER BY f.publication_date DESC, f.document_sha256"
                    ).fetchall()
                product = {"status": "passed", **await product_smoke(context, BASE, registry, OUT)}
            except Exception as error:
                product = {"status": "failed", "reason": str(error), "error_type": type(error).__name__}
        await context.request.post(BASE + "/api/auth/logout", data={"token": session})
        await browser.close()
    (OUT / "screen-review.json").write_text(json.dumps(checked, indent=2), encoding="utf-8")
    (OUT / "filing-api-parity.json").write_text(json.dumps(probes, indent=2), encoding="utf-8")
    (OUT / "scorecards.json").write_text(json.dumps(scorecards, indent=2), encoding="utf-8")
    (OUT / "invit-diagnostics.json").write_text(json.dumps(invit_diagnostics, indent=2), encoding="utf-8")
    (OUT / "filing-exports.json").write_text(json.dumps(exports, indent=2), encoding="utf-8")
    exclusions = [
        {"issuer": issuer, "filing_sha256": digest, "checkpoint": row["checkpoint_id"],
         "status": row["status"], "reason": row["commentary"], "source": row.get("source_locator"),
         "required_evidence": row.get("missing_requirements")}
        for (issuer, digest), rows in checkpoint_rows.items() for row in rows
        if row["status"] in ("NOT_CALCULATED", "NOT_APPLICABLE")
    ]
    (OUT / "checkpoint-exclusions.json").write_text(json.dumps(exclusions, indent=2), encoding="utf-8")
    comparisons = [x for x in probes if "equal" in x]
    api_failures = [x for x in probes if x["integrated"] != 200 or x.get("correct_filing") is False or x.get("equal") is False]
    effective = {(x["issuer"], x["filing_sha256"], x["screen"], x["tab"]): x for x in checked}.values()
    summary = {"mode": "smoke" if args.smoke else "full", "filings": len(FILINGS), "screens":len(effective), "screens_with_failures":sum(bool(x.get("failure") or x["errors"]) for x in effective),
        "isolated_rechecks": len(checked) - len(initial),
        "screen_http_findings": Counter(tuple(rt) for x in effective for rt in x["unexpected_http"]).most_common(),
        "subpanels":sum(len(x["subpanels"]) for x in effective), "scorecards_in_browser": sum(len(x.get("checkpoints", []))==12 for x in effective),
        "scored": sum(x["calculated_count"] for x in scorecards), "pending":sum(x["pending_count"] for x in scorecards),
               "invit_filings_verified": len(invit_diagnostics),
        "not_applicable":sum(x["not_applicable_count"] for x in scorecards),
        "api_failures": api_failures, "api_parity":sum(x["equal"] for x in comparisons), "api_comparisons":len(comparisons),
        "exports": dict(Counter(item["result"] for item in exports)), "product_smoke": product}
    print(json.dumps(summary, indent=2))
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return not (summary["screens_with_failures"] or summary["screen_http_findings"] or api_failures
                or summary["exports"].get("failed") or (product and product["status"] == "failed"))

def cli():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--version", type=Path, required=True)
    parser.add_argument("--yash-source", type=Path, required=True)
    parser.add_argument("--valuation-db", type=Path, required=True)
    parser.add_argument("--review-supplement", type=Path, help="Pinned supplement for verifying the signed-in calculation API")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--direct-api", help="Optional trusted local API for response comparison")
    parser.add_argument("--issuer", help="Limit to one issuer for a diagnostic rerun")
    parser.add_argument("--smoke", action="store_true", help="Replay core routes for two versions of one issuer")
    parser.add_argument("--view", action="append", help="Select diagnostic views, or add routes to the smoke replay")
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--verify-exports", action="store_true")
    args = parser.parse_args()
    location = urlsplit(args.url)
    if location.scheme != "https" and (location.scheme != "http" or location.hostname not in ("localhost", "127.0.0.1", "::1")):
        parser.error("Use HTTPS outside loopback")
    if args.workers < 1:
        parser.error("--workers must be positive")
    if not all(os.environ.get(key) for key in ("PROFSUR_VERIFY_USERNAME", "PROFSUR_VERIFY_PASSWORD")):
        parser.error("Supply credentials using PROFSUR_VERIFY_USERNAME and PROFSUR_VERIFY_PASSWORD")
    try:
        passed = asyncio.run(main(args))
    except Exception as error:
        args.output.mkdir(parents=True, exist_ok=True)
        result = {"status": "failed", "error_type": type(error).__name__}
        if isinstance(error, AssertionError) and error.args:
            result["check"] = str(error.args[0])
        (args.output / "gate-failure.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        raise
    raise SystemExit(0 if passed else 1)


if __name__ == "__main__":
    cli()
