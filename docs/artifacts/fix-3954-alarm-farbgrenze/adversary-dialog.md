# Adversary Dialog — fix-3954-alarm-farbgrenze
Spec: docs/specs/fast/fix-3954-alarm-farbgrenze.md
Datum: 2026-12-25 19:01

## Checkliste
- [x] **AC-1:** Given eine zugestellte Trip-Alarm-Mail „Nacht −4 → 0 °C“, Vorlage Wandern, Farben orange → gelb wie vom Produkt berechnet / When der Prüfer sie bewertet / Then meldet er für diese Farbzeile keinen Fehler (heute erwartet er orange → grün).
- [x] **AC-2:** Given die Mail-Fälle „Nacht −3 → 4,6 °C (angezeigt 5), Skitouren, grün → orange“, „Schneehöhe 45 → 9 cm, Wintersport, grün → orange“ und „Nacht 3,0 → −9,0 °C (roh −8,9), alpen-trekking, grün → orange“ / When der Prüfer sie bewertet / Then nimmt er jede an, und für jeden Fall bestätigt ein Test, dass das echte Produkt (`ampel_alarm`) für diese Rohwerte genau dieses Farbpaar liefert.
- [x] **AC-3:** Given dieselben Werte wie in AC-1 und AC-2, aber mit einem Farbpaar, das das Produkt für keinen Rohwert im Rundungsbereich liefern kann (z. B. grün → gelb statt grün → orange) / When der Prüfer sie bewertet / Then meldet er weiterhin einen Fehler, der die Soll-Farbe des angezeigten Werts nennt; eine pauschale Toleranz gibt es nicht.
- [x] **AC-4:** Given eine Alarm-Mail mit den Stundenzeilen 22:00, 23:00, 00:00, 01:00 / When der Prüfer die Stundenreihe prüft / Then meldet er keinen Fehler „nicht zeitlich aufsteigend“ und keinen falschen Kappungs-Hinweis wegen der Schrittweite über Mitternacht.
- [x] **AC-5:** Given eine Stundenreihe mit echter Unordnung (z. B. 10:00, 08:00, 09:00, oder zwei Rücksprünge, oder eine doppelte Uhrzeit) / When der Prüfer sie prüft / Then meldet er weiterhin „nicht zeitlich aufsteigend“.
- [x] **AC-6:** Given die zugestellte Mail aus der Abnahme von #3953 mit der Einzel-Karte „Temp · °C: 6,0 °C ↓ −9,0 °C / Änderung 15,0 °C: grün → orange“ (Tagestief, alpen-trekking), auf Deutsch und auf Englisch / When der Prüfer sie bewertet / Then meldet er weder „Einzel-Karte ohne Pflichtzeile 'Änderung'“ noch „Kopfzeile ohne bekannte Metrik“, und eine falsche Farbe auf dieser Karte wird weiterhin als Fehler gemeldet.
- [x] **AC-7:** Given eine Trip-Konfiguration, deren `display_config.metrics` ungültige Einträge enthält (doppelter `temperature`-Eintrag erst aus, dann an; oder nur ungültige Einträge) / When der Prüfer entscheidet, ob ein Alarm dieser Metrik zulässig ist / Then entscheidet er genauso wie das Produkt mit dem echten Lader (Test mit Lader und `alarmfaehige_felder` als Orakel).
- [x] **AC-8:** Given die bestehenden Prüfer-Tests und die bisher angenommenen Mails mit Werten abseits der Farbgrenzen / When die Tests laufen / Then bleiben alle grün; kein bisher erkannter Fehlerfall wird stumm angenommen.

## Confirmations

- AC-1 CONFIRMED: Produkt-Mail orange → gelb, Prüfer Exit 0 DE/EN; Mutation Puffer 0 rot.
  Code reference: .claude/hooks/deviation_alert_mail_validator.py:357
- AC-2 CONFIRMED: drei Fälle mit Produkt-Orakel, Exit 0; Mutationen „kein Rundungsbereich“, „Puffer 0“ rot.
  Code reference: .claude/hooks/deviation_alert_mail_validator.py:428
- AC-3 CONFIRMED: sechs unmögliche Paare Exit 1 mit „Soll-Farbe“; Mutation pauschale Toleranz rot; Differenzialprobe 0 Abweichungen.
  Code reference: .claude/hooks/deviation_alert_mail_validator.py:386
- AC-4 CONFIRMED: 22–01 und 21–02 ohne Fehler; Mutation Modulo rot.
  Code reference: .claude/hooks/deviation_alert_mail_validator.py:557
- AC-5 CONFIRMED: fünf Unordnungsfälle bleiben Fehler; Mutationen Limit 2, 12 h, Doppelte, „nach Rücksprung“ je rot.
  Code reference: .claude/hooks/deviation_alert_mail_validator.py:557
- AC-6 CONFIRMED: Temp-Karte Tagestief/Tageshöchst DE/EN Exit 0, falsche Farbe Exit 1; Mutation „Seite fest“ rot.
  Code reference: .claude/hooks/deviation_alert_mail_validator.py:207
- AC-7 CONFIRMED: sechs Listen gegen echten Lader und `alarmfaehige_felder`; Mutationen Filter, Leer-Regel, Nacht rot.
  Code reference: .claude/hooks/deviation_alert_mail_validator.py:478
- AC-8 CONFIRMED: Bestandstests grün, fünf Grenzfälle laut „Klarstellungen“ mit Exit-0/1-Gegenstück umgeschrieben; Relativgrenzen und „beide“.
  Code reference: .claude/hooks/deviation_alert_mail_validator.py:341
  Code reference: .claude/hooks/deviation_alert_mail_validator.py:410
  Code reference: .claude/hooks/deviation_alert_mail_validator.py:102

## Dialog

### Runde 1
**Adversary:** Alle ACs 1–8 belegt (457 Tests grün in den zwei Prüfer-Testdateien; Nachweis
`docs/artifacts/fix-3954-alarm-farbgrenze/adversary-tests.txt`). Differenzialprobe gegen
`ampel_alarm._bewertung`: alle Vorlagen, 3840 Anzeigepaare, 0 Abweichungen; 1920 Abo-Paare, Prüfer nie
strenger als das Produkt. Tabellen `_PUFFER`/`_STELLEN` = `AMPEL_FELDER`/`get_decimals`.
15 Mutationen rot (u. a. Puffer 0, kein Rundungsbereich, Rücksprung-Limit 2, 12-h-Regel weg, Doppelte weg,
Modulo weg, Temp-Seite fest, Eintragsfilter aus, pauschale Toleranz). Nicht gefangen:

- F001 MEDIUM edge_case — Code reference: .claude/hooks/deviation_alert_mail_validator.py:428 — Knickpunkte Schwelle ± Puffer ± eps in `_kandidaten` entfernbar ohne roten Test (Abo-Schwelle nicht ganzzahlig).
- F002 LOW edge_case — Code reference: .claude/hooks/deviation_alert_mail_validator.py:386 — Puffer-Klammer (halber Schwellenabstand) ungeprüft.
- F003 MEDIUM edge_case — Code reference: .claude/hooks/deviation_alert_mail_validator.py:341 — Puffer in `_bezuege` (relative Grenzen im Vergleich) ungeprüft.
- F004 LOW edge_case — Code reference: .claude/hooks/deviation_alert_mail_validator.py:102 — `_STELLEN` leer bleibt grün; kein Paritätstest der abgeschriebenen Tabellen.
- F005 LOW edge_case — Code reference: .claude/hooks/deviation_alert_mail_validator.py:410 — „beide“ mit Stundenreihe nimmt ein Rohwertpaar für beide Seiten (bei Vorlagen folgenlos).

Verdict Runde 1: AMBIGUOUS, vom Tech Lead als BROKEN (fehlende Testabdeckung) gewertet.

**Implementierer:** 13 neue Fälle in `tests/test_deviation_alert_mail_validator_3954.py`, Prüfer unverändert.
Mutationsprobe (String-Ersetzung im Speicher): M1 ohne Knickstellen → f001 rot; M2 ohne Klammer → f001, f002 rot;
M4a/M4b `_STELLEN`/`_PUFFER` Niederschlag → beide f004 rot; M5 „beide“ nur eine Seite → f005 rot.
M3 (`_bezuege` ohne Puffer-Versatz) bleibt grün: 120.000 zufällige Produktfälle ohne Unterschied zwischen
Original und Mutante; die Kandidaten aus `_kandidaten` decken den Fall bereits ab, der Parameter ist
ohne beobachtbare Wirkung. Tech-Lead-Entscheidung: F003 als wirkungslose Mutation akzeptiert, Test f003
belegt das Verhalten. Gezielter Lauf aller 8 Dateien: 701 passed, Exit 0 (`green-targeted.txt`).

### Runde 2
**Adversary:** Nachprüfung der behobenen Befunde, Prüfer unverändert (diff gegen Sicherung identisch).
Mutationen erneut: F001 Knickpunkte entfernt → rot (`test_f001_farbe_nur_im_inneren_des_rundungsbereichs`);
F002 Klammer entfernt → rot (f001); F004 `_STELLEN` leer → rot (f004-Parität, ac1_ac2 nacht_wandern-de);
„beide“ nur eine Seite → rot (ac1_ac2 nacht_wandern-de). Teilmutationen „nur Schwelle ± Puffer“ bzw.
„nur ± eps“ entfernt bleiben grün: äquivalente Mutanten (9580 Zufallsfälle gegen `_bewertung`, kein fehlendes
Produktpaar; ohne alle Knickpunkte fehlen 99). F003: 3014 Zufallsfälle Nullgrad-/Schneefallgrenze, 4 Vorlagen,
Vergleich, nicht-ganzzahlige Ortshöhe — kein Gegenfall, Wirkungslosigkeit plausibel.
Neue Tests ohne Mock, Produkt-Orakel, erfundene Namen. F005 bleibt dokumentiertes Restrisiko
(Abo-Abweichung mit Grenzen auf beiden Seiten), kein Finding. Code reference:
.claude/hooks/deviation_alert_mail_validator.py:428 (`_kandidaten`), :386 (`_puffer`), :341 (`_bezuege`),
:102 (`_STELLEN`), :410 (Seite „beide“). Keine offenen Findings.
**Implementierer:** Keine weiteren Änderungen nötig. Gezielter Lauf aller 8 Dateien: 701 passed, Exit 0.

## Herkunft der Vorbedingungen

Prüfer-Eingaben stammen aus dem echten Produktpfad (Lader `load_trip_from_dict`, `ampel_alarm._ereignis`,
`to_alert_message`, `render_channel_texts`), nicht aus handgeschriebenen Mails; Farbpaare je Fall per
Produkt-Orakel `ampel_alarm._bewertung` bestätigt.

## Verdict

VERDICT: VERIFIED

## Geprüfte Dateien

- sha256:95636a668d18ccf0a8f8af9e8a6a9b38e8999759a7046817cf6f3a6ed72949f5  .claude/hooks/deviation_alert_mail_validator.py

## Prüfbasis

- base: 021e25371491b6efeaa4ea6774634baef3788747
- blob:0e71c77ded2f29b25ff02e4fe76068b86fa6dfa6  .claude/hooks/deviation_alert_mail_validator.py
- fp:f3b1c29dce9caa263c276822aff26ff0e5e22c30f0832e0f04e84bd70d80cd4a  .claude/hooks/deviation_alert_mail_validator.py
