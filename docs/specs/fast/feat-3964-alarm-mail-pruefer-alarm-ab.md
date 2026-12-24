---
entity_id: feat_3964_alarm_mail_pruefer_alarm_ab
type: fast
created: 2026-12-24
updated: 2026-12-24
status: implemented
issue: 3964
epic: 2791
parent_issue: 3960
workflow: feat-3964-alarm-mail-pruefer-alarm-ab
adr: [ADR-0106]
supersedes: []
---

# Mini-Spec: Alarm-Mail-Prüfer folgt „Alarm ab“ statt alter Stufen (#3964)

## Approval

- [ ] Approved

## Purpose

Seit #3960 wirkt die alte Empfindlichkeit (`metric_alert_levels`) in keinem Alarm mehr. Der automatische Prüfer der
Alarm-Mails rechnet noch mit ihr: Er würde richtige Mails ablehnen und unberechtigte annehmen. Er wird hier in einem
eigenen Workflow angepasst, weil ein Prüfer nie in dem Workflow geändert wird, dessen Ergebnis er prüft (PO-Regel vom
08.07.2026). Voraussetzung für die Staging-Abnahme von #3960.

## Sichtbare Änderung

Keine. Mails, Alarme und Oberfläche bleiben gleich; geändert wird nur ein internes Prüfwerkzeug.

## Scope

Zwei Dateien des Prüfers, rund 20 Zeilen, dazu Doku und Tests:

1. `.claude/hooks/deviation_alert_mail_validator.py`, `_trip_quelle`: Alte Stufen zählen nicht mehr als Alarmquelle
   eines Trips. Die übrigen Quellen bleiben: Ampel, Voreinstellung, aktive Regel, „Wetteränderungen“ an.
2. `.claude/hooks/_deviation_schwelle.py`, `_vergleich_aktiv`: Im Orts-Vergleich darf eine Größe alarmieren, wenn sie eine
   Standardschwelle hat und in der Auswahl (`active_metrics`) steht; wurde nie eine Auswahl gespeichert, gelten alle. Die
   Fehlermeldung in `_alarm` nennt nur noch die fehlende Auswahl.
3. `docs/reference/mail_validators.md`, zwei Testdateien, zwei Orte-Fixtures (Abwahl über die Auswahl statt über „off“).

**Nicht dabei:** Änderungen an Mails, Renderern oder Alarmen; Lockerung anderer Prüfungen; der Nebenbefund, dass der
Prüfer `cape_max_jkg` als gewählte Größe annimmt, das Produkt den Schlüssel aber ignoriert.

## Verworfene Alternative

Der Prüfer fragt den Produktcode, ob eine Größe alarmieren darf. Das spart Pflege, ein Fehler im Produkt fiele dann aber
nicht mehr auf. Dafür müsste ADR-0127 kippen (Prüfer-Soll steht von Hand, kein Import aus `src/`).

## Acceptance Criteria

- **AC-1:** Given ein Trip mit „Wetteränderungen“ aus, der als einzige mögliche Quelle alte Stufen trägt / When der Prüfer eine Alarm-Mail dieses Trips prüft / Then lehnt er sie als Alarm ohne aktive Alarmquelle ab
- **AC-2:** Given ein Trip mit alten Stufen und zusätzlich einer gültigen Quelle (Ampel, Voreinstellung, aktive Regel oder „Wetteränderungen“ an) / When der Prüfer eine richtige Alarm-Mail prüft / Then nimmt er sie an
- **AC-3:** Given ein Orte-Abo mit alter Stufe „off“ bei Böen, wobei Böen gewählt sind oder nie eine Auswahl gespeichert wurde / When der Prüfer eine richtige Alarm-Mail mit Böen prüft / Then nimmt er sie an
- **AC-4:** Given ein Orte-Abo, in dessen Auswahl Böen, Gewitter oder Neuschnee fehlt / When der Prüfer eine Alarm-Mail mit dieser Größe prüft, in DE und EN / Then lehnt er sie ab, nennt die Größe und als Grund die fehlende Auswahl, nicht die alten Stufen
- **AC-5:** Given zwei Orte-Abos zweier Nutzer mit unterschiedlicher Auswahl / When der Prüfer die Mail des einen gegen die Einstellung des anderen prüft / Then lehnt er sie ab
- **AC-6:** Given zufällig erzeugte Trip-Einstellungen mit und ohne alte Stufen / When Prüfer und Versandweg entscheiden, ob ein Alarm zulässig ist / Then entscheiden beide in jedem Fall gleich
- **AC-7:** Given die bestehende Testsammlung des Prüfers samt aller Ablehnungsfälle / When sie nach der Änderung läuft / Then ist sie grün; geändert sind nur Erwartungen, die eine Wirkung alter Stufen zusicherten

## Test Plan

- Kern (pytest, ohne Netz) mit Mails aus dem echten Alarm-Lauf: `test_deviation_alert_mail_validator.py`,
  `test_deviation_alert_validator_schwelle.py`. Vier Tests sind vor der Änderung rot (AC-1, zweimal AC-3, AC-6).
- Mutationen am Prüfer: alte Stufen wieder als Quelle, „off“ wieder wirksam, Auswahl ignoriert, fehlende Auswahl als
  „nichts gewählt“, Größe ohne Standardschwelle zugelassen.

## Definition of Done

- [ ] Alle ACs grün, Mutations-Gegenprobe bestanden, alle 6 CI-Checks grün.
- [ ] Gemeinsam mit #3960 auf Staging gegen zugestellte Mails geprüft, danach Issue #3964 geschlossen.
