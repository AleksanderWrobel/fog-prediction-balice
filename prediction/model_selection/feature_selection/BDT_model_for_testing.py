# model for picking the best parameters:


# First model, which is responsible for nowcasting fog 1 hour ahead


import lightgbm as lgb
import xgboost as xgb

def bds_model(ziarno):
    return lgb.LGBMClassifier(
    # Type of model and task
        boosting_type="gbdt",
        objective="binary",
        num_leaves=15,
        min_child_samples=100,
        learning_rate=0.01,       # faster, and still accurate enough for comparisons
        n_estimators=5000,        # only an upper limit, early stopping decides when to stop
        colsample_bytree=0.5,
        subsample=0.8,
        subsample_freq=1,         
        random_state=ziarno,
        verbose=-1,
    )



def multi_output_bdt_model(ziarno):
    return xgb.XGBClassifier(
        # all hyperparameters of the model
        tree_method="hist",
        eta = 0.05, # same as learning rate
        max_leaves = 15,  # same as num_leaves
        min_child_weight = 3, # same as min_child_samples
        subsample = 0.8, # same as in LightGBM
        colsample_bytree = 0.5, #same as in LightGBM
        n_estimators = 5000,
        multi_strategy = "multi_output_tree",
        grow_policy = "lossguide",   # lossguide is the same as in LightGBM, but the default in XGBoost is "depthwise"
        random_state = ziarno,
        early_stopping_rounds = 100,
        reg_lambda = 0, # default is 1, but in LightGBM we used 0
        max_depth = 0,  # thanks to that, the tree doesn't have a maximum depth
    )





