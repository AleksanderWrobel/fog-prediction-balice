# First model, which is responsible for nowcasting fog for 1 hour in the future

import lightgbm as lgb

# Parametry do definiowania:

def model(seed):
    return lgb.LGBMClassifier(
        boosting_type="gbdt",   
        objective= "binary",       
        num_leaves=63,
        min_child_samples=100, 
        learning_rate=0.003,
        subsample=0.8,
        subsample_freq=1,
        colsample_bytree=0.7,
        reg_lambda=10,
        n_estimators= 67000,
        verbose=-1,
        random_state=seed
    )

