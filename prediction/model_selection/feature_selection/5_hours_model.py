# In this file we train the testing model on different sets of features and calculate the BSS of each one, to find the best set of features for this horizon

import time
start = time.perf_counter()


from BDT_model_for_testing import bds_model
from brier_score import brier_scores

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent))   # prediction folder (for data_for_training)
FOLDER_WYNIKOW = Path(__file__).resolve().parent.parent   # model_selection: all CSV files with results are here

from data_for_training.data_for_training import training_data, validation_data, test_data, GRUPY_CECH

import numpy as np
from sklearn.metrics import brier_score_loss
import lightgbm as lgb


# Now we go through different combinations of features and check how well the model does with each of them

brier_klim, brier_pers, brier_reg, brier_all_param = brier_scores(5)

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

# Only one group (12 sets): compare with grupy = [] to see how much this group gives on its own
for grupa in GRUPY_CECH:
    zestawy_grup.append([grupa])

# How many hours back from time t (0 = now) the model sees the window features
zestawy_godzin_wstecz = [
    [48, 24, 12, 6, 4, 3, 2, 1, 0],     # full window. Together with grupy = None this is exactly the reference model, so the BSS has to be 0
    [24, 6, 3, 1, 0],                   # with the previous day
    [24, 3, 1, 0],
    [12, 6, 3, 1, 0],
    [6, 3, 1, 0],
    [3, 2, 1, 0],
    [3, 1, 0],
    [2, 1, 0],
    [1, 0],
    [0],                                # only now
]

# Features from the list "cechy" that the model gets only for time t, without values from a few hours ago.
# Each set contains the previous one and adds more features, so we can see when the result starts to get worse.
zestawy_tylko_teraz = [
    [],                                                                     # no restriction, all features from the whole window
    ["MC", "GG"],                                                           # the same clock repeated for every hour
    ["MC", "GG", "KRWR"],                                                   # + wind direction
    ["MC", "GG", "KRWR", "WO6G", "PPPM", "POGB"],                           # + precipitation in 6 h, pressure, weather code
    ["MC", "GG", "KRWR", "WO6G", "PPPM", "POGB", "PM10", "CLCM"],           # + dust and low clouds
    ["MC", "GG", "KRWR", "WO6G", "PPPM", "POGB", "PM10", "CLCM",            # past values are now left only for
     "TPTR", "WLGW", "FWR", "NOG"],                                         # WID, DEFICYT, TEMP and HPOD
]

BSS_tabel = []

import os
# Combinations already calculated in the previous run (saved in wyniki_5h.csv) – we skip them, so that an interrupted script can be resumed
zrobione = set()
if os.path.exists(FOLDER_WYNIKOW / "wyniki_5h.csv"):
    with open(FOLDER_WYNIKOW / "wyniki_5h.csv", encoding="utf-8") as plik:
        for linia in plik:
            _, godz, gr, tt = linia.rstrip("\n").split(";")
            zrobione.add((godz, gr, tt))
print(f"Już policzone: {len(zrobione)} kombinacji, te pomijamy", flush=True)

for tylko_teraz in zestawy_tylko_teraz:
    for grupy in zestawy_grup:
        for godziny_wstecz in zestawy_godzin_wstecz:

            # With time t alone tylko_teraz changes nothing, so we do not calculate the same model several times
            if godziny_wstecz == [0] and tylko_teraz != []:
                continue

            if (str(godziny_wstecz), str(grupy), str(tylko_teraz)) in zrobione:
                continue

            nazwa_cech, X_tr, Y_tr = training_data(5, grupy = grupy, godziny_wstecz = godziny_wstecz, tylko_teraz = tylko_teraz)
            _, X_val, Y_val = validation_data(5, grupy = grupy, godziny_wstecz = godziny_wstecz, tylko_teraz = tylko_teraz)


            wyniki = []
            for ziarno in [1, 2, 3]:
                model = bds_model(ziarno)
                model.fit(X_tr, Y_tr, eval_X=X_val, eval_y=Y_val, eval_metric="binary_logloss",
                        callbacks=[lgb.early_stopping(100, verbose=False)])
                
                p = model.predict_proba(X_val)[:, 1]
                wyniki.append(brier_score_loss(Y_val, p))

            brier = np.mean(wyniki)
            BSS = 1 - brier / brier_all_param

            BSS_tabel.append([BSS, grupy, godziny_wstecz, tylko_teraz])

            # saved after every combination, so that nothing is lost
            print(f"{len(BSS_tabel)}  {BSS:+.4f}  {godziny_wstecz}  {grupy}  {tylko_teraz}", flush=True)
            with open(FOLDER_WYNIKOW / "wyniki_5h.csv", "a", encoding="utf-8") as plik:
                plik.write(f"{BSS};{godziny_wstecz};{grupy};{tylko_teraz}\n")


BSS_tabel.sort(key=lambda w: -w[0])        # w[0] = BSS, from the best
print("\nNajlepsze 15:")
for BSS, grupy, godziny, tylko_teraz in BSS_tabel[:15]:
    print(f"{BSS:+.4f}  {godziny}  {grupy}  {tylko_teraz}")

'''
print(f"Brier score for klimatology: {brier_klim}")
print(f"Brier score for persystantion: {brier_pers}")
print(f"Brier score for logistic regression: {brier_reg}")
print(f"Brier score for bds model with all of parameters: {brier_all_param}")
'''


koniec = time.perf_counter()
print(f"Czas: {koniec - start:.2f} s")


