"""Verify real browser sign-in and both gateway workspaces for every release account."""

from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path
from urllib.parse import urlencode, urlsplit

from playwright.sync_api import expect, sync_playwright

ACCOUNTS = {
    "drbhatia": "admin",
    "profsurkumar": "researcher",
    "skumar": "researcher",
    "sbhatia": "viewer",
    "guest": "viewer",
}
DOCUMENTS = "/api/pre-ipo/offline/documents"


def same_origin(url: str, base: str) -> bool:
    return urlsplit(url)[:2] == urlsplit(base)[:2]


def verify(base: str, output: Path, passwords: dict[str, str], replica: str | None,
           account: str | None = None) -> bool:
    output.mkdir(parents=True, exist_ok=True)
    evidence = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for username, role in ACCOUNTS.items():
            if account is not None and username != account:
                continue
            result = {"account": username, "expected_role": role, "status": "failed"}
            stage = "signed_out"
            session = None
            context = browser.new_context()
            try:
                page = context.new_page()
                page.set_default_timeout(10_000)
                assert context.request.get(base + DOCUMENTS, timeout=10_000).status == 401
                stage = "sign_in_page"
                response = page.goto(base + "/?workspace=gateway", wait_until="domcontentloaded", timeout=15_000)
                assert response and response.ok and same_origin(page.url, base)
                stage = "sign_in"
                form = page.locator("form").filter(has=page.locator("input[type='password']"))
                form.locator("input[type='text']").fill(username)
                form.locator("input[type='password']").fill(passwords[username])
                with page.expect_response(lambda r: urlsplit(r.url).path == "/api/auth/login") as login:
                    form.get_by_role("button", name="Sign In to Platform", exact=False).click()
                result["sign_in_http"] = login.value.status
                assert login.value.ok and same_origin(login.value.url, base)
                signed_in = login.value.json()
                session = signed_in["token"]
                result["actual_role"] = signed_in["user"]["role"]
                assert signed_in["user"]["username"] == username and result["actual_role"] == role
                stage = "gateway_cookie"
                gateway_cookie = next(cookie for cookie in context.cookies() if cookie["name"] == "profsur_gateway_session")
                assert gateway_cookie["httpOnly"] and gateway_cookie["sameSite"] == "Strict"
                assert urlsplit(base).scheme != "https" or gateway_cookie["secure"]
                response = page.request.get(base + DOCUMENTS, timeout=10_000)
                result["protected_documents_http"] = response.status
                assert response.ok and response.json()["count"] > 0
                stage = "gateway"
                cmie = page.get_by_role("button", name="Launch CMIE Public Universe")
                expect(cmie).to_be_visible()
                page.screenshot(path=output / f"{username}-gateway.png")
                stage = "profsur"
                with page.expect_response(lambda r: urlsplit(r.url).path == "/api/cmie/dashboard-charts") as dashboard:
                    cmie.click()
                result["profsur_http"] = dashboard.value.status
                assert dashboard.value.ok and same_origin(dashboard.value.url, base)
                assert dashboard.value.json().get("fig51_stage_profile")
                expect(page.get_by_text("Loading Executive Health Dashboard analytics", exact=False)).to_be_hidden()
                page.screenshot(path=output / f"{username}-profsur.png")
                page.get_by_role("button", name="Workspaces", exact=True).click()
                stage = "preipo"
                launcher = page.get_by_role("link", name="Launch Pre-IPO Terminal")
                if launcher.get_attribute("target") == "_blank":
                    with page.expect_popup() as launched:
                        launcher.click()
                    terminal = launched.value
                else:
                    launcher.click()
                    terminal = page
                terminal.wait_for_url(lambda url: same_origin(url, base) and urlsplit(url).path.startswith("/pre-ipo/"))
                expect(terminal.get_by_text("Peer, Sector & Competitor Studio", exact=False).first).to_be_visible()
                result["preipo_http"] = terminal.request.get(base + DOCUMENTS, timeout=10_000).status
                assert result["preipo_http"] == 200
                stage = "verified_filing"
                picker = terminal.locator("#dossier-filing-picker")
                terminal.wait_for_function(
                    """selector => [...document.querySelectorAll(selector)]
                        .some(option => /^[A-Za-z0-9_-]+:[a-f0-9]{64}$/.test(option.value))""",
                    arg="#dossier-filing-picker option",
                )
                options = picker.locator("option").evaluate_all("options => options.map(option => option.value)")
                filing = next(value for value in options if re.fullmatch(r"[A-Za-z0-9_-]+:[a-f0-9]{64}", value))
                issuer, digest = filing.split(":", 1)
                picker.select_option(filing)
                expect(picker).to_have_value(filing)
                query = urlencode({"document_sha256": digest})
                workpaper = context.request.get(
                    f"{base}/api/v1/pre-ipo/{issuer}/filing-workpapers?{query}", timeout=15_000
                )
                result["filing_workpapers_http"] = workpaper.status
                assert workpaper.ok and workpaper.json().get("document_sha256") == digest
                terminal.screenshot(path=output / f"{username}-preipo.png")
                stage = "back_to_gateway"
                terminal.get_by_role("link", name="Workspaces", exact=True).click()
                expect(terminal.get_by_role("link", name="Launch Pre-IPO Terminal")).to_be_visible()
                stage = "return_to_profsur"
                cmie = terminal.get_by_role("button", name="Launch CMIE Public Universe")
                expect(cmie).to_be_enabled()
                cmie.click()
                expect(cmie).to_be_hidden()
                expect(terminal.get_by_text("Annual company financial bridges", exact=True)).to_be_visible()
                expect(terminal.get_by_text("Loading Executive Health Dashboard analytics", exact=False)).to_be_hidden()
                terminal.screenshot(path=output / f"{username}-returned-profsur.png")
                if replica:
                    stage = "cross_instance_session"
                    result["replica_documents_http"] = context.request.get(replica + DOCUMENTS, timeout=10_000).status
                    assert result["replica_documents_http"] == 200
                stage = "logout"
                logout_base = replica if replica else base
                assert context.request.post(logout_base + "/api/auth/logout", data={"token": session}, timeout=10_000).ok
                session = None
                stale_session = playwright.request.new_context()
                try:
                    stale_cookie = {"Cookie": f"profsur_gateway_session={gateway_cookie['value']}"}
                    checked_instances = (base, replica) if replica else (base,)
                    for url in checked_instances:
                        assert stale_session.get(url + DOCUMENTS, headers=stale_cookie, timeout=10_000).status == 401
                finally:
                    stale_session.dispose()
                result["status"] = "passed"
            except Exception as error:
                result.update(failed_stage=stage, error_type=type(error).__name__)
            finally:
                try:
                    if session:
                        context.request.post(base + "/api/auth/logout", data={"token": session}, timeout=10_000)
                except Exception as error:
                    result["cleanup_error_type"] = type(error).__name__
                finally:
                    context.close()
            evidence.append(result)
        browser.close()
    (output / "role-access.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    for result in evidence:
        print(json.dumps(result))
    return all(result["status"] == "passed" for result in evidence)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--replica-url", help="Second loopback instance on a different port")
    parser.add_argument("--account", choices=ACCOUNTS, help="Verify only this account for a smoke check")
    args = parser.parse_args()
    url = urlsplit(args.url)
    if url.scheme != "https" and (url.scheme != "http" or url.hostname not in {"127.0.0.1", "localhost", "::1"}):
        parser.error("Use HTTPS outside loopback")
    if args.replica_url:
        replica = urlsplit(args.replica_url)
        if (url.hostname not in {"127.0.0.1", "localhost", "::1"} or replica.hostname != url.hostname
                or replica.scheme != url.scheme or replica.port == url.port):
            parser.error("The replica must be on the same loopback host and a different port")
    password = os.environ.get("PROFSUR_ROLE_TEST_PASSWORD")
    secrets = os.environ.get("PROFSUR_ROLE_TEST_PASSWORDS")
    passwords = json.loads(secrets) if secrets else dict.fromkeys(ACCOUNTS, password)
    if not isinstance(passwords, dict) or not all(isinstance(passwords.get(user), str) and passwords[user] for user in ACCOUNTS):
        parser.error("Supply test credentials through the environment")
    replica_url = args.replica_url.rstrip("/") if args.replica_url else None
    raise SystemExit(0 if verify(args.url.rstrip("/"), args.output, passwords, replica_url, args.account) else 1)


if __name__ == "__main__":
    main()
