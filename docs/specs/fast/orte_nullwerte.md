---
entity_id: orte_nullwerte
type: fast
created: 2026-12-25
status: draft
supersedes: []
---

# Mini-Spec: Fehlende Daten sind „ohne Wert“, nie 0; Nullgradgrenze folgt dem Katalog

**Issue #3902** (Bezug #3869, #347, #1435). Der Orte-Bericht zeigt Zahlen ohne Datengrundlage: „Sonne 0.0 h“ bei Open-Meteo-Totalausfall, „Neuschnee 0 cm“, obwohl Open-Meteo das Feld nie liefert, und die Nullgradgrenze als Tagesmittel, obwohl der Katalog (`metric_catalog.py` `freezing_level`: `summary_fields={"min": …}`, `alert_metrics min`, `cmp="unter"`) den Tiefstwert meint.

## Änderung

1. **Sonne:** `WeatherMetricsService.calculate_sunny_hours()` gibt `None` zurück, wenn keine Stunde eine Grundlage trägt (leere Liste, oder weder `dni_wm2` noch `cloud_total_pct` an irgendeiner Stunde). Trägt mindestens eine Stunde DNI oder Bewölkung, bleibt die Rechnung unverändert. Rückgabetyp `Optional[float]`.
2. **Aufrufer der Sonne** vertragen `None`: `email/helpers.py` Pille Sonne (Z. ~1937) lässt die Pille bei `None` weg (wie bisher bei 0); Tabellenzelle (Z. ~895) zeigt bereits „–“; `narrow.py` `_sonnen_tageswert` und `trip_report.py` zählen fehlende Stunden nicht als Sonne und zeigen „ohne Wert“, wenn keine Stunde einen Wert hat; `comparison_scoring.py` prüft schon auf `None`.
3. **Neuschnee:** `comparison_engine.py` setzt `snow_new_cm` auf `None` statt `0`, wenn kein Datenpunkt `snow_new_acc_cm` trägt (Z. ~630), und übernimmt ohne Wert `None` statt Vorgabe `0` (Z. ~429). Echte Werte (z. B. GeoSphere/SNOWGRID) bleiben unverändert. Abruf von Open-Meteo `snowfall` ist Folgearbeit, nicht Teil dieser Änderung.
4. **Nullgradgrenze:** `WeatherMetricsService._compute_freezing_level()` liefert den Tiefstwert (MIN) der Stunden statt des Mittels, `aggregation_config["freezing_level_m"]` wird `"min"` (Etappen-Aggregation). Das wirkt bewusst gemeinsam für Trip- und Orte-Bericht (Katalog ist eine Quelle für beide).
5. Alle Kanäle (E-Mail, Telegram, SMS, Premium-SMS) und der Trip-Bericht zeigen einen fehlenden Wert wie bei anderen fehlenden Metriken („–“ bzw. Token weggelassen), nie „0“.

Berührt (App-Code, geschätzt unter 40 Zeilen): `src/services/weather_metrics.py`, `src/services/comparison_engine.py`, `src/output/renderers/email/helpers.py`, ggf. `src/output/renderers/narrow.py`. Keine neue Abhängigkeit, kein Schema- oder Schlüsselwechsel.

## Acceptance Criteria

- **AC-1:** Given ein Ort, dessen Vorhersage für das ganze Zeitfenster weder Direktstrahlung noch Bewölkung enthält (Open-Meteo-Totalausfall), When der Orte-Bericht erstellt wird, Then steht bei Sonne „ohne Wert“ („–“ bzw. weggelassen) und nirgends „0.0 h“, in E-Mail, Telegram, SMS und Premium-SMS.
- **AC-2:** Given eine Vorhersage, in der mindestens eine Stunde Direktstrahlung oder Bewölkung trägt, When die Sonnenstunden berechnet werden, Then ist das Ergebnis dasselbe wie heute (auch 0.0 h bei echtem Dauernebel bleibt 0.0 h).
- **AC-3:** Given ein Ort mit Open-Meteo-Daten, die keinen Neuschneewert enthalten, auch bei 22,5 mm Schneefall, When der Orte-Bericht erstellt wird, Then steht bei Neuschnee „ohne Wert“ und nicht „0 cm“; liefert die Quelle einen echten Neuschneewert, erscheint dieser unverändert.
- **AC-4:** Given Stundenwerte der Nullgradgrenze von 2100 m bis 2700 m (Mittel 2401 m), When Orte-Bericht und Trip-Bericht den Tageswert bilden, Then zeigen beide 2100 m (Tiefstwert laut Katalog).
- **AC-5:** Given ein Trip-Bericht mit Etappen, When eine Stunde ohne Sonnen-Grundlage im Fenster liegt, Then zählt sie nicht als Sonne, und hat keine Stunde eine Grundlage, steht „ohne Wert“ statt 0 (kein Absturz in Pille, Tabelle, SMS).

## Scope

Nur die genannten Stellen. Nicht dabei: Abruf von Open-Meteo `snowfall` als Neuschneequelle (Folgearbeit), Orte-Mail-Gestaltung (#3907), Schneefallgrenze (#3941, erledigt).

## Test Plan

Verhaltenstests ohne Netz mit echten `ForecastDataPoint`-Reihen über den Versandweg des Orte-Berichts (Renderer-Ausgaben je Kanal) und den Trip-Bericht: Totalausfall (AC-1), Teil-Daten und Dauernebel (AC-2), Open-Meteo ohne Neuschnee vs. Quelle mit Neuschnee (AC-3), Nullgradgrenze 2100–2700 m in beiden Pfaden (AC-4), Trip mit Lücken und ohne Grundlage (AC-5). Zuerst rot, dann grün; danach die betroffenen Sonne-, Vergleichs- und Nullgradgrenze-Tests.

## Definition of Done

Tests grün, betroffene Bestandstests angepasst nur dort, wo sie die alte Mittel- bzw. Null-Annahme festschrieben (begründet im PR), Orte-Mail-Validator auf Staging grün, Issue mit Nachweis geschlossen.
