"""
Build the small, clean tables used by the dashboard from the raw open data.

Source: "Résultats du contrôle sanitaire de l'eau distribuée commune par commune"
(Ministère de la Santé, data.gouv.fr). One zip per year, each containing:
  - DIS_PLV_<year>.txt      one row per sample (prélèvement) and distribution unit
  - DIS_RESULT_<year>.txt   one row per analysed parameter (~10 million rows / year)
  - DIS_COM_UDI_<year>.txt  which distribution unit (UDI) serves which commune

The raw files are ~1.5 GB per year once unzipped, which is far too heavy for a
Streamlit app. So this script does the heavy lifting once (with DuckDB) and writes
a handful of parquet files of a few MB to data/processed/.

Usage:
    python prepare_data.py                 # default years 2023-2026
    python prepare_data.py --years 2025 2026
    python prepare_data.py --keep-raw      # don't delete the unzipped txt files

You only need to run it if you want to rebuild the data: the processed files are
already in the repo.
"""

import argparse
import shutil
import zipfile
from pathlib import Path
from urllib.request import urlretrieve

import duckdb
import pandas as pd

ROOT = Path(__file__).parent
RAW_DIR = ROOT / "data" / "raw"
OUT_DIR = ROOT / "data" / "processed"
DOCS_DIR = ROOT / "docs"

BASE_URL = (
    "https://static.data.gouv.fr/resources/"
    "resultats-du-controle-sanitaire-de-leau-distribuee-commune-par-commune/"
)
# Exact resource paths on data.gouv.fr (they change when the file is refreshed,
# check the dataset page if a download fails)
RESOURCES = {
    2023: "20260717-082109/dis-2023.zip",
    2024: "20260709-140924/dis-2024.zip",
    2025: "20260710-073229/dis-2025.zip",
    2026: "20261102-093924/dis-2026.zip",
}

# Parameter families. Only parameters that have a regulatory limit ("limite de
# qualité") are kept. Anything not listed below with a µg/L limit of 0.1, 0.03 or
# 0.5 is a pesticide or a pesticide metabolite, so that's the default family.
FAMILIES = {
    "Nitrates / nitrites": ["NO3", "NO2", "NO3_NO2"],
    "PFAS": ["SPFAS"],
    "Disinfection by-products": [
        "THM4", "CLF", "BRF", "DBRMCL", "DCLMBR", "BRATE",
        "CLATE", "CLATE_T", "CLITEMG", "CLITE_T", "AHA_S1",
    ],
    "Metals & minerals": [
        "AS", "PB", "PBD", "NI", "CU", "CR6", "CRT", "CD", "HG", "SB", "SBD",
        "SE", "SECL", "SED", "BMG", "BMGD", "BCL", "FMG", "URAN", "URAND", "CYANT",
    ],
    "Solvents, plastics & HAP": [
        "CLVYL", "BENZ", "BISPHEN", "12DCLE", "TCEY", "TCLEY", "TCEYTCL",
        "BAPYR", "BBFLUO", "BGPERY", "BKFLUO", "HPAT4", "TEQ_HAP",
    ],
    "Other": ["TURBNFU"],
}


def download(year: int) -> Path:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    target = RAW_DIR / f"dis-{year}.zip"
    if target.exists():
        print(f"[{year}] zip already there, skipping download")
        return target
    url = BASE_URL + RESOURCES[year]
    print(f"[{year}] downloading {url} (~250 MB, be patient)")
    urlretrieve(url, target)
    return target


def unzip(zip_path: Path, year: int) -> Path:
    folder = RAW_DIR / str(year)
    if not (folder / f"DIS_PLV_{year}.txt").exists():
        print(f"[{year}] unzipping")
        with zipfile.ZipFile(zip_path) as z:
            z.extractall(folder)
    return folder


def family_case() -> str:
    """SQL CASE expression that maps a parameter code to its family."""
    whens = []
    for fam, codes in FAMILIES.items():
        code_list = ", ".join(f"'{c}'" for c in codes)
        whens.append(f"WHEN code IN ({code_list}) THEN '{fam}'")
    return (
        "CASE WHEN unit ILIKE '%100mL%' THEN 'Microbiology' "
        "WHEN code LIKE 'MC%' AND lib ILIKE 'microcystine%' THEN 'Cyanotoxins' "
        "WHEN code LIKE 'MC%' AND lib ILIKE '%microcystines%' THEN 'Cyanotoxins' "
        + " ".join(whens)
        + " ELSE 'Pesticides' END"
    )


def norm_dept(col: str) -> str:
    # "001" -> "01", "02A" -> "2A", "971" stays "971"
    return f"""CASE WHEN length({col}) = 3 AND left({col}, 1) = '0'
                    THEN substr({col}, 2) ELSE {col} END"""


def one(con, sql: str):
    """Run a query that returns a single value."""
    return con.execute(sql).fetchall()[0][0]


def process_year(con: duckdb.DuckDBPyConnection, year: int, folder: Path,
                 ytd_month: int = 12) -> dict:
    """ytd_month: last month available in the most recent year. Columns ending in
    _ytd only count January..ytd_month, so a partial year can be compared with the
    same months of previous years."""
    plv_file = folder / f"DIS_PLV_{year}.txt"
    res_file = folder / f"DIS_RESULT_{year}.txt"
    com_file = folder / f"DIS_COM_UDI_{year}.txt"

    # Everything is read as text first: codes like "01001" or "02A" must keep
    # their leading zeros / letters.
    con.execute(f"""
        CREATE OR REPLACE TABLE plv_raw AS
        SELECT * FROM read_csv('{plv_file}', all_varchar = true, header = true)
    """)
    con.execute(f"""
        CREATE OR REPLACE TABLE com_raw AS
        SELECT * FROM read_csv('{com_file}', all_varchar = true, header = true)
    """)

    q = {}  # data quality counters for this year
    q["year"] = year
    q["plv_rows"] = one(con, "SELECT count(*) FROM plv_raw")
    q["plv_exact_duplicates"] = q["plv_rows"] - one(con,
        "SELECT count(*) FROM (SELECT DISTINCT * FROM plv_raw)")
    q["plv_distinct_samples"] = one(con,
        "SELECT count(DISTINCT referenceprel) FROM plv_raw")
    q["plv_missing_date"] = one(con,
        "SELECT count(*) FROM plv_raw WHERE try_cast(dateprel AS DATE) IS NULL")
    q["plv_missing_conformity"] = one(con, """
        SELECT count(*) FROM plv_raw
        WHERE plvconformitebacterio IS NULL OR plvconformitechimique IS NULL""")
    q["plv_upstream_samples_share"] = round(one(con, """
        SELECT avg((coalesce(cdreseauamont, '') <> '')::INT) FROM plv_raw"""), 4)

    # Clean sample table: drop exact duplicates, rows without a valid date or
    # without any conformity information, and keep one row per (sample, UDI).
    con.execute(f"""
        CREATE OR REPLACE TABLE plv AS
        SELECT DISTINCT
            {norm_dept('cddept')}                AS dept,
            cdreseau                             AS udi,
            referenceprel                        AS sample_id,
            CAST(dateprel AS DATE)               AS date,
            plvconformitebacterio                AS bact,
            plvconformitechimique                AS chim,
            plvconformitereferencebact           AS ref_bact,
            plvconformitereferencechim           AS ref_chim,
            coalesce(cdreseauamont, '') <> ''    AS upstream
        FROM plv_raw
        WHERE try_cast(dateprel AS DATE) IS NOT NULL
          AND plvconformitebacterio IS NOT NULL
          AND year(CAST(dateprel AS DATE)) = {year}
    """)
    q["plv_rows_kept"] = one(con, "SELECT count(*) FROM plv")
    q["first_date"] = str(one(con, "SELECT min(date) FROM plv"))
    q["last_date"] = str(one(con, "SELECT max(date) FROM plv"))

    # --- 1. Monthly counts per département (sample level, one sample counted once
    #        per département even if it is attached to several UDI)
    monthly = con.execute(f"""
        WITH s AS (
            SELECT dept, sample_id, any_value(date) AS date,
                   max(bact) AS bact, max(chim) AS chim,
                   max(ref_bact) AS ref_bact, max(ref_chim) AS ref_chim
            FROM plv GROUP BY dept, sample_id
        )
        SELECT {year} AS year, month(date) AS month, dept,
               count(*)                                    AS samples,
               sum((bact IN ('C','N'))::INT)               AS bact_tested,
               sum((bact = 'N')::INT)                      AS bact_nc,
               sum((chim IN ('C','N','D'))::INT)           AS chim_tested,
               sum((chim = 'N')::INT)                      AS chim_nc,
               sum((chim = 'D')::INT)                      AS chim_derog,
               sum((ref_bact = 'N')::INT)                  AS ref_bact_nc,
               sum((ref_chim = 'N')::INT)                  AS ref_chim_nc
        FROM s GROUP BY ALL
    """).df()

    # --- 2. Results: only parameters with a regulatory limit
    con.execute(f"""
        CREATE OR REPLACE TABLE res AS
        SELECT
            referenceprel                       AS sample_id,
            cdparametresiseeaux                 AS code,
            libminparametre                     AS lib,
            cdunitereferencesiseeaux            AS unit,
            limitequal                          AS limit_txt,
            try_cast(replace(regexp_extract(limitequal, '<=\\s*([0-9.,]+)', 1), ',', '.') AS DOUBLE) AS limit_val,
            try_cast(valtraduite AS DOUBLE)     AS value
        FROM read_csv('{res_file}', all_varchar = true, header = true)
        WHERE coalesce(limitequal, '') <> ''
    """)
    q["results_with_limit"] = one(con, "SELECT count(*) FROM res")
    q["results_missing_value"] = one(con,
        "SELECT count(*) FROM res WHERE value IS NULL")
    q["results_negative_value"] = one(con,
        "SELECT count(*) FROM res WHERE value < 0")
    q["results_unparsed_limit"] = one(con,
        "SELECT count(*) FROM res WHERE limit_val IS NULL")
    q["results_exact_duplicates"] = q["results_with_limit"] - one(con,
        "SELECT count(*) FROM (SELECT DISTINCT * FROM res)")

    con.execute(f"""
        CREATE OR REPLACE TABLE res_clean AS
        SELECT DISTINCT *, {family_case()} AS family
        FROM res
        WHERE value IS NOT NULL AND value >= 0 AND limit_val IS NOT NULL
    """)

    # Attach each result to the département of its sample (results don't carry the
    # UDI, so one sample = one département here)
    con.execute("""
        CREATE OR REPLACE TABLE sample_dept AS
        SELECT sample_id, any_value(dept) AS dept, any_value(date) AS date
        FROM plv GROUP BY sample_id
    """)

    params = con.execute(f"""
        SELECT {year} AS year, d.dept, r.family, r.code, any_value(r.lib) AS parameter,
               any_value(r.limit_txt) AS limit_txt, any_value(r.limit_val) AS limit_val,
               count(*)                          AS analyses,
               sum((r.value > r.limit_val)::INT) AS exceedances,
               sum((month(d.date) <= {ytd_month})::INT) AS analyses_ytd,
               sum((r.value > r.limit_val AND month(d.date) <= {ytd_month})::INT) AS exceedances_ytd,
               avg(r.value)                      AS mean_value,
               max(r.value)                      AS max_value
        FROM res_clean r JOIN sample_dept d USING (sample_id)
        GROUP BY ALL
    """).df()

    # --- 3. One row per distribution unit (UDI): conformity + a few key measures
    udi = con.execute(f"""
        WITH s AS (
            SELECT udi, any_value(dept) AS dept,
                   count(DISTINCT sample_id)                         AS samples,
                   count(DISTINCT CASE WHEN bact IN ('C','N') THEN sample_id END) AS bact_tested,
                   count(DISTINCT CASE WHEN bact = 'N' THEN sample_id END)        AS bact_nc,
                   count(DISTINCT CASE WHEN chim IN ('C','N','D') THEN sample_id END) AS chim_tested,
                   count(DISTINCT CASE WHEN chim = 'N' THEN sample_id END)        AS chim_nc,
                   count(DISTINCT CASE WHEN month(date) <= {ytd_month} THEN sample_id END) AS samples_ytd,
                   count(DISTINCT CASE WHEN bact = 'N' AND month(date) <= {ytd_month} THEN sample_id END) AS bact_nc_ytd,
                   count(DISTINCT CASE WHEN chim = 'N' AND month(date) <= {ytd_month} THEN sample_id END) AS chim_nc_ytd
            FROM plv GROUP BY udi
        ),
        m AS (
            SELECT p.udi,
                   avg(CASE WHEN r.code = 'NO3' THEN r.value END)    AS nitrates_mean,
                   max(CASE WHEN r.code = 'NO3' THEN r.value END)    AS nitrates_max,
                   max(CASE WHEN r.code = 'PESTOT' THEN r.value END) AS pesticides_total_max,
                   max(CASE WHEN r.code = 'SPFAS' THEN r.value END)  AS pfas_max,
                   sum((r.value > r.limit_val)::INT)                 AS exceedances
            FROM (SELECT DISTINCT udi, sample_id FROM plv) p
            JOIN res_clean r USING (sample_id)
            GROUP BY p.udi
        )
        SELECT {year} AS year, s.*, m.nitrates_mean, m.nitrates_max,
               m.pesticides_total_max, m.pfas_max, coalesce(m.exceedances, 0) AS exceedances
        FROM s LEFT JOIN m USING (udi)
    """).df()

    # --- 4. Commune level: a commune can be served by several UDI. A commune is
    #        "affected" if at least one of its UDI had a non-compliant sample.
    q["com_udi_rows"] = one(con, "SELECT count(*) FROM com_raw")
    q["com_udi_duplicates"] = q["com_udi_rows"] - one(con,
        "SELECT count(*) FROM (SELECT DISTINCT inseecommune, cdreseau FROM com_raw)")
    con.register("udi_df", udi)
    communes = con.execute(f"""
        WITH link AS (
            SELECT DISTINCT inseecommune AS insee, any_value(nomcommune) OVER (PARTITION BY inseecommune) AS commune,
                   cdreseau AS udi
            FROM com_raw WHERE inseecommune IS NOT NULL
        )
        SELECT {year} AS year, l.insee, any_value(l.commune) AS commune,
               any_value(u.dept) AS dept,
               count(DISTINCT l.udi)                AS udi_count,
               sum(u.samples)                       AS samples,
               sum(u.bact_tested)                   AS bact_tested,
               sum(u.bact_nc)                       AS bact_nc,
               sum(u.chim_tested)                   AS chim_tested,
               sum(u.chim_nc)                       AS chim_nc,
               sum(u.samples_ytd)                   AS samples_ytd,
               sum(u.bact_nc_ytd)                   AS bact_nc_ytd,
               sum(u.chim_nc_ytd)                   AS chim_nc_ytd,
               avg(u.nitrates_mean)                 AS nitrates_mean,
               max(u.nitrates_max)                  AS nitrates_max,
               max(u.pesticides_total_max)          AS pesticides_total_max,
               max(u.pfas_max)                      AS pfas_max
        FROM link l LEFT JOIN udi_df u USING (udi)
        GROUP BY l.insee
    """).df()
    q["communes"] = len(communes)
    q["communes_without_sample"] = int(communes["samples"].isna().sum())
    q["udi_without_commune"] = one(con, """
        SELECT count(*) FROM udi_df WHERE udi NOT IN (SELECT cdreseau FROM com_raw)""")

    # communes with no sample in the year get their département from the INSEE code
    miss = communes["dept"].isna()
    communes.loc[miss, "dept"] = communes.loc[miss, "insee"].str[:2]
    dom = communes["insee"].str[:2] == "97"
    communes.loc[dom & miss, "dept"] = communes.loc[dom & miss, "insee"].str[:3]

    return {"monthly": monthly, "params": params, "udi": udi,
            "communes": communes, "quality": q}


def write_quality_report(quality: pd.DataFrame) -> None:
    DOCS_DIR.mkdir(exist_ok=True)
    lines = [
        "# Data quality report",
        "",
        "Generated automatically by `prepare_data.py`. One column per year.",
        "",
        quality.set_index("year").T.to_markdown(),
        "",
        "Reading guide:",
        "- `plv_rows` vs `plv_distinct_samples`: a single sample can be attached to several",
        "  distribution units (UDI), so the PLV file repeats it. National counts are done on",
        "  distinct samples, UDI counts on (sample, UDI) pairs.",
        "- `plv_upstream_samples_share`: share of samples taken upstream (treatment plant,",
        "  catchment) and reported on the UDI. The ministry considers them representative.",
        "- `results_missing_value` / `results_negative_value`: dropped before computing",
        "  exceedances.",
        "- `communes_without_sample`: communes listed in the commune/UDI file whose UDI had no",
        "  sample in the year (small networks are sampled less often).",
    ]
    (DOCS_DIR / "data_quality.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--years", nargs="+", type=int, default=sorted(RESOURCES))
    parser.add_argument("--keep-raw", action="store_true")
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute("SET preserve_insertion_order = false")

    outputs = {"monthly": [], "params": [], "udi": [], "communes": [], "quality": []}
    # Most recent year first: its last month becomes the "year to date" cut-off
    ytd_month = 12
    for year in sorted(args.years, reverse=True):
        folder = unzip(download(year), year)
        print(f"[{year}] processing")
        out = process_year(con, year, folder, ytd_month)
        if year == max(args.years):
            ytd_month = int(out["monthly"]["month"].max())
            print(f"[{year}] latest month available: {ytd_month}")
            out = process_year(con, year, folder, ytd_month)
        for k in outputs:
            outputs[k].append(out[k] if k != "quality" else pd.DataFrame([out[k]]))
        if not args.keep_raw:
            shutil.rmtree(folder)

    for name, frames in outputs.items():
        df = pd.concat(frames, ignore_index=True)
        if name == "quality":
            df.to_csv(OUT_DIR / "data_quality.csv", index=False)
            write_quality_report(df)
        else:
            df.to_parquet(OUT_DIR / f"{name}.parquet", index=False)
        print(f"wrote {name}: {len(df):,} rows")


if __name__ == "__main__":
    main()
