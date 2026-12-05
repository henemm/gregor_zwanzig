# Adversary Dialog — feat-3758-orte-kurzform-zeilen
Spec: docs/specs/modules/feat_3758_orte_kurzform_zeilen.md
Datum: 2026-12-04 22:35

## Checkliste
- [x] **Input:** Orte-Briefing (Versand oder Vorschau) eines Orte-Abos mit Telegram-Kurzform, DE oder EN.
- [x] **Output:** eine Telegram-Nachricht; je Ort ein Block (`O{n}` erste Zeile, danach ein Token je Zeile), Blöcke
- [x] **Side effects:** keine; SMS, Premium-SMS, E-Mail, Telegram-Langform unverändert.
- [x] **AC-1:** Given ein Orte-Briefing mit drei Orten im Telegram-Kurzstil / When der Telegram-Text erzeugt wird / Then ist er mehrzeilig und ergibt, jede Umbruch-Folge zu einem Leerzeichen normalisiert, exakt den Orte-SMS-Text Zeichen für Zeichen.
- [x] **AC-2:** Given ein Orte-Briefing mit mehreren Orten im Kurzstil / When die Telegram-Kurzform erzeugt wird / Then beginnt jeder Ort nach dem ersten einen neuen Block mit genau einer Leerzeile davor, der Ortskopf `O{n}` steht allein in der ersten Zeile seines Blocks und jedes Wertepaar in einer eigenen Zeile. Leerzeilen hintereinander; erste Zeilen `O1`, `O2`, `O3`.
- [x] **AC-3:** Given ein Orte-Briefing mit 16 Orten, das die 160-Zeichen-Grenze überschreitet und einen Ort mit ausgefallenem Warndienst hat / When SMS und Telegram-Kurzform erzeugt werden / Then entfallen in beiden dieselben Orte und Token, und `+k Orte` sowie `X?` stehen im Telegram je in einer eigenen Zeile am Ende.
- [x] **AC-4:** Given ein Orts-Token mit innerem Leerzeichen oder ein Warnblock (`!…`) / When die Telegram-Kurzform erzeugt wird / Then bleibt jedes Token genau eine Zeile, nie auf zwei Zeilen verteilt.
- [x] **AC-5:** Given dasselbe Orte-Briefing für einen Nutzer mit Sprache Deutsch und einen mit Englisch / When die Telegram-Kurzform erzeugt wird / Then sind Text und Zeilenstruktur identisch (Kurzform sprachunabhängig, ADR-0104).
- [x] **AC-6:** Given bestehende Orte-SMS, Premium-SMS, E-Mail und Telegram-Langform / When das Orte-Briefing gerendert wird / Then sind diese Texte byte-gleich zum Stand vor der Änderung.
- [x] **AC-7:** Given ein Orte-Abo mit Telegram-Kurzform auf Staging / When ein Orte-Briefing echt zugestellt und mit `staging_kanal_pruefen --kontext orte --kanal telegram --stil kurzform` geprüft wird / Then besteht die Prüfung (Exit 0) ohne Änderung an Validator oder Hooks.

## Dialog

### Runde 1
**Adversary:** Tests (10 benannte Dateien, adversary-run.txt): alle gruen. Pruefung Code und Randfaelle (Probe-Skript, Parität normalisiert==SMS):
Code reference: src/output/renderers/comparison.py:1129 (_sms_fit_locations misst an SMS-Form, gibt TG-Form aus) -> AC-1/AC-3 CONFIRMED; Probe 3 Orte, 16 Orte, Budgets 153/160/100/70: Parität OK.
Code reference: src/output/renderers/orte_sms.py:279 (orte_ortsteil trenner) und :293 (n/a) -> Ort ohne Daten ergibt `O2\nn/a` (Probe ok), leere SMS-Liste `O1\n\nO2\n\nO3`.
Code reference: src/services/compare_briefing_aufbau.py:256 (Kurzform ruft telegram=True; SMS, Premium unveraendert, Premium geht ueber sms) -> AC-6 CONFIRMED; Vorschau nutzt dieselbe Funktion (placements_view_service.py:863).
- Nachhol-Hinweis: scheduler_dispatch_service.py:349 stellt Hinweis + Leerzeile vor Nachricht 1; Kurzform bleibt eine Nachricht, kein Defekt.
- Degeneration: comparison.py:1245 ff. Probe zeigt Paritaet fuer Budgets 1..39 ausser 7 und 10 (`... +2  X?` Doppel-Leerzeichen der SMS; TG `... \n\nX?` normalisiert zu `... X?`) -> nur bei unrealistischem Budget < 11, LOW.
Mutationen (16 Stk., String-Ersetzung, Sicherung im Scratchpad, danach Diff identisch):
- Gefangen: Überlauf-Trenner, X? weglassen, Block-/Token-Trenner, Ortsteil-Trenner, Flag in Aufbau, Premium auf TG, floor.
- NICHT gefangen: M3/M4 (X? als Leerzeilen-Block nach +k bzw. an den letzten Ortsblock geklebt; Spec Z.76f verlangt `+3 Orte\nX?` bzw. `\n\nX?`), M10 (`O2 n/a` einzeilig), M7/M8/M9 (Degenerations-TG-Zweig und max_chars=None-Zweig ungeprueft), M6 (Marker-Budget, schon vor der Aenderung ungeprueft an der Grenze), M1 (aequivalent, gleiche Laenge).
**Implementierer:** (offen)

### Runde 2
**Adversary:** Nachpruefung der Findings an der Wirkstelle: Versand und Vorschau gehen beide durch compare_kanaltexte_rendern (compare_briefing_aufbau.py:256), dort wirken die Mutationen M3/M4/M10 ohne Test-Alarm. Die Funktion ist korrekt (Probe), aber nur die Zeilenliste wird geprueft, nicht die exakte Blockstruktur der Spec. Keine Spec-Verletzung im Ist-Verhalten gefunden. Ohne Aenderung am Code: Tests ergaenzen.
**Implementierer:** (offen)

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict

VERDICT: BROKEN (nur Testluecken: F001 X?-Struktur, F002 n/a, F003 Degenerationszweig, F004 Marker-Budget LOW; Ist-Verhalten spec-konform). AC-7 in /e2e-verify.

---

## Neuprüfung nach BROKEN (Runde 2, 2026-12-05)

Tests (8 benannte Dateien, adversary-run-r2.txt): 228 Punkte, alle grün, 0 Fehler
(tests/tdd/test_3706_a2_orte_briefing_zeilen.py, test_3172_orte_sms_token_zeile.py,
test_compare_briefing_aufbau.py, test_3710_telegram_orte_versand.py, test_3710_telegram_orte_steckbrief.py,
test_3574_telegram_orte_validator.py, tests/golden/test_scheduler_texte_golden.py, tests/test_golden_freigabe.py).
Produktivcode gegenüber Runde 1 unverändert (src-Dateien nur durch die Mutationen berührt, danach per diff gegen Sicherung identisch; `git diff --stat` vor/nach identisch).

### Mutationen (String-Ersetzung, Sicherung im Scratchpad, je Lauf alle 8 Dateien)
| Mutation | Ergebnis | Fänger |
|---|---|---|
| M3 X? als eigener Block nach `+k Orte` | ROT | test_f001_ueberlauf_schlussblock… |
| M4 X? an letzten Ortsblock geklebt | ROT | test_f001_ohne_ueberlauf_x_als_eigener_schlussblock |
| M6 Marker-Budget (`X?` nicht vom Budget abgezogen) | ROT | test_f004_x_marker_im_budget… |
| M7 Degeneration: `+k Orte` mit Leerzeichen statt Block | ROT | test_f003_degeneration… |
| M7b Degeneration: Ableitungsposition +1 | ROT | test_f003_degeneration… |
| M10 `O2 n/a` einzeilig | ROT | test_f002_ort_ohne_daten… |
| M11 Token-Trenner Leerzeichen | ROT | test_ac2_ac10… |
| M12/M13 Blocktrenner 1 bzw. 3 Zeilenumbrüche | ROT | test_ac2_ac10… |
| M14/M15 `+k Orte` mit Leerzeichen / einem Umbruch | ROT | test_ac13… / test_f001_ueberlauf… |
| M16 Auswahl an Telegram- statt SMS-Länge | ROT | test_ac2_ac10… |
| M17 Telegram-Ausgabeform ignoriert (SMS-Form ausgegeben) | ROT | test_ac2_ac10… |
| M18 Ortsteil-Trenner ignoriert (orte_sms.py) | ROT | test_ac2_ac10… |
| M19 Trenner nicht von comparison.py an orte_sms.py durchgereicht | ROT | test_ac2_ac10… |
| M20 `X?`-Telegram-Zweig entfernt | ROT | test_ac13… |
| M21 Untergrenze `floor` weg | ROT | test_ac13… |
| M8 Zweig `max_chars is None` mit Leerzeichen statt Block | GRÜN | keiner (siehe F005) |

### Findings
Finding:
  ID: F005
  Severity: LOW
  Category: edge_case
  Code reference: src/output/renderers/comparison.py:1222 (`if max_chars is None or not forms: if tg_forms is not None: return _TG_BLOCK.join(...)`)
  Description: Der Telegram-Zweig für `max_chars=None` bzw. leere Ortsliste ist ungetestet. Einziger Aufrufer (src/services/compare_briefing_aufbau.py:226, `_orte_sms_rendern`) übergibt immer ein int; `render_compare_sms` hat Default 160. Der Zweig ist für Nutzer nicht erreichbar, die Mutation damit praktisch äquivalent.
  Spec requirement: AC-2 — je Ort ein Block
  Conflict: keine Wirkung beim Nutzer; nur toter Pfad ohne Test.
  Remediation: optional Test mit `_render_compare_sms_body(max_chars=None, telegram=True)`; kein Blocker.

### Confirmations
Confirmation: AC-1 / AC-3 — Code reference: src/output/renderers/comparison.py:1129 (Auswahl an SMS-Form gemessen, TG-Form ausgegeben); Evidence: pruefe_paritaet_mehrzeilig in test_ac2_ac10, test_f001_*, test_f003, test_f004; M16/M17 rot. Status: CONFIRMED
Confirmation: AC-2 / AC-4 — Code reference: src/output/renderers/orte_sms.py:279 (`trenner.join`) und :293 (`n/a`); Evidence: M10, M11, M12, M13, M18 rot. Status: CONFIRMED
Confirmation: AC-3 — Code reference: src/output/renderers/comparison.py:1186 (Schlussblock `+k Orte\nX?`); Evidence: M3, M4, M14, M15, M20 rot. Status: CONFIRMED
Confirmation: AC-5 / AC-6 — Code reference: src/services/compare_briefing_aufbau.py:226 (Kurzform ruft telegram=True, SMS/Premium unverändert); Evidence: Tests Kurzform-Sprache und Goldens grün, test_golden_freigabe grün (PO-Abnahme 05.12. in tests/golden/FREIGABE.json). Status: CONFIRMED
Confirmation: AC-7 — Staging-Zustellung in /e2e-verify, hier nicht prüfbar. Status: OFFEN (planmäßig nachgelagert)

Frühere Findings F001 (X?-Struktur), F002 (n/a), F003 (Degeneration), F004 (Marker-Budget): alle durch neue Tests geschlossen, Mutation je rot.

VERDICT: VERIFIED (Runde 2; einziges Restfinding F005 LOW, nicht erreichbarer Pfad)

## Geprüfte Dateien

- sha256:15c731bf94c22153de44b25277f136b5f6ff66c4a0d9d6a464f93c26eacc1ed7  src/output/renderers/comparison.py

## Prüfbasis

- base: 0a3198405d592899f3fa51fb3c21e2b8ce6863e0
- blob:a22a5efc5f5ee3f628eadfa1bf8537db34f7486d  src/output/renderers/comparison.py
- fp:8ed4f8b70b7565296c9543c76a9ecf9e41201c35502a8bb08ef4d757965aa7e8  src/output/renderers/comparison.py

## Herkunft der Vorbedingungen

Keine Eingangs-Vorbedingungen aus Nutzerdaten: reine Text-Darstellung des Renderers, Fixtures aus tests/tdd/test_3172_orte_sms_token_zeile.py (precondition_origins.default_lang nicht gesetzt).

## Geprüfte Dateien

- sha256:15c731bf94c22153de44b25277f136b5f6ff66c4a0d9d6a464f93c26eacc1ed7  src/output/renderers/comparison.py
- sha256:681575bfb2d0f9d9c37bb1e94b5882a75458b7f670d5b42fcb66a4e68a877651  src/output/renderers/orte_sms.py
- sha256:cd64c888cb7bf1ec5c806b607400571989b50fe19bdb6283fad3e2db49fbb85a  src/services/compare_briefing_aufbau.py

## Prüfbasis

- base: 0a3198405d592899f3fa51fb3c21e2b8ce6863e0
- blob:a22a5efc5f5ee3f628eadfa1bf8537db34f7486d  src/output/renderers/comparison.py
- blob:cdd98836bdc8b8d3b1acaa257807bb7f5485c521  src/output/renderers/orte_sms.py
- blob:e8bcac874a1619fd8bfe72d1c7a08b496c143714  src/services/compare_briefing_aufbau.py
- fp:8ed4f8b70b7565296c9543c76a9ecf9e41201c35502a8bb08ef4d757965aa7e8  src/output/renderers/comparison.py
- fp:d972c9267c4bf7225494b915bff4cb3b63829b8aa6e5aa33d33cc402ea914726  src/output/renderers/orte_sms.py
- fp:439f06423db53b67ff1034dc6b7f58fa7eb92414e85470c4f857d1fd72e7246a  src/services/compare_briefing_aufbau.py
