# Context: fix-3756-orte-ohne-wert (Issue #3756)

## Request Summary
Staging-Abnahme Orte-Telegram (rich) ist rot (DE und EN, 3 und 8 Orte): je Ort steht im
aufklappbaren Block „ohne Wert: Niederschlagsart, Schneefallgrenze“ (teils + Schneehöhe),
obwohl der Prüf-Nutzer nie eine Werte-Auswahl gespeichert hat. Regel (#3047 B-L4, Prüfer aus
#3574): nie eingestellt ⇒ fehlende Zeilen entfallen **ohne** Hinweis (wie die Mail,
`rowless_count(None) == 0`). PO 04.12.2026: zuerst beheben, dann #3706 und #3756 gemeinsam live.

## Ursache (belegt)
- Renderer `src/output/renderers/comparison.py:829`: `zaehle_fehlende=enabled_metrics is not None`.
  Die Docstring von `_telegram_ort_nachricht` (`:860ff`) sagt selbst: `zaehle_fehlende=False`
  bei „nie eingestellt“.
- Seit #3122 B1b / #3237 liefert `resolve_compare_render_options`
  (`src/services/report_config_resolver.py:267`) die Telegram-Liste immer aus dem View-Model
  (`resolve_channel_lists` baut ohne Tabelle eine Grundauswahl-Tabelle) →
  `enabled_metrics_by_channel["telegram"]` ist praktisch nie `None` → Hinweis steht immer.
- Das Signal „nie eingestellt“ existiert bereits: `Grundauswahl.nie_eingestellt`
  (`src/services/channel_list_resolver.py:87-136`), genutzt in `compare_alert.py:1002`,
  `placements.py:343`. Es erreicht den Telegram-Renderer aber nicht.
- Prüfer `.claude/hooks/_telegram_pruefung_orte.py:171` (`zaehlt_fehlende = paare is not None`,
  d. h. `active_metrics` gespeichert) entspricht der Regel → Prüfer ist richtig, Renderer falsch.

## Related Files
| Datei | Rolle |
|---|---|
| `src/services/report_config_resolver.py` | `CompareRenderOptions` + `resolve_compare_render_options` (Flag ergänzen) |
| `src/services/compare_briefing_aufbau.py:255` | einziger Aufrufer von `render_compare_telegram` |
| `src/output/renderers/comparison.py:769-835` | `render_compare_telegram`, `zaehle_fehlende` |
| `src/services/channel_list_resolver.py` | `grundauswahl(...).nie_eingestellt` |
| `.claude/hooks/_telegram_pruefung_orte.py` | Prüfer (Soll, bleibt unverändert) |
| `.claude/tools/staging_kanal_pruefen.py` | Staging-Abnahme AC-14 |

## Existing Patterns
- `grundauswahl(display_config, "compare", report_type)` liefert bereits `unaufloesbar` für
  `unresolved_by_channel` im selben Resolver — derselbe Aufruf kann `nie_eingestellt` liefern.

## Existing Specs
- `docs/specs/modules/telegram_orte_steckbrief.md` (#3710, ADR-0134), AC-5 „ohne Wert“.
- `docs/specs/modules/feat_3574_kanal_pruefung_s4_telegram_orte.md` (Prüfer-Soll).

## Tests (bestehend, berühren Orte-Telegram)
`tests/tdd/test_3047_runde7_orte_kanaele.py`, `tests/test_selection_conservation_rendered.py`,
`tests/tdd/test_2799_s7b1c_orte.py`, `tests/tdd/test_compare_channel_render_neutrality.py`.

## Nebenbefunde (aus der Abnahme)
- EN-Testversand Orte-Telegram einmal HTTP 422, DE einmal „read operation timed out“ beim
  Testversand; `staging_kanal_pruefen.py` gibt den Antwort-Body nicht aus. 422-Codes kommen aus
  `src/services/send_outcomes.py` (z. B. `channels_unreachable`). Wahrscheinlich transient
  (Telegram-Netz); Klärung in der Analyse, ggf. eigenes Issue.

## Risks
- Gespeicherte Auswahl muss den Hinweis weiter zeigen (Regression #3710 AC-5).
- Alarm-/Vorschau-Pfade, die `render_compare_telegram` nicht nutzen, bleiben unberührt.

## Analysis

**Type:** Bugfix (Renderer Orte-Telegram, rich).

**Nachgestellt (04.12.2026):** Preset ohne `active_metrics` → `resolve_compare_render_options(...)
.enabled_metrics_by_channel["telegram"]` ist eine Liste mit 25 Einträgen (nicht `None`), obwohl
`grundauswahl({}, "compare", ...).nie_eingestellt is True`. Damit ist `zaehle_fehlende` immer True.

**Randfälle Prüfer vs. Resolver (identisch):** `None` → nie eingestellt (beide); `[]`,
`["unbekannt"]`, Objektform → gespeichert (beide); Nicht-Liste (`"kaputt"`) → nie eingestellt (beide).

### Affected Files
| Datei | Change |
|---|---|
| `src/services/report_config_resolver.py` | MODIFY: `CompareRenderOptions` neues Feld `auswahl_eingestellt: bool = True`; Füllung aus demselben `grundauswahl(...)`-Aufruf wie `unaufloesbar` |
| `src/output/renderers/comparison.py` | MODIFY: `render_compare_telegram(..., zaehle_fehlende: bool | None = None)`; `None` = alte Ableitung (`enabled_metrics is not None`) für bestehende Test-Aufrufer |
| `src/services/compare_briefing_aufbau.py` | MODIFY: `zaehle_fehlende=opts.auswahl_eingestellt` durchreichen |
| `tests/tdd/test_3756_orte_telegram_ohne_wert.py` | CREATE: RED-Test über den echten Aufbau-Pfad (Preset nie eingestellt vs. gespeichert, Ort ohne Niederschlagsart) |

**Scope/Risk:** ~12 LoC Produktivcode, 3 Dateien, Risiko niedrig (einziger Produktiv-Aufrufer,
Vorschau läuft über denselben Kontext). Mail (`rowless_count`) und SMS sind nicht betroffen.

**Technical Approach (Variante A, gegen B „Renderer liest Preset“ = Schichtbruch, C „Prüfer ändern“
= falsch, Prüfer kodiert die Regel B-L4):** Signal aus dem Resolver positiv benannt durchreichen.

**Nebenbefund:** HTTP 422 / Zeitüberschreitung beim Testversand → eigenes Issue #3769 (Epic #3047),
nicht Teil dieses Fixes.

**Open Questions:** keine.
