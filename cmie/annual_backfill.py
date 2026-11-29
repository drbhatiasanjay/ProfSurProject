"""Publish source-verified annual additions without modifying existing core facts."""

import argparse
import csv
import hashlib
import math
import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd

STATA_FILES = {
    "thesis": "sp401nf24y_furtherEd_oldCLS.dta",
    "run3": "nf400yrs2001_25.dta",
    "bf2001_25_sept26": "nf400_BifurcateStageWise25yrs.dta",
}
FINANCIAL_FIELDS = {
    "short_term_borrowings": ("shorttermborrowings", "Short-term borrowings"),
    "total_outside_liabilities": ("totaloutsideliabilities", "Total outside liabilities"),
    "debt_to_equity_times": ("debttoequityratiotimes", "Debt to equity ratio (times)"),
    "other_st_balances": ("otherstbalances", "Other short-term balances"),
}
THESIS_OWNERSHIP = {
    "indian_promoter_individuals_huf": "indianpromoterindividualshuf",
    "indian_promoter_government": "indiancentralstategovtpromoters",
    "indian_promoter_corporate_bodies": "indianpromotercorporatebodies",
    "indian_promoter_fis_banks": "indianpromoterfisbanks",
    "foreign_promoter_individuals": "foreignindividualsnrispromoters",
    "foreign_promoter_corporate_bodies": "foreignpromotercorporatebodies",
    "foreign_promoter_institutions": "promoterforeigninstitutions",
    "indian_promoters_pledged": "indianpromoterspledged",
    "foreign_promoters_pledged": "foreignpromoterspledged",
    "non_promoter_fiis_pledged": "nonpromoterfiispledged",
    "non_promoter_government": "nonpromotercentralstategovernmen",
    "non_promoter_mutual_funds_pledged": "nonpromotermutualfundsutipledged",
    "non_promoter_banks_fis_pledged": "nonpromoterbanksfisinsurancecosp",
    "indian_promoter_individuals_huf_pledged": "indianpromoterindividualshufpled",
    "indian_promoter_government_pledged": "indiancentralstategovtpromotersp",
    "indian_promoter_corporate_bodies_pledged": "indianpromotercorporatebodiesple",
    "indian_promoter_fis_banks_pledged": "indianpromoterfisbankspledged",
    "foreign_promoter_individuals_pledged": "foreignindividualsnrispromotersp",
    "foreign_promoter_corporate_bodies_pledged": "foreignpromotercorporatebodiespl",
    "foreign_promoter_institutions_pledged": "promoterforeigninstitutionspledg",
    "non_promoter_institutions_pledged": "nonpromoterinstitutionspledged",
    "non_promoter_insurance_pledged": "nonpromoterinsurancecompaniesple",
}
CMIE_OWNERSHIP = {
    "indian_promoters_pledged": "Indian Promoters (In %) - Pledged Shares",
    "foreign_promoters_pledged": "Foreign Promoters (In %) - Pledged Shares",
    "non_promoter_government": "Non-promoter Central & State Government (In %) - Shares held",
}
STATA_OWNERSHIP = {
    "promoter_share": "pmShare",
    "indian_promoters": "indianpromotersinsharesheld",
    "foreign_promoters": "foreignpromotersinsharesheld",
    "promoters_pledged": "promotersinpledgedshares",
    "non_promoters": "nonpromotersinsharesheld",
    "non_promoter_institutions": "nonpromoterinstitutionsinsharesh",
    "non_promoter_mutual_funds": "nonpromotermutualfundsutiinshare",
    "non_promoter_banks_fis": "nonpromoterbanksfisinsurancecosi",
    "non_promoter_fin_institutions": "nonpromoterfinancialinstitutions",
    "non_promoter_insurance": "nonpromoterinsurancecompaniesins",
    "non_promoter_fiis": "nonpromoterfiisinsharesheld",
    "non_promoter_non_institutions": "nonpromoternoninstitutionsinshar",
    "non_promoter_corporate_bodies": "nonpromotercorporatebodiesinshar",
    "non_promoter_individuals": "nonpromoterindividualsinshareshe",
    "venture_capital": "nonpromoterventurecapitalfundsin",
    "foreign_vc": "nonpromoterforeignventurecapital",
    "qfi": "nonpromoterqualifiedforeigninves",
    "indian_promoters_pledged": "indianpromotersinpledgedshares",
    "foreign_promoters_pledged": "foreignpromotersinpledgedshares",
    "non_promoter_government": "nonpromotercentralstategovernmen",
}
COMPANY_FIELDS = {
    "industry_group": ("industrygroup", "Industry group"),
    "ownership_group": ("ownershipgroup", "Ownership group"),
    "ownership_group_code": ("ownershipgroupcode", "Ownership group code"),
    "main_product_group": ("mainproductservicegroup", "Main product/service group"),
    "main_product_code": ("mainproductservicegroupcode", "Main product/service group code"),
    "listing_flag": ("listingflag", "Listing flag"),
}


def _text(value):
    return None if pd.isna(value) or not str(value).strip() else str(value).strip()


def _number(value):
    if pd.isna(value) or not str(value).strip():
        return None
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"Non-finite source value: {value!r}")
    return result


def _keys(frame, code, years):
    codes = pd.to_numeric(frame[code], errors="raise")
    years = pd.to_numeric(years, errors="raise")
    if codes.isna().any() or years.isna().any() or (codes % 1 != 0).any() or (years % 1 != 0).any():
        raise ValueError("Invalid source company or year")
    keys = list(zip(codes.astype(int), years.astype(int)))
    if not keys or len(keys) != len(set(keys)):
        raise ValueError("Empty source or duplicate source annual key")
    return keys


def _read_pipe(path, skip):
    rows = pd.read_csv(path, sep="|", skiprows=skip, dtype=str, keep_default_na=False)
    rows.columns = rows.columns.str.strip()
    return rows


def _record(conn, vintage, file, mapping, values, basis, units):
    with file.open("rb") as stream:
        source_hash = hashlib.sha256(stream.read()).hexdigest()
    conn.executemany(
        "INSERT INTO cmie_annual_source VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            (
                vintage,
                field,
                file.name,
                column,
                source_hash,
                units[field],
                basis,
                sum(value is not None for value in values[field]),
            )
            for field, column in mapping.items()
        ),
    )


def _write_fields(conn, table, vintage, file, frame, keys, mapping, basis, units, *, seed=False):
    mapping = {field: column for field, column in mapping.items() if column in frame}
    if not mapping:
        return
    extract = _text if table == "cmie_company_classification" else _number
    values = {field: [extract(value) for value in frame[column]] for field, column in mapping.items()}
    data = list(zip(*values.values()))
    counts = conn.execute(f"SELECT company_code, year FROM {table} WHERE vintage=?", (vintage,))
    existing = set(counts)
    if seed:
        source_values = dict(zip(keys, data, strict=True))
        for company, year, *prior in conn.execute(
            f"SELECT company_code,year,{','.join(mapping)} FROM {table} WHERE vintage=?", (vintage,)
        ):
            if source_values.get((company, year)) != tuple(prior):
                raise ValueError(f"Previously seeded ownership disagrees with {vintage} source")
        conn.executemany(
            f"INSERT INTO {table} (company_code,year,vintage,source_file,{','.join(mapping)}) "
            f"VALUES (?,?,?,?{',?' * len(mapping)})",
            (
                (*key, vintage, file.name, *row)
                for key, row in zip(keys, data, strict=True)
                if key not in existing and any(value is not None for value in row)
            ),
        )
    elif table == "cmie_company_classification":
        conn.executemany(
            f"INSERT INTO {table} (company_code,year,vintage,{','.join(mapping)}) VALUES (?,?,?{',?' * len(mapping)})",
            ((*key, vintage, *row) for key, row in zip(keys, data, strict=True)),
        )
    else:
        if existing != set(keys):
            raise ValueError(f"{table} keys do not match source for {vintage}")
        conn.executemany(
            f"UPDATE {table} SET {','.join(f'{field}=?' for field in mapping)} "
            "WHERE company_code=? AND year=? AND vintage=?",
            ((*row, *key, vintage) for key, row in zip(keys, data, strict=True)),
        )
    _record(conn, vintage, file, mapping, values, basis, units)


def _check_core(conn, vintage, frame, keys, pbit, borrowings):
    existing = {
        (company, year): (profit, debt)
        for company, year, profit, debt in conn.execute(
            "SELECT company_code,year,pbit,borrowings FROM financials WHERE vintage=?", (vintage,)
        )
    }
    if existing.keys() != set(keys):
        raise ValueError(f"Financial keys do not match source for {vintage}")
    for key, profit, debt in zip(keys, frame[pbit], frame[borrowings], strict=True):
        for value, prior in zip((_number(profit), _number(debt)), existing[key], strict=True):
            if value != prior and (value is None or prior is None or not math.isclose(value, prior, rel_tol=1e-7)):
                raise ValueError(f"Core source sample disagrees with {vintage} at {key}")


def _annual_units(is_pipe):
    return {
        field: "times" if field == "debt_to_equity_times" else "INR crore" if is_pipe else "reported monetary units"
        for field in FINANCIAL_FIELDS
    }


def _reset_source_metadata(conn, vintage):
    conn.execute("DELETE FROM cmie_annual_source WHERE vintage=?", (vintage,))
    conn.execute("DELETE FROM cmie_company_classification WHERE vintage=?", (vintage,))


def publish_stata(conn, vintage, file):
    frame = pd.read_stata(file, convert_categoricals=False)
    keys = _keys(frame, "companycode", frame["year"])
    if not frame["slotyear"].astype(str).str.match(r"^\d{8}(?:\.0+)?$").all():
        raise ValueError("Unexpected Stata slot year")
    if [year for _, year in keys] != (pd.to_numeric(frame["slotyear"]) // 10000).astype(int).tolist():
        raise ValueError("Stata slot year contradicts financial year")
    _check_core(conn, vintage, frame, keys, "pbit", "borrowings")
    _reset_source_metadata(conn, vintage)
    basis = "annual replication panel; original basis and scale retained"
    _write_fields(
        conn,
        "financials",
        vintage,
        file,
        frame,
        keys,
        {k: v[0] for k, v in FINANCIAL_FIELDS.items()},
        basis,
        _annual_units(False),
    )
    owners = THESIS_OWNERSHIP if vintage == "thesis" else STATA_OWNERSHIP
    _write_fields(
        conn,
        "ownership",
        vintage,
        file,
        frame,
        keys,
        owners,
        "annual source holding or pledge; denominator as reported",
        dict.fromkeys(owners, "reported percentage"),
        seed=vintage != "thesis",
    )
    _write_fields(
        conn,
        "cmie_company_classification",
        vintage,
        file,
        frame,
        keys,
        {k: v[0] for k, v in COMPANY_FIELDS.items()},
        "annual panel observation",
        dict.fromkeys(COMPANY_FIELDS, "source text or code"),
    )


def validate_t617(file):
    """Check the basis and unit metadata accompanying the annual source columns."""
    with file.open(encoding="utf-8-sig", newline="") as stream:
        header = csv.reader(stream, delimiter="|")
        next(header)
        next(header)
        basis, units, names = ([value.strip() for value in next(header)] for _ in range(3))
    expected = {column: "Rs. Crore" for _, column in FINANCIAL_FIELDS.values()}
    expected.update({"Debt to equity ratio (times)": "Times", "PBIT": "Rs. Crore", "Borrowings": "Rs. Crore"})
    for index, name in enumerate(names):
        if name in expected and (
            basis[index] != "Standardised Annual Finance Standalone" or units[index] != expected[name]
        ):
            raise ValueError(f"Unverified T617 basis or unit for {name}")


def publish_tfiles(conn, vintage, files):
    financial = _read_pipe(files["T617"], 4)
    slots = financial["Slot Year"].astype(str).str.strip()
    if not slots.str.fullmatch(r"\d{8}").all():
        raise ValueError("Unexpected T617 fiscal slot")
    pd.to_datetime(slots, format="%Y%m%d", errors="raise")
    keys = _keys(financial, "Company Code", slots.str[:4])
    _check_core(conn, vintage, financial, keys, "PBIT", "Borrowings")
    ownership = _read_pipe(files["T618"], 3)
    dates = ownership["Slot Date"].str.strip()
    owner_keys = _keys(ownership, "Company Code", dates.str[-4:])
    fiscal_months = dict(zip(keys, slots.str[:6], strict=True))
    owner_months = pd.to_datetime(dates, format="%b %Y", errors="raise").dt.strftime("%Y%m")
    if any(fiscal_months.get(key) != month for key, month in zip(owner_keys, owner_months, strict=True)):
        raise ValueError("T618 reporting months do not match the T617 annual scope")
    company = _read_pipe(files["T616"], 2)
    if company["Company Code"].duplicated().any():
        raise ValueError("Duplicate T616 company")
    lookup = pd.DataFrame(keys, columns=["Company Code", "year"])
    company["Company Code"] = pd.to_numeric(company["Company Code"], errors="raise")
    details = lookup.merge(company, on="Company Code", how="left", validate="many_to_one")
    _reset_source_metadata(conn, vintage)
    _write_fields(
        conn,
        "financials",
        vintage,
        files["T617"],
        financial,
        keys,
        {k: v[1] for k, v in FINANCIAL_FIELDS.items()},
        "CMIE Standardised Annual Finance Standalone",
        _annual_units(True),
    )
    _write_fields(
        conn,
        "ownership",
        vintage,
        files["T618"],
        ownership,
        owner_keys,
        CMIE_OWNERSHIP,
        "T618 annual reported pledge or holdings; source denominator",
        dict.fromkeys(CMIE_OWNERSHIP, "reported percentage"),
    )
    _write_fields(
        conn,
        "cmie_company_classification",
        vintage,
        files["T616"],
        details,
        keys,
        {k: v[1] for k, v in COMPANY_FIELDS.items()},
        "T616 identity extract snapshot",
        dict.fromkeys(COMPANY_FIELDS, "source text or code"),
    )


def backfill(database: Path, source_root: Path, vintage: str):
    uri = database.resolve(strict=True).as_uri() + "?mode=rw"
    with closing(sqlite3.connect(uri, uri=True)) as conn, conn:
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("BEGIN IMMEDIATE")
        if vintage == "cmie_2025":
            paths = {
                "T616": "T616_identityBSEnf401y2025.txt",
                "T617": "T617_financialsBSEnf401y2025.txt",
                "T618": "T618_eq_ownerBSEnf401y2025.txt",
            }
            files = {k: source_root / "DataV2" / v for k, v in paths.items()}
            validate_t617(files["T617"])
            publish_tfiles(conn, vintage, files)
        else:
            publish_stata(conn, vintage, source_root / STATA_FILES[vintage])
        counts = conn.execute(
            "SELECT field, observations FROM cmie_annual_source WHERE vintage=? ORDER BY field", (vintage,)
        ).fetchall()
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True, type=Path)
    parser.add_argument("--source-root", type=Path, default=Path.cwd())
    parser.add_argument("--vintage", required=True, choices=[*STATA_FILES, "cmie_2025"])
    args = parser.parse_args()
    for field, count in backfill(args.database, args.source_root, args.vintage):
        print(args.vintage, field, count)
