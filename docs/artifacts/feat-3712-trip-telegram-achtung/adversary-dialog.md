# Adversary Dialog — feat-3712-trip-telegram-achtung
Spec: docs/specs/modules/feat_3712_trip_telegram_achtung.md
Datum: 2026-12-04 12:02

## Checkliste
- [x] **Input:** Trip-Briefing (Morgen/Abend), Telegram im Stil `rich`, Sprache DE oder EN, Empfänger des Nutzers.
- [x] **Output:** Erste Nachricht (Kopf, Hinweise, Achtung oder ✅, Auf einen Blick, aufklappbare Datenhinweise), danach je Segment eine Stundentabellen-Nachricht, der Ausblick, zuletzt die Aktionen-Nachricht mit Tastatur.
- [x] **Side effects:** Weniger Telegram-Sendungen je Briefing (fünf Nachrichten entfallen, eine kommt hinzu); Staging-Mitschrift je Nachricht.
- [x] **AC-1:** Given ein Trip-Briefing in deutscher Sprache mit Wetterlage / When das Telegram im Stil rich erzeugt wird / Then beginnt die erste Nachricht mit dem fetten Trip-Namen mit 🥾, der Zeile „Briefing-Art · Datum · Wetterlage: Label“ und einer Leerzeile, und die bisherige Zeile „WL: …“ kommt nirgends mehr vor.
- [x] **AC-2:** Given ein Trip-Briefing eines englischsprachigen Nutzers / When das Telegram erzeugt wird / Then stehen in der ersten Nachricht „Air mass: Label“, „At a glance“ und „Notes on the data“ auf Englisch, das Wetterlage-Label bleibt unübersetzt, und der Katalog-Paritätstest DE/EN bleibt grün.
- [x] **AC-3:** Given Werte, die nach der Ampel gelb oder schlechter sind / When die erste Nachricht erzeugt wird / Then steht unter der fetten Überschrift „Achtung“ je solchem Wert eine Zeile mit Ampelpunkt, Symbol, ausgeschriebenem Namen, fettem Wert mit Uhrzeit („bis 91 km/h · 16 Uhr“) und den betroffenen Segmenten, sortiert vom schärfsten Wert abwärts.
- [x] **AC-4:** Given ein Trip ohne Wert ab gelb und ohne amtliche Warnung / When die erste Nachricht erzeugt wird / Then steht statt des Achtung-Blocks die Zeile „✅ nichts Auffälliges“ (EN „✅ nothing notable“), und die Überschrift „Achtung“ erscheint nicht.
- [x] **AC-5:** Given ein Wert ab gelb / When die erste Nachricht erzeugt wird / Then ist der Text seiner Zeile im Achtung-Block Zeichen für Zeichen derselbe wie seine Zeile unter „Auf einen Blick“, es kann also nie 91 km/h oben und 90 km/h unten stehen.
- [x] **AC-6:** Given ein Trip mit amtlicher Warnung der Trip-Telegram-Schwelle / When das Briefing erzeugt wird / Then erscheint die Warnung als Zeile „Ampelpunkt, fetter Ereignisname, Zeitraum“ am Ende des Achtung-Blocks und es gibt keine eigene Warn-Nachricht mehr; eine Warnung allein genügt für den Achtung-Block.
- [x] **AC-7:** Given eine nicht abrufbare amtliche Warnquelle und ein Starkregen-Kurzfristhinweis / When die erste Nachricht erzeugt wird / Then stehen die Zeile „amtliche Warnungen nicht abrufbar“ und der Starkregen-Hinweis in der ersten Nachricht über dem Achtung-Block und nicht in eigenen Nachrichten.
- [x] **AC-8:** Given Werte mit grüner und mit gelber oder schlechterer Stufe / When „Auf einen Blick“ erzeugt wird / Then steht jeder Wert in einer eigenen Zeile „Symbol Label Wert“, nur Werte ab gelb tragen Ampelpunkt und Fettdruck, und eine Stundenangabe erscheint als „· 14 Uhr“ (DE) bzw. „· 14:00“ (EN), nie als „@14“.
- [x] **AC-9:** Given Datenhinweise (Tages-Fußzeile, Ersatzquellen, Vortag, Kappungshinweis, Quelle der amtlichen Warnung) / When die erste Nachricht erzeugt wird / Then stehen sie gemeinsam in einem aufklappbaren Block „Hinweise zu den Daten“ am Ende, und ohne solche Hinweise entfällt der Block ganz.
- [x] **AC-10:** Given ein Trip mit mehrtägigem Ausblick / When das Briefing erzeugt wird / Then steht der „3-Tages-Ausblick“ als Überschrift mit einer `<pre>`-Tabelle, und ohne verfügbaren Ausblick bleibt die bisherige Zustandszeile samt Abschalt-Regeln erhalten.
- [x] **AC-11:** Given ein Trip mit mehreren Segmenten / When das Briefing erzeugt wird / Then bleiben die Stundentabellen-Nachrichten je Segment sowie die Aktionen-Nachricht mit Tastatur Zeichen für Zeichen unverändert, und eine vorhandene Tastatur hängt weiter nur an der letzten Nachricht.
- [x] **AC-12:** Given dasselbe Trip-Briefing / When es über E-Mail, SMS, Premium-SMS und Telegram erzeugt wird / Then sind SMS, Premium-SMS, Mail und die Telegram-Kurzform sowie der Orte-Telegram Zeichen für Zeichen unverändert, und die Zahlen der Wertzeilen sind gleich den Zahlen in der SMS.
- [x] **AC-13:** Given eine Nachholung oder ein Hinweis, der vor das Briefing gesetzt wird / When der Versand vorbereitet wird / Then steht der Hinweis vor der ersten Nachricht (unverändert zu heute), und das Format-Beispiel im Frontend-Dialog zeigt den neuen Block „Auf einen Blick“.
- [x] **AC-14:** Given der Maximalfall mit allen wählbaren Größen, mindestens drei amtlichen Warnungen, Ersatzquellen, Vortag und Kappungshinweis / When die erste Nachricht erzeugt wird / Then bleibt sie unter 4096 Zeichen, und keine Zeile des Achtung-Blocks oder der Wertzeilen geht verloren.
- [x] **AC-15:** Given zwei Nutzer mit je eigenem Trip und eigenem Telegram-Chat / When beide Briefings versendet werden / Then bekommt jeder Nutzer nur die Nachrichten seines Trips an seinen Chat, und nichts vom Trip des anderen taucht auf.
- [x] **AC-16:** Given eine echt zugestellte Staging-Mitschrift eines Trip-Briefings im neuen Format / When die Staging-Prüfung läuft / Then endet sie mit Exit 0, findet Übersicht, Wertzeilen, Datenhinweise im aufklappbaren Block und einen Achtung-Block mit genau den Zeilen ab gelb, und bei einem verfälschten Wert (Achtung-Zeile weicht von der Blick-Zeile ab) endet sie mit Exit ungleich 0.

## Dialog

### Runde 1
**Adversary:** Pflicht-Mutationen (a)–(h) auf Renderer und Hook, alle gefangen (adversary-run-1.txt, adversary-mutationen-1..4.txt). Vier Testlücken: F001 MEDIUM Escaping Warn-Ereignisname, F002 LOW Block-Kopf/Sprache in `_pruefe_block`, F003 LOW ruhige Lage in `_pruefe_achtung`, F004 LOW Wetterlage-Label byte-genau. Verdict AMBIGUOUS.
**Implementierer:** Tests ergänzt: `test_ac6_warnzeile_ereignisname_escaped_trip/_orte`, zwei `_pruefe_block`-Tests, zwei Ruhe-Tests, `test_ac1_wetterlage_label_byte_genau_durchgereicht`. Lauf: test-green-fixloop1.txt (158 passed).

### Runde 2
**Adversary:** F001–F004 per Mutation gefangen (Hook-Mutationen über Hook-Kopie im Scratchpad, `-p hookcopy`). Neue Mutationen je Datei:
Code reference: src/output/renderers/narrow.py:1232 (`_achtung_zeilen`: Sortierung, Segmentzusatz, Warnzeilen, AC-3/AC-6 – gefangen)
Code reference: src/output/renderers/narrow.py:1120 (`_wertzeile` ohne Stufe, AC-8 – gefangen), :1249 (`_datenhinweise`, AC-9 – gefangen), :1266 (`_erste_nachricht`, AC-7/AC-9 – gefangen)
Code reference: src/output/renderers/telegram_blocks.py:36 (`wert_zeile`, AC-2/AC-8 – gefangen), :54 (`warn_zeile`, `if z`-Filter – ÜBERLEBT)
Code reference: src/output/renderers/comparison.py:984 (Orte-Warnzeile ohne Zeitraum – ÜBERLEBT)
Code reference: src/services/placements_view_service.py:780 (`bubbles[0]` – ÜBERLEBT, Verdacht äquivalent)
Code reference: .claude/hooks/_kanal_parser.py:504 (`trip_wertzeile`, EN-Label – gefangen)
Code reference: .claude/hooks/_telegram_pruefung.py:147 (`_pruefe_achtung`: Sprachprüfung Kopf und Zusatzzeile – ÜBERLEBT), :173 (`_pruefe_block` – gefangen)
Findings F005 (Hook-Sprachprüfung Achtung-Kopf), F006 (erfundene Achtung-Zeile), F007 MEDIUM (Orte-Warnzeile mit Zeitraum, AC-12), F008 (bubbles[0]). Lauf adversary-run-3.txt: 203 passed. Verdict AMBIGUOUS (nur Testlücken).
**Implementierer:** Fix-Loop 2, nur Tests: `test_ac16_achtung_ueberschrift_in_fremder_sprache_ist_verstoss`, `test_ac16_erfundene_zusatzzeile_im_achtung_block_ist_verstoss`, `tests/tdd/test_3712_warnzeile_geteilt.py` (F007a Orte-Warnzeilen byte-gleich zu origin/main DE/EN, F007b `warn_zeile` ohne hängenden Trenner, F008 nur Nachricht 1). Mutationen M1–M9 alle rot (fixloop2-mutationen.txt). Lauf test-green-fixloop2.txt: 209 passed.

### Runde 3
**Adversary:** Unabhängige Nachprüfung F005–F008 mit eigenen Mutationsformulierungen (adversary-mutationen-6.txt): F005a/b, F006a/b, F007a–d, F008a/b alle rot; Gegenprobe mit origin/main-Formel im Orte-Pfad grün (Erwartungswerte = Stand origin/main). Neu F009 MEDIUM: Warnzeilen-Ausnahme `werte = [… if not _WARNZEILE.match(z)]` ungetestet.
Code reference: .claude/hooks/_telegram_pruefung.py:61 (`_WARNZEILE`), :147 (`_pruefe_achtung`)
Code reference: .claude/hooks/_kanal_parser.py:504
Code reference: src/output/renderers/comparison.py:984
Code reference: src/output/renderers/narrow.py:1232
Code reference: src/output/renderers/telegram_blocks.py:54
Code reference: src/services/placements_view_service.py:780
Lauf adversary-run-4.txt: 209 passed.
**Implementierer:** Fix-Loop 3: `test_ac16_warnzeile_im_achtung_block_besteht` (echt gerenderte Mitschrift mit amtlicher Warnung im Achtung-Block, Validator Exit 0). Mutation rot (fixloop3-mutationen.txt), Lauf test-green-fixloop3.txt: 210 passed.
**Adversary:** F006c-neu und eigene Variante F009b (`_WARNZEILE` trifft nie) jetzt rot, Rücksetzung per `cmp` bestätigt (adversary-mutationen-7.txt). F009 geschlossen.

Produktcode in Runde 2 und 3 unverändert; nur Tests ergänzt.

## Herkunft der Vorbedingungen

Nicht konfiguriert (`precondition_origins.default_lang` nicht gesetzt).

## Verdict

VERDICT: VERIFIED — 16/16 ACs bewiesen, Findings F001–F009 geschlossen (je mindestens eine gefangene Mutation), keine Regression (Orte-Telegram byte-gleich zu origin/main), 210 passed / 0 failed.

## Geprüfte Dateien

- sha256:d8a761c8c6ff65bebce476d31c3c12f67d46d670c6b501857a1ac723f9c6c165  .claude/hooks/_kanal_parser.py
- sha256:a1f64366ff77c93fefa30cc7b0c7e96b334db992eb599056f521d1910e7f3b47  .claude/hooks/_telegram_pruefung.py
- sha256:e83e2c6000de6fd874b17c58ec1e8d0f533abc73dd83a9cc97efcd0ce0e9c0be  src/output/renderers/comparison.py
- sha256:e097bb8e71b78996b83f264e29d0c21aa7658d1a7380a191d27e6f05aca7d2f8  src/output/renderers/narrow.py
- sha256:46706f5000f32650c7e8f8627835c8b4c288a59be43406909de27bf6c71bde5a  src/output/renderers/telegram_blocks.py
- sha256:ba8120cd288200ac5a367b95a21848d685cfbbc555d43a8a2f918f50ff8b2150  src/services/placements_view_service.py

## Prüfbasis

- base: 0c94de18a0d4fdca2ca870eb3cda38409fb9ef50
- blob:b0a90285cc0b6f4b87c9483cb40622a6c683c5c5  .claude/hooks/_kanal_parser.py
- blob:36d7b7ad7c5100b491125fa42b342f996a0a2850  .claude/hooks/_telegram_pruefung.py
- blob:5f5a6e4ebd0847d871c3b9817cacaf1292dbfaac  src/output/renderers/comparison.py
- blob:81aac5a78bc2d41413ca959a6194de526fe0a9a5  src/output/renderers/narrow.py
- blob:e15132753a26e7330b7ab414b7ee78aee406ab30  src/output/renderers/telegram_blocks.py
- blob:f61a076046ec425aef60b0e575167050ead3ab14  src/services/placements_view_service.py
- fp:27858b7d761419e206962fa1a6101ad3a6b24a5e9e94a5a80bc114459c5e56c5  .claude/hooks/_kanal_parser.py
- fp:57b2e1eb00dd127f40a5a08a1d86e4bd3919a801556b16af4107c5b469f5bfc2  .claude/hooks/_telegram_pruefung.py
- fp:a9266a5d02e5189f36a5489717a6360af11841f9075c496b8f277c1ae4de189f  src/output/renderers/comparison.py
- fp:f1b25bbc90fca86d1a72d636f7f5572a5c998cca04ba3f223a27e5432cd7f31b  src/output/renderers/narrow.py
- fp:0762f56a314470a1fc97fa859b7143a21d6e8427447cc307a788dac4d9711123  src/output/renderers/telegram_blocks.py
- fp:0fa2bd0458626702dc2e582ec553f619dff3c5e2f7e287e3959a01899871a4f4  src/services/placements_view_service.py

## Geprüfte Dateien

- sha256:d8a761c8c6ff65bebce476d31c3c12f67d46d670c6b501857a1ac723f9c6c165  .claude/hooks/_kanal_parser.py
- sha256:a1f64366ff77c93fefa30cc7b0c7e96b334db992eb599056f521d1910e7f3b47  .claude/hooks/_telegram_pruefung.py
- sha256:e83e2c6000de6fd874b17c58ec1e8d0f533abc73dd83a9cc97efcd0ce0e9c0be  src/output/renderers/comparison.py
- sha256:e097bb8e71b78996b83f264e29d0c21aa7658d1a7380a191d27e6f05aca7d2f8  src/output/renderers/narrow.py
- sha256:46706f5000f32650c7e8f8627835c8b4c288a59be43406909de27bf6c71bde5a  src/output/renderers/telegram_blocks.py
- sha256:ba8120cd288200ac5a367b95a21848d685cfbbc555d43a8a2f918f50ff8b2150  src/services/placements_view_service.py

## Prüfbasis

- base: 0c94de18a0d4fdca2ca870eb3cda38409fb9ef50
- blob:b0a90285cc0b6f4b87c9483cb40622a6c683c5c5  .claude/hooks/_kanal_parser.py
- blob:36d7b7ad7c5100b491125fa42b342f996a0a2850  .claude/hooks/_telegram_pruefung.py
- blob:5f5a6e4ebd0847d871c3b9817cacaf1292dbfaac  src/output/renderers/comparison.py
- blob:81aac5a78bc2d41413ca959a6194de526fe0a9a5  src/output/renderers/narrow.py
- blob:e15132753a26e7330b7ab414b7ee78aee406ab30  src/output/renderers/telegram_blocks.py
- blob:f61a076046ec425aef60b0e575167050ead3ab14  src/services/placements_view_service.py
- fp:27858b7d761419e206962fa1a6101ad3a6b24a5e9e94a5a80bc114459c5e56c5  .claude/hooks/_kanal_parser.py
- fp:57b2e1eb00dd127f40a5a08a1d86e4bd3919a801556b16af4107c5b469f5bfc2  .claude/hooks/_telegram_pruefung.py
- fp:a9266a5d02e5189f36a5489717a6360af11841f9075c496b8f277c1ae4de189f  src/output/renderers/comparison.py
- fp:f1b25bbc90fca86d1a72d636f7f5572a5c998cca04ba3f223a27e5432cd7f31b  src/output/renderers/narrow.py
- fp:0762f56a314470a1fc97fa859b7143a21d6e8427447cc307a788dac4d9711123  src/output/renderers/telegram_blocks.py
- fp:0fa2bd0458626702dc2e582ec553f619dff3c5e2f7e287e3959a01899871a4f4  src/services/placements_view_service.py
