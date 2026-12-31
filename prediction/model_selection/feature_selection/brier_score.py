# Brier score for:
# - Climatology
# - Persistence
# - Logistic regression
# - Boosted decision trees model

from BDT_model_for_testing import bds_model

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent))   # prediction folder (for data_for_training)

from data_for_training.data_for_training import training_data, validation_data, test_data

import numpy as np
from sklearn.metrics import brier_score_loss
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
import lightgbm as lgb


def brier_scores(h):
    # h = forecast horizon in hours (1-5), all reference models are calculated for the same horizon
    nazwa_cech, X_tr, Y_tr = training_data(h)
    _, X_val, Y_val = validation_data(h)

    # ------------------------------ First we calculate the Brier score for climatology ----------------------------------------------------

    p_klim = np.full(len(Y_val), Y_tr.mean())
    brier_klim  = brier_score_loss(Y_val, p_klim)


    # ------------------------------ Then we calculate the Brier score for persistence -----------------------------------------------------

    mgla_teraz_tr = X_tr["0-WID"] <= 3
    mgla_teraz    = X_val["0-WID"] <= 3
    p_pers = np.where(mgla_teraz, Y_tr[mgla_teraz_tr].mean(), Y_tr[~mgla_teraz_tr].mean())

    brier_pers  = brier_score_loss(Y_val, p_pers)

    # ----------------------------- Logistic regression -------------------------------
    cechy_reg = ["0-WID", "0-DEFICYT", "0-FWR", "0-NOG", f"0-EL_SLONCA_H{h}"]  # height of the Sun h hours ahead

    # StandardScaler converts each feature to mean 0 and standard deviation 1 (the mean and deviation come only from the training data).
    # Thanks to that, features in different units are treated equally and their weights can be compared.
    reg_log = make_pipeline(StandardScaler(), LogisticRegression())
    reg_log.fit(X_tr[cechy_reg], Y_tr)

    p_reg = reg_log.predict_proba(X_val[cechy_reg])[:, 1]       # column 1 = P(fog)

    brier_reg = brier_score_loss(Y_val, p_reg)



    # ---------------- Then we train the model on all available parameters and calculate its Brier score -------------------------------

    wyniki = []
    for ziarno in [1, 2, 3]:
        model = bds_model(ziarno)
        model.fit(X_tr, Y_tr, eval_X=X_val, eval_y=Y_val, eval_metric="binary_logloss",
                callbacks=[lgb.early_stopping(100, verbose=False)])
        
        p = model.predict_proba(X_val)[:, 1]
        wyniki.append(brier_score_loss(Y_val, p))

    brier_all_param = np.mean(wyniki)

    return brier_klim, brier_pers, brier_reg, brier_all_param
