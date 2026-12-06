import os
import sqlite3
import tempfile

from models.pre_ipo_nse_enrichment import (
    NSEObservation,
    get_stored_observation,
    ingest_verified_bhavcopy_record,
    init_observation_table,
    purge_untraced_bhavcopy_observations,
    save_observation,
    seed_verified_baseline_observations,
)


def test_no_import_time_bhavcopy_seeding():
    with tempfile.TemporaryDirectory() as td:
        dbp = os.path.join(td, "val.db")
        init_observation_table(db_path=dbp)
        seed_verified_baseline_observations()
        con = sqlite3.connect(dbp)
        count = con.execute("SELECT COUNT(*) FROM nse_market_observations").fetchone()[0]
        con.close()
        assert count == 0


def test_untraced_bhavcopy_rejected_and_traced_accepted():
    with tempfile.TemporaryDirectory() as td:
        dbp = os.path.join(td, "val.db")
        init_observation_table(db_path=dbp)

        bad_obs = NSEObservation(
            symbol_or_index="VBL",
            instrument_type="EQUITY_PEER",
            last_price=432.80,
            change=3.45,
            percent_change=0.80,
            pe_ratio=62.40,
            high52=520.00,
            low52=345.00,
            trading_date="2026-11-26",
            observation_time=None,
            last_checked_utc="2026-12-06T00:00:00+00:00",
            source="NSE_CM_BHAVCOPY",
            quote_status="LAST_VERIFIED_CLOSE",
        )
        try:
            save_observation(bad_obs, db_path=dbp)
            raise AssertionError("Expected ValueError for untraced NSE_CM_BHAVCOPY")
        except ValueError:
            pass

        csv_path = os.path.join(td, "BhavCopy_NSE_CM_20261126.csv")
        with open(csv_path, "w", encoding="utf-8") as f:
            f.write("TckrSymb,ClsPric\nVBL,432.80\n")

        traced = ingest_verified_bhavcopy_record(
            symbol_or_index="VBL",
            instrument_type="EQUITY_PEER",
            last_price=432.80,
            trading_date="2026-11-26",
            exchange_file_path=csv_path,
            db_path=dbp,
        )
        assert traced.source_file_name == "BhavCopy_NSE_CM_20261126.csv"
        assert traced.source_file_sha256 and len(traced.source_file_sha256) == 64

        loaded = get_stored_observation("VBL", db_path=dbp)
        assert loaded is not None
        assert loaded.source_file_sha256 == traced.source_file_sha256

        # Legacy untraced row inserted directly via SQL is filtered out and purged
        con = sqlite3.connect(dbp)
        con.execute(
            """
            INSERT INTO nse_market_observations (
                symbol_or_index, instrument_type, last_price, change, percent_change,
                pe_ratio, high52, low52, trading_date, observation_time,
                last_checked_utc, source, quote_status
            ) VALUES ('DABUR', 'EQUITY_PEER', 512.40, NULL, NULL, NULL, NULL, NULL,
                      '2026-11-26', NULL, '2026-12-06T00:00:00Z', 'NSE_CM_BHAVCOPY', 'LAST_VERIFIED_CLOSE')
            """
        )
        con.commit()
        con.close()

        assert get_stored_observation("DABUR", db_path=dbp) is None
        purged = purge_untraced_bhavcopy_observations(db_path=dbp)
        assert purged == 1
        assert get_stored_observation("VBL", db_path=dbp) is not None
