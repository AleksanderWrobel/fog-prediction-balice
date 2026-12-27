# Brier score for:
# - Klimatology
# - Persistance
# - Logistic regression
# - boosted decision trees model

from BDT_model_for_testing import bds_model

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent))   # folder prediction (stąd data_for_training)

from data_for_training.data_for_training import training_data, validation_data, test_data

import numpy as np
from sklearn.metrics import brier_score_loss
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
import lightgbm as lgb


def brier_scores(h):
    # h = horyzont prognozy w godzinach (1-5), wszystkie modele odniesienia liczymy dla tego samego horyzontu
    nazwa_cech, X_tr, Y_tr = training_data(h)
    _, X_val, Y_val = validation_data(h)

    # ------------------------------ First of all we calculate brier score for klimatology: -------------------------------------------------

    p_klim = np.full(len(Y_val), Y_tr.mean())
    brier_klim  = brier_score_loss(Y_val, p_klim)


    # ------------------------------ Then we calculate brier score for persistantion -------------------------------------------------------

    mgla_teraz_tr = X_tr["0-WID"] <= 3
    mgla_teraz    = X_val["0-WID"] <= 3
    p_pers = np.where(mgla_teraz, Y_tr[mgla_teraz_tr].mean(), Y_tr[~mgla_teraz_tr].mean())

    brier_pers  = brier_score_loss(Y_val, p_pers)

    # ----------------------------- logistic reggresion -------------------------------
    cechy_reg = ["0-WID", "0-DEFICYT", "0-FWR", "0-NOG", f"0-EL_SLONCA_H{h}"]  # wysokość Słońca za h godzin

    # StandardScaler przelicza każdą cechę na średnią 0 i odchylenie 1 (średnią i odchylenie bierze tylko z danych treningowych).
    # Dzięki temu cechy w różnych jednostkach są traktowane tak samo, a ich wagi można ze sobą porównywać.
    reg_log = make_pipeline(StandardScaler(), LogisticRegression())
    reg_log.fit(X_tr[cechy_reg], Y_tr)

    p_reg = reg_log.predict_proba(X_val[cechy_reg])[:, 1]       # kolumna 1 = P(mgła)

    brier_reg = brier_score_loss(Y_val, p_reg)



    # ---------------- Then we will traing model on all of the available parameters and calculate brier score for that: -------------------

    wyniki = []
    for ziarno in [1, 2, 3]:
        model = bds_model(ziarno)
        model.fit(X_tr, Y_tr, eval_X=X_val, eval_y=Y_val, eval_metric="binary_logloss",
                callbacks=[lgb.early_stopping(100, verbose=False)])
        
        p = model.predict_proba(X_val)[:, 1]
        wyniki.append(brier_score_loss(Y_val, p))

    brier_all_param = np.mean(wyniki)

    return brier_klim, brier_pers, brier_reg, brier_all_param
