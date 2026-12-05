---
entity_id: feat_3758_orte_kurzform_zeilen
type: feature
created: 2026-12-04
updated: 2026-12-04
status: draft
workflow: feat-3758-orte-kurzform-zeilen
version: "1.0"
tags: [telegram, kurzform, sms, orte, darstellung, "#3758", "#3706"]
---

# Telegram-Kurzform des Orte-Briefings: ein Wertepaar je Zeile (#3758, Scheibe A2 aus #3706)

## Approval

- [ ] Approved

## Purpose

Folge-Scheibe A2 der freigegebenen Spec `feat_3706_telegram_kurzform_zeilen.md` (PO-Entscheidung 2026-12-02,
#3710). Die Telegram-Kurzform des Orte-Briefings (Orte-Abo mit `telegram_style == "kurzform"`) zeigt heute den
Orte-SMS-Text in einer langen Zeile. Danach: je Ort ein Block, ein Wertepaar (Token) je Zeile, Inhalt Zeichen für
Zeichen wie die SMS. Das Trip-Briefing ist seit A1 (live 04.12.2026) so umgesetzt; diese Scheibe zieht die Orte nach.

## Source

- **File:** `src/output/renderers/orte_sms.py`, `src/output/renderers/comparison.py`,
  `src/services/compare_briefing_aufbau.py`
- **Identifier:** `orte_ortsteil`, `orte_token_formen`, `_sms_location_variants`, `_sms_fit_locations`,
  `_render_compare_sms_body`, `render_compare_sms`, `compare_kanaltexte_rendern`

> **Schicht:** ausschließlich Python-Core. Kein Go, kein Frontend, keine Persistenz.
> **Kanäle:** E-Mail unverändert · SMS byte-gleich (Default-Trenner `" "`) · Premium-SMS unverändert
> (`compare_premium_sms_rendern` bleibt auf dem SMS-Text) · Telegram: nur die Kurzform ändert die Darstellung,
> Langform (`rich`, ADR-0134) unverändert. Alle vier Kanäle behalten denselben Inhalt (ADR-0095).
> **Trip/Ortsvergleich:** Trip-Seite ist mit A1 geliefert; derselbe Ansatz (Trenner-Parameter, Kürzung an der
> SMS-Form), kein neuer Baustein mit Pendant.
> **Mandantentrennung:** keine Nutzerdaten bewegt; nur gerenderter Text.

## Scope

- **LoC:** ~150-220 (Produktiv ~60-90, Rest Tests/Golden/Doku)
- **Files:** 3 Produktivdateien, dazu Tests, 1-3 Goldens, 2 Doku-Dateien
- **Effort:** medium
- **Nicht im Scope:** Orte-Alarme (#3759) und amtliche Warnung/Entwarnung (#3760).

## Definition of Done

- Orte-Briefing erscheint in der Telegram-Kurzform mehrzeilig nach den Zeilenregeln (AC-1 bis AC-5 grün).
- Orte-SMS, Premium-SMS, E-Mail und Telegram-Langform byte-gleich (AC-6), keine SMS-Golden-Freigabe geändert.
- Orte-Kurzform-Golden(s) regeneriert, Freigabe-Vermerk `fachlich` mit Vorher/Nachher im Issue.
- `telegram_format.md` und `sms_format.md` fortgeschrieben.
- Staging-Kanalprüfung Orte-Telegram-Kurzform grün (AC-7), alle 6 CI-Checks grün, Prod-Deploy mit Selftest Exit 0.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `feat_3706_telegram_kurzform_zeilen.md` | Spec | Zeilenregeln 1-7, Ansatz V1, Kriterien A2 |
| `src/output/tokens/render.py` (`_fuse`) | Modul | Token-Bildung je Ort (Warnblock `!`, VR/VT-Paar) |
| `.claude/tools/staging_kanal_pruefen.py` | Werkzeug | normalisiert die Kurzform vor dem Validator (A0, live) |
| `tests/helpers/kurzform_zeilen.py` | Test-Helfer | `normalisiere`, `zeilen`, `bloecke` |
| ADR-0095, ADR-0104, ADR-0125, ADR-0134 | ADR | Kanal-Parität, Sprachunabhängigkeit, Orte-SMS, Orte-Telegram |

## Implementation Details

Trenner-Parameter durch die Orte-SMS-Kette, Default `" "` (SMS byte-gleich):

- `orte_ortsteil(kennung, tokens, trenner=" ")` → `trenner.join([kennung, *_fuse(tokens)])`;
  `orte_token_formen(..., trenner=" ")` und `_sms_location_variants(..., trenner=" ")` reichen ihn durch.
  Ein Ort ohne Daten bleibt `O{n}{trenner}n/a`.
- `_sms_fit_locations` joint Orte mit einem Block-Trenner (SMS `" "`, Telegram `"\n\n"`) und hängt den
  Überlauf-Hinweis an. Alle Längen-/Kürzungsentscheidungen werden an der SMS-Form gemessen (dieselbe Länge je
  Trenner wie in A1: Token-Trenner 1 Zeichen; Blockgrenze wird bei der Messung als 1 Zeichen gezählt), sodass
  SMS und Telegram dieselben Orte und Listenzeilen behalten.
- Telegram: `+k Orte` und `X?` stehen je in einer eigenen Zeile, als Schlussblock nach einer Leerzeile
  (`…\n\n+3 Orte\nX?`); ohne Überlauf nur `…\n\nX?`.
- Degenerationsfall (schon der erste Ort sprengt das Budget, `_sichtbar_gekuerzt`): Kürzung auf der SMS-Form;
  die Telegram-Form wird positionsgleich abgeleitet, sodass die Parität erhalten bleibt.
- `compare_kanaltexte_rendern`: bei Kurzform `sms` wie bisher, Telegram = derselbe Renderer mit
  Telegram-Trennern (`[telegram]`, weiter genau eine Nachricht). Versand (`scheduler_dispatch_service`) und
  Vorschau (`placements_view_service`) lesen das Ergebnis unverändert (Vorschau == Versand, #2983).
- `placements_view_service._orte_sms_werte` parst weiter die SMS (Default-Trenner), keine Änderung.
- Bestehende Tests mit Byte-Gleichheit „Orte-Telegram-Kurzform == SMS“ werden auf `normalisiere(tg) == sms` plus
  Mehrzeiligkeit umgestellt (Inhaltsaussage bleibt voll erhalten, wie in A1).
- Golden `tests/golden/compare_briefing_aufbau/versand_kurzform.telegram.txt` (und ggf. weitere Orte-Kurzform-
  Goldens) neu, Freigabe-Vermerk `fachlich` in `tests/golden/FREIGABE.json` mit Vorher/Nachher im Issue.
- Doku: `docs/reference/telegram_format.md` (Varianten-Tabelle Orte-Kurzform + Zeilenumbruch-Regel „umgesetzt
  für Trip- und Orte-Briefing“), `docs/reference/sms_format.md` §5b Hinweis.

## Expected Behavior

- **Input:** Orte-Briefing (Versand oder Vorschau) eines Orte-Abos mit Telegram-Kurzform, DE oder EN.
- **Output:** eine Telegram-Nachricht; je Ort ein Block (`O{n}` erste Zeile, danach ein Token je Zeile), Blöcke
  durch genau eine Leerzeile getrennt, `+k Orte`/`X?` je eine Zeile am Ende; normalisiert == Orte-SMS.
- **Side effects:** keine; SMS, Premium-SMS, E-Mail, Telegram-Langform unverändert.

## Test Plan

### Automated Tests (TDD RED)

- [ ] `tests/tdd/test_3706_a2_orte_briefing_zeilen.py` (liegt als `xfail(strict=True)` vor): Parität + Blöcke,
  Überlauf `+k Orte`/`X?`, DE/EN gleich – xfail-Marker entfällt mit GREEN
- [ ] Ergänzender RED-Test für AC-4 (Ort mit amtlicher Warnung: Warn-Token je eine Zeile, Parität)
- [ ] Bestehende Orte-SMS-/Premium-/Mail-/Langform-Tests und -Goldens unverändert grün (AC-6)

### Manuelle/Staging-Prüfung

- [ ] `/e2e-verify`: echte Zustellung Orte-Briefing Kurzform auf Staging, Validator Exit 0 (AC-7)

## Acceptance Criteria

- **AC-1:** Given ein Orte-Briefing mit drei Orten im Telegram-Kurzstil / When der Telegram-Text erzeugt wird /
  Then ist er mehrzeilig und ergibt, jede Umbruch-Folge zu einem Leerzeichen normalisiert, exakt den
  Orte-SMS-Text Zeichen für Zeichen.
  - Test: echter Lauf von `compare_kanaltexte_rendern` mit Fixture-Orten; Paritäts-Vergleich nach Normalisierung.

- **AC-2:** Given ein Orte-Briefing mit mehreren Orten im Kurzstil / When die Telegram-Kurzform erzeugt wird /
  Then beginnt jeder Ort nach dem ersten einen neuen Block mit genau einer Leerzeile davor, der Ortskopf `O{n}`
  steht allein in der ersten Zeile seines Blocks und jedes Wertepaar in einer eigenen Zeile.
  - Test: Text an Leerzeilen geteilt ergibt genau einen Block je Ort mit den Token des SMS-Ortsteils; nie zwei
    Leerzeilen hintereinander; erste Zeilen `O1`, `O2`, `O3`.

- **AC-3:** Given ein Orte-Briefing mit 16 Orten, das die 160-Zeichen-Grenze überschreitet und einen Ort mit
  ausgefallenem Warndienst hat / When SMS und Telegram-Kurzform erzeugt werden / Then entfallen in beiden
  dieselben Orte und Token, und `+k Orte` sowie `X?` stehen im Telegram je in einer eigenen Zeile am Ende.
  - Test: vorletzte Zeile `+k Orte`, letzte Zeile `X?`, normalisierter Telegram-Text gleich der SMS (≤160).

- **AC-4:** Given ein Orts-Token mit innerem Leerzeichen oder ein Warnblock (`!…`) / When die Telegram-Kurzform
  erzeugt wird / Then bleibt jedes Token genau eine Zeile, nie auf zwei Zeilen verteilt.
  - Test: Ort mit amtlicher Warnung; die Warn-Token erscheinen je als vollständige Zeile, Parität bleibt.

- **AC-5:** Given dasselbe Orte-Briefing für einen Nutzer mit Sprache Deutsch und einen mit Englisch / When die
  Telegram-Kurzform erzeugt wird / Then sind Text und Zeilenstruktur identisch (Kurzform sprachunabhängig,
  ADR-0104).
  - Test: DE- und EN-Rendering derselben Fixture liefern denselben Telegram-Text mit drei Blöcken.

- **AC-6:** Given bestehende Orte-SMS, Premium-SMS, E-Mail und Telegram-Langform / When das Orte-Briefing
  gerendert wird / Then sind diese Texte byte-gleich zum Stand vor der Änderung.
  - Test: bestehende Orte-SMS-/Premium-/Mail-/Langform-Goldens und Tests laufen ohne neuen Freigabe-Vermerk grün.

- **AC-7:** Given ein Orte-Abo mit Telegram-Kurzform auf Staging / When ein Orte-Briefing echt zugestellt und mit
  `staging_kanal_pruefen --kontext orte --kanal telegram --stil kurzform` geprüft wird / Then besteht die Prüfung
  (Exit 0) ohne Änderung an Validator oder Hooks.
  - Test: Staging-Lauf in `/e2e-verify` mit Wegwerf-Nutzer, DE.

## Known Limitations

- Telegram-Text ist je Blockgrenze ein Zeichen länger als die SMS; bei Telegram-Grenze 4096 ohne Wirkung.
- Die Zeilenstruktur prüft die Staging-Prüfung nicht (sie normalisiert); sie ist durch Python-Tests gesichert.
- Änderungs-/Radar-Alarm (B, #3759) und amtliche Warnung/Entwarnung (C, #3760) der Orte bleiben bis zu ihren
  Scheiben einzeilig.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** reine Darstellungsänderung der Kurzform innerhalb der freigegebenen Spec #3706; Inhalt bleibt
  SMS-gleich (ADR-0104/0125 unberührt), dokumentiert in `telegram_format.md`.

## Changelog

- 2026-12-04: Initial spec (Scheibe A2 aus `feat_3706_telegram_kurzform_zeilen.md`, Issue #3758).
