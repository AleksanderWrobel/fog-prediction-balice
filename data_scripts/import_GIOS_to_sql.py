# Import of hourly PM10 concentrations from GIOŚ (Kraków) into the SQLite database – table GIOS_PM10.
# The structure of the table is in schema.sql – this script only runs it and inserts the data.
# How to run (from any folder, e.g. from the main project folder):  python data_scripts/import_GIOS_to_sql.py
# Requires the openpyxl library (to read .xlsx files) – it is in environment.yml.
# Running time: about 2 minutes (.xlsx files are slow to read).
#
# NOTE: this script CHANGES baza.db – only the project maintainer runs it (rule from the README).
#
# -------------------------------------------------------------------------------------
#  WHERE THE DATA COME FROM AND WHAT THE SCRIPT DOES
# -------------------------------------------------------------------------------------
# Files raw_data/GIOŚ_PM10/YYYY_PM10_1g.xlsx from the GIOŚ measurement database
# (https://powietrze.gios.gov.pl/pjp/archives). One file = one year.
# The file is a "wide" table: row = hour, column = one measuring station, from all over Poland.
#
# We take the two stations in Kraków that measure PM10 every hour in the whole period 2003–2025:
#   - Kraków, Al. Krasińskiego (station next to a busy street, city centre) – no data in the whole of 2022,
#   - Kraków, ul. Bulwarowa (Nowa Huta, east of the city).
# PM10 in the database = mean of the stations that have a measurement at the given hour
# (if only one works – its value; if none – NULL).
#
# What to watch out for (and what the script corrects):
#   1. 2001–2002: GIOŚ has only DAILY means (files *_24g.xlsx) – we skip them, PM10 = NULL.
#   2. Time: GIOŚ gives the time in CET = UTC+1 all year round (no daylight saving time; every year has
#      a continuous 8760/8784 hours), and the hour is the END of the averaging period
#      ("01:00" = mean of 00:00–01:00 CET). IMGW gives the time in UTC.
#      We subtract 1 h -> UTC hour of the end of averaging. The value assigned to hour GG UTC
#      is the mean of the hour just BEFORE the IMGW observation, so we do not look into the future.
#   3. Time stamps sometimes contain fractions of a second (e.g. 03:00:00.005) – we round them to full hours.
#   4. The header has 3 rows (until 2015) or 6 rows (since 2016) – we look for the row "Kod stacji" (station code).
#   5. The station codes changed in 2015 – below is a list of both versions of the code for each station.
#   6. In some years the numbers are text with a comma ("78,3245") – we replace the comma with a dot.

import sqlite3
from pathlib import Path

import pandas as pd

# Paths are relative to the location of THIS file (as in import_IMGW_to_sql.py).
FOLDER = Path(__file__).resolve().parent                    # = data_scripts/
DANE = FOLDER.parent / "raw_data" / "GIOŚ_PM10"             # = <project>/raw_data/GIOŚ_PM10
SCHEMA = FOLDER / "schema.sql"
BAZA = FOLDER / "baza.db"

# Station codes: the old code (until 2014) and the new code (since 2015) are the same station.
STACJE = {
    "PM10_KRAS": ["MpKrakowWIOSAKra6117", "MpKrakAlKras"],   # Al. Krasińskiego
    "PM10_BULW": ["MpKrakowWIOSBulw6118", "MpKrakBulwar"],   # ul. Bulwarowa
}
ROK_OD = 2003          # GIOŚ has hourly data since this year


def wczytaj_rok(plik):
    """Returns a table with the columns CZAS_UTC, PM10_KRAS, PM10_BULW for one .xlsx file."""
    surowe = pd.read_excel(plik, header=None)

    # Row with the station codes (column 0 contains the text "Kod stacji")
    wiersz_kodow = surowe.index[surowe[0].astype(str).str.strip() == "Kod stacji"][0]
    kody = surowe.iloc[wiersz_kodow].astype(str).str.strip()

    # Data rows = those in which column 0 is a date (skips all header rows)
    czas = pd.to_datetime(surowe[0], errors="coerce", format="mixed")
    dane = surowe.loc[czas.notna()]
    czas = czas[czas.notna()]

    wynik = pd.DataFrame({
        # CET (UTC+1) -> UTC; round("h") removes fractions of a second from the time stamps
        "CZAS_UTC": czas.dt.round("h") - pd.Timedelta(hours=1),
    })
    for nazwa, warianty_kodu in STACJE.items():
        kolumny = kody.index[kody.isin(warianty_kodu)]
        if len(kolumny) == 0:          # the station did not measure in this year (e.g. Al. Krasińskiego in 2022)
            wynik[nazwa] = float("nan")
            continue
        tekst = dane[kolumny[0]].astype(str).str.replace(",", ".")
        wynik[nazwa] = pd.to_numeric(tekst, errors="coerce")   # empty / "nan" -> NaN
    return wynik


# 1. We read all years with hourly data
lata = []
for plik in sorted(DANE.glob("*_PM10_1g.xlsx")):
    if int(plik.name[:4]) < ROK_OD:
        continue
    rok = wczytaj_rok(plik)
    lata.append(rok)
    print(plik.name, len(rok), "godzin,",
          "braki: Krasińskiego", rok["PM10_KRAS"].isna().sum(), "| Bulwarowa", rok["PM10_BULW"].isna().sum())

df = pd.concat(lata, ignore_index=True)
df = df.drop_duplicates("CZAS_UTC").sort_values("CZAS_UTC")

# 2. Mean of the available stations (mean skips NaN; if both are NaN, the result is also NaN)
df["PM10"] = df[["PM10_KRAS", "PM10_BULW"]].mean(axis=1).round(1)

# 3. We split the time into ROK, MC, DZ, GG – as in the table IMGW, so that they can be joined
df["ROK"] = df["CZAS_UTC"].dt.year
df["MC"] = df["CZAS_UTC"].dt.month
df["DZ"] = df["CZAS_UTC"].dt.day
df["GG"] = df["CZAS_UTC"].dt.hour
df = df[["ROK", "MC", "DZ", "GG", "PM10_KRAS", "PM10_BULW", "PM10"]]
df = df.astype(object).where(df.notna(), None)      # NaN -> None, so that SQLite saves NULL

# 4. Saving to the database: we delete the old table GIOS_PM10 and create it again according to schema.sql.
#    The table IMGW stays untouched (schema.sql uses CREATE TABLE IF NOT EXISTS).
con = sqlite3.connect(BAZA)
con.execute("DROP TABLE IF EXISTS GIOS_PM10")
with open(SCHEMA, encoding="utf-8") as f:
    con.executescript(f.read())
con.executemany(
    "INSERT INTO GIOS_PM10 (ROK, MC, DZ, GG, PM10_KRAS, PM10_BULW, PM10) VALUES (?, ?, ?, ?, ?, ?, ?)",
    df.itertuples(index=False, name=None),
)
con.commit()
print("Zapisano", con.execute("SELECT COUNT(*) FROM GIOS_PM10").fetchone()[0], "godzin do tabeli GIOS_PM10")
con.close()
