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

df_training = training_data(3)
df_validation = validation_data(3)
df_testing = test_data(3)


num_leaves =  31  #[7, 15, 31, 63]         # jeden z najważniejszych parametrów mówiących o wielkości drzewa (parametr złożoności). Więcej liści to bardziej szczegółowe reguły i większe ryzyko przeuczenia (domyślnie = 31)

max_depth = -1      # maksymalna głębokość, defoultowo ustawiona na -1

min_child_samples = 30  #[20, 50, 100, 200]      # min. liczba próbek w liściu – chroni przed uczeniem się pojedynczych przypadków, domyślnie 20

min_child_weight = 0.001     # robi to samo co wyżej, ale liczone jako „waga” próbek: suma p·(1−p) dla prognozowanych prawdopodobieństw. Próbki, przy których model jest już pewny (p ≈ 0), ważą prawie nic. Zwykle zostawia się domyślną wartość i steruje przez min_child_samples.

min_split_gain = 0.0    # Co robi: O ile przynajmniej musi spaść błąd, żeby podział się „opłacał”. Większa wartość oznacza mniej podziałów o znikomym zysku. Zwykle 0.

lr = 0.005    #[0.001, 0.005, 0.05]   # learning rate (mówi jak ostre mogą być korekty)

n_estimators = 20000     # Maksymalna liczba drzew. Z early stopping (z notebooka) ustawiamy wartość dużą np: 2000, a model sam kończy, gdy wynik na walidacji przestaje się poprawiać

subsample = 1.0   # Mówi, jaki ułamek próbek losujemy do budowy drzewa, np. 0.8

subsample_freq = 0   # Pyta co ile drzew losować próbki od nowa. Przy 0 subsample w ogólne nie działa, to częsta pułapka. Ustawia się 1.

colsample_bytree = 1   # Jaki ułamek cech losujemy dla każdego drzewa. Przy 0,8 drzewo nie widzi 20% cech, więc nie może oprzeć się tylko na jednej, np. WID.

reg_alpha = 0.0   #  Kara L1. Działa podobnie, ale potrafi wyzerować wartość liścia całkowicie. Rzadziej potrzebna.

reg_lambda = 0.0   #Kara L2 za duże wartości w liściach. Liść oparty na małej liczbie próbek dostaje „przyciśniętą” do zera, ostrożniejszą wartość. Typowo 0-10.

class_weight = None     #Co robi: Wagi klas, np. {0: 1, 1: 20} albo "balanced", czyli „godzina z mgłą liczy się 20 razy”. Model częściej ostrzega przed mgłą, ale jego prawdopodobieństwa przestają być prawdziwe: powie „40%” tam, gdzie mgła zdarza się w 5% przypadków. README (pułapka 3) mówi, że wtedy trzeba je potem kalibrować. Na start zostaw None.

subsample_for_bin = 200000  # Co robi: LightGBM nie sprawdza każdej możliwej wartości cechy. Dzieli ją na maks. 255 przedziałów (bins), co bardzo przyspiesza uczenie. Ten parametr mówi, na ilu próbkach wyznaczyć granice przedziałów. Mamy ok. 91 tys. próbek, czyli mniej, więc używa wszystkich. Nie ruszamy.

random_state = 42  #Co robi: Ziarno losowości. Ustaw liczbę, np. 42, a każde uruchomienie da ten sam model. Bez tego dwa uruchomienia różnią się trochę przez subsample, a nie wiesz wtedy, czy poprawa wynika z Twojej zmiany, czy z losu.

n_jobs = None  # Co robi: Na ilu rdzeniach procesora liczyć. None lub −1 oznacza wszystkie.

importance_type = "gain"  #Co robi: Jak liczyć ważność cech: "split" mówi, ile razy cechy użyto w podziale, a "gain", o ile łącznie zmniejszyła błąd. "gain" jest bardziej miarodajne. "split" faworyzuje cechy z wieloma różnymi wartościami.



# Tutaj tworzymy model z naszymi parametrami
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


