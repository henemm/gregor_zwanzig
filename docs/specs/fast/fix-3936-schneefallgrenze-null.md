---
entity_id: fix_3936_schneefallgrenze_null
type: fast
created: 2026-12-23
updated: 2026-12-23
status: implemented
issue: 3936
epic: 2791
parent_issue: 2799
workflow: fix-3936-schneefallgrenze-null
adr: [ADR-0095, ADR-0127]
supersedes: []
---

# Mini-Spec: Schneefallgrenze 0 heißt überall „kein Wert“ (#3936)

## Approval

- [ ] Approved

## Purpose

Eine Schneefallgrenze von 0 bedeutet „kein Wert“ (`NULL_KEIN_WERT`, ADR-0127). Kachel, Stundentabelle der Trip-Mail,
Telegram und SMS beachten das seit #3926. Der Mehrtages-Ausblick und die Stundentabelle der Orte-Mail lesen die 0 noch
als echte Höhe: Eine einzelne Stunde ohne Wert verdeckt dann die echte kritische Stunde. Dazu kommen zwei Randbefunde
an denselben Stellen: abgeschnittene statt gerundete Höhen in der Trip-Kachel und eine Lücke in den Mail-Prüfern.

## Sichtbare Änderungen

Kein neues Aussehen, nur richtige Werte; daher keine Vorschau.

1. **Mehrtages-Ausblick (Trip und Orte):** Beispiel Ort 1800 m, 10 Uhr = 0, 12 Uhr = 1500 m, sonst 2900 m:
   bisher „0 m“ ungefärbt, neu „1500 m“ orange. Alle Stunden 0: „–“ statt „0 m“, ungefärbt.
2. **Stundentabelle der Orte-Mail (HTML und Klartext):** „–“ statt „0“.
3. **Trip-Mail, Kacheln beider Grenzen:** gerundet wie Telegram und SMS (2399,6 m: „2.400“ statt „2.399“).
4. **Änderungsalarm Schneefallgrenze:** Ein Wechsel zwischen „kein Wert“ und einer Höhe zählt nicht mehr als
   Änderung um diese Höhe. Eine echte Änderung über der Schwelle meldet weiter.

## Scope

**App (5 Python-Dateien, ca. ±40 Zeilen):**

1. `src/services/weather_metrics.py`: `_compute_snowfall_limit` bildet das Minimum nur aus Werten, die gerundet über 0
   liegen; ohne solchen Wert `None`.
2. `src/services/aggregation.py`: dieselbe Regel für `summary.snowfall_limit`.
3. `src/output/renderers/compare_outlook_metric_ids.py`: `_outlook_text` (Ausblick-Zelle Trip und Orte, geht nicht über
   `format_value`) liefert für Größen aus `NULL_KEIN_WERT` bei gerundet <= 0 „–“.
4. `src/output/metric_format.py`: `format_value` liefert für Größen aus `NULL_KEIN_WERT` bei gerundet <= 0 „–“
   (wirkt auf Orte-Stundenzelle und Abruf-Antworten).
5. `src/output/renderers/email/helpers.py`: `_pille_bezug` rundet statt abzuschneiden.

**Prüfer:** `.claude/hooks/briefing_mail_validator.py` und `.claude/hooks/email_spec_validator.py` melden eine getönte
Zelle „–“ in den Spalten bzw. Zeilen Nullgrad- und Schneefallgrenze, auch bei bekannter Höhe.

**Bestehende Tests umschreiben:** `test_2799_s7b2e_ausblick.py` (zwei Tests schreiben „0 m“ fest) und die Zeilen
`snowfall_limit` mit Werten bis 0,4 in `format_value_severity_grid.tsv`.

**Geprüft, ohne Änderung:** `comparison_engine.py` bildet `snowfall_limit_min/max/avg` ebenfalls samt 0, aber keine
Ausgabe liest diese Felder. `forecast_capture.py` schreibt den Tageswert nur mit; er wird mit der Korrektur in
`weather_metrics.py` richtig (bei fehlendem Wert leer statt 0), eine eigene Änderung braucht es nicht.

**Nicht dabei:** eine Quelle, die Werte liefert (#3941); Testschwäche 23–24 Uhr UTC (#3937).

**Alternative, verworfen:** nur im Ausblick filtern. Dann bliebe der Tageswert für Änderungsalarm und mitgeschriebene
Vorhersagen falsch. ADR-0127 müsste dafür nicht fallen, die Regel stünde aber an einer Stelle mehr.

## Acceptance Criteria

- **AC-1:** Given ein Ort auf 1800 m mit Schneefallgrenze 0 um 10 Uhr, 1500 m um 12 Uhr und sonst 2900 m / When die
  Orte-Mail mit Mehrtages-Ausblick entsteht / Then zeigt der Ausblick in HTML und Klartext „1500 m“, im HTML orange.
- **AC-2:** Given eine Trip-Etappe mit höchster Stelle 1800 m und demselben Stundenverlauf / When das Trip-Briefing mit
  Ausblick über den echten Weg von Stundenwerten zu Tageswert entsteht / Then zeigt der Ausblick „1500 m“ in orange.
- **AC-3:** Given eine Schneefallgrenze, die in allen Stunden 0 ist / When Trip-Briefing und Orte-Mail entstehen / Then
  steht in beiden Ausblicken und in der Orte-Stundentabelle (HTML und Klartext) „–“, nie „0 m“ oder „0“, nie gefärbt.
- **AC-4:** Given eine Nullgradgrenze von 0 m / When dieselben Ausgaben entstehen / Then bleibt sie ein echter Wert mit
  „0 m“ bzw. „0“ und trägt bei bekannter Höhe die rote Ampelfarbe.
- **AC-5:** Given eine frühere Vorhersage mit Schneefallgrenze 2400 m und eine neue mit einer Stunde 0 und sonst 2400 m
  / When der Änderungsalarm vergleicht / Then meldet er keine Änderung, ebenso wenig bei einer neuen Vorhersage mit lauter Stunden 0; eine echte Änderung auf 2100 m meldet er weiter.
- **AC-6:** Given Nullgrad- und Schneefallgrenze mit Bruchwert 2399,6 m / When Trip-Mail, Telegram und SMS entstehen /
  Then nennen alle 2400 m (Kachel „2.400“), keine 2399.
- **AC-7:** Given eine sonst korrekte Trip- bzw. Orte-Mail, in der eine Zelle „–“ der Schneefallgrenze bei bekannter
  Höhe getönt ist / When der zugehörige Mail-Prüfer läuft / Then meldet er einen Befund; ungetönt meldet er keinen.

## Test Plan

Neue Datei `tests/tdd/test_3936_schneefallgrenze_null.py`, zuerst rot für AC-1, AC-2, AC-3, AC-5, AC-6, AC-7; AC-4 ist
Regressionsschutz. `aggregation.py` bekommt einen Test mit 0 neben echten Werten, die mitgeschriebene Vorhersage
(`forecast_capture.py`) einen mit 0 neben echten Werten und einen mit lauter 0.
Staging: beide Mails mit Ausblick zustellen und prüfen. Eine Schneefallgrenze mit Wert ist dort nicht zu sehen (#3941);
das belegen die Kern-Tests mit gestellten Wetterdaten.

## Definition of Done

- AC-1 bis AC-7 durch Kern-Tests belegt, zuerst rot, dann grün; bestehende Tests der berührten Stellen grün.
- Gegenprüfung samt Mutationsprobe ohne offenen Befund.
- Auf Staging Trip- und Orte-Mail zugestellt, beide Prüfer Exit 0; danach live mit bestandenem Selbsttest, Issue zu.

## Klarstellungen

- **2026-12-23, AC-6:** Die Stundenspalten der Trip-Mail und von Telegram geben Bruchwerte bisher ungerundet aus
  (`fmt_val` in `email/helpers.py`, Datei bereits im Umfang). Sie runden für beide Grenzen ebenfalls auf ganze Meter.
- **2026-12-23, AC-6 im Änderungsalarm:** Der Stundenblock des Alarms (Mail und Telegram) nutzt dieselbe Zellregel und
  nennt die Schneefallgrenze damit ebenfalls in ganzen Metern („2600“ statt „2600,0“). Die Vergleichsstände aus #3713
  und #3794 werden genau an diesen Zahlen von Hand nachgezogen, nicht neu erzeugt; alles andere bleibt byte-gleich.
- **2026-12-23, Werte zwischen 0 und 0,5 m:** Tageswert und Text behandeln sie als „kein Wert“ (gerundet <= 0). Die
  Färbung und die Kachel-/Kurzformen aus #3926 prüfen weiter `<= 0` ohne Rundung. Das Datenmodell führt die
  Schneefallgrenze in ganzen Metern, die Quellen liefern keine Bruchwerte; ein Umbau von fünf weiteren Dateien lohnt nicht.
- **2026-12-23, AC-7:** gilt für Stundentabellen und Orte-Übersicht. Die Tönung im Ausblick prüfen die Mail-Prüfer
  bisher für keine Größe; dort belegen die Kern-Tests zu AC-3 die ungefärbte Zelle.
