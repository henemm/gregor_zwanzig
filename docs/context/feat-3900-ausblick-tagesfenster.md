# Kontext: 3-Tages-Ausblick im Orte-Bericht (#3900, #3901)

## Problem
- #3900: `_build_location_outlook_rows` (`src/output/renderers/email/compare_html.py:1469`) fasst ganze Kalendertage zusammen. Temperatur, Regen, Böen usw. rechnen 0–24 Uhr; Gewitter nimmt in `format_trend_tokens` (`email/helpers.py:1097`) mangels Angabe den Standard 4–19 Uhr. Das eingestellte Fenster (`ComparisonResult.time_window`) erreicht den Zeilenbau nie.
- #3901: `comparison_engine.py:276` nimmt jeden Tag mit Punkten. Open-Meteo liefert nach dem Modellende Stunden ohne Werte; Summen und Maxima rechnen dann nur über die Restnacht.

## Gemessen am 17.12.2026, 11:15 MEZ (Endpunkte des Betriebs)
| Ort | Endpunkt | letzter Wert |
|---|---|---|
| Handorf | `/v1/meteofrance` (Erstwahl) | 21.12. 06 UTC |
| Handorf | `/v1/dwd-icon`, `/v1/ecmwf` | 21.12. 23 UTC (ganzer Abruf) |
| Finse | `/v1/metno` (Erstwahl) | 19.12. 19 UTC |
| Finse | `/v1/dwd-icon`, `/v1/ecmwf` | 21.12. 23 UTC |

**Folge:** Die fehlenden Stunden lassen sich aus dem nächsten Modell der vorhandenen Rangfolge (`REGIONAL_MODELS`) ergänzen. Die Darstellungsfrage an Henning entfällt (Auftrag: nur falls nicht ergänzbar).

Zusatzbefund: `compare_fetch_window` endet um 23:59 UTC. In Zeitzonen westlich von UTC endet damit der dritte Ausblickstag am Ort schon nachmittags (UTC-8: 15 Uhr), gleiche Fehlerklasse.

## Geltende Entscheidungen
- ADR-0035 Nachtrag 2026-11-30: Tagesfenster gilt für alle Werte, alle Kanäle. Nachtfenster nur für Nachtwerte.
- 3-Tages-Vorschau strikt Tagesfenster, kein Nachtzusatz.
- #1361 Befund 2: Ausblick beginnt nach dem letzten Detailtag; reicht die Vorhersage nicht, entstehen weniger Zeilen.
- ADR-0018: Ausweichen auf ein anderes Modell wird markiert. ADR-0048: CAPE-Schwellen je Modell.

## Nutzer des Zeilenbaus
HTML-Mail, Klartext-Mail, Orte-Telegram (`comparison.py`), Kompakt-Mail (`compact_compare.py`). Der Trip-Ausblick nutzt `build_outlook_row` mit eigenem Fenster und bleibt unverändert; er profitiert von der Ergänzung im Anbieter.

## Analyse und Empfehlung
1. Fenster als Pflichtangabe durch die vier Aufrufer bis in den Zeilenbau; Punkte je Ausblickstag über denselben Filter wie der Überblick (`_filter_by_target_date_and_window`, auch über Mitternacht).
2. Ergänzung im Anbieter (`openmeteo.py`): nur Stunden nach dem letzten Temperaturwert, nur fehlende Felder, nächstes abdeckendes Modell mit anderem Endpunkt, Abruf nur ab dem Tag des Modellendes. Markierung in `ForecastMeta`; CAPE-Schwelle der ergänzten Stunden folgt dem liefernden Modell.
3. Abruf-Ende deckt den letzten Ortstag vollständig ab.
4. Scheitert auch die Ergänzung, entfällt der angebrochene Tag (bestehende Regel „weniger Zeilen“) mit Logmeldung.

**Alternative:** unvollständigen Tag kennzeichnen („Mo bis 7 Uhr“). Verworfen: die Daten sind verfügbar, der Leser bekäme trotzdem keine Tagesaussage.
**Alternative 2:** im Engine-Schritt statt im Anbieter ergänzen. Verworfen: Trip-Ausblick hätte denselben Fehler weiter, und Gewitterbewertung und Bewölkung laufen danach im Anbieter.
**Kippt keine ADR;** Ergänzung zu ADR-0018 wird als neues ADR festgehalten (Modellende ist kein Ausfall, daher kein Hinweis in der Nachricht).

## Risiken
Ein zusätzlicher Abruf je Ort, wenn das Erstmodell endet; Sprung zwischen zwei Modellen an der Nahtstelle; bestehende Tests mit lückenhaften Stundenreihen.

## Technische Festlegungen aus der Analyse (Vorgängersitzung, 17.12.2026)
- **Fenster:** Pflichtparameter ohne Vorgabewert durchreichen (`result.time_window`), kein stiller Rückfall auf 4–19. Aufrufer: `compare_html.py:2127`, `comparison.py:370` und `:1138` (Tupel `outlook`, `:895`), `compact_compare.py:155/:245`.
- **Gewitter:** erst die Punkte auf das Fenster filtern, dann Fensterstunden zusätzlich an `_outlook_row` geben. Gäbe man nur das Fenster und ungefilterte Punkte weiter, hängte `format_trend_tokens` einen Nachtzusatz an (4-Uhr-Gewitter wieder sichtbar).
- **Fenster über Mitternacht:** Tag d = d abends bis d+1 morgens, gleicher Filter wie der Überblick. Der Engine-Ausschnitt muss dann den Morgen nach dem dritten Tag mitführen, ohne daraus eine vierte oder leere Zeile zu machen.
- **Ergänzung im Anbieter:** Modellende = letzter Punkt mit `t2m_c`. Füllen nur hinter dem Modellende, jedes leere Feld des Punktes (auch `thunder_level`, `hail_flag`, `precip_type`), vor `_abschliessen`, nach WEATHER-05b. Endpunkte nicht doppelt fragen (icon_d2 und icon_eu teilen `/v1/dwd-icon`). Scheitert der Abruf: nächstes Modell, nie die ganze Vorhersage verlieren.
- **Markierung:** eigene Felder in `ForecastMeta`, NICHT `fallback_model`/`fallback_reason`/`fallback_metrics`: sonst erscheint jeden Abend der Ersatzquellen-Hinweis (`fallback_notice.py`), und `effective_cape_model_id` stellt die CAPE-Leiter der ganzen Reihe um.
- **CAPE:** `_fuse_thunder_levels` (`thunder_enrichment.py:387`) bekommt eine Leiter je Reihe. Für ergänzte Stunden mit ergänztem CAPE gilt die Leiter des liefernden Modells, also zwei Teilaufrufe.
- **Abruf-Ende:** `compare_fetch_window` auf das Maximum aus bisherigem Ende und Ende des letzten Ortstags; bestehende Zusicherungen in `tests/unit/test_compare_preview_second_call_uses_cache.py:395` ff. beachten.
- **Noch ungeprüft:** ob Testreihen mit wenigen Stunden an der Vollständigkeitsregel scheitern; ob `placements_beispiel.py` (Fenster 9–16) sich sichtbar ändert; Umfang gegen die Grenze 4–5 Dateien/±250 Zeilen.
- Kein Umbau der Darstellung, daher keine Entwurfsvorschau.

## Analysis (17.12.2026, Folgesitzung)
**Typ:** Bugfix (zwei Issues, ein Durchlauf, zwei getrennte Commits; je höchstens 5 App-Dateien).

Nachgemessen je Größe (Handorf, Marseille, Finse): alle Größen des Erstmodells enden zur selben Stunde wie die Temperatur; `/v1/dwd-icon` liefert dahinter jede davon, dazu CAPE und Regenwahrscheinlichkeit. Das Temperatur-Ende ist damit ein gültiges Modellende für alle Größen.

Festlegungen zusätzlich zum Abschnitt oben:
- **Ergänzungskandidat für `/v1/dwd-icon` ist `icon_eu`, nie `icon_d2`:** ICON-D2 reicht nur 48 h, hinter einem Modellende liefert der Endpunkt ICON-EU. Die CAPE-Leiter muss dazu passen.
- `direct_normal_irradiance` (`dni_wm2`) fehlt in `_PARAM_TO_FIELD`; ohne sie stünden Sonnenstunden weiter auf 0. Die Ergänzung braucht sie ausdrücklich.
- Gar kein Temperaturwert im Abrufzeitraum = Modell deckt den Zeitraum nicht ab, gesamte Reihe wird ergänzt.
- Ergänzungsabruf unter der gemeinsamen Frist (`deadline_at`, #1448), ein Versuch je Modell.
- **Vollständigkeit im Engine-Schritt:** ein Ausblickstag bleibt, wenn der letzte Temperaturwert der Reihe die letzte Fensterstunde dieses Tages erreicht (bei Fenster über Mitternacht am Folgemorgen). Sonst entfällt er mit Logmeldung.
- **Fenster über Mitternacht:** PO-Vorgabe #1361 (Beginn nach dem letzten Detailtag) bleibt. Abruf-Horizont dort +48 h, sonst fiele der dritte Tag weg.

| Commit | Dateien |
|---|---|
| #3900 | `compare_html.py`, `comparison.py`, `compact_compare.py`, `comparison_engine.py` |
| #3901 | `openmeteo.py`, neues Modul `providers/modellende.py`, `thunder_enrichment.py`, `models.py`, `comparison_engine.py` |

Schätzung: rund 60 bzw. 170 Zeilen App-Code.

## Auftrag der Leitung (für jede Folgesitzung)
- Nachweis am Ende: echtes Orte-Telegram auf Staging als Bild in Handybreite, samt Abendgewitter um 21 Uhr und Gewitter um 4 Uhr, Vorlage Issue #3869.
- Nur in diesem Worktree arbeiten, Server-Checkout nicht anfassen. Keinen Volllauf starten, während ein anderer läuft (#3884).
- Am Ende beide Issues mit Beleg schließen, Ergebnis an die Leitung wAQ (gzleitung) melden, eigenen Bereich selbst schließen.
