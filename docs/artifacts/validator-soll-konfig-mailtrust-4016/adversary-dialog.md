# Adversary Dialog — validator-soll-konfig-mailtrust-4016
Spec: docs/specs/fast/validator-soll-konfig-mailtrust-4016.md
Datum: 2026-12-26 14:49

## Checkliste
- [x] **AC-1:** Given die Prüfer `_soll_aus_konfiguration.py` und `_mail_trust.py`, When der Katalog-Scan (`scanne_validatoren`) über `.claude/hooks/` läuft, Then meldet er keinen `VALIDATOR_IMPORT`-Fund mehr, die Ausnahmeliste enthält beide Dateien nicht mehr, und die Ratsche ist mit Höchststand 330 grün. — Beleg: ratsche-gruen-330
- [x] **AC-2:** Given die Fall-Matrix (Trip und Orte, mit und ohne Tabelle, Marke gesetzt/fehlend, nur Morgen/nur Abend/beide/keins eingeschaltet, Alt-Preset ohne Uhrzeit), When der Gleichlauf-Wächter Handregel und Produkt vergleicht, Then stimmen Ausblick je Briefing und Vorgabe-Tabelle (Haken und Form je Stelle) in jedem Fall überein. — Beleg: matrix-gruen
- [x] **AC-3:** Given eine verfälschte Handregel in einer Kopie (z. B. Vorbelegung des Ausblicks Morgen statt Abend oder eine feste Ausblick-Spalte weniger), When der Gleichlauf-Wächter läuft, Then wird er rot und nennt den abweichenden Fall – das Prüfer-Soll wandert nicht mehr still mit dem Produkt mit. — Beleg: mutationen-gefangen
- [x] **AC-4:** Given die bestehenden Tests der Prüfer (Ausblick je Briefing, Grundauswahl-Tabelle, Orte-Telegram, Altfelder), When sie nach dem Umbau laufen, Then sind sie unverändert grün. — Beleg: pruefer-tests-unveraendert
- [x] **AC-5:** Given die bestehenden Tests der Echtheitsprüfung (Parser, Absender-Authentisierung des Eingangs, Absender-Vertrauen der Prüfer), When sie nach dem Umzug der Auswertung laufen, Then sind sie unverändert grün, und Produktions-Eingang und Prüfer nutzen dasselbe Modul `utils.authentication_results`. — Beleg: ein-modul-ein-parser
- [ ] **AC-6 (nachgelagert):** Given eine echt zugestellte Staging-Mail (Orte-Mail und Trip-Briefing), When `email_spec_validator.py` bzw. `briefing_mail_validator.py` nach dem Umbau dagegen laufen, Then bestehen sie wie vorher (Exit 0), inklusive Absender- und Authentisierungsprüfung. — NACHGELAGERT

## Dialog

### Runde 1
Runde 1: Tests (12 benannte Dateien) komplett gruen, 2 Skips (tests/test_soll_ausblick_gleichlauf.py:257: Trip-Fall nur mit display_config, ohne Angabe eingeschalteter Briefings; das Produkt kennt dort keine Angabe, daher keine Luecke, aber trip_briefings_an wird fuer reine report_config-Faelle durch die Ausblick-Tests mittelbar mitgeprueft). Diff-Pruefung: tests/tdd/* unveraendert (git status zeigt keine Aenderung), nur Ratsche/Drift-Test/Ausnahmeliste angepasst (Hoechststand 344 auf 330, zwei Eintraege entfernt, VALIDATOR_IMPORT in OHNE_BESTAND mit Beleg-Test). AST-Vergleich: alle 9 verschobenen Definitionen in src/utils/authentication_results.py sind AST-gleich zum Original aus HEAD; inbound_email_reader re-exportiert; _mail_trust importiert aus utils.authentication_results (Zeile 104). Beide Hook-Dateien importieren aus services/output nichts mehr; app.loader._DERIVED_METRIC_RULES (Zeile 89) ist unveraendert und nicht verboten.

### Runde 2
Runde 2 Mutations-Gegenprobe (String-Ersetzung, Sicherung im Scratchpad, nach jeder Reihe per diff identisch zurueck). _soll_aus_konfiguration.py, 14 Mutationen gegen Waechter: gefangen M2 (Telegram-Ampelgroessen), M4 (Ableitungen), M5 (enabled:false), M6 (Orte nie eingestellt Stunden), M8 (Orte roh), M9 (Morgen-only-Regel), M10 (Ausblick-Haken nur Abend), M11 (stuendlich waehlbar), M1b (Register-Standardform), M3b (use_friendly_format-Vorgabe). Ueberlebt: M7 (formate.setdefault -> letzter gewinnt, Zeile ~706: Matrix hat keine Groesse mit abweichender Form in Morgen- und Abend-Grundauswahl), M13 (unbekanntes Briefing in outlook_reports wird nicht gefiltert, Zeile ~598), M14 (rows: [] zaehlt als Tabelle -> bool(rows), Zeile ~590; Spec #3122 Nr.1 nennt das ausdruecklich, die Matrix hat keinen rows:[]-Fall; die alten Pruefer-Tests fangen M14 aber). M12 ist aequivalent (nur bool-Werte). _mail_trust.py: Alignment-Abfrage aus und Quote-Sperre aus werden beide von den Absender-Vertrauen-Tests gefangen. Eigene Ausblick-Mutationen und die drei vorbereiteten (Gegenprobe-Skript, 52/16/42 Abweichungen mit benanntem Fall) bestaetigt.

### Runde 3
Runde 3 Belege je Datei. Code reference: .claude/hooks/_mail_trust.py:104 (Import aus utils.authentication_results). Code reference: .claude/hooks/_soll_aus_konfiguration.py:685 (grundauswahl_tabelle als Handregel). Code reference: .claude/hooks/_soll_register.py:1 (neue Literale STUNDEN_VORGABE, AUSBLICK_FEST, TRIP_EMAIL_AMPEL, durch Drift-Test bewacht). Code reference: src/services/inbound_email_reader.py:24 (Import aus utils.authentication_results, Namen bleiben erreichbar). Code reference: src/utils/authentication_results.py:97 (parse_authentication_results_segments, AST-gleich zum Original).
Belege: AC-1 ratsche-gruen-330. AC-2 matrix-gruen. AC-3 mutationen-gefangen. AC-4 pruefer-tests-unveraendert. AC-5 ein-modul-ein-parser. AC-6 nachgelagert-staging.
Befunde (MEDIUM, nicht blockierend): F001 Waechter-Luecke M14 rows leer. F002 Waechter-Luecke M7 abweichende Form Morgen/Abend. F003 Waechter-Luecke M13 unbekanntes Briefing in outlook_reports.

### Runde 4
Runde 4 Code-Referenzen:
Code reference: .claude/hooks/_mail_trust.py:104
Code reference: .claude/hooks/_soll_aus_konfiguration.py:685
Code reference: .claude/hooks/_soll_register.py:1
Code reference: src/services/inbound_email_reader.py:24
Code reference: src/utils/authentication_results.py:97

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Alle Vorbedingungen (Konfigurationen, Mails) sind synthetische Testdaten im Wachter bzw. den bestehenden Pruefer-Tests; keine Produktivdaten, kein Staging. AC-6 ist nachgelagert (echte Staging-Mail), hier nicht ausgefuehrt.

## Verdict
**VERIFIED**

AC-1 bis AC-5 belegt (Tests 12 Dateien gruen, Mutationen gefangen, Parser AST-gleich, ein Modul). AC-6 nachgelagert. Drei MEDIUM-Luecken im Waechter (rows leer, abweichende Form Morgen/Abend, unbekanntes Briefing in Marke) blockieren nicht, Nachschaerfen empfohlen.

## Geprüfte Dateien

- sha256:4330e8146e38a229223980d7dd5b6db4042312b0f791bb4a91bde2433cf4e430  .claude/hooks/_mail_trust.py
- sha256:53305ed3c0bb7c876c28b0341628e84ac5a43769b8e088485f58f63b7fa870b1  .claude/hooks/_soll_aus_konfiguration.py
- sha256:c10f46e2708c6d0b68420d82bbbfc1c05722772671c77e5038338f8fa13c1b27  .claude/hooks/_soll_register.py
- sha256:5f7b3d1531e981a69a6231ac38dbe2205e5447a70d3783ec62cc5d24d017eddd  src/services/inbound_email_reader.py
- sha256:88a0a00a81986f08699167741ff919e498e27fb2e7341b0d331730ecf9502721  src/utils/authentication_results.py

## Prüfbasis

- base: 2f4f72b9ff967da6672ae9aaeee44a58303098e2
- blob:23d52acd07df523799ba0e4ad51e87b6c7e71c5c  .claude/hooks/_mail_trust.py
- blob:71be0a58e211e61302a87b4421eb92489582d070  .claude/hooks/_soll_aus_konfiguration.py
- blob:4e4a1f459bfe1d3bf03c45e0723008a0d9271005  .claude/hooks/_soll_register.py
- blob:2ee40061820da7f012a2308febadb21e31277064  src/services/inbound_email_reader.py
- blob:0aea8d898a7fdcad2f97ad22f8e3f8585bb1eb03  src/utils/authentication_results.py
- fp:30a173c93697d4f6f5f68dabc07dd4ffd11e9dd886648eca884feb976121eed6  .claude/hooks/_mail_trust.py
- fp:973f3b2f64f6530d92499d326cb96cc746d0237042bd4c6075a7d7e6ccfd4e49  .claude/hooks/_soll_aus_konfiguration.py
- fp:b93017a06352ea57b96f8bad99e78c33445ce66952a04b50c7bbad934936631e  .claude/hooks/_soll_register.py
- fp:0a0f504f8dae92b8131f3e56432ca8fe2acaf4b9439c8529151c11aa81c02706  src/services/inbound_email_reader.py
- fp:69d9f09e07022ae772d56748a80fd9fb37e1f4258b224746adce42fc9a9b9a73  src/utils/authentication_results.py
