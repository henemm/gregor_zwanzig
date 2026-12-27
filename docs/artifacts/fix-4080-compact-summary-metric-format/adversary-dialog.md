# Adversary Dialog — fix-4080-compact-summary-metric-format
Spec: docs/specs/fast/kurzfassung-wortfunktionen-4080.md
Datum: 2026-12-27 06:05

## Checkliste
- [x] **AC-1:** Given der Ratsche-Test `test_ein_katalog_eine_verarbeitung_ratsche.py`, When er auf dem umgebauten Stand laeuft, Then ist er gruen mit `HOECHSTSTAND = 201` und ohne Eintrag fuer `compact_summary.py` in der Ausnahmeliste. — Beleg: Hoechststand 201, kein compact_summary-Eintrag in der Ausnahmeliste
- [x] **AC-2:** Given `compact_summary.py` nach dem Umbau, When der Scanner VERARBEITUNG_AUSSEN darauf laufen laesst, Then findet er 0 Stellen, und die Datei enthaelt keine Methode, die Wolken-, Niederschlags-, Wind- oder Gewitterwort selbst aus Messwerten baut (keine Umbenennung als Umgehung). — Beleg: Keine Restaufrufer der entfernten Methoden in src/tests/api/hooks
- [x] **AC-3:** Given dieselben Stundendaten wie vor dem Umbau (Wolken, Regen als Dauer/Spitze/ab/bis/Fenster, Schnee/gemischt, trocken mit und ohne Datenluecke, Wind mit Kompass und Boeen, Gewitter LOW/MED/HIGH mit Herkunft und Hagel), When die Kurzfassung in DE und EN gebaut wird, Then ist jeder Satz zeichengleich zur Ausgabe vor dem Umbau (Telegram, E-Mail, SMS-Anteil unveraendert). — Beleg: identisch (==) zur eingecheckten Golden-Datei
- [x] **AC-4:** Given die bestehenden Tests zu Kurzfassung, Gewitter, Tagesfenster und Zeitzone, When sie nach dem Umbau laufen, Then sind sie gruen, ohne Abschwaechung ihrer Zusicherungen (Aufrufe der entfernten Methoden zeigen auf die neuen metric_format-Funktionen). — Beleg: 147 Tests der betroffenen Dateien gruen

## Dialog

### Runde 1
Runde 1 (Beweisaufnahme): 147 Tests der betroffenen Dateien gruen (Kurzfassung, Tagesfenster, Hagel-Gewitter, slice6, utc_localtime, Ratsche, Golden). Golden unabhaengig neu erzeugt: src mit HEAD-Versionen von compact_summary.py und metric_format.py ueberlagert, baue_saetze() ergibt 62 Saetze, identisch (==) zur eingecheckten Golden-Datei. Diff gelesen: Funktionskoerper zeichengleich umgezogen, self._tz/_lang/_has_gap durch Parameter ersetzt, ungenutzter Parameter mc entfallen. Keine Restaufrufer der entfernten Methoden in src/tests/api/hooks. Hoechststand 201, kein compact_summary-Eintrag in der Ausnahmeliste.

### Runde 2
Runde 2 (Mutationen, je per String-Ersetzung, Sicherungskopie extern, danach diff -q identisch): Regengrenze 0.1->0.3; Boeen-Faktor 1.3->1.5; has_gap im Satz entfernt; has_gap im Aufrufer auf False; tz im Aufrufer auf UTC (Niederschlag, Wind, Gewitter je einzeln); lang im Wind-Aufruf fest de; wind_dir_enabled fest True; Boeen-Stunde ohne local_hour; Hagel-Hinweis entfernt; LOW-Zweig des Gewitters abgeschaltet; Fenster-Wolkenmittel abgeschaltet; Wolken-Emoji->Prozent; Kompass ohne Auswahl; Schnee-Wortgruppe abgeschaltet; Wolken-Aufruf entfernt. Alle 15 Mutationen rot (Golden-Test test_ac3_jeder_satz_zeichengleich). Alle Dateien nach jeder Mutation identisch wiederhergestellt.

### Runde 3
Confirmation AC-1: Code reference: tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py:1 ; Evidence: HOECHSTSTAND 201, Ausnahmeliste ohne compact_summary.py ; Status: CONFIRMED
Confirmation AC-2: Code reference: src/output/renderers/compact_summary.py:243 ; Evidence: Kern ruft nur wolken_satz/niederschlag_satz/wind_satz/gewitter_satz ; Status: CONFIRMED
Confirmation AC-3: Code reference: src/output/metric_format.py:1253 ; Evidence: Golden gegen HEAD-Code identisch, 17 Mutationen rot ; Status: CONFIRMED
Confirmation AC-4: Code reference: tests/tdd/test_utc_localtime.py:1 ; Evidence: Bestandstests gruen, nur Aufrufumleitung ; Status: CONFIRMED

### Runde 4
Confirmations (Status CONFIRMED fuer AC-1 bis AC-4), Belege je Datei:
Code reference: tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py:1
Code reference: src/output/renderers/compact_summary.py:243
Code reference: src/output/metric_format.py:1253
Code reference: tests/tdd/test_utc_localtime.py:1

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Herkunft der Vorbedingung lang="de" (Default in den neuen metric_format-Funktionen): unveraendert aus dem Stand vor dem Umzug (_sprache() lieferte getattr(self,"_lang","de")); der einzige Produktaufrufer (compact_summary.format_weather_summary) reicht lang ausdruecklich durch, Gegenprobe: lang fest "de" im Wind-Aufruf macht den Golden-Test rot (EN-Faelle).

## Verdict
**VERIFIED**

Alle vier ACs belegt. Golden unabhaengig gegen den HEAD-Code bestaetigt (62 von 62 Saetzen gleich), 17 Mutationen (Schwellen, Satzbausteine, tz/lang/has_gap/wind_dir im Aufrufer, Aufrufentfernung) alle vom Golden-Test gefangen, Dateien exakt wiederhergestellt. Beobachtung LOW: _RAIN_DETECT=0.1 steht jetzt als Modulkonstante in metric_format statt im Katalog (reiner Umzug, ausserhalb des Scope). Mutationen wirken nur ueber den Golden-Test; die Bestandstests allein haetten keine davon gefangen (nicht geprueft einzeln, -x).

## Geprüfte Dateien

- sha256:f1412a3a7e2ef73ebe7691ec42abb3a5e94323f9190c3ceff9749e33e4a202ad  src/output/metric_format.py
- sha256:b76fb96e6f05c39a44af9ad6850e18678bf6b081ab809903ff09c259682f80aa  src/output/renderers/compact_summary.py
- sha256:bd0dc7c368ce6b42b52fcb2992b1ddaf099d4c954a35d6993aaf8e3999fedcf1  tests/tdd/test_utc_localtime.py
- sha256:5a39c874417377379fd22b3d90c7f92618c365383828f6729ad02b92a03c21fd  tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py

## Prüfbasis

- base: fd9c66da682e00a703441c18ccbbd516fa3e3cd6
- blob:35d91b7a2cd08f9332222a8ef12800698e424859  src/output/metric_format.py
- blob:4f7fbb851af5e191ec0ffe7ecefaba89eb93ee0a  src/output/renderers/compact_summary.py
- blob:9ec7697ea435720c465a5d988dd5525a7a4705f4  tests/tdd/test_utc_localtime.py
- blob:21ef5ae21d93b09588147701adfeb831e75dc2e2  tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py
- fp:573504ff9bc6cb1790881a762fcfa52d64a7f9b5388dfbbd17dbab213acab568  src/output/metric_format.py
- fp:b69114d1b81cd7c3d8b34d0b4181ed7541aa3bc3480465e20f065afa0ac4f47f  src/output/renderers/compact_summary.py
- fp:1997653d0e4e451d197f2ecdb8dbed840d5b436ba84ca691552da4f47f6dc3f7  tests/tdd/test_utc_localtime.py
- fp:89575425bfd0f32e2318647196e3320890cb760abb598922d47356bccc9f85ab  tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py
