# Context: fix-3576-legende-risiko (#3576)

## Request Summary
Deutsche HTML-Mails zeigen über der Farblegende das englische Präfix „Risk“ (Ortsvergleich) bzw. „RISK“ (Trip-Briefing). Ziel: DE „Risiko“/„RISIKO“, EN byte-gleich. Abgespalten aus #3074 (`docs/context/fix-3074-mail-fuss-de.md`), Teil von Epic #3047, ADR-0104.

## Related Files
| Datei | Stelle | Rolle |
|---|---|---|
| `src/output/renderers/email/compare_html.py` | 1739 | Literal `Risk` im Legenden-Präfix (CSS `text-transform:uppercase`) |
| `src/output/renderers/email/html.py` | 1541 | Literal `RISK` im Legenden-Präfix (Trip-HTML, AC-11 #911) |
| `src/i18n/messages/{de,en}/mail.json` | 93 | `mail.tabelle.risiko` = „Risiko“/„Risk“ existiert, bereits für Tabellenkopf (html.py:577) genutzt |
| `.claude/hooks/briefing_mail_validator.py` | 740 | kennt bereits „Risk“ und „Risiko“ (Tabellenkopf) — keine Änderung |
| `tests/tdd/test_issue_911_mail_details.py` | 751–780 | AC-11 sucht `"RISK"` im HTML; bei DE-Render anpassen |

## Existing Patterns
- Stufenwörter der Legende kommen schon aus dem Katalog (`mail.legende.risk_*`, #2666).
- Tabellenkopf nutzt `t("mail.tabelle.risiko", lang)` (#3047 AC-17).
- Plan: compare_html → `t("mail.tabelle.risiko", lang)` (EN „Risk“ byte-gleich); html.py → `t("mail.tabelle.risiko", lang).upper()` (EN „RISK“ byte-gleich, DE „RISIKO“).

## Dependencies / Dependents
- Golden-Dateien unter `tests/golden/` mit Freigabe-Manifest `FREIGABE.json` (#1996): DE-Goldens in `email/*.txt` (ohne `.en`), `trip_briefing_aufbau/*`, `compare_briefing_aufbau/*`, `vergleichs_mail/*.de.html`, `amtliche_warnungen/*.de.html` ändern sich → Freigabe-Art **fachlich** (nutzersichtbarer Text) → PO-Vorschauseite vorher/nachher + Ja, dann `freigabe.py --art fachlich --beleg '#3576'`.
- Weitere Referenz-HTML unter `tests/fixtures/` (21 Dateien: einstellung_gleich_mail, golden_3277, renderer_nachzug_3156, s7a1_ampel, issue_974, befehl_antwortzeit) — ohne Manifest; die zugehörigen Tests zeigen, ob sie byte-vergleichen.
- Renderer-Commit-Gate: Mail-Inhalts-Commit braucht frisch grünen Modus-Matrix-Test und Validator (`docs/reference/gates_und_ratschen.md`).

## Existing Specs
- `docs/specs/modules/email_redesign_613.md` / #911 (AC-11 Legende), `docs/reference/i18n_konventionen.md`.

## Risks
- Übersehene Byte-Vergleiche in `tests/fixtures/` → rote Tests; im TDD-Lauf vollständig erfassen.
- EN darf sich nicht ändern (ADR-0104) → EN-Goldens müssen unverändert grün bleiben.
- „RISIKO“ ist breiter als „RISK“ — Layout unkritisch (Inline-Span, Zeilenumbruch erlaubt).

## Analysis

**Type:** Bug (englisches Nutzerwort in deutscher Ausgabe, ADR-0104). Ursache belegt: zwei feste Literale, `compare_html.py:1739` (`Risk`) und `html.py:1541` (`RISK`), statt Katalogwert.

**Affected Files:**
| Datei | Change |
|---|---|
| `src/output/renderers/email/compare_html.py` | MODIFY: `Risk` → `{t("mail.tabelle.risiko", lang)}` |
| `src/output/renderers/email/html.py` | MODIFY: `RISK` → `{t("mail.tabelle.risiko", lang).upper()}` |
| `tests/tdd/test_issue_3576_legende_risiko.py` | CREATE: DE zeigt „RISIKO“/„Risiko“ im Legenden-Präfix, EN „RISK“/„Risk“ (beide Mail-Arten) |
| `tests/tdd/test_issue_911_mail_details.py` | ggf. MODIFY: AC-11 sprachabhängig, falls mit DE gerendert |
| DE-Goldens `tests/golden/**` + `FREIGABE.json` | MODIFY: Regenerierung, Freigabe fachlich (`#3576`) |
| byte-vergleichende Fixtures `tests/fixtures/**` | MODIFY nur soweit Tests rot werden |

**Scope/Risk:** 2 Quellzeilen, Rest Test-/Golden-Nachzug (Daten, keine Logik). Risiko niedrig: kein Datenmodell, keine Kanal-Logik; SMS/Telegram/Premium-SMS unberührt (nur HTML-Mail). Kein Klartext-Teil betroffen (Klartext-Legende hat kein Präfix → per Golden-Diff verifizieren).

**Technical Approach:** Katalogwert wiederverwenden (kein neuer Schlüssel; i18n-Paritätstests bleiben grün). `.upper()` in html.py, damit EN byte-gleich „RISK“ bleibt; compare_html behält Groß-/Kleinschreibung „Risk“ (CSS macht Großbuchstaben) → EN byte-gleich.

**Dependencies:** Renderer-Commit-Gate (Modus-Matrix-Test + Validator frisch grün); Golden-Freigabe fachlich → PO-Vorschauseite vorher/nachher.

**Open Questions:** keine Produktfrage — Wortwahl „Risiko“ folgt dem bereits freigegebenen Tabellenkopf.
