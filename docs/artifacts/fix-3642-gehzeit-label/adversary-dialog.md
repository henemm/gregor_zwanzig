# Adversary Dialog — fix-3642-gehzeit-label
Spec: docs/specs/modules/fix_3642_gehzeit_label.md
Datum: 2026-12-03 13:05

## Checkliste
- [x] **AC-1:** Given das Metrik-Register und die Editor-Metrikliste (`/api/metrics`) / When die Bezeichnungen der vier Temperatur-Tageswerte auf Deutsch gelesen werden / Then lauten sie „Tages-Tiefsttemperatur“, „Tages-Höchsttemperatur“, „Gefühlte Tages-Tiefsttemperatur“ und „Gefühlte Tages-Höchsttemperatur“ ohne den Zusatz „(Gehzeit)“.
- [x] **AC-2:** Given dieselben vier Metriken / When die englischen Bezeichnungen gelesen werden / Then lauten sie „Daytime low“, „Daytime high“, „Feels-like daytime low“ und „Feels-like daytime high“ ohne „(walking hours)“.
- [x] **AC-3:** Given ein Nutzer mit Sprache DE bzw. EN / When er per SMS oder Telegram „Hilfe“ sendet / Then zeigt der Hilfetext die vier neuen Namen in der jeweiligen Sprache ohne Gehzeit-Zusatz.
- [x] **AC-4:** Given das neue Registerfeld `trip_exklusiv` / When die Trip-Exklusivitäts-Wache läuft / Then ist das Feld auf genau den vier Metriken gesetzt, die Wache wird rot, sobald das bewachte Literal schrumpft oder eine neue geflaggte Metrik nicht im Wächter steht, und die vier werden im Ortsvergleich weiterhin nie angeboten.
- [x] **AC-5:** Given das gesamte Metrik-Register / When alle label_de und label_en geprüft werden / Then enthält keines „(Gehzeit)“ oder „walking hours“ mehr und alle Bezeichnungen bleiben je Sprache eindeutig.
- [x] **AC-6:** Given das Mockup Fassung 4 und die daraus erzeugte Elementliste / When die Metrikzeilen betrachtet werden / Then zeigen beide die neuen Namen und der Prüfsummen-Test der Elementliste ist grün.
- [x] **AC-7:** Given eine Trip-Etappe mit berechneter Gehzeit / When Etappenliste und Etappen-Tempo-Text erscheinen / Then bleibt die echte Etappen-Gehzeit (z. B. „Gehzeit 4:12“) unverändert.
- [x] **AC-8:** Given gespeicherte Trips und Orte mit den vier Metriken / When das Register umbenannt wird / Then bleiben die gespeicherten Nutzerdaten byte-identisch, weil nur Kennungen gespeichert sind.

## Dialog

### Runde 1
**Adversary:**
Code reference: src/app/metric_catalog.py:226, :255, :331, :344 (die vier DE-Namen), :1003-1008 (_ENGLISH_NAMES), :101 (Feld trip_exklusiv), :234/:265/:337/:350 (Flag genau auf den vier).
Testlauf (benannte Dateien, Ausgabe docs/artifacts/fix-3642-gehzeit-label/adversary-pytest-r1.txt): test_gehzeit_metriken_bleiben_trip_exklusiv, test_metric_catalog_englische_namen, test_befehle_nutzersprache_antworten, golden/test_inbound_golden, test_golden_freigabe, test_2968_metriknamen_schnappschuss, test_compare_catalog_derives_from_central_catalog, test_hiking_window_parity, test_kuerzel_identity_guard: 129 Punkte, 0 F. Frontend node:test: elementliste_uebersicht_2969 5/5, nicht_im_briefing_kontextkatalog 9/9, weather-metrics-tab/__tests__ 103/103.
AC-1/2: Register-Namen DE/EN laut Diff; Golden-Test (/api/metrics-nahe Katalog-Pfade, 2968-Schnappschuss) gruen. AC-3: tests/golden/inbound/hilfe_trip.{de,en}.txt Zeilen 25-29 zeigen neue Namen. AC-5: grep nach 'temperatur (Gehzeit)' / '(walking hours)' ausserhalb von Kommentaren/Tests/Historie leer. AC-7: Diff beruehrt Mockup-Zeilen 713/800/807 nicht. AC-8: Diff enthaelt keine data/-Dateien.
Mutations-Gegenprobe (String-Ersetzung an src/app/metric_catalog.py, Sicherung im Scratchpad, nach jeder Mutation cmp identisch):
 M1 trip_exklusiv an temperature_day_low entfernt -> 5 Tests rot (test_ac4_alle_vier_tragen_trip_exklusiv u.a.). GEFANGEN.
 M2 trip_exklusiv an humidity (fuenfte) -> 6 Tests rot (f001 Endpoint, f002 Menge). GEFANGEN.
 M3 DE-Label wind_chill_day_high mit '(Gehzeit)' -> rot (test_3642_ac5, Hilfe-Golden DE, test_deutsch_byte_gleich). GEFANGEN.
 M4 EN-Name mit '(walking hours)' -> rot (test_3642_ac5, test_label_en_laut_tabelle, test_englische_referenz_byte_gleich). GEFANGEN.
 M5 EN-Name 'Daytime maximum' -> rot (englische Namen, EN-Golden). GEFANGEN.
 M6 DE-Label-Kollision (day_low = day_high) -> rot (test_3642_ac5_alle_labels_je_sprache_eindeutig, Golden). GEFANGEN.
 M7 Mockup Fassung 4: eine Zeile mit '(Gehzeit)' zurueck -> KEIN Test rot (elementliste_uebersicht_2969, fix2955, 3438-Tests, test_2955, test_2913/3007_besitzerliste alle gruen). NICHT GEFANGEN.
Wirkungsstelle: das Flag selbst wird im Produktivcode nicht gelesen (reiner Anker der Wache); die Wirkung 'Ortsvergleich bietet die vier nie an' wird ueber /api/compare/metrics-Antwort (f001) und CENTRAL_METRICS_COVERED_ELSEWHERE geprueft -- M2 zeigt, dass die Wache an der Antwort wirkt.
**Implementierer:**

### Runde 2
**Adversary:**
Nachbohren: (a) elementliste.json mockup_hash (fe3d80aa...) stimmt mit sha256 der Mockup-Datei ueberein (geprueft per shasum), aber kein Test koppelt Datei-Hash oder Mockup-Namen an Register/Elementliste; der Test 'AC-3 Mockup-Hash unverändert' vergleicht nur eine Konstante mit dem JSON-Wert. Damit ist AC-6 'Mockup zeigt neue Namen' durch keinen Test bewacht (Finding F001, MEDIUM, M7). (b) Offene Reste: src/i18n/messages/en/vergleich.json:119-120 'over the walking hours' und de/vergleich.json:119-120 'Gehzeit-Spanne' beschreiben die Tageswerte als Gehzeit-Werte; Texte der Ortsvergleich-Stundenansicht, nicht Metrik-Label, ausserhalb AC-1..8 (Finding F002, LOW, Einordnung: Folgeticket, kein Blocker; dasselbe Wort 'Gehzeit' fuer Tageswerte, das #3642 aus den Namen entfernt). (c) Kommentare in sms_format.md:32-33,936 nennen 'Gehzeit' historisch; unkritisch. (d) Arbeitsstand: git diff zeigt nur die vorher schon ungestagten mail_validators.md/renderer_email_spec.md, gestagter Stand unveraendert.
**Implementierer:**

## Herkunft der Vorbedingungen

Keine Vorbedingungen aus Fremdquellen; Testdaten stammen aus Register und Golden-Dateien im Repo.

## Verdict

### Runde 3
**Adversary:**
Nachprüfung F001 auf Hinweis des Koordinators: frontend/src/lib/__tests__/elementliste_aktuell.test.ts (AC-12, Z. 81-83) vergleicht sha256 der Mockup-Datei mit elementliste.json:mockup_hash. M7 wiederholt (Mockup-Zeile wind_chill_day_high mit '(Gehzeit)', Elementliste nicht neu erzeugt, Sicherung im Scratchpad): 2 Tests rot ('Hash in der JSON entspricht dem SHA-256 der Mockup-Datei', 'pruefeHashAktuell'), pass 17 / fail 2. M7 ist GEFANGEN. Zurueckgespielt: cmp identisch zur Sicherung, git diff --cached --stat unveraendert (12 Dateien, 112+/100-), ungestagt nur mail_validators.md und renderer_email_spec.md, Test danach 19/19 gruen. F001 ist damit widerlegt (mein Fehler: ich hatte diese Datei nicht in der Mockup-Test-Auswahl). F002 (vergleich.json) ist als Folgeticket #3742 abgelegt, kein Blocker.
**Implementierer:**

VERDICT: VERIFIED
Alle Mutationen M1-M7 werden von Tests gefangen; AC-1..AC-8 bewiesen. F001 widerlegt, F002 als #3742 ausgelagert.

## Geprüfte Dateien

- sha256:b9968286181ea143b3e9c9c9ad0e34d51b8f0321f33e1e6f3134c6854055cf27  src/app/metric_catalog.py

## Prüfbasis

- base: 6fa0c62af837459b8cb5d1b8005af163c01355c9
- blob:57e602e2245d4ebde5b1d48a537b6637c6ca7c1b  src/app/metric_catalog.py
- fp:e30ae216a99dca962d82fd89a02b089d7c725733301979698e32a06562be9707  src/app/metric_catalog.py

## Geprüfte Dateien

- sha256:b9968286181ea143b3e9c9c9ad0e34d51b8f0321f33e1e6f3134c6854055cf27  src/app/metric_catalog.py

## Prüfbasis

- base: 6fa0c62af837459b8cb5d1b8005af163c01355c9
- blob:57e602e2245d4ebde5b1d48a537b6637c6ca7c1b  src/app/metric_catalog.py
- fp:e30ae216a99dca962d82fd89a02b089d7c725733301979698e32a06562be9707  src/app/metric_catalog.py
