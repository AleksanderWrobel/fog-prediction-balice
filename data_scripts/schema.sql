CREATE TABLE IF NOT EXISTS IMGW(
    ROK INT, --Year of the observation IMGW
    MC INT, --Month of the observation (1–12) IMGW
    DZ INT, --Day of the month IMGW
    GG INT, --Hour of the observation (0–23) IMGW
    WID INT, --Visibility [code 0-9], 0-3 = fog (<1000 m) IMGW
    POGB INT, --Present weather [code] 40–49 fog, 10 mist IMGW
    TEMP FLOAT, --Air temperature [°C] IMGW
    TPTR FLOAT, --Dew point temperature [°C] IMGW
    WLGW FLOAT, --Relative humidity [%] IMGW
    FWR FLOAT, --Wind speed [m/s] IMGW
    KRWR FLOAT, --Wind direction [°] 999 = variable wind IMGW
    NOG INT, --Total cloud cover [oktas] IMGW
    CLCM INT, --Low cloud cover [oktas] IMGW
    HPOD INT, --Cloud base height [code 0-9]: 0 <50 m, 1 50-100, 2 100-200, 3 200-300, 4 300-600, 5 600-1000, 6 1000-1500, 7 1500-2000, 8 2000-2500, 9 >=2500 m or no clouds; NULL ("/") = sky not visible (NOG=9) IMGW
    PPPM FLOAT, --Sea level pressure [hPa] IMGW
    WO6G FLOAT, --Precipitation in 6 hours [mm] IMGW
    WIDO FLOAT, --Visibility from the observer [m], more precise than the WID code; only since 2011 (NULL before) IMGW
    PRIMARY KEY (ROK, MC, DZ, GG) --thanks to this, SQL will not accept two rows with the same hour
);


-- PM10 concentration from GIOŚ (Kraków), every 1 h, since 2003. Filled by the script import_GIOS_to_sql.py.
-- The time is converted to UTC (as in IMGW): the value at hour GG is the mean of the hour GG-1 … GG UTC.
CREATE TABLE IF NOT EXISTS GIOS_PM10(
    ROK INT, --Year (UTC)
    MC INT, --Month (UTC)
    DZ INT, --Day of the month (UTC)
    GG INT, --Hour of the END of the averaging period (0–23 UTC)
    PM10_KRAS FLOAT, --PM10 [µg/m³], station Kraków, Al. Krasińskiego (no data in the whole of 2022)
    PM10_BULW FLOAT, --PM10 [µg/m³], station Kraków, ul. Bulwarowa
    PM10 FLOAT, --PM10 [µg/m³], mean of the available stations (Krasińskiego, Bulwarowa); NULL if neither has a measurement
    PRIMARY KEY (ROK, MC, DZ, GG)
);


-- View with features calculated from IMGW and with PM10 from GIOŚ joined. It does not store data, it only calculates them at every SELECT.
-- The view can be safely deleted and created again (DROP + CREATE), because nothing is stored in it.
-- Thanks to that a change in the definition of the view works at once, without deleting baza.db.
-- LEFT JOIN: we take ALL IMGW hours; if GIOŚ does not have a given hour (e.g. 2001–2002), PM10 = NULL.
--
-- Changes in time (DT_*, D_*, DWID_*, DTPTR_*, DPPPM_*) = value now − value n hours earlier.
-- LAG(x, n) OVER czas takes x from the row n positions earlier, in the order defined
-- in the window "czas" (WINDOW at the end of the view). Since 2001 no hour is missing, so n rows = n hours.
-- The first hours of 2001 are NULL, because there are no earlier data.
-- We do NOT calculate the changes of NOG and HPOD here, but in data_import() – only there NOG = 9 and missing HPOD
-- are corrected, and a difference calculated on the raw codes would make no physical sense.
--
-- RULE: every feature in the row of hour t uses only observations from hour t and EARLIER.
-- Otherwise the model would see the future. That's why the windows always have "n PRECEDING AND CURRENT ROW".
--
-- Features with the ending _H1 … _H5 depend on the forecast horizon: _H3 is for the model that forecasts t+3 h.
-- data_for_training.py selects the right column for a given model.
--
-- The view uses the functions SIN, COS, ACOS etc. (position of the Sun). SQLite from the conda environment mgla-balice has them;
-- some older database browsers will show the error "no such function" for this view.
DROP VIEW IF EXISTS IMGW_cechy;
CREATE VIEW IMGW_cechy AS
WITH

-- STEP 1: IMGW observations + PM10 and helper values calculated from a single row.
dane AS (
    SELECT I.*, G.PM10,
           ROW_NUMBER() OVER (ORDER BY I.ROK, I.MC, I.DZ, I.GG) AS NR,     --hour number, used to count "how many hours ago"
           I.WID <= 3 AS JEST_MGLA,                                         --1 = fog (visibility < 1000 m)
           I.POGB BETWEEN 50 AND 99 AS JEST_OPAD,                           --1 = precipitation at the time of the observation
           ROUND(I.TEMP - I.TPTR, 1) <= 1 AS JEST_WILGOTNO,                 --1 = air close to saturation (deficit <= 1 °C)
           I.NOG <= 2 AND I.FWR <= 2 AS JEST_CHLODZENIE,                    --1 = almost clear sky and weak wind (at night: strong cooling)
           --Wind as a vector. KRWR is the direction FROM WHICH it blows, hence the minus. 999 = variable -> NULL; calm -> 0.
           CASE WHEN I.KRWR <> 999 THEN -I.FWR * SIN(RADIANS(I.KRWR)) END AS U,
           CASE WHEN I.KRWR <> 999 THEN -I.FWR * COS(RADIANS(I.KRWR)) END AS V,
           --Day of the year as an angle [radians], needed for the position of the Sun
           2 * PI() / 365 * (STRFTIME('%j', PRINTF('%04d-%02d-%02d', I.ROK, I.MC, I.DZ)) - 1 + (I.GG - 12) / 24.0) AS B
    FROM IMGW AS I
    LEFT JOIN GIOS_PM10 AS G USING (ROK, MC, DZ, GG)
    WHERE I.ROK >= 2001   --LAG goes back by rows, not hours; before 2001 the data are every 3 h
),

-- STEPS 2–4: position of the Sun above the airport (50.078° N, 19.785° E), NOAA formulas. Does not depend on measurements.
-- DEKL = declination of the Sun [rad], ROWN_CZASU = difference between solar time and clock time [min]
slonce_1 AS (
    SELECT *,
           0.006918 - 0.399912*COS(B) + 0.070257*SIN(B) - 0.006758*COS(2*B) + 0.000907*SIN(2*B)
                    - 0.002697*COS(3*B) + 0.00148*SIN(3*B) AS DEKL,
           229.18 * (0.000075 + 0.001868*COS(B) - 0.032077*SIN(B) - 0.014615*COS(2*B) - 0.040849*SIN(2*B)) AS ROWN_CZASU
    FROM dane
),

-- OD_POLUDNIA = hours since solar noon (negative = before noon)
slonce_2 AS (
    SELECT *,
           GG + (ROWN_CZASU + 4 * 19.785) / 60 - 12 AS OD_POLUDNIA,
           SIN(RADIANS(50.078)) * SIN(DEKL) AS S1,
           COS(RADIANS(50.078)) * COS(DEKL) AS S2
    FROM slonce_1
),

-- POL_DNIA = half of the length of the day [h]; sunrise and sunset = the moment when the centre of the Sun is at −0.833°
slonce_3 AS (
    SELECT *, DEGREES(ACOS((SIN(RADIANS(-0.833)) - S1) / S2)) / 15 AS POL_DNIA
    FROM slonce_2
),

-- x - 24*FLOOR(x/24) is the remainder of division by 24 (always 0–24, also for x < 0)
godziny AS (
    SELECT *,
           SUM(JEST_CHLODZENIE) OVER (ORDER BY NR) AS SUMA_CHLODZENIA,      --cumulative sum since 2001; the difference of two sums = number of hours between them
           (OD_POLUDNIA - POL_DNIA) - 24 * FLOOR((OD_POLUDNIA - POL_DNIA) / 24) AS OD_ZACHODU,
           (-POL_DNIA - OD_POLUDNIA) - 24 * FLOOR((-POL_DNIA - OD_POLUDNIA) / 24) AS DO_WSCHODU
    FROM slonce_3
)

-- STEP 5: final columns
SELECT ROK, MC, DZ, GG, WID, POGB, TEMP, TPTR, WLGW, FWR, KRWR, NOG, CLCM, HPOD, PPPM, WO6G,
       ROUND(TEMP - TPTR, 1) AS DEFICYT,                                     --Dew point deficit T − Td [°C]
       ROUND(TEMP - LAG(TEMP, 3) OVER czas, 1) AS DT_3H,                     --Temperature change in 3 h [°C]
       ROUND(TEMP - LAG(TEMP, 1) OVER czas, 1) AS DT_1H,                     --Temperature change in 1 h [°C]
       ROUND((TEMP - TPTR) - LAG(TEMP - TPTR, 2) OVER czas, 1) AS D_DEFICYT_2H,   --Change of the dew point deficit in 2 h [°C]
       WID - LAG(WID, 1) OVER czas AS DWID_1H,                               --Change of the visibility code in 1 h
       WID - LAG(WID, 3) OVER czas AS DWID_3H,                               --Change of the visibility code in 3 h
       PM10,   --PM10 concentration [µg/m³] from GIOŚ (mean of Krasińskiego and Bulwarowa)

       -- Visibility in metres
       WIDO,                                                                  --Visibility from the observer [m], since 2011

       -- Tendencies: moisture and pressure
       ROUND(TPTR - LAG(TPTR, 1) OVER czas, 1) AS DTPTR_1H,                  --Change of the dew point in 1 h [°C]
       ROUND(TPTR - LAG(TPTR, 3) OVER czas, 1) AS DTPTR_3H,                  --Change of the dew point in 3 h [°C]
       ROUND(TPTR - LAG(TPTR, 6) OVER czas, 1) AS DTPTR_6H,                  --Change of the dew point in 6 h [°C]
       ROUND(PPPM - LAG(PPPM, 3) OVER czas, 1) AS DPPPM_3H,                  --Change of pressure in 3 h [hPa]
       ROUND(PPPM - LAG(PPPM, 12) OVER czas, 1) AS DPPPM_12H,                --Change of pressure in 12 h [hPa]
       ROUND(PPPM - LAG(PPPM, 24) OVER czas, 1) AS DPPPM_24H,                --Change of pressure in 24 h [hPa]

       -- Wind and clouds
       ROUND(U, 2) AS WIATR_U,                                               --Wind component west -> east [m/s]
       ROUND(V, 2) AS WIATR_V,                                               --Wind component south -> north [m/s]
       KRWR = 999 AS WIATR_ZMIENNY,                                          --1 = variable direction (U and V are NULL then)
       ROUND(AVG(U) OVER okno_6h, 2) AS WIATR_U_6H,                          --Mean U of the last 6 hours [m/s]
       ROUND(AVG(V) OVER okno_6h, 2) AS WIATR_V_6H,                          --Mean V of the last 6 hours [m/s]
       ROUND(AVG(FWR) OVER okno_6h, 2) AS FWR_6H,                            --Mean wind speed of the last 6 hours [m/s]
       ROUND(AVG(MIN(NOG, 8)) OVER okno_6h, 2) AS NOG_6H,                    --Mean cloud cover of the last 6 hours [oktas], 9 counted as 8

       -- Present weather (POGB) as flags 0/1
       POGB = 10 AS POGB_ZAMGLENIE,                                          --Mist
       POGB IN (11, 12) AS POGB_PLYTKA_MGLA,                                 --Shallow fog near the ground
       POGB = 28 AS POGB_MGLA_OST_1H,                                        --There was fog in the last hour, but not now
       POGB BETWEEN 40 AND 49 AS POGB_MGLA,                                  --Fog
       POGB IN (42, 43) AS POGB_MGLA_RZEDNIE,                                --Fog becoming thinner
       POGB IN (46, 47) AS POGB_MGLA_GESTNIEJE,                              --Fog has formed or is becoming thicker
       POGB IN (4, 5) AS POGB_DYM,                                           --Smoke, haze
       JEST_OPAD AS POGB_OPAD,                                               --Precipitation (drizzle, rain, snow, showers)

       -- History of fog and precipitation. "Number of this hour − number of the last hour in which…" = how many hours ago.
       -- At most 240 (= 10 days or more), so that the model does not distinguish e.g. 30 and 60 days without fog.
       MIN(240, NR - MAX(CASE WHEN NOT JEST_MGLA THEN NR END) OVER czas) AS MGLA_TRWA_H,   --For how many hours in a row there has been fog (0 = no fog now)
       MIN(240, NR - MAX(CASE WHEN JEST_MGLA THEN NR END) OVER czas) AS OD_MGLY_H,         --Hours since the last fog (0 = there is fog now)
       SUM(JEST_MGLA) OVER okno_24h AS MGLA_24H,                                            --Number of foggy hours in the last 24 h
       MIN(240, NR - MAX(CASE WHEN JEST_OPAD THEN NR END) OVER czas) AS OD_OPADU_H,        --Hours since the last precipitation (0 = there is precipitation now)

       -- Sun and night
       ROUND(DEGREES(ASIN(S1 + S2 * COS(RADIANS(15 * OD_POLUDNIA)))), 1) AS EL_SLONCA,     --Height of the Sun now [°], negative = below the horizon
       ROUND(OD_ZACHODU, 2) AS OD_ZACHODU_H,                                 --Hours since the last sunset
       ROUND(DO_WSCHODU, 2) AS DO_WSCHODU_H,                                 --Hours until the next sunrise
       CASE WHEN ABS(OD_POLUDNIA) > POL_DNIA AND ABS(OD_POLUDNIA) < 24 - POL_DNIA
            THEN ROUND(TEMP - LAG(TEMP, CAST(ROUND(OD_ZACHODU) AS INT)) OVER czas, 1)
       END AS DT_OD_ZACHODU,                                                  --Temperature change since sunset [°C]; NULL during the day

       -- Height of the Sun at hour t+h [°]
       ROUND(DEGREES(ASIN(S1 + S2 * COS(RADIANS(15 * (OD_POLUDNIA + 1))))), 1) AS EL_SLONCA_H1,
       ROUND(DEGREES(ASIN(S1 + S2 * COS(RADIANS(15 * (OD_POLUDNIA + 2))))), 1) AS EL_SLONCA_H2,
       ROUND(DEGREES(ASIN(S1 + S2 * COS(RADIANS(15 * (OD_POLUDNIA + 3))))), 1) AS EL_SLONCA_H3,
       ROUND(DEGREES(ASIN(S1 + S2 * COS(RADIANS(15 * (OD_POLUDNIA + 4))))), 1) AS EL_SLONCA_H4,
       ROUND(DEGREES(ASIN(S1 + S2 * COS(RADIANS(15 * (OD_POLUDNIA + 5))))), 1) AS EL_SLONCA_H5,

       -- Predicted dew point deficit at hour t+h [°C], if the temperature AND the dew point keep changing
       -- as in the last 3 h. A value <= 0 = the air should become saturated.
       ROUND((TEMP - TPTR) + 1 * ((TEMP - TPTR) - LAG(TEMP - TPTR, 3) OVER czas) / 3.0, 1) AS DEFICYT_PROGN_H1,
       ROUND((TEMP - TPTR) + 2 * ((TEMP - TPTR) - LAG(TEMP - TPTR, 3) OVER czas) / 3.0, 1) AS DEFICYT_PROGN_H2,
       ROUND((TEMP - TPTR) + 3 * ((TEMP - TPTR) - LAG(TEMP - TPTR, 3) OVER czas) / 3.0, 1) AS DEFICYT_PROGN_H3,
       ROUND((TEMP - TPTR) + 4 * ((TEMP - TPTR) - LAG(TEMP - TPTR, 3) OVER czas) / 3.0, 1) AS DEFICYT_PROGN_H4,
       ROUND((TEMP - TPTR) + 5 * ((TEMP - TPTR) - LAG(TEMP - TPTR, 3) OVER czas) / 3.0, 1) AS DEFICYT_PROGN_H5,

       -- How much the temperature changed YESTERDAY between the same hour and the hour h later [°C].
       -- This is not looking into the future: for h <= 5, t+h−24 is at least 19 hours ago.
       ROUND(LAG(TEMP, 23) OVER czas - LAG(TEMP, 24) OVER czas, 1) AS DT_WCZORAJ_H1,
       ROUND(LAG(TEMP, 22) OVER czas - LAG(TEMP, 24) OVER czas, 1) AS DT_WCZORAJ_H2,
       ROUND(LAG(TEMP, 21) OVER czas - LAG(TEMP, 24) OVER czas, 1) AS DT_WCZORAJ_H3,
       ROUND(LAG(TEMP, 20) OVER czas - LAG(TEMP, 24) OVER czas, 1) AS DT_WCZORAJ_H4,
       ROUND(LAG(TEMP, 19) OVER czas - LAG(TEMP, 24) OVER czas, 1) AS DT_WCZORAJ_H5,

       -- Trend of visibility in metres (since 2011, NULL before). A ratio, not a difference: a drop of 500 m
       -- means a lot at 1500 m and almost nothing at 20 km. < 1 = visibility is falling, > 1 = rising.
       ROUND(WIDO / LAG(WIDO, 1) OVER czas, 3) AS WIDO_ILORAZ_1H,             --Visibility now / visibility 1 h ago
       ROUND(WIDO / LAG(WIDO, 3) OVER czas, 3) AS WIDO_ILORAZ_3H,             --Visibility now / visibility 3 h ago
       MIN(WIDO) OVER okno_6h AS WIDO_MIN_6H,                                 --Lowest visibility of the last 6 hours [m]

       -- Conditions that favour fog
       MIN(240, NR - MAX(CASE WHEN NOT JEST_WILGOTNO THEN NR END) OVER czas) AS NASYCENIE_TRWA_H,   --For how many hours in a row the deficit has been <= 1 °C (0 = it is larger now)
       CASE WHEN ABS(OD_POLUDNIA) > POL_DNIA AND ABS(OD_POLUDNIA) < 24 - POL_DNIA
            THEN SUMA_CHLODZENIA - LAG(SUMA_CHLODZENIA, CAST(ROUND(OD_ZACHODU) AS INT)) OVER czas
       END AS CHLODZENIE_H,                                                   --How many hours since sunset had a clear sky and weak wind; NULL during the day

       -- Was there fog (0/1) YESTERDAY at the target hour (t+h−24)? For h <= 5 this is at least 19 hours ago.
       LAG(JEST_MGLA, 23) OVER czas AS MGLA_WCZORAJ_H1,
       LAG(JEST_MGLA, 22) OVER czas AS MGLA_WCZORAJ_H2,
       LAG(JEST_MGLA, 21) OVER czas AS MGLA_WCZORAJ_H3,
       LAG(JEST_MGLA, 20) OVER czas AS MGLA_WCZORAJ_H4,
       LAG(JEST_MGLA, 19) OVER czas AS MGLA_WCZORAJ_H5,

       -- Dew point deficit YESTERDAY at the target hour (t+h−24) [°C]
       ROUND(LAG(TEMP - TPTR, 23) OVER czas, 1) AS DEFICYT_WCZORAJ_H1,
       ROUND(LAG(TEMP - TPTR, 22) OVER czas, 1) AS DEFICYT_WCZORAJ_H2,
       ROUND(LAG(TEMP - TPTR, 21) OVER czas, 1) AS DEFICYT_WCZORAJ_H3,
       ROUND(LAG(TEMP - TPTR, 20) OVER czas, 1) AS DEFICYT_WCZORAJ_H4,
       ROUND(LAG(TEMP - TPTR, 19) OVER czas, 1) AS DEFICYT_WCZORAJ_H5
FROM godziny
WINDOW czas     AS (ORDER BY NR),
       okno_6h  AS (ORDER BY NR ROWS BETWEEN 5 PRECEDING AND CURRENT ROW),
       okno_24h AS (ORDER BY NR ROWS BETWEEN 23 PRECEDING AND CURRENT ROW);
