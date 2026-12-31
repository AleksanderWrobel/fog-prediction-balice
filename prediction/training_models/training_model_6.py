# multi hour model, which is responsible for nowcasting fog 1 - 5 hours ahead


import sys
from pathlib import Path
from sklearn.metrics import brier_score_loss
import numpy as np

sys.path.append(str(Path(__file__).resolve().parent.parent))   # prediction folder (for data_for_training)

from models.model_6 import model
from data_for_training.data_for_training import training_data, validation_data, test_data


# the best set of features from wyniki_multi_hour.csv (Mean_BSS = +0.0313)
grupa = ['widzialnosc_m', 'tendencje', 'slonce', 'historia', 'trend_widzialnosci']
godziny_wstecz = [1, 0]
tylko_teraz = []

nazwa_cech, X_tr, Y_tr = training_data(6, grupy = grupa, godziny_wstecz = godziny_wstecz, tylko_teraz = tylko_teraz)
_, X_val, Y_val = validation_data(6, grupy = grupa, godziny_wstecz = godziny_wstecz, tylko_teraz = tylko_teraz)
_, X_test, Y_test = test_data(6, grupy = grupa, godziny_wstecz = godziny_wstecz, tylko_teraz = tylko_teraz)


def best_model_Brier():
    # Y has 5 columns: column k = fog at +(k+1) h. That's why everything is calculated separately for each horizon.
    # Returns: mean Brier score on the test for each horizon (5 numbers),
    # fog probabilities averaged over the seeds on the test and on validation (shape (n, 5)), and Y_test, Y_val.

    seeds = [i for i in range(10)]

    wyniki = []                                  # (seed, 5 horizons)
    p_values = np.zeros(Y_test.shape)
    p_val_values = np.zeros(Y_val.shape)

    for seed in seeds:
        m = model(seed)

        m.fit(X_tr, Y_tr, eval_set=[(X_val, Y_val)], verbose=False)

        p = m.predict_proba(X_test)              # shape (n, 5)
        wyniki.append([brier_score_loss(Y_test[:, k], p[:, k]) for k in range(5)])
        p_values += p

        p_val_values += m.predict_proba(X_val)

    p_mean_test = p_values / len(seeds)
    p_val_mean = p_val_values / len(seeds)

    return np.mean(wyniki, axis=0), p_mean_test, Y_test, p_val_mean, Y_val
 