---
entity_id: feat_3260_s6b_adr_dokus_nachziehen
type: feature
created: 2026-12-05
updated: 2026-12-05
status: implemented
version: "1.0"
workflow: docs-3818-adr-dokus-nachziehen
tags: [issue-3818, issue-3260, issue-3256, schritt-6, adr, doku, nachschlage-dokus, doc-compliance-test]
supersedes: []
---

# Schritt 6b: ADR-Status und Nachschlage-Dokus nachziehen

## Approval

- [ ] Approved
- Grundlage: PO-Freigabe 2026-11-21, Issue #3260 (pauschale Freigabe "Alles, ohne Rückfrage"). Die Statusänderungen 0051 und 0107 sind in #3260 Schritt 6 freigegeben. AC-11 ist AC-6.3 aus #3260 Schritt 6 sinngemäß; AC-1 bis AC-10 und AC-12 ff. verfeinern es.

## Purpose

Mehrere ADRs und Nachschlage-Dokus beschreiben Regeln, die längst abgelöst oder gebaut sind (zum Beispiel "Tabs Wertebereiche/Layout/Versand", `show_outlook`, "Winner-Logik", "Soll ab #3122, bis zum Bau"). Wer dort nachschlägt, hält Altes für gültig. Diese Scheibe stellt die ADR-Status und die Dokus auf den gelebten Stand und sichert das mit einem Doku-Wächter, damit keine Doku eine abgelöste Regel als gültig beschreibt.

## Source

- **Neu:** `tests/tdd/test_3818_doku_abgeloeste_regeln.py` (Wächter, `# doc-compliance-test`).
- **Doku (kein Produktcode):** fünf ADRs und `docs/adr/README.md`, `CLAUDE.md`, zehn Nachschlage-Dokus und `.claude/agents/external-validator.md` (Liste im Scope).
- **Kontext:** `docs/context/docs-3818-adr-dokus-nachziehen.md` (Abschnitte "Teil 1", "Teil 2", "Analysis").

## Estimated Scope

- **LoC:** Test ca. 150, Doku ca. +250/-300 Zeilen (reiner Text).
- **Files:** 1 neuer Test, 5 ADRs, ADR-Index, `CLAUDE.md`, 10 Nachschlage-Dokus, 1 Agent-Datei (insgesamt 19); Identifier: keine (reine Doku-Scheibe).
- **Effort:** medium (viel Einzelstellen, kein Produktcode). Deploy-Scope: docs-only.

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `docs/adr/0051-…md` | MODIFY | Status "Akzeptiert"; Umsetzungsvermerk: Orte-Pfad mit eigener Ortszone (#1726) sowie Fenster und Idempotenz (#1777); Regel 3 bewacht durch `tests/test_output_timezone_guard.py` |
| `docs/adr/0107-…md` | MODIFY | Status "Akzeptiert — Nr. 2 (Name) abgelöst durch 0124 Nr. 10" |
| `docs/adr/0056-…md` | MODIFY | Nachtrag an Amendment #1987 S1: Prämisse "auf der Hütte kommt nur Premium-SMS an" durch ADR-0095 korrigiert; Entscheidung (Anker je Kanal) bleibt; Status-Zusatz |
| `docs/adr/0014-…md` | MODIFY | Nachtrag Nr. 4: Kurzübersicht (Stil `rich`, seit ADR-0136 in der ersten Nachricht) getrennt vom Kurzstil (ADR-0124 Nr. 7, `telegram_style`); Status-Zusatz |
| `docs/adr/0125-…md` | MODIFY | Nachtrag Nr. 6: Wolken in jeder SMS als Zahl (E2, #3816) |
| `docs/adr/README.md` | MODIFY | Index-Zeilen 0014, 0051, 0056, 0107, 0125 folgen dem Status (`tests/test_adr_index_drift.py`) |
| `CLAUDE.md` | MODIFY | Reiter Wetter/Zustellung statt "Tabs Wertebereiche/Layout/Versand"; "Orte-Mail (Übersicht)"; Budget halten |
| `docs/reference/gates_und_ratschen.md` | MODIFY | dieselbe Reiter-Korrektur |
| `docs/reference/api_contract.md` | MODIFY | `show_outlook` und Orte-`display_config`-Altfelder entfallen; ComparePreset-Altfelder entfallen; Alt-Route `/send` und Abschnitt 18 verweisen auf Section 10.1; `top_ort_letzter_versand` = erster Ort, kein Ranking |
| `docs/reference/metric_output_matrix.md` | MODIFY | Premium-SMS endgültig = SMS (ADR-0131); Orte-SMS/Telegram/ID-Module; Tabelle statt Kaskade; "Soll, noch nicht gebaut" wird "Gebaut" |
| `docs/reference/renderer_email_spec.md` | MODIFY | Validator-Beschreibung ohne Winner/Vergleichstabelle; Ausblick und Stundenverlauf aus `placements`; "bis zum Bau" wird "Gebaut" |
| `docs/reference/navigation.md` | MODIFY | Tabelle statt "Listen je Kanal"; Übergangsreiter als Vergangenheit |
| `docs/features/scope.md` | MODIFY | Orte 1..n, kein Ranking/Winner/Idealbereiche, Übersicht, Testversand statt Vorschau, Schalter-Ort |
| `docs/features/gewitter-gesamtkonzept.md` | MODIFY | Abschnitt 7.1 auf ADR-0106 ("Alarm ab" Nie/Orange/Rot); veralteter Code-Verweis ersetzt |
| `docs/reference/mail_validators.md` | MODIFY | Soll-Herkunft: Regel ADR-0127 Nr. 5 plus ehrlich benannter Altbestand (Verweis #3825); `channel_layouts.email` wird `placements.rows[].formats.email` |
| `docs/reference/i18n_glossar.md` | MODIFY | "Orts-Briefing"-Zeile, "noch nicht gebaut", SMS-Kopf nach ADR-0125 (kein Kopf, O1/O2) |
| `docs/reference/telegram_format.md` | MODIFY | "Soll ab #3122"-Block wird gebauter Stand; Stil-Feld Trip (`report_config.telegram_style`) und Orte (`display_config.telegram_style`) |
| `.claude/agents/external-validator.md` | MODIFY | `detector-thresholds` nur noch für die vier Δ-Metriken, Rest über die Ampel (ADR-0106) |
| `tests/tdd/test_3818_doku_abgeloeste_regeln.py` | CREATE | Doku-Wächter, `# doc-compliance-test` |

### Nicht im Umfang

- `docs/reference/decision_matrix.md` (kein Befund zu den #3260-Regeln).
- `docs/features/architecture.md` (an den Audit-Stellen nur der interne Name "Ortsvergleich", keine veraltete Regel).
- Sammel-Umbenennung "Ortsvergleich" außerhalb der angefassten Absätze; Namen werden nur dort geändert, wo der Name selbst die Regel trägt.
- Produkttext `frontend/src/lib/i18n/messages/de/funktionen.json` (#3826).
- Validator-Produktimporte im Code, Ausnahmeliste der Katalog-Ratsche (#3825).
- Produktcode jeder Art; interne Bezeichner (`compare`, `vergleich`) bleiben (ADR-0107 Nr. 6).

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `docs/adr/0095-kanal-paritaet-jeder-kanal-jede-frage.md` | ADR | Wahrheit für die korrigierte Prämisse in ADR-0056 |
| ADR-0106, 0107, 0124, 0125, 0127, 0131, 0134, 0136 | ADR | Wahrheit für die Ersatzformulierungen in den Dokus |
| `tests/test_adr_index_drift.py` | Test | Status Index gleich Status Datei |
| `tests/test_claude_md_budget.py` | Test | `CLAUDE.md` höchstens 120 Zeilen und 12 KB |
| `tests/test_api_contract_drift.py` | Test | liest `api_contract.md` |
| `tests/test_i18n_doku_vollstaendig.py`, `tests/test_i18n_glossar_und_vertrag.py` | Test | lesen i18n-Dokus und Glossar |
| `tests/test_spec_supersedes_drift.py` und weitere `tests/test_spec_supersedes*` | Test | dürfen durch diese Spec nicht rot werden (Spec trägt `supersedes: []`) |
| #3825, #3826 | Issue | Nebenbefunde mit eigenem Issue, hier nur verlinkt |

## Implementation Details

1. **RED zuerst:** Der Wächter wird gegen den heutigen Stand rot geschrieben. Er prüft (a) den Status der fünf ADRs in Datei und Index und (b) je Doku die Abwesenheit von ein bis drei abgelösten Kernsätzen als gültige Regel (zum Beispiel "Tabs Wertebereiche/Layout/Versand", `show_outlook`, "Winner-Logik", "bis zum Bau", `channel_layouts.email`, "Listen je Kanal").
2. **ADRs und Index:** Statuszeile "Akzeptiert", "Akzeptiert — Nr. 2 (Name) abgelöst durch 0124 Nr. 10" und Inline-Nachträge mit Datum und Issue, nach dem Muster von ADR-0107 (Nachtrag 2026-11-17) und ADR-0014. Der README-Index folgt wörtlich.
3. **ADR-0014 Nr. 4:** Kurzübersicht (Trip-Kurzübersicht, Stil `rich`, ADR-0136) ist immer aktiv; Kurzstil (ganzer Telegram-Text in SMS-Form mit SMS-Kürzeln) ist wieder eine Einstellung (ADR-0124 Nr. 7, `report_config.telegram_style`, `compare_alert_channels.effective_compare_telegram_style`). Beide sind getrennt zu benennen.
4. **Dokus:** Ersatzformulierungen stammen aus ADRs und Code-Stellen des Kontextdokuments. "Soll ab … bis zum Bau" wird "Gebaut (#…)". Zeilennummern kommen nicht in die Doku, weil sie schnell driften. Namen ("Orte", "Übersicht") nur in angefassten Absätzen.
5. **`mail_validators.md` ehrlich:** Die Regel lautet, dass der Validator den Soll-Wert nicht aus Produktcode ableitet (ADR-0127 Nr. 5, #3260 T6). Der Altbestand (`_soll_aus_konfiguration.py` importiert noch Produktlisten, Ausnahmeliste `tests/unit/ein_katalog_ausnahmen.json`) wird als solcher benannt und auf #3825 verwiesen, nicht als "bewusste Ausnahme" beschönigt.
6. **Gezielte Läufe:** Nach jeder Datei laufen die zugehörigen Doku-Wächter einzeln (`uv run pytest` immer mit benannten Testdateien).

## Expected Behavior

- **Input:** die genannten ADRs, Dokus und der ADR-Index.
- **Output:** Wächter grün; keine Doku beschreibt eine abgelöste Regel als gültig.
- **Side effects:** keine Produktänderung; nur Text und ein Test.

## Definition of Done

Alle ACs durch den Wächter und die benannten Doku-Wächter belegt, Wächter vorher rot nachgewiesen, Adversary mit Mutations-Gegenprobe (Kernsatz wieder einfügen, ADR-Status im Index zurücksetzen muss rot werden), CI grün, docs-only ausgeliefert; Kästchen in #3256 und Kommentar in #3260 und #3818.

## Test Plan

### Automated Tests (TDD RED)

Datei `tests/tdd/test_3818_doku_abgeloeste_regeln.py`, `# doc-compliance-test`, kein Mock. Bewusste Ausnahme der Test-Politik: Gegenstand ist der Dokumenttext selbst, daher sind Dateiinhalt-Prüfungen hier der Verhaltensnachweis (CLAUDE.md, Ausnahme `# doc-compliance-test`).

- [ ] Test 1 (AC-1 bis AC-6): GIVEN die ADR-Dateien und der README-Index / WHEN die Statuszeilen gelesen werden / THEN tragen 0051 "Akzeptiert", 0107 "Akzeptiert" mit Verweis auf 0124 Nr. 10, 0056 und 0014 den Status-Zusatz, und der Index zeigt dieselben Status.
- [ ] Test 2 (AC-3, AC-4, AC-5): GIVEN ADR-0056, ADR-0014 und ADR-0125 / WHEN der jeweilige Nachtrag gelesen wird / THEN nennt er ADR-0095 beziehungsweise Kurzübersicht/Kurzstil getrennt beziehungsweise Wolken als Zahl (#3816).
- [ ] Test 3 (AC-7 bis AC-10, AC-12): GIVEN jede Nachschlage-Doku / WHEN gelesen / THEN fehlen ihre abgelösten Kernsätze, und der ersetzende Satz ist vorhanden.
- [ ] Test 4 (AC-10): GIVEN `docs/reference/mail_validators.md` / WHEN gelesen / THEN nennt sie ADR-0127 Nr. 5 und #3825 und nicht mehr "nur aus Datei und statischem Register" als Ist.
- [ ] Test 5 (AC-13): GIVEN die genannten Doku-Wächter / WHEN sie einzeln laufen / THEN sind alle grün.

## Acceptance Criteria

- **AC-1:** Given ADR-0051 "Drei Zeitbegriffe" steht auf "Vorgeschlagen" / When jemand die Statuszeile und den Umsetzungsvermerk liest / Then steht dort "Akzeptiert", und der Vermerk nennt Trip (#1724/#1725), die eigene Ortszone der Orte (#1726), Fenster und Idempotenz (#1777) und die Bewachung von Regel 3 durch `test_output_timezone_guard.py`.
  - Test: Statuszeile der Datei und Index-Zeile von 0051 sagen "Akzeptiert"; der Vermerk enthält die genannten Belege und nicht mehr "offene PO-Entscheidung".
- **AC-2:** Given ADR-0107 "Orte 1..n" steht auf "Vorgeschlagen" / When jemand die Statuszeile liest / Then steht dort "Akzeptiert — Nr. 2 (Name) abgelöst durch 0124 Nr. 10", und die Index-Zeile ist gleich.
  - Test: Datei und Index tragen denselben Status; `test_adr_index_drift.py` bleibt grün.
- **AC-3:** Given ADR-0056 begründet Amendment #1987 S1 mit "auf der Hütte kommt nur Premium-SMS an" / When jemand das Amendment liest / Then steht an dieser Stelle ein Nachtrag, dass die Prämisse durch ADR-0095 (Empfangslage unvorhersehbar) korrigiert ist und die Entscheidung "Anker je Kanal" unverändert gilt.
  - Test: der Nachtrag steht direkt am Amendment, nennt ADR-0095 und lässt den Status "Akzeptiert" (mit Zusatz) in Datei und Index stehen.
- **AC-4:** Given ADR-0014 Nr. 4 sagt "Kurzübersicht immer aktiv, `telegram_kurzform`-Schalter entfällt" / When jemand Nr. 4 liest / Then trennt ein Nachtrag die immer aktive Kurzübersicht (Stil `rich`, ADR-0136) vom Kurzstil, der als Einstellung `telegram_style` wieder existiert (ADR-0124 Nr. 7), und der Index-Status folgt.
  - Test: Nachtrag nennt beide Begriffe getrennt und verweist auf ADR-0124 Nr. 7 und ADR-0136.
- **AC-5:** Given ADR-0125 Nr. 6 sagt "Roh/Einfach wirkt wie im Trip (`CT:SCT@13`)" / When jemand Nr. 6 liest / Then steht ein Nachtrag, dass Wolken in jeder SMS als Zahl erscheinen (E2, #3816), wie er schon in ADR-0124 steht.
  - Test: Nachtrag in 0125 nennt #3816 und "Zahl"; die Beispielschreibweise `SCT@13` steht nicht mehr als gültige Regel.
- **AC-6:** Given der ADR-Index `docs/adr/README.md` / When die Zeilen 0014, 0051, 0056, 0107 und 0125 mit den Statuszeilen der Dateien verglichen werden / Then stimmen alle überein.
  - Test: `tests/test_adr_index_drift.py` grün.
- **AC-7:** Given `CLAUDE.md` und `docs/reference/gates_und_ratschen.md` nennen "Tabs Wertebereiche/Layout/Versand" und "Orts-Vergleich (Vergleichstabelle)" / When jemand die Stellen liest / Then stehen dort die Reiter Wetter und Zustellung und "Orte-Mail (Übersicht)", und `CLAUDE.md` bleibt innerhalb von 120 Zeilen und 12 KB.
  - Test: Kernsätze fehlen, Ersatz vorhanden; `tests/test_claude_md_budget.py` grün.
- **AC-8:** Given `api_contract.md` beschreibt `show_outlook`, Orte-`display_config`-Kaskade, ComparePreset-Altfelder, `winner`, `empfaenger_count` und `top_ort_letzter_versand` als Score / When jemand den Vertrag liest / Then beschreibt er nur `display_config.placements`, die Antwort aus `briefings_send` und den ersten Ort als `top_ort_letzter_versand`, ohne Ranking, und der Alt-Abschnitt 18 verweist auf Section 10.1.
  - Test: die Altbegriffe stehen nicht mehr als gültiger Vertrag; `tests/test_api_contract_drift.py` grün.
- **AC-9:** Given `metric_output_matrix.md`, `renderer_email_spec.md` und `navigation.md` beschreiben Premium-SMS "vorerst", Kanal-Kaskade, "Soll, noch nicht gebaut", Winner/Vergleichstabelle und "Listen je Kanal" / When jemand sie liest / Then gilt Premium-SMS endgültig als SMS (ADR-0131), Orte-SMS als Token-Zeile (ADR-0125), Orte-Telegram als Kopf plus je Ort (ADR-0134), die Konfiguration als Tabelle in `placements`, und Gebautes ist als "Gebaut" geführt.
  - Test: je Datei fehlen die Kernsätze und der ersetzende Satz steht.
- **AC-10:** Given `mail_validators.md` nennt "nur aus Datei und statischem Register" und Produkt-Funktionen als "bewusste Ausnahme" / When jemand die Soll-Herkunft liest / Then steht die Regel (ADR-0127 Nr. 5, kein Soll aus Produktcode) und ehrlich der Altbestand der Validator-Produktimporte mit Verweis auf #3825, und `channel_layouts.email` ist durch `placements.rows[].formats.email` ersetzt.
  - Test: Datei nennt ADR-0127 Nr. 5 und #3825; `channel_layouts.email` fehlt.
- **AC-11:** Given `scope.md`, `gewitter-gesamtkonzept.md`, `i18n_glossar.md`, `telegram_format.md` und `.claude/agents/external-validator.md` beschreiben "besten Ort wählen", "Winner-Logik", Empfindlichkeitsstufen (ADR-0043), "Orts-Briefing … bis zum Bau", SMS-Kopf "Orte TT.MM.:", den "Soll ab #3122"-Block und `detector-thresholds` als Alarm-Pfad / When jemand sie liest / Then gelten Orte 1..n ohne Ranking, die Ampel "Alarm ab" (ADR-0106) mit nur vier Δ-Metriken, SMS ohne Kopf (O1/O2, ADR-0125), der gebaute Stand statt "bis zum Bau" und das Stil-Feld je Trip und Orte; damit beschreibt keine Doku eine abgelöste Regel als gültig.
  - Test: je Datei fehlen die Kernsätze und der ersetzende Satz steht.
- **AC-12:** Given die Nebenbefunde `funktionen.json` (#3826) und die Validator-Produktimporte (#3825) / When diese Scheibe ausgeliefert ist / Then bleiben beide unangetastet, `decision_matrix.md` und `architecture.md` sind unverändert, und die Doku verweist auf die Issues statt auf stillschweigende Ausnahmen.
  - Test: `git diff` der Scheibe berührt keine der vier Dateien; `mail_validators.md` verweist auf #3825.
- **AC-13:** Given alle betroffenen Doku-Wächter / When sie mit benannten Dateien laufen / Then sind `test_adr_index_drift`, `test_claude_md_budget`, `test_api_contract_drift`, `test_i18n_doku_vollstaendig`, `test_i18n_glossar_und_vertrag`, `test_spec_supersedes*` und der neue `test_3818_doku_abgeloeste_regeln` grün.
  - Test: gezielter Lauf dieser Dateien, Exit 0.

## Known Limitations

- Die Sammel-Umbenennung "Ortsvergleich" zu "Orte" ist nicht Teil dieser Scheibe; alter Name bleibt in nicht angefassten Absätzen stehen.
- Der Wächter prüft Kernsätze je Doku (Stichproben der abgelösten Regeln), nicht jede denkbare Altformulierung.
- `i18n_glossar.md` Übergangsstelle bleibt, solange #3734 offen ist.
- Der Altbestand der Validator-Produktimporte besteht im Code fort, bis #3825 ihn abbaut; die Doku benennt das nur.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue
- **Rationale:** Es werden nur Status und Nachträge bestehender, PO-entschiedener ADRs nachgezogen (Vorbild: Nachtrag in ADR-0107 und ADR-0014); keine Entscheidung wird rückgängig gemacht. ADR-0127 und das Regel-Budget aus `CLAUDE.md` genügen.

## Changelog

- 2026-12-05: Initial spec created (Issue #3818, Epic #3260 Schritt 6b).
