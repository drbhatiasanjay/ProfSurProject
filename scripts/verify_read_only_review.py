"""Verify the signed-in diagnostic-only gateway against its pinned filing registry."""

import argparse
import hashlib
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path

import requests


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def blocked(session, base, method, path, **options):
    response = session.request(method, base + path, timeout=15, allow_redirects=False, **options)
    if response.status_code != 403 or response.json().get("code") != "REVIEW_ONLY_ACTION_BLOCKED":
        raise RuntimeError(f"Read-only gateway did not explicitly refuse {method} {path}")
    if "Content-Disposition" in response.headers:
        raise RuntimeError(f"Blocked route returned an attachment: {path}")


def verify(base, directory, version, credentials):
    if requests.get(base + "/api/version", timeout=15).json() != version:
        raise RuntimeError("Gateway version differs from the pinned release")
    if requests.get(base + "/api/v1/pre-ipo/registered-filing-issuers", timeout=15).status_code != 401:
        raise RuntimeError("Anonymous filing access was not refused")

    results = []
    for username, role in (("sbhatia", "viewer"), ("drbhatia", "admin")):
        with requests.Session() as session:
            response = session.post(
                base + "/api/auth/login",
                json={"username": username, "password": credentials[username]},
                timeout=20,
            )
            response.raise_for_status()
            auth = response.json()
            try:
                if auth["user"]["role"] != role or "profsur_gateway_session" not in session.cookies:
                    raise RuntimeError(f"Expected a signed-in {role} gateway session")
                filings = []
                for issuer, issuer_id, sha, framework, cutoff in directory:
                    query = {"document_sha256": sha}
                    root = f"/api/v1/pre-ipo/{issuer}"
                    if framework == "CORPORATE_IND_AS":
                        ledger = session.get(base + root + "/financial-observations", timeout=20)
                        ledger.raise_for_status()
                        body = ledger.json()
                        if body["issuer_symbol"] != issuer or not any(
                            item["document_sha256"] == sha for item in body["documents"]
                        ):
                            raise RuntimeError(f"Ledger did not resolve filing {sha}")
                    source = session.get(base + root + "/verified-filing-pdf", params={**query, "issuer_id": issuer_id},
                                         headers={"Range": "bytes=0-15"}, timeout=25, stream=True)
                    with source:
                        source.raise_for_status()
                        if not source.raw.read(5).startswith(b"%PDF-"):
                            raise RuntimeError(f"PDF source did not resolve for {sha}")
                    args = {**query, "symbol": issuer, "decision_date": cutoff}
                    preview = session.get(base + "/api/v1/export/idf", params={**args, "mode": "diagnostic"}, timeout=30)
                    preview.raise_for_status()
                    body = preview.json()["investment_decision_file"]
                    if (preview.headers.get("X-Export-Mode"), body["document_sha256"], body["issuer"]) != (
                        "DIAGNOSTIC_DRAFT", sha, issuer,
                    ):
                        raise RuntimeError(f"Wrong diagnostic payload for {sha}")
                    blocked(session, base, "GET", "/api/v1/export/idf", params={**args, "mode": "statutory"})
                    blocked(session, base, "GET", "/api/v1/export/idf", params=args)
                    filings.append(sha)
                for method, path in (
                    ("POST", "/api/pre-ipo/offline/upload"),
                    ("POST", "/api/v1/pre-ipo/REVIEW_TEST_UNKNOWN/peers/refresh-hybrid"),
                    ("POST", "/api/v1/pre-ipo/REVIEW_TEST_UNKNOWN/evidence/review"),
                    ("POST", "/api/v1/export/pdf"),
                    ("GET", "/api/v1/export/excel"),
                ):
                    blocked(session, base, method, path)
                results.append({"role": role, "diagnostic_filings": filings, "statutory_and_mutations_blocked": True})
            finally:
                session.post(base + "/api/auth/logout", json={"token": auth["token"]}, timeout=20).raise_for_status()
    return {"status": "READ_ONLY_REVIEW_VERIFIED", "url": base, "roles": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--version", required=True, type=Path)
    parser.add_argument("--valuation-db", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    version = json.loads(args.version.read_text(encoding="utf-8"))
    expected = version["bundle"]["release_inputs"]["databases"]["valuation"]["sha256"]
    if digest(args.valuation_db) != expected:
        raise ValueError("Valuation snapshot differs from the release")
    with closing(sqlite3.connect(args.valuation_db.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        directory = db.execute(
            "SELECT i.symbol,i.issuer_id,r.document_sha256,r.filing_framework,r.publication_date "
            "FROM registered_prospectus_filings r JOIN issuers i USING(issuer_id) "
            "WHERE r.review_status='VERIFIED' ORDER BY 1,2"
        ).fetchall()
    if not directory or any(not row[4] for row in directory):
        raise ValueError("Expected a verified filing inventory with exact publication dates")
    credentials = json.loads(os.environ["PROFSUR_ROLE_TEST_PASSWORDS"])
    proof = verify(args.url.rstrip("/"), directory, version, credentials)
    if digest(args.valuation_db) != expected:
        raise RuntimeError("Read-only verification modified the valuation snapshot")
    args.output.write_text(json.dumps(proof, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
