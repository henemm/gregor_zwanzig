---
entity_id: feat_3653_sms_eingang_oeffentlich
type: feature
created: 2026-12-01
updated: 2026-12-01
status: draft
version: "1.0"
workflow: feat-3653-sms-eingang-doku
tags: [sms, inbound, befehle, funktionen-seite, konto, doku, kanal-paritaet, i18n]
---

<!-- Issue #3653, Kind von Epic #3584. Folgt auf #3652 (SMS-Befehlseingang, live). PO 2026-12-01: "gleiche das mit den öffentlichen Informationen auf der Webseite ab". -->

# SMS-Befehlseingang: Funktionen-Seite, Konto-Anzeige und Doku angleichen

## Approval

- [ ] Approved

## Purpose

Seit #3652 nimmt Gregor Befehle auch per normaler SMS an der Dienstnummer an, Antworten haben ein
eigenes Tageskontingent (Free 0 · Standard 10 · Premium 15, Zähler `sms_reply`). Öffentliche
Funktionen-Seite, Startseite, Konto-Anzeige und Doku sagen noch das Gegenteil bzw. zeigen das
Kontingent nicht. Diese Spec gleicht sie an die tatsächliche Lage an, ohne Versand- oder
Sperrverhalten zu ändern.

## Source

- **Python-Core:** `src/services/sms_daily_limit.py` (`daily_usage`, Felder `sms.reply_used` und
  `sms.reply_limit`), `src/services/user_tier.py` (`daily_sms_reply_limit`, unverändert, nur gelesen)
- **Frontend:** `frontend/src/lib/level_grenzen.json`, `frontend/src/lib/levelGrenzen.ts`,
  `frontend/src/lib/components/organisms/funktionen/LevelTabelleInhalt.svelte`,
  `frontend/src/routes/account/+page.svelte` (Block `sms-daily-usage`), Katalog
  `frontend/src/lib/i18n/messages/{de,en}/{funktionen,konto,start}.json`
- **Go-API:** `internal/model/tier_katalog_drift_test.go` (nur Drift-Test); `internal/handler/sms_daily_usage.go`
  reicht den Python-Body unverändert durch, keine Änderung

> Querschnitt: **Mandantentrennung** — der Anzeige-Zähler kommt je Nutzer aus dem Auth-Kontext
> (`user_id`), nie `"default"`; getestet mit zwei Nutzern. **Kanäle** — betrifft Texte über alle vier
> Kanäle (E-Mail · Telegram · SMS · Premium-SMS, ADR-0095), Verhalten der Kanäle bleibt unverändert.
> **Trip/Vergleich-Pendant:** nicht betroffen (Konto- und Infoseite, kein Editor-Baustein).
> **i18n:** alle neuen Nutzertexte nur über den Katalog DE/EN (ADR-0104); Protokoll-Token nie übersetzen.

## Estimated Scope

- **LoC:** Produktivcode ca. +40, Texte/Doku ca. +200, Tests ca. +180
- **Files:** ca. 15
- **Effort:** low bis medium (überwiegend Text und Doku)

## Scope

### Affected Files

| Datei | Änderung | Beschreibung |
|-------|----------|--------------|
| src/services/sms_daily_limit.py | MODIFY | `daily_usage()` liefert für `sms` zusätzlich `reply_used` (Zähler `sms_reply`) und `reply_limit` (`daily_sms_reply_limit`), fail-open wie bei Premium (ADR-0116) |
| frontend/src/routes/account/+page.svelte | MODIFY | Zeile „SMS-Antworten auf Befehle" unter der SMS-Zeile, nur bei `reply_limit > 0` |
| frontend/src/lib/i18n/messages/{de,en}/konto.json | MODIFY | neuer Schlüssel `konto.kontingent.sms_antworten_zeile` |
| frontend/src/lib/level_grenzen.json | MODIFY | Feld `sms_antworten_pro_tag` 0 / 10 / 15 |
| frontend/src/lib/levelGrenzen.ts | MODIFY | `LevelFeld` und `FELDER_VOLL` (nach `sms_pro_tag`) |
| frontend/src/lib/components/organisms/funktionen/LevelTabelleInhalt.svelte | MODIFY | Feld → Katalogschlüssel `level.zeile.sms_antworten_pro_tag` |
| frontend/src/lib/i18n/messages/{de,en}/funktionen.json | MODIFY | Level-Zeile; `funktionen.befehle.kanaele` (vier Kanäle, Hinweis Nummer als „Gregor Zwanzig" speichern); `funktionen.seite.befehle.einleitung/beschreibung` |
| frontend/src/lib/i18n/messages/{de,en}/start.json | MODIFY | `start.ankommt.kanaele`: Befehle über alle vier Kanäle |
| tests/test_level_grenzen_drift.py | MODIFY | Bindung `sms_antworten_pro_tag` ↔ `daily_sms_reply_limit` |
| internal/model/tier_katalog_drift_test.go | MODIFY | Go-Struktur um das Feld erweitern |
| tests/tdd/test_sms_daily_usage_anzeige.py | MODIFY | Anzeige-Test SMS-Antworten (zwei Nutzer) |
| frontend/src/lib/i18n/__tests__/funktionen_seite.test.ts, deutsch_unveraendert.test.ts, frontend/src/routes/__tests__/f4KatalogAnker.ts | MODIFY | Zeile und neue Texte festhalten |
| docs/reference/sms_format.md | MODIFY | §1a: SMS ist Eingangs- und Ausgangskanal |
| docs/specs/modules/inbound_command_channels.md | MODIFY | §9 „SMS-Channel (Future)" auf Ist-Stand |
| docs/specs/modules/oeffentliche_doku_3319.md | MODIFY | Altaussage „Normale SMS nur empfangen" ersetzen |
| docs/reference/api_contract.md | MODIFY | Antwortfelder `sms.reply_used`, `sms.reply_limit` |
| docs/adr/0132-sms-befehlseingang-dienstnummer.md | CREATE | Entscheidung: Absender Dienstnummer, Zuordnung über bestätigte Nummer, Kontingent `sms_reply` 0/10/15 |
| docs/adr/README.md | MODIFY | Indexeintrag 0132 |

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| feat_3652_sms_befehlseingang | Spec | Eingang, Zähler `sms_reply`, Kontingent 0/10/15 (ausgeliefert) |
| oeffentliche_doku_3319 | Spec | Funktionen-Seite und Level-Tabelle |
| ADR-0116 | ADR | Vorbild Premium-SMS-Antwortkontingent und Anzeige |
| ADR-0095 | ADR | Kanal-Parität, jeder Kanal jede Frage |
| ADR-0104 | ADR | Zweisprachigkeit, Texte nur über den Katalog |
| ADR-0049 | ADR | Dienstnummer und Premium-SMS |
| `user_tier.daily_sms_reply_limit` | Funktion | Quelle der Tarifgrenze, gegen die der Drift-Test prüft |
| `level_grenzen.json` | Datei | einzige Quelle der öffentlichen Level-Zahlen |
| Go-Handler `sms_daily_usage` | Modul | Durchreichung, keine Änderung |

## Implementation Details

Siehe `docs/context/feat-3653-sms-eingang-doku.md` (Abschnitt Analysis). Kern:

1. `daily_usage()` ergänzt für `sms` die Felder `reply_used` und `reply_limit` nach dem Muster der
   Premium-SMS-Antworten (ADR-0116); Grenze aus `daily_sms_reply_limit`, Verbrauch aus Zähler `sms_reply`.
2. Konto-Seite zeigt die Zeile „SMS-Antworten auf Befehle X von Y" nur, wenn `reply_limit > 0`; die
   Blockbedingung bleibt unverändert (Free hat kein SMS-Kontingent und sieht den Block nicht).
3. Level-Tabelle: Feld `sms_antworten_pro_tag` in JSON, Typ und Zuordnung; Zahlen nie im Code
   doppeln. Drift-Tests in Python und Go erzwingen Gleichheit mit den echten Tarifgrenzen.
4. Öffentliche Texte (Funktionen-Seite, Startseite) DE/EN: Befehle kommen per E-Mail, Telegram, SMS
   und Premium-SMS an; Hinweis, die Dienstnummer im Telefonbuch als „Gregor Zwanzig" zu speichern.
   Die Aussage, normale SMS verarbeite keine Befehle, entfällt überall.
5. Doku und ADR 0132 beschreiben den Ist-Stand aus #3652.

## Expected Behavior

- **Input:** Konto-Aufruf eines SMS-Nutzers; Aufruf der öffentlichen Funktionen- und Startseite.
- **Output:** Konto zeigt verbrauchte/erlaubte SMS-Antworten; Funktionen-Seite zeigt die neue Zeile mit 0/10/15; Texte nennen vier Eingangskanäle.
- **Side effects:** keine; kein Versand-, Zähler- oder Sperrpfad wird verändert.

## Test Plan

### Automated Tests (TDD RED)

Keine Mocks (Test-Politik): echte Zählerdatei und echte Konten im temporären Datenbaum, echte
Katalog- und JSON-Dateien, Seitentests gegen den gerenderten Inhalt.

- [ ] GIVEN Standard-Konto mit 3 gezählten Antworten WHEN Nutzungs-Antwort gebaut THEN `sms.reply_used`=3 und `sms.reply_limit`=10
- [ ] GIVEN Free-Konto WHEN Nutzungs-Antwort gebaut THEN `sms.reply_limit`=0 (Konto-Seite zeigt keine Zeile)
- [ ] GIVEN zwei Nutzer mit verschiedenem Verbrauch WHEN beide Nutzungen gelesen THEN jeder sieht nur den eigenen Zähler
- [ ] GIVEN Konto-Seite mit Standard-Nutzer WHEN gerendert THEN steht dort „SMS-Antworten auf Befehle 0 von 10", EN „SMS command replies 0 of 10"
- [ ] GIVEN `level_grenzen.json` WHEN gegen `daily_sms_reply_limit` je Tarif verglichen THEN gleich; JSON-Wert verändert ⇒ Test rot
- [ ] GIVEN Go-Drift-Test WHEN Feld `sms_antworten_pro_tag` ≠ Tarifgrenze THEN Test rot
- [ ] GIVEN Funktionen-Seite DE und EN WHEN Level-Tabelle gerendert THEN Zeile „Antworten per SMS pro Tag" / „Replies by SMS per day" mit 0, 10, 15
- [ ] GIVEN alle öffentlichen DE/EN-Texte WHEN durchsucht THEN keine Aussage mehr, normale SMS verarbeite keine Befehle; Befehle-Text nennt vier Kanäle
- [ ] GIVEN Startseite DE/EN WHEN `start.ankommt.kanaele` gerendert THEN Befehle über alle vier Kanäle

## Acceptance Criteria

- **AC-1:** Given ein Standard-Nutzer im SMS-Tarif mit 0 beantworteten Befehlen heute / When er die Konto-Seite öffnet / Then sieht er in der SMS-Nutzung die Zeile „SMS-Antworten auf Befehle 0 von 10" (englisch „SMS command replies 0 of 10").
  - Test: Konto-Seite im Browser/Seitentest mit Standard-Konto, Zeile und Zahlen in DE und EN geprüft

- **AC-2:** Given ein Premium-Nutzer hat heute 4 Befehle per SMS beantwortet bekommen / When er die Konto-Seite öffnet / Then zeigt die Zeile „SMS-Antworten auf Befehle 4 von 15", getrennt von der Zeile der Premium-SMS-Antworten.
  - Test: Zählerdatei mit 4 Antworten im Zähler `sms_reply`, Anzeige beider Zeilen unterschieden

- **AC-3:** Given ein Free-Nutzer ohne SMS-Antworten im Tarif / When er die Konto-Seite öffnet / Then sieht er die Zeile „SMS-Antworten auf Befehle" nicht.
  - Test: Free-Konto, Seite enthält die Zeile nicht, Nutzungs-Antwort hat `reply_limit` 0

- **AC-4:** Given Nutzer A hat 3 und Nutzer B 7 SMS-Antworten verbraucht / When beide ihre Konto-Seite öffnen / Then sieht A „3 von 10" und B „7 von 10", keiner sieht die Zahl des anderen.
  - Test: Zwei-Nutzer-Test mit zwei Konten und getrennter Zählerdatei, Auth-Kontext je Nutzer, kein Fallback auf `default`

- **AC-5:** Given ein Besucher öffnet die öffentliche Funktionen-Seite (deutsch oder englisch) / When er die Level-Tabelle ansieht / Then steht dort die Zeile „Antworten per SMS pro Tag" (englisch „Replies by SMS per day") mit Free 0, Standard 10 und Premium 15.
  - Test: Seitentest Funktionen-Seite DE und EN, Zeilenbeschriftung und drei Werte

- **AC-6:** Given die Zahl `sms_antworten_pro_tag` in `level_grenzen.json` weicht von `daily_sms_reply_limit` des Tarifs ab / When der Drift-Test in Python bzw. Go läuft / Then bricht er mit Hinweis auf das abweichende Feld ab.
  - Test: Drift-Test grün bei 0/10/15; Gegenprobe mit verändertem JSON-Wert rot (Mutation per Ersetzung mit Sicherungskopie)

- **AC-7:** Given ein Besucher liest den Abschnitt Befehle der Funktionen-Seite (DE und EN) / When er die Eingangskanäle liest / Then stehen dort E-Mail, Telegram, SMS und Premium-SMS als Kanäle für Befehle, dazu der Hinweis, die Nummer als „Gregor Zwanzig" zu speichern.
  - Test: Seitentest der Befehle-Einleitung, -Beschreibung und `kanaele`-Text in beiden Sprachen

- **AC-8:** Given ein Besucher liest die Startseite (DE und EN) / When er den Abschnitt „Was ankommt" ansieht / Then nennt der Text Befehle über alle vier Kanäle statt nur E-Mail, Telegram und Premium-SMS.
  - Test: Seitentest Startseite, Text `start.ankommt.kanaele` beider Sprachen

- **AC-9:** Given alle öffentlichen Texte der Seite in DE und EN / When sie auf die Altaussage durchsucht werden / Then sagt kein Text mehr, normale SMS werde nur empfangen oder verarbeite keine Befehle.
  - Test: Katalog-Durchlauf über Funktionen-, Start- und Konto-Texte beider Sprachen, Altformulierungen nicht vorhanden

- **AC-10:** Given ein Entwickler liest `sms_format.md` §1a, `inbound_command_channels.md` §9, `oeffentliche_doku_3319.md` und `api_contract.md` / When er den SMS-Eingang nachschlägt / Then beschreiben sie SMS als Eingangs- und Ausgangskanal mit Dienstnummer, bestätigter Nummer, Kontingent 0/10/15 sowie den Antwortfeldern `sms.reply_used` und `sms.reply_limit`; ADR-0132 steht im Index.
  - Test: Doku-Konformitätstest (`# doc-compliance-test`), Altaussage „reiner Ausgangskanal" fehlt, ADR-Index-Drift-Test `tests/test_adr_index_drift.py` grün

## Definition of Done

- AC-1 bis AC-10 durch benannte Kern-Tests grün (Python, Go, Frontend), jeder vor der Umsetzung nachweislich rot; bestehende Premium-SMS-Antwort-Anzeige und Level-Tabelle unverändert grün (Regression).
- Mandantentrennung der Konto-Anzeige mit zwei verschiedenen Nutzern geprüft (AC-4).
- Adversary mit Mutations-Gegenprobe (u. a. JSON-Zahl verfälscht, Antwortzeile ohne `reply_limit`-Bedingung, Zähler `sms_reply` gegen `sms` vertauscht) ohne offenes Finding.
- Staging: Funktionen-Seite DE/EN und Konto-Seite eines Standard-Prüfkontos zeigen die neuen Zeilen und Texte.
- Prod-Deploy mit Selftest Exit 0; ADR-0132 im Index.

## Known Limitations

- Die Konto-Anzeige ist reine Anzeige; Durchsetzung des Kontingents bleibt in #3652.
- Die Startseiten-Kurzfassung der Level-Tabelle (`FELDER_KURZ`) bleibt unverändert.
- Der Hinweis „Nummer als Gregor Zwanzig speichern" ist Text, keine technische Prüfung.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** ADR-0132 (neu), Bezug ADR-0095, ADR-0049, ADR-0116
- **Rationale:** #3652 hat die Entscheidungen (Absender Dienstnummer für alle normalen SMS,
  Zuordnung über bestätigte Handynummer, eigenes Antwortkontingent `sms_reply` 0/10/15) umgesetzt, aber
  nicht als ADR festgehalten; das holt dieses ADR nach, ohne ein bestehendes zu ändern.

## Changelog

- 2026-12-01: Initial spec created (Issue #3653)
