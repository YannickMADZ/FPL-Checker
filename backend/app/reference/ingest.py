"""Ingestion des référentiels OACI (Doc 8643, 7910, 8585) et des fichiers complémentaires.

Usage : python -m app.reference.ingest [--db reference.duckdb]

Pipeline hors ligne : à relancer après toute modification des fichiers de data/.
L'API ne fait que lire la base produite.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pandas as pd

from ..config import get_settings

VALID_WAKE = {"L", "M", "H", "J"}
COUNTRY_ALIASES = {"RD Congo": "Rép. dém. du Congo"}


def _clean(s):
    return re.sub(r"\s+", " ", str(s)).strip() if pd.notna(s) else None


def load_aircraft_types(raw: Path) -> pd.DataFrame:
    df = pd.read_excel(raw / "doc8643_types.xlsx", usecols=[0, 1, 2], dtype=str)
    df.columns = ["designator", "model", "wake_raw"]
    df = df.dropna(subset=["designator"]).map(_clean)
    df["designator"] = df["designator"].str.upper()
    # Un type peut admettre plusieurs catégories (ex. BE20 : "L-M")
    df["wake_categories"] = df["wake_raw"].fillna("").str.upper().str.split(r"[-/,\s]+")
    bad = df[df["wake_categories"].apply(lambda c: not c or not set(c) <= VALID_WAKE)]
    if not bad.empty:
        raise ValueError(f"Catégories de sillage invalides dans le Doc 8643 :\n{bad}")
    if df["designator"].duplicated().any():
        raise ValueError(f"Types en double : {df[df['designator'].duplicated()]['designator'].tolist()}")
    return df[["designator", "model", "wake_categories"]]


def load_aerodromes(raw: Path, data: Path) -> pd.DataFrame:
    df = pd.read_excel(raw / "doc7910_aerodromes.xlsx", usecols=[0, 1, 2], dtype=str)
    df.columns = ["icao_code", "name", "country"]
    df = df.dropna(subset=["icao_code"]).map(_clean)
    df["icao_code"] = df["icao_code"].str.upper()
    df["country"] = df["country"].replace(COUNTRY_ALIASES)
    df["status"], df["status_reason"] = "ouvert", None

    st = pd.read_csv(data / "aerodromes_statut.csv", dtype=str).map(_clean)
    st = st.rename(columns={"nom": "name", "pays": "country", "statut": "status", "motif": "status_reason"})
    df = df[~df["icao_code"].isin(st["icao_code"])]
    df = pd.concat([df, st[["icao_code", "name", "country", "status", "status_reason"]]],
                   ignore_index=True)

    bad = df[~df["icao_code"].str.fullmatch(r"[A-Z]{4}")]
    if not bad.empty:
        raise ValueError(f"Codes OACI invalides :\n{bad}")
    if df["icao_code"].duplicated().any():
        raise ValueError(f"Codes en double : {df[df['icao_code'].duplicated()]['icao_code'].tolist()}")
    return df


def _pdf_text_layout(pdf: Path) -> str:
    if not shutil.which("pdftotext"):
        raise RuntimeError("pdftotext introuvable : installez poppler-utils (apt install poppler-utils)")
    return subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True,
                          text=True, check=True).stdout


def load_operators(raw: Path, data: Path) -> pd.DataFrame:
    rows = []
    for line in _pdf_text_layout(raw / "doc8585_exploitants.pdf").splitlines():
        m = re.match(r"^([A-Z0-9]{3})\s{2,}(.+)$", line)
        if not m:
            continue
        parts = re.split(r"\s{3,}", m.group(2).strip())
        rows.append({"designator": m.group(1), "name": parts[0],
                     "telephony": parts[1] if len(parts) > 1 else None})
    df = pd.DataFrame(rows)
    extra = pd.read_csv(data / "exploitants_complement.csv", dtype=str).map(_clean)
    return pd.concat([df, extra], ignore_index=True).drop_duplicates("designator", keep="last")


def load_state_callsigns(data: Path) -> pd.DataFrame:
    df = pd.read_csv(data / "indicatifs_etat.csv", dtype=str).map(_clean)
    df["prefixe"] = df["prefixe"].str.upper()
    return df.rename(columns={"prefixe": "prefix", "pays": "country"})


def load_firs(data: Path) -> pd.DataFrame:
    """Liste initiale (non exhaustive) des FIR proposées pour EET/ (cahier des charges §3.7)."""
    df = pd.read_csv(data / "fir_eet.csv", dtype=str).map(_clean)
    df["icao_code"] = df["icao_code"].str.upper()
    bad = df[~df["icao_code"].str.fullmatch(r"[A-Z]{4}")]
    if not bad.empty:
        raise ValueError(f"Indicateurs de FIR invalides :\n{bad}")
    return df.drop_duplicates("icao_code")


def run(db_path: Path | None = None) -> dict[str, int]:
    s = get_settings()
    raw, data = s.data_dir / "raw", s.data_dir
    db_path = Path(db_path or s.reference_db)
    types, aeros = load_aircraft_types(raw), load_aerodromes(raw, data)
    ops, states = load_operators(raw, data), load_state_callsigns(data)
    fir_df = load_firs(data)

    tmp = db_path.with_suffix(".tmp.duckdb")
    tmp.unlink(missing_ok=True)
    con = duckdb.connect(str(tmp))
    con.execute("""
        CREATE TABLE aircraft_types (designator VARCHAR PRIMARY KEY, model VARCHAR,
                                     wake_categories VARCHAR[]);
        CREATE TABLE aerodromes (icao_code VARCHAR PRIMARY KEY, name VARCHAR, country VARCHAR,
                                 status VARCHAR, status_reason VARCHAR);
        CREATE TABLE operators (designator VARCHAR PRIMARY KEY, name VARCHAR, telephony VARCHAR);
        CREATE TABLE state_callsigns (prefix VARCHAR PRIMARY KEY, country VARCHAR);
        CREATE TABLE firs (icao_code VARCHAR PRIMARY KEY, comment VARCHAR);
        CREATE TABLE metadata (key VARCHAR PRIMARY KEY, value VARCHAR);
    """)
    con.execute("INSERT INTO aircraft_types SELECT * FROM types")
    con.execute("INSERT INTO aerodromes SELECT icao_code, name, country, status, status_reason FROM aeros")
    con.execute("INSERT INTO operators SELECT designator, name, telephony FROM ops")
    con.execute("INSERT INTO state_callsigns SELECT prefix, country FROM states")
    con.execute("INSERT INTO firs SELECT icao_code, commentaire FROM fir_df")
    con.execute("INSERT INTO metadata VALUES ('loaded_at', ?)", [datetime.now(timezone.utc).isoformat()])
    counts = {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
              for t in ["aircraft_types", "aerodromes", "operators", "state_callsigns", "firs"]}
    con.close()
    tmp.replace(db_path)  # remplacement atomique : l'API ne lit jamais une base à moitié écrite
    return counts


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db", type=Path, default=None)
    for table, n in run(ap.parse_args().db).items():
        print(f"{table:16s} {n} lignes")


if __name__ == "__main__":
    main()
