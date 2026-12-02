# Context: fix-3550-formen-en-kompakt (Issue #3550)

## Request Summary

Nebenbefund aus #3260 Scheibe E1 (Adversary F004, LOW). Die Fünf-Formen-Prüfung
(`zahl|wort|symbol|ampelpunkt|kompass` gegen `SOLL`) für Orte-Ausblick und
Orte-Stundenverlauf läuft nur bei Sprache `de` und Format `html`/`klartext`
(`_pruefe_formen_orte`, Guard `if lang != "de" or fmt not in ("html","klartext"): return`).
Ziel: `form_von` kennt englische Wortstufen (von Hand, ADR-0127), Prüfung auch für
`en` und Kompakt; ein Stundenverlauf-Einfach-Fall, damit die Einfach-Spalte von
`SOLL[("orte","hourly",…)]` gegen eine echte Mail geprüft wird.

Nur Testcode, keine Produktänderung.

## Related Files

| Datei | Rolle |
|---|---|
| `tests/tdd/test_einstellung_gleich_mail_orte.py:184-206` | `_pruefe_formen_orte` mit dem DE-/Format-Guard; Aufrufer `pruefe_stundenverlauf` (:209), `pruefe_ausblick` (:230) |
| `tests/tdd/test_feat_3260_tabelle_form_je_stelle.py:48-101` | `WORTE` (nur DE + ASCII-Faltung), `form_von` |
| `tests/tdd/test_feat_3260_tabelle_form_je_stelle.py:136-152` | `SOLL`; Orte kennt `outlook` html/text/telegram, `hourly` html/text, **kein** `("orte","outlook","ascii")` (Trip hat es: :145) |
| `tests/tdd/test_feat_3260_tabelle_form_je_stelle.py:233` | `orte_ausblick_html` erkennt nur Kopf `Tag` (DE) → bei EN leer |
| `tests/tdd/test_3097_stundenverlauf_darstellung.py:54-84` | `html_stunden` erkennt nur Kopf `Zeit`; `klartext_stunden` ruft `_abschnitte(plain)` ohne Sprache |
| `tests/helpers/einstellung_gleich_mail_orte.py:623,695,750` | `_abschnitte`, `klartext_ausblick`, `kompakt_ausblick` haben bereits `lang` |
| `tests/helpers/einstellung_gleich_mail_trip.py:432-447` | `erwartete_form`, `pruefe_formen_genau` |
| `tests/fixtures/einstellung_gleich_mail/fallliste_orte.json` | Stundenverlauf-paarweise: nur `darstellung` roh/None → kein Einfach-Fall; Kompakt-Ausblick: roh/einfach/gemischt vorhanden |

## Gemessene Ist-Ausgabe (Probe, echter Versandweg)

- EN Klartext/Kompakt-Ausblick, Einfach: `very strong`, `strong`, `light`, `moderate`, `likely`;
  EN Stundenverlauf Klartext: `strong`, `dry`. Entspricht Katalog `api.skala.*` (en):
  weak/moderate/strong/very strong · dry/light/moderate/heavy · unlikely/possible/likely/very likely ·
  overcast/changeable/fair/sunny · clear/mostly clear/partly cloudy/mostly cloudy/overcast.
- EN HTML: Ausblick-Kopf `Day`, Stunden-Kopf `Time` (Parser finden nichts).
- Kompakt DE: ASCII-Faltung `maessig`; Kompakt zeigt nie einen Stundenverlauf (#722) → Kompakt betrifft nur den Ausblick.

## Existing Patterns

- Spec `feat_3260_s1b_form_je_stelle.md` Nr. 1: Ausgabearten `html|text|ascii` (ascii = Kompakt-Mail);
  Wind/Böen/Niederschlag/Regen-W. Einfach `wort` in text/ascii; Bewölkung Einfach `wort` in ascii.
  → `("orte","outlook","ascii")` ist spec-gedeckt, gleich der Trip-ASCII-Zeile.
- Wortlisten handgeschrieben (ADR-0127 Nr. 5), kein Import aus Katalog/Renderer.

## Dependencies / Dependents

`form_von`/`WORTE` werden von vielen #3260-Tests (Trip und Orte) genutzt; Erweitern der Wortmenge
ist additiv. `html_stunden`/`klartext_stunden` werden in `test_3097_*` und `test_feat_3260_*` ohne
Sprache aufgerufen → Sprachparameter mit Default `de`.

## Risks

- EN „overcast“ ist zugleich Sonnen- und Wolkenstufe: beides `wort`, unschädlich.
- Gewitter-Wortstufen EN: nicht im Katalog gefunden (Renderer-intern `kein/mittel/hoch`);
  Orte-Prüffälle für EN enthalten kein Gewitter → außerhalb des Umfangs, als Restgrenze vermerken.
- Neue Prüfungen könnten echte Produktabweichungen aufdecken (dann Befund, kein Lockern).

## Analysis

**Type:** Feature (Testlücke schließen, nur Testcode).

### Affected Files (Change Type)

| Datei | Change | Was |
|---|---|---|
| `tests/tdd/test_feat_3260_tabelle_form_je_stelle.py` | MODIFY | `WORTE` um EN-Wortstufen (von Hand); `SOLL[("orte","outlook","ascii")]` (Spec s1b Nr. 1, gleich Trip-ASCII-Zeile); `orte_ausblick_html(html, lang="de")` erkennt Kopf `Tag`/`Day` |
| `tests/tdd/test_3097_stundenverlauf_darstellung.py` | MODIFY | `html_stunden(html, lang="de")` erkennt `Zeit`/`Time`; `klartext_stunden(plain, lang="de")` reicht `lang` an `_abschnitte` |
| `tests/tdd/test_einstellung_gleich_mail_orte.py` | MODIFY | Guard in `_pruefe_formen_orte` entfernt; `lang` an alle Parser; Kompakt-Ausblick über `kompakt_ausblick` gegen Schlüssel `ascii`; Kompakt-Stundenverlauf bleibt ohne Formprüfung (kein Stundenverlauf in Kompakt, #722); neuer Test Stundenverlauf-Einfach (DE+EN, HTML+Klartext) mit Hand-Erwartung |

Alle Sprachparameter mit Default `de` → übrige Aufrufer (`test_thunder_origin_four_places.py`,
`test_3097_wirkorte_fixloop.py`) unverändert. Spaltenkopf-Texte („Tag/Day“, „Zeit/Time“) aus dem
Katalog über `katalogtext("mail.ausblick.spalte_tag", lang)` (Hilfsfunktion liest die Katalogdatei,
schon in `html_ausblick` so genutzt) bzw. von Hand.

### Scope / Risk

3 Dateien, ca. 60–90 LoC. Risiko niedrig (nur Tests). Möglicher Nebeneffekt: neue Prüfung deckt echte
Abweichung in EN/Kompakt auf → dann Befund-Issue, nicht lockern.

### Technical Approach

1. RED: neuer Test „Stundenverlauf Einfach“ (DE/EN × HTML/Klartext) erwartet Hand-Formen
   (HTML Ampelpunkt, Text Wort für Wind/Böen/Niederschlag/Regen-W.) und prüft `pruefe_stundenverlauf`
   inkl. Formprüfung; EN-Test `test_orte_koepfe_in_nutzersprache_en` mit Einfach-Ausblick; Hand-Test
   `form_von("very strong") == "wort"` usw. Rot, weil Guard/WORTE/Parser fehlen.
2. GREEN: WORTE, SOLL-ascii-Zeile, Parser-Sprache, Guard weg.
3. Mutationen: Einfach-Spalte von `SOLL[("orte","hourly",…)]` verfälschen → muss rot werden; EN-Wort
   aus WORTE streichen → rot.

### Dependencies

`WORTE` additiv; `SOLL` neue Zeile ohne bestehende Nutzer; Parser-Defaults erhalten.

### Open Questions

Keine Produktfrage. Restgrenze: EN-Gewitterstufen nicht im Katalog, Orte-EN-Fälle ohne Gewitter.
