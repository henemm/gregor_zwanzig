---
entity_id: feat_3951_alarm_mail_pruefer
type: fast
created: 2026-12-23
updated: 2026-12-23
status: implemented
issue: 3951
epic: 2791
parent_issue: 2799
workflow: feat-3951-alarm-mail-pruefer
adr: [ADR-0106]
supersedes: []
---

# Mini-Spec: Alarm-Mail-Prüfer kennt Schneehöhe und Nacht-Tiefsttemperatur (#3951)

## Approval

- [ ] Approved

## Purpose

Der automatische Prüfer für Alarm-Mails kennt die beiden neuen Alarmgrößen aus #3945 nicht und würde richtige Mails
ablehnen. Er lernt sie hier in einem eigenen Workflow, weil ein Prüfer nie in dem Workflow geändert wird, dessen
Ergebnis er prüft (PO-Regel vom 08.07.2026). Erfüllt den Prüfer-Anteil von AC-12 aus
`docs/specs/fast/feat-3945-alarm-schnee-nacht.md`.

## Sichtbare Änderung

Keine. Mails, Alarme und Oberfläche bleiben gleich; geändert wird nur ein internes Prüfwerkzeug.

## Scope

Eine Datei plus Tests, rund 30 Zeilen: `.claude/hooks/deviation_alert_mail_validator.py`.

1. **Schneehöhe** (Trip und Orts-Vergleich): Seite unten, Skitouren 15/30/50 cm, Wintersport 10/20/40 cm; alle anderen
   Vorlagen ohne Grenze und Alarm nie. Bezeichnung „Schneehöhe“ / „Snow depth“.
2. **Nacht-Tiefsttemperatur** (nur Trip), Bezeichnung „Nacht“ / „Night“, Alarm ab orange, bei Wintersport, Radtour und
   Wassersport nie:

   | Vorlage | zu kalt rot/orange/gelb (°C) | zu warm gelb/orange/rot (°C) |
   |---|---|---|
   | Alpen-Trekking, Wandern | −8 / −3 / 0 | keine |
   | Skitouren, Wintersport | −25 / −18 / −12 | 0 / 2 / 5 |
   | Radtour | −5 / 0 / 5 | keine |
   | Wassersport | 0 / 5 / 8 | keine |
   | Allgemein | −10 / −5 / 0 | keine |

3. Beide Größen haben keinen Tagesverlauf: Jede Stundenzeile darunter ist ein Fehler.
4. Ob eine Größe an ist, entscheidet der Prüfer wie das Produkt: Fehlt die Nacht in einer eigenen Auswahl, folgt sie
   der Temperatur; ohne eigene Auswahl ist sie aus. Wintersport ohne eigene Auswahl enthält die Schneehöhe.

Die Grenzen stehen im Prüfer als eigene Werte und werden nicht aus dem Produktcode geladen; ein Test vergleicht beide.

**Nicht dabei:** Änderungen an Mails, Renderern oder Alarmen; Lockerung bestehender Prüfungen.

## Verworfene Alternative

Der Prüfer liest die Grenzen aus dem Produktcode. Das spart Pflege, ein falscher Wert im Produkt fiele dann aber nicht
mehr auf. Keine ADR müsste dafür kippen.

## Acceptance Criteria

- **AC-1:** Given eine richtige Alarm-Mail zur Schneehöhe aus einem Trip mit Vorlage Skitouren, in DE und EN / When der Prüfer sie prüft / Then nimmt er sie an
- **AC-2:** Given eine richtige Alarm-Mail zur Schneehöhe aus einem Orts-Vergleich, in DE und EN / When der Prüfer sie prüft / Then nimmt er sie an
- **AC-3:** Given richtige Alarm-Mails zur Nacht-Tiefsttemperatur eines Trips mit Vorlage Skitouren, einmal zu kalt und einmal zu warm, in DE und EN / When der Prüfer sie prüft / Then nimmt er beide an
- **AC-4:** Given eine Alarm-Mail zu einer der beiden Größen, deren Farbe nicht zu den Grenzen der eingestellten Vorlage passt / When der Prüfer sie prüft / Then lehnt er sie ab und nennt die Soll-Farbe
- **AC-5:** Given eine Alarm-Mail zu einer der beiden Größen bei einer Vorlage, die dafür nie alarmiert / When der Prüfer sie prüft / Then lehnt er sie ab und nennt „steht auf nie“
- **AC-6:** Given eine Alarm-Mail zu einer der beiden Größen, obwohl sie im Trip oder Orts-Vergleich abgewählt ist / When der Prüfer sie prüft / Then lehnt er sie als Alarm ohne aktive Quelle ab
- **AC-7:** Given eine Alarm-Mail mit einer Stundenzeile unter Schneehöhe oder Nacht / When der Prüfer sie prüft / Then lehnt er sie ab und nennt Größe und Stunde
- **AC-8:** Given eine Mail aus einem Orts-Vergleich mit einem Nacht-Alarm / When der Prüfer sie prüft / Then lehnt er sie ab, weil es die Größe dort nicht gibt
- **AC-9:** Given alle sieben Vorlagen / When die Werte des Prüfers mit denen des Produkts verglichen werden / Then stimmen Grenzen und „Alarm ab“ für beide Größen überein
- **AC-10:** Given die bestehende Testsammlung des Prüfers samt aller Ablehnungsfälle / When sie nach der Änderung läuft / Then ist sie grün, ohne dass eine bestehende Erwartung gelockert wurde

## Klarstellungen

- Zu Scope 4 (23.12.2026, technische Auslegung, keine Änderung der Kriterien): „Ohne eigene Auswahl ist sie aus“ gilt
  bei leerer oder fehlender Größenliste und bei `display_config: null`. Fehlt `display_config` ganz oder enthält es nur
  `placements`, leitet das Produkt die Nacht aus der Temperatur ab. Maßgeblich ist der erste Satz des Punkts: Der
  Prüfer entscheidet wie das Produkt.

## Test Plan

- Kern (pytest, ohne Netz) mit Mails aus dem echten Alarm-Lauf: `test_3945_alarm_schneehoehe.py`,
  `test_3945_alarm_nacht.py`, `test_deviation_alert_mail_validator.py`.
- Mutationen am Prüfer: vertauschte Grenze, fehlendes „nie“, Stundenprüfung entfernt, Nacht im Vergleich erlaubt,
  Ableitung aus der Temperatur entfernt.

## Definition of Done

- [ ] Alle ACs grün, Mutations-Gegenprobe bestanden, alle 6 CI-Checks grün.
- [ ] Gemeinsam mit #3945 auf Staging gegen zugestellte Mails geprüft, danach Issue #3951 geschlossen.
