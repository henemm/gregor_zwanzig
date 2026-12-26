---
entity_id: validator_soll_metrikfakten_4015
type: fast
created: 2026-12-26
status: draft
supersedes: []
---

# Mini-Spec: Validator-Soll ohne Produktimport – Metrik-Fakten von Hand (#4015)

**Issue #4015**, Teil von #3825 (Ratsche „ein Katalog, eine Verarbeitung" auf
null, AC-P1 aus #3260). Grundsatz T6 / ADR-0127 Nr. 5: Ein Prüfwerkzeug darf
sein Soll nicht aus dem Produkt beziehen, sonst zieht ein Katalogfehler das
Soll mit und bleibt unentdeckt.

## Ist

Zwei Mail-Prüfwerkzeuge importieren Metrik-Fakten aus dem Produkt
(Fund-Art `VALIDATOR_IMPORT`, je importiertem Namen ein Fund):

- `.claude/hooks/_soll_aus_konfiguration.py` (25 Funde, davon diese Scheibe 14):
  `_METRICS`, `aggregation_label`, `standard_form`, `zwei_formen_stellen`
  (Z. 84–86), `HOURLY_MERGE_ONLY_METRIC_IDS` (Z. 95), `_PRIMARY_SLOTS`,
  `METRIC_PRIORITY` (Z. 98), `COMPARE_METRIC_CATALOG` (Z. 99),
  `_PILL_CATALOG_ORDER` (Z. 100), `AMPEL_TEMPLATES`, `DEFAULT_TEMPLATE`
  (Z. 101), `CV2_ZEILEN` (Z. 1049), `_TONE_CSS`, `_AMPEL_DOT_COLORS`
  (Z. 1459–1460).
- `.claude/hooks/email_spec_validator.py` (4 Funde): `aggregation_label`,
  `get_metric`, `HOURLY_MERGE_ONLY_METRIC_IDS`, `hourly_selectable_metric_ids`
  (Z. 588–594).

Nicht in dieser Scheibe (bleiben als 11 Funde stehen): die `services.*`-
Konfig-Auflösung in `_soll_aus_konfiguration.py` (Teil 2) und
`_mail_trust.py` (#4016). `i18n` und `app.loader._DERIVED_METRIC_RULES`
zählen nicht als Metrik-Import und bleiben.

## Soll

Muster `_kanal_parser.py` + `tests/test_kanal_parser_register_drift.py`:

1. **Neues Handregister** `.claude/hooks/_soll_register.py`: die oben
   genannten Fakten als Literale, **nur die Felder, die die beiden Prüfer
   tatsächlich lesen** (z. B. je Metrik `id`, `col_label`, `selectable`,
   `trip_default_rank`, Bezeichnungs-Schlüssel; Ampel-Vorlagen mit Grenzen;
   Vergleichszeilen mit `metric_id`/`aggregation`; Ampel-Farben). Keine
   Import-Anweisung auf `app.*`, `output.*`, `services.*`. Texte (Bezeichnungen,
   Aggregations-Wörter) weiter über den Sprachkatalog (`i18n.t`), nicht als
   deutsches Literal (ADR-0104).
2. **Beide Prüfer** lesen nur noch das Handregister; ihr Verhalten bleibt
   gleich (gleiches Soll, gleiche Meldungen).
3. **Drift-Wächter** `tests/test_soll_register_drift.py`: lädt das
   Handregister per Dateipfad und vergleicht jeden Eintrag mit dem echten
   Produktobjekt (ohne Mock), inklusive Reihenfolge, wo sie fachlich zählt
   (Metrik-Folge, Pillen-Folge, Vergleichszeilen, Prioritäten).
4. **Ratsche mitsenken:** `tests/unit/ein_katalog_ausnahmen.json`
   `_soll_aus_konfiguration.py` VALIDATOR_IMPORT 25 → 11,
   `email_spec_validator.py` Eintrag entfällt; `HOECHSTSTAND` in
   `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` 362 → 344
   (−18) mit Vermerk `#4015`.

Vor dem Bau `origin/main` holen (#3941 berührt den Katalog parallel).

## Scope

- Neu: `.claude/hooks/_soll_register.py` (Handregister, Daten-Literale).
- Geändert: `.claude/hooks/_soll_aus_konfiguration.py`,
  `.claude/hooks/email_spec_validator.py` (Importe durch Handregister ersetzt).
- Neu: `tests/test_soll_register_drift.py` (Drift-Wächter).
- Geändert: `tests/unit/ein_katalog_ausnahmen.json`,
  `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` (Höchststand).
- Kein Produktcode (`src/`, `api/`, `frontend/`, `internal/`) wird geändert;
  keine sichtbare Änderung für Nutzer.
- Nicht dabei: `services.*`-Konfig-Auflösung (Teil 2), `_mail_trust.py` (#4016).

## Test Plan

- RED: Ratsche mit gesenktem Höchststand 344 und geschrumpfter Ausnahmeliste
  rot (Ist 362); Drift-Wächter rot, solange das Handregister fehlt.
- GREEN: `uv run pytest tests/test_soll_register_drift.py
  tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` plus die
  bestehenden Tests der beiden Prüfer (`tests/` mit `soll_aus_konfiguration`,
  `email_spec_validator` im Namen) grün.
- Gegenprobe: je ein verfälschter Wert in einer Kopie des Handregisters
  (Kürzel, Ampelgrenze, Zeilenfolge, Ampel-Farbe) macht den Wächter rot.
- Nachgelagert: Orte-Mail- und Briefing-Validator gegen echte Staging-Mail.

## Definition of Done

- AC-1 bis AC-4 durch Tests belegt, AC-5 nach Deploy per `workflow.py nachweis`.
- Ratsche, Drift-Wächter und Prüfer-Tests grün, alle 6 CI-Checks grün.
- Issue #4015 mit Beleg kommentiert und geschlossen; #3825 Stand vermerkt.

## Acceptance Criteria

- **AC-1:** Given die beiden Prüfer `_soll_aus_konfiguration.py` und `email_spec_validator.py`, When der Katalog-Scan (`scanne_validatoren`) über `.claude/hooks/` läuft, Then meldet er für `email_spec_validator.py` keinen und für `_soll_aus_konfiguration.py` höchstens die 11 `services.*`-Funde der Konfig-Auflösung, und die Ratsche ist mit Ausnahmeliste und Höchststand 344 grün.
- **AC-2:** Given das neue Handregister, When der Drift-Wächter es mit dem Produkt vergleicht, Then ist er grün; When in einer Kopie des Handregisters ein Wert (z. B. ein Spaltenkürzel, eine Ampelgrenze, die Folge zweier Vergleichszeilen oder eine Ampel-Farbe) verfälscht wird, Then wird der Wächter rot und nennt den abweichenden Eintrag.
- **AC-3:** Given eine Katalogänderung im Produkt (simuliert: Produktwert verfälscht, Handregister unverändert), When der Prüfer sein Soll bildet, Then bleibt das Soll beim Handwert und der Drift-Wächter schlägt an – das Soll wandert nicht mehr mit dem Produkt mit.
- **AC-4:** Given die bestehenden Tests der beiden Prüfer (Soll aus Konfiguration, Übersichts-Prüfungen, Ampelfarbe, Orte-Standardzeilen), When sie nach dem Umbau laufen, Then sind sie unverändert grün – das Prüfverhalten ist gleich geblieben.
- **AC-5 (nachgelagert):** Given eine echt zugestellte Staging-Mail (Orte-Mail und Trip-Briefing), When `email_spec_validator.py` bzw. `briefing_mail_validator.py` nach dem Umbau dagegen laufen, Then bestehen sie wie vorher (Exit 0).
