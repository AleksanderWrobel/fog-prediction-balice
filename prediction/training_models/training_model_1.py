# First model, which is responsible for nowcasting fog for 1 hour in the future


import sys
from pathlib import Path
import lightgbm as lgb
from sklearn.metrics import brier_score_loss
import numpy as np

sys.path.append(str(Path(__file__).resolve().parent.parent))   # folder prediction (stąd data_for_training)

from models.model_1 import model
from data_for_training.data_for_training import training_data, validation_data, test_data


grupa = ['zmiany_temp', 'zmiany_widz', 'zmiany_chmur', 'widzialnosc_m', 'tendencje', 'slonce', 'wiatr_chmury', 'pogoda_flagi', 'historia', 'trend_widzialnosci', 'warunki_mgly']
godziny_wstecz = [2, 1, 0]
tylko_teraz = ['MC', 'GG']

nazwa_cech, X_tr, Y_tr = training_data(1, grupy = grupa, godziny_wstecz = godziny_wstecz, tylko_teraz = tylko_teraz)
_, X_val, Y_val = validation_data(1, grupy = grupa, godziny_wstecz = godziny_wstecz, tylko_teraz = tylko_teraz)
_, X_test, Y_test = test_data(1, grupy = grupa, godziny_wstecz = godziny_wstecz, tylko_teraz = tylko_teraz)

def best_model_Brier():
    # zwroc_prognozy=True: oprócz średniego Briera zwraca też prawdopodobieństwa mgły każdego ziarna
    # na walidacji i na teście (potrzebne np. do sprawdzania, jak często model przewiduje powstanie mgły)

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

