"""Read source-backed annual supplements separately from legacy finance metrics."""

import sqlite3
from contextlib import closing
from math import isclose, isfinite

import db
from cmie.annual_backfill import (
    CMIE_OWNERSHIP,
    COMPANY_FIELDS,
    FINANCIAL_FIELDS,
    STATA_OWNERSHIP,
    THESIS_OWNERSHIP,
)


def annual_ownership(company_code: int, vintages: tuple[str, ...], year_min: int, year_max: int):
    """Return annual observations with provenance from the same SQLite snapshot."""
    with closing(db.get_connection()) as conn, conn:
        conn.row_factory = sqlite3.Row
        conn.execute("BEGIN")
        if not conn.execute("SELECT 1 FROM sqlite_schema WHERE name='cmie_annual_source'").fetchone():
            return {}, []

        placeholders = ",".join("?" for _ in vintages)
        ownership_fields = STATA_OWNERSHIP.keys() | THESIS_OWNERSHIP.keys() | CMIE_OWNERSHIP.keys()
        sources = {vintage: {} for vintage in vintages}
        for row in conn.execute(
            "SELECT vintage,field,source_file,source_column,sha256,unit,basis "
            f"FROM cmie_annual_source WHERE vintage IN ({placeholders}) "
            "AND length(sha256)=64 AND lower(sha256) NOT GLOB '*[^0-9a-f]*' "
            "AND trim(source_file)<>'' AND trim(source_column)<>'' ORDER BY field",
            vintages,
        ):
            vintage, field = row["vintage"], row["field"]
            if field in ownership_fields:
                sources[vintage][field] = {
                    key: row[key] for key in ("source_file", "source_column", "sha256", "unit", "basis")
                }

        fields = sorted({field for mapping in sources.values() for field in mapping})
        if not fields:
            return sources, []

        columns = ",".join(f"o.{field}" for field in fields)
        rows = conn.execute(
            f"SELECT o.year,o.vintage,{columns} FROM ownership o "
            "JOIN financials f ON (f.company_code,f.year,f.vintage) = (o.company_code,o.year,o.vintage) "
            f"WHERE o.company_code=? AND o.year BETWEEN ? AND ? AND o.vintage IN ({placeholders}) "
            "ORDER BY o.year,o.vintage",
            (company_code, year_min, year_max, *vintages),
        )
        observations = []
        for row in rows:
            vintage = row["vintage"]
            values = {
                field: row[field]
                if field in sources[vintage] and row[field] is not None and isfinite(row[field])
                else None
                for field in fields
            }
            observations.append({"year": row["year"], "vintage": vintage, "values": values})
        return sources, observations


def annual_ownership_composition(sources, observations):
    """Return only paired, independently reported categories that reconcile to 100%."""
    composition = []
    for row in observations:
        metadata = sources.get(row["vintage"], {})
        promoter_source = metadata.get("promoter_share")
        non_promoter_source = metadata.get("non_promoters")
        if promoter_source is None or non_promoter_source is None:
            continue
        if any(promoter_source[key] != non_promoter_source[key] for key in ("sha256", "source_file", "unit", "basis")):
            continue
        if promoter_source["unit"] != "reported percentage":
            continue
        promoters = row["values"].get("promoter_share")
        non_promoters = row["values"].get("non_promoters")
        if promoters is None or non_promoters is None:
            continue
        if min(promoters, non_promoters) < 0 or not isclose(promoters + non_promoters, 100, rel_tol=0, abs_tol=0.00001):
            continue
        composition.append(
            {
                "year": row["year"],
                "vintage": row["vintage"],
                "promoters": promoters,
                "non_promoters": non_promoters,
            }
        )
    return composition


def annual_supplement(facts):
    fields = FINANCIAL_FIELDS.keys() | THESIS_OWNERSHIP.keys() | COMPANY_FIELDS.keys()
    result = {field: {"value": None, "source": None} for field in sorted(fields)}
    if facts is None:
        return result
    key = (facts["company_code"], facts["year"], facts["vintage"])
    with closing(db.get_connection()) as conn, conn:
        conn.row_factory = sqlite3.Row
        conn.execute("BEGIN")
        if not conn.execute("SELECT 1 FROM sqlite_schema WHERE name='cmie_annual_source'").fetchone():
            return result
        sources = {
            row["field"]: dict(row)
            for row in conn.execute(
                "SELECT field,source_file,source_column,unit,basis,observations FROM cmie_annual_source WHERE vintage=?",
                (key[2],),
            )
        }
        for table, declared in (
            ("financials", FINANCIAL_FIELDS),
            ("ownership", THESIS_OWNERSHIP),
            ("cmie_company_classification", COMPANY_FIELDS),
        ):
            actual = sources.keys() & declared.keys()
            if not actual:
                continue
            row = conn.execute(
                f"SELECT {','.join(sorted(actual))} FROM {table} WHERE company_code=? AND year=? AND vintage=?",
                key,
            ).fetchone()
            for field in actual:
                result[field] = {"value": row[field] if row is not None else None, "source": sources[field]}
    return result
