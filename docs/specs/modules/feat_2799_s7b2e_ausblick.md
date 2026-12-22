---
entity_id: feat_2799_s7b2e_ausblick
type: feature
created: 2026-12-04
updated: 2026-12-04
superseded_by: [feat_2799_s7b2f2a_absolut_mail (Ausblick-Zelle relativ)]
status: draft
version: "1.0"
issue: 2799
epic: 2791
workflow: feat-2799-s7b2e-ausblick
parent_spec: feat_2799_s7_ampel_weitere
adr: [ADR-0106, ADR-0095, ADR-0104, ADR-0042]
tags: [ampel, ausblick, mehrtages-ausblick, nullgradgrenze, schneefallgrenze, bezugshoehe, i18n, kanal-paritaet, epic-2791]
---

# Einstellungen neu S7, Teil-PR S7b2e: Ausblick je Etappe, Nullgrad-/Schneefallgrenze relativ zur höchsten Stelle der Etappe (#2799)

> **Anzeige abgelöst 21.12.2026** durch `feat_2799_s7b2f2a_absolut_mail.md` (PO-Entscheid: Nullgrad-/Schneefallgrenze immer absolut in m über Meer, Färbung relativ; ohne Bezug ungefärbt ohne Hinweis). Die relative Textform unten gilt nicht mehr.

## Approval

- [ ] Approved

> Dieser Teil ist technisch, bis zur Aktivierung (S7b2f) byte-gleich, und von der freigegebenen Gesamt-Spec `feat_2799_s7_ampel_weitere.md` gedeckt (Abschnitt „Nachtrag Teil S7b2“, Gesamt-AC-12, AC-22). Keine neue PO-Freigabe nötig (PO-Auftrag 2026-12-01, wie bei S7b2a bis S7b2d2). Das PO-Briefing erzeugt der Workflow trotzdem.

## Purpose

Sechster Teil von Lieferplan-Zeile S7b2. Der Mehrtages-Ausblick (eine Zeile je künftiger Etappe) zeigt aktiv Nullgrad- und Schneefallgrenze relativ zur höchsten Stelle der jeweiligen Etappe („+300 m über höchster Stelle (2100 m)“) und färbt die Zelle nach dieser Etappe. Derselbe Absolutwert kann so in einer Etappe mit 1800 m und einer mit 2400 m verschiedene Farben und Texte ergeben. Orte-Ausblick und Trip-Ausblick nutzen denselben Baustein.

Bis S7b2f stehen beide Metriken nicht in `AMPEL_LESER`; jede Ausgabe bleibt byte-gleich, die Goldens bleiben unverändert. Wirkungstests aktivieren zur Laufzeit per `monkeypatch.setattr(app.ampel, "AMPEL_LESER", …)`.

Grundlage: `docs/context/feat-2799-s7b2e-ausblick.md` (Analyse und Entscheide sind verbindlich, Variante A), Gesamt-Spec, `feat_2799_s7b2d2_orte_html.md` (Muster Aktivierung per Patch).

## Source

- **File:** `src/output/renderers/email/outlook.py`
- **Identifier:** `_outlook_row` (Zellschleife, Überschreiben von `text`/`html`/`ascii` für relative Metriken)
- **Weitere Dateien:** `src/services/trip_report_scheduler.py` (`trend_zeile`, Aufrufer in `_build_trend`), `src/app/ampel.py` (`AMPEL_BESTANDSAUSNAHMEN`)

> **Schicht-Hinweis:** Python-Core (`src/output/renderers/`, `src/services/`, `src/app/`). Kein Frontend, keine Go-API, kein Katalog (Texte `geteilt.bezug.*` liegen seit S7b2a in DE und EN vor).
>
> **Trip/Ortsvergleich-Teilung (#1170):** Es entsteht kein Pendant. `_outlook_row` ist der eine Baustein für beide Kontexte (`context="route"|"vergleich"`); der Kontext wählt nur den Bezugstext (`etappe` bzw. `ort`). Die Orte-Aufrufer (`compare_html.py`, `comparison.py`, `compact_compare.py`) reichen den Bezug schon seit S7b2d1/d2 an `_outlook_row` und bleiben unverändert.
>
> **Mandantentrennung:** Kein Endpunkt, keine Nutzerdaten bewegt. Der Bezug kommt aus den Wegpunkten der jeweiligen Etappe bzw. der `elevation_m` des jeweiligen Ortes.
>
> **Kanäle:** Der Ausblick erscheint in HTML (`render_outlook_table`), Klartext (`render_outlook_plain`), Kompakt (`compact.py`, `cells_ascii`) und Telegram (`narrow.py`, `cells`); alle lesen die vorberechneten Zellen aus `_outlook_row`, gleiche Information, kanalgerechte Form (ADR-0095). SMS und Premium-SMS haben keinen Ausblick (#641).
>
> **i18n:** Texte nur über den Katalog (ADR-0104); U+2212 bleibt erhalten, Token und Kürzel (`0°Line`, `SnowL`) nie übersetzt (ADR-0042).

## Estimated Scope

- **LoC:** Produktiv ca. +45, Tests ca. 170
- **Files:** 3 Produktivdateien, 1 neue Testdatei, 3 angepasste Ratschen-Tests
- **Effort:** low bis medium

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `feat_2799_s7_ampel_weitere.md` | Gesamt-Spec | Nachtrag S7b2, Gesamt-AC-12, AC-22 |
| `feat_2799_s7b2a_vorbau.md` | Teil-Spec | `ampel_mit_bezug`, `bezug_fuer`, `fmt_bezug_wert`, Katalogschlüssel (live) |
| `feat_2799_s7b2d2_orte_html.md` | Teil-Spec | Muster Aktivierung per Patch, Orte-Aufrufer reichen Bezug schon an `_outlook_row` (live) |
| `src/app/ampel.py` (`AMPEL_LESER`, `AMPEL_RELATIV`, `faerbt_an`, `AMPEL_BESTANDSAUSNAHMEN`, `ampel_mit_bezug`, `bezug_fuer`) | Modul | Aktivierungsschalter, Gate, Bezug |
| `src/output/renderers/helpers.py` (`fmt_bezug_wert`) | Modul | Zelltext relativ, Minus U+2212 |
| `src/output/renderers/compare_outlook_metric_ids.py` (`outlook_zellen`) | Modul | liefert die absolute Zelle; bleibt unverändert |
| `src/services/trip_report_scheduler.py` (`_compute_stage_stats`, `trend_zeile`) | Modul | Etappenstatistik, Ausblick-Zeile je Etappe |
| `tests/tdd/test_2799_s7a1_ampel_ableitung.py`, `test_2799_s7a2_ampel_aktivierung.py`, `test_2799_s7a3b_nacht.py`, `test_profil_ampel_kette.py` | Ratschen | Soll-Schlüssel der Stellen, Zählratsche `resolve_ampel` |
| `tests/golden/*` | Tests | Byte-Gleichheit ohne Patch |

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/app/ampel.py` | MODIFY | neue Stelle `"ausblick": frozenset()` in `AMPEL_BESTANDSAUSNAHMEN` |
| `src/output/renderers/email/outlook.py` | MODIFY | `_outlook_row` überschreibt hinter Gate die Zellformen `text`/`html`(escaped)/`ascii` relativ |
| `src/services/trip_report_scheduler.py` | MODIFY | `trend_zeile(…, bezug_m=None)`; `_build_trend` berechnet `bezug_fuer(self._compute_stage_stats(stage))` je Etappe; Imports `ampel_mit_bezug`, `bezug_fuer` |
| `tests/tdd/test_2799_s7b2e_ausblick.py` | CREATE | Wirkungstests (RED zuerst) |
| `tests/tdd/test_2799_s7a1_ampel_ableitung.py` | MODIFY | `SOLL_AUSNAHMEN`/`STELLEN` um `"ausblick"` |
| `tests/tdd/test_2799_s7a2_ampel_aktivierung.py` | MODIFY | `SOLL_AUSNAHMEN_S7A2` um `"ausblick"` |
| `tests/tdd/test_2799_s7a3b_nacht.py` | MODIFY | folgt über Import aus s7a2, Soll-Schlüssel prüfen |

Drei Produktivdateien, innerhalb des Limits von 5.

### Estimated Changes

- Files: 3 Produktivdateien, 1 neue Testdatei, 3 angepasste Ratschen
- LoC: Produktiv ca. +45 (Scheduler ~10, Outlook ~25, Ampel ~2, Importe), Tests ca. 170

**In Scope:** Bezug je Etappe im Trip-Ausblick, relative Zellform in `_outlook_row` für Trip und Orte, Stelle `"ausblick"`, Ratschen nachziehen, Tests.

**Out of Scope:**
- Aktivierung `AMPEL_LESER` (S7b2f) und Goldens, die dann kippen.
- Alarm-, Befehls- und CLI-Pfade (S7c1).
- Beispieltabelle „Was steht wo“ (`placements_view_service.py:468-480`): sie zeigt ein Muster ohne konkrete Etappe, also ohne höchste Stelle; sie ruft `build_outlook_row` ohne Bezug und bleibt neutral und absolut. Das ist korrekt, keine Änderung.
- Referenzdokumente: kein Doku-Nachtrag in diesem Teil. S7b2f muss `renderer_email_spec.md` und `telegram_format.md` um die relative Ausblick-Zelle (Nullgrad-/Schneefallgrenze „relativ zur höchsten Stelle der Etappe bzw. Ortshöhe“) ergänzen und die dann kippenden Goldens bewerten.

## Implementation Details

1. **Stelle `"ausblick"`:** `AMPEL_BESTANDSAUSNAHMEN` bekommt `"ausblick": frozenset()` (keine Ausnahmemetrik). Ohne den Eintrag wirft `faerbt_an("ausblick", …)` einen `KeyError`. Die Stellen-Ratschen (`s7a1` Zeilen um 574/596/599 und `SOLL_AUSNAHMEN`, `s7a2` `SOLL_AUSNAHMEN_S7A2`, `s7a3b` über Import) vergleichen die Schlüsselmenge exakt und werden um `"ausblick"` ergänzt.
2. **Bezug je Etappe im Aufrufer:** In `_build_trend` berechnet der Aufrufer `bezug_fuer(self._compute_stage_stats(stage))` und reicht ihn als neuen Schlüsselwort-Parameter `bezug_m=None` an `trend_zeile`. Dort `ampel=ampel_mit_bezug(resolve_ampel(stage_trip), bezug_m)`. Gleiche Quelle wie der Hauptpfad (`trip_briefing_aufbau.py`, `trip_report.py`): dieselbe Etappe wird in Briefing und Ausblick gleich bewertet (ADR-0095), auch im Grenzfall weniger als 2 Wegpunkte (`_compute_stage_stats` liefert `{}`, beide ohne Höhe). `bezug_fuer(stage)` direkt würde dort abweichen. Der Default `None` hält Bestandsaufrufer (Prüfkatalog, `test_3091_tagesfenster_fuer_alles.py`) gültig, neutral und absolut. Die Zählratsche `test_profil_ampel_kette.py` (ein `resolve_ampel` in `trend_zeile`) bleibt bei 1, weil `resolve_ampel` nur eingehüllt wird.
3. **Zellform relativ in `_outlook_row`:** Für Spalten mit `metric_id in AMPEL_RELATIV and faerbt_an("ausblick", metric_id)` und `"bezug_m" in ampel` und `raw is not None` werden `text`, `html` (HTML-escaped) und `ascii` durch `fmt_bezug_wert(raw, round(ampel["bezug_m"]), kontext, lang)` ersetzt. `kontext = "etappe"` bei `context="route"`, `"ort"` bei `context="vergleich"`. Die Imports (`AMPEL_RELATIV`, `faerbt_an`, `fmt_bezug_wert`) stehen lokal in der Funktion wie in `_metric_column_bg`, wegen zyklischer Importe. Der Bezug wird auf ganze Meter gerundet (S7b2a F001). Die Farbe bleibt `_metric_column_bg` (liest mit Marker die absoluten Grenzen = Offset + Bezug); Text und Farbe stammen aus demselben Rohwert.
4. **Ohne Höhe:** kein `bezug_m` in der Ampel, also bleibt die Zelle absolut und neutral (heutiger Text, keine Tönung). Der Hinweis „keine Höhe bekannt, nicht bewertet“ steht einmal je Mail an anderer Stelle (Pille, Tagesfuß, Orte-Übersicht), nicht je Zelle.
5. **Sonderfall Schneefallgrenze:** `snowfall_limit` mit Wert 0 oder ohne Wert bleibt „–“ wie heute; `raw is None` übergeht die relative Form.
6. **`format_trend_tokens` bleibt unverändert** (`helpers.py:997`). Abweichung von der Lieferplan-Zeile, die den Baustein nennt: er berührt die beiden Metriken nicht (nur Niederschlag, Wind, Böen, Gewitter), eine Änderung dort wäre ohne Wirkung.
7. **Byte-gleich bis S7b2f:** Beide Metriken fehlen in `AMPEL_LESER`, `faerbt_an` ist falsch, `schwellen_aus_ampel` liefert `{}`, keine Farbe, keine relative Form. Nachweis: Laufzeit-Patch von `AMPEL_LESER` im Test plus unveränderte Goldens (keines enthält eine Ausblick-Spalte `0°Line`/`SnowL`) und gezielter Vorher/Nachher-Vergleich.
8. **Reihenfolge:** RED-Test, `ampel.py` plus Ratschen, `outlook.py`, Scheduler, Ratschen und Goldens laufen lassen, Adversary.

## Expected Behavior

- **Input:** Trip mit mehreren künftigen Etappen unterschiedlicher höchster Stelle, Ausblick-Spalten Nullgrad- und/oder Schneefallgrenze, zur Laufzeit gepatchtes `AMPEL_LESER`; bzw. Orts-Vergleich mit Ortshöhen.
- **Output:** je Etappe eine Ausblick-Zeile, deren Nullgrad-/Schneefallgrenze-Zelle relativ zur höchsten Stelle dieser Etappe lautet (DE „+300 m über höchster Stelle (2100 m)“, „−300 m …“; Orte „über Ortshöhe“) und nach dieser Etappe getönt ist; in HTML, Klartext, Kompakt und Telegram gleich. Etappe ohne Höhe: absolute neutrale Zelle. Ohne Patch: Ausgabe byte-gleich.
- **Side effects:** keine, keine Datenmigration, keine neuen Alarme.

## Acceptance Criteria

Die Nummern AC-1 bis AC-7 gelten nur in dieser Teil-Spec. Bezug zur Gesamt-Spec: AC-1 bis AC-3 und AC-5 betreffen Gesamt-AC-12, AC-4 sichert die Orte-Parität (Gesamt-AC-23), AC-6 und AC-7 sichern Byte-Gleichheit (Gesamt-AC-22).

- **AC-1:** Given ein Trip mit zwei künftigen Etappen mit höchster Stelle 1800 m und 2400 m, in beiden Etappen derselbe Rohwert der Nullgradgrenze 2100 m, und `AMPEL_LESER` zur Laufzeit um die beiden Metriken erweitert / When der Mehrtages-Ausblick als HTML erzeugt wird / Then zeigt die Etappe mit 1800 m „+300 m über höchster Stelle (2100 m)“, die Etappe mit 2400 m „−300 m über höchster Stelle (2100 m)“ in der Form des Katalogs mit U+2212, und die beiden Zellen tragen verschiedene Hintergrundfarben (`cell_bg`)
  - Test: echter Aufbau des Trip-Ausblicks mit zwei Etappen, echter HTML-Renderer; Zelltext exakt, `cell_bg` je Zeile verschieden und passend zur Stufe der jeweiligen Etappe.

- **AC-2:** Given dieselbe Konstellation wie AC-1 / When der Ausblick in Klartext, Kompakt und Telegram erzeugt wird, jeweils in DE und EN / Then steht in jedem Kanal je Etappe derselbe relative Text (EN „above highest point“-Form des Katalogs), Kompakt in ASCII-Zelle mit U+2212, Telegram als Zelle ohne Tönung, und die Aussage je Etappe ist in allen vier Kanälen gleich
  - Test: echte Renderer `render_outlook_plain`, Kompakt und Telegram-Ausblick; Zelltexte je Etappe exakt und kanalübergreifend gleich.

- **AC-3:** Given eine Etappe mit weniger als 2 Wegpunkten (keine höchste Stelle) bei aktivem `AMPEL_LESER` / When der Ausblick erzeugt wird / Then zeigt die Zelle den absoluten Wert „2100 m“ wie bisher, ohne Tönung und ohne Fehler, und eine zweite Etappe mit Höhe im selben Ausblick bleibt davon unberührt relativ
  - Test: echter Ausblick mit einer Etappe ohne Wegpunkthöhen und einer mit; Zelltext und Tönung je Zeile exakt; kein Ausnahmefall; Schneefallgrenze 0 oder ohne Wert zeigt weiterhin „–“.

- **AC-4:** Given ein Orts-Vergleich mit einem Ort der Höhe 1800 m, Ausblick mit Nullgradgrenze, aktives `AMPEL_LESER` / When der Ausblick im Kontext „vergleich“ erzeugt wird / Then zeigt die Zelle dieselbe Zellform mit Kontext Ortshöhe („+300 m über Ortshöhe (2100 m)“), erzeugt vom selben Code `_outlook_row` wie beim Trip
  - Test: echter Orts-Ausblick DE und EN; Zelltext exakt; Gegenprobe: derselbe Rohwert im Kontext „route“ ergibt die Etappenform, nur der Kontext wechselt den Text.

- **AC-5:** Given `trend_zeile` wird von einem Bestandsaufrufer ohne `bezug_m` aufgerufen, auch bei aktivem `AMPEL_LESER` / When die Zeile erzeugt wird / Then bleibt die Zelle neutral und absolut, ohne Fehler
  - Test: echter Aufruf von `trend_zeile` ohne `bezug_m` mit Patch; Zelltext absolut, keine Tönung; Aufruf mit `bezug_m` ergibt die relative Form (Gegenprobe).

- **AC-6:** Given `AMPEL_LESER` ohne Nullgradgrenze und Schneefallgrenze (Stand bis S7b2f) / When Trip-Ausblick (zwei Etappen, 1800 m und 2400 m) und Orte-Ausblick in allen vier Kanälen erzeugt werden / Then ist die Ausgabe byte-gleich zum Stand vor S7b2e, ohne Tönung und mit absolutem Text, und alle bestehenden Goldens bleiben unverändert grün
  - Test: Render ohne Patch gegen den gespeicherten Vorher-Stand (gezielter Vorher/Nachher-Vergleich) und gegen die Goldens; kein Golden wird neu geschrieben.

- **AC-7:** Given der Stellenschlüssel `"ausblick"` in `AMPEL_BESTANDSAUSNAHMEN` / When die Ratschen der Ampel-Stellen laufen / Then kennen alle drei Ratschen die Stelle `"ausblick"` ohne Ausnahmemetrik, und `faerbt_an("ausblick", "freezing_level")` ist bis zur Aktivierung falsch und nach dem Laufzeit-Patch wahr
  - Test: Ratschen `test_2799_s7a1_ampel_ableitung.py`, `test_2799_s7a2_ampel_aktivierung.py`, `test_2799_s7a3b_nacht.py` grün; direkter Aufruf von `faerbt_an` ohne und mit Patch.

## Test Plan

### Automated Tests (TDD RED)

Kein Mock-Theater: echte Funktionen mit Fixtures (zwei Etappen mit Wegpunkthöhen, echter Katalog, echte Renderer). Aktivierung per `monkeypatch.setattr(app.ampel, "AMPEL_LESER", app.ampel.AMPEL_LESER | frozenset(RELATIV))` wie in `tests/tdd/test_2799_s7b2d2_orte_html.py`. `uv run pytest` nur mit benannten Dateien.

Neue Datei `tests/tdd/test_2799_s7b2e_ausblick.py`. RED zuerst: heute zeigt der Ausblick für beide Etappen „2100 m“ in neutraler Farbe, `trend_zeile` kennt `bezug_m` nicht.

- [ ] `test_ausblick_html_zwei_etappen_verschiedene_farbe_und_relativer_text` (AC-1)
- [ ] `test_ausblick_klartext_kompakt_telegram_de_en_gleiche_aussage` (AC-2)
- [ ] `test_ausblick_etappe_ohne_hoehe_absolut_neutral_kein_fehler` (AC-3)
- [ ] `test_ausblick_schneefallgrenze_null_bleibt_strich` (AC-3)
- [ ] `test_ausblick_orte_gleiche_zellform_kontext_ortshoehe` (AC-4)
- [ ] `test_trend_zeile_ohne_bezug_m_bleibt_neutral_absolut` (AC-5)
- [ ] `test_ausblick_ohne_patch_byte_gleich_vorher_nachher` (AC-6)
- [ ] `test_stelle_ausblick_gate_ohne_und_mit_patch` (AC-7)
- [ ] Byte-Gleichheit (AC-6): bestehende Goldens unverändert grün; Ratschen `s7a1`, `s7a2`, `s7a3b` und `test_profil_ampel_kette.py` grün.
- [ ] **Mutations-Gegenproben für den Adversary** (String-Ersetzung mit externer Sicherungskopie, nie `git checkout/stash/reset`): (1) `faerbt_an("ausblick", …)` aus dem Gate entfernen, AC-6 rot; (2) Bezug aus `bezug_fuer(stage)` statt `_compute_stage_stats` oder falscher Etappe zuordnen, AC-1 rot; (3) Kontext „etappe“ und „ort“ vertauschen, AC-4 rot; (4) HTML-Escape weglassen, AC-1 rot; (5) `raw is not None`-Wächter entfernen, AC-3 rot; (6) Rundung des Bezugs weglassen, AC-1 rot; (7) `bezug_m` im Scheduler für alle Etappen auf den Wert der ersten setzen, AC-1 rot.

### Live-E2E (nur `/e2e-verify` gegen Staging)

- [ ] Trip-Briefing mit Ausblick und Orts-Vergleich-Mail echt zugestellt (Stalwart-Test-Postfach), bestehende Validatoren Exit 0 (inaktiv byte-gleich). Aktiv nur in den Kern-Tests; Aktivierung erst S7b2f.

## Definition of Done

- [ ] AC-1 bis AC-7 grün, Kern-Schicht 100 % grün, alle 6 CI-Checks grün.
- [ ] Goldens unverändert grün, Renderer-Commit-Gate (Modus-Matrix-Test und Validator frisch grün) erfüllt.
- [ ] Adversary VERIFIED inklusive der Mutations-Gegenproben.
- [ ] Staging-Lauf und `/e2e-verify` grün, Prod-Deploy mit Selftest Exit 0; Issue #2799 bleibt offen (S7b2f folgt).

## Known Limitations

- **Aktiv erst ab S7b2f:** bis dahin sieht kein Nutzer die relative Ausblick-Zelle; nur Kern-Tests beweisen sie.
- **Lange Zelle:** „+250 m über höchster Stelle (2650 m)“ kann in der schmalen Ausblick-Tabelle umbrechen; kein Funktionsfehler, Format folgt E2 (relativ als Hauptwert, absolut in Klammern).
- **Beispieltabelle „Was steht wo“** bleibt absolut und neutral (siehe Out of Scope).
- **Doku:** Referenzdokumente folgen in S7b2f (`renderer_email_spec.md`, `telegram_format.md`).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue (ADR-0106, ADR-0095, ADR-0104 und ADR-0042 werden umgesetzt, nicht geändert).
- **Rationale:** Variante A (Überschreiben in `_outlook_row`) braucht eine Datei und ca. 25 Zeilen, weil `ampel` und `context` dort vorliegen; Variante B (`outlook_zellen` mit neuer Signatur) hätte weitere Aufrufer berührt, ca. 35 Zeilen und höheres Risiko. Ein Baustein für Trip und Orte erfüllt die Teilungsregel (#1170). Die neue Stelle `"ausblick"` hält die Aktivierung je Stelle schaltbar wie bei den Vorgängern.

## Changelog

- 1.0 2026-12-04: Teil-Spec S7b2e (Ausblick je Etappe) aus Analyse `docs/context/feat-2799-s7b2e-ausblick.md` abgeleitet
