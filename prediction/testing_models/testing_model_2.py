# Test modelu na +2 h: Brier score na danych TESTOWYCH (sezony 23–24) dla modeli odniesienia i dla naszego najlepszego modelu.
# Wszystkie wyniki są liczone na tym samym zbiorze testowym, więc można je bezpośrednio porównywać.

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))   # folder prediction (stąd training_models i data_for_training)

from training_models.training_model_2 import best_model_Brier
from Brier_score import brier_scores


brier_klim, brier_pers, brier_reg, brier_all_param = brier_scores(2)

brier_best_settings = best_model_Brier()

# BSS = 1 - BS_model / BS_odniesienia: o ile procent nasz model jest lepszy od danego odniesienia (więcej = lepiej)
print(f"Brier score for climatology:                       {brier_klim:.5f}   BSS naszego modelu: {1 - brier_best_settings / brier_klim:+.4f}")
print(f"Brier score for persistence:                       {brier_pers:.5f}   BSS naszego modelu: {1 - brier_best_settings / brier_pers:+.4f}")
print(f"Brier score for logistic regression:               {brier_reg:.5f}   BSS naszego modelu: {1 - brier_best_settings / brier_reg:+.4f}")
print(f"Brier score for BDT model with all parameters:     {brier_all_param:.5f}   BSS naszego modelu: {1 - brier_best_settings / brier_all_param:+.4f}")
print(f"Brier score for BDT model with best settings:      {brier_best_settings:.5f}")
