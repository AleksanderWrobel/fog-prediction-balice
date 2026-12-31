# Fourth model, which is responsible for nowcasting fog 4 hours ahead

import lightgbm as lgb

# Parameters to define:

def model(seed):
    return lgb.LGBMClassifier(
        boosting_type="gbdt",   
        objective= "binary",       
        num_leaves=63,
        min_child_samples=20, 
        learning_rate=0.01,
        subsample=0.8,
        subsample_freq=1,
        colsample_bytree=0.3,
        reg_lambda=5,
        n_estimators= 20000,
        verbose=-1,
        random_state=seed
    )

