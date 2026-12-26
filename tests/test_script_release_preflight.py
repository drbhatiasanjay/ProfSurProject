from io import BytesIO
import json
import sqlite3
from zipfile import ZipFile

import pytest

from scripts.deploy_unified_gcp import stage_bundle, stage_review_evidence, sync_yash_to_candidate
from scripts.unified_release_checks import database_identity, file_sha256
from scripts.verify_integrated_filings import export_identity, export_refusal, invit_screen_heading


@pytest.mark.parametrize("kind", ["excel", "pdf", "pptx"])
def test_export_integrity_refusal_requires_diagnostic_recheck(kind):
    detail = {
        "code": "EXPORT_INTEGRITY_BLOCKED",
        "status": "NOT_CALCULATED",
        "export_mode": "STATUTORY",
        "message": "Missing verified offer inputs.",
        "blockers": [{"gate": "gate2OfferSplit", "reason": "MISSING_OFFER_OPERAND"}],
    }
    assert export_refusal(kind, {"detail": detail}) == (detail["message"], True)
    assert export_refusal(kind, {"detail": {**detail, "blockers": []}}) == (None, False)


@pytest.mark.parametrize(
    ("view", "heading"),
    [
        ("stress_workpapers", "InvIT executive summary"),
        ("executive_summary_verdict", "InvIT executive summary"),
        ("corporate_foundations", "InvIT filing foundations"),
        ("peer_comps", "InvIT peer comparison"),
        ("ipo_valuation_risk", "InvIT valuation"),
        ("pdf_evidence", None),
        ("excel_model_studio", None),
    ],
)
def test_invit_route_uses_the_registered_framework_panel(view, heading):
    assert invit_screen_heading(view) == heading


def test_yash_sync_keeps_reviewed_frontend_and_models(tmp_path):
    source, candidate = tmp_path / "source", tmp_path / "candidate"
    ticker = source / "frontend/src/components/HeaderTicker.tsx"
    ticker.parent.mkdir(parents=True)
    ticker.write_text("const getWorkspaceUrl = () => '/?workspace=gateway';", encoding="utf-8")
    for name in ("package.json", "package-lock.json", "vite.config.ts", "tsconfig.json", "index.html"):
        (source / "frontend" / name).touch()
    (source / "models").mkdir()
    (source / "models/owned.py").touch()
    (source / "scripts").mkdir()
    (source / "scripts/preipo_reporting.py").write_text("REPORT_VERSION = 1", encoding="utf-8")
    (source / "scripts/ic_memo_pack.py").touch()
    (source / "api").mkdir()
    (source / "api/jarvis.py").touch()
    sync_yash_to_candidate(source, candidate)
    assert (candidate / ticker.relative_to(source)).read_bytes() == ticker.read_bytes()
    assert [path.name for path in (candidate / "models").iterdir()] == ["owned.py"]
    assert (candidate / "scripts/preipo_reporting.py").read_bytes() == (
        source / "scripts/preipo_reporting.py"
    ).read_bytes()


def test_staging_separates_reviewed_databases_from_application_layers(tmp_path):
    stage, profsur, yash = [tmp_path / name for name in ("stage", "profsur", "yash")]
    for app, frontend in ((profsur, "frontend-react"), (yash, "frontend")):
        dist = app / frontend / "dist"
        dist.mkdir(parents=True)
        (dist / "index.html").write_text("built", encoding="utf-8")
    cmie = profsur / "capital_structure.db"
    valuation = tmp_path / "valuation.db"
    cmie.write_bytes(b"approved CMIE")
    valuation.write_bytes(b"approved valuation")
    (yash / "data").mkdir()
    (yash / "data/test_sample.db").touch()
    (yash / "scripts").mkdir()
    (yash / "scripts/preipo_reporting.py").touch()
    (yash / "scripts/ic_memo_pack.py").touch()
    (yash / "api").mkdir()
    (yash / "api/jarvis.py").touch()
    stage_bundle(stage, profsur, yash, valuation, fast_mode=False)
    assert (stage / "databases/capital_structure.db").read_bytes() == cmie.read_bytes()
    assert (stage / "databases/valuation.db").read_bytes() == valuation.read_bytes()
    assert not list((stage / "yash224_app").rglob("*.db"))
    assert not list((stage / "profsur_app").rglob("*.db"))
    assert (stage / "yash224_app/scripts/preipo_reporting.py").is_file()


def test_review_evidence_pins_bytes_to_snapshot_and_each_other(tmp_path):
    snapshot = "a" * 64
    supplement, provenance = tmp_path / "supplement.json", tmp_path / "provenance.json"
    supplement.write_text(json.dumps({"snapshot_sha256": snapshot, "rows": []}), encoding="utf-8")
    digest = file_sha256(supplement)
    provenance.write_text(json.dumps({
        "snapshot_sha256": snapshot, "supplement_sha256": digest, "decisions": [],
    }), encoding="utf-8")
    stage = tmp_path / "stage"
    stage.mkdir()
    with pytest.raises(ValueError, match="another valuation snapshot"):
        stage_review_evidence(stage, supplement, provenance, digest, file_sha256(provenance), "0" * 64)
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        stage_review_evidence(stage, supplement, provenance, "0" * 64, file_sha256(provenance), snapshot)
    assert stage_review_evidence(stage, supplement, provenance, digest, file_sha256(provenance), snapshot) == {
        "supplement_sha256": digest, "provenance_sha256": file_sha256(provenance),
    }
    assert (stage / "reviewed-evidence/supplement.json").read_bytes() == supplement.read_bytes()
    assert (stage / "reviewed-evidence/provenance.json").read_bytes() == provenance.read_bytes()


def test_database_preflight_reports_orphaned_rows(tmp_path):
    path = tmp_path / "snapshot.db"
    with sqlite3.connect(path) as db:
        db.executescript(
            "create table users(id integer primary key);"
            "create table challenges(user_id integer references users(id));"
            "insert into challenges values (1);"
        )
    with pytest.raises(ValueError, match="foreign-key violation in challenges referencing users"):
        database_identity(path, file_sha256(path))


def test_diagnostic_export_contract_requires_watermark_and_the_selected_hash():
    digest = "e" * 64
    book = BytesIO()
    with ZipFile(book, "w") as archive:
        archive.writestr("xl/worksheets/sheet1.xml", f"<f>SHEET()</f>{digest} DIAGNOSTIC DRAFT EXPORT")
    assert export_identity("excel", book.getvalue(), digest, diagnostic=True)
    assert not export_identity("excel", book.getvalue(), digest)
    assert not export_identity("excel", book.getvalue(), "a" * 64, diagnostic=True)
    refusal = {"detail": {"code": "EXPORT_EVIDENCE_UNAVAILABLE", "message": "Awaiting evidence",
                          "evidence_status": "HISTORICAL_PEER_DATA_UNAVAILABLE"}}
    assert export_refusal("excel", refusal) == ("Awaiting evidence", True)
    assert export_refusal("pdf", refusal) == ("Awaiting evidence", False)


def test_integrity_refusal_allows_diagnostics_for_supported_formats():
    detail = {"code": "EXPORT_INTEGRITY_BLOCKED", "export_mode": "STATUTORY",
              "message": "Insufficient evidence", "blockers": [{"gate": "PROVENANCE"}]}
    for kind in ("pdf", "pptx", "excel"):
        assert export_refusal(kind, {"detail": detail}) == ("Insufficient evidence", True)
    assert export_refusal("pdf", {"detail": {**detail, "blockers": []}}) == (None, False)
    assert export_refusal("pptx", {"detail": {**detail, "code": "UNEXPECTED"}}) == (None, False)
