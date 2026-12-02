---
entity_id: fix_2851_dauerregen_ein_alarm
type: bugfix
created: 2026-11-30
updated: 2026-11-30
status: draft
version: "1.0"
workflow: fix-2851-dauerregen-anker
tags: [alarm, radar, nowcast, entdopplung, issue-2851]
---

# Dauerregen > 3 h: genau ein Radar-Alarm über die ganze Dauer (#2851)

## Approval

- [ ] Approved

## Purpose

Bei ununterbrochenem Regen, der länger als 3 Stunden dauert, kommt heute ein zweiter Radar-Alarm für dasselbe andauernde Ereignis (gemessen in #2009, Wächter 3: Läufe alle 5 Min, Alarme 10:03 und 13:08). Die Spec schreibt den Anker des Ereignisses bei jedem unterdrückten Regenlauf fort, damit ein Ereignis, das ohne Lücke andauert, genau einmal gemeldet wird, in Trip und Ortsvergleich gleichermaßen.

## Source

- **File:** `src/services/alert_gate.py`
- **Identifier:** `_times_overlap`, `_find_matching_entry`, `GateResult`, neue Funktion `touch_event_identity`

> **Schicht:** ausschließlich Python-Core (`src/services/`). Kein Frontend, keine Go-API, Takt (`3-58/5 * * * *`) unverändert.

> **Querschnitt:**
> - **Trip/Ortsvergleich:** EIN geteilter Baustein in `alert_gate.py` (ADR-0021); beide Radar-Aufrufer rufen ihn symmetrisch auf. Keine Compare-eigene Variante.
> - **Mandantentrennung:** Das Fortschreiben schreibt in den nutzereigenen Alarm-Zustand (`user_id` aus dem Aufrufkontext, nie `"default"`). Wächter laufen mit zwei verschiedenen Nutzern (AC-7).
> - **Kanäle:** Das Gate wirkt vor der Kanal-Aufteilung. E-Mail, Telegram, SMS und Premium-SMS erhalten damit gleichermaßen genau einen Alarm (ADR-0095). Keine Format- oder Textänderung.

## Estimated Scope

- **LoC:** ca. +70 Produktivcode, Tests ca. +200
- **Files:** 3 Produktiv-, 2 Testdateien
- **Effort:** medium (kritischer Alarmpfad; Fehlerrichtung „Alarm bleibt aus" durch Eskalations-Tests abgesichert)

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `src/services/alert_gate.py` | module | Identitäts-Gate, Register-Schreibzugriff, hier sitzt die Änderung |
| `src/services/trip_alert.py` (`check_radar_alerts`) | module | Trip-Radarpfad, ruft Touch im Unterdrückungszweig |
| `src/services/compare_radar_alert.py` | module | Ortsvergleich-Radarpfad, Touch je Ort |
| `src/services/alert_state.py` (`AlertStateService`) | module | Speicher, Read-Modify-Write |
| `src/services/compare_official_alert.py`, amtliche/Abweichungs-Pfade in `trip_alert.py` | module | Nutzen dasselbe Register, dürfen nicht verändert werden |
| `fix_2009_laufender_regen_vorlauf` | spec | Anker „jetzt" bei laufendem Regen; dort genannte Variante C als Folgeticket |
| `rework_1467_s4b_entdopplung`, `rework_1917_s4b2_compare_entdopplung` | spec | Gate-Semantik, „reiner Lesevorgang" (AC-3 #1467) |
| `fix_2848_radar_verschaerfung_kennzeichnen` | spec | Mengen-Verschärfung bricht durch, muss erhalten bleiben |
| `AlarmPruefstrecke`, `CompareRadarAlertService`, `frame_source`-DI | test | Echte Läufe ohne Mock |
| ADR-0021, ADR-0095 | adr | Trip/Vergleich geteilt, Kanalparität |

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/services/alert_gate.py` | MODIFY | ~50 LoC: Feld `last_seen_at`, Kandidat liefert `key`, `GateResult.match_key`, `touch_event_identity` |
| `src/services/trip_alert.py` | MODIFY | ~10 LoC: Touch im Unterdrückungszweig bei `REASON_EVENT_DUPLICATE` (ca. `:2845`) |
| `src/services/compare_radar_alert.py` | MODIFY | ~8 LoC: Touch je Ort (ca. `:330`) |
| `tests/tdd/test_2851_dauerregen_ein_alarm.py` | CREATE | RED aus Nutzersicht, gezählte Alarme (Trip + Compare) |
| `tests/tdd/test_2009_laufender_regen_vorlauf_entdopplung.py` | MODIFY | Wächter 3 von „höchstens 2" auf „genau 1" Alarm verschärft |

Zeilennummern sind Orientierung, der Developer verifiziert sie am Code.

### Regression (müssen grün bleiben)

`test_alert_gate.py`, `test_alarm_szenario_ein_ereignis_ein_alarm.py`, `test_alarm_szenario_laufendes_ereignis.py`, `test_radar_verschaerfung_kennzeichnung_mehrlauf.py`, `test_compare_radar_alert_event_identity.py`, `test_compare_alert_event_identity_unberuehrt.py`, `test_compare_official_alert_event_identity.py`, `test_2009_*`.

## Implementation Details

**Ursache:** `_times_overlap` vergleicht Punkt gegen Punkt (`|point_at - entry.point_at| <= 180 Min`). Der Registereintrag wird nur nach erfolgreicher Zustellung geschrieben (F001-Symmetrie). Unterdrückte Läufe schreiben nichts, `entry.point_at` bleibt auf dem ersten Alarm stehen. Nach mehr als 180 Min greift kein Match mehr, der zweite volle Alarm folgt.

**Lösung (Variante C):**

- Neues optionales Feld `last_seen_at` im Registereintrag, ausschließlich bei `source == "nowcast"`. Fehlt es oder ist es unparsbar, gilt fail-soft `point_at`.
- `_times_overlap` (Punkt gegen Punkt) vergleicht gegen `max(entry.point_at, entry.last_seen_at)`. Intervall-Fälle (amtlich/Abweichung) bleiben bit-identisch.
- `_find_matching_entry` liefert zusätzlich den Schlüssel `key`, `GateResult` erhält `match_key` (Default `None`, rückwärtskompatibel).
- `check_event_identity_gate` bleibt ein reiner Lesevorgang (#1467 AC-3). Neue Funktion `touch_event_identity(user_id, entity_id, key, now)`: Read-Modify-Write mit Merge, schreibt nur bei existierendem Eintrag mit `source == "nowcast"`, nur vorwärts, fängt Fehler (Log, kein Crash).
- Gespeicherte Felder `point_at` und `reported_at` bleiben unverändert (Nachtragszitat #2018 unberührt). Das berechnete „abgedeckte Ende“ (`_covered_until`, V1-Vergleich) eines Radar-Eintrags rechnet ab dem Anker `max(point_at, last_seen_at)`; ohne `last_seen_at` bit-identisch wie bisher, Intervall-Einträge unverändert. Tech-Lead-Klärung in Phase 6: bliebe V1 auf `point_at`, ließe die V1-Ausnahme jeden Lauf > 180 Min nach dem Erstalarm wieder durch und AC-1/AC-2 wären nicht erfüllbar.
- Aufruf nur im Unterdrückungszweig bei `reason == REASON_EVENT_DUPLICATE`, in eigenem try-Block vor dem Protokolleintrag, in Trip und je Ort im Compare.
- Eskalation (V2, inkl. #2065/#2848) und V1 bleiben unverändert: Diese Läufe liefern `_ALLOWED`, stellen zu, `record_event_identity` legt einen neuen Eintrag an.

**Lückengrenze:** 180 Min (`NOWCAST_HORIZON_MIN`) ab dem letzten gesehenen (unterdrückten) Regenlauf. Das ist die bisherige Semantik („Neubeginn innerhalb 3 h = dasselbe Ereignis"), nur bezogen auf den zuletzt gesehenen Regen statt auf den letzten Alarm.

**Verworfene Varianten:** A (Kette ohne 180-Min-Obergrenze, Lücke 20 Min): Sperrzeit-Lücken reißen die Kette, kurze Pausen ändern ihr Verhalten. B/C+ (Touch zusätzlich in Sperrzeit/Budget-Läufen): Compare hat dort kein Regenwissen, asymmetrisch zu ADR-0021, mehr Registerzugriffe.

## Expected Behavior

- **Input:** Radar-Läufe alle 5 Min mit durchgehendem Regen über mehr als 3 h.
- **Output:** Genau ein zugestellter Alarm; Neubeginn nach mehr als 3 h Pause und Verschärfung alarmieren wie bisher.
- **Side effects:** Registereintrag der Quelle `nowcast` erhält das Feld `last_seen_at`; sonst keine Änderung an Registerinhalt, Texten oder Formaten.

## Test Plan

### Automated Tests (TDD RED)

Kern-Schicht, deterministisch, ohne Netz und ohne `Mock`/`patch`: echte Läufe über `AlarmPruefstrecke` (Trip) und `CompareRadarAlertService` (Ortsvergleich), Frames über die DI-Naht `frame_source=` eines echten `RadarNowcastService`, gestellte Uhr (Muster `test_2009_laufender_regen_vorlauf_entdopplung.py`). Neue Datei `tests/tdd/test_2851_dauerregen_ein_alarm.py`:

- [ ] GIVEN 4 h Regen, Läufe alle 5 Min, Sperrzeit 0 WHEN alle Läufe THEN genau 1 Alarm (Trip + Ortsvergleich) — AC-1
- [ ] GIVEN 4 h Regen, Sperrzeit 120 WHEN alle Läufe THEN genau 1 Alarm (Trip + Ortsvergleich) — AC-2
- [ ] GIVEN Regen, > 180 Min trocken, neuer Regen WHEN alle Läufe THEN genau 2 Alarme je Pfad — AC-3
- [ ] GIVEN laufende, gemeldete Kette WHEN Stufen- bzw. Mengensprung THEN Verschärfungsalarm zugestellt — AC-4
- [ ] GIVEN amtlicher/Abweichungs-Eintrag im Register WHEN Radar-Läufe unterdrückt und fortgeschrieben THEN Intervall-Einträge unverändert, `reported_at`/`point_at` des Radar-Eintrags unverändert — AC-5
- [ ] GIVEN Alt-Eintrag ohne `last_seen_at` bzw. Schreibfehler beim Fortschreiben WHEN Lauf THEN kein Absturz, fälliger Alarm zugestellt — AC-6
- [ ] GIVEN zwei Nutzer WHEN A fortschreibt THEN Register von B unverändert, B erhält eigenen Alarm — AC-7
- [ ] GIVEN Register WHEN reiner Gate-Aufruf THEN Register unverändert; `touch_event_identity` schreibt nur vorwärts und nur `source == "nowcast"` — AC-8
- [ ] Wächter 3 in `test_2009_laufender_regen_vorlauf_entdopplung.py` auf „genau 1" verschärft

Regression: die unter „Regression (müssen grün bleiben)" gelisteten Testdateien.

## Definition of Done

- Alle Acceptance Criteria AC-1 bis AC-8 durch Kern-Tests belegt, Tests vorher rot (AC-1/AC-2/Wächter 3 aus Nutzersicht), danach grün.
- Regressionstests der Ereignis-Identität, Verschärfung (#2065/#2848) und des Ortsvergleichs grün.
- Adversary mit Mutations-Gegenprobe: Entfernen des Fortschreibens oder Fortschreiben amtlicher Einträge wird von einem Test gefangen.
- Auf Staging laufen Trip- und Ortsvergleich-Radar-Alarm ohne Fehler im Log; Prod-Selftest Exit 0.

## Acceptance Criteria

- **AC-1:** Given 4 h ununterbrochener Regen, Radar-Läufe alle 5 Min und Sperrzeit aus / When alle Läufe nacheinander ausgeführt werden / Then wird genau ein Alarm zugestellt, im Trip und im Ortsvergleich.
  - Test: Echte Läufe über `AlarmPruefstrecke` und `CompareRadarAlertService`, gezählt werden gesendete Alarme je Pfad (genau 1).

- **AC-2:** Given 4 h ununterbrochener Regen und die Standard-Sperrzeit von 120 Min / When alle 5-Min-Läufe ausgeführt werden / Then wird genau ein Alarm zugestellt, im Trip und im Ortsvergleich.
  - Test: Wie AC-1 mit Sperrzeit 120; auch nach Ablauf der Sperrzeit bei 12:08 und 13:08 kommt kein zweiter Alarm.

- **AC-3:** Given der Regen hört auf, es bleibt länger als 3 h trocken und der Regen beginnt neu / When der Lauf nach dem Neubeginn ausgeführt wird / Then wird ein neuer Alarm zugestellt, im Trip und im Ortsvergleich.
  - Test: Läufe mit Regen, dann mehr als 180 Min ohne Regenframe, dann neuer Regen: insgesamt genau 2 Alarme je Pfad.

- **AC-4:** Given ein Regenereignis läuft und ist bereits gemeldet / When der Regen während der Dauer deutlich stärker wird (höhere Stufe oder deutlich größere Menge, #2065/#2848) / Then wird der Verschärfungsalarm weiterhin zugestellt und nicht vom Fortschreiben unterdrückt.
  - Test: Mehrlauf-Szenario mit Mengen- und Stufensprung nach mehreren unterdrückten Läufen: der Verschärfungsalarm kommt, wie `test_radar_verschaerfung_kennzeichnung_mehrlauf.py` es erwartet.

- **AC-5:** Given amtliche Warnungen und Abweichungs-Einträge liegen im Register / When Radar-Läufe unterdrückt werden und fortschreiben / Then bleiben diese Einträge unverändert, und ein Nachtrag (#2018) zitiert weiterhin Quelle und Uhrzeit der ursprünglichen Meldung.
  - Test: Register vor und nach den Läufen vergleichen (Intervall-Einträge bit-identisch, `reported_at` und `covered_until` des Radar-Eintrags unverändert); Nachtragstext nennt die ursprüngliche Uhrzeit.

- **AC-6:** Given Bestandsdaten ohne das neue Feld `last_seen_at` oder ein Fehler beim Fortschreiben / When ein Lauf ausgeführt wird / Then funktioniert alles wie bisher, und der Lauf sowie ein fälliger Alarm bleiben unbeeinträchtigt.
  - Test: Alter Registereintrag ohne Feld wird verarbeitet (Rückfall auf `point_at`); mit erzwungenem Schreibfehler im Speicher läuft der Lauf durch und ein fälliger Alarm wird zugestellt.

- **AC-7:** Given zwei verschiedene Nutzer mit gleichem Regenereignis / When bei Nutzer A unterdrückte Läufe fortgeschrieben werden / Then ändert sich bei Nutzer B kein Registereintrag, und B wird eigenständig alarmiert.
  - Test: Zwei Nutzer mit getrennten Datenverzeichnissen; Register von B vor und nach den Läufen von A identisch, B erhält seinen eigenen einen Alarm.

- **AC-8:** Given das Identitäts-Gate prüft ein Ereignis / When es aufgerufen wird / Then verändert es das Register nicht (reiner Lesevorgang), und das Fortschreiben geschieht nur über die eigene Funktion nach einer Unterdrückung.
  - Test: Register vor und nach reinem Gate-Aufruf identisch; erst `touch_event_identity` setzt `last_seen_at`, und nur vorwärts und nur bei `source == "nowcast"`.

Der bestehende Wächter 3 in `test_2009_laufender_regen_vorlauf_entdopplung.py` wird von „höchstens 2" auf „genau 1" Alarm verschärft und deckt damit AC-1/AC-2 am Original-Messszenario ab.

## Bewusste Grenzen / Out of Scope

- **Sperrzeit ≥ 180 Min (nutzerkonfiguriert):** Läufe innerhalb der Sperrzeit erreichen das Identitäts-Gate nicht (Trip: Sperrzeit-`continue`, Compare: Hardstop vor dem Nowcast-Abruf), also wird dort nichts fortgeschrieben. Nach Ablauf der selbst gewählten Wartezeit kann eine zweite Meldung kommen. Das gilt symmetrisch für Trip und Ortsvergleich. Begründung: Mit einer Sperrzeit von 3 h oder mehr hat der Nutzer ein Wiederholungsintervall von mindestens 3 h gewählt; zudem hat der Ortsvergleich an dieser Stelle strukturell kein Regenwissen. Variante C+ (Touch vor dem Sperrzeit-`continue`) ist verworfen, weil sie asymmetrisch zum Compare wäre (ADR-0021) und einen zusätzlichen Registerzugriff je Lauf kostet.
- **Register-Reset nach Briefing** (`alert_state.py`, bewusst #1467 AC-14) löscht den Anker. Nach einem Briefing kann derselbe Dauerregen neu gemeldet werden. Außerhalb des Scopes.
- **Pause unter 3 h bleibt stumm:** Setzt der Regen nach weniger als 180 Min Pause wieder ein, ist es dasselbe Ereignis, kein neuer Alarm. Das ist die bisherige Semantik, jetzt bezogen auf den zuletzt gesehenen Regen.
- Keine Änderung an Quelle (`radar_service`), Texten, Formaten oder am Takt.

## Known Limitations

- Eine Lücke von genau mehr als 180 Min ohne Regenframe gilt als neues Ereignis (bewusst, siehe oben).
- Sperrzeit-Läufe und Tagesbudget-Läufe schreiben nicht fort (siehe Grenzen).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Ergänzung innerhalb der bestehenden Entdopplungs-Semantik (ADR-0021, ADR-0095); keine Entscheidungsfläche wird verändert, nur der Anker bezogen auf den letzten gesehenen Regen. Kein Datenmodell-Bruch: optionales Feld, Bestandsdaten bleiben gültig.

## Changelog

- 2026-11-30: Phase 6 – V1-Abdeckung rechnet für Radar-Einträge ab dem fortgeschriebenen Anker (Klärung, AC unverändert)
- 2026-11-30: Initial spec created (Variante C, Lückengrenze 180 Min ab zuletzt gesehenem Regenlauf)
