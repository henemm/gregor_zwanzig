---
entity_id: fix_3550_formen_en_kompakt
type: feature
created: 2026-12-01
updated: 2026-12-01
status: draft
version: "1.0"
workflow: fix-3550-formen-en-kompakt
tags: [tests, orte, formen, en, kompakt, "#3550"]
---

# Fünf-Formen-Prüfung Orte: Englisch, Kompakt und Stundenverlauf-Einfach (#3550)

## Approval

- [ ] Approved

## Purpose

Die Fünf-Formen-Prüfung (zahl/wort/symbol/ampelpunkt/kompass gegen `SOLL`) für Orte-Ausblick und Orte-Stundenverlauf läuft bisher nur bei Sprache `de` und Format HTML/Klartext. Diese Spec schaltet sie auch für `en` und die Kompakt-Mail ein und ergänzt einen Stundenverlauf-Einfach-Fall, damit die Einfach-Spalte von `SOLL[("orte","hourly",…)]` gegen eine echte Mail geprüft wird. Nur Testcode, keine Produktänderung (Nebenbefund aus #3260 E1, Adversary F004).

## Source

- **File:** `tests/tdd/test_einstellung_gleich_mail_orte.py`
- **Identifier:** `_pruefe_formen_orte`, `pruefe_stundenverlauf`, `pruefe_ausblick`

> Schicht: ausschließlich Testcode (`tests/tdd/`), keine Produktschicht berührt. Kein Trip/Compare-Pendant neu angelegt, keine Nutzerdaten bewegt (Mandantentrennung unberührt). Kanal-Bezug: E-Mail (HTML, Klartext, Kompakt); Telegram/SMS/Premium-SMS unverändert.

## Estimated Scope

- **LoC:** ca. 60-90
- **Files:** 3
- **Effort:** low

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `tests/tdd/test_feat_3260_tabelle_form_je_stelle.py` | MODIFY | `WORTE` um EN-Wortstufen (von Hand); `SOLL[("orte","outlook","ascii")]` gleich Trip-ASCII-Zeile; `orte_ausblick_html(html, lang="de")` erkennt Kopf `Tag`/`Day` |
| `tests/tdd/test_3097_stundenverlauf_darstellung.py` | MODIFY | `html_stunden(html, lang="de")` erkennt `Zeit`/`Time`; `klartext_stunden(plain, lang="de")` reicht `lang` an `_abschnitte` |
| `tests/tdd/test_einstellung_gleich_mail_orte.py` | MODIFY | Sprach-/Format-Guard in `_pruefe_formen_orte` entfernt; `lang` an alle Parser; Kompakt-Ausblick gegen Schlüssel `ascii`; neuer Test Stundenverlauf-Einfach |

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `docs/specs/modules/feat_3260_s1b_form_je_stelle.md` | spec | Nr. 1: Ausgabearten html/text/ascii, Einfach-Formen je Stelle (deckt die neue ascii-Zeile) |
| `tests/helpers/einstellung_gleich_mail_orte.py` | helper | `_abschnitte`, `klartext_ausblick`, `kompakt_ausblick` (haben bereits `lang`) |
| `tests/helpers/einstellung_gleich_mail_trip.py` | helper | `erwartete_form`, `pruefe_formen_genau` |
| `tests/fixtures/einstellung_gleich_mail/fallliste_orte.json` | fixture | Fälle Ausblick roh/einfach/gemischt, Stundenverlauf |
| ADR-0127 | adr | Nr. 5: Wortlisten handgeschrieben, kein Import aus Katalog/Renderer |
| `tests/tdd/test_thunder_origin_four_places.py`, `tests/tdd/test_3097_wirkorte_fixloop.py` | test | weitere Parser-Aufrufer, Default-Sprache `de` bleibt |

## Implementation Details

1. RED: neuer Stundenverlauf-Einfach-Test (DE/EN x HTML/Klartext), EN-Ausblick-Fall mit Einfach, Hand-Test `form_von("very strong") == "wort"`. Rot, weil Guard, `WORTE` und Parser-Köpfe fehlen.
2. GREEN: EN-Wortstufen in `WORTE` (von Hand: weak, moderate, strong, very strong, dry, light, heavy, unlikely, possible, likely, very likely, overcast, changeable, fair, sunny, clear, mostly clear, partly cloudy, mostly cloudy); SOLL-Zeile `("orte","outlook","ascii")`; Parser-Sprachparameter (Default `de`); Guard weg.
3. Kompakt-Stundenverlauf bleibt ohne Formprüfung, weil Kompakt keinen Stundenverlauf zeigt (#722).
4. Mutations-Gegenprobe: Einfach-Spalte von `SOLL[("orte","hourly",…)]` verfälschen muss den neuen Test rot machen; ein EN-Wort aus `WORTE` streichen muss rot machen.

Zeigt eine neue Prüfung eine echte Produktabweichung, wird sie als Befund-Issue erfasst, nicht gelockert.

## Expected Behavior

- **Input:** Echt gerenderte Orte-Mails (DE/EN, HTML/Klartext/Kompakt) mit Ausblick und Stundenverlauf.
- **Output:** Jede Stelle hat die laut `SOLL` erwartete Form; Abweichung lässt den Test rot werden.
- **Side effects:** keine; Default-Sprache `de` hält alle bestehenden Aufrufer unverändert.

## Acceptance Criteria

- **AC-1:** Given die handgeschriebene Liste englischer Einfach-Wortstufen (weak, moderate, strong, very strong, dry, light, heavy, unlikely, possible, likely, very likely, overcast, changeable, fair, sunny, clear, mostly clear, partly cloudy, mostly cloudy) / When `form_von` jede Stufe bewertet / Then wird jede als Form "wort" erkannt.
  - Test: Hand-Test über alle Stufen; ohne ein Wort aus `WORTE` schlägt genau dieser Fall fehl.

- **AC-2:** Given eine englische Orte-Mail (HTML und Klartext) mit Ausblick und Stundenverlauf auf Roh und Einfach / When die Formprüfung gegen `SOLL` läuft / Then erkennen die Parser die englischen Köpfe Day und Time, finden Zeilen und prüfen jede Stelle gegen `SOLL`.
  - Test: echte EN-Mail über den Versandweg; die Prüfung liefert nicht-leere Zeilen und besteht.

- **AC-3:** Given eine Kompakt-Mail mit Ausblick (Roh, Einfach, gemischt) / When die Formprüfung gegen die neue `SOLL`-Zeile `("orte","outlook","ascii")` (gleich der Trip-ASCII-Zeile) läuft / Then stimmen alle Stellen mit den Formen überein, und Kompakt-Stundenverlauf bleibt ohne Formprüfung, weil Kompakt keinen Stundenverlauf zeigt (#722).
  - Test: Kompakt-Ausblick-Fälle aus der Fallliste, DE und EN, gegen Schlüssel `ascii`.

- **AC-4:** Given ein Orte-Stundenverlauf mit Darstellung Einfach (DE und EN, HTML und Klartext) / When Wind, Böen, Niederschlag und Regenwahrscheinlichkeit geprüft werden / Then zeigt das HTML Ampelpunkte und der Klartext Worte, stimmend mit Hand-Erwartung und `SOLL`; verfälscht man die Einfach-Spalte von `SOLL[("orte","hourly",…)]`, wird dieser Test rot.
  - Test: neuer Test mit Hand-Erwartung plus SOLL-Prüfung; Mutations-Gegenprobe per String-Ersetzung mit externer Sicherung.

- **AC-5:** Given bestehende Aufrufer der Parser (Default-Sprache de) / When ihre Tests nach der Änderung laufen / Then bleiben sie unverändert grün.
  - Test: `tests/tdd/test_thunder_origin_four_places.py`, `tests/tdd/test_3097_wirkorte_fixloop.py` und die bestehenden #3260-Orte-Tests laufen grün.

## Scope

- **Drin:** Formprüfung Orte-Ausblick (HTML, Klartext, Kompakt) und Orte-Stundenverlauf (HTML, Klartext) in DE und EN; EN-Wortstufen in `WORTE`; `SOLL`-Zeile `("orte","outlook","ascii")`; Sprachparameter der drei Parser; neuer Stundenverlauf-Einfach-Test.
- **Nicht drin:** Produktcode, Telegram/SMS/Premium-SMS-Prüfungen, EN-Gewitterstufen, Fallliste-Umbau.

## Test Plan

- Kern-Schicht (deterministisch, ohne Netz): `tests/tdd/test_einstellung_gleich_mail_orte.py`, `tests/tdd/test_feat_3260_tabelle_form_je_stelle.py`, `tests/tdd/test_3097_stundenverlauf_darstellung.py`, `tests/tdd/test_thunder_origin_four_places.py`, `tests/tdd/test_3097_wirkorte_fixloop.py`.
- RED vor GREEN: neuer Stundenverlauf-Einfach-Test und EN-Wortstufen-Test schlagen vor der Änderung fehl.
- Mutations-Gegenprobe (AC-4, AC-1): `SOLL`-Einfach-Spalte Stundenverlauf verfälschen bzw. ein EN-Wort streichen → rot.
- Keine Live-E2E-Schicht nötig (nur Testcode, kein Versandpfad geändert).

## Definition of Done

- AC-1 bis AC-5 durch Tests belegt, alle genannten Testdateien grün.
- Mutations-Gegenprobe rot wie erwartet.
- CI (6 Checks) grün, PR gemergt; keine Produktänderung, daher kein Staging-/Prod-Deploy-Inhalt außer Testcode.

## Known Limitations

- EN-Gewitterstufen sind nicht im Katalog (Renderer-intern `kein/mittel/hoch`); die Orte-EN-Fälle enthalten kein Gewitter, daher bleibt Gewitter auf EN ungeprüft.
- EN "overcast" ist Sonnen- und Wolkenstufe zugleich; beides ist `wort`, unschädlich.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Reine Testlücke; folgt ADR-0127 (handgeschriebene Erwartung) und der Spec feat_3260_s1b, keine neue Entscheidung.

## Changelog

- 2026-12-01: Initial spec created (Issue #3550)
