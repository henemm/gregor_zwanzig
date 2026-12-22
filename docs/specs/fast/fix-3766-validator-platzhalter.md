---
entity_id: fix-3766-validator-platzhalter
type: bugfix
created: 2026-12-04
status: implemented
workflow: fix-3766-validator-platzhalter
---

# Mini-Spec: fix-3766-validator-platzhalter

Issue #3766 (Nachlauf zu #2799 S7b2d2, zwei LOW-Nebenbefunde aus dem Adversary-Dialog).

## Was ändert sich
- **F001:** `bezug_aus_zelle` in `.claude/hooks/_soll_aus_konfiguration.py` holt die Katalogvorlagen
  `geteilt.bezug.ueber_ortshoehe` / `unter_ortshoehe` künftig mit `t(key, lang, rel="{rel}", abs="{abs}")`.
  Die Platzhalter bleiben dadurch als Text erhalten (Zerlegung an `{rel}`/`{abs}` unverändert), der Katalog
  meldet aber keine fehlenden Parameter mehr (bisher je Lauf Warnzeilen „i18n placeholder: … {rel}/{abs}“).
- **F002:** Der Test `test_kanal_paritaet_html_stufe_gleich_klartext_sms` in
  `tests/tdd/test_2799_s7b2d2_orte_html.py` heißt künftig `test_kanal_paritaet_html_stufe_gleich_klartext`,
  weil er nur HTML gegen den Helfer und den Klartext prüft. Die SMS-/Premium-Seite prüft bereits der
  daneben stehende Test `test_kanal_paritaet_sms_wert_und_stufe_gleich_bezug_zelle`. Der Verweis in
  `docs/specs/modules/feat_2799_s7b2d2_orte_html.md` wird mit umbenannt.
- Neuer Inline-Test: Aufruf von `bezug_aus_zelle` (DE und EN, Treffer und Nicht-Treffer) erzeugt keine
  `i18n placeholder`-Warnung und liefert dieselben Werte wie bisher.

## Was darf sich nicht ändern
- Das Prüfergebnis des Validators: dieselben Zellen werden erkannt, dieselben (relativ, absolut)-Werte geliefert.
- Kein Produktionscode, keine Nutzertexte, kein Katalogeintrag.

## Acceptance Criteria
**AC-1:** Given eine frische Katalog-Meldeliste, When `bezug_aus_zelle("+250 m über Ortshöhe (2050 m)", "de")` sowie die englische Entsprechung und eine fremde Zelle geprüft werden, Then entsteht keine Log-Warnung „i18n placeholder“ mehr.
**AC-2:** Given dieselben Zellen wie vor der Änderung, When `bezug_aus_zelle` sie auswertet, Then liefert es unverändert `(250, 2050)` bzw. `(-50, 1750)` für Unter-Ortshöhe und `None` für eine fremde Zelle, in DE und EN.
**AC-3:** Given die Testdatei zu S7b2d2, When man die Kanal-Paritäts-Tests liest, Then trägt der HTML-Test keinen Namen mehr, der SMS-Prüfung verspricht, und alle Tests der Datei sind grün.

## Manuelle Test-Schritte
1. `uv run pytest tests/tdd/test_3766_validator_platzhalter.py tests/tdd/test_2799_s7b2d2_orte_html.py -q` → grün.
2. Gegenprobe: Ohne die Parameter (alte Form) wird der neue Test rot.

## Inline-Test (wird während Implementierung geschrieben)
- [x] `tests/tdd/test_3766_validator_platzhalter.py`
