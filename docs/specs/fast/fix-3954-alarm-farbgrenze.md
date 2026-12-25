---
entity_id: fix-3954-alarm-farbgrenze
type: bugfix
created: 2026-12-25
status: draft
workflow: fix-3954-alarm-farbgrenze
issue: 3954
supersedes: []
---

# Mini-Spec: Alarm-Mail-Prüfer an Farbgrenze, Mitternacht, Einzel-Karte „Temp“ und kaputten Daten (#3954)

## Problem

Der Staging-Prüfer `.claude/hooks/deviation_alert_mail_validator.py` lehnt richtige
Abweichungs-Alarm-Mails ab. Ursachen am Code (Intake 25.12.2026, Issue-Kommentar):

1. `_soll_farben`/`_stufe` rechnen die Farbe aus dem angezeigten, gerundeten Wert ohne
   den Puffer (Hysterese) des Produkts (`src/services/ampel_alarm.py` `_rang_hyst`,
   `_puffer_je_rang`, `_bewertung`).
2. `_struktur_fehler` verlangt streng aufsteigende Uhrzeiten; 22:00, 23:00, 00:00 gilt als Fehler.
3. Die Einzel-Karte der Temperatur heißt `Temp · °C` (`alert_label="Temp"` für
   `temperature` und `temperature_cold`, `src/app/metric_catalog.py`); `_LABELS` kennt
   nur „Tagestief“/„Tageshöchst“, `_einzel_ampel` gibt auf.
4. `_trip_eintraege` verwirft ungültige `display_config.metrics`-Einträge nicht wie der
   Lader (`_gueltige_metrik_eintraege`, `src/app/loader.py`).

Die Mails selbst ändern sich nicht. Der Prüfer bleibt eigenständig (kein Import des
Produkt-Codes); die Puffer- und Nachkommastellen-Tabellen werden abgeschrieben, Tests
nutzen das Produkt als Orakel.

## Scope

- Geändert: `.claude/hooks/deviation_alert_mail_validator.py` (Prüfer, geschätzt ±150 Zeilen).
- Neu: Kern-Tests `tests/test_deviation_alert_mail_validator_3954.py`.
- Nicht geändert: Produkt-Code (`src/`), Renderer, Mails.

## Lösungsweg

- **Farbgrenze:** Puffer je Metrik (temperature, temperature_night, fresh_snow, uv_index 1;
  wind, gust 3; precipitation 0,5; visibility 100; freezing_level, snowfall_limit 50;
  snow_depth 2), geklammert auf den halben kleinsten Schwellenabstand wie im Produkt;
  Nachkommastellen (precipitation, visibility 1, sonst 0). Ein angezeigter Wert steht für den
  Rohwert-Bereich ± halbe letzte Stelle. Ein Ist-Farbpaar gilt, wenn das nachgebildete
  Produkt es für irgendein Rohwertpaar in diesen Bereichen ergibt (Kandidaten: Bereichsenden,
  Schwelle, Schwelle ± Puffer, jeweils ± ε). Seite „beide“ und relative Grenzen wie im Produkt.
- **Mitternacht:** höchstens ein Rücksprung der Uhrzeit, keine Doppelten, nach dem Rücksprung
  bleibt die letzte Zeit vor der ersten; Schrittweiten modulo 24 h.
- **Einzel-Karte „Temp“:** Label `Temp` zulassen; die Seite (Tagestief/Tageshöchst) kommt aus
  der Kopfzeile der Mail bzw. dem Alarm-Satz, nicht aus der Pfeilrichtung allein.
- **Kaputte Daten:** Eintragsfilter wie der Lader; Liste nur aus ungültigen Einträgen wertet
  der Prüfer wie das Produkt.

## Acceptance Criteria

- **AC-1:** Given eine zugestellte Trip-Alarm-Mail „Nacht −4 → 0 °C“, Vorlage Wandern, Farben orange → gelb wie vom Produkt berechnet / When der Prüfer sie bewertet / Then meldet er für diese Farbzeile keinen Fehler (heute erwartet er orange → grün).
- **AC-2:** Given die Mail-Fälle „Nacht −3 → 4,6 °C (angezeigt 5), Skitouren, grün → orange“, „Schneehöhe 45 → 9 cm, Wintersport, grün → orange“ und „Nacht 3,0 → −9,0 °C (roh −8,9), alpen-trekking, grün → orange“ / When der Prüfer sie bewertet / Then nimmt er jede an, und für jeden Fall bestätigt ein Test, dass das echte Produkt (`ampel_alarm`) für diese Rohwerte genau dieses Farbpaar liefert.
- **AC-3:** Given dieselben Werte wie in AC-1 und AC-2, aber mit einem Farbpaar, das das Produkt für keinen Rohwert im Rundungsbereich liefern kann (z. B. grün → gelb statt grün → orange) / When der Prüfer sie bewertet / Then meldet er weiterhin einen Fehler, der die Soll-Farbe des angezeigten Werts nennt; eine pauschale Toleranz gibt es nicht.
- **AC-4:** Given eine Alarm-Mail mit den Stundenzeilen 22:00, 23:00, 00:00, 01:00 / When der Prüfer die Stundenreihe prüft / Then meldet er keinen Fehler „nicht zeitlich aufsteigend“ und keinen falschen Kappungs-Hinweis wegen der Schrittweite über Mitternacht.
- **AC-5:** Given eine Stundenreihe mit echter Unordnung (z. B. 10:00, 08:00, 09:00, oder zwei Rücksprünge, oder eine doppelte Uhrzeit) / When der Prüfer sie prüft / Then meldet er weiterhin „nicht zeitlich aufsteigend“.
- **AC-6:** Given die zugestellte Mail aus der Abnahme von #3953 mit der Einzel-Karte „Temp · °C: 6,0 °C ↓ −9,0 °C / Änderung 15,0 °C: grün → orange“ (Tagestief, alpen-trekking), auf Deutsch und auf Englisch / When der Prüfer sie bewertet / Then meldet er weder „Einzel-Karte ohne Pflichtzeile 'Änderung'“ noch „Kopfzeile ohne bekannte Metrik“, und eine falsche Farbe auf dieser Karte wird weiterhin als Fehler gemeldet.
- **AC-7:** Given eine Trip-Konfiguration, deren `display_config.metrics` ungültige Einträge enthält (doppelter `temperature`-Eintrag erst aus, dann an; oder nur ungültige Einträge) / When der Prüfer entscheidet, ob ein Alarm dieser Metrik zulässig ist / Then entscheidet er genauso wie das Produkt mit dem echten Lader (Test mit Lader und `alarmfaehige_felder` als Orakel).
- **AC-8:** Given die bestehenden Prüfer-Tests und die bisher angenommenen Mails mit Werten abseits der Farbgrenzen / When die Tests laufen / Then bleiben alle grün; kein bisher erkannter Fehlerfall wird stumm angenommen.

## Was darf sich nicht ändern

- Keine Änderung an den Alarm-Mails, am Renderer oder an `src/services/ampel_alarm.py`.
- Der Prüfer importiert keinen Produkt-Code (eigenständige Gegenprüfung).
- Andere Prüfungen des Validators (Form, Aktivierung, Abgleich Text/HTML) bleiben unverändert.

## Nicht dabei

- Produktfrage „stärkste Stunde 01:00 außerhalb des gemeldeten Abschnitts“ (eigenes Issue).

## Klarstellungen (Tech Lead, 2026-12-25, Phase 6)

- **AC-8 und Grenzfälle:** Fünf bestehende Fälle in `tests/tdd/test_deviation_alert_mail_validator.py`
  (Böen →57→50 und 32→35, Temperatur →−4,0→−3,1, f015 Tageshöchst und UV) liegen an Farbgrenzen und
  bildeten die alte Annahme „Farbe exakt aus dem angezeigten Wert, ohne Puffer“ ab. Sie fallen nicht unter
  AC-8 („abseits der Farbgrenzen“) und werden auf die Grenze des Produkts umgeschrieben, je mit Exit-0- und
  Exit-1-Gegenstück; Fälschungen nutzen Farbpaare, die das Produkt im Rundungsbereich nie liefert (grün → rot).
- **AC-5 vs. Lösungsweg:** Ein Rücksprung zählt nur dann als Übergang über Mitternacht, wenn die Uhr um
  mindestens 12 h zurückgeht; sonst ist er Unordnung (10:00, 08:00, 09:00 bleibt Fehler).

## Test Plan

1. Kern-Tests des Prüfers mit den Fällen aus AC-1 bis AC-7 (deterministisch, ohne Netz).
2. Staging-Abnahme: echte Alarm-Mail an einer Farbgrenze im Testpostfach, Prüfer Exit 0 (nachgelagert).

## Definition of Done

- AC-1 bis AC-8 durch Kern-Tests belegt, Tests zuerst rot, dann grün.
- Bestehende Prüfer-Tests grün; alle CI-Checks grün.
- Staging-Abnahme: echte Alarm-Mail an einer Farbgrenze vom Prüfer angenommen (nachgelagert).

## Inline-Test (wird während Implementierung geschrieben)

- [ ] Farbgrenze mit Produkt-Orakel (AC-1 bis AC-3)
- [ ] Mitternacht und echte Unordnung (AC-4, AC-5)
- [ ] Einzel-Karte „Temp“ DE/EN (AC-6)
- [ ] Ungültige Metrik-Einträge gegen echten Lader (AC-7)
