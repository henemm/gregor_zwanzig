# Context: feat-3260-s3c-faerbung-eine-quelle

Issue #3260, Schritt 3, Scheibe C (T4, AC-3.4). Vorgänger: S3a (Wortskala), S3b-1/S3b2 (Etappen-Pille).

## Request Summary

Jede Größe mit Ampel-Grenzen wird überall gefärbt, wo sie als Zelle erscheint (ADR-0106 Nr. 3, T4):
gefühlte Temperatur (`wind_chill`), UV (`uv_index`), Neuschnee (`fresh_snow`) in Trip-Mail,
Orte-Übersicht und Orte-Stundenverlauf. Welche Größe gefärbt wird, kommt aus EINER Quelle
(`AMPEL_LESER` / `faerbt_an`), nicht aus Listen je Renderer (PO-Pflicht-Nachtrag P1/P2).

AC-3.4 (Issue): Given ein Trip mit gefühlter Temperatur unterhalb der gelben Grenze der Vorlage / When die
HTML-Mail erzeugt wird / Then ist die Zelle in der Ampelfarbe gefärbt, in Trip-Mail, Orte-Übersicht und
Orte-Stundenverlauf gleichermaßen; dasselbe gilt für UV und Neuschnee.

## Ist-Stand (Belege)

- `src/app/ampel.py:339` `AMPEL_LESER` enthält bereits wind_chill, uv_index, fresh_snow.
- `src/app/ampel.py:367-376` `AMPEL_BESTANDSAUSNAHMEN`: stundentabelle {wind_chill, uv_index, fresh_snow, sunshine};
  orte_uebersicht {wind_chill, fresh_snow}. `faerbt_an(stelle, mid)` = hat_ampel minus Ausnahme.
- **Trip-Mail Stundentabelle** (`src/output/renderers/email/html.py:540-596`): Zweig A Indikator-Spalten
  (wind/gust/precip/pop über `AMPEL_METRIC_IDS`), Zweig B alle übrigen Zahlen über `_stundentabelle_metrik`
  (html.py:421-431, fragt `faerbt_an("stundentabelle", …)`) + `severity_for`. Gilt in Roh UND Einfach
  (Docstring „Roh-Modus-Rückfall“ irreführend). Nachttabelle nutzt dieselbe `_render_html_table` (html.py:1085).
  Nur-Text-Mail färbt nicht. `zeilen_stufe` (Risikopunkt) unberührt.
- **Orte-Übersicht** (`compare_html.py:343-399` CV2_ZEILEN, `build_cv2_metrics` :474-490): Zeilen
  `snow_new_cm`, `wind_chill_min/max` ohne eigene sev → bekommen Farbe, sobald `faerbt_an("orte_uebersicht")`.
  uv_max hat schon `_sev_uv` (:150, :357). Nebenwirkung: Orte-Telegram liest `build_cv2_metrics`
  (`comparison.py:926,945-957`) → Markierungen auch dort (gewollt, T4/ADR-0095 Parität).
- **Orte-Stundenverlauf** (`_hour_zeilen` compare_html.py:497-518): eigene Entscheidung über `hat_ampel` +
  `_HOUR_SEV_OVERRIDES` (:438-442, `"wind_chill": None`) = zweite Quelle. uv/fresh_snow schon gefärbt.
  Keine eigene Stelle in `AMPEL_BESTANDSAUSNAHMEN`; Validatoren nennen sie `"orte_stunden"`.
- sunshine-Ausnahme der Stundentabelle bleibt (T7, stündlich dni_wm2).

## Lösungsrichtung (für Analyse)

1. `AMPEL_BESTANDSAUSNAHMEN`: stundentabelle → {sunshine}; orte_uebersicht → {}; neue Stelle
   `orte_stunden` → {} (bzw. {sunshine}, ist dort ohnehin nicht wählbar).
2. `_hour_zeilen`: `hat_ampel` → `faerbt_an("orte_stunden", …)`; `"wind_chill": None` aus `_HOUR_SEV_OVERRIDES`
   entfernen (Kommentar „ungetönt AC-4“ entfällt).
3. Validatoren: `briefing_mail_validator.py:1170-1175` `_AMPEL_SPALTEN` +3 (Drift-Ratsche verlangt Gleichheit mit
   `faerbt_an`); `_soll_aus_konfiguration.py:1033` `_ORTE_AMPEL` + wind_chill, fresh_snow.

## Tests, die Altes festschreiben (umschreiben)

- `tests/tdd/test_2799_s7a1_ampel_ableitung.py:59-67, 76-79, 509-517, 576-577, 636-652`
- `tests/tdd/test_2799_s7a2_ampel_aktivierung.py:733-741, 756-786, 843`
- folgen automatisch: `test_2799_s7a3a_schneehoehe.py:581,592`, `test_2799_s7a3b_nacht.py:50,481,491`
- `tests/tdd/test_profil_ampel_durchreichen.py:191-217`
- Goldens `tests/fixtures/golden_3237/trip_*.json` (UV 5.0 wird gelb) → neu aufnehmen `GZ_GOLDEN_3237_AUFNEHMEN=1`
- Ratschen: `tests/helpers/metrik_listen_scan.py:302-303, 372` (leeres frozenset prüfen), 
  `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` (`_HOUR_SEV_OVERRIDES` zählt als ID_SAMMLUNG).

## Überholte Specs/Doku (markieren)

- `docs/specs/modules/feat_2799_s7_ampel_weitere.md:133,136`
- `docs/specs/modules/feat_2799_s7a1_ampel_ableitung.md:39,62,66` (AC-5 ungefärbt)
- `docs/specs/modules/feat_2799_s7a2_ampel_aktivierung.md:29,55,128`
- `docs/reference/api_contract.md:2517`
- ADR-0106: Nachtrag „Bestandsausnahmen für wind_chill/uv/fresh_snow aufgehoben“ (Nr. 3 gilt ausnahmslos außer sunshine stündlich).

## Risks

- Bestandsnutzer sehen plötzlich gefärbte Zellen (gewollt, PO-Entscheid E1/T4).
- Orte-Telegram-Markierungen ändern sich mit (Parität, gewollt).
- Mail-Renderer-Gate: Modus-Matrix-Test + Validator frisch grün vor Commit.
- Frontend: keine Liste gefärbter Metriken, nichts zu ändern.

## Analysis

**Type:** Feature (Änderung bestehender Darstellung, PO-Entscheid E1/T4, Freigabe 2026-11-21).
Feature-Explore (Dateien/Specs/Dependencies) wurde in Phase 1 in einem gründlichen Durchlauf erledigt (Abschnitte oben); Plan/Sonnet hat bewertet und am Code bestätigt.

### Varianten

| | Variante | Ratsche-Einträge | P1/P2 | Bewertung |
|---|---|---|---|---|
| a | neue Stelle `orte_stunden: frozenset()`, stundentabelle→{sunshine}, orte_uebersicht→{}, `_hour_zeilen` fragt `faerbt_an("orte_stunden")` | 2→1 | eine Entscheidung (`faerbt_an`) | **empfohlen** |
| b | Orte-Stundenverlauf teilt `stundentabelle` | 2→1 | koppelt Trip und Orte falsch | ok |
| c | Stellen-Keys löschen | – | `faerbt_an` wirft KeyError | nein |

### Affected Files

| Datei | Change |
|---|---|
| `src/app/ampel.py` | MODIFY: Ausnahmen schrumpfen, Stelle `orte_stunden` |
| `src/output/renderers/email/compare_html.py` | MODIFY: `_hour_zeilen` über `faerbt_an("orte_stunden")`, `"wind_chill": None` + toter None-Zweig weg, Import `hat_ampel` ggf. weg, Kommentar :434-437 weg |
| `src/output/renderers/email/html.py` | MODIFY (nur Docstring :423 „Roh-Modus-Rückfall“ korrigieren) |
| `.claude/hooks/briefing_mail_validator.py:1170` | MODIFY: `_AMPEL_SPALTEN` + wind_chill, uv_index, fresh_snow |
| `.claude/hooks/_soll_aus_konfiguration.py:1033` | MODIFY: `_ORTE_AMPEL` + wind_chill, fresh_snow |
| `tests/helpers/metrik_listen_scan.py:303` | MODIFY: `_BESTAND`-Eintrag `['orte_uebersicht']` streichen (leeres frozenset → LookupError) |
| `tests/tdd/test_3260_s3c_faerbung_eine_quelle.py` | CREATE: RED-Tests echter Renderer |
| s7a1/s7a2/profil_ampel-Tests, Goldens golden_3237 | MODIFY (Soll umschreiben, neu aufnehmen) |
| ADR-0106 Nachtrag, Specs s7/s7a1/s7a2 markieren, `api_contract.md:2517` | MODIFY Doku |

### Scope/Risk
Produktion ~25 LoC, Tests ~150 LoC (+ Golden-JSON), Doku ~40. Ein Slice. Risiko mittel: alle Briefing-Mails; Orte-Telegram-Markierungen ändern sich mit (gewollt, Parität). `AMPEL_RELATIV` = (freezing_level, snowfall_limit) → keine Bezug-Wechselwirkung.

### Technical Approach (Reihenfolge)
1. RED mit echtem Renderer: Trip-Stundentabelle + Nachttabelle (wind_chill < gelb, UV 5, fresh_snow gefärbt; zwei Vorlagen → verschiedene Stufen; zweiter Nutzer mit Abo-Override), sunshine stündlich ungefärbt; Orte-Übersicht wind_chill_min/max + snow_new_cm gefärbt (zwei Abos); Orte-Stundenverlauf wind_chill gefärbt; Orte-Telegram Markierung wind_chill; Struktur `faerbt_an("orte_stunden", "wind_chill")`.
2. ampel.py, dann compare_html.
3. Ratsche/alte Soll-Konstanten, Validatoren, Goldens neu (Diff prüfen).
4. Modus-Matrix + Validator, Doku/ADR.
Adversary-Gegenprobe P3: zweite Liste bzw. Schwellenvergleich in compare_html → Scan rot.

### Open Questions
Keine (E1/T4/T7 beantworten alles; sunshine stündlich bleibt ungefärbt).
