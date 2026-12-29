# Third model, which is responsible for nowcasting fog for 3 hour in the future

import lightgbm as lgb

# Parametry do definiowania:

def model(seed):
    return lgb.LGBMClassifier(
        boosting_type="gbdt",   
        objective= "binary",       
        num_leaves=31,
        min_child_samples=50, 
        learning_rate=0.01,
        subsample=1.0,
        subsample_freq=1,
        colsample_bytree=0.3,
        reg_lambda=10,
        n_estimators= 20000,
        verbose=-1,
        random_state=seed
    )

