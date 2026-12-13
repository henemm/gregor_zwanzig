# Fixtures: DWD-Warnungen direkt (Issue #3842)

Eingefrorene, zeitgleiche Aufnahme beider Bezugswege für Deutschland:
DWD Open Data (CAP-ZIP der Kreise) und MeteoAlarm-Feed Deutschland.
Grundlage der Tests `tests/tdd/test_dwd_cap_source.py`,
`tests/tdd/test_dwd_cap_aequivalenz.py`, `tests/tdd/test_dwd_cap_umstieg.py`
und Belegquelle der II-Typ-Tabelle (Spec
`docs/specs/modules/feat_3842_dwd_warnungen_direkt.md`, Implementation Details 3).

## Quellen und Abrufzeitpunkt

| Datei | Quelle | Abruf (UTC) | Abruf (MEZ) |
|---|---|---|---|
| `Z_CAP_C_EDZW_LATEST_PVW_STATUS_PREMIUMDWD_DISTRICT_MUL.zip` | `https://opendata.dwd.de/weather/alerts/cap/DISTRICT_DWD_STAT/Z_CAP_C_EDZW_LATEST_PVW_STATUS_PREMIUMDWD_DISTRICT_MUL.zip` | 2026-12-13 07:04:46 | 08:04:46 |
| `feed_germany_zeitgleich.json.gz` | `https://feeds.meteoalarm.org/api/v1/warnings/feeds-germany` | 2026-12-13 07:04:32 (Antwort komplett 07:04:46) | 08:04:32 |

Beide Abrufe liefen unmittelbar nacheinander (MeteoAlarm 14 s, danach DWD
unter 1 s), erster Versuch je HTTP 200.

- **DWD-Vollabruf:** 2 969 467 Byte, 51 CAP-1.2-XML (eine je Warnung, je 8
  Sprachblöcke `de-DE`, `en-GB`, `fr-FR`, `es-ES`, `ar`, `ru`, `tr`, `pl`),
  alle `status=Actual`, 43 `msgType=Alert`, 8 `Update`, alle
  `responseType=Prepare`. Neueste `sent`: 2026-12-13T08:05:00+01:00.
- **MeteoAlarm-Vollabruf:** 12 082 423 Byte, 418 Einträge (278 Alert,
  140 Update), Einträge zurück bis 2026-12-08 (abgelaufene Warnungen werden
  weitergeführt). Neueste `sent`: **2026-12-13T07:44:00+01:00** — alles, was
  der DWD danach ausgab, kann MeteoAlarm zum Abrufzeitpunkt noch nicht kennen
  (erklärte Klasse „Zeitversatz“ im Äquivalenztest).
- Die `identifier` beider Wege stimmen in dieser Aufnahme **nicht** überein
  (0 von 51): das Status-ZIP vergibt eigene Kennungen. Verglichen wird daher
  über Warnzelle, Ereignis und Zeitraum bzw. `official_alert_state_key`, nie
  über den `identifier`.

## Auswahlregel (verkleinerte echte Stichprobe)

Warnzellen der Stichprobe (Prüfpunkt per `dwd_zones.warncell_at` verifiziert,
gefunden als zellnächster Gitterpunkt zum Schwerpunkt des größten Rings):

| WARNCELLID | Kreis | Prüfpunkt (lat, lon) | Zweck |
|---|---|---|---|
| `109180000` | Kreis Garmisch-Partenkirchen | 47.5825, 11.1452 | aktive Warnungen (Wind orange, Schnee orange), Alarm- und Umstiegs-Tests |
| `109172000` | Kreis Berchtesgadener Land | 47.7383, 12.8704 | Wind + Schnee, Äquivalenz |
| `108336000` | Kreis Lörrach | 47.7062, 7.793 | Wind; MeteoAlarm mit abgelaufenen Einträgen |
| `103157000` | Kreis Peine | 52.3054, 10.248 | Update-Eintrag in beiden Wegen |
| `109577000` | Kreis Weißenburg-Gunzenhausen | 49.0236, 10.8722 | DWD-Eintrag `sent` 08:03 (Zeitversatz) |
| `106631000` | Kreis Fulda | 50.6066, 9.7715 | DWD-Eintrag `sent` 08:03 (Zeitversatz) |
| `113003000` | Hansestadt Rostock | 54.1444, 12.1371 | Frost + Schnee |
| `109272000` | Kreis Freyung-Grafenau | 48.832, 13.4713 | Schnee + schwere Sturmböen |
| `115091000` | Kreis Wittenberg | 51.8062, 12.698 | Schnee + Wind |
| `105111000` | Stadt Düsseldorf | 51.2343, 6.8309 | **keine** DWD-Warnung (deutscher Punkt ohne Warnung) |
| `903455001` | Kreis Friesland - Binnenland | 53.4207, 8.0344 | Küsten-Kreis; Eintrag trägt zusätzlich die Binnensee-Zellen `203464000` (Zwischenahner Meer) und `203258000` (Dümmer See), die im Kreis-Layer fehlen und bewusst kein Drift sind (#3848) |
| `501000006` | (Seezelle, ohne Geometrie) | – | Küstenereignis II 11 |

- **DWD-ZIP:** alle 22 Einträge des Vollabrufs, deren `de-DE`-Block eine der
  Zellen oben trägt, Dateinamen und Inhalt unverändert **bis auf die
  `<polygon>`-Elemente**, die entfernt sind (sie machten 2,8 der 3 MB aus und
  werden nicht ausgewertet: die Zuordnung läuft ausschließlich über
  `geocode WARNCELLID`). Alle übrigen Zellen, `areaDesc`, Sprachblöcke,
  `eventCode`s und Zeiten der Einträge bleiben erhalten. 133 748 Byte.
- **MeteoAlarm-Stichprobe (`.json.gz`, gzip, ungezippt 2,6 MB):** 69
  unveränderte `warnings[]`-Elemente des Vollabrufs:
  - alle Einträge mit einer der Zellen oben, die zum Abrufzeitpunkt gültig
    sind oder in den 24 h davor abliefen, plus alle `AllClear`-Einträge dieser
    Zellen (erklärte Klassen „abgelaufen“ und „AllClear“);
  - je ein „Beleg-Eintrag“ (kleinster nicht aufgehobener Eintrag des
    Vollabrufs, `responseType` ≠ `AllClear`) für jeden II-Code, für den die
    Zellen-Auswahl sonst keinen aktiven Eintrag enthielte: II 31, 33, 59, 63,
    64, 72, 85 — die MeteoAlarm-Gegenstücke für Test 8 (Typ-Gruppen).
  Kein Feld umgeschrieben, kompakt serialisiert, gzip (mtime 0).

## II-Code-Liste (Belegquelle der Typ-Tabelle)

Gezählt über die **ganzen** Live-Abrufe (nicht nur die Stichprobe).
`awareness_type` ist der Wert, den MeteoAlarm im zeitgleichen Feed für diesen
II-Code setzt (in allen Einträgen eindeutig).

| II | `event` (de) | `GROUP` | MeteoAlarm `awareness_type` | im DWD-ZIP | im MeteoAlarm-Feed |
|---|---|---|---|---|---|
| 11 | BÖEN | WIND | `7; coastalevent` | 2 | 14 |
| 11 | STARKWIND | WIND | `7; coastalevent` | 2 | 4 |
| 22 | FROST | FROST | `6; low-temperature` | 3 | 49 |
| 31 | GEWITTER | WIND | `3; Thunderstorm` | – | 12 |
| 33 | STARKES GEWITTER | WIND | `3; Thunderstorm` | – | 11 |
| 33 | STARKES GEWITTER | HAIL | `3; Thunderstorm` | – | 4 |
| 51 | WINDBÖEN | WIND | `1; Wind` | 7 | 51 |
| 52 | STURMBÖEN | WIND | `1; Wind` | 10 | 27 |
| 53 | SCHWERE STURMBÖEN | WIND | `1; Wind` | 3 | 10 |
| 59 | NEBEL | FOG | `4; Fog` | – | 6 |
| 63 | DAUERREGEN | RAIN | `10; Rain` | – | 8 |
| 64 | ERGIEBIGER DAUERREGEN | RAIN | `10; Rain` | – | 1 |
| 70 | LEICHTER SCHNEEFALL | SNOWFALL | `2; snow-ice` | 12 | 65 |
| 71 | SCHNEEFALL | SNOWFALL | `2; snow-ice` | 7 | 10 |
| 72 | STARKER SCHNEEFALL | SNOWFALL | `2; snow-ice` | – | 2 |
| 84 | GLÄTTE | SLIPPERINESS | `2; snow-ice` | 2 | 101 |
| 85 | GLATTEIS | BLACK_ICE | `2; snow-ice` | – | 7 |
| 85 | VORABINFORMATION GLATTEIS | SLIPPERINESS | `2; snow-ice` | – | 4 |
| 87 | MARKANTE GLÄTTE | BLACK_ICE | `2; snow-ice` | 3 | 32 |

Weitere DWD-Codes (z. B. Hitze, UV, Tauwetter, Unwetter-Vorabinformation)
kamen in dieser Aufnahme nicht vor; sie erscheinen bis zum Nachziehen der
Tabelle als `unknown_event_code` im Drift-Journal (Spec Known Limitations).

**Stufe:** im ganzen MeteoAlarm-Feed gilt ausnahmslos `severity` Minor →
`awareness_level` 2 (2 416 Sprachblöcke), Moderate → 3 (816), Severe → 4
(112), also Stufe = DWD-Severity + 1. Extreme kam nicht vor (Spec: auf 4
gedeckelt).

## Befund der Stichprobe (Äquivalenz)

Je Prüfpunkt liefern beide Wege dieselben Identitätsschlüssel; Abweichungen
nur in erklärten Klassen: zwei DWD-Einträge mit `sent` 08:03 (Weißenburg-
Gunzenhausen MARKANTE GLÄTTE, Fulda GLÄTTE) fehlen bei MeteoAlarm
(Zeitversatz), MeteoAlarm führt zusätzlich abgelaufene Einträge. Hinweis für
die Umsetzung: einzelne DWD-Texte tragen Leerzeichen am Ende
(`fr` „Chutes de neige “), MeteoAlarm liefert sie getrimmt; `label_by_lang`
ist nur gleich, wenn die Texte getrimmt werden.

Lizenz: DWD Open Data, Datenbasis Deutscher Wetterdienst; Geodaten
© GeoBasis-DE / BKG 2021 (Daten modifiziert), wie in den Einträgen vermerkt.
