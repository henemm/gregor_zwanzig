# Kontext: feat-3758-orte-kurzform-zeilen (#3758, Scheibe A2 aus #3706)

## Request Summary

Telegram-Kurzform des **Orte-Briefings** (Orts-Vergleich, `telegram_style == "kurzform"`) mehrzeilig wie
beim Trip-Briefing (A1, live seit 04.12.2026): je Ort ein Block (Leerzeile davor), ein Token je Zeile, Kopf
`O{n}` eigene Zeile, `+k Orte` und `X?` je eine Zeile. Normalisiert (`re.sub(r"\s*\n+\s*", " ", tg)`) ==
Orte-SMS Zeichen für Zeichen; SMS und Premium-SMS byte-gleich. Grundlage: freigegebene Spec
`docs/specs/modules/feat_3706_telegram_kurzform_zeilen.md` (Abschnitt „Folge-Scheiben“, A2: AC-2, AC-10,
Orte-Anteile AC-8/9/12/13).

## Related Files

| Datei | Rolle |
|---|---|
| `src/output/renderers/orte_sms.py` | `orte_ortsteil` (`" ".join([kennung, *_fuse(tokens)])`), `orte_token_formen` |
| `src/output/renderers/comparison.py` | `_sms_location_variants`, `_sms_fit_locations` (Orte mit `" "` gejoint, Überlauf `" +k Orte"`), `render_compare_sms` (`X?`-Marker), `_render_compare_sms_body` (Degenerationsfall `_sichtbar_gekuerzt`) |
| `src/services/compare_briefing_aufbau.py` | `compare_kanaltexte_rendern`: Kurzform heute `return sms, [sms]` |
| `src/services/scheduler_dispatch_service.py:1043` | Versand (liest Telegram aus `compare_kanaltexte_rendern`, `telegram_html=False` bei Kurzform) |
| `src/services/placements_view_service.py:863` | Vorschau (Vorschau == Versand, #2983); `:920-929` parst SMS per `orte_ortsteil` (bleibt SMS) |
| `tests/tdd/test_3706_a2_orte_briefing_zeilen.py` | RED (xfail strict, #3758) – xfail-Marker bei GREEN entfernen |
| `tests/helpers/kurzform_zeilen.py` | `normalisiere`, `zeilen`, `bloecke`, `pruefe_paritaet_mehrzeilig` |
| Goldens | `tests/golden/compare_briefing_aufbau/versand_kurzform.telegram.txt`, ggf. `vergleichs_mail/telegram_sms.{de,en}.txt` |
| Doku | `docs/reference/telegram_format.md` (Variantenzeile Orte), `sms_format.md` §3.4e/§5b-Hinweis |

## Existing Patterns (A1, Commit aa3a89f30)

`render_line(..., trenner)`: gekürzt wird an der SMS-Form, `trenner` bestimmt nur die Ausgabe; Trip-Report
bekommt zweites Feld `telegram_kurzform_text`. Für Orte gibt es keinen Report: `compare_kanaltexte_rendern`
liefert direkt `(sms, [telegram])` – dort genügt ein zweiter Render-Aufruf mit Telegram-Trenner.

## Ansatz (Tech-Lead, aus Spec V1)

Ein-Zeichen-Marker durch die ganze Orte-SMS-Kette: Token-Trenner und Block-Trenner sind je ein Zeichen, alle
Längen- und Kürzungsentscheidungen (`_sms_fit_locations`, Budget mit `X?`) bleiben identisch. Am Ende
aufgelöst: SMS → beides `" "` (byte-gleich); Telegram → Token `"\n"`, Block `"\n\n"`. `+k Orte` und `X?`
bilden je eine eigene Zeile (Test: vorletzte/letzte Zeile). Degenerationsfall (erster Ort allein sprengt das
Budget, `_sichtbar_gekuerzt` an Wortgrenze): auf der SMS-Form kürzen, Telegram positionsgleich ableiten
(alle Trenner 1 Zeichen) – Parität per Konstruktion.

## Dependencies / Dependents

- A0 (Staging-Werkzeug normalisiert Kurzform vor Validator, Trip + Orte) ist live – keine Hook-/Validator-Änderung.
- Premium-SMS (`compare_premium_sms_rendern`) und SMS-Versand bleiben auf dem SMS-Text.
- `_apply_catchup_hint` hängt Nachhol-Hinweis an `_telegram_text` an – Verhalten bei Kurzform unverändert lassen.

## Risks

- SMS-Byte-Gleichheit (AC-6): bestehende Orte-SMS-Goldens/Tests müssen unverändert grün bleiben.
- Tests, die `Telegram-Kurzform == SMS` byte-gleich prüfen (Orte): auf `normalisiere(tg) == sms` umstellen
  (`grep -rn "kurzform" tests/ | grep -i "orte\|compare\|vergleich"`).
- Golden-Freigabe `fachlich`: Vorschau vorher/nachher an den PO (Ablaufpunkt laut Spec); im Auto-Modus über
  die freigegebene Format-Optik (PO 02.12.) + Vorschau im Issue dokumentieren.
- Token mit innerem Leerzeichen (Warnblock-Einträge) bleiben je eine Zeile (Regel 3) – deshalb Trenner auf
  Token-Ebene (`_fuse`), nie nachträgliches Split an `" "`.

## Analysis

- **Type:** Feature (Folge-Scheibe A2 einer freigegebenen Spec)
- **Affected Files (Change Type):**
  - `src/output/renderers/orte_sms.py` MODIFY – `orte_ortsteil`/`orte_token_formen` mit Trenner-Parameter (Default `" "`)
  - `src/output/renderers/comparison.py` MODIFY – `_sms_location_variants`, `_sms_fit_locations`, `_render_compare_sms_body`, `render_compare_sms` mit Trenner (Token `"\n"`, Block `"\n\n"`, `+k Orte`/`X?` je Zeile); Kürzung immer an der SMS-Form (1-Zeichen-Marker), Degenerationsfall positionsgleich
  - `src/services/compare_briefing_aufbau.py` MODIFY – `compare_kanaltexte_rendern`: Kurzform = zweiter Render-Aufruf mit Telegram-Trenner
  - Tests: `test_3706_a2_orte_briefing_zeilen.py` (xfail entfernen), Orte-Kurzform-Tests mit Byte-Gleichheit Telegram==SMS auf `normalisiere` umstellen (Liste per Testlauf der Orte-/Compare-Suiten)
  - Golden `tests/golden/compare_briefing_aufbau/versand_kurzform.telegram.txt` (+ ggf. `vergleichs_mail/telegram_sms.*`), `FREIGABE.json` Vermerk `fachlich`
  - Doku `docs/reference/telegram_format.md` Variantenzeile Orte, `sms_format.md` Hinweis
- **Scope/Risk:** 3 Produktivdateien, ca. 60-90 LoC Produktiv, ≤250 gesamt; Risiko mittel (Versandtext Telegram), SMS durch Default-Trenner byte-gleich.
- **Technical Approach:** wie A1 (V1 Trenner-Parameter); Parität per Konstruktion, weil alle Trenner in der Längenrechnung 1 Zeichen zählen.
- **Dependencies:** A0 live (Staging-Normalisierung Orte), kein Hook/Validator.
- **Open Questions:** keine (Format-Detailfragen laut Spec an Claude delegiert; `+k Orte`/`X?` als eigener Schlussblock nach Leerzeile).
