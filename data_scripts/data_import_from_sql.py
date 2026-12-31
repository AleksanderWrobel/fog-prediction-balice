# =====================================================================================
#  DESCRIPTION OF THE DATA USED IN THE PROJECT
#  Source 1: IMGW-PIB, SYNOP observations, station Kraków-Balice (code 12566),
#  files raw_data/IMGW_PIB_dane_terminowe_SYNOP/s_t_566_*.csv (no header, cp1250 encoding).
#  Full description of all 107 columns of the CSV file: raw_data/IMGW_PIB_dane_terminowe_SYNOP/s_t_format.txt.
#  Source 2: GIOŚ, air quality measurement database – hourly PM10 concentrations in Kraków,
#  files raw_data/GIOŚ_PM10/YYYY_PM10_1g.xlsx (table GIOS_PM10 in the database, script import_GIOS_to_sql.py).
# =====================================================================================
#
# The function data_import() (below in this file) returns a table df with 86 columns, years 2001–2025, every 1 h:
#   - columns 1–16 come from the IMGW CSV files (table IMGW in the database, schema.sql),
#   - columns 17–22 are calculated by the database (view IMGW_cechy in schema.sql),
#   - columns 23–25 are added by the function data_import() while cleaning the data,
#   - column 26 comes from GIOŚ (table GIOS_PM10, joined in the view IMGW_cechy),
#   - column 27 (WIDO) comes from the IMGW CSV files,
#   - columns 28–86 are calculated by the database (view IMGW_cechy in schema.sql).
#
# Column no. = column number in the files s_t_566_*.csv counted FROM 0, like the index in pandas
#              (df.iloc[:, no]). In Excel the column number is larger by 1 (A = 1).
# Status     = column with the measurement status: "8" = no measurement (-> NULL in the database),
#              "9" = no phenomenon (e.g. no precipitation -> 0), empty = correct measurement; "-" = the field has no status.
#
#  COLUMNS FROM THE IMGW CSV FILES
#  No. | Parameter                             | Name  | Column no. | Status (column no.)
#  ----+---------------------------------------+-------+------------+--------------------
#   1. | Year                                  | ROK   |   2        | -
#   2. | Month                                 | MC    |   3        | -
#   3. | Day                                   | DZ    |   4        | -
#   4. | Hour (UTC)                            | GG    |   5        | -
#   5. | Visibility [code]                     | WID   |  15        | WWID   (16)
#   6. | Present weather                       | POGB  |  52        | -
#   7. | Air temperature                       | TEMP  |  29        | WTEMP  (30)
#   8. | Dew point temperature                 | TPTR  |  39        | WTPTR  (40)
#   9. | Relative humidity                     | WLGW  |  37        | WWLGW  (38)
#  10. | Wind speed                            | FWR   |  25        | WFWR   (26)
#  11. | Wind direction                        | KRWR  |  23        | WKRWR  (24)
#  12. | Total cloud cover                     | NOG   |  21        | WNOG   (22)
#  13. | Low cloud cover                       | CLCM  |  54        | WCLCM  (55)
#  14. | Cloud base height [code]              | HPOD  |   6        | WHPOD  (7)
#  15. | Sea level pressure                    | PPPM  |  43        | WPPPM  (44)
#  16. | Precipitation in 6 hours              | WO6G  |  48        | WWO6G  (49)
#
#  CALCULATED COLUMNS (not in the CSV files)
#  No. | Parameter                             | Name               | Where it comes from
#  ----+---------------------------------------+--------------------+-----------------------------
#  17. | Dew point deficit                     | DEFICYT            | view IMGW_cechy (schema.sql)
#  18. | Temperature change in 3 h             | DT_3H              | view IMGW_cechy (schema.sql)
#  19. | Temperature change in 1 h             | DT_1H              | view IMGW_cechy (schema.sql)
#  20. | Change of dew point deficit in 2 h    | D_DEFICYT_2H       | view IMGW_cechy (schema.sql)
#  21. | Change of visibility code in 1 h      | DWID_1H            | view IMGW_cechy (schema.sql)
#  22. | Change of visibility code in 3 h      | DWID_3H            | view IMGW_cechy (schema.sql)
#  23. | Sky not visible (flag 0/1)            | NIEBO_NIEWIDOCZNE  | function data_import()
#  24. | Change of total cloud cover in 1 h    | D_NOG_1H           | function data_import()
#  25. | Change of cloud base code in 1 h      | D_HPOD_1H          | function data_import()
#
#  COLUMNS FROM GIOŚ (a different source than IMGW, a separate table in the database)
#  No. | Parameter                             | Name  | Where it comes from
#  ----+---------------------------------------+-------+------------------------------------------------
#  26. | PM10 concentration                    | PM10  | table GIOS_PM10 (import_GIOS_to_sql.py),
#      |                                       |       | joined in the view IMGW_cechy (schema.sql)
#
#  COLUMNS ADDED LATER (27–86) – all calculated in the view IMGW_cechy (schema.sql), except WIDO from the CSV file (no. 17, status 18)
#  No.    | Name                                | What it is
#  -------+-------------------------------------+-----------------------------------------------------------------
#  27.    | WIDO                                | Visibility from the observer [m]; only since 2011, NaN before
#  28–30. | DTPTR_1H, DTPTR_3H, DTPTR_6H        | Change of the dew point in 1, 3 and 6 h [°C]; positive = more moisture
#  31–33. | DPPPM_3H, DPPPM_12H, DPPPM_24H      | Change of pressure in 3, 12 and 24 h [hPa]; positive = a high is building up
#  34–35. | WIATR_U, WIATR_V                    | Wind components [m/s]: U > 0 blows to the east, V > 0 blows to the north;
#         |                                     | calm = 0, variable wind (KRWR = 999) = NaN
#  36.    | WIATR_ZMIENNY                       | Flag 0/1: variable wind direction (KRWR = 999)
#  37–39. | WIATR_U_6H, WIATR_V_6H, FWR_6H      | Means of the last 6 hours: U, V and wind speed [m/s]
#  40.    | NOG_6H                              | Mean cloud cover of the last 6 hours [oktas], NOG 9 counted as 8
#  41–48. | POGB_ZAMGLENIE, POGB_PLYTKA_MGLA,   | Flags 0/1 from the POGB code: 10; 11–12;
#         | POGB_MGLA_OST_1H, POGB_MGLA,        | 28; 40–49;
#         | POGB_MGLA_RZEDNIE,                  | 42–43;
#         | POGB_MGLA_GESTNIEJE,                | 46–47;
#         | POGB_DYM, POGB_OPAD                 | 04–05; 50–99
#  49.    | MGLA_TRWA_H                         | For how many hours in a row there has been fog (WID <= 3); 0 = no fog now
#  50.    | OD_MGLY_H                           | Hours since the last fog; 0 = there is fog now, at most 240
#  51.    | MGLA_24H                            | Number of foggy hours in the last 24 h (including the current one)
#  52.    | OD_OPADU_H                          | Hours since the last precipitation (POGB 50–99); at most 240
#  53.    | EL_SLONCA                           | Height of the Sun above the horizon [°]; negative = night
#  54–55. | OD_ZACHODU_H, DO_WSCHODU_H          | Hours since the last sunset and until the next sunrise
#  56.    | DT_OD_ZACHODU                       | Temperature change since sunset [°C]; NaN during the day
#  57–61. | EL_SLONCA_H1 … EL_SLONCA_H5         | Height of the Sun at hour t+1 … t+5 [°]
#  62–66. | DEFICYT_PROGN_H1 … DEFICYT_PROGN_H5 | Dew point deficit at hour t+1 … t+5 [°C], if the temperature and the dew point keep
#         |                                     | changing as in the last 3 h; <= 0 = the air should become saturated
#  67–71. | DT_WCZORAJ_H1 … DT_WCZORAJ_H5       | How much the temperature changed YESTERDAY from the same hour to the hour 1 … 5 h
#         |                                     | later [°C]
#  72–73. | WIDO_ILORAZ_1H, WIDO_ILORAZ_3H      | Visibility [m] now / visibility 1 (3) h ago; < 1 = falling; since 2011
#  74.    | WIDO_MIN_6H                         | Lowest visibility of the last 6 hours (including the current one) [m]; since 2011
#  75.    | NASYCENIE_TRWA_H                    | For how many hours in a row the dew point deficit has been <= 1 °C; 0 = it is larger now
#  76.    | CHLODZENIE_H                        | How many hours since sunset had a clear sky (NOG <= 2) and weak wind
#         |                                     | (FWR <= 2 m/s), i.e. strong cooling; NaN during the day
#  77–81. | MGLA_WCZORAJ_H1 … MGLA_WCZORAJ_H5   | Flag 0/1: was there fog (WID <= 3) YESTERDAY at the target hour (t+h−24)
#  82–86. | DEFICYT_WCZORAJ_H1 …                | Dew point deficit YESTERDAY at the target hour (t+h−24) [°C]
#         | DEFICYT_WCZORAJ_H5                  |
#
#  The ending _H1 … _H5 = forecast horizon: the +3 h model gets only the _H3 columns (data_for_training.py selects them).
#  Every feature in the row of hour t uses only observations from hour t and earlier. The position of the Sun
#  at hour t+h comes from astronomy, not from a measurement, so it does not reveal the future to the model either.
#
#  TG05 (ground temperature), USLN (sunshine duration) and ROSW (dew) were removed from the original list –
#  in 2001–2025 they are almost empty (TG05: only 2011–2015 and a part of 2025, USLN: almost only 2025,
#  ROSW: only since April 2015).
#
#
# -------------------------------------------------------------------------------------
#  DESCRIPTION OF EACH VARIABLE: what it is, its units, how to read the codes
#  (value ranges checked in the data from 2001–2025)
# -------------------------------------------------------------------------------------
#
#  1–4. ROK, MC, DZ, GG – TIME OF THE OBSERVATION
#       Year, month (1–12), day of the month (1–31), hour (0–23).
#       The hour is in UTC (the standard of SYNOP reports), so there is no daylight saving time.
#       Polish time = UTC + 1 h in winter, UTC + 2 h in summer.
#       Since 2001 there is an observation every 1 h (24 rows per day).
#
#  5.   WID – VISIBILITY [code 0–9]
#       The largest distance from which the observer can see and recognise an object.
#       Recorded as a code which stands for a RANGE of distances:
#           code: 0      1        2        3         4        5        6         7          8          9
#           from: 0 m    50 m     200 m    500 m     1 km     2 km     4 km      10 km      20 km      50 km
#           to:   50 m   200 m    500 m    1000 m    2 km     4 km     10 km     20 km      50 km      and more
#       (ranges checked against WIDO in metres from 2011–2025; code 0 does not occur in the data)
#       FOG = WID <= 3, i.e. visibility < 1000 m – this is the LABEL of our models.
#       Why the code and not metres: WIDA (automatic, column 19) and WIDO (observer, column 17)
#       exist only since 2011, and WIDA is missing in 2024 and in a part of 2025. WID is available in all years.
#
#  6.   POGB – PRESENT WEATHER [code 00–99, international WMO table "ww"]
#       Describes what the observer sees at the time of the observation. The most important groups of codes:
#           00–03  no phenomena (01 clouds dissolving, 02 no change, 03 clouds developing)
#           04–05  smoke, haze (smog, dust) – visibility reduced by dry particles
#           10     mist – visibility >= 1 km, humid air (often comes just before fog)
#           11–12  shallow fog near the ground (patches / continuous)
#           13, 17 lightning / thunderstorm without precipitation
#           20–29  phenomenon in the LAST hour, but not now (e.g. 28 = fog in the last hour)
#           36     low drifting snow
#           40–49  FOG:
#                  40 fog at a distance (not at the station), 41 fog in patches,
#                  42/43 fog becoming thinner, 44/45 no change, 46/47 fog has formed or is becoming thicker,
#                  48/49 fog depositing rime;
#                  even codes = sky visible, odd codes = sky not visible
#           50–59  drizzle,  60–69 rain,  70–79 snow,  80–99 showers and thunderstorms
#       This is a CODE, not a number – "46" is not "larger" than "10". For the model it is better to turn it
#       into group flags (e.g. is there fog 40–49, is there mist 10).
#
#  7.   TEMP – AIR TEMPERATURE [°C]
#       Measured 2 m above the ground, in a weather shelter. Range in the data: -26.5 … 37.2.
#
#  8.   TPTR – DEW POINT TEMPERATURE [°C]
#       The temperature to which the air has to cool down for water vapour to start condensing.
#       Always <= TEMP. The smaller the difference TEMP − TPTR (column DEFICYT), the closer the air is to
#       saturation and to fog. Range in the data: -29.1 … 23.4.
#
#  9.   WLGW – RELATIVE HUMIDITY [%]
#       How much water vapour there is in the air compared with the maximum possible at this temperature.
#       100% = saturation. Fog usually appears at 95–100%. Range in the data: 9 … 100.
#
#  10.  FWR – WIND SPEED [m/s]
#       Mean wind speed (whole numbers). Range in the data: 0 … 22.
#       0 = calm. Weak wind (about 0.5–3 m/s) favours radiation fog.
#
#  11.  KRWR – WIND DIRECTION [degrees, 0–360]
#       The direction FROM WHICH the wind blows, measured clockwise from the north:
#           90 = wind from the east, 180 = from the south, 270 = from the west, 360 = from the north.
#       Special values:
#           0   = calm (always together with FWR = 0) – there is no direction, this is NOT "north",
#           999 = variable wind (the direction keeps changing and cannot be determined).
#       For the model it is better to use the components u, v (because 359° and 1° are almost the same direction).
#
#  12.  NOG – TOTAL CLOUD COVER [oktas, 0–8]
#       What part of the sky is covered by clouds, in eighths:
#           0 = clear sky, 4 = half of the sky covered, 8 = the whole sky covered.
#       Special value: 9 = sky not visible (usually because of fog) – this is NOT "9 oktas".
#       In df from data_import(): 9 is replaced with 8, and the information is kept in the column NIEBO_NIEWIDOCZNE.
#
#  13.  CLCM – LOW CLOUD COVER [oktas, 0–8]
#       Amount of low clouds (e.g. stratus, cumulus); if there are none – of medium clouds.
#       The same scale as NOG: 0 = none, 8 = the whole sky. 9 = sky not visible.
#
#  14.  HPOD – CLOUD BASE HEIGHT [code 0–9]
#       Height above the ground at which the lowest cloud layer begins. The code stands for a range:
#           code: 0      1       2        3        4        5         6          7          8          9
#           from: 0 m    50 m    100 m    200 m    300 m    600 m     1000 m     1500 m     2000 m     2500 m
#           to:   50 m   100 m   200 m    300 m    600 m    1000 m    1500 m     2000 m     2500 m     and more / no clouds
#       No value ("/" in the file, NULL in the database) = sky not visible (NOG = 9), usually because of fog.
#       In df from data_import(): a missing value is replaced with 0 (cloud at the ground); the flag NIEBO_NIEWIDOCZNE tells them apart.
#       Why the code and not metres: HPON (metres) exists only since 2011, HPOD is available in all years.
#       A low base (codes 0–2) with a large cloud cover is low stratus, which can descend and turn into fog.
#
#  15.  PPPM – SEA LEVEL PRESSURE [hPa]
#       Atmospheric pressure converted ("reduced") to sea level, so that it can be
#       compared between stations at different heights. Range in the data: 975.3 … 1051.4.
#       High pressure = weak wind, clear nights, inversion – conditions that favour fog.
#
#  16.  WO6G – PRECIPITATION IN 6 HOURS [mm]
#       Total precipitation (rain, snow converted to water) of the PREVIOUS 6 hours. 1 mm = 1 litre per m².
#       Given ONLY at 00, 06, 12 and 18 UTC – empty (NULL) at the other hours.
#       Status "9" = no precipitation -> 0 mm. Range in the data: 0 … 63.1.
#       In df from data_import(): empty hours are filled with the last known value (ffill),
#       so every hour contains "the precipitation of the last completed 6-hour period".
#
#  17.  DEFICYT – DEW POINT DEFICIT [°C]
#       Calculated in the database (view IMGW_cechy) as TEMP − TPTR, rounded to 0.1 °C.
#       Tells by how many degrees the air still has to cool down to reach saturation:
#           0 = saturated air (fog is possible), 1–2 °C = close to saturation, > 5 °C = dry air.
#       Usually the most important single feature for fog forecasting.
#
#  18.  DT_3H – TEMPERATURE CHANGE IN 3 HOURS [°C]
#       Calculated in the database (view IMGW_cechy) as TEMP now − TEMP 3 hours earlier.
#           negative = the air is cooling down (e.g. in the evening and at night – it may approach the dew point),
#           positive = the air is warming up (e.g. after sunrise – fog usually clears).
#       NOTE: SQL goes back 3 ROWS, not 3 hours – it is the same only because since 2001
#       no hour is missing. The first 3 hours of 2001 are empty (NaN), because there are no data before them.
#
#  CHANGES IN TIME (columns 19–22 and 24–25) – common rules
#       Each of them = value NOW − value n hours EARLIER (n is in the name: _1H, _2H, _3H).
#       They show the model the TENDENCY: a decision tree asks about one feature at a time, so it will not
#       subtract e.g. WID at t and at t−1 by itself – a ready difference lets it ask "is visibility falling?" with one split.
#       As with DT_3H: calculated n ROWS back (since 2001 = n hours), the first n hours of 2001 = NaN.
#       In the season September–March the mean changes are ~0, but in the hour just before fog forms they are on average:
#       DT_1H ≈ −0.3 °C, DT_3H ≈ −1.1 °C, D_DEFICYT_2H ≈ −0.2 °C, DWID_1H ≈ −0.3, DWID_3H ≈ −0.6, D_HPOD_1H ≈ −0.4.
#
#  19.  DT_1H – TEMPERATURE CHANGE IN 1 HOUR [°C]
#       Calculated in the database (view IMGW_cechy) as TEMP now − TEMP one hour earlier. Range: -11.9 … 9.0.
#       Cooling rate in the last hour – adds faster changes to DT_3H.
#
#  20.  D_DEFICYT_2H – CHANGE OF THE DEW POINT DEFICIT IN 2 HOURS [°C]
#       Calculated in the database as (TEMP − TPTR) now − (TEMP − TPTR) 2 hours earlier. Range: -18.1 … 14.6.
#           negative = the air is GETTING CLOSER to saturation (e.g. evening cooling) – a signal before fog,
#           positive = the air is drying (e.g. after sunrise – fog clears).
#
#  21.  DWID_1H – CHANGE OF THE VISIBILITY CODE IN 1 HOUR [difference of codes]
#  22.  DWID_3H – CHANGE OF THE VISIBILITY CODE IN 3 HOURS [difference of codes]
#       Calculated in the database as WID now − WID 1 (3) hours earlier. Range: -6 … 6 (1 h), -7 … 7 (3 h).
#           negative = visibility is falling (e.g. mist is becoming thicker – often a sign of coming fog),
#           positive = visibility is rising (fog clears).
#       This is a difference of CODES, not metres: the codes stand for ranges of different widths (see column 5),
#       so "−1" can mean a drop of 500 m or of 10 km. It is enough to show the direction of the change.
#
#  23.  NIEBO_NIEWIDOCZNE – FLAG [0/1]
#       Added in the function data_import() (it is not in the database).
#           1 = the observer cannot see the sky (NOG = 9 and no HPOD in the source data), usually because of fog,
#           0 = sky visible.
#       Keeps the information that is lost after replacing NOG 9 -> 8 and missing HPOD -> 0.
#       This is NOT the fog label: it covers only about 28% of foggy hours (in shallow fog the sky is often visible).
#
#  24.  D_NOG_1H – CHANGE OF THE TOTAL CLOUD COVER IN 1 HOUR [oktas]
#       Calculated in data_import() as NOG now − NOG one hour earlier, AFTER replacing NOG 9 -> 8. Range: -8 … 8.
#           negative = the sky is clearing (e.g. in the evening – the start of strong cooling and of radiation fog),
#           positive = more clouds (clouds slow down the cooling).
#       Why not in the database: in the raw data the change 8 -> 9 (fog covered the sky) would give +1 okta.
#
#  25.  D_HPOD_1H – CHANGE OF THE CLOUD BASE CODE IN 1 HOUR [difference of codes]
#       Calculated in data_import() as HPOD now − HPOD one hour earlier, AFTER replacing missing HPOD with 0.
#       Range: -9 … 9. Negative = the cloud base is going down (descending stratus can turn into fog).
#       Why not in the database: in the raw data HPOD is empty (NULL) exactly during fog, so the difference would also
#       be empty in the most important hours. As in columns 21–22: this is a difference of codes, not metres.
#
#  26.  PM10 – PM10 CONCENTRATION [µg/m³]
#       Mass of particles with a diameter of up to 10 µm in 1 m³ of air. Source: GIOŚ, not IMGW.
#       Value = mean of two stations in Kraków: Al. Krasińskiego (city centre, next to a busy street)
#       and ul. Bulwarowa (Nowa Huta) – of those that have a measurement at the given hour.
#       Only these two stations measure every hour in the whole period 2003–2025 (Krasińskiego has no data in 2022,
#       so then PM10 = Bulwarowa alone). In the database, the table GIOS_PM10 also contains both stations separately
#       (PM10_KRAS, PM10_BULW) – only the mean goes to df.
#       Time: GIOŚ gives the time in CET (UTC+1) and the hour of the END of averaging; in the database it is converted to UTC,
#       so PM10 in the row of hour GG = mean of the hour GG−1 … GG UTC (just before the IMGW observation).
#       Missing values (NaN): all of 2001 and 2002 (GIOŚ has only daily means then) and about 1.5% of hours
#       in 2003–2025 (failures of both stations at once). We do not fill them – trees (boosting) can handle NaN.
#       Range in the data: 1 … 847.5. Daily limit: 50 µg/m³.
#       Why it matters for fog: dust particles are condensation nuclei on which water vapour condenses,
#       and high PM10 in winter means weak wind and an inversion – the same conditions favour fog.
#       In the season September–March the mean PM10 is about 111 µg/m³ with fog and about 64 µg/m³ without fog.



# =====================================================================================
#  PREPARING THE DATA FOR TRAINING
#  Reads the view IMGW_cechy from the database, fills missing values and corrects the special IMGW values.
#  How to run (from any folder):  python data_scripts/data_import_from_sql.py
# =====================================================================================


import sqlite3
import pandas as pd
from pathlib import Path



def data_import():
    # =====================================================================================
    #  1. READING THE DATA FROM THE DATABASE
    # =====================================================================================
    # We open the database baza.db read-only (mode=ro), so that nothing in it can be changed by accident,
    # and read the view IMGW_cechy into a pandas table (DataFrame).
    #
    # SELECT * FROM IMGW_cechy returns:
    # - the columns of the table IMGW,
    # - six calculated columns: DEFICYT (T − Td), DT_3H and DT_1H (temperature change in 3 h and 1 h),
    #   D_DEFICYT_2H (change of the deficit in 2 h), DWID_1H and DWID_3H (change of the visibility code in 1 h and 3 h),
    # - the column PM10 from the table GIOS_PM10 (GIOŚ data, joined by date and hour),
    # - 60 columns added later (WIDO and features 28–86 from the description at the top of the file),
    # - only rows from 2001 and later.
    # ORDER BY guarantees that the rows are sorted by time – diff() in step 3d
    # and the 48 h windows in data_for_training.py rely on it (SQL without ORDER BY does not promise any order).
    # It takes about 11 s, because the database calculates all features again at every read.
    path = Path(__file__).resolve().parent / "baza.db"     # baza.db is next to this file, in data_scripts/
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    df = pd.read_sql_query("SELECT * FROM IMGW_cechy ORDER BY ROK, MC, DZ, GG", connection)
    connection.close()


    # =====================================================================================
    #  2. PRECIPITATION IN 6 HOURS (WO6G) – FILLING THE HOURS WITHOUT A MEASUREMENT
    # =====================================================================================
    # WO6G is the MEASURED precipitation of the PREVIOUS 6 h, given only at 00, 06, 12 and 18 UTC.
    # ffill copies the last known value DOWN to the next 5 hours (e.g. the value from 06 goes to 07–11).
    # We do not interpolate: the value from 12 UTC is known only at 12:00, so interpolation would look into the future.
    df["WO6G"] = df["WO6G"].ffill()


    # =====================================================================================
    #  3. SKY NOT VISIBLE (NOG = 9) – FLAG, CLOUD BASE (HPOD), CLOUD COVER (NOG) AND THEIR CHANGES
    # =====================================================================================
    # When the observer cannot see the sky (most often because of fog), IMGW records:
    #   - NOG  = 9    (this is NOT "9 oktas" – the cloud cover scale is only 0–8),
    #   - HPOD = missing (NaN) – the cloud base cannot be measured then.
    # In the data from 2001–2025 there are 1796 such hours; in 1761 of them the observer records fog (POGB 40–49).
    # These are NOT lost measurements but a description of the state at time t, so we do not remove these rows
    # and do not copy values from neighbouring hours (ffill/interpolation would be physically wrong).
    #
    # THE ORDER MATTERS: the flag has to be created BEFORE replacing NOG 9 -> 8,
    # because later there would be no way to recognise these hours.

    # 3a. Flag: a new column 0/1 – 1 = sky not visible (NOG = 9), 0 = sky visible.
    #     Keeps the information that we lose in steps 3b and 3c.
    #     NOTE: this is NOT the fog label – it covers only about 28% of foggy hours
    #     (1761 of 6263 hours with POGB 40–49); in shallow fog the sky is often visible.
    df["NIEBO_NIEWIDOCZNE"] = (df["NOG"] == 9).astype(int)

    # 3b. HPOD: missing -> 0. Code 0 = cloud base below 50 m, i.e. "the cloud lies at the ground",
    #     which is physically the best description of a sky hidden by fog.
    #     (HPOD is the height of the CLOUD BASE, not visibility – visibility is in the column WID.)
    #     Code 0 also occurs naturally (very low cloud) – the flag from step 3a tells them apart.
    df["HPOD"] = df["HPOD"].fillna(0)

    # 3c. NOG: 9 -> 8. We treat a hidden sky as full cloud cover (8 oktas),
    #     so that the model does not see "9" as "more clouds than full cloud cover".
    df.loc[df["NOG"] == 9, "NOG"] = 8

    # 3d. Changes of NOG and HPOD in 1 h (value now − value one hour earlier).
    #     We calculate them HERE and not in the database, because it has to be done AFTER steps 3b and 3c: in the raw data
    #     the change 8 -> 9 ("fog covered the sky") would give +1 okta, and missing HPOD would give NaN exactly
    #     in foggy hours. diff(1) subtracts the previous ROW – this is the previous hour, because the rows are
    #     sorted by time (ORDER BY in step 1), and since 2001 no hour is missing.
    df["D_NOG_1H"] = df["NOG"].diff(1)      # negative = the sky is clearing, positive = more clouds
    df["D_HPOD_1H"] = df["HPOD"].diff(1)    # negative = the cloud base is going down (e.g. descending stratus)


    # =====================================================================================
    #  4. ORDER OF COLUMNS
    # =====================================================================================
    # Columns 1–26 stay in their old places (NIEBO_NIEWIDOCZNE, D_NOG_1H, D_HPOD_1H, then PM10),
    # and the columns added later follow them. In the view they are placed after PM10.
    # We deliberately do NOT fill the missing values (NaN) in PM10 and WIDO – see the descriptions at the top of the file.
    policzone_tutaj = ["NIEBO_NIEWIDOCZNE", "D_NOG_1H", "D_HPOD_1H"]
    z_widoku = [kolumna for kolumna in df.columns if kolumna not in policzone_tutaj]
    nr_pm10 = z_widoku.index("PM10")
    df = df[z_widoku[:nr_pm10] + policzone_tutaj + z_widoku[nr_pm10:]]

    return df




if __name__ == "__main__":
    df = data_import()          # we call the function and save the returned table

    # =====================================================================================
    #  5. CHECK – TABLE SIZE AND MISSING DATA
    # =====================================================================================
    print(df.shape)             # table size: (number of rows, number of columns)
    print(df.isna().sum())      # number of missing values (NaN) in each column

    print(df.iloc[7640,:])





