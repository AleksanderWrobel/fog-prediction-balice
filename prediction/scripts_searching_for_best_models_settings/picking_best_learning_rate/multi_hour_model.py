# multi output model – wybór learning rate dla modelu łącznego XGBoost (wszystkie horyzonty +1 … +5 h naraz)

import os
import sys
import time
from pathlib import Path
start = time.perf_counter()

sys.path.append(str(Path(__file__).resolve().parent.parent.parent))   # folder prediction (stąd data_for_training)
FOLDER_WYNIKOW = Path(__file__).resolve().parent.parent   # scripts_searching_for_best_models_settings: tu są wszystkie CSV z wynikami


# tutaj trzeba wybrać najlepszy zestaw, który wyszedł (wyniki_multi_hour.csv)
grupa = ['widzialnosc_m', 'tendencje', 'slonce', 'historia', 'trend_widzialnosci']   # wpisane automatycznie: najlepszy zestaw z wyniki_multi_hour.csv, Mean_BSS = +0.0313
godziny_wstecz = [1, 0]   # wpisane automatycznie: najlepszy zestaw z wyniki_multi_hour.csv, Mean_BSS = +0.0313
tylko_teraz = []   # wpisane automatycznie: najlepszy zestaw z wyniki_multi_hour.csv, Mean_BSS = +0.0313

# Najlepsze hiperparametry z wyniki_multi_hour_hiperparametry.csv. Wpisane RAZ i używane zarówno w modelu odniesienia,
# jak i w pętli po learning rate, żeby oba na pewno miały te same ustawienia.
HP = dict(
    max_leaves = 31,   # wpisane automatycznie: najlepsze z wyniki_multi_hour_hiperparametry.csv, Mean_BSS = +0.0041
    min_child_weight = 1,   # wpisane automatycznie: najlepsze z wyniki_multi_hour_hiperparametry.csv, Mean_BSS = +0.0041
    subsample = 1.0,   # wpisane automatycznie: najlepsze z wyniki_multi_hour_hiperparametry.csv, Mean_BSS = +0.0041
    colsample_bytree = 0.2,   # wpisane automatycznie: najlepsze z wyniki_multi_hour_hiperparametry.csv, Mean_BSS = +0.0041
    reg_lambda = 30,   # wpisane automatycznie: najlepsze z wyniki_multi_hour_hiperparametry.csv, Mean_BSS = +0.0041
)

# Pusty zestaw godzin wstecz oznacza zero kolumn w X – trzeba najpierw wpisać zwycięzcę kampanii cech (wyniki_multi_hour.csv)
if not godziny_wstecz:
    raise ValueError("Uzupełnij grupa, godziny_wstecz i tylko_teraz najlepszym zestawem z wyniki_multi_hour.csv")

from data_for_training.data_for_training import training_data, validation_data

import numpy as np
from sklearn.metrics import brier_score_loss

import xgboost as xgb


nazwa_cech, X_tr, Y_tr = training_data(6, grupy = grupa, godziny_wstecz = godziny_wstecz, tylko_teraz = tylko_teraz)
_, X_val, Y_val = validation_data(6, grupy = grupa, godziny_wstecz = godziny_wstecz, tylko_teraz = tylko_teraz)


# Model odniesienia: najlepsze cechy i hiperparametry, learning rate 0.05 (ten, przy którym były wybierane)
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

    # Brier score dla każdego z 5 horyzontów
    p = model.predict_proba(X_val)          # kształt (n, 5): kolumna k = P(mgła) na +(k+1) h
    wyniki_with_the_best_params_and_hiperparams.append([brier_score_loss(Y_val[:, k], p[:, k]) for k in range(5)])

wyniki_with_the_best_params_and_hiperparams = np.array(wyniki_with_the_best_params_and_hiperparams)                   # (3 ziarna, 5 horyzontów)
BS_ref = wyniki_with_the_best_params_and_hiperparams.mean(axis=0)                          # (5,): Brier dostrojonego modelu łącznego przy lr 0.05 dla +1 … +5 h (średnia z ziaren)
print("Brier odniesienia: " + "  ".join(f"+{k + 1} h {BS_ref[k]:.5f}" for k in range(5)), flush=True)


# Te same wartości co przy LightGBM, żeby oba modele dało się pokazać na jednym wykresie
learning_rates = [0.001, 0.003, 0.005, 0.01, 0.02, 0.05, 0.1]


# Wznawianie: learning rate już zapisane w pliku pomijamy, więc przerwany skrypt można po prostu uruchomić ponownie.
# Wiersz pliku: Mean_BSS;BSS_1h;…;BSS_5h;srednia_drzew;max_drzew;learning_rate – learning rate to ostatnie pole.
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

    limit_drzew = int(200 / learning_rate)              # 0.001 → 200 000, 0.05 → 4000; o końcu decyduje early stopping
    cierpliwosc = max(100, int(1 / learning_rate))      # przy małym lr dłużej czekamy na poprawę

    wyniki = []
    drzewa = []         # liczba drzew wybrana przez early stopping dla każdego ziarna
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

        p = model.predict_proba(X_val)          # kształt (n, 5): kolumna k = P(mgła) na +(k+1) h
        wyniki.append([brier_score_loss(Y_val[:, k], p[:, k]) for k in range(5)])
        drzewa.append(model.best_iteration)

    wyniki = np.array(wyniki)                   # (3 ziarna, 5 horyzontów)
    BS_now = wyniki.mean(axis=0)                # (5,): średnia z ziaren
    BSS_h = 1 - BS_now / BS_ref                 # (5,): BSS osobno dla każdego horyzontu, każdy względem własnego odniesienia
    Mean_BSS = BSS_h.mean()                     # średnia z 5 horyzontów, każdy waży tyle samo. Im WIĘKSZE, tym lepiej

    BSS_tabel.append([Mean_BSS, learning_rate])

    # zapis po każdej wartości learning rate, żeby nic nie przepadło
    # drzewa: średnia i maksimum z 3 ziaren; jeśli maksimum = limit, early stopping nie zadziałał i wynik jest niewiarygodny
    print(f"{len(BSS_tabel)}  {Mean_BSS:+.4f}  [" + " ".join(f"{b:+.4f}" for b in BSS_h) + f"]  lr {learning_rate}  drzewa {np.mean(drzewa):.0f} (max {max(drzewa)}, limit {limit_drzew})", flush=True)
    with open(PLIK_WYNIKOW, "a", encoding="utf-8") as plik:
        plik.write(f"{Mean_BSS};{';'.join(str(b) for b in BSS_h)};{np.mean(drzewa)};{max(drzewa)};{learning_rate}\n")


koniec = time.perf_counter()
print(f"Czas: {koniec - start:.2f} s")
