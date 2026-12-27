# First model, which is responsible for nowcasting fog for 1 hour in the future


import time
start = time.perf_counter()

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent))   # folder prediction (stąd data_for_training)
sys.path.append(str(Path(__file__).resolve().parent.parent / "picking_best_set_of_parameters"))   # stąd brier_score.py i BDT_model_for_testing.py
FOLDER_WYNIKOW = Path(__file__).resolve().parent.parent   # scripts_searching_for_best_models_settings: tu są wszystkie CSV z wynikami

from BDT_model_for_testing import bds_model
from brier_score import brier_scores

from data_for_training.data_for_training import training_data, validation_data

import numpy as np
from sklearn.metrics import brier_score_loss
import lightgbm as lgb

brier_klim, brier_pers, brier_reg, brier_all_param = brier_scores(5)


grupa = ['widzialnosc_m', 'tendencje', 'slonce', 'historia', 'wiatr_chmury', 'pogoda_flagi', 'zmiany_temp', 'zmiany_widz', 'zmiany_chmur']
godziny_wstecz = [2, 1, 0]
tylko_teraz = ['MC', 'GG', 'KRWR', 'WO6G', 'PPPM', 'POGB', 'PM10', 'CLCM', 'TPTR', 'WLGW', 'FWR', 'NOG']


nazwa_cech, X_tr, Y_tr = training_data(5, grupy = grupa, godziny_wstecz = godziny_wstecz, tylko_teraz = tylko_teraz)
_, X_val, Y_val = validation_data(5, grupy = grupa, godziny_wstecz = godziny_wstecz, tylko_teraz = tylko_teraz)


wyniki = []
for ziarno in [1, 2, 3, 4, 5]:
    model = bds_model(ziarno)
    model.fit(X_tr, Y_tr, eval_X=X_val, eval_y=Y_val, eval_metric="binary_logloss",
            callbacks=[lgb.early_stopping(100, verbose=False)])
    
    p = model.predict_proba(X_val)[:, 1]
    wyniki.append(brier_score_loss(Y_val, p))

brier_best_param = np.mean(wyniki)


wyniki = []
for ziarno in [1, 2, 3, 4, 5]:
    model = lgb.LGBMClassifier(
    # Rodzaj modelu i zadanie
        boosting_type="gbdt",   
        objective= "binary",       
        num_leaves=31,
        min_child_samples=200, 
        learning_rate=0.01,
        subsample=1.0,
        subsample_freq=1,
        colsample_bytree=0.3,
        reg_lambda=0,
        n_estimators=5000,        # tylko górny limit, o końcu decyduje early stopping
        random_state=ziarno,
        verbose=-1,
    )
    model.fit(X_tr, Y_tr, eval_X=X_val, eval_y=Y_val, eval_metric="binary_logloss",
            callbacks=[lgb.early_stopping(100, verbose=False)])
    
    p = model.predict_proba(X_val)[:, 1]
    wyniki.append(brier_score_loss(Y_val, p))

brier_best_hiperparameters = np.mean(wyniki)


print(f"Brier score for klimatology: {brier_klim}")
print(f"Brier score for persystantion: {brier_pers}")
print(f"Brier score for logistic regression: {brier_reg}")
print(f"Brier score for bds model with all parameters: {brier_all_param}")
print(f"Brier score for bds model with best parameters and defult hiperparam: {brier_best_param}")
print(f"Brier score for bds model with best parameters and best hiperparam: {brier_best_hiperparameters}")

BSS_tabel = []

learning_rates = [0.001, 0.003, 0.005, 0.01, 0.02, 0.05, 0.1]
for learning_rate in learning_rates:
    wyniki = []
    drzewa = []         # liczba drzew wybrana przez early stopping dla każdego ziarna
    for ziarno in [1, 2, 3, 4, 5]:
        model = lgb.LGBMClassifier(
        # Rodzaj modelu i zadanie
            boosting_type="gbdt",   
            objective= "binary",       
            num_leaves=31,
            min_child_samples=200, 
            learning_rate=learning_rate,
            subsample=1.0,
            subsample_freq=1,
            colsample_bytree=0.3,
            reg_lambda=0,
            n_estimators= int(200 / learning_rate),        # tylko górny limit, o końcu decyduje early stopping
            random_state=ziarno,
            verbose=-1,
        )
        cierpliwosc = max(100, int(1 / learning_rate))

        model.fit(X_tr, Y_tr, eval_X=X_val, eval_y=Y_val, eval_metric="binary_logloss", callbacks=[lgb.early_stopping(cierpliwosc, verbose=False)])
        
        p = model.predict_proba(X_val)[:, 1]
        wyniki.append(brier_score_loss(Y_val, p))
        drzewa.append(model.best_iteration_)

    brier_best_learning_rate = np.mean(wyniki)
    BSS = 1 - brier_best_learning_rate / brier_best_hiperparameters

    BSS_tabel.append([BSS, learning_rate])

    
    print(f"{len(BSS_tabel)}  {BSS:+.4f}  {learning_rate}  drzewa {np.mean(drzewa):.0f} (max {max(drzewa)}, limit {int(200 / learning_rate)})", flush=True)
    with open(FOLDER_WYNIKOW / "wyniki_5h_learning_rate.csv", "a", encoding="utf-8") as plik:
        plik.write(f"{BSS},{learning_rate},{np.mean(drzewa)},{max(drzewa)}\n")


koniec = time.perf_counter()
print(f"Czas: {koniec - start:.2f} s")