# Secound model, which is responsible for nowcasting fog for 2 hour in the future

import lightgbm as lgb

# Parametry do definiowania:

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

