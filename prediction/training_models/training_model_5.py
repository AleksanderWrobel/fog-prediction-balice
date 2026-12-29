# Fifth model, which is responsible for nowcasting fog for 5 hour in the future


import sys
from pathlib import Path
import lightgbm as lgb
from sklearn.metrics import brier_score_loss
import numpy as np

sys.path.append(str(Path(__file__).resolve().parent.parent))   # folder prediction (stąd data_for_training)

from models.model_5 import model
from data_for_training.data_for_training import training_data, validation_data, test_data


grupa = ['widzialnosc_m', 'tendencje', 'slonce', 'historia', 'wiatr_chmury', 'pogoda_flagi', 'zmiany_temp', 'zmiany_widz', 'zmiany_chmur']
godziny_wstecz = [2, 1, 0]
tylko_teraz = ['MC', 'GG', 'KRWR', 'WO6G', 'PPPM', 'POGB', 'PM10', 'CLCM', 'TPTR', 'WLGW', 'FWR', 'NOG']

nazwa_cech, X_tr, Y_tr = training_data(5, grupy = grupa, godziny_wstecz = godziny_wstecz, tylko_teraz = tylko_teraz)
_, X_val, Y_val = validation_data(5, grupy = grupa, godziny_wstecz = godziny_wstecz, tylko_teraz = tylko_teraz)
_, X_test, Y_test = test_data(5, grupy = grupa, godziny_wstecz = godziny_wstecz, tylko_teraz = tylko_teraz)

def best_model_Brier():

    seeds = [i for i in range(10)]
    
    wyniki = []

    for seed in seeds:
        m = model(seed)

        m.fit(X_tr, Y_tr, eval_X=X_val, eval_y=Y_val, eval_metric="binary_logloss", callbacks=[lgb.early_stopping(333, verbose=False)])

        p = m.predict_proba(X_test)[:, 1]
        wyniki.append(brier_score_loss(Y_test, p))

    return np.mean(wyniki)