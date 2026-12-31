# Second model, which is responsible for nowcasting fog 2 hours ahead

import lightgbm as lgb

# Parameters to define:

def model(seed):
    return lgb.LGBMClassifier(
        boosting_type="gbdt",   
        objective= "binary",       
        num_leaves=31,
        min_child_samples=200, 
        learning_rate=0.005,
        subsample=1.0,
        subsample_freq=1,
        colsample_bytree=0.5,
        reg_lambda=10,
        n_estimators= 40000, 
        verbose=-1,
        random_state=seed
    )

