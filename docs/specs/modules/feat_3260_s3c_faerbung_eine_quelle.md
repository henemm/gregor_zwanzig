---
entity_id: feat_3260_s3c_faerbung_eine_quelle
type: feature
created: 2026-12-04
updated: 2026-12-04
status: approved
supersedes: [feat_2799_s7_ampel_weitere (Bestandsausnahmen wind_chill, uv_index, fresh_snow), feat_2799_s7a1_ampel_ableitung (AC-5 ungefärbt), feat_2799_s7a2_ampel_aktivierung (Ausnahmen von der Färbung)]
version: "1.0"
workflow: feat-3260-s3c-faerbung-eine-quelle
tags: [ampel, faerbung, trip-mail, orte, telegram, issue-3260]
---

# Färbung aus einer Quelle: gefühlte Temperatur, UV, Neuschnee (Issue #3260, Schritt 3, Scheibe C)

## Approval

- [x] Approved

PO-Freigabe 2026-11-21, Issue #3260 (Festlegung T4, AC-3.4, Ausnahme T7 für Sonnenstunden stündlich, Pflicht-Nachtrag P1 bis P3). Auftrag autark, keine erneute Freigabe-Frage. Die ACs sind aus AC-3.4 verfeinert.

## Purpose

Gefühlte Temperatur, UV und Neuschnee haben Ampel-Grenzen, werden aber in Teilen der Ausgabe bewusst ungefärbt gelassen (Bestandsausnahmen). Diese Scheibe hebt die Ausnahmen auf: Jede Zelle einer Größe mit Ampel-Grenzen erscheint in der Abo-Ampelfarbe. Ob eine Stelle färbt, entscheidet allein `faerbt_an(stelle, metrik)`; es gibt keine zweite Liste je Renderer.

## Source

- **File:** `src/app/ampel.py`
- **Identifier:** `AMPEL_BESTANDSAUSNAHMEN`, `faerbt_an`
- **Weitere Stellen:** `src/output/renderers/email/compare_html.py` (`_hour_zeilen`, `_HOUR_SEV_OVERRIDES`, `CV2_ZEILEN`, `build_cv2_metrics`), `src/output/renderers/email/html.py` (`_stundentabelle_metrik`, Docstring), Validatoren `.claude/hooks/briefing_mail_validator.py` und `.claude/hooks/_soll_aus_konfiguration.py`

Schicht: Python-Core (`src/app/`, `src/output/`). Kein Frontend, keine Go-API, kein Go-Proxy.

## Ziel

- Trip-Mail (Stundentabelle und Nachttabelle), Orte-Übersicht und Orte-Stundenverlauf färben gefühlte Temperatur (`wind_chill`), UV (`uv_index`) und Neuschnee (`fresh_snow`) in der Ampelfarbe der Abo-Ampel des Nutzers.
- Die Orte-Telegram-Markierungen folgen automatisch, weil Telegram dieselben Zeilen liest (`build_cv2_metrics`).
- Einzige Ausnahme bleibt `sunshine` (Sonnenstunden) in der Stundentabelle, weil dort stündlich DNI-Werte stehen (T7).

## Ist / Soll

| Stelle | Ist | Soll |
|---|---|---|
| Trip-Stundentabelle (`html.py`, Zweig B über `_stundentabelle_metrik`) | `AMPEL_BESTANDSAUSNAHMEN["stundentabelle"]` = {wind_chill, uv_index, fresh_snow, sunshine}; die drei sind ungefärbt | Ausnahme nur {sunshine}; wind_chill, uv_index, fresh_snow gefärbt |
| Nachttabelle (nutzt dieselbe `_render_html_table`) | wie Stundentabelle | folgt automatisch |
| Orte-Übersicht (`CV2_ZEILEN`) | `orte_uebersicht` = {wind_chill, fresh_snow} ohne Farbe; uv_max schon gefärbt | Ausnahme leer; Zeilen gefühlte Temperatur min/max und Neuschnee gefärbt |
| Orte-Stundenverlauf (`_hour_zeilen`) | eigene Entscheidung über `hat_ampel` plus `_HOUR_SEV_OVERRIDES` mit `"wind_chill": None` (zweite Quelle); keine Stelle in `AMPEL_BESTANDSAUSNAHMEN` | Entscheidung über `faerbt_an("orte_stunden", …)`; neue Stelle `orte_stunden` mit leerer Ausnahme; `"wind_chill": None` entfällt |
| Orte-Telegram | gefühlte Temperatur und Neuschnee ohne Markierung | Markierung wie in der Orte-Übersicht |
| Nur-Text-Mail, SMS, Premium-SMS | ungefärbt bzw. kein Farbkonzept | unverändert |

Kanäle: Briefing-Mail (Trip und Orte) und Orte-Telegram ändern sich; SMS und Premium-SMS bleiben inhaltlich unverändert (Zeichen- und Token-Format kennt keine Farbe, Parität im Inhalt bleibt, ADR-0095).

## Estimated Scope

- **LoC:** Produkt ca. 25, Tests ca. 150 plus Golden-JSON, Doku ca. 40 (Grenze 250 eingehalten)
- **Files:** 5 Produktdateien (ampel.py, compare_html.py, html.py nur Docstring, zwei Validatoren), dazu Ratschen-Scan, Tests, Goldens, Doku
- **Effort:** medium

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/app/ampel.py` | MODIFY | `AMPEL_BESTANDSAUSNAHMEN`: stundentabelle auf {sunshine}, orte_uebersicht auf leer, neue Stelle `orte_stunden` leer |
| `src/output/renderers/email/compare_html.py` | MODIFY | `_hour_zeilen` fragt `faerbt_an("orte_stunden", …)`; `"wind_chill": None` in `_HOUR_SEV_OVERRIDES`, toter None-Zweig und Kommentar zu „ungetönt AC-4“ entfallen; Import `hat_ampel` entfällt, falls unbenutzt |
| `src/output/renderers/email/html.py` | MODIFY | nur Docstring von `_stundentabelle_metrik` („Roh-Modus-Rückfall“ ist irreführend, gilt in Roh und Einfach) |
| `.claude/hooks/briefing_mail_validator.py` | MODIFY | `_AMPEL_SPALTEN` um wind_chill, uv_index, fresh_snow erweitert (Drift-Ratsche verlangt Gleichheit mit `faerbt_an`) |
| `.claude/hooks/_soll_aus_konfiguration.py` | MODIFY | `_ORTE_AMPEL` um wind_chill und fresh_snow erweitert; Validator prüft die neuen Zellen |
| `tests/helpers/metrik_listen_scan.py` | MODIFY | `_BESTAND`-Eintrag für `orte_uebersicht` streichen (leeres frozenset würde LookupError liefern); Ausnahmeliste schrumpft, wächst nicht |
| `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` | MODIFY | Soll nachziehen, soweit `_HOUR_SEV_OVERRIDES` als ID_SAMMLUNG zählt |
| `tests/tdd/test_3260_s3c_faerbung_eine_quelle.py` | CREATE | RED-Tests mit echtem Renderer |
| `tests/tdd/test_2799_s7a1_ampel_ableitung.py`, `tests/tdd/test_2799_s7a2_ampel_aktivierung.py`, `tests/tdd/test_profil_ampel_durchreichen.py` | MODIFY | Altes Soll (ungefärbt) umschreiben auf gefärbt; `test_2799_s7a3a_schneehoehe.py` und `test_2799_s7a3b_nacht.py` folgen automatisch, nur prüfen |
| `tests/fixtures/golden_3237/trip_*.json` | MODIFY | neu aufnehmen mit `GZ_GOLDEN_3237_AUFNEHMEN=1` (UV 5.0 wird gelb), Diff prüfen |
| Doku: ADR-0106, drei Specs, `docs/reference/api_contract.md` | MODIFY | siehe „Überholte Specs/ADR“ |

Nicht in dieser Scheibe: Frontend, Go, Katalog, Schwellen der Ampel.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `src/app/ampel.py` (`AMPEL_LESER`, `AMPEL_BESTANDSAUSNAHMEN`, `faerbt_an`, `resolve_ampel`) | Modul | Quelle der Färbe-Entscheidung und Abo-Ampel des Nutzers |
| `src/output/metric_format.py` (`severity_for`) | Modul | Bewertung Wert plus Ampel zu Stufe |
| `src/output/renderers/email/html.py`, `compare_html.py` | Module | Trip-Mail und Orte-Mail |
| `src/services/comparison.py` (Orte-Telegram über `build_cv2_metrics`) | Modul | Telegram-Markierungen folgen der Orte-Übersicht |
| ADR-0106 (Profil-Ampel, Nr. 3), ADR-0127 (Ein Katalog, eine Verarbeitung), ADR-0095 (Kanal-Parität) | ADR | keine zweite Liste; Farbe ist Sache der Ampel |
| S3a, S3b-1, S3b2 (`feat_3260_s3b2_pille_abo_ampel`) | Specs | Vorgänger-Scheiben von Schritt 3 |

## Implementation Details

Variante a (Analyse): neue Stelle `orte_stunden`. Variante b (Orte-Stundenverlauf teilt `stundentabelle`) koppelt Trip und Orte falsch; Variante c (Stellen-Schlüssel löschen) lässt `faerbt_an` mit KeyError scheitern.

1. `ampel.py`: `AMPEL_BESTANDSAUSNAHMEN` = stundentabelle {sunshine}, orte_uebersicht leer, orte_stunden leer. `faerbt_an` bleibt unverändert (hat_ampel minus Ausnahme). `AMPEL_RELATIV` (freezing_level, snowfall_limit) bleibt außen vor.
2. `compare_html._hour_zeilen`: Färbe-Entscheidung über `faerbt_an("orte_stunden", mid)` statt `hat_ampel`; `_HOUR_SEV_OVERRIDES` ohne `wind_chill`.
3. `compare_html` Orte-Übersicht: Zeilen `snow_new_cm`, `wind_chill_min`, `wind_chill_max` erhalten ihre Farbe, sobald `faerbt_an("orte_uebersicht", …)` wahr wird; `build_cv2_metrics` speist Telegram daraus (gewollte Nebenwirkung, Parität).
4. `html.py`: Logik unverändert; Zweig B färbt über `faerbt_an("stundentabelle", …)` und `severity_for`; nur Docstring korrigiert.
5. Validatoren: Soll-Konstanten nachziehen, damit der Validator die neuen Zellen prüft und die Drift-Ratsche (Gleichheit mit `faerbt_an`) hält.
6. Ratsche: Ausnahmeliste schrumpft (Eintrag orte_uebersicht gestrichen), wächst nicht; kein neuer Fund in compare_html.
7. Goldens neu aufnehmen, Diff prüfen: erwartet nur UV (und ggf. gefühlte Temperatur, Neuschnee) mit neuer Farbklasse.
8. Alle Funktionen höchstens 50 Zeilen; Mandantentrennung: Ampel kommt aus dem Trip bzw. Abo des jeweiligen Nutzers (`user_id` aus dem Kontext, nie `default`).

## Expected Behavior

- **Input:** Trip oder Orts-Vergleich eines Nutzers mit Abo-Ampel (Vorlage oder eigene Schwellen), Wetterwerte unterhalb bzw. oberhalb der gelben Grenze.
- **Output:** HTML-Zellen für gefühlte Temperatur, UV und Neuschnee tragen die Ampelfarbe der Stufe in Trip-Stundentabelle, Nachttabelle, Orte-Übersicht und Orte-Stundenverlauf; Orte-Telegram markiert gleich. Sonnenstunden stündlich bleiben ungefärbt.
- **Side effects:** Bestandsnutzer sehen plötzlich gefärbte Zellen (gewollt, E1/T4). Golden-Dateien ändern sich. Kein Schema-, Daten- oder Speicherformat betroffen.

## Test Plan

### Automated Tests (TDD RED)

Neue Datei `tests/tdd/test_3260_s3c_faerbung_eine_quelle.py` mit echtem Renderer und echten Trips bzw. Orts-Vergleichen, ohne Mock-Theater; Soll-Farben als Literale. Rot nachgewiesen vor der Änderung.

- [ ] GIVEN Trip, gefühlte Temperatur unter gelber Grenze der Vorlage WHEN HTML-Mail erzeugt THEN Zelle in Stundentabelle und Nachttabelle in Ampelfarbe.
- [ ] GIVEN Trip, UV 5 und Neuschnee über gelber Grenze WHEN HTML-Mail erzeugt THEN beide Zellen gefärbt (Stunden- und Nachttabelle).
- [ ] GIVEN zwei Nutzer mit verschiedenen Vorlagen bzw. Abo-Override und gleichen Werten WHEN je Nutzer die Trip-Mail erzeugt wird THEN verschiedene Stufen, keine Vermischung.
- [ ] GIVEN Sonnenstunden stündlich in der Stundentabelle WHEN HTML-Mail erzeugt THEN Zelle ungefärbt.
- [ ] GIVEN Nur-Text-Mail derselben Wetterlage WHEN erzeugt THEN Inhalt unverändert.
- [ ] GIVEN Orts-Vergleich mit gefühlter Temperatur min/max und Neuschnee in Warnbereich WHEN Orte-Übersicht gerendert THEN die drei Zeilen gefärbt; zwei Abos mit verschiedener Vorlage ergeben verschiedene Stufen.
- [ ] GIVEN Orte-Stundenverlauf mit gefühlter Temperatur im Warnbereich WHEN gerendert THEN Zelle gefärbt; UV und Neuschnee weiterhin gefärbt.
- [ ] GIVEN Orte-Telegram desselben Vergleichs WHEN erzeugt THEN Markierung an gefühlter Temperatur.
- [ ] GIVEN Struktur WHEN `faerbt_an("orte_stunden", "wind_chill")`, `faerbt_an("orte_uebersicht", "wind_chill")`, `faerbt_an("stundentabelle", "uv_index")` und `faerbt_an("stundentabelle", "sunshine")` abgefragt THEN wahr, wahr, wahr, falsch.
- [ ] GIVEN Ratsche „Ein Katalog, eine Verarbeitung“ und Metrik-Listen-Scan WHEN sie laufen THEN Ausnahmeliste kleiner (orte_uebersicht gestrichen), kein neuer Fund; Drift-Ratsche der Validator-Soll-Listen grün.
- [ ] Umgeschriebene Altfälle in s7a1, s7a2, profil_ampel_durchreichen, neu aufgenommene Goldens, Modus-Matrix-Test und Mail-Validator frisch grün (Renderer-Gate).

Adversary-Gegenprobe (P3): Eine zweite Liste oder ein Schwellenvergleich in compare_html muss den Scan rot machen; Verfälschung von `faerbt_an` oder der neuen Stelle muss mindestens einen Test brechen.

Staging: `/e2e-verify` mit echter zugestellter Mail über die Validatoren; ein bestimmtes Wetter lässt sich dort nicht erzwingen, die Färbe-Beweise laufen im Kern mit echtem Renderer.

## Acceptance Criteria

- **AC-1:** Given ein Trip, dessen gefühlte Temperatur unterhalb der gelben Grenze der Vorlage liegt / When die HTML-Mail erzeugt wird / Then ist die Zelle der gefühlten Temperatur in der Stundentabelle in der Ampelfarbe gefärbt.
  - Test: echter Renderer, echter Trip; Zellfarbe als Literal.

- **AC-2:** Given ein Trip mit Nachtwerten für gefühlte Temperatur, UV und Neuschnee jenseits der gelben Grenze / When die HTML-Mail erzeugt wird / Then sind diese Zellen auch in der Nachttabelle in der Ampelfarbe gefärbt.
  - Test: echter Renderer, Nachttabelle des Briefings; drei Zellen geprüft.

- **AC-3:** Given ein Trip mit UV 5 und Neuschnee über der gelben Grenze / When die HTML-Mail erzeugt wird / Then sind UV- und Neuschnee-Zelle der Stundentabelle in der Ampelfarbe gefärbt, gleichermaßen wie die gefühlte Temperatur.
  - Test: echter Renderer; UV und Neuschnee je eigene Zelle, Soll gelb.

- **AC-4:** Given ein Orts-Vergleich mit gefühlter Temperatur (Minimum und Maximum) und Neuschnee im Warnbereich / When die Orte-Übersicht gerendert wird / Then sind die drei Zeilen in der Ampelfarbe gefärbt, UV-Maximum weiterhin.
  - Test: echter Compare-Renderer; Zeilen `wind_chill_min`, `wind_chill_max`, `snow_new_cm` geprüft.

- **AC-5:** Given ein Orts-Vergleich mit gefühlter Temperatur, UV und Neuschnee im Warnbereich / When der Orte-Stundenverlauf gerendert wird / Then sind alle drei Größen in der Ampelfarbe gefärbt, auch die gefühlte Temperatur, die bisher ungefärbt blieb.
  - Test: echter Compare-Renderer, Stundenverlauf; `wind_chill` ungefärbt ist der RED-Fall.

- **AC-6:** Given ein Orts-Vergleich im Warnbereich für gefühlte Temperatur / When die Orte-Telegram-Nachricht erzeugt wird / Then trägt die Zeile dieselbe Markierung wie die Orte-Übersicht.
  - Test: echter Telegram-Pfad über `build_cv2_metrics`; Markierung als Literal.

- **AC-7:** Given zwei Nutzer mit verschiedenen Ampel-Vorlagen bzw. Abo-Override und identischen Wetterwerten / When für jeden die Trip-Mail und der Orts-Vergleich erzeugt werden / Then zeigt jeder die Stufe seiner eigenen Ampel und keine Stufe des anderen.
  - Test: zwei Nutzer mit `user_id` aus dem Kontext, nie `default`; unterschiedliche Stufen belegt, Trip-Mail und Orte.

- **AC-8:** Given Sonnenstunden in der stündlichen Stundentabelle / When die HTML-Mail erzeugt wird / Then bleibt die Zelle ungefärbt (T7), und die Nur-Text-Mail bleibt inhaltlich unverändert.
  - Test: echter Renderer; Zelle sunshine ohne Farbklasse, Textmail gleich Soll-Literal.

- **AC-9:** Given die Färbe-Entscheidung der Stellen Trip-Stundentabelle, Nachttabelle, Orte-Übersicht und Orte-Stundenverlauf / When geprüft wird, welche Größen färben / Then fällt sie überall über `faerbt_an` mit Stelle (neu `orte_stunden`), und die einzige Ausnahme ist sunshine in der Stundentabelle.
  - Test: `faerbt_an` je Stelle und Metrik als Tabelle; Scan findet keine zweite Liste in compare_html.

- **AC-10:** Given die Ratsche „Ein Katalog, eine Verarbeitung“ samt Metrik-Listen-Scan / When sie nach der Änderung läuft / Then ist die Ausnahmeliste kleiner (Eintrag orte_uebersicht gestrichen) und es entsteht kein neuer Fund.
  - Test: Ratschen-Tests grün mit geschrumpfter Liste; Gegenprobe mit künstlicher zweiter Liste rot.

- **AC-11:** Given die Briefing-Validatoren / When sie gegen eine echt zugestellte Staging-Mail laufen / Then erwarten sie die gefärbten Zellen (`_AMPEL_SPALTEN`, `_ORTE_AMPEL` nachgezogen) und bestehen mit Exit 0.
  - Test: Drift-Ratsche (Gleichheit mit `faerbt_an`) grün; Validator-Lauf in `/e2e-verify`.

## Überholte Specs/ADR

- `docs/specs/modules/feat_2799_s7_ampel_weitere.md` (Z. 133, 136): Bestandsausnahmen für wind_chill, uv_index, fresh_snow als überholt markieren.
- `docs/specs/modules/feat_2799_s7a1_ampel_ableitung.md` (Z. 39, 62, 66): AC-5 „ungefärbt“ überholt.
- `docs/specs/modules/feat_2799_s7a2_ampel_aktivierung.md` (Z. 29, 55, 128): Ausnahmen überholt.
- `docs/reference/api_contract.md` (Z. 2517): Aussage zu ungefärbten Zellen angleichen.
- ADR-0106: Nachtrag „Bestandsausnahmen für wind_chill, uv_index, fresh_snow aufgehoben“; Nr. 3 gilt ausnahmslos, außer sunshine stündlich.

## Nicht betroffen

- Frontend: kennt keine Liste gefärbter Metriken, nichts zu ändern.
- SMS und Premium-SMS: kein Farbkonzept, Token unverändert.
- Sonnenstunden stündlich: bleiben ungefärbt (T7).
- `zeilen_stufe` (Risikopunkt) und Etappen-Pille aus S3b2; Ampel-Schwellen und Katalog; Daten-Schema.

## Risiken

- Bestandsnutzer sehen gefärbte Zellen, wo vorher keine waren (gewollt, E1/T4).
- Orte-Telegram-Markierungen ändern sich mit (Parität, gewollt).
- Golden-Dateien ändern sich; Diff muss ausschließlich die erwarteten Farbklassen zeigen.
- Mail-Renderer-Gate: Modus-Matrix-Test und Validator müssen vor dem Commit frisch grün sein.
- Leeres frozenset in `_BESTAND` des Scans kann einen LookupError auslösen; Eintrag deshalb streichen statt leeren.

## Definition of Done

- Neue und umgeschriebene Tests rot vor, grün nach der Änderung; Kern-Schicht komplett grün; Modus-Matrix und Mail-Validatoren frisch grün (Renderer-Gate, Trip- und Orte-Renderer betroffen).
- Ratsche „Ein Katalog, eine Verarbeitung“ und Metrik-Listen-Scan grün, Ausnahmeliste kleiner als vorher (Eintrag `orte_uebersicht` gestrichen), keine neue Ausnahme.
- Adversary mit Mutations-Gegenprobe (Wirkort: `faerbt_an` und `_hour_zeilen`; P3-Gegenprobe: zweite Liste bzw. fester Schwellenvergleich in `compare_html.py` macht den Scan rot).
- Goldens `golden_3237` neu aufgenommen, Diff geprüft (nur Färbung der drei Größen geändert).
- Doku: ADR-0106-Nachtrag, `api_contract.md`, überholte Specs markiert; Issue #3260 Schritt 3 Teilpunkt „Färbung aus einer Quelle“ vermerkt, Kästchen in #3256 abgehakt.
- Deploy: Staging, `/e2e-verify` mit echt zugestellter Trip- und Orts-Mail DE/EN (Validatoren Exit 0), Prod-Deploy, Selftest Exit 0.

## Known Limitations

- Telegram- und Mail-Farben sind Darstellung; ein bestimmtes Wetter lässt sich auf Staging nicht erzwingen, daher laufen die Färbe-Nachweise im Kern mit echtem Renderer.
- Relative Größen (`freezing_level`, `snowfall_limit`) bleiben außerhalb dieser Scheibe.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue; Nachtrag zu ADR-0106; setzt ADR-0127 um
- **Rationale:** Eine Quelle (`faerbt_an` mit Stelle) verhindert zweite Metrik-Listen je Renderer (P1/P2); die Ausnahmeliste der Ratsche schrumpft.

## Changelog

- 2026-12-04: Initial spec created (Scheibe S3c: Färbung aus einer Quelle; PO-Freigabe 2026-11-21)
