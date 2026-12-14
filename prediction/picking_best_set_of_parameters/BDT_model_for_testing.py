# model for picking the best parameters:


# First model, which is responsible for nowcasting fog for 1 hour in the future


import lightgbm as lgb

def bds_model(ziarno):
    return lgb.LGBMClassifier(
    # Rodzaj modelu i zadanie
        boosting_type="gbdt",
        objective="binary",
        num_leaves=15,
        min_child_samples=100,
        learning_rate=0.01,       # szybciej, a wciąż wystarczająco dokładnie do porównań
        n_estimators=5000,        # tylko górny limit, o końcu decyduje early stopping
        colsample_bytree=0.5,
        subsample=0.8,
        subsample_freq=1,         
        random_state=ziarno,
        verbose=-1,
    )




