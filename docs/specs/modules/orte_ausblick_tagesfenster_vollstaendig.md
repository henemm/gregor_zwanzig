---
entity_id: orte_ausblick_tagesfenster_vollstaendig
type: bugfix
created: 2026-12-17
updated: 2026-12-17
status: implemented
workflow: feat-3900-ausblick-tagesfenster
supersedes: []
version: "1.0"
tags: [orte, ausblick, tagesfenster, modellende, open-meteo, "#3900", "#3901"]
---

# Orte-Ausblick im Tagesfenster und mit vollständigen Tagen (#3900, #3901)

## Approval

- [x] Approved

## Purpose

Der 3-Tages-Ausblick im Orte-Bericht rechnet heute über ganze Kalendertage und kennt das eingestellte Tagesfenster nicht: Ein Gewitter um 4 Uhr oder Nachtwerte fließen in die Zeile ein (#3900). Außerdem entstehen Tageszeilen aus Resttagen, wenn das Erstmodell mitten im dritten Tag endet, weil die Werte danach fehlen (#3901). Die Spec legt fest, dass der Ausblick strikt im Tagesfenster rechnet und dass fehlende Stunden still aus dem nächsten Modell der Rangfolge ergänzt werden.

## Source

- **File:** `src/output/renderers/email/compare_html.py` (Zeilenbau), `src/providers/openmeteo.py` (Ergänzung)
- **Identifier:** `_build_location_outlook_rows`, `_group_by_calendar_day`, `OpenMeteoProvider.fetch_forecast`

> **Schicht-Hinweis:** Python-Core (`src/output/renderers/`, `src/services/`, `src/providers/`, `src/app/`). Kein Frontend, keine Go-API.

> **Querschnitts-Prüfpunkte:**
> - **Trip/Ortsvergleich-Teilung:** Der Trip-Ausblick nutzt `build_outlook_row` mit eigenem Fenster; sein Zeilenbau bleibt unverändert. Es entsteht kein neuer Baustein, daher keine Pendant-Frage. Von der Ergänzung im Anbieter profitiert der Trip-Ausblick automatisch.
> - **Mandantentrennung:** Das Fenster kommt je Orts-Vergleich aus dessen Einstellungen (`ComparisonResult.time_window`), nie global. Getestet mit zwei Nutzern mit verschiedenen Fenstern (AC-12); `user_id` aus dem Auth-Kontext, nie `"default"`.
> - **Kanäle:** Der Orte-Ausblick wird von vier Darstellungen getragen: HTML-Mail, Klartext-Mail, Kompakt-Mail, Orte-Telegram. Geklärt per grep: Die Eingabe `outlook_hourly_data` wird nur in `compare_html.py`, `comparison.py` (Klartext und Telegram) und `compact_compare.py` gelesen; SMS und Premium-SMS tragen keinen Orte-Ausblick (kein Aufrufer des Zeilenbaus, `narrow.py` rendert nur Telegram-Blasen). Gleicher Inhalt, kanalgerechte Form: alle vier Darstellungen nutzen denselben Zeilenbau, daher keine Kanalabweichung.

## Scope

**Enthalten**
- Orte-Ausblick rechnet jede Größe im eingestellten Tagesfenster, in HTML-Mail, Klartext-Mail, Kompakt-Mail und Orte-Telegram (#3900).
- Fehlende Stunden hinter dem Modellende werden aus dem nächsten abdeckenden Modell ergänzt; nicht ergänzbare angebrochene Tage entfallen (#3901).
- Der Abruf deckt den dritten Ausblickstag nach Ortszeit vollständig ab.

**Nicht enthalten**
- Aufbau, Beschriftung und Aussehen des Ausblicks, Zeilenbau des Trip-Ausblicks, SMS und Premium-SMS (tragen keinen Orte-Ausblick).

## Estimated Scope

- **LoC:** rund 60 (#3900) und rund 170 (#3901) App-Code, Testcode zusätzlich
- **Files:** je Commit höchstens 5 App-Dateien (#3900: 4, #3901: 5, `comparison_engine.py` in beiden)
- **Effort:** medium

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `_filter_by_target_date_and_window` (`comparison_engine.py`) | function | Gleicher Fensterfilter wie der Überblick, auch über Mitternacht |
| `compare_fetch_window` (`comparison_engine.py`) | function | Abruf-Ende bis zum Ende des letzten Ortstags |
| `format_trend_tokens` (`email/helpers.py`) | function | Gewitter-Token; ohne Fensterangabe Standard 4–19 Uhr plus Nachtzusatz |
| `REGIONAL_MODELS` (`openmeteo.py`) | table | Rangfolge für das nächste abdeckende Modell |
| `effective_cape_model_id` (`model_registry.py`) | function | CAPE-Leiter; darf durch die Ergänzung nicht umgestellt werden |
| `_fuse_thunder_levels`, `_schwellen_fuer_reihe` (`thunder_enrichment.py`) | function | Gewitterstufen je CAPE-Schwelle des Modells (ADR-0048) |
| `ForecastMeta` (`models.py`) | dataclass | Neue eigene Markierungsfelder für ergänzte Stunden |
| `deadline_at` (#1448) | Abrufvertrag | Gemeinsame Frist des Ergänzungsabrufs |
| ADR-0018, ADR-0048, ADR-0035 (Nachtrag 2026-11-30) | ADR | Ersatzquelle, CAPE je Modell, Tagesfenster für alle Werte |

## Implementation Details

### Commit 1: #3900 Tagesfenster im Ausblick

Dateien: `compare_html.py`, `comparison.py`, `compact_compare.py`, `comparison_engine.py`.

- `_build_location_outlook_rows` erhält das Fenster als **Pflichtparameter ohne Vorgabewert**; kein stiller Rückfall auf 4–19. Die Aufrufer reichen `result.time_window` durch: `compare_html.py` (Aufrufe im Block-Renderer und bei ~2127), `comparison.py` (~370 Klartext/Telegram, ~1138 Tupel `outlook`), `compact_compare.py` (~155).
- Vor der Gruppierung nach Kalendertag werden die Punkte je Ausblickstag über `_filter_by_target_date_and_window` auf das Fenster gefiltert. Danach werden die Fensterstunden zusätzlich an die Zeilenberechnung (`_outlook_row`) gegeben. Nur das Fenster ohne gefilterte Punkte weiterzugeben ist verboten, weil `format_trend_tokens` sonst einen Nachtzusatz anhängt.
- Tageswerte (Temperatur, Regensumme, Sonnenstunden, Böen), Ampel und Gewitter rechnen ausschließlich aus Fensterstunden.
- Fenster über Mitternacht (z. B. 20–6): Ausblickstag d = Abend d bis Morgen d+1. Der Engine-Ausschnitt führt den Morgen nach dem dritten Tag mit, ohne daraus eine vierte oder leere Zeile zu machen. Der Beginn bleibt nach dem letzten Detailtag (#1361). Abruf-Horizont dort +48 h.
- `compare_fetch_window` bleibt **ohne Ortsangabe unverändert** (Bestandstest `tests/unit/test_compare_preview_second_call_uses_cache.py`: „kein Extra-Tag“). Mit Ortszeitzone gilt das Maximum aus bisherigem Ende und UTC-Ende des letzten Ortstags (Zusatzbefund: bei UTC-8 endete der dritte Tag sonst um 15 Uhr). Das Ergebnis ist innerhalb einer Stunde stabil (Cache-Schlüssel).
- `placements_beispiel.py` (Beispielfenster 9–16) ruft den Ausblick mit eigenen Daten; im Test prüfen, ob sich dort sichtbar etwas ändert (Anpassung nur, wenn nötig).

### Commit 2: #3901 vollständige Tage durch Modellergänzung

Dateien: `openmeteo.py`, neues Modul `src/providers/modellende.py`, `thunder_enrichment.py`, `models.py`, `comparison_engine.py`.

- **Modellende** = letzter Punkt mit `t2m_c`. Ein Erstmodell, das im gesamten Abrufzeitraum keinen Temperaturwert hat, deckt den Zeitraum nicht ab; die gesamte Reihe wird ergänzt.
- **Ergänzung** nur für Stunden hinter dem Modellende, jedes leere Feld des Punktes (auch Direktstrahlung `dni_wm2`, `thunder_level`, `hail_flag`, `precip_type`, Wettercode-Ableitungen). Werte vor dem Modellende bleiben unverändert. Ablauf in `fetch_forecast` nach WEATHER-05b und vor `_abschliessen`. `direct_normal_irradiance` wird in `_PARAM_TO_FIELD` aufgenommen, sonst bliebe die Sonnenstundenzahl bei 0.
- **Kandidaten:** nächstes abdeckendes Modell der Rangfolge `REGIONAL_MODELS` mit **anderem Endpunkt**; kein Endpunkt doppelt. Für `/v1/dwd-icon` ist der Kandidat `icon_eu`, nie `icon_d2` (ICON-D2 reicht nur 48 h). Abruf nur ab dem Tag des Modellendes, ein Versuch je Modell, unter der gemeinsamen Frist `deadline_at`.
- **Fehlerverhalten:** Scheitert ein Abruf, folgt das nächste Modell; scheitern alle, bleibt die bisherige Vorhersage erhalten. Reicht das Erstmodell bis zum Ende des Abrufzeitraums, erfolgt **kein** zusätzlicher Abruf.
- **Markierung:** eigene Felder in `ForecastMeta` (z. B. Zeitpunkt des Modellendes und liefernde Modellkennung). **Nicht** `fallback_model`, `fallback_reason`, `fallback_metrics`: sonst erscheint jeden Abend der Ersatzquellen-Hinweis (`fallback_notice.py`) und `effective_cape_model_id` stellte die CAPE-Leiter der ganzen Reihe um.
- **CAPE (ADR-0048):** `_fuse_thunder_levels` bekommt eine Schwellenleiter je Reihe. Ergänzte Stunden mit ergänztem CAPE nutzen die Leiter des liefernden Modells, übrige Stunden die des Erstmodells (zwei Teilaufrufe).
- **Vollständigkeitsregel im Engine-Schritt** (`comparison_engine.py`, Ausblicksauswahl ~262-295): Ein Ausblickstag bleibt, wenn der letzte Temperaturwert der Reihe die letzte Fensterstunde dieses Tages erreicht (bei Fenster über Mitternacht am Folgemorgen). Fehlen danach weitere Stunden, bleibt der Tag trotzdem. Sonst entfällt der angebrochene Tag ganz (weniger Zeilen, #1361) mit Logmeldung.
- **ADR 0141** (ADR-0140 ist das letzte): „Modellende ist kein Ausfall, fehlende Stunden kommen still aus dem nächsten Modell der Rangfolge.“ Ergänzt ADR-0018 und ADR-0048, kippt keine Entscheidung. Das ADR und der Eintrag im Index `docs/adr/README.md` gehören zur Umsetzung dieses Commits (`tests/test_adr_index_drift.py`).

### Abgrenzung

Keine Darstellung wird umgebaut, es entsteht kein neuer sichtbarer Text, daher keine Entwurfsvorschau. Der Zeilenbau für Trip-Ausblick bleibt unverändert. Zwei getrennte Commits, je einer pro Issue; keine Änderung an der Gate-Konfiguration.

## Expected Behavior

- **Input:** Orts-Vergleich mit Zeitfenster (z. B. 6–23 oder 20–6), Open-Meteo-Vorhersage mit Erstmodell, das vor dem Ende des dritten Tages endet.
- **Output:** Drei Ausblickszeilen (oder weniger, wenn nicht ergänzbar), alle Werte, Ampel und Gewitter nur aus Fensterstunden; Gewitter mit Uhrzeit aus dem Fenster; in allen vier Darstellungen identisch gebaut.
- **Side effects:** Höchstens ein zusätzlicher Open-Meteo-Abruf je Ort und Abruf, wenn das Erstmodell endet. Neue Felder in `ForecastMeta`. Logmeldung bei entfallenem Tag. Keine Änderung an Datenschema auf Platte, keine neuen Berechtigungen, keine neuen AppStorage-Schlüssel.

## Acceptance Criteria

- **AC-1:** Given ein Orts-Vergleich mit Fenster 6–23 Uhr und einem hohen Gewitter um 21 Uhr an einem Ausblickstag / When der Orte-Bericht gebaut wird / Then zeigt der Ausblick in HTML-Mail, Klartext-Mail, Kompakt-Mail und Orte-Telegram das Gewitter mit 21 Uhr
  - Test: Orte-Bericht aus echten Vorhersagepunkten in allen vier Darstellungen rendern und die Gewitterangabe „21“ in der Ausblickszeile des Tages prüfen.

- **AC-2:** Given Fenster 6–23 Uhr und ein Gewitter nur um 4 Uhr nachts / When der Orte-Bericht gebaut wird / Then erscheint dieses Gewitter in keiner der vier Darstellungen, auch nicht als Nachtzusatz
  - Test: Bericht mit Nachtgewitter rendern, in allen vier Darstellungen darf keine Gewitterangabe und kein Nachthinweis in der Ausblickszeile stehen.

- **AC-3:** Given Fenster 6–23 Uhr und Nachtwerte um 2 Uhr mit -19 °C, 9 mm Regen und Böen 95 / When die Ausblickszeile berechnet wird / Then beeinflussen die Nachtwerte weder Tiefsttemperatur, Regensumme, Böen noch Ampel, und Regensumme sowie Sonnenstunden stammen nur aus Fensterstunden
  - Test: Tag mit mildem Fenster und extremer Nacht rendern; die Zeile zeigt Fensterwerte, die Ampel entspricht dem Fenster ohne Nacht.

- **AC-4:** Given Fenster über Mitternacht (20–6 Uhr) und vollständige Vorhersage / When der Ausblick gebaut wird / Then gehört zu Ausblickstag d der Abend d bis zum Morgen d+1, es entstehen genau drei Zeilen (keine vierte, keine leere), und der Beginn liegt weiter nach dem letzten Detailtag
  - Test: Bericht mit Fenster 20–6 rendern; drei Zeilen zählen, Datum der ersten Zeile mit dem Tag nach dem letzten Detailtag vergleichen, Werte der Zeile enthalten Abend und Folgemorgen.

- **AC-5:** Given das Erstmodell endet mitten im dritten Tag, ein anderes Modell mit anderem Endpunkt deckt den Rest ab / When die Vorhersage abgerufen wird / Then sind die fehlenden Stunden aus dem nächsten abdeckenden Modell ergänzt, jede leere Größe einschließlich Direktstrahlung (Sonnenstunden) und der Wettercode-Ableitungen, und alle Werte vor dem Modellende sind unverändert
  - Test: Provider mit zwei aufgezeichneten Open-Meteo-Antworten (Erstmodell endet früh) abrufen; Punkte nach dem Ende haben Temperatur, Regen, Böen, Direktstrahlung, Wettercode, Gewitterstufe; Punkte davor sind gleich dem Abruf ohne Ergänzung; die Ausblickszeile des dritten Tages zeigt Sonnenstunden über 0.

- **AC-6:** Given das Erstmodell hängt an `/v1/dwd-icon` / When ein Ergänzungskandidat gewählt wird / Then ist der Kandidat `icon_eu`, nie `icon_d2`, kein Endpunkt wird doppelt abgefragt, ein gescheiterter Abruf lässt das nächste Modell folgen, scheitern alle Ergänzungen bleibt die ursprüngliche Vorhersage erhalten, und alle Versuche laufen unter der gemeinsamen Frist
  - Test: Provider mit gesteuerten Antworten (Fehler beim ersten Kandidaten, dann Erfolg; dann Fehler bei allen); gezählte Abrufe je Endpunkt, Kandidatenliste und erhaltene Vorhersage prüfen, Abbruch bei abgelaufener Frist.

- **AC-7:** Given das Erstmodell reicht bis zum Ende des Abrufzeitraums / When die Vorhersage abgerufen wird / Then erfolgt kein zusätzlicher Abruf
  - Test: Provider mit vollständiger Erstmodell-Antwort abrufen; die Zahl der Open-Meteo-Aufrufe bleibt bei dem Wert ohne Ergänzung.

- **AC-8:** Given eine Ergänzung aus dem nächsten Modell wurde vorgenommen / When die Nachricht gebaut wird / Then enthält sie keinen Ersatzquellen-Hinweis wegen dieser Ergänzung, und `fallback_model`, `fallback_reason`, `fallback_metrics` bleiben wie ohne Ergänzung
  - Test: Bericht nach Ergänzung rendern; kein Ersatzquellen-Hinweis im Text, die drei `fallback_*`-Felder sind gleich dem Abruf ohne Ergänzung; echter Ausfall des Erstmodells setzt sie weiterhin.

- **AC-9:** Given eine Reihe mit ergänzten Stunden mit ergänztem CAPE / When die Gewitterstufen berechnet werden / Then gilt für ergänzte Stunden die CAPE-Schwelle des liefernden Modells und für die übrigen die des Erstmodells
  - Test: Zwei Stunden mit gleichem CAPE-Wert, eine vor und eine nach dem Modellende; die Gewitterstufen unterscheiden sich gemäß den Schwellen der beiden Modelle.

- **AC-10:** Given die Ergänzung ist unmöglich und der dritte Tag ist angebrochen / When der Ausblick gebaut wird / Then entfällt der angebrochene Tag ganz (weniger Zeilen) mit einer Logmeldung; ein Tag mit Daten bis zur letzten Fensterstunde bleibt, auch wenn danach Stunden fehlen
  - Test: Reihe, die im Fenster des dritten Tages endet, ergibt zwei Zeilen und eine Logmeldung; Reihe, die genau die letzte Fensterstunde erreicht, ergibt drei Zeilen.

- **AC-11:** Given ein Ort in UTC-8 / When die Vorhersage für den Orte-Bericht abgerufen wird / Then ist der dritte Ausblickstag bis zum Tagesende vollständig abgerufen und nicht schon am Nachmittag abgeschnitten, und der Abrufbereich bleibt innerhalb einer Stunde stabil
  - Test: Abrufbereich für einen Ort in UTC-8 prüfen (Ende nicht vor Ortsende des dritten Tages); ohne Ortsangabe bleibt das Ergebnis unverändert (`test_compare_preview_second_call_uses_cache`); zwei Aufrufe innerhalb einer Stunde liefern denselben Bereich.

- **AC-12:** Given zwei Orts-Vergleiche verschiedener Nutzer mit verschiedenen Fenstern (z. B. 6–23 und 9–16) / When beide Berichte gebaut werden / Then hat jeder Ausblick sein eigenes Fenster, ohne Einfluss des anderen
  - Test: Beide Berichte mit denselben Vorhersagepunkten rendern; die Gewitter- und Tageswerte entsprechen je dem Fenster des eigenen Nutzers.

- **AC-13:** Given ein Trip-Bericht mit Ausblick / When der Zeilenbau läuft / Then bleiben Trip-Ausblickszeilen für unveränderte Daten identisch zum Stand vor der Änderung (Regression)
  - Test: Bestehende Trip-Ausblick-Tests laufen unverändert grün; eine Trip-Zeile aus fester Reihe ist byteweise gleich der Vorher-Ausgabe.

- **AC-14 (nachgelagert):** Given Staging mit einem Orts-Vergleich, einem Abendgewitter um 21 Uhr und einem Gewitter um 4 Uhr im Prüfdatensatz / When Orte-Telegram und E-Mail echt zugestellt werden / Then zeigen beide als Bild in Handybreite das 21-Uhr-Gewitter und nicht das 4-Uhr-Gewitter (Vorlage Issue #3869)
  - Test: Echt zugestellte Telegram-Nachricht und Staging-Mail aus dem Testpostfach (`email_spec_validator.py`) rendern, als Bild in Handybreite ablegen und beide Gewitterfälle am Bild prüfen.

## Test Plan

- **Kern-Schicht (ohne Netz, zuerst rot):** AC-1 bis AC-4, AC-10, AC-12 über den echten Weg Engine → Renderer mit festen Stundenreihen; AC-5 bis AC-9 und AC-11 am Anbieter mit aufgezeichneten Open-Meteo-Antworten über einen lokalen Transport, ohne `Mock()`/`patch()`.
- **Regression:** bestehende Tests zu Orte-Ausblick, Trip-Ausblick (AC-13), Abruf-Fenster, Modell-Rückfall, Ersatzquellen-Hinweis und Gewitterstufen.
- **Gegenprobe:** gezielte Verfälschungen (Fenster nicht durchgereicht, Punkte ungefiltert, Ergänzung vor dem Modellende, falsche CAPE-Leiter, Vollständigkeitsregel entfernt) müssen je einen Test rot machen.
- **Staging:** AC-14 mit echt zugestelltem Orte-Telegram und echt zugestellter Mail.

## Definition of Done

- [ ] AC-1 bis AC-14 erfüllt und belegt, alle Tests zuerst rot, dann grün
- [ ] Unabhängige Prüfung mit Verfälschungs-Gegenprobe ohne offenen Befund
- [ ] ADR-0141 samt Index angelegt, betroffene Referenzdoku aktualisiert
- [ ] Auf Staging und danach im Betrieb nachgewiesen, Selbsttest fehlerfrei
- [ ] Bild des Orte-Telegramms in Handybreite in beiden Issues, #3900 und #3901 geschlossen

## Known Limitations

- Sprung zwischen zwei Modellen an der Nahtstelle ist möglich (kleine Unstetigkeit); bewusst hingenommen, weil die Alternative eine unvollständige Tageszeile wäre.
- Ein zusätzlicher Abruf je Ort, wenn das Erstmodell endet (nur zwischen Modellende und Abrufende).
- Ist keine Ergänzung möglich, hat der Ausblick weniger als drei Zeilen (bestehende Regel #1361). PO-Entscheidung vom 2026-12-17: entfallen lassen, nicht kennzeichnen (Wortlaut als Kommentar in Issue #3901).
- 18-Uhr-Versand (offene Frage aus #3901): Ergänzung und Vollständigkeitsprüfung laufen bei jedem Abruf, unabhängig von der Versandzeit.
- Verworfene Alternativen: Tag als „bis 7 Uhr“ kennzeichnen (Daten sind verfügbar, die Tagesaussage fehlte trotzdem); Ergänzung im Engine-Schritt (Trip-Ausblick hätte denselben Fehler, Gewitterbewertung und Bewölkung laufen danach im Anbieter).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** ADR-0141 (neu, mit Commit 2 anzulegen)
- **Rationale:** Modellende ist kein Ausfall im Sinn von ADR-0018; fehlende Stunden kommen still aus dem nächsten Modell der Rangfolge. Ergänzt ADR-0018 (Ausweichen wird nur bei Ausfall markiert) und ADR-0048 (CAPE-Schwellen je liefernden Modell). Kippt keine frühere Entscheidung.

## Changelog

- 2026-12-17: Initial spec created
- 2026-12-17: AC-14 als nachgelagert gekennzeichnet (Inhalt unverändert, Nachweis auf Staging vor dem Abschluss)
- 2026-12-17: PO-Entscheidung zu nicht ergänzbaren Tagen und Antwort zum 18-Uhr-Versand unter „Known Limitations“ festgehalten (Kriterien unverändert)
