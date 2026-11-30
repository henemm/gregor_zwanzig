---
entity_id: fix_3515_gewitter_roh_ampelpunkt
type: bugfix
created: 2026-11-30
updated: 2026-11-30
status: approved
version: "1.0"
issue: 3515
workflow: fix-3515-gewitter-roh-ampel
tags: [email, gewitter, ampelpunkt, metrik-katalog, adr-0127]
---

# Gewitter in der HTML-Mail bei Roh als Ampelpunkt (#3515)

> **Überholt:** Der Kommentar in `fmt_val` (`src/output/renderers/email/helpers.py`, "Gewitter Roh = Wort", #1491) und der Katalog-Eintrag `FormPaar("wort", "ampelpunkt")` für Gewitter/E-Mail/HTML. Das Template kennt kein `supersedes`-Feld; die Ablösung steht deshalb hier im Kopf.

## Approval

- [x] Approved: PO-Freigabe 2026-11-21, Issue #3260 (T1: Gewitter Ampelpunkt nur in HTML, in jedem Text das Stufenwort, in beiden Formen gleich) und freigegebene Tabelle `feat_3122_was_steht_wo` Teil A Nr. 4 (PO-Freigabe 2026-11-17).

## Purpose

Gewitter zeigt in der HTML-Mail bei der Einstellung Roh heute das Stufenwort ("mittel · CAPE, Blitzdichte · Hagel: ja"). Laut freigegebener Tabelle gilt in jeder HTML-Ausgabe der E-Mail der Ampelpunkt, in jedem Text das Stufenwort, in Roh und Einfach gleich. Dieser Bugfix stellt den Renderer auf diese Vorgabe, die Form kommt aus dem Metrik-Katalog (ADR-0127).

## Source

- **File:** `src/app/metric_catalog.py`, `src/output/renderers/email/helpers.py`, `src/output/renderers/email/compare_html.py`
- **Identifier:** `STELLEN_FORMEN["thunder"]["email"]["html"]`, `fmt_val` (Zweig `key == "thunder"`), Orte-Übersicht in `compare_html.py` (`einfach_fn`-Auswahl)

Ursache (am Code bestätigt, main 43431e244):

1. Katalog `metric_catalog.py` ca. Zeile 1230-1234: `FormPaar("wort", "ampelpunkt")`, Roh = Wort. Falsche Katalog-Angabe.
2. `helpers.py` ca. Zeile 810-848: `if mode == "raw" or not html:` wählt die Form selbst (Verstoß ADR-0127 P2).
3. `compare_html.py` ca. Zeile 1009-1012: `einfach_fn` nur, wenn `metric_formats[key]` gesetzt ist (Einfach); sonst `_fmt_thunder`-Wort.

Schicht: Python-Core (`src/app/`, `src/output/`). Kein Frontend, keine Go-API.

Querschnitt:

- **Trip/Ortsvergleich:** beide Pendants werden über dieselbe Katalog-Form bedient, keine neue Komponente.
- **Mandantentrennung:** Die Ampel-Vorlage ist nutzerbezogen; AC-8 prüft mit zwei Nutzern.
- **Kanäle:** Betroffen ist nur die HTML-Mail. E-Mail-Text, Kompakt-Mail, Telegram, SMS und Premium-SMS behalten das Stufenwort bzw. ihr Kanalformat unverändert.

## Scope

**Im Umfang:** Gewitter-Zelle der HTML-Mail an der Stelle E-Mail bei Roh: Trip-Etappen-Stundentabelle, Nachttabelle, Orts-Vergleichstabelle (Zeile „Gewitter“); Katalog-Eintrag Gewitter/E-Mail/HTML; Wegfall der zwei Validator-Ausnahmen.

**Nicht im Umfang:** Nur-Text-, Kompakt-Mail, Telegram, SMS, Orte-Stundenverlauf, 3-Tages-Ausblick (bleiben Stufenwort); Zelltönung; Kurz-Zusammenfassung.

## Definition of Done

- AC-1 bis AC-8 durch Kern-Tests mit dem echten Renderer belegt, vorher rot.
- `RENDERER_AUSNAHMEN` leer, Höchststand 0; Ratsche unverändert oder kleiner.
- Adversary VERIFIED inkl. Mutations-Gegenprobe; alle 6 CI-Checks grün; PR mit Label `wartet-staging-abnahme` (Staging-Abnahme und Livegang durch Mac-Sitzung).

## Estimated Scope

- **LoC:** Produkt <= 60 (zuzüglich Testanpassungen)
- **Files:** ca. 5 Produkt-/Prüfdateien plus Bestandstests
- **Effort:** low bis medium (Mail-Renderer Trip und Orte, Verhalten nur für Roh-HTML-Gewitter)

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/app/metric_catalog.py` | MODIFY | `STELLEN_FORMEN["thunder"]["email"]["html"]` auf `FormPaar("ampelpunkt", "ampelpunkt")` |
| `src/output/renderers/email/helpers.py` | MODIFY | `fmt_val` Gewitter-Zweig: Form über `metric_catalog.form("thunder", "email", "html"/"text", mode)` statt `mode == "raw" or not html`; Hagel-Doppelring über `_ampel_dot_css(band, hail=...)`; Zelltönung unverändert |
| `src/output/renderers/email/compare_html.py` | MODIFY | Übersicht: `einfach_fn` auch dann, wenn der Katalog für die Metrik bei Roh in der HTML-Mail einen Ampelpunkt verlangt (Frage an den Katalog, keine Metrik-ID-Verzweigung) |
| `.claude/hooks/_soll_aus_konfiguration.py` | MODIFY | `RENDERER_AUSNAHMEN` leer |
| `tests/tdd/test_feat_3260_tabelle_form_je_stelle.py` | MODIFY | SOLL für Trip/Orte E-Mail HTML von `("wort","ampelpunkt")` auf `("ampelpunkt","ampelpunkt")` |
| `tests/tdd/test_validator_genau_eine_form.py` | MODIFY | `HOECHSTSTAND_AUSNAHMEN = 0`; `test_ac10_soll_bleibt_bei_ausnahme_unveraendert` umschreiben (Soll bleibt Ampelpunkt, keine Ausnahme) |
| Bestandstests mit Roh-HTML-Gewitterwort | MODIFY | siehe Testplan |

Unverändert bleiben: `_fmt_thunder` (Klartext, Stundenverlauf), `plain.py`, Telegram, `metric_format.py`.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `metric_catalog.form()` / `FormPaar.fuer` | Funktion | Einzige Formquelle (ADR-0127 P1/P2) |
| `_thunder_band`, `_ampel_dot_css` (helpers.py) | Funktion | Stufe und Ampelpunkt inkl. Hagel-Doppelring |
| `_friendly_overview_html` (compare_html.py) | Funktion | kann den Gewitterpunkt bereits über `fmt_val` |
| `.claude/hooks/_soll_aus_konfiguration.py` | Prüfcode | Soll der Mail-Validatoren, Ausnahmeliste |
| `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` | Ratsche | darf nicht wachsen |
| Renderer-Commit-Gate | Gate | Modus-Matrix-Test und Validator müssen frisch grün sein |

## Implementation Details

Katalog korrigieren, beide Renderer fragen die Form beim Katalog ab. Der Gewitter-Zweig in `fmt_val` liest die Form aus dem Katalog (HTML: Ampelpunkt in beiden Modi, Text: Wort) und rendert den Punkt über den bestehenden `_ampel_dot_css` mit Hagel-Doppelring. Die Orte-Übersicht nutzt `_friendly_overview_html` auch bei Roh, wenn der Katalog dort einen Ampelpunkt verlangt. Netto sinkt die Formwahl im Renderer; die Ratsche darf nur sinken. Vor dem PR auf origin/main rebasen (parallele Katalog-Arbeit #2799: nur ein Eintrag in `STELLEN_FORMEN["thunder"]` wird angefasst).

## Expected Behavior

- **Input:** Trip- oder Orts-Vergleich-Briefing mit Metrik Gewitter, Darstellung Roh oder Einfach.
- **Output:** In der HTML-Mail steht in jeder Gewitter-Zelle mit Wert ein Ampelpunkt in der Farbe der Abo-Ampel des Nutzers (Hagel als Doppelring), kein Stufenwort. In jedem Text bleibt das Stufenwort.
- **Side effects:** keine; Zelltönung unverändert.

## Test Plan

### Automated Tests (TDD RED)

- [ ] GIVEN Trip mit Gewitter auf Roh WHEN HTML-Mail gerendert wird THEN Etappen-Stundentabelle und Nachttabelle (Thdr) zeigen Ampelpunkt, kein Wort (rot vor Fix).
- [ ] GIVEN Orts-Vergleich mit Gewitter auf Roh WHEN HTML-Mail gerendert wird THEN Zeile "Gewitter" zeigt je Ort den Punkt.
- [ ] GIVEN Roh und Einfach WHEN HTML-Gewitterzelle gerendert wird THEN identische Zelle.
- [ ] GIVEN Text-/Kompakt-Mail, Telegram, Orte-Stundenverlauf, 3-Tages-Ausblick THEN Stufenwort inkl. Zusätze wie bisher.
- [ ] GIVEN Katalog THEN `form("thunder","email","html", mode)` ist in beiden Modi `ampelpunkt`; Ratsche wächst nicht.
- [ ] GIVEN Validator THEN `RENDERER_AUSNAHMEN` leer, ein Wort in der HTML-Gewitterzelle ist ein Fehler.
- [ ] GIVEN zwei Nutzer mit verschiedenen Ampel-Vorlagen THEN je eigener Punktfarbton, keine Datenvermischung.

Umzuschreibende Bestandstests: `test_feat_3260_tabelle_form_je_stelle.py` (Zeilen ca. 134, 145), `test_validator_genau_eine_form.py` (Höchststand ca. Zeile 106, AC-10-Test ca. Zeile 739). Zu prüfen und bei Roh-HTML-Gewitterwort anzupassen: `test_thunder_output_invariance_new_signals.py`, `test_briefing_html_sprache.py`, `test_einstellung_gleich_mail_orte.py`, `test_compare_vertretungshinweis_renderer.py`, `test_thunder_origin_trip_hour_table.py`, `test_thunder_origin_compare.py`, `test_hail_compare_fmt_thunder_and_hour_table.py`, `test_compare_mail_metric_format_from_register.py`, `test_vergleichs_mail_zweisprachig.py`, `test_2784_skalenwoerter_lang.py`, `test_friendly_format_email_and_alerts.py`.

## Acceptance Criteria

- **AC-1:** Given ein Trip mit Metrik Gewitter auf Roh / When die Trip-Mail als HTML gerendert wird / Then zeigt jede Gewitter-Zelle mit Wert in der Etappen-Stundentabelle einen Ampelpunkt in der Farbe der Abo-Ampel und kein Stufenwort, Hagel erscheint als Doppelring.
  - Test: Echte HTML-Mail eines Roh-Trips mit Gewitter und Hagel; Zellen enthalten Punkt (Doppelring bei Hagel), kein Wort wie "mittel".

- **AC-2:** Given ein Trip mit Gewitter auf Roh und Nachttabelle / When die HTML-Mail gerendert wird / Then zeigt die Spalte Thdr der Nachttabelle ebenfalls den Ampelpunkt statt des Stufenworts.
  - Test: Nachttabelle der HTML-Mail prüfen; Thdr-Zellen mit Wert enthalten Punkt, kein Wort.

- **AC-3:** Given ein Orts-Vergleich mit Gewitter auf Roh / When die HTML-Mail gerendert wird / Then zeigt die Zeile "Gewitter" der Vergleichstabelle je Ort den Ampelpunkt.
  - Test: Vergleichs-Mail mit zwei Orten; Gewitterzeile enthält je Ort einen Punkt, kein Wort.

- **AC-4:** Given Gewitter auf Roh oder Einfach / When Nur-Text-Mail, Kompakt-Mail, Telegram, Orte-Stundenverlauf oder 3-Tages-Ausblick erzeugt werden / Then zeigen sie weiter das Stufenwort inklusive Signal- und Hagel-Zusatz, wo heute vorhanden, in Roh und Einfach gleich.
  - Test: Text-Ausgaben beider Modi vergleichen; Wort und Zusätze unverändert und modusgleich.

- **AC-5:** Given dieselben Gewitterdaten / When die HTML-Mail einmal mit Roh und einmal mit Einfach gerendert wird / Then erzeugen beide für Gewitter dieselbe Zelle.
  - Test: Gewitterzelle beider Modi byte-gleich.

- **AC-6:** Given der Metrik-Katalog / When die Form für Gewitter, E-Mail, HTML in Roh und Einfach abgefragt wird / Then ist sie in beiden Modi Ampelpunkt, die Renderer wählen die Form nicht selbst, und die Ratsche (Ausnahmeliste) wächst nicht.
  - Test: Katalog-Abfrage in beiden Modi; Ratschen-Test bleibt grün, Renderer ohne eigene Modus-Verzweigung für Gewitter.

- **AC-7:** Given die Mail-Validatoren / When sie eine Mail mit Gewitterzelle prüfen / Then führen sie keine Renderer-Ausnahme mehr für Gewitter (RENDERER_AUSNAHMEN leer, Höchststand 0) und melden ein Wort in der HTML-Gewitterzelle als Fehler.
  - Test: Validator gegen Mail mit Wort in HTML-Gewitterzelle schlägt fehl; gegen korrekte Mail grün.

- **AC-8:** Given Nutzer A mit Gewitter auf Roh und Nutzer B mit Gewitter auf Einfach, jeweils mit verschiedener Ampel-Vorlage / When beide HTML-Mails erzeugt werden / Then zeigt jede den Punkt in der Farbe der jeweils eigenen Ampel und keiner sieht Daten des anderen.
  - Test: Zwei Nutzer, zwei Vorlagen; Punktfarben unterscheiden sich passend, keine Vermischung.

## Known Limitations

- Der Signal-Zusatz "CAPE, Blitzdichte" und der Hagel-Text entfallen in der Roh-HTML-Zelle (Folge der freigegebenen Tabelle, Einfach zeigt ihn heute schon nicht). Hagel bleibt als Doppelring am Punkt; der Klartext behält Signal-Zusatz und Hagel-Wort.
- `metric_format.py` `darstellung()` rendert den Ampelpunkt ohne Hagel-Ring; der Hagel-Ring entsteht nur über `_ampel_dot_css` in `fmt_val`.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** ADR-0127 (bestehend, keine neue Entscheidung)
- **Rationale:** Der Fix stellt die Konformität mit ADR-0127 P1/P2 (Form aus dem Katalog, eine Quelle) wieder her; es wird keine Entscheidung geändert.

## Changelog

- 2026-11-30: Initial spec created (Issue #3515), freigegeben durch bestehende PO-Freigabe
