CREATE TABLE IF NOT EXISTS IMGW(
    ROK INT, --Rok obserwacji IMGW
    MC INT, --Miesiąc obserwacji (1–12) IMGW
    DZ INT, --Dzień miesiąca IMGW
    GG INT, --Godzina terminu obserwacji (0–23) IMGW
    WID INT, --Widzialność [kod 0-9], 0-3 = mgła (<1000 m) IMGW
    POGB INT, --Pogoda bieżąca [kod] 40–49 mgła, 10 zamglenie IMGW
    TEMP FLOAT, --Temperatura powietrza [°C] IMGW
    TPTR FLOAT, --Temperatura punktu rosy [°C] IMGW
    WLGW FLOAT, --Wilgotność względna [%] IMGW
    FWR FLOAT, --Prędkość wiatru [m/s] IMGW
    KRWR FLOAT, --Kierunek wiatru [°] 999 = wiatr zmienny IMGW
    NOG INT, --Zachmurzenie ogólne [oktanty] IMGW
    CLCM INT, --Zachmurzenie niskie [oktanty] IMGW
    HPOD INT, --Wysokość podstawy chmur [kod 0-9]: 0 <50 m, 1 50-100, 2 100-200, 3 200-300, 4 300-600, 5 600-1000, 6 1000-1500, 7 1500-2000, 8 2000-2500, 9 >=2500 m lub brak chmur; NULL ("/") = niebo niewidoczne (NOG=9) IMGW
    PPPM FLOAT, --Ciśnienie na poziomie morza [hPa] IMGW
    WO6G FLOAT, --Opad za 6 godzin [mm] IMGW
    WIDO FLOAT, --Widzialność operatora [m], dokładniejsza niż kod WID; dopiero od 2011 r. (wcześniej NULL) IMGW
    PRIMARY KEY (ROK, MC, DZ, GG) --to sprawi, że sql nie przyjmie dwóch wierszy z tą samą godziną
);


-- Stężenie PM10 z GIOŚ (Kraków), co 1 h, od 2003 r. Wypełnia je skrypt import_GIOS_to_sql.py.
-- Czas jest przeliczony na UTC (jak w IMGW): wartość z godziny GG to średnia z godziny GG-1 … GG UTC.
CREATE TABLE IF NOT EXISTS GIOS_PM10(
    ROK INT, --Rok (UTC)
    MC INT, --Miesiąc (UTC)
    DZ INT, --Dzień miesiąca (UTC)
    GG INT, --Godzina KOŃCA okresu uśredniania (0–23 UTC)
    PM10_KRAS FLOAT, --PM10 [µg/m³], stacja Kraków, Al. Krasińskiego (brak całego 2022 r.)
    PM10_BULW FLOAT, --PM10 [µg/m³], stacja Kraków, ul. Bulwarowa
    PM10 FLOAT, --PM10 [µg/m³], średnia z dostępnych stacji (Krasińskiego, Bulwarowa); NULL gdy obie bez pomiaru
    PRIMARY KEY (ROK, MC, DZ, GG)
);


-- Widok z cechami wyliczanymi z IMGW i z dołączonym PM10 z GIOŚ. Nie przechowuje danych, tylko liczy je przy każdym SELECT.
-- Widok można bezpiecznie usuwać i tworzyć od nowa (DROP + CREATE), bo nic w nim nie jest zapisane.
-- Dzięki temu zmiana definicji widoku zadziała od razu, bez usuwania baza.db.
-- LEFT JOIN: bierzemy WSZYSTKIE godziny IMGW; gdy GIOŚ nie ma danej godziny (np. 2001–2002), PM10 = NULL.
--
-- Zmiany w czasie (DT_*, D_*, DWID_*, DTPTR_*, DPPPM_*) = wartość teraz − wartość n godzin wcześniej.
-- LAG(x, n) OVER czas bierze x z wiersza o n pozycji wcześniejszego, w kolejności zdefiniowanej
-- w oknie "czas" (WINDOW na końcu widoku). Od 2001 r. nie brakuje żadnej godziny, więc n wierszy = n godzin.
-- Pierwsze godziny 2001 r. mają NULL, bo nie ma wcześniejszych danych.
-- Zmian NOG i HPOD NIE liczymy tutaj, tylko w data_import() – dopiero tam NOG = 9 i brak HPOD
-- są poprawione, a różnica liczona na surowych kodach byłaby fizycznie bez sensu.
--
-- ZASADA: każda cecha w wierszu godziny t korzysta tylko z obserwacji z godziny t i WCZEŚNIEJSZYCH.
-- Inaczej model widziałby przyszłość. Dlatego w oknach jest zawsze "n PRECEDING AND CURRENT ROW".
--
-- Cechy z końcówką _H1 … _H5 zależą od horyzontu prognozy: _H3 jest dla modelu, który prognozuje na t+3 h.
-- Właściwą kolumnę dla danego modelu wybiera data_for_training.py.
--
-- Widok używa funkcji SIN, COS, ACOS itd. (położenie Słońca). Ma je SQLite ze środowiska conda mgla-balice;
-- niektóre starsze przeglądarki baz pokażą przy tym widoku błąd "no such function".
DROP VIEW IF EXISTS IMGW_cechy;
CREATE VIEW IMGW_cechy AS
WITH

-- KROK 1: obserwacje IMGW + PM10 i wielkości pomocnicze liczone z jednego wiersza.
dane AS (
    SELECT I.*, G.PM10,
           ROW_NUMBER() OVER (ORDER BY I.ROK, I.MC, I.DZ, I.GG) AS NR,     --numer godziny, do liczenia "ile godzin temu"
           I.WID <= 3 AS JEST_MGLA,                                         --1 = mgła (widzialność < 1000 m)
           I.POGB BETWEEN 50 AND 99 AS JEST_OPAD,                           --1 = opad w chwili obserwacji
           ROUND(I.TEMP - I.TPTR, 1) <= 1 AS JEST_WILGOTNO,                 --1 = powietrze bliskie nasycenia (deficyt <= 1 °C)
           I.NOG <= 2 AND I.FWR <= 2 AS JEST_CHLODZENIE,                    --1 = prawie bezchmurnie i słaby wiatr (w nocy: silne wychładzanie)
           --Wiatr jako wektor. KRWR to kierunek, Z KTÓREGO wieje, stąd minus. 999 = zmienny -> NULL; cisza -> 0.
           CASE WHEN I.KRWR <> 999 THEN -I.FWR * SIN(RADIANS(I.KRWR)) END AS U,
           CASE WHEN I.KRWR <> 999 THEN -I.FWR * COS(RADIANS(I.KRWR)) END AS V,
           --Dzień roku jako kąt [radiany], potrzebny do położenia Słońca
           2 * PI() / 365 * (STRFTIME('%j', PRINTF('%04d-%02d-%02d', I.ROK, I.MC, I.DZ)) - 1 + (I.GG - 12) / 24.0) AS B
    FROM IMGW AS I
    LEFT JOIN GIOS_PM10 AS G USING (ROK, MC, DZ, GG)
    WHERE I.ROK >= 2001   --LAG cofa się o wiersze, nie o godziny; przed 2001 dane są co 3 h
),

-- KROKI 2–4: położenie Słońca nad lotniskiem (50,078° N, 19,785° E), wzory NOAA. Nie zależy od pomiarów.
-- DEKL = deklinacja Słońca [rad], ROWN_CZASU = różnica czasu słonecznego i zegarowego [min]
slonce_1 AS (
    SELECT *,
           0.006918 - 0.399912*COS(B) + 0.070257*SIN(B) - 0.006758*COS(2*B) + 0.000907*SIN(2*B)
                    - 0.002697*COS(3*B) + 0.00148*SIN(3*B) AS DEKL,
           229.18 * (0.000075 + 0.001868*COS(B) - 0.032077*SIN(B) - 0.014615*COS(2*B) - 0.040849*SIN(2*B)) AS ROWN_CZASU
    FROM dane
),

-- OD_POLUDNIA = ile godzin minęło od południa słonecznego (ujemne = przed południem)
slonce_2 AS (
    SELECT *,
           GG + (ROWN_CZASU + 4 * 19.785) / 60 - 12 AS OD_POLUDNIA,
           SIN(RADIANS(50.078)) * SIN(DEKL) AS S1,
           COS(RADIANS(50.078)) * COS(DEKL) AS S2
    FROM slonce_1
),

-- POL_DNIA = połowa długości dnia [h]; wschód i zachód = chwila, gdy środek Słońca jest na −0,833°
slonce_3 AS (
    SELECT *, DEGREES(ACOS((SIN(RADIANS(-0.833)) - S1) / S2)) / 15 AS POL_DNIA
    FROM slonce_2
),

-- x - 24*FLOOR(x/24) to reszta z dzielenia przez 24 (zawsze 0–24, także dla x < 0)
godziny AS (
    SELECT *,
           SUM(JEST_CHLODZENIE) OVER (ORDER BY NR) AS SUMA_CHLODZENIA,      --suma narastająca od 2001 r.; różnica dwóch sum = liczba godzin między nimi
           (OD_POLUDNIA - POL_DNIA) - 24 * FLOOR((OD_POLUDNIA - POL_DNIA) / 24) AS OD_ZACHODU,
           (-POL_DNIA - OD_POLUDNIA) - 24 * FLOOR((-POL_DNIA - OD_POLUDNIA) / 24) AS DO_WSCHODU
    FROM slonce_3
)

-- KROK 5: gotowe kolumny
SELECT ROK, MC, DZ, GG, WID, POGB, TEMP, TPTR, WLGW, FWR, KRWR, NOG, CLCM, HPOD, PPPM, WO6G,
       ROUND(TEMP - TPTR, 1) AS DEFICYT,                                     --Deficyt punktu rosy T − Td [°C]
       ROUND(TEMP - LAG(TEMP, 3) OVER czas, 1) AS DT_3H,                     --Zmiana temperatury za 3 h [°C]
       ROUND(TEMP - LAG(TEMP, 1) OVER czas, 1) AS DT_1H,                     --Zmiana temperatury za 1 h [°C]
       ROUND((TEMP - TPTR) - LAG(TEMP - TPTR, 2) OVER czas, 1) AS D_DEFICYT_2H,   --Zmiana deficytu punktu rosy za 2 h [°C]
       WID - LAG(WID, 1) OVER czas AS DWID_1H,                               --Zmiana kodu widzialności za 1 h
       WID - LAG(WID, 3) OVER czas AS DWID_3H,                               --Zmiana kodu widzialności za 3 h
       PM10,   --Stężenie PM10 [µg/m³] z GIOŚ (średnia Krasińskiego i Bulwarowej)

       -- Widzialność w metrach
       WIDO,                                                                  --Widzialność operatora [m], od 2011 r.

       -- Tendencje: wilgoć i ciśnienie
       ROUND(TPTR - LAG(TPTR, 1) OVER czas, 1) AS DTPTR_1H,                  --Zmiana punktu rosy za 1 h [°C]
       ROUND(TPTR - LAG(TPTR, 3) OVER czas, 1) AS DTPTR_3H,                  --Zmiana punktu rosy za 3 h [°C]
       ROUND(TPTR - LAG(TPTR, 6) OVER czas, 1) AS DTPTR_6H,                  --Zmiana punktu rosy za 6 h [°C]
       ROUND(PPPM - LAG(PPPM, 3) OVER czas, 1) AS DPPPM_3H,                  --Zmiana ciśnienia za 3 h [hPa]
       ROUND(PPPM - LAG(PPPM, 12) OVER czas, 1) AS DPPPM_12H,                --Zmiana ciśnienia za 12 h [hPa]
       ROUND(PPPM - LAG(PPPM, 24) OVER czas, 1) AS DPPPM_24H,                --Zmiana ciśnienia za 24 h [hPa]

       -- Wiatr i chmury
       ROUND(U, 2) AS WIATR_U,                                               --Składowa wiatru zachód -> wschód [m/s]
       ROUND(V, 2) AS WIATR_V,                                               --Składowa wiatru południe -> północ [m/s]
       KRWR = 999 AS WIATR_ZMIENNY,                                          --1 = kierunek zmienny (U i V są wtedy NULL)
       ROUND(AVG(U) OVER okno_6h, 2) AS WIATR_U_6H,                          --Średnia U z 6 ostatnich godzin [m/s]
       ROUND(AVG(V) OVER okno_6h, 2) AS WIATR_V_6H,                          --Średnia V z 6 ostatnich godzin [m/s]
       ROUND(AVG(FWR) OVER okno_6h, 2) AS FWR_6H,                            --Średnia prędkość wiatru z 6 ostatnich godzin [m/s]
       ROUND(AVG(MIN(NOG, 8)) OVER okno_6h, 2) AS NOG_6H,                    --Średnie zachmurzenie z 6 ostatnich godzin [oktanty], 9 liczone jak 8

       -- Pogoda bieżąca (POGB) jako flagi 0/1
       POGB = 10 AS POGB_ZAMGLENIE,                                          --Zamglenie
       POGB IN (11, 12) AS POGB_PLYTKA_MGLA,                                 --Płytka mgła przy ziemi
       POGB = 28 AS POGB_MGLA_OST_1H,                                        --Mgła była w ostatniej godzinie, ale nie teraz
       POGB BETWEEN 40 AND 49 AS POGB_MGLA,                                  --Mgła
       POGB IN (42, 43) AS POGB_MGLA_RZEDNIE,                                --Mgła rzednie
       POGB IN (46, 47) AS POGB_MGLA_GESTNIEJE,                              --Mgła powstała lub gęstnieje
       POGB IN (4, 5) AS POGB_DYM,                                           --Dym, zmętnienie
       JEST_OPAD AS POGB_OPAD,                                               --Opad (mżawka, deszcz, śnieg, przelotny)

       -- Historia mgły i opadu. "Numer tej godziny − numer ostatniej godziny, w której…" = ile godzin temu.
       -- Najwyżej 240 (= 10 dni lub więcej), żeby model nie rozróżniał np. 30 i 60 dni przerwy.
       MIN(240, NR - MAX(CASE WHEN NOT JEST_MGLA THEN NR END) OVER czas) AS MGLA_TRWA_H,   --Ile godzin z rzędu trwa mgła (0 = teraz nie ma)
       MIN(240, NR - MAX(CASE WHEN JEST_MGLA THEN NR END) OVER czas) AS OD_MGLY_H,         --Ile godzin od ostatniej mgły (0 = jest teraz)
       SUM(JEST_MGLA) OVER okno_24h AS MGLA_24H,                                            --Ile godzin z mgłą w ostatnich 24 h
       MIN(240, NR - MAX(CASE WHEN JEST_OPAD THEN NR END) OVER czas) AS OD_OPADU_H,        --Ile godzin od ostatniego opadu (0 = pada teraz)

       -- Słońce i noc
       ROUND(DEGREES(ASIN(S1 + S2 * COS(RADIANS(15 * OD_POLUDNIA)))), 1) AS EL_SLONCA,     --Wysokość Słońca teraz [°], ujemna = pod horyzontem
       ROUND(OD_ZACHODU, 2) AS OD_ZACHODU_H,                                 --Godziny od ostatniego zachodu Słońca
       ROUND(DO_WSCHODU, 2) AS DO_WSCHODU_H,                                 --Godziny do najbliższego wschodu Słońca
       CASE WHEN ABS(OD_POLUDNIA) > POL_DNIA AND ABS(OD_POLUDNIA) < 24 - POL_DNIA
            THEN ROUND(TEMP - LAG(TEMP, CAST(ROUND(OD_ZACHODU) AS INT)) OVER czas, 1)
       END AS DT_OD_ZACHODU,                                                  --Zmiana temperatury od zachodu Słońca [°C]; w dzień NULL

       -- Wysokość Słońca w godzinie t+h [°]
       ROUND(DEGREES(ASIN(S1 + S2 * COS(RADIANS(15 * (OD_POLUDNIA + 1))))), 1) AS EL_SLONCA_H1,
       ROUND(DEGREES(ASIN(S1 + S2 * COS(RADIANS(15 * (OD_POLUDNIA + 2))))), 1) AS EL_SLONCA_H2,
       ROUND(DEGREES(ASIN(S1 + S2 * COS(RADIANS(15 * (OD_POLUDNIA + 3))))), 1) AS EL_SLONCA_H3,
       ROUND(DEGREES(ASIN(S1 + S2 * COS(RADIANS(15 * (OD_POLUDNIA + 4))))), 1) AS EL_SLONCA_H4,
       ROUND(DEGREES(ASIN(S1 + S2 * COS(RADIANS(15 * (OD_POLUDNIA + 5))))), 1) AS EL_SLONCA_H5,

       -- Prognozowany deficyt punktu rosy w godzinie t+h [°C], jeśli temperatura I punkt rosy będą się zmieniać
       -- tak jak w ostatnich 3 h. Wartość <= 0 = powietrze powinno się nasycić.
       ROUND((TEMP - TPTR) + 1 * ((TEMP - TPTR) - LAG(TEMP - TPTR, 3) OVER czas) / 3.0, 1) AS DEFICYT_PROGN_H1,
       ROUND((TEMP - TPTR) + 2 * ((TEMP - TPTR) - LAG(TEMP - TPTR, 3) OVER czas) / 3.0, 1) AS DEFICYT_PROGN_H2,
       ROUND((TEMP - TPTR) + 3 * ((TEMP - TPTR) - LAG(TEMP - TPTR, 3) OVER czas) / 3.0, 1) AS DEFICYT_PROGN_H3,
       ROUND((TEMP - TPTR) + 4 * ((TEMP - TPTR) - LAG(TEMP - TPTR, 3) OVER czas) / 3.0, 1) AS DEFICYT_PROGN_H4,
       ROUND((TEMP - TPTR) + 5 * ((TEMP - TPTR) - LAG(TEMP - TPTR, 3) OVER czas) / 3.0, 1) AS DEFICYT_PROGN_H5,

       -- O ile temperatura zmieniła się WCZORAJ między tą samą godziną a godziną o h późniejszą [°C].
       -- To nie jest zaglądanie w przyszłość: t+h−24 to dla h <= 5 co najmniej 19 godzin temu.
       ROUND(LAG(TEMP, 23) OVER czas - LAG(TEMP, 24) OVER czas, 1) AS DT_WCZORAJ_H1,
       ROUND(LAG(TEMP, 22) OVER czas - LAG(TEMP, 24) OVER czas, 1) AS DT_WCZORAJ_H2,
       ROUND(LAG(TEMP, 21) OVER czas - LAG(TEMP, 24) OVER czas, 1) AS DT_WCZORAJ_H3,
       ROUND(LAG(TEMP, 20) OVER czas - LAG(TEMP, 24) OVER czas, 1) AS DT_WCZORAJ_H4,
       ROUND(LAG(TEMP, 19) OVER czas - LAG(TEMP, 24) OVER czas, 1) AS DT_WCZORAJ_H5,

       -- Trend widzialności w metrach (od 2011 r., wcześniej NULL). Iloraz, a nie różnica: spadek o 500 m
       -- znaczy dużo przy 1500 m, a prawie nic przy 20 km. < 1 = widzialność spada, > 1 = rośnie.
       ROUND(WIDO / LAG(WIDO, 1) OVER czas, 3) AS WIDO_ILORAZ_1H,             --Widzialność teraz / widzialność 1 h temu
       ROUND(WIDO / LAG(WIDO, 3) OVER czas, 3) AS WIDO_ILORAZ_3H,             --Widzialność teraz / widzialność 3 h temu
       MIN(WIDO) OVER okno_6h AS WIDO_MIN_6H,                                 --Najmniejsza widzialność z 6 ostatnich godzin [m]

       -- Warunki sprzyjające mgle
       MIN(240, NR - MAX(CASE WHEN NOT JEST_WILGOTNO THEN NR END) OVER czas) AS NASYCENIE_TRWA_H,   --Ile godzin z rzędu deficyt <= 1 °C (0 = teraz jest większy)
       CASE WHEN ABS(OD_POLUDNIA) > POL_DNIA AND ABS(OD_POLUDNIA) < 24 - POL_DNIA
            THEN SUMA_CHLODZENIA - LAG(SUMA_CHLODZENIA, CAST(ROUND(OD_ZACHODU) AS INT)) OVER czas
       END AS CHLODZENIE_H,                                                   --Ile godzin od zachodu Słońca było pogodnych i ze słabym wiatrem; w dzień NULL

       -- Czy WCZORAJ w godzinie docelowej (t+h−24) była mgła (0/1). Dla h <= 5 to co najmniej 19 godzin temu.
       LAG(JEST_MGLA, 23) OVER czas AS MGLA_WCZORAJ_H1,
       LAG(JEST_MGLA, 22) OVER czas AS MGLA_WCZORAJ_H2,
       LAG(JEST_MGLA, 21) OVER czas AS MGLA_WCZORAJ_H3,
       LAG(JEST_MGLA, 20) OVER czas AS MGLA_WCZORAJ_H4,
       LAG(JEST_MGLA, 19) OVER czas AS MGLA_WCZORAJ_H5,

       -- Deficyt punktu rosy WCZORAJ w godzinie docelowej (t+h−24) [°C]
       ROUND(LAG(TEMP - TPTR, 23) OVER czas, 1) AS DEFICYT_WCZORAJ_H1,
       ROUND(LAG(TEMP - TPTR, 22) OVER czas, 1) AS DEFICYT_WCZORAJ_H2,
       ROUND(LAG(TEMP - TPTR, 21) OVER czas, 1) AS DEFICYT_WCZORAJ_H3,
       ROUND(LAG(TEMP - TPTR, 20) OVER czas, 1) AS DEFICYT_WCZORAJ_H4,
       ROUND(LAG(TEMP - TPTR, 19) OVER czas, 1) AS DEFICYT_WCZORAJ_H5
FROM godziny
WINDOW czas     AS (ORDER BY NR),
       okno_6h  AS (ORDER BY NR ROWS BETWEEN 5 PRECEDING AND CURRENT ROW),
       okno_24h AS (ORDER BY NR ROWS BETWEEN 23 PRECEDING AND CURRENT ROW);
