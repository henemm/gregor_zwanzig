# Kontext: Ausnahmeliste Frontend, Scheibe B „Katalogfelder“ (#4020, Teil von #3825/#3260)

Vorgänger: Scheibe A (`docs/context/ausnahmeliste-frontend-null.md`, Spec `docs/specs/modules/ausnahmeliste_frontend_null_scheibe_a.md`,
PR #4119, live 390b0f95c): Totes gelöscht, Frontend 35 auf 21 Funde, Höchststand 44.

**Ziel Scheibe B:** 10 Funde weg, `hoechststand` in `tests/unit/ein_katalog_ausnahmen.json` und `HOECHSTSTAND` in
`tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` von 44 auf 34. ADR-0127 Nr. 3: Frontend bezieht Metrik-Wissen
**ausschließlich über die API** aus dem Katalog (generierte JSON-Dateien wie `$lib/generated/*` sind vom Scan ausgenommen,
widersprechen aber dem Wortlaut „über die API“ → nur als begründete Alternative).
Scheibe C (AlertRow, WIcon, corridorEditorState, `_design-system`; 11 Funde) bleibt eigener Workflow.

## Fundstellen (Scanner `tests/helpers/katalog_verarbeitung_scan.py`, Stand 44)

| Konstante | Datei | Funde | Lebende Leser | Katalog-Quelle in Python |
|---|---|---|---|---|
| `CATEGORY_ORDER` (temperature, wind, precipitation, atmosphere, winter) | trip-detail/metricsEditor.ts Z14 | 1 | `selectTableColumns` → `shared/trip-metrics/tripActiveMetricNames.ts` (Trip-Hub, Katalog aus `routes/trips/[id]/+page.server.ts`) | keine Konstante; **`/api/metrics` liefert die Kategorien bereits in genau dieser Folge** (Einfügereihenfolge von `get_all_metrics()`, geprüft) |
| `DERIVED_METRIC_RULES` (6 Kind→Elter) | metricsEditor.ts Z187 | 6 | `ampelModell.mitAbgeleiteten`/`auswahlMitAbgeleiteten` (→ `AUSWAHL_ABLEITUNG`), `wetterZustand.mitgelaufeneKinder`, `ampelSchreiben.kinderAusdruecklich`; in metricsEditor selbst `deriveMissingChildMetrics`, `moveWithDerivedChildren` | `metric_catalog.ABGELEITETE_GROESSEN` (#4096), gleiche Paare, gleiche Reihenfolge; `metric_format.abgeleitete_groessen()` |
| `DEFAULT_DAILY_SUMMARY_METRICS` (precipitation, wind, visibility, thunder) | shared/mailInhaltKonstanten.ts Z7 | 1 | `mailInhaltZustand.ladeMailZustand` → nur `trip-new/tripNewLogic.ergaenzeStandardwerteReportConfig` („Mit Standardwerten speichern“, #2521 S3 AC-6) | `metric_catalog.TAGES_SUMME_GRUNDAUSWAHL`; Python-Modell setzt denselben Default bei fehlendem Feld (`models.py:1011`) |
| `GRUPPEN_FOLGE` (temperature, wind, precip_thunder, sky_visibility, snow_height) | shared/wetter-tab/ampelModell.ts Z58 | 1 | `zeilenGruppen` (Reiter Wetter, Trip und Orte) | `metric_catalog.WETTER_GRUPPEN` (identisch); je Metrik kommt `group` + `rang` schon über `/api/metrics` |
| `HINWEIS_IDS` (12 Metriken) | ampelModell.ts Z208 | 1 | `hinweisSchluessel` → `untertitel` | keine; die Menge = genau die Schlüssel `wetter.hinweis.<id>` in `i18n/messages/{de,en}/wetter.json` (ohne `ueber_ortshoehe`) |

**Toter Rest (per grep, ohne Produktaufrufer außer Tests):** `deriveMissingChildMetrics`, `moveWithDerivedChildren` in metricsEditor.ts
(Tests: `trip-detail/kindmetriken_ableitung_und_mitnahme.test.ts`, `metricsEditor.test.ts`). Löschen wie in Scheibe A.

## Mechanismen und Verträge

- `GET /api/metrics`: Python `api/routers/config.py::get_metrics`, Antwort **Objekt Kategorie → Liste von Einträgen**; Go reicht
  ungeprüft durch (`internal/router/router.go:288`, Proxy, kein DTO). Felder je Eintrag u. a. `group`, `rang`, `trip_default_rank`
  (aus `reiter_wetter_eigenschaften`). Muster für neue Felder: je Eintrag (wie `trip_default_rank`, `threshold_relative`), weil
  ein Feld auf oberster Ebene von Lesern wie `selectTableColumns` (iteriert `Object.keys`) als Kategorie gelesen würde.
- Vertrag `docs/reference/api_contract.md` (Tabelle Z285, Abschnitt „GET /api/metrics“ ab Z2404) muss neue Felder führen.
- Frontend-Lader: `shared/wetter-tab/wetterTabLaden.ts::ladeWetterDaten` → `eigenschaftenAusKatalog` → `MetrikEigenschaften`
  (Typ in ampelModell.ts); Trip-Hub: `routes/trips/[id]/+page.server.ts` (fail-soft); Orte: `compareMetricCatalogLoader.ts`.
- Trip-Anlegen hat beim „Mit Standardwerten speichern“ **keinen Katalog geladen** (reine Funktion auf report_config).

## Risiken

- **Signaturen der Ableitungsfunktionen:** `mitAbgeleiteten`, `auswahlMitAbgeleiteten`, `kinderAusdruecklich`, `mitgelaufeneKinder`
  sind reine Funktionen ohne Katalog-Parameter (20 Aufrufstellen inkl. `AUSWAHL_ABLEITUNG`/`ABWAHL_MIT_KINDERN`). Katalog-Regeln
  hineinzureichen ist der größte Eingriff; Reihenfolge der Ableitung muss erhalten bleiben (Kinder direkt hinter dem Elter, #3047 p5c, #3363).
- **Tages-Summe-Vorbelegung:** Ersatz entweder über ein Katalogfeld (Lader im Anlege-Weg nötig) oder durch Weglassen des Felds
  (Python-Default greift) — Letzteres ändert den gespeicherten Blob (Vertrag #2521 AC-6 „alle Felder geschrieben“) → prüfen.
- **Hinweis-Ids:** Frontend-eigene Regel „Schlüssel existiert im Textkatalog“ wäre ohne API, aber i18n-Modul hat heute keine
  Existenzabfrage (`tr`, `trFor`, `trn` nur); Alternative Katalogfeld `hat_hinweis`.
- Sichtbares unverändert: Reiter Wetter (Gruppenfolge, Untertitel, Kinder-Mitnahme), Trip-Hub-Metriknamen, Anlege-Standard.
  Mail/SMS/Telegram-Pfade unberührt. Katalog nutzerunabhängig → kein Zwei-Nutzer-Test nötig.
- Grenzen: 4 Frontend-Dateien + metric_catalog/config.py + api_contract → knapp an 4–5 Dateien App-Code; ggf. zweiteilen
  (B1 Ableitung, B2 Gruppen/Hinweise/Tages-Summe/Kategorien).

## Betroffene Tests (Auswahl)

`trip-detail/metricsEditor.test.ts`, `trip-detail/kindmetriken_ableitung_und_mitnahme.test.ts`,
`shared/wetter-tab/__tests__/p15_abweichung_abgeleitete_kinder.test.ts`, `e3_trip_altformat_metrics.test.ts`,
`was_steht_wo_mitspeichern*.test.ts`, `wetterTabDaten.ts` (Testkatalog), `compareDefaultOrder2989.test.ts`,
Python: `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py`, API-Tests zu `/metrics`.

## Alt-Specs

`epic_138_174_178_metriken_ui` (CATEGORY_ORDER), `bug_2454_kurzform_gefuehlte_temperatur` (DERIVED_METRIC_RULES),
`feat_2794_s3a_teil3_wetter` (GRUPPEN_FOLGE, Untertitel), `feat_2913`/Mockup Fassung 3 (HINWEIS_IDS), #2521 S3 (Standardwerte), #4096 (Katalogquellen).

## Analysis

### Zuschnitt (Tech-Lead-Entscheidung, 2026-12-27)

Alle 10 Funde in einer Lieferung ergäben ≥9 App-Dateien und 250–350 Zeilen (Grenze 4–5 Dateien, ±250). Daher zwei Scheiben:

- **B1 (dieser Workflow): `CATEGORY_ORDER`, `GRUPPEN_FOLGE`, `HINWEIS_IDS`, `DEFAULT_DAILY_SUMMARY_METRICS`** — 4 Funde,
  `hoechststand`/`HOECHSTSTAND` **44 → 40**. Keine neue API, kein Python-Code.
- **B2 (eigener Workflow danach, unter #4020): `DERIVED_METRIC_RULES`** — 6 Funde, 40 → 34, plus Löschen des toten
  `deriveMissingChildMetrics`/`moveWithDerivedChildren`. Variante (e): Katalogfeld je Kind-Eintrag (Elter + Ableitungsfolge),
  Regeln im `WetterStand`/Speicher-Eingabe getragen statt als neuer Parameter in ~20 Aufrufstellen. Ableitung aus `rang`
  scheidet aus: Ableitungsfolge (`ABGELEITETE_GROESSEN`) ≠ `rang`-Folge, das würde die Folge im gespeicherten `metrics[]` ändern.
- Scheibe C unverändert (11 Funde).

### B1 je Fund (alle belegt)

| Fund | Ersatz | Beleg |
|---|---|---|
| `CATEGORY_ORDER` (metricsEditor.ts:14) | `selectTableColumns` nimmt `Object.keys(catalog)` (Folge der API) | `get_metrics()` liefert `['temperature','wind','precipitation','atmosphere','winter']` (ausgeführt) |
| `GRUPPEN_FOLGE` (ampelModell.ts:58) | Gruppenfolge = Gruppen nach kleinstem `rang` ihrer Metriken (aus `eig`, kommt schon über `/api/metrics`); ohne `rang` Rückfall auf Erstauftreten | aus echter Antwort berechnet = `WETTER_GRUPPEN` (ausgeführt); `_REITER_WETTER` nach Gruppen geordnet, `rang = enumerate` (metric_catalog.py:1824-1855) |
| `HINWEIS_IDS` (ampelModell.ts:208) | Existenz des Textschlüssels `wetter.hinweis.<id>` im deutschen Textkatalog; neue kleine Abfrage im i18n-Modul (`index.ts`) | genau 12 Metrik-Schlüssel + `ueber_ortshoehe` (keine Metrik-Id, fällt von selbst heraus) in de und en (je 13). **Eine** Quelle (der Text) statt Liste; Alternative Katalogfeld `hat_hinweis` verworfen, weil sie eine zweite Liste in Python + Paritätstest erzeugt |
| `DEFAULT_DAILY_SUMMARY_METRICS` (mailInhaltKonstanten.ts:7) | „Mit Standardwerten speichern“ schreibt `daily_summary_metrics` nicht mehr, wenn es fehlt; Python setzt denselben Default | `loader.py:711-712` `rc_data.get("daily_summary_metrics", tages_summe_grundauswahl())`, `models.py:1078`; Go liest das Feld nicht; einziger Leser `ladeMailZustand` ← `ergaenzeStandardwerteReportConfig` (kein Svelte-Leser). Falle: nie leere Liste schreiben (hieße „keine Kennzahlen“); gesetzte Werte bleiben |

**ADR-Konformität:** ADR-0127 Nr. 3 erfüllt ohne generierte Datei (ADR-0045-Weg nicht nötig). Kein neues ADR.

### Dateien (App-Code)

`trip-detail/metricsEditor.ts`, `shared/wetter-tab/ampelModell.ts`, `i18n/index.ts`, `shared/mailInhaltKonstanten.ts`,
`shared/mailInhaltZustand.ts`, `trip-new/tripNewLogic.ts` = **6 Dateien, ca. +20/−35 Zeilen**; zwei davon verlieren nur Zeilen.
Bewusst eine Datei über der Richtgröße: Aufteilen in eine weitere Mini-Scheibe kostete einen ganzen Durchlauf für 3 Zeilen;
Risiko gering (netto Löschung, kein Datenmodell-, kein API-Wechsel). Ratsche: `tests/unit/ein_katalog_ausnahmen.json`,
`tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py`.

### Anzupassende Tests

`metricsEditor.test.ts` (selectTableColumns), `ampelModell.test.ts` (eigene GRUPPEN_FOLGE-Kopie :41/:266, Testkatalog braucht
`rang`), `fix2955_metrik_inhalte.test.ts`, `nicht_im_briefing_kontextkatalog.test.ts`, `fix2913_metrikliste_mockup.test.ts`
(liest `HINWEIS_IDS`), `mail_inhalt_konstanten.test.ts`, `mail_inhalt_zustand.test.ts`,
`standardwerte_payload_paritaet_trip.test.ts` (:64/:106 erwarten Feld), `trip_anlegen_zustellung_verdrahtung_3332.test.ts`,
`trip_pfad_ohne_altfelder_3297.test.ts`, `rework_3020_defaults_gleich_auslieferung.test.ts`. Neu: Nachweis, dass ein ohne
Feld gespeicherter Trip in Python die Grundauswahl Regen/Wind/Sicht/Gewitter ergibt.

### Risiko

**Niedrig.** Nichts Sichtbares ändert sich (Reiter Wetter: Gruppenfolge, Untertitel; Trip-Hub-Spalten; Mail-Tages-Summe nach
„Mit Standardwerten speichern“). Katalog nutzerunabhängig → kein Zwei-Nutzer-Test. Keine Vorschau nötig (nichts Sichtbares).
Nebenbefund: Kopfkommentar `tests/tdd/test_2955_wetter_metrik_inhalte.py:12` („liefert kein Feld rang“) widerspricht den Tests
darunter — veralteter Kommentar, im Zug korrigieren (Test-Datei).

### Alternative

(c) generiertes JSON nach ADR-0045 für alle 10 Funde (~50 Zeilen, null Signaturwechsel) — würde den Scanner formal grün machen,
ist aber gegen ADR-0127 Nr. 3 („ausschließlich über die API“) eine Umgehung; kippen würde dafür ADR-0127 Nr. 3 (neues ADR).
