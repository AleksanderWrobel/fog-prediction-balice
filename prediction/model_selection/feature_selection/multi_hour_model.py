# multi hour model

import time
start = time.perf_counter()

from BDT_model_for_testing import multi_output_bdt_model

import os
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent))   # prediction folder (for data_for_training)
FOLDER_WYNIKOW = Path(__file__).resolve().parent.parent   # model_selection: all CSV files with results are here

from data_for_training.data_for_training import training_data, validation_data, test_data, GRUPY_CECH

import numpy as np
from sklearn.metrics import brier_score_loss


nazwa_cech, X_tr, Y_tr = training_data(6)
_, X_val, Y_val = validation_data(6)


wyniki_all_param = []
for ziarno in [1, 2, 3]:
    model = multi_output_bdt_model(ziarno)
    model.fit(X_tr, Y_tr,  eval_set=[(X_val, Y_val)], verbose=False)

    # we calculate the Brier score for hours 1-5 ahead
    p = model.predict_proba(X_val)          # shape (n, 5): column k = P(fog) at +(k+1) h
    wyniki_all_param.append([brier_score_loss(Y_val[:, k], p[:, k]) for k in range(5)])
    print(f"ziarno {ziarno}: drzewa {model.best_iteration}", flush=True)

wyniki_all_param = np.array(wyniki_all_param)                   # (3 seeds, 5 horizons)
BS_ref = wyniki_all_param.mean(axis=0)                          # (5,): Brier score of the default joint model for +1 … +5 h (mean over seeds)
print("Brier odniesienia: " + "  ".join(f"+{k + 1} h {BS_ref[k]:.5f}" for k in range(5)), flush=True)


# Description of the groups: GRUPY_CECH in data_for_training.py. The model always gets the features from the list "cechy" (WID, TEMP, DEFICYT, ...),
# the set of groups only decides which additional features we add to them.
zestawy_grup = [
    None,                                                                                              # all 12 groups
    [],                                                                                                # none, only features from the window

    # Everything except the three newest groups (trend_widzialnosci, warunki_mgly, wczoraj)
    ["widzialnosc_m", "tendencje", "slonce", "historia", "wiatr_chmury", "pogoda_flagi",
     "zmiany_temp", "zmiany_widz", "zmiany_chmur"],

    # As above, but without the changes in 1-3 h
    ["widzialnosc_m", "tendencje", "slonce", "historia", "wiatr_chmury", "pogoda_flagi"],

    # Core (4 groups) and the core with single groups added
    ["widzialnosc_m", "tendencje", "slonce", "historia"],                                              # core
    ["widzialnosc_m", "tendencje", "slonce", "historia", "wiatr_chmury"],
    ["widzialnosc_m", "tendencje", "slonce", "historia", "pogoda_flagi"],
    ["widzialnosc_m", "tendencje", "slonce", "historia", "zmiany_temp", "zmiany_widz", "zmiany_chmur"],
    ["widzialnosc_m", "tendencje", "slonce", "historia", "trend_widzialnosci"],
    ["widzialnosc_m", "tendencje", "slonce", "historia", "warunki_mgly", "wczoraj"],

    # Sets smaller than the core
    ["widzialnosc_m", "slonce", "historia"],
    ["widzialnosc_m", "historia"],
    ["tendencje", "slonce", "historia"],                                                               # core without widzialnosc_m
    ["widzialnosc_m", "tendencje", "historia"],                                                        # core without slonce
    ["widzialnosc_m", "tendencje", "slonce"],                                                          # core without historia
]

# All groups except one (12 sets): if the BSS falls below 0, the group left out was needed
for pominieta in GRUPY_CECH:
    zestawy_grup.append([grupa for grupa in GRUPY_CECH if grupa != pominieta])

# We do not calculate the "only one group" sets: in the LightGBM searches (+1 … +5 h) all of them were clearly worse.

# How many hours back from time t (0 = now) the model sees the window features.
# Only short windows: in the LightGBM searches the windows with 12, 24 and 48 h were the worst at every horizon.
zestawy_godzin_wstecz = [
    [6, 3, 1, 0],
    [3, 2, 1, 0],
    [2, 1, 0],
    [1, 0],
    [0],                                # only now
]

# Features from the list "cechy" that the model gets only for time t, without values from a few hours ago.
# Three variants: for LightGBM, restricting 8–12 features was the best (+2 … +5 h) or changed nothing (+1 h).
zestawy_tylko_teraz = [
    [],                                                                     # no restriction, all features from the whole window
    ["MC", "GG", "KRWR", "WO6G", "PPPM", "POGB", "PM10", "CLCM"],           # 8 features only from time t
    ["MC", "GG", "KRWR", "WO6G", "PPPM", "POGB", "PM10", "CLCM",            # 12 features: past values are now left only for
     "TPTR", "WLGW", "FWR", "NOG"],                                         # WID, DEFICYT, TEMP and HPOD
]

PELNE_OKNO = [48, 24, 12, 6, 4, 3, 2, 1, 0]

# List of all combinations. The first one is exactly the reference model (all groups, full window, no restrictions),
# so its Mean_BSS has to be about 0 – this checks that everything is calculated correctly.
kombinacje = [(None, PELNE_OKNO, [])]
for tylko_teraz in zestawy_tylko_teraz:
    for grupy in zestawy_grup:
        for godziny_wstecz in zestawy_godzin_wstecz:
            # With time t alone tylko_teraz changes nothing, so we do not calculate the same model several times
            if godziny_wstecz == [0] and tylko_teraz != []:
                continue
            kombinacje.append((grupy, godziny_wstecz, tylko_teraz))


# Resuming: combinations already saved in wyniki_multi_hour.csv are skipped, so an interrupted script can simply be run again.
# Row of the file: Mean_BSS;BSS_1h;…;BSS_5h;godziny_wstecz;grupy;tylko_teraz – the last three fields describe the combination.
PLIK_WYNIKOW = FOLDER_WYNIKOW / "wyniki_multi_hour.csv"
zrobione = set()
if os.path.exists(PLIK_WYNIKOW):
    with open(PLIK_WYNIKOW, encoding="utf-8") as plik:
        for linia in plik:
            pola = linia.rstrip("\n").split(";")
            zrobione.add((pola[-3], pola[-2], pola[-1]))
print(f"Kombinacji: {len(kombinacje)}, już policzone: {len(zrobione)}", flush=True)


BSS_tabel = []

for grupy, godziny_wstecz, tylko_teraz in kombinacje:

    if (str(godziny_wstecz), str(grupy), str(tylko_teraz)) in zrobione:
        continue

    nazwa_cech, X_tr, Y_tr = training_data(6, grupy = grupy, godziny_wstecz = godziny_wstecz, tylko_teraz = tylko_teraz)
    _, X_val, Y_val = validation_data(6, grupy = grupy, godziny_wstecz = godziny_wstecz, tylko_teraz = tylko_teraz)

    wyniki = []
    for ziarno in [1, 2, 3]:
        model = multi_output_bdt_model(ziarno)
        model.fit(X_tr, Y_tr,  eval_set=[(X_val, Y_val)], verbose=False)

        p = model.predict_proba(X_val)          # shape (n, 5): column k = P(fog) at +(k+1) h
        wyniki.append([brier_score_loss(Y_val[:, k], p[:, k]) for k in range(5)])

    wyniki = np.array(wyniki)                   # (3 seeds, 5 horizons)
    BS_now = wyniki.mean(axis=0)                # (5,): mean over seeds
    BSS_h = 1 - BS_now / BS_ref                 # (5,): BSS separately for each horizon, each relative to its own reference
    Mean_BSS = BSS_h.mean()                     # mean of the 5 horizons, each with the same weight. The LARGER, the better

    BSS_tabel.append([Mean_BSS, grupy, godziny_wstecz, tylko_teraz])

    # saved after every combination, so that nothing is lost
    print(f"{len(BSS_tabel)}  {Mean_BSS:+.4f}  [" + " ".join(f"{b:+.4f}" for b in BSS_h) + f"]  {godziny_wstecz}  {grupy}  {tylko_teraz}", flush=True)
    with open(PLIK_WYNIKOW, "a", encoding="utf-8") as plik:
        plik.write(f"{Mean_BSS};{';'.join(str(b) for b in BSS_h)};{godziny_wstecz};{grupy};{tylko_teraz}\n")


koniec = time.perf_counter()
print(f"Czas: {koniec - start:.2f} s")

