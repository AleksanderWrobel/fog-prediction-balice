# training file


import time
start = time.perf_counter()

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent))   # folder projektu

from data_for_training.data_for_training import training_data, validation_data, test_data
#from models.model_1 import model

import numpy as np
import lightgbm as lgb
from sklearn.metrics import brier_score_loss, average_precision_score

df_training = training_data(1)
df_validation = validation_data(1)
df_testing = test_data(1)


num_leaves = [7, 15, 31, 63]         # jeden z najważniejszych parametrów mówiących o wielkości drzewa (parametr złożoności). Więcej liści to bardziej szczegółowe reguły i większe ryzyko przeuczenia
max_depth = -1      # maksymalna głębokość, defoultowo ustawiona na -1
min_child_samples = [20, 50, 100, 200]      # min. liczba próbek w liściu – chroni przed uczeniem się pojedynczych przypadków, domyślnie 20
min_child_weight = 0.001     # robi to samo co wyżej, ale liczone jako „waga” próbek: suma p·(1−p) dla prognozowanych prawdopodobieństw. Próbki, przy których model jest już pewny (p ≈ 0), ważą prawie nic. Zwykle zostawia się domyślną wartość i steruje przez min_child_samples.
min_split_gain = 0.0    # Co robi: O ile przynajmniej musi spaść błąd, żeby podział się „opłacał”. Większa wartość oznacza mniej podziałów o znikomym zysku. Zwykle 0.
lr = [0.001, 0.005, 0.05]   # learning rate (mówi jak ostre mogą być korekty)
n_estimators = 2000     # Maksymalna liczba drzew. Z early stopping (z notebooka) ustawiamy wartość dużą np: 2000, a model sam kończy, gdy wynik na walidacji przestaje się poprawiać
subsample = 1.0   # Mówi, jaki ułamek próbek losujemy do budowy drzewa, np. 0.8
subsample_freq = 0   # Pyta co ile drzew losować próbki od nowa. Przy 0 subsample w ogólne nie działa, to częsta pułapka. Ustawia się 1.
colsample_bytree = 1.0   # Jaki ułamek cech losujemy dla każdego drzewa. Przy 0,8 drzewo nie widzi 20% cech, więc nie może oprzeć się tylko na jednej, np. WID.
reg_alpha = 0.0   #  Kara L1. Działa podobnie, ale potrafi wyzerować wartość liścia całkowicie. Rzadziej potrzebna.
reg_lambda = 0.0   #Kara L2 za duże wartości w liściach. Liść oparty na małej liczbie próbek dostaje „przyciśniętą” do zera, ostrożniejszą wartość. Typowo 0-10.
class_weight = None     #Co robi: Wagi klas, np. {0: 1, 1: 20} albo "balanced", czyli „godzina z mgłą liczy się 20 razy”. Model częściej ostrzega przed mgłą, ale jego prawdopodobieństwa przestają być prawdziwe: powie „40%” tam, gdzie mgła zdarza się w 5% przypadków. README (pułapka 3) mówi, że wtedy trzeba je potem kalibrować. Na start zostaw None.
subsample_for_bin = 200000  # Co robi: LightGBM nie sprawdza każdej możliwej wartości cechy. Dzieli ją na maks. 255 przedziałów (bins), co bardzo przyspiesza uczenie. Ten parametr mówi, na ilu próbkach wyznaczyć granice przedziałów. Mamy ok. 91 tys. próbek, czyli mniej, więc używa wszystkich. Nie ruszamy.
random_state = 42  #Co robi: Ziarno losowości. Ustaw liczbę, np. 42, a każde uruchomienie da ten sam model. Bez tego dwa uruchomienia różnią się trochę przez subsample, a nie wiesz wtedy, czy poprawa wynika z Twojej zmiany, czy z losu.
n_jobs = None  # Co robi: Na ilu rdzeniach procesora liczyć. None lub −1 oznacza wszystkie.
importance_type = "gain"  #Co robi: Jak liczyć ważność cech: "split" mówi, ile razy cechy użyto w podziale, a "gain", o ile łącznie zmniejszyła błąd. "gain" jest bardziej miarodajne. "split" faworyzuje cechy z wieloma różnymi wartościami.

for lr in lr:
    for num_leaves in num_leaves:
        for min_child_samples in min_child_samples:
            model = lgb.LGBMClassifier(
            # Rodzaj modelu i zadanie
                boosting_type="gbdt",       # oznacza gradient boosting, jest też rf czyli random forest do wyboru
                objective= "binary",        # jedyne które pasuje do danych i oczekiwanego przez nas wyniku
            # Wielkość jednego drzewa
                num_leaves=num_leaves,
                max_depth=max_depth,
                min_child_samples=min_child_samples,    
                min_child_weight=min_child_weight,
                min_split_gain=min_split_gain,
            # Liczba drzew i tempo uczenia
                n_estimators=n_estimators,
                learning_rate=lr,
            # Losowość: każde drzewo widzi trochę inne dane
                subsample=subsample,
                subsample_freq=subsample_freq,
                colsample_bytree=colsample_bytree,
            #    Po co ta losowość? Drzewa różnią się między sobą, przez co model mniej „wkuwa” dane treningowe i lepiej uogólnia. Typowe wartości to 0,7–0,9.

            #    Uwaga do naszych danych: sąsiednie godziny są do siebie bardzo podobne (korelacja TEMP z t−1 to 0,99). Losowanie godzin nie daje więc tak „różnych”  zbiorów, jak przy niezależnych próbkach. Nadal pomaga, tylko trochę słabiej.
                
            # Regularyzacja: kara za zbyt pewne liście
                reg_alpha=reg_alpha,
                reg_lambda=reg_lambda,

            # Niezbalansowane klasy
                class_weight=class_weight,

            # Sprawy techniczne
                subsample_for_bin=subsample_for_bin,
                random_state=random_state,
                n_jobs=n_jobs,
                importance_type=importance_type,
                verbose=-1,               # bez komunikatów technicznych
            )



            model.fit(
                df_training[1], df_training[2],
                eval_X=df_validation[1], eval_y=df_validation[2],          # na tym model sprawdza się po każdym drzewie
                eval_metric="binary_logloss",
                feature_name=df_training[0],
                callbacks=[lgb.early_stopping(50),   # stop, jeśli przez 50 drzew wynik na walidacji się nie poprawił
                        lgb.log_evaluation(100),
                        lgb.log_evaluation(150),
                        lgb.log_evaluation(200)], # co 100 drzew wypisz postęp
            )
            print("\nNajlepsza liczba drzew:", model.best_iteration_)



            p = model.predict_proba(df_testing[1])[:, 1]      # kolumna 1 = P(mgła); kolumna 0 = P(brak mgły) = 1 − p
            print(p[:5].round(3))


            brier_model = brier_score_loss(df_testing[2], p)
            brier_klim  = brier_score_loss(df_testing[2], np.full_like(p, df_testing[2].mean()))

            print("Brier - model:        ", round(brier_model, 4))
            print("Brier - klimatologia: ", round(brier_klim, 4))
            print("PR-AUC - model:       ", round(average_precision_score(df_testing[2], p), 3))
            print("PR-AUC - losowo:      ", round(df_testing[2].mean(), 3))


            waznosc = model.booster_.feature_importance("gain")
            for nazwa, w in sorted(zip(model.feature_name_, waznosc), key=lambda para: -para[1]):
                print(f"{nazwa:10s} {w:8.0f}")

koniec = time.perf_counter()
print(f"Czas: {koniec - start:.2f} s")


