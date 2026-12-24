---
entity_id: feat_3945_alarm_schnee_nacht
type: fast
created: 2026-12-23
updated: 2026-12-23
status: implemented
issue: 3945
epic: 2791
parent_issue: 2799
workflow: feat-3945-alarm-schnee-nacht
adr: [ADR-0009, ADR-0021, ADR-0056, ADR-0095, ADR-0106]
supersedes: []
---

# Mini-Spec: Alarm bei Schneehöhe und Nacht-Tiefsttemperatur nach Farbwechsel (#3945, S7c2)

## Approval

- [ ] Approved

## Purpose

Die Briefings färben Schneehöhe und Nacht-Tiefsttemperatur seit S7a3 nach der Vorlage. Verschlechtern sich beide nach
dem Briefing, bleibt das bisher unbemerkt. Künftig alarmieren sie nach Farbwechsel, mit denselben Grenzen wie die
Briefings. Teil-Spec der freigegebenen Gesamt-Spec `docs/specs/modules/feat_2799_s7_ampel_weitere.md`
(AC-15 Alarmteil, AC-16, AC-24).

## Sichtbare Änderungen

1. **Schneehöhe** (Trips und Orts-Vergleich): Alarm, wenn sie unter die Grenze „Alarm ab“ der Vorlage fällt,
   Entwarnung beim Anstieg darüber. Grenzen haben nur Skitouren (15/30/50 cm) und Wintersport (10/20/40 cm); alle
   anderen Vorlagen melden nie. Werte gibt es nur im Alpenraum (SNOWGRID), sonst kommt kein Alarm.
2. **Nacht-Tiefsttemperatur** (nur Trips): eigener Alarm für die Nacht am Etappenziel, vom Ende des Tagesfensters
   (Vorgabe 19:00 Uhr, bei späterer Ankunft ab der Ankunft) bis 06:00 Uhr des Folgetags, derselbe Wert wie im Briefing. Skitouren hat Grenzen auf beiden Seiten und meldet auch eine zu warme
   Nacht. Wintersport, Radtour und Wassersport melden nie. Geprüft wird
   auch nach der Ankunft, bis die Nacht beginnt (Ende des Ziel-Abschnitts, Vorgabe 20:00 Uhr, bei späterer Ankunft
   eine Stunde danach). Dieselbe Grenze gilt für alle Farb-Alarme (PO-Entscheidungen 08.08. und 17.08.2026, ADR-0035,
   #1584, #1599).
3. Beide alarmieren nur, wenn die Metrik im Reiter Wetter an ist.
4. Es gelten die zwei Regeln aller Farb-Alarme (ADR-0106): Puffer an der Schwelle (D5; Schneehöhe 2 cm, Nacht 1 °C wie
   die übrigen Temperaturen) und erneuter Alarm bei großem Sprung zum Schlechteren im Alarmbereich (D1; Schneehöhe
   10 cm wie die Vorgabe im Metrik-Katalog, Nacht wie die Tiefsttemperatur, Spalte „standard“).
5. Text wie bei den übrigen Farb-Alarmen in allen vier Kanälen, SMS-Kürzel `SD` und `N` wie im Briefing. Beide ohne
   Stundenzeilen und ohne „stärkste Stunde“: Die Schneehöhe ist ein Messwert ohne Verlauf, und die Stunden des
   Abschnitts sind Tagesstunden, nicht die Nacht.

## Scope

**Teil 1, Schneehöhe:**
1. `src/services/ampel_alarm.py`: Feld `snow_depth_cm`, Seite „unten“, Aktivierung über die Metrik selbst (wie UV,
   kein neuer `AlertMetric`), Puffer 2,0, Sprung 10,0.
2. Abruf mit Schneehöhe nur, wenn `alarmfaehige_felder` sie für dieses Abo prüft, sonst wie bisher ohne:
   `trip_alert.py`, `compare_location_weather_source.py` samt beider Aufrufer (Alarm-Lauf `compare_alert.py`, Anker beim
   Briefing `scheduler_dispatch_service.py`). Anker und Prüfung nutzen dieselbe Entscheidung.

**Teil 2, Nacht-Tiefsttemperatur:**
1. `src/app/models.py`: neues Summary-Feld `temp_night_min_c` (Vorgabe `None`), gesetzt nur am letzten Abschnitt.
   Alte Schnappschüsse ergeben `None`, also keinen Alarm bis zum nächsten Briefing.
2. `trip_report_scheduler.py`: Wert beim Briefing-Schnappschuss setzen, gerechnet nur über `night_temp_min_c`.
3. `trip_alert.py`: frischer Wert über `fetch_night_weather`, nur wenn die Größe geprüft wird und der letzte Abschnitt
   noch frisch vorliegt; ohne Schneeabruf, mit Vorrang und Herkunft des Alarmabrufs. Scheitert der Nachtabruf, laufen
   die übrigen Größen normal weiter.
4. `ampel_alarm.py`: Feld `temp_night_min_c`, Seite „beide“. Beide Seiten nehmen den einen Nachtwert, nie die
   Stundenreihe des Abschnitts. Puffer 1,0, Sprung wie `TEMPERATURE_MIN`.
5. `metric_catalog.py`: Zuordnung Feld zu Metrik, Alarmname DE/EN; Briefing-Pillen und Tabellenspalten bleiben gleich.

**Beide Teile:**
- Der rollierende Alarm-Anker behält den bisherigen Wert, wenn der frische fehlt. Sonst wäre die Größe nach einem Alarm
  einer anderen Metrik bis zum nächsten Briefing stumm.
- `src/output/renderers/alert/`: keine Stundenzeilen, keine Stunde, SMS-Kürzel.
- Prüfer `.claude/hooks/deviation_alert_mail_validator.py` und Staging-Anker `staging_weather_anchor.py` kennen beide.

**Nicht dabei:** Abbau der Δ-Reste (#3946), Reiter Wetter (#3947), Alarm für die Nacht im Orts-Vergleich (die Größe gibt
es dort nicht), gefühlte Nacht-Temperatur.

**Umfang:** Mehr als fünf Produktivdateien, weil Abruf, Anker und Darstellung zusammengehören; höchstens 250 Zeilen
App-Code. Teil 1 und Teil 2 sind getrennte Commits.

## Verworfene Alternative

Die ganze Nachtreihe im Schnappschuss speichern statt eines Werts: Damit wären Stundenzeilen für die Nacht möglich, die
Datei würde aber größer, und der Alarm braucht nur den einen Wert. Keine ADR müsste dafür kippen.

## Acceptance Criteria

- **AC-1:** Given ein Trip mit Vorlage Skitouren und aktiver Schneehöhe / When sie von 35 cm (gelb) auf 25 cm (orange) fällt / Then kommt genau ein Alarm mit Stufe orange auf allen vier Kanälen, und ein zweiter Lauf mit gleichem Wert meldet nichts
- **AC-2:** Given der gemeldete Alarm aus AC-1 / When die Schneehöhe auf 31 cm steigt / Then kommt wegen des Puffers noch keine Entwarnung, bei 35 cm kommt sie
- **AC-3:** Given Vorlage Allgemein oder eine im Reiter Wetter abgewählte Schneehöhe / When sie von 35 cm auf 5 cm fällt / Then kommt kein Alarm, und der Alarmabruf fragt die Schneehöhe gar nicht erst ab
- **AC-4:** Given ein Orts-Vergleich mit Vorlage Skitouren, aktiver Schneehöhe und zwei Orten / When sie nur am ersten Ort von 35 cm auf 25 cm fällt / Then nennt der Alarm nur den ersten Ort, und der Vergleichswert stammt aus dem Briefing-Anker, der die Schneehöhe jetzt mitspeichert
- **AC-5:** Given Vorlage Wandern und eine Nacht-Tiefsttemperatur von −1 °C (gelb) im Briefing / When der frische Wert −4 °C (orange) ist / Then kommt ein Alarm „Nacht“ mit Stufe orange auf allen vier Kanälen, getrennt von der Tiefsttemperatur am Tag; steigt sie danach auf 1 °C, kommt die Entwarnung
- **AC-6:** Given Vorlage Skitouren und eine Nacht-Tiefsttemperatur von −3 °C (grün) / When sie auf 3 °C (orange, zu warm) steigt oder auf −20 °C (orange, zu kalt) fällt / Then kommt je ein Alarm mit Stufe orange
- **AC-7:** Given Vorlage Wintersport mit Alarm ab „nie“ oder eine abgewählte Nacht-Tiefsttemperatur / When sie von −1 °C auf −30 °C fällt / Then kommt kein Alarm, und es gibt keinen zusätzlichen Nachtabruf
- **AC-8:** Given eine Etappe, deren Tagesstunden kälter oder wärmer sind als die Nacht / When der Nacht-Alarm auslöst / Then nennt er genau den Nachtwert, den das Briefing mit denselben Daten zeigt, ohne Stundenzeilen und ohne Uhrzeit des Tages
- **AC-9:** Given ein Schnappschuss von vor dieser Änderung oder ein gescheiterter Schnee- oder Nachtabruf / When der Alarm-Lauf prüft und zugleich die Böen in den Alarmbereich steigen / Then alarmieren nur die Böen, ohne Fehler im Lauf
- **AC-10:** Given ein gescheiterter Nachtabruf in einem Lauf, der wegen Böen alarmiert hat / When im nächsten Lauf die Nacht-Tiefsttemperatur von −1 °C auf −4 °C gefallen ist / Then kommt der Nacht-Alarm, weil der bisherige Vergleichswert erhalten blieb; dasselbe gilt für die Schneehöhe
- **AC-11:** Given zwei Nutzer mit gleicher Vorlage Skitouren und verschiedenen Trips / When die Schneehöhe nur beim ersten von 35 cm auf 25 cm fällt / Then bekommt nur der erste Nutzer an seine eigenen Empfänger einen Alarm; dasselbe gilt für die Nacht-Tiefsttemperatur
- **AC-12:** Given ein ausgelöster Alarm für eine der beiden Größen / When die Nachricht in DE und EN erzeugt wird / Then heißen die Größen „Schneehöhe“ / „Snow depth“ in cm und „Nacht“ / „Night“ in °C, in SMS und Premium-SMS `SD` und `N`, und der Alarm-Mail-Prüfer besteht gegen die zugestellte Staging-Mail
- **AC-15:** Given ein Trip mit Vorlage Wandern, Ankunft um 15:00 Uhr und Vorgabe-Tagesfenster / When die Nacht-Tiefsttemperatur um 18:30 Uhr von −1 °C auf −4 °C gefallen ist / Then kommt der Alarm, nach dem Ende des Ziel-Abschnitts um 20:00 Uhr kommt keiner mehr
- **AC-16:** Given eine bereits gemeldete rote Nacht-Tiefsttemperatur von −10 °C (Vorlage Wandern) / When sie um weniger als die Sprung-Schwelle der Tiefsttemperatur fällt / Then kommt kein weiterer Alarm, ab dieser Schwelle kommt „weiter rot“ als erneuter Alarm
- **AC-13:** Given eine bereits gemeldete rote Schneehöhe von 14 cm / When sie auf 8 cm fällt / Then kommt kein weiterer Alarm, bei 4 cm (10 cm tiefer) kommt „weiter rot“ als erneuter Alarm
- **AC-14:** Given ein Trip mit aktiver Nacht-Tiefsttemperatur und Schneehöhe / When das Briefing nach dieser Änderung erzeugt wird / Then ist es in allen vier Kanälen unverändert

## Klarstellungen

- **Nachtbeginn bei später Ankunft (Punkt 2):** Liegt die Ankunft nach dem Tagesfenster, beginnt die Nacht eine Stunde
  nach der Ankunft, wie im Briefing (`display_end_time`, #1599). „Ab der Ankunft“ ist so zu lesen; maßgeblich ist
  „derselbe Wert wie im Briefing“.
- **AC-12, Alarm-Mail-Prüfer:** Der Prüfer wird in #3951 geändert, beide Änderungen gehen gemeinsam auf Staging. Die
  zugestellte Mail wird dort danach geprüft.
- **Merker ohne Datum:** Dass ein gemeldeter Wert ohne neues Morgen-Briefing am nächsten Etappentag weitergilt, besteht
  für alle Farb-Alarme schon vor dieser Änderung und wird in #3952 behoben.

## Test Plan

- Kern (pytest, ohne Netz): AC-1 bis AC-16 über die echte Alarm-Auswertung, den echten Schnappschuss (Speichern und
  Laden) und die Texte aller vier Kanäle.
- Mutationen: Nachtwert aus `temp_min_c`, Seite „beide“ nur einseitig, Abruf immer ohne Schnee, Anker überschreibt mit
  leerem Wert, Stundenzeilen der Nacht aus der Tagesreihe, Ort 1 für alle Orte.
- Staging: Alarm-Mail für die Nacht-Tiefsttemperatur (Trip) und die Schneehöhe (Trip oder Ort im Alpenraum) über den
  Staging-Anker. Liefert SNOWGRID dort keinen Wert, zählen für die Schneehöhe die Kern-Tests.

## Risiken

- Zusätzliche Abrufe: je Alarm-Lauf höchstens ein Nachtabruf je Trip und ein Schneeabruf je Punkt, beide nur bei
  geprüfter Größe und über den vorhandenen Zwischenspeicher.
- Die Schneehöhe ist ein täglicher Messwert; ein Alarm kommt daher höchstens so aktuell wie die Quelle.
- Ein neuer Katalogeintrag für die Nacht darf keine Briefing-Pille und keine Spalte erzeugen (AC-14).

## Definition of Done

- [ ] Alle ACs grün, Mutations-Gegenprobe bestanden, alle 6 CI-Checks grün.
- [ ] Alarm-Mail-Prüfer grün gegen Staging, Produktion ausgeliefert, Selbsttest Exit 0, Issue #3945 geschlossen.
