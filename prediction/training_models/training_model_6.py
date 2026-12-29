# multi hour model, which is responsible for nowcasting fog for 1 - 5 hours in the future


import sys
from pathlib import Path
import xgboost as xgb
from sklearn.metrics import brier_score_loss
import numpy as np

sys.path.append(str(Path(__file__).resolve().parent.parent))   # folder prediction (stąd data_for_training)

from models.model_6 import model
from data_for_training.data_for_training import training_data, validation_data, test_data


grupa = []
godziny_wstecz = []
tylko_teraz = []

nazwa_cech, X_tr, Y_tr = training_data(6, grupy = grupa, godziny_wstecz = godziny_wstecz, tylko_teraz = tylko_teraz)
_, X_val, Y_val = validation_data(6, grupy = grupa, godziny_wstecz = godziny_wstecz, tylko_teraz = tylko_teraz)
_, X_test, Y_test = test_data(6, grupy = grupa, godziny_wstecz = godziny_wstecz, tylko_teraz = tylko_teraz)

m = model()

def fit():
    return m.fit(X_tr, Y_tr,  eval_set=[(X_val, Y_val)], verbose=False)



