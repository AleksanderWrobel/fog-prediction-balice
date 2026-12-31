# multi hour model

import time
start = time.perf_counter()

import os
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent))   # prediction folder (for data_for_training)
sys.path.append(str(Path(__file__).resolve().parent.parent / "feature_selection"))   # for brier_score.py and BDT_model_for_testing.py
FOLDER_WYNIKOW = Path(__file__).resolve().parent.parent   # model_selection: all CSV files with results are here

from BDT_model_for_testing import multi_output_bdt_model


# put the best set found here
grupa = ['widzialnosc_m', 'tendencje', 'slonce', 'historia', 'trend_widzialnosci']   # filled in automatically: the best set from wyniki_multi_hour.csv, Mean_BSS = +0.0313
godziny_wstecz = [1, 0]   # filled in automatically: the best set from wyniki_multi_hour.csv, Mean_BSS = +0.0313
tylko_teraz = []   # filled in automatically: the best set from wyniki_multi_hour.csv, Mean_BSS = +0.0313

# An empty set of past hours means zero columns in X – first fill in the winner of the feature search (wyniki_multi_hour.csv)
if not godziny_wstecz:
    raise ValueError("Uzupełnij grupa, godziny_wstecz i tylko_teraz najlepszym zestawem z wyniki_multi_hour.csv")

from data_for_training.data_for_training import training_data, validation_data

import numpy as np
from sklearn.metrics import brier_score_loss

import xgboost as xgb


nazwa_cech, X_tr, Y_tr = training_data(6, grupy = grupa, godziny_wstecz = godziny_wstecz, tylko_teraz = tylko_teraz)
_, X_val, Y_val = validation_data(6, grupy = grupa, godziny_wstecz = godziny_wstecz, tylko_teraz = tylko_teraz)


wyniki_with_the_best_params = []
for ziarno in [1, 2, 3]:
    model = multi_output_bdt_model(ziarno)
    model.fit(X_tr, Y_tr,  eval_set=[(X_val, Y_val)], verbose=False)

    # Brier score for each of the 5 horizons
    p = model.predict_proba(X_val)          # shape (n, 5): column k = P(fog) at +(k+1) h
    wyniki_with_the_best_params.append([brier_score_loss(Y_val[:, k], p[:, k]) for k in range(5)])

wyniki_with_the_best_params = np.array(wyniki_with_the_best_params)                   # (3 seeds, 5 horizons)
BS_ref = wyniki_with_the_best_params.mean(axis=0)                          # (5,): Brier score of the default joint model for +1 … +5 h (mean over seeds)
print("Brier odniesienia: " + "  ".join(f"+{k + 1} h {BS_ref[k]:.5f}" for k in range(5)), flush=True)


# Parameters to choose
max_leavess = [7, 15, 31, 63, 127]
min_child_weights = [1, 3, 10, 30]
subsamples = [0.6, 0.8, 1.0]
colsample_bytrees = [0.2, 0.3, 0.5, 0.7]
reg_lambdas = [0, 1, 10, 30]
# gamma (min_split_loss) is not in the grid – we will check it separately (0, 0.1, 1) on the best set. Here gamma = 0, as in the default model.
# Grid: 5 × 4 × 3 × 4 × 4 = 960 combinations, as many as for LightGBM, so the tuning budget is equal.



# Resuming: combinations already saved in the file are skipped, so an interrupted script can simply be run again.
# Row of the file: Mean_BSS;BSS_1h;…;BSS_5h;max_leaves;min_child_weight;subsample;colsample_bytree;reg_lambda – the last 5 fields describe the combination.
PLIK_WYNIKOW = FOLDER_WYNIKOW / "wyniki_multi_hour_hiperparametry.csv"
zrobione = set()
if os.path.exists(PLIK_WYNIKOW):
    with open(PLIK_WYNIKOW, encoding="utf-8") as plik:
        for linia in plik:
            zrobione.add(tuple(linia.rstrip("\n").split(";")[-5:]))
print(f"Już policzone: {len(zrobione)} z 960 kombinacji", flush=True)


BSS_tabel = []

for max_leaves in max_leavess:
    for min_child_weight in min_child_weights:
        for subsample in subsamples:
            for colsample_bytree in colsample_bytrees:
                for reg_lambda in reg_lambdas:

                        if tuple(str(x) for x in (max_leaves, min_child_weight, subsample, colsample_bytree, reg_lambda)) in zrobione:
                            continue

                        wyniki = []
                        for ziarno in [1, 2, 3]:    
                            model = xgb.XGBClassifier(
                                tree_method="hist",
                                eta = 0.05, 
                                max_leaves = max_leaves,
                                min_child_weight = min_child_weight, 
                                subsample = subsample,
                                colsample_bytree = colsample_bytree,
                                n_estimators = 5000,
                                multi_strategy = "multi_output_tree",
                                grow_policy = "lossguide",   
                                random_state = ziarno,
                                early_stopping_rounds = 100,
                                reg_lambda = reg_lambda, 
                                max_depth = 0,  
                            )

                            model.fit(X_tr, Y_tr,  eval_set=[(X_val, Y_val)], verbose=False)

                            p = model.predict_proba(X_val)          # shape (n, 5): column k = P(fog) at +(k+1) h
                            wyniki.append([brier_score_loss(Y_val[:, k], p[:, k]) for k in range(5)])

                        wyniki = np.array(wyniki)                   # (3 seeds, 5 horizons)
                        BS_now = wyniki.mean(axis=0)                # (5,): mean over seeds
                        BSS_h = 1 - BS_now / BS_ref                 # (5,): BSS separately for each horizon, each relative to its own reference
                        Mean_BSS = BSS_h.mean()                     # mean of the 5 horizons, each with the same weight. The LARGER, the better

                        BSS_tabel.append([Mean_BSS, max_leaves, min_child_weight, subsample, colsample_bytree, reg_lambda])

                        # saved after every combination, so that nothing is lost
                        print(f"{len(BSS_tabel)}  {Mean_BSS:+.4f}  [" + " ".join(f"{b:+.4f}" for b in BSS_h) + f"]  {max_leaves} {min_child_weight} {subsample} {colsample_bytree} {reg_lambda}", flush=True)
                        with open(PLIK_WYNIKOW, "a", encoding="utf-8") as plik:
                            plik.write(f"{Mean_BSS};{';'.join(str(b) for b in BSS_h)};{max_leaves};{min_child_weight};{subsample};{colsample_bytree};{reg_lambda}\n")


koniec = time.perf_counter()
print(f"Czas: {koniec - start:.2f} s")

