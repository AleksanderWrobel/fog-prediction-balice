# XGBoost model – jeden wspólny model dla wszystkich horyzontów (+1 h … +5 h)
# Ustawienia z plików w scripts_searching_for_best_models_settings:
#   hiperparametry – wyniki_multi_hour_hiperparametry.csv (najlepsze z 960 kombinacji)
#   learning rate  – wyniki_multi_hour_learning_rate.csv (lr 0.01, early stopping zatrzymywał się na ok. 2100 drzewach)

import xgboost as xgb


def model(seed):
    return xgb.XGBClassifier(
        tree_method = "hist",
        eta = 0.01,                       # same as learning rate
        max_leaves = 31,                  # same as num_leaves
        min_child_weight = 1,             # same as min_child_samples
        subsample = 1.0,                  # same as in LightGBM
        colsample_bytree = 0.2,           # same as in LightGBM
        reg_lambda = 30,
        n_estimators = 20000,             # limit; o końcu decyduje early stopping (ok. 2100 drzew)
        early_stopping_rounds = 100,
        multi_strategy = "multi_output_tree",
        grow_policy = "lossguide",        # lossguide is the same as in LightGBM, but the default in XGBoost is "depthwise"
        max_depth = 0,                    # thanks to that, the tree doesn't have a maximum depth
        random_state = seed,
    )
