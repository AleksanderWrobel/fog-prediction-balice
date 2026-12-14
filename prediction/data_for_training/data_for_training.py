# data for training

import numpy as np
import pandas as pd
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent))   # folder projektu

from data_scripts.data_import_from_sql import data_import

df = data_import()


# =====================================================================================
#  1. CECHY Z OKNA 48 h – każda podawana dla kilku chwil wstecz
# =====================================================================================
cechy = ["MC", "GG", "WID", "POGB", "TEMP", "TPTR", "WLGW", "FWR", "KRWR", "NOG", "CLCM", "HPOD", "PPPM", "WO6G", "DEFICYT", # DEFICYT wyliczany w bazie (schema.sql), ale opisuje stan, a nie zmianę, więc wartości sprzed kilku godzin też coś mówią
         "PM10"]

# Ile godzin wstecz od chwili t (0 = teraz). Najdalej można sięgnąć 48 h.
# 16 cech × 9 chwil = 144 kolumny w X
GODZINY_WSTECZ = [48, 24, 12, 6, 4, 3, 2, 1, 0]


# =====================================================================================
#  2. CECHY DODATKOWE – podawane tylko dla chwili t, bo same opisują przeszłość lub przyszłe położenie Słońca (dają modelowi poewną koncepcję czasu)
# =====================================================================================
# Podzielone na grupy, żeby dało się je włączać i wyłączać przy treningu (argument grupy niżej).
# Opis każdej cechy: data_scripts/data_import_from_sql.py, kolumny 18–25 i 27–86.
# Do nazw z listy CECHY_HORYZONTU dopisujemy numer horyzontu: "EL_SLONCA_H" -> EL_SLONCA_H3 dla modelu na +3 h.
GRUPY_CECH = {
    "zmiany_temp":   ["DT_1H", "DT_3H", "D_DEFICYT_2H"],
    "zmiany_widz":   ["DWID_1H", "DWID_3H"],
    "zmiany_chmur":  ["D_NOG_1H", "D_HPOD_1H", "NIEBO_NIEWIDOCZNE"],
    "widzialnosc_m": ["WIDO"],
    "tendencje":     ["DTPTR_1H", "DTPTR_3H", "DTPTR_6H", "DPPPM_3H", "DPPPM_12H", "DPPPM_24H",
                      "DEFICYT_PROGN_H", "DT_WCZORAJ_H", "DT_OD_ZACHODU"],
    "slonce":        ["EL_SLONCA", "EL_SLONCA_H", "OD_ZACHODU_H", "DO_WSCHODU_H"],
    "wiatr_chmury":  ["WIATR_U", "WIATR_V", "WIATR_ZMIENNY", "WIATR_U_6H", "WIATR_V_6H", "FWR_6H", "NOG_6H"],
    "pogoda_flagi":  ["POGB_ZAMGLENIE", "POGB_PLYTKA_MGLA", "POGB_MGLA_OST_1H", "POGB_MGLA",
                      "POGB_MGLA_RZEDNIE", "POGB_MGLA_GESTNIEJE", "POGB_DYM", "POGB_OPAD"],
    "historia":      ["MGLA_TRWA_H", "OD_MGLY_H", "MGLA_24H", "OD_OPADU_H"],
    "trend_widzialnosci": ["WIDO_ILORAZ_1H", "WIDO_ILORAZ_3H", "WIDO_MIN_6H"],
    "warunki_mgly":  ["NASYCENIE_TRWA_H", "CHLODZENIE_H"],
    "wczoraj":       ["MGLA_WCZORAJ_H", "DEFICYT_WCZORAJ_H"],
}
CECHY_HORYZONTU = ["EL_SLONCA_H", "DEFICYT_PROGN_H", "DT_WCZORAJ_H", "MGLA_WCZORAJ_H", "DEFICYT_WCZORAJ_H"]


def cechy_dodatkowe(prediction_hour, grupy=None):
    # Lista kolumn z wybranych grup. grupy = None -> wszystkie, grupy = [] -> żadna (tylko cechy z okna 48 h).
    if grupy is None:
        grupy = list(GRUPY_CECH)

    # Model na jeden horyzont dostaje jedną kolumnę _H…, model nr 6 (wszystkie horyzonty naraz) – wszystkie pięć.
    horyzonty = [prediction_hour] if prediction_hour < 6 else [1, 2, 3, 4, 5]

    lista = []
    for grupa in grupy:
        for cecha in GRUPY_CECH[grupa]:
            if cecha in CECHY_HORYZONTU:
                lista += [cecha + str(h) for h in horyzonty]
            else:
                lista.append(cecha)
    return lista


# =====================================================================================
#  3. BUDOWANIE X i Y
# =====================================================================================
# prediction_hour, jest to ilość godzin, na ile model potrzebuje danych w przód (w celu wyciągnięcia etykiety):
# prediction_hour = 1, etykieta to czy mgła zajdzie za 1 h
# prediction_hour = 2, etykieta to czy mgła zajdzie za 2 h
# prediction_hour = 3, etykieta to czy mgła zajdzie za 3 h
# prediction_hour = 4, etykieta to czy mgła zajdzie za 4 h
# prediction_hour = 5, etykieta to czy mgła zajdzie za 5 h
# prediction_hour = 6, etykieta to tablica, w której mamy przewidywanie mgły w przód na wszystkie pięc godzin [1h, 2h, 3h, 4h, 5h]


def _zbuduj(years, prediction_hour, grupy=None, godziny_wstecz=None, tylko_teraz=None):
    # Buduje nazwy kolumn, X i Y z sezonów IX–III. years = numery sezonów: rok 1 -> sezon IX 2001 – III 2002 itd.
    #
    # Każdy sezon jest osobnym ciągłym kawałkiem danych (IX–III), więc okno 48 h nigdy
    # nie przeskakuje przez lato z jednego sezonu do drugiego.
    #
    # Zamiast pętli po próbkach (iloc w pętli = ok. 25 s) wycinamy od razu całe bloki wierszy:
    # chwila t próbki i to wiersz i + 48, więc wiersze A[48 - wstecz : 48 - wstecz + n] to dane
    # sprzed "wstecz" godzin dla WSZYSTKICH n próbek naraz. Bloki stawiamy obok siebie (np.hstack).

    if godziny_wstecz is None:
        godziny_wstecz = GODZINY_WSTECZ
    if min(godziny_wstecz) < 0 or max(godziny_wstecz) > 48:
        raise ValueError("godziny_wstecz muszą być w zakresie 0–48")     # liczba ujemna = zaglądanie w przyszłość

    # tylko_teraz = cechy z listy "cechy", które model ma dostać tylko dla chwili t, bez wartości sprzed kilku godzin
    if tylko_teraz is None:
        tylko_teraz = []
    nieznane = [cecha for cecha in tylko_teraz if cecha not in cechy]
    if nieznane:
        raise ValueError(f"tylko_teraz: tych nazw nie ma na liście cechy: {nieznane}")     # np. literówka

    z_okna = [cecha for cecha in cechy if cecha not in tylko_teraz]             # dla każdej godziny z godziny_wstecz
    z_chwili_t = [cecha for cecha in cechy if cecha in tylko_teraz]             # tylko dla chwili t ...
    z_chwili_t += cechy_dodatkowe(prediction_hour, grupy)                       # ... tak samo jak cechy dodatkowe

    # Nazwy kolumn X, np. "0-WID" = widzialność teraz, "6-TPTR" = punkt rosy 6 h temu.
    # Liczba przed myślnikiem = ile godzin wstecz od chwili t. Cechy dodatkowe i te z tylko_teraz mają zawsze "0-".
    nazwy_cech = [str(wstecz) + "-" + cecha for wstecz in godziny_wstecz for cecha in z_okna]
    nazwy_cech += ["0-" + cecha for cecha in z_chwili_t]

    X_list = []
    Y_list = []

    for year in years:
        sezon = df.loc[((df["ROK"] == (2000 + year)) & (df["MC"] > 8)) | ((df["ROK"] == (2001 + year)) & (df["MC"] < 4))]
        A = sezon[z_okna].to_numpy(dtype=float)          # cały sezon -> tablica numpy, RAZ (zamiast iloc w każdej iteracji)
        D = sezon[z_chwili_t].to_numpy(dtype=float)

        # Liczba próbek. Odejmujemy 53 = 48 h okna + 5 h najdalszej etykiety, żeby każdy model (+1 … +5 h)
        # dostawał taki sam zakres próbek i żeby nie wychodzić poza tablicę.
        n = len(A) - 53

        bloki = [A[48 - wstecz : 48 - wstecz + n] for wstecz in godziny_wstecz]
        X_list.append(np.hstack(bloki + [D[48 : 48 + n]]))

        # Etykieta: mgła (WID <= 3) w godzinie t + prediction_hour
        wid = sezon["WID"].to_numpy(dtype=float)
        if prediction_hour < 6:
            Y_list.append((wid[48 + prediction_hour : 48 + prediction_hour + n] <= 3).astype(int))
        else:
            Y_list.append(np.column_stack([wid[48 + z : 48 + z + n] <= 3 for z in range(1, 6)]).astype(int))

    # X -> o kształcie (liczba próbek, liczba cech), czyli wiersz = jedna próbka, kolumna = cecha z danej chwili,
    # Y -> o kształcie (liczba próbek) albo (liczba próbek, 5) dla prediction_hour = 6.
    return nazwy_cech, np.concatenate(X_list), np.concatenate(Y_list)




# =====================================================================================
#  4. FUNKCJE DO IMPORTOWANIA W SKRYPTACH TRENINGOWYCH
# =====================================================================================
# Każda zwraca: nazwy_cech, X, Y. Przykłady:
#   training_data(1)                                      wszystkie cechy (domyślnie)
#   training_data(1, grupy=[])                            tylko 144 kolumny z okna 48 h, bez cech dodatkowych
#   training_data(3, grupy=["slonce", "tendencje"])       okno 48 h + dwie wybrane grupy
#   training_data(3, godziny_wstecz=[3, 1, 0])            okno zmniejszone do t−3, t−1 i t + wszystkie grupy
#   training_data(3, tylko_teraz=["KRWR", "MC", "GG"])    te trzy cechy tylko dla chwili t, reszta cech z okna bez zmian
# WAŻNE: trening, walidacja i test muszą dostać TE SAME wartości grupy, godziny_wstecz i tylko_teraz.


# Training data to okres od września 2001 do marca 2019 (18 sezonów)

def training_data(prediction_hour, grupy=None, godziny_wstecz=None, tylko_teraz=None):
    nazwy_cech, X_data, Y_data = _zbuduj(range(1, 19), prediction_hour, grupy, godziny_wstecz, tylko_teraz)

    # Tasowanie próbek (X i Y tym samym ziarnem -> ta sama permutacja, więc pary X–Y się nie rozjeżdżają).
    # Dla drzew (GBDT) kolejność próbek praktycznie nie ma znaczenia, ale nie szkodzi.
    np.random.default_rng(42).shuffle(X_data)
    np.random.default_rng(42).shuffle(Y_data)

    return nazwy_cech, pd.DataFrame(X_data, columns=nazwy_cech), Y_data


# Validation data to okres od września 2019 do marca 2023 (4 sezony)

def validation_data(prediction_hour, grupy=None, godziny_wstecz=None, tylko_teraz=None):
    nazwy_cech, X_data, Y_data = _zbuduj(range(19, 23), prediction_hour, grupy, godziny_wstecz, tylko_teraz)

    return nazwy_cech, pd.DataFrame(X_data, columns=nazwy_cech), Y_data


# Testing data to okres od września 2023 do marca 2025 (2 sezony)

def test_data(prediction_hour, grupy=None, godziny_wstecz=None, tylko_teraz=None):
    nazwy_cech, X_data, Y_data = _zbuduj(range(23, 25), prediction_hour, grupy, godziny_wstecz, tylko_teraz)

    return nazwy_cech, pd.DataFrame(X_data, columns=nazwy_cech), Y_data

