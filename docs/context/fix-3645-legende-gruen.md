# Context: fix-3645-legende-gruen (Issue #3645)

## Request Summary

1. Orts-Mail-Legende (Risiko-Legende im HTML) zeigt einen grünen Punkt „unkritisch“; Issue-Annahme: keine Zelle wird grün → ersetzen durch „ohne Farbe = unbedenklich“ (DE/EN über Katalog); Trip-Legende auf denselben Stand prüfen.
2. Ratsche: jede Metrik mit Grenzwerten in irgendeiner Ampel-Vorlage ist in `AMPEL_LESER` oder als begründete Ausnahme benannt (Nullgrad-/Schneefallgrenze befristet bis #2799).

PO-Entscheidung 2026-12-01 (im Issue): Grün bleibt in Trip- und Orts-Mail ohne Zell-Hintergrund. Nicht erneut vorlegen.

## Related Files

| Datei | Relevanz |
|---|---|
| `src/output/renderers/email/compare_html.py:1714` `_render_legend` | Orts-Mail-Legende: 4 Punkte grün/gelb/orange/rot aus `mail.legende.risk_*` |
| `src/output/renderers/email/html.py:1520-1545` `_RISK_LEGEND_ITEMS` | Trip-Legende, gleiche 4 Punkte |
| `src/output/renderers/email/html.py:288` `_ampel_cell_bg` | Grün/None → kein Zell-Hintergrund |
| `compare_html._sev_cell_style` | dito für Orts-Mail |
| `src/output/metric_format.py:318` `_ampel_dot_css`, `src/output/renderers/email/helpers.py:666-920` | **Ampel-PUNKTE** (Ring-Optik), Grün = `#15803d` — werden gerendert für Gewitter-Spalte (`thunder_ampel_band`: NONE→green) und für Wind/Böen/Regen/Regenwahrsch. im Punkte-Modus (`fmt_val` → `_ampel_dot_severity`) |
| `src/i18n/messages/{de,en}/mail.json:34-37` | `mail.legende.risk_gruen` „unkritisch“/„no concern“ etc. |
| `src/app/ampel.py:291` `AMPEL_LESER`, `:316` `AMPEL_BESTANDSAUSNAHMEN`, `:327` `faerbt_an` | Färbende Metriken |
| `src/app/ampel_templates.py` `_ZEILEN`, `AMPEL_TEMPLATES` | Vorlagen mit Grenzwerten |
| `tests/tdd/test_2799_s7a1_ampel_ableitung.py:581` | bestehende Ratsche (nur gegen `AMPEL_LESER`) |
| `tests/unit/test_compare_text_html_bausteine.py:319`, `tests/test_vergleichs_mail_zweisprachig.py:383` | prüfen `risk_gruen` in der Orts-Mail-Legende → müssen mitziehen |
| Goldens `tests/golden/vergleichs_mail/*.html`, `amtliche_warnungen/vergleich_*.html`, `compare_briefing_aufbau/*` | Legende enthalten → Golden-Nachzug mit fachlicher Freigabe |

## Existing Patterns

- #3576 (fix_3576_legende_risiko): Legenden-Präfix lokalisiert, beide Renderer gleichzeitig, Golden-Nachzug als eigener Commit, `freigabe.py --art fachlich`.
- Trip/Ortsvergleich-Teilung: beide Legenden-Pendants gleichartig ändern.

## Befund Ist-Stand (gemessen)

Metriken mit Grenzwerten in mindestens einer Vorlage, aber weder in `AMPEL_LESER` noch `AMPEL_ABGELEITET`:
`freezing_level`, `snowfall_limit`, **`temperature_night`** (letztere nennt das Issue nicht).

Grüne Farbe in gerenderten Mails (Goldens):
- Trip-EN-Golden: `#15803d` 18× (Ampel-Punkte, z. B. Spalte „Wind“), `#dcf2e1` 4× („ok“-Pillen, helpers.py:1500).
- Orts-Mail-DE-Golden: `#15803d` 2× (Ampel-Punkte in Stundenzellen), Legende `#2f8a3e` 1×.
→ **Die Prämisse „keine Zelle wird grün“ stimmt nur für Zell-HINTERGRÜNDE.** Grüne PUNKTE gibt es in beiden Mails (Gewitter „kein Gewitter“, Punkte-Modus). Ein ersatzloses Entfernen des grünen Legendenpunkts ließe diese Punkte unerklärt.

## Dependencies / Dependents

- Katalog-Paritätstests DE/EN (`i18n`), Mail-Validatoren (`email_spec_validator.py`, `briefing_mail_validator.py`) — prüfen, ob sie `risk_gruen`/grünen Legendenpunkt erwarten.
- Renderer-Commit-Gate: Modus-Matrix-Test + Validator frisch grün.
- #2799 (offen): Nullgrad-/Schneefallgrenze relativ zur Höhe.

## Risks

- Legende muss beides erklären: ungetönte Zelle = unbedenklich UND grüner Punkt = unbedenklich (Empfehlung für Analyse: Legende „ohne Farbe / grün = unbedenklich“ statt ersatzlos streichen).
- `temperature_night` als dritte Lücke: Ausnahme braucht eigene Begründung (Nacht-Tiefstwert wird evtl. über `temperature` gefärbt) — in Analyse klären.
- Golden-Nachzug in mehreren Verzeichnissen (Daten, nicht LoC), fachliche Freigabe nötig.

## Analysis

**Type:** Feature/Änderung (kein Defekt; Legenden-Text + Testlücke). Score 2, Kontext+Analyse kombiniert.

### Entscheidungen (Tech Lead)

1. **Legende: grüner Punkt bleibt, Beschriftung erklärt „ohne Farbe“ mit.** Grüne Ampel-PUNKTE werden in beiden Mails tatsächlich gerendert (Gewitter-Spalte „kein Gewitter“, Punkte-Modus Wind/Böen/Regen/Regenwahrsch.; Goldens: Trip 18×, Orts-Mail 2× `#15803d`). Ersatzloses Streichen ließe sie unerklärt. Daher nur der Katalogwert `mail.legende.risk_gruen`: DE „unkritisch / ohne Farbe“, EN „no concern / uncoloured“. Wirkt automatisch in Trip- UND Orts-Legende (beide lesen denselben Schlüssel) → Trip-Legende auf demselben Stand, kein Renderer-Code geändert, Trip/Ortsvergleich-Teilung gewahrt. PO-Entscheidung „Grün ohne Zell-Hintergrund“ unberührt.
2. **Ratsche Vorlagen ⇒ Leser:** neuer Test: Menge der Metriken mit mindestens einem Grenzwert (lower/upper ≠ None) in irgendeiner Vorlage aus `AMPEL_TEMPLATES` ⊆ `AMPEL_LESER ∪ AMPEL_ABGELEITET ∪ AUSNAHMEN`. `AUSNAHMEN` = benanntes Dict im Test, Metrik → Begründung mit Issue-Verweis:
   - `freezing_level`, `snowfall_limit` → #2799 (Ampel relativ zur Etappen-/Ortshöhe, offen)
   - `temperature_night` → #3650 (Nebenbefund, neu angelegt)
   Gegenrichtung: jede Ausnahme hat wirklich Grenzwerte und ist wirklich NICHT in `AMPEL_LESER` (sonst Ausnahme veraltet → rot, zwingt Aufräumen).
   Zusätzlich die Wirkstelle: für jede Leser-Metrik gilt `faerbt_an` in `stundentabelle` oder `orte_uebersicht` (Bestand-Ratsche deckt je Stelle bereits ab; neue Ratsche schließt nur die Lücke Vorlage→Leser).

### Affected Files

| Datei | Change |
|---|---|
| `src/i18n/messages/de/mail.json` | MODIFY Wert `mail.legende.risk_gruen` |
| `src/i18n/messages/en/mail.json` | MODIFY Wert `mail.legende.risk_gruen` |
| `tests/tdd/test_3645_legende_vorlagen_ratsche.py` | CREATE: Legenden-Test (Trip+Orts, DE+EN, echt gerendert) + Ratsche |
| Goldens mit Legende (`tests/golden/email/*`, `trip_briefing_aufbau/*`, `compare_briefing_aufbau/*`, `vergleichs_mail/*`, `amtliche_warnungen/vergleich_*`) | Daten-Nachzug, eigener Commit, `freigabe.py --art fachlich --beleg '#3645'` |

Bestehende Tests `test_compare_text_html_bausteine.py:319` und `test_vergleichs_mail_zweisprachig.py:383` lesen den Wert über `t()` → bleiben grün ohne Änderung.

### Scope / Risk

~2 LoC Quelle (Katalog), ~80 LoC Test, Golden-Daten. Risiko niedrig-mittel: nur sichtbarer Legendentext in HTML-Mails; Klartext-, SMS-, Telegram-, Premium-SMS-Kanäle ohne Legende → unverändert (prüfen: `risk_gruen` nur in html.py/compare_html.py verwendet — bestätigt). Renderer-Commit-Gate + Mail-Validatoren (prüfen keinen Legendentext — grep bestätigt) + Staging-Abnahme.

### Open Questions

Keine PO-Frage: Formulierung ist Formatdetail (PO delegiert Formatfragen); Grün-ohne-Hintergrund bereits PO-entschieden.
