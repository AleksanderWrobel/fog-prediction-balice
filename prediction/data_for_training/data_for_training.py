# data for training

import numpy as np
import pandas as pd
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent))   # project folder

from data_scripts.data_import_from_sql import data_import

df = data_import()


# =====================================================================================
#  1. FEATURES FROM THE 48 h WINDOW – each given for several past moments
# =====================================================================================
cechy = ["MC", "GG", "WID", "POGB", "TEMP", "TPTR", "WLGW", "FWR", "KRWR", "NOG", "CLCM", "HPOD", "PPPM", "WO6G", "DEFICYT", # DEFICYT is calculated in the database (schema.sql), but it describes a state, not a change, so the values from a few hours ago are also informative
         "PM10"]

# How many hours back from time t (0 = now). The furthest possible is 48 h.
# 16 features × 9 moments = 144 columns in X
GODZINY_WSTECZ = [48, 24, 12, 6, 4, 3, 2, 1, 0]


# =====================================================================================
#  2. ADDITIONAL FEATURES – given only for time t, because they already describe the past or the future position of the Sun (they give the model some sense of time)
# =====================================================================================
# Divided into groups, so that they can be switched on and off during training (argument grupy below).
# Description of each feature: data_scripts/data_import_from_sql.py, columns 18–25 and 27–86.
# To the names from the list CECHY_HORYZONTU we add the horizon number: "EL_SLONCA_H" -> EL_SLONCA_H3 for the +3 h model.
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
    # List of columns from the chosen groups. grupy = None -> all, grupy = [] -> none (only features from the 48 h window).
    if grupy is None:
        grupy = list(GRUPY_CECH)

    # A model for one horizon gets one _H… column, model no. 6 (all horizons at once) gets all five.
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
#  3. BUILDING X AND Y
# =====================================================================================
# prediction_hour is the number of hours ahead for which the model needs data (to get the label):
# prediction_hour = 1, the label is whether there will be fog in 1 h
# prediction_hour = 2, the label is whether there will be fog in 2 h
# prediction_hour = 3, the label is whether there will be fog in 3 h
# prediction_hour = 4, the label is whether there will be fog in 4 h
# prediction_hour = 5, the label is whether there will be fog in 5 h
# prediction_hour = 6, the label is an array with fog for all five hours ahead [1h, 2h, 3h, 4h, 5h]


def _zbuduj(years, prediction_hour, grupy=None, godziny_wstecz=None, tylko_teraz=None):
    # Builds the column names, X and Y from the seasons September–March. years = season numbers: year 1 -> season September 2001 – March 2002 etc.
    #
    # Each season is a separate continuous piece of data (September–March), so the 48 h window never
    # jumps over the summer from one season to the next.
    #
    # Instead of a loop over samples (iloc in a loop = about 25 s) we cut out whole blocks of rows at once:
    # time t of sample i is row i + 48, so the rows A[48 - wstecz : 48 - wstecz + n] are the data
    # from "wstecz" hours ago for ALL n samples at once. We put the blocks side by side (np.hstack).

    if godziny_wstecz is None:
        godziny_wstecz = GODZINY_WSTECZ
    if min(godziny_wstecz) < 0 or max(godziny_wstecz) > 48:
        raise ValueError("godziny_wstecz muszą być w zakresie 0–48")     # negative number = looking into the future

    # tylko_teraz = features from the list "cechy" that the model gets only for time t, without values from a few hours ago
    if tylko_teraz is None:
        tylko_teraz = []
    nieznane = [cecha for cecha in tylko_teraz if cecha not in cechy]
    if nieznane:
        raise ValueError(f"tylko_teraz: tych nazw nie ma na liście cechy: {nieznane}")     # e.g. a typo

    z_okna = [cecha for cecha in cechy if cecha not in tylko_teraz]             # for each hour from godziny_wstecz
    z_chwili_t = [cecha for cecha in cechy if cecha in tylko_teraz]             # only for time t ...
    z_chwili_t += cechy_dodatkowe(prediction_hour, grupy)                       # ... just like the additional features

    # Names of the columns of X, e.g. "0-WID" = visibility now, "6-TPTR" = dew point 6 h ago.
    # The number before the hyphen = how many hours back from time t. Additional features and those from tylko_teraz always have "0-".
    nazwy_cech = [str(wstecz) + "-" + cecha for wstecz in godziny_wstecz for cecha in z_okna]
    nazwy_cech += ["0-" + cecha for cecha in z_chwili_t]

    X_list = []
    Y_list = []

    for year in years:
        sezon = df.loc[((df["ROK"] == (2000 + year)) & (df["MC"] > 8)) | ((df["ROK"] == (2001 + year)) & (df["MC"] < 4))]
        A = sezon[z_okna].to_numpy(dtype=float)          # whole season -> numpy array, ONCE (instead of iloc in every iteration)
        D = sezon[z_chwili_t].to_numpy(dtype=float)

        # Number of samples. We subtract 53 = 48 h of the window + 5 h of the furthest label, so that every model (+1 … +5 h)
        # gets the same range of samples and we do not go outside the array.
        n = len(A) - 53

        bloki = [A[48 - wstecz : 48 - wstecz + n] for wstecz in godziny_wstecz]
        X_list.append(np.hstack(bloki + [D[48 : 48 + n]]))

        # Label: fog (WID <= 3) at hour t + prediction_hour
        wid = sezon["WID"].to_numpy(dtype=float)
        if prediction_hour < 6:
            Y_list.append((wid[48 + prediction_hour : 48 + prediction_hour + n] <= 3).astype(int))
        else:
            Y_list.append(np.column_stack([wid[48 + z : 48 + z + n] <= 3 for z in range(1, 6)]).astype(int))

    # X -> shape (number of samples, number of features), i.e. row = one sample, column = a feature at a given moment,
    # Y -> shape (number of samples) or (number of samples, 5) for prediction_hour = 6.
    return nazwy_cech, np.concatenate(X_list), np.concatenate(Y_list)




# =====================================================================================
#  4. FUNCTIONS TO IMPORT IN THE TRAINING SCRIPTS
# =====================================================================================
# Each returns: nazwy_cech, X, Y. Examples:
#   training_data(1)                                      all features (default)
#   training_data(1, grupy=[])                            only the 144 columns from the 48 h window, without additional features
#   training_data(3, grupy=["slonce", "tendencje"])       48 h window + two chosen groups
#   training_data(3, godziny_wstecz=[3, 1, 0])            window reduced to t−3, t−1 and t + all groups
#   training_data(3, tylko_teraz=["KRWR", "MC", "GG"])    these three features only for time t, the other window features unchanged
# IMPORTANT: training, validation and test have to get THE SAME values of grupy, godziny_wstecz and tylko_teraz.


# Training data: from September 2001 to March 2019 (18 seasons)

def training_data(prediction_hour, grupy=None, godziny_wstecz=None, tylko_teraz=None):
    nazwy_cech, X_data, Y_data = _zbuduj(range(1, 19), prediction_hour, grupy, godziny_wstecz, tylko_teraz)

    # Shuffling the samples (X and Y with the same seed -> the same permutation, so the X–Y pairs stay together).
    # For trees (GBDT) the order of the samples hardly matters, but it does no harm.
    np.random.default_rng(42).shuffle(X_data)
    np.random.default_rng(42).shuffle(Y_data)

    return nazwy_cech, pd.DataFrame(X_data, columns=nazwy_cech), Y_data


# Validation data: from September 2019 to March 2023 (4 seasons)

def validation_data(prediction_hour, grupy=None, godziny_wstecz=None, tylko_teraz=None):
    nazwy_cech, X_data, Y_data = _zbuduj(range(19, 23), prediction_hour, grupy, godziny_wstecz, tylko_teraz)

    return nazwy_cech, pd.DataFrame(X_data, columns=nazwy_cech), Y_data


# Test data: from September 2023 to March 2025 (2 seasons)

def test_data(prediction_hour, grupy=None, godziny_wstecz=None, tylko_teraz=None):
    nazwy_cech, X_data, Y_data = _zbuduj(range(23, 25), prediction_hour, grupy, godziny_wstecz, tylko_teraz)

    return nazwy_cech, pd.DataFrame(X_data, columns=nazwy_cech), Y_data

