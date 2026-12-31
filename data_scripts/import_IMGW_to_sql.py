# Import of the IMGW SYNOP observations (Kraków-Balice) into the SQLite database.
# The structure of the tables is in schema.sql – this script only runs it and inserts the data.
# How to run (from any folder, e.g. from the main project folder):  python data_scripts/import_IMGW_to_sql.py

import csv
import sqlite3
from pathlib import Path

# Paths are relative to the location of THIS file, not to the folder from which we run the script.
# Thanks to that the script works from any folder and always finds the right database.
FOLDER = Path(__file__).resolve().parent                            # = data_scripts/
DANE = FOLDER.parent / "raw_data" / "IMGW_PIB_dane_terminowe_SYNOP"     # = <project>/raw_data/...
SCHEMA = FOLDER / "schema.sql"                                      # = data_scripts/schema.sql
BAZA = FOLDER / "baza.db"                                           # = data_scripts/baza.db

# 1. Names of the 107 CSV columns from s_t_format.txt (the CSV files have no header)
KOLUMNY = []        # list for the column names, in the same order as in the CSV files
with open(DANE / "s_t_format.txt", encoding="cp1250") as f:
    for linia in f:
        if linia.strip():                       # skip empty lines
            KOLUMNY.append(linia.split()[0])    # first word of the line = short name of the column
            if KOLUMNY[-1] == "WCIPR":          # last column, after it there are only descriptions
                break
assert len(KOLUMNY) == 107

# 2. We open the database (if it does not exist, SQLite creates it)
con = sqlite3.connect(BAZA)

# 3. We delete the old table IMGW and create it again according to schema.sql.
#    CREATE TABLE IF NOT EXISTS alone does not change an existing table, so without DROP
#    changes of columns in schema.sql (e.g. HPON -> HPOD) would not reach the database.
#    The table IMGW is read again in full from the CSV files anyway, so we lose nothing.
#    Other tables (if there are any) stay untouched.
con.execute("DROP TABLE IF EXISTS IMGW")
with open(SCHEMA, encoding="utf-8") as f:
    con.executescript(f.read())

# 4. We ask the database which columns the table IMGW has -> ['ROK', 'MC', 'DZ', 'GG', 'WID', ...]
POLA = [kol[1] for kol in con.execute("PRAGMA table_info(IMGW)")]


def liczba(tekst):
    try:
        return float(tekst)
    except ValueError:      # "" or text, e.g. "/"
        return None


sql = f"INSERT INTO IMGW ({', '.join(POLA)}) VALUES ({', '.join('?' * len(POLA))})"

# 5. We read all files one by one
for plik in sorted(DANE.glob("s_t_566_*.csv")):
    wiersze = []
    with open(plik, encoding="cp1250", newline="") as f:
        for r in csv.reader(f):
            w = dict(zip(KOLUMNY, r))           # {'ROK': '2010', 'TEMP': '-.3', ...}
            wartosci = []
            for p in POLA:
                v = liczba(w[p])
                status = w.get("W" + p, "").strip()     # e.g. WTEMP; not every field has a status
                if status == "8":
                    v = None        # no measurement
                elif status == "9":
                    v = 0.0         # no phenomenon
                wartosci.append(v)
            wiersze.append(wartosci)
    con.executemany(sql, wiersze)
    print(plik.name, len(wiersze))

con.commit()
con.close()
