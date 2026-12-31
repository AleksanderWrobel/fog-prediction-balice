# Fifth model, which is responsible for nowcasting fog 5 hours ahead


import sys
from pathlib import Path
import lightgbm as lgb
from sklearn.metrics import brier_score_loss
import numpy as np

sys.path.append(str(Path(__file__).resolve().parent.parent))   # prediction folder (for data_for_training)

from models.model_5 import model
from data_for_training.data_for_training import training_data, validation_data, test_data


grupa = ['widzialnosc_m', 'tendencje', 'slonce', 'historia', 'wiatr_chmury', 'pogoda_flagi', 'zmiany_temp', 'zmiany_widz', 'zmiany_chmur']
godziny_wstecz = [2, 1, 0]
tylko_teraz = ['MC', 'GG', 'KRWR', 'WO6G', 'PPPM', 'POGB', 'PM10', 'CLCM', 'TPTR', 'WLGW', 'FWR', 'NOG']

nazwa_cech, X_tr, Y_tr = training_data(5, grupy = grupa, godziny_wstecz = godziny_wstecz, tylko_teraz = tylko_teraz)
_, X_val, Y_val = validation_data(5, grupy = grupa, godziny_wstecz = godziny_wstecz, tylko_teraz = tylko_teraz)
_, X_test, Y_test = test_data(5, grupy = grupa, godziny_wstecz = godziny_wstecz, tylko_teraz = tylko_teraz)

def best_model_Brier():
    # Returns: mean Brier score of 10 seeds, P(fog) averaged over the seeds for the test, and Y_test,
    # and the same for validation (needed to choose the warning threshold)

    seeds = [i for i in range(10)]
    
    wyniki = []
    p_values = np.zeros(len(Y_test))

    p_val_values = np.zeros(len(Y_val))

    for seed in seeds:
        m = model(seed)

        m.fit(X_tr, Y_tr, eval_X=X_val, eval_y=Y_val, eval_metric="binary_logloss", callbacks=[lgb.early_stopping(333, verbose=False)])

        p = m.predict_proba(X_test)[:, 1]
        wyniki.append(brier_score_loss(Y_test, p))
        p_values += p

        p_val_values += m.predict_proba(X_val)[:, 1]

    p_mean_test = p_values / len(seeds)

    p_val_mean = p_val_values / len(seeds)

    return np.mean(wyniki), p_mean_test, Y_test, p_val_mean, Y_val
