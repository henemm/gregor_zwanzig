# Kontext: #3818 — ADR-Status und Nachschlage-Dokus nachziehen (#3260 S6b)

## Request Summary

Teil von #3260 Schritt 6 („Aufräumen, damit es nicht wieder passiert“). Zwei Teile:

1. **ADR-Status** von 0051, 0107, 0056, 0014 Nr. 4 an den gelebten Stand anpassen.
2. **Nachschlage-Dokus** aus #3256 Abschnitt 5 gegen den Code lesen; keine darf eine abgelöste Regel als gültig beschreiben (AC-6.3, wörtlich in #3260 „Schritt 6“).

Reine Doku-Arbeit, kein Produktcode. `CLAUDE.md` wird berührt → Budget-Test `tests/test_claude_md_budget.py`.

## Teil 1: ADR-Befunde (selbst geprüft)

| ADR | Ist | Befund | Soll |
|---|---|---|---|
| 0051 Drei Zeitbegriffe | „Vorgeschlagen“; Umsetzungsvermerk sagt, Compare-Pfad prüfe noch Stundengleichheit, Status „offene PO-Entscheidung“ | Gelebt: Trip (#1724/#1725) und Orte (#1726 eigene Ortszone, #1777 Fenster+Idempotenz, `compare_slot_scheduler.py:155-166`); Regel 3 bewacht (`tests/test_output_timezone_guard.py`, `ambient_clock`); `date.today()` in `src/` nur noch in Kommentaren | „Akzeptiert“ + Umsetzungsvermerk aktualisieren; README-Zeile 124 |
| 0107 Orte 1..n | „Vorgeschlagen — Name Orts-Briefing abgelöst …“ | Gelebt: Validator `_MIN_ORTE_STANDARD = 1` (`email_spec_validator.py:1037`, #3588), kein Ranking (`compare_html.py:5-6`) | „Akzeptiert — Nr. 2 (Name) abgelöst durch 0124 Nr. 10“; README-Zeile 180 |
| 0056 Rollierender Anker | „Akzeptiert“; Amendment §#1987 S1 begründet mit „auf der Hütte kommt nur Premium-SMS an“ (Z. 86-87) | Prämisse durch ADR-0095 (Empfangslage unvorhersehbar, PO-Korrektur 2026-09-05) überholt; Entscheidung (Anker je Kanal) bleibt gültig, Begründung sogar stärker | Inline-Nachtrag an der Stelle + Status-Zusatz; README-Zeile 129 |
| 0014 Nr. 4 | „Kurzübersicht immer aktiv, `telegram_kurzform`-Schalter entfällt“ | Telegram-Kurzstil ist wieder eine Einstellung (ADR-0124 Nr. 7: gilt für Briefing und Alarme, Telegram-Spalte ruht, SMS-Spalte gilt; `compare_alert_channels.effective_compare_telegram_style`, `report_config.telegram_style`). Zu prüfen: hat 0014 Nr. 4 inhaltlich „Kurzübersicht immer“ (Trip-Kurzübersicht, heute in ADR-0136) vs. „Kurzstil“ (ganzer Telegram-Text im SMS-Stil) — zwei verschiedene Dinge, Analyse klärt Wortlaut | Status-Zusatz + Nachtrag an Nr. 4; README-Zeile 87 |

## Teil 2: Doku-Befunde (zwei Explore-Abgleiche, Zeilen heutiger Stand)

**Code-Wahrheit:** Altfelder (`channel_layouts*`, `channel_active_metrics`, `outlook_metrics`, `outlook_metric_formats`, `hourly_metrics`, `hourly_metric_formats`, `show_outlook`, `multi_day_trend_reports`, `outlook_enabled`) seit #3277 entfernt (`src/app/loader.py:141-146` `ALTFELDER`). Gespeichert: `display_config.placements` (`rows[].places`, `rows[].formats` email/telegram/hourly/outlook, `outlook_reports`), gelesen über `services/placements.py`, `channel_list_resolver.py`, `report_config_resolver.py::resolve_trip_view`. Reiter: Übersicht · Etappen|Orte · Wetter · Zustellung (`shared/subscriptionTabs.ts`). Premium-SMS endgültig = SMS (ADR-0131). Orte-SMS = Token-Zeile (ADR-0125, `orte_sms.py`), Orte-Telegram Kopf + je Ort (ADR-0134). Wolken in jeder SMS als Zahl (E2, #3816). Kein Ranking/Winner (ADR-0107 Nr. 3). Gewitter-Alarm über Ampel „Alarm ab“ (ADR-0106, `ampel_alarm.py`); Δ nur noch freezing_level, snow_line, thunder_onset, precipitation_heavy_onset (`deviation_alert_engine.py:33-35`).

| Datei | Stellen (heute) | Befund |
|---|---|---|
| `CLAUDE.md` | Z. 79 „Tabs Wertebereiche/Layout/Versand“; Z. 72 „Orts-Vergleich (Vergleichstabelle)“ | veraltet → Reiter Wetter/Zustellung; „Orte-Mail (Übersicht)“ |
| `docs/reference/gates_und_ratschen.md` | Z. 191 dieselbe Formulierung | veraltet |
| `docs/reference/decision_matrix.md` | 106, 120-123, 151-157 | **kein Befund** zu #3260-Regeln (Gewitter-Fusion); Audit-Zeilen nicht zuordenbar |
| `docs/reference/api_contract.md` | 866 `show_outlook`; 2877-2887 Orte-`display_config` Kaskade + „Soll ab #3122 … bis zum Bau“; 3017-3058 ComparePreset-Felder `hourly_metrics`/`outlook_metric_formats` …, Schreiber `WeatherMetricsTab.svelte`; 3111 + Abschnitt 18 (3474-3533) `winner`, `empfaenger_count`; 2905/3343/3517 „highest-ranked“, `top_ort_letzter_versand` = Score | alles veraltet (Antwort heute `briefings_send.py:117-123`; erster Ort `scheduler_dispatch_service.py:980`) |
| `docs/reference/metric_output_matrix.md` | §2.1 Z. 149 Premium-SMS „vorerst“ + Ausblick „Wertebereiche“; §2.2 158-175 Compare SMS/Telegram/ID-Module; §2.4 188-197 Kanal-Kaskade, Persistenz, Frontend; 793-799 „Soll, noch nicht gebaut“ + Nachträge 755-779 | veraltet |
| `docs/reference/renderer_email_spec.md` | 27, 99, 101, 301, 333-341, 354, 356 (+ Name „Orts-Vergleich“ 55, 134, 218, 235, 362) | veraltet |
| `docs/reference/navigation.md` | 23, 33-35 „Listen je Kanal“; 26-27 Übergangsreiter; Namen 11, 21, 25, 26, 37 | veraltet; Z. 55 korrekt |
| `docs/features/scope.md` | 22-23 „besten Ort wählen“; 41-42 „≥2 Orte, Idealbereiche, Winner-Logik, Vergleichsmatrix“; 49 „Vorschau aller Kanäle“; 38-39 Versand-Abschnitt/Alarme-Reiter; Namen 9, 13, 22, 45 | veraltet |
| `docs/features/architecture.md` | 571, 705, 730, 732 nur Name „Ortsvergleich“ (40+ Vorkommen gesamt) | keine veraltete **Regel** an den Audit-Stellen; Sammel-Umbenennung nicht Teil von AC-6.3 |
| `docs/features/gewitter-gesamtkonzept.md` | §7.1 Z. 830-838 Empfindlichkeitsstufen (ADR-0043); Z. 840 Verweis `compare_alert.py:63-107` | veraltet (ADR-0106) |
| `docs/reference/mail_validators.md` | 162-165 Soll „nur aus Datei und statischem Register“; 215-219, 254-257 Produkt-Funktionen als „bewusste Ausnahme“; 292-297, 366-370 `channel_layouts.email`; 133 Name | widerspricht ADR-0127 Nr. 5 / #3260 T6; **Code-Ist**: `_soll_aus_konfiguration.py` importiert noch Produktlisten (Ausnahmeliste `tests/unit/ein_katalog_ausnahmen.json`: VALIDATOR_IMPORT 27/4/3) → Doku muss Regel + Altbestand ehrlich benennen |
| `docs/reference/i18n_glossar.md` | 235 „Orts-Briefing … bis zum Bau“; 239 „Tabelle noch nicht gebaut“; 14 SMS-Kopf „Orte TT.MM.:“ (ADR-0125: kein Kopf, O1/O2); 88 Name | veraltet; Z. 28 Übergang korrekt solange #3734 offen |
| `docs/reference/telegram_format.md` | 46 „Soll ab #3122“-Block (`show_outlook`, „bis zum Bau“, „offen für Spec“); 34 Stil nur `report_config.telegram_style` (Orte: `display_config.telegram_style`); 41 Name | veraltet |
| `.claude/agents/external-validator.md` | 72-75 `detector-thresholds` als Alarm-Pfad | veraltet seit ADR-0106 (nur noch 4 Δ-Metriken) |

**Nebenbefunde (außerhalb der Liste):**
- `docs/adr/0125…md` Nr. 6 „Roh/Einfach wirkt wie im Trip (`CT:SCT@13`)“ widerspricht E2; nur 0124 trägt den Nachtrag (#3816). → hier mitnehmen (ADR-Status-Pflege, gleiche Art).
- `frontend/src/lib/i18n/messages/de/funktionen.json:104` „eine Vorschau zeigt das Ergebnis“ — Produkttext, nicht Doku → eigenes Issue.
- Validator-Produktimporte (T6) im Code → Code-Arbeit, nicht #3818; Analyse prüft, ob #3819 oder ein anderes Issue sie trägt.

## Existing Patterns

- ADR-Ablösung: Status-Zeile „Akzeptiert — teilweise abgelöst durch …“ + Inline-Nachtrag mit Datum/Issue (Vorbild 0107 Nachtrag 2026-11-17, 0014 Status). README-Index muss dem Status folgen (`tests/test_adr_index_drift.py`).
- Doku-Nachträge mit „Gebaut (#…)“ statt „Soll ab … bis zum Bau“.
- Interne Bezeichner (`compare`, `vergleich`) bleiben (ADR-0107 Nr. 6); nur Doku-Text/Benennung in Prosa.

## Dependencies / Tests

- `tests/test_adr_index_drift.py` (Status Index ↔ Datei), `tests/test_claude_md_budget.py` (≤120 Zeilen/12 KB), ggf. Doku-Wächter (`grep -l "doc-compliance" tests`), `tests/test_spec_supersedes*` (#3817).
- Kein Staging-Verhalten betroffen → Deploy docs-only.

## Risks

- Umfang: 14 Dateien; Gefahr, Namens-Drift mit Regel-Drift zu vermischen. Schnitt: jede **Regel**-Aussage korrigieren; Namen nur in den angefassten Absätzen und dort, wo der Name selbst eine Regel ist (z. B. „Vergleichstabelle ab zwei Orten“).
- Falsche neue Behauptungen: jede Ersatzformulierung mit Code-/ADR-Beleg; Zeilennummern in Doku vermeiden, wo sie schnell driften.
- 0014 Nr. 4: Kurzübersicht (immer) ≠ Kurzstil (Einstellung) sauber trennen.

## Analysis

**Type:** Feature (Doku-Pflege, Teil von #3260 Schritt 6), kein Produktcode.

### Affected Files (Change Type)

| Datei | Change | Inhalt |
|---|---|---|
| `docs/adr/0051-…md` | MODIFY | Status „Akzeptiert“; Umsetzungsvermerk: Orte-Pfad seit #1726/#1777 eigene Ortszone + Fenster/Idempotenz; Regel 3 bewacht (`test_output_timezone_guard.py`) |
| `docs/adr/0107-…md` | MODIFY | Status „Akzeptiert — Nr. 2 (Name) abgelöst durch 0124 Nr. 10“ |
| `docs/adr/0056-…md` | MODIFY | Nachtrag an Amendment #1987 S1: Prämisse „Hütte nur Premium-SMS“ durch ADR-0095 korrigiert (Empfangslage unvorhersehbar); Entscheidung Anker je Kanal bleibt; Status-Zusatz |
| `docs/adr/0014-…md` | MODIFY | Nachtrag Nr. 4: gilt für Stil `rich`; Kurzstil (ADR-0124 Nr. 7, `telegram_style`) schickt den Telegram-Text in SMS-Form mit SMS-Kürzeln; Kurzübersicht `rich` seit ADR-0136 in der ersten Nachricht |
| `docs/adr/0125-…md` | MODIFY | Nachtrag Nr. 6: Wolken in jeder SMS als Zahl (E2, #3816) |
| `docs/adr/README.md` | MODIFY | Index-Zeilen 0014, 0051, 0056, 0107, 0125 an Status angleichen (`test_adr_index_drift.py`) |
| `CLAUDE.md` | MODIFY | Z. 79 Reiter Wetter/Zustellung statt „Tabs Wertebereiche/Layout/Versand“; Z. 72 „Orte-Mail (Übersicht)“; Budget halten |
| `docs/reference/gates_und_ratschen.md` | MODIFY | Z. 191 dieselbe Korrektur |
| `docs/reference/api_contract.md` | MODIFY | `show_outlook` entfallen; Orte-`display_config`-Altfelder entfallen; ComparePreset-Felder entfallen; Alt-Route `/send` + Abschnitt 18 → Verweis Section 10.1; `top_ort_letzter_versand` = erster Ort, kein Ranking. **`test_api_contract_drift.py` u. a. beachten** |
| `docs/reference/metric_output_matrix.md` | MODIFY | §2.1 Premium-SMS endgültig (ADR-0131), Ausblick-Ort; §2.2 Orte-SMS/Telegram/ID-Module; §2.4 Tabelle statt Kaskade; „Soll, noch nicht gebaut“ → „Gebaut“ |
| `docs/reference/renderer_email_spec.md` | MODIFY | Validator-Beschreibung ohne Winner/Vergleichstabelle; Ausblick/Stundenverlauf aus `placements`; Quelle Roh/Einfach; „bis zum Bau“-Blöcke → „Gebaut“ |
| `docs/reference/navigation.md` | MODIFY | Tabelle statt „Listen je Kanal“; Übergangsreiter als Vergangenheit; Namen in diesen Absätzen |
| `docs/features/scope.md` | MODIFY | Orte 1..n, kein Ranking/Winner/Idealbereiche, Übersicht, Testversand statt Vorschau, Schalter-Ort |
| `docs/features/gewitter-gesamtkonzept.md` | MODIFY | §7.1 auf ADR-0106 („Alarm ab“ Nie/Orange/Rot), Verweis Z. 840 |
| `docs/reference/mail_validators.md` | MODIFY | Soll-Herkunft: Regel ADR-0127 Nr. 5/T6 + ehrlicher Altbestand (Verweis #3825); `channel_layouts.email` → `placements.rows[].formats.email` |
| `docs/reference/i18n_glossar.md` | MODIFY | „Orts-Briefing“-Zeile, „noch nicht gebaut“, SMS-Kopf (ADR-0125) |
| `docs/reference/telegram_format.md` | MODIFY | „Soll ab #3122“-Block → gebauter Stand; Stil-Feld Trip/Orte |
| `.claude/agents/external-validator.md` | MODIFY | `detector-thresholds` nur noch 4 Δ-Metriken, Rest Ampel |
| `tests/tdd/test_3818_doku_abgeloeste_regeln.py` | CREATE | `# doc-compliance-test`: ADR-Status (Datei + Index) und Abwesenheit der abgelösten Kernsätze je Doku |

Kein Eingriff: `decision_matrix.md` (kein Befund), `architecture.md` (nur interner Name, keine Regel).

### Scope / Risk

~19 Dateien, reiner Text (geschätzt +250/−300 Zeilen). Risiko **niedrig** (Doku), aber zahlreiche Doku-Wächter lesen diese Dateien (`test_api_contract_drift`, `test_i18n_doku_vollstaendig`, `test_i18n_glossar_und_vertrag`, `test_claude_md_budget`, `test_adr_index_drift`, `test_spec_supersedes_drift`, Doku-Tests mit Dateinamen aus Kontext-Abschnitt Dependencies) → nach jeder Datei die zugehörigen Tests gezielt laufen lassen. Deploy-Scope: docs-only.

### Technical Approach

1. RED: Doku-Wächter schreiben (ADR-Status + je Doku 1–3 abgelöste Kernsätze dürfen nicht mehr als gültig stehen); rot gegen heutigen Stand.
2. ADRs + README-Index.
3. Dokus der Reihe nach; Ersatzformulierungen aus den Abgleichen (Kontext Teil 2), jede mit Code-/ADR-Beleg; „Gebaut (#…)“ statt „Soll ab … bis zum Bau“; Namen „Orte“/„Übersicht“ nur in angefassten Absätzen.
4. Alle in „Dependencies“ genannten Doku-Tests gezielt grün.

### Dependencies

Nebenbefunde als eigene Issues angelegt: **#3825** (#3260 S6d, Ausnahmeliste der Katalog-Ratsche auf null inkl. Validator-Produktimporte, Sub-Issue von #3260) · **#3826** (Funktionsseite nennt entfallene „Vorschau“).

### Open Questions

Keine Produktfrage: Alle Ersatzinhalte folgen aus PO-entschiedenen ADRs (0095, 0106, 0107, 0124, 0125, 0127, 0131, 0134, 0136) und #3260 (E1–E5, T6). Statusänderung 0051/0107 ist in #3260 Schritt 6 PO-freigegeben.
