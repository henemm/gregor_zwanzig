---
entity_id: feat_3260_s5_wolken_als_zahl
type: module
created: 2026-12-05
updated: 2026-12-05
status: implemented
version: "1.0"
workflow: fix-3816-wolken-als-zahl
supersedes: [feat_3172_orte_sms_token_zeile (AC-8 Orte-SMS Wolken Roh/Einfach), fix_2422_s6_register_leeren (Wolken-Stufen in der SMS), fix_2422_s6b_cape_aus_roh_einfach (Wolken-Stufen in der SMS), ADR-0124 (Nr. 5 bzw. Nachtrag Nr. 7, nur Wolken-Teil), ADR-0125 (Nr. 6, nur Wolken-Teil)]
tags: [sms, premium-sms, telegram, wolken, kanal-paritaet, issue-3816, issue-3260]
---

# Wolken in der SMS immer als Zahl (Issue #3816, Epic #3260, Schritt 5)

## Approval

- [ ] Approved

Grundlage: PO-Entscheidung E2 vom 2026-11-21 (Epic #3260): Bewölkung steht in jeder SMS als Zahl, keine Wahl. Die ACs dieser Spec sind zur Freigabe vorzulegen.

## Purpose

Die Bewölkung (CT/CL/CM/CH) steht in Trip-SMS, Orte-SMS, Premium-SMS und im Telegram-Kurzstil (sendet den SMS-Text) immer als Zahl in Prozent (`CT70@13`). Die Stufen CLR/FEW/SCT/BKN/OVC und die Wahl „Einfach/Roh“ für Wolken in der SMS entfallen vollständig aus Code, Kürzel-Hilfe, Prüfwerkzeugen und Dokus. Heute schreibt die Trip-SMS bei „Einfach“ noch `CT:BKN@13`; die Orte-SMS zeigt bereits die Zahl, trägt aber toten Stufen-Code.

## Source

- **File:** `src/output/tokens/builder.py` (Wirkstelle `_mk_metric`), `src/output/tokens/metrics.py` (`STUFEN_FN`, `cloud_stufe`)
- **Identifier:** `_mk_metric`, `STUFEN_FN`, `cloud_stufe`, `SMS_FORMAT_MODE_METRIC_IDS`, `sms_format_fields`, `sms_rows_to_maps`, `_einfach_modus`, `sms_format_capable`
- **Schicht:** Python-Core (`src/output/`, `src/app/`, `src/services/`, `api/`) plus Prüfwerkzeuge in `.claude/hooks/`; Frontend nur Beispieltexte und ein Typfeld. Go-API unberührt.

## Estimated Scope

- **LoC:** Quellcode netto negativ (ca. -250/+40); Tests und Goldens ca. +/-400 (überwiegend Neuerzeugung)
- **Files:** ca. 10 Quelldateien, 3 Hook-Dateien, 3 Frontend-Dateien, ca. 40 Test-/Golden-Dateien, 7 Doku-/Spec-Dateien
- **Effort:** medium (zentraler Kurzform-Builder für drei Kanäle, viele Goldens)

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/app/metric_catalog.py` | MODIFY | `SMS_FORMAT_MODE_METRIC_IDS` entfernen. Keine Größe hat in der SMS zwei Formen (ADR-0127: eine Quelle, SMS ist keine Format-Stelle). |
| `src/output/tokens/metrics.py` | MODIFY | `_CLOUD_STUFEN`, `cloud_stufe`, `STUFEN_FN` löschen. |
| `src/output/tokens/builder.py` | MODIFY | `stufe_fn`-Pfad aus `_mk_metric` entfernen. Die Wolken-Spec erhält nie `format_mode` oder `use_friendly_format` aus der SMS-Zeile und fällt damit nie in den `friendly_label`-/Emoji-Zweig. |
| `src/output/renderers/sms_trip.py` | MODIFY | `sms_format_fields` entfällt, `sms_rows_to_maps` ohne `format_by_metric`. |
| `src/output/renderers/trip_report.py` (ca. Z. 390) | MODIFY | Aufrufer von `sms_rows_to_maps` angepasst. |
| `src/output/renderers/orte_sms.py` | MODIFY | `_einfach_modus` und Einfach-Zweig entfernen (toter Pfad, Orte zeigen schon die Zahl). |
| `src/output/renderers/comparison.py` (ca. Z. 610-632) | MODIFY | Übersichtszeile mit `sms=True` liefert nie die Stufenform. |
| `src/services/validator_render_service.py` | MODIFY | Vorschau ohne Format-Specs der SMS. |
| `api/routers/config.py`, `frontend/src/lib/types.ts` | MODIFY | `sms_format_capable` entfernen (Frontend liest es nicht). |
| `.claude/hooks/_kanal_parser.py`, `kanal_validator.py`, `_soll_aus_konfiguration.py` | MODIFY | CLR/FEW/SCT/BKN/OVC sind keine gültige Wolkenform mehr; eine Stufe in jeder SMS (Trip und Orte) ist ein Verstoß. |
| `frontend/src/routes/_design-system/einstelltabelle/beispieldaten.ts`, `frontend/src/routes/_design-system/einstelltabelle/was_steht_wo_karte.test.ts`, `frontend/e2e/feat3258_sms_kuerzel_legende.test.ts` | MODIFY | Beispieltexte mit Zahl statt Stufe (`CL:BKN@15`, `CT:BKN@15`). |
| `tests/golden/trip_briefing_aufbau/*`, `tests/fixtures/s7a1_ampel/*`, `tests/fixtures/renderer_nachzug_3156/*`, `tests/helpers/einstellung_auslieferung_orakel.py`, `test_sms_einfach_roh_je_metrik.py`, `test_wirksame_bewoelkung_kanaele.py`, `test_kanal_parser_register_drift.py` u. a. (ca. 40 Dateien) | MODIFY | Neuerzeugung der Goldens mit technischer Golden-Freigabe; Diff darf nur Wolken-Token betreffen. |
| `tests/tdd/test_3260_s5_wolken_als_zahl.py` | CREATE | Neue Tests aller ACs über echte Renderer und Builder. |
| `docs/reference/sms_format.md`, `docs/reference/premium_sms_format.md`, `docs/reference/telegram_format.md` | MODIFY | Ohne CLR…OVC; Changelog-Eintrag. |
| `docs/adr/0124-was-steht-wo-eine-tabelle.md`, `docs/adr/0125-orte-sms-token-zeile-der-trip-sms.md` | MODIFY | Block „## Nachtrag 2026-12-05: Wolken in der SMS immer als Zahl (#3816)“ am Ende: zu ADR-0124 Nr. 5 (bzw. dessen Nachtrag Nr. 7) und ADR-0125 Nr. 6. |
| `docs/specs/modules/feat_3172_orte_sms_token_zeile.md`, `fix_2422_s6*.md`, `fix_2422_s6b.md` | MODIFY | `feat_3172` AC-8 und die Wolken-Teile der `fix_2422`-Specs (s6b AC-2/AC-5) als „Überholt durch #3260 S5“ markieren. |

Nicht betroffen: Telegram-Langform und E-Mail-Wolkenform (bleiben wie sie sind), Datenschema, Go-API, Ampel-Logik.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `src/app/metric_catalog.py` (`STELLEN_FORMEN`, `form()`) | Modul | Dort hat die SMS bereits „nie eine Wahl“ (S1b); Schritt 5 räumt die Reste in den Lesern ab. |
| `src/output/tokens/builder.py` (`_mk_metric`) | Modul | Gemeinsamer Kurzform-Builder für Trip-SMS, Premium-SMS und Telegram-Kurzstil. |
| `src/output/renderers/orte_sms.py`, `comparison.py` | Modul | Orte-SMS (Vergleichszeile) nutzt dieselbe Zahl. |
| `.claude/hooks/_kanal_parser.py`, `kanal_validator.py` (#3572/#3574) | Hook | Prüft zugestellte Mails und SMS gegen die Konfiguration; muss Zahl erwarten. |
| Ampel-Logik #2799 S7a2 | Logik | Wolken erst ab Gelb, schlimmster Wert in Klammern; bleibt unverändert. |
| ADR-0124, ADR-0125, ADR-0127, ADR-0095 | ADR | Was-steht-wo, Orte-SMS-Zeile, eine Quelle, Kanal-Parität. |
| `feat_3260_s1b` (Spec) | Spec | Sagt, dass die SMS-Stufen mit Schritt 5 entfallen. |

Kanäle: SMS, Premium-SMS und Telegram-Kurzstil (gleicher Text) zeigen dieselbe Zahl. E-Mail und Telegram-Langform bleiben unverändert. Alle vier Kanäle beantworten weiterhin dieselbe Frage mit demselben Inhalt (ADR-0095).

## Implementation Details

Ursache: `sms_rows_to_maps` setzt über `sms_format_fields` bei gespeichertem oder Katalog-Standard „Einfach“ ein `format_mode` für `cloud_total/low/mid/high`; `_mk_metric` holt dann `STUFEN_FN.get(symbol)` und rendert statt der Zahl eine Stufe (`CT:SCT@10`).

Lösung: Die Zwei-Formen-Mechanik der SMS wird vollständig entfernt statt leer gesetzt (eine Quelle, kein toter Code). Der Builder kennt für Wolken nur noch die Zahl. Wichtige Absicherung: Ein gespeichertes `format_mode` „symbol“ oder „simplified“ in der SMS-Zeile wird nicht mehr gelesen; die Wolken-Spec fällt deshalb nie in den `friendly_label`-/Emoji-Zweig. Gespeicherte `format`-Felder bleiben als Daten stehen (Read-Modify-Write-Regel, keine Migration, kein Backup-Hook-Fall). Die Ampel (Wert erst ab Gelb, schlimmster Wert in Klammern) bleibt unverändert, nur die Darstellung ist die Zahl, z. B. `CT70@13(95@16)`. Länge: `CT70@13` (7 Zeichen) ist kürzer als `CT:BKN@13` (9), die Klammerform ebenfalls; das 160-Zeichen-Budget und das Premium-Budget werden eher entlastet, an der Grenze aber getestet.

Mandantentrennung: nicht berührt. Es ist reine Darstellung, kein datenbewegender Endpoint; die Zwei-Nutzer-Anforderung entfällt deshalb begründet. Die Formate stammen weiter ausschließlich aus dem Preset des jeweiligen Nutzers, und es wird keine Nutzerdatei geschrieben.

Prüfwerkzeuge: Der Kanal-Parser kennt CLR…OVC nicht mehr als Wolkenform; steht in einer SMS (Trip oder Orte) eine Stufe, meldet der Kanal-Validator einen Verstoß (für Orte gilt das seit #3572, jetzt auch für Trip).

## Expected Behavior

- **Input:** Trip oder Orts-Vergleich mit 70 % Gesamtbewölkung um 13 Uhr, beliebiges gespeichertes SMS-Format („Einfach“, „symbol“, „simplified“ oder leer).
- **Output:** SMS, Premium-SMS und Telegram-Kurzstil enthalten `CT70@13`; CL/CM/CH analog als Zahl; nirgends `CT:BKN` oder ein Emoji.
- **Side effects:** Keine Änderung an gespeicherten Daten oder Schema; Stufen-Texte entfallen aus Kürzel-Hilfe und Dokus.

## Test Plan

### Automated Tests (TDD RED)

Neue Datei `tests/tdd/test_3260_s5_wolken_als_zahl.py`, Kern-Schicht (deterministisch, ohne Netz, ohne Mock-Theater): echte Renderer und Builder mit Fixtures, kein Dateiinhalt-Check.

- [ ] GIVEN Trip mit 70 % Gesamtbewölkung um 13 Uhr und Format „Einfach“ WHEN Trip-SMS und Premium-SMS gerendert werden THEN `CT70@13`, kein `CT:BKN`.
- [ ] GIVEN Orts-Vergleich mit 70 % um 13 Uhr WHEN Orte-SMS gerendert wird THEN `CT70@13`.
- [ ] GIVEN gespeichertes Format „Einfach“, „symbol“ oder „simplified“ für Wolken WHEN SMS gerendert wird THEN Zahl, nie Stufe, nie Emoji; die Konfigurationsdatei ist vor und nach dem Lauf byte-gleich.
- [ ] GIVEN CL, CM und CH mit Werten WHEN SMS gerendert wird THEN jeweils Zahl.
- [ ] GIVEN Telegram-Kurzstil WHEN gerendert THEN derselbe Wolken-Token wie in der SMS.
- [ ] GIVEN Wolken im Gelb-Bereich mit späterem Spitzenwert WHEN SMS gerendert THEN `CT70@13(95@16)`; im Grünbereich kein Wolken-Token.
- [ ] GIVEN SMS an der 160-Zeichen-Grenze (Trip) und an der Premium-Grenze WHEN gerendert THEN höchstens 160 Zeichen bzw. im Premium-Budget.
- [ ] GIVEN eine SMS (Trip und Orte) mit einer Stufe CLR/FEW/SCT/BKN/OVC im Wolken-Token WHEN der Kanal-Validator läuft THEN Verstoß gemeldet; Zahl-Token bestehen.
- [ ] GIVEN Katalog und Metrik-Endpoint WHEN abgefragt THEN weder `SMS_FORMAT_MODE_METRIC_IDS` noch `sms_format_capable` existieren.

Golden-Neuerzeugung: Goldens (`*.sms.txt`, `*.telegram.txt` im Kurzstil, Fixtures) werden neu erzeugt; ein Diff-Skript prüft, dass sich ausschließlich Wolken-Token ändern (`CT:SCT@10` wird `CT<Zahl>@10`), danach technische Golden-Freigabe. Regression: Ratschen (`test_kanal_parser_register_drift`, Ein-Katalog-Ratsche) und bestehende SMS-Längentests grün.

Zwei-Nutzer-Test entfällt: reine Darstellung im Renderer, kein datenbewegender Endpoint, keine Schreibzugriffe auf Nutzerdaten.

Staging-Nachweis (`/e2e-verify`): echte Trip-SMS, Premium-SMS und Telegram-Nachricht (Kurzstil) über Staging, zugestellte Texte gegen den Kanal-Validator prüfen: Zahl, keine Stufe.

## Acceptance Criteria

- **AC-1:** Given ein Trip und ein Orts-Vergleich mit 70 % Bewölkung um 13 Uhr / When die SMS und die Premium-SMS erzeugt werden / Then steht dort `CT70@13` und nirgends `CT:BKN`.
  - Test: Trip und Orts-Vergleich mit Fixture 70 % um 13 Uhr durch den echten SMS- und Premium-SMS-Renderer; Text enthält `CT70@13` und passt nirgends auf den regulären Ausdruck `C[TLMH]:(CLR|FEW|SCT|BKN|OVC)`.

- **AC-2:** Given ein Abo mit gespeichertem SMS-Format „Einfach“ für Bewölkung / When die SMS erzeugt wird / Then steht die Zahl, und die gespeicherten Daten bleiben unverändert.
  - Test: Konfiguration mit Format „Einfach“ (sowie „symbol“ und „simplified“) rendern; Ausgabe zeigt die Zahl, nie Stufe oder Emoji; die Konfigurationsdatei ist vorher und nachher byte-gleich.

- **AC-3:** Given eine SMS an der Längengrenze / When sie mit Bewölkung als Zahl erzeugt wird / Then bleibt sie höchstens 160 Zeichen lang bzw. im Premium-Budget.
  - Test: Trip-SMS mit maximal vielen Tokens und Wolken-Klammerform an der 160-Zeichen-Grenze sowie Premium-SMS am Budget; Längen messen.

- **AC-4:** Given Werte für untere, mittlere und hohe Bewölkung (CL, CM, CH) und ein gespeichertes Format „symbol“ oder „simplified“ / When die SMS erzeugt wird / Then stehen CL, CM und CH ebenfalls als Zahl, nie als Stufe und nie als Emoji.
  - Test: Trip-SMS mit CL/CM/CH-Fixtures und gespeichertem „symbol“ bzw. „simplified“; jeder Wolken-Token trägt eine Zahl, kein Emoji im Text.

- **AC-5:** Given ein Trip mit Telegram im Kurzstil / When die Telegram-Nachricht erzeugt wird / Then zeigt sie dieselbe Wolken-Zahl wie die SMS.
  - Test: Dasselbe Briefing als SMS und als Telegram-Kurzstil rendern; die Wolken-Token sind identisch. Telegram-Langform bleibt unverändert.

- **AC-6:** Given der Kanal-Validator prüft eine zugestellte SMS / When in einer SMS (Trip oder Orte) eine Stufe CLR, FEW, SCT, BKN oder OVC als Wolken-Token steht / Then meldet er einen Verstoß, und eine SMS mit Zahl besteht.
  - Test: Kanal-Parser und Validator mit einer Trip-SMS und einer Orte-SMS, je einmal mit Stufe (Verstoß) und einmal mit Zahl (bestanden).

- **AC-7:** Given Bewölkung CT oder CL im Gelb-Bereich mit späterem Spitzenwert / When die SMS erzeugt wird / Then steht der Wert erst ab Gelb und der schlimmste Wert in Klammern, z. B. `CT70@13(95@16)`, und im Grünbereich erscheint kein Wolken-Token.
  - Test: Fixture-Verlauf mit 70 % um 13 Uhr und 95 % um 16 Uhr ergibt `CT70@13(95@16)`; Fixture im Grünbereich ergibt keinen Wolken-Token.

- **AC-8:** Given der Code, die Kürzel-Hilfe und die Dokus / When die Änderung ausgeliefert ist / Then gibt es `SMS_FORMAT_MODE_METRIC_IDS`, `cloud_stufe`, `STUFEN_FN`, `sms_format_capable` und die Stufen CLR…OVC dort nicht mehr, und `sms_format.md`, `premium_sms_format.md` und `telegram_format.md` kommen ohne CLR…OVC aus.
  - Test: Metrik-Endpoint liefert kein `sms_format_capable`; die Kürzel-Legende der SMS (Frontend-E2E `feat3258_sms_kuerzel_legende`) zeigt Zahl statt Stufe; die Trip-SMS eines Abos mit gespeichertem „Einfach“ für alle vier Wolkengrößen passt nirgends auf `C[TLMH]:(CLR|FEW|SCT|BKN|OVC)`. Doku-Prüfung mit `# doc-compliance-test`.

- **AC-9:** Given die Entscheidungsdokumente zu Wolken in der SMS / When die Änderung ausgeliefert ist / Then tragen ADR-0124 (Nr. 5 bzw. Nachtrag Nr. 7) und ADR-0125 (Nr. 6) einen Nachtrag vom 2026-12-05, und `feat_3172` AC-8 sowie die Wolken-Teile von `fix_2422_s6` und `fix_2422_s6b` sind als überholt markiert.
  - Test: Doku-Compliance-Prüfung (`# doc-compliance-test`) und `tests/test_adr_index_drift.py` grün; die Überholt-Vermerke verweisen auf diese Spec.

## Definition of Done

- Neue Tests (AC-1 bis AC-9) rot vor, grün nach der Änderung; umgeschriebene Bestandstests und neu erzeugte Goldens grün, Golden-Diff betrifft nur Wolken-Kürzel (technische Golden-Freigabe).
- Nachweis auf Staging per `/e2e-verify`: zugestellte Trip-SMS, Premium-SMS und Telegram-Kurzstil zeigen Wolken als Zahl, Kanal-Validator grün.
- Doku: Nachträge ADR-0124/ADR-0125, `feat_3172` AC-8 und Wolken-Teile `fix_2422_s6`/`s6b` überholt markiert, `sms_format.md`/`premium_sms_format.md`/`telegram_format.md` nachgezogen; Kästchen Schritt 5 in #3256 abgehakt.

## Known Limitations

- Telegram-Langform und E-Mail behalten ihre Wolkenform (nicht Teil von E2); dort bleibt die heutige Darstellung.
- Keine Datenmigration: gespeicherte SMS-Formate bleiben als Daten stehen, wirken aber nicht mehr.
- Goldens ändern sich breit (ca. 40 Dateien); Schutz ist die Diff-Prüfung „nur Wolken-Token geändert“.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** kein neues ADR; Nachträge zu ADR-0124 (Nr. 5 bzw. Nachtrag Nr. 7) und ADR-0125 (Nr. 6)
- **Rationale:** Setzt die PO-Entscheidung E2 und ADR-0127 (eine Quelle, SMS ist keine Format-Stelle) um. Die früheren Aussagen zu Wolken-Stufen in der SMS werden als überholt vermerkt, nicht still geändert.

## Changelog

- 2026-12-05: Initial spec created (Schritt 5 aus #3260: Wolken in der SMS immer als Zahl, #3816)
