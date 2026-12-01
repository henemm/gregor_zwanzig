# Context: feat-3260-s3a-wortskala (#3260 Schritt 3, Scheibe A)

## Request Summary

Auftrag #3260 (PO-Freigabe 2026-11-21, autark), Schritt 3 „Ampel überall“, Teilpunkt
„Eine Wortskala je Größe (E1, T2): Kurz-Zusammenfassung und Telegram-Sicht-Fußzeile auf die
gemeinsamen Funktionen“. Ziel AC-3.5: Wind 28 km/h → Kurz-Zusammenfassung „starker Wind 28 km/h“
(heute „mäßiger Wind“), Nur-Text-Stundentabelle „stark“; für jeden Windwert stimmen beide überein.
T2: das Sonderwort „Sturm“ entfällt; Sicht-Wörter bleiben als feste Beschreibung, aber aus einer Quelle.
Pflicht-Nachtrag P1/P2: Wortskala samt Grenzen und Wörtern gehört in den Katalog, Verarbeitung in
`metric_format`; kein Renderer vergleicht einen Messwert mit einer festen Zahl.

Restliche Schritt-3-Punkte (Etappen-Pille E5/T5, Färbung T4, Alarm „betroffene Stunden“,
`alert_rules`) sind eigene Folgescheiben (S3b ff.).

## Related Files (Ist-Stand main 5edf73356)

| Datei | Rolle | Befund |
|---|---|---|
| `src/output/renderers/compact_summary.py:521-570` `_format_wind` | Kurz-Zusammenfassung Wind | eigene Grenzen >60 „Sturmböen“, >35 „starker“, >15 „mäßiger“, sonst „schwacher Wind“ (Ratsche SCHWELLE 540/542/544) |
| `compact_summary.py:402-449` `_format_precipitation`/`_precip_adjective` | Kurz-Zusammenfassung Regen | Wort aus der **Summe** über alle Stunden mit Stunden-Grenzen 2/10 (SCHWELLE 445/447) — passt zu keiner Tabellenzelle |
| `src/services/weather_metrics.py:124-220` `format_wind_strength`, `format_precip_intensity`, `format_precip_daily_sum`, `format_rain_probability_scale`, `format_sunshine_scale` | Tabellen-Wortskalen (T2-Quelle) | Grenzen als `if`-Kaskaden im Dienst (SCHWELLE 136-201) statt Daten im Katalog |
| `src/app/metric_catalog.py:1266-1279` `WORTSKALA` | Katalog: Metrik × Wertart → Skalenname | nur Namen, keine Grenzen/Wörter |
| `src/output/metric_format.py:369-395` `_wortskalen`, `_wort` | Verarbeitung: Skalenname → Wortfunktion | delegiert an `weather_metrics` |
| `src/output/renderers/narrow.py:366-373` | Telegram-Fußzeile Sicht | eigene Grenzen ≥10000 gut / ≥4000 mäßig / sonst schlecht |
| `src/output/renderers/email/helpers.py:855-917` `fmt_val` | Tabellenzellen Einfach | ruft `format_*` direkt (bleibt über Delegation gleich) |
| `.claude/hooks/briefing_mail_validator.py:1220` | erwähnt feste Skala | nur Kommentar/Soll von Hand (T6-Ausnahme) |
| `src/i18n/messages/{de,en}/mail.json:166-174` | Zusammenfassungs-Phrasen | `wind.sturm`/`stark`/`maessig`/`schwach`, `regen.stark`/`maessig`/`leicht`; es fehlt `wind.sehr_stark` |
| `src/i18n/messages/{de,en}/api.json:41-48` | Tabellenwörter `api.skala.*` | DE schwach/mäßig/stark/sehr stark, EN weak/moderate/strong/very strong |
| `src/i18n/messages/{de,en}/telegram.json:6-9` | Sicht-Wörter | gut/mäßig/schlecht · good/fair/poor |
| `src/services/comparison_scoring.py:125-164` | Sicht im Vergleichs-Scoring | Bewertung (Punkte), keine Wortskala → nicht diese Scheibe (Schritt 6) |

## Existing Patterns

- S1b/S1c: `metric_format.darstellung()` ist die EINE Darstellung; Form aus Katalog `form()`,
  Wort aus `WORTSKALA` je Wertart (`stunde`/`tag`). S1c hat in `compact_summary` die Windrichtung
  bereits über `darstellung` geführt (Vorbild für Wind-/Regenwort).
- Ratsche `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` + `tests/unit/ein_katalog_ausnahmen.json`
  (`HOECHSTSTAND = 402`): Zähler je Datei/Art nur senkbar. Betroffen: `compact_summary.py`
  SCHWELLE 6 / VERARBEITUNG_AUSSEN 14, `weather_metrics.py` SCHWELLE 36 / VERARBEITUNG_AUSSEN 14,
  `narrow.py` (Sicht-Vergleich zählt der Scanner nicht als SCHWELLE, weil `min_vis` kein erkannter Messwert-Name ist).
  Neu-Erzeugen: `uv run python -m tests.helpers.katalog_verarbeitung_scan --schreibe-ausnahmen`.
- Golden-Freigabe (#1996): geänderte Goldens brauchen Vermerk `fachlich` mit Beleg; Praxis (#3590, #2799):
  Beleg = Issue mit PO-Soll, Notiz nennt PO-Entscheid. Hier: E1/T2 vom 2026-11-21.

## Dependencies / Dependents

- `CompactSummaryFormatter` wird nur von `trip_report.py:923` gebaut (Trip-Mail HTML/Text/Kompakt + Telegram-Langform).
  Orte nutzen ihn nicht (nur Satz-Reihenfolge in `compare_metric_ids.py:61`).
- `format_*`-Wortfunktionen: Aufrufer `metric_format._wortskalen`, `email/helpers.fmt_val`, Tests.

## Existing Specs / ADRs

- `docs/specs/modules/feat_3122_was_steht_wo.md` Teil A Nr. 4 (Tabelle), ADR-0127 (Ein Katalog, eine Verarbeitung),
  ADR-0106 (Ampel), ADR-0007 (Wörter beschreiben, keine Empfehlung), Vorgänger-Specs `feat_3260_s1*`.
- Issue #435 (Simplified-Mode Helpers, Kommentar „Thresholds mirror compact_summary“ — wird mit dieser Scheibe hinfällig).

## Bestandstests, die Altes festschreiben (umschreiben, nicht umgehen)

`tests/unit/test_trip_summary_text.py`, `tests/integration/test_compact_summary.py`,
`tests/unit/test_gewitter_zelle_zusammenfassung_sprache.py`, `tests/integration/test_multi_day_trend.py`,
Goldens unter `tests/golden/email/*`, `tests/golden/trip_briefing_aufbau/*`, `tests/golden/telegram_briefing/*`
(enthalten „mäßiger Wind“, „Sturmböen“, „starker Regen“ …).

## Risks

1. **Regen-Bezugswert:** heute Summe des Abschnitts mit Stundengrenzen; „dieselbe Skala wie die Tabelle“
   verlangt einen Wert, den die Tabelle auch zeigt → Stärkster Stundenwert (Spitze) mit Stundenskala.
   Fachliche Folge: lange leichte Regenphasen heißen künftig „leichter Regen“ statt „mäßiger Regen“.
2. **Viele Goldens** ändern sich (nur Wörter der Zusammenfassung) → Freigabe-Vermerk `fachlich`, Beleg #3260 E1.
3. **Wortgrenzen als Daten** im Katalog: Verhalten der Tabellenwörter muss byte-gleich bleiben
   (`<` vs `<=`-Grenzen je Skala: Wind `<`, Niederschlag `<=` mit 0 = trocken, Regenwahrscheinlichkeit `<`).
4. Renderer-Commit-Gate: Mail-Inhalts-Commits brauchen frischen Modus-Matrix-Test + Validator-Lauf.
5. LoC-Limit ±250: Katalog-Daten + generische Wortfunktion + Delegation + Zusammenfassung + Sicht + Tests; knapp, ggf. Sonnenstunden-Skala unverändert lassen.

## Analysis

**Type:** Feature/Änderung (Auftrag #3260 Schritt 3, Scheibe A; Score 3, Context+Analyse kombiniert)

### Affected Files (Change Type)

| Datei | Change | Was |
|---|---|---|
| `src/app/metric_catalog.py` | MODIFY | Wortskalen als Daten: je Skalenname Stufen `(Obergrenze, Vergleich, Stufenschlüssel)` + i18n-Präfix; neue Skala `sicht` (≥10000 gut, ≥4000 mäßig, sonst schlecht). `WORTSKALA` bleibt Metrik×Wertart→Skalenname. |
| `src/output/metric_format.py` | MODIFY | eine generische Funktion `wortstufe(skala, wert) -> Stufenschlüssel` + `wort(skala, wert, lang)`; `_wortskalen` nutzt sie statt `weather_metrics`. |
| `src/services/weather_metrics.py` | MODIFY | `format_wind_strength`, `format_precip_intensity`, `format_precip_daily_sum`, `format_rain_probability_scale` delegieren ohne eigene Grenzen (Signatur und Ausgabe byte-gleich, `None`-Verhalten bleibt). `format_sunshine_scale` bleibt (T7, unverändert, Folgescheibe). |
| `src/output/renderers/compact_summary.py` | MODIFY | Wind: Stufe aus `wortstufe("wind_strength", wind_max)` → Phrase `mail.zusammenfassung.wind.<stufe>`; „Sturm“ entfällt. Regen: Stufe aus `wortstufe("precip_intensity", spitze_stundenwert)` → `mail.zusammenfassung.regen.<stufe>`; `_precip_adjective` entfällt. |
| `src/output/renderers/narrow.py` | MODIFY | Sicht-Wort über `wort("sicht", min_vis, lang)` statt eigener Grenzen. |
| `src/i18n/messages/{de,en}/mail.json` | MODIFY | `mail.zusammenfassung.wind.sehr_stark` („sehr starker Wind“ / „very strong wind“) neu; `wind.sturm` entfernt. |
| `tests/unit/ein_katalog_ausnahmen.json`, Ratsche `HOECHSTSTAND` | MODIFY | senken (compact_summary SCHWELLE −5 und VERARBEITUNG −1/−2; weather_metrics SCHWELLE −12). |
| Goldens + Bestandstests | MODIFY | Wörter der Zusammenfassung; Freigabe `fachlich`, Beleg #3260 (PO-Entscheid E1/T2 2026-11-21). |
| neue Testdatei `tests/tdd/test_feat_3260_s3a_wortskala.py` | CREATE | AC-Tests mit echtem Renderer, Soll von Hand. |

### Scope / Risk

~6 Produktdateien + i18n, Produkt-LoC ca. 120–160, Tests ca. 120 (zzgl. Golden-Regenerierung, zählt nicht als Code).
Risiko Mittel: nutzersichtbare Wörter in Trip-Mail (HTML/Text/Kompakt) und Telegram; Tabellenwörter müssen byte-gleich bleiben.

### Technical Approach (Tech-Lead-Entscheide)

1. **Bezugswert Wind** = stärkster Stunden-Mittelwind des Abschnitts (wie heute) → dieselbe Skala wie die Tabellenzelle dieser Stunde ⇒ AC-3.5 „für jeden Windwert stimmen beide Wörter überein“.
2. **Bezugswert Regen** = stärkster Stundenwert (Spitze) statt Summe → das Wort der Zusammenfassung entspricht genau einer Tabellenzelle (E1 „Zusammenfassung übernimmt die Skala der Tabelle“). Trocken-Zweig (<0,1 mm Summe) bleibt unverändert.
3. **Phrase statt Einzelwort:** Zusammenfassung behält ihre Satzform („starker Wind 28 km/h“, PO-Beispiel E1), Stufe kommt aber aus der gemeinsamen Skala; Phrasen je Stufe im i18n-Katalog (Stufenschlüssel identisch zu `api.skala.*`).
4. **Grenzen als Daten im Katalog** (P1), Auswertung in `metric_format` (P2): beseitigt die zweite Skala nicht nur örtlich, sondern macht die Kaskaden im Dienst überflüssig.
5. Sonnenstunden-Skala und Vergleichs-Scoring (`comparison_scoring.py`) bleiben außen vor (T7 bzw. Schritt 6) — eigene Scheibe, um ±250 LoC zu halten.

### Dependencies

`CompactSummaryFormatter` nur über `trip_report.py:923`; Telegram-Langform enthält dieselbe Zusammenfassung. `fmt_val` ruft die Dienst-Funktionen → bleibt über Delegation identisch.

### Open Questions

Keine Produktfrage offen: E1/T2 legen Skala, Beispiel und Wegfall von „Sturm“ fest; Bezugswert Regen ist Tech-Lead-Entscheid aus E1.
