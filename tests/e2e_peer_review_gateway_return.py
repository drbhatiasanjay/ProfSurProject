"""Check the packaged gateway against a disposable peer-review filing and login fixture."""

import argparse
import json
import re
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

from playwright.sync_api import expect, sync_playwright


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin")
    parser.add_argument("fixture", type=Path)
    args = parser.parse_args()
    origin = args.origin.rstrip("/")
    if not re.fullmatch(r"http://127\.0\.0\.1:[0-9]+", origin):
        parser.error("Use a disposable loopback package.")
    filing = json.loads((args.fixture / "valuation-v2/fixture.json").read_text(encoding="utf-8"))
    accounts = json.loads((args.fixture / "auth/accounts.json").read_text(encoding="utf-8"))
    cutoff = "2025-02-05"
    query = urlencode({
        "vault": "provenance_ledger", "review": "peer", "issuer": filing["issuer"],
        "filing": filing["filing"], "decision_date": cutoff,
    })
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge")
        try:
            page = browser.new_page()
            page.goto(f"{origin}/pre-ipo/?{query}")
            page.get_by_placeholder("e.g. drbhatia, skumar").fill("fixture-admin")
            page.locator('input[type="password"]').fill(accounts["admin"])
            page.get_by_role("button", name=re.compile("Sign In to Platform")).click()
            page.wait_for_url(re.compile(r"/pre-ipo/\?"))
            selection = parse_qs(urlsplit(page.url).query)
            assert selection["issuer"] == [filing["issuer"]]
            assert selection["filing"] == [filing["filing"]]
            assert selection["decision_date"] == [cutoff]

            page.evaluate("""() => {
                localStorage.removeItem('profsur_auth_user');
                localStorage.removeItem('profsur_session_token');
            }""")
            page.get_by_role("link", name="Back to ProfSur").click()
            page.wait_for_url(re.compile(r"workspace=gateway$"))
            expect(page.get_by_text("Select Operational Workspace")).to_be_visible()
            page.screenshot(path=args.fixture / "06-gateway-session-restored.png")
        finally:
            browser.close()


if __name__ == "__main__":
    main()
