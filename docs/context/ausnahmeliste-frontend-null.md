# Kontext: Ausnahmeliste Frontend auf null (#4020, Teil von #3825/#3260)

Ziel: FRONTEND_LISTE 29, FRONTEND_VERZWEIGUNG 3, FRONTEND_SCHWELLE 3 (12 Dateien) auf 0; `hoechststand` in
`tests/unit/ein_katalog_ausnahmen.json` und `HOECHSTSTAND` in `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` mitsenken (aktuell 71).
ADR-0127 Nr. 3/4: Frontend bezieht Metrik-Wissen nur über die API aus dem Katalog; Liste nur schrumpfen.

Scanner: `tests/helpers/katalog_verarbeitung_scan.py` (`scanne_frontend`, `--schreibe-ausnahmen`). LISTE = innerste Klammerspanne mit >=2 Kennungen;
VERZWEIGUNG = Kennungs-String neben ==/!=/case; SCHWELLE = Zahl-Vergleich mit Messwert-Operand.

## Fundstellen (frontend/src/)
| Datei | Funde | Einschätzung |
|---|---|---|
| molecules/AlertRow.svelte | LISTE 2 (TONE_MAP Z53, KIND_MAP Z60) | nur Design-System-Seite nutzt es; Katalog hat kein Symbol je Metrik |
| shared/mailInhaltKonstanten.ts | LISTE 1 (DEFAULT_DAILY_SUMMARY_METRICS) | lebendig (mailInhaltZustand.ts:41); Katalog/API hat keine Vorbelegung |
| shared/wetter-tab/ampelModell.ts | LISTE 2 (GRUPPEN_FOLGE Z58, HINWEIS_IDS Z208) | lebendig; Gruppe/Rang aus /api/metrics teils vorhanden |
| shared/wetter-tab/corridorEditorState.ts | LISTE 3 + VERZW 1 (ROUTE_ZEILEN_TEXT, ROUTE_METRIC_DEFS, FRONTEND_EXCLUDED_CATALOG_IDS, thunder_level-Migration) | lebendig; Orte-Zweig nutzt schon /api/compare/metrics |
| trip-detail/metricsEditor.ts | LISTE 10 (INDICATOR_MAP, CATEGORY_*, METRIC_PRIORITY, DERIVED_METRIC_RULES 6) | großteils toter Altbestand; DERIVED_METRIC_RULES lebendig (ampelModell, wetterZustand, ampelSchreiben) |
| ui/wicon/WIcon.svelte | VERZW 2 (kind==='thunder'/'wind') | reine SVG-Wahl, per Map lösbar |
| lib/types.ts | LISTE 1 (ForecastDataPoint Z472) | vermutlich tot |
| lib/utils/weatherUtils.ts | SCHWELLE 2 (wmoToWIconKind) | ohne Produktaufrufer, löschbar |
| routes/_design-system/+page.svelte | LISTE 1 (WICON_KINDS) | Entwickler-Galerie |
| routes/_design-system/einstelltabelle/beispieldaten.ts | LISTE 2 | Demo-Fixtures |
| routes/_home/cockpitHelpers.ts | SCHWELLE 1 (weatherSummary) | vermutlich tot |
| routes/account/+page.server.ts | LISTE 7 (FALLBACK_TEMPLATES) | /api/templates liefert dasselbe; Fallback streichbar |

## Mechanismen
`GET /api/metrics`, `/api/templates`, `/api/compare/metrics`, `/api/alert-metric-channel-keys`, `/api/sms-symbols`; Lader `wetterTabLaden.ts`,
`compareMetricCatalogLoader.ts`; generierte Artefakte `$lib/generated/*.generated.json` (vom Scan ausgenommen).

## Offene Entscheidungen (technisch, Leitstand t7v)
(a) Tages-Summe-Vorbelegung, Gruppenfolge, Hinweis-Ids: als Katalogfelder in /api/metrics. (b) Demo-Seiten _design-system: Daten per Fetch/Fixture oder streichen.
(c) Tote Teile von metricsEditor.ts samt Tests löschen. Alt-Specs: epic_138_174_178_metriken_ui, bug_2454, feat_2794_s3a_teil3_wetter, compare_metric_ssot_final, feat_3260_s6c.

## Analysis (Phase 2, 2026-12-27)

**Befund je Fundstelle (per grep gegen Produktnutzung geprüft):**
- **Tot, löschbar (Produktcode ohne Aufrufer):** `wmoToWIconKind` (weatherUtils.ts, nur eigener Test), `ForecastDataPoint` (types.ts, keine Nutzer), `FALLBACK_TEMPLATES` (account/+page.server.ts, API liefert Vorlagen; Fallback streichen), `weatherSummary` (cockpitHelpers.ts, nur Löschnachweis-Tests), `INDICATOR_MAP`/`CATEGORY_*`/`METRIC_PRIORITY` und zugehörige Altfunktionen in metricsEditor.ts (Nutzer prüfen: ltChannels.ts, tripActiveMetricNames.ts importieren daraus).
- **Lebendig, Wissen gehört in den Katalog:** `DEFAULT_DAILY_SUMMARY_METRICS` (mailInhaltZustand), `GRUPPEN_FOLGE` + `HINWEIS_IDS` (ampelModell), `DERIVED_METRIC_RULES` (metricsEditor → ampelModell/wetterZustand/ampelSchreiben; Python-Quelle `_DERIVED_METRIC_RULES` in loader.py existiert), `ROUTE_ZEILEN_TEXT`/`ROUTE_METRIC_DEFS`/`FRONTEND_EXCLUDED_CATALOG_IDS` + thunder_level-Migration (corridorEditorState).
- **Reine Darstellung:** `WIcon.svelte` (2 Verzweigungen → Map Art→SVG), `AlertRow` TONE_MAP/KIND_MAP (Symbol je Zustand, kein Metrik-Wissen; Scanner-Treffer durch Umformung ohne Kennungs-Liste lösbar), `_design-system` (WICON_KINDS, beispieldaten.ts: Galerie/Demo).

**Alternativen:** (1) Alles in einem Zug: sprengt die Grenze (>5 Dateien, >250 Zeilen, Frontend + Python-Katalog + API). (2) Scanner-Muster lockern: verboten (Ratsche darf nur schrumpfen, ADR-0127). (3) **Empfohlen: in drei Scheiben schneiden**, je eigenes Issue im Epic #3825.

**Empfohlene Scheiben:**
- **S-A Totes löschen** (weatherUtils, cockpitHelpers, types, FALLBACK_TEMPLATES, tote metricsEditor-Teile samt Tests): ~11 Funde (SCHWELLE 3, LISTE ca. 9–10). Risiko niedrig.
- **S-B Katalogfelder über `/api/metrics`** (Tages-Summe-Vorbelegung, Gruppenfolge, Hinweis-Ids, abgeleitete Kinder-Metriken; Python-Katalog + API-Vertrag `api_contract.md` + Frontend-Verbraucher): ~8 Funde. Risiko mittel (Vertrag, Mail/SMS-Pfade unberührt, Zwei-Nutzer-Test nicht nötig, da Katalog nutzerunabhängig).
- **S-C Darstellung & Demo** (WIcon, AlertRow, corridorEditorState-Reste, _design-system): ~8 Funde. Risiko niedrig bis mittel (sichtbare Oberfläche → UI-Test, Vorher/Nachher unverändert).

**Offene technische Entscheidungen (Tech Lead, keine PO-Frage):** Demo-Seiten `_design-system`: Daten per Fixture aus generiertem Katalog-JSON statt Kennungs-Listen im Code; Altbestand in metricsEditor.ts löschen statt migrieren.

**Risiko:** Mittel (Katalog-Vertrag, viele Verbraucher). Nach jeder Scheibe `hoechststand` in JSON und Ratsche-Test senken.
