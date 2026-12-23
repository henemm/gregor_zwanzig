# Adversary Dialog — feat-3926-schalter-grenzen
Spec: docs/specs/fast/feat-3926-schalter-grenzen.md
Datum: 2026-12-22 22:13

## Checkliste
- [x] **AC-1:** Given ein Trip mit Vorlage Alpen-Trekking, höchste Stelle 2400 m, Nullgradgrenze 2350–2800 m und Schneefallgrenze 1850–2300 m / When die Trip-Mail (HTML, Klartext, Kompakt; DE und EN) erzeugt wird / Then ist die 0°-Linie orange, die neue Kachel Schneefallgrenze rot, beide nennen nur Höhen über dem Meer und die kritische Stunde `09:00`, dieselbe wie Telegram
  - Beweis: BELEGT. test_ac1_* (HTML, Klartext, Kompakt, DE/EN, exakter Text und Ton) grün; Sonde: kritische Stunde wandert mit (4, 5, 6, 7, 13, 18, 19 Uhr), ausserhalb des Tagesfensters (3, 21, 22 Uhr) keine. M01, M05, M07, M29 bis M32 gefangen.
- [x] **AC-2:** Given derselbe Trip / When Telegram erzeugt wird / Then tragen beide Grenzen in „Auf einen Blick“ ihren Ampelpunkt, stehen unter „Achtung“ und der Datenhinweis lautet `0°C-Grenze 2350 m · Schneefallgrenze 1850 m`
  - Beweis: BELEGT. test_ac2_* exakt; Sonde: Ampelpunkt, Achtung, Datenhinweis. M01, M11 gefangen.
- [x] **AC-11:** Given Trips mit Vorlage Alpen-Trekking (tiefer Wert kritisch) und Skitouren (hoher Wert kritisch), dazu ein unkritischer Tag und eine Etappe ohne Höhe / When Trip-Mail und Telegram desselben Briefings erzeugt werden / Then nennen Kachel und „Auf einen Blick“ für beide Grenzen dieselbe Uhrzeit, an unkritischen Tagen und ohne Höhe beide keine
  - Beweis: BELEGT. test_ac11_* und Sonde mit Bruchwerten: Kachel und Telegram nennen dieselbe Stunde. M06, M08 gefangen.
- [x] **AC-3:** Given Orte auf 1200 m, 2100 m und 2600 m mit demselben Wetterverlauf / When Orte-Mail und Orte-Telegram erzeugt werden / Then zeigen alle dieselbe Zahl, ungefärbt am Talort, gelb bzw. orange an der Hütte und orange bzw. rot am Gipfel
  - Beweis: BELEGT. test_ac3_* (drei Orte, zwei Nutzer mit gleicher Ortskennung). M02, M22, M25 gefangen.
- [x] **AC-4:** Given eine Etappe oder ein Ort ohne bekannte Höhe / When alle vier Kanäle erzeugt werden / Then steht die Höhe über dem Meer ungefärbt da, ohne Hinweistext, Stern oder Warnzeile
  - Beweis: BELEGT. test_ac4_* (vier Kanäle, DE/EN). M36, M24 gefangen.
- [x] **AC-5:** Given Trip und Ort mit derselben Höhe, Vorlage und demselben Verlauf (Alpen-Trekking und Skitouren) / When E-Mail, Telegram, SMS und Premium-SMS erzeugt werden / Then nennen alle Kanäle dieselbe Zahl und die färbenden Kanäle dieselbe Stufe, bei Skitouren `FZ3300@9`
  - Beweis: BELEGT, Einschränkung F005 bei Bruchwerten. test_ac5_* und test_3934 ohne simulierten Schalter grün.
- [x] **AC-6:** Given ein Trip mit Etappen, deren höchste Stellen bei 1800 m und 2400 m liegen / When der Mehrtages-Ausblick erzeugt wird / Then wird jede Etappe gegen ihre eigene Höhe gefärbt, derselbe Wert kann verschiedene Farben tragen
  - Beweis: BELEGT. test_ac6_* (gleiche Zahl, zwei Stufen) und test_2799_s7b2e.
- [x] **AC-7:** Given eine Trip- oder Orte-Mail, in der eine Zelle falsch gefärbt, trotz unbekannter Höhe gefärbt oder in der alten relativen Form geschrieben ist / When der zuständige Validator mit der Konfiguration läuft / Then meldet er einen Befund, und bei der korrekten Mail (DE und EN) keinen
  - Beweis: BELEGT im Verhalten; Testlücken F001, F002, Randfall F004. Sonde Etappenhöhen 2400/3000/1800, 2401, 2399 ohne Befund, 2402 mit Befund.
- [x] **AC-8:** Given der umgelegte Stand / When nach Resten der relativen Anzeige gesucht wird / Then gibt es `bezug_rel_sms`, `fmt_bezug_wert`, `fmt_bezug_hinweis` und `geteilt.bezug.*` weder im Code noch im Katalog noch in den Validatoren
  - Beweis: BELEGT. test_ac8_* grün, Diff zeigt die Entfernung.
- [x] **AC-9:** Given Trips und Orte, die keine der beiden Grenzen gewählt haben / When alle vier Kanäle erzeugt werden / Then bleiben ihre Nachrichten byte-gleich zum Stand davor
  - Beweis: BELEGT. tests/golden ohne Änderung im Diff und grün.
- [ ] **AC-10 (nachgelagert):** Given der auf Staging ausgelieferte Stand / When echte Trip- und Orte-Mails (DE und EN), Telegram, SMS und Premium-SMS verschickt werden / Then bestehen beide Mail-Validatoren mit Konfiguration, und die vier Kanäle nennen dieselbe Zahl — NACHGELAGERT
  - Beweis: NACH AUSLIEFERUNG (nur auf Staging prüfbar), kein Befund.

## Dialog

### Runde 1
**Adversary:** Je AC eigener Beweis. Testlauf mit benannten Dateien (Ausgabe: `adversary-tests.txt`): 1505 bestanden, 0 fehlgeschlagen. Sonden gegen den echten Versandweg und die echten Validatoren.

Referenzdateien unter tests/fixtures: Kacheltext verliert "Max 04:00" (Punkt 1), Kachelton neutral zu grün (Punkt 1), Telegram neue Datenhinweis-Zeile (Punkt 2), HTML-Prüfsummen folgen dem Kacheltext. Die gelöschte Referenz und die Tests #3766/#3786 gehören zu entfernten Gegenständen. Verloren ging die Grenzzusicherung "±1 m passt, 2 m ist Befund" (F002).

Code reference: src/app/ampel.py:346 `"freezing_level", "snowfall_limit",`
Code reference: src/app/ampel.py:447 `if metric_id in NULL_KEIN_WERT and wert is not None and wert <= 0:`
Code reference: src/output/metric_format.py:192 `return ampel_stufe(ampel, metric_id, value)`
Code reference: src/output/renderers/email/helpers.py:1806 `if gelb_oder_schlechter(ampel, metric_id, werte[i]) else "")`
Code reference: src/output/renderers/narrow.py:760 `and not (metric_id in NULL_KEIN_WERT and r[key] <= 0)]`

Code reference: .claude/hooks/_soll_aus_konfiguration.py:976 `RELATIVE_METRIKEN = ("freezing_level", "snowfall_limit")`
Code reference: .claude/hooks/briefing_mail_validator.py:1282 `bezug = min(nah, key=lambda b: abs(mail - b))`
Code reference: .claude/hooks/email_spec_validator.py:1062 `return f"'{text}' getoent ({ist}) -- ohne Ortshöhe keine Tönung" if ist != "green" else None`

(Die drei Zitate zu den Prüfskripten hat die Hauptsitzung in Schritt 8c aus dem Bericht des Prüfers nachgetragen und gegen den gestagten Stand geprüft; der Prüfer konnte diese Pfade per Bash nicht schreiben.)

**Implementierer:** (nicht befragt, Kontext-Isolation)

### Runde 2
**Adversary:** Gezielte Verfälschungen ausschliesslich in einer Wegwerf-Kopie des gestagten Stands im Scratchpad; der Arbeitsordner wurde nie verfälscht. Basislauf der Kopie grün.

| Nr | Mutation | Ergebnis |
|---|---|---|
| M01 | beide Grenzen aus AMPEL_LESER | gefangen (AC-1) |
| M02 | nur Schneefallgrenze aus AMPEL_LESER | gefangen (AC-7 Orte) |
| M03 | Reihenfolge der Kachel-Weissliste getauscht | überlebt, äquivalent |
| M04 | snowfall_limit aus _PILL_CLASS2 | überlebt, äquivalent (Menge wird nirgends gelesen) |
| M05 | Uhrzeit immer | gefangen (AC-11) |
| M06 | Gleichstand: letzte Stunde | gefangen (AC-11) |
| M07 | Stunde des Höchstwerts | gefangen (AC-1) |
| M08 | Stunde des Tiefstwerts | gefangen (AC-11 Skitouren) |
| M09 | 0 = kein Wert in ampel_stufe entfernt | gefangen |
| M10 | dort <= 0 zu < 0 | gefangen |
| M11 | Telegram-Filter entfernt | gefangen |
| M12 | Telegram-Filter auch für Nullgradgrenze | ÜBERLEBT (F003) |
| M13 | severity_for wieder ohne ampel_stufe | gefangen |
| M14 | Grenzen aus den Validator-Ampelspalten | gefangen |
| M15 | Zuordnungstoleranz 10000 m | gefangen |
| M16 | Zuordnungstoleranz 0 m | ÜBERLEBT (F002) |
| M17 | Bezug = Höhe der Mail | ÜBERLEBT (F002) |
| M18 | Befund passt zu keiner Etappe entfernt | gefangen |
| M19 | Befund getönt ohne Etappe entfernt | gefangen |
| M20 | Formprüfung der Kachel nicht aufgerufen | gefangen |
| M21 | fullmatch zu match | gefangen |
| M22 | relative Metriken ohne Schneefall | gefangen |
| M23 | Kachelschlüssel Schneefall entfernt | gefangen |
| M24 | Orte: Farbe ohne Höhe erlaubt | gefangen |
| M25 | Orte: Farbvergleich entfernt | gefangen |
| M26 | Orte: Hinweis nicht prüfbar verschluckt | gefangen |
| M27 | Orte: Prüfung auch ohne Konfiguration | gefangen |
| M28 | DE-Katalog wieder mit Max | gefangen |
| M29 | EN-Katalog ohne Uhrzeit | gefangen |
| M30 | Kachelton immer neutral | gefangen |
| M31 | keine Kachel Schneefallgrenze | gefangen |
| M32 | Einzelwert als Spanne | gefangen |
| M33 | Trip: Abkürzung ohne Grenzspalten entfernt | gefangen |
| M34 | Trip: Bezug = höchste aller Etappen | ÜBERLEBT (F001) |
| M35 | rohe Abstände als Grenzen ohne Etappe | gefangen |
| M36 | Wächter bei unbekannter Höhe entfernt | gefangen |
| M37 | Klartext-Rückfall max. N m entfernt | gefangen |
| M38 | nur rote Zellen zählen als getönt | gefangen |
| M39 | Kachel rundet statt abzuschneiden | ÜBERLEBT (F005) |

**Implementierer:** (nicht befragt, Kontext-Isolation)

## Findings

Finding:
  id: F001
  severity: MEDIUM
  category: edge_case (Testlücke)
  description: Etappenzuordnung im Trip-Validator ist nicht mit verschieden hohen Etappen geprüft; Verhalten selbst korrekt.
  evidence: M34 überlebt. Fundstelle: Trip-Validator, _soll_bezug, Zeile 1282.
  remediation: Test mit Mail-Etappe, die nicht die höchste ist; korrekte Mail ohne Befund.

Finding:
  id: F002
  severity: MEDIUM
  category: edge_case (verlorene Zusicherung)
  description: Toleranz ±1 m ungeprüft; die bisherige Grenzprüfung wurde mit den Pillen-Tests entfernt.
  evidence: M16, M17 überleben. Sonde: 2399/2401 m ohne Befund, 2402 m mit Befund. Fundstelle: Trip-Validator, _soll_bezug, Zeile 1280.
  remediation: Test mit Konfigurationshöhe 2401 (kein Befund) und 2402 (Befund).

Finding:
  id: F003
  severity: LOW
  category: edge_case (Testlücke)
  description: Nullgradgrenze 0 m als echter Wert in Telegram ungeprüft; Verhalten korrekt.
  evidence: M12 überlebt. src/output/renderers/narrow.py:760
  remediation: Telegram-Zeile im Nullgrad-0-Test mitprüfen.

Finding:
  id: F004
  severity: LOW
  category: edge_case
  description: Getönte Zelle "–" (Schneefallgrenze ohne Wert) bei bekannter Höhe melden beide Validatoren nicht. Die Renderer erzeugen den Fall nicht.
  evidence: Sonde Trip und Orte: verfälschte Mail besteht. Fundstelle: Orte-Validator, _grenz_zellbefund, Zeilen 1063-1064.
  remediation: "–" als zwingend ungetönt prüfen.

Finding:
  id: F005
  severity: LOW
  category: edge_case
  description: Die Kachel schneidet ab (int), andere Stellen runden; 2399,6 m ergibt Kachel 2.399, Telegram und SMS 2400. Bestand schon vorher; nur mit nicht ganzzahligen Wetterwerten.
  evidence: src/output/renderers/email/helpers.py:1803; Sonde; M39 überlebt.
  remediation: round statt int.

## Nachtrag der Hauptsitzung (nach dem Verdict)

- F001, F002, F003 geschlossen: drei neue Tests in tests/tdd/test_3926_schalter_grenzen.py, jeder gegen seine Verfälschung rot gesehen (Bezug = höchste Etappe, Toleranz 0 m und 2 m, Null-Filter für die Nullgradgrenze). Nur Testcode geändert.
- M17 (Bezug = Höhe der Mail) wird hingenommen: innerhalb der erlaubten ±1 m unterscheidet sich das Ergebnis nur bei einem Stundenwert genau auf der Grenze.
- F004 (von keinem Renderer erzeugt) und F005 (bestand vorher, nur bei Bruchwerten) blockieren nicht.

## Herkunft der Vorbedingungen

| Vorbedingung im Test | Produktive Schreibstelle |
|---|---|
| stage_stats max_elevation_m | src/services/trip_report_scheduler.py:1429 |
| Wegpunkt elevation_m, Ort elevation_m | Nutzerdaten, Validator --konfig/--orte |
| Stundenwerte beider Grenzen | src/providers/openmeteo.py:511, src/providers/geosphere.py:878 |

## Verdict

═══════════════════════════════════════
VERDICT: VERIFIED
═══════════════════════════════════════
Kein Fehler im Verhalten der ausgelieferten Nachrichten gefunden.
Tests: 1505 passed, 0 failed
Regressions: keine gefunden
Checklist: 10/10 vor Auslieferung prüfbare Punkte belegt, AC-10 nach Auslieferung
Offen, nicht blockierend: F001, F002 (MEDIUM, Testlücken), F003 bis F005 (LOW)

## Geprüfte Dateien

- sha256:bdf1bb5e1e4fb27208457647ffd7a4b47fed627d7961b6b8869b4ac2bae95e24  .claude/hooks/_soll_aus_konfiguration.py
- sha256:658bcc57cd78d28ce6ab9282c0e544991abee87222f89bd1f1c94d9e41975890  .claude/hooks/briefing_mail_validator.py
- sha256:f8c9b66a661699686862c5df113cd31db5a60e21c0b3ca71c917a77a49daa6d3  .claude/hooks/email_spec_validator.py
- sha256:222736e93e82a9e3d196d7d9770076b2b01d89cd553c5a5808535b963ea36cfe  src/app/ampel.py
- sha256:4205710444e0a3262d2d4b9d990b5b37bd28a6be9b89ed79d86e72f16f14c4a0  src/output/metric_format.py
- sha256:c8c80a2ade9aeb47ca3a081980abe5571bf8bafe8c44362b11e540101b084c61  src/output/renderers/email/helpers.py
- sha256:d8462474abd6258926238c47306dabff9121c35df525533dfae006f898649cac  src/output/renderers/narrow.py

## Prüfbasis

- base: c95faf875adfd0db7012b002b4ecd9b2754e2a36
- blob:b967f33cfaa827af52195eb2681b1ce98bdbbc83  .claude/hooks/_soll_aus_konfiguration.py
- blob:e7c1932fc4f1c12b9e3d4d1826d458d2d410c150  .claude/hooks/briefing_mail_validator.py
- blob:0b8c98b3bfd791dab0906f3a4985474f5a0fc43d  .claude/hooks/email_spec_validator.py
- blob:9cc8fa84933d28173f0258df595fd9553c1da72b  src/app/ampel.py
- blob:72dd232361f3569e0a33c588fe7037de07856446  src/output/metric_format.py
- blob:c2f98d6965f1ed95465e7dee4b8fbaab6f57641f  src/output/renderers/email/helpers.py
- blob:34db0475f3bc7413dd57cff190c1bbbaa709d68d  src/output/renderers/narrow.py
- fp:1f2918ee92c627b90e03ca9ebb23a50753814ca04bdb78686d20414fecdfe900  .claude/hooks/_soll_aus_konfiguration.py
- fp:a1bd7a6c481215e43b01cd3eacb5f3bf4edad23b81c16f01bc3bed727a247f72  .claude/hooks/briefing_mail_validator.py
- fp:59e1c15d013ba7751a257f5a37aa56bdeef0c505f4e30dd9cd5bdd62d73f034c  .claude/hooks/email_spec_validator.py
- fp:e6951d5f5451e2db30567d6806abb8c9f5c21f28afccef6de6f79e8836295a65  src/app/ampel.py
- fp:5d81eee5af3ae17d37bb419cd918d7323e5b7044772440094c3b9f460d82366b  src/output/metric_format.py
- fp:ca7b335910c241a0d63caebf5400ed935b96097a23c64967c3e74e500ba973f7  src/output/renderers/email/helpers.py
- fp:d6e74d214e7b08a68962f58580c6dff0197f75ac6f10f11538e6f600457643d3  src/output/renderers/narrow.py

## Geprüfte Dateien

- sha256:bdf1bb5e1e4fb27208457647ffd7a4b47fed627d7961b6b8869b4ac2bae95e24  .claude/hooks/_soll_aus_konfiguration.py
- sha256:658bcc57cd78d28ce6ab9282c0e544991abee87222f89bd1f1c94d9e41975890  .claude/hooks/briefing_mail_validator.py
- sha256:f8c9b66a661699686862c5df113cd31db5a60e21c0b3ca71c917a77a49daa6d3  .claude/hooks/email_spec_validator.py
- sha256:222736e93e82a9e3d196d7d9770076b2b01d89cd553c5a5808535b963ea36cfe  src/app/ampel.py
- sha256:4205710444e0a3262d2d4b9d990b5b37bd28a6be9b89ed79d86e72f16f14c4a0  src/output/metric_format.py
- sha256:c8c80a2ade9aeb47ca3a081980abe5571bf8bafe8c44362b11e540101b084c61  src/output/renderers/email/helpers.py
- sha256:d8462474abd6258926238c47306dabff9121c35df525533dfae006f898649cac  src/output/renderers/narrow.py

## Prüfbasis

- base: c95faf875adfd0db7012b002b4ecd9b2754e2a36
- blob:b967f33cfaa827af52195eb2681b1ce98bdbbc83  .claude/hooks/_soll_aus_konfiguration.py
- blob:e7c1932fc4f1c12b9e3d4d1826d458d2d410c150  .claude/hooks/briefing_mail_validator.py
- blob:0b8c98b3bfd791dab0906f3a4985474f5a0fc43d  .claude/hooks/email_spec_validator.py
- blob:9cc8fa84933d28173f0258df595fd9553c1da72b  src/app/ampel.py
- blob:72dd232361f3569e0a33c588fe7037de07856446  src/output/metric_format.py
- blob:c2f98d6965f1ed95465e7dee4b8fbaab6f57641f  src/output/renderers/email/helpers.py
- blob:34db0475f3bc7413dd57cff190c1bbbaa709d68d  src/output/renderers/narrow.py
- fp:1f2918ee92c627b90e03ca9ebb23a50753814ca04bdb78686d20414fecdfe900  .claude/hooks/_soll_aus_konfiguration.py
- fp:a1bd7a6c481215e43b01cd3eacb5f3bf4edad23b81c16f01bc3bed727a247f72  .claude/hooks/briefing_mail_validator.py
- fp:59e1c15d013ba7751a257f5a37aa56bdeef0c505f4e30dd9cd5bdd62d73f034c  .claude/hooks/email_spec_validator.py
- fp:e6951d5f5451e2db30567d6806abb8c9f5c21f28afccef6de6f79e8836295a65  src/app/ampel.py
- fp:5d81eee5af3ae17d37bb419cd918d7323e5b7044772440094c3b9f460d82366b  src/output/metric_format.py
- fp:ca7b335910c241a0d63caebf5400ed935b96097a23c64967c3e74e500ba973f7  src/output/renderers/email/helpers.py
- fp:d6e74d214e7b08a68962f58580c6dff0197f75ac6f10f11538e6f600457643d3  src/output/renderers/narrow.py
