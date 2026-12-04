---
entity_id: feat_3712_trip_telegram_achtung
type: feature
created: 2026-12-04
updated: 2026-12-04
status: draft
version: "1.0"
workflow: feat-3712-trip-telegram-achtung
tags: [telegram, trip, renderer, adr-0136, scheibe-c]
---

# Telegram ohne Textwüste, Scheibe C: Trip-Briefing mit „Achtung“-Block in der ersten Nachricht

## Approval

- [ ] Approved

## Purpose

Das Trip-Telegram (Stil `rich`) schickt Kopf, amtliche Warnung und Kurzübersicht heute als bis zu fünf getrennte Nachrichten mit Kürzelzeilen ohne Hervorhebung; ob etwas los ist, muss der Wanderer selbst herauslesen. Neu steht in der ersten Nachricht oben die Antwort („Achtung“ mit Ampelpunkt, schlimmstem Wert, Uhrzeit und Segmenten oder „✅ nichts Auffälliges“), darunter je Wert eine Zeile, die Datenhinweise sind aufklappbar und der Ausblick ist eine `<pre>`-Tabelle (PO-Entscheidung 2 vom 02.12.2026 aus Issue #3710, umgesetzt in Issue #3712). Die Stundentabellen je Segment bleiben unverändert.

## Source

- **File:** `src/output/renderers/narrow.py`
- **Identifier:** `render_telegram_bubbles_mit_ampel` (Kopf, „nicht abrufbar“, Starkregen, `_official_alert_bubble`, Kurzübersicht, `_outlook_lines`), `_overview_line`; Muster `src/output/renderers/comparison.py` (`_telegram_wertzeilen`, `_telegram_warn_zeilen`, `_ausblick_tageszeilen`); Bausteine `src/output/renderers/telegram_blocks.py`

> **Schicht-Hinweis:** Python-Core (`src/output/`, `src/services/`, `src/i18n/`) plus Staging-Prüfung in `.claude/hooks/`. Keine Go- und keine Frontend-Änderung.

> **Querschnitts-Prüfpunkte:**
> - **Trip/Ortsvergleich-Teilung:** Es entsteht kein neues Compare-Pendant. Wertzeile, aufklappbarer Block und `<pre>`-Tabelle kommen aus dem geteilten `telegram_blocks.py`; der Ausblick-Zeilenbau wandert von `comparison.py` nach `narrow.py` und wird von beiden Seiten genutzt (ein Code, Orte-Ausgabe byte-gleich).
> - **Mandantentrennung:** Versand nur an die Empfänger des jeweiligen Nutzers; `user_id` aus dem Aufrufkontext, nie `"default"`; Test mit zwei Nutzern (AC-15).
> - **Kanäle:** E-Mail, SMS und Premium-SMS bleiben inhaltlich und byte-genau unverändert; ebenso die Telegram-Kurzform und der Orte-Telegram (ADR-0095, AC-12).

## Estimated Scope

- **LoC:** Produkt ca. 300; dazu Testnachzug und 2 Goldens
- **Files:** ca. 8 Produktdateien + 1 Hook + Doku (ADR, Format-Doku); ca. 15 Bestandstestdateien und 2 Goldens werden nachgezogen
- **Effort:** high

**Scope-Hinweis (bewusste Überschreitung der Grenzen ±250 LoC / 4–5 Dateien):** Renderer und Staging-Prüfung (`.claude/hooks/_telegram_pruefung.py`) sind nicht teilbar. Würde der Renderer ohne die Prüfung gemergt, meldet die Staging-Prüfung das neue Format als Fehler; würde die Prüfung zuerst umgebaut, scheitert sie am alten Format. Ebenso hängt das Format-Beispiel (`placements_view_service`) an der neuen Struktur, und die Bestandstests (feste Nachrichten-Indizes, Kopf-Orakel) sind nur zusammen mit der Struktur änderbar. Ein lieferbarer Zwischenstand entsteht bei weiterer Teilung nicht.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `src/output/renderers/narrow.py` | module | Trip-Telegram-Renderer, wird umgebaut |
| `src/output/renderers/telegram_blocks.py` | module | `wert_zeile`, `aufklappbar`, `pre_tabelle`, `stunde`, `AMPEL_PUNKT` (geteilt mit Orte) |
| `src/output/renderers/comparison.py` | module | Orte-Vorlage; importiert `_ausblick_tageszeilen` künftig aus `narrow.py` |
| `src/app/ampel.py` (`ampel_stufe`, `ampel_schaerfe`, `gelb_oder_schlechter`, `schlimmster_index`, `thunder_color`) | module | Stufe/Schärfe je Wertzeile, Segmentzuordnung |
| `src/app/metric_catalog.py` (Feld `symbol`) | module | Symbol je Wertzeile |
| `src/output/renderers/alert/render.py` (`_esc`) | module | HTML-Escaping (ADR-0012) |
| `src/output/renderers/trip_report.py` | module | einziger Produktiv-Aufrufer, liefert `report.telegram_bubbles` |
| `src/services/notification_service.py` | module | Versand je Nachricht, `_prepend_hint` vor die erste Nachricht (unverändert) |
| `src/services/placements_view_service.py` | module | `_telegram_kurzuebersicht` (Format-Beispiel) findet den neuen Block |
| `src/i18n/messages/{de,en}/` | katalog | neue Nutzertexte (ADR-0104) |
| `.claude/hooks/_telegram_pruefung.py`, `_kanal_parser.py` | hook | Staging-Prüfung Trip-Telegram |
| `docs/adr/0014`, `0095`, `0104`, `0124`, `0134` | doku | Bezug und Abgrenzung |
| `docs/specs/modules/telegram_orte_steckbrief.md` | spec | Scheibe A derselben Reihe (Vorbild) |

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/output/renderers/narrow.py` | MODIFY | `_overview_line` zerlegen (interne Funktion liefert Label, Wert, Stufe, Schärfe; String-Hülle byte-gleich); erste Nachricht (Kopf, Hinweise, Achtung, Auf einen Blick, Datenhinweise); Ausblick als `<pre>`; `_ausblick_tageszeilen` hierher verlegt |
| `src/output/renderers/comparison.py` | MODIFY | `_ausblick_tageszeilen` aus `narrow.py` importieren; Orte-Ausgabe byte-gleich |
| `src/output/renderers/telegram_blocks.py` | MODIFY | ggf. Helfer für Warnzeile `{Ampelpunkt} <b>{Ereignis}</b> · {Zeitraum}` (gemeinsam mit Orte) |
| `src/i18n/messages/de/*.json`, `src/i18n/messages/en/*.json` | MODIFY | „Achtung“, „nichts Auffälliges“/„nothing notable“, „Auf einen Blick“/„At a glance“, „Hinweise zu den Daten“/„Notes on the data“, „Wetterlage“/„Air mass“ |
| `src/services/placements_view_service.py` | MODIFY | `_telegram_kurzuebersicht` findet den „Auf einen Blick“-Block der ersten Nachricht |
| `.claude/hooks/_telegram_pruefung.py`, `.claude/hooks/_kanal_parser.py` | MODIFY | Staging-Prüfung für das neue Format (siehe Implementation Details); **braucht PO-override (Infrastruktur-Gate)** |
| `docs/adr/0136-trip-telegram-erste-nachricht-achtung.md` | CREATE | löst ADR-0014 nur für Kopf/Warnung/Kurzübersicht ab |
| `docs/adr/README.md` | MODIFY | Index-Eintrag (`tests/test_adr_index_drift.py`) |
| `docs/reference/telegram_format.md` | MODIFY | §2 Trip-Telegram nachziehen |
| `tests/golden/telegram_briefing/*` (2 Goldens) | MODIFY | neu erzeugt |
| ca. 15 Bestandstestdateien (u. a. `test_telegram_briefing_golden.py`, `test_issue_1001_telegram_bubbles.py`, `test_channel_metric_matrix.py`, `test_fix_3591_tg_kopf_datum.py`, `test_fix_3048_altbestand_telegram_kopf.py`, `test_telegram_metric_notice.py`, `test_telegram_official_alert_bubble.py`, `test_telegram_trip_unavailable_hint.py`, `test_starkregen_kurzfristhinweis.py`, `test_3573_telegram_validator.py`, `test_3573_staging_kanal_pruefen.py`) | MODIFY | Index-/Kopf-Orakel auf die neue Struktur; Paritäts- und Inhaltsaussagen bleiben in voller Stärke |
| `tests/` (neue Testdatei Trip-Achtung) | CREATE | siehe Test Plan |

## Implementation Details

**Erste Nachricht (HTML).** Reihenfolge:
1. `<b>🥾 {Trip-Name}</b>`
2. `{Briefing-Art} · {Datum}`, falls eine Wetterlage vorliegt ` · Wetterlage: {Label}` (EN ` · Air mass: {Label}`); ersetzt die bisherige Zeile `WL: …`. Das Label bleibt unübersetzt (Protokoll-Token).
3. Leerzeile
4. ggf. Zeile „amtliche Warnungen nicht abrufbar“, ggf. Starkregen-Kurzfristhinweis
5. `<b>Achtung</b>` plus Zeilen ODER `✅ nichts Auffälliges` (EN `✅ nothing notable`)
6. Leerzeile, `<b>Auf einen Blick</b>` (EN `<b>At a glance</b>`) plus Wertzeilen
7. `<blockquote expandable><b>Hinweise zu den Daten</b>` (EN „Notes on the data“) mit Tages-Fußzeile, Ersatzquellen-Zeilen, Vortag-Zeile, Kappungshinweis und Quelle(n) der amtlichen Warnung. Ein leerer Hinweisblock entfällt.

Die bisherigen eigenen Nachrichten für Kopf, „nicht abrufbar“, Starkregen, amtliche Warnung und Kurzübersicht entfallen. `_prepend_hint` setzt Nachhol-Hinweise weiterhin vor die erste Nachricht.

**Wertzeilen (Variante B, eine Rechenquelle).** Der Wert kommt aus derselben Berechnung wie heute `_overview_line`, damit die Parität zu SMS und Mail unverändert bleibt. `_overview_line` wird zerlegt: eine interne Funktion liefert (Label, Wert, Stufe, Schärfe); die String-Hülle für Altaufrufer bleibt byte-gleich. Dargestellt wird über `telegram_blocks.wert_zeile` als `{Symbol} {Label} {Wert}` (Symbol aus `metric_catalog.symbol`, Label ausgeschrieben und lokalisiert wie im Orte-Steckbrief; `@h` wird zu „ · 14 Uhr“ bzw. „ · 14:00“). Ab Stufe gelb tragen Zeilen Ampelpunkt und Fettdruck. Die Stufe entsteht dort, wo die Zahlen schon vorliegen: schlechtere Hälfte (`ampel_schaerfe`) der bereits berechneten Zahlen; Gewitter über die Gewitterstufe (`thunder_color`); Bewölkung: Stufe aus der Zahl, Anzeige aus dem Text; Sonnenstunden über den Tageswert; Größen ohne Schwellen erhalten keine Stufe. HTML-Zeilen laufen nicht durch `_wrap`; Nutzertexte (Trip-Name, Ereignis) laufen durch das gemeinsame Escaping.

**Achtung-Block.** Er enthält genau die Wertzeilen mit Stufe ≥ gelb, mit identischem Text wie in „Auf einen Blick“ (eine Quelle, kein Widerspruch), sortiert nach Schärfe absteigend. Zusatz ` · {Segmente}`: Segmente bzw. Ziel, deren Stundenzeilen (`seg_tables`) für diese Größe gelb oder schlechter erreichen; ist die Liste leer, entfällt der Zusatz (nie ein Segment erfinden, denn das Tagesfenster reicht über die Gehzeit hinaus). Danach je amtlicher Warnung (Trip-Telegram-Schwelle wie heute) eine Zeile `{Ampelpunkt} <b>{Ereignis}</b> · {Zeitraum}` nach dem Muster von `comparison._telegram_warn_zeilen`; eine Warnung allein genügt für den Achtung-Block. Ohne Wert ≥ gelb und ohne Warnung steht `✅ nichts Auffälliges`.

**Ausblick.** Kopf `3-Tages-Ausblick` (EN `3-day outlook`) und ein `<pre>`-Block aus demselben Zeilenbau wie bei Orten (`_ausblick_tageszeilen` wandert nach `narrow.py`). Zustandszeile „kein Ausblick“ und Abschalt-Regeln bleiben unverändert.

**Unverändert:** Segment-Nachrichten (Stundentabellen), Aktionen-Nachricht mit Tastatur, Telegram-Kurzform, Mail, SMS, Premium-SMS, Orte-Telegram.

**Länge:** Die erste Nachricht bleibt im Maximalfall (alle wählbaren Größen, mindestens drei amtliche Warnungen, Ersatzquellen, Vortag, Kappungshinweis) unter 4096 Zeichen.

**Nachzug Format-Beispiel:** `placements_view_service._telegram_kurzuebersicht` sucht bisher eine Nachricht, deren erste Zeile der alte Kurzübersicht-Kopf ist, und würde ohne Anpassung nichts mehr finden; es liest künftig den Block „Auf einen Blick“ der ersten Nachricht.

**Nachzug Staging-Prüfung (`.claude/hooks/_telegram_pruefung.py`, bei Bedarf `_kanal_parser.py`):** Die Übersicht wird innerhalb der ersten Nachricht gefunden; Wertzeilen „Symbol Label Wert“ werden über die vorhandenen Orte-Parser-Helfer in `_kanal_parser.py` gelesen; Datenhinweise werden im aufklappbaren Block geprüft; der Achtung-Block muss genau die Zeilen ≥ gelb enthalten. Eine Änderung in `.claude/hooks` braucht den PO-override des Infrastruktur-Gates. Das ist unvermeidlich, weil die Staging-Prüfung sonst das neue Format als Fehler meldet; Renderer und Prüfung werden im selben PR ausgeliefert.

## Expected Behavior

- **Input:** Trip-Briefing (Morgen/Abend), Telegram im Stil `rich`, Sprache DE oder EN, Empfänger des Nutzers.
- **Output:** Erste Nachricht (Kopf, Hinweise, Achtung oder ✅, Auf einen Blick, aufklappbare Datenhinweise), danach je Segment eine Stundentabellen-Nachricht, der Ausblick, zuletzt die Aktionen-Nachricht mit Tastatur.
- **Side effects:** Weniger Telegram-Sendungen je Briefing (fünf Nachrichten entfallen, eine kommt hinzu); Staging-Mitschrift je Nachricht.

## Acceptance Criteria

- **AC-1:** Given ein Trip-Briefing in deutscher Sprache mit Wetterlage / When das Telegram im Stil rich erzeugt wird / Then beginnt die erste Nachricht mit dem fetten Trip-Namen mit 🥾, der Zeile „Briefing-Art · Datum · Wetterlage: Label“ und einer Leerzeile, und die bisherige Zeile „WL: …“ kommt nirgends mehr vor.
  - Test: Echter Renderer-Aufruf mit Wetterlage-Fixture; Zeilenstruktur der ersten Nachricht.
- **AC-2:** Given ein Trip-Briefing eines englischsprachigen Nutzers / When das Telegram erzeugt wird / Then stehen in der ersten Nachricht „Air mass: Label“, „At a glance“ und „Notes on the data“ auf Englisch, das Wetterlage-Label bleibt unübersetzt, und der Katalog-Paritätstest DE/EN bleibt grün.
  - Test: Renderer-Aufruf EN; Katalog-Parität über den bestehenden Test.
- **AC-3:** Given Werte, die nach der Ampel gelb oder schlechter sind / When die erste Nachricht erzeugt wird / Then steht unter der fetten Überschrift „Achtung“ je solchem Wert eine Zeile mit Ampelpunkt, Symbol, ausgeschriebenem Namen, fettem Wert mit Uhrzeit („bis 91 km/h · 16 Uhr“) und den betroffenen Segmenten, sortiert vom schärfsten Wert abwärts.
  - Test: Renderer-Aufruf mit Gewitter-Testdaten aus Konzept Szenario 1; Zeilen, Fettdruck, Reihenfolge.
- **AC-4:** Given ein Trip ohne Wert ab gelb und ohne amtliche Warnung / When die erste Nachricht erzeugt wird / Then steht statt des Achtung-Blocks die Zeile „✅ nichts Auffälliges“ (EN „✅ nothing notable“), und die Überschrift „Achtung“ erscheint nicht.
  - Test: Renderer-Aufruf mit ruhiger Lage in DE und EN.
- **AC-5:** Given ein Wert ab gelb / When die erste Nachricht erzeugt wird / Then ist der Text seiner Zeile im Achtung-Block Zeichen für Zeichen derselbe wie seine Zeile unter „Auf einen Blick“, es kann also nie 91 km/h oben und 90 km/h unten stehen.
  - Test: Renderer mit Böen-Fixture; Vergleich jeder Achtung-Wertzeile mit der Zeile im Blick-Block.
- **AC-6:** Given ein Trip mit amtlicher Warnung der Trip-Telegram-Schwelle / When das Briefing erzeugt wird / Then erscheint die Warnung als Zeile „Ampelpunkt, fetter Ereignisname, Zeitraum“ am Ende des Achtung-Blocks und es gibt keine eigene Warn-Nachricht mehr; eine Warnung allein genügt für den Achtung-Block.
  - Test: Renderer mit Warn-Fixture ohne auffälligen Wert; Nachrichtenzahl und Warnzeile.
- **AC-7:** Given eine nicht abrufbare amtliche Warnquelle und ein Starkregen-Kurzfristhinweis / When die erste Nachricht erzeugt wird / Then stehen die Zeile „amtliche Warnungen nicht abrufbar“ und der Starkregen-Hinweis in der ersten Nachricht über dem Achtung-Block und nicht in eigenen Nachrichten.
  - Test: Renderer-Aufruf mit beiden Bedingungen; Position in Nachricht 1, keine Zusatznachricht.
- **AC-8:** Given Werte mit grüner und mit gelber oder schlechterer Stufe / When „Auf einen Blick“ erzeugt wird / Then steht jeder Wert in einer eigenen Zeile „Symbol Label Wert“, nur Werte ab gelb tragen Ampelpunkt und Fettdruck, und eine Stundenangabe erscheint als „· 14 Uhr“ (DE) bzw. „· 14:00“ (EN), nie als „@14“.
  - Test: Renderer DE und EN mit Werten in allen Stufen, inklusive Gewitter, Bewölkung, Sonnenstunden und einer Größe ohne Schwellen.
- **AC-9:** Given Datenhinweise (Tages-Fußzeile, Ersatzquellen, Vortag, Kappungshinweis, Quelle der amtlichen Warnung) / When die erste Nachricht erzeugt wird / Then stehen sie gemeinsam in einem aufklappbaren Block „Hinweise zu den Daten“ am Ende, und ohne solche Hinweise entfällt der Block ganz.
  - Test: Renderer mit und ohne Hinweisbedingungen; Struktur des aufklappbaren Blocks.
- **AC-10:** Given ein Trip mit mehrtägigem Ausblick / When das Briefing erzeugt wird / Then steht der „3-Tages-Ausblick“ als Überschrift mit einer `<pre>`-Tabelle, und ohne verfügbaren Ausblick bleibt die bisherige Zustandszeile samt Abschalt-Regeln erhalten.
  - Test: Renderer mit und ohne Ausblick-Daten; `<pre>`-Block, Zustandszeile.
- **AC-11:** Given ein Trip mit mehreren Segmenten / When das Briefing erzeugt wird / Then bleiben die Stundentabellen-Nachrichten je Segment sowie die Aktionen-Nachricht mit Tastatur Zeichen für Zeichen unverändert, und eine vorhandene Tastatur hängt weiter nur an der letzten Nachricht.
  - Test: Vergleich der Segment- und Aktionen-Nachrichten mit dem bisherigen Stand; Tastaturposition.
- **AC-12:** Given dasselbe Trip-Briefing / When es über E-Mail, SMS, Premium-SMS und Telegram erzeugt wird / Then sind SMS, Premium-SMS, Mail und die Telegram-Kurzform sowie der Orte-Telegram Zeichen für Zeichen unverändert, und die Zahlen der Wertzeilen sind gleich den Zahlen in der SMS.
  - Test: Renderer-Aufrufe aller Kanäle; Goldens unverändert; Zahlenvergleich Wertzeilen gegen SMS-Text.
- **AC-13:** Given eine Nachholung oder ein Hinweis, der vor das Briefing gesetzt wird / When der Versand vorbereitet wird / Then steht der Hinweis vor der ersten Nachricht (unverändert zu heute), und das Format-Beispiel im Frontend-Dialog zeigt den neuen Block „Auf einen Blick“.
  - Test: Aufruf der Hinweis-Logik mit echtem Renderer; Aufruf von `placements_view_service` mit echtem Trip.
- **AC-14:** Given der Maximalfall mit allen wählbaren Größen, mindestens drei amtlichen Warnungen, Ersatzquellen, Vortag und Kappungshinweis / When die erste Nachricht erzeugt wird / Then bleibt sie unter 4096 Zeichen, und keine Zeile des Achtung-Blocks oder der Wertzeilen geht verloren.
  - Test: Renderer mit Maximal-Fixture; Länge und Vollständigkeit der Zeilen.
- **AC-15:** Given zwei Nutzer mit je eigenem Trip und eigenem Telegram-Chat / When beide Briefings versendet werden / Then bekommt jeder Nutzer nur die Nachrichten seines Trips an seinen Chat, und nichts vom Trip des anderen taucht auf.
  - Test: Zwei-Nutzer-Test mit getrennten Chat-IDs gegen lokalen Fake-Telegram-Server; Zuordnung der Sendungen.
- **AC-16:** Given eine echt zugestellte Staging-Mitschrift eines Trip-Briefings im neuen Format / When die Staging-Prüfung läuft / Then endet sie mit Exit 0, findet Übersicht, Wertzeilen, Datenhinweise im aufklappbaren Block und einen Achtung-Block mit genau den Zeilen ab gelb, und bei einem verfälschten Wert (Achtung-Zeile weicht von der Blick-Zeile ab) endet sie mit Exit ungleich 0.
  - Test: Prüfung gegen gültige und gezielt verfälschte Mitschrift-Dateien (Kern-Schicht); Live-E2E über die Staging-Mitschrift in `/e2e-verify`.

## Test Plan

### Automated Tests (TDD RED)
- [ ] Test 1: GIVEN Trip mit Wetterlage WHEN Renderer DE THEN Kopfstruktur, kein „WL:“ (AC-1)
- [ ] Test 2: GIVEN EN-Nutzer WHEN Renderer THEN englische Texte, Katalog-Parität (AC-2)
- [ ] Test 3: GIVEN Werte ≥ gelb WHEN Renderer THEN Achtung-Zeilen mit Punkt, Fett, Segmenten, Sortierung (AC-3)
- [ ] Test 4: GIVEN ruhige Lage WHEN Renderer DE/EN THEN „✅“-Zeile ohne „Achtung“ (AC-4)
- [ ] Test 5: GIVEN Wert ≥ gelb WHEN Renderer THEN Achtung-Text == Blick-Zeile (AC-5)
- [ ] Test 6: GIVEN Warnung WHEN Renderer THEN Warnzeile im Achtung-Block, keine Warn-Nachricht (AC-6)
- [ ] Test 7: GIVEN „nicht abrufbar“ und Starkregen WHEN Renderer THEN beides in Nachricht 1 (AC-7)
- [ ] Test 8: GIVEN alle Stufen WHEN Renderer THEN Wertzeilen, Punkt/Fett nur ab gelb, „· 14 Uhr“/„· 14:00“ (AC-8)
- [ ] Test 9: GIVEN Datenhinweise WHEN Renderer THEN aufklappbarer Block, ohne Hinweise entfällt er (AC-9)
- [ ] Test 10: GIVEN Ausblick WHEN Renderer THEN `<pre>`-Tabelle, Zustandszeile erhalten (AC-10)
- [ ] Test 11: GIVEN Segmente WHEN Renderer THEN Segment- und Aktionen-Nachrichten unverändert (AC-11)
- [ ] Test 12: GIVEN alle Kanäle WHEN Renderer THEN Kurzform/SMS/Mail/Orte byte-gleich, Zahlen gleich SMS (AC-12)
- [ ] Test 13: GIVEN Hinweis und Format-Beispiel WHEN Aufruf THEN Hinweis vor Nachricht 1, Beispiel findet Block (AC-13)
- [ ] Test 14: GIVEN Maximalfall WHEN Renderer THEN erste Nachricht < 4096 (AC-14)
- [ ] Test 15: GIVEN zwei Nutzer WHEN Versand THEN strikte Trennung (AC-15)
- [ ] Test 16: GIVEN gültige/verfälschte Mitschrift WHEN Staging-Prüfung THEN Exit 0 / != 0 (AC-16)

Testpolitik: keine `Mock()`/`patch()`/`MagicMock`; echte Renderer-Aufrufe, Versand gegen lokalen Fake-Telegram-Server bzw. Staging-Mitschrift. Goldens `tests/golden/telegram_briefing/*` werden neu erzeugt, Kurzform- und Orte-Goldens bleiben unverändert. Live-E2E nur in `/e2e-verify` gegen Staging. Tests werden mit benannten Dateien aufgerufen (kein `uv run pytest` ohne Dateinamen).

## Definition of Done

- [ ] AC-1 bis AC-16 durch benannte Tests abgedeckt und grün (Kern-Schicht ohne Netz, keine Mocks).
- [ ] Goldens `tests/golden/telegram_briefing/*` aktualisiert; Kurzform-, SMS-, Mail- und Orte-Goldens unverändert.
- [ ] Mutations-Gegenprobe: abweichende Stufe zwischen Achtung und Blick-Zeile, Fett/Ampelpunkt unter gelb, erfundene Segmente, unescapter Trip-Name oder fehlende Warnzeile machen mindestens einen Test rot.
- [ ] ADR-0136 angelegt, `docs/adr/README.md` und `docs/reference/telegram_format.md` §2 nachgezogen (`tests/test_adr_index_drift.py` grün).
- [ ] Staging: echt zugestelltes Trip-Briefing besteht die Staging-Prüfung (Exit 0); Hook-Änderung mit PO-override im selben PR wie der Renderer.

## Out of Scope

- Route-Zeile („Start → … → Ziel“) im Kopf, Segment-Zeitfenster im Segmentkopf und Wegfall der Aktionen-Nachricht: Prototyp-Ideen ohne PO-Entscheidung, nicht Teil von #3712.
- Telegram-Kurzform (#3706), Alarm-Nachrichten (#3713), amtliche Warnung/Entwarnung als eigene Nachricht (#3714), Orte-Telegram (Scheibe A, erledigt).
- Keine Änderung an E-Mail, SMS, Premium-SMS.

## Known Limitations

- Die Segmentliste im Achtung-Zusatz stammt aus den Stundenzeilen der Segmente. Ein Wert ≥ gelb, der nur im Tageswert außerhalb der Gehzeit vorkommt, erscheint ohne Segmentzusatz (bewusst, nichts wird erfunden).
- `<blockquote expandable>` mit `<pre>` degradiert beim HTTP-400-Fallback des Senders zu Klartext (Inhalt bleibt erhalten).
- Symbole in `<pre>`-Tabellen verschieben Spalten leicht, weil Telegram sie breiter zeichnet (Prototyp-Grenze, nicht Teil dieser Scheibe).
- Die Staging-Prüfung ist bis zum Merge mit dem neuen Format nicht kompatibel; deshalb nur gemeinsame Auslieferung.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** ADR-0136 (neu, `docs/adr/0136-trip-telegram-erste-nachricht-achtung.md`)
- **Rationale:** Löst ADR-0014 (Trip-Blasenstruktur) nur für Kopf, amtliche Warnung und Kurzübersicht ab: diese stehen jetzt in einer ersten Nachricht mit Achtung-Block; Segment-Tabellen und Aktionen bleiben nach ADR-0014. Eine Rechenquelle für Wertzeile und Achtung-Zeile verhindert Widersprüche; Inhalt bleibt kanalgleich (ADR-0095), neue Texte nur über den Katalog (ADR-0104).

## Changelog

- 2026-12-04: Initial spec created (Scheibe C von Issue #3710, Issue #3712)
