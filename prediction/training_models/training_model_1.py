# training file


import time
start = time.perf_counter()

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent))   # folder projektu

from data_for_training.data_for_training import training_data, validation_data, test_data
from models.model_1 import model

import numpy as np
import lightgbm as lgb
from sklearn.metrics import brier_score_loss, average_precision_score

df_training = training_data(1)
df_validation = validation_data(1)
df_testing = test_data(1)






# Tutaj będziemy trenować model i przeprowadzać jego validację
# Nazwy cech model bierze z nazw kolumn tabeli X (data_for_training zwraca DataFrame), więc nie podajemy feature_name.
model.fit(
    df_training[1], df_training[2],
    eval_X=df_validation[1], eval_y=df_validation[2],          # na tym model sprawdza się po każdym drzewie
    eval_metric="binary_logloss",
    callbacks=[lgb.early_stopping(50),   # stop, jeśli przez 50 drzew wynik na walidacji się nie poprawił
            lgb.log_evaluation(50)], # co 50 drzew wypisz postęp
)
print("\nNajlepsza liczba drzew:", model.best_iteration_)

 

# =====================================================================================
#  OCENA MODELU
# =====================================================================================
# Przy dobieraniu parametrów patrzymy TYLKO na walidację. Zbiór testowy to egzamin końcowy:
# liczymy go raz, gdy parametry są już ustalone. Gdybyśmy wybierali parametry po wyniku testu,
# dopasowalibyśmy je do akurat tych dwóch zim i wynik testu byłby zbyt optymistyczny.
OCENA_NA_TESCIE = False      # przełącz na True dopiero na sam koniec, dla ostatecznej wersji modelu

if OCENA_NA_TESCIE:
    nazwa_zbioru, X_ocena, y_ocena = "TEST", df_testing[1], df_testing[2]
else:
    nazwa_zbioru, X_ocena, y_ocena = "WALIDACJA", df_validation[1], df_validation[2]

p = model.predict_proba(X_ocena)[:, 1]      # kolumna 1 = P(mgła); kolumna 0 = P(brak mgły) = 1 − p


# Punkty odniesienia (prognozy "bez modelu"). Oba liczone WYŁĄCZNIE z danych treningowych –
# prognoza nie może znać średniej z okresu, który przewiduje.
#
# 1. Klimatologia: zawsze to samo prawdopodobieństwo = odsetek godzin z mgłą w treningu (ok. 4,8%).
p_klim = np.full(len(y_ocena), df_training[2].mean())

# 2. Persystencja: "za godzinę będzie tak jak teraz". W wersji probabilistycznej:
#    jeśli teraz jest mgła (0-WID <= 3) -> P(mgła) = jak często w treningu mgła po mgle się utrzymywała (ok. 80%),
#    jeśli teraz nie ma mgły            -> P(mgła) = jak często w treningu mgła powstawała z niczego (ok. 1%).
#    Przy +1 h to bardzo mocny przeciwnik: mgła trwa średnio kilka godzin, więc persystencja myli się
#    tylko przy powstawaniu i zanikaniu mgły. Model jest coś wart dopiero wtedy, gdy ją pokonuje.
mgla_teraz_tr = df_training[1]["0-WID"] <= 3
mgla_teraz    = X_ocena["0-WID"] <= 3
p_pers = np.where(mgla_teraz, df_training[2][mgla_teraz_tr].mean(), df_training[2][~mgla_teraz_tr].mean())

brier_model = brier_score_loss(y_ocena, p)
brier_klim  = brier_score_loss(y_ocena, p_klim)
brier_pers  = brier_score_loss(y_ocena, p_pers)


# Brier Skill Score = o ile procent model zmniejsza błąd względem punktu odniesienia (0 = tak samo, 1 = idealnie).
print(f"\nOcena na zbiorze: {nazwa_zbioru}  ({len(y_ocena)} próbek, mgła w {y_ocena.mean():.1%} z nich)")
print("Brier - model:        ", round(brier_model, 4))
print("Brier - persystencja: ", round(brier_pers, 4))
print("Brier - klimatologia: ", round(brier_klim, 4))
print(f"BSS vs persystencja:   {1 - brier_model / brier_pers:.3f}")
print(f"BSS vs klimatologia:   {1 - brier_model / brier_klim:.3f}")
print("PR-AUC - model:       ", round(average_precision_score(y_ocena, p), 3))
print("PR-AUC - losowo:      ", round(y_ocena.mean(), 3))

print()


waznosc = model.booster_.feature_importance("gain")
for nazwa, w in sorted(zip(model.feature_name_, waznosc), key=lambda para: -para[1]):
    print(f"{nazwa:10s} {w:8.0f}")





koniec = time.perf_counter()
print(f"Czas: {koniec - start:.2f} s")


