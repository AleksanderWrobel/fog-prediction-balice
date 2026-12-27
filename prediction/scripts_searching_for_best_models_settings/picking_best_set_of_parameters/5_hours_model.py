# W tym pliku weźmiemy sobie modele z folderu models, zrobimy sobie funkcje do testowania, które będą wypluwać wartość BSS i ostatecznie dzięki temu plikowi będziemy mogli ustalic, jaki set parametrów jest najlepszy dla modelu

import time
start = time.perf_counter()


from BDT_model_for_testing import bds_model
from brier_score import brier_scores

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent))   # folder prediction (stąd data_for_training)
FOLDER_WYNIKOW = Path(__file__).resolve().parent.parent   # scripts_searching_for_best_models_settings: tu są wszystkie CSV z wynikami

from data_for_training.data_for_training import training_data, validation_data, test_data, GRUPY_CECH

import numpy as np
from sklearn.metrics import brier_score_loss
import lightgbm as lgb


# Teraz będziemy sobie importować różne kombinacje parametrów i dla nich będziemy sprawdzać jak sobie model radzi

brier_klim, brier_pers, brier_reg, brier_all_param = brier_scores(5)

# Opis grup: GRUPY_CECH w data_for_training.py. Cechy z listy "cechy" (WID, TEMP, DEFICYT, ...) model dostaje zawsze,
# zestaw grup decyduje tylko o tym, które cechy dodatkowe do nich dokładamy.
zestawy_grup = [
    None,                                                                                              # wszystkie 12 grup
    [],                                                                                                # żadnej, tylko cechy z okna

    # Wszystko oprócz trzech najnowszych grup (trend_widzialnosci, warunki_mgly, wczoraj)
    ["widzialnosc_m", "tendencje", "slonce", "historia", "wiatr_chmury", "pogoda_flagi",
     "zmiany_temp", "zmiany_widz", "zmiany_chmur"],

    # Jak wyżej, ale bez zmian za 1-3 h
    ["widzialnosc_m", "tendencje", "slonce", "historia", "wiatr_chmury", "pogoda_flagi"],

    # Rdzeń (4 grupy) i rdzeń z dołożonymi pojedynczymi grupami
    ["widzialnosc_m", "tendencje", "slonce", "historia"],                                              # rdzeń
    ["widzialnosc_m", "tendencje", "slonce", "historia", "wiatr_chmury"],
    ["widzialnosc_m", "tendencje", "slonce", "historia", "pogoda_flagi"],
    ["widzialnosc_m", "tendencje", "slonce", "historia", "zmiany_temp", "zmiany_widz", "zmiany_chmur"],
    ["widzialnosc_m", "tendencje", "slonce", "historia", "trend_widzialnosci"],
    ["widzialnosc_m", "tendencje", "slonce", "historia", "warunki_mgly", "wczoraj"],

    # Zestawy mniejsze od rdzenia
    ["widzialnosc_m", "slonce", "historia"],
    ["widzialnosc_m", "historia"],
    ["tendencje", "slonce", "historia"],                                                               # rdzeń bez widzialnosc_m
    ["widzialnosc_m", "tendencje", "historia"],                                                        # rdzeń bez slonce
    ["widzialnosc_m", "tendencje", "slonce"],                                                          # rdzeń bez historia
]

# Wszystkie grupy oprócz jednej (12 zestawów): jeśli BSS spada poniżej 0, to pominięta grupa była potrzebna
for pominieta in GRUPY_CECH:
    zestawy_grup.append([grupa for grupa in GRUPY_CECH if grupa != pominieta])

# Tylko jedna grupa (12 zestawów): porównaj z grupy = [], żeby zobaczyć, ile ta grupa daje sama
for grupa in GRUPY_CECH:
    zestawy_grup.append([grupa])

# Ile godzin wstecz od chwili t (0 = teraz) model widzi cechy z okna
zestawy_godzin_wstecz = [
    [48, 24, 12, 6, 4, 3, 2, 1, 0],     # pełne okno. Razem z grupy = None to dokładnie model odniesienia, więc BSS musi wyjść 0
    [24, 6, 3, 1, 0],                   # z wczorajszym dniem
    [24, 3, 1, 0],
    [12, 6, 3, 1, 0],
    [6, 3, 1, 0],
    [3, 2, 1, 0],
    [3, 1, 0],
    [2, 1, 0],
    [1, 0],
    [0],                                # tylko teraz
]

# Cechy z listy "cechy", które model dostaje tylko dla chwili t, bez wartości sprzed kilku godzin.
# Każdy kolejny zestaw zawiera poprzedni i dokłada następne cechy, więc widać, od którego momentu wynik zaczyna się psuć.
zestawy_tylko_teraz = [
    [],                                                                     # żadne ograniczenie, wszystkie cechy z całego okna
    ["MC", "GG"],                                                           # ten sam zegar powtórzony dla każdej godziny
    ["MC", "GG", "KRWR"],                                                   # + kierunek wiatru
    ["MC", "GG", "KRWR", "WO6G", "PPPM", "POGB"],                           # + opad za 6 h, ciśnienie, kod pogody
    ["MC", "GG", "KRWR", "WO6G", "PPPM", "POGB", "PM10", "CLCM"],           # + pył i chmury niskie
    ["MC", "GG", "KRWR", "WO6G", "PPPM", "POGB", "PM10", "CLCM",            # wartości z przeszłości mają już tylko
     "TPTR", "WLGW", "FWR", "NOG"],                                         # WID, DEFICYT, TEMP i HPOD
]

BSS_tabel = []

import os
# Kombinacje już policzone w poprzednim uruchomieniu (zapisane w wyniki_5h.csv) – pomijamy je, żeby można było wznowić przerwany skrypt
zrobione = set()
if os.path.exists(FOLDER_WYNIKOW / "wyniki_5h.csv"):
    with open(FOLDER_WYNIKOW / "wyniki_5h.csv", encoding="utf-8") as plik:
        for linia in plik:
            _, godz, gr, tt = linia.rstrip("\n").split(";")
            zrobione.add((godz, gr, tt))
print(f"Już policzone: {len(zrobione)} kombinacji, te pomijamy", flush=True)

for tylko_teraz in zestawy_tylko_teraz:
    for grupy in zestawy_grup:
        for godziny_wstecz in zestawy_godzin_wstecz:

            # Przy samej chwili t tylko_teraz niczego nie zmienia, więc nie liczymy tego samego modelu kilka razy
            if godziny_wstecz == [0] and tylko_teraz != []:
                continue

            if (str(godziny_wstecz), str(grupy), str(tylko_teraz)) in zrobione:
                continue

            nazwa_cech, X_tr, Y_tr = training_data(5, grupy = grupy, godziny_wstecz = godziny_wstecz, tylko_teraz = tylko_teraz)
            _, X_val, Y_val = validation_data(5, grupy = grupy, godziny_wstecz = godziny_wstecz, tylko_teraz = tylko_teraz)


            wyniki = []
            for ziarno in [1, 2, 3]:
                model = bds_model(ziarno)
                model.fit(X_tr, Y_tr, eval_X=X_val, eval_y=Y_val, eval_metric="binary_logloss",
                        callbacks=[lgb.early_stopping(100, verbose=False)])
                
                p = model.predict_proba(X_val)[:, 1]
                wyniki.append(brier_score_loss(Y_val, p))

            brier = np.mean(wyniki)
            BSS = 1 - brier / brier_all_param

            BSS_tabel.append([BSS, grupy, godziny_wstecz, tylko_teraz])

            # zapis po każdej kombinacji, żeby nic nie przepadło
            print(f"{len(BSS_tabel)}  {BSS:+.4f}  {godziny_wstecz}  {grupy}  {tylko_teraz}", flush=True)
            with open(FOLDER_WYNIKOW / "wyniki_5h.csv", "a", encoding="utf-8") as plik:
                plik.write(f"{BSS};{godziny_wstecz};{grupy};{tylko_teraz}\n")


BSS_tabel.sort(key=lambda w: -w[0])        # w[0] = BSS, od najlepszego
print("\nNajlepsze 15:")
for BSS, grupy, godziny, tylko_teraz in BSS_tabel[:15]:
    print(f"{BSS:+.4f}  {godziny}  {grupy}  {tylko_teraz}")

'''
print(f"Brier score for klimatology: {brier_klim}")
print(f"Brier score for persystantion: {brier_pers}")
print(f"Brier score for logistic regression: {brier_reg}")
print(f"Brier score for bds model with all of parameters: {brier_all_param}")
'''


koniec = time.perf_counter()
print(f"Czas: {koniec - start:.2f} s")


