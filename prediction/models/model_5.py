# Fifth model, which is responsible for nowcasting fog for 5 hour in the future

import lightgbm as lgb

# Parametry do definiowania:

def model(seed):
    return lgb.LGBMClassifier(
        boosting_type="gbdt",   
        objective= "binary",       
        num_leaves=31,
        min_child_samples=200, 
        learning_rate=0.003,
        subsample=1.0,
        subsample_freq=1,
        colsample_bytree=0.3,
        reg_lambda=0,
        n_estimators= int(200 / 0.003),
        verbose=-1,
        random_state=seed
    )

