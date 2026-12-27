---
entity_id: go_ausnahmeliste_null_4021
type: fast
created: 2026-12-27
status: implemented
supersedes: []
---

# Mini-Spec: Server-Teil ohne eigenes Metrik-Wissen – Go-Ausnahmeliste auf null (#4021)

**Issue #4021**, Teil von #3825 (Ratsche „ein Katalog, eine Verarbeitung" auf
null, AC-P1 aus #3260: Go hält kein Metrik-Wissen).

## Ist

Die Ratsche führt 9 Go-Funde (7 `GO_LISTE`, 2 `GO_VERZWEIGUNG`):

| Stelle | Inhalt |
|---|---|
| `internal/model/trip.go` (3) | Alarm-Namen (Konstanten), `DefaultDeltaThreshold`, `DefaultAlertThreshold` (nur vom eigenen Test benutzt) |
| `internal/store/trip.go` (1) | `legacyAlertLevelKeys`: Umschreiben alter Schlüssel in Bestandsdaten |
| `internal/handler/vergleich_grundauswahl.go` (1) | `vergleichAggregation` |
| `internal/handler/ampel.go` (2) | Sonderfälle `wind_direction`, `thunder` |
| `internal/provider/openmeteo/models.go`, `provider.go` (je 1) | Parameternamen des Wetterdiensts Open-Meteo |

## Soll

Vorbild: `scripts/generate_alert_metric_mapping.py` mit Paritätstest (#2994).

1. **Ein Erzeuger** schreibt aus den Python-Quellen eingecheckte, erzeugte
   Dateien (`*.generated.go` bzw. `*.generated.json` mit `go:embed`):
   Alarm-Namen (aus `AlertMetric`), Standard-Schwellen (Wert aus
   `metric_catalog.default_change_threshold`; Einheit und Schweregrad wertgleich
   zu heute, gepflegt in Python beim Alarm-Vokabular), Alt-Schlüssel (aus
   `_ALT_ALERT_LEVEL_KEYS`), Vergleichs-Aggregation (aus dem
   Vergleichskatalog), die beiden in der Ampel-Prüfung gebrauchten Kennungen.
2. **`DefaultAlertThreshold` wird gelöscht**, samt seinem Test (kein
   Produktcode liest sie).
3. **Open-Meteo:** die Parameternamen werden nicht mehr in Go gepflegt,
   sondern aus der Anfrageliste des Python-Anbieters erzeugt (dort als benannte
   Konstante, Inhalt unverändert). Go lässt wie heute `uv_index` (eigener
   Abruf) und `snowfall_height` (in Go nicht ausgewertet) weg. Angefragt wird
   dieselbe Menge; die Reihenfolge folgt der Python-Liste (nur die letzten
   beiden tauschen, die Antwort ist nach Namen geordnet). Fehlende oder
   unlesbare Werte werden wie heute zu „kein Wert".
4. **Drift-Wächter:** Python-Test vergleicht jede erzeugte Datei mit frisch
   aus der Quelle berechnetem Inhalt.
5. **Ratsche mitsenken:** alle Go-Einträge aus
   `tests/unit/ein_katalog_ausnahmen.json`, Höchststand 128 → 119 mit Vermerk
   `#4021`. Liegt `origin/main` inzwischen tiefer, gilt: dortiger Stand minus 9.

## Scope

- Neu: Erzeuger-Skript, erzeugte Dateien, Paritätstest.
- Geändert: die sechs Go-Dateien aus der Tabelle, betroffene Go-Tests,
  Ausnahmeliste und Höchststand; in `src/` nur Einheit und Schweregrad beim
  Alarm-Vokabular und die benannte Parameterliste beim Open-Meteo-Anbieter.
- Umfang: mehr als 5 Dateien, weil die 9 Funde in 6 Dateien liegen; von Hand
  geschriebener App-Code bleibt voraussichtlich unter 250 Zeilen.
- Keine sichtbare Änderung für Nutzer, keine Änderung an gespeicherten Daten
  oder am Datenformat.
- Nicht dabei: Oberfläche und Umbau des Python-Wetterkerns (eigene Tickets unter
  #3825).

## Test Plan

- RED: Ratsche mit geschrumpfter Ausnahmeliste und Höchststand 119 rot (Ist
  9 Go-Funde); Paritätstest rot, solange Erzeuger und Dateien fehlen.
- Vor dem Umbau: Go-Tests, die heutiges Verhalten festhalten (angefragte
  Open-Meteo-Parameter in Reihenfolge, Auswertung einer Antwort mit fehlendem
  und unlesbarem Wert, Alt-Schlüssel-Umschreibung aller zehn Schlüssel samt
  Vorrang eines vorhandenen neuen Schlüssels und Erhalt fremder Schlüssel,
  Schwellen samt Einheit und Schweregrad, Ampel-Ablehnungen für Windrichtung
  und Gewitter), grün gegen den alten Code; vorhandene Tests
  (`trip_metric_alert_levels_test.go`, `ampel_validierung_test.go`,
  `ampel_gewitter_alarm_ab_test.go`) werden genutzt und Lücken ergänzt.
- GREEN: `go test ./...`, Paritätstest, Ratsche, bestehende Python-Tests zu
  Schwellen (#817) und Vergleichs-Grundauswahl (#3047) grün.
- Gegenprobe: verfälschter Wert in einer erzeugten Datei macht den
  Paritätstest rot; verfälschte Python-Quelle ohne Neuerzeugung ebenso.
- Nachgelagert: auf Staging ein Trip mit Wetterabruf und Alarm-Einstellungen.

## Definition of Done

- AC-1 bis AC-5 durch Tests belegt, AC-6 nach Deploy per `workflow.py nachweis`.
- Alle 6 CI-Checks grün; Issue #4021 mit Beleg kommentiert und geschlossen,
  Stand in #3825 vermerkt.

## Acceptance Criteria

- **AC-1:** Given der Go-Code nach dem Umbau, When der Katalog-Scan über `internal/` und `cmd/` läuft, Then meldet er null Funde, die Ausnahmeliste enthält keinen Go-Eintrag, und die Ratsche ist mit dem um 9 gesenkten Höchststand grün.
- **AC-2:** Given eine geänderte Python-Quelle (Schwelle, Alt-Schlüssel, Aggregation, Alarm-Name oder Wetterdienst-Parameter) ohne neu erzeugte Dateien, When der Paritätstest läuft, Then wird er rot und nennt die abweichende Datei.
- **AC-3:** Given gespeicherte Bestandsdaten mit den zehn alten Alarm-Schlüsseln, When sie nach dem Umbau gelesen werden, Then entstehen dieselben neuen Schlüssel wie heute, ein vorhandener neuer Schlüssel gewinnt und fremde Schlüssel bleiben erhalten.
- **AC-4:** Given ein Wetterabruf bei Open-Meteo, When die Anfrage gebaut und eine Antwort mit fehlenden oder unlesbaren Werten ausgewertet wird, Then sind die angefragte Parametermenge und das Ergebnis identisch zu heute, und die Namen stammen nur noch aus der Python-Liste.
- **AC-5:** Given Alarm-Regeln, Ampel-Einstellungen und ein neuer Orts-Vergleich aus der Standardvorlage, When sie nach dem Umbau gespeichert werden, Then gelten dieselben Standard-Schwellen, Ablehnungen und Aggregationen wie heute.
- **AC-6 (nachgelagert):** Given die Staging-Umgebung nach dem Deploy, When ein Test-Trip Wetter abruft und eine Alarm-Einstellung gespeichert wird, Then liefert die Anwendung Wetterwerte und speichert die Einstellung ohne Fehler.

## Klarstellungen

- Soll 1, Alt-Schlüssel: seit #4096 liegt die Quelle in `metric_catalog.ALARM_ALT_SCHLUESSEL` (`loader._ALT_ALERT_LEVEL_KEYS` verweist darauf). Der Erzeuger liest dort; Verhalten und ACs unverändert.
