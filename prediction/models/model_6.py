# XGBoost model 

import xgboost as xgb

# the parameters of the model need to be corrected
def multi_output_bdt_model(seed):
    return xgb.XGBClassifier(
        # tutaj wszystkie hiperparametry modelu
        tree_method="hist",
        eta = 0.05, # same as learning rate
        max_leaves = 15,  # same as num_leaves
        min_child_weight = 3, # same as min_child_samples
        subsample = 0.8, # same as in LightGMB
        colsample_bytree = 0.5, #same as in LightGMB
        n_estimators = 5000,
        multi_strategy = "multi_output_tree",
        grow_policy = "lossguide",   # lossguide is the same as in LightGBM, but the defult in XGBoost is "depthwise"
        random_state = seed,
        early_stopping_rounds = 1/learning_rate,
        reg_lambda = 0, # default is 1, but in LightGBM we used 0
        max_depth = 0,  # thanks to that, the tree doesn't have a maximum depth
    )

