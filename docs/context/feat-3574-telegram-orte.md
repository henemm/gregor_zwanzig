# Context: feat-3574-telegram-orte (Kanal-Prüfung S4, Epic #3090)

## Request Summary

Validator für das echt ausgegangene Telegram-Briefing des Orts-Vergleichs: Plätze 1–7 in Zeile 1,
ab Platz 8 in Zeile 2, kein Wegfall, 3-Tages-Ausblick, DE/EN (#3047 AC-24). Muster: S3 (#3573, Trip).

## Ausgangslage (Übernahme aus Cloud-Sitzung)

Eine Cloud-Sitzung hat Spec und Implementierung fertig auf `origin/claude/3574-telegram-pruefung-orte`
(ein Commit `1d36fa30a`, 2026-11-30 10:31 UTC) abgelegt. Spec (approved, AC-1..AC-12):
`docs/specs/modules/feat_3574_kanal_pruefung_s4_telegram_orte.md` auf diesem Zweig.

Der Entwickler-Agent der Cloud durfte `.claude/hooks/` nicht schreiben; die Hook-Dateien liegen als
Volltext unter `tools/hook_patches/3574/*.txt` mit `apply.sh` (cp-Kopie). **Diese Kopien basieren auf
main-Stand `625b346ea` (09:25 UTC) — VOR dem Merge von #3572** (SMS/Premium-SMS Orte), der
`kanal_validator.py` (+272 Zeilen) und `_kanal_parser.py` (+41) geändert hat. `apply.sh` blind
auszuführen würde #3572 überschreiben. Darum: Drei-Wege-Abgleich statt Kopie, `tools/hook_patches/3574/`
nicht ausliefern.

Drei-Wege-Abgleich (Basis 625b346ea / main / Cloud-Patch) — nachstellbar mit
`git merge-file -p <main-Datei> <Basis-Datei> <Cloud-Patch.txt>` (Basis = `git show 625b346ea:<pfad>`,
Patch = `git show origin/claude/3574-telegram-pruefung-orte:tools/hook_patches/3574/<name>.txt`).
Arbeitszweig: `feat/3574-telegram-orte` (von origin/main f5bab5c6c). Ergebnis:
- `_kanal_parser.py`: konfliktfrei
- `tests/helpers/einstellung_auslieferung_orakel.py`: konfliktfrei
- `kanal_validator.py`: 3 Konflikte
  1. Modul-Docstring (Kontext-Absatz) — beide Texte zusammenführen.
  2. `--kontext`: main hat `KONTEXTE=("auto","trip","orte","route","vergleich")`, Default `auto`,
     `ist_orte_kontext(kontext, daten)`; Cloud hatte Default `route`, nur `route|vergleich`.
     Lösung: main-Schema behalten, Cloud-Argumente `--orte`, `--briefing` ergänzen.
  3. `pruefe_telegram_kanal(args, daten)` (main) wirft für Orte „folgt mit S4“ → ersetzen durch
     Aufruf `pruefe_telegram_orte(args)`; Cloud-Code prüft intern `args.kontext == "vergleich"`
     (in `_telegram_texte`) — muss auf `ist_orte_kontext(args.kontext, daten)` umgestellt werden
     (sonst bricht `--kontext orte`/`auto`).
- Git-Merge des Cloud-Zweigs: Konflikte in `.claude/commands/e2e-verify.md`,
  `.claude/tools/staging_kanal_pruefen.py`, `docs/reference/mail_validators.md` (alle wegen #3572).

## Related Files

| Datei | Rolle |
|---|---|
| `.claude/hooks/kanal_validator.py` | CLI, Telegram `--kontext vergleich` freischalten |
| `.claude/hooks/_telegram_pruefung_orte.py` | NEU: Soll + Prüfer Orte-Telegram |
| `.claude/hooks/_kanal_parser.py` | Zerlegung Vergleichsnachricht, verlegte Orakel-Parser |
| `.claude/hooks/_soll_aus_konfiguration.py` | wiederverwendet (Grundauswahl, `lade_ortsnamen`, `orte_sms_soll`) |
| `.claude/tools/staging_kanal_pruefen.py` + `_staging_telegram_orte.py` (neu) | Staging-Orchestrierung |
| `tests/helpers/einstellung_auslieferung_orakel.py` | Orakel ruft verlegte Parser |
| `tests/tdd/test_3574_*.py`, `_telegram_orte_fixtures.py` | Kern-Tests |
| `src/output/renderers/...render_compare_telegram` | Produkt-Renderer (nur gelesen) |
| `docs/reference/mail_validators.md`, `.claude/commands/e2e-verify.md` | Doku |

## Existing Patterns

- S1 (#3571) SMS/Premium-SMS Trip, S3 (#3573) Telegram Trip, #3572 SMS Orte — gleiche CLI,
  `_validator_log`, Mitschrift-Modus, Soll aus rohem JSON (ADR-0127), Handregister + Drift-Wächter.

## Dependencies / Dependents

- Abhängig von Staging-Mitschrift (`src/output/channels/staging_mitschrift.py`) und
  `POST /api/briefings/{id}/send?kind=vergleich&channel=telegram`.
- Dependents: `/e2e-verify` (Telegram Orte bisher „nicht abgedeckt“), Epic #3090 folgende Scheiben.

## Risks

- Überschreiben von #3572 durch Volltext-Kopie (siehe oben) — höchstes Risiko.
- Kontext-Namen: `auto`/`orte` müssen für Telegram ebenso greifen wie `vergleich`.
- Tests aus #3572/#3573 müssen nach dem Abgleich grün bleiben (`test_3571_*`, `test_3572_*`,
  `test_3573_*`, Orakel-Kettentests, `test_kanal_parser_register_drift.py`).
- Live-Lauf gegen Staging (Server-Sitzung, Telegram-Mitschrift) DE und EN offen.

## Analysis

**Type:** Feature (Prüfwerkzeug), Übernahme einer fertigen Cloud-Implementierung mit Abgleich auf main.
Explore-Fächer entfällt: die betroffenen Dateien stehen vollständig im Cloud-Diff fest (15 Dateien),
die Konfliktstellen sind per Drei-Wege-Abgleich und `git merge-tree` exakt ermittelt.

### Affected Files

| Datei | Change | Herkunft / Vorgehen |
|---|---|---|
| `.claude/hooks/_telegram_pruefung_orte.py` | CREATE | Cloud-Patch unverändert |
| `.claude/hooks/_kanal_parser.py` | MODIFY | Drei-Wege, konfliktfrei |
| `.claude/hooks/kanal_validator.py` | MODIFY | Drei-Wege, 3 Konflikte von Hand (s. o.) |
| `tests/helpers/einstellung_auslieferung_orakel.py` | MODIFY | Drei-Wege, konfliktfrei |
| `.claude/tools/staging_kanal_pruefen.py` | MODIFY | **Neu gebaut auf main-Stand**: Telegram in `_orte_lauf` aufnehmen statt eigenem Pfad |
| `.claude/tools/_staging_telegram_orte.py` | (Cloud: CREATE) | **entfällt** — main (#3572) hat schon Orte/Preset-Anlage, `MailApi`, `sende_test(kind=...)`, Aufräumen |
| `tests/tdd/test_3574_staging_kanal_pruefen.py` | CREATE | an den main-Orte-Lauf anpassen (Ersatz-Staging, DE/EN, Aufräumen) |
| `tests/tdd/test_3574_telegram_orte_validator.py`, `_telegram_orte_fixtures.py`, `test_3574_doku.py` | CREATE | Cloud, ggf. Kontext-Namen `orte`/`auto` ergänzen |
| `tests/tdd/test_3573_telegram_validator.py` | MODIFY | Cloud (Erwartung „folgt mit S4“ fällt weg) — gegen main abgleichen |
| `docs/reference/mail_validators.md`, `.claude/commands/e2e-verify.md` | MODIFY | Konflikte von Hand; Spec-Datei aus Cloud übernehmen |
| `tools/hook_patches/3574/` | — | **nicht ausliefern** |

### Scope / Risk

~2.500 Zeilen übernommen (überwiegend Tests), eigene Abgleichsarbeit ~150 Zeilen. Risiko mittel:
nur Prüfwerkzeuge, kein Produktcode; Gefahr ist das Überschreiben von #3572 — durch Drei-Wege statt Kopie gebannt.

### Technical Approach

1. Cloud-Zweig fachlich übernehmen (Spec, Tests, neues Hook-Modul), Hook-Dateien per Drei-Wege einspielen.
2. `kanal_validator.py`: main-Kontextschema (`auto|trip|orte|route|vergleich`, `ist_orte_kontext`) behalten,
   `--orte`/`--briefing` ergänzen; Telegram-Orte über `ist_orte_kontext` statt `== "vergleich"`.
3. Staging: `_orte_lauf` prüft auch `telegram` (rich), Validator mit `--kontext orte`, `--orte`-Namensdatei und
   `--briefing`; der Hinweis „folgt mit S4“ entfällt; Kurzstil-Telegram bleibt im Orte-Lauf ungeprüft (Spec-Grenze).
   Spec AC-11 entsprechend auf „derselbe Orte-Lauf wie #3572“ nachziehen.
4. Tests: S4 + Regressionsset `test_3571_*`, `test_3572_*`, `test_3573_*`, Orakel-Kettentests, Drift-Wächter.
5. Live-Lauf gegen Staging DE und EN (Server).

### Dependencies

#3571, #3572, #3573 (alle auf main). Keine Produktänderung, kein Deploy-Risiko für Nutzer.

### Open Questions

Keine Produktfrage; Spec bereits auf Basis des PO-Auftrags (#3047/#3090) approved.
