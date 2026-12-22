---
entity_id: telegram_orte_lesbar_3840
type: feature
created: 2026-12-12
updated: 2026-12-13
status: implemented
workflow: telegram-briefing-lesbar-3840
supersedes: []
version: "1.0"
tags: [telegram, orte, ausblick, stundenverlauf, kanal-paritaet, "#3840"]
---

# Orte-Telegram lesbar: Stundenverlauf, gedrehter Ausblick, beschriftete Warnquelle (#3840)

## Approval

- [ ] Approved

## Purpose

Die Orte-Nachricht in Telegram (Langform) zeigt bisher keinen Stundenverlauf, obwohl die Orte-Mail ihn hat (ADR-0095 Kanal-Paritaet), und der 3-Tages-Ausblick mit Auswahl bricht auf dem iPhone mitten im Wertepaar um. Diese Spec fuegt den sichtbaren Stundenverlauf je Ort ein, stellt den Ausblick mit Auswahl als schmale gedrehte Tabelle dar und beschriftet die Quellenzeile der amtlichen Warnung.

## Source

- **File:** `src/output/renderers/comparison.py`, `src/output/renderers/narrow.py`, `src/services/compare_briefing_aufbau.py`
- **Identifier:** `render_compare_telegram` / `_telegram_ort_nachricht` / `_telegram_ausblick` / `_telegram_warn_zeilen` (comparison.py); `_ausblick_tageszeilen` / `_outlook_lines` / `_narrow_table` (narrow.py); `compare_kanaltexte_rendern` (compare_briefing_aufbau.py)

Schicht: Python-Core (`src/output/renderers/`, `src/services/`). Kein Go- und kein Frontend-Code.

Querschnitts-Pruefpunkte:
- **Trip/Orte-Teilung (#1170):** Beide Neuerungen sitzen in den geteilten Bausteinen. Der Stundenverlauf nutzt die schmale Tabellenform des Trip (`narrow._narrow_table`, Breite `_TG_TABLE_WIDTH` = 32, Kappung mit `allgemein.telegram_limit.*`) und die Zellkette der Orte-Mail (`hour_cell_texts`, `html=False`); keine Pendant-Komponente. Der gedrehte Ausblick liegt in `narrow._ausblick_tageszeilen` und wirkt damit auch im Trip-Telegram mit Ausblick-Auswahl (gewollt).
- **Mandantentrennung:** Vorschau und Versand laufen ueber `compare_kanaltexte_rendern`; Daten und Optionen kommen aus dem Kontext des Nutzers (`user_id` aus dem Auth-Kontext, nie `"default"`). Test mit zwei verschiedenen Nutzern.
- **Kanaele:** Betroffen ist nur Telegram Langform (E-Mail hat den Stundenverlauf bereits). Out of scope: Telegram-Kurzform (= SMS), E-Mail, SMS, Premium-SMS. Ihre Ausgabe bleibt byte-identisch.

## Scope

- **In:** Orte-Telegram Langform (Versand und Vorschau, ein Pfad über `compare_kanaltexte_rendern`): sichtbarer Stundenverlauf je Ort, gedrehter 3-Tages-Ausblick im Auswahl-Zweig (geteilt, wirkt auch im Trip-Telegram mit Ausblick-Auswahl), Beschriftung `Warnquelle: `.
- **Out:** Telegram-Kurzform (= SMS-Text), E-Mail, SMS, Premium-SMS, fester Trip-Ausblick ohne Auswahl, Trip-Stundentabellen je Segment.

## Estimated Scope

- **LoC:** ca. 150-200 App-Code (zzgl. Tests und Goldens)
- **Files:** 4 App-Dateien (comparison.py, narrow.py, compare_briefing_aufbau.py, i18n-Katalog DE/EN)
- **Effort:** medium

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `email.compare_html._visible_hour_metrics` / `_should_merge_wind_dir` / `hour_cell_texts` / `hourly_block_visible` | function | Spaltenauswahl und Zellkette des Stundenverlaufs, identisch zur Mail |
| `narrow._narrow_table`, `_TG_TABLE_WIDTH` | function/const | Schmale `<pre>`-Tabelle, Kappung >Breite mit Hinweis |
| `narrow._outlook_lines`, `_ausblick_tageszeilen`, `_stage_day` | function | Zellenbau und Tag-Kuerzel des Ausblicks (Trip + Orte) |
| `telegram_blocks.pre_tabelle`, `aufklappbar` | function | Bausteine der Nachricht |
| `compare_hourly_metric_ids` | module | Aufloesung der Stundenverlauf-Auswahl |
| i18n-Katalog (`docs/reference/i18n_konventionen.md`) | data | Neue Texte DE+EN |
| `opts.hourly_metrics`, `hourly_enabled`, `hourly_metric_formats` | config | Abo-Einstellungen Stundenverlauf |
| ADR-0095, ADR-0134, ADR-0042, ADR-0104; Issue #3705 | decision | Paritaet, Orte je Ort, Kuerzel in Tabellen, Zweisprachigkeit |

## Implementation Details

**1. Stundenverlauf (Orte-Telegram).** `render_compare_telegram` erhaelt `hourly_metrics`, `hourly_enabled`, `hourly_metric_formats`; `compare_kanaltexte_rendern` reicht die Werte aus `opts` durch (heute fehlt das). Neue Hilfsfunktion `_telegram_stundenverlauf` in comparison.py, aufgerufen aus `_telegram_ort_nachricht`.
- **Position:** sichtbar, direkt unter den Hauptwerten (`sichtbar`), vor der Vortag-Zeile und vor dem aufklappbaren Block. Grund: Der PO will die Uebersicht ohne Aufklappen; der Vortag-Vergleich bleibt die letzte sichtbare Zeile vor dem Block.
- **Form:** Ueberschrift `<b>Stundenverlauf</b> (Ortszeit)` (Katalogtext), darunter eine `<pre>`-Tabelle. Spalten = Auswahl des Abos in der Reihenfolge der Mail (`_visible_hour_metrics`, `_should_merge_wind_dir`); Zellen aus `hour_cell_texts(..., html=False)`, Kopf mit Tabellen-Kuerzeln (Zt T TF W G R UV TH R% ...), Zahlen rechtsbuendig, Zeitspalte `Zt` mit Ortszeit-Stunde.
- **Entfallende Spalten:** Spalten, die in allen Stunden keinen Wert haben, entfallen und stehen im aufklappbaren Block als Hinweis `ohne Wert: ...` (vorhandener Baustein `vergleich.telegram.ohne_wert`, gilt nur bei gespeicherter Auswahl wie #3756).
- **Kein Block:** `hourly_enabled=False`, leere Auswahl oder keine Stundendaten des Ortes (`hourly_block_visible`) ergibt keinen Block, keine Ueberschrift.
- **Breite:** Jede Zeile hoechstens 32 Zeichen. Passen die Spalten nicht, kappt der Trip-Baustein (`_narrow_table`) und haengt den Hinweis `allgemein.telegram_limit.*` an (kein eigener Kappungscode). Die Gesamtnachricht je Ort bleibt unter 4096 Zeichen; bei Ueberschreitung gilt unveraendert die Kuerzung des Versandkanals (`_truncate_html`), der Stundenverlauf steht vor dem aufklappbaren Block und wird zuletzt gekuerzt.

**2. Ausblick mit Auswahl als gedrehte Tabelle.** Im Auswahl-Zweig (`outlook_metrics is not None`) liefert `_ausblick_tageszeilen` eine `<pre>`-Tabelle: Kopfzeile mit Tag-Kuerzeln (Mo Di Mi aus `_stage_day`), je gewaehlter Groesse eine Zeile mit deutschem Namen samt Einheit (neuer Katalog, wörtlich laut PO-Entscheidung im Issue #3840, Kommentar 7659562071: `Gefühlt °` · `Wind km/h` · `Richtung` · `Böen km/h` · `Regen %` · `Regen mm` · `Sonne h` · `Gewitter` · `Wolken %` · `UV` · `W. tief %` · `W. mitt %` · `W. hoch %` · `Feuchte %` · `Art` · `Taupkt °` · `Sicht km`; Hinweis „ohne Wert“ nennt den Namen ohne Einheit, z. B. `ohne Wert: Sicht`; Groessen ohne eigenen Namen nutzen das Katalog-Label `label_de`), Werte ohne Einheit rechtsbuendig; Zellen aus demselben Zellenbau wie bisher (`stage["cells"]`, Gewitter ueber `thunder_cell_telegram`).
- Zeilen ganz ohne Wert in allen Tagen entfallen und erscheinen als `ohne Wert: <Name>` unter der Tabelle. Die Gewitter-Zeile bleibt auch bei `–` (kein Gewitter ist eine Aussage).
- `↳`-Vermerke je Tag stehen unter der Tabelle (nach `ohne Wert`), mit Tag-Kuerzel davor, umbrochen auf 56 Zeichen wie bisher.
- Jede Zeile hoechstens 32 Zeichen; die Zeilennamen haben EN-Fassungen von hoechstens 10 Zeichen (`i18n_konventionen.md`); der Katalog fuehrt DE und EN, Protokoll-Token bleiben unuebersetzt.
- Der feste Ausblick ohne Auswahl (Trip-Zweig `outlook_metrics is None`) bleibt unveraendert.

**3. Warnquelle.** In `_telegram_warn_zeilen` bekommt die Quellenzeile das Praefix `Warnquelle: ` (Katalogtext `vergleich.telegram.warnquelle`, EN `Warning source: `). Link- und Behoerdenzeilen bleiben unveraendert.

**Entscheidung (PO 2026-12-12, Entwurf A):** Die gedrehte Ausblick-Tabelle nutzt deutsche Namen statt Kuerzel und ist damit eine bewusste, auf diese eine Tabelle beschraenkte Ausnahme von der PO-Regel #3705 (in Tabellen bleiben Kuerzel, sonst deutsch). Begruendung: 16 bis 17 Werte lassen sich mit Kuerzeln nicht lesbar in 32 Zeichen schreiben; die Zeilenform (Zeile je Wert) erlaubt ausgeschriebene Namen. Alle anderen Tabellen (Stundenverlauf, Trip-Segmente) behalten Kuerzel. **ADR:** Ein Nachtrag ist noetig, weil ADR-0042 (Namensform folgt der Platzgrenze) und #3705 Kuerzel in Tabellen festlegen; ein neues ADR ist nicht noetig, da die Regel selbst (Namensform folgt der Platzgrenze) gilt und hier nur eine Zeilenform mit mehr Platz pro Name gewaehlt wird. Der Nachtrag haelt fest: Tabellen mit Zeile je Wert duerfen deutsche Namen tragen; Tabellen mit Spalte je Wert tragen Kuerzel. ADR-0104 (Zweisprachigkeit) bleibt unberuehrt, solange die EN-Namen im Katalog stehen.

**Dateien:** comparison.py, narrow.py, compare_briefing_aufbau.py, Katalogdatei (DE/EN) = 4 App-Dateien; Nachtrag in `docs/adr/0042-namensform-folgt-der-platzgrenze.md` ist Doku. Goldens `tests/golden/compare_briefing_aufbau/versand_langform.telegram.txt` und betroffene `tests/golden/telegram_briefing/*` werden neu erzeugt.

## Expected Behavior

- **Input:** Orte-Abo mit Stundenverlauf-Auswahl, Ausblick-Auswahl und amtlicher Warnung; Wetterdaten des Nutzers.
- **Output:** Je Ort-Nachricht: Hauptwerte, sichtbarer Stundenverlauf, Vortag-Zeile, aufklappbarer Block mit gedrehtem Ausblick und `Warnquelle: ...`. Alle `<pre>`-Zeilen haben hoechstens 32 Zeichen, jede Nachricht hoechstens 4096.
- **Side effects:** Keine neuen Berechtigungen, keine neuen Abhaengigkeiten, keine geaenderten Speicher-Schluessel. Das Trip-Telegram mit Ausblick-Auswahl aendert seine Ausblick-Form mit.

## Acceptance Criteria

- **AC-1:** Given ein Orte-Abo mit eingeschaltetem Stundenverlauf und Stundendaten / When die Telegram-Langform versendet oder in der Vorschau gebaut wird / Then steht in jeder Ort-Nachricht sichtbar (nicht im aufklappbaren Block) unter den Hauptwerten und vor der Vortag-Zeile die Ueberschrift "Stundenverlauf (Ortszeit)" mit einer Tabelle, und Versand und Vorschau liefern denselben Text.
  - Test: `compare_kanaltexte_rendern` und `compare_briefing_bauen` mit echten DTOs aufrufen, beide Texte vergleichen und Position des Blocks pruefen.

- **AC-2:** Given ein Ort mit Stundendaten und die Auswahl T, TF, W, G, R, UV, TH, R% / When der Stundenverlauf gebaut wird / Then entspricht jede Zelle exakt dem Text der Zellkette der Orte-Mail (hour_cell_texts) fuer dieselbe Stunde, die Spalten stehen in der Reihenfolge der Mail, der Kopf traegt die Tabellen-Kuerzel und die Zahlen stehen rechtsbuendig.
  - Test: Tabellenzellen je Stunde mit der Zellkette der Mail fuer dieselben Daten abgleichen (kein eigener Zellbau).

- **AC-3:** Given beliebige Auswahl bis zu 17 Ausblick-Werten und viele Stundenspalten, auch mit Sprache EN / When die Telegram-Nachricht eines Ortes gebaut wird / Then ist keine Zeile in einer Stundentabelle oder Ausblick-Tabelle laenger als 32 Zeichen; passen die Stundenspalten nicht, kappt der Trip-Baustein mit dem Hinweis "allgemein.telegram_limit".
  - Test: Alle `<pre>`-Zeilen der Nachricht in DE und EN messen (max. 32); Kappungsfall mit mehr Spalten als Platz pruefen.

- **AC-4:** Given eine Stundenspalte (z. B. Sicht) oder eine Ausblick-Zeile, die in allen Stunden bzw. Tagen keinen Wert hat / When die Nachricht gebaut wird / Then entfaellt die Spalte bzw. Zeile in der Tabelle und der Name erscheint im Hinweis "ohne Wert: ..."; nur die Gewitter-Zeile des Ausblicks bleibt auch bei lauter "–" stehen.
  - Test: Daten ohne Sichtwerte verwenden, Tabelle auf fehlende Spalte/Zeile und Hinweistext pruefen; Gewitter-Zeile mit "–" vorhanden.

- **AC-5:** Given ein Abo mit ausgeschaltetem Stundenverlauf (hourly_enabled=False) oder leerer Stundenverlauf-Auswahl / When die Telegram-Langform gebaut wird / Then enthaelt keine Ort-Nachricht die Ueberschrift "Stundenverlauf" oder eine Stundentabelle.
  - Test: Beide Konfigurationen rendern und auf fehlende Ueberschrift pruefen; Mail bleibt unveraendert.

- **AC-6:** Given ein Orte-Abo mit Ausblick-Auswahl / When der 3-Tages-Ausblick im Telegram erscheint / Then ist er eine Tabelle mit einer Zeile je Wert und einer Spalte je Tag (Kopf Mo Di Mi), deutschen Zeilennamen mit Einheit (z. B. "Wind km/h", "Regen mm") und Werten ohne Einheit rechtsbuendig, und die bisherigen Fliesstext-Zellen "Name: Wert" entfallen.
  - Test: Ausblick mit echten Stage-Daten rendern; Kopfzeile, Zeilennamen und Ausrichtung pruefen, kein "Feels:", "Gust:" oder "Rain:" im Text.

- **AC-7:** Given ein Trip mit Telegram-Briefing und Ausblick-Auswahl / When das Trip-Telegram gebaut wird / Then hat sein Ausblick dieselbe gedrehte Tabellenform wie bei den Orten; der feste Ausblick ohne Auswahl bleibt Zeichen fuer Zeichen unveraendert.
  - Test: Trip-Telegram mit und ohne Ausblick-Auswahl rendern und mit Golden bzw. Altausgabe vergleichen.

- **AC-8:** Given ein Ausblick-Tag mit Vermerk (z. B. Hinweis zu Gewitter oder Datenluecke) / When der gedrehte Ausblick gebaut wird / Then stehen die Vermerke mit vorangestelltem Tag-Kuerzel und "↳" unter der Tabelle nach dem Hinweis "ohne Wert" und nie innerhalb der Tabelle.
  - Test: Stage mit `note` rendern und Reihenfolge der Zeilen pruefen.

- **AC-9:** Given ein Ort mit amtlicher Warnung / When die Ort-Nachricht gebaut wird / Then beginnt die Quellenzeile mit "Warnquelle: " (EN "Warning source: ") gefolgt von der Quelle, Lagebericht-Link und Behoerdenhinweise bleiben unveraendert.
  - Test: Ort mit Warnung rendern, Quellenzeile auf Praefix und unveraenderte Folgezeilen pruefen, in DE und EN.

- **AC-10:** Given zwei Nutzer mit unterschiedlichen Orten, Auswahlen und Wetterdaten / When fuer Nutzer A Vorschau und Versand gebaut werden / Then enthalten Stundenverlauf, Ausblick und Warnquelle ausschliesslich Orte, Auswahl und Werte von Nutzer A, und keine Daten von Nutzer B.
  - Test: Zwei Nutzer mit getrennten Datenverzeichnissen und eindeutigen Ortsnamen/Werten; Ausgabe von A enthaelt nichts von B und umgekehrt.

- **AC-11:** Given die Sprache des Nutzers ist Englisch / When die Orte-Telegram-Nachricht gebaut wird / Then erscheinen Ueberschrift, Ausblick-Zeilennamen (je hoechstens 10 Zeichen), "ohne Wert"-Hinweis und Warnquellen-Beschriftung auf Englisch, Protokoll-Token und Tabellen-Kuerzel bleiben unuebersetzt, und der Katalog-Test fuer DE/EN-Paritaet ist gruen.
  - Test: Nachricht mit lang="en" rendern, Textstellen pruefen; Katalog-Paritaetstest ausfuehren.

- **AC-12:** Given ein Ort mit vollem Inhalt (Warnung, 13 Stunden, 17 Ausblick-Zeilen, Ersatzmodell-Hinweis, alle weiteren Werte) / When die Nachricht gebaut wird / Then ist jede Ort-Nachricht hoechstens 4096 Zeichen lang und wird nicht abgeschnitten.
  - Test: Laengste realistische Konfiguration rendern, Laenge je Nachricht gegen 4096 pruefen.

- **AC-13:** Given die Telegram-Kurzform (= SMS-Text), E-Mail, SMS und Premium-SMS desselben Abos / When die Briefings gebaut werden / Then sind ihre Ausgaben byte-identisch zum Stand vor der Aenderung.
  - Test: Bestehende Goldens und Ausgaben dieser Kanaele unveraendert gruen; nur die Langform-Goldens werden neu erzeugt.

## Test Plan

- **Kern-Schicht (deterministisch, ohne Netz, echte DTOs):** neue Testdatei `tests/tdd/test_3840_telegram_orte_lesbar.py` für AC-1 bis AC-13 mit echten `LocationResult`/`ForecastDataPoint`/`ComparisonResult`, echtem `render_compare_telegram` und echtem `compare_kanaltexte_rendern` (Muster `tests/tdd/test_compare_briefing_aufbau.py`, zwei Nutzer); Breitenprüfung jeder `<pre>`-Zeile ≤ 32 für DE und EN; Byte-Gleichheit Kurzform/Mail/SMS/Premium-SMS gegen bestehende Goldens.
- **Goldens:** `tests/golden/compare_briefing_aufbau/versand_langform.telegram.txt` und betroffene `tests/golden/telegram_briefing/*` neu erzeugt, Freigabe über `tests/golden/FREIGABE.json`.
- **Bestehende Tests:** `tests/tdd/test_compare_briefing_aufbau.py`, `tests/tdd/test_3712_trip_telegram_achtung.py`, `tests/tdd/test_issue_1001_telegram_bubbles.py`, Katalog-Paritätstest i18n — benannt ausführen.
- **Live/E2E:** Staging-Vorschau und Versand an das Testkonto über `.claude/tools/staging_kanal_pruefen.py` (Telegram Orte), Sichtprüfung gegen das Artefakt.

## Definition of Done

- Alle ACs durch rot-dann-grüne Tests belegt, Kern-Schicht 100 % grün, 6 CI-Checks grün.
- Goldens neu erzeugt und freigegeben; Kurzform, Mail, SMS, Premium-SMS byte-identisch.
- Nachtrag ADR-0042 geschrieben, ADR-Index konsistent.
- Staging: Orte-Telegram mit Stundenverlauf und gedrehtem Ausblick tatsächlich zugestellt und gesichtet.
- `docs/reference/telegram_format.md` aktualisiert; Issue #3840 nach Prod-Deploy und Selftest geschlossen.

## Known Limitations

- Die gedrehte Ausblick-Tabelle nutzt deutsche Namen statt Kuerzel (bewusste Ausnahme von #3705, siehe Implementation Details).
- Bei sehr vielen Stundenspalten kappt der Trip-Baustein die Spalten; ausgelassene Werte stehen in der Mail.
- Zeilenlaenge 32 gilt fuer iPhone-Breite; breitere Clients zeigen mehr Platz, aber keine anderen Inhalte.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** ADR-0042 (Nachtrag), kein neues ADR
- **Rationale:** Die Regel "Namensform folgt der Platzgrenze" (ADR-0042) bleibt gueltig; der Nachtrag haelt fest, dass Tabellen mit Zeile je Wert (gedrehter Ausblick) deutsche Namen mit Einheit tragen duerfen, Tabellen mit Spalte je Wert Kuerzel. Der Nachtrag wird in `docs/adr/0042-namensform-folgt-der-platzgrenze.md` ergaenzt (Index-Konsistenz `tests/test_adr_index_drift.py` beachten). ADR-0104 braucht keinen Nachtrag, ADR-0095 und ADR-0134 werden umgesetzt, nicht geaendert.

## Changelog

- 2026-12-12: Initial spec created (Entwurf A, PO-Entscheidung im Issue #3840)
