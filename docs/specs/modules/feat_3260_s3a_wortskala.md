---
entity_id: feat_3260_s3a_wortskala
type: module
created: 2026-12-01
updated: 2026-12-01
status: draft
version: "1.0"
workflow: feat-3260-s3a-wortskala
tags: [wortskala, katalog, metric-format, kurz-zusammenfassung, telegram, issue-3260]
---

# Eine Wortskala je Größe (Issue #3260, Schritt 3, Scheibe A, AC-3.5)

## Approval

- [x] Approved

PO-Freigabe 2026-11-21, Issue #3260 (Entscheid E1, Festlegung T2). Auftrag autark, keine erneute Freigabe-Frage.

PO-Entscheid 2026-12-01 (AskUserQuestion, Regen-Bezugswert): Das Regenwort der Kurz-Zusammenfassung ist das Tabellenwort der **stärksten Regenstunde** (Option „Stärkste Stunde“, empfohlen); lange leichte Regenphasen heißen damit „leichter Regen“. Wird im Issue #3260 vermerkt.

## Purpose

Heute gibt es für Wind, Regen und Sicht mehrere Wortskalen mit verschiedenen Grenzen: Die Tabelle sagt bei 28 km/h „stark“, die Kurz-Zusammenfassung „mäßiger Wind“. Diese Scheibe legt je Größe genau eine Skala als Daten in den Katalog, wertet sie an einer Stelle aus und lässt Tabelle, Kurz-Zusammenfassung und Telegram-Sicht-Fußzeile dasselbe Wort liefern (E1, T2, ADR-0127). Das Sonderwort „Sturm“ entfällt.

## Source

- **File:** `src/app/metric_catalog.py` (Skalen als Daten), `src/output/metric_format.py` (Auswertung)
- **Identifier:** Skalen-Daten neben `WORTSKALA`; `wortstufe(skala, wert)`, `wort(skala, wert, lang)`
- **Weitere Stellen:** `src/services/weather_metrics.py` (`format_wind_strength`, `format_precip_intensity`, `format_precip_daily_sum`, `format_rain_probability_scale`), `src/output/renderers/compact_summary.py` (`_format_wind`, `_format_precipitation`), `src/output/renderers/narrow.py` (Sicht-Fußzeile)

Schicht: Python-Core (`src/app/`, `src/output/`, `src/services/`); Go-API und Frontend nicht betroffen.

## Estimated Scope

- **LoC:** Produkt ca. 150, Tests ca. 130 (Goldens-Regenerierung zählt nicht als Code)
- **Files:** 6 Produktdateien (3 davon Python-Logik im Kern, 1 Dienst, 2 Renderer, 2 i18n-Dateien), 1 neue Testdatei, Bestandstests und Goldens umgeschrieben
- **Effort:** medium

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/app/metric_catalog.py` | MODIFY | Wortskalen als DATEN: je Skalenname Stufen aus Obergrenze, Vergleich (`<` bzw. `<=`) und Stufenschlüssel plus i18n-Präfix. Skalen `wind_strength` (<10 schwach, <25 mäßig, <40 stark, sonst sehr stark), `precip_intensity` (0 trocken, <=2 leicht, <=10 mäßig, sonst stark), `precip_daily_sum` (0 trocken, <=5 leicht, <=20 mäßig, sonst stark), `rain_probability` (<25 unwahrscheinlich, <50 möglich, <75 wahrscheinlich, sonst sehr wahrscheinlich) und neu `sicht` (>=10000 m gut, >=4000 m mäßig, sonst schlecht). `WORTSKALA` (Metrik × Wertart → Skalenname) bleibt. |
| `src/output/metric_format.py` | MODIFY | Eine generische Auswertung `wortstufe(skala, wert) -> Stufenschlüssel` und `wort(skala, wert, lang)`; `_wortskalen` nutzt sie statt `weather_metrics`. |
| `src/services/weather_metrics.py` | MODIFY | Die vier `format_*`-Funktionen delegieren an `metric_format` ohne eigene Grenzen (Signatur, `None`-Verhalten und Ausgabe byte-gleich). Kommentar „Thresholds mirror compact_summary“ (#435) entfällt. `format_sunshine_scale` bleibt unverändert. |
| `src/output/renderers/compact_summary.py` | MODIFY | Wind: Stufe des stärksten Stunden-Mittelwinds aus `wortstufe("wind_strength", …)`, Phrase `mail.zusammenfassung.wind.<stufe>`. Regen: Stufe des stärksten Stundenwerts aus `wortstufe("precip_intensity", …)`, Phrase `mail.zusammenfassung.regen.<stufe>`; Trocken-Zweig unverändert; `_precip_adjective` entfällt. Keine eigene Zahlengrenze mehr. |
| `src/output/renderers/narrow.py` | MODIFY | Sicht-Wort der Telegram-Fußzeile über `wort("sicht", min_vis, lang)`; Wörter unverändert. |
| `src/i18n/messages/de/mail.json`, `src/i18n/messages/en/mail.json` | MODIFY | Neu `mail.zusammenfassung.wind.sehr_stark` (DE „sehr starker Wind“, EN „very strong wind“); `wind.sturm` („Sturmböen“) entfernt. |
| `tests/unit/ein_katalog_ausnahmen.json`, `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` | MODIFY | Ausnahmeliste und `HOECHSTSTAND` senken (compact_summary SCHWELLE und VERARBEITUNG_AUSSEN, weather_metrics SCHWELLE); Neu-Erzeugen mit `uv run python -m tests.helpers.katalog_verarbeitung_scan --schreibe-ausnahmen`. |
| `tests/tdd/test_feat_3260_s3a_wortskala.py` | CREATE | AC-Tests mit echtem `CompactSummaryFormatter`/Renderer, Soll von Hand, kein Mock. |
| `tests/unit/test_trip_summary_text.py`, `tests/integration/test_compact_summary.py` (ggf. `tests/unit/test_gewitter_zelle_zusammenfassung_sprache.py`, `tests/integration/test_multi_day_trend.py`) | MODIFY | Umgeschrieben auf die neue Skala (alte Zusicherungen „mäßiger Wind“ bei 28 km/h, „Sturmböen“, Summen-Regenwort). |
| Goldens `tests/golden/email/*`, `tests/golden/trip_briefing_aufbau/*`, `tests/golden/telegram_briefing/*` | MODIFY | Regeneriert (nur Wörter der Zusammenfassung); Freigabe-Vermerk `fachlich`, Beleg #3260, Notiz: PO-Entscheid E1/T2 2026-11-21. |

Nicht betroffen: Sonnenstunden-Skala (`format_sunshine_scale`), `src/services/comparison_scoring.py` (Schritt 6), `email/helpers.py` `fmt_val` (bleibt über Delegation gleich), Go-API, Frontend, Gate-Config, Datenschema.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `src/app/metric_catalog.py` (`WORTSKALA`, Skalen-Daten) | Modul | Quelle der Grenzen und Stufenschlüssel |
| `src/output/metric_format.py` (`darstellung`, `_wortskalen`) | Modul | eine Auswertung der Skalen |
| `src/i18n/messages/{de,en}/api.json` (`api.skala.*`), `telegram.json`, `mail.json` | Katalog | Tabellenwörter, Sicht-Wörter, Zusammenfassungs-Phrasen |
| `src/output/renderers/email/helpers.py` (`fmt_val`) | Modul | Tabellenzellen Einfach, ruft `format_*` |
| `src/output/renderers/trip_report.py` (`CompactSummaryFormatter`) | Modul | einziger Aufrufer der Kurz-Zusammenfassung (Trip-Mail HTML/Text/Kompakt, Telegram-Langform) |
| `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` | Test | Ratsche Ein Katalog, eine Verarbeitung (ADR-0127) |
| ADR-0127, ADR-0106, ADR-0007, ADR-0095, `feat_3122_was_steht_wo` | ADR/Spec | Eine Verarbeitung, Ampel, Wörter beschreiben, Kanal-Parität, Tabelle |

Kanäle: Die Kurz-Zusammenfassung steht in der Trip-Mail (HTML, Text, Kompakt) und in der Telegram-Langform und folgt überall derselben Skala; die Telegram-Fußzeile bekommt die Sicht-Skala aus dem Katalog. SMS und Premium-SMS tragen weder Zusammenfassung noch Sicht-Fußzeile und bleiben unverändert. Orte nutzen den Formatter nicht.

## Implementation Details

Die Grenzen wandern als Daten in den Katalog (Pflicht-Nachtrag P1), die Auswertung liegt in `metric_format` (P2), kein Renderer vergleicht einen Messwert mit einer festen Zahl (P3). Vergleichsart je Skala bleibt wie heute, damit die Tabellenwörter byte-gleich bleiben: Wind `<`, Niederschlag `<=` mit 0 als „trocken“, Regenwahrscheinlichkeit `<`, Sicht `>=`.

Bezugswerte der Kurz-Zusammenfassung:

- Wind: stärkster Stunden-Mittelwind des Abschnitts (wie heute). Dasselbe Wort wie die Tabellenzelle dieser Stunde; Satzform bleibt („starker Wind 28 km/h“).
- Regen: stärkster Stundenwert (Spitze) statt Summe, Skala `precip_intensity`. Das Wort entspricht genau einer Tabellenzelle. Fachliche Folge: lange leichte Regenphasen heißen künftig „leichter Regen“ statt „mäßiger Regen“. Der Trocken-Zweig (Summe unter 0,1 mm) bleibt.
- Das Wort hängt nur vom Messwert ab, nicht von der Ampel-Einstellung oder Vorlage des Nutzers (E1).

Überholt:

- Kommentar „Thresholds mirror compact_summary“ (#435) in `weather_metrics.py`.
- Phrase `wind.sturm` („Sturmböen“, Grenze >60 km/h) und die eigenen Grenzen 15/35 km/h in `compact_summary.py`.
- Summen-Regenwort `_precip_adjective` (Grenzen 2/10 mm auf die Summe).
- Zusicherungen in `tests/unit/test_trip_summary_text.py`, `tests/integration/test_compact_summary.py` und den betroffenen Goldens (werden umgeschrieben, nicht umgangen).

## Expected Behavior

- **Input:** Trip-Briefing mit stündlichen Wind-, Regen- und Sichtwerten; Telegram-Briefing mit Sicht.
- **Output:** Kurz-Zusammenfassung und Nur-Text-Stundentabelle nennen für denselben Windwert dasselbe Wort (28 km/h: „starker Wind 28 km/h“ und „stark“); das Regenwort der Zusammenfassung ist das Tabellenwort der stärksten Stunde; Sicht-Wörter gut/mäßig/schlecht unverändert.
- **Side effects:** Nutzersichtbare Wörter der Zusammenfassung ändern sich (Goldens); kein neues Schema, keine neue Berechtigung, keine AppStorage-/Datenänderung.

## Test Plan

### Automated Tests (TDD RED)

Neue Datei `tests/tdd/test_feat_3260_s3a_wortskala.py` mit echtem `CompactSummaryFormatter` und echtem Renderer, Soll von Hand (Wörter und Grenzen als Literale, nicht aus dem Katalog importiert), kein Mock-Theater, kein Dateiinhalt-Check.

- [ ] GIVEN Wind 28 km/h WHEN Briefing erzeugt THEN Zusammenfassung „starker Wind 28 km/h“ und Nur-Text-Tabelle „stark“.
- [ ] GIVEN Windwerte 9/10/24/25/39/40 km/h WHEN Briefing THEN Zusammenfassung und Tabelle nennen je Wert dieselbe Stufe.
- [ ] GIVEN Wind 45 km/h WHEN Briefing THEN „sehr starker Wind“, und das Wort „Sturm“ erscheint in Mail und Telegram nirgends (auch bei 70 km/h).
- [ ] GIVEN Regen-Spitze 3 mm/h bei Tagessumme 12 mm WHEN Briefing THEN „mäßiger Regen“, entsprechend dem Tabellenwort dieser Stunde.
- [ ] GIVEN Grenzwerte aller vier Tabellenskalen (Wind, Niederschlag je Stunde, Tagessumme, Regenwahrscheinlichkeit; je knapp unter, auf und über der Grenze; DE und EN) WHEN Tabelle gerendert THEN Wörter wie vor der Änderung.
- [ ] GIVEN Sicht 12000/5000/2000 m (und Grenzen 10000/4000) WHEN Telegram-Briefing THEN gut/mäßig/schlecht (DE) bzw. good/fair/poor (EN).
- [ ] GIVEN Sprache Englisch WHEN Briefing THEN „strong wind 28 km/h“, „very strong wind“, Tabellenwort „strong“.
- [ ] GIVEN Ratsche WHEN Ausnahmeliste und Höchststand gelesen THEN kleiner als vorher; GIVEN ein eingefügter Schwellenvergleich `if speed > 35` in `compact_summary.py` THEN die Ratsche wird rot (AC-P4, Mutations-Gegenprobe im Test mit Kopie der Quelle).
- [ ] GIVEN zwei Nutzer mit verschiedenen Vorlagen (verschiedene Ampel-Einstellung) WHEN gleicher Windwert THEN dasselbe Wort bei beiden.

Angepasst: `tests/unit/test_trip_summary_text.py`, `tests/integration/test_compact_summary.py`, betroffene Goldens. Regression grün: `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py`, Tabellen-Tests zu #2049 und #3122. Renderer-Commit-Gate: Modus-Matrix-Test und Validator frisch grün vor dem Mail-Inhalts-Commit.

## Acceptance Criteria

- **AC-1:** Given ein Trip-Briefing mit Wind 28 km/h in der stärksten Stunde / When die Mail erzeugt wird / Then steht in der Kurz-Zusammenfassung „starker Wind 28 km/h“ und die Nur-Text-Stundentabelle zeigt für diese Stunde „stark“.
  - Test: Echtes Briefing mit Wind 28 km/h; Zusammenfassung und Textmail-Tabelle auf beide Wörter prüfen (AC-3.5).

- **AC-2:** Given Windwerte unter, auf und über den Grenzen 10, 25 und 40 km/h / When das Briefing erzeugt wird / Then nennen Kurz-Zusammenfassung und Nur-Text-Tabelle für jeden Windwert dieselbe Stufe (schwach, mäßig, stark, sehr stark).
  - Test: Lauf je Windwert (9, 10, 24, 25, 39, 40 km/h); Stufe der Zusammenfassung gegen Tabellenwort vergleichen, Soll von Hand.

- **AC-3:** Given Wind 45 km/h (und 70 km/h) / When das Briefing als Mail und Telegram erzeugt wird / Then steht in der Zusammenfassung „sehr starker Wind“ und das Wort „Sturm“ kommt nirgends in der Ausgabe vor.
  - Test: Briefing mit 45 und 70 km/h; Zusammenfassung enthält „sehr starker Wind“, die gesamte Ausgabe kein „Sturm“.

- **AC-4:** Given ein Tag mit Regen-Spitze 3 mm/h und Tagessumme 12 mm / When die Zusammenfassung erzeugt wird / Then heißt es „mäßiger Regen“, und das ist das Tabellenwort der Spitzenstunde; ein Tag ohne messbaren Regen bleibt bei der bisherigen Trocken-Aussage.
  - Test: Briefing mit 3 mm/h Spitze bei 12 mm Summe; Wort der Zusammenfassung gleich Tabellenwort der Stunde; zweiter Lauf trocken.

- **AC-5:** Given Werte knapp unter, auf und über jeder Grenze der Wortskalen Wind, Niederschlag je Stunde, Tagessumme und Regenwahrscheinlichkeit / When die Tabelle gerendert wird / Then sind alle Tabellenwörter in Deutsch und Englisch unverändert gegenüber vorher.
  - Test: Tabellenzellen an jeder Grenze (DE und EN) gegen von Hand notierte Wörter (z. B. Wind 10 → „mäßig“, Niederschlag 2 mm → „leicht“, 5 mm Tagessumme → „leicht“, Wahrscheinlichkeit 25 % → „möglich“).

- **AC-6:** Given Sicht 12000, 5000 und 2000 m (sowie 10000 und 4000 m an den Grenzen) / When das Telegram-Briefing erzeugt wird / Then zeigt die Fußzeile gut, mäßig bzw. schlecht (Englisch good, fair, poor), wie bisher.
  - Test: Telegram-Briefing je Sichtwert in beiden Sprachen; Sicht-Wort der Fußzeile prüfen.

- **AC-7:** Given ein Nutzer mit Sprache Englisch / When Wind 28 km/h und 45 km/h im Briefing stehen / Then lautet die Zusammenfassung „strong wind 28 km/h“ bzw. „very strong wind“ und die Tabelle „strong“.
  - Test: Englisches Briefing mit beiden Windwerten; Zusammenfassung und Tabellenwort prüfen.

- **AC-8:** Given die Ratsche „Ein Katalog, eine Verarbeitung“ / When sie läuft / Then ist die Ausnahmeliste kleiner als vorher, und ein eingefügter Schwellenvergleich `if speed > 35` in `compact_summary.py` macht die Ratsche rot (AC-P4 des Pflicht-Nachtrags in Issue #3260: „eine zweite Metrik-Liste oder ein fester Schwellenvergleich in einem Renderer lässt die Ratsche mit Datei und Zeile fehlschlagen“).
  - Test: Ratsche gegen die Ausnahmeliste vorher/nachher; Mutation per String-Ersetzung auf einer Kopie der Quelle, Ratsche schlägt an.

- **AC-9:** Given zwei Nutzer mit verschiedenen Vorlagen (unterschiedliche Ampel-Einstellung) / When beide denselben Windwert im Briefing haben / Then bekommen beide dasselbe Wort, weil das Wort vom Messwert abhängt und nicht von der Ampel (E1).
  - Test: Zwei Nutzerverzeichnisse mit verschiedenen Vorlagen, gleicher Windwert; Zusammenfassungswort und Tabellenwort sind bei beiden gleich.

## Definition of Done

- Neue Tests (AC-1 bis AC-9) rot vor, grün nach der Änderung; umgeschriebene Bestandstests und Regenerierte Goldens grün; Ratsche gesenkt.
- Nachweis auf Staging per `/e2e-verify` (Trip-Briefing-Validator `briefing_mail_validator.py`, Telegram).
- Doku: Issue #3260 Schritt 3 Teilpunkt „Wortskala“ abgehakt.

## Known Limitations

- Sonnenstunden-Skala (`format_sunshine_scale`) bleibt in `weather_metrics.py` und zieht in einer Folgescheibe in den Katalog.
- `comparison_scoring.py` (Sicht als Punktebewertung im Orts-Vergleich) bleibt außen vor und gehört zu Schritt 6.
- Übrige Schritt-3-Punkte (Etappen-Pille, Färbung, Alarm „betroffene Stunden“, `alert_rules`) sind eigene Folgescheiben.
- Regen-Wort der Zusammenfassung richtet sich nach der Spitze statt der Summe; lange leichte Regenphasen heißen „leichter Regen“.
- Kein Schema- oder Datenbestand betroffen (kein Backup-Hook, keine Migration).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue; setzt ADR-0127 (Ein Katalog, eine Verarbeitung) um
- **Rationale:** Skalen als Daten im Katalog, eine Auswertung in `metric_format`; Wörter beschreiben, empfehlen nicht (ADR-0007). Die Abschaffung von „Sturm“ und der Spitzenbezug beim Regen sind aus E1/T2 abgeleitete Tech-Lead-Entscheide und in dieser Spec vermerkt.

## Changelog

- 2026-12-01: Initial spec created (Scheibe S3a: Wortskala je Größe, AC-3.5; PO-Freigabe 2026-11-21)
