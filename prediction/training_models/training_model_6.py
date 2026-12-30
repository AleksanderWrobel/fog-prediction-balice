# multi hour model, which is responsible for nowcasting fog for 1 - 5 hours in the future


import sys
from pathlib import Path
from sklearn.metrics import brier_score_loss
import numpy as np

sys.path.append(str(Path(__file__).resolve().parent.parent))   # folder prediction (stąd data_for_training)

from models.model_6 import model
from data_for_training.data_for_training import training_data, validation_data, test_data


# najlepszy zestaw cech z wyniki_multi_hour.csv (Mean_BSS = +0.0313)
grupa = ['widzialnosc_m', 'tendencje', 'slonce', 'historia', 'trend_widzialnosci']
godziny_wstecz = [1, 0]
tylko_teraz = []

nazwa_cech, X_tr, Y_tr = training_data(6, grupy = grupa, godziny_wstecz = godziny_wstecz, tylko_teraz = tylko_teraz)
_, X_val, Y_val = validation_data(6, grupy = grupa, godziny_wstecz = godziny_wstecz, tylko_teraz = tylko_teraz)
_, X_test, Y_test = test_data(6, grupy = grupa, godziny_wstecz = godziny_wstecz, tylko_teraz = tylko_teraz)


def best_model_Brier():
    # Y ma 5 kolumn: kolumna k = mgła na +(k+1) h. Dlatego wszystko jest liczone osobno dla każdego horyzontu.
    # Zwraca: średni Brier na teście dla każdego horyzontu (5 liczb),
    # prawdopodobieństwa mgły uśrednione po ziarnach na teście i na walidacji (kształt (n, 5)) oraz Y_test, Y_val.

    seeds = [i for i in range(10)]

    wyniki = []                                  # (ziarno, 5 horyzontów)
    p_values = np.zeros(Y_test.shape)
    p_val_values = np.zeros(Y_val.shape)

    for seed in seeds:
        m = model(seed)

        m.fit(X_tr, Y_tr, eval_set=[(X_val, Y_val)], verbose=False)

        p = m.predict_proba(X_test)              # kształt (n, 5)
        wyniki.append([brier_score_loss(Y_test[:, k], p[:, k]) for k in range(5)])
        p_values += p

        p_val_values += m.predict_proba(X_val)

    p_mean_test = p_values / len(seeds)
    p_val_mean = p_val_values / len(seeds)

    return np.mean(wyniki, axis=0), p_mean_test, Y_test, p_val_mean, Y_val
 