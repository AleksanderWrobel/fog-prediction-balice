# Fog forecasting at Kraków-Balice airport

Machine learning models that forecast the **probability of fog 1 to 5 hours ahead** at Kraków-Balice airport (EPKK), trained on 25 years of hourly weather observations.

The main question: **is it better to train five separate models, one for each hour ahead, or one joint model for all five hours?**

📄 **[Read the full report (PDF, 20 pages)](report.pdf)**: physics of fog, data, method, all results and limitations.

This is my own project, started as part of the university course *Fundamentals of Environmental Physics*.

## Why it matters

When fog covers an airport, fewer aircraft can land and take off. Flights are delayed, cancelled or redirected to other airports, which [costs airports and airlines money](https://doi.org/10.5194/ascmo-5-101-2019) and causes problems for passengers. Kraków-Balice is especially exposed: in a [study of three airports in southern Poland](https://doi.org/10.4467/20833113PG.19.014.10918), it had the most days with fog.

A wrong forecast can be costly in both directions:

- **Missed fog:** the airport and airlines are not prepared, so aircraft may have to wait in the air or land somewhere else.
- **False alarm:** flights may be delayed or limited, although the weather is good.

The more often the forecast is wrong, the more passengers, airlines and the airport can lose. A reliable warning even a few hours ahead gives them time to change their plans.

## Results

- The forecast error (Brier score) of the LightGBM models is **21–24% lower than that of persistence** ("fog now means fog later") and **11–17% lower than that of logistic regression**.
- **One joint XGBoost model works about as well as five separate LightGBM models.** The differences (−0.2% to +3.1%) are not statistically significant for any hour.
- **New fog is still hard to predict.** The models forecast well that existing fog will last, but they warn about fewer than a third of the cases in which new fog forms.

![Brier score of all models for 1 to 5 hours ahead](data_analysis/images/brier_score.png)

| Brier score (lower = better) | +1 h | +2 h | +3 h | +4 h | +5 h |
|---|---|---|---|---|---|
| Climatology | 0.0313 | 0.0313 | 0.0313 | 0.0313 | 0.0313 |
| Persistence | 0.0112 | 0.0177 | 0.0218 | 0.0244 | 0.0265 |
| Logistic regression | 0.0103 | 0.0158 | 0.0192 | 0.0215 | 0.0235 |
| **5 LightGBM models** | **0.0086** | **0.0139** | 0.0170 | **0.0188** | **0.0208** |
| **1 joint XGBoost model** | 0.0088 | 0.0140 | **0.0169** | 0.0189 | 0.0210 |

The scores come from two seasons (2023/24 and 2024/25) that were not used for training or for choosing the settings.

## Data

- **Weather:** hourly observations from Kraków-Balice, 2001–2025 (IMGW-PIB)
- **Air quality:** hourly PM10 from two stations in Kraków, 2003–2025 (GIOŚ)

Fog means visibility below 1000 m. It is most frequent from October to December, at night and in the early morning, so the models are built for the season September–March.

![Share of hours with fog for each month and hour](data_analysis/images/fog_frequency.png)

## Method

1. **Features:** measurements and values calculated from them, such as the dew point deficit, recent changes in the weather and the height of the Sun.
2. **Split by whole seasons:** 18 for training, 4 for validation and 2 for the test. A random split would give scores that are too good, because neighbouring hours are very similar.
3. **Tuning on the validation data:** features, hyperparameters and learning rate, about 50 thousand trained models in total.
4. **Evaluation on the test data:** comparison with simple models, a block bootstrap for the uncertainty, warning scores (POD, FAR, CSI) and SHAP values.

## How to run it

You need [conda](https://github.com/conda-forge/miniforge). The database is in the repository, so you do not have to download any data.

```bash
git clone https://github.com/AleksanderWrobel/fog-prediction-balice.git
cd fog-prediction-balice
conda env create -f environment.yml
conda activate mgla-balice
```

Then open the notebooks and choose the environment `mgla-balice`. The results are already saved in them, so you can read them without running anything.

| Folder | Contents |
|---|---|
| [`data_scripts/`](data_scripts) | database, import and cleaning of the data |
| [`data_analysis/`](data_analysis) | when and in what conditions fog occurs, trends, wind and PM10 |
| [`prediction/data_for_training/`](prediction/data_for_training) | features, labels and the split of the data |
| [`prediction/model_selection/`](prediction/model_selection) | search for the best settings, with the results |
| [`prediction/models/`](prediction/models), [`training_models/`](prediction/training_models) | final models and their training |
| [`prediction/testing_models/`](prediction/testing_models) | evaluation on the test data and comparison of the two approaches |

The column names are in Polish. They are explained in English at the top of [`data_import_from_sql.py`](data_scripts/data_import_from_sql.py).

## Author

Aleksander Wróbel, Technical Physics student at AGH University of Krakow
[LinkedIn](https://www.linkedin.com/in/aleksander-wr%C3%B3bel-a72b49352/) · [awrobel@student.agh.edu.pl](mailto:awrobel@student.agh.edu.pl)

I used Claude as an assistant for code comments, translation and documentation. The research question, method and analysis are my own.

## License and data sources

The code is available under the [MIT License](LICENSE). The license does **not** cover the weather and air quality data, see [DATA_LICENSE.md](DATA_LICENSE.md).

> Źródłem pochodzenia danych jest Instytut Meteorologii i Gospodarki Wodnej – Państwowy Instytut Badawczy.
> Dane Instytutu Meteorologii i Gospodarki Wodnej – Państwowego Instytutu Badawczego zostały przetworzone.
>
> Źródło danych: Główny Inspektorat Ochrony Środowiska
