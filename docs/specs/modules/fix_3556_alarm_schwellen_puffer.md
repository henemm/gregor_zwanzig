---
entity_id: fix_3556_alarm_schwellen_puffer
type: bugfix
created: 2026-11-29
updated: 2026-11-29
status: draft
version: "1.0"
workflow: fix-3556-alarm-schwellen-puffer
tags: [alarm, ampel, hysterese, sms, stundenzeilen, "#3556"]
---

# Alarm-Puffer an der Ampel-Schwelle (Hysterese), Rundungsnetz, SMS-Token und Stundenzeilen-Überschrift

## Approval

- [ ] Approved

## Purpose

Der Ampel-Stufenwechsel-Alarm (#2793) pendelt an der Farbschwelle: Prod 29.11.2026, Orts-Vergleich Handorf, Niederschlag 4,0 → 5,0 („gestiegen“) → 4,95 („Entwarnung“), angezeigt als „5,0 mm → 5,0 mm“. Diese Spec führt einen festen Puffer je Metrik ein (Hysterese, PO-Entscheidung E1 vom 2026-11-29), ein Rundungs-Sicherheitsnetz im Kern, eine Dezimalstelle im SMS-Token und eine beschriftete Stundenzeile mit deutschem Zahlenformat im Alarm.

## Source

- **File:** `src/services/ampel_alarm.py`
- **Identifier:** `AmpelFeld`, `_ereignis` (Hysterese und Rundungsnetz); `src/output/renderers/alert/render.py` `_sms_token`, `_hour_lines`, `_hours_html`; `src/output/renderers/alert/hours.py` `format_cell`

> **Schicht-Hinweis:** Alle Änderungen liegen im Python-Core (`src/services/`, `src/output/renderers/alert/`, `src/i18n/`). Keine Go-/Frontend-Änderung. Puffer liegen bewusst im Kern (`AmpelFeld.puffer`), NICHT in `_PRESET_TABLE` (Frontend-Parität, keine Nutzereinstellung).
>
> **Querschnitt:** Trip- und Orts-Vergleich-Alarm teilen `DeviationAlertEngine` → `ampel_changes` (ADR-0021), also eine Stelle, kein Pendant-Problem. Alle vier Kanäle (E-Mail, Telegram, SMS, Premium-SMS) sind betroffen und bekommen denselben Inhalt (ADR-0095). Mandantentrennung: keine neuen Nutzerdaten, kein neuer Endpoint, daher kein Zwei-Nutzer-Test nötig.

## Estimated Scope

- **LoC:** ~270 inkl. Tests
- **Files:** 13 bis 15 (davon 6 bis 8 Quellcode, Rest Tests, Doku, ADR, Katalog)
- **Effort:** medium (Verhaltensrisiko hoch: Alarme kommen bewusst später)
- **Scheiben-Schnitt bei LoC-Überschreitung:** Scheibe 1 = Kern (Hysterese, Klammer, Rundungsnetz, ADR-/Spec-Nachträge). Scheibe 2 = Anzeige (SMS-Token, Stundenzeilen-Überschrift und DE-Komma, Format-Verträge).

## Scope

- **In Scope:** fester Puffer je Metrik an der Ampel-Schwelle in beiden Richtungen (Kern, Trip- und Orts-Vergleich-Alarm gemeinsam), Rundungsnetz „gleich gerundet ⇒ kein Ereignis“ für alle vier Kanäle, SMS-/Premium-SMS-/Telegram-Kurzform-Token nach `get_decimals`, Überschrift und DE-Komma der Alarm-Stundenzeilen, Nachträge in ADR-0106, `feat_2793`, `feat_1737` und den Formatverträgen.
- **Out of Scope:** Puffer je Trip einstellbar; D4-Metriken (Nullgrad, Beginn-Verschiebung); Zahlformat der Briefing-Mail; Fallback `hours._affected_range` (Folgeticket); Frontend und Go-API.

## Definition of Done

- AC-1 bis AC-13 sind als Kern-/Renderer-Tests grün (deterministisch, ohne Mock-Theater), die bestehenden Tests zu #2793 und #1737 bleiben grün.
- AC-14 ist in `/e2e-verify` gegen Staging über den echten Zustellweg bestanden.
- ADR-0106-Nachtrag „D5 Puffer“, Spec-Nachträge und Formatverträge sind geschrieben; ADR-Index konsistent.
- Folgeticket für den Fallback der Stundenzeilen ist angelegt und eingeordnet.
- Produktion ausgeliefert, Selbsttest Exit 0.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `services.ampel_alarm` (`_farbe`, `_art`, `_bezug`) | module | Rangbestimmung und Bezugswert; `_art` und Sprung-Logik bleiben unverändert |
| `app.metric_catalog.get_decimals` | function | Rundung je Metrik für Netz und SMS-Token |
| `services.deviation_alert_engine` | module | Ruft `ampel_changes` zweimal (mit State und mit `{}` für den Unterdrückungsgrund) |
| `output.renderers.alert.render` / `hours` | module | Token, Stundenzeilen, Überschrift |
| `i18n/messages/{de,en}/alarm.json` | catalog | Neuer Schlüssel `alarm.abweichung.stunden_kopf` |
| ADR-0106, ADR-0095, ADR-0104, ADR-0011, ADR-0021 | ADR | Ampel-Bewertung, Kanal-Parität, Zweisprachigkeit, Renderer, Engine |

## Implementation Details

**1. Puffer je Metrik (`AmpelFeld.puffer`, feste Werte, E1):** Niederschlag 0,5 mm · Wind 3 km/h · Böen 3 km/h · Tmax 1 °C · Tmin 1 °C · Neuschnee 1 cm · Sicht 100 m · UV 1 · Gewitter kein Puffer (0, diskrete Stufen). `feld.sprung` wird nicht als Puffer missbraucht (Sicht/UV/Gewitter haben `sprung` None bzw. 0).

**2. Hysterese in `_ereignis`, nicht in `_art`/`_farbe`:** Der Rang des Neuwerts wird relativ zum Bezugsrang bestimmt (Bezug = `last_reported_value`, sonst Anker). Ein höherer Rang r gilt erst ab `schwelle_r + puffer`; der bisherige Rang bleibt, bis der Wert unter `schwelle_r − puffer` fällt. Metriken mit „niedriger = schlimmer“ (Tmin, Sicht) sind gespiegelt. Beim Rückgang über mehrere Stufen gilt der Puffer jeder Zwischenstufe: der neue Rang ist die höchste Stufe zwischen Bezugsrang und Rohrang, deren `Schwelle − Puffer` (oben) bzw. `Schwelle + Puffer` (unten) der Wert noch erreicht; daher kann eine Entwarnung von orange auf gelb statt grün enden, solange der Wert im Gelb-Puffer liegt. Wirkt symmetrisch auf Verschärfung und Entwarnung. `old_value`/`new_value` bleiben Rohwerte; `delta`, `threshold`, `direction` unverändert; `stufe_von`/`stufe_bis` und Schwere kommen aus den Hysterese-Rängen. Der Unterdrückungsgrund-Lauf mit `{}` ruft dieselbe `_ereignis` und erbt den Puffer.

**3. Klammer:** Der wirksame Puffer ist höchstens 50 % des Abstands zur Nachbarschwelle der jeweiligen Metrik, damit sich Puffer benachbarter Stufen nie überlappen.

**4. Rundungsnetz im Kern:** Sind Von- und Bis-Wert einer Verschärfung/Entwarnung nach `get_decimals` gleich gerundet, entsteht kein Ereignis. Das gilt einheitlich für alle vier Kanäle, nicht je Renderer.

**5. SMS-Token (`_sms_token`):** Rundung nach `get_decimals` statt `int(round())`, Niederschlag also „4.6->5.4“. Metriken mit 0 Dezimalen bleiben byte-gleich. Protokoll-Token bleiben Punkt-Dezimal (nicht übersetzen, ADR-0104). Wirkt auf SMS, Premium-SMS und Telegram-Kurzform. Zeichenbudget (Alarm 140, Premium 153) wird mit dem längsten Mehr-Orte-Token geprüft.

**6. Stundenzeilen im Alarm:** Neue Überschrift über Schlüssel `alarm.abweichung.stunden_kopf` (de „Stunden (vorher → jetzt)“, en „Hours (before → now)“) als erste Zeile in Text/Telegram und als `<tr><td colspan=2>` in HTML. `hours.format_cell` setzt das Dezimalkomma nur bei `lang == "de"` und nur für reine Zahlen; `fmt_val`/`format_value` und damit die Briefing-Mail bleiben unverändert.

**7. Dokumentations-Nachträge (gehören zur Lieferung):**
- `feat_2793_s2_alarm_stufenwechsel.md`: Nachtrag zu D2 (Hysterese, Verweis auf diese Spec).
- `feat_1737_alarm_stundenzeilen.md`: Nachtrag zu AC-12 (Überschrift und Komma sind Beschriftung bzw. Zahlenformat, keine Empfehlung), Verweis auf diese Spec.
- `docs/reference/sms_format.md` §3.4h, bei Bedarf `telegram_format.md` und `premium_sms_format.md`: Niederschlag-Token mit einer Dezimalstelle.

## Expected Behavior

- **Input:** Ampel-Werte (Anker/Bezug und frischer Wert) je Feld und Abschnitt.
- **Output:** Verschärfung/Entwarnung nur bei sichtbarer Bewegung über Schwelle ± Puffer; nie ein Alarm mit gleich gerundeten Von-/Bis-Werten; SMS-Token mit Dezimalstelle bei Niederschlag; beschriftete Stundenzeilen mit Komma in DE.
- **Side effects:** Alarme kommen bewusst später (Niederschlag orange erst ab 5,5 mm, Entwarnung erst unter 4,5 mm). Keine Datenmigration.

## Acceptance Criteria

- **AC-1:** Given Vorlage allgemein, „Alarm ab orange“, Niederschlag-Schwellen 1/5/10 mm, Anker 4,0 mm / When die Tagessumme nacheinander 5,0 → 4,95 → 5,0 → 4,95 mm beträgt / Then entsteht bei keinem dieser Werte ein Alarm (weder „gestiegen“ noch „Entwarnung“).
  - Test: Kern-Test mit `ampel_changes`/`_ereignis` und echter aufgelöster Ampel, Handorf-Folge 4,0→5,0→4,95→5,0→4,95 ergibt eine leere Ereignisliste.

- **AC-2:** Given dieselbe Konfiguration und Bezug 4,0 mm / When der Wert 5,5 mm erreicht / Then entsteht genau eine Verschärfung auf orange, und danach löst 4,6 mm keine Entwarnung aus, erst 4,4 mm (unter 4,5) löst die Entwarnung orange → gelb aus.
  - Test: Kern-Test mit Bezugsfortschreibung über `last_reported_value`; prüft Art, `stufe_von`/`stufe_bis` und rohe `old_value`/`new_value`.

- **AC-3:** Given Tmin-Schwellen 0/−5/−15 °C (unten-Richtung, „niedriger = schlimmer“), „Alarm ab orange“, Bezug −4,0 °C / When der Wert −5,0 °C und danach −6,0 °C erreicht / Then bleibt −5,0 °C ohne Alarm, bei −6,0 °C kommt die Verschärfung, und erst bei Werten wärmer als −4,0 °C die Entwarnung.
  - Test: Kern-Test gespiegelte Hysterese für `temp_min_c`.

- **AC-4:** Given ein Gewitter-Feld mit diskreten Stufen / When die Stufe wechselt / Then entsteht der Alarm wie bisher sofort, ohne Puffer, und bei unveränderter Stufe kein Alarm.
  - Test: Kern-Test, Gewitter-Stufenwechsel byte-gleich zum Verhalten vor der Änderung.

- **AC-5:** Given Metriken mit Sprung-Schwelle (z. B. Niederschlag 4 → 15 mm bei gleichem Rang oder Rangsprung) / When der Sprung die Sprung-Schwelle erreicht / Then kommt weiterhin der Sprung-Alarm bzw. die Verschärfung, die Sprung-Logik und `_art` bleiben unverändert, und ein Wert weit über Schwelle plus Puffer (4,0 → 9,9 mm) wird nicht verschluckt.
  - Test: Kern-Test Sprung und großer Anstieg für alle numerischen Felder mit Puffer-Tabelle (Wind 3, Böen 3, Tmax 1, Neuschnee 1, Sicht 100, UV 1).

- **AC-6:** Given eine Metrik mit sehr eng benachbarten Schwellen / When der feste Puffer mehr als 50 % des Abstands zur Nachbarschwelle betragen würde / Then wird der Puffer auf 50 % dieses Abstands begrenzt und zwei Stufen können nie gleichzeitig „gelten“.
  - Test: Kern-Test mit konstruierter Ampel (enge Schwellen), Rang bleibt eindeutig.

- **AC-7:** Given ein Alarm, der wegen Puffer nicht ausgelöst wird, und ein Lauf zur Ermittlung des Unterdrückungsgrunds mit leerem State / When die Engine beide Läufe ausführt / Then meldet der Unterdrückungs-Lauf keinen falschen Grund und führt zu keinem zusätzlichen Alarm.
  - Test: Engine-Test mit `DeviationAlertEngine` und Handorf-Folge, kein Mock des Kerns.

- **AC-8:** Given eine Verschärfung oder Entwarnung, deren Von- und Bis-Wert nach `get_decimals` der Metrik gleich gerundet sind / When der Kern das Ereignis bildet / Then entsteht kein Ereignis, und kein Kanal (E-Mail, Telegram, SMS, Premium-SMS) sendet eine Meldung „5,0 → 5,0“.
  - Test: Kern-Test mit Werten, die den Puffer erfüllen, aber gleich runden (konstruierte Ampel mit kleiner Schwellenlücke); zusätzlich Kanal-Test, dass keine Nachricht entsteht.

- **AC-9:** Given Niederschlag, Verschärfung von 4,6 auf 5,4 mm / When die SMS, die Premium-SMS und die Telegram-Kurzform gerendert werden / Then zeigen alle den Token mit einer Dezimalstelle „4.6->5.4“ (Punkt-Dezimal, auch in der englischen und deutschen Sprache).
  - Test: Renderer-Test je Kanal mit echtem Renderer, Sprache de und en.

- **AC-10:** Given Metriken mit 0 Dezimalen (Wind, Böen, Temperatur, Neuschnee) / When ihr SMS-Token gerendert wird / Then ist der Token byte-gleich zum bisherigen Ergebnis.
  - Test: Regressionstest mit festen erwarteten Zeichenfolgen je Metrik.

- **AC-11:** Given ein Orts-Vergleich-Alarm mit längstem Mehr-Orte-Token und Niederschlag mit Dezimalstelle / When SMS (Budget 140) und Premium-SMS (Budget 153) gebaut werden / Then überschreitet keine Nachricht ihr Zeichenbudget.
  - Test: Budget-Test mit dem längsten Mehr-Orte-Fall über den echten Renderer.

- **AC-12:** Given ein Alarm mit Stundenzeilen auf Deutsch / When er als Text, Telegram und HTML gerendert wird / Then steht über den Stundenzeilen die Überschrift „Stunden (vorher → jetzt)“ und die Zahlen haben ein Dezimalkomma (z. B. „19:00 1,6 → 0,4“); auf Englisch steht „Hours (before → now)“ mit Dezimalpunkt.
  - Test: Renderer-Test Text/Telegram/HTML, de und en, Katalogschlüssel `alarm.abweichung.stunden_kopf` aus dem Katalog.

- **AC-13:** Given eine Briefing-Mail (Trip oder Orts-Vergleich) mit Stundenwerten / When sie nach der Änderung gerendert wird / Then ist sie byte-gleich zum Stand vor der Änderung (Dezimalpunkt bleibt, keine Überschrift).
  - Test: Regressionstest Briefing-Renderer gegen festen Ausgangsstand.

- **AC-14:** Given ein echter Staging-Alarm mit Niederschlag im Pendelbereich / When der Wert 4,0 → 5,0 → 4,95 durchläuft und zugestellt wird / Then kommt im Stalwart-Test-Postfach und im SMS-/Telegram-Kanal keine Meldung „5,0 → 5,0“, und bei echter Verschärfung steht der Token mit Dezimalstelle.
  - Test: Live-E2E in `/e2e-verify` gegen Staging über den echten Zustellweg (kein Mock).

## Known Limitations

- Puffer sind systemweit fest und nicht je Trip einstellbar (wie die Sprung-Schwellen).
- Alarme kommen bewusst später; das ist die gewünschte Wirkung von E1.
- D4-Metriken (Nullgrad, Beginn-Verschiebung) bleiben auf der alten Δ-Logik.
- **Out of Scope / Folgeticket:** Fallback `hours._affected_range` (alle Stunden mit n≠o) kann Stunden zeigen, die den Alarm nicht begründen. Wird als eigenes Issue angelegt.

## Test Plan

### Automated Tests (TDD RED, Kern deterministisch, kein Mock-Theater)
- [ ] GIVEN Handorf-Folge WHEN `ampel_changes` THEN keine Ereignisse (AC-1, rot aus Nutzersicht vor Fix)
- [ ] GIVEN 4,0 → 5,5 → 4,6 → 4,4 THEN Verschärfung, nichts, Entwarnung (AC-2)
- [ ] GIVEN Tmin gespiegelt, Gewitter, Sprung, Klammer THEN AC-3 bis AC-6
- [ ] GIVEN Engine-Doppellauf THEN AC-7
- [ ] GIVEN gleich gerundete Werte THEN kein Ereignis in keinem Kanal (AC-8)
- [ ] GIVEN SMS/Premium/Telegram-Token, Budget THEN AC-9 bis AC-11
- [ ] GIVEN Stundenzeilen de/en und Briefing-Regression THEN AC-12, AC-13
- [ ] Live-E2E gegen Staging in `/e2e-verify` (AC-14)

Dateien: `tests/tdd/test_alarm_folgt_ampel_stufenwechsel.py` (MODIFY), `tests/tdd/test_alert_hour_rows.py` (MODIFY), `tests/tdd/test_fix_3556_alarm_schwellen_puffer.py` (CREATE). Bestehende Tests mit fixem „knapp über der Schwelle“-Wert werden auf Schwelle plus Puffer angepasst, nicht aufgeweicht.

## Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/services/ampel_alarm.py` | MODIFY | `AmpelFeld.puffer`, Hysterese in `_ereignis`, Klammer, Rundungsnetz |
| `src/output/renderers/alert/render.py` | MODIFY | `_sms_token` nach `get_decimals`; Überschrift in `_hour_lines`/`_hours_html` |
| `src/output/renderers/alert/hours.py` | MODIFY | `format_cell` DE-Komma nur bei `lang == "de"` |
| `src/i18n/messages/de/alarm.json`, `src/i18n/messages/en/alarm.json` | MODIFY | Schlüssel `alarm.abweichung.stunden_kopf` |
| `docs/specs/modules/feat_2793_s2_alarm_stufenwechsel.md` | MODIFY | Nachtrag D2 Hysterese |
| `docs/specs/modules/feat_1737_alarm_stundenzeilen.md` | MODIFY | Nachtrag AC-12 Überschrift/Komma |
| `docs/reference/sms_format.md` (§3.4h), ggf. `telegram_format.md`, `premium_sms_format.md` | MODIFY | Niederschlag-Token mit Dezimalstelle |
| `docs/adr/0106-profil-ampel-einzige-bewertung.md`, `docs/adr/README.md` | MODIFY | Nachtrag „D5 Puffer“, Index-Zeile |
| `tests/tdd/test_fix_3556_alarm_schwellen_puffer.py` | CREATE | Neue Tests |
| `tests/tdd/test_alarm_folgt_ampel_stufenwechsel.py`, `tests/tdd/test_alert_hour_rows.py` | MODIFY | Anpassung/Ergänzung |

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** ADR-0106, Nachtrag „D5 Puffer (Hysterese)“, kein neues ADR.
- **Rationale:** Nach `docs/adr/README.md` braucht eine Abweichung von einer Entscheidung ein neues ADR („Abgelöst durch“). Hier wird nichts abgelöst: ADR-0106 D2 legt „Auslösung über Stufenwechsel“ fest und regelt das Pendeln an der Schwelle nicht (der Pendelschutz des früheren Grenzwert-Alarms ADR-0040 wurde nicht übernommen). Der Puffer ergänzt D2, ohne sie zu ändern, daher ein Nachtrag mit PO-Entscheidung E1 (2026-11-29), Pufferwerten und Klammer 50 %. Der Index in `docs/adr/README.md` wird mit `tests/test_adr_index_drift.py` konsistent gehalten.

## Changelog

- 2026-11-29: Initial spec created (Issue #3556, PO-Entscheidung E1)
