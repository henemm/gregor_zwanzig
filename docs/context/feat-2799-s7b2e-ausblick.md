# Context + Analyse: feat-2799-s7b2e-ausblick (#2799 Teil S7b2e „Ausblick je Etappe")

Workflow-Typ `feature`, Summe 2 (Context und Analyse in einem Durchgang). Gesamt-Spec
`docs/specs/modules/feat_2799_s7_ampel_weitere.md` (freigegeben), Nachtrag S7b2 (Aufteilung a–f),
AC-12. Vorgänger-Teile: S7b2a (Vorbau), b (Trip-Mail), c (Telegram/SMS), d1/d2 (Orte), alle live.

## Request Summary

AC-12: Ein Trip mit mehreren Etappen unterschiedlicher Höchststelle (z. B. 1800 m und 2400 m) bei
derselben Vorlage wird je Etappe gegen die eigene höchste Stelle bewertet; derselbe Absolutwert kann
in beiden Etappen verschiedene Farben ergeben. Betroffen ist der Mehrtages-Ausblick (eine Zeile je
künftiger Etappe). Bis zur Aktivierung in S7b2f bleibt jede Ausgabe byte-gleich (AC-22).

## Ist-Stand (Kartierung)

- **Spaltenwahl:** `freezing_level` und `snowfall_limit` sind als Ausblick-Spalten wählbar
  (`metric_catalog.py` 568-579, 746-758, `summary_fields={"min": …}`; `outlook_columns` liefert
  je eine Spalte `0°Line`/`SnowL`, Aggregation `min`, Feld `freezing_level_m`/`snowfall_limit_m`).
  Trip-Vorgabe folgt den Briefing-Metriken (`placements.py:323-333`); Vorlagen „alpen-trekking“ und
  „skitouren“ enthalten beide (`metric_catalog.py:1643, 1658`). Orte-Rückfall
  `OUTLOOK_FIXED_METRIC_IDS` (`helpers.py:586`) enthält sie nicht.
- **Zellbau einmal je Zeile:** `_outlook_row` (`email/outlook.py:643`, Schleife 847-879):
  `outlook_zellen(raw, col, lang, ampel)` (`compare_outlook_metric_ids.py:371`) liefert
  `text`/`html`/`ascii`, für diese Metriken immer „2400 m“; Farbe `_metric_column_bg` (`outlook.py:444`)
  → `severity_for` → `schwellen_aus_ampel` (`ampel.py:394`; 403 Wächter ohne `bezug_m`, 405 ohne
  `AMPEL_LESER` → `{}` → keine Farbe).
- **Kanäle:** HTML `render_outlook_table` (163-187, liest vorberechnete `cells_html`/`cell_bg`),
  Klartext `render_outlook_plain` (366-380, `cells`), Kompakt `compact.py:286` (`cells_ascii`),
  Telegram `narrow.py:775` (`cells`). SMS hat keinen Ausblick (#641).
- **`format_trend_tokens`** (`helpers.py:997`) berührt die beiden Metriken nicht (nur Niederschlag,
  Wind, Böen, Gewitter). Die Lieferplan-Zeile nennt sie, sie bleibt aber unverändert.
- **Trip-Ausblick ohne Bezug:** `trend_zeile` (`trip_report_scheduler.py:421`) ruft
  `build_outlook_row(…, ampel=resolve_ampel(stage_trip))` (455). `stage_trip` ist der ganze `Trip`,
  die Etappe (`stage`) kennt nur der Aufrufer (3151/3191).
- **Hauptpfad Trip-Briefing:** `trip_briefing_aufbau.py:185` `stage_stats =
  scheduler._compute_stage_stats(stage)`; `trip_report.py:195` `ampel_mit_bezug(resolve_ampel(dc),
  bezug_fuer(stage_stats))`. `_compute_stage_stats` (1379-1405) liefert `{}` bei weniger als 2
  Wegpunkten, sonst `max_elevation_m = max(wp.elevation_m)`.
- **Orte-Ausblick hat Bezug schon:** HTML `compare_html.py:2112`, Klartext `comparison.py:358`,
  Telegram `comparison.py:828`, Kompakt `compact_compare.py:241` reichen `ampel_mit_bezug(…,
  bezug_fuer(location))` an `_outlook_row(context="vergleich")`. Zelltext bleibt aber absolut.
- **Weiterer Verbraucher:** `placements_view_service.py:468-480` (Beispieltabelle „Was steht wo“)
  ruft `build_outlook_row(…, ampel=resolve_ampel(trip))` ohne Bezug.
- **Gate-Schlüssel:** `faerbt_an(stelle, mid)` (`ampel.py:378`), `AMPEL_BESTANDSAUSNAHMEN` (366-373)
  kennt `stundentabelle`, `orte_uebersicht`, `pille`, `sms`, `telegram_stunde`, keine Stelle für den
  Ausblick (unbekannte Stelle → `KeyError`).

## Existing Patterns (Vorgänger-Teile)

- Äußeres Gate `metric_id in AMPEL_RELATIV and faerbt_an(<stelle>, metric_id)`; innen
  `"bezug_m" not in ampel` → Rückfall, sonst `fmt_bezug_wert(wert, round(ampel["bezug_m"]), kontext,
  lang)` (`helpers.py:2289`, Kontext `etappe`/`ort`, Minus U+2212). Beispiele: Pille `helpers.py:1906`
  → `_pille_bezug` (1799), Telegram `narrow.py:398-403` → `_tg_bezug_teil` (292), Orte `_bezug_aktiv`/
  `_bezug_zelle` (`compare_html.py:741-779`).
- Bezug auf ganze Meter runden vor dem Formatieren (S7b2a F001).

## Analyse und Entscheide (Tech Lead)

1. **Bezug je Etappe aus derselben Quelle wie der Hauptpfad:** Der Aufrufer in `_build_trend`
   berechnet `bezug_fuer(self._compute_stage_stats(stage))` und reicht ihn als neuen
   Schlüsselwort-Parameter `bezug_m` an `trend_zeile`; dort `ampel=ampel_mit_bezug(
   resolve_ampel(stage_trip), bezug_m)`. Grund: dieselbe Etappe wird in Briefing und Ausblick gleich
   bewertet (ADR-0095), auch im Grenzfall mit einem Wegpunkt (dann beide ohne Höhe). `bezug_fuer(stage)`
   direkt würde dort abweichen. Default `bezug_m=None` hält Bestandsaufrufer (Prüfkatalog,
   `test_3091_tagesfenster_fuer_alles.py`) gültig und neutral.
2. **Zelltext relativ, hinter Gate:** neue Stelle `"ausblick": frozenset()` in
   `AMPEL_BESTANDSAUSNAHMEN`. In `_outlook_row` für Spalten mit `metric_id in AMPEL_RELATIV and
   faerbt_an("ausblick", metric_id)` und `"bezug_m" in ampel` und `raw is not None`: `text`, `html`
   (escaped) und `ascii` = `fmt_bezug_wert(raw, round(ampel["bezug_m"]), kontext, lang)` mit
   `kontext = "etappe"` bei `context="route"`, `"ort"` bei `"vergleich"`. Ein Code für Trip und Orte
   (Teilungs-Gate). Farbe bleibt `_metric_column_bg` (liest mit Marker die absoluten Grenzen).
3. **Ohne Höhe:** Zelle bleibt absolut und neutral (heutiger Text). Der Hinweis „keine Höhe“ steht
   nach Darstellungs-Entscheid 3 einmal je Mail (Pille, Tagesfuß, Orte-Übersicht), nicht je Zelle.
4. **`snowfall_limit` = 0 bzw. kein Wert:** bleibt „–“ wie heute (Entscheid 4).
5. **Beispieltabelle „Was steht wo“** (`placements_view_service.py`) bleibt ohne Bezug: sie zeigt ein
   Muster ohne konkrete Etappe; neutral ist dort korrekt. Nicht im Scope.
6. **Byte-gleich bis S7b2f:** Beide Metriken fehlen in `AMPEL_LESER` → `faerbt_an` falsch, Farbe `{}`.
   Nachweis per Laufzeit-Patch von `AMPEL_LESER` im Test (Muster der Vorgänger) plus unveränderte
   Goldens (keine enthält eine Ausblick-Spalte `0°Line`/`SnowL`).

## Affected Files (geplant)

| Datei | Änderung | LoC |
|---|---|---|
| `src/services/trip_report_scheduler.py` | `trend_zeile(…, bezug_m=None)`, Aufrufer berechnet Bezug je Etappe | ~10 |
| `src/output/renderers/email/outlook.py` | relative Zellform in `_outlook_row` hinter Gate | ~25 |
| `src/app/ampel.py` | Stelle `"ausblick"` in `AMPEL_BESTANDSAUSNAHMEN` | ~2 |
| `tests/tdd/test_2799_s7b2e_ausblick.py` | neu: zwei Etappen 1800/2400 m, alle vier Ausblick-Kanäle, Orte-Parität, byte-gleich ohne Patch | ~150 |
| ggf. `tests/tdd/test_profil_ampel_kette.py` | Zähl-Ratsche `resolve_ampel` in `trend_zeile` (916-917) prüfen | ~2 |

## Dependencies / Dependents

- Abhängig von S7b2a (`ampel_mit_bezug`, Marker, `fmt_bezug_wert`, i18n-Schlüssel `geteilt.bezug.*`).
- S7b2f aktiviert (zwei Einträge `AMPEL_LESER`), kippt dann ggf. Goldens und ergänzt die Doku
  (`renderer_email_spec.md`, `telegram_format.md`) um den Ausblick.

## Risks

- Ratschen auf Stellen-Schlüssel (`AMPEL_BESTANDSAUSNAHMEN`), z. B. `test_2799_s7a1*`/`s7a2*`, können
  eine neue Stelle verlangen oder ablehnen; im RED/Implement prüfen.
- Zähl-Ratsche `test_profil_ampel_kette.py` (1 `resolve_ampel` in `trend_zeile`) bleibt bei 1, wenn
  `resolve_ampel` in `ampel_mit_bezug` eingehüllt wird.
- Kompakt-Mail ASCII-Zelle mit U+2212: Orte-Kompakt nutzt dieselbe Form schon (`_bezug_zelle`), daher
  zulässig; Validator-Regexe akzeptieren beide Minuszeichen.
- Lange Zelle („+250 m über höchster Stelle (2650 m)“) in der schmalen Ausblick-Tabelle: Umbruch
  möglich, kein Funktionsfehler; Formatwahl folgt E2 (relativ Hauptwert, absolut in Klammern).

## Analysis

**Type:** Feature (Teil-Lieferung einer freigegebenen Gesamt-Spec, byte-gleich bis S7b2f).

**Strategische Bewertung (Plan/Sonnet):** Plan trägt, drei Korrekturen übernommen:
- F1 (mittel): Die Stellen-Ratschen vergleichen die Schlüsselmenge von `AMPEL_BESTANDSAUSNAHMEN`
  exakt: `tests/tdd/test_2799_s7a1_ampel_ableitung.py:574/596/599` (`STELLEN`, `SOLL_AUSNAHMEN` Z. 59),
  `tests/tdd/test_2799_s7a2_ampel_aktivierung.py:738/757` (`SOLL_AUSNAHMEN_S7A2`),
  `tests/tdd/test_2799_s7a3b_nacht.py:481` (importiert aus s7a2). Alle um `"ausblick": frozenset()`
  ergänzen.
- F2: `outlook_zellen` liegt in `src/output/renderers/compare_outlook_metric_ids.py:371` (oben korrekt).
- F3: Gate-Import (`AMPEL_RELATIV`, `faerbt_an`, `fmt_bezug_wert`) lokal in der Funktion wie
  `_metric_column_bg` (outlook.py:449), wegen zyklischer Importe. Doppelte Rundung unschädlich.
- F4: Fall „ein Wegpunkt“ (`_compute_stage_stats` → `{}`) → Zelle absolut, neutral; Test deckt ihn ab.
- Imports `ampel_mit_bezug`, `bezug_fuer` im Scheduler nachziehen (heute nur `resolve_ampel`, Z. 26).
- Zählratsche `test_profil_ampel_kette.py:916` bleibt bei 1 `resolve_ampel` in `trend_zeile`; beim
  Lauf bestätigen.

**Varianten Zellplatzierung:**

| Variante | Dateien | LoC | Risiko |
|---|---|---|---|
| **A: `_outlook_row` (outlook.py:847-879) überschreibt `text`/`html`/`ascii`** | 1 | ~25 | gering, `ampel` und `context` liegen vor |
| B: `outlook_zellen` (compare_outlook_metric_ids.py:371) | 2 + Signatur | ~35 | höher, weitere Aufrufer |

**Entscheid:** Variante A.

**Affected Files (Change Type):**
- MODIFY `src/services/trip_report_scheduler.py` (`trend_zeile(…, bezug_m=None)`, Aufrufer Z. ~3191)
- MODIFY `src/output/renderers/email/outlook.py` (`_outlook_row` relative Zelle hinter Gate)
- MODIFY `src/app/ampel.py` (Stelle `"ausblick"`)
- CREATE `tests/tdd/test_2799_s7b2e_ausblick.py`
- MODIFY `tests/tdd/test_2799_s7a1_ampel_ableitung.py`, `test_2799_s7a2_ampel_aktivierung.py`,
  `test_2799_s7a3b_nacht.py` (Soll-Schlüssel)

**Scope/Risk:** 3 Produktivdateien, ~45 LoC Produktion, ~210 LoC mit Tests; Risiko mittel (geteilter
Ausblick-Baustein Trip/Orte), durch Gate byte-gleich.

**Reihenfolge:** RED-Test → `ampel.py` + Ratschen → `outlook.py` → Scheduler → Ratschen/Goldens.

**Open Questions:** keine (Formatdetail an Claude delegiert, Entscheide oben).

## Stand vor Übergabe (2026-12-04)

Spec `docs/specs/modules/feat_2799_s7b2e_ausblick.md` geschrieben (AC-1 bis AC-7) und vom spec-validator
als VALID bestätigt (zwei Warnungen: Zählratsche `test_profil_ampel_kette.py` bei der Umsetzung
bestätigen). Nächster Schritt: `/30-write-spec` Step 3b (po-briefer → `set-briefing` → `auto-approve`).

## RED-Stand (Commit 33ed26bf0) und Klarstellungen für GREEN/Adversary

- 18 rot (fehlende Funktion: `bezug_m`, Stelle `ausblick`, relativer Text), 94 grün; AC-6 sichert Bestand
  über `tests/fixtures/s7b2e_ausblick_vorher.json`.
- Klarstellung 1 (Spec-Tippfehler AC-1): negativer Abstand lautet nach Katalog „−300 m **unter** höchster
  Stelle (2100 m)“ (EN „below highest point“); maßgeblich ist die Katalogform (`fmt_bezug_wert`).
- Klarstellung 2 (AC-3, Tech-Lead-Entscheid): `snowfall_limit` = 0 bleibt im Ausblick wie heute
  („0 m“, byte-gleich), nie relativ; kein Wert bleibt „–“. Wächter daher nicht nur `raw is not None`,
  sondern Schneefallgrenze 0 ausnehmen (Darstellungs-Entscheid 4 sinngemäß).
- Mutationen „HTML-Escape weglassen“ und „Rundung des Bezugs weglassen“ sind strukturell unbeobachtbar
  (Katalogtexte ohne escape-relevante Zeichen; ganzzahlige Rohwerte) — kein offenes Finding.
- GREEN beachten: `tests/tdd/test_2799_s7a3a_schneehoehe.py:581` (SOLL_AUSNAHMEN_S7A2) und
  `tests/helpers/metrik_listen_scan.py:302-303` (Stellen-Schlüssel) mitprüfen.
