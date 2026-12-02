# Context: feat-3653-sms-eingang-doku (Issue #3653, Epic #3584)

## Request Summary
Nach dem SMS-Befehlseingang (#3652, live) sollen öffentliche Funktionen-Seite, Konto-Anzeige
und Doku die neue Lage zeigen: normale SMS nimmt Befehle an der Dienstnummer an, Antworten
haben ein eigenes Tageskontingent (Free 0 · Standard 10 · Premium 15, Zähler `sms_reply`).

## Related Files
| Datei | Relevanz |
|---|---|
| `frontend/src/lib/level_grenzen.json` | einzige Quelle der öffentlichen Level-Zahlen; neues Feld `sms_antworten_pro_tag` |
| `frontend/src/lib/levelGrenzen.ts` | `LevelFeld`, `FELDER_VOLL` (Zeile nach `sms_pro_tag`) |
| `frontend/src/lib/components/organisms/funktionen/LevelTabelleInhalt.svelte:31` | Feld → Katalogschlüssel `level.zeile.*` |
| `frontend/src/lib/i18n/messages/{de,en}/funktionen.json` | `level.zeile.*`, `funktionen.befehle.kanaele` (Z.122, „Normale SMS wird nur empfangen…“), `funktionen.seite.befehle.einleitung/beschreibung` (Z.71/72), `funktionen.seite.level.beschreibung` |
| `frontend/src/lib/components/organisms/funktionen/inhalt.ts` | Seiteninhalt nutzt Katalogschlüssel |
| `frontend/src/lib/i18n/messages/{de,en}/konto.json` | `konto.kontingent.antworten_zeile` (Premium-SMS-Antworten) → neues Pendant für SMS |
| `frontend/src/routes/account/+page.svelte:1225-1260` | Block `sms-daily-usage`; SMS-Zeile ohne Antwortzeile; Premium hat `reply_used/reply_limit` |
| `src/services/sms_daily_limit.py:~355-378` | `daily_usage()` liefert `premium_sms.reply_*`, für `sms` fehlt `reply_used`/`reply_limit` (Zähler `sms_reply` existiert seit #3652) |
| `internal/handler/sms_daily_usage.go` | reicht den Python-Body unverändert durch → keine Go-Änderung |
| `src/services/user_tier.py:22-24,90` | `_DAILY_SMS_REPLY_LIMIT`, `daily_sms_reply_limit()` |
| `tests/test_level_grenzen_drift.py:33,90` | Python-Drift JSON ↔ `user_tier` |
| `internal/model/tier_katalog_drift_test.go:28` | Go-Drift-Struktur (Feld ergänzen) |
| `tests/tdd/test_sms_daily_usage_anzeige.py` | Muster für Anzeige-Test (Premium-Antwortkontingent) |
| `frontend/src/lib/i18n/__tests__/funktionen_seite.test.ts`, `deutsch_unveraendert.test.ts`, `routes/__tests__/f4KatalogAnker.ts` | Frontend-Tests, die Texte/Schlüssel festhalten |
| `docs/reference/sms_format.md` §1a | sagt noch „SMS: reiner Ausgangskanal, kein Befehlseingang“ |
| `docs/specs/modules/inbound_command_channels.md` §9 | „SMS-Channel (Future)“ veraltet |
| `docs/specs/modules/oeffentliche_doku_3319.md` | Spec der Funktionen-Seite, enthält Altaussage |
| `docs/specs/modules/feat_3652_sms_befehlseingang.md` | Spec des Eingangs (Zuordnung, Absender, Kontingent) |
| `docs/adr/` | letzte Nummer 0131 → neues ADR 0132; Vorbild ADR-0116 |

## Existing Patterns
- Premium-SMS-Antworten: Level-Zeile `premium_sms_antworten_pro_tag` + Konto-Zeile `antworten_zeile` + `reply_used/reply_limit` (ADR-0116). SMS bekommt dasselbe Muster.
- Level-Zahlen nur aus `level_grenzen.json`, Drift-Tests in Go und Python.
- Texte nur über Katalog DE/EN (ADR-0104).

## Dependencies
- Upstream: #3652 (ausgeliefert), Zähler `sms_reply`, `daily_sms_reply_limit`.
- Downstream: Funktionen-Seite, Startseite (FELDER_KURZ bleibt unverändert), Konto-Seite.

## Risks
- Drift-Tests erzwingen gleichzeitige Pflege von JSON, Go-Struktur und Python-Mapping.
- Tests, die DE-Texte wörtlich festhalten, müssen mitgezogen werden.
- Konto-Anzeige: SMS-Antwortzeile nur zeigen, wenn `reply_limit > 0` (Free sieht nichts).
- Kein Go-Code nötig (Durchreichung), aber `api_contract.md` beschreibt die Antwort → mitpflegen.

## Analysis

**Type:** Feature (Angleichung von Anzeige und Doku an #3652), Score 2, Context+Analyse kombiniert.

### Affected Files (Change Type)
| Datei | Change |
|---|---|
| `src/services/sms_daily_limit.py` (`daily_usage`) | MODIFY: `sms.reply_used` (Zähler `sms_reply`) + `sms.reply_limit` (`daily_sms_reply_limit`) |
| `frontend/src/routes/account/+page.svelte` (~1228-1238) | MODIFY: Antwortzeile unter SMS, nur bei `reply_limit > 0`; Blockbedingung unverändert (SMS-Limit > 0 deckt Standard/Premium) |
| `frontend/src/lib/i18n/messages/{de,en}/konto.json` | MODIFY: neuer Schlüssel `konto.kontingent.sms_antworten_zeile` („SMS-Antworten auf Befehle“ / „SMS command replies“) |
| `frontend/src/lib/level_grenzen.json` | MODIFY: `sms_antworten_pro_tag` 0/10/15 |
| `frontend/src/lib/levelGrenzen.ts`, `LevelTabelleInhalt.svelte` | MODIFY: Feld in `LevelFeld`, `FELDER_VOLL` (nach `sms_pro_tag`), Katalogzuordnung |
| `frontend/src/lib/i18n/messages/{de,en}/funktionen.json` | MODIFY: `level.zeile.sms_antworten_pro_tag`; `funktionen.befehle.kanaele` (vier Kanäle + Hinweis Nummer als „Gregor Zwanzig“ speichern); `funktionen.seite.befehle.einleitung/beschreibung` (SMS ergänzen) |
| `frontend/src/lib/i18n/messages/{de,en}/start.json` | MODIFY: `start.ankommt.kanaele` Befehle über alle vier Kanäle |
| `tests/test_level_grenzen_drift.py`, `internal/model/tier_katalog_drift_test.go` | MODIFY: Drift-Bindung `sms_antworten_pro_tag` ↔ `daily_sms_reply_limit` / Go-Struktur |
| Tests (neu/angepasst) | `tests/tdd/test_sms_daily_usage_anzeige.py`-Muster, `funktionen_seite.test.ts`, `deutsch_unveraendert.test.ts`, `f4KatalogAnker.ts` |
| `docs/reference/sms_format.md` §1a, `docs/specs/modules/inbound_command_channels.md` §9, `docs/specs/modules/oeffentliche_doku_3319.md`, `docs/reference/api_contract.md` | MODIFY: Ist-Stand vier Eingangskanäle, Antwortfelder |
| `docs/adr/0132-sms-befehlseingang-dienstnummer.md` + `docs/adr/README.md` | CREATE: Absender Dienstnummer, Zuordnung über bestätigte Nummer `sms_to` (verified), eigenes Kontingent `sms_reply` 0/10/15 |

### Scope / Risk
~15 Dateien, überwiegend Text/Doku; Code-LoC ≈ 40. Risiko niedrig: Anzeige-only, kein Versand- oder Sperrpfad geändert; Go reicht JSON durch. Drift-Tests sichern Zahlen ab.

### Technical Approach
1. Python `daily_usage` um `reply_used`/`reply_limit` für `sms` ergänzen (Muster ADR-0116, fail-open `_limit`).
2. Konto-Seite: Zeile nach dem „davon“-Hinweis der SMS, Text über Katalog.
3. Level-Tabelle: neues Feld in JSON + Typ + Tabellen-Zuordnung; Drift Go/Python.
4. Öffentliche Texte DE/EN: Befehle über E-Mail, Telegram, SMS, Premium-SMS; Hinweis, die absendende Nummer als „Gregor Zwanzig“ im Telefonbuch zu speichern (Antworten kommen von der Dienstnummer).
5. Doku + ADR 0132.

### Dependencies
#3652 ausgeliefert (Zähler `sms_reply`, `daily_sms_reply_limit`). Keine weiteren.

### Open Questions
Keine Produktfragen offen: Zahlen und Wortlaut-Richtung stehen im Issue (PO 2026-12-01).

## TDD-RED-Stand (Commit 45fe84458)
Rote Tests: tests/tdd/test_3653_sms_antwort_anzeige.py, tests/test_level_grenzen_drift.py (sms_antworten_*), internal/model/tier_katalog_drift_test.go (TestLevelGrenzenSmsAntwortenStimmen, Sollwerte smsAntwortenSoll), frontend/src/lib/i18n/__tests__/funktionen_seite.test.ts, frontend/src/routes/account/__tests__/sms_kontingent_anzeige.test.ts, tests/test_3653_doku_sms_eingang.py.
In GREEN im selben Commit mitziehen: deutsch_unveraendert.test.ts (Schlüssel sms_antworten_zeile in NEU_IN_FOLGEPAKETEN; GEAENDERT['start.ankommt.kanaele'] neuer DE-Wortlaut), f4KatalogAnker.ts (Anker sms_antworten_zeile), tests/tdd/test_sms_daily_usage_anzeige.py::test_get_daily_usage_liefert_dict_schema_je_kanal (sms um reply_used/reply_limit).
Texte zur Nummer ohne Ratschlag-Wörter (#3319 AC-7: nicht „sollte“, „am besten“, „Beachte“, „make sure“ …), z. B. „Die Nummer lässt sich als „Gregor Zwanzig“ speichern“.
Python-Testlauf mit den CI-Socket-Flags (disable-socket plus allow-unix-socket), sonst scheitern TestClient-Endpunkttests.
