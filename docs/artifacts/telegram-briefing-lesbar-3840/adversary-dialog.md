# Adversary Dialog — telegram-briefing-lesbar-3840
Spec: docs/specs/modules/telegram_orte_lesbar_3840.md
Datum: 2026-12-13 07:26

## Checkliste
- [x] **Input:** Orte-Abo mit Stundenverlauf-Auswahl, Ausblick-Auswahl und amtlicher Warnung; Wetterdaten des Nutzers.
- [x] **Output:** Je Ort-Nachricht: Hauptwerte, sichtbarer Stundenverlauf, Vortag-Zeile, aufklappbarer Block mit gedrehtem Ausblick und `Warnquelle: ...`. Alle `<pre>`-Zeilen haben hoechstens 32 Zeichen, jede Nachricht hoechstens 4096.
- [x] **Side effects:** Keine neuen Berechtigungen, keine neuen Abhaengigkeiten, keine geaenderten Speicher-Schluessel. Das Trip-Telegram mit Ausblick-Auswahl aendert seine Ausblick-Form mit.
- [x] **AC-1:** Given ein Orte-Abo mit eingeschaltetem Stundenverlauf und Stundendaten / When die Telegram-Langform versendet oder in der Vorschau gebaut wird / Then steht in jeder Ort-Nachricht sichtbar (nicht im aufklappbaren Block) unter den Hauptwerten und vor der Vortag-Zeile die Ueberschrift "Stundenverlauf (Ortszeit)" mit einer Tabelle, und Versand und Vorschau liefern denselben Text.
- [x] **AC-2:** Given ein Ort mit Stundendaten und die Auswahl T, TF, W, G, R, UV, TH, R% / When der Stundenverlauf gebaut wird / Then entspricht jede Zelle exakt dem Text der Zellkette der Orte-Mail (hour_cell_texts) fuer dieselbe Stunde, die Spalten stehen in der Reihenfolge der Mail, der Kopf traegt die Tabellen-Kuerzel und die Zahlen stehen rechtsbuendig.
- [x] **AC-3:** Given beliebige Auswahl bis zu 17 Ausblick-Werten und viele Stundenspalten, auch mit Sprache EN / When die Telegram-Nachricht eines Ortes gebaut wird / Then ist keine Zeile in einer Stundentabelle oder Ausblick-Tabelle laenger als 32 Zeichen; passen die Stundenspalten nicht, kappt der Trip-Baustein mit dem Hinweis "allgemein.telegram_limit".
- [x] **AC-4:** Given eine Stundenspalte (z. B. Sicht) oder eine Ausblick-Zeile, die in allen Stunden bzw. Tagen keinen Wert hat / When die Nachricht gebaut wird / Then entfaellt die Spalte bzw. Zeile in der Tabelle und der Name erscheint im Hinweis "ohne Wert: ..."; nur die Gewitter-Zeile des Ausblicks bleibt auch bei lauter "–" stehen.
- [x] **AC-5:** Given ein Abo mit ausgeschaltetem Stundenverlauf (hourly_enabled=False) oder leerer Stundenverlauf-Auswahl / When die Telegram-Langform gebaut wird / Then enthaelt keine Ort-Nachricht die Ueberschrift "Stundenverlauf" oder eine Stundentabelle.
- [x] **AC-6:** Given ein Orte-Abo mit Ausblick-Auswahl / When der 3-Tages-Ausblick im Telegram erscheint / Then ist er eine Tabelle mit einer Zeile je Wert und einer Spalte je Tag (Kopf Mo Di Mi), deutschen Zeilennamen mit Einheit (z. B. "Wind km/h", "Regen mm") und Werten ohne Einheit rechtsbuendig, und die bisherigen Fliesstext-Zellen "Name: Wert" entfallen.
- [x] **AC-7:** Given ein Trip mit Telegram-Briefing und Ausblick-Auswahl / When das Trip-Telegram gebaut wird / Then hat sein Ausblick dieselbe gedrehte Tabellenform wie bei den Orten; der feste Ausblick ohne Auswahl bleibt Zeichen fuer Zeichen unveraendert.
- [x] **AC-8:** Given ein Ausblick-Tag mit Vermerk (z. B. Hinweis zu Gewitter oder Datenluecke) / When der gedrehte Ausblick gebaut wird / Then stehen die Vermerke mit vorangestelltem Tag-Kuerzel und "↳" unter der Tabelle nach dem Hinweis "ohne Wert" und nie innerhalb der Tabelle.
- [x] **AC-9:** Given ein Ort mit amtlicher Warnung / When die Ort-Nachricht gebaut wird / Then beginnt die Quellenzeile mit "Warnquelle: " (EN "Warning source: ") gefolgt von der Quelle, Lagebericht-Link und Behoerdenhinweise bleiben unveraendert.
- [x] **AC-10:** Given zwei Nutzer mit unterschiedlichen Orten, Auswahlen und Wetterdaten / When fuer Nutzer A Vorschau und Versand gebaut werden / Then enthalten Stundenverlauf, Ausblick und Warnquelle ausschliesslich Orte, Auswahl und Werte von Nutzer A, und keine Daten von Nutzer B.
- [x] **AC-11:** Given die Sprache des Nutzers ist Englisch / When die Orte-Telegram-Nachricht gebaut wird / Then erscheinen Ueberschrift, Ausblick-Zeilennamen (je hoechstens 10 Zeichen), "ohne Wert"-Hinweis und Warnquellen-Beschriftung auf Englisch, Protokoll-Token und Tabellen-Kuerzel bleiben unuebersetzt, und der Katalog-Test fuer DE/EN-Paritaet ist gruen.
- [x] **AC-12:** Given ein Ort mit vollem Inhalt (Warnung, 13 Stunden, 17 Ausblick-Zeilen, Ersatzmodell-Hinweis, alle weiteren Werte) / When die Nachricht gebaut wird / Then ist jede Ort-Nachricht hoechstens 4096 Zeichen lang und wird nicht abgeschnitten.
- [x] **AC-13:** Given die Telegram-Kurzform (= SMS-Text), E-Mail, SMS und Premium-SMS desselben Abos / When die Briefings gebaut werden / Then sind ihre Ausgaben byte-identisch zum Stand vor der Aenderung.

## Dialog

### Runde 1
**Adversary:** BROKEN. F001 (HIGH, regression) Ratsche ADR-0127 rot durch Metrik-ID-Verzweigungen. Code reference: src/output/renderers/narrow.py:972 und src/output/renderers/comparison.py:938. F002 (HIGH, regression) `ampel` positional statt keyword-only. Code reference: src/output/renderers/comparison.py:909. F003 (HIGH, spec_violation) Hagel/Herkunft im Stundenverlauf verloren (Zelle nur Stufe). F004 (MEDIUM, edge_case) Ort ohne Stundendaten ungetestet. F005 (MEDIUM) Breitenfilter Ausblick ungetestet. F006 (MEDIUM) Gewitter-Spitze ungetestet. F007 (LOW) Wortwert-Filter und Validator-32-Zeichen ungetestet. Code reference: .claude/hooks/_telegram_pruefung_orte.py:423. F008 (LOW, anti_pattern) toter Zweig in _ausblick_tageszeilen. F009 (LOW) Doku-DoD offen. F010 (LOW) Kappungshinweis im aufklappbaren Block. Code reference: src/services/compare_briefing_aufbau.py:279. Code reference: src/output/renderers/channel_layout.py:104.
**Implementierer:** F001: Metrik-Wissen in den Katalog verlagert (MetricDefinition.ausblick_einheit, Code reference: src/app/metric_catalog.py:1061) und in die zentrale Verarbeitung (ausblick_wert, gewitter_stufenwort; Code reference: src/output/metric_format.py:974). F002: `*, ampel`. F003: je Stunde mit Zusatz sichtbare Zeile `HH ↳ ⚡<volle Mail-Zelle>` direkt nach </pre>; Orte-Validator erkennt sie. F004–F007: Tests test_f003…test_f007 in tests/tdd/test_3840_telegram_orte_lesbar.py, jeweils Mutation rot belegt. F008: Zweig entfernt. F009: ADR-0042-Nachtrag und docs/reference/telegram_format.md ergänzt. F010: bleibt (kein Spec-Verstoß).

### Runde 2
**Adversary:** F001–F008 bestätigt behoben (Mutationen rot), Produktivcode ok; BROKEN wegen Testlücken: F-R2-1 (HIGH) Sicht-Umrechnung m→km ungeschützt (M05, M16 überleben), latentes endswith("m") auf „km“; F-R2-2 (MEDIUM) hourly_metric_formats-Durchreichung im Versandpfad ungetestet (M22 überlebt); F-R2-3 (LOW) doppeltes „Regen“ außerhalb der Tabelle.
**Implementierer:** Tests test_r2_1 (Unit + Orte/Trip-Ausblick DE/EN), test_r2_2 (Einfach-Stundenverlauf über compare_kanaltexte_rendern), test_r2_3 (volles Katalog-Label bei gleichem Kurznamen); Einheit nur als ganzes Token. M05, M16, M22 rot.

### Runde 3 (PO-override nach 2× BROKEN)
**Adversary:** BROKEN: F-R3-1 (HIGH) sechs Trip-Goldens luecke_versand_*.telegram.txt veraltet; F-R3-2 (MEDIUM) Mutant R3a (volles Label unter der Tabelle) überlebt; F-R3-3 (LOW) Mutant T2 (endswith-Prüfung) überlebt.
**Implementierer:** Goldens regeneriert mit Freigabe-Vermerk #3840; Tests test_r3_2 und Fall ("9000 x","m"); breiter Lauf: weitere Alt-Leser/Goldens nachgezogen (amtliche Warnungen, feat_3373, befehl_antwortzeit, feat_3260-Helfer, trip_outlook_compact, Metrik-Listen-Register).

### Runde 4 (Bestätigung)
**Adversary:** VERIFIED. R3a und T2 rot; Golden-/Fixture-Diffs nur Telegram-Langform (AC-13), FREIGABE.json aktuell; Stichprobe Alt-Tests ohne ersatzlose Abschwächung, kein Mock-Theater; umgebungsbedingte Rote (staging_gate, ci_prod_gate, telegram_origin_guard) auf Basis a1ed5bcd4 identisch rot, also ohne Bezug; Kurzlauf 8 Dateien grün.
**Implementierer:** keine weiteren Änderungen.

## Herkunft der Vorbedingungen

Testdaten über echte DTOs und Renderer-Einstiege (compare_kanaltexte_rendern, compare_briefing_bauen, Trip-Aufbau); Goldens über tests/golden/freigabe.py freigegeben.

## Code references

Code reference: .claude/hooks/_telegram_pruefung_orte.py:409
Code reference: src/output/renderers/channel_layout.py:104
Code reference: src/output/renderers/comparison.py:909
Code reference: src/output/renderers/narrow.py:1073
Code reference: src/services/compare_briefing_aufbau.py:281
Code reference: src/output/metric_format.py:990
Code reference: src/app/metric_catalog.py:1061

## Verdict

VERDICT: VERIFIED

## Geprüfte Dateien

- sha256:be17d88c8711823dab6cad6f60518bc456a6a2327cfcaa213f1d5fc8e85f80ed  .claude/hooks/_telegram_pruefung_orte.py
- sha256:70d7760d96fe7a9952b68fdf52ad9a705f374c58d17c3a0e45045eb9f5274afa  src/app/metric_catalog.py
- sha256:534d74c983cb9f280f450546fafb4738e47364fedc206fe897cd3ce113a70b65  src/output/metric_format.py
- sha256:5dd5e72284bc824e3c4f1a6dc82083f6ac09540364843f5a7763f0d50e52618e  src/output/renderers/channel_layout.py
- sha256:564c7946d0fec28ed6ce316f777e852748a123bc0a6b9468dab2abe09ed38c32  src/output/renderers/comparison.py
- sha256:b39f273c4799aead8e5e84fddc62ddf8b4a18b45fd09731a75bfd98320734056  src/output/renderers/narrow.py
- sha256:fbb988c42fbb61018326ddd530daffdd54c973caeb975f915d74c5a14182af03  src/services/compare_briefing_aufbau.py

## Prüfbasis

- base: a1ed5bcd4a042304a753a1d2bd2eec8a97226c98
- blob:577f6ed6d195afae51e61551ac2dcd0a4200a9b3  .claude/hooks/_telegram_pruefung_orte.py
- blob:963616c4757e7042c0cbcf311135f1727d13fdfe  src/app/metric_catalog.py
- blob:700ec00b467ff4cd34c08bfd1da6e3c7c0216f00  src/output/metric_format.py
- blob:77c9b23c6cc380790865ef87a86d953e19500f23  src/output/renderers/channel_layout.py
- blob:afd900ae3a9af1f8a879c00505d6ee78ca9a677d  src/output/renderers/comparison.py
- blob:0cd779e30cb752589df0812f65c712d91c899e91  src/output/renderers/narrow.py
- blob:9f9d6135218420ca8ac92a28addb28639a362728  src/services/compare_briefing_aufbau.py
- fp:083f5c558623364553d494a5e3e33e96ca385951dba829ff9a6722f6dfb54f18  .claude/hooks/_telegram_pruefung_orte.py
- fp:e65ae9e7ece8760839f213009e051ce80ef6989b00a7b21ab8a002fed4e06cbc  src/app/metric_catalog.py
- fp:22b526fbe740d7772e6db0eee2b6d7a81f53170e1a92e35021b0af558570d200  src/output/metric_format.py
- fp:9a849ea80639a3eb8492af56b869255b44e5b888d441d8d0b8831148b2fb3c74  src/output/renderers/channel_layout.py
- fp:edd4079ed9e542fedb68dc91b74cddd8f1ea0b180a7a0d7c4b2643df38421576  src/output/renderers/comparison.py
- fp:9de02e956c060f7d2ef2ac01a5baf071e8cc16692dccc84bebfa065b1bbb38d3  src/output/renderers/narrow.py
- fp:dc2f6a48dd0ef2b9b418259db453f2d2e8de69887c7bb60392722c792cef5170  src/services/compare_briefing_aufbau.py
