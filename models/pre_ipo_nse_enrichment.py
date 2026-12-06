# -*- coding: utf-8 -*-
"""
ProfSur Pre-IPO Intelligence Platform — On-Demand NSE Market Enrichment Engine
Module: models/pre_ipo_nse_enrichment.py

Coordinates on-demand market data enrichment for peer comps and sector benchmarks:
1. Strict separation of authoritative prospectus filing figures from exchange observations.
2. Unlisted issuer handling: "Issuer share price unavailable before listing".
3. Listed peers & sector benchmark price discovery via NSE client / bhavcopy snapshots.
4. Independent tracking of observation timestamp vs trading date vs last-checked UTC time.
5. Durable SQLite persistence in data/valuation.db with fail-safe in-memory cache.
6. Partial failure retention: never overwrites verified data with empty fallbacks.
"""

from __future__ import annotations

import hashlib
import logging
import os
import sqlite3
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from models.pre_ipo_nse_client import NSELiveClient, PeerMarketQuote

logger = logging.getLogger(__name__)

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "valuation.db")


@dataclass
class NSEObservation:
    symbol_or_index: str
    instrument_type: str  # 'EQUITY_PEER', 'SECTOR_INDEX', 'BROAD_INDEX'
    last_price: Optional[float]
    change: Optional[float]
    percent_change: Optional[float]
    pe_ratio: Optional[float]
    high52: Optional[float]
    low52: Optional[float]
    trading_date: Optional[str]  # e.g. "2026-11-27"
    observation_time: Optional[str]  # e.g. "15:30:00 IST" or exchange timestamp
    last_checked_utc: str  # e.g. "2026-11-27T12:45:00Z"
    source: str  # e.g. 'NSE_LIVE', 'NSE_CM_BHAVCOPY', 'NSE_ALL_INDICES', 'NONE'
    quote_status: str  # 'DELAYED_QUOTE', 'LAST_VERIFIED_CLOSE', 'UNAVAILABLE', 'REFRESHING'
    source_file_name: Optional[str] = None
    source_file_sha256: Optional[str] = None
    exchange_trading_date: Optional[str] = None


# In-memory durable cache (populated strictly by verified live quotes or traced Bhavcopy files)
_MEMORY_OBSERVATION_CACHE: Dict[str, NSEObservation] = {}


def init_observation_table(db_path: str = DB_PATH) -> None:
    """Initializes the nse_market_observations table in valuation.db if not existing."""
    try:
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        conn = sqlite3.connect(db_path, timeout=10.0)
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS nse_market_observations (
                    symbol_or_index TEXT PRIMARY KEY,
                    instrument_type TEXT NOT NULL,
                    last_price REAL,
                    change REAL,
                    percent_change REAL,
                    pe_ratio REAL,
                    high52 REAL,
                    low52 REAL,
                    trading_date TEXT,
                    observation_time TEXT,
                    last_checked_utc TEXT NOT NULL,
                    source TEXT NOT NULL,
                    quote_status TEXT NOT NULL,
                    source_file_name TEXT,
                    source_file_sha256 TEXT,
                    exchange_trading_date TEXT
                )
                """
            )
            existing_cols = {
                row[1] for row in cursor.execute("PRAGMA table_info(nse_market_observations)").fetchall()
            }
            for col_name in ("source_file_name", "source_file_sha256", "exchange_trading_date"):
                if col_name not in existing_cols:
                    cursor.execute(f"ALTER TABLE nse_market_observations ADD COLUMN {col_name} TEXT")
            conn.commit()
        finally:
            conn.close()
    except Exception as e:
        logger.warning("Could not initialize nse_market_observations table: %s", e)


def _has_verified_exchange_provenance(obs: NSEObservation) -> bool:
    """Rejects Bhavcopy claims that lack a verifiable exchange archive SHA-256 and date."""
    if obs.source == "NSE_CM_BHAVCOPY":
        return bool(obs.source_file_sha256 and obs.source_file_name and obs.exchange_trading_date)
    return obs.source != "NONE"


def get_stored_observation(symbol_or_index: str, db_path: str = DB_PATH) -> Optional[NSEObservation]:
    """Retrieves the most recent verified observation from memory cache or SQLite."""
    sym_clean = symbol_or_index.strip().upper()
    if sym_clean in _MEMORY_OBSERVATION_CACHE:
        cached = _MEMORY_OBSERVATION_CACHE[sym_clean]
        if _has_verified_exchange_provenance(cached):
            return cached
        _MEMORY_OBSERVATION_CACHE.pop(sym_clean, None)

    if not os.path.exists(db_path):
        return None

    try:
        conn = sqlite3.connect(db_path, timeout=5.0)
        try:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            existing_cols = {
                row[1] for row in cursor.execute("PRAGMA table_info(nse_market_observations)").fetchall()
            }
            if not existing_cols:
                return None
            trace_cols = (
                "source_file_name, source_file_sha256, exchange_trading_date"
                if {"source_file_name", "source_file_sha256", "exchange_trading_date"}.issubset(existing_cols)
                else "NULL AS source_file_name, NULL AS source_file_sha256, NULL AS exchange_trading_date"
            )
            cursor.execute(
                f"""
                SELECT symbol_or_index, instrument_type, last_price, change, percent_change,
                       pe_ratio, high52, low52, trading_date, observation_time,
                       last_checked_utc, source, quote_status, {trace_cols}
                FROM nse_market_observations
                WHERE symbol_or_index = ?
                """,
                (sym_clean,),
            )
            row = cursor.fetchone()
            if row:
                obs = NSEObservation(
                    symbol_or_index=row["symbol_or_index"],
                    instrument_type=row["instrument_type"],
                    last_price=row["last_price"],
                    change=row["change"],
                    percent_change=row["percent_change"],
                    pe_ratio=row["pe_ratio"],
                    high52=row["high52"],
                    low52=row["low52"],
                    trading_date=row["trading_date"],
                    observation_time=row["observation_time"],
                    last_checked_utc=row["last_checked_utc"],
                    source=row["source"],
                    quote_status=row["quote_status"],
                    source_file_name=row["source_file_name"],
                    source_file_sha256=row["source_file_sha256"],
                    exchange_trading_date=row["exchange_trading_date"],
                )
                if not _has_verified_exchange_provenance(obs):
                    logger.warning("Ignoring unverified NSE observation %s lacking exchange trace.", sym_clean)
                    return None
                _MEMORY_OBSERVATION_CACHE[sym_clean] = obs
                return obs
        finally:
            conn.close()
    except Exception as e:
        logger.warning("Error reading observation for %s: %s", sym_clean, e)

    return None


def save_observation(obs: NSEObservation, db_path: str = DB_PATH) -> None:
    """Saves verified observation to memory cache and SQLite (fails closed on untraced Bhavcopy)."""
    if not _has_verified_exchange_provenance(obs):
        raise ValueError(
            f"Refusing to persist {obs.symbol_or_index} under source={obs.source} without exchange file trace."
        )
    init_observation_table(db_path=db_path)
    _MEMORY_OBSERVATION_CACHE[obs.symbol_or_index] = obs
    try:
        conn = sqlite3.connect(db_path, timeout=5.0)
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO nse_market_observations (
                    symbol_or_index, instrument_type, last_price, change, percent_change,
                    pe_ratio, high52, low52, trading_date, observation_time,
                    last_checked_utc, source, quote_status,
                    source_file_name, source_file_sha256, exchange_trading_date
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(symbol_or_index) DO UPDATE SET
                    last_price=excluded.last_price,
                    change=excluded.change,
                    percent_change=excluded.percent_change,
                    pe_ratio=excluded.pe_ratio,
                    high52=excluded.high52,
                    low52=excluded.low52,
                    trading_date=excluded.trading_date,
                    observation_time=excluded.observation_time,
                    last_checked_utc=excluded.last_checked_utc,
                    source=excluded.source,
                    quote_status=excluded.quote_status,
                    source_file_name=excluded.source_file_name,
                    source_file_sha256=excluded.source_file_sha256,
                    exchange_trading_date=excluded.exchange_trading_date
                """,
                (
                    obs.symbol_or_index,
                    obs.instrument_type,
                    obs.last_price,
                    obs.change,
                    obs.percent_change,
                    obs.pe_ratio,
                    obs.high52,
                    obs.low52,
                    obs.trading_date,
                    obs.observation_time,
                    obs.last_checked_utc,
                    obs.source,
                    obs.quote_status,
                    obs.source_file_name,
                    obs.source_file_sha256,
                    obs.exchange_trading_date,
                ),
            )
            conn.commit()
        finally:
            conn.close()
    except Exception as e:
        logger.warning("Error saving observation for %s: %s", obs.symbol_or_index, e)


def purge_untraced_bhavcopy_observations(db_path: str = DB_PATH) -> int:
    """Deletes any NSE_CM_BHAVCOPY row lacking an actual exchange file SHA-256 & trading date."""
    _MEMORY_OBSERVATION_CACHE.clear()
    if not os.path.exists(db_path):
        return 0
    conn = sqlite3.connect(db_path, timeout=5.0)
    try:
        cols = {
            row[1] for row in conn.execute("PRAGMA table_info(nse_market_observations)").fetchall()
        }
        if not cols:
            return 0
        if {"source_file_sha256", "source_file_name", "exchange_trading_date"}.issubset(cols):
            cur = conn.execute(
                """
                DELETE FROM nse_market_observations
                WHERE source = 'NSE_CM_BHAVCOPY'
                  AND (
                    source_file_sha256 IS NULL OR TRIM(source_file_sha256) = ''
                    OR source_file_name IS NULL OR TRIM(source_file_name) = ''
                    OR exchange_trading_date IS NULL OR TRIM(exchange_trading_date) = ''
                  )
                """
            )
        else:
            cur = conn.execute("DELETE FROM nse_market_observations WHERE source = 'NSE_CM_BHAVCOPY'")
        conn.commit()
        return cur.rowcount
    finally:
        conn.close()


def ingest_verified_bhavcopy_record(
    *,
    symbol_or_index: str,
    instrument_type: str,
    last_price: float,
    trading_date: str,
    exchange_file_path: str,
    change: Optional[float] = None,
    percent_change: Optional[float] = None,
    pe_ratio: Optional[float] = None,
    high52: Optional[float] = None,
    low52: Optional[float] = None,
    db_path: str = DB_PATH,
) -> NSEObservation:
    """Persists a Bhavcopy close ONLY when backed by a readable, hashed local exchange file."""
    if not os.path.isfile(exchange_file_path):
        raise FileNotFoundError(f"Exchange Bhavcopy trace file not found: {exchange_file_path}")
    sha256 = hashlib.sha256(open(exchange_file_path, "rb").read()).hexdigest()
    obs = NSEObservation(
        symbol_or_index=symbol_or_index.strip().upper(),
        instrument_type=instrument_type,
        last_price=last_price,
        change=change,
        percent_change=percent_change,
        pe_ratio=pe_ratio,
        high52=high52,
        low52=low52,
        trading_date=trading_date,
        observation_time=None,
        last_checked_utc=datetime.now(timezone.utc).isoformat(),
        source="NSE_CM_BHAVCOPY",
        quote_status="LAST_VERIFIED_CLOSE",
        source_file_name=os.path.basename(exchange_file_path),
        source_file_sha256=sha256,
        exchange_trading_date=trading_date,
    )
    save_observation(obs, db_path=db_path)
    return obs


def seed_verified_baseline_observations() -> None:
    """Hardcoded baseline seeding removed; fail closed unless traced exchange files are ingested."""
    logger.info("seed_verified_baseline_observations is disabled: Bhavcopy rows require exchange-file provenance.")


# Initialize schema only; NEVER auto-seed synthetic market observations at import time
init_observation_table()


def enrich_market_data_on_demand(
    issuer_symbol: str,
    peer_symbols: List[str],
    benchmark_index: str = "NIFTY FMCG",
    client: Optional[NSELiveClient] = None,
) -> Dict[str, Any]:
    """
    Executes an on-demand refresh for the specified listed peers and benchmark index.
    - Issuer DRHP/RHP remains 100% authoritative; unlisted issuer price is NEVER populated.
    - CMIE provides fundamentals; NSE provides market price/ratios for listed peers.
    - Saved observations are retained on partial/failed refresh.
    - Observation time vs trading date vs last-checked time are strictly separated.
    """
    now_utc = datetime.now(timezone.utc).isoformat()
    if client is None:
        client = NSELiveClient(enable_fallback=False)

    sym_upper = issuer_symbol.strip().upper()
    is_unlisted = any(
        tag in sym_upper for tag in ["HCCB", "COCA", "NTPCGREEN", "SWIGGY", "WAAREE", "AIRPRO", "FOODLINK", "TATA"]
    ) or ("DRHP" in sym_upper)

    # 1. Authoritative Prospectus Issuer Information (no guessed prospectusDate)
    issuer_data = {
        "symbol": sym_upper,
        "isListed": not is_unlisted,
        "status": "UNLISTED" if is_unlisted else "LISTED",
        "message": "Issuer share price unavailable before listing" if is_unlisted else "Trading on NSE/BSE",
        "marketPrice": None if is_unlisted else 0.0,
        "prospectusFilingBasis": "Statutory DRHP / RHP (Authoritative SEBI Filing)",
        "prospectusDate": None,
    }

    # 2. Enrich Peer Quotes
    enriched_peers: List[Dict[str, Any]] = []
    live_peer_quotes: Dict[str, PeerMarketQuote] = {}
    try:
        live_peer_quotes = client.get_peer_group_quotes(peer_symbols)
    except Exception as e:
        logger.warning("NSE live peer fetch failed: %s; retaining last verified observations.", e)

    any_success = False
    all_success = True

    for peer_sym in peer_symbols:
        clean_peer = peer_sym.strip().upper()
        live_q = live_peer_quotes.get(clean_peer)
        existing_obs = get_stored_observation(clean_peer)

        if live_q and live_q.last_price > 0 and getattr(client, "is_live_data", True):
            # Verified live exchange observation
            obs_time: Optional[str] = None
            trading_dt: str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            new_obs = NSEObservation(
                symbol_or_index=clean_peer,
                instrument_type="EQUITY_PEER",
                last_price=round(live_q.last_price, 2),
                change=round((live_q.last_price * live_q.percent_change / 100.0), 2) if live_q.percent_change else 0.0,
                percent_change=round(live_q.percent_change, 2),
                pe_ratio=existing_obs.pe_ratio if existing_obs else None,
                high52=round(live_q.year_high, 2) if live_q.year_high > 0 else (existing_obs.high52 if existing_obs else None),
                low52=round(live_q.year_low, 2) if live_q.year_low > 0 else (existing_obs.low52 if existing_obs else None),
                trading_date=trading_dt,
                observation_time=obs_time,
                last_checked_utc=now_utc,
                source="NSE_LIVE",
                quote_status="DELAYED_QUOTE",
            )
            save_observation(new_obs)
            any_success = True
            enriched_peers.append(asdict(new_obs))
        elif existing_obs is not None:
            # Retain last verified observation with original observation time & date
            # Update only last_checked_utc
            updated_obs = NSEObservation(
                symbol_or_index=existing_obs.symbol_or_index,
                instrument_type=existing_obs.instrument_type,
                last_price=existing_obs.last_price,
                change=existing_obs.change,
                percent_change=existing_obs.percent_change,
                pe_ratio=existing_obs.pe_ratio,
                high52=existing_obs.high52,
                low52=existing_obs.low52,
                trading_date=existing_obs.trading_date,
                observation_time=existing_obs.observation_time,
                last_checked_utc=now_utc,
                source=existing_obs.source,
                quote_status=existing_obs.quote_status,
            )
            save_observation(updated_obs)
            enriched_peers.append(asdict(updated_obs))
        else:
            # No verified observation available
            all_success = False
            unavail_obs = NSEObservation(
                symbol_or_index=clean_peer,
                instrument_type="EQUITY_PEER",
                last_price=None,
                change=None,
                percent_change=None,
                pe_ratio=None,
                high52=None,
                low52=None,
                trading_date=None,
                observation_time=None,
                last_checked_utc=now_utc,
                source="NONE",
                quote_status="UNAVAILABLE",
            )
            enriched_peers.append(asdict(unavail_obs))

    # 3. Enrich Sector Benchmark Index Quote
    bench_clean = benchmark_index.strip().upper()
    existing_bench = get_stored_observation(bench_clean)
    enriched_bench: Optional[Dict[str, Any]] = None

    try:
        indices_dict = client.get_all_indices()
        if indices_dict and isinstance(indices_dict, dict) and bench_clean in indices_dict:
            idx_info = indices_dict[bench_clean]
            last_p = idx_info.get("last")
            if last_p is not None and float(last_p) > 0:
                pct_chg = idx_info.get("percent_change") or idx_info.get("percentChange") or 0.0
                pe_val = idx_info.get("pe")
                bench_obs = NSEObservation(
                    symbol_or_index=bench_clean,
                    instrument_type="SECTOR_INDEX",
                    last_price=float(last_p),
                    change=round((float(last_p) * float(pct_chg) / 100.0), 2),
                    percent_change=float(pct_chg),
                    pe_ratio=float(pe_val) if pe_val is not None else (existing_bench.pe_ratio if existing_bench else None),
                    high52=idx_info.get("high"),
                    low52=idx_info.get("low"),
                    trading_date=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                    observation_time=None,
                    last_checked_utc=now_utc,
                    source="NSE_ALL_INDICES",
                    quote_status="LAST_VERIFIED_CLOSE",
                )
                save_observation(bench_obs)
                enriched_bench = asdict(bench_obs)
                any_success = True
    except Exception as e:
        logger.warning("Error fetching benchmark index %s: %s", bench_clean, e)

    if enriched_bench is None:
        if existing_bench:
            enriched_bench = asdict(existing_bench)
            enriched_bench["last_checked_utc"] = now_utc
        else:
            all_success = False
            enriched_bench = {
                "symbol_or_index": bench_clean,
                "instrument_type": "SECTOR_INDEX",
                "last_price": None,
                "quote_status": "UNAVAILABLE",
                "source": "NONE",
                "trading_date": None,
                "observation_time": None,
                "last_checked_utc": now_utc,
            }

    refresh_state = "SUCCESS" if (all_success and any_success) else ("PARTIAL" if any_success else "UNAVAILABLE")

    return {
        "issuer": issuer_data,
        "peers": enriched_peers,
        "benchmark": enriched_bench,
        "lastCheckedUtc": now_utc,
        "refreshState": refresh_state,
    }
