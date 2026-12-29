# Test modelu na +1 h: Brier score na danych TESTOWYCH (sezony 23–24) dla modeli odniesienia i dla naszego najlepszego modelu.
# Wszystkie wyniki są liczone na tym samym zbiorze testowym, więc można je bezpośrednio porównywać.
#
# Druga część: jak często model przewiduje POWSTANIE mgły (teraz nie ma mgły, za godzinę jest).

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))   # folder prediction (stąd training_models i data_for_training)

import numpy as np

from training_models.training_model_1 import best_model_Brier, X_val, Y_val, X_test, Y_test
from Brier_score import brier_scores


brier_klim, brier_pers, brier_reg, brier_all_param = brier_scores(1)

brier_best_settings, prognozy_val, prognozy_test = best_model_Brier(zwroc_prognozy=True)

# BSS = 1 - BS_model / BS_odniesienia: o ile procent nasz model jest lepszy od danego odniesienia (więcej = lepiej)
print(f"Brier score for climatology:                       {brier_klim:.5f}   BSS naszego modelu: {1 - brier_best_settings / brier_klim:+.4f}")
print(f"Brier score for persistence:                       {brier_pers:.5f}   BSS naszego modelu: {1 - brier_best_settings / brier_pers:+.4f}")
print(f"Brier score for logistic regression:               {brier_reg:.5f}   BSS naszego modelu: {1 - brier_best_settings / brier_reg:+.4f}")
print(f"Brier score for BDT model with all parameters:     {brier_all_param:.5f}   BSS naszego modelu: {1 - brier_best_settings / brier_all_param:+.4f}")
print(f"Brier score for BDT model with best settings:      {brier_best_settings:.5f}")


# ===================================== Powstawanie mgły =====================================
# Model podaje prawdopodobieństwo. Żeby powiedzieć "przewidział mgłę", trzeba wybrać próg:
# ostrzegamy, gdy P(mgła) >= próg. Próg wybieramy na WALIDACJI (największe CSI), a sprawdzamy na TEŚCIE,
# żeby test pozostał uczciwy.
#
# Tabela kontyngencji dla ostrzeżeń (a = trafienia, b = fałszywe alarmy, c = przeoczenia):
#   POD = a / (a + c)       – jaką część mgieł model przewidział (probability of detection)
#   FAR = b / (a + b)       – jaka część ostrzeżeń była fałszywa (false alarm ratio)
#   CSI = a / (a + b + c)   – critical success index, łączy jedno i drugie (0 = źle, 1 = idealnie)

progi = np.round(np.arange(0.02, 0.96, 0.01), 2)


def tabela(ostrzezenie, mgla):
    a = np.sum(ostrzezenie & mgla)          # ostrzegł i była mgła
    b = np.sum(ostrzezenie & ~mgla)         # ostrzegł, a mgły nie było
    c = np.sum(~ostrzezenie & mgla)         # nie ostrzegł, a mgła była
    return a, b, c


def csi(ostrzezenie, mgla):
    a, b, c = tabela(ostrzezenie, mgla)
    return a / (a + b + c) if a + b + c > 0 else 0.0


mgla_val  = Y_val.astype(bool)
mgla_test = Y_test.astype(bool)

# Powstanie mgły: teraz NIE ma mgły (WID > 3), a za godzinę jest
bez_mgly_teraz_test = (X_test["0-WID"] > 3).to_numpy()
powstanie_test = bez_mgly_teraz_test & mgla_test
print(f"\nPowstanie mgły w danych testowych: {powstanie_test.sum()} przypadków "
      f"(z {bez_mgly_teraz_test.sum()} godzin bez mgły teraz)")

wyniki_ziaren = []      # dla każdego ziarna: próg, POD i FAR dla powstania mgły, POD i FAR dla wszystkich mgieł
for p_val, p_test in zip(prognozy_val, prognozy_test):

    # 1) próg: największe CSI na walidacji (wszystkie godziny)
    prog = progi[np.argmax([csi(p_val >= t, mgla_val) for t in progi])]
    ostrzezenie_test = p_test >= prog

    # 2) powstanie mgły na teście: tylko godziny, w których teraz nie ma mgły
    a, b, c = tabela(ostrzezenie_test[bez_mgly_teraz_test], mgla_test[bez_mgly_teraz_test])
    pod_powstanie = a / (a + c)
    far_powstanie = b / (a + b) if a + b > 0 else 0.0

    # 3) dla porównania: wszystkie godziny z mgłą (też te, gdy mgła już jest)
    a_w, b_w, c_w = tabela(ostrzezenie_test, mgla_test)
    pod_wszystkie = a_w / (a_w + c_w)
    far_wszystkie = b_w / (a_w + b_w) if a_w + b_w > 0 else 0.0

    wyniki_ziaren.append([prog, a, a + c, pod_powstanie, far_powstanie, pod_wszystkie, far_wszystkie])

w = np.array(wyniki_ziaren, dtype=float)
print(f"Próg ostrzeżenia (wybrany na walidacji): {w[:, 0].mean():.2f}  (od {w[:, 0].min():.2f} do {w[:, 0].max():.2f} dla 10 ziaren)")
print(f"Powstanie mgły:   przewidziane {w[:, 1].mean():.1f} z {w[0, 2]:.0f}   "
      f"POD = {w[:, 3].mean():.3f} ± {w[:, 3].std():.3f}   FAR = {w[:, 4].mean():.3f} ± {w[:, 4].std():.3f}")
print(f"Wszystkie mgły:   POD = {w[:, 5].mean():.3f} ± {w[:, 5].std():.3f}   FAR = {w[:, 6].mean():.3f} ± {w[:, 6].std():.3f}")
print("(± = odchylenie standardowe między 10 ziarnami)")

# Jak wynik zależy od progu (średnia z ziaren): niższy próg = więcej wykrytych mgieł, ale więcej fałszywych alarmów
print("\nPowstanie mgły dla kilku stałych progów (średnia z 10 ziaren):")
print("  próg    POD     FAR")
for t in [0.1, 0.2, 0.3, 0.5]:
    pods, fars = [], []
    for p_test in prognozy_test:
        a, b, c = tabela((p_test >= t)[bez_mgly_teraz_test], mgla_test[bez_mgly_teraz_test])
        pods.append(a / (a + c))
        fars.append(b / (a + b) if a + b > 0 else 0.0)
    print(f"  {t:.1f}   {np.mean(pods):.3f}   {np.mean(fars):.3f}")
