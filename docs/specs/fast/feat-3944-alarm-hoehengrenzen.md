---
entity_id: feat_3944_alarm_hoehengrenzen
type: fast
created: 2026-12-23
updated: 2026-12-23
status: implemented
issue: 3944
epic: 2791
parent_issue: 2799
workflow: feat-3944-alarm-hoehengrenzen
adr: [ADR-0019, ADR-0095, ADR-0106, ADR-0127]
supersedes: []
---

# Mini-Spec: Alarm bei Nullgrad- und Schneefallgrenze nach Farbwechsel (#3944, S7c1 und S7f)

## Approval

- [ ] Approved

## Purpose

Die Briefings färben Nullgrad- und Schneefallgrenze seit #3926 relativ zur höchsten Stelle der Etappe bzw. zur
Ortshöhe. Der Änderungsalarm nutzt für die Nullgradgrenze noch eine feste Höhenänderung (Δ, D4). Für die
Schneefallgrenze gibt es heute gar keinen Alarm: Der Alt-Schlüssel `snow_line` in der Δ-Logik liest trotz seines
Namens die Nullgradgrenze (ADR-0019), es fällt also kein Schneefallgrenzen-Alarm weg. Künftig alarmieren beide nach Farbwechsel, mit denselben Grenzen wie die Briefings.
Teil-Spec der freigegebenen Gesamt-Spec `docs/specs/modules/feat_2799_s7_ampel_weitere.md` (AC-13, 14, 17, 19, 24, 25).

## Sichtbare Änderungen

1. Alarm, wenn die Grenze „Alarm ab“ der Vorlage erreicht (Standard Orange), Entwarnung beim Rückgang darunter.
   Eine große Höhenänderung ohne Farbwechsel im grünen Bereich meldet nicht mehr.
2. Schneefallgrenze ist eine eigene Alarmgröße; sie alarmiert nur, wenn die Metrik im Reiter Wetter an ist.
3. Es gelten die zwei Regeln, die der PO für alle Farb-Alarme schon entschieden hat (ADR-0106):
   - Puffer an der Schwelle gegen Hin und Her (D5, PO 29.11.2026; Größe legt das System fest, hier 50 m).
   - Erneuter Alarm bei großem Sprung zum Schlechteren im Alarmbereich (Punkt 2 und D1, PO 08.11.2026; Größe ist
     die Spalte „standard“ der Tabelle, hier 400 m).
4. Text wie bei den übrigen Farb-Alarmen, Höhen in m über Meer (PO 21.12.2026), in allen vier Kanälen.

## Scope

**Teil 1, Vorbau ohne sichtbare Änderung:** Bezugshöhe je Punkt (Trip: höchster Wegpunkt der Etappe des Abschnitts,
Orte: Ortshöhe, beides über `bezug_fuer`) an die Auswertung und an die Stundenzeilen der Alarm-Nachricht:
`src/services/point_weather.py`, `src/services/notification_service.py`, `src/output/renderers/alert/project.py`.

**Teil 2, Umschalten:**
1. `src/services/ampel_alarm.py`: Seite „beide“ (Vorlage Skitouren hat die Grenzen oben, alle anderen unten);
   Felder `freezing_level_m` (Aktivierung wie bisher `FREEZING_LEVEL`) und `snowfall_limit_m` (Aktivierung über die
   Metrik selbst wie UV, kein neuer `AlertMetric`). Bewertung je Punkt mit `ampel_mit_bezug`. Puffer an der Schwelle
   50 m, durch die bestehende Klammer höchstens halber Abstand zur Nachbargrenze. Sprung im Alarmbereich: 400 m
   (Spalte „standard“ der Nullgradgrenze) zum Schlechteren, Richtung je nach Seite der erreichten Farbe.
2. `src/services/deviation_alert_engine.py`: `freezing_level` und `snow_line` verlassen `D4_ALERT_METRICS`.
3. `src/services/trip_alert.py`, `src/services/compare_alert.py`: Bezugshöhe setzen.

**Prüfer:** `.claude/hooks/deviation_alert_mail_validator.py` samt `_deviation_schwelle.py` kennen beide Größen als
Farb-Alarm. **Doku:** Nachtrag ADR-0019, Glossar.

**Nicht dabei:** Schneehöhe und Nacht-Tiefst (#3945), Abbau der Δ-Reste (#3946), Reiter Wetter (#3947).

## Acceptance Criteria

- **AC-1:** Given Vorlage Alpen-Trekking und eine Etappe mit höchster Stelle 2400 m / When die Nullgradgrenze von 2500 m (gelb) auf 2300 m (orange) fällt / Then kommt genau ein Alarm mit Stufe orange auf allen vier Kanälen, keiner aus der alten Δ-Logik, und ein zweiter Lauf mit gleichem Wert meldet nichts
- **AC-2:** Given der gemeldete Alarm aus AC-1 / When die Nullgradgrenze auf 2500 m steigt / Then kommt eine Entwarnung; fällt sie dagegen von 3900 m auf 3300 m (beides grün), kommt kein Alarm
- **AC-3:** Given dieselbe Etappe und die aktive Metrik Schneefallgrenze / When sie von 2500 m auf 2300 m fällt / Then kommt ein eigener Alarm „Schneefallgrenze“ mit Stufe orange auf allen vier Kanälen, bei abgewählter Metrik keiner
- **AC-4:** Given Vorlage Skitouren und eine Etappe mit höchster Stelle 2400 m / When die Nullgradgrenze von 2800 m (gelb) auf 3300 m (orange) steigt / Then kommt ein Alarm mit Stufe orange, bei sinkender Grenze keiner
- **AC-5:** Given eine Etappe ohne Wegpunkt-Höhe oder ein Ort ohne Höhe / When beide Grenzen stark fallen und die Böen in den Alarmbereich steigen / Then alarmieren nur die Böen, ohne Fehler im Lauf
- **AC-6:** Given eine Schneefallgrenze 0 oder ohne Wert auf einer der beiden Vergleichsseiten / When der Alarm-Lauf prüft / Then kommt für diese Metrik kein Alarm
- **AC-7:** Given zwei Nutzer mit Etappen von 2400 m und 1600 m Höchststelle / When die Nullgradgrenze bei beiden von 2500 m auf 2300 m fällt / Then bekommt nur der erste Nutzer an seine eigenen Empfänger einen Alarm
- **AC-8:** Given ein Orts-Vergleich mit zwei Orten auf 2400 m und 1600 m / When die Nullgradgrenze an beiden von 2500 m auf 2300 m fällt / Then nennt der Alarm nur den ersten Ort, und die Stundenzeilen tragen je Ort die Farbe nach dessen Höhe
- **AC-9:** Given ein ausgelöster Alarm für eine der beiden Grenzen / When die Nachricht in DE und EN erzeugt wird / Then stehen die Höhen in m über Meer ohne Abstand zur Bezugshöhe, und der Alarm-Mail-Prüfer besteht gegen die zugestellte Staging-Mail
- **AC-10:** Given ADR-0019 und das Glossar / When sie geprüft werden / Then steht dort der Nachtrag zur eigenständigen Alarm-Metrik Schneefallgrenze, und das Glossar führt Nullgradgrenze, „über höchster Stelle“ und „m rel.“ in DE und EN
- **AC-11:** Given höchste Stelle 2400 m, Vorlage Alpen-Trekking und eine Nullgradgrenze von 2420 m (gelb) / When sie auf 2380 m fällt (Schwelle 2400 m, Puffer 50 m) / Then kommt kein Alarm, bei 2340 m dagegen ein Alarm orange; danach kommt bei 2430 m noch keine Entwarnung, erst über 2450 m
- **AC-12:** Given eine bereits gemeldete rote Nullgradgrenze von 2000 m bei höchster Stelle 2400 m / When sie auf 1800 m fällt / Then kommt kein weiterer Alarm, bei 1600 m (400 m tiefer) kommt „weiter rot“ als erneuter Alarm

## Test Plan

- Kern (pytest, ohne Netz): AC-1 bis AC-9, AC-11 und AC-12 über die echte Alarm-Auswertung und die Texte aller vier Kanäle.
- AC-10: `# doc-compliance-test` und `tests/test_adr_index_drift.py`.
- Mutationen: Bezug ignoriert, D4 wieder aktiv, Seite „beide“ nur einseitig, Ort 1 für alle Orte, 0 als Wert.
- Staging: Alarm-Mail für die Nullgradgrenze (Trip und Orte). Die Schneefallgrenze hat dort keinen Wert (#3941); dafür zählen die Kern-Tests.

## Risiken

- Bestehende Tests, die für die Nullgradgrenze den Δ-Alarm festschreiben, werden auf Farbwechsel umgestellt.
- Empfindlichkeitsstufen (entspannt/standard/sensibel) wirken für die Nullgradgrenze nur noch als an/aus, wie bei den übrigen Farb-Alarmen.

## Definition of Done

- [ ] Alle ACs grün, Teil 1 ohne sichtbare Änderung, Mutations-Gegenprobe bestanden, alle 6 CI-Checks grün.
- [ ] Alarm-Mail-Prüfer grün gegen Staging, Produktion ausgeliefert, Selbsttest Exit 0, Issue #3944 geschlossen.
