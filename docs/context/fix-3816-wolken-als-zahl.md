# Context: fix-3816-wolken-als-zahl

Issue #3816 (Epic #3260, Schritt 5, PO-Entscheidung E2 vom 2026-11-21).

## Request Summary

Trip-SMS schreibt Bewölkung heute bei „Einfach" als GSM-7-Stufe (`CT:BKN@13`), Orte-SMS
je nach gespeichertem Format ebenfalls. PO-Entscheidung E2: In Trip-, Orte- und Premium-SMS
(und damit Telegram im Kurzstil, der den SMS-Text sendet) stehen CT/CL/CM/CH **immer** als Zahl
(`CT70@13`). Keine Wahl in der SMS. Gespeicherte SMS-Formate bleiben als Daten unverändert,
verlieren aber jede Wirkung. Stufen CLR/FEW/SCT/BKN/OVC verschwinden aus Kürzel-Hilfe und Dokus.

ACs (wörtlich aus #3260 „Schritt 5"):
- AC-5.1: Trip + Orts-Vergleich mit 70 % um 13 Uhr → SMS und Premium-SMS `CT70@13`, nirgends `CT:BKN`.
- AC-5.2: Abo mit gespeichertem SMS-Format „Einfach" für Bewölkung → Zahl; gespeicherte Daten unverändert.
- AC-5.3: SMS an der Längengrenze → bleibt ≤160 Zeichen bzw. im Premium-Budget.

## Related Files (Wirkstellen)

| Datei | Rolle |
|---|---|
| `src/app/metric_catalog.py:836` | `SMS_FORMAT_MODE_METRIC_IDS` (cloud_total/low/mid/high) — Quelle für SMS-Zwei-Formen; speist Builder, `/api/metrics` `sms_format_capable`, Test-Orakel |
| `src/output/tokens/metrics.py:15-35` | `_CLOUD_STUFEN`, `cloud_stufe()`, `STUFEN_FN` (CT/CL/CM/CH → Stufe) |
| `src/output/tokens/builder.py:24,247,265` | `_mk_metric`: `stufe_fn = STUFEN_FN.get(symbol)` wenn Spec friendly → Stufe statt Zahl |
| `src/output/renderers/sms_trip.py:100-128` | `sms_format_fields`, `sms_rows_to_maps` → `format_mode` je Cloud-Metrik in MetricSpec |
| `src/output/renderers/orte_sms.py:112` | Orte-SMS: `_einfach_modus(cid)` bei gespeichertem Einfach |
| `src/output/renderers/comparison.py:610-632` | Übersichtszeile `sms=True` → `cloud_stufe` |
| `src/services/validator_render_service.py:40,640` | Vorschau/Validator spiegelt Roh/Einfach der SMS |
| `api/routers/config.py:148` | `sms_format_capable` im Metrik-Katalog-Endpoint (Frontend nutzt es nur im Typ, `frontend/src/lib/types.ts:216`) |
| `.claude/hooks/_kanal_parser.py:97-140` | Kanal-Parser erkennt `:SCT@4` als „friendly" |
| `src/app/metric_catalog.py:1202-1300` | `STELLEN_FORMEN`/`form()` (S1b): SMS hat dort bereits „nie eine Wahl"; Spec s1b sagt, SMS-Stufen entfallen mit Schritt 5 |

Docs: `docs/reference/sms_format.md` (§3.2 Z. 282, Changelog), `premium_sms_format.md`,
`telegram_format.md`, `docs/adr/0124-was-steht-wo-eine-tabelle.md` (Nr. 5),
`docs/adr/0125-orte-sms-token-zeile-der-trip-sms.md` (Nr. 6), `docs/specs/modules/feat_3172_orte_sms_token_zeile.md` (AC-8).

Frontend: `frontend/src/routes/_design-system/einstelltabelle/beispieldaten.ts:91` (`CL:BKN@15`),
Test `was_steht_wo_karte.test.ts:481` (`CT:BKN@15`) — Beispieltexte.

## Existing Patterns

- Eine Quelle im Katalog, Leser fragen sie ab (ADR-0127, T6). Für Wolken in der SMS heißt das:
  `SMS_FORMAT_MODE_METRIC_IDS` leer bzw. entfernt und alle Leser ziehen nach; `STUFEN_FN` entfällt.
- Daten-Schema: gespeichertes `format` in SMS-Zeilen bleibt stehen (Read-Modify-Write, kein Migrationsschritt) — nur Wirkung entfällt.
- Golden-Freigabe für geänderte Kanal-Ausgaben (vgl. #3774 „Golden-Freigabe (technisch)").

## Dependencies / Dependents

- ~40 Testdateien/Goldens enthalten `CT:SCT`/`:BKN@` o. ä. (u. a. `tests/golden/trip_briefing_aufbau/*.sms.txt`,
  `tests/fixtures/s7a1_ampel/*`, `tests/fixtures/renderer_nachzug_3156/*`, `test_sms_einfach_roh_je_metrik.py`,
  `test_wirksame_bewoelkung_kanaele.py`, `test_kanal_parser_register_drift.py`, `tests/helpers/einstellung_auslieferung_orakel.py`).
- Telegram-Kurzstil sendet den SMS-Text → Goldens `*.telegram.txt` (kurzform) ändern sich mit.
- Staging-Validatoren / Kanal-Validator (`.claude/hooks/_kanal_parser.py`) müssen Zahl erwarten.

## Risks

- Längenbudget: `CT70@13` ist gleich lang/kürzer als `CT:BKN@13` (7 vs 9 Zeichen), mit Klammer `CT70@13(95@16)` vs `CT:BKN@13(OVC@16)` ebenfalls kürzer → AC-5.3 unkritisch, aber testen.
- Ampel-Logik (#2799 S7a2) für CT/CL: Wert erst ab Gelb, schlimmster Wert in Klammern — bleibt, nur Darstellung Zahl.
- Viele Goldens: Änderung muss gezielt nur Wolken-Token betreffen (Diff-Prüfung).
- Mandantentrennung nicht berührt (reine Darstellung).

## Analysis

**Type:** Feature-Änderung (PO-Entscheidung E2 umsetzen), kein Bug.

**Ist-Stand:** Orte-SMS zeigt Wolken bereits immer als Zahl (sms_format.md §5b, Kanal-Validator #3572
meldet Stufe dort als Verstoß). Offen ist die **Trip-SMS** (und damit Premium-SMS und Telegram-Kurzstil,
die denselben Builder-Text nutzen): `sms_rows_to_maps` → `sms_format_fields` setzt bei gespeichertem bzw.
Katalog-Standard „Einfach" `format_mode` für cloud_* → Builder `_mk_metric` holt `STUFEN_FN` → `CT:SCT@10`.

### Affected Files (Change Type)

| Datei | Change |
|---|---|
| `src/app/metric_catalog.py` | MODIFY: `SMS_FORMAT_MODE_METRIC_IDS` entfernen (keine Größe hat in der SMS zwei Formen) |
| `src/output/tokens/metrics.py` | MODIFY: `_CLOUD_STUFEN`, `cloud_stufe`, `STUFEN_FN` löschen |
| `src/output/tokens/builder.py` | MODIFY: `stufe_fn`-Pfad aus `_mk_metric` entfernen; Wolken-Spec darf nie in den `friendly_label`-Zweig fallen |
| `src/output/renderers/sms_trip.py` | MODIFY: `sms_format_fields` entfällt, `sms_rows_to_maps` ohne `format_by_metric` |
| `src/output/renderers/trip_report.py` (~390) | MODIFY: Aufrufer von `sms_rows_to_maps` |
| `src/output/renderers/orte_sms.py` | MODIFY: `_einfach_modus` + Einfach-Zweig entfernen (Orte schon Zahl, toter Pfad) |
| `src/output/renderers/comparison.py` (~610-632) | MODIFY: `sms=True` liefert nie Einfachform |
| `src/services/validator_render_service.py` | MODIFY: Vorschau ohne Format-Specs |
| `api/routers/config.py` + `frontend/src/lib/types.ts` | MODIFY: `sms_format_capable` entfernen (Frontend liest es nicht) |
| `.claude/hooks/_kanal_parser.py`, `kanal_validator.py`, `_soll_aus_konfiguration.py` | MODIFY: CLR…OVC keine gültige Wolkenform mehr; Stufe in jeder SMS = Verstoß |
| Frontend-Beispiele `beispieldaten.ts:91`, `was_steht_wo_karte.test.ts:481`, `frontend/e2e/feat3258_sms_kuerzel_legende.test.ts:251` | MODIFY: Zahl statt Stufe |
| Tests/Goldens (~40 Dateien: `tests/golden/trip_briefing_aufbau/*`, `tests/fixtures/s7a1_ampel/*`, `renderer_nachzug_3156/*`, `test_sms_einfach_roh_je_metrik.py` u. a.) | MODIFY: Neuerzeugung + technische Golden-Freigabe; Diff darf nur Wolken-Token betreffen |
| Docs `sms_format.md` (§3.2a Z.269/282, §5b Z.749, Changelog), `premium_sms_format.md:37`, `telegram_format.md` | MODIFY |
| ADR-0124 (Nachtrag zu Nr. 5 / Nachtrag-Nr. 7), ADR-0125 (Nachtrag zu Nr. 6) | MODIFY: Block „## Nachtrag 2026-12-05: … (#3816)" am Ende |
| Specs `feat_3172` AC-8 (Z.70/81/109), `fix_2422_s6*` Wolken-Teile, `fix_2422_s6b` AC-2/AC-5 | MODIFY: als überholt markieren |
| `docs/specs/modules/feat_3260_s5_wolken_als_zahl.md` | CREATE: Spec |

### Scope / Risk

- ~10 Quelldateien, netto Löschung, dazu Hooks, Doku, viele Goldens.
- Risiko **mittel**: zentraler Kurzform-Builder für drei Kanäle. Fallstrick: gespeichertes `format_mode`
  „symbol" für Wolken darf nach Wegfall von `STUFEN_FN` nicht in den `friendly_label`-Zweig (Emoji) rutschen
  → Wolken-Spec bekommt nie `format_mode`/`use_friendly_format` aus der SMS-Zeile.
- Länge: `CT70@13` (7) < `CT:BKN@13` (9), Klammerform ebenfalls kürzer → AC-5.3 unkritisch, Test an der Grenze.
- Daten: keine Migration; gespeicherte `format`-Felder bleiben (AC-5.2: Datei vorher/nachher byte-gleich).

### Technical Approach (Empfehlung)

Zwei-Formen-Mechanik der SMS vollständig entfernen statt leer setzen (eine Quelle, kein toter Code;
ADR-0127/T6: SMS ist keine Format-Stelle). Ampel-Logik CT/CL (#2799 S7a2) bleibt, nur Darstellung Zahl.

### Open Questions

Keine Produktfrage: E2 ist wörtlich vom PO entschieden („keine Wahl in der SMS").
