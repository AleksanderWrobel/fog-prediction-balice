# Data sources and terms of use

The [MIT License](LICENSE) covers only the code of this project. It does **not** cover the measurement data, which belong to their providers and have their own terms of use:

- the database `data_scripts/baza.db`, which was built from the original files of IMGW-PIB and GIOŚ,
- the original files themselves (folder `raw_data/`), which are not included in this repository.

## IMGW-PIB: weather observations

Hourly SYNOP observations from the Kraków-Balice station, from the Institute of Meteorology and Water Management – National Research Institute (IMGW-PIB), <https://danepubliczne.imgw.pl>.

Notices required by IMGW-PIB:

> Źródłem pochodzenia danych jest Instytut Meteorologii i Gospodarki Wodnej – Państwowy Instytut Badawczy.
>
> Dane Instytutu Meteorologii i Gospodarki Wodnej – Państwowego Instytutu Badawczego zostały przetworzone.

In English: *The source of the data is the Institute of Meteorology and Water Management – National Research Institute. The data of the Institute have been processed.*

The use of these data for business purposes may require an agreement with IMGW-PIB. Before any commercial use, check the [IMGW-PIB terms of use](https://danepubliczne.imgw.pl/docs/regulamin_udostepniania_danych.pdf) (in Polish).

## GIOŚ: air quality measurements

Hourly PM10 concentrations from two stations in Kraków, from the Chief Inspectorate of Environmental Protection (GIOŚ), <https://powietrze.gios.gov.pl/pjp/archives>.

Notice required by GIOŚ:

> Źródło danych: Główny Inspektorat Ochrony Środowiska

In English: *Data source: Chief Inspectorate of Environmental Protection.*

See the [GIOŚ rules for the reuse of data](https://www.gov.pl/web/gios/ponowne-wykorzystywanie-danych) (in Polish).

## How the data were processed

The observations were combined in one SQLite database. The PM10 time stamps were converted to UTC, the mean of the two PM10 stations was calculated, and additional features were derived from the measurements. The scripts are in `data_scripts/`.

The data are provided without any warranty. The data providers are not responsible for the results of this project.
