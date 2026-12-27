---
entity_id: katalog_spalten_gewitter_4093
type: module
created: 2026-12-27
updated: 2026-12-27
status: draft
supersedes: []
version: "1.0"
tags: [katalog, ratsche, mail, adr-0127]
---

# Spaltenschlüssel und Gewitter-Sonderwege der Mails aus dem Katalog (#4093)

## Approval

- [ ] Approved

## Purpose

Zehn Stellen in den Mail-Renderern kennen Metrik-Kennungen im Wortlaut (Spaltenschlüssel, Ausblick-Grundmenge, Stunden-Grundauswahl, Gewitter-Sonderform). Dieses Wissen wird Eigenschaft der Katalog-Metrik; die Renderer fragen nur noch. Reiner Umbau, **keine sichtbare Änderung** in Mail, SMS und Telegram. Teil von #4019 / #3825 (Fund-Arten `ID_SAMMLUNG`/`ID_VERZWEIGUNG` auf null, ADR-0127).

## Source

- **Schicht:** Python-Core. Katalog `src/app/metric_catalog.py`, Ableitungen `src/output/metric_format.py`, Renderer `src/output/renderers/`.

## Ist (Scan `tests/helpers/katalog_verarbeitung_scan.py`, 10 Funde)

| Stelle | Fund | Was die Stelle heute weiß |
|---|---|---|
| `email/helpers.py:560` `OUTLOOK_FIXED_METRIC_IDS` | ID_SAMMLUNG | feste sechs Größen des 3-Tages-Ausblicks ohne Auswahl |
| `email/html.py:493` `_COL_KEY_TO_METRIC_ID` | ID_SAMMLUNG | Spaltenschlüssel → Kennung (wind, gust, precip, pop, cape) |
| `email/html.py:587` `key == "thunder"` | ID_VERZWEIGUNG | Zelltönung der Gewitterspalte über die Stufe |
| `email/html.py:599` `key == "wind"` | ID_VERZWEIGUNG | Windzelle mit Windrichtung = höhere Stufe |
| `email/compare_html.py:423` `_HOUR_FMT_OVERRIDES` | ID_SAMMLUNG | Zellformat je Stundenspalte der Orte-Mail |
| `email/compare_html.py:437` `_HOUR_SEV_OVERRIDES` | ID_SAMMLUNG | abweichende Ampel-Formel je Stundenspalte |
| `email/compare_html.py:891` `catalog_id == "thunder"` | ID_VERZWEIGUNG | Gewitter-Symbolzelle mit Hagel-/Lücken-Zusatz |
| `email/thunder_branch.py:288` `metric_id == "thunder"` | ID_VERZWEIGUNG | Position der Gewitterspalte im Ausblick |
| `compare_hourly_metric_ids.py:31` `FRONTEND_TO_HOURLY_METRIC_ID` | ID_SAMMLUNG | Alt-Schlüssel der Orte-Stundenauswahl → Kennung |
| `compare_hourly_metric_ids.py:79` `HOURLY_DEFAULT_METRIC_IDS` | ID_SAMMLUNG | Stunden-Grundauswahl eines nie eingestellten Vergleichs |

## Soll

Neue Felder an `MetricDefinition` (`metric_catalog.py`), Ableitungen in `metric_format.py`, Renderer lesen nur diese. Namen, die Tests oder andere Module importieren (`OUTLOOK_FIXED_METRIC_IDS`, `FRONTEND_TO_HOURLY_METRIC_ID`, `HOURLY_DEFAULT_METRIC_IDS`, `HOURLY_LEGACY_KEYS_BY_METRIC_ID`), bleiben bestehen und werden aus dem Katalog **abgeleitet** (kein Literal, keine Kennung in einer Variable als Umgehung).

- `ausblick_rang` (Ganzzahl oder leer): gehört die Metrik zur festen Ausblick-Grundmenge, an welcher Stelle. `OUTLOOK_FIXED_METRIC_IDS` = Kennungen nach Rang (Reihenfolge wie bisher: Temperatur, Niederschlag, Regenwahrscheinlichkeit, Wind, Böen, Gewitter). Ableitung `metric_format.ausblick_grundmenge()`.
- `stunden_grundrang` (Ganzzahl oder leer): Stelle in der Stunden-Grundauswahl (neun Größen, Reihenfolge wie bisher). `HOURLY_DEFAULT_METRIC_IDS` = Kennungen nach Rang. Ableitung `metric_format.stunden_grundauswahl()`.
- `stunden_alt_schluessel` (Text): historischer Kurzschlüssel der Orte-Stundenauswahl (`temp_c`, `wind_chill_c`, `wind_kmh`, `gust_kmh`, `precip_mm`, `uv_index`, `thunder_level`, `pop_pct`, `visibility_m`, `wind_dir_deg`). `FRONTEND_TO_HOURLY_METRIC_ID` und die Umkehr-Tabelle werden daraus gebildet; sie wachsen nicht (Kommentar bleibt).
- Spaltenschlüssel → Kennung: der Katalog führt `col_key` je Metrik bereits; `metric_format.metrik_zu_spalte(col_key)` ersetzt `_COL_KEY_TO_METRIC_ID`. Liefert der Katalog für einen der fünf bisherigen Schlüssel (insbesondere `cape`) nicht dieselbe Kennung, wird die Lücke im Katalog geschlossen, nicht im Renderer.
- `zell_sonderform` (Text, Darstellungsname, nie Kennung): `gewitter` (Stufen-Tönung, Symbolzelle mit Hagel-/Lücken-Zusatz, Position im Ausblick) und `wind_mit_richtung` (Windzelle hebt die Stufe mit der Windrichtung an). Ableitungen `metric_format.zell_sonderform(metric_id)` und `metric_format.zell_sonderform_je_spalte(col_key)`; `thunder_column_index` sucht die Spalte mit Sonderform `gewitter`, nicht die Kennung.
- `stunden_form` (Text, Darstellungsname) und `stunden_stufen_form` (Text): wählen den Zellformatierer bzw. die Ampel-Formel der Orte-Stundenspalte (`grad`, `kmh`, `regen`, `uv`, `prozent`, `sicht`, `gewitter_enum`, `niederschlagsart_enum`; Stufen: `regen_sicher`, `gewitter_enum`). Die Formatierfunktionen bleiben in `compare_html.py`, nur die Zuordnung Form → Funktion steht dort (Schlüssel = Formname, keine Kennung). `_HOUR_FMT_OVERRIDES` und `_HOUR_SEV_OVERRIDES` werden daraus gebaut.

Ratsche: `tests/unit/ein_katalog_ausnahmen.json` neu erzeugt (`uv run python -m tests.helpers.katalog_verarbeitung_scan --schreibe-ausnahmen`), die fünf Dateien auf 0, `HOECHSTSTAND` um 10 gesenkt mit Vermerk #4093 (nach Rebase: aktueller `main`-Stand minus 10). Ältere Metrik-Listen-Ratsche (`tests/helpers/metrik_listen_scan.py`) verliert die Zeilen der entfernten Listen.

## Alternativen (nicht gewählt)

- **Formfunktionen nach `metric_format` verschieben:** sauberer, aber große Bewegung am Orte-Mail-Wortlaut; sinnvoll, wenn ein Kanal die Stundenzellen teilen soll (ADR-0095).
- **Ausblick-Grundmenge und Stunden-Grundauswahl als eine Eigenschaft:** die beiden Mengen unterscheiden sich (6 gegen 9) und gehören zu verschiedenen Mails; ein gemeinsames Feld würde sie koppeln.

## Scope

App-Code: `src/app/metric_catalog.py`, `src/output/metric_format.py`, `email/helpers.py`, `email/html.py`, `email/compare_html.py`, `email/thunder_branch.py`, `compare_hourly_metric_ids.py` (sieben Dateien; Katalogfelder und Ableitungen überwiegend Daten, geschätzt 150–230 Zeilen netto). **Überschreitet die 4–5-Dateien-Grenze:** Aufteilung bei der Umsetzung nur, wenn das Netto-Limit reißt; die Dateien sind je Stelle klein und ohne gegenseitigen Zusammenhang außer dem Katalog. Keine neue Berechtigung, kein AppStorage-Schlüssel, keine Abhängigkeit, `data/` unberührt.
Nicht dabei: übrige Funde in anderen Dateien, sichtbare Änderungen.

## Test Plan

- Gleichlauf gegen von Hand geführte Tabellen im Test (Ausblick-Menge samt Reihenfolge, Stunden-Grundauswahl, Alt-Schlüssel, Spaltenschlüssel, Sonderformen, Stunden-Formen), kein Import des Soll aus dem Produkt.
- Bestehende Tests der Orte-Mail-Stundentabelle, des 3-Tages-Ausblicks, der Trip-Mail-Zellen und des Gewitter-Zweigs bleiben ohne geänderte Erwartung grün.
- Ratsche und ältere Listen-Ratsche grün; Gegenprobe bestehend.
- Staging nach Deploy: Trip-Briefing-Validator und Orte-Mail-Validator gegen echt zugestellte Mails.

## Acceptance Criteria

- **AC-1:** Given der Katalog mit den neuen Eigenschaften, When Ausblick-Grundmenge, Stunden-Grundauswahl, Alt-Schlüssel, Spaltenschlüssel-Zuordnung und Sonderformen abgefragt werden, Then stimmen sie mit einer im Test von Hand geführten Tabelle der bisherigen Werte und Reihenfolgen überein.
- **AC-2:** Given ein 3-Tages-Ausblick ohne Auswahl und einer mit Auswahl, When Mail und Spaltenlegende gebaut werden, Then sind Spalten, Reihenfolge und Legendentexte in DE und EN identisch zu vorher.
- **AC-3:** Given eine Trip-Mail mit Wind-, Böen-, Niederschlags-, Regenwahrscheinlichkeits- und Gewitterzellen, When sie gebaut wird, Then sind Zellwerte und Tönungen Zeichen für Zeichen identisch zu vorher, auch die Windzelle mit Windrichtung und die Gewitterzelle in Stufen- und Zahlenform.
- **AC-4:** Given eine Orte-Mail mit Stundenverlauf (Standard-Grundauswahl und eigene Auswahl in Alt- und Katalog-Schreibweise), When sie gebaut wird, Then sind Spalten, Zellformate und Ampel-Tönungen identisch zu vorher, die Gewitterzelle trägt weiter Symbol, Hagel- und Lücken-Zusatz.
- **AC-5:** Given der Katalog-Scan und die Ratsche, When sie nach dem Umbau laufen, Then melden die fünf Dateien 0 Funde, die Ausnahmeliste ist neu erzeugt, `HOECHSTSTAND` um 10 gesenkt und die ältere Listen-Ratsche grün.
- **AC-6 (nachgelagert):** Given der Stand auf Staging, When Trip-Briefing-Validator und Orte-Mail-Validator gegen echt zugestellte Mails laufen, Then bestehen beide (Exit 0).

## Definition of Done

AC-1 bis AC-5 durch Tests belegt, AC-6 nach Deploy per `workflow.py nachweis`; vor dem Merge auf aktuellen `main` gebracht, Ausnahmeliste neu erzeugt, Spec auf umgesetzt gesetzt.
