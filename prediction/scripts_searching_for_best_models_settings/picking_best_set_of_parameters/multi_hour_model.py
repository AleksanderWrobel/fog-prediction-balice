# multi hour model

import time
start = time.perf_counter()

from BDT_model_for_testing import multi_output_bdt_model

import os
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent))   # folder prediction (stąd data_for_training)
FOLDER_WYNIKOW = Path(__file__).resolve().parent.parent   # scripts_searching_for_best_models_settings: tu są wszystkie CSV z wynikami

from data_for_training.data_for_training import training_data, validation_data, test_data, GRUPY_CECH

import numpy as np
from sklearn.metrics import brier_score_loss


nazwa_cech, X_tr, Y_tr = training_data(6)
_, X_val, Y_val = validation_data(6)


wyniki_all_param = []
for ziarno in [1, 2, 3]:
    model = multi_output_bdt_model(ziarno)
    model.fit(X_tr, Y_tr,  eval_set=[(X_val, Y_val)], verbose=False)

    # liczymy sobie brier score dla 5 godziny w przód
    p = model.predict_proba(X_val)          # kształt (n, 5): kolumna k = P(mgła) na +(k+1) h
    wyniki_all_param.append([brier_score_loss(Y_val[:, k], p[:, k]) for k in range(5)])
    print(f"ziarno {ziarno}: drzewa {model.best_iteration}", flush=True)

wyniki_all_param = np.array(wyniki_all_param)                   # (3 ziarna, 5 horyzontów)
BS_ref = wyniki_all_param.mean(axis=0)                          # (5,): Brier domyślnego modelu łącznego dla +1 … +5 h (średnia z ziaren)
print("Brier odniesienia: " + "  ".join(f"+{k + 1} h {BS_ref[k]:.5f}" for k in range(5)), flush=True)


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

# Zestawów "tylko jedna grupa" nie liczymy: w kampaniach LightGBM (+1 … +5 h) wszystkie wypadały wyraźnie gorzej.

# Ile godzin wstecz od chwili t (0 = teraz) model widzi cechy z okna.
# Tylko krótkie okna: w kampaniach LightGBM okna z 12, 24 i 48 h były najgorsze na każdym horyzoncie.
zestawy_godzin_wstecz = [
    [6, 3, 1, 0],
    [3, 2, 1, 0],
    [2, 1, 0],
    [1, 0],
    [0],                                # tylko teraz
]

# Cechy z listy "cechy", które model dostaje tylko dla chwili t, bez wartości sprzed kilku godzin.
# Trzy warianty: przy LightGBM ograniczenie 8–12 cech było najlepsze (+2 … +5 h) albo nic nie zmieniało (+1 h).
zestawy_tylko_teraz = [
    [],                                                                     # żadne ograniczenie, wszystkie cechy z całego okna
    ["MC", "GG", "KRWR", "WO6G", "PPPM", "POGB", "PM10", "CLCM"],           # 8 cech tylko z chwili t
    ["MC", "GG", "KRWR", "WO6G", "PPPM", "POGB", "PM10", "CLCM",            # 12 cech: wartości z przeszłości mają już tylko
     "TPTR", "WLGW", "FWR", "NOG"],                                         # WID, DEFICYT, TEMP i HPOD
]

PELNE_OKNO = [48, 24, 12, 6, 4, 3, 2, 1, 0]

# Lista wszystkich kombinacji. Pierwsza to dokładnie model odniesienia (wszystkie grupy, pełne okno, bez ograniczeń),
# więc jej Mean_BSS musi wyjść ok. 0 – to sprawdzenie, że wszystko jest policzone dobrze.
kombinacje = [(None, PELNE_OKNO, [])]
for tylko_teraz in zestawy_tylko_teraz:
    for grupy in zestawy_grup:
        for godziny_wstecz in zestawy_godzin_wstecz:
            # Przy samej chwili t tylko_teraz niczego nie zmienia, więc nie liczymy tego samego modelu kilka razy
            if godziny_wstecz == [0] and tylko_teraz != []:
                continue
            kombinacje.append((grupy, godziny_wstecz, tylko_teraz))


# Wznawianie: kombinacje już zapisane w wyniki_multi_hour.csv pomijamy, więc przerwany skrypt można po prostu uruchomić ponownie.
# Wiersz pliku: Mean_BSS;BSS_1h;…;BSS_5h;godziny_wstecz;grupy;tylko_teraz – kombinację opisują trzy ostatnie pola.
PLIK_WYNIKOW = FOLDER_WYNIKOW / "wyniki_multi_hour.csv"
zrobione = set()
if os.path.exists(PLIK_WYNIKOW):
    with open(PLIK_WYNIKOW, encoding="utf-8") as plik:
        for linia in plik:
            pola = linia.rstrip("\n").split(";")
            zrobione.add((pola[-3], pola[-2], pola[-1]))
print(f"Kombinacji: {len(kombinacje)}, już policzone: {len(zrobione)}", flush=True)


BSS_tabel = []

for grupy, godziny_wstecz, tylko_teraz in kombinacje:

    if (str(godziny_wstecz), str(grupy), str(tylko_teraz)) in zrobione:
        continue

    nazwa_cech, X_tr, Y_tr = training_data(6, grupy = grupy, godziny_wstecz = godziny_wstecz, tylko_teraz = tylko_teraz)
    _, X_val, Y_val = validation_data(6, grupy = grupy, godziny_wstecz = godziny_wstecz, tylko_teraz = tylko_teraz)

    wyniki = []
    for ziarno in [1, 2, 3]:
        model = multi_output_bdt_model(ziarno)
        model.fit(X_tr, Y_tr,  eval_set=[(X_val, Y_val)], verbose=False)

        p = model.predict_proba(X_val)          # kształt (n, 5): kolumna k = P(mgła) na +(k+1) h
        wyniki.append([brier_score_loss(Y_val[:, k], p[:, k]) for k in range(5)])

    wyniki = np.array(wyniki)                   # (3 ziarna, 5 horyzontów)
    BS_now = wyniki.mean(axis=0)                # (5,): średnia z ziaren
    BSS_h = 1 - BS_now / BS_ref                 # (5,): BSS osobno dla każdego horyzontu, każdy względem własnego odniesienia
    Mean_BSS = BSS_h.mean()                     # średnia z 5 horyzontów, każdy waży tyle samo. Im WIĘKSZE, tym lepiej

    BSS_tabel.append([Mean_BSS, grupy, godziny_wstecz, tylko_teraz])

    # zapis po każdej kombinacji, żeby nic nie przepadło
    print(f"{len(BSS_tabel)}  {Mean_BSS:+.4f}  [" + " ".join(f"{b:+.4f}" for b in BSS_h) + f"]  {godziny_wstecz}  {grupy}  {tylko_teraz}", flush=True)
    with open(PLIK_WYNIKOW, "a", encoding="utf-8") as plik:
        plik.write(f"{Mean_BSS};{';'.join(str(b) for b in BSS_h)};{godziny_wstecz};{grupy};{tylko_teraz}\n")


koniec = time.perf_counter()
print(f"Czas: {koniec - start:.2f} s")

