# multi output model – choosing the learning rate for the joint XGBoost model (all horizons +1 … +5 h at once)

import os
import sys
import time
from pathlib import Path
start = time.perf_counter()

sys.path.append(str(Path(__file__).resolve().parent.parent.parent))   # prediction folder (for data_for_training)
FOLDER_WYNIKOW = Path(__file__).resolve().parent.parent   # model_selection: all CSV files with results are here


# put the best set found here (wyniki_multi_hour.csv)
grupa = ['widzialnosc_m', 'tendencje', 'slonce', 'historia', 'trend_widzialnosci']   # filled in automatically: the best set from wyniki_multi_hour.csv, Mean_BSS = +0.0313
godziny_wstecz = [1, 0]   # filled in automatically: the best set from wyniki_multi_hour.csv, Mean_BSS = +0.0313
tylko_teraz = []   # filled in automatically: the best set from wyniki_multi_hour.csv, Mean_BSS = +0.0313

# The best hyperparameters from wyniki_multi_hour_hiperparametry.csv. Written ONCE and used both in the reference model
# and in the loop over learning rates, so that both certainly have the same settings.
HP = dict(
    max_leaves = 31,   # filled in automatically: the best from wyniki_multi_hour_hiperparametry.csv, Mean_BSS = +0.0041
    min_child_weight = 1,   # filled in automatically: the best from wyniki_multi_hour_hiperparametry.csv, Mean_BSS = +0.0041
    subsample = 1.0,   # filled in automatically: the best from wyniki_multi_hour_hiperparametry.csv, Mean_BSS = +0.0041
    colsample_bytree = 0.2,   # filled in automatically: the best from wyniki_multi_hour_hiperparametry.csv, Mean_BSS = +0.0041
    reg_lambda = 30,   # filled in automatically: the best from wyniki_multi_hour_hiperparametry.csv, Mean_BSS = +0.0041
)

# An empty set of past hours means zero columns in X – first fill in the winner of the feature search (wyniki_multi_hour.csv)
if not godziny_wstecz:
    raise ValueError("Uzupełnij grupa, godziny_wstecz i tylko_teraz najlepszym zestawem z wyniki_multi_hour.csv")

from data_for_training.data_for_training import training_data, validation_data

import numpy as np
from sklearn.metrics import brier_score_loss

import xgboost as xgb


nazwa_cech, X_tr, Y_tr = training_data(6, grupy = grupa, godziny_wstecz = godziny_wstecz, tylko_teraz = tylko_teraz)
_, X_val, Y_val = validation_data(6, grupy = grupa, godziny_wstecz = godziny_wstecz, tylko_teraz = tylko_teraz)


# Reference model: the best features and hyperparameters, learning rate 0.05 (the one with which they were chosen)
wyniki_with_the_best_params_and_hiperparams = []
for ziarno in [1, 2, 3]:
    model = xgb.XGBClassifier(
        tree_method="hist",
        eta = 0.05,
        n_estimators = 5000,
        multi_strategy = "multi_output_tree",
        grow_policy = "lossguide",
        random_state = ziarno,
        early_stopping_rounds = 100,
        max_depth = 0,
        **HP,
    )
    model.fit(X_tr, Y_tr,  eval_set=[(X_val, Y_val)], verbose=False)

    # Brier score for each of the 5 horizons
    p = model.predict_proba(X_val)          # shape (n, 5): column k = P(fog) at +(k+1) h
    wyniki_with_the_best_params_and_hiperparams.append([brier_score_loss(Y_val[:, k], p[:, k]) for k in range(5)])

wyniki_with_the_best_params_and_hiperparams = np.array(wyniki_with_the_best_params_and_hiperparams)                   # (3 seeds, 5 horizons)
BS_ref = wyniki_with_the_best_params_and_hiperparams.mean(axis=0)                          # (5,): Brier score of the tuned joint model with lr 0.05 for +1 … +5 h (mean over seeds)
print("Brier odniesienia: " + "  ".join(f"+{k + 1} h {BS_ref[k]:.5f}" for k in range(5)), flush=True)


# The same values as for LightGBM, so that both models can be shown on one plot
learning_rates = [0.001, 0.003, 0.005, 0.01, 0.02, 0.05, 0.1]


# Resuming: learning rates already saved in the file are skipped, so an interrupted script can simply be run again.
# Row of the file: Mean_BSS;BSS_1h;…;BSS_5h;mean_trees;max_trees;learning_rate – the learning rate is the last field.
PLIK_WYNIKOW = FOLDER_WYNIKOW / "wyniki_multi_hour_learning_rate.csv"
zrobione = set()
if os.path.exists(PLIK_WYNIKOW):
    with open(PLIK_WYNIKOW, encoding="utf-8") as plik:
        for linia in plik:
            zrobione.add(linia.rstrip("\n").split(";")[-1])
print(f"Już policzone: {len(zrobione)} z {len(learning_rates)} wartości learning rate", flush=True)


BSS_tabel = []

for learning_rate in learning_rates:

    if str(learning_rate) in zrobione:
        continue

    limit_drzew = int(200 / learning_rate)              # 0.001 → 200 000, 0.05 → 4000; early stopping decides when to stop
    cierpliwosc = max(100, int(1 / learning_rate))      # with a small lr we wait longer for an improvement

    wyniki = []
    drzewa = []         # number of trees chosen by early stopping for each seed
    for ziarno in [1, 2, 3]:
        model = xgb.XGBClassifier(
            tree_method="hist",
            eta = learning_rate,
            n_estimators = limit_drzew,
            multi_strategy = "multi_output_tree",
            grow_policy = "lossguide",
            random_state = ziarno,
            early_stopping_rounds = cierpliwosc,
            max_depth = 0,
            **HP,
        )

        model.fit(X_tr, Y_tr,  eval_set=[(X_val, Y_val)], verbose=False)

        p = model.predict_proba(X_val)          # shape (n, 5): column k = P(fog) at +(k+1) h
        wyniki.append([brier_score_loss(Y_val[:, k], p[:, k]) for k in range(5)])
        drzewa.append(model.best_iteration)

    wyniki = np.array(wyniki)                   # (3 seeds, 5 horizons)
    BS_now = wyniki.mean(axis=0)                # (5,): mean over seeds
    BSS_h = 1 - BS_now / BS_ref                 # (5,): BSS separately for each horizon, each relative to its own reference
    Mean_BSS = BSS_h.mean()                     # mean of the 5 horizons, each with the same weight. The LARGER, the better

    BSS_tabel.append([Mean_BSS, learning_rate])

    # saved after every learning rate, so that nothing is lost
    # trees: mean and maximum of 3 seeds; if the maximum = limit, early stopping did not work and the result is unreliable
    print(f"{len(BSS_tabel)}  {Mean_BSS:+.4f}  [" + " ".join(f"{b:+.4f}" for b in BSS_h) + f"]  lr {learning_rate}  drzewa {np.mean(drzewa):.0f} (max {max(drzewa)}, limit {limit_drzew})", flush=True)
    with open(PLIK_WYNIKOW, "a", encoding="utf-8") as plik:
        plik.write(f"{Mean_BSS};{';'.join(str(b) for b in BSS_h)};{np.mean(drzewa)};{max(drzewa)};{learning_rate}\n")


koniec = time.perf_counter()
print(f"Czas: {koniec - start:.2f} s")
