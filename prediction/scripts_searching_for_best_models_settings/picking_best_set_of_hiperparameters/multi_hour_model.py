# multi hour model

import time
start = time.perf_counter()

import os
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent))   # folder prediction (stąd data_for_training)
sys.path.append(str(Path(__file__).resolve().parent.parent / "picking_best_set_of_parameters"))   # stąd brier_score.py i BDT_model_for_testing.py
FOLDER_WYNIKOW = Path(__file__).resolve().parent.parent   # scripts_searching_for_best_models_settings: tu są wszystkie CSV z wynikami

from BDT_model_for_testing import multi_output_bdt_model


# tutaj trzeba wybrać najlepszy zestaw, który wyszedł
grupa = ['widzialnosc_m', 'tendencje', 'slonce', 'historia', 'trend_widzialnosci']   # wpisane automatycznie: najlepszy zestaw z wyniki_multi_hour.csv, Mean_BSS = +0.0313
godziny_wstecz = [1, 0]   # wpisane automatycznie: najlepszy zestaw z wyniki_multi_hour.csv, Mean_BSS = +0.0313
tylko_teraz = []   # wpisane automatycznie: najlepszy zestaw z wyniki_multi_hour.csv, Mean_BSS = +0.0313

# Pusty zestaw godzin wstecz oznacza zero kolumn w X – trzeba najpierw wpisać zwycięzcę kampanii cech (wyniki_multi_hour.csv)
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

    # Brier score dla każdego z 5 horyzontów
    p = model.predict_proba(X_val)          # kształt (n, 5): kolumna k = P(mgła) na +(k+1) h
    wyniki_with_the_best_params.append([brier_score_loss(Y_val[:, k], p[:, k]) for k in range(5)])

wyniki_with_the_best_params = np.array(wyniki_with_the_best_params)                   # (3 ziarna, 5 horyzontów)
BS_ref = wyniki_with_the_best_params.mean(axis=0)                          # (5,): Brier domyślnego modelu łącznego dla +1 … +5 h (średnia z ziaren)
print("Brier odniesienia: " + "  ".join(f"+{k + 1} h {BS_ref[k]:.5f}" for k in range(5)), flush=True)


# Parameters to choose
max_leavess = [7, 15, 31, 63, 127]
min_child_weights = [1, 3, 10, 30]
subsamples = [0.6, 0.8, 1.0]
colsample_bytrees = [0.2, 0.3, 0.5, 0.7]
reg_lambdas = [0, 1, 10, 30]
# gamma (min_split_loss) nie jest w siatce – sprawdzimy ją osobno (0, 0.1, 1) na najlepszym zestawie. Tu gamma = 0, jak w modelu domyślnym.
# Siatka: 5 × 4 × 3 × 4 × 4 = 960 kombinacji, tyle samo co przy LightGBM, więc budżet strojenia jest równy.



# Wznawianie: kombinacje już zapisane w pliku pomijamy, więc przerwany skrypt można po prostu uruchomić ponownie.
# Wiersz pliku: Mean_BSS;BSS_1h;…;BSS_5h;max_leaves;min_child_weight;subsample;colsample_bytree;reg_lambda – kombinację opisuje 5 ostatnich pól.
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

                            p = model.predict_proba(X_val)          # kształt (n, 5): kolumna k = P(mgła) na +(k+1) h
                            wyniki.append([brier_score_loss(Y_val[:, k], p[:, k]) for k in range(5)])

                        wyniki = np.array(wyniki)                   # (3 ziarna, 5 horyzontów)
                        BS_now = wyniki.mean(axis=0)                # (5,): średnia z ziaren
                        BSS_h = 1 - BS_now / BS_ref                 # (5,): BSS osobno dla każdego horyzontu, każdy względem własnego odniesienia
                        Mean_BSS = BSS_h.mean()                     # średnia z 5 horyzontów, każdy waży tyle samo. Im WIĘKSZE, tym lepiej

                        BSS_tabel.append([Mean_BSS, max_leaves, min_child_weight, subsample, colsample_bytree, reg_lambda])

                        # zapis po każdej kombinacji, żeby nic nie przepadło
                        print(f"{len(BSS_tabel)}  {Mean_BSS:+.4f}  [" + " ".join(f"{b:+.4f}" for b in BSS_h) + f"]  {max_leaves} {min_child_weight} {subsample} {colsample_bytree} {reg_lambda}", flush=True)
                        with open(PLIK_WYNIKOW, "a", encoding="utf-8") as plik:
                            plik.write(f"{Mean_BSS};{';'.join(str(b) for b in BSS_h)};{max_leaves};{min_child_weight};{subsample};{colsample_bytree};{reg_lambda}\n")


koniec = time.perf_counter()
print(f"Czas: {koniec - start:.2f} s")

