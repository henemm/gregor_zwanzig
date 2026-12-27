# Adversary Dialog — telegram-schmalform-gewitter-fuss
Spec: docs/specs/fast/telegram-schmalform-gewitter-fuss-4081.md
Datum: 2026-12-27 09:14

## Checkliste
- [x] **AC-1:** Given ein Trip mit Gewitterstufe LOW, MED, HIGH oder NONE im Tagesfenster und jede Kombination aus Datenlücke (`has_gap`, Lücke im Fenster) und Hagelhinweis, When die Telegram-Kurzform gerendert wird, Then ist der Text (Fußzeile und Kurzübersicht) Zeichen für Zeichen identisch mit dem Stand vor der Änderung (Gegenprobe vorher/nachher je Fall). — Beleg: diff zu tests/golden/telegram_schmalform_4081/soll.json leer
- [x] **AC-2:** Given der Quelltext nach der Änderung, When der Katalog-Scanner (`scanne_python`) über `narrow.py` läuft, Then meldet er VERARBEITUNG_AUSSEN höchstens 3 Mal, und `_thunder_severity`, `_day_window_thunder_severity`, `_tg_day_footer` sind in `narrow.py` weder definiert noch aufgerufen. — Beleg: 12 benannte Testdateien, -v: 2557 passed, 0 failed
- [x] **AC-3:** Given die Ausnahmeliste und die Ratsche, When `test_ein_katalog_eine_verarbeitung_ratsche.py` läuft, Then ist sie grün mit `narrow.py` VERARBEITUNG_AUSSEN höchstens 3 (nach Zusammenführung mit main: 0) und `HOECHSTSTAND` passend dazu (143). — Beleg: HOECHSTSTAND 143
- [x] **AC-4:** Given Punkte mit gemischten Stufen (NONE, LOW, HIGH, None), When `metric_format.tagesfenster_gewitter` aufgerufen wird, Then liefert sie die höchste Stufe in kanonischer Ordnung (HIGH), bei leerer Menge oder nur None `ThunderLevel.NONE`. — Beleg: worst_row = hits[-1] (12 rot)
- [x] **AC-5:** Given die bestehenden Telegram-, SMS- und Mail-Tests (Footer, Gewitter-Wortskala, Kurzübersicht), When sie nach Umstellung der Importe laufen, Then sind sie grün. — Beleg: 12 benannte Testdateien, -v: 2557 passed, 0 failed

## Dialog

### Runde 1
Code reference: src/output/metric_format.py:1876 (tagesfenster_gewitter), src/output/metric_format.py:1963 (tg_tagesfuss), src/output/renderers/narrow.py:1125 (Aufruf tg_tagesfuss), src/output/renderers/narrow.py:631 (worst_row Rueckfall).
Nachpruefung nach Rebase auf origin/main. (a) Keine Konfliktmarker; fmt_val-Block (#4078) in metric_format.py vorhanden; #4080-Kommentare in der Ratsche; HOECHSTSTAND 143; git diff origin/main..HEAD --stat: 17 Dateien, nur #4081-Umfang.
(b) AC-1: git archive origin/main in Wegwerf-Kopie, Golden-Test mit --erzeugen gegen den Vor-Stand-Code (narrow._thunder_severity dort vorhanden): 112 Faelle, diff zu tests/golden/telegram_schmalform_4081/soll.json leer. Kopie geloescht.
(c) 12 benannte Testdateien, -v: 2557 passed, 0 failed (docs/artifacts/telegram-schmalform-gewitter-fuss/nachpruefung-run1.txt).
Kein Befund in Runde 1.

### Runde 2
Code reference: src/output/metric_format.py:1876, src/output/renderers/narrow.py:631.
(d) Mutationen per String-Ersetzung mit externer Sicherung (scratchpad/adv), alle getoetet: Hagel im Tagesfuss entfernt (32 rot), thunder_gap immer False (42 rot), Luftmasse bei LOW entfernt (25 rot), Ampelstufe der Kurzuebersicht neutral (72 rot), worst_row = hits[-1] (12 rot), Luecken-Fragezeichen im Rueckfallpfad (2 rot). Danach cmp identisch zur Sicherung, git status ohne Produktaenderung. Ein erster Versuch mit veralteter Sicherung wurde per git show HEAD zurueckgeschrieben (Baum vorher sauber) und der Lauf komplett wiederholt.
Gegenpruefung: Tests pruefen an der Wirkstelle (erste Telegram-Nachricht ueber den Renderer-Einstieg), nicht nur an der Funktion. Kein Befund.

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Alle Vorbedingungen (Spec, Soll-Golden, Ratsche, Vor-Stand-Code) stammen aus dem Repo: Spec docs/specs/fast/telegram-schmalform-gewitter-fuss-4081.md, Soll aus origin/main-Code neu erzeugt und verglichen. Keine Annahmen ausserhalb des Repos.

## Verdict
**VERIFIED**

Zusammenfuehrung korrekt, Golden zeichengleich zum Vor-Stand, 2557 Tests gruen, 6 Mutationen getoetet, Produktdateien unveraendert.

## Geprüfte Dateien

- sha256:fc0f7833536c8a72bd4848247d2da95be696116ec5082e4e5d000cdf6c0efe02  src/output/metric_format.py

## Prüfbasis

- base: 91ff039deba147adf6971ddde81fb5e823f9a2f8
- blob:77501cd0978e5456076217df38bde443b2d5d699  src/output/metric_format.py
- fp:939b293b81b8039ff6b83d0aca45be111c2fe5aed1f8daa8901607f16f7720aa  src/output/metric_format.py

## Geprüfte Dateien

- sha256:fc0f7833536c8a72bd4848247d2da95be696116ec5082e4e5d000cdf6c0efe02  src/output/metric_format.py

## Prüfbasis

- base: 91ff039deba147adf6971ddde81fb5e823f9a2f8
- blob:77501cd0978e5456076217df38bde443b2d5d699  src/output/metric_format.py
- fp:939b293b81b8039ff6b83d0aca45be111c2fe5aed1f8daa8901607f16f7720aa  src/output/metric_format.py
