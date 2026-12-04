---
entity_id: telegram_orte_steckbrief
type: feature
created: 2026-12-02
updated: 2026-12-02
status: draft
version: "1.0"
workflow: feat-3710-telegram-ohne-textwueste
tags: [telegram, orte, renderer, adr-0134, scheibe-a]
---

# Telegram ohne Textwueste, Scheibe A: Orte-Briefing als Kopf-Nachricht + eine Nachricht je Ort (Steckbrief)

## Approval

- [ ] Approved

## Purpose

Das Telegram-Briefing eines Orte-Abos (Normalstil/Langform) wird heute als eine einzige lange Klartext-Nachricht gesendet, die an der 4096-Zeichen-Grenze ganze Orte abschneidet. Neu kommt eine kurze Kopf-Nachricht plus genau eine HTML-Nachricht je Ort ("Steckbrief", ein Wert pro Zeile, Rest aufklappbar), sodass nichts mehr wegfaellt und die Nachricht lesbar ist (PO-Entscheidung 1 aus Issue #3710, 02.12.2026).

## Source

- **File:** `src/output/renderers/comparison.py`
- **Identifier:** `render_compare_telegram` (Zeile 754), `_telegram_location_block` (860), `_fit_telegram` (987); neu `src/output/renderers/telegram_blocks.py`

> **Schicht-Hinweis:** Alles Python-Core (`src/output/`, `src/services/`, `src/i18n/`) plus Staging-Validator in `.claude/hooks/`. Keine Go-/Frontend-Aenderung (die Kanalvorschau ist serverseitig in `compare_preview_service.py`, kein Frontend-Konsument).

> **Querschnitts-Pruefpunkte:**
> - **Trip/Ortsvergleich-Teilung:** Der neue Helfer `telegram_blocks.py` ist bewusst kontextneutral (Wertzeile, aufklappbar, Pre-Tabelle) und wird von den Folge-Scheiben fuer Trip (#3712) mitgenutzt; Trip-Bubbles bleiben in dieser Scheibe unveraendert. Es entsteht kein Compare-eigenes Pendant zu einer bestehenden Trip-Komponente.
> - **Mandantentrennung:** Versand geht nur an die Empfaenger des jeweiligen Nutzers; `user_id` aus dem Aufrufkontext, nie `"default"`; Test mit zwei Nutzern (AC-9).
> - **Kanaele:** E-Mail, SMS und Premium-SMS bleiben inhaltlich unveraendert; nur die Telegram-Darstellung aendert sich (ADR-0095, AC-10).

## Estimated Scope

- **LoC:** ca. 350-400 (inkl. Tests und Golden-Dateien)
- **Files:** 12-14
- **Effort:** high

**Scope-Hinweis (bewusste Ueberschreitung der Grenzen +-250 LoC / 4-5 Dateien):** Renderer, Versand und Staging-Validator muessen zusammen ausgeliefert werden. Wuerde der Renderer ohne Validator gemergt, waere die Staging-Pruefung (`kanal_validator.py --kontext vergleich`) rot; ein Versand ohne Nachrichtenliste koennte die neuen Nachrichten nicht senden. Eine weitere Teilung ergibt daher keinen lieferbaren Zwischenstand. Die uebrige Telegram-Umstellung ist bereits in eigene Scheiben B-E mit eigenen Specs getrennt.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `src/output/renderers/comparison.py` | module | Orte-Renderer, liefert kuenftig `list[str]` (Kopf + je Ort) |
| `src/output/renderers/telegram_blocks.py` | module (neu) | `wert_zeile`, `aufklappbar`, `pre_tabelle`, Escaping |
| `src/app/ampel.py` (`faerbt_an`, `gelb_oder_schlechter`, `hat_ampel`) | module | Ampelpunkt und Fett nur ab gelb |
| `src/output/renderers/alert/render.py` (`_esc`) | module | HTML-Escaping (ADR-0012) |
| `src/services/compare_briefing_aufbau.py` | module | `compare_kanaltexte_rendern` liefert Telegram-Text als Liste |
| `src/services/scheduler_dispatch_service.py` | module | `_apply_catchup_hint` (Nachhol-Hinweis in die Kopf-Nachricht) |
| `src/services/notification_service.py` | module | `send_compare_report`, Versand-Schleife wie `send_trip_report` |
| `src/services/compare_preview_service.py` | module | Kanalvorschau |
| `src/output/channels/telegram.py` | module | Sender, `_truncate_html`, HTTP-400-Fallback (unveraendert) |
| `src/output/channels/staging_mitschrift.py` | module | Mitschrift je Nachricht, Grundlage des Validators |
| `src/i18n/messages/{de,en}/vergleich.json` | katalog | neue Nutzertexte DE/EN |
| `.claude/hooks/kanal_validator.py`, `_telegram_pruefung_orte.py`, `_kanal_parser.py` | hook | Staging-Validator Orte |
| `docs/adr/0014`, `docs/adr/0095`, `docs/reference/i18n_konventionen.md` | doku | Bezug/Regeln |

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/output/renderers/telegram_blocks.py` | CREATE | `wert_zeile` (Symbol Label Wert; Ampelpunkt + `<b>` nur ab gelb), `aufklappbar` (`<blockquote expandable>`), `pre_tabelle`, Escaping |
| `src/output/renderers/comparison.py` | MODIFY | Neue Funktion liefert `list[str]` (Kopf + je Ort); `_fit_telegram` entfaellt im Normalstil |
| `src/services/compare_briefing_aufbau.py` | MODIFY | Telegram-Kanaltext als Liste (Kurzform: `[sms]`) |
| `src/services/scheduler_dispatch_service.py` | MODIFY | `_apply_catchup_hint` setzt Hinweis in die Kopf-Nachricht |
| `src/services/notification_service.py` | MODIFY | `send_compare_report`: Schleife ueber Nachrichten, Normalstil `parse_mode="HTML"`, Kurzform `None`; Teilfehler -> Hinweis "unvollstaendig"; Tastatur an letzter Nachricht |
| `src/services/compare_preview_service.py` | MODIFY | Vorschau = Nachrichten mit Leerzeile verbunden |
| `.claude/hooks/_telegram_pruefung_orte.py`, `_kanal_parser.py`, `kanal_validator.py` | MODIFY | Orte-Telegram als Kopf + je Ort pruefen |
| `src/i18n/messages/de/vergleich.json`, `src/i18n/messages/en/vergleich.json` | MODIFY | "N Orte: ...", "Weitere Werte", "ohne Wert: ...", Stundenformat |
| `docs/adr/0134-telegram-orte-eine-nachricht-je-ort.md` | CREATE | Loest fuer Orte Einzelnachricht + `parse_mode=None` ab; Verhaeltnis zu ADR-0014 (Trip-Blasenstruktur: Mehr-Nachrichten-Prinzip wird auf Orte uebertragen, ADR-0014 bleibt fuer Trip gueltig) |
| `docs/adr/README.md` | MODIFY | Index-Eintrag (Konsistenz-Test `tests/test_adr_index_drift.py`) |
| `docs/reference/telegram_format.md` | MODIFY | Abschnitt Varianten: Orte-Steckbrief |
| `tests/golden/compare_briefing_aufbau/versand_langform.telegram.txt` u. a. | MODIFY | Golden-Dateien neu |
| `tests/` (neue Testdatei Orte-Steckbrief, Validator-Test) | CREATE | siehe Test Plan |

## Implementation Details

Kopf-Nachricht: `<b>{Abo}</b> · {Briefing-Art} · {Datum}`, optional Hinweis "Warnungen nicht abrufbar", Zeile "N Orte: a, b, c" (Katalog DE/EN), optional Nachhol-Hinweis. Keine Verwendung der Woerter "Ortsvergleich"/"Vergleich".

Je Ort eine HTML-Nachricht:
- `<b>📍 Name</b>` (Name escaped).
- Amtliche Warnungen dieses Ortes: Ampelpunkt, fetter Name, Zeitraum.
- Die ersten Werte der Telegram-Liste (Obergrenze 7) je eine Zeile "Symbol Label Wert"; Ampelpunkt und `<b>` nur ab gelb (`gelb_oder_schlechter`); Stunde als "· 14 Uhr" (DE) bzw. "· 14:00" (EN) statt "@14".
- Rest in `<blockquote expandable>`: weitere Werte, "ohne Wert: ..." (nur bei gespeicherter Werte-Auswahl, B-L4, #3756), 3-Tages-Ausblick als `<pre>`-Tabelle, Ersatzquellen-Hinweis.
- Nutzertexte (Ortsname, Warntexte) werden ueber das gemeinsame Escaping gefuehrt.

Versand: `send_compare_report` iteriert ueber die Nachrichtenliste in Reihenfolge Kopf -> Orte; Normalstil mit `parse_mode="HTML"`, Kurzform bleibt eine Nachricht SMS-Text mit `parse_mode=None` (bis Scheibe B). HTTP-400-Fallback im Sender sendet ohne `parse_mode` mit entfernten Tags; Inhalt bleibt erhalten. Schlaegt eine von mehreren Nachrichten fehl, folgt der Hinweis "unvollstaendig" wie beim Trip. `_truncate_html` bleibt als reine Sicherung je Nachricht (Ort <= ca. 1300 Zeichen). Protokoll-Token (`sms_code`, Kuerzel) werden nie uebersetzt; neue Texte nur ueber den Katalog.

Staging-Validator: liest die Mitschrift (eine JSONL-Zeile je Nachricht) und prueft Kopf + je Ort-Nachricht; die Ort-Menge muss der Abo-Konfiguration entsprechen.

## Expected Behavior

- **Input:** Orte-Abo (1 bis n Orte), Telegram-Stil Normalstil/Langform, Empfaenger des Nutzers.
- **Output:** 1 Kopf-Nachricht + n Ort-Nachrichten (HTML), in dieser Reihenfolge.
- **Side effects:** n+1 Telegram-Sendungen; Mitschrift auf Staging je Nachricht; bei Teilfehler Zusatzhinweis.

## Acceptance Criteria

- **AC-1:** Given ein Orte-Abo mit drei Orten und Telegram im Normalstil / When das Briefing erzeugt wird / Then entsteht eine Kopf-Nachricht mit Abo-Name, Briefing-Art und Datum sowie der Zeile "3 Orte: a, b, c", und danach genau eine Nachricht je Ort in der Reihenfolge des Abos.
  - Test: Echter Renderer-Aufruf mit drei Orten; Anzahl und Reihenfolge der Nachrichten, Inhalt der Kopfzeile.
- **AC-2:** Given ein Abo mit genau einem Ort / When das Briefing erzeugt wird / Then erhaelt der Nutzer eine Kopf-Nachricht und genau eine Ortsnachricht, und in keiner Telegram-Orte-Nachricht kommt das Wort "Ortsvergleich" oder "Vergleich" (DE) bzw. "comparison" (EN) vor.
  - Test: Renderer-Aufruf mit einem Ort, DE und EN; Pruefung auf zwei Nachrichten und Abwesenheit der Woerter.
- **AC-3:** Given ein Ort mit amtlicher Warnung und mehreren Werten / When seine Nachricht erzeugt wird / Then beginnt sie mit dem fetten Ortsnamen mit Pin-Symbol, nennt die Warnung mit Ampelpunkt, fettem Namen und Zeitraum und zeigt die Werte je eine Zeile "Symbol Label Wert".
  - Test: Renderer-Aufruf mit Warn-Fixture; Zeilenstruktur der Ortsnachricht.
- **AC-4:** Given Werte mit gruener und mit gelber oder schlechterer Ampel / When die Ortsnachricht erzeugt wird / Then tragen nur Werte ab gelb Ampelpunkt und Fettdruck, und eine Stundenangabe erscheint als "· 14 Uhr" (DE) bzw. "· 14:00" (EN), nie als "@14".
  - Test: Renderer-Aufruf in DE und EN mit Werten in allen Ampelstufen.
- **AC-5:** Given ein Ort mit mehr Werten als Zeilen, fehlenden Werten, 3-Tages-Ausblick und Ersatzquellen / When seine Nachricht erzeugt wird / Then stehen restliche Werte, "ohne Wert: ...", der Ausblick als Pre-Tabelle und der Ersatzquellen-Hinweis in einem aufklappbaren Block, und die Nachricht bleibt unter 4096 Zeichen.
  - Test: Renderer-Aufruf mit Vollbestueckung; Struktur des aufklappbaren Blocks und Laenge.
- **AC-6:** Given ein Abo mit acht Orten und allen Werten (heute schneidet die 4096-Grenze Orte ab) / When das Briefing erzeugt und versendet wird / Then kommen alle acht Orte an (neun Nachrichten), und die Menge der Werte je Ort ist gleich der Menge im bisherigen Format.
  - Test: Regressionstest mit acht Orten; Vergleich Wertemenge alt/neu je Ort, Versand ueber den echten Sender mit Staging-Mitschrift.
- **AC-7:** Given ein Ortsname mit "<" und "&" / When die Nachricht erzeugt und gesendet wird / Then ist das HTML gueltig (Zeichen escaped) und bei HTTP 400 geht der Versand ohne HTML-Modus mit gleichem Inhalt erneut raus.
  - Test: Renderer mit Sonderzeichen-Ort; Sender-Fallback gegen lokalen Fake-Telegram-Server (kein Mock-Patching) mit 400-Antwort.
- **AC-8:** Given eine Nachrichtenliste, bei der eine Zustellung fehlschlaegt / When der Versand durchlaeuft / Then gehen Kopf und Orte in dieser Reihenfolge raus, der Nutzer erhaelt den Hinweis "unvollstaendig", und eine vorhandene Tastatur haengt nur an der letzten Nachricht.
  - Test: Versand ueber Fake-Telegram-Server mit gezieltem Fehler bei einer Nachricht; Reihenfolge, Hinweis, Tastaturposition.
- **AC-9:** Given zwei Nutzer mit je eigenem Orte-Abo und eigenen Empfaengern / When beide Briefings versendet werden / Then bekommt jeder Nutzer nur die Nachrichten seiner Orte an seinen Chat, und kein Ort des anderen taucht auf.
  - Test: Zwei-Nutzer-Test mit getrennten Chat-IDs; Zuordnung der Sendungen.
- **AC-10:** Given dasselbe Orte-Briefing / When es ueber E-Mail, SMS, Premium-SMS und Telegram erzeugt wird / Then enthalten alle Kanaele denselben Inhalt (Orte, Werte), und der Telegram-Kurzform-Stil bleibt eine Nachricht mit dem SMS-Text, Zeichen fuer Zeichen unveraendert.
  - Test: Renderer-Aufrufe aller Kanaele; Inhalts-Paritaet, Kurzform-Golden unveraendert.
- **AC-11:** Given ein Nachhol-Briefing (catch-up) und eine nicht abrufbare amtliche Warnquelle / When die Kopf-Nachricht erzeugt wird / Then stehen der Nachhol-Hinweis und "Warnungen nicht abrufbar" in der Kopf-Nachricht, nicht in den Ortsnachrichten.
  - Test: Aufruf der Nachhol-Logik mit echtem Renderer; Hinweis nur in Nachricht 1.
- **AC-12:** Given ein Nutzer mit Sprache Englisch / When das Briefing erzeugt wird / Then sind alle neuen Nutzertexte englisch ("N places: ..." o. ae. aus dem Katalog), Protokoll-Token und Kuerzel bleiben unuebersetzt, und der Katalog-Paritaetstest bleibt gruen.
  - Test: Renderer EN; Katalog-Paritaet DE/EN (bestehender Test).
- **AC-13:** Given ein Orte-Abo im Frontend-Kanalvorschau-Dialog / When die Telegram-Vorschau angefordert wird / Then zeigt sie die Nachrichten (Kopf, dann Orte) mit je einer Leerzeile dazwischen.
  - Test: Aufruf `compare_preview_service` mit echtem Abo; Trennung durch Leerzeile.
- **AC-14:** Given eine echt zugestellte Staging-Orte-Mitschrift mit Kopf und Ortsnachrichten / When der Staging-Validator `kanal_validator.py --kontext vergleich` laeuft / Then endet er mit Exit 0, und bei fehlendem Ort, fehlendem Kopf oder dem Wort "Vergleich" endet er mit Exit ungleich 0.
  - Test: Validator gegen echte Mitschrift (Live-E2E in `/e2e-verify`) sowie gegen Mitschrift-Dateien gueltig/ungueltig (Kern-Schicht).

## Test Plan

### Automated Tests (TDD RED)
- [ ] Test 1: GIVEN drei Orte WHEN Renderer THEN 4 Nachrichten (Kopf + 3), Kopfzeile "3 Orte: ..." (AC-1)
- [ ] Test 2: GIVEN ein Ort WHEN Renderer DE/EN THEN 2 Nachrichten, kein "Vergleich" (AC-2)
- [ ] Test 3: GIVEN Warn-Fixture WHEN Ortsnachricht THEN Warnzeile mit Ampelpunkt/Fett/Zeitraum (AC-3)
- [ ] Test 4: GIVEN alle Ampelstufen WHEN Ortsnachricht THEN Punkt/Fett nur ab gelb, "· 14 Uhr"/"· 14:00" (AC-4)
- [ ] Test 5: GIVEN Vollbestueckung WHEN Ortsnachricht THEN aufklappbarer Block mit `<pre>`, < 4096 (AC-5)
- [ ] Test 6: GIVEN acht Orte WHEN Versand THEN neun Nachrichten, Wertemenge alt == neu (AC-6, rot im Ist-Zustand wegen Kuerzung)
- [ ] Test 7: GIVEN Ortsname mit `<`/`&` WHEN Renderer + 400-Fallback THEN gueltig, Inhalt erhalten (AC-7)
- [ ] Test 8: GIVEN Teilfehler WHEN Versand THEN Reihenfolge, "unvollstaendig", Tastatur an letzter (AC-8)
- [ ] Test 9: GIVEN zwei Nutzer WHEN Versand THEN strikte Trennung (AC-9)
- [ ] Test 10: GIVEN alle Kanaele WHEN Renderer THEN Paritaet, Kurzform-Golden unveraendert (AC-10)
- [ ] Test 11: GIVEN Catch-up/Warnung nicht abrufbar WHEN Kopf THEN Hinweise nur im Kopf (AC-11)
- [ ] Test 12: GIVEN EN-Nutzer WHEN Renderer THEN englische Texte, Katalog-Paritaet (AC-12)
- [ ] Test 13: GIVEN Preview WHEN Telegram THEN Leerzeile als Trenner (AC-13)
- [ ] Test 14: GIVEN Mitschrift-Dateien gueltig/ungueltig WHEN Validator THEN Exit 0 / != 0; Live-E2E ueber Staging-Mitschrift (AC-14)

Testpolitik: keine `Mock()`/`patch()`/`MagicMock`; echte Renderer-Aufrufe, Versand gegen lokalen Fake-Telegram-Server bzw. Staging-Mitschrift. Golden-Dateien unter `tests/golden/compare_briefing_aufbau/` (`versand_langform.telegram.txt`) werden aktualisiert; Kurzform-Golden bleibt unveraendert. Live-E2E nur in `/e2e-verify` gegen Staging. Tests werden benannt aufgerufen (kein `uv run pytest` ohne Dateinamen).

## Definition of Done

- [ ] AC-1 bis AC-14 durch benannte Tests abgedeckt und grün (Kern-Schicht ohne Netz, keine Mocks).
- [ ] Golden `tests/golden/compare_briefing_aufbau/versand_langform.telegram.txt` aktualisiert, Kurzform-Golden unverändert.
- [ ] Mutations-Gegenprobe: Kürzung auf 4096 über alle Orte, fehlende Kopf-Nachricht, Fett/Ampelpunkt unter gelb oder unescapter Ortsname machen mindestens einen Test rot.
- [ ] ADR-0134 angelegt, `docs/adr/README.md` und `docs/reference/telegram_format.md` nachgezogen (`tests/test_adr_index_drift.py` grün).
- [ ] Staging: echt zugestelltes Orte-Briefing (Kopf + je Ort eine Nachricht) besteht `kanal_validator.py --kontext vergleich` mit Exit 0.

## Out of Scope

- Kurzform-Umbruch, ein Wertepaar je Zeile (Issue #3706, Scheibe B): Orte-Kurzform bleibt bis dahin eine Nachricht mit SMS-Text.
- Trip-Telegram: Kopf + Kurzuebersicht in einer Nachricht, Achtung-Block (Issue #3712, Scheibe C).
- Aenderungs-/Radar-Alarm: ein Ereignis je Zeile (Issue #3713, Scheibe D).
- Amtliche Warnung/Entwarnung als eigene Nachricht (Issue #3714, Scheibe E).
- Keine Aenderung an der wirksamen Gate-Konfiguration; kein manueller Override noetig.

## Known Limitations

- **Rate-Limit:** Bei 8 Orten gehen 9 Nachrichten raus; die Drossel (18 Nachrichten/60 s je Chat) reicht, mehrere Abos gleichzeitig koennen den Sende-Slot bis max. 30 s warten lassen. Mitigation: Nachrichten je Abo seriell senden.
- **`<blockquote expandable>` mit `<pre>`:** Telegram akzeptiert dies laut Prototyp (91 Nachrichten in #3710); der HTTP-400-Fallback strippt Tags, sodass der aufklappbare Block zu Klartext degradiert (nichts geht verloren, aber Ausblick-Tabelle ohne Monospace).
- Orte-Kurzform bleibt eine Einzelnachricht bis Scheibe B.
- Nachbar-Issues #3705 (Ausblick-Woerter DE) und #3703 (EN-Hinweis deutsch) werden hier nur soweit beruehrt, wie die Pre-Tabelle sie ersetzt; sonst eigenstaendig.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** ADR-0134 (neu, `docs/adr/0134-telegram-orte-eine-nachricht-je-ort.md`)
- **Rationale:** Loest fuer das Orte-Briefing die Entscheidung "eine Telegram-Einzelnachricht mit `parse_mode=None`" ab. ADR-0014 (Trip-Blasenstruktur) bleibt fuer Trip gueltig; ADR-0134 uebertraegt das Mehr-Nachrichten-Prinzip auf Orte und fuehrt HTML-Steckbrief mit aufklappbarem Rest ein. Inhalt bleibt kanalgleich (ADR-0095).

## Changelog

- 2026-12-04: "ohne Wert: ..." nur bei gespeicherter Werte-Auswahl (#3756, Regel #3047 B-L4); ohne gespeicherte Auswahl entfallen fehlende Zeilen stillschweigend.
- 2026-12-02: Initial spec created (Scheibe A von Issue #3710)
