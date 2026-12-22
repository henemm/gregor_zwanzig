---
entity_id: feat_3260_s2d_orte_alarm_roh_einfach
type: module
created: 2026-12-01
updated: 2026-12-01
status: draft
version: "1.0"
workflow: feat-3260-s2d-orte-alarm-roh-einfach
supersedes: [feat_1737_alarm_stundenzeilen (AC-5: Orts-Alarm-Stundenwerte immer roh)]
tags: [orts-vergleich, alarm, stundenzeilen, roh-einfach, kanal-paritaet, issue-3260]
---

# Orts-Alarm folgt Roh/Einfach (Issue #3260, Schritt 2, Scheibe D, AC-2.3)

## Approval

- [ ] Approved

Grundlage: PO-Freigabe 2026-11-21 zu Issue #3260 (T3, AC-2.3; Auftrag autark). Die ACs dieser Scheibe sind zur Freigabe vorzulegen.

## Purpose

Der Alarm eines Orts-Vergleichs zeigt seine Stundenwerte heute immer roh, obwohl die Tabelle „Was steht wo“ für Wind oder Böen in der E-Mail- oder Telegram-Spalte „Einfach“ (Ampelpunkt) vorsehen kann; der Trip-Alarm folgt dieser Wahl bereits. Diese Scheibe lässt den Orts-Alarm dem Roh/Einfach-Format der Stelle E-Mail bzw. Telegram folgen, über dieselbe Auflösung wie beim Trip (Orte wie Trip, ADR-0124 Nr. 11, ADR-0127). Es ist die letzte Scheibe von Schritt 2.

## Source

- **File:** `src/services/alert_format_modes.py` (neu, Blattmodul)
- **Identifier:** `_alert_kanal_metriken`, `_alert_format_modes(display_config, surface="trip", ...)`, ggf. `_alert_indicator_keys`
- **Weitere Stellen:** `src/services/alert_channel_texts.py` (`build_deviation_message`), `src/services/notification_service.py` (Re-Import, Docstring)

## Estimated Scope

- **LoC:** Quellcode ca. +90/-70 (überwiegend Verschiebung), netto klein, unter 250; Tests ca. 200
- **Files:** 4 Quelldateien (1 neu, 3 geändert, davon 1 nur Docstring), 2 Testdateien, 2 Doku-Dateien (feat_1737-Spec, ADR-0124)
- **Effort:** medium (Alarmpfad Orte, Verschiebung gemeinsamer Helfer)

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/services/alert_format_modes.py` | CREATE | Blattmodul ohne Import von `notification_service`/`alert_channel_texts`. Die Helfer aus `notification_service.py:655-722` wandern hierher, neuer Parameter `surface` (Default `"trip"` = Trip-Verhalten unverändert). Orte-Zweig: EIN `resolve_channel_lists(dc, "compare", None, enabled_reports=compare_enabled_reports(preset), hourly_enabled=...)`; je Zeile der Stelle `email` bzw. `telegram` (inkl. abgewählter Zeilen über `view.rows`) `mit_zeilen_format(MetricConfig(metric_id), Zeilenformat)` -> `get_metric(..).col_key` -> `_effective_format_mode`; unbekannte ID -> roh plus Log-Warnung. `indicator_keys=None` für Orte (`format_cell` setzt den Punkt bei Modus ungleich roh selbst). |
| `src/services/notification_service.py` | MODIFY | Helfer entfernt, Re-Import aus dem neuen Modul (Aufrufer `send_deviation_alert`, `validator_render_service.py:297-319` und Tests bleiben kompatibel). Docstring „IMMER roh“ in `send_multi_location_deviation_alert` korrigiert. `_alert_indicator_keys` darf hier bleiben, falls die Ratsche `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` sonst die Fundstelle verschiebt. |
| `src/services/alert_channel_texts.py` | MODIFY | `build_deviation_message` reicht `format_modes` aus `_alert_format_modes(preset.display_config, "compare", ...)` an `to_multi_point_alert_message`; `preset=None` oder ohne `display_config` -> `{}` (roh). |
| `src/output/renderers/alert/project.py` | MODIFY (nur Docstring) | Hinweis „roh“ in `to_multi_point_alert_message` anpassen. |
| `tests/tdd/test_3260_s2d_orte_alarm_roh_einfach.py` | CREATE | Neue Tests aller ACs über den echten Versandweg. |
| `tests/tdd/test_alert_hour_rows.py` | MODIFY | Die durch feat_1737 AC-5 begründeten Tests bei `:750` und `:774` (Orts-Alarm roh, keine Umschaltung) werden auf das neue Verhalten umgeschrieben. |
| `docs/specs/modules/feat_1737_alarm_stundenzeilen.md` | MODIFY | AC-5 als „Überholt durch #3260 S2d“ markieren, Changelog-Zeile. |
| `docs/adr/0124-was-steht-wo-eine-tabelle.md` | MODIFY | Nachtrag zu Nr. 11: „Roh/Einfach der Alarm-Mail folgt der Stelle E-Mail bzw. Telegram“ gilt für Trip UND Orte (bisher „wie bisher“ mehrdeutig). |

Nicht betroffen: Go-API, Frontend, Gate-Config, Datenschema, Renderer-Logik in `alert/hours.py` und `alert/render.py` (Parameter existieren bereits), SMS-/Premium-SMS-Renderer.

AC-2.4 (E-Mail-Schalter beim Orte-Anlegen) ist bereits durch #3333 erledigt (`compareEditorSave.ts` sendet `send_email`); kein Bau, nur in #3256 abzuhaken.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `src/services/channel_list_resolver.py` (`resolve_channel_lists`) | Modul | Zeilen je Stelle und Kanal, Fläche `"compare"` |
| `src/services/report_config_resolver.py` (`compare_enabled_reports`) | Modul | aktivierte Berichte des Presets |
| `src/services/placements.py` (`placements_aus_grundauswahl`, `heutige_form`) | Modul | Ohne gespeicherte Tabelle gilt Orte = roh |
| `mit_zeilen_format`, `_effective_format_mode`, `get_metric` (`col_key`) | Funktionen | Zeilenformat zu Modus je Spaltenschlüssel |
| `src/output/renderers/alert/project.py` (`to_multi_point_alert_message`) | Modul | nimmt `format_modes` schon an, legt sie in `AlertMessage` ab |
| `src/output/renderers/alert/hours.py` (`format_cell`), `render.py` | Modul | Darstellung der Stundenzellen, Telegram-Blasen je Ort (`_group_bubble`) |
| `src/services/compare_alert.py` | Modul | Aufrufer des Orts-Alarms, Vorschau- und Test-Alarm-Pfad |
| `docs/adr/0124-was-steht-wo-eine-tabelle.md` (Nr. 11), `0127-ein-katalog-eine-verarbeitung.md`, `0095-kanal-paritaet-jeder-kanal-jede-frage.md` | ADR | Alarm-Format folgt der Stelle, eine Verarbeitung, Kanal-Parität |
| `feat_1737_alarm_stundenzeilen`, `feat_3260_s2c_uv_alarm_orte` | Spec | überholte AC-5 bzw. Vorgänger |

Kanäle: E-Mail (HTML-Alarm, Stelle `email`) und Telegram (Blasen je Ort, Stelle `telegram`) folgen ihrer jeweiligen Spalte unabhängig voneinander; SMS und Premium-SMS tragen keine Stundenzeilen und bleiben unverändert. Kein Transport ändert sich.

## Implementation Details

Ursache: `build_deviation_message` ruft `to_multi_point_alert_message` ohne `format_modes`; `mode_for` liefert bei fehlendem Eintrag `"raw"`. Der Trip-Pfad übergibt die Modi, sie werden aber über eine fest auf `"trip"` verdrahtete Auflösung berechnet, die ein Modell mit `dc.metrics` voraussetzt (Orte-`display_config` ist ein dict).

Lösung (Variante B): Die Helfer werden flächenneutral in ein Blattmodul verschoben (kein Zirkular-Import `alert_channel_texts` -> `notification_service`; Varianten A „Import aus notification_service“ und C „eigene Orte-Funktion“ sind verworfen wegen Schichtumkehr bzw. doppelter Zeile-zu-Modus-Logik, ADR-0127). Die Stelle bestimmt das Format: E-Mail-Alarm aus Stelle `email`, Telegram-Blasen aus Stelle `telegram`, nicht aus der Stelle `hourly`. Es gibt keine morning/evening-Schleife (`report_type=None`, wie `resolve_compare_render_options`). Der Punkt entsteht in `format_cell`, daher ist für Orte keine Liste `indicator_keys` und keine neue Metrik-Liste nötig (Ratsche wächst nicht). Fehlt die gespeicherte Tabelle, ergibt `placements_aus_grundauswahl` die heutige Form (roh), die Ausgabe bleibt bytegleich. Vorschau, Test-Alarm und Versand nutzen denselben Baustein (#2986) und folgen automatisch mit. Die Formate stammen ausschließlich aus dem Preset des jeweiligen Nutzers (Mandantentrennung).

Überholt: feat_1737 AC-5 („roh, keine Roh/Einfach-Umschaltung; PO-Entscheid 2026-10-21“) und der Docstring-Hinweis „IMMER roh“.

## Expected Behavior

- **Input:** Orts-Vergleich mit gespeicherter Tabelle, in der z. B. Wind/Böen in der E-Mail-Spalte „Einfach“ und in der Telegram-Spalte „Roh“ stehen; ein Wind-Alarm löst aus.
- **Output:** HTML-Alarm-Mail: Stundenzeilen mit Ampelpunkt; Telegram-Blasen je Ort: Zahl. Mit „Roh“ in der E-Mail-Spalte die Zahl.
- **Side effects:** Keine Änderung an gespeicherten Daten oder Schema; kein neuer Nutzertext; keine neue Berechtigung.

## Test Plan

### Automated Tests (TDD RED)

Neue Datei `tests/tdd/test_3260_s2d_orte_alarm_roh_einfach.py` über den realen Versandweg (`CompareAlertService`-Lauf bzw. `send_multi_location_deviation_alert` mit Preset samt `placements`; DI-Nähte `weather_source=`/`mail_sink=` und lokale Kanal-Server wie in `tests/tdd/test_feat_3260_s2c_uv_alarm_orte.py`). Kein Mock-Theater, kein Dateiinhalt-Check.

- [ ] GIVEN Wind/Böen Einfach in der E-Mail-Spalte WHEN Wind-Alarm als HTML-Mail THEN Stundenzeilen mit Ampelpunkt; GIVEN Roh THEN die Zahl.
- [ ] GIVEN E-Mail Einfach und Telegram Roh (und umgekehrt) WHEN Alarm in beiden Kanälen THEN jede Telegram-Blase je Ort folgt der Telegram-Spalte, die Mail der E-Mail-Spalte.
- [ ] GIVEN Preset ohne gespeicherte Tabelle WHEN Alarm THEN Mail und Telegram bytegleich zur Ausgabe vor der Änderung (festgehaltene Referenz).
- [ ] GIVEN Nutzer A (Einfach) und Nutzer B (Roh), gleiche Preset-Kennung möglich WHEN beide alarmieren THEN A nur Punkt, B nur Zahl.
- [ ] GIVEN dasselbe Preset WHEN Alarm-Vorschau, Test-Alarm und realer Versand THEN gleiche Stundenzellen.
- [ ] GIVEN Trip mit Einfach/Roh WHEN Trip-Alarm THEN unverändert (bestehende Trip-Tests grün, `_alert_format_modes(dc)` ohne `surface` ergibt Trip-Verhalten).
- [ ] GIVEN Orts-Alarm WHEN SMS und Premium-SMS THEN Text unverändert, keine Stundenzeilen.
- [ ] GIVEN unbekannte Metrik-ID in der Zeile WHEN Alarm THEN roh und kein Absturz.

Angepasst: `tests/tdd/test_alert_hour_rows.py` (AC-5-Tests :750, :774). Regression grün: `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` (HOECHSTSTAND unverändert), Trip-Alarm-Tests zu #1737/#3122 (`grep -rln "format_modes" tests/`), `tests/tdd/test_feat_3260_s2c_uv_alarm_orte.py`.

## Acceptance Criteria

- **AC-1:** Given ein Orts-Vergleich mit Wind und Böen auf „Einfach“ in der E-Mail-Spalte / When ein Wind-Alarm als HTML-Mail erzeugt wird / Then zeigen die Stundenzeilen der Alarm-Mail je Ort den Ampelpunkt wie das Briefing, und steht Wind auf „Roh“, steht dort die Zahl.
  - Test: Echter Alarm-Lauf eines Orts-Vergleichs mit gespeicherter Tabelle; die zugestellte HTML-Mail wird je Einstellung auf Punkt bzw. Zahl in den Stundenzeilen geprüft.

- **AC-2:** Given ein Orts-Vergleich, dessen E-Mail-Spalte und Telegram-Spalte für Wind verschiedene Formate haben / When der Alarm per E-Mail und Telegram zugestellt wird / Then zeigen die Telegram-Blasen je Ort das Format der Telegram-Spalte und die Mail das Format der E-Mail-Spalte, unabhängig voneinander.
  - Test: Lauf mit E-Mail Einfach und Telegram Roh sowie umgekehrt; Telegram-Nachricht und Mail beider Läufe vergleichen.

- **AC-3:** Given ein Orts-Vergleich ohne gespeicherte Tabelle (Platzierungen) / When ein Alarm mit Stundenzeilen erzeugt wird / Then ist die Ausgabe in Mail und Telegram byte-identisch zur heutigen Ausgabe, alle Stundenwerte bleiben roh.
  - Test: Lauf mit Preset ohne `placements`; Ausgabe gegen die vor der Änderung festgehaltene Referenz vergleichen.

- **AC-4:** Given zwei verschiedene Nutzer A und B mit je einem Orts-Vergleich, A mit Wind auf „Einfach“ und B mit Wind auf „Roh“ / When bei beiden ein Wind-Alarm ausgelöst wird / Then zeigt der Alarm von A nur den Punkt und der von B nur die Zahl, kein Nutzer bekommt das Format des anderen (Mandantentrennung).
  - Test: Zwei Nutzerverzeichnisse mit eigenen Presets und Kanal-Zielen; beide Alarme zustellen und je Nutzer das Format prüfen.

- **AC-5:** Given ein Orts-Vergleich mit Wind auf „Einfach“ / When der Nutzer die Alarm-Vorschau oder den Test-Alarm auslöst und danach der echte Alarm versendet wird / Then zeigen alle drei dieselben Stundenzellen, weil sie denselben Baustein nutzen.
  - Test: Vorschau-Endpunkt, Test-Alarm und echter Versand mit demselben Preset und denselben Wetterdaten; die Stundenzellen vergleichen.

- **AC-6:** Given ein Trip mit Wind auf „Einfach“ in der E-Mail und „Roh“ in Telegram / When ein Trip-Alarm erzeugt wird / Then ist das Ergebnis unverändert gegenüber vorher (Regression, Trip-Verhalten bleibt Standard der verschobenen Helfer).
  - Test: Bestehende Trip-Alarm-Tests (#1737/#3122) laufen unverändert grün; ein Trip-Alarm-Lauf liefert dieselbe Mail und Telegram-Nachricht wie zuvor.

- **AC-7:** Given ein Orts-Vergleich mit Wind auf „Einfach“ / When der Alarm als SMS und Premium-SMS erzeugt wird / Then bleibt der Text unverändert, es erscheinen keine Stundenzeilen und kein Ampelpunkt, und er ist höchstens 140 Zeichen lang (Alarm-SMS-Grenze).
  - Test: SMS- und Premium-SMS-Ausgabe desselben Alarms mit Einfach und mit Roh vergleichen; beide bytegleich.

## Definition of Done

- Neue Tests (AC-1 bis AC-7) rot vor, grün nach der Änderung; umgeschriebene AC-5-Tests und Regressionstests grün; Ratsche ohne Erhöhung des Höchststands.
- Nachweis auf Staging per `/e2e-verify` (Orts-Alarm läuft weiterhin, Format folgt Tabelle).
- Doku: feat_1737 AC-5 überholt markiert, ADR-0124 Nr. 11 Nachtrag, AC-2.4 in #3256 abgehakt.

## Known Limitations

- `_AMPEL_CAPABLE_METRIC_IDS` bleibt für den Trip-Pfad bestehen (Metrik-Menge außerhalb des Katalogs, Thema P1/P2); der Orte-Pfad nutzt sie nicht.
- Kanal-Validator `kanal_validator.py` (#3574) deckt Orts-Briefings, nicht die Alarm-Stundenzeilen; kein Validator-Umbau.
- Kein Schema- oder Datenbestand betroffen (kein Backup-Hook, keine Migration).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** kein neues ADR; Nachtrag zu ADR-0124 Nr. 11 (Roh/Einfach der Alarm-Mail folgt der Stelle E-Mail bzw. Telegram, für Trip und Orte)
- **Rationale:** Setzt ADR-0124, ADR-0127 und ADR-0095 um. Die Abweichung von feat_1737 AC-5 wird dort als überholt vermerkt, nicht still geändert.

## Changelog

- 2026-12-01: Initial spec created (Scheibe S2d: Orts-Alarm folgt Roh/Einfach, AC-2.3)
