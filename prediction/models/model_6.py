# XGBoost model – one joint model for all horizons (+1 h … +5 h)
# Settings from the files in model_selection:
#   hyperparameters – wyniki_multi_hour_hiperparametry.csv (the best of 960 combinations)
#   learning rate   – wyniki_multi_hour_learning_rate.csv (lr 0.01, early stopping stopped at about 2100 trees)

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
        n_estimators = 20000,             # upper limit; early stopping decides when to stop (about 2100 trees)
        early_stopping_rounds = 100,
        multi_strategy = "multi_output_tree",
        grow_policy = "lossguide",        # lossguide is the same as in LightGBM, but the default in XGBoost is "depthwise"
        max_depth = 0,                    # thanks to that, the tree doesn't have a maximum depth
        random_state = seed,
    )
