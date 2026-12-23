---
entity_id: feat_2799_s7b2f2a_absolut_mail
type: feature
created: 2026-12-21
updated: 2026-12-22
supersedes: [feat_2799_s7b2b_tripmail (Pillentext relativ), feat_2799_s7b2e_ausblick (Ausblick-Zelle relativ), feat_2799_s7_ampel_weitere (E2 Anzeigewert)]
superseded_by: [feat-3926-schalter-grenzen (Uhrzeit der Mail-Kachel)]
status: implemented
version: "1.0"
issue: 3923
epic: 2791
parent_issue: 2799
workflow: feat-2799-s7b2f2-schalter
adr: [ADR-0106, ADR-0095, ADR-0104]
tags: [ampel, trip-mail, ausblick, nullgradgrenze, schneefallgrenze, absolut, bezugshoehe, i18n, epic-2791]
---

# Einstellungen neu S7, Teil-PR S7b2f2a: Trip-Mail und Ausblick zeigen Grenzen absolut, hinter dem Schalter (#3923)

## Approval

- [ ] Approved

> Dieser Teil ist technisch: Der Schalter `AMPEL_LESER` bleibt AUS, die Live-Ausgabe ist byte-gleich. Er setzt den PO-Entscheid vom 21.12.2026 (#2799 issuecomment-7905083106) um, der die relative Anzeige aus E2 der Gesamt-Spec `feat_2799_s7_ampel_weitere.md` ablöst. Die Gesamt-Spec ist freigegeben; die Nachträge stehen unten und dort.

> **Nachtrag 2026-12-22 (#3926):** Der hier „S7b2f2d“ genannte Schritt ist umgesetzt (`docs/specs/fast/feat-3926-schalter-grenzen.md`): Beide Grenzen stehen in `AMPEL_LESER`, die Validatoren prüfen die absolute Form, `fmt_bezug_*` ist entfernt. Alle Aussagen unten mit „bis S7b2f2d“ oder „Schalter AUS“ beschreiben den Stand davor.

## Purpose

Nullgrad- und Schneefallgrenze werden in der Trip-Mail (Pille) und im Ausblick (Zelle) immer absolut in m über Meer angezeigt, ohne Abstand im Text. Die Färbung bleibt intern relativ zur Bezugshöhe (höchste Stelle der Etappe). Ohne Bezugshöhe steht derselbe absolute Wert ungefärbt, ohne Hinweistext und ohne Stern. Das ersetzt die relative Langform aus S7b2b und S7b2e, bevor der Schalter in S7b2f2d umgelegt wird.

Grundlage: `docs/context/feat-2799-s7b2f2-schalter.md` (Abschnitt „Analysis“, Schritt 1 von 4), Gesamt-Spec, `feat_2799_s7b2b_tripmail.md`, `feat_2799_s7b2e_ausblick.md`, ADR-0106 Punkt 6 (Färbung relativ, unverändert), ADR-0095, ADR-0104.

## Source

- **File:** `src/output/renderers/email/helpers.py`
- **Identifier:** `_pille_bezug` (Umbau auf absolute Spanne), `_pill_for_metric` (Zweige `freezing_level`, `snowfall_limit`)
- **Weitere Dateien:** `src/output/renderers/email/outlook.py` (relativer Override-Block entfällt), `src/i18n/messages/de/mail.json`, `src/i18n/messages/en/mail.json`

> **Schicht-Hinweis:** Python-Core (`src/output/renderers/`, `src/i18n/`). Kein Frontend, keine Go-API, keine Hook-Validatoren (die folgen in S7b2f2d).
>
> **Trip/Ortsvergleich-Teilung (#1170):** Es entsteht kein neues Pendant. Die Pillen-Funktion ist Trip-eigen; `outlook.py` ist geteilt (`context="route"|"vergleich"`) und verliert nur Code. Orte folgen in S7b2f2c.
>
> **Mandantentrennung:** Kein Endpunkt, keine Nutzerdaten bewegt; der Bezug kommt aus den Etappen des jeweiligen Trips.
>
> **Kanäle:** Betrifft E-Mail (HTML, Klartext, Kompakt: Pille und Ausblick). Telegram und SMS folgen in S7b2f2b (#3924), Orte in S7b2f2c (#3925); bis zum Schalter bleibt alles byte-gleich (ADR-0095, Parität stellt die Reihe her).
>
> **i18n:** Texte nur über den Katalog (ADR-0104); Kürzel nie übersetzt.

## Estimated Scope

- **LoC:** ca. +45/−65 App-Code (netto negativ), Tests ca. 250
- **Files:** 4 App-Dateien (Limit 4 bis 5 eingehalten), 2 Testdateien umgeschrieben, 1 Doku-Datei (Gesamt-Spec) plus 2 Vermerke in Teil-Specs
- **Effort:** low bis medium

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `feat_2799_s7_ampel_weitere.md` | Gesamt-Spec | E2 (abgelöst), AC-1, AC-9 bis AC-12, AC-23 |
| `feat_2799_s7b2b_tripmail.md`, `feat_2799_s7b2e_ausblick.md` | Teil-Specs | bisherige relative Anzeige, hier abgelöst |
| `src/app/ampel.py` (`AMPEL_LESER`, `faerbt_an`, `AMPEL_RELATIV`, `NULL_KEIN_WERT`, `ampel_schaerfe`, `schlimmster_index`, `ampel_mit_bezug`) | Modul | Schalter (bleibt AUS), Marker `bezug_m`, Schärfe |
| `src/output/renderers/email/helpers.py` (`_pille_ampelton`, `_fmt_thousands`, `local_hour`, `_PILL_NEUTRAL_TONE`, `fmt_bezug_wert`, `fmt_bezug_hinweis`) | Modul | Pillenbau; `fmt_bezug_*` bleiben bestehen (Telegram `narrow.py`, `compare_html.py` nutzen sie bis #3924/#3925) |
| `src/output/metric_format.py` (`messwerte`) | Modul | Werte je Metrik, Regel `NULL_KEIN_WERT` (Werte <= 0 sind kein Wert) |
| `src/output/renderers/email/outlook.py` (`outlook_zellen`, `_metric_column_bg`) | Modul | absolute Ausblick-Zelle, Farbe aus Rohwert |
| `src/i18n/messages/{de,en}/mail.json` | Katalog | Pillen-Schlüssel |
| `tests/tdd/test_2799_s7b2b_tripmail.py`, `tests/tdd/test_2799_s7b2e_ausblick.py` | Tests | auf absolut umgeschrieben |
| `tests/tdd/test_2799_s7b2a_vorbau.py`, `tests/tdd/test_renderer_katalog_schwellen.py`, `tests/test_chip_ampel_farben.py`, `tests/golden/email/*` | Tests | Byte-Gleichheit und Katalog-Verweise prüfen (Treffer auf entfernte Schlüssel anpassen) |

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/output/renderers/email/helpers.py` | MODIFY | `_pille_bezug` bildet die absolute Spanne über eine gemeinsame Hilfsfunktion, die auch der bestehende FZ-Pfad nutzt; Ton aus `_pille_ampelton` bei vorhandenem `bezug_m`, sonst `_PILL_NEUTRAL_TONE`, kein Hinweis |
| `src/output/renderers/email/outlook.py` | MODIFY | relativen Override-Block (Z. ~887 bis 901) ersatzlos entfernen; ungenutzte Importe entfernen |
| `src/i18n/messages/de/mail.json` | MODIFY | vier `_bezug`/`_hinweis`-Schlüssel entfernen, `mail.pille.schneefallgrenze` ergänzen |
| `src/i18n/messages/en/mail.json` | MODIFY | dasselbe, EN |
| `tests/tdd/test_2799_s7b2b_tripmail.py` | MODIFY | Pillen-Tests auf absolut (AC-2 bis AC-5, AC-7 der Teil-Spec s7b2b) |
| `tests/tdd/test_2799_s7b2e_ausblick.py` | MODIFY | Ausblick-Tests auf absolut |
| `docs/specs/modules/feat_2799_s7_ampel_weitere.md` | MODIFY | Spec-Nachtrag E2 abgelöst (siehe unten) |
| `docs/specs/modules/feat_2799_s7b2b_tripmail.md`, `feat_2799_s7b2e_ausblick.md` | MODIFY | Vermerk „Anzeige abgelöst 21.12.2026 durch feat_2799_s7b2f2a“ |

### Out of Scope

- Telegram-Fuß und SMS-Token (S7b2f2b, #3924), Orte (S7b2f2c, #3925).
- Umlegen von `AMPEL_LESER`, `_PILL_CATALOG_ORDER`, Validatoren, Goldens, Entfernen von `fmt_bezug_*` (S7b2f2d, #3926).
- Alarmseite (S7c1/#2867).

## Implementation Details

1. **Gemeinsame Hilfsfunktion** in `helpers.py`: bildet aus Wertepaaren (Wert, Zeitstempel) den Text „Präfix min–max m · Max HH:00“ (Tausenderpunkt über `_fmt_thousands`, Einzelwert, wenn min gleich max; Stunde des Höchstwerts). Der heutige absolute FZ-Zweig (`mail.pille.nullgradlinie`, „0°-Linie 2.310–2.550 m · Max 15:00“) ruft sie auf, damit kein Doppelcode entsteht; seine Ausgabe bleibt byte-gleich.
2. **`_pille_bezug`:** Werte über `messwerte(metric_id, all_dps)` (Regel `NULL_KEIN_WERT`: Werte <= 0 zählen nicht; keine Werte ergibt `None`). Text über die Hilfsfunktion und den Katalogschlüssel der Metrik. Ton: `_pille_ampelton(metric_id, werte, ampel=ampel)` (schärfster Wert) wenn `"bezug_m" in ampel`, sonst `_PILL_NEUTRAL_TONE`. Kein Hinweistext, kein Stern, kein Bezug im Text.
3. **Schneefallgrenze-Pille (entsteht erst mit Schalter):** gleiche Bauart, neuer Schlüssel `mail.pille.schneefallgrenze` (DE „Schneefallgrenze {wert} m · Max {zeit}“, EN „Snow line {wert} m · Max {zeit}“, Bezeichnung wie im bestehenden Katalog `vergleich.zeile.snowfall_limit`). Tech-Lead-Entscheid: eine Bauart für beide Grenzen. Die Pille entsteht nur, wenn `faerbt_an("pille", "snowfall_limit")` wahr ist (bis S7b2f2d nie).
4. **`outlook.py`:** Die Zelle bleibt, was `outlook_zellen` absolut liefert; Farbe weiter `_metric_column_bg(col, raw, ampel=ampel)` aus demselben Rohwert (relativ zum Bezug). Der Override-Block samt `fmt_bezug_wert`, `AMPEL_RELATIV`, `NULL_KEIN_WERT`-Verwendung entfällt; nur wirklich ungenutzte Importe werden entfernt.
5. **Katalog:** `mail.pille.freezing_level_bezug`, `_hinweis`, `mail.pille.snowfall_limit_bezug`, `_hinweis` entfallen in DE und EN, `mail.pille.schneefallgrenze` kommt hinzu. `fmt_bezug_wert` und `fmt_bezug_hinweis` bleiben in `helpers.py` (Nutzer: `narrow.py`, `compare_html.py`); die Katalogschlüssel `geteilt.bezug.*` bleiben.
6. **Spec-Nachträge (Doku):**
   - Gesamt-Spec: E2 (Z. 30–31) „abgelöst 21.12.2026“; Z. 98 (Hinweis entfällt); Lieferplan Z. 123 und 179 (S7b2f → f2a bis f2d, #3923 bis #3926); AC-1 (`FZ-100` → absolut, `FZ2300`); AC-9 (ohne Bezug nur ungefärbt, kein Hinweis, kein Stern); AC-10 (absolut); AC-11 (`FZ2650`, `SL2280`); AC-12 und AC-23 bleiben; Changelog-Zeile 2026-12-21.
   - `feat_2799_s7b2b_tripmail.md` und `feat_2799_s7b2e_ausblick.md`: Vermerk „Anzeige abgelöst 21.12.2026 durch feat_2799_s7b2f2a“.
7. **Reihenfolge:** RED-Tests (mit simuliertem Schalter: `app.ampel.AMPEL_LESER` zur Laufzeit erweitert) → Katalog → `helpers.py` → `outlook.py` → Goldens unverändert prüfen → Modus-Matrix und frischer Validator-Lauf (Renderer-Commit-Gate) → Adversary.

## Expected Behavior

- **Input:** Trip-Briefing mit `ampel` (mit oder ohne Marker `bezug_m`) und Ausblick-Zeilen; Schalter zur Laufzeit simuliert.
- **Output:** Pille und Ausblick-Zelle zeigen absolute Werte; Ton und Zellenfarbe stammen aus der relativen Stufe; ohne Bezug neutral. Ohne simulierten Schalter: alle Ausgaben byte-gleich zu heute.
- **Side effects:** keine, keine Datenmigration, keine neuen Alarme, keine neue Abhängigkeit.

## Acceptance Criteria

- **AC-1:** Given eine Etappe mit höchster Stelle 2400 m, Nullgradgrenze 2310 bis 2550 m über den Tag und Schalter AN (simuliert) / When die Trip-Mail DE erzeugt wird / Then lautet die Pille „0°-Linie 2.310–2.550 m · Max 15:00“ (Stunde des Höchstwerts) und ihr Ampelton entspricht dem schärfsten Wert relativ zur höchsten Stelle, ohne Abstandstext
  - Test: echter Render der Trip-Mail; exakter Pillentext; Ton gleich dem Ton aus `_pille_ampelton` mit dem schärfsten Wert (Stufe nicht grün, wenn ein Wert unter der Bezugsgrenze liegt).

- **AC-2:** Given dieselben Werte und Schalter AN / When die Trip-Mail EN erzeugt wird / Then lautet die Pille „Freezing level … m · Max HH:00“ mit derselben absoluten Spanne und demselben Ampelton wie in DE, und der Text enthält weder „above“ noch „below“
  - Test: Render EN; Zahlenanteil und Ton gleich DE; kein Treffer auf „above“/„below“ im Pillentext.

- **AC-3:** Given Schalter AN, aber ohne Bezugshöhe (Marker `bezug_m` fehlt) / When die Trip-Mail DE und EN erzeugt wird / Then steht dieselbe absolute Spanne, die Pille ist neutral (kein Stufenton), und der Text enthält weder „keine Höhe bekannt“ noch „no elevation known“ noch einen Stern
  - Test: Render ohne Marker in beiden Sprachen; Ton gleich `_PILL_NEUTRAL_TONE`; Pillentext ohne Hinweis und Stern.

- **AC-4:** Given Schneefallgrenze 1.800 bis 2.100 m, höchste Stelle 2400 m und Schalter AN / When die Trip-Mail DE und EN erzeugt wird / Then erscheint die Pille „Schneefallgrenze 1.800–2.100 m · Max HH:00“ bzw. „Snow line …“ mit dem Ton des schärfsten Werts, ohne Bezug neutral; Werte kleiner oder gleich 0 ergeben keine Pille
  - Test: Render beider Sprachen; Pillentext exakt; Ton gleich `_pille_ampelton`; Variante mit Werten 0 liefert keine Pille und Zelle „–“.

- **AC-5:** Given Schalter AN, Etappe mit höchster Stelle 2400 m und Nullgradgrenze 2300 m in der Ausblick-Zeile / When die Ausblick-Tabelle (HTML, Klartext) erzeugt wird / Then zeigt die Zelle „2300“ in der absoluten Form von `outlook_zellen` (nie „+… m über …“ oder „−… m unter …“), und die Zellenfarbe entspricht unverändert der relativen Stufe (orange bei −100 m relativ)
  - Test: Render Ausblick mit Etappen-Bezug; Zellentext absolut, kein „über“/„unter“; Hintergrundfarbe gleich `_metric_column_bg`; Schneefallgrenze-Spalte ebenso, Wert 0 bleibt „–“.

- **AC-6:** Given Schalter AUS (Normalfall bis S7b2f2d) / When Trip-Mail (HTML, Klartext, Kompakt) und Ausblick erzeugt werden / Then sind alle Ausgaben byte-gleich zum Stand vor dem Teil, und kein Golden wird neu geschrieben
  - Test: bestehende Golden-Tests und `test_2799_s7b2a_vorbau.py` grün, Golden-Dateien im Diff unverändert; Vergleich der drei Formate mit und ohne `stage_stats`.

- **AC-7:** Given die entfernten Katalogschlüssel `mail.pille.freezing_level_bezug`, `_hinweis`, `mail.pille.snowfall_limit_bezug`, `_hinweis` / When der Katalog DE und EN geladen und der Quellcode durchsucht wird / Then sind sie in beiden Sprachen weg, nichts im Code verweist mehr auf sie, und die Schlüsselmenge von DE und EN ist gleich (Parität, neuer Schlüssel `mail.pille.schneefallgrenze` in beiden)
  - Test: Katalog-Paritätstest (`tests/` i18n-Parität) grün; Render beider Sprachen wirft keinen fehlenden Schlüssel; Verhaltensprobe über die Pille, kein Dateiinhalt-Check als Beweis.

## Test Plan

### Automated Tests (TDD RED)

Kein Mock-Theater: echte Ampeln, echter Katalog, echter Renderer; `uv run pytest` nur mit benannten Dateien. Schalter per zur Laufzeit erweitertem `app.ampel.AMPEL_LESER`.

- [ ] `tests/tdd/test_2799_s7b2b_tripmail.py` (umgeschrieben): AC-1 bis AC-4 und AC-6. RED zuerst: heute zeigt die Pille bei Schalter AN „+250 m über höchster Stelle“ bzw. den Hinweis.
- [ ] `tests/tdd/test_2799_s7b2e_ausblick.py` (umgeschrieben): AC-5. RED zuerst: heute überschreibt der Override die Zelle relativ.
- [ ] Katalog-Parität und Verweis-Prüfung (AC-7); betroffene Treffer in `tests/tdd/test_renderer_katalog_schwellen.py` und `tests/test_chip_ampel_farben.py` prüfen und anpassen.
- [ ] Byte-Gleichheit (AC-6): alle Goldens und Bestandstests unverändert grün.
- [ ] **Renderer-Commit-Gate:** Modus-Matrix-Test und frischer Validator-Lauf vor dem Commit.
- [ ] **Mutations-Gegenproben für den Adversary** (String-Ersetzung mit externer Sicherungskopie, nie `git checkout/stash/reset`): (1) Ton fest neutral → AC-1 rot; (2) `bezug_m`-Prüfung entfernen → AC-3 rot; (3) Werte <= 0 nicht filtern → AC-4 rot; (4) Override in `outlook.py` wieder einbauen → AC-5 rot; (5) `faerbt_an`-Bedingung entfernen → AC-6 rot; (6) EN-Schlüssel entfernen → AC-2, AC-4, AC-7 rot; (7) Minimum statt Höchstwert-Stunde → AC-1 rot.

### Live-E2E (nur `/e2e-verify` gegen Staging)

- [ ] Staging-Trip-Mail DE und EN unverändert gegenüber dem Stand vor dem Teil (Schalter AUS); `briefing_mail_validator.py` Exit 0. Die Wirkung bei Schalter AN prüft S7b2f2d (AC-23 der Gesamt-Spec).

## Definition of Done

- [ ] AC-1 bis AC-7 grün, Kern-Schicht 100 % grün, alle 6 CI-Checks grün.
- [ ] Modus-Matrix und frischer Validator-Lauf für das Renderer-Commit-Gate.
- [ ] Adversary VERIFIED inklusive der sieben Mutations-Gegenproben.
- [ ] Staging-Lauf und `/e2e-verify` grün, Prod-Deploy mit Selftest Exit 0; #2799 bleibt offen (S7b2f2b bis d folgen).

## Known Limitations

- Bis S7b2f2d bleibt der Schalter AUS: Die neue Darstellung ist nur per simuliertem Schalter in Tests sichtbar.
- Ohne Bezugshöhe ist der absolute Wert ungefärbt und trägt keinen Hinweis; ein Leser erkennt „nicht bewertet“ nur an der fehlenden Farbe (PO-Entscheid 21.12.2026).
- `fmt_bezug_wert` und `fmt_bezug_hinweis` bleiben vorerst als totes Erbe für Telegram und Orte-HTML stehen; sie entfallen in S7b2f2d.
- EN-Bezeichnung der Schneefallgrenze bleibt „Snow line“ (bestehender Katalog), nicht „Snowfall limit“.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue (ADR-0106 Punkt 6 bleibt gültig, ADR-0095 und ADR-0104 werden umgesetzt).
- **Rationale:** Die relative Anzeige stand in keinem ADR, nur als PO-Entscheid E2 (28.11.2026) in der Gesamt-Spec; ein Spec-Nachtrag „abgelöst 21.12.2026“ genügt. Alternative (eine Seite relativ, eine absolut je Kanal) verworfen: Kanal-Parität und PO-Wort „IMMER über Meereshöhe“. Alternative Zuschnitt in einem PR (14 Dateien, ~320 LoC) verworfen, weil das Limit von 4 bis 5 Dateien und ±250 Zeilen reißt.

## Changelog

- 2026-12-21: Initial spec created (Teil S7b2f2a, #3923, aus Analyse `docs/context/feat-2799-s7b2f2-schalter.md`)
