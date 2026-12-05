
# API Contract — Gregor Zwanzig

**Updated:** 2026-09-25 (Issue #2412, Sammel-Issue #2153 Scheibe S4b,
`feat-2153-s4b-sms-kontingent-anzeige` — macht den von S4a (Commit `fc6afefd`) durchgesetzten
täglichen SMS-/Premium-SMS-Zählerstand erstmals für den Nutzer sichtbar. Neuer interner
Lesepfad: Python-Core `GET /api/_internal/sms/daily-usage` (`api/routers/internal.py`, ruft
neue Funktion `sms_daily_limit.get_daily_usage(user_id, now)` auf) hinter neuer Go-Proxy-Route
`GET /api/auth/sms-daily-usage` (`internal/handler/sms_daily_usage.go`, `user_id` strikt aus
Auth-Kontext, Fail-Soft `204` statt Fehler bei nicht erreichbarem Python-Core). `/account`
zeigt daraufhin je Kanal (SMS/Premium-SMS) den Stand „3 von 10", Zeile bleibt bei `limit <= 0`
ausgeblendet (`shouldShowSmsUsageRow`, `frontend/src/lib/utils/smsDailyUsageHelpers.ts`).
Reiner Lese-/Anzeige-Pfad ohne neue Zähler-Semantik — S4a bleibt alleinige
Durchsetzungsinstanz, kein neues ADR. Details Section 0.5 Endpunkt-Inventar, Spec
`docs/specs/modules/sms_daily_usage_anzeige.md`);
2026-09-22 (Issue #1895 Scheibe S2, `feat-1895-s2-kanal-leser` —
`alert_metric_channels` (S1, s. Abschnitt unten) bekommt seinen ersten Leser: Δ-Änderungsalarme
lösen den Versand-Kanalsatz jetzt je AUSGELÖSTER Metrik auf (roher Summary-Key → Katalog-
`metric_id` über `metric_catalog.metric_and_aggregation_for_field`, Wählbarkeits-Tie-Break),
Vereinigung über alle ausgelösten Metriken einer Meldung; eine eintragslose oder mehrdeutig
aufgelöste Metrik erbt weiterhin den bisherigen Kanalsatz (Regel-Union bzw. Abo-weit) statt die
Vereinigung zu verkleinern. Beim Ortsvergleich geschieht das je Ort in der Ortsschleife — zwei
Orte desselben Alarmlaufs können dadurch unterschiedliche Kanalsätze bekommen. Regen-/Nowcast-
Alarme und amtliche Warnungen bleiben strukturell metrikfrei und unverändert (Abo-weiter Satz
bzw. Regel-Union, je nachdem, was vor dieser Scheibe galt). Migration beim Laden (Python) kopiert
`alert_rules[].channels` aktivierter Regeln mit nicht-leerer Kanalliste in
`alert_metric_channels` (Read-Modify-Write mit Merge — ein bereits persistierter Eintrag gewinnt,
`alert_rules` selbst bleibt unverändert bestehen). **Verhaltensänderung für Bestandsnutzer**
(bewusst, PO-freigegeben): ein Alarm, der nach der Migration nur eine migrierte Metrik auslöst,
erreicht danach nur noch deren Regel-Kanäle statt der bisherigen regelübergreifenden Union.
Details Abschnitt „alert_metric_channels" unten, ADR-0077, Spec
`docs/specs/modules/alert_metric_channels.md`);
2026-09-18 (Issue #2285, `fix-2285-compare-put-merge-kernel` —
ein Merge-Kernel `applyComparePresetPatch` (`internal/handler/compare_preset.go`)
ersetzt die beiden bisher unabhängigen Merge-Implementierungen von
`PUT /api/compare/presets/{id}` (dediziert, ~170 Zeilen Feldrettung entfallen)
und `PUT /api/briefings/{id}?kind=vergleich` (Umgehungsweg); zusätzlich bekommt
`GET /api/briefings/{id}?kind=route` Sperre und `ETag`, symmetrisch zum
`vergleich`-Zweig und zu `GET /api/trips/{id}`. Trip-PUT bleibt unverändert
(Pointer-DTO, Tech-Lead-Entscheidung). Kein neues ADR (reine Konsolidierung
innerhalb ADR-0023). Details Abschnitt „Nebenläufigkeit: `ETag` / `If-Match`"
unten, Spec: `docs/specs/modules/fix_2285_compare_put_merge_kernel.md`);
2026-08-22 (Issue #2050 Scheibe S6, `feat-2050-s6-protokoll-vorwarnzeit` —
`WeatherSnapshotService.load_dated()` bekommt additiven keyword-only Parameter
`segment_fetched_at: bool = False`; datierte Snapshot-Segmente tragen additiv ihren eigenen
`fetched_at`-Wert. Rein Python-intern, keine Go-/Frontend-Änderung, keine neue Route. Details
Abschnitt „WeatherSnapshotService — Dated Snapshot Storage (Issue #747)", Spec:
`docs/specs/modules/alarm_protokoll_vorwarnzeit.md`); 2026-08-22 (Issue #2049, `fix-2049-vorschau-einfach` — neues Sibling-Feld
`display_config.outlook_metric_formats: Record<string, boolean>` neben `outlook_metrics`
macht den bis dahin wirkungslosen Roh/Einfach-Umschalter im 3-Tages-Ausblick wirksam:
`true` = Wortstufe/Symbol, fehlend/`false` = Rohzahl (harter Default, unabhängig von
`default_format_mode`). Fähig sind zehn Größen (`OUTLOOK_FRIENDLY_CAPABLE`), darunter drei
neue Wortskalen (Regenwahrscheinlichkeit, Sonnenstunden, Niederschlag-Tagessumme). Keine
Go-Struct-Änderung nötig (`DisplayConfig` schemalos). Details Abschnitt „Compare Presets"
(`outlook_metric_formats`), Spec: `docs/specs/modules/fix_2049_ausblick_darstellungsform.md`);
2026-08-21 (Issue #2036, `fix-2036-alarm-kilometer` — neues optionales Waypoint-Feld
`distance_from_start_km` (Go **und** Python), gemessene GPX-Wegstrecke ab Etappenstart; steuert
die Alarm-Kurzform-Ortsangabe (`km A-B` statt Segment-Kennung, nur bei belastbarer Messung).
Details Abschnitt „Waypoint DTO" und Changelog-Eintrag unten. Spec:
`docs/specs/modules/fix_2036_alarm_kilometer_ortsangabe.md`); 2026-08-20 (Issue #1848 Scheibe A2, `feat-1848-a2-outlook-kennungen` — `display_config.outlook_metrics` speichert die **Kennung** statt des Paars aus Größe und Auswertung: `["temperature", "gust"]` statt `[{"metric_id": "temperature", "aggregation": "max"}, ...]`. Damit verliert der 3-Tages-Ausblick sein eigenes, viertes Vokabular; welche Auswertungen eine Kennung zeigt, leitet der Katalog ab (`compare_outlook_metric_ids.derived_aggregations()`). **Die Paar-Altform bleibt dauerhaft lesbar** (Bestandsdaten, kein Migrationslauf) — zwei Paare derselben Größe werden beim Laden zu EINEM Eintrag; geschrieben wird sie nicht mehr. Zweite Änderung am Vertrag: der **Trip** ist seit ADR-0055 / #1720 S1 neben dem Ortsvergleich schreibende Fläche, beide über dieselbe geteilte Komponente `CompareOutlookLayoutControls.svelte`; deren Auswahlliste zeigt jetzt einen Eintrag je Größe statt getrennter Kästchen für Minimum und Maximum. Drei-Werte-Semantik unverändert, mit einer Klarstellung: eine gefüllte, aber vollständig unauflösbare Auswahl liefert `None` (die sieben festen Spalten) und **nicht** `[]` (Block aus) — unauflösbar ist nicht dasselbe wie bewusst geleert. Keine Go-Änderung (`display_config` bleibt ein opakes Blob mit flachem Merge). Spec: `docs/specs/modules/feat_1848_a2_ausblick_kennungen.md`); 2026-08-14 (Issue #1756 — Send-Idempotenz-Lock: `POST /api/trips/{trip_id}/send`
lehnt einen zweiten Sendeversuch für denselben `(user_id, trip_id, report_type)`-Schlüssel,
während ein erster noch läuft, jetzt mit neuem Statuscode 409 ab statt einen echten
Doppelversand auszulösen (Prozess-lokaler `threading.Lock`, keine Persistenz); Go-Proxy-Timeout
in `SendTripReportProxyHandler` von 120s auf 300s angehoben, da der reguläre Erfolgsfall durch
den vollständigen Mehrtages-Ausblick 3–4 Minuten dauern kann. Details Section 14.5, Spec
`docs/specs/modules/fix_1756_send_idempotenz_lock.md`); 2026-08-11 (Issue #1719 Scheibe S3, `fix-1719-s3-aus-ist-ein-zustand` — die
Live-Vorschau „So kommt es an" ist auf PO-Entscheid ersatzlos entfernt:
`WeatherV2MailPreview.svelte` (der einzige Live-Konsument des unten beschriebenen
`/api/_validator/sms-fidelity-preview`) ist gelöscht, ebenso `trip-detail/smsFidelityPreview.ts`.
Der Endpoint selbst bleibt registriert, ist damit aber **toter Code** — nicht Teil dieser
Scheibe, s. `docs/specs/modules/fix_1719_s3_aus_ist_ein_zustand.md` „Known Limitations". Der
darunterstehende #923b-Eintrag beschreibt entsprechend nur noch den historischen Stand);
2026-08-06 (Issue #923b, `fix-923b-wire-live-sms-preview` — Korrektur zu #923:
der am selben Tag gebaute Endpoint `POST /api/_validator/sms-fidelity-preview` war korrekt,
aber gegen tote Komponenten verdrahtet (`ChannelFidelitySMS.svelte`, `ChannelPreviewCard.svelte`
— nie von einer Route importiert, nur über den Organisms-Barrel erreichbar). Live konsumiert
wurde der Endpoint ab #923b, über `WeatherV2MailPreview.svelte`
(`frontend/src/lib/components/shared/weather-metrics-tab/`, eingebunden in
`WeatherMetricsTab.svelte`), bei `context==='route'`. Bei `context==='vergleich'`
(Ortsvergleich-Editor) blieb die SMS-Kachel bewusst ausgeblendet — kein Aufruf. Die fünf toten
Komponenten wurden gelöscht. Spec: `docs/specs/modules/fix_923b_wire_live_sms_preview.md`);
2026-08-06 (Issue #1461 Scheibe S3b-2b, `feat-1461-s3b2b-compare-kanal-schwelle` —
`alert_channel_thresholds` (s. S3b-2a-Eintrag darunter) gilt jetzt auch für **Ortsvergleiche**:
dasselbe additive Geschwisterfeld (`AlertChannelThresholdsConfig`, kein neuer Typ) auf
`ComparePreset`, gleicher zweistufiger Datenverlustschutz (Objekt- **und** Feld-Ebene), gleiche
zwei Schreibwege (`PUT /api/compare/presets/{id}` und `PUT /api/briefings/{id}?kind=vergleich`).
Zusätzlich zwei Verhaltensänderungen: der Compare-Regenradar-Alarm ging bisher hart verdrahtet
nur per E-Mail raus (unabhängig vom Telegram-/SMS-Opt-in) — jetzt über denselben Kanal-Resolver
wie die anderen beiden Compare-Alarmwege. Und der `!`-Warn-Block-Filter des Compare-SMS-/
Telegram-**Berichts** (nicht der Alarm-Versand) geht von der festen `MIN_SMS_LEVEL`-Schwelle auf
die Startschwelle über (Stand 2026-08-05: „gering“ für alle Kanäle; seit 2026-11-28 Vorbelegung je Kanal, SMS „mittel“, ADR-0131; s. Abschnitt „alert_channel_thresholds" unten). Details ADR-0046,
Spec `docs/specs/modules/feat_1461_s3b2b_compare_kanal_schwelle.md`);
2026-08-06 (Issue #923, `fix-923-sms-fidelity-backend` — neuer zustandsloser
Endpoint `POST /api/_validator/sms-fidelity-preview` (Python-Core `api/routers/validator.py`)
hinter neuer Go-Proxy-Route (`internal/router/router.go`, `SmsFidelityPreviewProxyHandler` in
`internal/handler/proxy.go`): Browser → Go-API (`AuthMiddleware` greift, aber **kein**
`user_id`-Durchreichen an den Python-Core, da zustandslos/beispielwertbasiert wie
`alert-preview`/`compare-email-preview`) → Python-Core. Löst die Metrik-Editor-SMS-Vorschau
(`ChannelFidelitySMS.svelte`, `ChannelPreviewCard.svelte`) von einer hartcodierten
TypeScript-Simulation (`SMS_TOK`/`smsRender`) ab, analog zur bereits umgesetzten
Alert-Vorschau (#918, ADR-0011). Spec: `docs/specs/modules/fix_923_sms_fidelity_backend.md`); 2026-08-05 (Issue #1461
Scheibe S3b-2a, `feat-1461-s3b2-kanal-schwelle` — neues
additives Geschwisterfeld `alert_channel_thresholds` auf `Trip` (`AlertChannelThresholdsConfig`,
je Kanal `"LOW"`/`"MODERATE"`/`"HIGH"`, Startwert damals `"LOW"` für alle, heute Vorbelegung je Kanal, ADR-0131): stellt je Alarm-Kanal (E-Mail ·
Telegram · SMS) ein, ab welcher Dringlichkeit eine ausgelöste Alarm-Meldung diesen Kanal
erreicht. Bewusst **neben** `alert_channels`, nicht darin — Top-Level-`nil`-Erbe **und**
Feld-Level-Merge innerhalb des Unterobjekts (fehlender Kanal-Key im PUT-Body bewahrt dessen
Bestandswert). Betraf zunächst ausschließlich **Trips**; der Ortsvergleich zog mit S3b-2b nach
(s. Eintrag darüber). Details Abschnitt „alert_channel_thresholds (Issue #1461 S3b-2a)“, ADR-0046,
Spec `docs/specs/modules/feat_1461_s3b2a_kanal_schwelle.md`); 2026-08-04 (Issue #1461 Scheibe S3a, `feat-1461-s3a-kanal-dringlichkeit` — die
Antworten von `GET /api/cockpit/status` (Feld `alerts[]`) und `GET /api/archive/stats`
tragen je Alarm-Eintrag weiterhin ein Feld `severity` — **Form unverändert, Bedeutung
korrigiert:** `severity` wird jetzt aus den tatsächlich vorliegenden Werten **abgeleitet**
(`src/services/alert_urgency.py`) statt konstant gesetzt. Vorher schrieb Radar/Nowcast
immer `"HIGH"`, eine amtliche Warnung immer `"MODERATE"` — unabhängig vom Sachverhalt
(leichter Nieselregen in 19 Minuten stand als `HIGH` im Protokoll, eine rote amtliche
Unwetterwarnung als `MODERATE`). Amtliche Warnung: `OfficialAlert.level` über die
bestehende Abbildung `hazard_symbols.LEVEL_LETTERS` ({2:"L"→LOW, 3:"M"→MODERATE,
4:"H"→HIGH}, unbekannte Stufe konservativ → `HIGH`, nie leiser als die Wirklichkeit);
Radar: konvektiv oder starker Regen → `HIGH`, mäßiger Regen → `MODERATE`, leichter →
`LOW`; Vorhersage-Änderung bleibt inhaltlich unverändert (weiterhin über
`DeviationAlertEngine._highest_severity()`). Werden mehrere Quellen im selben Lauf in
einem Eintrag gebündelt (z.B. Δ-Änderung + amtliche Warnung, mehrere Orte im
Ortsvergleich), gewinnt die höchste beteiligte Dringlichkeit (`highest_urgency()`).
**Keine Versand-Wirkung:** kein Alarm wird anders gesendet, weder ob noch über welchen
Kanal noch wann; `AlertCountByTrip()` und die Cockpit-Kachel „Alarme · letzte 24h" zählen
unverändert nur `entries` (D4 aus #1459 bleibt gewahrt) — einzige nutzersichtbare Wirkung
ist die Farbe des Alarm-Punkts im Cockpit (`frontend/src/routes/+page.svelte:400-404`),
die jetzt zum tatsächlichen Sachverhalt passt statt dagegen. Spec:
`docs/specs/modules/feat_1461_s3a_alarm_dringlichkeit.md`); 2026-08-04 (Issue #1457 S2c, `feat-1457-s2c-icon-eu-luekenfueller` — DWD ICON-EU (~6,5 km) schließt die Landkarte der Gewittersignal-Beschaffung: neuer Provider `DwdEuDirectProvider` (`src/providers/dwd_eu.py`, registriert als `eu_direct`) liefert Blitzpotenzial (`lpi_con_max`, extern verifiziert gegen `opendata.dwd.de`) für alle europäischen Orte, die weder Météo-France (FR/Korsika, S2a) noch ICON-D2 (DE/Alpen/Österreich, S2b) abdecken. **Kein neues Feld** — `lightning_potential_lpi_jkg` wird jetzt aus zwei Quellen befüllt (ICON-D2 für DE/Alpen/AT, ICON-EU für den Rest), unterscheidbar über die Position, nicht über das Feld. Neue Catch-all-Zeile `EU_REST` (first-match-wins, letzte Zeile) in `providers/thunder_routing.py`. **Kein Hagel-Signal bei ICON-EU** — `hail_potential_grau_gsp` bleibt für Rest-Europa dauerhaft `None`, beabsichtigt. Fehlwert-Behandlung unterscheidet sich von ICON-D2: ICON-EU trägt **keinen** festen Sentinel (9999.0 gilt dort nicht), stattdessen wird die Fehlwert-Markierung der GRIB2-Antwort selbst geprüft. `thunder_enrichment.py` und `models.py` unverändert — nutzt die bestehende S2b-Struktur (Signal-Key `"lpi"`) direkt weiter. Damit ist #1457 (Konzept #1419 Schritt S2) vollständig. Spec: `docs/specs/modules/feat_1457_s2c_icon_eu_luekenfueller.md`);; 2026-08-04 (Issue #1474, Folge-Scheibe `fix-1474-gewitterschwelle-cockpit` — zwei
Lücken geschlossen, die die vorherige Scheibe bewusst offen ließ: **(1)** Drei Stellen
beantworteten bisher getrennt, ab welcher Gewitter-**Stärke** gemeldet wird (SMS-Kürzel `TH:`
folgte der pro Trip einstellbaren `MetricConfig.sms_threshold`, Mail-Trend-Block und
Mail-Prosa-Satz „Gewitter ab HH:00" hingen fest an `1.0` bzw. `ThunderLevel.MED`) — alle drei
lesen jetzt dieselbe Erwähnungsschwelle; Standard bleibt `1.0` („ab leicht"), SMS/Trend-Block
bit-identisch, der Prosa-Satz meldet künftig schon ab „leicht" statt erst ab „mittel". Toter,
seit #795 nie gelesener Parameter `thresholds` (befüllt mit `mc.alert_threshold`, ADR-0043-fremde
Achse) an `_pill_for_metric()`/`build_metrics_summary_pills()` entfernt, ersetzt durch
`sms_mention_thresholds` (aus `mc.sms_threshold`). **(2)** `GET
/api/_internal/trips/{trip_id}/stages-weather` (Section 23): das `risk`-Feld unterscheidet jetzt
„kein Risiko erkannt" (weiterhin `green`) von „mindestens ein Risiko, auch nur Stufe leicht"
(neu `yellow`, vorher fälschlich ebenfalls `green` — `get_max_risk_level()`s eigener
`RiskLevel.LOW`-Fallback bei leerer Risikoliste verdeckte den Unterschied). `MODERATE`/`HIGH`
bleiben unverändert `yellow`/`red`. **Bewusst keine vierte Farbe** — weiterhin nur
`green`/`yellow`/`red`/`null`, kein API-Vertragsbruch. Frontend (`WeatherMetricsTab.svelte`)
bekommt zusätzlich korrekte Beschriftung der Gewitter-Schwellen-Knöpfe: `Leicht→1.0` /
`Mittel→2.0` / `Hoch→3.0` statt der seit der #1474-Ordinalverschiebung falschen `MED→1.0` /
`HIGH→2.0` (Bestandsdaten unberührt, Zuordnung läuft über den Zahlenwert). Offener Restpunkt:
im Alarm-Editor ist dieselbe Beschriftung weiterhin verschoben — Issue #1488 (geteilte
Wortquelle für Trip, Vergleich und Alarme). Spec:
`docs/specs/modules/fix_1474b_gewitterschwelle_cockpit.md`);; 2026-08-03 (Issue #1457 S2b, `feat-1457-s2b-dwd-alpen` — DWD ICON-D2 liefert ab sofort **Blitzpotenzial** (`lpi`, J/kg) und **Hagel-Potenzial** (`grau_gsp`, Akkumulation) für Deutschland/Alpen/Österreich. Zwei neue optionale Felder auf `ForecastDataPoint`: `lightning_potential_lpi_jkg` und `hail_potential_grau_gsp` (jeweils Optional[float]). **Bewusst getrennt von S2a** (Météo-France Blitzdichte): DWD liefert ein Potenzial (Energiegröße in J/kg, Messwerte ~88), Météo-France eine Dichte (Blitze je Fläche/3h, Messwerte ~0,1–0,2) — verschiedene Größen, verschiedene Skalen. Befüllung über `providers/dwd.py::fetch_thunder_signals_named()`, angehängt im gemeinsamen Weg `providers/thunder_enrichment.py` analog S2a. Zuständigkeitstabelle `providers/thunder_routing.py` erweitert um Eintrag `DE_ALPEN`. Hagel-Akkumulation gegenüber dem Nullpunkt-Lauf gerechnet (Anker-Abruf). Fehlwert-Marker empirisch ermittelt: **9999.0** (NICHT −999.0). `None` heißt **„keine Aussage"**, nie „kein Signal". **Keine Stufenbildung/Ausgabe-Wirkung** in dieser Scheibe — reine Rohdaten. Spec: `docs/specs/modules/feat_1457_s2b_gewitter_dwd_alpen.md`); 2026-08-03 (Issue #1474, `860a3baf` — die Gewitter-**Stärke** `ThunderLevel` wird vierstufig: `LOW` („leicht") besetzt den seit jeher unerreichbaren Token-Platz `L` (`tokens/metrics.LEVELS`); `MED`/`HIGH` behalten Name und Bedeutung, die Render-Skala wird nur **additiv** ergänzt (`{NONE:0, LOW:1, MED:2, HIGH:3}`). Gespeist wird die neue Stufe aus **mehreren** Signalen statt aus einem einzigen Wettercode: Blitzdichte (Météo-France, FR/Korsika) und Gewitterenergie CAPE (überall). Schwellen sind publiziert, nicht gesetzt: Blitzdichte `>0,003` / `>=0,015` aus dem ECMWF Forecast User Guide 8.1.13, CAPE `>=1000 J/kg` aus `risk_thresholds["cape"]["medium"]`. **CAPE deckelt bei „leicht"** und eskaliert nie — es misst verfügbare Energie, kein Ereignis. Neue reine Funktion `output/metric_format.thunder_level_from_signals()` fusioniert je Signal mit **eigener** Schwellentabelle („schärfstes vorhandenes Signal gewinnt", über `max_thunder()`); der DWD-Blitzpotenzial-Pfad (#1457 S2b) dockt dort mit **einer** Tabellenzeile an. Angeschlossen im gemeinsamen Weg `providers/thunder_enrichment.py`. `None` heißt weiterhin **„keine Aussage"**, `NONE` heißt „geprüft, unauffällig" — `_parse_thunder_level(None)` liefert jetzt korrekt `None` statt `NONE`. 🔴 **Die Ordinalskala verschiebt sich** (MED 1→2, HIGH 2→3): `ORDINAL_LEVEL_BOUNDS` (`alert_preset.py`) trägt deshalb jetzt **benannte** `ThunderLevel`-Tupel statt roher Zahlen — ohne diese Umstellung würde die Nutzereinstellung „standard" still schon bei „mittel" alarmieren statt erst bei „hoch". Über vier Adversary-Runden kamen **neun** lokale Kopien derselben Zuordnung ans Licht, drei davon mit Absturz (`trip_report_scheduler.py:1536` KeyError im Briefing-Versand, `trip_command_processor.py:810/904` ValueError bei Telegram `/glance` bzw. Tagesleiste) und drei mit falscher Aussage (u.a. „leicht" → „Starkes Gewitter erwartet"); alle behoben, durchgängig über die geteilten Funktionen. Wächter gegen die zehnte: #1480. Nutzersichtbar: Gewitterstufen heißen jetzt durchgängig deutsch (kein/leicht/mittel/hoch) aus **einer** geteilten Wortquelle `THUNDER_LABEL_DE` statt fünf Kopien — vorher zeigte dieselbe Nachricht teils „mittel", teils „MED". Bestandsdaten unberührt: alle gespeicherten Gewitterwerte sind Namen, keine Ordinalzahlen. Details `docs/specs/modules/feat_1474_gewitter_befund_stufen.md`); 2026-08-03 (Issue #1457 S2a **Fix**, `c33e7b28` — die Blitzdichte wurde beim echten Dienst unter einem Namen abgefragt, den es dort nicht gibt: `LITOTA3` kommt in `GetCapabilities` **0-mal** vor, korrekt ist die ausgeschriebene Form `AVERAGE_LIGHTNING_STRIKE_DENSITY_OVER_3HOURS__GROUND_OR_WATER_SURFACE`. Zusätzlich war der Sicherheitsabstand zur Wahl des GRIB-Laufs mit 3 h zu knapp — der errechnete Lauf war noch nicht veröffentlicht (live: um 09:27Z war der jüngste fertige Lauf 6,5 h alt). **Jeder** Abruf endete damit in 404, lautlos, weil fail-soft korrekt griff; das Feld blieb in Produktion dauerhaft leer. Behoben: Coverage-Konstante korrigiert, **eigener** Sicherheitsabstand `THUNDER_RUN_SAFETY_HOURS=6` nur für die Lauf-Wahl (der Nullpunkt der Stunden-Offsets bleibt der 3-h-Lauf der Grundvorhersage — ein global erhöhter Abstand hätte die Blitzdichte still gegen die Grundvorhersage verschoben), Rückfall auf bis zu zwei ältere Läufe bei 404. Neuer Live-Test `tests/tdd/test_thunder_coverage_name_live.py` prüft den **im Produktivcode stehenden** Namen und den ermittelten Lauf gegen `GetCapabilities` — fängt künftige Umbenennungen, auch für S2b/S2c. **Lehre:** die Kurznamen aus der Konzept-Tabelle in #1419 (`lpi`, `grau_gsp`, `cape_ml`, `DIAG_GRELE`) sind **keine** Abrufnamen; vor jeder Umsetzung gegen `GetCapabilities` des Zielsystems prüfen. Verifiziert in Produktion: 24 Datenpunkte mit Wert statt vorher 0); 2026-08-03 (Issue #1467 Scheibe S1 — Alarm-Protokoll trägt EINE Kennung: `AlertLogEntry` hat statt `trip_id`/`preset_id` jetzt `entity_id` + `entity_type` (`"trip"` | `"compare"`); `trip_id` bleibt nur als optionales Altfeld für Bestandsdateien (`omitempty`). Betrifft die Antworten von `GET /api/cockpit/status` (Feld `alerts[]`) und `GET /api/archive/stats`, dessen `alerts`-Map jetzt nach `"<typ>:<kennung>"` schlüsselt statt nach blosser Tour-Kennung — vorher landeten ALLE Vergleichs-Alarme gemeinsam unter dem leeren Schlüssel `""`. `briefings` bleibt unverändert nach Tour-Kennung geschlüsselt. Bestandsdateien werden NICHT migriert; Go leitet fehlende Felder beim Lesen ab (`entity_id := trip_id`, `entity_type := "trip"`). Spec: `docs/specs/modules/rework_1467_s1_alarm_kennung.md`); 2026-08-02 (Issue #1457 S2a, nachgetragen AC-7…AC-12 — `ForecastDataPoint` bekommt ein neues optionales Feld `lightning_density_per_km2_3h` (Météo-France `LITOTA3`, erwartete Blitzdichte je km² und 3h); befüllt über den **gemeinsamen**, regulären Anreicherungsweg (`providers/thunder_enrichment.py`, hängt im Normalpfad von `OpenMeteoProvider.fetch_forecast`, nicht nur im Totalausfall-Fall), gesteuert über eine **eigene** Zuständigkeitstabelle `providers/thunder_routing.py` (getrennt von `region_routing.py` — Gewitter-Zuständigkeit ist größenabhängig, s. ADR-0041-Muster) und das optionale Protokoll `ThunderSignalProvider` (`providers/base.py`); heute nur `fr_direct` eingetragen. Sammelabruf über mehrere Orte im selben Fenster geht über einen geteilten Zwischenspeicher `providers/thunder_window_cache.py` (Kachelgitter, TTL 600s, Deckel 48 Einträge/32 MiB) — Grund ist das Météo-France-Rate-Limit von 100 Anfragen/Minute pro Konto (s. `docs/reference/decision_matrix.md`). Orte außerhalb des geladenen Fensters bekommen `None`, nicht den Randwert eines fremden Ortes. **Bewusst eigenes Feld** — NICHT zusammengelegt mit dem DWD-Blitzpotenzial: Météo-France liefert eine **Dichte** (Blitze je Fläche/3h, Messwerte ~0,1–0,2), DWD ein **Potenzial** (Energiegröße in J/kg, Messwerte ~88) — verschiedene Größen, verschiedene Skalen. `None` heißt **„keine Aussage"**, nie „kein Gewitter". Details `docs/specs/modules/feat_1457_s2a_blitzdichte_meteofrance.md`); 2026-07-31 (Issue #1435 Etappe E1a-1 — Alarmfähigkeit wird eine Eigenschaft des zentralen Wetter-Namensregisters (`src/app/metric_catalog.py`): neue Felder `alert_metrics`/`change_alert_metric` auf `MetricDefinition`, neuer Resolver `alert_metric_for(metric_id, aggregation)`. `GET /api/metrics` liefert je Auswertung `alert_metric` und je Größe `change_alert_metric` (`null`, wenn keine Alarm-Identität existiert); `GET /api/compare/metrics` liefert an allen 26 Einträgen zusätzlich `alertMetric` (`null` möglich) — `alarmCapable` ist ab jetzt dessen Boolean-Sicht (`alertMetric is not None`) statt einer zweiten, handgepflegten Liste. `compare_alert.py::_SUMMARY_KEY_TO_CATALOG_ID` bleibt das tatsächlich alarmauslösende Modul, unverändert; die Menge bleibt identisch dieselben 10 Compare-Keys — verhaltensneutral. Luftfeuchtigkeit bleibt bewusst unregistriert (Auswertungskette kennt sie nicht, Epic #1374 Invariante 1). Details `docs/specs/modules/feat_1435_e1a_alarmfaehigkeit_register.md`); (Issue #1395 S6 — Nebenlaeufigkeitsschutz jetzt auch fuer Orts-Vergleiche: ETag an GET/PUT auf /api/compare/presets/{id} UND am Umgehungsweg /api/briefings/{id}?kind=vergleich, If-Match-Pruefung an beiden Schreibwegen, geteilte Sperre/Fingerabdruck verhindert dass der eine Weg den anderen umgeht. Details im Abschnitt „Nebenlaeufigkeit"); 2026-07-27 (Issue #1361 Befund 2 + #1368, S3 Scheibe A von Epic #1372 — 3-Tages-Ausblick der Vergleichs-Mail konfigurierbar: neues `display_config.outlook_metrics` (Neuformat, kein viertes Vokabular) wählt aus allen 24 Katalog-Größen mit Tagesauswertung statt der bisherigen festen sieben; neues `ComparePreset.OutlookEnabled *bool` (`json:"outlook_enabled,omitempty"`) schließt die Lücke, in der der Wert bei PUT über die Go-API still verloren ging. Trip-Mail byte-identisch, ADR-0037); 2026-07-27 (Issue #1395 — Nebenlaeufigkeitsschutz fuer Touren: `ETag` an `GET`/`PUT`, `If-Match`-Pruefung an `PUT /api/trips/{id}` und `PUT /api/trips/{id}/weather-config`, neuer Statuscode `412`; fehlender Header wird angenommen. Kein Schemafeld, keine Migration — der Stempel ist ein Fingerabdruck der Rohdatei. Betrifft nur Touren, nicht Orte und noch nicht Orts-Vergleiche. Details im Abschnitt „Nebenlaeufigkeit" unter den weather-config-Endpunkten, ADR-0036); 2026-07-22 (Issue #1342 — Drift-Sanierung: Trip/Stage/Waypoint/ComparePreset-DTOs auf Struct-Wahrheit, Auth-Fehler-Bodies auf Code-Wortlaut, vollständiges Endpunkt-Inventar Sektion 0.5, Routing-Verweise auf internal/router/router.go; abgesichert durch tests/test_api_contract_drift.py); 2026-07-16 (Issue #1278 + #1285 — Vergleichs-Mail-Kurzzusammenfassung je Ort (geteilter Trip-Baustein) + fünf reparierte, bisher still verworfene Tages-Aggregate; `LocationResult` bekommt 5 additive optionale Felder (`precip_sum_mm`/`thunder_level_max`/`visibility_min_m`/`uv_index_max`/`pop_max_pct`), keine Persistenz/kein Wire-Format betroffen; Details s. Changelog-Abschnitt unten); 2026-07-16 (Issue #1270 — neuer Endpoint `POST /api/preview/compare/{preset_id}`: EIN Aufruf liefert `{subject, email_html, telegram, sms, sms_char_count}` aus einem einzigen `ComparisonEngine.run()`, ADR-0011-Muster (Erweiterung `alert-preview`), bewusste Abweichung von der älteren Trip-Preview-Routenform je Kanal; neuer `ComparePreviewService`; Compare-Briefing-Versand wird ab jetzt tatsächlich auch über Telegram/SMS zugestellt (`NotificationService.send_compare_report`), nicht mehr nur E-Mail — der Alarm-Pfad (`compare_alert.py`/`compare_radar_alert.py`) bleibt unverändert E-Mail-only. Details Section 20 und `docs/specs/modules/compare_channel_preview_dispatch.md`); 2026-07-16 (Issue #1250 S7b — ComparePreset-Persistenz per-Datei briefings/{id}.json (kind="vergleich"), Store-Muster wie Trip-Store; Alt-compare_presets.json nur Migrations-Quelle/Rollback; load_compare_presets partial-tolerant; kind-scoped Migrations-Refresh migrate_1250_briefings.py --kind vergleich); 2026-07-15 (Issue #1258 S1 — `official_warnings {enabled, sources?}` neu auf Trip UND ComparePreset, löst `official_alert_triggers_enabled` funktional ab (jetzt deprecated, bleibt in den Daten); idempotente Migration `internal/store/migrate_1258.go`/`scripts/migrate_1258_official_warnings.py` übernimmt Ist-Verhalten des Bestands unverändert, Neuanlage-Default `enabled=false`; PUT-RMW mit Feld-Level-Preserve für `sources`; Legacy-Fallback bei fehlendem/leerem Feld — Details Section 10.5); 2026-06-13 (Issue #795 — Metriken-Überblick-Pills: Inhalt analog SMS (ausgeschrieben, gleiche Schwellen), Farbe via Ampel-System #759 (🟢🟡🟠🔴 = HTML-Vollfarb-Kapsel + weißer Text WCAG-AA, Plain = 4 Emojis, Compact = ASCII-Schwerezeichen); Bug #775 — Trip-Shortcode-Routing für Inbound-E-Mail-Replies: RFC-2047-Dekodierung, toleranter Whitespace↔Underscore-Lookup, neuer GZ#-Shortcode-Key als primärer Routing-Identifier, persistiert als `Trip.shortcode`; Issue #764 — ComparePreset forecast_hours Persistierung: neues Feld im Go-Modell/TS-Type (24|48|72 h), Hydration im Editor, Konsum im Python-Scheduler, Legacy-Default 48 h; Horizont-Select im Editor auf Design-System Select.svelte umgestellt); 2026-06-11 (Issue #747 — Datierter Forecast-Snapshot-Speicher: WeatherSnapshotService erweitert um `save_dated(trip_id, target_date, segments)`, `load_dated(trip_id, target_date)` und `_prune_dated_snapshots(trip_id)`. Speichert Snapshots nach Datum (`{trip_id}_{YYYY-MM-DD}.json`, max. 7 Dateien pro Trip, mtime-sortiert). Fundament für Vortag-Vergleich im Trip-Briefing. Bestehende `save()`/`load()`-Methoden für Alert-Pfad bleiben byte-identisch. Scheduler ruft `save_dated()` nach bestehendem `save()` auf. Siehe Issue #747.); 2026-06-11 (Issue #731 — Abruf-zentrierte Befehle: bare Keywords (HEUTE/MORGEN/JETZT/GEWITTER/RUHETAG/STATUS/STOP/WEITER/HILFE) ersetzen alte Abonnenten-Befehle (PAUSE/SKIP/CONFIG). Persistenzfelder paused_until/skip_next bleiben für Bestandsdaten erhalten. TripCommandProcessor.process() neu mit _resume_trip() für WEITER-Befehl. Keine Datenstruktur-Änderungen. Siehe Issue #731.); 2026-06-10 (Issue #715 — Wettermetriken-Darstellung: GET /api/metrics filtert auf `selectable=true` — `confidence` (Vorhersage-Verlässlichkeit/Ensemble) ist KEINE pro-Etappe wählbare Metrik mehr, nur noch Vorhersage-Hinweis + SMS-Symbol; Vorschau-Emojis in WeatherV2MailPreview + Step3Weather angepasst; Beispieldaten eindeutig gekennzeichnet; Bug #716 — Test-Briefing: stiller Versagensfall weg. POST /api/trips/{id}/send gibt jetzt HTTP 422 + detail-Feld zurück wenn keine Etappendaten für Zieldatum vorhanden (statt HTTP 200). Frontend zeigt konkrete Fehlermeldung im Toast; Issue #707 — Trip-Datum-Overwrite-Bug: PUT `/api/trips/{id}` mit minimalem Body (nur geänderte Felder) statt kompletter `trip`-Spread — verhindert stale-data-Überschreibung von Etappen; Issue #690 — Eigene Wetter-Metriken-Profile: eindeutiger Name (HTTP 409 name_exists, 400 name_required), Profil sofort aktiv + persistent, "Eigene"-Markierung in Preset-Leiste, trip-übergreifend pro Nutzer); 2026-06-09 (Issue #674 — Fahrradtour als Aktivitätstyp: 3 neue ActivityType-Varianten (fahrrad_15/20/25 km/h) mit korrekten Naismith-Raten (600/1000 Hm/h); #680 — Compare-Editor Slice 3 Fidelity: display_config.active_metrics — ausgewählte Metriken pro Vergleich; #675 — Etappen-Startzeiten editierbar; #671 — Bot-Menü automatisch beim Service-Start; #638 — Alerts-Tab Karten-Modell, Severity-Falle, pro-Alert Kanäle; #664 — Metriken-Überblick-Pille; #621 — E-Mail-Elemente abschaltbar); 2026-06-08 (Issues #672/#671 — Telegram E2E-Pipeline-Tests + Bot-Menü-Vertrag; #642 — User-Anzeigename display_name; #655 — Telegram Hybrid-Navigation: callback_query + editMessageText); 2026-06-07 (Issues #627/#631 — Compare-Preset Sofortversand + Wochen-Rhythmus-Erhalt)

## 0) Konventionen
- Zeit: ISO-8601 UTC (`Z`)
- Einheiten im Feldnamen: `*_c`, `*_kmh`, `*_mmph`, `*_mm`, `*_pct`, `*_hpa`, `*_jkg`, `*_m`, `*_cm`
- Provider (Ist-Stand, s. `docs/reference/decision_matrix.md`): `openmeteo` (Standard) | `geosphere` | `brightsky` | `at_direct`/`de_direct`/`fr_direct` (Fallback) — `radar_dpc` seit #1648 ersatzlos entfernt

### Fehlerobjekt `code`/`message` (Issue #2675, ADR-0104)

Fehlerantworten der Go-API, die über `handler.WriteError`/`WriteErrorWith` laufen, haben die Form:

```json
{"code": "not_found", "message": "Not found.", "error": "not_found", "detail": "Not found."}
```

- `code`: stabiler Fehlercode in snake_case. Das Frontend übersetzt bekannte Codes selbst, unbekannte zeigt es mit `message`.
- `message`: Text in der Sprache der Anfrage aus `internal/i18n` (Suchkette `fehler.<code>` → `auth.fehler.<code>` → `konto.fehler.<code>` → `fach.fehler.<code>` → `geteilt.fehler.<code>` (ADR-0130), mit optionaler Variante zuerst; ohne Treffer `fehler.unbekannt`).
- Übergangsfelder: `error` (= `code`, bisherige Clients lesen `error`) und `detail` (= `message` bzw. ein technischer Zusatz).
- Zusatzfelder je Endpunkt bleiben möglich (z. B. `resource`, `compare_presets`); Header wie `Retry-After` unverändert.
- **Sprachauflösung** (Middleware `middleware.Lang` direkt nach `AuthMiddleware`): angemeldet gespeicherte Nutzersprache `language` > Cookie `gz_lang` (`de`|`en`, andere Werte ignoriert) > `Accept-Language` (nach `q`, `q=0` ignoriert) > `de`; öffentlich Cookie > `Accept-Language` > `de`.
- Cookie `gz_lang` setzt Go bei Anmeldung (alle Wege), Registrierung und Profil-Update, aber nur bei gespeicherter Sprache: `Path=/`, `Max-Age=31536000`, `SameSite=Lax`, `Secure` bei https, nicht HttpOnly.
- Umgestellt sind in G1 die Pfade über `bailIf` (`/api/briefings*`, Teile von `/api/compare/presets/{id}*`), in G2 Auth/Konto.
- **Seit G3 (#2677)** tragen auch Trip-, Ortsvergleich-, Orts-, Gruppen-, Metrik-Preset-, Wetter-Konfig-, Forecast-, Versand-, Vorschau- und Proxy-Fehler sowie `AuthMiddleware` (401 `unauthorized`, 503 `service_unavailable`), `RequireAdmin` (403 `forbidden`) und `IPRateLimiter` (429 `rate_limit_exceeded`) dieses Objekt. Die in den Tabellen dieses Dokuments notierten Kurzformen `{"error":"<code>"}` meinen ab dann das volle Objekt mit diesem `code`; Status, Codes und Zusatzfelder sind unverändert. Fachtexte liegen unter `fach.fehler.*`, Resolver-Meldungen unter `fach.resolver.*`; deutsche Texte sind wortgleich zum Stand vor G3. Umbenannt: `upstream unreachable` → `upstream_unreachable`. Klartext-Antworten (`http.Error`) der Nutzer-Handler (Briefing-Historie, Wegpunkt-Bestätigung, Telegram-Link/-Status, Premium-SMS-Kopplungscode) sind jetzt JSON mit `unauthorized`/`internal_error`/`store_error`/`not_found`/`bad_request`/`service_unavailable`. Maschinen-Endpunkte (`/api/internal/`, `/api/webhooks/`, Status-Token, Staging) bleiben unverändert.
- Antworten des Python-Cores werden unverändert durchgereicht.
- **Globale Schutzschicht für schreibende Anfragen (Issue #2961, ADR-0113):** Für `POST`/`PUT`/`PATCH`/`DELETE` unter `/api/` gilt vor der Anmeldeprüfung (ausgenommen `/api/webhooks/`, `/api/internal/`, `/api/_internal/`, `/api/scheduler/status`, `/api/auth/google/callback`):
  - `403 origin_forbidden` — der Header `Origin` ist gesetzt, aber nicht der eigene Ursprung (abgeleitet aus `GZ_PUBLIC_HOST`, plus `GZ_WEBAUTHN_RP_ORIGINS`; im Staging, im Fixture-Modus und bei lokalem `GZ_PUBLIC_HOST` zusätzlich `localhost`/Loopback mit beliebigem Port), oder `Sec-Fetch-Site` ist gesetzt und weder `same-origin` noch `none`. Fehlen beide Header (Server-zu-Server, Skripte), wird durchgelassen.
  - `415 unsupported_media_type` — die Anfrage trägt einen Rumpf, aber nicht `Content-Type: application/json`; `POST /api/gpx/parse` nimmt stattdessen `multipart/form-data`.
  - `413 payload_too_large` — angekündigter Rumpf über 1 MB (`/api/gpx/parse`: 10 MB); gilt für alle `/api/`-Pfade außer `/api/webhooks/`.
  - `429 rate_limit_exceeded` (mit `Retry-After`) — zusätzlich zu den IP-Bremsen gibt es seit #2961 Bremsen je Nutzer bzw. Adresse: `PUT /api/auth/password` (5 Fehlversuche/15 min je Nutzer), `POST /api/auth/tier-change-request` (3/Tag je Nutzer), `GET /api/auth/telegram-link` (10/h je Nutzer), `POST /api/auth/sms/verify` (10/10 min je Nutzer). Der IP-Limiter fasst IPv6-Absender je /64-Netz zusammen. Fehlversuchsbremsen (Code-Anmeldung je Adresse, Passwortwechsel je Nutzer) zählen im gleitenden 15-Minuten-Fenster.
  - `POST /api/webhooks/telegram/inbound` liest höchstens 1 MB Rumpf; darüber `413` (Klartext), keine Weitergabe an den Python-Kern.
  - Maschinen-Geheimnisse (`GZ_STATUS_TOKEN`, `TELEGRAM_WEBHOOK_SECRET`, `SEVEN_WEBHOOK_PATH_SECRET`, `STALWART_WEBHOOK_PATH_SECRET`, `STALWART_WEBHOOK_SECRET`): gesetzt, aber kürzer als 32 Zeichen → nur Warnzeile `WARN [config] …` beim Start, der Endpunkt arbeitet unverändert mit dem Wert; ungesetzt bleibt er wie bisher geschlossen (503 bzw. 401).
- **Stabile `code`-Werte (Ist-Stand 2026-11-02):** Die Liste stammt aus den literalen Codes der Aufrufe von `WriteError`, `WriteErrorWith` und `bailIf` in `internal/` (Grep, ohne Tests) plus `forbidden` aus `internal/middleware/admin.go`. Sie ist nicht erschöpfend: Codes aus Variablen oder aus Klartext-Antworten (`http.Error`) fehlen. Stand: 64 Codes (drei aus der Schutzschicht in `internal/middleware/request_guard.go`, #2961). `account_disabled` · `address_taken` · `already_current_tier` · `attestation_invalid` · `bad_request` · `begin_failed` · `budget_exceeded` · `busy` · `cannot_disable_self` · `cannot_remove_last_passkey_without_password` · `challenge_expired_or_missing` · `conflict` · `core_unavailable` · `email_not_verified` · `email_taken` · `forbidden` · `google_oauth_not_configured` · `id_conflict` · `internal_error` · `invalid_body` · `invalid_code` · `invalid_credential_id` · `invalid_credentials` · `invalid_display_name` · `invalid_email` · `invalid_language` · `invalid_or_expired_code` · `invalid_params` · `invalid_request` · `invalid_sms_number` · `invalid_tier` · `invalid_token` · `invite_invalid` · `invite_used` · `kind_required` · `location_in_use` · `mail_failed` · `max_attempts_exceeded` · `missing_credential_id` · `name_exists` · `name_required` · `not_found` · `note_too_long` · `nothing_to_set` · `origin_forbidden` (#2961) · `payload_too_large` (#2961) · `precondition_failed` · `provider_error` · `proxy_error` · `quota_exceeded` · `rate_limit_exceeded` · `reauth_required` · `service_unavailable` · `store_error` · `token_expired` · `unauthorized` · `unsupported_media_type` (#2961) · `upstream_unreachable` · `user_already_exists` · `user_mismatch` · `validation_error` · `validation_failed` · `webauthn_begin_failed` · `wrong_password`
- **Ungültige `user_id` im Python-Core (#2163, 2026-11-01):** Nutzerpfade entstehen nur mit geprüfter Kennung (`src/app/loader.py`: `is_valid_user_id` mit `fullmatch`, `user_dir`, `InvalidUserIdError`; `"alice\n"` wird abgelehnt). Ein zentraler FastAPI-Handler antwortet 404 `{"error":"not_found"}` ohne Kennung im Text. Ausnahme: `api/routers/gpx.py` behält 400 `invalid_user_id`. Fail-soft-Leser/-Schreiber (Scheduler, Alert-Erfassung, Budget) kehren bei ungültiger Kennung still zurück. Spec: `docs/specs/modules/auth_haertung_python_2163.md`.

---

## 0.5) Endpunkt-Inventar (vollständig, generiert aus `internal/router/router.go`)

> Stand 2026-07-22 (#1342). Dieses Inventar listet JEDE registrierte Go-Route.
> Der Drift-Test `tests/test_api_contract_drift.py` erzwingt: neue Route im
> Router ⇒ Zeile hier, sonst rot. Detail-Sektionen weiter unten decken nicht
> jede Route ab — das Inventar ist die Vollständigkeits-Garantie.

| Pfad | Methoden |
|------|----------|
| `/api/_internal/trip/{id}/loaded` | GET |
| `/api/_validator/compare-email-preview` | POST |
| `/api/_validator/detector-thresholds` | GET |
| `/api/_validator/format-metric` | GET |
| `/api/_validator/metrics-for-channel` | GET — Tooling: `{"source": "placements"\|"grundauswahl", "metric_ids": [...]}` aus der Tabelle „Was steht wo“ (#3237; frühere Werte `per_report`/`per_channel`/`global` entfallen). `channel` = `email`\|`telegram`\|`sms`\|`outlook`\|`premium_sms`; `premium_sms` liefert die SMS-Liste (ADR-0049, keine eigene Tabellenspalte); jeder andere Kanal → 422 (`unbekannter_kanal`) statt leerer Liste. `report` (`morning`\|`evening`) bleibt Pflichtparameter, ist aber wirkungslos und wird nicht geprüft (nur aus Kompatibilitätsgründen angenommen; die Tabelle gilt für beide Briefings) |
| `/api/_validator/sms-fidelity-preview` | POST |
| `/api/admin/invites` | GET, POST — nur Admin, Einladungslinks (#2519, ADR-0084) |
| `/api/admin/invites/{id}/revoke` | POST — nur Admin, offene Einladung widerrufen (#2519) |
| `/api/admin/users` | GET — nur Admin (403 `{"error":"forbidden"}` sonst, #2155 S3) |
| `/api/admin/users/{id}/disabled` | PUT — nur Admin, Konto sperren/entsperren (#2155 S3) |
| `/api/admin/users/{id}/tier` | PUT — nur Admin, Tier setzen (#2155 S3) |
| `/api/alert-metric-channel-keys` | GET — Session-Pflicht, nutzerunabhängig (Issue #1895 S3a). Proxy auf Python `GET /alert-metric-channel-keys`. Antwort `{"keys": {<AlertMetric>: [<schlüssel>, …]}, "accepted": [<schlüssel>, …]}`: `keys` bildet je Alarm-Zeile auf die sortierte Liste der `alert_metric_channels`-Speicherschlüssel ab, die der Leser für diese Zeile liest (z. B. `wind_gust → ["gust"]`, `wind_change → ["gust", "wind"]`, `snow_line → ["freezing_level"]`; `humidity` fehlt); `accepted` ist die sortierte Vereinigung aller Listen plus den Legacy-Schlüssel `snowfall_limit` (nur von der Migration geschrieben, nie Ziel in `keys`). Einzige Quelle: `weather_change_detection.alert_metric_channel_keys()`; `/api/metrics` bleibt unverändert. Details Abschnitt „alert_metric_channels" |
| `/api/ampel/aufloesung` | POST — Rumpf `{"eintraege": [...]}` (höchstens 32, 256 KiB), Antwort `{"ergebnisse": [{"vorlage_id", "ampel"}]}`; 400 `bad_request`, 401 `unauthorized`, 413 `payload_too_large`; zustandslos, ohne `ETag`; §11 „Ampel auflösen“ (#2988 S2) |
| `/api/archive/stats` | GET |
| `/api/auth/account/delete` | POST — Kontoloeschung mit Re-Auth (#2160, ADR-0081; ersetzt den entfallenen DELETE auf `/api/auth/account`) |
| `/api/auth/account/delete-code` | POST — Lösch-Code an die wirksame Adresse (#2160) |
| `/api/auth/export` | GET |
| `/api/auth/forgot-password` | POST |
| `/api/auth/google/callback` | GET |
| `/api/auth/google/init` | GET — optional `?redirect=<relativer Pfad>` (#3281): zulässiges Ziel wird im Cookie `gz_oauth_redirect` (HttpOnly, 600 s) gemerkt, der Callback springt nach erfolgreicher Anmeldung dorthin statt auf `/` |
| `/api/auth/login` | POST |
| `/api/auth/logout` | POST |
| `/api/auth/logout-all` | POST |
| `/api/auth/magic-link` | POST |
| `/api/auth/magic-link/verify` | POST |
| `/api/auth/passkey/credentials/{id}` | DELETE — nur mit frischem Nachweis (403 `reauth_required`, #2961, ADR-0115) |
| `/api/auth/passkey/discoverable/begin` | POST |
| `/api/auth/passkey/discoverable/finish` | POST |
| `/api/auth/passkey/login/begin` | POST |
| `/api/auth/passkey/login/finish` | POST |
| `/api/auth/passkey/register/begin` | POST — nur mit frischem Nachweis (403 `reauth_required`, #2961) |
| `/api/auth/passkey/register/finish` | POST — nur mit frischem Nachweis (403 `reauth_required`, #2961) |
| `/api/auth/passkey/register/public/begin` | POST |
| `/api/auth/passkey/register/public/finish` | POST |
| `/api/auth/password` | PUT |
| `/api/auth/premium-sms-link-code` | GET, POST (Issue #2154 Scheibe A — POST erzeugt/erneuert den Verknüpfungs-Code und gibt ihn EINMAL im Klartext zurück `{"code":"XXABC234"}`; GET meldet nur `{"exists":true\|false,"legacy_format":true\|false}` (`legacy_format`: gespeicherter Code im alten, kürzeren Format, ADR-0116), nie den Code oder dessen Hash. Code-Format seit Issue #2323: `XX`+3+3, s.u.) |
| `/api/auth/premium-sms-reply` | DELETE (Issue #2961 Welle 2, ADR-0116 — „Verbindung trennen": löscht `premium_sms_reply_to`/`premium_sms_reply_at` des angemeldeten Kontos, Kennung nur aus dem Auth-Kontext; der Verknüpfungs-Code bleibt. 204 ohne Rumpf, 401 ohne Sitzung, 404 Konto fehlt) |
| `/api/auth/profile` | GET, PUT (`language` seit #2646, s. „Nutzerprofil und Sprache“; Änderung von `email`/`mail_to` nur mit frischem Nachweis, 403 `reauth_required`, #2961) |
| `/api/auth/reauth` | POST — frischer Nachweis (Passwort oder Code) für 10 Minuten je Sitzung (#2961, ADR-0115) |
| `/api/auth/reauth/code` | POST — Nachweis-Code an die bisherige wirksame Adresse (#2961) |
| `/api/auth/invite/check` | POST — öffentlich, rate-limited 30/h/IP, Token im Body; Vorab-Check einer Einladung (#2519) |
| `/api/auth/register` | POST (optional `language` seit #2646) |
| `/api/auth/reset-password` | POST (optional `remove_other_access`, Vorgabe `true`, #2961) |
| `/api/auth/sms-daily-usage` | GET (Issue #2412, Sammel-Issue #2153 S4b — liefert das tägliche SMS-/Premium-SMS-Tageskontingent zur Anzeige auf /account; Fail-Soft 204 bei nicht erreichbarem Python-Core). Antwort `{sms: {used, limit, reserve, reply_used, reply_limit}, premium_sms: {used, limit, reserve, reply_used, reply_limit}}`: `premium_sms.reply_used`/`premium_sms.reply_limit` = Antworten auf Befehle per Premium-SMS (ADR-0116); `sms.reply_used`/`sms.reply_limit` = Antworten auf Befehle per normaler SMS (Issue #3653, SMS-Befehlseingang #3652, ADR-0132; Zähler `sms_reply`, Grenze `user_tier.daily_sms_reply_limit` Free 0 · Standard 10 · Premium 15, fail-open: Tarif nicht ermittelbar ⇒ `reply_limit` 0). Die Go-API reicht den Python-Rumpf unverändert durch; `/account` zeigt die Zeile „SMS-Antworten auf Befehle“ nur bei `sms.reply_limit > 0` |
| `/api/auth/sms/resend` | POST (Issue #2406 — stellt den Bestätigungscode für die ausstehende Nummer erneut zu; Mengenbremse 3/h je Nutzer, sonst 429 mit `Retry-After`) |
| `/api/auth/sms/staging-code` | POST (nur `GZ_ENV=staging`, sonst nicht registriert → 404; liefert den Klartext-Code der angemeldeten Sitzung, ignoriert den Body) |
| `/api/auth/staging-seed` | POST (Issue #2423 — nur `GZ_ENV=staging`, sonst nicht registriert → 404; setzt für das EIGENE Konto `tier` (`free`/`standard`/`premium`) und/oder `sms`/`premium_sms` (Ganzzahl 0..1000, Tageszähler); Nutzerfelder im Body werden ignoriert; 400 `nothing_to_set`/`validation_error`, 502 `core_unavailable`; Antwort `{tier, sms, premium_sms}`. Intern: Python `POST /api/_internal/sms/seed-daily-usage`, ebenfalls nur bei `GZ_ENV=staging`) |
| `/api/auth/staging-weather-anchor` | POST (Issue #2244 — nur `GZ_ENV=staging`, sonst nicht registriert → 404; anmeldepflichtig (401 ohne Sitzung); setzt für das EIGENE Konto einen Wetter-Anker = frische Werte − Delta, damit der echte Alarm-Lauf (`/api/scheduler/alert-checks` bzw. `/compare-alert-checks`) deterministisch auslöst. Body `{surface: "trip"\|"compare", entity_id, location_id (Pflicht bei compare), deltas: {<Summary-Feld>: Zahl}, reset (Default true)}`; erlaubte Felder: `gust_max_kmh`, `precip_sum_mm`, `temp_min_c`, `temp_max_c`, `thunder_level_max` (Stufe als Ordinalzahl 0..3), `freezing_level_m`, `snow_new_sum_cm`, `cape_max_jkg`, `visibility_min_m`. Nutzerfelder im Body (`user_id`, `username`) werden entfernt. Antwort 200 `{surface, entity_id, target_date, fresh, anchor, reset: {throttle, alert_state, daily_count}, warnings: [quiet_hours_active\|briefing_due\|trip_paused\|preset_muted]}`; `fresh`/`anchor` beim Trip = Wert des ersten Segments. 400 `invalid_surface`/`location_id_required`/`unknown_metric`/`invalid_delta`, 404 fremde/unbekannte ID, 409 `trip_not_active_today`, 502 `core_unavailable`. Intern: Python `POST /api/_internal/staging/weather-anchor?user_id=…`, Laufzeitprüfung exakt `GZ_ENV == "staging"`, sonst 404) |
| `/api/auth/sms/verify` | POST (Issue #2406 — löst den Code ein; erst danach wandert die Nummer nach `sms_to`) |
| `/api/auth/telegram-link` | GET |
| `/api/auth/telegram-status` | GET |
| `/api/auth/tier-change-request` | POST |
| `/api/auth/verify-email` | POST |
| `/api/auth/verify-email/resend` | POST |
| `/api/auth/verify-email/staging-token` | POST (nur `GZ_ENV=staging`, sonst nicht registriert → 404) |
| `/api/briefings` | GET, POST |
| `/api/briefings/{id}` | DELETE, GET, PUT |
| `/api/briefings/{id}/alert-preview` | POST | — `?kind=route\|vergleich` Pflicht (400 `kind_required`), ungültige ID 400 `validation_error`, fremde ID 404; kind-neutrale Alarm-Vorschau, Section 20 (#2283 S4)
| `/api/briefings/{id}/briefing-history` | GET | — `?kind=route\|vergleich` Pflicht (400 bei fehlendem/ungültigem kind oder ungültiger ID), 401 ohne Nutzer, unbekannte ID 200 `[]`; kind-neutrales Versand-Log, Section 21 (#2281)
| `/api/briefings/{id}/placements` | GET | — `?kind=route\|vergleich` Pflicht (400 `kind_required`), 401 ohne Nutzer, ungültige ID 400 `validation_error`, fremde/unbekannte ID oder andere Art 404; Go prüft Besitz und reicht an den Python-Kern weiter, `ETag` = Stempel des Abos; Tabelle „Was steht wo“, Abschnitt „Tabelle … Lese- und Schreib-Endpoint“ (#3122 B2)
| `/api/briefings/{id}/placements` | PUT | — wie GET; Rumpf = vollständiges `placements`-Objekt (sonst 400 `bad_request`), `If-Match` wie beim Abo (veraltet 412 `precondition_failed`), schreibt nur `display_config.placements` (#3122 B2), beim ersten Speichern eines Trips ggf. zusätzlich `report_config.show_stability = false` (#3154); war `display_config` des Trips leer (`{}`/null), schreibt es zusätzlich `metrics: []` (= Register-Standard, Briefing-Größen bleiben, #3367)
| `/api/briefings/placements/vorschau` | POST | — `?kind=route\|vergleich` Pflicht; Rumpf = Entwurf (JSON-Objekt, höchstens 256 KB); Antwort wie GET mit `stored: false`, ohne `ETag`, schreibt nichts (#3304)
| `/api/briefings/{id}/send` | POST | — `?kind=route\|vergleich` Pflicht (400 `kind_required`), Trip optional `&report_type=morning\|evening` (Default `morning`), optional `&channel=email\|telegram\|sms\|premium_sms` (Einzelkanal, unbekannt 400 `invalid_channel`, #3440), ungültige ID 400 `validation_error`, fremde ID 404; einheitlicher Handversand, Section 10.1 (#2280)
| `/api/briefings/{id}/test-alert` | POST | — `?kind=route\|vergleich` Pflicht (400 `kind_required`), ungültige ID 400 `validation_error`, fremde ID 404 `not_found`; Test-Alarm (Beispiel-Alarm mit echten Werten, `[TEST]` in Betreff/Telegram/SMS) an alle bedienbaren Alarm-Kanäle, kein Alarm-Zustand. 200 `{sent_channels, skipped_channels, failed_channels}` (beide letzten als `[{channel, reason}]`, Grund in der Nutzersprache); 422 `keine_alarm_kanaele` / `trip_ohne_segmente` / `vergleich_ohne_orte`, 429 `kontingent_erschoepft` (#3441)
| `/api/cockpit/status` | GET |
| `/api/compare` | GET |
| `/api/compare/metrics` | GET |
| `/api/compare/presets` | GET, POST |
| `/api/compare/presets/{id}` | DELETE, GET, PUT |
| `/api/compare/presets/{id}/send` | POST | — Delegate (Alt-Route) auf denselben Versandweg wie `/api/briefings/{id}/send?kind=vergleich` (#2280)
| `/api/compare/presets/{id}/state` | PATCH |
| `/api/config` | GET |
| `/api/debug/trigger-radar-alert` | POST | — nur `GZ_ENV=staging`, nur Admin (401 ohne Sitzung, 403 Nicht-Admin, #2155 S2); Trip mit `radar_alert_enabled=false` → `{"status":"disabled"}` ohne Versand (#2800)
| `/api/forecast` | GET |
| `/api/gpx/parse` | POST |
| `/api/groups` | GET, POST |
| `/api/groups/{id}` | DELETE, PATCH |
| `/api/health` | GET |
| `/api/internal/premium-sms-learn` | POST | — Auth `X-GZ-Core-Auth`: 401 fehlend/falsch, 503 nicht konfiguriert (#2159); interner Lernweg der Garmin-Antwortadresse (#1676 S1; im Inventar nachgetragen #2218)
| `/api/internal/telegram-connect` | POST | — Auth `X-GZ-Core-Auth`: 401 fehlend/falsch, 503 nicht konfiguriert (#2159); interner Verknüpfungsweg des Telegram-Kontos (#2141)
| `/api/locations` | GET, POST |
| `/api/locations/resolve` | POST |
| `/api/locations/{id}` | DELETE, GET, PATCH, PUT |
| `/api/locations/{id}/weather-config` | GET, PUT |
| `/api/mcp` | POST (MCP JSON-RPC mit `Authorization: Bearer`), GET/DELETE → 401 ohne Token, sonst 405 — MCP-Konnektor „Gregor Wetter“ (#3281, ADR-0128, Abschnitt 27) |
| `/api/mcp/oauth/authorize` | GET (Zustimmungsseite, ohne Sitzung 302 auf `/login?redirect=…`), POST (Formular, nur eigene Herkunft) — #3281 |
| `/api/mcp/oauth/register` | POST — Dynamic Client Registration, öffentlich, 20/h je IP (#3281) |
| `/api/mcp/oauth/token` | POST (`application/x-www-form-urlencoded`) — öffentlich (#3281) |
| `/api/metric-presets` | GET, POST |
| `/api/metric-presets/{id}` | DELETE, PATCH |
| `/api/metrics` | GET | (Issue #2662: je Größe zusätzlich `label_de`, `label_en`, `alert_label`, `alert_label_en`; je Auswertung `label_en`; `label` bleibt deutsch. Issue #2946: je Größe `threshold_unit` = Einheit der Ampel-Grenzwerte, z. B. Sichtweite `m`) |
| `/api/next-briefings` | GET (Issue #1969 — „Nächstes Briefing“: der echte nächste Versandtermin je Trip und Ortsvergleich des angemeldeten Nutzers; rein lesend. Optionale Query `trip_id` (nur dieser Trip, Ortsvergleiche entfallen) bzw. `preset_id` (nur dieser Ortsvergleich, Trips entfallen). Der Nutzer kommt ausschließlich aus dem Auth-Kontext: der Go-Proxy `NextBriefingsProxyHandler` setzt `user_id` und überschreibt einen mitgesendeten Wert. Intern: Python `GET /api/_internal/next-briefings?user_id=…[&trip_id=…][&preset_id=…]`. Antwort `{"trips": {<trip_id>: NextBriefing}, "compare": {<preset_id>: NextBriefing}}`; ein Objekt, dessen Ableitung scheitert oder das dem Nutzer nicht gehört, fehlt in der Antwort. `NextBriefing`: `at` (ISO-8601 mit Ortszeit-Offset, `null` wenn kein Termin), `local_date` (`YYYY-MM-DD`), `local_time` (`HH:00`), `tz` (Zonenname, z. B. `Europe/Paris`), `tz_abbr` (Kürzel, z. B. `CEST`), `slot` (`morning`\|`evening`), `overdue` (nur wenn wahr: Termin ist fällig, aber noch nicht versendet), `skipped` (nur bei `skip_next`: `{local_date, local_time, slot}` des entfallenden Termins; `at` zeigt dann den übernächsten), `reason` (nur wenn `at` = `null`: `paused`\|`disabled`\|`ended`\|`manual`\|`none`), `paused_until` (optional bei `paused`, `YYYY-MM-DD`). Nicht zutreffende Felder fehlen. Spec `docs/specs/modules/feat_1969_naechstes_briefing.md`) |
| `/api/notify/test` | POST |
| `/api/preview/{trip_id}/sms` | GET | — Trip-Vorschau SMS-Kurzform; Proxy-Logik `forwardPreview`, Section 20 (email/telegram/compare entfallen, #1743)
| `/api/scheduler/alert-checks` | POST | — nur Admin (403 `{"error":"forbidden"}` sonst, #2155 S1)
| `/api/scheduler/compare-alert-checks` | POST | — nur Admin (403 `{"error":"forbidden"}` sonst, #2218 C5-02a)
| `/api/scheduler/compare-radar-alert-checks` | POST | — nur Admin (403 `{"error":"forbidden"}` sonst, #2218 C5-02a)
| `/api/scheduler/inbound-commands` | POST | — nur Admin (403 `{"error":"forbidden"}` sonst, #2155 S1)
| `/api/scheduler/radar-alert-checks` | POST | — nur Admin (403 `{"error":"forbidden"}` sonst, #2218 C5-02a)
| `/api/scheduler/status` | GET | — nur mit Header `X-GZ-Status-Token` (Maschinen-Token, keine Session, #2155 S2)
| `/api/scheduler/status/me` | GET | — Session-Pflicht, liefert nur den eigenen Lauf-Status (#2155 S2)
| `/api/scheduler/trip-reports` | POST | — nur Admin (403 `{"error":"forbidden"}` sonst, #2155 S1)
| `/api/sms-symbols` | GET |
| `/api/templates` | GET | — je Vorlage zusaetzlich `ampel` (#2792 S1a, §11 „Profil-Ampel")
| `/api/trips` | GET, POST |
| `/api/trips/{id}` | DELETE, GET, PUT |
| `/api/trips/{id}/alert-preview` | POST | — Delegate (Alt-Route) über dieselbe Proxy-Logik wie `/api/briefings/{id}/alert-preview?kind=route` (#2283)
| `/api/trips/{id}/briefing-history` | GET | — Alias auf denselben Handler wie `/api/briefings/{id}/briefing-history?kind=route`, identische Antwort (#2281)
| `/api/trips/{id}/send` | POST | — Delegate (Alt-Route) auf denselben Versandweg wie `/api/briefings/{id}/send?kind=route` (#2280)
| `/api/trips/{id}/stages/weather` | GET |
| `/api/trips/{id}/state` | PATCH |
| `/api/trips/{id}/waypoints/{waypointId}/confirm` | PATCH |
| `/api/trips/{id}/weather-config` | GET, PUT |
| `/api/webhooks/mail/{secret}` | POST | — sitzungsfrei, Bearer (Stalwart), #2439
| `/api/webhooks/sms/{secret}` | POST | — sitzungsfrei, HMAC-SHA256-Signatur (seven.io), #2439
| `/api/webhooks/telegram/inbound` | POST | — sitzungsfrei, registrierte URL; einziger Auth-Träger Header `X-Telegram-Bot-Api-Secret-Token`, #1814 (frühere Route mit Secret im Pfad entfernt, #1814 Scheibe 2)

(Stand 2026-10-08: 101 Pfade, 123 Routen-Registrierungen; #2439 fügt die zwei Webhook-Pfade
`/api/webhooks/sms/{secret}` und `/api/webhooks/mail/{secret}` hinzu, nicht neu nachgezählt; nachgezählt per `chi.Walk` und
Router-Quelltext; davon 4 Pfade/4 Registrierungen nur bei `GZ_ENV=staging`, ohne sie
97 Pfade/119 Registrierungen; #2244 fügt den fünften Staging-Pfad
`/api/auth/staging-weather-anchor` hinzu (seither 5 Pfade/5 Registrierungen nur bei
`GZ_ENV=staging`) — #2155 S2 fügt `GET /api/scheduler/status/me`
hinzu, #2155 S3 die drei Pfade unter `/api/admin/users`; #2519 ergänzt `/api/admin/invites`,
`/api/admin/invites/{id}/revoke` und `/api/auth/invite/check`; #2218 Scheibe C die vier
Admin-Trigger `radar-alert-checks`, `compare-alert-checks`, `compare-radar-alert-checks`,
`compare-official-alert-checks` (letzterer seit #2286 wieder entfernt — der amtliche Teil
läuft in `compare-alert-checks` mit). Die frühere Angabe „80 Pfade/100 Registrierungen" war
bereits vor #2218 veraltet.)

### 0.6) Härtung der Go-Schnittstellen (Issue #2961, ADR-0114, seit 2026-11-12)

Spec: `docs/specs/modules/security_haertung_2026_11_go_schnittstellen.md`. Alle Fehler im
Fehlerobjekt `code`/`message` (Abschnitt 0); Texte unter `fach.fehler.*` (DE/EN).

**Mengenbremsen je Nutzer** (gleitendes Fenster, `429 rate_limit_exceeded` mit Header
`Retry-After` in Sekunden; Admins und `GZ_QUOTA_EXEMPT_USER_IDS` ausgenommen, im Fixture-Modus
nicht aktiv; bei `GZ_ENV=staging` gelten die zehnfachen Werte, auch für die Gleichzeitigkeit):

| Route | Grenze | Text-Variante |
|---|---|---|
| `POST /api/locations/resolve` | 30 je Minute | `rate_limit_exceeded_aufloesen` |
| `POST /api/notify/test` | 10 je Stunde | `rate_limit_exceeded_testnachricht` |
| `POST /api/briefings/{id}/send`, `POST /api/briefings/{id}/test-alert` (#3441), `POST /api/trips/{id}/send`, `POST /api/compare/presets/{id}/send` | zusammen 20 je Stunde | `rate_limit_exceeded_versand` |
| `GET /api/compare`, `GET /api/trips/{id}/stages/weather`, Vorschau (`GET /api/preview/{trip_id}/sms`, `POST /api/trips/{id}/alert-preview`, `POST /api/briefings/{id}/alert-preview`) | je 60 je Minute (Vergleich, Etappenwetter und die drei Vorschau-Routen zusammen je ein Fenster) | `rate_limit_exceeded_abruf` |
| dieselben fünf Routen | gemeinsam höchstens 4 gleichzeitig | `rate_limit_exceeded_parallel` (`Retry-After: 1`) |
| `POST /api/gpx/parse` | 30 je Stunde | `rate_limit_exceeded_gpx` |

**Weitere Status-/Fehlercodes:**

| Route | Status | `code` | Fall |
|---|---|---|---|
| `POST /api/gpx/parse` | 413 | `payload_too_large` (Text `…_gpx`) | Rumpf größer als 10 MB; der Core wird nicht erreicht |
| `POST /api/locations/resolve` | 422 | `resolve_failed` (`fach.resolver.maps_aufloesen`) | Kartenlink nicht https, Host nicht auf der Erlaubnisliste oder Weiterleitung auf einen fremden Host — es findet kein Abruf statt |
| alle Routen mit Pfad-Kennung, die an den Core weiterreichen (Versand, Vorschau, Etappenwetter, `/_internal/trip/{id}/loaded`) | 400 | `validation_error` | Kennung ungültig (Pfadtrenner, Steuerzeichen, `?`, `#`, `%`) — gilt jetzt auch auf den Alt-Routen |
| `PUT /api/trips/{id}`, `POST /api/trips`, `PUT /api/trips/{id}/weather-config`, `PUT /api/locations/{id}/weather-config`, `POST/PUT /api/locations[/{id}]`, `POST/PUT /api/compare/presets[/{id}]`, `PUT /api/briefings/{id}` | 400 | `limit_exceeded` (Texte `…_schluessel`, `…_etappen`, `…_wegpunkte`) | neuer Config-Schlüssel nicht `^[a-z0-9_.-]{1,64}$`, mehr als 200 Schlüssel je Map, mehr als 100 Etappen je Trip oder 500 Wegpunkte je Etappe |
| dieselben Schreibrouten | 413 | `entity_too_large` | gespeicherte Datei wäre größer als 2 MB; nichts wird geschrieben, Bestandsdateien bleiben lesbar |
| `GET /api/forecast` | 502 | `provider_error` | Text nur noch aus dem Katalog; Anbieter-Einzelheiten nur im Log |
| `POST /api/auth/verify-email/staging-token` (nur Staging) | 404 | `{"error":"unknown user"}` | Zielkonto unbekannt ODER weder eigenes Konto, Testkonto noch frisch registriert (≤ 1 h) und unbestätigt (beide Fälle identisch); eine gültige Sitzung genügt als Aufrufer |

---

## 1) Provider Adapter
### Input
- `coords: (lat, lon)`
- `start: datetime`
- `end: datetime`

### Output
Ein **Normalized Forecast Timeseries**-Objekt (siehe unten), bestehend aus `meta` + `data[]`.

---

## 2) Normalized Forecast Timeseries

### Beispiel
```json
{
  "meta": {
    "provider": "openmeteo",
    "model": "ECMWF",
    "run": "2025-08-29T06:00Z",
    "grid_res_km": 9,
    "interp": "point_grid",
    "stations_used": [
      {"id": "10091", "name": "Fehmarn", "dist_km": 20.3, "elev_diff_m": 40}
    ]
  },
  "data": [
    {
      "ts": "2025-08-29T12:00Z",
      "t2m_c": 18.5,
      "wind10m_kmh": 22.0,
      "gust_kmh": 38.0,
      "precip_rate_mmph": 0.4,
      "precip_1h_mm": 0.4,
      "cloud_total_pct": 85,
      "symbol": "lightrain",
      "thunder_level": "MED",
      "cape_jkg": 950,
      "pop_pct": null,
      "pressure_msl_hpa": 1013,
      "humidity_pct": 78,
      "dewpoint_c": 17.0
    }
  ]
}
```

### Feldliste (Datenpunkte)

#### Basis-Felder (immer)
| Feld               | Typ              | Beschreibung                                   |
|--------------------|-----------------|------------------------------------------------|
| ts                 | datetime        | Zeitpunkt (UTC ISO-8601). Hausnorm: **naive UTC** — aware Eingaben werden bei Konstruktion nach UTC konvertiert und das tzinfo entfernt (`ForecastDataPoint.__post_init__`, #1345) |
| t2m_c              | float           | 2 m-Temperatur [°C]                            |
| wind10m_kmh        | float           | 10 m-Windgeschwindigkeit [km/h]                |
| gust_kmh           | float           | Böenspitze [km/h]                              |
| precip_rate_mmph   | float           | Niederschlagsrate [mm/h] zum Zeitpunkt         |
| precip_1h_mm       | float           | 1-h-Akkumulation [mm]                          |
| cloud_total_pct    | integer (0–100) | **Wirksame** Bewölkung [%] (ADR-0122, #3106): hohe Wolken zählen halb, ab 2500 m Standorthöhe ohne tiefe Wolken; ohne Schichten = Modellwert |
| symbol             | enum            | Normalisiertes Symbol (siehe SYMBOL_MAPPING)   |
| thunder_level      | enum            | Gewitter-**Stärke** {NONE, LOW, MED, HIGH} — seit #1474 vierstufig |
| cape_jkg           | float           | CAPE [J/kg]                                    |
| pop_pct            | integer (0–100) | Niederschlagswahrscheinlichkeit [%]            |
| pressure_msl_hpa   | float           | Bodendruck [hPa]                               |
| humidity_pct       | integer (0–100) | Luftfeuchtigkeit [%]                           |
| dewpoint_c         | float           | Taupunkt [°C]                                  |

#### Wintersport-Felder (optional, null wenn nicht verfuegbar)
| Feld               | Typ              | Beschreibung                                   |
|--------------------|-----------------|------------------------------------------------|
| snow_depth_cm      | float           | Gesamtschneehoehe [cm]                         |
| snow_new_24h_cm    | float           | Neuschnee letzte 24h [cm]                      |
| snow_new_acc_cm    | float           | Neuschnee akkumuliert seit Forecast-Start [cm] |
| snowfall_limit_m   | integer         | Schneefallgrenze [m]                           |
| swe_kgm2           | float           | Schneewasseraequivalent [kg/m²]                |
| precip_type        | enum            | Niederschlagstyp {RAIN, SNOW, MIXED, FREEZING_RAIN, null} |
| freezing_level_m   | integer         | Nullgradgrenze [m]                             |
| wind_chill_c       | float           | Gefuehlte Temperatur [°C]                      |
| visibility_m       | integer         | Sichtweite [m]                                 |

#### Zusätzliche Felder (optional, aus Issue #497)
| Feld               | Typ              | Beschreibung                                   |
|--------------------|-----------------|------------------------------------------------|
| cloud_low_pct      | integer (0–100) | Tiefwolken-Anteil [%]                          |
| pop_pct            | integer (0–100) | Niederschlagswahrscheinlichkeit [%] (Duplikat deprecated — siehe pop_pct Basis-Feld) |
| wind_direction_deg | integer (0–359) | Windrichtung [Grad], 0=N/90=O. Python nimmt `wind_dir_deg=` als Alias an und kanonisiert (`src/app/models.py`, #435) — auf der Leitung heißt das Feld `wind_direction_deg` |
| cloud_mid_pct      | integer (0–100) | Mittelhohe Wolken (3–8 km) [%]                 |
| cloud_high_pct     | integer (0–100) | Hohe Wolken (ab 8 km) [%]                      |
| cloud_total_model_pct | integer (0–100) | Gesamtbewölkung des Modells [%], unverändert (nur Transparenz/Prüfung, ADR-0122). **Nur Python-DTO**, nicht im Go-Spiegel |
| uv_index           | float           | UV-Index                                       |
| wmo_code           | integer (0–99)  | WMO-Wettercode                                 |
| is_day             | integer (0/1)   | 1 = Tag, 0 = Nacht (Open-Meteo)                |
| dni_wm2            | float           | Direktnormalstrahlung [W/m²]                   |
| confidence_pct     | integer (0–100) | Ensemble-Verlässlichkeit, lead-time-gedeckelt — **keine wählbare Metrik** (#710) |
| spread_t2m_k       | float           | Ensemble-σ Temperatur [K]                      |
| spread_precip_mm   | float           | Ensemble-σ Niederschlag [mm]                   |

Go-Spiegel: `internal/model/forecast.go::ForecastDataPoint` trägt die Basis-, Wintersport- und diese
Zusatzfelder (alle `omitempty`), **nicht** `symbol` und **nicht** die Gewitter-Roh-/Zusatzfelder unten —
die existieren nur im Python-DTO. `ForecastMeta` (Go): `provider`, `model`, `run`, `grid_res_km`,
`interp`, `stations_used`, `fallback_model`, `fallback_metrics`; Hülle `Timeseries` = `{timezone, meta, data}`.

#### Gewitter-Zusatzfeld Météo-France (optional, Issue #1457 S2a)
| Feld                          | Typ           | Beschreibung                                   |
|-------------------------------|---------------|-------------------------------------------------|
| lightning_density_per_km2_3h  | float \| None | Erwartete Blitzdichte [Blitze/km²/3h], Météo-France AROME, Coverage `AVERAGE_LIGHTNING_STRIKE_DENSITY_OVER_3HOURS__GROUND_OR_WATER_SURFACE` (Konstante `providers.meteofrance.LIGHTNING_COVERAGE`; die Kurzform `LITOTA3` existiert beim Dienst **nicht** — sie war bis `c33e7b28` eingetragen und ließ jeden Abruf lautlos in 404 laufen, s. #1457). Der GRIB-Lauf wird mit **eigenem** Sicherheitsabstand von 6 h gewählt (`THUNDER_RUN_SAFETY_HOURS`) und fällt bei 404 auf bis zu zwei ältere Läufe zurück; der Nullpunkt der Stunden-Offsets bleibt der 3-h-Lauf der Grundvorhersage, sonst driftete die Blitzdichte-Zeitachse gegen sie. Befüllt über den **gemeinsamen** Anreicherungsweg `providers/thunder_enrichment.py::enrich_thunder`, der im regulären Rückgabeweg von `OpenMeteoProvider.fetch_forecast` hängt (nicht nur bei Totalausfall der Hauptquelle) — kennt keinen Providernamen, sondern schlägt die zuständige Quelle in der **eigenen** Zuständigkeitstabelle `providers/thunder_routing.py` nach (getrennt von der Grundvorhersage-Tabelle `providers/region_routing.py`, weil die Zuständigkeit **größenabhängig** ist, s. `docs/reference/decision_matrix.md`) und ruft sie über das optionale Protokoll `ThunderSignalProvider` (`providers/base.py`). Heute trägt nur `fr_direct` (Frankreich/Korsika) diese Tabelle ein; ein zweiter Dienst wird wirksam, indem er das Protokoll erfüllt und eine Zeile in `thunder_routing.py` bekommt — ohne dass diese Anreicherungsstelle angefasst wird. Orte außerhalb des geladenen Abfragefensters bekommen `None` (verworfen), nicht den Randwert eines fremden Ortes. **Bewusst eigenes Feld** — NICHT zusammengelegt mit dem DWD-Blitzpotenzial (`cape_jkg`/`thunder_level`): Météo-France liefert eine **Dichte** (Blitze je Fläche/3h, Messwerte ~0,1–0,2), DWD ein **Potenzial** (Energiegröße in J/kg, Messwerte ~88) — verschiedene Größen, verschiedene Skalen, ein gemeinsames Feld mit einer Schwelle wäre ein stiller Fehler. `None` heißt **„keine Aussage"**, nie „kein Gewitter". |
| hail_potential_mf             | float \| None | Hagel-**Rohwert** Météo-France AROME (#1507 S5c), nur Frankreich/Korsika (`fr_direct`, dieselbe Zuständigkeitstabelle `thunder_routing.py` wie oben). Coverage `HAIL__GROUND_OR_WATER_SURFACE` (Konstante `providers.meteofrance.HAIL_COVERAGE`, Periodensuffix `_PT1H` in `HAIL_COVERAGE_SUFFIX`) — live gegen `GetCapabilities`/`DescribeCoverage` verifiziert (`tests/tdd/test_hail_coverage_name_live.py`): `<ows:Title>Total hail precipitation</ows:Title>`, uom `kg kg-1` (Massenanteil, **keine** Dichte wie die Blitzdichte oben). Bewusst **nicht** `GRAUPEL__GROUND_OR_WATER_SURFACE` — anderer Titel (`Total graupel precipitation`), andere Niederschlagsform. Abruf über `fetch_hail_signals_multi()`, dünner Wrapper um dieselbe parametrisierte Sammelabruf-Funktion wie `lightning_density_per_km2_3h` — teilt sich **dasselbe** Zeitbudget (`FETCH_DEADLINE_SECONDS`), kein zweites unabhängiges Budget. Fail-soft: `None` bei Fehler/Zeitüberschreitung/außerhalb Modellgebiet, **niemals** `0`. **Bewusst eigenes Feld** — NICHT zusammengelegt mit `hail_potential_grau_gsp` (DWD, andere Quelle/Größe/Skala) und **keine** Kombination mit `hail_flag` (#1475 S5a, WMO-Code-basiert): `MeteoFranceDirectProvider` setzt strukturell keinen `wmo_code`, eine Cross-Provider-Feldfusion existiert architektonisch nicht (Known Limitation, s. Spec). Reiner Rohwert, kein Renderer-Anschluss in dieser Scheibe. `None` heißt **„keine Aussage"**. Details: `docs/specs/modules/feat_1507_s5c_hagel_mf_fr.md`. |
| thunder_probability_pct  | integer \| None | Gewitter-**Wahrscheinlichkeit** 0–100 % — die zweite, von der Stärke unabhängige Achse (PO-Vorgabe 2026-08-03: *Der bisherige Wert beschreibt die Stärke*). `None` heißt **keine Aussage**, nie 0 %. **Seit Issue #1983 (2026-09-19, ADR-0073) im Trip-Briefing-Pfad befüllt:** Anteil der gültigen Open-Meteo-Ensemble-Member (ICON-EPS + GEFS inkl. Kontrollläufe, ohne ECMWF) mit Gewittercode (95/96/99) je Stunde, `None` bei < 20 gültigen Werten. Der Wert speist ausschließlich die interne Fusion (`app.thunder_scale`, ADR-0073) — ≥ 60 % hebt die fusionierte Stufe auf `HIGH` (Signal `modelllauf`), < 10 % dämpft sie um eine Stufe (außer bei Radar-Bestätigung), 10–59 % neutral. **Weiterhin kein eigener Renderer-Anschluss als Prozentzahl** — das Feld erscheint in keiner Ausgabe als Zahl, nur indirekt über die davon beeinflusste Stufe `thunder_level`. Der `fetch_forecast(enrich_ensemble=True)`-interne Pfad (`trip_forecast.py`, `services/forecast.py`) bekommt nur die Typanpassung auf `EnsembleHourStats`, keine `modelllauf`-Semantik (Known Limitation, Spec `docs/specs/modules/feat_1983_gewitter_modelllauf_mehrheit.md`). Ursprüngliche Messung (2026-08-02, GR20, ohne die ≥20-Member-Regel): 19 von 40 = 47 %. |

#### Gewitter-Zusatzfelder DWD (optional, Issue #1457 S2b + S2c)
| Feld                          | Typ           | Beschreibung                                   |
|-------------------------------|---------------|-------------------------------------------------|
| lightning_potential_lpi_jkg   | float \| None | DWD-Blitzpotenzial (`lpi`, J/kg) — **zwei Quellen, ein Feld**: für Deutschland/Alpen/Österreich liefert ICON-D2 (2,2 km, S2b, Messwerte typisch ~88, Fehlwert-Marker 9999.0 empirisch ermittelt), für den Rest Europas liefert ICON-EU (~6,5 km, S2c, externer Abrufname `lpi_con_max`, live gegen `opendata.dwd.de` verifiziert). ICON-EU kennt **keinen** festen Fehlwert-Sentinel — dort wird stattdessen die Fehlwert-Markierung der GRIB2-Antwort selbst geprüft (`dataset.nodata`/NaN). Welcher der beiden Dienste einen konkreten Wert geliefert hat, steht **nicht im Feld selbst**, sondern ist im Regelfall über die Position rekonstruierbar (`providers/thunder_routing.py::thunder_provider_for` → `de_direct` oder `eu_direct`) — fachlich dieselbe Energiegröße, deshalb bewusst kein zweites Feld. **Seit #1492 Scheibe 2a / ADR-0047 gilt diese Rückrechnung nicht mehr uneingeschränkt:** fällt die zuständige Quelle wirklich aus, liefert eine benannte Vertretung (`de_direct → eu_direct`, `fr_direct → eu_direct`); die Position nennt dann nur noch den *Zuständigen*, nicht den tatsächlichen *Lieferanten*. Maßgeblich ist ab dann `ForecastMeta.fallback_model` / `fallback_reason` (`"thunder_source_unavailable"`) / `fallback_metrics` — wobei `fallback_model` einen bereits vorhandenen Grundvorhersage-Fallback (#1115) nicht überschreibt (Merge-Schutz), der Gewitter-Wechsel also unter Umständen **nur** in `fallback_metrics` steht. ⚠️ Bei Vertretung von `fr_direct` wechselt zudem die Messgröße: statt der Blitz**dichte** (`lightning_density_per_km2_3h`, Météo-France) wird das Blitz**potenzial** dieses Feldes befüllt — verschiedene Skalen, deshalb schreibt die Vertretung strukturell in das Feld der Ersatzquelle und nie in das der Primärquelle. Befüllt über den gemeinsamen Anreicherungsweg `providers/thunder_enrichment.py::enrich_thunder`, angehängt im regulären Rückgabeweg von `OpenMeteoProvider.fetch_forecast`. Zuständigkeitstabelle `providers/thunder_routing.py::thunder_provider_for` trägt seit S2b den Eintrag `DE_ALPEN` (43.17–58.09 N / −3.95–20.35 O) → `de_direct`, seit S2c zusätzlich die Catch-all-Zeile `EU_REST` (ganze Welt, first-match-wins **letzte** Zeile) → `eu_direct`. **Bewusst getrennt von S2a** (Météo-France Blitzdichte): DWD liefert ein **Potenzial** (Energiegröße), Météo-France eine **Dichte** (Blitze je Fläche/3h) — verschiedene Größen, verschiedene Skalen, ein gemeinsames Feld mit einer Schwelle wäre ein stiller Fehler. `None` heißt **„keine Aussage"**, nie „kein Signal". **Seit #1474c viertes Signal in der Gewitterstufen-Fusion** (`thunder_level_from_signals()`, `output/metric_format.py`) — **seit #1679 gebietsabhängige** Schwellentabelle (`model_registry.LPI_THRESHOLDS_JKG`/`lpi_thresholds_jkg()`, s. `docs/reference/decision_matrix.md`): DE_ALPEN (ICON-D2, `de_direct`) unter 1 J/kg → `NONE`, 1 bis unter 30 → `LOW`, 30 bis unter 50 → `MED`, ab 50 → `HIGH` (alle drei Werte belegt, Bína et al., Atmospheric Research/ASR Copernicus 2022); EU_REST (ICON-EU, `eu_direct`) bleibt als Interim **unverändert** bei unter 5 → `NONE`, 5 bis unter 20 → `LOW`, 20 bis unter 50 → `MED`, ab 50 → `HIGH` (5/50 belegt, 20 interpoliert), bis #1678 eine eigene Eichung liefert. Beide Gebiete befüllen dasselbe Feld, aber über getrennte Schwellen. |
| hail_potential_grau_gsp       | float \| None | DWD ICON-D2 Hagel-Potenzial (`grau_gsp`, Graupel-Akkumulation) für Deutschland/Alpen/Österreich. Akkumulation gegenüber dem Nullpunkt-Lauf gerechnet (Anker-Abruf wie `precip_1h_mm` / `tot_prec`-Muster). Fehlwert-Marker 9999.0. Befüllung analog `lightning_potential_lpi_jkg`, über `de_direct` → `thunder_enrichment.py`. **Bleibt für ICON-EU-Gebiete (S2c, `eu_direct`) dauerhaft `None`** — ICON-EU liefert kein Hagel-Pendant zu `grau_gsp`, beabsichtigt, keine offene Lücke. **Reine Rohdaten**, kein Anschluss an Renderer und **keine Stufenbildung** — anders als `lightning_potential_lpi_jkg` (s. dort) bleibt Hagel außen vor, das ist S5/#1475. `None` heißt **„keine Aussage"**. |

#### Gewitter-Rohgrößen DWD (optional, Issue #1531)
Sieben zusätzliche DWD-Größen, reiner Datenabruf — **keine Einstufung, keine Schwellen, kein
Renderer-Anschluss** (Scope-Abgrenzung der Spec `docs/specs/modules/feat_1531_s1_dwd_gewittergroessen.md`).
Fehlwert-Marker 9999.0 (außerhalb Modellgebiet) wird bei allen sieben zu `None`.

| Feld                              | Typ           | Beschreibung                                   |
|------------------------------------|---------------|-------------------------------------------------|
| supercell_index_sdi2_1s           | float \| None | Superzellenindex (`sdi_2`, 1/s) — nur ICON-D2 (DE/Alpen/AT), **vorzeichenbehaftet** (antizyklonale Rotation bleibt negativ im Feld). |
| convective_inhibition_jkg         | float \| None | Konvektionshemmung (`cin_ml`, J/kg) — ICON-D2 **und** ICON-EU. **Zweiter** Fehlwert-Marker −999,9 (ICON-D2, ca. 46 % der Gitterpunkte) wird zusätzlich zu 9999,0 zu `None`. |
| cape_ml_jkg                       | float \| None | Mixed-Layer-CAPE (`cape_ml`, J/kg) — ICON-D2 **und** ICON-EU, **eigenes** Feld getrennt von `cape_jkg` (andere Quelle, #1419 §3.1/§5: je Größe ein eigenes Feld). |
| lightning_potential_max_lpi_jkg   | float \| None | Blitzpotenzial-Maximum (`lpi_max`, J/kg) — nur ICON-D2 (ICON-EU liefert stattdessen `lpi_con_max` in `lightning_potential_lpi_jkg`, s. o.). |
| updraft_helicity_max_m2s2         | float \| None | Updraft-Helizität, Gesamtsäule (`uh_max`, m²/s²) — nur ICON-D2. |
| updraft_helicity_max_med_m2s2     | float \| None | Updraft-Helizität, mittlere Schicht (`uh_max_med`, m²/s²) — nur ICON-D2. |
| updraft_helicity_max_low_m2s2     | float \| None | Updraft-Helizität, untere Schicht (`uh_max_low`, m²/s²) — nur ICON-D2. |

Alle drei `uh_max*`-Varianten werden bewusst parallel geholt, weil die DWD-Felddefinition der
Schichtgrenzen nicht auffindbar ist (s. Spec „Known Limitations"). ICON-EU liefert außerdem
`cape_con` providerintern (`src/providers/dwd_eu.py`), aber **ohne** eigenes Modellfeld —
kein Zwilling zu `cape_ml_jkg`.

#### Gewitter-Rohgrößen GeoSphere AROME Österreich (optional, Issue #1758)
Zwei zusätzliche, **additive** Größen (ADR-0057) — reiner Datenabruf, **keine Einstufung, keine
Schwellen, keine Fusion, kein Renderer-Anschluss** (Scope-Abgrenzung der Spec
`docs/specs/modules/feat_1758_geosphere_cape_cin.md`). Ergänzt den DWD für das Gebiet
`DE_ALPEN` (inkl. Österreich), ohne ihn zu verdrängen — beide Quellen liefern gleichzeitig
(`providers/thunder_routing.py::thunder_providers_for`).

| Feld                                          | Typ           | Beschreibung                                   |
|------------------------------------------------|---------------|-------------------------------------------------|
| cape_geosphere_jkg                            | float \| None | CAPE (`cape`, dimensionsgleich zu J/kg, `m2 s-2`) — GeoSphere AROME, 2,5 km. **Eigenes** Feld getrennt von `cape_jkg` (Open-Meteo) **und** `cape_ml_jkg` (DWD): `reihe.meta.model="AROME"` würde über `normalize_model_id()` sonst die **Météo-France**-CAPE-Eichleiter ziehen (`model_registry.py:43`, Fehlertyp #1678) — mitbenutzen von `cape_jkg` ist deshalb strukturell verboten, nicht nur unerwünscht. Keine Umrechnung: `m2 s-2` und `J kg-1` sind dimensionsgleich, die Zahl bleibt unverändert. |
| convective_inhibition_geosphere_jkg           | float \| None | Konvektionshemmung (`cin`, J kg-1) — GeoSphere AROME, dieselbe Begründung für das eigene Feld wie oben. Live gemessen durchgängig 0,0 bis −0,1 — kein Sentinel-Wert bekannt (Known Limitations der Spec). |

Zuständigkeit: `thunder_routing._REGIONS`, Zeile `DE_ALPEN`, trägt seit #1758 die Zusatzquelle
`geosphere` neben der Primärquelle `de_direct` — **begrenzt auf das tatsächliche AROME-Gitter**
(`geosphere.AROME_BOUNDS`/`arome_grid_covers()`, gemessen `bbox = [42.981, 5.498, 51.819,
22.102]`), NICHT das gesamte, größere `DE_ALPEN`-Zuständigkeitsrechteck — Punkte wie Hamburg
oder Berlin liegen in `DE_ALPEN`, aber außerhalb des AROME-Gitters und bekommen `geosphere`
deshalb gar nicht erst zugewiesen (sonst garantierter HTTP-400-Abruf bei jedem Lauf). Abruf ist
ein **eigener, gekapselter** Request (`GeoSphereProvider.fetch_thunder_signals_named`, Vorbild
`fetch_snowgrid`) — NICHT Teil von `NWP_PARAMS`/`fetch_nwp_forecast`, damit ein künftiger
Namenswechsel bei `cape`/`cin` nie die Grundvorhersage (Temperatur/Wind/Schnee) mitreißt: ein
unbekannter Parametername lässt bei GeoSphere den **gesamten** Abruf mit HTTP 400 scheitern
(live gemessen). Läuft bewusst OHNE Retry (der Grundvorhersage-Retry mit bis zu 5 Versuchen und
Backoff bis 60s würde ein knappes Budget sprengen) und mit eigenem, kurzem Zeitbudget
(`THUNDER_FETCH_TIMEOUT_SECONDS`, 3s — echte Antwortzeit gegen den Produktiv-Endpunkt gemessen
2026-08-18: ~0,25–0,29s, s. ADR-0057). Der
Fill-only-Wächter gilt seit #1758 nur noch für die Primärquelle je Gebiet — Zusatzquellen wie
`geosphere` werden bei jedem Anreicherungslauf versucht, solange sie zuständig sind (ADR-0057).

### Provenance (Meta, Pflicht)
- `provider`, `model`, `run`, `interp`, `grid_res_km`, optional `stations_used[]`

---

## 3) Risk Engine
### Input
- Liste von Forecast Timeseries
- Konfiguration mit Schwellenwerten (z. B. `max_wind_kmh = 50`, `thunder_level = HIGH`)

### Output
```json
{
  "risks": [
    { "type": "thunderstorm", "level": "high", "from": "14:00Z" },
    { "type": "rain", "level": "moderate", "amount_mm": 12 }
  ]
}
```

---

## 4) Report Formatter
### Input
- Forecast DTOs
- Risk Output
- DebugBuffer

### Output (String)
```
Abendbericht: Morgen 25°C, leichter Wind (22 km/h), Regenwahrscheinlichkeit 20%.
Risiko: Gewitter ab 14:00 Uhr wahrscheinlich.
```

**Debug-Block**: wird 1:1 aus `DebugBuffer.email_subset()` übernommen und an E-Mail angehängt; die Console zeigt zusätzlich die vollständige Debug-Ausgabe.

---

## 5) Thunder Logic (Ultra-MVP)
- **MOSMIX**: `ww ∈ {95,96,99} ⇒ HIGH`; elif `CAPE ≥ 800 ⇒ MED`; else `NONE`
- **MET**: `symbol_code` enthält `"thunder"` ⇒ HIGH, sonst NONE
- **NOWCASTMIX**: `nowcast_thunder == true` ⇒ HIGH, sonst NONE

---

## 6) Avalanche Report (Separates DTO)

Lawinenlagebericht als eigenstaendiges Datenobjekt (nicht Teil von NormalizedTimeseries).

### Beispiel
```json
{
  "meta": {
    "provider": "EUREGIO",
    "region_id": "AT-07",
    "region_name": "Tirol",
    "valid_from": "2025-12-27T17:00Z",
    "valid_to": "2025-12-28T17:00Z",
    "published": "2025-12-27T16:00Z"
  },
  "danger": {
    "level": 3,
    "level_text": "erheblich",
    "elevation_above_m": 2000,
    "level_below": 2,
    "trend": "steady"
  },
  "problems": [
    {
      "type": "wind_slab",
      "aspects": ["N", "NE", "E", "NW"],
      "elevation_from_m": 2000,
      "elevation_to_m": 3000
    }
  ],
  "snowpack": {
    "structure": "moderate",
    "description": "Die Schneedecke ist maessig verfestigt..."
  }
}
```

### Feldliste

#### Meta
| Feld          | Typ      | Beschreibung                          |
|---------------|----------|---------------------------------------|
| provider      | enum     | SLF, EUREGIO, ZAMG                    |
| region_id     | string   | Regions-ID (z.B. "AT-07")             |
| region_name   | string   | Regionsname (z.B. "Tirol")            |
| valid_from    | datetime | Gueltigkeit Start                     |
| valid_to      | datetime | Gueltigkeit Ende                      |
| published     | datetime | Veroeffentlichungszeitpunkt           |

#### Danger
| Feld             | Typ     | Beschreibung                                |
|------------------|---------|---------------------------------------------|
| level            | int 1-5 | Europaeische Lawinengefahrenskala           |
| level_text       | string  | gering/maessig/erheblich/gross/sehr gross   |
| elevation_above_m| integer | Hoehengrenze (Stufe gilt oberhalb)          |
| level_below      | int 1-5 | Stufe unterhalb der Hoehengrenze (optional) |
| trend            | enum    | increasing, steady, decreasing              |

#### Problems (Array)
| Feld             | Typ      | Beschreibung                             |
|------------------|----------|------------------------------------------|
| type             | enum     | new_snow, wind_slab, persistent_weak, wet_snow, gliding_snow |
| aspects          | string[] | Expositionen (N, NE, E, SE, S, SW, W, NW) |
| elevation_from_m | integer  | Untergrenze                              |
| elevation_to_m   | integer  | Obergrenze                               |

---

## 7) Erweiterte Risk Engine

### Neue Risiko-Typen (Wintersport)
```json
{
  "risks": [
    {"type": "thunderstorm", "level": "high", "from": "14:00Z"},
    {"type": "rain", "level": "moderate", "amount_mm": 12},
    {"type": "avalanche", "level": "high", "danger_level": 4, "problems": ["wind_slab"]},
    {"type": "snowfall", "level": "moderate", "amount_cm": 30, "from": "18:00Z"},
    {"type": "wind_chill", "level": "high", "feels_like_c": -25},
    {"type": "poor_visibility", "level": "moderate", "visibility_m": 50}
  ]
}
```

### Schwellenwerte (konfigurierbar)
| Risiko         | LOW       | MODERATE    | HIGH      |
|----------------|-----------|-------------|-----------|
| avalanche      | Stufe 1-2 | Stufe 3     | Stufe 4-5 |
| snowfall (24h) | <10 cm    | 10-30 cm    | >30 cm    |
| wind_chill     | >-10°C    | -10 bis -20°C| <-20°C   |
| visibility     | >200 m    | 50-200 m    | <50 m     |
| gust           | <50 km/h  | 50-80 km/h  | >80 km/h  |

---

## 8) GPX Trip Planning (Story 1, 2, 3)

### Story 1: GPX Upload & Segment-Planung

#### GPXTrack
| Feld                 | Typ                   | Beschreibung                              |
|----------------------|-----------------------|-------------------------------------------|
| points               | list[GPXPoint]        | Track-Points (Koordinaten + Elevation)     |
| waypoints            | list[GPXWaypoint]     | Optional Waypoints (Gipfel, Hütten)        |
| total_distance_km    | float                 | Gesamt-Distanz der Route [km]              |
| total_ascent_m       | float                 | Gesamt-Aufstieg [m]                        |
| total_descent_m      | float                 | Gesamt-Abstieg [m]                         |

#### GPXPoint
| Feld                    | Typ            | Beschreibung                               |
|-------------------------|----------------|--------------------------------------------|
| lat                     | float          | Breitengrad                                 |
| lon                     | float          | Längengrad                                  |
| elevation_m             | float \| None  | Höhe über Meer [m]                          |
| distance_from_start_km  | float          | Kumulative Distanz vom Start [km]           |

#### GPXWaypoint
| Feld         | Typ            | Beschreibung                  |
|--------------|----------------|-------------------------------|
| name         | str            | Name des Wegpunkts             |
| lat          | float          | Breitengrad                    |
| lon          | float          | Längengrad                     |
| elevation_m  | float \| None  | Höhe über Meer [m]             |

#### DetectedWaypoint
| Feld         | Typ               | Beschreibung                                     |
|--------------|-------------------|--------------------------------------------------|
| type         | WaypointType      | GIPFEL, TAL, PASS                                 |
| point        | GPXPoint          | Koordinaten + Elevation                           |
| prominence_m | float             | Höhen-Prominenz [m]                               |
| name         | str \| None       | Optional aus GPX-Waypoint                         |

#### TripSegment
| Feld         | Typ       | Beschreibung                                     |
|--------------|-----------|--------------------------------------------------|
| segment_id   | int       | Segment-Nummer (1-basiert)                        |
| start_point  | GPXPoint  | Start-Koordinaten + Elevation                     |
| end_point    | GPXPoint  | End-Koordinaten + Elevation                       |
| start_time   | datetime  | Start-Zeit (berechnet)                            |
| end_time     | datetime  | End-Zeit (berechnet)                              |
| duration_hours | float   | Segment-Dauer [h]                                 |
| distance_km  | float     | Segment-Distanz [km]                              |
| ascent_m     | float     | Segment-Aufstieg [m]                              |
| descent_m    | float     | Segment-Abstieg [m]                               |
| adjusted_to_waypoint | bool | Hybrid-Segmentierung angewendet?            |
| waypoint     | DetectedWaypoint \| None | Wegpunkt (falls angepasst)        |

#### EtappenConfig
| Feld               | Typ      | Beschreibung                                |
|--------------------|----------|---------------------------------------------|
| gpx_file           | str      | Pfad zur GPX-Datei                           |
| start_time         | datetime | Start-Zeit der Etappe                        |
| speed_flat_kmh     | float    | Gehgeschwindigkeit Ebene [km/h] (z.B. 4.0)   |
| speed_ascent_mh    | float    | Steig-Geschwindigkeit [Hm/h] (z.B. 300)      |
| speed_descent_mh   | float    | Abstiegs-Geschwindigkeit [Hm/h] (z.B. 500)   |

---

### Story 2: Wetter-Engine für Trip-Segmente

#### SegmentWeatherData
| Feld        | Typ                      | Beschreibung                               |
|-------------|--------------------------|--------------------------------------------|
| segment     | TripSegment              | Segment aus Story 1                        |
| timeseries  | NormalizedTimeseries \| None | Volle stündliche Wetterdaten (None bei Fehler) |
| aggregated  | SegmentWeatherSummary    | Aggregierte Werte (MIN/MAX/AVG)            |
| fetched_at  | datetime                 | Zeitpunkt des API-Abrufs                   |
| provider    | str                      | Verwendeter Provider (GEOSPHERE, etc.)     |
| has_error   | bool                     | True wenn Provider-Fehler nach Retry-Exhaustion (WEATHER-04) |
| error_message | str \| None            | Fehlernachricht bei has_error=True (WEATHER-04) |

#### SegmentWeatherSummary
| Feld                  | Typ                  | Beschreibung                                    |
|-----------------------|----------------------|-------------------------------------------------|
| temp_min_c            | float \| None        | Minimale Temperatur im Segment [°C]              |
| temp_max_c            | float \| None        | Maximale Temperatur im Segment [°C]              |
| temp_avg_c            | float \| None        | Durchschnittstemperatur [°C]                     |
| wind_max_kmh          | float \| None        | Maximale Windgeschwindigkeit [km/h]              |
| gust_max_kmh          | float \| None        | Maximale Böengeschwindigkeit [km/h]              |
| precip_sum_mm         | float \| None        | Gesamt-Niederschlag [mm]                         |
| cloud_avg_pct         | int \| None          | Durchschnittliche Bewölkung [%]                  |
| cloud_low_avg_pct     | int \| None          | Durchschnittliche tiefe Bewölkung [%] (#1392)    |
| cloud_mid_avg_pct     | int \| None          | Durchschnittliche mittelhohe Bewölkung [%] (#1392) |
| cloud_high_avg_pct    | int \| None          | Durchschnittliche hohe Bewölkung [%] (#1392)     |
| humidity_avg_pct      | int \| None          | Durchschnittliche Luftfeuchtigkeit [%]           |
| thunder_level_max     | ThunderLevel \| None | Maximale Gewitter-**Stärke** (NONE, LOW, MED, HIGH — seit #1474 vierstufig) |
| visibility_min_m      | int \| None          | Minimale Sichtweite [m]                          |
| dewpoint_avg_c        | float \| None        | Durchschnittlicher Taupunkt [°C]                 |
| pressure_avg_hpa      | float \| None        | Durchschnittlicher Luftdruck [hPa]               |
| wind_chill_min_c      | float \| None        | Minimale gefühlte Temperatur [°C]                |
| snow_depth_cm         | float \| None        | Schneehöhe [cm] (optional, Winter)               |
| freezing_level_m      | int \| None          | Nullgradgrenze [m] (optional, Winter)            |
| snowfall_limit_m      | int \| None          | Schneefallgrenze [m] — MIN über das Segment (#1391) |
| thunder_onset_utc     | datetime \| None     | **Beginn** des Gewitters (#1468): erste Stunde **im Tagesfenster** mit Gewitterstufe ≥ `LOW`, als naiver UTC-Zeitstempel (Hausnorm `src/utils/timezone.py`), **keine** Stundenzahl. `None`, wenn im Fenster kein Gewitter auftritt — ebenso bei Wetter-Ankern aus der Zeit vor #1468 (additives Feld, alte Anker laden unverändert). Maßgeblich ist das **für die Tour konfigurierte** Tagesfenster (`day_window_start_hour`/`day_window_end_hour`), damit Alarm und Briefing dieselbe Uhrzeit nennen |
| precip_heavy_onset_utc | datetime \| None    | **Beginn** des Starkregens (#1468), gleiche Semantik: erste Stunde im Tagesfenster mit einer Regenintensität ≥ 4,0 mm/h (dieselbe Schwelle wie `radar_service.INTENSITY_HEAVY`). Datenquelle ist `precip_rate_mmph`, wo der Provider sie liefert (Geosphere), sonst der Stundenwert `precip_1h_mm` (Open-Meteo führt keine Rate) — bei 1-Stunden-Auflösung dieselbe Zahl |
| wind_direction_avg_deg | int \| None        | Mittlere Windrichtung [Grad] (Python-Alias `wind_dir_deg_avg=`) |
| precip_type_dominant  | PrecipType \| None   | Vorherrschender Niederschlagstyp                 |
| pop_max_pct           | int \| None          | Max. Niederschlagswahrscheinlichkeit [%]         |
| cape_max_jkg          | float \| None        | Max. CAPE [J/kg]                                 |
| uv_index_max          | float \| None        | Max. UV-Index                                    |
| snow_new_sum_cm       | float \| None        | Neuschnee-Summe [cm]                             |
| dominant_wmo_code     | int \| None          | Schwerster WMO-Code im Segment                   |
| sunny_hours           | float \| None        | Sonnenstunden [h] (#347) — **Go-Struct heißt abweichend `sunny_hours_h`** |
| aggregation_config    | dict[str, str]       | Metadata: Aggregations-Funktionen pro Metrik     |

Go-Spiegel `internal/model/segment.go::SegmentWeatherSummary` (alle `omitempty`): `temp_min_c`,
`temp_max_c`, `temp_avg_c`, `wind_max_kmh`, `gust_max_kmh`, `wind_direction_avg_deg`, `precip_sum_mm`,
`precip_type_dominant`, `cloud_avg_pct`, `humidity_avg_pct`, `thunder_level_max`, `visibility_min_m`,
`freezing_level_m`, `wind_chill_min_c`, `pop_max_pct`, `cape_max_jkg`, `pressure_avg_hpa`,
`dewpoint_avg_c`, `uv_index_max`, `sunny_hours_h`, `snow_depth_cm`, `snow_new_sum_cm`,
`dominant_wmo_code`. Der Go-Struct wird von keinem Handler/Store referenziert (Stand 2026-10-21) —
maßgeblich ist das Python-DTO (`src/app/models.py`); die übrigen Python-Felder (Cloud-Schichten,
Onset-Zeiten, `snowfall_limit_m`, `dni_avg_wm2`, `confidence_pct_min`, `hail_flag` u. a.) fehlen in Go.

#### SegmentWeatherCache
| Feld        | Typ                  | Beschreibung                         |
|-------------|----------------------|--------------------------------------|
| segment_id  | str                  | Eindeutige Segment-ID                 |
| data        | SegmentWeatherData   | Gecachte Wetterdaten                  |
| fetched_at  | datetime             | Zeitpunkt des Cache-Eintrags          |
| ttl_seconds | int                  | Time-to-Live [s] (default: 3600)      |

#### WeatherChange
| Feld        | Typ               | Beschreibung                                      |
|-------------|-------------------|----------------------------------------------------|
| metric      | str               | Metrik-Name (z.B. "temperature", "wind")           |
| old_value   | float             | Alter Wert                                         |
| new_value   | float             | Neuer Wert                                         |
| delta       | float             | Absolute Änderung                                  |
| threshold   | float             | Konfigurierbarer Schwellenwert                     |
| severity    | str               | "minor", "moderate", "major"                       |
| direction   | str               | "increase", "decrease"                             |
| segment_id  | str               | ID der Etappe, in der die Änderung erkannt wurde (z.B. "1", "2", "Ziel"); Default `""`, wird vom Detector befüllt (Issue #131). |
| occurred_at | datetime \| None  | Zeitpunkt des auslösenden Spitzenwerts, UTC-aware; `None` wenn nicht bestimmbar (Best-effort). Die Formatierung in die Ortszeit passiert erst in der Projektionsschicht (`output/renderers/alert/project.py`), nicht beim Erzeugen dieses DTOs (Issue #1386). |

**Beginn-Verschiebungen (#1468) nutzen dasselbe DTO mit anderer Werte-Bedeutung.**
Trägt `metric` eines der beiden Beginn-Felder (`thunder_onset_utc`,
`precip_heavy_onset_utc`), dann sind `old_value`/`new_value` **Epochensekunden**
(nicht Messwerte) und `delta`/`threshold` **Sekunden** (nicht Einheiten der Größe).
Grund: die Differenz zweier Epochensekunden ist die echte Zeitspanne, auch über die
Kalendergrenze — 23:00 → 01:00 sind 2 Stunden später, nicht 22 Stunden früher.
`direction` ist `"decrease"` für einen **vorgezogenen** und `"increase"` für einen
**verzögerten** Beginn; `occurred_at` bleibt `None`, weil der Wert selbst bereits ein
Zeitpunkt ist. Uhrzeiten und Richtungswort entstehen erst in der Projektionsschicht
(`output/renderers/alert/project.py`), wo die Ortszeit bekannt ist — deshalb erscheinen
die Werte im Alarm-Protokoll (`value`/`previous_value`, #1954) als **rohe
Epochensekunden**; die lesbare Aufbereitung dort ist als Nebenbefund in #1199 notiert.

#### TripWeatherConfig
| Feld            | Typ           | Beschreibung                                |
|-----------------|---------------|---------------------------------------------|
| trip_id         | str           | Trip-Identifier                              |
| enabled_metrics | list[str]     | Ausgewählte Metriken (Subset von 13)         |
| updated_at      | datetime      | Zeitpunkt der letzten Änderung               |

---

### Story 3: Trip-Reports (Email/SMS)

#### TripReport
| Feld           | Typ                      | Beschreibung                                    |
|----------------|--------------------------|-------------------------------------------------|
| trip_id        | str                      | Trip-Identifier                                  |
| trip_name      | str                      | Trip-Name (für Subject/Anzeige)                  |
| report_type    | str                      | "morning", "evening", "alert"                    |
| generated_at   | datetime                 | Generierungszeitpunkt                            |
| segments       | list[SegmentWeatherData] | Alle Segmente mit Wetterdaten (Story 2)          |
| email_subject  | str                      | E-Mail Subject-Zeile                             |
| email_html     | str                      | HTML-Version des Reports                         |
| email_plain    | str                      | Plain-Text-Version des Reports                   |
| sms_text       | str \| None              | SMS-Text (≤160 chars)                            |
| triggered_by   | str \| None              | "schedule" oder "change_detection"               |
| changes        | list[WeatherChange]      | Liste der Änderungen (bei Alert)                 |

#### TripReportConfig
| Feld                            | Typ         | Beschreibung                                          |
|---------------------------------|-------------|-------------------------------------------------------|
| trip_id                         | str         | Trip-Identifier                                        |
| enabled                         | bool        | Reports aktiv? (default: true) — Gesamtschalter, Master über beide Slots |
| morning_enabled                 | bool \| None | Einzel-Schalter „Morgen aktiv" (Issue #2422 S3). Fehlt/`null`/kein bool ⇒ None ⇒ Rückfall auf `enabled`. Wird nur geschrieben, wenn gesetzt (additiv). |
| evening_enabled                 | bool \| None | Einzel-Schalter „Abend aktiv" (Issue #2422 S3), Semantik wie `morning_enabled`. Regel `slot_aktiv(rc, slot)` (`src/app/models.py`): kein `report_config` ⇒ aktiv; `enabled=false` ⇒ aus; sonst Einzel-Schalter, fehlend ⇒ aktiv. Dieselbe Regel steuert Versand (`_get_active_trips`), Alarm-Vorlauf (`trip_briefing_due_at`) und die abgeleiteten flachen Trip-Felder `morning_enabled`/`evening_enabled`. |
| morning_time                    | time        | Morgen-Report Zeit (default: 07:00). Viertelstunden-Raster (Minute 00/15/30/45, Issue #2795); unzulässige Minute ⇒ HTTP 400 (Trip-POST/PUT, Preset-PUT). Lesen kappt nicht mehr auf die volle Stunde: ein nicht rasterkonformer Altwert wird beim Lesen auf die vorige Viertelstunde abgerundet (nicht zurückgeschrieben) |
| evening_time                    | time        | Abend-Report Zeit (default: 18:00), Raster und 400-Verhalten wie `morning_time` |
| timezone                        | str         | Zeitzone (default: "Europe/Vienna")                    |
| send_email                      | bool        | E-Mail senden? (default: true)                         |
| send_sms                        | bool        | SMS senden? (default: false)                           |
| send_premium_sms                | bool        | Premium-SMS (Garmin inReach) senden? (default: false, Issue #1676 S2a) — eigenständiger vierter Kanal `premium_sms`, **nur Trip-Briefing** (Alarmpfad/Ortsvergleich erst mit #1701, s. ADR-0049); Empfänger ist ausschließlich die in Scheibe S1 gelernte Rückadresse aus `user.json`, nie `sms_to`. Seit #1717 S3 auch in der Oberfläche schaltbar (Trip-Anlage + Trip-Detail) und als abgeleitetes Go-Struct-Feld `Trip.SendPremiumSms` vorhanden — `report_config.send_premium_sms` bleibt die autoritative Quelle. |
| alert_on_changes                | bool        | Alerts bei Änderungen? (default: true)                 |
| change_threshold_temp_c         | float       | Temp-Änderungs-Schwelle [°C] (default: 5.0)            |
| change_threshold_wind_kmh       | float       | Wind-Änderungs-Schwelle [km/h] (default: 20.0)         |
| change_threshold_precip_mm      | float       | Niederschlags-Schwelle [mm] (default: 10.0)            |
| include_metrics                 | list[str]   | Anzuzeigende Metriken (default: 5 Basis-Metriken)      |
| wind_exposition_min_elevation_m | float/null  | Wind-Exposition Höhen-Schwelle [m]; null = 1500m (F7c)|
| show_stage_stats                | bool        | Etappen-Kennzahlen-Raster anzeigen? (default: true, Issue #621) |
| show_quick_take_tags            | bool        | Quick-Take-Chips in HTML anzeigen? (default: true, Issue #621) |
| show_stability                  | bool        | Großwetterlage-Label anzeigen? (default: true, Issue #621) |
| show_highlights                 | bool        | Highlights/Zusammenfassung anzeigen? (default: true, Issue #621) |
| daily_summary_metrics           | list[str]   | Metriken in der Tages-Summe (default: `["precipitation","wind","visibility","thunder"]`, Issue #621) |
| show_metrics_summary            | bool        | Optionaler Metriken-Überblick am Beginn (default: false, Issue #664/795) — wenn true: farbige Pillen pro konfigurierter Metrik mit SMS-identischen Erwähnungsschwellen (seit #2422 S3, 2026-09-28: auch bei eigenem E-Mail-Kanal-Layout — die globale `sms_threshold` wird auf die kollabierte E-Mail-Liste übertragen, eine am Layout-Eintrag selbst gesetzte Schwelle behält Vorrang). **Pill-Inhalts-Format (Issue #795):** Ereignis-Metriken (wind/gust/precip/pop/thunder/visibility/humidity) zeigen „<Label> ab HH:00 · Spitze <X> um HH:00" (oder ruhige Form unter Schwelle); Bereichs-Metriken (temp/wind_chill/cloud/freezing_level/dewpoint/uv/sunshine) zeigen „<Label> min–max <Einheit>" ohne Uhrzeit. **Pill-Farbe (Issue #759/#795):** EIN Ampel-System (🟢🟡🟠🔴) pro Spitzenwert nach der Profil-Ampel des Abos (`faerbt_an("pille", …)`, seit #2799 S7a2 auch Bewölkung, tiefe Wolken, Taupunkt und Sonnenstunden-Tageswert); HTML = WCAG-AA-Vollfarb-Kapsel (weißer Text ≥4.5:1); Plain = dieselben 4 Emojis wie die Stundentabelle; Compact (7bit/ASCII) = ASCII-Schwerezeichen (grün→kein, gelb→`!`, orange→`!!`, rot→`!!!`). Ersetzt Quick-Take und blendet Tages-Summe aus. |
| show_outlook                    | bool        | Großwetterlage anzeigen? (default: true, Issue #721). Seit #3155 (2026-11-19) steuert er **nur noch die Großwetterlage** (Haken „Großwetterlage“ im Reiter Wetter, Kopf der Vollformat-Mail, zusätzlich an `show_stability`). Der 3-Tages-Ausblick (Etappen-Tabelle mit Uhrzeiten und Vorhersage-Sicherheit, `confidence_pct`) hängt nicht mehr daran. **Eine steuernde Stelle** für den Ausblick ist `outlook_reports` (Abschnitt „Tabelle … `display_config.placements`“): je Briefing `morning`/`evening`, für Trip und Orte; `[]` = Block aus. Fehlt die Tabelle (Altbestand), leitet `_legacy_outlook_reports` (`src/services/placements.py`) die Liste ab: `show_outlook: false` (nicht Kompakt) bzw. leere `outlook_metrics` = aus, sonst `multi_day_trend_reports` (`report_config`, dann `display_config`), Fallback `["evening"]`. Bestands-Trips ohne Tabelle mit `show_outlook: false` zeigen deshalb auch in Telegram keinen Ausblick mehr (bewusste Änderung). Vorbelegung bei der Anlage: Trip schreibt `multi_day_trend_reports` (beide Briefings ⇒ nur Abend; nur Morgen ⇒ Morgen), Orte-Anlage (`POST /api/compare/presets`) schreibt `display_config.placements.outlook_reports` nach derselben Regel, ohne mitgeschickte `placements` zu überschreiben. Die Kompakt-Mail und Telegram werten `show_outlook` nicht aus; SMS und Premium-SMS tragen keinen Ausblick-Block (nur das Token `TH+`, `docs/reference/sms_format.md`). `display_config.outlook_metrics` `[]` lässt den Block ebenfalls entfallen. Vorgeschichte: [ADR-0124](../adr/0124-was-steht-wo-eine-tabelle.md) Nr. 6, [ADR-0109](../adr/0109-reiterstruktur-wetter-zustellung.md) Nr. 4. |
| email_format                    | str         | E-Mail-Format-Schalter (default: `"full"`): `"full"` = multipart-HTML mit Stundentabellen (unverändert); `"compact"` = reine text/plain-Mail, nur ASCII, ohne HTML, mit fix Kopf + Metriken-Überblick + Ausblick + Footer, ~95% kleiner. Baustein-Toggles greifen bei compact NICHT. Siehe Issue #722. |
| show_yesterday_comparison       | bool        | Vortag-Vergleich-Sektion in E-Mail anzeigen? (default: true, Issues #750 #752) — wenn true und Vortag-Snapshot vorhanden: zeigt Delta-Tabelle in HTML und Plain; fehlender Snapshot führt zu sanftem Überspringen (kein Fehler). Der Toggle wirkt einheitlich auf beide Kanäle: `format_email` nullt `day_comparison` bei `false`, sodass auch die Vortag-Zeile in der ersten Telegram-Nachricht „Auf einen Blick“ (`render_telegram_bubbles()`, Issue #1001; seit #3712 ADR-0136) entfällt. |
| day_window_start_hour           | int \| null | Start des konfigurierbaren Tagesfensters für SMS/Kurzzusammenfassung/Metriken-Pillen/Telegram-Kurzübersicht und -Fußzeile sowie die Stundentabellen der Etappen — seit #3091 für ALLE Überblickswerte inkl. Temperatur, Wolken, Feuchte, nicht mehr nur Wind/Regen/Gewitter (default/null: 4, Epic #1319 Scheibe B). Ungültige Werte (außerhalb 0–23, `start >= end`) werden beim Laden still auf `null` zurückgesetzt. |
| day_window_end_hour             | int \| null | Ende des konfigurierbaren Tagesfensters, inklusive (default/null: 19, Epic #1319 Scheibe B). Dieselbe Klemmung wie `day_window_start_hour`; `compute_has_gap()` nutzt dasselbe Fenster (keine Divergenz zwischen Anzeige und Gap-Erkennung). |
| updated_at                      | datetime    | Zeitpunkt der letzten Config-Änderung                  |

#### MetricConfig (Issue #435, erweitert Issue #624)
| Feld                | Typ              | Beschreibung                                          |
|---------------------|------------------|-------------------------------------------------------|
| metric_id           | str              | Metrik-ID (z.B. `wind`, `cloud_total`, `sunshine`)     |
| enabled             | bool             | Metrik aktiv im Report? (default: true)                |
| aggregations        | list[str]        | Aggregations-Funktionen pro Segment (default: `["min","max"]`). **Seit Issue #1357, 2026-07-28 bis 2026-08-14** vom Renderer gelesen: bestimmt, welche Tagesauswertung in der Kachelzeile der Briefing-Mail erscheint. **Einzelwahl, keine Menge** (PO 2026-07-28: „Es gibt kein zusätzlich: entweder oder") — genau eine von vier sich ausschließenden Möglichkeiten galt: Spanne (`["min","max"]`), nur Tiefstwert (`["min"]`), nur Höchstwert (`["max"]`), nur Mittelwert (`["avg"]`, nur bei Größen mit `avg` im Katalog, z. B. Temperatur — bei der gefühlten Temperatur entfiel diese Möglichkeit). Fehlt das Feld ⇒ Katalog-Vorgabe (`metric_catalog.pill_default_aggregations()`, `{min,max}` ∩ berechenbar); leere Liste `[]` ⇒ bewusst keine Kachel; eine gespeicherte Liste ohne Entsprechung in den vier Möglichkeiten (Altbestand, z. B. `["min","avg"]`) wurde zur Anzeigezeit auf die nächstliegende Möglichkeit abgebildet und per `logger.warning` gemeldet — Ausnahme: der Katalog-Schreib-Default `["min","max","avg"]` bildete ohne Meldung auf Spanne ab. Bedienfläche (Segmented Control) nur für Größen mit mehr als einer berechenbaren Auswertung (heute Temperatur und gefühlte Temperatur); Details `docs/specs/modules/trip_aggregation_selection.md`.<br>**Korrektur 2026-08-15 (Issue #1728 Scheibe 1):** Dieser Wirkmechanismus auf die Kachelzeile ist entfallen — alle drei E-Mail-Pillen-Wirkorte (HTML/Plain/Compact) zeigen für „Temperatur"/„Gefühlte Temperatur" jetzt **unbedingt** die Spanne (`min`/`max`), unabhängig vom gespeicherten Wert dieses Felds; `mc.aggregations` wird an keinem dieser drei Wirkorte mehr gelesen. Das Feld selbst bleibt im Modell bestehen und `GET /api/metrics` liefert weiterhin `metrics[].aggregations` (s. oben) — nur die hier beschriebene **Wirkung** entfällt. Sichtbarkeit von `K`/`D`/`FK`/`FD` in der SMS hängt seit derselben Scheibe an vier eigenen Katalog-Größen (`temperature_day_low`/`temperature_day_high`/`wind_chill_day_low`/`wind_chill_day_high`), nicht mehr an diesem Feld — s. `docs/reference/sms_format.md` v2.27. Der Trip-Editor zeigt bis Scheibe 2 weiterhin die (jetzt wirkungslose) Auswertungswahl an — bewusste Übergangslücke. Details: `docs/specs/modules/feat_1728_s1_temp_aufloesung.md`<br>**Korrektur 2026-08-15 (Issue #1728 Scheibe 2):** Die genannte Übergangslücke ist geschlossen — der Bedienabschnitt „05 — Auswertungen" ist ersatzlos aus `WeatherMetricsTab.svelte` entfernt, der Trip-Editor zeigt die (ohnehin wirkungslose) Auswertungswahl nicht mehr an. Das Feld `MetricConfig.aggregations` bleibt im Modell und in `GET /api/metrics` bestehen, hat aber jetzt weder eine Bedienfläche noch einen Wirkort. Details: `docs/specs/modules/feat_1728_s2_editor.md`<br>**Korrektur 2026-08-15 (Issue #1728 Scheibe 3):** Das Feld `MetricConfig.aggregations` ist jetzt vollständig aus Modell (`models.py`), Loader (`loader.py`) und Editor-Speicherweg entfernt — die vorstehende Aussage „bleibt im Modell bestehen" gilt nicht mehr. Ebenfalls entfernt: die tote Katalogfunktion `metric_catalog.pill_default_aggregations()` (0 Aufrufer). **Unverändert bleibt** das davon zu unterscheidende Katalog-Metadatenfeld `metrics[].aggregations` in `GET /api/metrics` (s. u., Zeile „metrics[].aggregations") — es gehört zu `MetricEntry`, nicht zu `MetricConfig`, und versorgt weiterhin den Alarme-Reiter (`tripAlertMetricsFromCatalog.ts`). Details: `docs/specs/modules/feat_1728_s3_aggregations_cleanup.md` |
| morning_enabled     | bool \| None     | Override Morgen-Report (None = globale Einstellung)    |
| evening_enabled     | bool \| None     | Override Abend-Report (None = globale Einstellung)     |
| use_friendly_format | bool             | @deprecated (seit Issue #435) — nutze `format_mode`    |
| format_mode         | str \| None      | Format-Modus: `"raw"` \| `"scale"` \| `"simplified"` \| `"symbol"`. None = Katalog-Default |
| alert_enabled       | bool             | Alert bei Änderung dieser Metrik? (default: false)     |
| alert_threshold     | float \| None    | Schwellenwert für Alert (z.B. 5.0 für Temperatur)      |
| horizons            | dict \| None     | Pro-Metrik-Zeithorizont-Filter (None = alle sichtbar)  |
| bucket              | str              | Spalten-Gruppierung: `"primary"` (eigene Spalte) \| `"secondary"` (heute ohne eigene Ausgabe), default: `"primary"`. **Es gibt keine Detail-Zeile mehr** (PO-Entscheid 2026-06-06, #587); `secondary` bleibt nur aus Altdaten-Kompatibilität und wird seit #1741 nirgends gerendert. Was jenseits des Telegram-Spaltenbudgets liegt, erscheint in der Kurzübersicht als Tageswert plus Kappungshinweis — siehe `docs/specs/modules/fix_1741_telegram_kappungshinweis.md` |
| order               | int              | Sortier-Reihenfolge innerhalb des Buckets (default: 0) |
| sms_threshold       | float \| None    | **Ohne Wirkung seit #2792 S1c-4b** (Profil-Ampel ist die einzige Bewertung, ADR-0106). Der Wert bleibt gespeichert und wird nicht ausgewertet; die Hervorhebung in SMS/Premium-SMS/Telegram folgt `display_config.ampel` (§11 „Profil-Ampel“). Ursprünglich Issue #624 |

**Format Mode Details:**
- `raw`: Numerischer Wert mit Einheit (z.B. `18.5°C`, `22 km/h`)
- `scale`: Kategorisierte Skala (z.B. `wind_direction` → `N`, `NE`, `E`, ...)
- `simplified`: Adjektiv-Kürzel ohne Zahl (z.B. `wind: schwach`, `precip: mäßig`)
- `symbol`: Emoji-Darstellung (z.B. `cloud_total: ☁️`, `sunshine: ☀️`)

**Backward Compatibility:**
- Bestandsdaten mit nur `use_friendly_format: bool` werden beim Laden automatisch auf `format_mode` gemappt
- Schreib-Pfade persistieren beide Felder parallel: `format_mode="symbol"` → `use_friendly_format=true`; `format_mode="raw"` → `use_friendly_format=false`

---

---

## 9) GPX Proxy Endpoint (M5a)

### POST /api/gpx/parse

Leitet GPX-Upload vom SvelteKit-Frontend via Go-Proxy an Python FastAPI weiter. Die Python-Seite ruft `gpx_to_stage_data()` auf und gibt Stage-Daten mit Waypoints zurueck.

**Pfad:** Go (:8090) → Python FastAPI (:8000), beide unter `/api/gpx/parse`

#### Request

- Content-Type: `multipart/form-data`
- Body field `file`: GPX-Datei (`.gpx`)
- Query-Param `stage_date` (optional): `YYYY-MM-DD`
- Query-Param `start_hour` (optional): Integer 0–23, default `8`

#### Response 200

```json
{
  "name": "Tag 1: von Valldemossa nach Deià",
  "date": "2026-04-14",
  "waypoints": [
    {
      "id": "G1",
      "name": "Puig des Teix",
      "lat": 39.752,
      "lon": 2.785,
      "elevation_m": 1064,
      "time_window": "08:00-10:00"
    }
  ]
}
```

#### Error Responses

| Status | Body | Szenario |
|--------|------|----------|
| 400 | `{"error":"invalid_gpx","detail":"..."}` | Kein `file`-Field oder GPX nicht parsebar |
| 400 | `{"detail":"<Katalogtext>","code":"gpx_ungueltig"}` | Python: Datei leer, kaputt oder ohne verwertbaren Track (#2961; ohne Pfad/Interna) |
| 409 | `{"detail":"<Katalogtext>","code":"gpx_speicher_voll"}` | Python: GPX-Ablage des Nutzers voll — höchstens 200 Dateien und 200 MB je Nutzer; eine gleichnamige Datei wird ersetzt und zählt nicht doppelt (#2961) |
| 413 | `{"detail":"<Katalogtext>","code":"gpx_zu_gross"}` | Python: Datei größer als 10 MB (#2961) |
| 503 | `{"error":"core_unavailable"}` | Python-Backend nicht erreichbar oder Timeout (>30s) |
| 413 | `payload_too_large` (Fehlerobjekt) | Rumpf größer als 10 MB (Issue #2961); der Core wird nicht erreicht |
| 429 | `rate_limit_exceeded` + `Retry-After` | mehr als 30 Uploads je Stunde und Nutzer (Issue #2961) |

Gespeichert wird die Datei unter `data/users/<user_id>/gpx/<dateiname>`; ein Upload mit
gleichem Namen ersetzt die vorhandene Datei erst, wenn die neue lesbar ist (#2961).

#### Source Files

| Datei | Aenderung |
|-------|-----------|
| `api/routers/gpx.py` | NEU — FastAPI Router mit `parse_gpx()` |
| `api/main.py` | +`app.include_router(gpx.router)` |
| `internal/handler/proxy.go` | +`GpxProxyHandler` — Multipart+Query-Param Forwarding, 30s Timeout |
| `internal/router/router.go` | `r.Post("/api/gpx/parse", handler.GpxProxyHandler(...))` |

---

---

## 10) Orts-Vergleich-Presets & Briefing-Abos (ersetzt Subscriptions CRUD)

> Die alte `CompareSubscription`-Abstraktion und alle `/api/subscriptions`-Routen
> wurden entfernt und liefern absichtlich 404
> (`internal/router/legacy_subscription_routes_removed_test.go`). Ebenso entfernt:
> die Legacy-Scheduler-Routen `/api/scheduler/morning-subscriptions|evening-subscriptions|subscriptions-status`.
> Historische Details: Git-Historie dieses Dokuments.

Heute existieren zwei getrennte Domänenobjekte:

| Domäne | Pfad-Prefix | Handler | Persistenz |
|---|---|---|---|
| **Compare-Presets** (Orts-Vergleich) | `/api/compare/presets` (CRUD, `PATCH …/{id}/state`, `POST …/{id}/send`), Alarm-Vorschau: `POST /api/briefings/{id}/alert-preview?kind=vergleich` | `internal/handler/compare_preset.go` | `data/users/{userID}/briefings/` (kind=vergleich) |
| **Briefing-Subscriptions** (Trip-Briefing-Abos, ADR-0023) | `/api/briefings` | `internal/handler/briefing_subscription.go` | `data/users/{userID}/briefings/` |

Feld-Definitionen und Validierungsregeln: massgeblich sind die Go-Structs in
`internal/model/` und die Handler-Validierung — hier nicht dupliziert.

### 10.1) Handversand `POST /api/briefings/{id}/send` (Issue #2280, ADR-0023)

EIN kind-neutraler Endpoint löst den Handversand eines Briefings aus — Trip und
Ortsvergleich mit **einem** Fehlervokabular, **einer** Antwortform und **einem**
Sende-Lock. „Erfolg heißt Zustellung": `200` nur, wenn mindestens ein Kanal
tatsächlich zugestellt hat.

| Query | Pflicht | Werte |
|---|---|---|
| `kind` | ja | `route` (Trip) \| `vergleich` (Ortsvergleich); fehlt/ungültig → 400 `kind_required` |
| `report_type` | nein, nur `route` | `morning` (Default) \| `evening`; bei `vergleich` ignoriert |
| `channel` | nein (#3440) | `email` \| `telegram` \| `sms` \| `premium_sms`; fehlt er, werden alle eingerichteten Kanäle bedient (bisheriges Verhalten). Sonst geht der Versand nur an diesen einen Kanal. Unbekannter Wert ⇒ 400 `invalid_channel` (Go und Python, ohne Weiterreichen). |

**Kanalwahl (#3440).** `channel` wählt nur den Kanal, nie einen Empfänger: Ziel bleibt die
Konfiguration des angemeldeten Nutzers (`user_id` aus dem Auth-Kontext, ein Client-Wert wird
verworfen). Der Einzelkanal überschreibt den Abo-Schalter des Kanals (ein im Abo ausgeschalteter,
aber verbundener Kanal wird trotzdem bedient); das Tarif-Gate für SMS und Premium-SMS bleibt
wirksam (sonst `channels_unreachable`). Das E-Mail-Gate (kein Empfänger konfiguriert ⇒
`smtp_not_configured`) gilt nur, wenn `channel` fehlt oder `email` ist; ein Telegram-Test geht
also auch ohne Mail-Konfiguration. Jeder Klick bucht das Kontingent `manueller_abruf` einmal, auch
bei Einzelkanal. Der Sperrschutz (`already_in_progress`) gilt je Abo, nicht je Kanal.

**Erfolg (200):** `{"status": "ok", "kind": "route"|"vergleich", "id": "<id>", "sent": true}`,
bei `route` zusätzlich `report_type`, bei `vergleich` optional `fehlende_orte: [<ort_id>, …]`
(gelöschte Orte, Versand lief mit den übrigen). `winner`/`empfaenger_count` entfallen.
**Neu (#3440):** beide Arten liefern `sent_channels: [<kanal>, …]` mit den Kanälen, die tatsächlich
zugestellt haben (Trip und Vergleich; Leerliste, wenn keiner). Das Menü im Hub wertet das für die
Rückmeldung „Alle eingerichteten Kanäle“ aus (✓ je Kanal in `sent_channels`).
**Neu (2026-11-30, #3260 Scheibe A):** Scheitert bei `vergleich` nur die E-Mail, während mindestens ein anderer Kanal zugestellt hat, steht `email` in `failed_channels: ["email", …]` und **nicht** in `sent_channels`; der Versand bleibt `200` mit `sent: true`. Das Feld fehlt, wenn kein Kanal gescheitert ist. Der Mail-Ausfall wird zusätzlich in der Diagnose-Spur `briefing_health` (Art `vergleich`) vermerkt. Scheitern alle Kanäle, bleibt es bei der bisherigen Fehlerantwort (Tabelle unten); ein Nachhol-Vermerk entsteht dann wie bisher. Kanal-genaues Nachholen der Mail ist live: beim Trip seit #3260 S2b1, beim Vergleich seit S2b2. Scheitert der Zeitplan-Versand nur an der Mail, wird sie später allein nachgeschickt (mit „Nachgeliefert“-Hinweis). Der Handversand schreibt nie einen solchen Vermerk.

**Fehler (Form A):** `{"detail": "<Text>", "code": "<maschinenlesbar>"}` mit 4xx/5xx.
`detail` wird im Frontend unverändert angezeigt. Die Go-seitigen Fehler liefern seit #2677 das Fehlerobjekt (Abschnitt 0) mit `detail` = `message` in Nutzersprache (`fach.fehler.validation_error_kennung`, `proxy_error_versand`, `upstream_unreachable_versand`); Python-Antworten gehen unverändert durch.

| Status | `code` | Bedeutung |
|---|---|---|
| 400 | `kind_required` / `validation_error` | `kind` fehlt/ungültig bzw. ungültige ID |
| 400 | `invalid_channel` | `channel` ist keiner der vier Kanalnamen (#3440); Go prüft zuerst, Python prüft erneut |
| 404 | `not_found` | ID gehört nicht dem angemeldeten Nutzer oder existiert nicht |
| 409 | `already_in_progress` | Versand für denselben Lock-Schlüssel läuft bereits (je Abo, unabhängig vom Kanal) |
| 422 | `no_channels` | kein Kanal wirksam eingestellt |
| 422 | `channels_unreachable` | alle eingestellten Kanäle sind gescheitert, bzw. der gewählte Einzelkanal ist gesperrt (z. B. Tarif ohne SMS) |
| 422 | `email_unverified` | `channel=email` bei nicht bestätigter Profil-Adresse (ADR-0092); es wird nichts gesendet, auch nicht über das Kontingent (#3440) |
| 422 | `no_weather` | für keinen Ort/keine Etappe liegen Wetterdaten vor |
| 500 | `send_failed` | unerwarteter Fehler im Versand (Ausnahme, Traceback im Python-Log) — das Frontend zeigt die generische Serverfehler-Meldung |
| 500 | `proxy_error` | Go-API kann die Anfrage an den Python-Core nicht bauen |
| 502 | `upstream_unreachable` | Go-API erreicht den Python-Core nicht (oder Zeitlimit 300 s überschritten) — Versandausgang unklar |

Die Fehler mit `kind_required`, `validation_error`, `invalid_channel` und `upstream_unreachable` (sowie 500
`proxy_error`) entstehen in der Go-API, alle übrigen im Python-Core (`src/services/send_outcomes.py`);
beide in derselben Form A. Gilt auch für die Alt-Routen (gleiche Proxy-Funktion `forwardSend`).
Die Vorschau-/CRUD-Routen unter `/api/briefings` antworten mit dem Fehlerobjekt (Abschnitt 0); `error` = `code` bleibt.

Lock-Schlüssel unverändert: Trip `(user_id, trip_id, report_type)`, Ortsvergleich
`("compare", user_id, preset_id)`. Die Alt-Routen `POST /api/trips/{id}/send` und
`POST /api/compare/presets/{id}/send` bleiben als **Delegate** erhalten; das Frontend
nutzt ausschließlich den neuen Endpoint (`frontend/src/lib/utils/sendOutcome.ts`,
`briefingSendUrl`). Spec: `docs/specs/modules/feat_2280_handversand_endpoint.md`.

---

## 10.5) Trip Model and Activity Types (Issue #674)

Trip-Daten werden als JSON unter `data/users/{userID}/briefings/{trip_id}.json` gespeichert (seit ADR-0023 / #1250 S7a; `trips/` ist toter Bestand, Issue #1708). Das Kernmodell definiert Etappen, Wegpunkte und Konfiguration.

**`display_config.ampel`** (#2792 S1a): Profil-Ampel des Trips, Pass-through unter `display_config`; Struktur, Validierung und `ampel_ungueltig` in §11 „Profil-Ampel“.

### Trip DTO

```go
type Trip struct {
    ID                      string                 `json:"id"`
    Name                    string                 `json:"name"`
    Stages                  []Stage                `json:"stages"`
    AvalancheRegions        []string               `json:"avalanche_regions,omitempty"`
    Aggregation             map[string]interface{} `json:"aggregation,omitempty"`
    WeatherConfig           map[string]interface{} `json:"weather_config,omitempty"`
    DisplayConfig           map[string]interface{} `json:"display_config,omitempty"`
    ReportConfig            map[string]interface{} `json:"report_config,omitempty"`
    AlertRules              []AlertRule            `json:"alert_rules"`
    AlertCooldownMinutes    *int                   `json:"alert_cooldown_minutes,omitempty"`
    AlertQuietFrom          *string                `json:"alert_quiet_from,omitempty"`
    AlertQuietTo            *string                `json:"alert_quiet_to,omitempty"`
    Shortcode               string                 `json:"shortcode,omitempty"`
    Activity                string                 `json:"activity,omitempty"` // Altfeld, seit #3196 nur Ableitungsquelle für tempo
    Tempo                   *Tempo                 `json:"tempo,omitempty"`    // Issue #3196: {fortbewegung, grundtempo_kmh}
    Region                  string                 `json:"region,omitempty"`
    PausedAt                *time.Time             `json:"paused_at,omitempty"`
    ArchivedAt              *time.Time             `json:"archived_at,omitempty"`
    OfficialAlertsEnabled   *bool                  `json:"official_alerts_enabled,omitempty"` // Issue #1087, Pointer-Muster analog ComparePreset (#1040): nil = Default true; false = kein Fetch amtlicher Warnungen für diesen Trip
    RadarAlertEnabled       *bool                  `json:"radar_alert_enabled,omitempty"`     // Issue #2800: Trip-Radar-Alarm („Regen in der nächsten Stunde auf deiner Etappe"). nil/true = AN (Bestandstrips laufen seit #822 ohne Schalter weiter), false = kein Nowcast-Abruf, kein Versand auf keinem Kanal. ACHTUNG Default-Asymmetrie: am ComparePreset bedeutet nil = AUS (opt-in, #1041)
    OfficialAlertTriggersEnabled *bool             `json:"official_alert_triggers_enabled,omitempty"` // @deprecated (Issue #1258, ersetzt durch official_warnings.enabled) — bleibt in den Daten fuer Rollback-Sicherheit, wird ab #1258 von UI und Pipeline nicht mehr geschrieben/gelesen. Vormals: nil = Default true; false = amtliche Warnungen lösen keinen eigenständigen Sofort-Alert aus (Briefing-Anzeige bleibt unberührt)
    OfficialWarnings        *OfficialWarningsConfig `json:"official_warnings,omitempty"`      // Issue #1258 — s. „official_warnings (Issue #1258)" unten
    AlertChannels            *AlertChannelsConfig   `json:"alert_channels,omitempty"`          // Issue #1258 Scheibe S3 — s. „alert_channels (Issue #1258)" unten
    Corridors               []Corridor             `json:"corridors"`                         // Issue #1231 Slice 1, additiv neben AlertRules — s. Section 24
    // Issue #1250 Scheibe 4 — flache Slot-/Kanal-Felder + EndDate, ABGELEITET aus
    // ReportConfig/Stages bei jedem Load (store.normalizeTrip). NICHT autoritativ:
    // ReportConfig bleibt die einzige Wahrheit fuer den Versand. nil = nicht ableitbar.
    // MorningEnabled/EveningEnabled folgen seit #2422 S3 derselben Regel wie Python `slot_aktiv`
    // (Gesamtschalter `enabled` = Master, sonst Einzel-Schalter, fehlend = aktiv; s. TripReportConfig).
    MorningTime             *string                `json:"morning_time,omitempty"`
    EveningTime             *string                `json:"evening_time,omitempty"`
    MorningEnabled          *bool                  `json:"morning_enabled,omitempty"`
    EveningEnabled          *bool                  `json:"evening_enabled,omitempty"`
    SendEmail               *bool                  `json:"send_email,omitempty"`
    SendSms                 *bool                  `json:"send_sms,omitempty"`
    SendTelegram            *bool                  `json:"send_telegram,omitempty"`
    SendPremiumSms          *bool                  `json:"send_premium_sms,omitempty"`        // Issue #1717 S3 — vierter Kanal (Premium-SMS)
    EndDate                 *string                `json:"end_date,omitempty"`                // max(stage.date), ISO
    Kind                    string                 `json:"kind,omitempty"`                    // ADR-0023-Diskriminator ("route"); nur Migration schreibt ihn
}

// OfficialWarningsConfig — Issue #1258, geteilt zwischen Trip und ComparePreset
type OfficialWarningsConfig struct {
    Enabled bool     `json:"enabled"`
    Sources []string `json:"sources,omitempty"`
}

// AlertChannelsConfig — Issue #1258 Scheibe S3, additives Trip-Kanal-Set fuer
// die Alert-Zustellung. Seit Issue #1701 (S2b, D3) VIER Felder, alle *bool
// mit Feld-Level-Merge (die fruehere All-or-nothing-Praemisse ist abgeloest —
// ein PUT ohne ein Feld laesst dessen Bestandswert unangetastet).
type AlertChannelsConfig struct {
    Email      *bool `json:"email,omitempty"`
    Telegram   *bool `json:"telegram,omitempty"`
    Sms        *bool `json:"sms,omitempty"`
    PremiumSms *bool `json:"premium_sms,omitempty"` // Issue #1701 S2b
}

// AlertChannelThresholdsConfig — Issue #1461 S3b-2a, additives Geschwister-
// feld zu AlertChannelsConfig (NICHT darin). Je Kanal die Dringlichkeits-
// Schwelle als String-Pointer, damit "Kanal fehlt im Body" (Feld-Level-Merge
// bewahrt den Bestandswert) von "Kanal explizit gesetzt" unterscheidbar bleibt.
// PremiumSms (Issue #1701 S2b, D6) ist das vierte Geschwisterfeld.
type AlertChannelThresholdsConfig struct {
    Email      *string `json:"email,omitempty"`    // "LOW"|"MODERATE"|"HIGH"
    Telegram   *string `json:"telegram,omitempty"`
    Sms        *string `json:"sms,omitempty"`
    PremiumSms *string `json:"premium_sms,omitempty"`
}
```

### alert_channels (Issue #1258, seit #1701 S2b vier Kanäle; seit #2293 S2 Trip UND Ortsvergleich)

Kanal-Set für den Alert-Versand (Abweichungs-Alerts und amtliche Sofort-Alerts), Pointer-Feld analog `official_warnings`. Identischer Go-Typ (`AlertChannelsConfig`) auf **Trip UND ComparePreset** — seit Issue #2293 (S2) trägt auch der Ortsvergleich ein eigenes `alert_channels`-Sub-Objekt statt flacher Top-Level-Felder:

```json
{"alert_channels": {"email": true, "telegram": false, "sms": false, "premium_sms": true}}
```

| Feld | Typ | Semantik |
|------|-----|----------|
| `alert_channels` | Objekt \| `null`/nicht gesetzt | **`null`/fehlend (Legacy-Verhalten):** beim **Trip** erben die Alert-Kanäle die aktiven Briefing-Kanäle aus `report_config` (`send_email`/`send_telegram`/`send_sms`/`send_premium_sms`) — kein Verhaltenswechsel für Bestand. Beim **ComparePreset** wird `alert_channels` seit #2293 (S2) bei jedem Laden deterministisch materialisiert (`store.NormalizeComparePreset`/`normalizeLoadedComparePreset`): `email=true`, `telegram`/`sms`/`premium_sms` aus den flachen Top-Level-Feldern `send_telegram`/`send_sms`/`send_premium_sms` abgeleitet — reine In-Memory-Auflösung, kein Write-Back durch ein GET. **Gesetzt:** ersetzt beim Alert-Versand den geerbten/materialisierten Anteil, seit #1701 (D3) mit **Feld-Level-Merge**: ein PUT, das ein Feld nicht mitschickt (z. B. ein älterer Frontend-Build ohne `premium_sms`), lässt dessen Bestandswert unverändert statt ihn auf `false` zurückzusetzen |
| `alert_channels.email`/`.telegram`/`.sms`/`.premium_sms` | bool | einzelne Kanal-Flags; `premium_sms` gated zusätzlich über `premium_sms_allowed()` (Tier-Gate, NICHT `sms_allowed()`); steuert beim ComparePreset ausschließlich den Alarm-Versand — die Briefing-Kanäle laufen weiterhin über `send_telegram`/`send_sms`/`send_premium_sms` |

Präzedenz unverändert: per-Regel-`channels`-Overrides (Issue #638, s. „Versand-Logik (Kanal pro Alert)" oben) gewinnen weiterhin über den geerbten/gesetzten bzw. materialisierten Anteil; das SMS-/Premium-SMS-Tier-Gate bleibt in jedem Fall aktiv. Quelle: `internal/model/trip.go` / `internal/model/compare_preset.go` (`AlertChannelsConfig`), Spec `docs/specs/_archive/modules/issue_1258_alarme_tab_official_warnings.md` Abschnitt 9, Spec `docs/specs/modules/feat_1701_alarm_premium_sms.md` (vierter Kanal, D3), Spec `docs/specs/modules/feat_2293_s2_compare_alarm_kanaele.md` (ComparePreset-Materialisierung).

### alert_channel_thresholds (Issue #1461 S3b-2a Trip · S3b-2b Ortsvergleich · #1701 S2b vierter Kanal)

Additives Geschwisterfeld zu `alert_channels`/`send_telegram`+`send_sms`+`send_premium_sms`: je Alarm-Kanal die Dringlichkeitsstufe, ab der eine ausgelöste Alarm-Meldung diesen Kanal erreichen darf. Identischer Vertrag auf `Trip` **und** `ComparePreset` — derselbe Go-Typ (`AlertChannelThresholdsConfig`), kein zweiter. Beim `ComparePreset` ist `alert_channels` seit #2293 (S2) vom Alarm-Versand her die maßgebliche Menge, `send_telegram`/`send_sms`/`send_premium_sms` steuern dort ausschließlich das Briefing — beide Felder bleiben nur beim `Trip` legacy-verkoppelt (Erb-Fallback bei `alert_channels == nil`, s. „alert_channels" oben).

```json
{"alert_channel_thresholds": {"email": "LOW", "telegram": "HIGH", "sms": "MODERATE", "premium_sms": "HIGH"}}
```

| Feld | Typ | Semantik |
|------|-----|----------|
| `alert_channel_thresholds` | Objekt \| `null`/nicht gesetzt | **`null`/fehlend:** kein Kanal hat eine Schwelle gesetzt — Vorbelegung je Kanal: `email`/`telegram` `"LOW"`, `sms` `"MODERATE"`, `premium_sms` `"HIGH"` (ADR-0131, #2801; Laufzeit-Vorgabewert in Python `default_threshold()` und Frontend `DEFAULT_CHANNEL_THRESHOLDS`, nicht persistiert, Go setzt keinen Default). Gilt genauso für einen einzelnen fehlenden oder leeren Kanal-Key. **Gesetzt:** je Kanal maßgeblich für den Versand-Filter |
| `alert_channel_thresholds.email`/`.telegram`/`.sms`/`.premium_sms` | `"LOW"`\|`"MODERATE"`\|`"HIGH"` \| fehlend | fehlender Kanal-Key im PUT-Body → **Feld-Level-Merge** bewahrt den Bestandswert (AC-7 Trip / AC-10 Compare); ein GANZ fehlendes `alert_channel_thresholds` im Body bewahrt das ganze Unterobjekt (Top-Level-`nil`-Erbe, AC-6 Trip / AC-9 Compare) |

Wirkung: eine ausgelöste Meldung erreicht einen eingeschalteten Kanal nur, wenn ihre Dringlichkeit (`services.alert_urgency`, `LOW`/`MODERATE`/`HIGH`) die dort eingestellte Schwelle erreicht oder übertrifft (`services.alert_channel_threshold.split_by_threshold()`). Das an das Alarm-Protokoll übergebene Kanal-Set bleibt dabei das **rohe**, unveränderte Opt-in — nur der tatsächliche Versand wird gefiltert (ADR-0046). Vollständig unterdrückte Meldungen erscheinen im nächsten Briefing im Block „ZURÜCKGEHALTEN — so hast du es eingestellt" mit dem Grund „unter deiner Schwelle" (`below_channel_threshold`, S3b-1-Sichtbarkeit). Die frühere Formulierung „als nicht zugestellt" steht seit #1750 nicht mehr in der Mail — sie behauptete für die planmäßigen Sperrgründe einen Fehler.

**Ortsvergleich (S3b-2b), zwei Besonderheiten:**
- Der Compare-Regenradar-Alarm (`compare_radar_alert.py`) war bis S3b-2b hart auf `{"email"}` verdrahtet — die Kanal-Schwelle greift dort seither über denselben Resolver (`effective_compare_channels()`) wie bei den beiden anderen Compare-Alarmwegen (Verhaltensänderung: Regenradar-Alarme erreichen jetzt auch Telegram/SMS).
- Der Compare-SMS-/Telegram-**Bericht** (`comparison.py`, kein Alarm-Versand) zeigt amtliche Warnungen seit S3b-2b ab der Startschwelle „gering" statt der vormals festen `MIN_SMS_LEVEL` (orange) — unabhängig von einer je Kanal gesetzten Alarm-Schwelle desselben Ortsvergleichs (zwei getrennte Wirkungsorte, s. `docs/reference/sms_format.md`).

Quelle: `internal/model/trip.go` / `internal/model/compare_preset.go` (`AlertChannelThresholdsConfig`), ADR-0046, Spec `docs/specs/modules/feat_1461_s3b2a_kanal_schwelle.md` (Trip), `docs/specs/modules/feat_1461_s3b2b_compare_kanal_schwelle.md` (Ortsvergleich).

### alert_metric_channels (Issue #1895 S1 · S2 · S3a · S3b1 · Epic #1230)

> **VERALTET, OHNE WIRKUNG (seit 2026-11-13, Issue #2795 S3b Teil 1, Teilschritt 1a).** „Kanäle je Wettergröße" wirkt nicht mehr: Alarmziele ergeben sich ausschließlich aus `alert_channels` + `alert_channel_thresholds` (Dringlichkeit je Kanal, ADR-0046). Auch alte `alert_rules[].channels` wirken nicht mehr. Go hält das Feld lesetolerant (Roundtrip, kein Fehler bei Altdaten); Python ignoriert es. Bis zum Neubau der Oberfläche (Teilschritt 1b) schreibt die alte Oberfläche das Feld noch, ohne Wirkung. Bestandsdaten bereinigt `scripts/migrate_2795_alert_metric_channels.py` (Read-Modify-Write, Sicherung vorher, idempotent, Protokoll nur auf der Konsole). Die folgenden Abschnitte beschreiben den historischen Stand S1–S3b1.

Dritte Kanal-Schicht neben `alert_channels`/`send_*` („je Abo") und `alert_channel_thresholds` („je Kanal", ADR-0046): **je Metrik** die Kanal-Zuordnung. Identischer Vertrag auf `Trip` **und** `ComparePreset` (Go jeweils `map[string]interface{}`, Python `Optional[dict]`), Parität ab S1.

```json
{"alert_metric_channels": {"rain": {"telegram": true, "email": false}, "wind": {"email": true}}}
```

| Feld | Typ | Semantik |
|------|-----|----------|
| `alert_metric_channels` | Objekt \| `null`/nicht gesetzt | **`null`/fehlend:** keine metrik-genaue Abweichung — jede Metrik erbt den Abo-weiten Kanal-Satz. Dank `omitempty` liefert die API den Schlüssel für solche Trips/Vergleiche gar nicht erst aus (Bestandsdaten bleiben byte-gleich). **Gesetzt:** Objekt, Schlüssel = Metrikname |
| `alert_metric_channels.<metrik>` | beliebige Kanal-Repräsentation | in S1 **bewusst unvalidiert** (weder Metrik-Schlüssel noch Kanalwerte, ADR-0077 Punkt 3). Ein im PUT-Body fehlender Metrik-Schlüssel behält seinen Bestandswert → **Feld-Level-Merge** je Metrik (`mergeConfigMap` im Trip-PUT, generischer `mergeBriefingPatch` im Vergleich-PUT); ein GANZ fehlendes `alert_metric_channels` im Body bewahrt das ganze Objekt (Top-Level-Erbe) |

**Wirkung in S1: keine.** Die Scheibe ist reine Verrohrung (Feld, Persistenz, Roundtrip) — es gibt noch keinen Leser im Alarm-Pfad und keine Bedienfläche. Der Leser folgt in S2, die Editor-Spalte erst danach (Reihenfolge-Zwang aus ADR-0043, festgeschrieben in ADR-0077 Punkt 5). `alert_rules[].channels` bleibt in S1 unverändert die wirksame per-Regel-Präzedenz.

**Semantik ab S2 (Issue #1895 · Leser + Migration).** Das Feld wirkt jetzt:

- **Schlüssel = Katalog-`metric_id`.** Der Alarm-Pfad übersetzt den rohen Summary-Key der auslösenden Änderung (z. B. `gust_max_kmh`) über die eine Rückwärts-Primitive `metric_catalog.metric_and_aggregation_for_field` in die `metric_id` (`gust`) — mit Wählbarkeits-Tie-Break: `temp_min_c` ⇒ `temperature`, **nie** `temperature_cold`. Ein unbekannter oder mehrdeutiger Key wirft nicht, sondern gilt als „kein Eintrag" (fail-soft, die Metrik erbt).
- **Wirkung je Alarm = Vereinigung über die ausgelösten Metriken.** Pro Metrik gilt der eigene Eintrag; hat eine Metrik keinen (oder einen leer aufgelösten) Eintrag, gilt für sie der Kanalsatz ohne diese Schicht (Abo-weiter Satz bzw. Regel-Union). Die Vereinigung kann nie unter diesen Satz fallen, wenn irgendeine ausgelöste Metrik eintragslos ist — ADR-0046: die Kanal-Ebene regelt den WEG, nicht das OB.
- **Nur metrik-behaftete Alarme.** Regen-/Nowcast-Alarme und amtliche Warnungen sind strukturell metrikfrei und verwenden unverändert den Abo-weiten Satz.
- **Je Ort beim Ortsvergleich.** Die Auflösung geschieht in der Ortsschleife: zwei Orte desselben Alarmlaufs können unterschiedliche Kanalsätze bekommen, wenn sie über verschiedene Metriken auslösen.
- **Migration beim Laden (Python).** `alert_rules[].channels` wird in dieses Feld **kopiert** (`alert_rules` bleibt unverändert bestehen): nur aktivierte Regeln mit nicht-leerer Kanalliste, eins-zu-viele ausgerollt (`snow_line` ⇒ `snowfall_limit` **und** `freezing_level`), Kollisionen auf derselben `metric_id` unioniert, bereits vorhandene Einträge gewinnen (Read-Modify-Write mit Merge). Eine leere Regel-Kanalliste erzeugt **keinen** Schlüssel (ein `{}` läse sich als Override ins Leere). **Folge für Bestandsnutzer (bewusst, PO-freigegeben):** ein Alarm, der nur Metrik X auslöst, erreicht danach nur noch die Kanäle der X-Regel statt der regelübergreifenden Union.

**Ergänzung S3a (Issue #1895 · Rückfall, Schlüssel-Quelle, `null`):**

- **Gültige Schlüssel:** `GET /api/alert-metric-channel-keys` (`keys` je Alarm-Zeile, `accepted` als Gesamtmenge) ist die einzige Quelle; Go validiert die Schlüssel beim Schreiben nicht (fail-soft: unbekannter Schlüssel ⇒ erbt).
- **Rückfall nach den Tarif-Sperren:** ist der Metrik-Arm nach den Tier-Gates leer (z. B. `{sms}` ohne SMS-Tarif), gilt der Kanalsatz ohne diese Schicht, ebenfalls nach den Tier-Gates — der Alarm geht nicht ins Leere.
- **`null` je Metrik:** `{"gust": null}` wird als `null` persistiert und bedeutet: die Metrik erbt (wie kein Eintrag).
- **Top-Level-`null`:** `"alert_metric_channels": null` im PUT-Body ist auf Trip **und** Ortsvergleich ein No-Op — die gespeicherte Map bleibt unverändert (`mergeBriefingPatch` überspringt `null` nur für dieses Feld; andere Felder überschreibt `null` wie bisher).

**Ergänzung S3b1 (Issue #1895 · Oberfläche, Frontend-only, 2026-11-04):** Der geteilte Block „Kanäle je Wettergröße" (`frontend/src/lib/components/alerts-tab/AlertMetricChannelsBlock.svelte`) sendet das Feld jetzt aus dem Alarme-Reiter auf allen vier Flächen (Trip-Hub, `/trips/new`, Ortsvergleich-Editor, `/compare/new`); es gibt keine API-Änderung.

**Stand 2026-11-13 (#2795 S3b Teilschritt 1b, Frontend-only):** Der Block „Kanäle je Wettergröße" ist aus der Oberfläche entfallen (Reiter Zustellung neu gebaut); das Frontend schreibt `alert_metric_channels` nicht mehr. Der Vertrag bleibt unverändert, Bestandswerte bleiben erhalten (Merge). Der neue Reiter schreibt `alert_channel_thresholds` (Dringlichkeit je Kanal), `alert_quiet_from`/`alert_quiet_to`, `alert_cooldown_minutes` (Mindestabstand) und die Kanal-Schalter über EINEN Speicherer (Owner `versand`/`alarme`), alles über die bestehenden Felder ohne Vertragsänderung.

- **Pro aktiver Alarm-Wettergröße** (historisch, Schlüssel aus `GET /api/alert-metric-channel-keys`): „wie Abo-Kanäle" oder eigene Auswahl aus E-Mail/Telegram/SMS/Premium-SMS.
- **Payload = Diff:** gesendet wird nur der geänderte Eintrag (Per-Metrik-Merge, siehe oben), immer mit allen vier Flags (`email`, `telegram`, `sms`, `premium_sms`). Zurück auf „wie Abo-Kanäle" sendet `{"<schluessel>": null}` (Per-Metrik-`null`, nicht Top-Level-`null`); ist der Schlüssel-Abruf nicht verfügbar, schreibt der Block nichts.
- **Hinweis im Block:** Radar-/Regen-Alarme und amtliche Warnungen gehen weiterhin immer über die Abo-Kanäle.

Quelle: `internal/model/trip.go` / `internal/model/compare_preset.go` (`AlertMetricChannels`), ADR-0077 (schreibt ADR-0046 fort), Spec `docs/specs/modules/alert_metric_channels.md`.

### official_warnings (Issue #1258)

Löst `official_alert_triggers_enabled` (#1088) funktional ab: `official_warnings.enabled`
steuert, ob amtliche Warnungen für diesen Trip/ComparePreset einen Sofort-Alarm auslösen
(Briefing-Anzeige selbst bleibt unberührt, s. `official_alerts_enabled` #1087). Gilt identisch
für Trip UND ComparePreset (Go `*OfficialWarningsConfig`, Python `Optional[dict]`).

```json
{"official_warnings": {"enabled": true, "sources": ["vigilance"]}}
```

| Feld | Typ | Semantik |
|------|-----|----------|
| `enabled` | bool | `true` = amtliche Warnungen lösen einen Sofort-Alarm aus; `false` = kein Sofort-Alarm |
| `sources` | string[] \| omitted | Quellen-Filter (Namen aus `src/services/official_alerts/__init__.py`-Registry). Unset/leer = alle registrierten Quellen fließen ein (unverändertes Verhalten). Gesetzt = nur die genannten Quellen fließen in die Alarmentscheidung ein, andere werden ignoriert |

**Fehlend/`nil`:** unmigrierter Bestand — Pipeline (`trip_alert.py`, `compare_official_alert.py`)
fällt fail-soft auf das Legacy-Feld `official_alert_triggers_enabled` zurück (`nil`/`true` →
Alarm aktiv, `false` → kein Alarm). Ein `{}`-Wert (Key vorhanden, `enabled` fehlt) wird wie
`nil` behandelt (Legacy-Fallback), nicht wie `enabled=false` — Go und Python sind hierin
identisch (Fix-Loop F003, s. Changelog #1258). **Fix Issue #2422 S4:** Der Vorab-Filter in
`trip_alert.py:895-911` (Sammellauf-Einstieg) prüft jetzt parallel **beide** Felder mit
Vorranglogik: Ist `official_warnings.enabled` gesetzt (nicht `nil`/`{}`), bestimmt es allein die
Auslöseentscheidung; fehlt es, nimmt der Filter wie bisher das Legacy-Feld `official_alert_triggers_enabled`
als Fallback. Damit ist die Sammelauf-Prüfung identisch mit der öffentlichen Auslösefunktion
`check_official_alert_triggers()` — beide verwenden dieselbe Drei-Zustands-Vorranglogik.

**Neuanlage-Default:** `enabled: false` — bewusster Verhaltenswechsel gegenüber Bestand (der per
Migration den alten Ist-Zustand behält, s.u.).

**Migration (`internal/store/migrate_1258.go`, `scripts/migrate_1258_official_warnings.py`):**
idempotente Batch-Migration nach Vorbild `migrate_1257.go` — pro Trip/ComparePreset unter
`data/users/*/`: `official_warnings.enabled := (official_alert_triggers_enabled != false)`
(nil/true → true, false → false), damit ändert sich das gesendete Alarmverhalten für Bestand
NICHT. Zweiter Lauf ändert an bereits migrierten Objekten nichts (Idempotenz-Check über
`officialWarningsRawHasEnabledKey()`/`"enabled" in ow`).

**PUT-RMW (Read-Modify-Write, `internal/handler/trip.go`, `internal/handler/compare_preset.go`):**
Feld im Body ganz weglassen → Bestand bleibt unverändert (Objekt-Ebene). Wird `official_warnings`
mitgeschickt, aber `sources` darin weggelassen (Key fehlt im JSON) → bestehende `sources[]`
bleiben erhalten (Feld-Level-Preserve, Fix-Loop F002); ein explizites `"sources": []` löscht die
Liste bewusst. `enabled` ist innerhalb eines mitgeschickten `official_warnings`-Objekts immer
Pflicht-Wert der Anfrage (kein separates Preserve für `enabled` selbst).

**Unbekannte Top-Level-Felder (Issue #3092, ADR-0101):** `SaveTrip` (`internal/store/trip.go`) und `SaveComparePreset` (`internal/store/compare_preset.go`) schreiben per Roh-Merge (`internal/store/raw_merge.go`): Felder, die das Go-Modell nicht kennt, bleiben aus der vorhandenen Datei erhalten, unabhängig vom Schreibweg (PUT, PATCH, Migration). Bekannte Schlüssel kommen immer aus dem Modell, geleerte `omitempty`-Felder verschwinden also weiterhin. Fehlt die Altdatei oder ist sie kein JSON-Objekt, wird nur der Modellstand geschrieben.

**Drei Zustände optionaler Felder (Issue #2211, `internal/handler/optional_field.go`,
`internal/handler/trip.go`):** `PUT /api/trips/{id}` (und `PUT /api/briefings/{id}?kind=route`,
das dorthin delegiert) unterscheidet bei acht optionalen Feldern: **Key fehlt** → Bestand bleibt
(#99-Kontrakt) · **Key mit `null`** → Feld wird geleert (Systemstandard greift) · **Wert** → gesetzt.
Felder: `alert_cooldown_minutes`, `alert_quiet_from`, `alert_quiet_to`, `official_alerts_enabled`,
`radar_alert_enabled` (#2800), `official_alert_triggers_enabled`, `region`, `activity`. Listen, Maps, Structs und `name` behalten
bei `null` den Bestand. Ein halbes Ruhezeit-Paar (nur `alert_quiet_from` oder nur `alert_quiet_to`)
wird gespeichert, aber als „keine Ruhezeit" gelesen. Ortsvergleich-Frontend
(`alarmeVergleichSpeicherung.ts`) sendet `null` für Alarm-Pause/Ruhezeit nur, wenn der Bestand einen
Wert hatte und der Editor-Zustand leer ist; sonst lässt es den Key weg. Spec:
`docs/specs/bugfix/optional_felder_null_leert.md` (vgl. `docs/specs/bugfix/update_trip_handler_merge.md`).

**Mindestwert der Ruhezeit (Issue #3720, `internal/handler/alert_cooldown.go`):** Gilt für `alert_cooldown_minutes`
auf Trip **und** ComparePreset (Anlegen und Ändern, auch über den Briefings-Pfad). Ein neuer Wert `< 15` ⇒
`400` mit Fehlercode `alert_cooldown_zu_klein` (Meldung DE/EN im Fehlerkatalog), nichts wird gespeichert.
Erlaubt bleiben: Werte `>= 15`, `null` bzw. fehlend (= Standard 120 Minuten, Trip: `throttle_hours*60`), und ein
unveränderter Bestandswert unter 15 (z. B. 10 aus dem Altbestand), damit Speichern anderer Felder nie scheitert.
Der Wert `0` ist nur noch Altbestand („keine Drossel“, #181) und über die API nicht mehr neu setzbar.
Anzeige in der Radar-Mail und Drossel lesen dieselbe Auflösung (`effective_cooldown_minutes` in
`src/services/radar_alert_service.py`). Spec: `docs/specs/modules/fix_3720_ruhezeit_mindestwert.md`.

**Isolation:** wie jedes trip-/presetgebundene Feld strikt über `user_id` — kein Cross-User-Leck
(s. `CLAUDE.md` Mandantenfähigkeits-Pflicht).

**Invariante — nie `null` (Issue #205, gehärtet Issue #1244):** `Stages`, jedes
`Stage.Waypoints`, `AlertRules` und `Corridors` sind immer als `[]` serialisiert, niemals als
`null` — sowohl in der Datei auf Platte als auch in jeder HTTP-Response. Durchgesetzt von
`normalizeTrip()` (`internal/store/trip.go`), das sowohl im Schreibpfad (`SaveTrip`, nimmt seit
#1244 einen Pointer statt eines Value-Receivers) als auch im Lesepfad (`LoadTrip`, `LoadTrips`)
läuft. Der Python-Loader (`src/app/loader.py`) heilt zusätzlich `null` beim Lesen fail-soft
(`data.get("x") or []`) für Bestandsdateien, die noch nicht über `SaveTrip` neu geschrieben
wurden. Bestandsdaten: `scripts/migrate_1244_null_lists.py`, s. `operations_playbook.md`.

### Tempo (Issue #3196, ADR-0108 Nr. 2) — ersetzt Activity Types (#674)

Das Trip-Feld `tempo` bestimmt die Gehzeit und damit `arrival_calculated` je Wegpunkt:

```json
"tempo": {"fortbewegung": "fuss" | "rad" | "mtb" | "ski", "grundtempo_kmh": 4}
```

| `fortbewegung` | Vorschlag km/h | R_ref Aufstieg [Hm/h] | R_ref Abstieg [Hm/h] |
|---|---|---|---|
| `"fuss"` | 4 | 300 | 500 |
| `"rad"` | 20 | 600 | 1000 |
| `"mtb"` | 12 | 500 | 1000 |
| `"ski"` | 3 | 300 | 1500 |

**Gehzeit nach DAV (DIN 33466)** je Wegpunkt-Paar: `t_h = km / v`, `t_v = Hm_auf / R_auf + Hm_ab / R_ab`,
`t = max(t_h, t_v) + min(t_h, t_v) / 2`; die Raten folgen dem Grundtempo `R = R_ref · v / v_ref`.
Konstanten: eine Quelle in Go (`internal/model/naismith.go` `FortbewegungRef`), gespiegelt in Python
(`src/core/naismith.py`) und TS (`frontend/src/lib/utils/naismith.ts`), bewacht durch die gemeinsame
Falltabelle `tests/fixtures/naismith_dav_paritaet.json`.

**PUT `/api/trips/{id}`:** `tempo` fehlt → Bestand bleibt; gesetzt → nur dieses Feld wird ersetzt und
`arrival_calculated` neu berechnet. Unbekannte Fortbewegung oder Grundtempo unter 0,5 bzw. über 60 km/h
→ `422` (`invalid_params`), nichts wird geschrieben.

**POST `/api/trips`:** dieselbe Prüfung — ungültiges `tempo` (unbekannte Fortbewegung, Grundtempo unter 0,5
bzw. über 60 km/h) → `422` (`invalid_params`), nichts wird angelegt; fehlendes `tempo` ist erlaubt und wird
aus `activity` abgeleitet. Rechner in Go, Python und TS behandeln ungültige Altwerte wie zu Fuß 4 km/h.

**Altfeld `activity`:** bleibt auf der Platte (Rollback, Mischbetrieb), die Oberfläche schreibt es nicht
mehr. Fehlt `tempo`, leiten Go (`store.normalizeTrip`) und Python (Loader) es beim Lesen ab:
`fahrrad_15/20/25` → `rad` 15/20/25 km/h, alles andere (leer, `wandern`, `trekking`, `hochtour`,
`klettersteig`, `skitour`, `mtb` …) → `fuss` 4 km/h; nie `mtb` oder `ski`. Bestand:
`scripts/migrate_3196_trip_tempo.py`.

**Tempo je Etappe (Issue #3197, ADR-0108):** optionales Etappen-Feld `stages[].grundtempo_kmh` (absolut
km/h, gültig 0,5 bis 60). Es überschreibt nur das Grundtempo dieser Etappe; die Fortbewegung bleibt
trip-weit. Auflösung je Etappe: Go `ResolveStageTempo(trip, stage)`, Python `stage_speeds(trip, stage)`,
TS `stageTempo(stage, tripTempo)`; Falltabelle `tests/fixtures/naismith_dav_paritaet.json` Abschnitt
`etappen_ueberschreibung`. `arrival_calculated` wird beim Speichern je Etappe mit diesem Tempo berechnet.
Geschrieben nur, wenn gesetzt (`omitempty`). `PUT /api/trips/{id}` und `POST /api/trips` mit `stages`:
Wert außerhalb 0,5 bis 60 oder kein Zahlwert → `422` (`invalid_params`), nichts wird
geschrieben. Die Etappenliste wird als Ganzes ersetzt: fehlt das Feld an einer Etappe, ist die
Überschreibung zurückgenommen. Ein ungültiger gespeicherter Wert wird beim Laden ignoriert (Trip-Tempo gilt).
Der Wechsel der Fortbewegung in der Oberfläche entfernt alle Etappenwerte.

### Shortcode (Bug #775)

Das Feld `shortcode` dient als eindeutiger, pro Nutzer stabiler Routing-Identifier für Inbound-E-Mail-Replies.

| Feld | Beschreibung |
|------|-------------|
| `shortcode` | Format: `GZ#XXXX` oder `GZ#XXXX<n>` (z.B. `GZ#HERM`, `GZ#HERM2` bei Kollision). Generiert aus den ersten 4 alphanumerischen Großbuchstaben des Trip-Namens. Wird lazy persistiert beim ersten Versand. Immun gegen RFC-2047-Encoding-Artefakte (Leerzeichen→Underscore). Präfix im E-Mail-Betreff: `[GZ#HERM]` ermöglicht Shortcode-Prioritäts-Lookup; Fallback: toleranter Namensvergleich (Whitespace/Underscore-agnostisch). |

### Stage DTO

```go
type Stage struct {
    ID        string     `json:"id"`
    Name      string     `json:"name"`
    Date      string     `json:"date"`                  // YYYY-MM-DD
    Waypoints []Waypoint `json:"waypoints"`
    StartTime *string    `json:"start_time,omitempty"`  // HH:MM (Issue #675)
    GrundtempoKmh *float64 `json:"grundtempo_kmh,omitempty"` // Issue #3197: eigenes Grundtempo 0,5..60 km/h
    NightWatch *bool `json:"night_watch,omitempty"` // Issue #16: Nacht nach dieser Etappe auf Gewitter überwachen; fehlt = aus, nur true wird geschrieben
}
```

> Distanz/Auf-/Abstieg/Dauer sind KEINE persistierten Stage-Felder — sie werden
> zur Anzeige aus den Waypoints berechnet (Frontend) bzw. via Naismith abgeleitet.
> Ankunftszeiten leben pro Waypoint (`arrival_calculated`), nicht auf der Stage.

### Waypoint DTO

```go
type Waypoint struct {
    ID                     string   `json:"id"`
    Name                   string   `json:"name"`
    Lat                    float64  `json:"lat"`
    Lon                    float64  `json:"lon"`
    ElevationM             int      `json:"elevation_m"`
    TimeWindow             *string  `json:"time_window,omitempty"`
    ArrivalCalculated      *string  `json:"arrival_calculated,omitempty"` // Issue #296 — "HH:MM", Backend-berechnet (Naismith)
    Origin                 string   `json:"origin,omitempty"`             // "manual" | "algorithmic"; leer = "manual" (Issue #303)
    Confirmed              *bool    `json:"confirmed,omitempty"`          // *bool: false bleibt serialisierbar
    ArrivalOverride        *string  `json:"arrival_override,omitempty"`   // User-Override "HH:MM"
    DistanceFromStartKm    *float64 `json:"distance_from_start_km,omitempty"` // Issue #2036 — gemessene GPX-Wegstrecke ab Etappenstart
}
```

**`distance_from_start_km` (Issue #2036):** Optional, `nil`/`None` heißt „nicht gemessen" —
zu unterscheiden von `0.0` (gültiger Startwert). Wird beim GPX-Import aus dem
Original-Trackpunkt (`GPXPoint.distance_from_start_km`) übernommen oder nachträglich per
Track-Auflösung (`src/services/track_resolution.py`) einmalig additiv zurückgeschrieben,
wenn genau ein GPX-Track im Bestand des Nutzers alle Wegpunkte der Etappe innerhalb 10 m
enthält. Speist die Alarm-Ortsangabe (`km A-B` statt `Segment N`,
`renderers/alert/segments.py::format_alert_location`) **und seit #2042 die Naismith-Gehzeiten**:
Die Gehzeit je Abschnitt beruht auf der Differenz der gemessenen Strecken zweier
aufeinanderfolgender Wegpunkte statt auf deren Luftlinie. Der Rückfall auf Luftlinie gilt
**je Abschnitt**, nicht je Etappe — er greift, wenn einer der beiden Wegpunkte keine gemessene
Strecke trägt oder die Differenz negativ wäre. Etappen ohne gemessene Strecke rechnen damit
unverändert wie zuvor. Muss im Go-Modell existieren, da sonst der erste
Editor-Save (`SaveTrip`) den beim Import gesetzten Wert wieder verwirft (Präzedenzfall
`suggestion_reason`).

**Berechnung `arrival_calculated`:**
Das tatsächlich genutzte Tempo ist seit #3197 je Etappe aufgelöst (Trip-Tempo, außer `stages[].grundtempo_kmh` ist gesetzt):
- Frontend: `computeArrivalTimes(stage, startTime, stageTempo(stage, tripTempo(trip)))` → Array von HH:MM-Strings (DAV, Issue #3196/#3197)
- Backend (Go): `ComputeStageArrivals(stage, ResolveStageTempo(trip, stage))` → mutiert Waypoints mit berechneter Zeit (`SaveTrip`)
- Python: `compute_stage_arrivals(stage, stage_speeds(trip, stage))` (Loader-Save, Self-Heal in `trip_segments.py`)

**Segment-Startzeit-Prioritätskette (Issue #1004, SSoT):** `Waypoint.time_window` ist
ausschließlich ein GPX-Import-Artefakt ohne jeden manuellen Schreibpfad im Produkt und hat
in `convert_trip_to_segments()` (`trip_segments.py`) **keine** Autorität mehr — kein Flag,
keine Migration, gilt sofort für alle Trips inkl. Bestand. Die einzige Kette:
`arrival_override` (Issue #303, manuell) > `stage.start_time` (nur für Segment 1 einer Etappe)
> `arrival_calculated` (Naismith-Kaskade, immer frisch ab `stage.start_time`) > Default 08:00
> letzter bekannter Zeitpunkt (Folgesegmente). `time_window` selbst bleibt als
Roundtrip-/Anzeige-Feld am DTO erhalten, wird aber nirgends mehr als Zeitquelle gelesen.
Der zuvor eingeführte Python-interne Flag-Ansatz `Waypoint.time_window_origin` (Issue #995)
wurde als wirkungslos entfernt (nie persistiert, Bestandstrips blieben ausgenommen).

**Beispiel (Fahrrad 20 km/h):**
```json
{
  "id": "w1",
  "name": "Alp Blenio",
  "lat": 46.45,
  "lon": 8.65,
  "elevation_m": 1500,
  "arrival_calculated": "09:00"
}
```
Bei `start_time = "08:00"`, `tempo = {"fortbewegung": "rad", "grundtempo_kmh": 20}` und 20 km flacher kumulierter Distanz
(aus den GPX-Punkten berechnet — KEIN persistiertes Waypoint-Feld im Go-Struct):
20 km ÷ 20 km/h = 1 h → 09:00 ✓

---

### POST /api/trips — Kennungs-Konflikt (Issue #2359)

Trips und Ortsvergleiche teilen einen Kennungsraum (`briefings/<id>.json`, ADR-0023). Ist eine Kennung bereits durch einen Ortsvergleich des Nutzers belegt, wird die Anlage abgelehnt. Die Prüfung läuft **vor** der Trip-Quota (#2482). Upsert der eigenen Art bleibt `201`.

| Status | Body | Scenario |
|--------|------|----------|
| 409 | `{"error":"id_conflict","detail":"Ein Ortsvergleich trägt bereits diese Kennung — bitte anderen Namen wählen."}` | Kennung gehört einem Ortsvergleich desselben Nutzers (auch bei Rennen zwischen Prüfung und Schreiben, Store-Sentinel `ErrKindConflict`) |

### DELETE /api/trips/{id} und DELETE /api/groups/{id} — fremde oder unbekannte ID (Issue #2815, seit 2026-11-08)

Gilt für `DELETE /api/trips/{id}`, `DELETE /api/briefings/{id}?kind=route` (delegiert an denselben Handler) und `DELETE /api/groups/{id}`. Fremde und unbekannte IDs antworten identisch wie nicht vorhandene Objekte (einheitlich mit Compare-/Metrik-Presets); die Existenz fremder IDs wird nicht preisgegeben (Store-Sentinel `store.ErrNotFound`).

| Status | Bedeutung |
|--------|-----------|
| 204 | eigener Eintrag gelöscht (auch eine kaputte, nicht als JSON lesbare Trip-Datei) |
| 400 | ungültige ID (`validation_error`, unverändert) |
| **404** | `not_found` — ID gehört einem anderen Nutzer, existiert nicht oder trägt beim Trip-Pfad einen Ortsvergleich (`kind=vergleich`, Datei bleibt unangetastet); es wird nichts gelöscht (#2815) |
| 500 | `store_error` — Speicherfehler |

- **Trip:** auch bei 404 wird die vom Löschpfad angelegte Sperrdatei `<id>.json.lock` wieder entfernt (#2237); es bleibt keine verwaiste Sperrdatei zurück.
- **Gruppe:** auch bei 404 werden verwaiste `group_id`-Verweise an Orten des Nutzers auf diese Gruppen-ID genullt (Heilpfad nach Absturz mitten im Löschen), `groups.json` wird nicht umgeschrieben.

## 11) Weather Config Endpoints (M5c)

Convenience-Layer ueber die bestehenden CRUD-Handler. Erlaubt gezieltes Lesen und Schreiben des `display_config`-Subfelds auf Trip- und Location-Entitaeten ohne Uebertragung des gesamten Objekts. Alle Config-schreibenden Endpoints (Trip, Location, ComparePreset) mergen feldweise ueber den gemeinsamen `mergeConfigMap`-Helfer (`internal/handler/config_merge.go`, #1159) — Teil-Updates loeschen keine anderen `display_config`-Keys mehr. Der fruehere Subscription-Endpoint wurde mit #1250 Scheibe 0 entfernt.

**Handler:** `internal/handler/weather_config.go` (NEU) | **Routing:** `internal/router/router.go`

### Endpoints

| Method | Path | Status | Description |
|--------|------|--------|-------------|
| GET | `/api/trips/{id}/weather-config` | 200 / 400 / 404 | `display_config` eines Trips lesen — Antwort traegt `ETag` (#1395 S2) |
| PUT | `/api/trips/{id}/weather-config` | 200 / 400 / 404 / **412** | `display_config` eines Trips setzen — prueft `If-Match`, Antwort traegt neuen `ETag` (#1395 S2) |
| GET | `/api/locations/{id}/weather-config` | 200 / 400 / 404 | `display_config` einer Location lesen |
| PUT | `/api/locations/{id}/weather-config` | 200 / 400 / 404 | `display_config` einer Location setzen — **kein** `ETag`/`If-Match` (Orte liegen auf einer anderen Datei-Ebene) |

### Profil-Ampel `display_config.ampel` (Issue #2792 S1a, ADR-0106)

Gilt identisch fuer Trip (§10.5, Python `UnifiedWeatherDisplayConfig.ampel`), ComparePreset (§16, Dict) und `PUT /api/trips/{id}/weather-config`. Fehlt das Feld, gilt die Vorlage (`ampel.template` → Trip `preset_name` → Compare `profil` → `allgemein`; Compare-Zuordnung `summer_trekking`→`alpen-trekking`, sonst gleichnamig, Gross-/Kleinschreibung egal). Seit #2792 S1c-4b (2026-11-06) ist die Ampel die **einzige Bewertung** (ADR-0106): alle Leser (Mail, Ausblick, Vergleich, Alarm, SMS, Premium-SMS, Telegram) lösen das Abo auf. Die Altfelder `sms_threshold` (Abschnitt „MetricConfig“) und `corridors` (§24) bleiben gespeichert, wirken aber nicht mehr; `display_thresholds` ist keine Nutzer-Bewertung mehr.

```
ampel = { template: "<vorlagen-id>",
          metrics: { "<metric_id>": { enabled: bool,
                       lower: {red, orange, yellow},   // Zahl | null, rot < orange < gelb
                       upper: {yellow, orange, red},   // Zahl | null, gelb < orange < rot
                       alarm_ab: "never"|"yellow"|"orange"|"red" } },   // Teilmenge erlaubt
          thunder: { mittel: "yellow"|"orange"|"red", hoch: "orange"|"red" } }
```

- **Vergleich:** oben `Wert >= Grenze`, unten `Wert < Grenze` (wie `severity_from_thresholds`); `null` = offen. `alarm_ab` und Vorlagen-IDs sind Protokoll-Token (nie uebersetzt); Seit #2793 S2b entscheidet `alarm_ab` über den Abweichungs-Alarm (ADR-0106 P4): Alarm, wenn die Farbe gegenüber dem Anker auf/über `alarm_ab` steigt oder innerhalb dieser Stufe um mindestens die Sprung-Schwelle (Spalte „standard“ der Δ-Tabelle) schlechter wird; Entwarnung nur beim Fallen unter `alarm_ab`; Dringlichkeit aus der Farbe (gelb gering, orange mittel, rot hoch; Entwarnung: verlassene Farbe). Vorboten und reine Anzeigegrößen alarmieren nie. `metric_alert_levels` wirkt nur noch für Nullgradgrenze und Beginn-Verschiebung (D4, bis S7) und bleibt in der Datei erhalten; der Alarme-Reiter zeigt die Stufen bis S3a nur lesbar. `AlertEvent` trägt `stufe_von`/`stufe_bis` (`green|yellow|orange|red`) und `art` (`verschaerfung|sprung|entwarnung`), Protokoll-Token.
- **Validierung (Go beim Speichern, Python beim Laden):** gesetzte Werte je Seite streng aufsteigend, hoechste untere Grenze `<=` niedrigste obere, `alarm_ab` aus der Menge, `thunder.hoch` nie gelb und nie schwaecher als `mittel`. Go lehnt ab mit **400 `ampel_ungueltig`** (`fach.fehler.ampel_ungueltig`, Meldung in der Anfragesprache), gespeicherte Daten bleiben unveraendert. Geprueft wird in `PUT /api/trips/{id}`, `PUT /api/trips/{id}/weather-config`, `PUT /api/compare/presets/{id}`, `PUT /api/briefings/{id}?kind=vergleich`, `POST /api/trips`, `POST /api/compare/presets`, `POST`/`PATCH /api/metric-presets`. Python verwirft eine ungueltige Ampel beim Laden mit Log-Warnung (Vorlage greift), die Datei behaelt sie.
- **Speichern:** die Ampel wird als **ganzer Unterbaum** ersetzt (Client sendet die vollstaendige Ampel); alle anderen `display_config`-Felder bleiben per Read-Modify-Write erhalten. Python schreibt die Ampel beim Speichern mit.
- **`GET /api/templates`** liefert je Vorlage zusaetzlich `ampel` (vollstaendig, `template` = Vorlagen-ID); `id`/`label`/`metrics` unveraendert. Quelle `src/app/ampel_templates.py` (Zahlen aus `docs/context/einstellungen_neu.md` §4.4).
- **Eigene Vorlage** (`MetricPreset.ampel`, §15.5): Anwenden im Trip-Editor sendet deren Ampel als `display_config.ampel`; eine eingebaute Vorlage sendet `{template: "<id>"}`; Zustellung und Etappen bleiben unberuehrt.

### Ampel auflösen: `POST /api/ampel/aufloesung` (Issue #2988 S2)

Vorlage plus Abweichungen ergibt die vollständige Ampel; gerechnet wird allein im Python-Kern (`app.ampel.resolve_entwurf`). Spec: `docs/specs/modules/rework_2988_ampel_ableitung.md`.

```
Rumpf:   { eintraege: [ { ampel?: {...}|null, preset_name?: string|null,
                          profil?: string|null, metrics?: [{metric_id, enabled}]|null } ] }
200:     { ergebnisse: [ { vorlage_id: "<id>", ampel: {... vollständig, template = vorlage_id} } ] }
```

- **Länge und Reihenfolge** von `ergebnisse` gleich `eintraege`; unbekannte Felder (auch `display_config`) wirken nicht.
- **Abo-Sicht:** Rang `ampel.template` > `preset_name` > `profil` (`summer_trekking` → `alpen-trekking`), unbekannte Vorlage → `allgemein`. Eine ungültige Ampel (`validate_ampel`, oder nicht als JSON ausgebbar, z. B. `1e999`, einzelne Surrogate, zu tiefe Schachtelung) wird ignoriert, samt ihrem `template`; kein Eintrag erzeugt einen Fehler.
- **Altbestand einer eigenen Vorlage** (`ampel` fehlt oder `null` UND `metrics` ist eine Liste): `allgemein`, an sind nur Zeilen mit `enabled: true`; unlesbare Zeilen werden übergangen, auch solche mit leerer `metric_id`. `ampel: {}` ist Abo-Sicht.
- **Zustandslos:** kein Abo, keine Vorlage und keine Einstellung wird gelesen oder geschrieben, kein `ETag`; das Ergebnis hängt nicht vom Nutzer ab. Go (`AmpelAufloesungHandler`) prüft Anmeldung, Größe und Form ohne Kern-Aufruf und reicht den Rumpf unverändert weiter, Query genau `user_id` aus der Anmeldung (bestimmt nur die Sprache der Fehlertexte).

| Status | Code | Wann |
|---|---|---|
| 400 | `bad_request` | kein gültiges UTF-8, kein JSON-Objekt, `eintraege` keine Liste oder mehr als 32, Eintrag kein Objekt, `preset_name`/`profil` weder Text noch null, `metrics` weder Liste noch null; keine Teilantwort. Der Kern prüft dasselbe, zusätzlich zu tiefe Schachtelung und nicht lesbare Zahlen |
| 401 | `unauthorized` | keine gültige Anmeldung, vor allem anderen |
| 413 | `payload_too_large` | Rumpf über 256 KiB |
| 502 | `upstream_unreachable` | Kern nicht erreichbar oder Antwort nicht binnen 120 s |

### Tabelle „Was steht wo“ `display_config.placements` (Issue #3122, ADR-0124, seit B1a)

Gilt identisch fuer Trip (Python `UnifiedWeatherDisplayConfig.placements`, Roh-Dict) und ComparePreset (Dict). Spec: `docs/specs/modules/feat_3122_was_steht_wo.md` Teil A Nr. 1.

```
placements = { version: 1,
               rows: [ { metric_id: "<katalog-id>",                 // Listenposition = Reihenfolge aller Stellen
                         places:  { email|telegram|sms|hourly|outlook: bool },   // fehlt = angehakt, false = abgewaehlt; hourly nur Orte
                         formats: { email|telegram|hourly|outlook: "raw"|"simplified" } } ],  // fehlt = Katalog-Standard
               outlook_reports: ["morning"|"evening", ...] }       // fehlt = ["evening"], nur Morgen-Briefing aktiv = ["morning"]
```

- **Speichern:** Go speichert das Objekt ungeprueft (ADR-0077) als Teil von `display_config`; andere Schreibwege (`PUT /api/trips/{id}`, `PUT /api/trips/{id}/weather-config`, `PUT /api/compare/presets/{id}`, `PUT /api/briefings/{id}?kind=vergleich`) lassen es per Read-Modify-Write unveraendert. Wer es sendet, sendet immer den vollstaendigen Stand (`mergeConfigMap` ersetzt Unterschluessel als Ganzes). Python traegt es beim Laden roh durch und schreibt es als ganzen Unterbaum zurueck. Ein `display_config` allein mit `placements` (so legt es der PUT bei einem Trip ohne `display_config` an) gilt beim Trip-Laden wie ein fehlendes `display_config` (Grundauswahl „nie eingestellt“ = Profil-Default bzw. `weather_config`, #3122 B2b) -- sonst tauschte das erste Speichern der Tabelle die Metriken aus.
- **Lesen:** nur der Kanal-Listen-Resolver (`src/services/channel_list_resolver.py`, `services/placements.py`), robust: unbekannte Metriken, Stellen, Formate und falsche Typen wirken nicht. Fehlt das Objekt oder hat es keine Liste `rows`, wird die Tabelle aus der Grundauswahl umgerechnet (`placements_aus_grundauswahl`, #3237). Die Altfelder (`channel_layouts`, `outlook_metrics`, `channel_active_metrics`, `hourly_metrics`, `show_outlook`) werden nicht mehr gelesen.

### Tabelle „Was steht wo“ — Lese- und Schreib-Endpoint (Issue #3122 B2, seit B2)

`GET|PUT /api/briefings/{id}/placements?kind=route|vergleich`. Ein Code-Pfad für Trip (`route`) und Orte (`vergleich`), Spec `docs/specs/modules/feat_3122_was_steht_wo.md` Teil A Nr. 9. Go (`internal/handler/placements.go`): Nutzer aus der Anmeldung (401 ohne), `kind` Pflicht (400 `kind_required`), ID-Prüfung (400 `validation_error`), Abo dieses Nutzers der genannten Art laden (fremd, unbekannt oder andere Art: 404 `not_found`, der Kern wird nicht erreicht).

**GET** reicht an den Python-Kern `GET /api/briefings/{id}/placements?kind=…&user_id=<Anmeldung>` (`api/routers/placements.py`, `src/services/placements_view_service.py`) und setzt `ETag` = Stempel des Abos (Grundlage für `If-Match` beim PUT). Antwort (Kern, unverändert durchgereicht):

```
{ kind: "route"|"vergleich", lang: "de"|"en",
  stored: bool,                 // false = Abo ohne gespeicherte Tabelle, Inhalt = Umrechnung aus der Grundauswahl (placements_aus_grundauswahl)
  placements: {...},            // Grundlage für den PUT: stored true = gespeicherter Stand WIE GESPEICHERT (unbekannte und reservierte
                                //   Schlüssel wie places.premium_sms, künftige Felder je Zeile/oben, version bleiben; unlesbare Einträge wirken
                                //   weiter nicht) -- unverändert zurückgeschrieben verliert er nichts; stored false = Umrechnung aus der Grundauswahl (placements_aus_grundauswahl)
  location_count: int|null,     // nur Orte: Zahl der Orte des Abos
  columns: [ { stelle: "email"|"telegram"|"sms"|"hourly"|"outlook",   // hourly nur Orte
               subtitle: "stundentabelle"|"uebersicht"|"nachricht"|"und_premium_sms"|"nur_email"|"email_und_telegram",
               block_off: bool,          // Stundenverlauf aus bzw. Ausblick in keinem Briefing
               rests: "kurzstil"|null } ],  // Telegram-Kurzstil: Spalte ruht
  fixed_rows: [ { id: "amtliche_warnungen",
                  position: { email: "first", telegram: "first", sms: "last" } } ],  // leer, wenn Warnungen aus
  rows: [ { metric_id, name,                 // name = Katalog-Name in der Sprache des Nutzers; je Zeile von `placements` genau eine:
                                             //   Grundauswahl beider Briefing-Typen (auch nur morgens/abends gewählte Metriken, #3154)
            position: int, parent: <katalog-id>|null,   // abgeleitete Größe -> Eltern-Zeile
            briefing_only: "morning"|"evening"|null,    // nur Trip (#3364): genau ein Briefing führt die Größe (Bericht-Flags
                                                        //   morning_enabled/evening_enabled, sonst enabled -- wie der Mail-Filter);
                                                        //   im Ortsvergleich fehlt das Feld. Karte zeigt „nur morgens“/„nur abends“
            cells: { <stelle>: { state: "on"|"off"|"locked"|"not_in_email",
                                 format: "raw"|"simplified"|null, reason: <grund-schlüssel>|null,
                                 example: string|null,    // Beispielwert aus dem Renderer (nur bei state "on")
                                 ampel: "green"|"yellow"|"orange"|"red"|null,  // HTML-Ampelpunkt
                                 mark: "passt_nicht_mehr"|"nur_tageswert"|null } } } ],
  sms_example: { text, length, max_length }          // max_length = Kuerzungsgrenze des Versandwegs: 160 fuer Trip und Orte (#3172);
                                                       //   `overflow` (Rest-Zaehler "+N" je Ort) entfaellt seit #3172
               | null,                                // null: Orte-Abo ohne Ort
  outlook_reports: ["morning"|"evening", ...],         // aufgelöst, inkl. Vorbelegung
  blocks: { outlook: {morning: bool, evening: bool}, telegram_style,
            // Trip: show_stage_stats, show_yesterday_comparison, show_night_block, email_format, show_compact_summary, show_stability (#3036: eigene Schalter „Kurz-Zusammenfassung“ und „Großwetterlage“, nur ausführliche Mail)
            // Orte: hourly, email_format (#3059, aus display_config.email_format, fehlend = "full") },
  legend: { metrics: [ { metric_id, kuerzel, meaning } ],   // Kürzel, die der SMS-Renderer der Fläche für Metriken mit SMS-Haken sendet (Trip-Symboltabellen, Orte kurzform_kuerzel je Auswertung, z. B. Temperatur -> D/L); meaning aus kuerzel_bedeutung_de/en (metric_catalog.kuerzel_bedeutung: das Register-Kürzel der Orte-SMS, z. B. NS, liest die Bedeutung seiner Grammatikform NS24+), null wenn der Katalog keine führt
            fixed: [ { token, key } ] },                    // @14, !TS:H@14, L, M, H, WG, RA, AV4, X? -- Texte im Frontend
  example_version: int,         // Version des festen Beispiel-Datensatzes
  grundauswahl: { quelle: "display_config"|"weather_config"|"profil",   // nur Trip (#3718); im Ortsvergleich fehlt das Feld
                  metrics: [<katalog-id>, ...] } }  // gewählte Metriken, die der Lader (app.loader.load_trip) für den Trip
                                // wählt, in Lader-Folge (enabled, ohne abgeleitete Kinder). quelle: eigene Anzeige-Einstellung
                                // (auch {}, metrics: [] oder null = Register-Standard), sonst Migration aus weather_config bzw.
                                // Profil-Vorlage WEATHER_TEMPLATES[vorlage_fuer_profil(aggregation.profile)] (Zuordnung in
                                // app/profile.py, summer_trekking → alpen-trekking, #3776; fehlt display_config oder trägt es nur
                                // placements, #3122 B2b). Der Reiter Wetter nimmt diese Liste, wenn das Abo keine eigene
                                // Anzeige-Einstellung trägt (Reiter = Karte = Mail); fehlt sie, zeigt er einen Fehler statt
                                // des Register-Standards. Die Vorschau (#3304) liefert das Feld für den Trip-Entwurf ebenso.
```

- **Beispielwerte, SMS-Beispiel, Marken** entstehen aus dem festen Datensatz `src/services/placements_beispiel.py` (ohne Wetterabruf) über die Renderer des Versands: Trip `TripReportFormatter.format_email` (Abend-Briefing, Morgen nur bei reinem Morgen-Abo), Orte `compare_briefing_aufbau.compare_email_rendern`/`compare_kanaltexte_rendern`. Gelesen wird die fertige Ausgabe (HTML-Stundentabelle bzw. Übersicht, Telegram, SMS, Ausblick-Zeile). `passt_nicht_mehr`: Metrik mit SMS-Haken, deren Kürzel in der Beispiel-SMS fehlt (Trip: hinter der letzten enthaltenen; Orte: im ersten Ort). Gilt auch für Abos ohne gespeicherte Tabelle (`stored: false`), bei Orten mit nie eingestellter Grundauswahl über die Vorgabefolge, die der SMS-Renderer selbst nimmt. `nur_tageswert` (nur Trip): Telegram-Metrik ohne Spalte in der Telegram-Stundentabelle (Spaltenberechnung des Renderers, `CHANNEL_LIMITS`).
- **PUT**: Rumpf = vollständiger Stand von `placements` als JSON-Objekt (Inhalt ungeprüft, ADR-0077; Liste, `null`, Zahl, kaputtes JSON: 400 `bad_request`). `If-Match` wie beim Abo: veralteter Stand 412 `precondition_failed`, nichts geschrieben. Read-Modify-Write auf der Datei (`store.SaveBriefingPlacements`): nur `display_config.placements` wird ersetzt, alle anderen Felder bleiben wertgleich. Antwort 200 `{ "placements": <gespeichert> }` mit neuem `ETag`. **Anlage (#3275/#3237):** Der PUT fragt den Kern nicht (das frühere Begleitfeld `show_stability_off` des ersten Speicherns entfällt), `report_config` bleibt unverändert. Stattdessen schreibt die Anlage (`POST /api/trips`, `POST /api/compare/presets`, `POST /api/briefings`) nach dem Speichern unter derselben Sperre die volle Tabelle: Go fragt `GET /api/briefings/{id}/placements/erstanlage?kind=route|vergleich&user_id=<Anmeldung>` (nur intern) → `{ "placements": { "version": 1, "rows": [...], "outlook_reports": [...] } }` aus `services.placements.placements_aus_grundauswahl` (je Metrik der Grundauswahl eine Zeile, jede Stelle angehakt, Standardform, Ausblick nach Vorbelegung; Trip: Ausblick-Haken nur, wenn ein Briefing aus `outlook_reports` die Größe führt, #3364) und schreibt sie per `store.SaveBriefingPlacements`. Mitgeschickte `placements` mit `rows` bleiben unangetastet (keine Abfrage). Kern nicht erreichbar oder Antwort unbrauchbar: die Anlage bleibt 201, ohne Tabelle; ein Abo ohne `rows` liest dieselbe Grundauswahl-Tabelle.
- **Vorschau (#3304)**: `POST /api/briefings/placements/vorschau?kind=route|vergleich` liefert dieselbe Antwort wie der GET für einen noch nicht angelegten Entwurf (Rumpf = Anlage-Nutzlast von Trip bzw. Orts-Vergleich, mit oder ohne `display_config.placements.rows`), aber immer `stored: false`, ohne `ETag`; es wird nichts gespeichert. Ohne `rows` trägt `placements` die Tabelle, die die Anlage schreiben würde (`placements_aus_grundauswahl`), sonst genau die mitgeschickten Zeilen. Go (`BriefingPlacementsPreviewHandler`): 401 ohne Anmeldung, 400 `kind_required`, Rumpf höchstens 256 KB (sonst 413 `payload_too_large`), kein JSON-Objekt 400 `bad_request`, jeweils ohne Kern-Aufruf; dann unverändert an den Kern `POST /api/briefings/placements/vorschau?kind=…&user_id=<Anmeldung>`. Der Kern (`build_placements_preview`) nimmt Orte nur aus dem Bestand des angemeldeten Nutzers (fremde oder unbekannte `location_ids` entfallen still, `user_id` und `id` im Rumpf wirken nicht); ein unlesbarer Entwurf ergibt 422 `invalid_preset` mit eigenem Text („Entwurf nicht lesbar", Katalog `versand.vorschau.entwurf_unlesbar`). Der statische Pfad wird nie als Abo mit der Kennung `placements` gelesen.
- **Statuscodes** (beide Methoden, soweit nicht anders vermerkt):

  | Status | Code | Wann |
  |---|---|---|
  | 400 | `kind_required` | `kind` fehlt oder ist weder `route` noch `vergleich` |
  | 400 | `validation_error` | Kennung ist kein sicheres Pfadsegment oder länger als 250 Bytes (`store.MaxEntityIDBytes`; gilt seit B2 für jede Route mit Entitäts-Kennung, vorher endete eine überlange Kennung als 500) |
  | 400 | `bad_request` | nur PUT: Rumpf ist kein JSON-Objekt |
  | 401 | `unauthorized` | keine gültige Anmeldung |
  | 404 | `not_found` | Abo fremd, unbekannt oder von der anderen Art (der Kern wird nicht erreicht); auch vom Kern, wenn er das Abo im Bestand des Nutzers nicht findet |
  | 412 | `precondition_failed` | nur PUT: `If-Match` passt nicht zum aktuellen Stempel; nichts geschrieben, Antwort ohne `ETag` |
  | 413 | `payload_too_large` / `entity_too_large` | nur PUT: Rumpf über der allgemeinen Rumpfgrenze der API bzw. Abo-Datei nach dem Schreiben über `store.MaxEntityFileBytes` |
  | 415 | `unsupported_media_type` | nur PUT: `Content-Type` ist nicht `application/json` |
  | 500 | `store_error` | Abo-Datei nicht les- oder schreibbar; GET zusätzlich `proxy_error`, wenn die Anfrage an den Kern nicht gebaut werden kann |
  | 502 | `upstream_unreachable` | GET: Python-Kern nicht erreichbar oder Antwort nicht binnen 120 s |
  | 503 | `busy` (mit `Retry-After: 5`) | Briefing-Sperre des Abos nicht binnen der Frist erhalten (ein anderer Schreiber hält sie) |

  Der Kern selbst antwortet 400 `kind_required`, 404 `not_found` und 401 ohne gültiges `X-GZ-Core-Auth`; diese Antworten reicht Go beim GET unverändert durch.

### DELETE /api/locations/{id} — Ort-Loeschen-Sperre (Issue #2216, seit 2026-10-08)

Ein Ort, der in `LocationIDs` eines Ortsvergleichs **desselben Nutzers** steht, wird nicht geloescht.

| Status | Bedeutung |
|--------|-----------|
| 204 | Ort geloescht (in keinem Ortsvergleich des Nutzers verwendet) |
| **404** | `not_found` — Ort gehoert einem anderen Nutzer oder existiert nicht; geprueft VOR der Nutzungspruefung, d.h. ein veralteter Verweis eines Ortsvergleichs auf eine nicht vorhandene ID ergibt 404 statt 409 (#2815) |
| **409** | `location_in_use` — Ort bleibt bestehen |
| 500 | `store_error` — Nutzungspruefung fehlgeschlagen, nichts geloescht |

Eine kaputte, nicht lesbare Ortsdatei bleibt loeschbar (204, #2815).

409-Body:

```json
{"code":"location_in_use","message":"…","error":"location_in_use","detail":"…","compare_presets":[{"id":"…","name":"…"}]}
```

Die Orte-Seite zeigt die Namen mit Link auf `/compare/{id}` und den Hinweis, den Ort dort zuerst zu entfernen. Die Pruefung laeuft ueber den nutzergebundenen Store (`WithUser`), nie ueber `"default"`; Ortsvergleiche anderer Nutzer erscheinen nie.

### Nebenlaeufigkeit: `ETag` / `If-Match` (Issue #1395, seit 2026-07-27, Orts-Vergleiche seit S6 2026-07-31)

Betrifft **Touren UND Orts-Vergleiche** (beide teilen sich dieselbe
Datei-Ebene `briefings/<id>.json`, unterschieden durch `kind=route`/
`kind=vergleich`) — Orte (`locations/<id>.json`) bleiben weiterhin nicht
betroffen.

| Endpunkt | `ETag` in der Antwort | prueft `If-Match` |
|---|---|---|
| `GET /api/trips/{id}` | ja | — |
| `PUT /api/trips/{id}` | ja (der **neue** Stand) | **ja** |
| `GET /api/trips/{id}/weather-config` | ja | — |
| `PUT /api/trips/{id}/weather-config` | ja (der **neue** Stand) | **ja** |
| `POST /api/trips` | nein | — |
| `PATCH /api/trips/{id}/state` | nein | nein |
| `PATCH /api/trips/{id}/waypoints/{wp}/confirm` | nein | nein |
| `DELETE /api/trips/{id}` | — | nein |
| `GET /api/briefings/{id}?kind=route` | ja (seit #2285) | — |
| `PUT /api/briefings/{id}?kind=route` | ja (der **neue** Stand) | **ja** |
| `GET /api/compare/presets/{id}` | ja | — |
| `PUT /api/compare/presets/{id}` | ja (der **neue** Stand) | **ja** |
| `POST /api/compare/presets` | nein | — |
| `DELETE /api/compare/presets/{id}` | — | nein |
| `PATCH /api/compare/presets/{id}/state` | nein | nein |
| `GET /api/briefings/{id}?kind=vergleich` | ja | — |
| `PUT /api/briefings/{id}?kind=vergleich` | ja (der **neue** Stand) | **ja** |

- **Wert:** `ETag: "<sha256-hex>"` in Anfuehrungszeichen (RFC 7232). Der Stempel
  ist ein Inhalts-Fingerabdruck der **Rohdatei**, kein Feld im Dokument —
  Begruendung in `docs/adr/0036-nebenlaeufigkeitsschutz-inhalts-fingerabdruck.md`
  (Kurzfassung: der Python-Kern schreibt dieselben Dateien; ein nur von Go
  gepflegter Zaehler waere nach jedem Python-Schreibvorgang still falsch).
- **Beide `GET`-Endpunkte liefern denselben Wert**, weil sie dieselbe Datei
  betreffen. Ein Client fuehrt den Stempel deshalb **je Tour**, nicht je Adresse.
- **Fehlender oder leerer `If-Match` wird ANGENOMMEN.** Rollout-Politik: sonst
  waere die Auslieferungsreihenfolge Go↔Frontend eine Sollbruchstelle und jeder
  Bestandsclient braeche.
- **Falscher `If-Match` → `412`** mit
  Fehlerobjekt `precondition_failed` (Text in Nutzersprache, `fach.fehler.precondition_failed`, #2677), **ohne**
  `ETag`-Header und **ohne** dass geschrieben wird. Der Client soll neu laden,
  nicht blind wiederholen.
- **Schreibsperre belegt → `503` + `Retry-After`** (Issue #2158, ADR-0083): Trip-,
  Compare-Preset-, Wetter-Konfig- und Briefing-Abo-Schreibvorgaenge nehmen die
  gemeinsame Sperre `briefings/<id>.json.lock` (Go und Python). Laeuft die Frist
  (ca. 5 s) ab, antwortet die API mit `503` und Header `Retry-After`; es wird
  **nichts** geschrieben. Der Client wiederholt spaeter (anders als `412`, wo er
  neu laden soll).
- `If-Match: *` und Kommalisten (ein Treffer genuegt) werden akzeptiert.
- **Schwache Validatoren `W/"<fp>"` werden wie `"<fp>"` verglichen** (Issue #2317,
  2026-09-15). nginx komprimiert JSON per gzip und schwaecht dabei den starken
  `ETag` ab; Browser reichen genau diese Form als `If-Match` zurueck. Bewusste
  Abweichung vom starken Vergleich nach RFC 7232 §3.1 — das `W/` stammt nur vom
  eigenen Transport-Proxy. Vorher scheiterte hinter nginx jeder zweite
  Schreibvorgang einer Sitzung mit falschem `412` (seit 2026-07-27).
- **Ein erfolgreicher `PUT` liefert immer den NEUEN Stempel zurueck.** Pflicht,
  nicht Bequemlichkeit: Der Server heilt beim Lesen in-memory ohne
  Rueckschreiben, der naechste Save persistiert die Heilung — die Datei aendert
  sich also auch, wenn der Nutzer inhaltlich nichts geaendert hat. Ohne
  Rueckgabe liefe der zweite Klick desselben Nutzers in einen Konflikt mit sich
  selbst.
- **Der Flush beim Verlassen der Seite** (`keepalive`) traegt seit Issue #1433
  (2026-10-02) `If-Match` — ein veralteter Stand wird mit `412` abgelehnt statt
  eine Fremdaenderung still zu ueberschreiben. (Frueher bewusst ohne `If-Match`;
  abgeloest.)
- **Trip-Konfliktschutz im Mehrreiter-Fall** (Issue #1433, 2026-10-02, reine
  Frontend-Aenderung): Nach einem `412` bleibt `If-Match` bis „Nochmal speichern"
  bestehen (kein Verwerfen des ETags), die Konfliktanzeige bleibt ueber
  Reiterwechsel sichtbar, „Nochmal speichern" holt Trip und `ETag` gemeinsam neu
  und sendet alle offenen Teilnutzlasten erneut. Jeder Reiter schreibt nur seine
  Eigenfelder (`pickEigenfelder`, Teilfeld-Prinzip) — z. B. bleibt per
  Telegram/SMS gesetztes `skip_next` erhalten. Der Versand-Reiter laeuft ueber die
  If-Match-Warteschlange; Pausieren/Archivieren flusht, `PATCH`et `/state` und
  holt Trip+`ETag` gemeinsam neu. Gleiches Verhalten im Ortsvergleich-Hub (AC-20).
  Auch Schreibwege am Controller vorbei (Ortsvergleich-Kopf, Orte, Pausieren/Aktivieren
  im Hub, Etappen-Sofortschreiben) melden `412` an den Controller, damit „Nochmal
  speichern" erscheint (keine Sackgasse bis zum Neuladen).
  Spec: `docs/specs/bugfix/trip_mehrreiter_konfliktschutz.md`.
- **Orts-Vergleiche haben zwei Schreibwege auf dieselbe Datei** —
  `PUT /api/compare/presets/{id}` (dediziert) und
  `PUT /api/briefings/{id}?kind=vergleich` (Umgehungsweg, `UpdateBriefingHandler`) —
  und teilen sich Fingerabdruck UND serverseitige Sperre. Ein veralteter
  Schreibversuch ueber den einen Weg wird deshalb auch dann mit `412`
  abgelehnt, wenn zuletzt ueber den JEWEILS ANDEREN Weg geschrieben wurde
  (Issue #1395 S6) — kein Weg ist eine Umgehung des anderen. Namensraum-Kollision
  mit Trip-IDs ist ausgeschlossen, da Compare-Preset-IDs das Praefix `cp-`
  tragen.
- **Beide Vergleichs-PUT-Wege teilen sich seit Issue #2285 denselben
  Merge-Kernel** (`applyComparePresetPatch` in `compare_preset.go`) — identisches
  Verhalten bei Server-Feld-Faelschung und denselben Legacy-Sentinels auf
  beiden Wegen, statt zweier unabhaengiger Implementierungen.
- **Ortsvergleich-Hub sendet Teilfeld-Nutzlasten und traegt den Seitenaufbau-ETag**
  (Issue #2375, 2026-09-30, reine Frontend-Aenderung, Go unveraendert): Der
  Seitenaufbau von `/compare/[id]` uebernimmt den `ETag` des Presets, sodass schon
  der erste Reiter-`PUT` `If-Match` traegt (`412` → „Nochmal speichern" statt
  stillem Ueberschreiben). Jeder Speicherweg (Reiter Alarme/Wertebereiche/Versand/
  Wetter-Metriken, Kopf Name/Region/Profil, Orte, Pausieren/Aktivieren in Hub und
  Liste) sendet nur seine Eigenfelder (`buildComparePresetPartialPayload`:
  `undefined` wird weggelassen, `[]`/`{}`/`""` bleiben); der Server merged wie
  bisher (#2285). Der Gesamt-Payload-Builder `buildHubPutPayload` ist entfernt.
- **`GET /api/briefings/{id}?kind=route` traegt seit Issue #2285 Sperre und
  `ETag`**, symmetrisch zum `vergleich`-Zweig und zu `GET /api/trips/{id}`. Der
  zugehoerige `PUT`-Weg prueft `If-Match` unveraendert ueber die Delegation an
  `UpdateTripHandler`.

### Response Format

**GET 200 (config vorhanden):**
```json
{"show_precipitation": true, "show_wind": false}
```

**GET 200 (config nicht gesetzt):**
```json
null
```

**PUT Request Body:** Beliebiges gueltiges JSON-Objekt (opaque, kein Schema). Response: gespeichertes `display_config`.

> **Metrik-Reihenfolge bei blossen ID-Strings (Hinweis 2026-09-09, #2236 C4-45; Befund #1703 S7):**
> Go speichert `display_config` opak, ausgewertet wird es erst beim Laden im Python-Kern
> (`src/app/loader.py::_parse_display_config`). Enthaelt `metrics[]` **blosse ID-Strings**
> (`["wind", "temperature"]`, Legacy-Flachform, #1262), werden sie zu
> `{"metric_id": ..., "enabled": true}` **ohne** `bucket`/`order` normalisiert — die
> **Array-Position wird verworfen**; Spalte und Reihenfolge kommen dann aus `auto_distribute()`
> (Katalog-Vorgabe, #360), nicht aus der gesendeten Liste. Wer eine Reihenfolge setzen will, sendet
> vollstaendige `MetricConfig`-Objekte mit explizitem `bucket`/`order`; nur solche Eintraege
> werden unveraendert uebernommen.

> **`display_config.show_night_block` (Issue #1721):** optionales `bool` (nur Trip, nicht
> Ortsvergleich) — Schalter „Nacht-Stundentabelle in der Mail zeigen" im Trip-Editor, Reiter
> „Wetter-Metriken". Fehlt das Feld, gilt `true` (Nacht-Stundentabelle an, bisheriges Verhalten).
> Das Frontend sendet das Feld nur, wenn der Nutzer den Schalter bedient hat; der Go-Merge
> (`mergeConfigMap`) erhaelt es bei Teil-Speichern. Spec: `docs/specs/modules/fix_1721_nachtausgabe.md`.

### Error Responses

| Status | Body | Szenario |
|--------|------|----------|
| 400 | `{"error":"bad_request"}` | Request-Body ist kein gueltiges JSON (PUT) |
| 400 | `{"error":"validation_error","detail":"invalid id"}` | Pfad-Parameter `{id}` verletzt `store.ValidEntityID` (Pfadsegment-Pruefung gegen Traversal, Issue #2140 S2) — Vorpruefung vor dem Store-Zugriff, gilt fuer GET **und** PUT, Trip wie Location |
| 404 | `{"error":"not_found"}` | Parent-Entitaet nicht gefunden |

### Notes

- `display_config` wird als `map[string]interface{}` ohne Schema-Validierung round-getrippt (opaque JSON)
- Mandantentrennung: jeder Handler bindet den Store per `s.WithUser(middleware.UserIDFromContext(r.Context()))` an den angemeldeten Nutzer (ADR-0003, seit #1395/#1396)
- Schreibschutz (Stand 2026-11-02, #2161): Trip-GET/-PUT nehmen die Briefing-Sperre `lockBriefingOr503` (503 + `Retry-After` bei belegter Sperre, #1395); Trip-PUT prueft optional `If-Match` gegen den ETag der Briefing-Datei (412 bei Abweichung, ohne Header bewusst nicht scharf). Location-PUT nimmt `LockLocation` (#2158), ohne ETag-/If-Match-Pruefung.

### Source Files

| Datei | Aenderung |
|-------|-----------|
| `internal/handler/weather_config.go` | 4 HTTP-Handler (Get/Put fuer Trip, Location) |
| `internal/handler/config_merge.go` | NEU (#1159) — gemeinsamer `mergeConfigMap`-Helfer fuer feldweisen Merge, genutzt von Trip-, Location- und ComparePreset-Endpoints |
| `internal/router/router.go` | Route-Registrierungen |

---

## 12) Scheduler Status Endpoint (Epic #134)

Exposes scheduler job metadata. Since #2155 S2 (ADR-0079) the global aggregate
`GET /api/scheduler/status` is token-gated (its `forecast_budget` block carries, in every state,
the anonymous integers `active_pots`, `fair_share` (= `daily_budget / max(active_pots,1)`),
`max_user_calls`, `users_over_fair_share` — never user identifiers, #2475) and consumed only by the external
monitor `check-gregor20.sh` — the account page (formerly BriefingsTimeline) now
reads its own run status via the session-authenticated `GET
/api/scheduler/status/me` (see below).

**Handler:** `internal/handler/scheduler_status.go` | **Routing:** `internal/router/router.go`

### GET /api/scheduler/status

Returns current scheduler state with per-job metadata (next_run, last_run).

**Additive fields (#1539 S0):** `last_run.duration_s` (number, seconds, 3 decimals, present for
every job; Go wall clock around the run, without the remaining runtime of late fan-out calls).
`deadline_aborts{}` only on fan-out jobs: cumulative in-memory count of runs aborted by the
Python time limit (`reason: "deadline"`) — `total` (never reset by an ok run), `last_at` (absent
while `total == 0`), `last_skipped` (count), `counting_since` (process/scheduler start). Numbers
only — never trip or user identifiers.

**Additive field (#2439):** jobs `premium_sms_poll` and `inbound_command_poll` carry `push{}`:
`last_received`, `received_total`, `rejected_total`, `kicks_coalesced`, `missed_total`,
`last_missed` (missed = cron poll processed a command with no webhook/kick in the preceding
5 min). In-memory counters, reset on Go restart. See `docs/runbooks/inbound-webhooks.md`.

**Webhooks (#2439, ADR-0088, session-free):** `POST /api/webhooks/sms/{secret}` (seven.io
`sms_mo`; headers `X-Signature`/`X-Timestamp`/`X-Nonce`, HMAC-SHA256, ±30 s, nonce cache; signed
URL from `GZ_PUBLIC_HOST`) and `POST /api/webhooks/mail/{secret}` (Stalwart, Bearer). Valid ⇒ 200 and
`Scheduler.Kick` runs `premium_sms_poll` / `inbound_command_poll` at once (coalescing, min gap 2 s);
invalid ⇒ 403; missing env ⇒ 503 (fail-closed). Python `/api/scheduler/inbound-sms` and
`/inbound-commands` hold a flock and answer `{"status":"busy"}` on a parallel run. Cron `*/5`
remains the fallback.

**Response of `POST /api/scheduler/inbound-commands` (since #1405 S4b):**

```json
{"status": "partial", "count": 1, "processed": 1, "failed": 1}
```

`status` is `"ok"` (`failed == 0`), `"partial"` (`failed > 0`), `"busy"` (flock held) or
`"skipped"` (no IMAP credentials, `reason: "imap_not_configured"`). `failed` counts an
unreachable mailbox (IMAP login/network error), a command mail whose processing failed and a
command reply that could not be delivered (the mail is marked seen regardless — no retry).
Go evaluates it for `inbound_command_poll` like `premium_sms_poll`: `failed > 0` ⇒
`last_run.status = "error"`, `partial` without `failed` ⇒ `"partial"`. The push-kick retry
still depends only on `processed`/`busy`.

**Auth (since #2155 S2, ADR-0079):** requires header `X-GZ-Status-Token` matching the
configured `GZ_STATUS_TOKEN` (machine secret for the external monitor
`check-gregor20.sh`, constant-time comparison, both sides sha256-hashed first). A
valid session cookie does **not** substitute for the token. An empty/unset
`GZ_STATUS_TOKEN` fails closed — the endpoint then rejects **every** request. For a
session-authenticated, per-user view see `GET /api/scheduler/status/me` below.

**Response 200:**

```json
{
  "running": true,
  "timezone": "Europe/Vienna",
  "jobs": [
    {
      "id": "morning",
      "name": "Morgenbriefing",
      "next_run": "2026-05-10T07:00:00Z",
      "last_run": {
        "time": "2026-05-09T07:00:00Z",
        "status": "ok",
        "error": null
      }
    },
    {
      "id": "evening",
      "name": "Abendbriefing",
      "next_run": "2026-05-09T18:00:00Z",
      "last_run": {
        "time": "2026-05-09T17:55:00Z",
        "status": "error",
        "error": "forecast_api_timeout"
      }
    },
    {
      "id": "alert_checks",
      "name": "Alert Checks (every 15 min)",
      "next_run": "2026-08-01T13:15:00Z",
      "last_run": {
        "time": "2026-08-01T12:00:00Z",
        "status": "ok",
        "error": null
      },
      "overlap": {
        "skipped_since_last_run": 3,
        "last_skipped_at": "2026-08-01T13:00:00Z"
      },
      "users": {
        "total": 3,
        "failing": 1,
        "partial": 0,
        "in_flight": 1,
        "skipped_in_flight": 0,
        "not_reached_budget": 0
      },
      "deadline_aborts": {
        "total": 2,
        "last_at": "2026-08-01T12:00:00Z",
        "last_skipped": 2,
        "counting_since": "2026-07-30T08:00:00Z"
      }
    }
  ],
  "briefing_health": {
    "provider_error_streak_since": "2026-08-09T14:32:00Z",
    "provider_errors_recent_count": 1,
    "briefing_dispatch_error_streak_since": "2026-08-10T09:00:00Z",
    "briefing_dispatch_errors_recent_count": 2,
    "alert_anchor_rejected_streak_since": "2026-08-10T11:15:00Z",
    "alert_anchor_rejected_recent_count": 4,
    "track_resolution_failure_streak_since": "2026-08-21T05:40:00Z",
    "track_resolution_failures_recent_count": 2
  },
  "enrichment_health": {
    "thunder": {
      "last_attempt_at": "2026-08-20T06:15:00Z",
      "last_success_at": "2026-08-20T06:15:00Z",
      "last_fallback_at": null,
      "self_throttled": false
    },
    "radar_nowcast": {
      "last_attempt_at": "2026-08-20T06:20:00Z",
      "last_success_at": null,
      "last_fallback_at": null,
      "self_throttled": true
    }
  },
  "tier_request_health": {
    "open_count": 1,
    "oldest_open_age_hours": 192.4,
    "unnotified_count": 0,
    "po_mail_configured": true
  }
}
```

**Field Definitions:**

| Field | Type | Description |
|-------|------|-------------|
| running | bool | Real process state of the cron scheduler (Issue #2218 C5-15): `false` before `Start()`, `true` after `Start()`, `false` after `Stop()`. Staging runs with the scheduler disabled (`scheduler_gate.go`) and therefore reports `false` — correct, not a fault. Before #2218 this field was hard-wired to `true`. A process state, not a statement about successful runs (see `jobs[].last_run`). |
| timezone | string | Scheduler timezone (default: "Europe/Vienna") |
| jobs[] | array | List of scheduled jobs |
| jobs[].id | string | Job identifier (morning, evening, alert, trip_reports_hourly) |
| jobs[].name | string | Human-readable job name |
| jobs[].next_run | datetime \| null | ISO-8601 UTC datetime of next scheduled run |
| jobs[].last_run | object \| null | Metadata of last execution (null if never run) |
| jobs[].last_run.time | datetime | ISO-8601 UTC timestamp of the last **actually executed** run — never overwritten by a skipped (overlapping) tick |
| jobs[].last_run.status | enum | `ok`, `partial` or `error`. **Two distinct causes produce `partial`:** (1) Issue #1447 S2a — a per-user run reported `status: "partial"` without `failed`, e.g. the alert-run deadline from S1; (2) Issue #1912 — the HTTP call to the Python core hit the scheduler's client **timeout** (`net.Error` with `Timeout()`, or `context.DeadlineExceeded`). A timeout means "the core did not answer **in time**", which is **not** proof of an outage — the core may well complete the dispatch afterwards (measured 2026-08-16: timeout at 18:02, successful dispatch at 18:04:38). Every other transport failure (connection refused, DNS) stays `error`, because an unreachable core **is** an outage. |
| jobs[].last_run.error | string \| null | Error code/message if status='error' or 'partial'. **Since Issue #2149 Scheibe A, this text never contains a `user_id`** — the four construction sites in `triggerEndpointForUser` build the message from `path` and the unwrapped transport cause (`errors.Unwrap`), even for a `*url.Error` whose own `Error()` text would otherwise embed the full requested URL including `?user_id=...`. |
| jobs[].overlap | object \| null (Issue #1447 S2a) | Present **only** when at least one tick has been skipped since the last executed run of this job, because the previous run of the same job ID was still in progress (`sync.Mutex.TryLock()` in `recordRun`). Absent field means no overlap is occurring — never an error signal. |
| jobs[].overlap.skipped_since_last_run | int | Number of consecutive ticks skipped since the last executed run; resets to 0 (and the `overlap` field disappears) the next time the job actually runs, regardless of outcome |
| jobs[].overlap.last_skipped_at | datetime | ISO-8601 UTC timestamp of the most recently skipped tick |
| jobs[].users | object \| absent (Issue #2149 Scheibe A) | Anonymous per-user aggregate, present **only** on the six fan-out jobs that run via `runForAllUsers` (`trip_reports_hourly`, `alert_checks`, `radar_alert_checks`, `compare_alert_checks`, `compare_radar_alert_checks`, `compare_presets_daily`; `compare_official_alert_checks` was folded into `compare_alert_checks` by Issue #2286). Absent on the three global jobs without user fan-out (`inbound_command_poll`, `data_write_selftest`, `premium_sms_poll`) — absent means "not applicable", not "all ok". Contains **only counts, never user IDs**. |
| jobs[].users.total | int | Number of users with a recorded state entry for this job |
| jobs[].users.failing | int | Number of users with `ConsecutiveFailures >= 1` |
| jobs[].users.partial | int | Number of users with `ConsecutivePartial >= 1` |
| jobs[].users.in_flight | int (Issue #2149 Scheibe B, ADR-0070) | Number of user calls of this job that were still running in the background at the end of the **last completed run** (wait budget exceeded, call continues). Always present on fan-out jobs, `0` is a valid value (also before the first run). |
| jobs[].users.skipped_in_flight | int (Issue #2149 Scheibe B) | Number of users in the last completed run that got **no** new POST because their call from a previous run was still in flight. Always present, `0` when none. |
| jobs[].users.not_reached_budget | int (Issue #2149 Scheibe B) | Number of users in the last completed run that were not attempted at all because the job's run budget was exhausted (job ranks `partial`). Always present, `0` when none. |
| briefing_health | object (Issues #1115, #1421, #1629, #1661) | Health metrics for scheduler services (provider/weather, briefing dispatch, deviation-alert anchors). Privacy-safe aggregate across all users — only numeric and timestamps, no `user_id`/`trip_id`/reason appears here. |
| briefing_health.provider_error_streak_since | string \| null (Issue #1115, ADR-0018) | ISO-8601 UTC timestamp when the current unbroken series of provider (weather/forecast API) errors started, or `null` if no error streak is active. External monitor calculates `now - provider_error_streak_since` to escalate with outage duration. Gap threshold (for streak detection): 2 hours. |
| briefing_health.provider_errors_recent_count | int (Issue #1115, ADR-0018) | Count of provider errors in the last 24 hours. Used to distinguish temporary transients from persistent outages. |
| briefing_health.briefing_dispatch_error_streak_since | string \| null (Issue #1629) | ISO-8601 UTC timestamp when the current unbroken series of trip/compare briefing dispatch (send) errors started, or `null` if no dispatch error streak is active. Tracks send failures separately from weather data availability. Gap threshold: 26 hours (briefings run 1–2 times daily per user, so a 2-hour threshold would mask single failures). |
| briefing_health.briefing_dispatch_errors_recent_count | int (Issue #1629) | Count of briefing dispatch errors in the last 24 hours (recorded in `users/<uid>/diagnostics/briefing_dispatch_failures.jsonl`). |
| briefing_health.alert_anchor_rejected_streak_since | string \| null (Issue #1661) | ISO-8601 UTC timestamp when the current unbroken series of **rejected deviation-alert anchors** started, or `null` if no streak is active. An anchor is rejected when it describes a different calendar day than today (`wrong_day`), is older than the 26 h fallback limit (`too_old`), or is missing entirely while the trip is already running (`missing`) — in each case the deviation guard has no valid comparison point and stays silent. Gap threshold: **60 minutes** (the alert check runs every 15 minutes, so an hour without a further rejection ends the series; the 26 h threshold used for briefings would keep the same fault invisible for days). |
| briefing_health.alert_anchor_rejected_recent_count | int (Issue #1661) | Count of rejected deviation-alert anchors in the last 24 hours (recorded in `users/<uid>/diagnostics/alert_anchor_rejected.jsonl`). Only the timestamp is decoded on the Go side — neither the trip id nor the rejection reason leaves the Python core (#252). |
| briefing_health.track_resolution_failure_streak_since | string \| null (Issue #2073 Scheibe 2) | ISO-8601 UTC timestamp when the current unbroken series of failed GPX track resolutions started, or `null` if no streak is active — exactly like the `provider_error_*`/`alert_anchor_rejected_*` neighbours above, so a monitor tests for `null`. (The Go helper `analyzeTrackResolutionFailures` returns the empty string internally for "no streak"; the handler does not put that into the response map, so the wire format carries `null` — measured on staging 2026-08-22 at `c38e35cc`.) A failure is written when `resolve_stage_track_km` finds no candidate within tolerance, finds several candidates that disagree on the distance, or the stage's already-stored distances turn out implausible (recorded in `users/<uid>/diagnostics/track_resolution_failures.jsonl`, written only on the dispatch path, not on preview). Gap threshold: **26 hours** — deliberately not the 60-minute threshold of the alert-anchor twin, because the Python writer damps its lines: resolution failures (`no_candidate_within_tolerance`, `ambiguous_result`) to at most one line per stage and process, so the next line only arrives with the following daily briefing/deploy cycle; `implausible_measurement` (since Issue #2218 C5-47) to at most one line per (user, trip, stage) and **12 hours** — 12 h < 26 h, so that streak never lapses while the stage stays implausible. The damping only starts after the line was actually written; if writing fails, the next run retries. A process restart allows at most one extra line per stage. |
| briefing_health.corrupt_briefings_total | int (Issue #2286) | Sum of corrupt/unloadable files in all users' `briefings/` folders (trips **and** compare presets) from the last scanner run, summed over all users. Addition only — `corrupt_trips_total`/`corrupt_trips_last_run_at` stay unchanged. |
| briefing_health.corrupt_briefings_by_kind | object (Issue #2286) | `{"trip": n, "vergleich": n, "unbekannt": n}` — breakdown of `corrupt_briefings_total` by kind. Unparseable files count as `vergleich` only if the raw text contains `"kind": "vergleich"`, else `unbekannt`; structurally broken compare presets count as `vergleich`. Legacy `corrupt_trips.json` without `by_kind` counts as `unbekannt`. **Only counts** — no user IDs, no filenames (#252). |
| briefing_health.track_resolution_failures_recent_count | int (Issue #2073 Scheibe 2) | Count of failed track resolutions in the last 24 hours, summed over all users. Only the timestamp is decoded on the Go side — neither trip id, stage id, reason nor detail leaves the Python core (#252). |
| enrichment_health | object (Issue #1581, ADR-0018, ADR-0047 Addendum) | Raw call outcomes for degradable **enrichment** paths (thunder direct sources, radar nowcast, SNOWGRID snow depth, since #2218 the alert-check weather fetch `alert_fetch` with per-unit `failed_units`, and since #2030 the forecast capture `forecast_capture` — a diagnostic path, not a provider fallback, but degradable in the same way) — a top-level sibling of `briefing_health`, never nested inside it, because an enrichment outage is explicitly not a briefing outage (`coreBriefingSources` stays unchanged). One key per path that has been called at least once; a path never called does not appear (no fabricated failure). No streak/threshold decision is made in Go — `check-gregor20.sh` forms `now − last_success_at` itself, exactly like `warn_service_health`. |
| enrichment_health.\<path\>.last_attempt_at | string \| null | ISO-8601 UTC timestamp of the most recent call attempt for this path (`thunder`, `thunder_additive`, `radar_nowcast`, `snowgrid`, `forecast_capture`, `alert_fetch`), regardless of outcome — including `self_throttled`, so a growing gap to `last_success_at` is externally visible. |
| enrichment_health.\<path\>.last_success_at | string \| null | ISO-8601 UTC timestamp of the most recent outcome `"ok"`. A served-through-fallback call does **not** update this field, even though it delivered values — booking it as success would keep this timestamp fresh through a multi-day degradation and hide the exact state ADR-0018 wants visible. |
| enrichment_health.\<path\>.last_fallback_at | string \| null | ISO-8601 UTC timestamp of the most recent outcome `"fallback"` (thunder: named substitute source, ADR-0047; radar: an HTTP error status from the GeoSphere INCA nowcast call that still yields frames from another source — since Issue #1658 Scheibe S2, 2026-08-23; before that fix the same case was mis-booked as `"ok"` because `fetch_nowcast()` swallowed the error status instead of raising it, see ADR-0018. Since Issue #2218 C5-37 an **empty** INCA answer — no timeseries or no data points — is booked as `"fallback"` too, with a WARN log line; dry weather is not affected, it yields zero-precipitation frames, never an empty answer. The offline fixture mode stays silent). |
| enrichment_health.\<path\>.failed_units | string[] (Issue #2218 Scheibe B) | Units (`<user_id>/<trip_id>` for trips, `<user_id>/<preset_id>/<location_id>` for compare) whose **latest** journal line for this path is `"unavailable"` — a later `"ok"` of the same unit removes it. Newest first, at most 20 entries; `[]` when none. Used by the `alert_fetch` path (weather fetch of the alert checks: trip Δ check, trip radar nowcast since #2218 C5-02c, compare alert check); `RadarDeadlineExceeded` books nothing; a throttled or data-less radar result books neither `ok` nor `unavailable`. |
| enrichment_health.\<path\>.last_fallback_detail | string \| null | The named substitute source (e.g. `eu_direct`) of the most recent `"fallback"` outcome — the youngest fallback wins, including its own detail if empty, decided by timestamp not file position (Issue #1647, AC-1). `null` without a fallback line. `check-gregor20.sh` block `2e-e` names this source in its alert text. |
| enrichment_health.\<path\>.self_throttled | bool | `true` if the journal contains at least one `"self_throttled"` outcome for this path — the call was skipped by our own budget gate rather than failing against the remote source. |
| enrichment_health.journal_read_error | bool (present only on error) | `true` when `data/diagnostics/enrichment_calls.jsonl` or its rotated predecessor `enrichment_calls.jsonl.1` (rotation at 8 MiB, #2883; both generations are evaluated together) exists but could not be read (e.g. path is a directory) — our own fault, distinct from a missing journal (fresh deploy, silently empty map). |
| tier_request_health | object (Issue #1555) | Privacy-safe aggregate of open tier-change requests (`POST /api/auth/tier-change-request`, Issue #1071) across ALL users. Purely numeric — no `user_id`, `display_name` or e-mail ever appears here (#252), independent of the token gate added in #2155 S2. A request counts as **done** when `requested_tier` is empty OR equals the effective `tier`; only otherwise it is **open**. |
| tier_request_health.open_count | int | Number of currently open tier-change requests across all users. `0` when none are pending. |
| tier_request_health.unnotified_count | int | Issue #2436 — Number of open requests for which the operator was NOT notified (`requested_notified_at` missing). Count only, no identifiers. |
| tier_request_health.po_mail_configured | bool | Issue #2436 — `true` only if both `PO_EMAIL` and `SMTP_HOST` are set; `false` means tier requests cannot reach the operator. |
| tier_request_health.oldest_open_age_hours | float | Age in hours of the **oldest** open request (from its `requested_at`); `0.0` when `open_count` is 0 or no open request carries a `requested_at`. Raw hours only — the 7-day overdue threshold is evaluated by the external monitor (`check-gregor20.sh`), not here. |

**Error Responses:**

| Status | Body | Scenario |
|--------|------|----------|
| 401 | `{"error":"unauthorized"}` | Missing/wrong/empty `X-GZ-Status-Token` header, or `GZ_STATUS_TOKEN` not configured server-side (fail-closed), even with a valid session cookie (#2155 S2) |
| 503 | `{"error":"scheduler_unavailable"}` | Scheduler process not reachable |

### GET /api/scheduler/status/me (Issue #2155 S2, ADR-0079)

Session-authenticated counterpart to `GET /api/scheduler/status`, used by the account
page. Returns only the calling user's own run status for job `trip_reports_hourly` —
never the global fan-out aggregate, never another user's data.

**Auth:** normal session cookie via `AuthMiddleware` — not on the public allowlist, not
token-gated. No session → 401.

**Response 200:**

```json
{
  "jobs": [
    {
      "id": "trip_reports_hourly",
      "name": "Trip Reports (hourly check)",
      "next_run": "2026-09-28T09:00:00Z",
      "last_run": {
        "time": "2026-09-28T08:00:00Z",
        "status": "ok",
        "error": ""
      }
    }
  ]
}
```

`next_run` is resolved the same way as in `Status()` (shared cron-entry lookup, no
second code path). `last_run` comes from a per-`(jobID, userID)` getter on
`userRunState`, returned by value — never the global fan-out record, so the response
never leaks another user's error text. No recorded run for the caller yet →
`"last_run": null` (a valid state, not an error).

**Error Responses:**

| Status | Body | Scenario |
|--------|------|----------|
| 401 | `{"error":"unauthorized"}` | No session cookie |

---

### 0.7) Abruf-Kontingent für interaktive Auslöser (Issue #2961, ADR-0117, seit 2026-11-13)

Spec: `docs/specs/modules/security_haertung_2026_11_abruf_kontingent_interaktiv.md`.
Sofortvergleich, Etappenwetter, SMS-Vorschau, Alarm-Vorschau (Trip und Ortsvergleich) und
`GET /api/forecast` buchen das Open-Meteo-Tageskontingent mit der Priorität `user_interactive`:
je Nutzer höchstens 1500 Einheiten am Tag (fest, Nachtrag der Fix-Runde), global nur bis 70 % der
Tagesmenge (6300 von 9000). **Nachtrag:** Handversand (`POST /api/briefings/{id}/send`,
`/api/trips/{id}/send`, `/api/compare/presets/{id}/send`) und Antwort-Befehle aller Kanäle buchen
`user_manual`: je Nutzer 1500 Einheiten, global nur bis 90 % (8100); ein Versand bucht beim ersten
Abruf seine ganze Obergrenze und wird abgelehnt, bevor etwas abgerufen oder zugestellt wird, wenn
sie nicht mehr passt (ungenutzter Rest wird erstattet). Nur der Zeitplan-Versand bucht
`user_briefing`. Cache-Treffer buchen nichts und werden auch bei erschöpftem Kontingent geliefert.
`GET /api/forecast` ist je Nutzer gebremst wie die übrigen Abrufwege (60 je Minute, Variante
`rate_limit_exceeded_abruf`, höchstens 4 gleichzeitig).

| Route | Status | `code` / Feld | Fall |
|---|---|---|---|
| `GET /api/compare` | 200 | je Ort `error` (übersetzter Text) und **neu** `error_code: "abruf_kontingent_erschoepft"` (sonst `null`) | Kontingent erschöpft, Ort nicht im Cache; andere Orte liefern Daten |
| `GET /api/compare` | 429 | `abruf_kontingent_erschoepft` (Python-Fehlerform `{"detail","code"}`), Header `Retry-After` (Sekunden bis UTC-Mitternacht) | kein einziger Ort lieferbar, weil das Kontingent erschöpft ist |
| `GET /api/compare` | 422 | `vergleich_parameter_ungueltig` | `forecast_hours` außerhalb 1–96, `time_window_start`/`time_window_end` außerhalb 0–23 oder `target_date` nicht `YYYY-MM-DD`; kein Abruf |
| `GET /api/compare` | 422 | `limit_exceeded` (Text `fach.fehler.limit_exceeded_orte_vergleich`), Zusatzfelder `limit`, `current` | mehr verschiedene Orte (`*` = alle gespeicherten) als die Orte-Quote des Tarifs (10/50/200); Admins und `GZ_QUOTA_EXEMPT_USER_IDS` frei; Prüfung in Go vor dem Core |
| `GET /api/trips/{id}/stages/weather` | 200 | **neu, nur bei Teilausfall:** `hinweis` (übersetzter Text), `gedrosselt` (Liste der Etappen-IDs, deren Ergebnis `null` ist) | einzelne Abschnitte vom Kontingent abgelehnt; eine solche Etappe wird nicht aus Teildaten bewertet |
| `GET /api/trips/{id}/stages/weather` | 429 | `abruf_kontingent_erschoepft`, `Retry-After` (Go reicht den Header durch) | keine Etappe lieferbar |
| `GET /api/preview/{trip_id}/sms`, `POST /api/trips/{id}/alert-preview`, `POST /api/briefings/{id}/alert-preview` | 429 | `abruf_kontingent_erschoepft`, `Retry-After` | mindestens ein Abruf der Vorschau vom Kontingent abgelehnt (keine still unvollständige Vorschau) |
| `POST /api/_internal/forecast-budget/reserve` | 200 | `priority=user_interactive` zulässig | Go-Vorhersage bucht seit ADR-0117 interaktiv |
| `POST /api/briefings/{id}/send` (und Alt-Routen) | 429 | `kontingent_erschoepft` (Text `versand.ergebnis.kontingent_erschoepft`, Form `{"detail","code"}`), `Retry-After` | manuelles Tageskontingent reicht für diesen Versand nicht; nichts abgerufen, nichts zugestellt |
| Antwort-Befehle (Telegram, E-Mail, SMS, Premium-SMS) | — | Antworttext `inbound.antwort.kontingent.*` | dasselbe für Befehle; Kurzform-Kanäle englisch, unter 160 Zeichen |

**Statusfelder (additiv):** `GET /api/scheduler/status` → `forecast_budget` trägt
`interactive_calls_today` (int), `interactive_budget` (int, 6300) und `interactive_throttled`
(bool, Tageszähler hat die interaktive Obergrenze erreicht), dazu `manual_calls_today`,
`manual_budget` (8100) und `manual_throttled`; `throttle_level` ist unverändert.
`GET /api/admin/users` → `AdminUser.open_meteo_interactive_calls_today` und
`open_meteo_manual_calls_today` (int).
Zählerdateien: global zusätzlich `interactive_calls: {"openmeteo": n}`, je Nutzer
`interactive: {"openmeteo": n}` und `interactive_warned` (bool, eine Warnzeile je Tag);
`manual_calls` bzw. `manual` analog für `user_manual`.

### Admin-API Nutzerverwaltung (Issue #2155 S3, ADR-0080)

Alle drei Routen: ohne Session 401, ohne Admin 403 `{"error":"forbidden"}`.

**`GET /api/admin/users`** -> 200 `{"users":[AdminUser]}`. `AdminUser` (alle Felder immer
vorhanden, kein `omitempty`): `id`, `email`, `display_name`, `tier`, `requested_tier`,
`requested_at`, `email_verified_at`, `created_at`, `disabled` (bool), `is_test_user` (bool),
`last_trip_report_run` (`{"time","status","error"}` oder `null`), `open_meteo_calls_today`
(int, heutiger Open-Meteo-Verbrauch des Nutzers, UTC-Tag; 0 bei fehlender/kaputter/gestriger
Zaehlerdatei, #2475), `open_meteo_interactive_calls_today` (int, davon interaktiv; ADR-0117, #2961), `open_meteo_manual_calls_today` (int, davon Handversand/Befehle). Nie `password_hash`,
Passkey- oder Token-/Code-Felder.

**`PUT /api/admin/users/{id}/tier`**, Body `{"tier":"free|standard|premium"}` -> 200 mit
`AdminUser`. Setzt `tier` und loescht `requested_tier` und `requested_at`. 400 bei ungueltigem
Tier (`{"error":"invalid_tier"}`) bzw. JSON (`{"error":"invalid_request"}`), 404
`{"error":"not_found"}` bei unbekannter oder ungueltiger ID, 500 `{"error":"store_error"}`.

**`PUT /api/admin/users/{id}/disabled`**, Body `{"disabled":true|false}` -> 200 mit
`AdminUser`. Sperren setzt das Flag und leert danach alle Sitzungen des Kontos. 400
`{"error":"invalid_request"}` bei fehlendem `disabled`/ungueltigem JSON, 404 unbekannt,
409 `{"error":"cannot_disable_self"}` bei Selbstsperre, 500 wenn das Leeren der Sitzungen
scheitert (Flag bleibt gesetzt, Wiederholung idempotent).

**Login-Verweigerung:** Auf allen Wegen der Session-Ausgabe 403 `{"error":"account_disabled"}`
fuer gesperrte Konten (nach erfolgreicher Credential-Pruefung; falsches Passwort bleibt 401).

### Admin-Einladungslinks (Issue #2519, ADR-0084)

Persistenz: globale Datei `data/invites.json`, nur der SHA-256-Hash des Tokens, nie Klartext.
Die Admin-Routen: ohne Session 401, ohne Admin 403 `{"error":"forbidden"}`.

**`AdminInvite`** (alle Felder immer vorhanden): `id`, `tier`, `note`, `status`
(`open|used|revoked`), `created_at`, `created_by`, `used_by` (Benutzername oder `""`),
`used_at`/`revoked_at` (Zeitstempel oder `null`). Nie Token oder `token_hash`.

**`POST /api/admin/invites`**, Body `{"tier":"free|standard|premium","note":"<=200 Zeichen"}`
-> 201 `{"invite":AdminInvite,"link":"<PublicHost>/register?invite=<token>"}`; der Link steht NUR in
dieser Antwort. 400 `invalid_tier` / `note_too_long` / `invalid_request`, nichts wird gespeichert.

**`GET /api/admin/invites`** -> 200 `{"invites":[AdminInvite]}`, neueste zuerst.

**`POST /api/admin/invites/{id}/revoke`** -> 200 `AdminInvite`; 404 `not_found`, 409
`invite_used` bei benutzter Einladung (bereits widerrufene: 200, unveraendert).

**`POST /api/auth/invite/check`**, Body `{"token":"..."}` (öffentlich, 30/h/IP; Token nie in der URL wegen Access-Log) -> 200 `{"tier":"..."}` bei offener
Einladung, sonst 404 `{"error":"invite_invalid"}` (keine Unterscheidung benutzt/widerrufen/unbekannt).

**`POST /api/auth/register`** nimmt optional `invite` (Token). Gesetzt und ungültig -> 400
`{"error":"invite_invalid"}`, kein Konto. Reihenfolge: alle Validierungen (inkl. `email_taken`)
vor der Einlösung; bei Erfolg `Tier=<Level der Einladung>`, `requested_tier` leer, E-Mail-Bestätigung
bleibt Pflicht. Ohne `invite` unverändert (Level Free).

---

## 13) Forecast Query Endpoint (Epic #134)

Client-side forecast fetch for dashboard weather display (non-blocking).

**Handler:** Proxies to Python weather provider | **Routing:** `internal/router/router.go`

### GET /api/forecast

Fetches normalized weather forecast for a given coordinate.

**Query Parameters:**

| Param | Type | Required | Description |
|-------|------|----------|-------------|
| lat | float | yes | Latitude (-90 to 90) |
| lon | float | yes | Longitude (-180 to 180) |
| hours | integer | no | Forecast range in hours (default: 24) |

**Response 200:**

```json
{
  "meta": {
    "provider": "GEOSPHERE",
    "model": "INCA-LC",
    "run": "2026-05-09T06:00:00Z",
    "grid_res_km": 1,
    "interp": "point_grid"
  },
  "data": [
    {
      "ts": "2026-05-09T12:00:00Z",
      "t2m_c": 18.5,
      "wind10m_kmh": 22.0,
      "gust_kmh": 38.0,
      "precip_1h_mm": 0.4,
      "cloud_total_pct": 85,
      "symbol": "lightrain",
      "humidity_pct": 78,
      "dewpoint_c": 17.0
    }
  ]
}
```

**Error Responses:**

| Status | Body | Scenario |
|--------|------|----------|
| 400 | `{"error":"invalid_coords"}` | lat/lon out of range or missing |
| 401 | `unauthorized`, `detail` `"authentication required"` (technisch, seit #2677 im Fehlerobjekt) | Kein Nutzerkontext (Issue #2391 — geprüft VOR Parametervalidierung, damit die Kontingent-Reservierung nie auf ein leeres/fremdes Konto bucht) |
| 429 | `budget_exceeded`, `detail` `"daily forecast budget exhausted for this user"` (Fehlerobjekt, #2677), Header `Retry-After` (Sekunden, 1..86400 geklemmt) | Tageskontingent des Nutzers erschöpft (Issue #2391, ADR-0076) |
| 503 | `{"error":"provider_unavailable"}` | Weather provider API unreachable |

**Note (Issue #2391, ADR-0076):** Vor dem eigentlichen Abruf reserviert der Go-Handler das
Tageskontingent beim Python-Core über den neuen internen Endpunkt `POST
/api/_internal/forecast-budget/reserve?user_id=...&priority=user_interactive` (seit ADR-0117/#2961; vorher `polling`; `api/routers/internal.py`,
Section 23-Muster — kein Go-Proxy, `X-GZ-Core-Auth`-geschützt). Antwort `{"allowed": bool,
"retry_after_s"?: int}` — `retry_after_s` ist nur bei `allowed: false` gesetzt. Ein Erfolg bucht
2 Einheiten (ein Forecast-Abruf kostet Vorhersage- **und** UV-Abruf) gegen dieselbe
`ForecastBudgetGate`-Zählung wie der reguläre Python-Pfad. Ist der Core nicht erreichbar oder
antwortet fehlerhaft, gilt **fail-open** (Abruf läuft durch, WARNING-Log) — unverändertes
Verhalten wie vor #2391.

---

## 14) Trip-Reports Trigger Endpoint (Epic #134)

Manually triggers briefing generation for immediate test/delivery.

**Handler:** `internal/handler/scheduler_status.go` | **Routing:** `internal/router/router.go`

### POST /api/scheduler/trip-reports

> **Nur Admin (Issue #2155 S1, ADR-0078):** über die Go-API nur für Nutzer, deren
> Kennung in `GZ_ADMIN_USER_IDS` steht; sonst 403 `{"error":"forbidden"}` (ohne
> Sitzung weiterhin 401). Der Cron-Scheduler ruft den Python-Core direkt und ist
> nicht betroffen. Einzel-Trip-Versand für jeden Nutzer: `POST /api/trips/{id}/send`.

Enqueues immediate trip report (morning/evening/alert) generation and send for active trip.

**Request Body:** `{}` (empty, report type inferred from scheduler config)

**Response 202 (Accepted):**

```json
{
  "message": "Trip report enqueued",
  "job_id": "trip-reports-1234",
  "report_type": "evening"
}
```

**Error Responses:**

| Status | Body | Scenario |
|--------|------|----------|
| 400 | `{"error":"no_active_trip"}` | No trip with today's stage found |
| 503 | `{"error":"scheduler_unavailable"}` | Scheduler not available |

**Python-Core response (Cron path, `POST /api/scheduler/trip-reports?user_id=…`, since #766/#1405 S4b):**

```json
{"status": "partial", "count": 1, "failed": 0, "notice_failed": 1, "duration_s": 0.42}
```

`failed` = missed briefings (incl. failed catch-up deliveries, #1405 S4b). `notice_failed` =
failed companion notices (Telegram "Briefing unvollständig", service error mail for SMS-only
trips) while the briefing itself **was delivered** — not counted as `failed`, `failed_channels`
untouched (ADR-0086). `status` is `"partial"` when `failed > 0` or `notice_failed > 0`; Go books
`failed > 0` as `error`, otherwise `partial` as `last_run.status = "partial"`.

---

## 14.5) Manual Test-Briefing Send Endpoint (Issue #695, Bug #716)

Sends an immediate test briefing for a specific trip via the user's configured email.

**Handler:** `api/routers/scheduler.py` | **Route:** `POST /api/trips/{trip_id}/send`

### POST /api/trips/{trip_id}/send

Triggers immediate test briefing send for one trip. Returns success/failure based on whether stage data exists for the target date.

**Query Parameters:**
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `user_id` | string | yes | User identifier (multi-tenant scoping) — seit Issue #2151 Scheibe A Pflicht statt Default |
| `report_type` | string | no (default `"evening"`) | `"morning"` (today's stages) or `"evening"` (tomorrow's stages) |

**Response 200 (Success):**

```json
{
  "status": "ok",
  "trip_id": "gr20-2026",
  "report_type": "evening",
  "sent": true
}
```

Seit Issue #1405 S1 (ADR-0086) sind `status` und `sent` aus dem Versand-Ergebnis abgeleitet (`"sent": outcome == "sent"`, `"status": "ok"` nur bei `sent`, sonst das Ergebnis selbst). Für alle bekannten Ergebnisse ist die Antwort unverändert — die Nicht-`sent`-Fälle enden vorher in 422/409. Das Frontend wertet nur den HTTP-Status aus (`sendOutcome.ts`).

**Error Responses:**

| Status | Scenario | Detail |
|--------|----------|--------|
| 422 | Missing or empty `user_id` query parameter (Issue #2151 Scheibe A) | FastAPI validation error — `user_id` ist Pflicht |
| 404 | Trip `trip_id` not found for user | `"Trip {trip_id} not found"` |
| 409 | Another send for the same `(user_id, trip_id, report_type)` is already in progress (Issue #1756) | `"Versand für {report_type} läuft bereits — bitte warten"` |
| 422 | SMTP not configured for user (Issue #474) | `"SMTP not configured for this user"` |
| 422 | No stages for target date (Bug #716 — AC-1) | `"Kein Briefing für {report_type} — keine Etappendaten für das aktuelle Datum"` |
| 422 | Invalid `report_type` | `"Invalid report_type: {value}"` |

**Idempotenz (Issue #1756):** Ein zweiter Aufruf für denselben `(user_id, trip_id, report_type)`-Schlüssel während ein erster Versand noch läuft (z. B. wiederholter Klick nach vorzeitigem Proxy-Timeout) wird mit HTTP 409 abgewiesen statt einen zweiten echten Versand auszulösen. Der Lock ist prozesslokal (`threading.Lock`, In-Memory), keine Persistenz; seit Issue #2124 liegt das Register im geteilten Modul `src/services/send_lock.py` (Trip und Ortsvergleich, Schlüssel enthält `user_id`). Der Go-Proxy reicht den Upstream-Request per `context.WithoutCancel` weiter (Client-Abbruch stoppt den Versand nicht); nginx `proxy_read_timeout` 330 s (henemm-infra) liegt über dem Proxy-Timeout. Das Frontend klassifiziert Antworten in `$lib/utils/sendOutcome.ts` (502/503/504/Netzfehler = „Ergebnis unklar — nicht erneut senden“, 409 = „Versand läuft bereits“). Der Go-Proxy (`SendTripReportProxyHandler`) hat außerdem einen auf 300s (vorher 120s) angehobenen Timeout, da der reguläre Erfolgsfall durch den vollständigen Mehrtages-Ausblick 3–4 Minuten dauern kann.

**Multi-Tenant Behavior:**
- `user_id` query parameter determines which user's data (trip, email config) is used
- Trip must exist in `data/users/{user_id}/briefings/` directory (seit ADR-0023 / #1250 S7a; `trips/` ist toter Bestand, Issue #1708)
- Email sent to `settings.mail_to` for that user (set via `/api/auth/profile`)
- `user_id` is a mandatory query parameter (HTTP 422 if missing/empty, see table above, Issue #2151
  Scheibe A) — there is no implicit default anymore. The account named `default` remains a valid,
  explicitly-passable value (`?user_id=default`), it is simply never assumed silently
  (2026-09-19, Issue #2151 Scheibe C).

**Bug #716 Fix (2026-06-10):**
- Prior: silent failure (HTTP 200 even when no email sent) when stages missing for target date
- Now: explicit HTTP 422 with descriptive error message in `detail` field (AC-1)
- Frontend reads `detail` field and displays in error toast (AC-4, `frontend/src/routes/trips/[id]/+page.svelte`)

---

## 14.6) Alert-Checks Trigger Endpoint (Issue #1447 Scheibe S1)

Triggers `TripAlertService.check_all_trips()` for one user. Called by the Go
scheduler every 30 minutes. Since Issue #1447 (S1), the run is bounded by a
hard time budget (`ALERT_RUN_DEADLINE_SECONDS`, seit #2261 A-2 S1 180.0 s, `src/services/trip_alert.py`)
— under the 300s budget (formerly 120s) the Go scheduler's shared `http.Client` waits per user
before aborting the request. The response now reflects whether the run
completed fully or was cut off by that budget.

**Handler:** `api/routers/scheduler.py::trigger_alert_checks`

### POST /api/scheduler/alert-checks

> **Nur Admin (Issue #2155 S1, ADR-0078):** über die Go-API nur für Nutzer, deren
> Kennung in `GZ_ADMIN_USER_IDS` steht; sonst 403 `{"error":"forbidden"}` (ohne
> Sitzung weiterhin 401). Gilt ebenso für `POST /api/scheduler/inbound-commands`
> und — seit Issue #2218 Scheibe C (C5-02a) — für die vier übrigen Alarm-Trigger
> `POST /api/scheduler/radar-alert-checks`, `/compare-alert-checks` und
> `/compare-radar-alert-checks` (Proxy an den gleichnamigen Python-Pfad;
> `/compare-official-alert-checks` ist seit Issue #2286 entfallen). Ein Admin-Trigger läuft über **alle** Nutzer und kann
> echte Alarme versenden — auf Prod nicht als Test auslösen.
> Der Cron-Scheduler ruft den Python-Core direkt und ist nicht betroffen.

**Query Parameters:**
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `user_id` | string | yes | User identifier (multi-tenant scoping) |

**Response 200 — full run:**

```json
{
  "status": "ok",
  "count": 2,
  "checked": 5,
  "skipped": 0,
  "duration_s": 1.34
}
```

**Response 200 — run aborted by the time budget:**

```json
{
  "status": "partial",
  "count": 1,
  "checked": 3,
  "skipped": 2,
  "duration_s": 90.02,
  "reason": "deadline"
}
```

| Field | Type | Description |
|-------|------|-------------|
| `status` | string | `"ok"` (full run) or `"partial"` (deadline hit) |
| `count` | int | Alerts actually sent (`AlertCheckRunResult.alerts_sent`) |
| `checked` | int | Trips actually checked before the run ended |
| `skipped` | int | Trips not reached because the deadline was hit (0 on a full run) |
| `duration_s` | float | Actual wall-clock runtime of this run |
| `reason` | string | Present only when `status: "partial"` — currently always `"deadline"` |
| `skipped_ids` | string[] | Trip-IDs, die der Lauf nicht mehr erreicht hat (Seit #2261 A-2 S1; `skipped` ist deren Anzahl). Leer bei vollem Lauf. |
| `failed` | int | Trips, bei denen die Prüfung mit einer Ausnahme endete (Seit #2217; gilt auch für `radar-alert-checks`, `compare-radar-alert-checks`). Die Ausnahme reißt die folgenden Trips nicht mehr mit; sie wird mit Trip-/Preset-ID und Stacktrace geloggt (`report_unit_failure`, `src/services/alert_check_state.py`). `RadarDeadlineExceeded` bricht den Lauf weiterhin ab (`status: "partial"`). `compare-alert-checks` meldet `failed` ebenso — seit Issue #2286 inklusive des amtlichen Teils (vormals eigener Endpoint `compare-official-alert-checks`, entfallen): beide Teile laufen nacheinander in je eigenem try-Block, `count`/`failed`/`duration_s` werden summiert, `checked` ist die Zahl geprüfter Presets (Maximum der Teile); wirft ein Teil, zählt das als `failed += 1`, der andere läuft trotzdem. |
| `notice_failed` | int | Seit #1405 S4b, **nur `compare-alert-checks`**: gescheiterte Begleit-Hinweise („Alarm unvollständig" per Telegram) bei **zugestelltem** Ortsvergleich-Änderungsalarm — nur dieser Alarm fächert Telegram in mehrere Sprechblasen auf; `alert-checks`, `radar-alert-checks` und `compare-radar-alert-checks` senden genau eine Nachricht und tragen das Feld nicht. Getrennt von `failed`: `failed_channels`, Retry-Backoff und Throttle bleiben unberührt (ADR-0086). `notice_failed > 0` ⇒ `status: "partial"` (ohne `reason`); Go verbucht das als `last_run.status = "partial"`, nicht als `error`. |

**Seit #1405 S4b (2026-10-26):** `compare-alert-checks` meldet bei `failed > 0` den `status: "partial"` (vorher fest `"ok"`); ebenso bei `notice_failed > 0`. Go wertet `failed > 0` als `error`, `partial` ohne `failed` als `partial`.

**Seit #2217 (2026-10-07):** Stapelläufe sind abgeschottet — Alarmläufe (Trip-Radar, `check_all_trips`, drei Ortsvergleich-Alarmläufe) und der Briefing-Sammellauf (Fälligkeits-/Filterprüfung Trip, Zonenbestimmung/Auto-Pause Ortsvergleich) zählen Ausnahmen einzelner Trips/Presets in `failed`, statt abzubrechen. Der Fairness-Stempel wird vor der Prüfung gesetzt; `skip_next` bleibt bei einer Ausnahme unverbraucht. Go-Scheduler: eine Panic in `recordRun`/`callUserWithBudget` wird als Fehler `panic in <jobID>` erfasst und der Job-Lock freigegeben.

**Seit #2261 A-2 S1 (2026-10-05):** Die Zeitgrenze des Laufs beträgt 180 s
(vorher 90 s; unter dem Go-Wartebudget von 300 s). Die Trips werden in fairer
Reihenfolge geprüft — am längsten ungeprüft zuerst, Trip-ID als Tie-Break —,
damit bei knapper Zeit nicht immer dieselben Trips hinten herausfallen. Status
`"partial"` erscheint nur, wenn die Zeitgrenze tatsächlich erreicht wurde. Die
nicht erreichten Trips stehen in `skipped_ids` und im WARNING-Log. Zeitpunkt der
letzten Prüfung je Trip: `data/users/<user_id>/alert_last_checked.json`
(Max-Merge, gelöschte Trips werden entfernt, fail-open;
`src/services/alert_check_state.py`).

**Resolved by Scheibe S2a (Issue #1447):** the limitation described below no
longer applies — `internal/scheduler/scheduler.go::triggerEndpointForUser`
now also evaluates `status`. A `"partial"` response (without `failed`) is
classified as a `partialRunError` and recorded as `Status: "partial"` in
`/api/scheduler/status` (see §12). S2a additionally adds a per-job
overlap-skip guard covering all nine scheduler jobs, not just
`alert_checks` — see §12 for the `jobs[].overlap` field. Kept below for
historical context (S1 was written and shipped before S2a).

**Known limitation of S1 alone (superseded by S2a, see above):** the Go
scheduler (`internal/scheduler/scheduler.go`) only evaluates the `failed`
field of this response, which this endpoint never sets. A `"partial"`
response therefore still records as `Status: "ok"` in
`/api/scheduler/status` — the Go-side evaluation of `status`/`reason` is
Scheibe S2 (separate spec), not part of S1. Until then, the WARNING/INFO
log lines from `configure_logging()` (see below) are the only visible
signal of a deadline abort.

**Root-Logger configuration (Issue #1447 Teil B):** `api/main.py::configure_logging()`
now configures the Python-Core root logger at import time (previously
unconfigured — every `logger.info`/`.warning` call from `src/` was silently
dropped). Minimum visible level is controlled via the `GZ_LOG_LEVEL`
environment variable (default `INFO`); format includes timestamp, level and
module name. Does not affect uvicorn's own `uvicorn`/`uvicorn.error`/
`uvicorn.access` loggers (configured separately by uvicorn, `propagate=False`).

**Side effect and mitigation (Adversary finding F001):** activating the root
logger also makes third-party library INFO/DEBUG lines visible. `httpx`
logs the full request URL on every call, and the Telegram Bot API encodes
the access token as a URL path segment (`.../bot{token}/sendMessage`) — the
Telegram bot token would otherwise have leaked in cleartext into the process
log (`journalctl -u gregor-python`) on every alert and every briefing.
`configure_logging()` therefore pins `httpx` and `httpcore` to `WARNING`
unconditionally, regardless of `GZ_LOG_LEVEL` (including `DEBUG`). Covered by
`tests/unit/test_logging_configuration.py` (real Telegram API call against a
local test socket, asserts a placeholder token never appears in captured log
output).

---

## 15) Metric Catalog Endpoint (Issue #435)

Provides metadata about available weather metrics, including per-metric format modes.

**Handler:** `api/routers/config.py` | **Routing:** `internal/router/router.go`

### GET /api/metrics

Returns catalog of all available weather metrics with format mode options and defaults.

**Antwortform (Korrektur 2026-09-09, #2236 B2-36):** ein Objekt, dessen Schluessel die
Katalog-Kategorien sind (`temperature` · `wind` · `precipitation` · `atmosphere` · `winter`, aus
`MetricDefinition.category`), je Kategorie eine Liste von Metrik-Eintraegen. Es gibt **kein**
umhuellendes `metrics`-Feld — `metrics[]` in der Feldtabelle unten steht fuer „ein Eintrag in einer
dieser Listen". Das fruehere Beispiel (`{"metrics": [...]}` mit `name`) beschrieb eine Form, die
der Code nie gesendet hat.

**Response 200:**

```json
{
  "temperature": [
    {
      "id": "temperature",
      "label": "Temperatur",
      "unit": "°C",
      "category": "temperature",
      "default_enabled": true,
      "trip_default_enabled": true,
      "trip_default_rank": 1,
      "has_friendly_format": false,
      "format_modes": ["raw"],
      "default_format_mode": "raw",
      "col_label": "Temp",
      "sms_code": "D",
      "decimals": 0,
      "cmp": "über",
      "change_alert_metric": "temperature_change",
      "aggregations": [
        {"id": "min", "label": "Minimum", "alert_metric": "temperature_min"},
        {"id": "max", "label": "Maximum", "alert_metric": "temperature_max"},
        {"id": "avg", "label": "Mittel", "alert_metric": null}
      ]
    }
  ],
  "wind": [
    {
      "id": "wind_direction",
      "label": "Windrichtung",
      "unit": "°",
      "category": "wind",
      "default_enabled": false,
      "trip_default_enabled": false,
      "trip_default_rank": null,
      "has_friendly_format": true,
      "format_modes": ["raw", "scale"],
      "default_format_mode": "scale",
      "col_label": "WDir",
      "sms_code": "WD",
      "decimals": null,
      "cmp": "",
      "change_alert_metric": null,
      "aggregations": [
        {"id": "avg", "label": "Mittel", "alert_metric": null}
      ]
    }
  ],
  "precipitation": ["..."],
  "atmosphere": ["..."],
  "winter": ["..."]
}
```

*(Beispiel gekuerzt; Werte aus einem echten Aufruf von `get_metrics()` am 2026-09-09.)*

**Field Definitions:**

| Field | Type | Description |
|-------|------|-------------|
| `<category>` | array | Liste der Metrik-Eintraege dieser Kategorie (nur waehlbare — Meta-Groessen wie `confidence` und `cape` (#1585) sind ausgefiltert). Die Antwort hat **kein** `metrics`-Feld; `metrics[]` in den folgenden Zeilen meint einen Eintrag dieser Listen (#2236 B2-36) |
| metrics[].id | string | Metric identifier (e.g., `wind_direction`, `cloud_total`) |
| metrics[].label | string | Deutscher Anzeigename (`MetricDefinition.label_de`, z. B. `Temperatur`). **Korrektur 2026-09-09 (#2236, B2-36):** das Feld heisst `label`, nicht `name` — `name` hat der Code nie gesendet |
| metrics[].label_de | string | **Neu #2662.** Deutscher Anzeigename, identisch mit `label` |
| metrics[].label_en | string | **Neu #2662.** Englischer Anzeigename (`MetricDefinition.label_en`, z. B. `Wind gusts`), nie leer; Quelle `metric_catalog._ENGLISH_NAMES` |
| metrics[].alert_label | string | **Neu #2662.** Deutsche Alarm-Kurzform (`MetricDefinition.alert_label`), `""` wenn keine eigene (Rückfall auf den vollen Namen) |
| metrics[].alert_label_en | string | **Neu #2662.** Englische Alarm-Kurzform (≤ 12 Zeichen, ADR-0042), `""` wenn keine eigene. Protokoll-Token (`sms_code`, `col_label`) bleiben unübersetzt |
| metrics[].unit | string | Unit of measurement (`display_unit`, sonst `unit`) |
| metrics[].threshold_unit | string | **Neu #2946.** Einheit der Ampel-Grenzwerte = Katalog-Speichereinheit (`MetricDefinition.unit`), z. B. Sichtweite `m` bei `unit` `km`. Ohne `display_unit` identisch mit `unit`. Wetter-Reiter nutzt es für Grünzeile, Untertitel, Erklärsatz |
| metrics[].category | string | Katalog-Kategorie, identisch mit dem umgebenden Schluessel |
| metrics[].default_enabled | bool | Vorbelegung fuer Orte/Abonnements (`build_default_display_config()`); fuer neue Trips gilt `trip_default_enabled` |
| metrics[].has_friendly_format | bool | Ob die Groesse eine Klartext-/Symbol-Darstellung kennt (`use_friendly_format`) |
| metrics[].col_label | string | Kurze Spaltenueberschrift fuer Tabellen (z. B. `Temp`, `WDir`) |
| metrics[].format_modes | string[] | Supported format modes for this metric (`raw`, `scale`, `simplified`, `symbol`) |
| metrics[].default_format_mode | string | Recommended default format mode (must be in `format_modes`) |
| metrics[].sms_format_capable | bool | **Neu #2422 S6 (2026-10-01).** `true`, wenn die Größe im SMS-/Premium-SMS-/Telegram-Kurzform-Kanal eine Roh/Einfach-Wahl kennt (Wolken `cloud_total`/`cloud_low`/`cloud_mid`/`cloud_high`; CAPE seit #2422 S6b gestrichen, da nicht wählbar). Quelle: `SMS_FORMAT_MODE_METRIC_IDS` (`src/app/metric_catalog.py`). Der Editor zeigt den Roh/Einfach-Umschalter im SMS-Reiter nur für diese Größen (`WeatherMetricsTab.svelte`, `types.ts`); Einfach-Stufen identisch zu den E-Mail-Bändern; Bestandsnutzer behalten den Default |
| *(nicht gesendet)* `selectable` | — | **Kein Antwortfeld** (Korrektur 2026-09-09, #2236 B2-36): `MetricDefinition.selectable` wirkt nur als Filter, whether this metric appears in the user-facing selector (Wizard/Editor). Backend internal metrics have `selectable=false`: `confidence` (Issue #710) and, since 2026-08-10, `cape` (Issue #1585, precedent-following the confidence pattern per ADR-0005) — these are never returned by `/api/metrics` but used internally for aggregation/forecast-hints resp. thunderstorm-level fusion (UI-Auswahl heißt heute Editor-Metrik-Auswahl, kein Wizard) |
| metrics[].trip_default_enabled | bool | **Neu Issue #1552.** Ob die Größe zur Vorbelegung eines **neu angelegten Trips** gehört — unabhängig von `default_enabled` (das weiterhin die Orte-/Abonnement-Konfiguration über `build_default_display_config()` versorgt; vor #1552 zeigte der Anlege-Dialog `default_enabled` als Vorbelegung an, während der Versand eines nie eingestellten Trips tatsächlich einem anderen Siebener-Satz folgte — Überschneidung nur 5 von 10). Quelle: `MetricDefinition.trip_default_rank is not None` (`metric_catalog.py`). **Seit Issue #1728 Scheibe 1 (2026-08-15) tragen neun statt sieben Größen einen Rang:** `temperature`(1), `wind`(2), `gust`(3), `precipitation`(4), `thunder`(5), `freezing_level`(6), `visibility`(7), `temperature_day_low`(8), `temperature_day_high`(9) — die beiden neuen Ränge sind angehängt, die ursprünglichen sieben unverändert. `wind_chill_day_low`/`wind_chill_day_high` bekommen bewusst **keinen** Rang (folgen der Lage von `wind_chill` selbst, das ebenfalls keinen Rang trägt) — dieselbe Rangfolge, aus der `DEFAULT_TRIP_METRIC_IDS` (`src/output/renderers/trip_metric_ids.py`) abgeleitet wird, statt sie hart zu listen |
| metrics[].trip_default_rank | int \| null | **Neu Issue #3047 (N2).** Rang der Größe im Trip-Anlege-Standard (`MetricDefinition.trip_default_rank`, 1 = zuerst), `null` = nicht im Standard; `trip_default_enabled` ist genau dann `true`, wenn der Rang gesetzt ist. Der Editor ordnet einen Trip ohne gespeicherte `display_config.metrics` nach diesem Rang (`metricsEditor.ts::computeInitialBuckets`) — dieselbe Folge wie `DEFAULT_TRIP_METRIC_IDS` der Mail. Fehlt das Feld (ältere Antwort), gilt die bisherige Prioritäts-Sortierung. Go-API reicht `/api/metrics` unverändert durch (Proxy, kein DTO) |
| metrics[].sms_code | string | GSM-7-safe short token for the metric in SMS/Subject/Telegram alert tokens (e.g., `W`, `G`, `R`, `PR`, `TH`, `CP`, `SL`, `VS`, `HU`). Single source for alert renderers (Issue #914 Slice 1); the metric catalog is the only place these are defined |
| metrics[].decimals | int \| null | Rounding precision for display (e.g., `precipitation: 1`, `visibility: 1`, most metrics `0`). `null` ⇒ fall back to the unit-based heuristic in `format_metric_value()` |
| metrics[].aggregations | `{id, label, alert_metric}[]` | **Neu Issue #1357, `alert_metric` neu #1435 E1a:** die für diese Größe tatsächlich berechenbaren Tagesauswertungen in fester Reihenfolge (`min`, `max`, `avg`, `sum`), mit deutschem Label. Quelle: `metric_catalog.available_aggregations()`/`aggregation_label_de()` über `MetricDefinition.summary_fields` — **nicht** `default_aggregations` (verspricht bei `snowfall_limit`/`freezing_level` mehr, als berechenbar ist). Weniger als zwei Einträge ⇒ der Editor zeigt keine Auswahl (kein wirkungsloses Bedienelement). **Korrektur 2026-08-15 (Issue #1728 Scheibe 2):** Diese editor-seitige Bedingung ist gegenstandslos geworden — der Bedienabschnitt „05 — Auswertungen", der dieses Feld auswertete, ist ersatzlos entfernt (`docs/specs/modules/feat_1728_s2_editor.md`). Der Editor zeigt für **keine** Größe mehr eine Auswertungswahl, unabhängig vom Inhalt dieses Felds. Das Feld selbst bleibt in `GET /api/metrics` bestehen (kein Backend-Change), hat aber keinen Leser mehr im Frontend. **Ergänzung #1468:** die Auswertung `onset` (Ereignis-Beginn, `summary_fields["onset"]` bei `thunder`/`precipitation`) erscheint hier bewusst **nicht** — sie steht nicht in `_AGGREGATION_ORDER`, weil ein Zeitpunkt keine wählbare Tages-Auswertung einer Stundenreihe ist. Folge: die beiden Alarm-Identitäten `thunder_onset`/`precipitation_heavy_onset` sind über dieses Feld nicht erreichbar und erscheinen deshalb auch nicht als eigene Zeile im Alarme-Reiter (s. Section 24) |
| metrics[].aggregations[].label_en | string | **Neu #2662.** Englische Beschriftung der Auswertung (`aggregation_label(id, "en")`: Minimum/Maximum/Average/Total) |
| metrics[].aggregations[].alert_metric | string \| null | **Neu #1435 E1a.** Die absolute Alarm-Identität DIESER Auswertung (`MetricDefinition.alert_metrics.get(aggregation_id)`), `null` wenn diese Auswertung keinen eigenen Alarm auslöst. Bewusst **ohne** den `change_alert_metric`-Rückfall aus `alert_metric_for()` — der gehört zur Größe als Ganzes, nicht zu einer einzelnen Auswertung, und steht als eigenes Feld (`metrics[].change_alert_metric`) daneben. Beispiel (Staging verifiziert): `gust.aggregations` → `{id: "max", alert_metric: "wind_gust"}`; `wind.aggregations` → `{id: "max", alert_metric: null}` (Wind selbst hat keinen absoluten Alarm, nur den Änderungs-Alarm über `change_alert_metric`) |
| metrics[].change_alert_metric | string \| null | **Neu #1435 E1a.** Der Änderungsraten-Alarm der Größe (`MetricDefinition.change_alert_metric`), `null` wenn die Größe keinen kennt. Orthogonal zu `aggregations[].alert_metric` — Änderungsraten sind keine Auswertung, sondern an die Größe als Ganzes gekoppelt (analog `default_change_threshold`). Beispiele (Staging verifiziert): `temperature.change_alert_metric = "temperature_change"`, `wind.change_alert_metric = "wind_change"`, `humidity.change_alert_metric = null` (Luftfeuchtigkeit ist bewusst nicht alarmfähig, Issue #889/ADR-0010 — die Auswertungskette `weather_change_detection.py::_ALERT_METRIC_TO_CATALOG_ID` kennt `AlertMetric.HUMIDITY` nicht) |
| metrics[].group | string | **Neu #2794 S3a (AC-27).** UI-Gruppe des Reiters Wetter: `temperature` · `wind` · `precip_thunder` · `sky_visibility` · `snow_height` (`metric_catalog.WETTER_GRUPPEN`). Quelle: `reiter_wetter_eigenschaften()` (`_REITER_WETTER`), keine Frontend-Kopie |
| metrics[].alertable | boolean | **Neu #2794 S3a.** Metrik darf „Alarm ab“ tragen; `false` bei Vorläufern (`is_precursor`) und reiner Anzeige |
| metrics[].is_precursor | boolean | **Neu #2794 S3a.** Vorläufer-Metrik (unverändert aus `MetricDefinition.is_precursor`) |
| metrics[].rang | int | **Neu #2955 (2026-11-16).** Zeilenrang im Reiter Wetter = Index in `_REITER_WETTER` (Mockup-Reihenfolge, z. B. Gewitter vor Regenwahrscheinlichkeit). Eindeutig je Größe. Quelle: `reiter_wetter_eigenschaften()` (`src/app/metric_catalog.py`), durchgereicht von `api/routers/config.py`. Der Reiter sortiert danach stabil; Mail-/SMS-Spaltenreihenfolge hängt **nicht** davon ab (`_METRICS`) |
| metrics[].allowed_sides | string \| null | **Neu #2794 S3a.** Erlaubte Ampel-Seiten: `both` · `upper` · `lower` · `level`; `null` nur bei reiner Anzeige (keine Ampel) |
| metrics[].display_only | boolean | **Neu #2794 S3a.** Reine Anzeige ohne Vorlagen-Zeile in `ampel_templates` (Tages-/Nacht-Varianten, Luftdruck, Niederschlagsart, mittlere/hohe Wolken); keine Ampel, kein Alarm |
| metrics[].cmp | string | Comparison direction: `"über"` or `"unter"`. Single source for the direction/arrow used by deviation and absolute alert detection (Issue #914 Slice 1) — replaces the former hand-coded `_ALERT_METRIC_COMPARISON` dict. **Not** a threshold comparator for the deviation-alert (live) path: per ADR-0013, an event triggers there when `abs(value_to − value_from) ≥ threshold` regardless of `cmp`; `cmp` remains a literal exceeds/falls-below comparator only for `ABSOLUTE`-kind rules (`_detect_absolute_changes()`), which is unused in the send path (`include_absolute=False`) |

**Format Mode Reference:**

| Mode | Description | Example Metrics |
|------|-------------|-----------------|
| `raw` | Numeric value with unit | `temperature: 18.5°C`, `wind: 22 km/h` |
| `scale` | Categorized scale representation | `wind_direction: N (345°)` as compass point |
| `simplified` | Adjective shorthand without value | `wind: schwach`, `precipitation: mäßig` |
| `symbol` | Emoji or icon representation | `cloud_total: ☁️`, `sunshine: ☀️` |

**Error Responses:**

| Status | Body | Scenario |
|--------|------|----------|
| 503 | `{"error":"service_unavailable"}` | Metric catalog not initialized |

**Notes:**

- Frontend uses `format_modes` to filter dropdown options in der Metrik-Auswahl der Editoren (WeatherMetricsTab; der Wetter-Dialog je Ort in der Orte-Liste ist mit #3815 entfernt, der Endpunkt `/api/locations/{id}/weather-config` bleibt für Bestandsclients bestehen)
- `MetricConfig.format_mode` in persisted configs (e.g., `trips.json`, `locations.json`) refers to one of the values in the corresponding metric's `format_modes` array
- Legacy code may use `MetricConfig.use_friendly_format` (deprecated boolean) — loader automatically maps to `format_mode` for backward compatibility
- **Confidence (`confidence`) is NOT a selectable per-stage weather metric** (Issue #710): Forecast reliability is a meta-attribute (Ensemble API, multi-day validity) and appears only as forecast-reliability hints in email/SMS output (e.g., "From Wednesday, forecast confidence is lower") and as SMS icon indicators. The metric definition exists internally for aggregation/scoring but is marked `selectable=false` and filtered from `/api/metrics` — **never appears in Trip Editor/Wizard/Metric Selector UI, even for legacy trips with saved `confidence` metric configs** (configs load silently, metric ignored in render paths). This rule (since 2026-06-10) prevents the metric from re-appearing across future versions.

- **Severity-Schwellen (Issue #814, Stand #2792 S1c-4b):** Die HTML-Ampel (🟢🟡🟠🔴) der Severity-Metriken färbt seit #2792 S1c-4b nach der **Profil-Ampel des Abos** (`resolve_ampel`: Vorlage + eigene Abweichungen), nicht mehr nach den globalen `display_thresholds` des Katalogs. **CAPE trägt keine eigene Farbe mehr** (AC-6): die CAPE-Zelle zeigt in jedem Modus die nackte Zahl (nie „–“), CAPE wirkt nur noch über die Gewitter-Fusion. Welche Metriken überhaupt einen Ampelpunkt bekommen, ist in `src/app/metric_catalog.py` über `AMPEL_METRIC_IDS` festgelegt (`_AMPEL_CAPABLE_METRIC_IDS` in `helpers.py` ist nur noch Alias darauf). Welche Stelle eine Metrik färbt, legt seit 2026-11-28 (#2799 S7a1) `faerbt_an(stelle, metric_id)` in `src/app/ampel.py` fest: `AMPEL_LESER` minus `AMPEL_BESTANDSAUSNAHMEN` je Stelle (`pille`, `stundentabelle`, `orte_uebersicht`, `sms`, seit #2799 S7a2 auch `telegram_stunde`, seit #3260 S3c `orte_stunden`). Seit S7a2 stehen Bewölkung, tiefe Wolken, Taupunkt und Sonnenstunden in `AMPEL_LESER`; Sonnenstunden sind in `stundentabelle` und `telegram_stunde` ausgenommen (nur Tageswert). Seit #3260 S3c (2026-12-04) sind die Bestandsausnahmen für gefühlte Temperatur, UV und Neuschnee aufgehoben: diese Zellen erscheinen in Trip-Stundentabelle, Nachttabelle, Orte-Übersicht und Orte-Stundenverlauf (eigene Stelle `orte_stunden`) in der Ampelfarbe; die einzige verbleibende Ausnahme sind Sonnenstunden stündlich. Der Ampel-Indikator wird pro Spalte aus `use_friendly_format` via `build_html_indicator_keys()` abgeleitet (nur HTML-Einfach).
  - Der **Roh/Einfach-Umschalter im Trip-Editor** wird NICHT vom Backend-Feld `has_friendly_format` gesteuert, sondern frontend-seitig über die `INDICATOR_MAP` in `frontend/src/lib/components/trip-detail/metricsEditor.ts` (seit #814: `visibility` entfernt, `precipitation` ergänzt).

- **Metric Display Contract (Issue #814):** Der vollständige Einfach/Roh-Vertrag aller Metriken ist nun kodifiziert in `docs/reference/renderer_email_spec.md` § „Metric Display Contract". `use_friendly_format=true` → HTML-Ampelpunkte für Severity-Metriken (**seit #1491 auch für Gewitter** — kein ⚡-Symbol mehr in der Spalte), Emojis für Wetterbild-Piktogramme; `use_friendly_format=false` → nackte Zahlen überall, keine Ampel-Emojis/-Punkte. Plain-Text immer numerisch (außer Gewitter = deutsches Wort). **Zell-Tönung (`cell_bg`) gilt IMMER** — unabhängig von Roh/Einfach-Modus (#911, PO-approved; Doku-Abgleich #985/#1198): Roh-Zellen werden bei Schwellwert-Überschreitung getönt (Ampel-Zellen nach Katalog-Ampel-Level, Roh-Modus nach den Legacy-Schwellen aus #888). Nie gewollt und weiterhin ausgeschlossen sind inline-**Highlights** (`highlight_color`, z.B. Gelb bei CAPE).

- **Alarmfähigkeit ist jetzt eine Registereigenschaft (Issue #1435 Etappe E1a-1):** `alert_metric`/`change_alert_metric` beantworten „kann diese Größe (bzw. diese Auswertung dieser Größe) einen Alarm auslösen?" zentral über `metric_catalog.alert_metric_for(metric_id, aggregation)`. Vorher gab es dafür drei unabhängige, teils widersprüchliche Antworten (`compare_alert.py` 10 Größen, `compareMetricMapping.ts` 6 Größen — eine davon kreuzverdrahtet —, `alertMetricTable.ts` 13 Größen). Der Resolver registriert eine Identität nur, wenn `weather_change_detection.py::_ALERT_METRIC_TO_CATALOG_ID` sie tatsächlich auswerten kann (Epic #1374 Invariante 1, „kein Element ohne Wirkung") — deshalb bleibt `humidity.change_alert_metric = null`, obwohl Luftfeuchtigkeit sonst wie eine alarmfähige Größe aussieht. `compare_alert.py::_SUMMARY_KEY_TO_CATALOG_ID` bleibt das tatsächlich alarmauslösende Modul und ist von dieser Etappe unverändert. Details: `docs/specs/modules/feat_1435_e1a_alarmfaehigkeit_register.md`.

---

## 15.1) Compare-Metrik-Katalog-Endpoint (Issue #1350, Teil 1)

Read-only Backend-Katalog der 26 Ortsvergleich-Metriken (Label/Einheit/
Wertebereich/`higherIsBetter`/Ordinal-/Enum-Angaben), aus einer einzigen
Backend-Quelle. **Teil 1 der Strangler-Migration:** der Endpoint wird nur
bereitgestellt, das Frontend konsumiert ihn noch nicht (weiterhin
`compareMetricDefs.ts::ALL_METRICS`) — keine sichtbare Änderung im
Ortsvergleich-Editor. (Ursprünglich 25 Einträge bei Einführung 2026-07-23;
seit 2026-07-24 26 Einträge durch den neuen `wind_chill_max_c`-Eintrag,
Issue #1351 Teil 1.)

**Handler:** `api/routers/compare.py` | **Datenquelle:**
`src/output/renderers/compare_metric_catalog.py` | **Routing:**
`internal/router/router.go` (generischer `ProxyHandler`, kein `user_id`-Bezug; eine von außen mitgesendete `user_id` wird seit #2163 aus der Query entfernt, bevor an den Python-Core weitergeleitet wird)

### GET /api/compare/metrics

Optionaler Query-Parameter `lang` (`de`|`en`, seit #2751): wählt nur die Sprache von
`hourlyNotSelectableReason`; fehlt er oder ist er unbekannt, ist die Antwort die deutsche
(statischer Katalog ohne Nutzerbezug). Antwort: `{"metrics": [...], "default_order": [...]}`,
`metrics` genau 26 Einträge, Reihenfolge deckungsgleich mit `ALL_METRICS` im Frontend.
`default_order` ist die Mail-Standardfolge der wählbaren Schlüssel (seit #2989, s. Field Definitions).

**Response 200:**

```json
{
  "metrics": [
    {
      "key": "snow_depth_cm",
      "label": "Schneehöhe",
      "unit": "cm",
      "decimals": 0,
      "higherIsBetter": true,
      "kind": "range",
      "rangeMin": 0,
      "rangeMax": 200,
      "step": 5,
      "metric_id": "snow_depth",
      "aggregation": "max",
      "alertMetric": null,
      "alarmCapable": false
    },
    {
      "key": "thunder_level_max",
      "label": "Gewitter",
      "unit": "",
      "decimals": 0,
      "higherIsBetter": false,
      "kind": "ordinal",
      "ordinalLabels": ["kein", "leicht", "mittel", "hoch"],
      "metric_id": "thunder",
      "aggregation": "max",
      "alertMetric": "thunder_level",
      "alarmCapable": true
    },
    {
      "key": "precip_type_dominant",
      "label": "Niederschlagsart",
      "unit": "",
      "decimals": 0,
      "higherIsBetter": false,
      "kind": "enum",
      "enumValues": ["RAIN", "SNOW", "MIXED", "FREEZING_RAIN"],
      "metric_id": "precip_type",
      "aggregation": "max",
      "alertMetric": null,
      "alarmCapable": false
    }
  ],
  "default_order": ["<key>", "<key>", "..."]
}
```

**Field Definitions:**

| Field | Type | Description |
|-------|------|-------------|
| metrics[].key | string | Identisch zu `compare_metric_ids.FRONTEND_TO_RENDERER_METRIC_ID`-Keys (keine sechste Kopie der Keyliste) |
| metrics[].kind | string | `range` (23 Einträge, mit `rangeMin`/`rangeMax`/`step`), `enum` (`precip_type_dominant`, mit `enumValues`) oder `ordinal` (`thunder_level_max`, mit `ordinalLabels` — übernimmt die im Editor tatsächlich sichtbare Stufen-Darstellung statt des rohen Enum, PO-Entscheidung 2026-07-12; seit #1474/#1911 vierstufig `["kein","leicht","mittel","hoch"]`, aus der kanonischen Quelle `THUNDER_LABEL_DE` abgeleitet) |
| metrics[].higherIsBetter | bool | Richtung für die Compare-Winner-Box (`true` = höherer Wert gewinnt) |
| metrics[].alertMetric | string \| null | **Neu #1435 E1a-1.** Die Alarm-Identität des Paares (Größe, Auswertung), aufgelöst über `metric_catalog.alert_metric_for(metric_id, aggregation)` — `null`, wenn diese Zeile keinen Alarm auslösen kann. Steht an **allen 26** Einträgen, auch den nicht alarmfähigen (dort `null`). Ersetzt die vorherige, unabhängig gepflegte Herkunft von `alarmCapable` |
| metrics[].alarmCapable | bool | Seit Teil 3 (#1350). Ab #1435 E1a-1 die **Boolean-Sicht auf `alertMetric`** (`alertMetric is not None`), nicht mehr eine zweite, handgepflegte Liste — steuert unverändert die „Warnen"-Button-Sperre im Schwellen-Editor. Die Menge ist verhaltensneutral identisch geblieben: genau dieselben 10 Keys wie zuvor aus `compare_alert.py::_SUMMARY_KEY_TO_CATALOG_ID` (nachgewiesen in `tests/unit/test_alert_metric_identity_delivery.py`); `compare_alert.py` bleibt das tatsächlich alarmauslösende Modul und ist von dieser Etappe unverändert |
| metrics[].metric_id | string | Seit Issue #1373 S2 Scheibe A. Kennung der zugrundeliegenden Größe im zentralen Wetterkatalog (`src/app/metric_catalog.py`), z. B. `"temperature"` |
| metrics[].aggregation | string | Seit Issue #1373 S2 Scheibe A. Die Auswertung dieser Größe, die der Eintrag zeigt (`min`/`max`/`avg`/`sum`), z. B. `"max"` |
| default_order | string[] | Seit Issue #2989. Die Mail-Standardfolge der wählbaren Katalog-Schlüssel (`CV2_ZEILEN` ohne `warn`, je Zeile über `key_for(metric_id, aggregation)` aufgelöst). Menge und Anzahl entsprechen genau den Einträgen von `metrics[].key` (ohne Duplikate). Weicht die Ableitung ab, bricht sie mit Fehler ab, statt eine falsche Folge auszuliefern. Quelle für „nie eingestellt = alle Größen" im Ortsvergleich; ersetzt die frühere Frontend-Kopie `COMPARE_METRIC_KEYS`. `metrics` bleibt unverändert (Auswahlliste folgt weiter der Katalogreihenfolge) |

Jeder Compare-Eintrag ist damit nachweisbar an eine Größe des zentralen
Wetterkatalogs gebunden — der Katalog bleibt jedoch eine **kuratierte**
Tabelle (Label/Wertebereich/Bedienstruktur bleiben redaktionell gepflegt in
`src/output/renderers/compare_metric_catalog.py`); `metric_id`/`aggregation`
werden nicht **daraus erzeugt**, sondern nur **gegen** ihn geprüft. Drei
Tests in `tests/unit/test_compare_catalog_derives_from_central_catalog.py`
stellen sicher: (a) jede wählbare Größe des zentralen Katalogs hat
mindestens einen Compare-Eintrag, (b) jeder Compare-Eintrag verweist auf
eine tatsächlich existierende zentrale Größe, (c) die angegebene
`aggregation` ist eine der zentral vorgesehenen Auswertungen dieser Größe.
Die benannte Ausnahmeliste (`AGGREGATION_CHECK_EXEMPTIONS`) ist seit
2026-07-26 **leer**: die vier ehemals ausgenommenen Größen haben ihr
Tages-Auswertungsfeld bekommen — `cloud_low`/`cloud_mid`/`cloud_high` über
neue `SegmentWeatherSummary`-Felder (#1392), `snowfall_limit` über den
korrigierten Katalogeintrag samt Befüllung im Trip-Pfad (#1391). Die Liste
darf nur schrumpfen — ein eigener Test erzwingt das, und er hat gehalten.

**Notes:**

- Additiv, rein lesend, keine Persistenz-/Render-/Frontend-Änderung. Keine
  Auswirkung auf `active_metrics`/`corridors`-Persistenz oder
  `resolve_enabled_metrics()` durch DIESEN Endpoint selbst. Die
  `metric_id`/`aggregation`-Herkunftsfelder, die er hier zusätzlich liefert,
  sind aber die Grundlage des Umkehr-Index, über den die Folgelieferung
  Scheibe B (#1373, s. `active_metrics` in Section 16) das
  Persistenzformat der Metrik-Auswahl umstellt.
- `precip_type_dominant` bleibt `enum`, obwohl der Corridor-Editor es intern
  über den generischen `range`-Zweig rendert (bestehende Frontend-Eigenart,
  nicht Teil dieses Endpoints).
- Seit Teil 3 (#1350, `compare_metric_ssot_final.md`) ist dieser Endpoint die
  einzige verbleibende Quelle für den Schwellen-Editor des Ortsvergleichs
  (`corridorEditorState.ts`) — `compareMetricDefs.ts` existiert nicht mehr.
- **Seit #1435 E1a-1** kommt `alarmCapable` nicht mehr aus der eigenen
  `_SUMMARY_KEY_TO_CATALOG_ID.keys()`-Prüfung dieses Moduls, sondern aus dem
  zentralen Register (`alertMetric is not None`) — s. Feldtabelle oben und
  `docs/specs/modules/feat_1435_e1a_alarmfaehigkeit_register.md`. Das
  Ergebnis ist unverändert (dieselben 10 Keys); der `_SUMMARY_KEY_TO_CATALOG_ID`-Import
  bleibt als eigener Subset-Drift-Guard bestehen.

---

## 15.5) MetricPreset CRUD Endpoints (Issue #690)

Manages persisted custom weather metric profiles (user's own presets for metric selection, format modes and Ampel). Seit #2794 S3a gibt es zwei Arten (`kind`: `route` = Trip, `vergleich` = Ortsvergleich); Zeithorizonte gehören nicht mehr zur Vorlage.

**Handler:** `internal/handler/metric_preset.go` | **Storage:** `data/users/{userID}/metric_presets.json` | **Routing:** `internal/router/router.go`

### MetricPreset DTO

```go
type MetricPreset struct {
    ID          string           `json:"id"`                      // "p-{hex}", auto-generated
    Name        string           `json:"name"`                    // User-chosen name, unique per Art (case-insensitive, trimmed); Systemvorlagen-Namen gesperrt (#2794 S3a)
    Kind        string           `json:"kind"`                    // #2794 S3a: "route" | "vergleich"; fehlt beim Lesen/POST = "route"
    Description string           `json:"description,omitempty"`   // Optional user notes
    IsDefault   bool             `json:"is_default"`              // Standardvorlage „für neue“: höchstens eine je Art (kind) und Nutzer
    Metrics     []DisplayMetric  `json:"metrics"`                 // List of selected metrics with format modes (keine horizons mehr)
    CreatedAt   time.Time        `json:"created_at"`              // Server-managed creation timestamp (UTC)
    Ampel       map[string]interface{} `json:"ampel,omitempty"`  // #2792 S1a: Profil-Ampel samt alarm_ab (Struktur §11 „Profil-Ampel"); fehlt = Vorlage allgemein
    Herkunft    *PresetHerkunft  `json:"herkunft,omitempty"`      // #3189: {id, name} des Trips bzw. Orts-Vergleichs, aus dem gespeichert wurde; fehlt = unbekannt
}

type PresetHerkunft struct {
    ID   string `json:"id"`   // Trip- bzw. Vergleichs-ID (reiner Verweis, wird nicht aufgeloest)
    Name string `json:"name"` // Name zum Speicherzeitpunkt (eingefroren)
}
```

**Herkunft (#3189):** Optionales Feld `herkunft {id, name}`, gesetzt **nur beim Anlegen** (`POST`). Die Art (Trip/Orts-Vergleich) steckt in `kind` und wird nicht doppelt gespeichert. Der Name ist **eingefroren**: spätere Umbenennung oder Löschung des Trips/Vergleichs ändert ihn nicht. Server trimmt `id` und `name` und kappt `name` auf **200 Zeichen**; leere `id` oder leerer `name` verwirft das Feld ohne Fehler. Die `id` wird nicht gegen Trips/Vergleiche des Nutzers aufgelöst (reiner Verweis im eigenen Datenbestand). `PATCH` nimmt kein `herkunft` an und lässt es unverändert. Bestand ohne Feld bleibt gültig. Das Frontend zeigt im Vorlagen-Menü ohne Beschreibung „eigene · aus {name} gespeichert“ (EN „saved from {name}“); im Anlege-Modus wird keine Herkunft gesendet.

**Ampel (#2792 S1a):** `POST` und `PATCH` nehmen optional `ampel` an (PATCH ersetzt den ganzen Unterbaum); ungueltig → 400 `ampel_ungueltig`. Eine eigene Vorlage speichert keine Zustellung (Empfaenger, Kanaele) und keine Etappen. Bestehende Vorlagen ohne `ampel` laden unveraendert.

**DisplayMetric** (per-metric config within preset):

```go
type DisplayMetric struct {
    MetricID          string   `json:"metric_id"`            // e.g., "temperature", "wind_direction"
    Enabled           bool     `json:"enabled"`              // Include in preset
    UseFriendlyFormat bool     `json:"use_friendly_format"`  // Applies friendly format mode if available
}
```

**Horizons (#2794 S3a):** `horizons` wird nicht mehr serialisiert; fehlend heißt beim Lesen „alle Tage“. Bestandsdateien bereinigt `scripts/migrate_2794_preset_horizons.py` (siehe `operations_playbook.md`).

**Art (`kind`, #2794 S3a):** `route` | `vergleich`. Fehlt es beim Lesen oder im POST, gilt `route`; ein anderer Wert im POST/PATCH → 400 `bad_request`.

**Namen (#2794 S3a):** Der Name ist je Art eindeutig (case-insensitiv, getrimmt). Die sieben Systemvorlagen-Namen (Alpen-Trekking, Wandern, Skitouren, Wintersport, Radtour, Wassersport, Allgemein) sind für beide Arten gesperrt. Verstoß → 409 `name_exists` (Meldung aus dem fach-Katalog, DE/EN, Variante `vorlage`). Gilt auch bei PATCH-Umbenennung und PATCH-Art-Wechsel.

**Standardvorlage:** `is_default=true` nimmt das Flag allen anderen Vorlagen **derselben Art** des Nutzers (POST wie PATCH, auch bei Art-Wechsel). Neuanlage ohne `display_config` übernimmt die Standardvorlage der Art: `POST /api/trips` → Metrik-Auswahl + Ampel; `POST /api/compare/presets` → nur Ampel (die Vergleichs-Auswahl liegt in `active_metrics`, `ampel.metrics.<id>.enabled` trägt sie). Ohne Standardvorlage bleibt das Verhalten unverändert (Vorbelegung aus dem Profil).

### GET /api/metric-presets

Returns all metric presets for the authenticated user.

**Response 200:**

```json
{
  "presets": [
    {
      "id": "p-a1b2c3d4",
      "name": "Bergtour",
      "description": "Alpine with wind focus",
      "kind": "route",
      "is_default": false,
      "metrics": [
        {
          "metric_id": "temperature",
          "enabled": true,
          "use_friendly_format": false
        },
        {
          "metric_id": "wind_direction",
          "enabled": true,
          "use_friendly_format": true
        }
      ],
      "created_at": "2026-06-10T14:32:45Z"
    }
  ]
}
```

**Notes:**
- Includes both built-in system presets (if exposed in future) and user's own custom presets
- User is identified from Auth-Context (user_id); presets from other users are never returned

### POST /api/metric-presets

Creates a new custom metric preset for the authenticated user.

**Request Body:**

```json
{
  "name": "Bergtour",
  "description": "Alpine with wind focus",
  "kind": "route",
  "is_default": false,
  "metrics": [
    {
      "metric_id": "temperature",
      "enabled": true,
      "use_friendly_format": false
    },
    {
      "metric_id": "wind_direction",
      "enabled": true,
      "use_friendly_format": true
    }
  ],
  "friendly_ids": []
}
```

**Field Definitions:**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| name | string | Yes | Preset name; unique per Art (case-insensitive, trimmed); Systemvorlagen-Namen gesperrt; max 100 chars |
| kind | string | No | `route` (Default) \| `vergleich`; ungültig → 400 `bad_request` |
| description | string | No | Optional user notes |
| is_default | boolean | Yes | If `true`, all other presets **derselben Art** of this user are set to `is_default=false` (höchstens eine Standardvorlage je Art) |
| metrics | array | Yes | List of metric configurations (ohne horizons) |
| ampel | object | No | Profil-Ampel samt `alarm_ab`; ungültig → 400 `ampel_ungueltig` |
| herkunft | object | No | #3189: `{id, name}` des Trips bzw. Orts-Vergleichs; Name eingefroren, getrimmt, max. 200 Zeichen; leere `id`/`name` → Feld verworfen (kein Fehler); nur beim Anlegen |
| friendly_ids | array | No | Legacy field (deprecated); ignored if `metrics` is properly structured |

**Response 201 (Created):**

```json
{
  "id": "p-a1b2c3d4",
  "name": "Bergtour",
  "description": "Alpine with wind focus",
  "is_default": false,
  "metrics": [...],
  "created_at": "2026-06-10T14:32:45Z"
}
```

**Error Responses:**

| Status | Body | Scenario |
|--------|------|----------|
| 400 | `{"error":"name_required"}` | `name` is empty or contains only whitespace |
| 400 | `{"error":"bad_request"}` | Request body is malformed JSON, or `kind` ungültig |
| 400 | `{"error":"ampel_ungueltig"}` | `ampel` ungültig |
| 409 | `{"error":"name_exists"}` | Name (case-insensitive, getrimmt) existiert in derselben Art oder ist ein Systemvorlagen-Name |
| 500 | `{"error":"store_error"}` | Internal storage error |

**Notes:**
- User ID is extracted from Auth-Context; no `user_id` field is accepted in the request
- Name is trimmed and case-insensitive for uniqueness comparison (Issue #690)
- Newly created preset becomes immediately active on the trip if workflow so directs (frontend responsibility)
- If `is_default=true`, the server ensures exactly one default **per Art** (nicht mehr je Nutzer)

### DELETE /api/metric-presets/{id}

Deletes a metric preset (must belong to authenticated user).

**Response 204 (No Content):** Preset deleted successfully.

**Error Responses:**

| Status | Body | Scenario |
|--------|------|----------|
| 404 | `{"error":"not_found"}` | Preset does not exist or belongs to a different user |
| 500 | `{"error":"store_error"}` | Internal storage error |

### PATCH /api/metric-presets/{id}

Updates selected fields of a metric preset (name, description, metrics, is_default, ampel, kind). `kind` ändern (Art-Wechsel) prüft die Namens-Eindeutigkeit in der Zielart; ein Standard-Flag wird in der Zielart exklusiv.

**Request Body (partial update):**

```json
{
  "name": "Bergtour Updated",
  "description": "Alpine with focus on wind and precipitation",
  "metrics": [...]
}
```

**Response 200:**

```json
{
  "id": "p-a1b2c3d4",
  "name": "Bergtour Updated",
  ...
}
```

**Error Responses:**

| Status | Body | Scenario |
|--------|------|----------|
| 400 | `{"error":"name_required"}` | Attempted to set name to empty/whitespace only |
| 404 | `{"error":"not_found"}` | Preset does not exist or belongs to a different user |
| 400 | `{"error":"bad_request"}` | `kind` ungültig |
| 400 | `{"error":"ampel_ungueltig"}` | `ampel` ungültig |
| 409 | `{"error":"name_exists"}` | Neuer Name/Art kollidiert in der (Ziel-)Art oder mit einem Systemvorlagen-Namen |
| 500 | `{"error":"store_error"}` | Internal storage error |

---

## 16) ComparePreset CRUD Endpoints (Issue #458)

Manages persisted Compare-Preset configurations for automatic, multi-location comparison reports (foundation for Epic #456 — Auto-Briefings).

**Handler:** `internal/handler/compare_preset.go` | **Storage:** `data/users/{userID}/briefings/{id}.json` (per-Datei, `kind="vergleich"`; Legacy `data/users/{userID}/compare_presets.json` nur noch Migrations-Quelle/Rollback, Issue #1250 S7b) | **Routing:** `internal/router/router.go`

**`display_config.ampel`** (#2792 S1a): Profil-Ampel des Vergleichs, gleiche Struktur wie beim Trip (§11 „Profil-Ampel“); fehlt `ampel.template`, bestimmt `profil` die Vorlage. Der Anlege-Editor (`/compare/new`) schickt seit #3198 immer `ampel.template` (die im Reiter Wetter gewählte Vorlage, Standard `allgemein`) und konstant `profil: "allgemein"`; die Rückfallkette greift dort nur noch bei Fremdclients oder Bestandsdaten.

**`display_config.channel_active_metrics`** (#1703 S8, ADR-0053): `{email|telegram|sms: [...]}` je Kanal eine Auswahl der Übersichtszeilen im Speicherformat von `active_metrics` (Kennung-Auswertung-Paar oder Altform-Zeichenkette); Listenposition = Reihenfolge. Geschnitten mit der Grundauswahl `active_metrics` (ADR-0050); fehlender Kanal-Schlüssel = Grundauswahl, leere Liste = leer. Kein Format.

**`display_config.email_format`** (#3059, ADR-0124 Nachtrag 2026-11-24): `"full"` (Vorgabe, auch wenn das Feld fehlt) oder `"compact"`. Steuert nur die E-Mail eines Orte-Abos: `"compact"` ergibt eine reine ASCII-Textmail mit Kopf `X-GZ-Format: compact`, einer Zeile je Ort, optionaler Zeile „3-Tages-Ausblick“ und Grenze unter 2 KB (Hinweis „+N Orte nicht gezeigt“). Kein Stundenverlauf. Telegram, SMS und Premium-SMS sind davon unabhängig. Speichern per Read-Modify-Write; `telegram_style` bleibt erhalten. Unbekannte Werte gelten als `"full"`.

**`display_config.channel_layouts`** (#3039, ADR-0119): `{email|telegram|sms: [{"metric_id": "<Kennung>", "enabled": bool, "use_friendly_format": bool}]}`; Listenposition = Reihenfolge, Kennungen aus dem Metrik-Katalog (eine Kennung erzeugt alle ihre Vergleichszeilen, z. B. `temperature` → Höchst- und Tiefstwert). Kaskade je Kanal: `channel_layouts[kanal]` → `channel_active_metrics[kanal]` → Grundauswahl. Regeln: `enabled:false` blendet nur in diesem Kanal aus; Schnitt mit der Grundauswahl (fehlt `active_metrics`, kein Schnitt); Werte der Grundauswahl ohne Eintrag erscheinen eingeschaltet am Ende; fehlt `use_friendly_format`, gilt Roh; Einfach wirkt nur bei Metriken mit mehr als einem `format_mode`, in der SMS nur für Wolken (GSM-7-Stufe). Premium-SMS sendet den SMS-Text. Ohne `channel_layouts` ist die Ausgabe unverändert (Festzustand). Go speichert das Feld unvalidiert und ersetzt es beim Merge als Ganzes; `compareEditorSave.ts` erhielt es beim Speichern bis #3276; seit 2026-11-23 sendet der Ortsvergleich es weder beim Anlegen noch beim Speichern (Stand siehe Block unter der Überschrift „Soll ab #3122“).

**Lesen über die kanonische Kanal-Liste (#3057, ADR-0121):** Die Kaskade oben liest `resolve_compare_render_options()` über den reinen Resolver `resolve_channel_lists(display_config, surface="compare", …)` (`src/services/channel_list_resolver.py`). Zusätzlich lesbar, nicht geschrieben: je Zeile `format` (`raw|simplified|null`, Vorrang vor `use_friendly_format`); Schlüssel `premium_sms` (fehlt er, gilt die SMS-Liste). Die Ausgabe bleibt unverändert; Schreibweg und Eager-Migration folgen mit #3058/#3060. **Ein Vokabular (#3101, ADR-0121 Nachtrag 4):** Die Zeilen der Orte-Kanallisten im View-Model tragen `metric_id` = Katalog-ID (`temperature`) und `aggregation` (`max`/`min`/`sum`/`avg`), je Zeile genau eine Renderer-Zeile; Renderer-Kennungen (`temp_max`) bildet erst der Adapter vor dem Renderer (`compare_metric_ids.renderer_kennung`). Gespeichertes Format und zugestellte Ausgabe bleiben unverändert.

> **Soll ab #3122 (ADR-0124, PO 2026-11-17):** Im Reiter Wetter ersetzt **eine** Tabelle „Was steht wo“ die geplante Karte „Inhalt je Kanal und Fläche“ (#3060, #3031–#3037). Das gespeicherte Format wird mit dem Bau neu geschnitten: je Metrik ein Satz Stellen-Flaggen, eine Darstellung je Stelle, **eine** Reihenfolge, für Trip und Orte gleich (ADR-0124, Konsequenzen). Betroffen sind `channel_layouts`, `channel_active_metrics`, `outlook_metrics`/`outlook_metric_formats`, `hourly_metrics`/`hourly_metric_formats`, `outlook_enabled`, `hourly_enabled` und beim Trip `show_outlook`/`multi_day_trend_reports`. Migration nach Read-Modify-Write mit Merge (ADR-0101). Bis zum Bau gilt das in diesem Dokument Beschriebene; Felder und Texte werden mit dem Bau nachgezogen, nicht vorher.

> **Stand 2026-11-23 (Issue #3276, Epic #3122):** Der Ortsvergleich sendet beim Anlegen (POST) und Speichern (PUT) die sechs Altschlüssel `channel_layouts`, `outlook_metrics`, `outlook_metric_formats`, `channel_active_metrics`, `hourly_metrics`, `hourly_metric_formats` nicht mehr, auch nicht leer (ein leerer Wert würde im Merge den Bestand ersetzen). Gespeicherte Werte bleiben in den Daten erhalten und werden für Abos mit Tabelle nicht mehr gelesen; ihre Entfernung folgt mit #3277. Stundenverlauf und Ausblick stellt der Ortsvergleich nur noch über die Tabelle „Was steht wo“ (`display_config.placements`) ein; die alten Bedienflächen (`CompareHourlyLayoutControls.svelte` gelöscht, Ausblick entfernt) sind weg. Beim Anlegen schreibt der Server die Tabelle aus der Grundauswahl, der POST trägt sie nicht selbst. Der Trip-Pfad ist davon nicht berührt (#3297).

### ComparePreset DTO

```go
type ComparePreset struct {
    ID                   string                 `json:"id"`                                    // "cp-{hex}", auto-generated
    Name                 string                 `json:"name"`
    UserID               string                 `json:"user_id"`                               // set from Auth-Context, server-managed
    LocationIDs          []string               `json:"location_ids"`                          // 2+ locations to compare
    Schedule             string                 `json:"schedule"`                              // DEPRECATED für Zeitplan-Zwecke (Issue #1232 Scheibe 2a): trägt nur noch Pause-Semantik — "manual" = pausiert, jeder andere Wert ("daily"|"weekly"|Altdaten wie "daily_morning"/"daily_evening") = aktiv. Der tatsächliche Rhythmus kommt aus den Slot-Feldern unten.
    PreviousSchedule     string                 `json:"previous_schedule,omitempty"`           // schedule saved before pause (Issue #631, server-managed)
    Profil               string                 `json:"profil"`                                // ActivityProfile: WINTERSPORT|ALPINE_TOURING|SUMMER_TREKKING|ALLGEMEIN
    HourFrom             int                    `json:"hour_from"`                             // @deprecated Issue #1268: nicht mehr vom Dispatch/Editor gelesen; bleibt in der Persistenz zur Bestandssicherung. Neue Presets erhalten 0 (Go Zero-Value). Der Versand rechnet fest über den ganzen Tag (0–23).
    HourTo               int                    `json:"hour_to"`                               // @deprecated Issue #1268: nicht mehr vom Dispatch/Editor gelesen; bleibt in der Persistenz zur Bestandssicherung. Der Versand rechnet fest über den ganzen Tag (0–23).
    ForecastHours        int                    `json:"forecast_hours"`                        // @deprecated Issue #1268: nicht mehr vom Dispatch gelesen; bleibt in der Persistenz zur Bestandssicherung. Der Dispatch verwendet fest 96 h (Issue #1305, zuvor 48 h). Legacy-Erklärung: 24 | 48 | 72 — Vorhersage-Horizont für Compare-Versand (Issue #764, default 48)
    Empfaenger           []string               `json:"empfaenger"`                            // @deprecated Issue #1452 (2026-08-02): inert für den Versand — bleibt persistiert (Read-Modify-Write-Pflicht, Bestandsschutz), wird aber weder von den drei Alert-Services noch vom regulären Compare-Dispatch mehr gelesen. Einzige Empfänger-Quelle ist seither `Settings().with_user_profile(user_id)` (`mail_to`/`telegram_chat_id`/`sms_to`), analog `trip_alert.py:125`.
    LetzterVersand       *time.Time             `json:"letzter_versand,omitempty"`             // last send timestamp (server-managed)
    TopOrtLetzterVersand *string                `json:"top_ort_letzter_versand,omitempty"`     // highest-ranked location from last send (server-managed)
    DisplayConfig        map[string]interface{} `json:"display_config,omitempty"`              // opaque config (Issue #680: active_metrics, ideal_ranges, etc.)
    HourlyEnabled        *bool                  `json:"hourly_enabled,omitempty"`              // Issue #1107, Pointer-Muster analog OfficialAlertsEnabled (#1040): nil/true = Stundenverlauf-Sektion sichtbar (Default), false = komplett weggelassen (Mail behält Übersichtstabelle). Seit Issue #1299 (C2 von Epic #1301) im Hub-Layout-Tab (`CompareTabs.svelte`, `activeTab==="layout"`) bedienbar — vorher nur über den seit S3 weggeleiteten Legacy-`CompareEditor` erreichbar.
    MorningEnabled       *bool                  `json:"morning_enabled,omitempty"`             // Issue #1232 Scheibe 2a: Zwei-Slot-Zeitplan analog Trip. nil = Altdaten vor Migration (Load-Migration setzt echten Wert), sonst true/false
    MorningTime          *string                `json:"morning_time,omitempty"`                // "HH:MM:SS", Viertelstunden-Raster (00/15/30/45; andere Minute ⇒ HTTP 400, Issue #2795), Fälligkeit in Minuten
    EveningEnabled       *bool                  `json:"evening_enabled,omitempty"`             // wie MorningEnabled, für den Abend-Slot
    EveningTime          *string                `json:"evening_time,omitempty"`                // "HH:MM:SS"; Abend-Versand zielt auf target_date = morgen (Ankündigungs-Charakter, wie Trip-Abendbriefing)
    EndDate              *string                `json:"end_date,omitempty"`                    // "YYYY-MM-DD", nil = unbegrenzte Laufzeit; gesetzt+<heute (Europe/Vienna) = Versand-Guard greift. PUT-Sentinel (`internal/handler/compare_preset.go:338-340`): `end_date: ""` löscht das Enddatum (nil), ein fehlendes Feld erhält den gespeicherten Wert, ein ungültiges Datum ergibt 400
    Corridors            []Corridor             `json:"corridors"`                             // Issue #1231 Slice 1, additiv neben display_config["ideal_ranges"] — s. Section 24
    OfficialAlertTriggersEnabled *bool          `json:"official_alert_triggers_enabled,omitempty"` // @deprecated (Issue #1258, ersetzt durch official_warnings.enabled) — bleibt in den Daten fuer Rollback-Sicherheit
    OfficialWarnings     *OfficialWarningsConfig `json:"official_warnings,omitempty"`           // Issue #1258, identische Semantik wie Trip — s. Section 10.5 „official_warnings (Issue #1258)"
    Weekday              *int                   `json:"weekday,omitempty"`                     // 0=Mo…6=So; DEPRECATED seit #1232 (Wochenrhythmus entfällt) — nur Altdaten-Träger
    PausedAt             *time.Time             `json:"paused_at,omitempty"`                   // Issue #1250 Scheibe 2: aus schedule=="manual" abgeleitet (Dual-Write); nil = nicht pausiert
    ArchivedAt           *time.Time             `json:"archived_at,omitempty"`                 // Issue #611: nil = aktiv, gesetzt = archiviert
    OfficialAlertsEnabled *bool                 `json:"official_alerts_enabled,omitempty"`     // Issue #1040: nil/true = amtliche Quellen abgefragt (Default), false = kein Fetch
    RadarAlertEnabled    *bool                  `json:"radar_alert_enabled,omitempty"`         // Issue #1041 Slice 1b: UMGEKEHRTER Default — nil/fehlend = AUS (opt-in, Netzwerkkosten je Ort); am Trip dagegen nil = AN (#2800, s. Section 10.5)
    AlertCooldownMinutes *int                   `json:"alert_cooldown_minutes,omitempty"`      // Issue #1170: nil = Default in compare_alert.py
    AlertQuietFrom       *string                `json:"alert_quiet_from,omitempty"`            // Issue #1170
    AlertQuietTo         *string                `json:"alert_quiet_to,omitempty"`              // Issue #1170
    SendEmail            *bool                  `json:"send_email,omitempty"`                  // Issue #2795: Orts-Mail des Briefings an/aus; nil/fehlend = true (Alt-Presets verstummen nicht), nur false schaltet die Mail ab; Telegram/SMS/Premium-SMS unberührt
    SendTelegram         *bool                  `json:"send_telegram,omitempty"`               // Issue #1216 Slice 2b: Briefing-Kanal-Opt-in (Default falsy = E-Mail-only); steuert NUR das planmäßige Briefing, nicht den Alarm-Versand (s. AlertChannels)
    SendSms              *bool                  `json:"send_sms,omitempty"`                    // Issue #1216 Slice 2b — Briefing-Kanal, s. SendTelegram
    SendPremiumSms       *bool                  `json:"send_premium_sms,omitempty"`            // Issue #1701 S2b (D8); Versand-Reiter (#2293 S2/#2448) — Briefing-Kanal, s. SendTelegram
    AlertChannels        *AlertChannelsConfig   `json:"alert_channels,omitempty"`              // Issue #2293 S2: eigenes Alarm-Kanal-Sub-Objekt, identischer Typ wie beim Trip (s. „alert_channels" oben). nil = beim Laden materialisiert (email=true, übrige aus SendTelegram/SendSms/SendPremiumSms abgeleitet); steuert AUSSCHLIESSLICH den Alarm-Versand, nie das Briefing. Alt-Bestand ohne alert_channels UND SendPremiumSms=true: die Materialisierung deutet das als Alarm-Absicht (alert_channels.premium_sms=true) und setzt SendPremiumSms bei diesem Ladevorgang zusätzlich auf false zurück — reine In-Memory-Auflösung (kein Write-Back durch ein GET), persistiert erst mit dem nächsten PUT
    Kind                 string                 `json:"kind,omitempty"`                        // ADR-0023-Diskriminator ("vergleich"); nur Migration schreibt ihn
    CreatedAt            time.Time              `json:"created_at"`
}
```

**Invariante — nie `null` (Issue #1244):** `Corridors`, `LocationIDs` und `Empfaenger` sind
immer als `[]` serialisiert, niemals als `null` — Datei und HTTP-Response gleichermaßen.
Durchgesetzt von `NormalizeComparePreset()` (`internal/store/compare_preset.go`), aufgerufen
sowohl aus dem Schreibpfad (`SaveComparePresets`) als auch aus dem Lesepfad
(`LoadComparePresets`) sowie direkt aus dem Handler, wenn ein frisch erstelltes/aktualisiertes
Preset in der HTTP-Response gespiegelt wird. Bestandsdaten: `scripts/migrate_1244_null_lists.py`.

**Vollständigkeit (seit 2026-07-22, #1342):** Diese Struct-Auflistung ist vollständig gegen
`internal/model/compare_preset.go` abgeglichen und wird durch den Drift-Test
`tests/test_api_contract_drift.py` abgesichert — jedes neue JSON-Tag im Go-Struct macht den
Test rot, bis die Doku nachgezogen ist.

**Zwei-Slot-Zeitplan (Issue #1232 Scheibe 2a, additiv zu `schedule`):** Analog zum Trip-Briefing
(Morgen/Abend) trägt `ComparePreset` jetzt einen eigenen Zeitplan statt eines groben
`daily`/`weekly`-Rhythmus. `schedule` bleibt als reines Pause-Flag bestehen (`manual` = pausiert,
via `previous_schedule` reversibel — Issue #631, unverändert). Neue Presets erhalten per Default
`morning_enabled=true, morning_time="07:00:00", evening_enabled=false, evening_time="18:00:00",
end_date=nil`. Bestandspresets ohne diese Felder werden beim ersten Go-`LoadComparePresets`-Lauf
idempotent migriert (Default `morning_enabled=true, morning_time="06:00:00",
evening_enabled=false` — verhaltensidentisch zum vormaligen 06:00-Uhr-Cron; Presets mit dem
Alt-Wert `schedule="daily_evening"` migrieren stattdessen auf einen aktiven Abend-Slot, siehe
Details in `docs/specs/modules/compare_preset_zeitplan.md`). `weekday` gilt als deprecated
(Altdaten-Lesbarkeit, kein neuer Schreibpfad, kein Wochenrhythmus mehr — Presets mit
`schedule="weekly"` versenden seither täglich). Der stündliche Go-Cron `compare_presets_daily`
("Compare Presets Slot-Check (hourly)", vormals einmal täglich 06:00 UTC) prüft pro Preset, ob
die aktuelle Stunde **in der Ortszone dieses Presets** (erster auflösbarer Ort seiner
konfigurierten Reihenfolge, seit #1726; davor fest `Europe/Vienna`) mit
`morning_time`/`evening_time` übereinstimmt (seit #2795: Fälligkeit in Minuten im Viertelstunden-Raster, Cron alle 15 Minuten, Nachholfenster 3 h, Dedupe je (Abo, Slot, Ortstag)); Morgen-Slot
versendet für `target_date=heute`, Abend-Slot für `target_date=morgen`. Guards vor jedem Versand:
siehe `compare_alert_guard.is_silenced()` (Issue #1467 S2 AG6: `paused_at` gesetzt, `schedule=="manual"`,
oder `archived_at` gesetzt); zusätzlich `end_date` gesetzt und `< heute`.

**DisplayConfig Keys (Issue #680 onwards):**
- `active_metrics`: Ausgewählte Metriken für den Vergleich. **Speicherformat seit
  Issue #1373 S2 Scheibe B (2026-07-26):** eine Liste, deren Reihenfolge
  bedeutungstragend ist (Metrik-Reihenfolge, #1335/#1359), mit zwei gültigen
  Elementformen, die auch **gemischt in derselben Liste** vorkommen dürfen und
  pro Element aufgelöst werden:
  - **Neuformat (einzig geschriebenes Format ab dieser Lieferung):**
    `[{"metric_id": "temperature", "aggregation": "max"}, ...]` — Größe +
    Auswertung. Aufgelöst über den Umkehr-Index `key_for(metric_id,
    aggregation)` in `src/output/renderers/compare_metric_catalog.py`, der auf
    den `metric_id`/`aggregation`-Herkunftsfeldern des Vergleichs-Katalogs
    aufsetzt (Scheibe A, `373d3970`).
  - **Altformat (z.B. `["temp_max_c", "wind_max_kmh", "precip_sum_mm"]`):**
    Liste von Anzeige-Schlüsseln, wie vor dieser Lieferung. Wird **dauerhaft**
    weiter gelesen, seit dieser Lieferung aber **nie mehr geschrieben**.
    „Dauerhaft" statt nur übergangsweise bis zur Migration, weil eine im
    Browser stehengebliebene Sitzung mit altem Frontend-Code jederzeit wieder
    Altformat schreiben kann (Restrisiko R1,
    `feat_1373_s2b_metrik_speicherformat.md`) — der tolerante Leser ist daher
    fester Codebestandteil, keine befristete Übergangshilfe.
  - Leere Liste `[]` bleibt von einem fehlenden Feld unterscheidbar (#1191):
    `[]` = bewusst alles abgewählt, fehlendes Feld = Legacy-Fallback (s.u.).
    Dieses Verhalten ändert sich durch das neue Speicherformat nicht. **Seit
    Issue #1366 (S3 Scheibe B von Epic #1372, 2026-07-26)** gilt das
    einheitlich auch für den Render-/Übersichtspfad (`resolve_enabled_metrics()`
    unten) — vorher fiel dort `[]` fälschlich auf „alle" zurück. Eine
    Auswahl, die sich vollständig auf keine bekannte Renderer-ID abbilden
    lässt, verhält sich seither identisch zu einer bewussten Leerauswahl
    (`[]`), nicht mehr wie ein fehlendes Feld.
  - Zwei unabhängige Leser lösen pro Element auf: `resolve_enabled_metrics()`
    in `src/output/renderers/compare_metric_ids.py` (Render-/Übersichtspfad)
    und `_display_config_from_active_metrics()` in
    `src/services/compare_alert.py` (Δ-Alarm-Pfad, normalisiert Neuformat-
    Einträge vor der bestehenden `_SUMMARY_KEY_TO_CATALOG_ID`-Übersetzung).
  - Bestandsumstellung:
    `scripts/migrate_1373_compare_active_metrics_format.py` (Read-Modify-
    Write, tar.gz-Sicherung, idempotent — s.
    `docs/reference/operations_playbook.md`).
  - Spec: `docs/specs/modules/feat_1373_s2b_metrik_speicherformat.md`.

  Default: Profil-spezifische Metriken aus `PROFILE_METRICS_WITH_SCALES`. Seit
  #1191 im Idealwerte-Tab um 4 weitere, bislang schalter-lose alarmfähige
  Metriken wählbar: `gust_max_kmh` (Böen), `cape_max_jkg`
  (Gewitter-Energie/CAPE), `freezing_level_m` (Nullgradgrenze), `temp_min_c`
  (Min-Temperatur). **Semantik für den Compare-Δ-Alarm (#1191):** Feld fehlt
  ganz (Key absent/`None`) = Legacy-Preset vor der Migration → konservativer
  Fallback, alle alarmfähigen Metriken feuern. Feld vorhanden — auch als leere
  Liste `[]` — = Nutzer hat im Editor bewusst (de-)aktiviert; nur gelistete
  Metriken feuern im Alarm, eine bewusst leere Liste unterdrückt sämtliche
  Compare-Δ-Alarme. Übersetzung Summary-Key → Alarm-Katalog-ID:
  `src/services/compare_alert.py::_SUMMARY_KEY_TO_CATALOG_ID`. **Schreiber
  seit #1311 (C1 von Epic #1301):** Der neue geteilte Hub-Tab
  „Wetter-Metriken" (`frontend/src/lib/components/shared/WeatherMetricsTab.svelte`,
  `context="vergleich"`) ist jetzt die EXKLUSIVE Schreib-Quelle für
  `active_metrics`. Das `notify`-Häkchen der Korridore im Wertebereiche-Tab
  schreibt `active_metrics` seither NICHT mehr
  (`corridorEditorState.ts::buildCompareCorridorSavePayload`) — es steuert nur
  noch `metric_alert_levels` (Alarm-Schwelle je Metrik), unverändert. Die
  Legacy-Semantik (absent = alle alarmfähigen feuern) bleibt davon unberührt.
- `ideal_ranges`: `Record<string, IdealRange>` — Min/Max-Idealwerte pro Metrik (z.B. `{"temp_max_c": {"min": 15, "max": 35}, ...}`). Wird vom Compare-Engine zur Bewertung verwendet.
- `hourly_metrics`: `string[]` — Ausgewählte Größen für die STUNDEN-Sektion der Vergleichs-Mail. **Seit Issue #1406 Scheibe B (E2 von #1435, 2026-08-01):** kein eigenständiges Compare-Vokabular mehr — der Vorrat ist der zentrale Wetterkatalog (`src/app/metric_catalog.py`, 24 wählbare Größen; 22 davon bekommen eine Wert-Spalte, s.u.). **Geschrieben werden Katalog-IDs** (`"temperature"`, `"humidity"`, …). **Gelesen wird dauerhaft beides:** die zehn historischen Kurzschlüssel (`temp_c`, `wind_chill_c`, `wind_kmh`, `gust_kmh`, `precip_mm`, `uv_index`, `thunder_level`, `pop_pct`, `visibility_m`, `wind_dir_deg`) bleiben als Lese-Alias bestehen — keine Migration, kein Datenumbau. Einzige Auflösungsquelle: `src/output/renderers/compare_hourly_metric_ids.py` (`FRONTEND_TO_HOURLY_METRIC_ID` = Alias-Tabelle, `resolve_hourly_metrics()` = Auflösung nach `dp_field`); die früheren Frontend-Module `compareHourlyMetricDefs.ts::ALL_HOURLY_METRICS` und `compareHourlyCatalogIds.ts` sind ersatzlos entfallen, die Bedienfläche speist sich aus derselben Katalogantwort wie Übersicht und Ausblick (`GET /api/compare/metrics`). **Zwei benannte Ausnahmen** ohne eigene Spalte: `wind_direction` (reines Merge-Signal, wandert als Kompasstext in die Wind-Zelle) und `sunshine` (`HOURLY_EXCLUDED_METRIC_IDS`, AC-11 — stündlich nur als Einstrahlung in W/m² verfügbar; die Katalogantwort meldet das als `hourlySelectable=false` samt Begründung). **Key absent/`None` heißt seit #1406 B nicht mehr „alle Spalten", sondern die ausgesprochene Vorgabemenge der neun historischen Spalten** (`HOURLY_DEFAULT_METRIC_IDS`: Temp, Feels, Wind, Gust, Rain, UV, Thdr, Rain%, Visib) — sonst spränge jeder nie eingestellte Vergleich ungefragt von 9 auf 22 Spalten. **Seit Issue #1366 + #1361 Befund 3 (S3 Scheibe B von Epic #1372, 2026-07-26):** Key absent = Default „alle sichtbar" (Legacy-Fallback); Feld vorhanden und `[]` (bewusst leer) oder vollständig unauflösbar = „keine Spalten" — der Stundenverlauf-Block entfällt dafür ganz (nicht nur die Uhrzeit-Spalte übrig), weil der Resolver diesen Fall zusätzlich auf `hourly_enabled=False` abbildet. Eine Leerauswahl im UI wird seither unbedingt als `[]` gesendet, der Key wird beim Speichern nicht mehr weggelassen (vorher: „leer/absent → alle sichtbar", `buildComparePresetSavePayload`/`buildNewComparePresetPayload` in `compareEditorSave.ts`). Details: `docs/specs/modules/compare_empty_metric_selection.md`. **Schreiber seit Issue #1299 (C2 von Epic #1301):** bedienbar im Hub-Layout-Tab (`CompareTabs.svelte`, `activeTab==="layout"`, `flushPendingLayoutSave`/`hydrateLayoutFieldsFromPreset`/`rollbackLayoutSnapshot` in `compareHubWizardBridge.ts`, Muster wie die C1-Wetter-Metriken-Bridge; die Bridge existiert seit #2276 S6f nicht mehr, die Layout-Funktionen liegen seit #2276 S4 in `shared/weather-metrics-tab/weatherMetricsCompareSave.ts`). Vorher nur über den seit S3 weggeleiteten Legacy-`CompareEditor` (`CompareInhaltSection.svelte`) erreichbar. **Seit Issue #3047 (O5, AC-10, ADR-0050):** eine gespeicherte Liste nimmt nur aus der Grundauswahl (`active_metrics`, falls gesetzt) — Schnitt in gespeicherter Folge; bleibt nichts übrig, gilt der Rückfall `HOURLY_DEFAULT_METRIC_IDS` ∩ Grundauswahl, ist auch der leer, die stündlich wählbaren Größen der Grundauswahl (der Block verschwindet nicht still). `[]`, `hourly_enabled=false` und „nie eingestellt“ bleiben wie oben (`resolve_hourly_metrics(hourly_metrics, enabled_metrics)`). **Seit #3276 (2026-11-23)** sendet der Ortsvergleich `hourly_metrics` weder beim Anlegen noch beim Speichern; den Stundenverlauf stellt nur noch die Tabelle „Was steht wo“ ein (Stand-Block unter „Soll ab #3122“).
- `outlook_metrics`: **Kennungsformat** (`string[]`), seit Issue #1848 Scheibe A2 (2026-08-20): `["temperature", "gust"]` — reine Katalog-IDs, dasselbe Vokabular wie Kanal-An/Aus, Reihenfolge, SMS-Kürzel und Schwellwerte, und dasselbe wie `hourly_metrics`. Welche **Auswertungen** eine Kennung zeigt, leitet der Katalog ab (`compare_outlook_metric_ids.derived_aggregations()`: alle Auswertungen aus `available_aggregations()`, die eine Compare-Katalogzeile haben, in dieser Reihenfolge) — Tief und Hoch derselben Größe ergeben EINE Spannen-Spalte (`9/27`, #1848 A1), eine Halbauswahl ist deshalb nicht mehr darstellbar. **Gelesen wird dauerhaft auch die Paar-Altform** `[{"metric_id": ..., "aggregation": ...}]` (ADR-0037, bis #1848 A2 das Schreibformat): sie wird beim Laden auf die Kennung reduziert, zwei Paare derselben Größe werden zu EINEM Eintrag. Geschrieben wird sie nicht mehr. Ausgewählte Größen für den 3-TAGES-AUSBLICK-Block je Ort (Katalog: alle 24 `selectable=True`-Größen mit `summary_fields` aus `src/app/metric_catalog.py` — seit #1406 B derselbe Vorrat wie beim Stundenverlauf, der früher eigene 9er-Katalog ist entfallen). Aufgelöst über `src/output/renderers/compare_outlook_metric_ids.py` gegen `compare_metric_catalog.key_for()` + `metric_catalog._METRICS`; unbekannte/ungültige Paare werden verworfen und per `logger.warning` protokolliert, Reihenfolge bleibt Auswahlreihenfolge. **Seit Issue #1361 Befund 2 + #1368 (S3 Scheibe A von Epic #1372, 2026-07-27):** Key absent/`None` = Default „die bisherigen sieben Spalten" (Temp min/max, Regen, Regen-Wahrscheinlichkeit, Wind, Böen, Gewitter, wie vor dieser Lieferung); Feld vorhanden und `[]` (bewusst leer) = der 3-Tages-Ausblick-Block entfällt für alle Orte vollständig (Überschrift UND Tabelle), analog zur `hourly_metrics`-Kopplung an `hourly_enabled=False` in `resolve_compare_render_options()`. Spaltenköpfe kommen seit #2136/ADR-0068 (2026-09-15) aus `metric_catalog.col_label` (dieselbe Quelle wie die Etappentabelle), **nicht** mehr aus `compare_metric_catalog.label`; das frühere Kollisionsargument (mehrere Temperatur-Auswertungen liefern identisch „Temp") ist durch die seit #1848 A1 bestehende Merge-/Dedup-Logik entkräftet (Restkollisionen tragen `aggregation_label_de()` als Suffix). Schreiber: `shared/OutlookLayoutControls.svelte` (bis #2346 S3 `CompareOutlookLayoutControls.svelte`) im Wetter-Metriken-Reiter — **eine geteilte Bedienfläche, zwei Flächen** (seit #3276 schreibt nur noch der Trip; der Ortsvergleich bietet diese Fläche nicht mehr): Ortsvergleich (`context="vergleich"`, mit Ein/Aus-Schalter) UND **Trip** (`context="route"`, ohne Schalter — sein Ein/Aus liegt in `report_config.show_outlook`). Der Trip schreibt seit ADR-0055 / Issue #1720 S1 ebenfalls `outlook_metrics`; die frühere ADR-0037-Aussage, der Trip bleibe ohne eigene Auswahlmöglichkeit, ist damit überholt. Die Auswahlliste zeigt seit #1848 A2 **einen Eintrag je Größe** (kein getrenntes Kästchen für Minimum und Maximum). Details: `docs/adr/0037-datengetriebener-ausblick-aus-metrik-katalog.md`, Spec `docs/specs/modules/issue_1361_1368_ausblick_konfigurierbar.md`.
- `outlook_metric_formats`: `Record<string, boolean>`, seit Issue #2049 — Sibling-Feld
  neben `outlook_metrics`, KEINE Rückkehr zur Objektform (die hatte #1848 A2 bewusst
  abgeschafft). Schlüssel = Katalog-ID, Wert `true` = „Einfach" (Wortstufe/Symbol statt
  Rohzahl), `false`/fehlender Eintrag = „Roh". Der Default ohne jeden Eintrag ist **hart
  „Roh"** — unabhängig vom Katalog-Feld `default_format_mode` (dessen Rückfall für
  `cloud_total`/`sunshine`/`wind_direction` `symbol`/`scale` wäre); der Ausblick übernimmt
  diesen Kanal-Rückfall bewusst nicht, um bestehende Trips optisch unverändert zu lassen.
  Fähig sind genau zehn Größen (`OUTLOOK_FRIENDLY_CAPABLE`, seit 2026-11-20 / #3156 nicht mehr
  handgepflegt, sondern abgeleitet aus `STELLEN_ZWEI_FORMEN` in `src/app/metric_catalog.py`,
  Stelle `outlook`; `_AMPEL_CAPABLE_METRIC_IDS` ist nur noch Alias): `wind_direction`, `cloud_total`, `cloud_low`, `cloud_mid`,
  `cloud_high`, `wind`, `gust`, `precipitation`, `rain_probability`, `sunshine`. Für alle
  anderen Größen (u.a. `thunder`, `temperature`, `wind_chill`, `cape`, `visibility`) zeigt
  der Ausblick unverändert die Rohform, unabhängig vom Feldwert. Wirkt in allen vier
  Ausgabeorten des Ausblicks (E-Mail HTML, E-Mail Klartext, E-Mail kompakt, Telegram) —
  identisch für Trip (`context="route"`) und Ortsvergleich (`context="vergleich"`), da
  beide denselben Zellenbau (`compare_outlook_metric_ids.py::format_outlook_value`)
  durchlaufen. Go braucht keine Struct-Änderung: `DisplayConfig` ist schemalos,
  `mergeConfigMap` reicht das Unterfeld automatisch durch. Schreiber:
  `shared/OutlookLayoutControls.svelte` (dieselbe Bedienfläche wie `outlook_metrics`; seit #3276 schreibt im Ortsvergleich nichts mehr, nur der Trip-Zweig).
  Spec: `docs/specs/modules/fix_2049_ausblick_darstellungsform.md`.
- `hourly_metric_formats`: `Record<string, boolean>`, seit Issue #3097 (ADR-0121 Nachtrag 3b)
  — Roh/Einfach je Zeile im **Stundenverlauf** der Orts-Vergleich-Mail (HTML und Klartext)
  und der Editor-Vorschau, Sibling-Feld neben `hourly_metrics`. Schlüssel = Katalog-ID, Wert
  `true` = „Einfach", `false`/fehlender Eintrag/Feld fehlt = „Roh" (Mail byte-gleich zum Stand
  ohne Feld). Eigener Schalter, unabhängig von `channel_layouts.email` (Vergleichstabelle) und
  `outlook_metric_formats` (Ausblick). Einfachformen: Wind/Böen Ampelpunkt (HTML) bzw.
  Wortstufe (Klartext), Wolken Symbol, Windrichtung Kompass, Regenwahrscheinlichkeit und
  Sonnenschein Wortskala, Niederschlag Stunden-Intensität (`trocken`/`leicht`/`mäßig`/`stark`,
  `format_precip_intensity`). Größen ohne Einfachform (u.a. `temperature`, `thunder`) bleiben
  Roh, auch wenn ein Eintrag gesetzt ist. Der Resolver liefert daraus `hourly[].format`
  (`simplified`/`raw`/`null`). Keine Go-Änderung (`DisplayConfig` schemalos). Schreiber:
  `compare/CompareHourlyLayoutControls.svelte` (Read-Modify-Write) bis #3276; die Datei ist seit 2026-11-23 gelöscht, der Ortsvergleich schreibt das Feld nicht mehr. Additiv auch im
  Validator-Vertrag `POST /api/_validator/compare-email-preview` (`hourly_metric_formats`).
  Spec: `docs/specs/modules/feat_3097_orte_stundenverlauf_darstellung.md`.
- `output_layout`: opaque (zukünftig) — Spalten-Reihenfolge, Formatierung per Kanal
- `schedule_config`: opaque (zukünftig) — Wiederholungs-Details

**Note:** Das Feld `forecast_hours` (24|48|72 h) ist ein Top-Level-Feld von `ComparePreset`, nicht Teil von `display_config` (Issue #764).

### Endpoints

| Method | Path | Status | Description |
|--------|------|--------|-------------|
| GET | `/api/compare/presets` | 200 | List all presets for authenticated user ([] if none) |
| GET | `/api/compare/presets/{id}` | 200 / 404 | Get single preset by ID (for detail-page view, Issue #491) |
| POST | `/api/compare/presets` | 201 / 400 / 409 | Create new preset; ID auto-generated, user_id from auth context; 409 = `id_conflict`, s. u. (Issue #2359) |
| PUT | `/api/compare/presets/{id}` | 200 / 400 / 404 / 409 | Update preset (user_id, created_at preserved from stored record); 409 = `id_conflict`, s. u. (Issue #2359) |
| DELETE | `/api/compare/presets/{id}` | 204 / 404 | Delete preset |
| POST | `/api/compare/presets/{id}/send` | 200 / 400 / 404 / 409 / 422 | Immediate send: executes comparison & emails all configured recipients regardless of schedule (Issue #627); ignores `schedule='manual'`. **Fehlende Orte (#2216):** sind alle Orte des Ortsvergleichs geloescht, antwortet der Versand mit **422** und der Meldung „Ortsvergleich '<id>' verweist auf gelöschte Orte. Ersetze die Orte im Ortsvergleich." (bewusst nicht 409). Fehlt nur ein Teil, laeuft der Versand mit den uebrigen Orten und die 200-Antwort traegt zusaetzlich `fehlende_orte` (Liste der nicht aufloesbaren Ort-IDs; leer/fehlend wenn nichts fehlt); der Scheduler-Lauf loggt eine Warnung, der Compare-Hub zeigt nach dem Test-Versand einen Hinweis. 409 = für diesen Ortsvergleich läuft bereits ein Versand (geteiltes Lock-Register `src/services/send_lock.py`, Schlüssel enthält `user_id`; Issue #2124). Der Go-Proxy reicht den Request per `context.WithoutCancel` weiter (Client-Abbruch stoppt den Versand nicht), Timeout 300 s (vorher 120 s) |

**Kennungs-Konflikt `id_conflict` (Issue #2359, POST und PUT):** Die Kennung ist bereits durch einen Trip belegt (gemeinsamer Kennungsraum, ADR-0023). Store-Sentinel `ErrKindConflict` wird über `writeSaveError` abgebildet:

| Status | Body | Scenario |
|--------|------|----------|
| 409 | `id_conflict`, `message`/`detail` aus `fach.fehler.id_conflict` (de wortgleich: „Diese Kennung ist bereits durch einen Trip oder Ortsvergleich belegt — bitte anderen Namen wählen.“; Trip-Anlage gegen Ortsvergleich: Variante `vergleich`) | `SaveComparePreset` trifft auf eine Datei fremder Art (statt 500 `store_error`) |

### Validation Rules (POST/PUT)

| Field | Constraint |
|-------|-----------|
| `name` | not empty |
| `schedule` | in `{"daily", "weekly", "manual"}` |
| `profil` | valid per `internal/model/activity_profile.go` `IsValidProfile()` (seit #1215 in model) |
| `hour_from` | 0–23 — **weiterhin von `validateComparePreset` erzwungen** (`internal/handler/compare_preset.go:120`). @deprecated Issue #1268: nicht mehr vom Editor/Versand gelesen; bestehende Werte in Request-Body werden per RMW-Spread erhalten (Bestandsschutz). Neue Presets erhalten 0 (Go Zero-Value, von der Validierung zugelassen). |
| `hour_to` | 0–23 **und** `hour_to >= hour_from` — **beide Regeln gelten weiter** (`compare_preset.go:123,126`); die API lehnt Verstöße auch nach #1268 ab. @deprecated: nicht mehr vom Editor/Versand gelesen; bestehende Werte per RMW-Spread erhalten. |
| `forecast_hours` | @deprecated Issue #1268: nicht mehr vom Versand gelesen; der Dispatch verwendet fest 96 h (Issue #1305, zuvor 48 h). Bestehende Werte werden per RMW-Spread erhalten. Frontend sends dieses Feld nicht mehr mit. |
| `empfaenger[]` | @deprecated Issue #1452: keine Validierung mehr (seit #2161) — wird ignoriert und unveraendert round-getrippt (Bestandsschutz); Empfaenger kommen aus dem Nutzerprofil. |

### Error Responses

| Status | Body | Scenario |
|--------|------|----------|
| 400 | `{"error":"validation_error","detail":"..."}` | Validation failed (see above) |
| 400 | `{"error":"bad_request"}` | JSON not decodable |
| 404 | `{"error":"not_found"}` | ID not found in user's preset list |

### Notes

- **User Isolation:** Every preset belongs to one user (read from Auth-Context). No user can see/modify another user's presets.
- **Entitäts-ID-Guard (Issue #2140 S2):** Der Pfad-Parameter `{id}` bei `PUT`/`DELETE` durchläuft vor jedem Store-Zugriff `store.ValidEntityID` (Pfadsegment-Prüfung gegen Traversal, keine Zeichen-Whitelist — Umlaute in Presets sind ohnehin serverseitig generiert und damit unbetroffen). Fehltreffer liefern den oben stehenden generischen `400 validation_error`.
- **Server-Managed Fields:** On CREATE, `id` is auto-generated (`cp-{hex}`) and `user_id` is set from context. On UPDATE, `user_id` and `created_at` are never overwritten from request body. `letzter_versand`, `top_ort_letzter_versand`, and `previous_schedule` are server-managed (not client-writable).
- **forecast_hours (Issue #764, @deprecated #1268):** Vorhersage-Horizont — Legacy-Erklärung: (24|48|72 Stunden) wurde beim Orts-Vergleich-Versand verwendet. **Seit Issue #1268:** Das Feld ist deprecated und wird vom Dispatch nicht mehr gelesen. Der Versand verwendet fest 96 h (Issue #1305, zuvor 48 h — geteilte Konstante `COMPARE_FORECAST_HOURS` in `src/services/comparison_engine.py`). Beim Bearbeiten wird der Wert aus dem Preset nicht mehr hydratisiert und nicht mehr in den Request-Body geschrieben. Die Go-API akzeptiert den Wert bei PUT zum Bestandsschutz (RMW-Spread), schreibt ihn aber nicht selbst. Neue Presets erhalten 0 (Go Zero-Value, keine Editor-Eingabe). Bekannte Limitation #1280 (s. Spec #1268): Versandzeit-Genauigkeit (Minuten vs. Stunden) sichtbar geworden; **PO-Entscheid liegt vor** (2026-07-16: Eingabe auf volle Stunden begrenzen), Umsetzung in #1280.
- **display_config (Issue #680):** Opaque JSON object stored as `map[string]interface{}` (no server-side schema validation). Contains `active_metrics` (persisted Metrik-Auswahl), `ideal_ranges` (Bewertungs-Schwellwerte), und zukünftig `output_layout` + `schedule_config`. Round-Trip beim Update: Server gibt `display_config` unverändert zurück, Frontend reicht nur geänderte Felder. Bestandsfelder erhalten sich automatisch (RMW-Semantik). **Fix #1191:** `CompareAlertService._build_eval_config` reicht `display_config` seither auch in die Δ-Alarm-Auswertung durch (vorher immer `None`, wodurch der #961-Deaktivierungs-Filter für Compare-Presets wirkungslos blieb — analog zum Trip-Pfad in `trip_alert.py`). Migrations-Skript `scripts/migrate_1191_compare_active_metrics.py` setzt auf Bestands-Presets ohne `active_metrics` einmalig den vollen Metrik-Satz (bewahrt „alles feuert", jetzt explizit + abschaltbar).
- **POST /api/compare/presets/{id}/send:** Immediate send endpoint (Issue #627). Executes comparison engine and emails `settings.mail_to` immediately, regardless of `schedule` value (bypasses time-based gating). **Seit Issue #1452 (2026-08-02):** `empfaenger` wird für die Empfängerermittlung nicht mehr gelesen — s. Section 18 für Details. If `mail_to` is missing, the send fails. Returns HTTP 200 with `{"status":"ok","winner":"<top_location>","empfaenger_count":N}` on success (`empfaenger_count` ist seit #1452 stets 1). Updates `letzter_versand` and `top_ort_letzter_versand` server-side.
- **previous_schedule Field (Issue #631):** When a preset is paused (`schedule='manual'`), the frontend sets `previous_schedule` to the prior schedule value (`"daily"` or `"weekly"`). On reactivation, `schedule` is restored from `previous_schedule`. This field is preserved across reloads (backend-persistent); altdata without this field remain unaffected (omitempty). **Seit Issue #2282 (Scheibe S1)** gibt es einen zweiten, serverseitigen Schreibpfad mit identischer Regel (leer → `"daily"`): `resume_compare_preset()` (`src/services/scheduler_dispatch_service.py`), ausgelöst durch den Inbound-Befehl `WEITER` an einem per Nachricht pausierten Ortsvergleich (Telegram/Premium-SMS/E-Mail). Beide Pfade schreiben dieselbe Datei nach demselben Muster, kein Konflikt.
- **LocationIDs Validation:** Backend does not validate that referenced location IDs exist in `data/users/{userID}/locations.json`. Invalid IDs cause errors only during send.
- **official_warnings (Issue #1258):** Identische Semantik wie beim Trip — s. Section 10.5 „official_warnings (Issue #1258)" für Feld-Format, Legacy-Fallback (`official_alert_triggers_enabled`), Migration und PUT-RMW-Verhalten (inkl. Feld-Level-Preserve von `sources`).

### Source Files

| File | Change |
|------|--------|
| `internal/model/compare_preset.go` | ComparePreset struct |
| `internal/store/compare_preset.go` | LoadComparePresets(), SaveComparePresets(), NormalizeComparePreset() |
| `internal/handler/compare_preset.go` | Handler + newComparePresetID(), validateComparePreset() |
| `internal/router/router.go` | Route-Registrierungen |

---

## 17) Google OAuth Login Endpoints (Issue #425)

**Handler:** `internal/handler/auth_oauth.go` (NEW) | **Routing:** `internal/router/router.go`

### Endpoints

| Method | Path | Status | Description |
|--------|------|--------|-------------|
| GET | `/api/auth/google/init` | 302 / 501 | Initiate Google OAuth flow (redirects to Google consent screen) |
| GET | `/api/auth/google/callback` | 302 / 400 | Handle Google OAuth callback (exchanges code for session) |

### GET /api/auth/google/init

Initiates the Google OAuth 2.0 Authorization Code flow.

**Prerequisites:**
- `GZ_GOOGLE_CLIENT_ID` must be configured (non-empty)

**Behavior:**

1. Generate random 16-byte state token (hex-encoded)
2. Set `gz_oauth_state` cookie (HttpOnly, SameSite=Lax, MaxAge=600s, Secure on HTTPS only)
3. Redirect to Google OAuth consent URL with scopes `openid email profile`

**Response:**

| Status | Behavior |
|--------|----------|
| 302 | Redirect to `https://accounts.google.com/o/oauth2/v2/auth?...state=<token>...` |
| 501 | Not Implemented — feature disabled (`GZ_GOOGLE_CLIENT_ID` not set) |

**Error Cases:**

- Config not loaded: HTTP 501
- `GZ_GOOGLE_CLIENT_ID` empty: HTTP 501

### GET /api/auth/google/callback

Handles the OAuth callback from Google. Exchanges authorization code for ID token, verifies the user, and issues a session.

**Query Parameters:**

| Param | Type | Required | Description |
|-------|------|----------|-------------|
| code | string | yes | OAuth authorization code from Google |
| state | string | yes | CSRF protection token (must match cookie) |

**Behavior:**

1. Read `gz_oauth_state` cookie; validate against `state` query param (constant-time comparison)
2. Delete `gz_oauth_state` cookie (MaxAge=-1)
3. Exchange `code` for ID token via `oauth2.Exchange()`
4. Fetch user info from `https://www.googleapis.com/oauth2/v3/userinfo`
5. Validate `email_verified: true` in userinfo
6. Lookup user by `OAuthProvider: "google"` + `OAuthSub: sub`
   - **Found:** Issue `gz_session` cookie, redirect to `/`
   - **Not Found:** under the per-address lock (ADR-0067, Issue #2147 Scheibe C) look up the `sub` again, then resolve the normalized address:
     - free address → generate new User-ID (`g-{8hex}`), create new user with normalized `email`/`mail_to` (double opt-in, ADR-0066)
     - confirmed owner without Google identity → link (`OAuthProvider`/`OAuthSub` set, `EmailVerifiedAt` and sessions unchanged), notice mail without link to the effective contact address
     - unconfirmed owner without credentials → take over (confirm, link, clear old sessions, no mail)
     - confirmed owner with another Google identity, unconfirmed owner with credentials, address only in the secondary field, or several owners → redirect to `/login?error=oauth_link_failed`, nothing written
   - Then the ADR-0066 gate: unconfirmed address → `/login?error=email_not_verified`
7. On any error (incl. unreadable account during the address scan): Redirect to `/login?error=oauth_failed` (no stack traces exposed)

**Response:**

| Status | Behavior |
|--------|----------|
| 302 | Redirect to `/` (success) or `/login?error=oauth_failed` / `/login?error=oauth_link_failed` / `/login?error=email_not_verified` (failure) |
| 400 | Invalid query parameters or malformed request |

**Error Cases:**

| Scenario | Response |
|----------|----------|
| State mismatch (CSRF attempt) | 302 to `/login?error=oauth_failed` |
| `email_verified: false` | 302 to `/login?error=oauth_failed` |
| Google userinfo endpoint unavailable | 302 to `/login?error=oauth_failed` |
| ID collision after 3 generation attempts | 302 to `/login?error=oauth_failed` |
| Network error during token exchange | 302 to `/login?error=oauth_failed` |
| Unreadable account during address scan | 302 to `/login?error=oauth_failed` |
| Address not uniquely assignable (another Google identity, unconfirmed account with credentials, secondary field only, several owners) | 302 to `/login?error=oauth_link_failed` — same code for all cases, no statement whether the address exists |

**Side Effects:**

- New `data/users/g-{8hex}/user.json` created for first-time Google users
- Session cookie `gz_session` set, unbefristet gueltig bis zum Widerruf (MaxAge 34560000 = 400 Tage, Issue #2129)
- Existing users with matching `oauth_sub` skip creation and reuse their account

### User Data Model (Modified)

**`internal/model/user.go`:**

```go
type User struct {
    // ... existing fields ...
    OAuthProvider string `json:"oauth_provider,omitempty"`
    OAuthSub      string `json:"oauth_sub,omitempty"`
}
```

- `OAuthProvider`: OAuth provider name (e.g., `"google"`)
- `OAuthSub`: OAuth subject claim (unique ID from provider)
- Fields optional (omitempty) for backward compatibility with password-auth users

### Config Parameters

**Environment Variables:**

| Var | Type | Required | Default | Description |
|-----|------|----------|---------|-------------|
| GZ_GOOGLE_CLIENT_ID | string | no | (unset) | Google OAuth 2.0 Client ID |
| GZ_GOOGLE_CLIENT_SECRET | string | no | (unset) | Google OAuth 2.0 Client Secret |
| GZ_GOOGLE_REDIRECT_URL | string | no | (unset) | Callback URL (e.g., `https://gregor20.henemm.com/api/auth/google/callback`) |

**Feature Gate:**
- If `GZ_GOOGLE_CLIENT_ID` is empty or unset:
  - Frontend buttons hidden (`data.googleEnabled = false`)
  - `/api/auth/google/init` returns HTTP 501
  - Google login is disabled

### Frontend Integration

**Login/Registration Pages:**
- `frontend/src/routes/login/+page.server.ts` — exposes `data.googleEnabled` flag
- `frontend/src/routes/register/+page.server.ts` — exposes `data.googleEnabled` flag
- Conditional button: `{#if data.googleEnabled} <a href="/api/auth/google/init">Mit Google anmelden</a> {/if}`

### POST /api/auth/logout-all — auf allen Geraeten abmelden (Issue #2129)

Authentifiziert (Cookie erforderlich, **nicht** in der Public-Allowlist der
AuthMiddleware — die Nutzerkennung kommt aus dem geprueften Merkmal).

**Request:** kein Body.

**Response 200:** `{"status":"ok"}`

**Side Effects:**
- Leert `data/users/<user_id>/sessions.json` — **alle** Anmeldungen dieses Nutzers werden ungueltig, auch die auf anderen Geraeten, und bleiben es nach einem Dienst-Neustart.
- Loescht das Cookie des aufrufenden Geraets (`MaxAge=-1`).
- Nur der eigene Nutzer ist betroffen; andere Konten bleiben unberuehrt.

**Error Responses:**

| Status | Body | Scenario |
|--------|------|----------|
| 401 | `{"error":"unauthorized"}` | kein oder ungueltiges Anmelde-Merkmal |
| 500 | `{"error":"store_error"}` | Gaesteliste nicht schreibbar |

Dieselbe Wirkung loesen **Passwortwechsel** (`PUT /api/auth/password`) und
**Passwort-Zuruecksetzen** (`POST /api/auth/reset-password`) aus. Die
**Kontoloeschung** (`POST /api/auth/account/delete`, seit #2160) entfernt die Gaesteliste mit dem
Nutzerordner. `POST /api/auth/logout` entfernt dagegen nur den Eintrag des
aufrufenden Geraets.

**Ausnahme beim Passwortwechsel:** Er meldet alle **anderen** Geraete ab, stellt
dem wechselnden Geraet aber sofort ein frisches Merkmal aus (`Set-Cookie` in
derselben Antwort). Sonst saehe der Nutzer unmittelbar nach dem Wechsel eine
Seite, deren Datenabrufe alle 401 geben. Zuruecksetzen, Kontoloeschung und
`logout-all` stellen **kein** neues Merkmal aus — wer zuruecksetzt, weil das
Passwort abgegriffen wurde, soll ausgesperrt bleiben.

**Uebergangsformat — ENTFALLEN am 2026-09-15 (#2262), kein API-Vertrag mehr.**
Das alte dreiteilige Merkmal `{userId}.{ts}.{sig}` wird an beiden Pruefstellen
wie jedes unbekannte Cookie mit 401 abgewiesen, ohne stille Hebung. Das Feld
`legacy_revoked_at` in `sessions.json` wird weder geschrieben noch gelesen;
Bestandsdateien, die es noch tragen, bleiben lesbar (unbekannte Felder werden
ignoriert) und verlieren es beim naechsten Schreiben.

### Session Handling

Google OAuth users receive the same session mechanism as password-auth users:
- Cookie: `gz_session` (format: `{userId}.{sessionId}.{timestamp}.{sig}`, signiert ueber `{userId}:{sessionId}:{timestamp}`)
- User-ID format for OAuth users: `g-{8hex}` (no dots to prevent session parsing errors)
- Session verification: `frontend/src/lib/auth.ts` → `verifySession()` zerlegt von rechts (identisch zum Go-Dienst)
- Gueltigkeit: das Merkmal gilt unbefristet, solange seine `sessionId` in `data/users/<user_id>/sessions.json` steht (Issue #2129, ADR-0060). Das alte dreiteilige Format `{userId}.{timestamp}.{sig}` wird seit dem 2026-09-15 (#2262) an beiden Pruefstellen wie jedes unbekannte Cookie mit 401 abgewiesen, ohne stille Hebung (siehe Uebergangsformat-Absatz oben). Kann die Gästeliste nicht gelesen werden (Serverfehler), antwortet die Middleware mit 503 statt 401; das Frontend bleibt dann auf der Seite (#2353).

---

## 17.1) Compare-Preset Model (Issue #458)

Das neue `ComparePreset`-Datenmodell für Auto-Briefings (Orts-Vergleiche) mit CRUD-Endpoints.

### ComparePreset Structure

```json
{
  "id": "cp-a1b2c3d4e5f6g7h8",
  "name": "Alpenvergleich",
  "user_id": "alice@example.com",
  "location_ids": ["loc-001", "loc-002", "loc-003"],
  "schedule": "daily",
  "profil": "WINTERSPORT",
  "hour_from": 6,
  "hour_to": 8,
  "empfaenger": ["alice@example.com", "bob@example.com"],
  "letzter_versand": "2026-05-29T07:00:00Z",
  "top_ort_letzter_versand": "Andermatt",
  "created_at": "2026-05-20T14:30:00Z"
}
```

### Feldliste

| Feld | Typ | Beschreibung |
|------|-----|-------------|
| id | string | Eindeutige ID (`cp-{8hex}`) |
| name | string | Benutzer-definierter Name |
| user_id | string | Besitzer-User-ID |
| location_ids | string[] | 1–5 Orts-IDs zum Vergleichen |
| schedule | enum | `"daily"` \| `"weekly"` \| `"manual"` |
| profil | enum | `"WINTERSPORT"` \| `"ALPINE_TOURING"` \| `"SUMMER_TREKKING"` \| `"ALLGEMEIN"` |
| hour_from | integer | @deprecated Issue #1268: nicht mehr vom Versand gelesen; der Versand rechnet fest über den ganzen Tag (0–23). Bleibt in Bestandsdaten zur Bestandssicherung. Neue Presets erhalten 0. |
| hour_to | integer | @deprecated Issue #1268: nicht mehr vom Versand gelesen; der Versand rechnet fest über den ganzen Tag (0–23). Bleibt in Bestandsdaten zur Bestandssicherung. |
| empfaenger | string[] | @deprecated Issue #1452: ignoriert, ohne Validierung round-getrippt (seit #2161); Empfaenger kommen aus dem Nutzerprofil |
| letzter_versand | datetime \| null | ISO-8601 UTC des letzten Versands |
| top_ort_letzter_versand | string \| null | Ort mit höchstem Score beim letzten Versand |
| created_at | datetime | Erstellungszeitpunkt (ISO-8601 UTC) |

### Endpoints

| Method | Path | Verhalten |
|--------|------|-----------|
| `GET` | `/api/compare/presets` | Alle Presets des eingeloggten Users; `[]` falls keine |
| `POST` | `/api/compare/presets` | Neues Preset anlegen → `201 Created` + Preset-JSON |
| `PUT` | `/api/compare/presets/{id}` | Preset komplett aktualisieren → `200 OK` + Preset-JSON |
| `DELETE` | `/api/compare/presets/{id}` | Preset löschen → `204 No Content`; `404` falls nicht gefunden |
| `POST` | `/api/compare/presets/{id}/send` | Versand triggern (Stub: `{"status":"queued"}` mit `200`) — echte Versand-Logik folgt #461 |

### Validierung

- `name`: erforderlich, nicht leer
- `schedule`: einer von `["daily", "weekly", "manual"]`
- `profil`: einer von `["WINTERSPORT", "ALPINE_TOURING", "SUMMER_TREKKING", "ALLGEMEIN"]`
- `hour_from`, `hour_to`: Integers in [0..23], `hour_from <= hour_to`
- `empfaenger`: @deprecated Issue #1452 — keine Validierung (seit #2161), wird ignoriert und round-getrippt
- `location_ids`: Array (leer erlaubt, aber mind. 1 Ort bei Versand sinnvoll)

### User-Isolation

Alle Endpoints filtern nach dem eingeloggten User (via `middleware.UserIDFromContext()`). Queries auf fremde Presets (`user_id ≠ authenticated user`) werden ignoriert/404.

---

## 17.2) Compare-Presets Daily Dispatch Endpoint (Issue #461, Slot-Zeitplan seit #1232 Scheibe 2a)

**Veraltet (bis #1232 Scheibe 2a):** Dispatch lief einmal täglich um 06:00 UTC und filterte grob
auf `schedule='daily'`. **Aktuell:** Der Go-Cron `compare_presets_daily` läuft **stündlich**
(`0 * * * *`, Job-Beschreibung „Compare Presets Slot-Check (hourly)"); der Python-Endpoint prüft
pro Preset die Zwei-Slot-Felder (`morning_time`/`evening_time`, s. Abschnitt 16) gegen die aktuelle
Stunde (Europe/Vienna) statt eines einzigen festen Filters. `schedule` wirkt nur noch als
Pause-Flag (`manual` = pausiert). Details: `docs/specs/modules/compare_preset_zeitplan.md`.
**Seit 2026-11-13 (Issue #2795, 1a):** Takt alle 15 Minuten (`*/15 * * * *`), Fälligkeit in Minuten (Viertelstunden-Raster), Nachholfenster 3 h, Dedupe je (Abo, Slot, Ortstag). Der Preset-Schalter `send_email` (fehlend = true) nimmt bei `false` nur die E-Mail aus dem Briefing und aus dem geerbten Orts-Alarm-Satz; ein explizit gesetztes `alert_channels.email` bleibt wirksam; Telegram/SMS/Premium-SMS unberührt.

**Handler:** `api/routers/scheduler.py` (`run_compare_presets_daily`) | **Routing:** `internal/router/router.go`

### POST /api/scheduler/compare-presets-daily

Prüft für jeden Nutzer alle Compare-Presets auf Slot-Fälligkeit zur aktuellen Stunde
(optionaler Query-Parameter `hour`, Default: aktuelle Stunde Europe/Vienna — Muster
`trigger_trip_reports`). Ein Preset ist ab der Slot-Stunde (Ortszeit) 3 Stunden lang fällig
(`stunde <= ortsstunde < stunde+3`, Prädikat geteilt mit dem Trip, #1777); ein Idempotenz-Vermerk je
(Vergleich, Slot, Ortstag, Zone) in `data/users/<id>/briefing_slots_compare.json` verhindert
Doppelversand. Vermerkt werden die Ausgänge `sent`, `no_channels`, `no_weather`;
`channels_unreachable` und Ausnahmen geben den Slot frei. Ein Speicherfehler im Vermerk zählt nur den
betroffenen Vergleich als `failed`. Fällige Presets: Morgen-Slot → Compare Engine mit `target_date=heute`,
Abend-Slot → `target_date=morgen`. Guards vor Versand: siehe `compare_alert_guard.is_silenced()`
(Issue #1467 S2 AG6: `paused_at` gesetzt, `schedule=="manual"`, oder `archived_at` gesetzt);
zusätzlich `end_date` gesetzt und in der Vergangenheit. Rendert/sendet E-Mails,
aktualisiert `letzter_versand` und `top_ort_letzter_versand`.

**Query Parameters:**

| Param | Type | Required | Description |
|-------|------|----------|-------------|
| user_id | string | no | User identifier (default: "default" for V1) |
| hour | int | no | Stunde [0..23] gegen die Slot-Fälligkeit geprüft wird (Issue #1232 Scheibe 2a, Muster `trigger_trip_reports`). Default: aktuelle Stunde Europe/Vienna. |

**Response 200:**

```json
{
  "status": "ok",
  "count": 2,
  "failed": 0,
  "duration_s": 3.412
}
```

Bei mindestens einem fehlgeschlagenen fälligen Preset (seit Issue #1290, identisches Schema zu `/api/scheduler/trip-reports`, Issue #766):

```json
{
  "status": "partial",
  "count": 1,
  "failed": 1,
  "duration_s": 2.108
}
```

**Field Definitions:**

| Field | Type | Description |
|-------|------|-------------|
| status | enum | `"ok"` wenn alle fälligen Presets erfolgreich versendet wurden, `"partial"` sobald `failed > 0` (Issue #1290; HTTP bleibt in beiden Fällen 200) |
| count | int | Anzahl erfolgreich versendeter fälliger Presets (Morgen- oder Abend-Slot), die zur geprüften Stunde fällig waren |
| failed | int | Anzahl fälliger Presets, deren Versand fehlgeschlagen ist (Issue #1290; zuvor nur intern als `error_count` geloggt, jetzt Teil der Response). Seit Issue #2286 zählt auch ein Provider-Totalausfall (alle Orte ohne Wetterdaten ⇒ `no_weather`, keine Mail) als `failed`; eine kaputte Datei in `briefings/` wird übersprungen und zählt **nicht** als `failed`. |
| duration_s | float | Laufdauer des Aufrufs in Sekunden (Issue #2286 — gleiche Feldmenge wie `/api/scheduler/trip-reports`) |

**Internal Behavior (seit Issue #1232 Scheibe 2a):**

1. Load über den zentralen Loader `load_compare_presets()`/`compare_preset_to_dict()` (`src/app/loader.py`, Issue #1250 Scheibe 1, `strict=True`) — liest seit Issue #1250 S7b per-Datei `data/users/{user_id}/briefings/*.json`, invers gefiltert auf `kind == "vergleich"` (partial-tolerant) statt der alten Single-File `compare_presets.json` (nur noch Migrations-Quelle/Rollback) — Rückgabe bleibt dieselbe Dict-Liste wie zuvor (`compare_preset_to_dict()` liefert den unveränderten Roh-Dict je Preset)
2. Für jedes Preset: Guards prüfen — via `compare_alert_guard.is_silenced()` (Issue #1467 S2 AG6): `paused_at` gesetzt → skip (pausiert); `schedule == "manual"` → skip (pausiert); `archived_at` gesetzt → skip; zusätzlich `end_date` gesetzt und `< heute` (Europe/Vienna) → skip
3. Slot-Werte lesen (Preset ohne Slot-Felder — z. B. weil die Go-Migration die Datei noch nicht neu geschrieben hat — bekommt dieselben Fallback-Defaults wie `LoadComparePresets`); Morgen-Slot fällig wenn `morning_enabled` und die Zeit `morning_time` (Viertelstunden-Raster, Vergleich in Minuten, Nachholfenster 3 h seit #2795; vorher nur `.hour == hour`) erreicht ist (`target_date=heute`), Abend-Slot analog mit `evening_time` (`target_date=morgen`); `send_email=false` unterdrückt nur die Orts-Mail
4. Für jedes fällige Preset:
   - Validate `location_ids` (warn if empty, increment `error_count`)
   - Convert `preset["profil"]` (Uppercase Go string → lowercase Python enum, fallback ALLGEMEIN)
   - Call Compare Engine with `target_date` (s. o.), `forecast_hours=COMPARE_FORECAST_HOURS` (feste geteilte Konstante, 96 h — Issue #1305, zuvor 48 h seit #1268; `preset["forecast_hours"]` wird nicht gelesen), `hour_from`, `hour_to`, `activity_profile`
   - Render Compare-Email template
   - Send via Resend to `settings.mail_to` (**seit Issue #1452, 2026-08-02:** ausschließlich die Konto-Settings des Users; `preset["empfaenger"]` wird nicht mehr gelesen — fehlt `mail_to`, wird das Preset mit `ValueError` übersprungen, s. `error_count`/Notes)
   - Call `_save_preset_status(user_id, preset_id, top_ort)` to update JSON
   - On any error: log warning, increment `error_count`, continue (no job abort)
5. Go scheduler (Cron `0 * * * *`, stündlich statt vormals einmal täglich 06:00 UTC) pingt den BetterStack Heartbeat (`GZ_HEARTBEAT_COMPARE_PRESETS` / Go `HeartbeatComparePresets`). Seit **Issue #1346** ist dieser Ping in `briefingDispatch()` **konsolidiert** und deckt den gesamten stündlichen Briefing-Versand ab: er feuert nur, wenn im selben Tick **beide** Teil-Jobs erfolgreich sind — `compare_presets_daily` (`error_count == 0`) **und** `trip_reports_hourly` (Status `ok`). Ein Trip-Briefing-Totalausfall unterdrückt den Ping (früher verdeckt) und löst zusätzlich einen edge-getriggerten MQ-Alarm an `infra` aus. **Seit Issue #1912 fallen beide Wirkungen auseinander:** Läuft der Aufruf lediglich in den Client-**Timeout**, ist der Job-Status `partial` — der Heartbeat-Ping unterbleibt (er verlangt `ok`), der MQ-Alarm aber **nicht** mehr, weil ein Timeout kein Ausfallbeweis ist. Die Ausfallerkennung trägt in diesem Fall allein der ausbleibende BetterStack-Heartbeat; ein echter Ausfall wird dadurch nach dessen `period`/`grace` gemeldet statt sofort. Der sofortige MQ-Alarm bleibt echten Fehlerantworten vorbehalten (HTTP 5xx, `failed > 0`, Verbindung verweigert).

**Error Responses:**

| Status | Body | Scenario |
|--------|------|----------|
| 200 | `{"status":"ok","count":0,"failed":0}` | No daily presets found (not an error) |
| 200 | `{"status":"ok","count":2,"failed":0}` | 2 presets processed erfolgreich, keine Fehlschläge |
| 200 | `{"status":"partial","count":1,"failed":1}` | 1 Preset erfolgreich, 1 Preset fehlgeschlagen — HTTP bleibt 200, `status` zeigt `"partial"` (Issue #1290) |

**Side Effects:**

- `data/users/{user_id}/briefings/{id}.json` (kind=vergleich) per-Datei-RMW via `save_compare_preset_status` updated with `letzter_versand` (ISO-datetime UTC) and `top_ort_letzter_versand` (string or null) for each successfully sent preset (unbekannte Felder bleiben erhalten; Issue #1250 S7b — Legacy `compare_presets.json` wird nicht mehr geschrieben)
- Email sent to `settings.mail_to` (seit Issue #1452, 2026-08-02 — nicht mehr `preset["empfaenger"]`)
- Log entries on WARNING for each failed preset

**Notes:**

- Endpoint always returns HTTP 200 regardless of `error_count`; seit Issue #1290 zeigt das `status`-Feld (`"ok"`/`"partial"`) den Fehlerfall aber im Response-Body selbst an (job success daneben weiterhin über Go-Scheduler `recordRun()` getrackt)
- Python-side heartbeat ping (`GZ_HEARTBEAT_COMPARE_PRESETS` ENV) is not called by Python; the Go scheduler handles this via `pingHeartbeat()` — seit Issue #1346 nicht mehr in `comparePresetsDaily()` selbst, sondern zentral in `briefingDispatch()` nach beiden Teil-Jobs
- BetterStack Heartbeat is pinged only when the **full briefing dispatch** succeeds: `compare_presets_daily` `error_count == 0` **and** `trip_reports_hourly` status `ok` (Readiness Principle, Issue #1346). Any preset-level error OR a trip-briefing total outage blocks the ping; the trip outage additionally fires an MQ alarm to `infra` (edge-triggered ok→error, recovery on error→ok)

---

## 18) Compare-Preset Immediate Send (Issue #627)

On-demand send for a single Compare-Preset: triggers comparison engine and emails all configured recipients immediately, bypassing schedule-based gating.

**Handler:** `api/routers/scheduler.py` (Python endpoint) | `internal/handler/compare_preset.go` (Go proxy) | **Routing:** `internal/router/router.go`

### POST /api/scheduler/compare-presets/{id}/send

Executes comparison and sends report for a single preset immediately (regardless of `schedule` value).

**Query Parameters:**

| Param | Type | Required | Description |
|-------|------|----------|-------------|
| `user_id` | string | yes | User identifier — seit Issue #2151 Scheibe A explizit Pflicht (appended by Go proxy; anti-spoofing via Auth-Context) |

**Response 200 (Success):**

```json
{
  "status": "ok",
  "winner": "Säntis",
  "empfaenger_count": 1
}
```

**Field Definitions:**

| Field | Type | Description |
|-------|------|-------------|
| status | enum | `"ok"` on success |
| winner | string | Highest-ranked location name from comparison |
| empfaenger_count | int | Number of recipients the email was sent to — **seit Issue #1452 (2026-08-02) stets `1`**, da `mail_to` ein einzelnes Settings-Feld ist (kein Preset-`empfaenger`-Array mehr als Quelle) |

**Behavior:**

1. Go proxy (`SendComparePresetHandler`) extracts `{id}` from URL, appends `user_id` from Auth-Context to query string
2. Proxy forwards POST to Python endpoint: `/api/scheduler/compare-presets/{id}/send?user_id=...`
3. Python endpoint:
   - Loads über `load_compare_presets(strict=True)` (Issue #1250 Scheibe 1) — liest seit Issue #1250 S7b per-Datei `data/users/{user_id}/briefings/*.json` mit `kind == "vergleich"` statt der alten Single-File `compare_presets.json` (nur noch Migrations-Quelle/Rollback)
   - Finds preset by `id` (404 if not found)
   - Validates `settings.mail_to` is non-empty (**seit Issue #1452, 2026-08-02:** `preset["empfaenger"]` ist inert — keine Lese-Quelle mehr für den Versand, ausschließlich die Konto-Settings des Users zählen)
   - Calls Compare Engine with `target_date=today`, `forecast_hours=COMPARE_FORECAST_HOURS` (feste geteilte Konstante, 96 h — Issue #1305, zuvor 48 h seit #1268; `preset["forecast_hours"]` wird nicht gelesen; uses preset's `hour_from`, `hour_to`, `profil`)
   - Renders Compare-Email template and sends via Resend to all recipients
   - Updates `letzter_versand` (current ISO-datetime UTC) and `top_ort_letzter_versand` (winner) in preset
   - Returns HTTP 200 with winner and recipient count

**Error Responses:**

| Status | Body | Scenario |
|--------|------|----------|
| 422 | FastAPI validation error | Missing or empty `user_id` query parameter (Issue #2151 Scheibe A) |
| 422 | `{"detail":"Preset <id>: kein Empfaenger — mail_to fehlt in den Konto-Settings"}` | Keine `mail_to`-Adresse in den Konto-Settings des Users (dokumentierte Korrektur 2026-08-02, Issue #1452 — vorheriger Stand dieser Zeile beschrieb einen `400`/`no_recipients`-Fehlerkörper, der im Code nicht mehr existiert) |
| 404 | `{"error":"not_found"}` | Preset ID not found in user's preset list |
| 500 | `{"error":"send_failed","detail":"..."}` | Email dispatch failed (network/Resend error) |

**Side Effects:**

- Email sent to `settings.mail_to` (seit Issue #1452, 2026-08-02 — nicht mehr `preset["empfaenger"]` oder ein Fallback darauf)
- `data/users/{user_id}/briefings/{id}.json` (kind=vergleich) per-Datei-RMW via `save_compare_preset_status` updated with `letzter_versand` (ISO-datetime) and `top_ort_letzter_versand` (location name) — Issue #1250 S7b
- No effect on `schedule` — paused presets (`schedule='manual'`) can still be sent immediately

**Notes:**

- Ignores `schedule` value entirely (sends even if `schedule='manual'` or `'weekly'`)
- User isolation enforced via Go proxy's `appendUserID()` function — client cannot spoof another user's `user_id`
- Idempotent for recipients (same `mail_to` re-sent on retry), but updates `letzter_versand` each time

---

## 19) Authentication Endpoints (Session + Passkey)

**Scope:** User registration, password-based login, and FIDO2 passkey-based authentication.

**Handler:** `internal/handler/auth.go` | **Middleware:** `internal/middleware/auth.go` | **Routing:** `internal/router/router.go`

### A) Password-based Authentication

#### POST /api/auth/register

User registration with email + password (HTTP 201 on success).

**Issue #2194 / ADR-0105 — generierte Konto-ID:** Ein normales Konto (ohne `is_test_user`) erhält
eine vom Server erzeugte, opake ID im Format `u-<8hex>` (`store.NewOpaqueUserID`, crypto/rand,
Kollisionsprüfung mit Wiederholung, nie Überschreiben); der Ordner heißt `data/users/u-<8hex>/`.
Ein im Body mitgesendeter `username` wird dabei **ignoriert**. Nur bei `is_test_user=true` wird
`username` als feste Konto-ID übernommen (Validator-Skript, Fixture-Konten, E2E-Testkonten; die
Prüfreihenfolge #1517 gilt für diesen Pfad weiter). Die Antwort `{"id": ...}` nennt die tatsächlich
angelegte ID; Aufrufer verwenden sie für alle Folgeschritte (Verify-Link `?user=<id>`, Login). Wird
die Registrierung mit Einladungscode (ADR-0084) eingelöst, ist die generierte ID der Einlöser.

**Request Body (normales Konto):**
```json
{"password": "geheim123", "email": "alice@example.com"}
```

**Request Body (Testkonto mit fester ID):**
```json
{"username": "validator-bot", "password": "geheim123", "email": "bot@example.com", "is_test_user": true}
```

**Betreiber-Mail bei Neuanlage (Issue #3602):** Jedes neu angelegte Nicht-Testkonto löst genau eine
deutsche Mail an `cfg.PoEmail` (`GZ_PO_EMAIL`) aus, mit Kennung, Adresse, Anmeldeweg, Sprache und
Zeitpunkt (`notifyNewUser`, `internal/handler/new_user_notice.go`). Anmeldewege: „Passwort",
„Passwort mit Einladung" (dieser Endpoint), „Google" (nur Neuanlage im OAuth-Callback), „Passkey"
(öffentliche Passkey-Registrierung), „E-Mail-Code" (Magic-Link mit freier Adresse). Login,
Google-Verknüpfung/-Übernahme und Verdrängung unbestätigter Konten lösen keine Mail aus. Versand
asynchron (15 s Timeout), fail-soft: fehlt `PoEmail`/`SMTPHost` oder scheitert der Versand, bleiben
Statuscode und Antwort unverändert, der Fehler steht nur maskiert im Log. Testkonten
(`model.IsTestAccount`) sind ausgenommen.

**Response 201:**
```json
{"id": "u-1a2b3c4d"}
```

**Validation:**
- `username` (nur bei `is_test_user=true` ausgewertet): 3–50 characters, alphanumeric + underscore
- `password`: ≥8 characters
- `is_test_user` (optional, Issue #2152/ADR-0072): `true` markiert das Konto dauerhaft als Testkonto (`user.json` → `is_test_user`). Der Testkonto-Status wird ausschliesslich aus diesem Feld gelesen (plus der festen Fixture-ID `tg-live-e2e`) — die frühere Namens-Heuristik (`test`/`tdd` im Usernamen) ist entfallen. Fehlt das Feld, ist das Konto ein normales Nutzerkonto. **Seit #2961 (ADR-0113)** nur angenommen bei `GZ_ENV=staging`, im Fixture-Modus (`GZ_TEST_FIXTURE_DIR`) oder mit gültiger Admin-Sitzung (Cookie eines Kontos aus `GZ_ADMIN_USER_IDS`); sonst `400 validation_failed`. Reservierte Kennungen (`default`, `admin`, `root`, `system`) sind nie registrierbar (`400 validation_failed`). Kennungen aus `GZ_ADMIN_USER_IDS`/`GZ_QUOTA_EXEMPT_USER_IDS` (ohne Groß-/Kleinschreibung) belegt eine Testkonto-Registrierung auch im Staging/Fixture-Modus nur mit gültiger Admin-Sitzung, sonst `400 validation_failed`.
- **Kennung belegt (#2961):** ein vorhandener Kontoordner gilt als belegt, auch ohne `user.json`; die Anlage ist exklusiv (gleichzeitige Registrierungen derselben Kennung: genau eine `201`, sonst `409 user_already_exists`).
- `email`: required (Issue #1226), minimal format check (`strings.Contains(email, "@")` — no `net/mail` parsing); **uniqueness IS enforced** (Issue #2147 Scheibe B1) — normalisiert (`TrimSpace`+`ToLower`) darf `email`/`mail_to` keinem anderen, echten (Nicht-Test-)Konto bereits gehören, geprüft unter einer prozessweiten Sperre je Adresse (`store.LockEmailAddress`)

**Check order (Issue #1517):** format checks (username length/regex, password length) → existence check (`s.UserExists`) → email presence/format → **address-uniqueness check** (Issue #2147 Scheibe B1). The existence check runs **before** the email checks, so a request for an already-registered username returns 409 regardless of whether `email` is set — previously a missing `email` on an existing username produced a misleading 400 `validation failed`.

**Error Responses:**

| Status | Body | Scenario |
|--------|------|----------|
| 400 | `{"code":"invalid_request"}` | JSON malformed (`internal/handler/auth.go:36`) |
| 400 | `{"code":"validation_failed"}` | username/password missing, too short, or wrong format (auth.go:43-56) |
| 409 | `{"code":"user_already_exists"}` | User with this ID already registered (auth.go:62-67; geprüft vor der E-Mail-Validierung) |
| 400 | `{"code":"validation_failed"}` | `email` missing (auth.go:75-79) |
| 400 | `{"error":"invalid_email"}` | `email` present but without `@` (auth.go:81-85) |
| 409 | `{"error":"email_taken"}` | `email` bereits von einem anderen, echten Konto (in `email` oder `mail_to`) getragen (Issue #2147 Scheibe B1) — kein Konto wird angelegt, keine Verifikationsmail |
| 500 | `{"code":"internal_error"}` / `{"error":"store_error"}` | Hashing-/Persistenz-Fehler oder Lesefehler bei der Adress-Eindeutigkeitsprüfung (fail-closed) (auth.go:88-93,102-106) |

Since Issue #1226, a valid `email` also triggers the existing `dispatchVerificationMail` helper (from #1219) after account creation — same Double-Opt-In flow as profile email changes. Google-OAuth account creation (`createOAuthUser`) and passkey-public account creation (`PasskeyRegisterPublicFinishHandler`) trigger the same dispatch on first-time account creation (not on existing-user login).

#### POST /api/auth/login

User login with E-Mail-Adresse (oder Konto-ID) + password, returns session cookie.

**Issue #2194 / ADR-0105 — Weiche am `@`:** Das Feld `username` trägt die Anmeldekennung. Eine
Eingabe mit `@` ist eine E-Mail-Adresse und wird über `Store.FindUsersByLoginEmail` aufgelöst
(normalisiert per Trim + Kleinschreibung, verglichen wird **nur** `email`, nie `mail_to`;
Testkonten sind ausgeschlossen). Eine Eingabe ohne `@` ist die Konto-ID und läuft unverändert über
den bisherigen ID-Pfad (dauerhaft, z.B. Testkonten, Bestandskonten ohne `email`). Kein Treffer
oder mehrere Treffer gelten gleich: genau ein bcrypt-Vergleich (Dummy), 401 `invalid_credentials`,
identischer Body. Das Verify-Gate (ADR-0066) gilt auf beiden Wegen gleich.

**Request Body:**
```json
{"username": "alice@example.com", "password": "geheim123"}
```

**Response 200:**
```json
{"id": "alice"}
```

`id` ist die **aufgelöste Konto-ID** (resolved), kein Echo der Eingabe — auch bei Login per
E-Mail-Adresse steht hier die ID des Kontos (z.B. `u-1a2b3c4d`), nie die Adresse.

**Side Effects:**
- Sets `Set-Cookie: gz_session=<userId>.<sessionId>.<timestamp>.<hmacSig>; HttpOnly; SameSite=Lax; MaxAge=34560000; Secure` (Secure flag active on HTTPS) — `<userId>` ist die aufgelöste Konto-ID

**Error Responses:**

| Status | Body | Scenario |
|--------|------|----------|
| 400 | `{"code":"invalid_request"}` | JSON malformed (auth.go:124) |
| 401 | `{"code":"invalid_credentials"}` | User not found, address unknown/ambiguous/test account, or password incorrect — same message for all |

#### POST /api/auth/forgot-password

Fordert einen Passwort-Reset an. Öffentlich, Antwort **immer** dieselbe neutrale Bestätigung
(gleicher Status und Body), unabhängig davon, ob ein Konto gefunden wird (keine Enumeration).

**Issue #2194 / ADR-0105 — Weiche am `@`:** Das Feld `username` nimmt die E-Mail-Adresse oder die
Konto-ID auf. Mit `@` sucht der Server das Konto per E-Mail-Adresse (`FindUsersByLoginEmail`, nur
`email`, ohne Testkonten); ohne `@` gilt der bisherige ID-Pfad. Nur bei genau einem Treffer geht
die Reset-Mail an dieses Konto; der Link enthält weiterhin `?user=<id>` (keine Adresse in
URL/Referer). Kein oder mehrere Treffer: keine Mail, Antwort unverändert. Der Reset-Confirm-Body
bleibt `{username, token, new_password}` mit der Konto-ID aus dem Link.

**Request Body:**
```json
{"username": "alice@example.com"}
```

#### POST /api/auth/magic-link

Fordert einen 8-stelligen Anmeldecode (15 Min gültig; bis #2961 6-stellig) für `{"email": "..."}` an. Antwort **immer**
`200 {"status":"ok"}` (keine Konto-Enumeration); `400 {"code":"invalid_request"}` nur bei leerem
Body/leerer Adresse. **Seit #2961 (ADR-0113):** höchstens 5 Code-Mails je Adresse und Stunde
(darüber dieselbe Antwort ohne Versand); ein noch gültiger Code (nicht abgelaufen, Vergleiche übrig)
wird erneut zugestellt statt ersetzt, sein Ablauf bleibt. **Legt kein Konto an** (seit #2147). Der Code geht über den
Bestätigungsmail-Weg (Resend-Sonderpfad ohne Empfänger-Allowlist), weil er wie die
Bestätigungsmail ein Adressnachweis ist. Adressen werden per `TrimSpace + ToLower` normalisiert.

#### POST /api/auth/magic-link/verify

Löst `{"email","code"}` ein. Erfolg: `200 {"id": "<userId>"}` + `gz_session`-Cookie. Der Code wirkt
genau einmal (auch bei gleichzeitigen Anfragen). Erst hier wird die Adresse X einem Konto zugeordnet
(Issue #2147, Spec `magic_link_adress_eindeutigkeit.md`):

- **Inhaber** von X = Nicht-Testkonto mit `email` oder `mail_to` gleich X. **Bestätigter Inhaber** =
  zusätzlich `email_verified_at` gesetzt und X ist seine wirksame Kontaktadresse (`mail_to`,
  ersatzweise `email`).
- Genau ein bestätigter Inhaber → Anmeldung in dieses Konto (Konto unverändert).
- Kein Inhaber → neues Konto `m-{8hex}` mit `email = mail_to = X`, sofort bestätigt.
- Genau ein unbestätigter Inhaber ohne Passwort, Passkey und Google-Verknüpfung, X ist seine
  Kontaktadresse → Konto wird bestätigt, seine bisherigen Sitzungen enden, dann Anmeldung.
- Alles andere (mehrere Inhaber, X nur im Nebenfeld, unbestätigtes Konto mit Zugangsdaten) → keine
  Anmeldung; dieselbe Antwort wie bei falschem Code. Das Log nennt nur Konto-IDs/Anzahl, nie X.

| Status | Body | Scenario |
|--------|------|----------|
| 400 | `{"code":"invalid_request"}` | JSON malformed, Adresse oder Code leer |
| 400 | `{"error":"invalid_or_expired_code"}` | Kein/abgelaufener/falscher/verbrauchter Code **oder** Adresse nicht eindeutig zuordenbar **oder** Adresse gesperrt (#2961: 5 Fehlversuche je Adresse in 15 Min, auch über Neuanforderungen hinweg → 15 Min Sperre, auch für den richtigen Code) |
| 400 | `{"error":"max_attempts_exceeded"}` | 3 Vergleiche mit diesem Code verbraucht (neuen Code anfordern) |
| 500 | `{"code":"internal_error"}` | Konten nicht lesbar / Anlage oder Bestätigung fehlgeschlagen |

### B) Passkey Authentication (WebAuthn/FIDO2)

**Issue #450** — Add WebAuthn (Face ID, Touch ID, Windows Hello, etc.) as alternative auth method alongside password. V1 is add-on (existing users keep passwords).

**Issue #467** — Discoverable credentials (login without username) via Conditional UI. Browser shows Passkeys as native autofill suggestions on username field focus (`mediation: 'conditional'`).

**Key Configuration:**
- **RP-ID (Relying Party):** wird seit Issue #2130 aus `GZ_PUBLIC_HOST` abgeleitet
  (`internal/config/webauthn.go::NewWebAuthn`/`resolveWebAuthnRP`/`deriveFromPublicHost`), nicht
  mehr als separate, leicht vergessene ENV-Variable gepflegt. Prod: `gregor20.henemm.com`
  (Default in `internal/config/config.go:39`, `GZ_PUBLIC_HOST` fehlt aktuell in der Prod-`.env`
  und trifft dort zufällig zu). Staging: `staging.gregor20.henemm.com`, sofern dort
  `GZ_PUBLIC_HOST` gesetzt ist (#2200 — bis dahin läuft Staging weiter auf dem Prod-Default).
  Explizite `GZ_WEBAUTHN_RP_ID`/`GZ_WEBAUTHN_RP_ORIGINS` bleiben als Override erhalten (z.B.
  lokal, wo `PublicHost` selbst nicht auf `localhost` zeigen soll). Die effektive RP-ID ist über
  `GET /api/health` (Feld `webauthn_rpid`) beobachtbar und wird vom Post-Deploy-Selbsttest
  (`prod_selftest.py`) gegen den erwarteten Hostnamen geprüft — vor #2130 lief Passkey in
  Produktion nie, weil der Server unbemerkt `rpId: "localhost"` sendete (#878). Details:
  `docs/specs/modules/passkey_rp_konfiguration.md`.
- **Rate-Limit:** 30 requests/hour per IP (all 7 endpoints)
- **Body-Size-Cap:** 64 KB (`http.MaxBytesReader`)
- **Challenge-TTL:** 5 minutes (in-memory store with garbage collection)

#### POST /api/auth/passkey/discoverable/begin

Initiate discoverable passkey login (no username required, public endpoint). Browser shows registered passkeys as native autofill suggestions on username field focus.

**Request Body:** `{}` (empty)

**Response 200:**
```json
{
  "mediation": "conditional",
  "publicKey": {
    "challenge": "<base64url-string>",
    "timeout": 300000,
    "rpId": "gregor20.henemm.com",
    "userVerification": "preferred"
  }
}
```

**Key Difference from V1 Login:** Top-level includes `"mediation":"conditional"` (required for browser to show autofill picker). No `allowCredentials` array (browser discovers all passkeys for this RP-ID).

**Error Responses:**

| Status | Body | Scenario |
|--------|------|----------|
| 429 | `{"error":"rate_limit_exceeded"}` with `Retry-After` header | Too many requests from this IP |
| 500 | `{"error":"begin_failed"}` | WebAuthn library error (rare) |

#### POST /api/auth/passkey/discoverable/finish

Complete discoverable passkey login. Browser provides `userHandle` from stored credential; backend looks up user by `userHandle`.

**Request Body:**
```json
{
  "id": "<base64url-credentialId>",
  "rawId": "<base64url-raw>",
  "response": {
    "clientDataJSON": "<base64url-json>",
    "authenticatorData": "<base64url-data>",
    "signature": "<base64url-sig>",
    "userHandle": "<base64url-userId>"
  },
  "type": "public-key"
}
```

**Response 200:**
```json
{"id": "alice"}
```

**Side Effects:**
- Sets `Set-Cookie: gz_session=<userId>.<sessionId>.<timestamp>.<hmacSig>; HttpOnly; SameSite=Lax; MaxAge=34560000; Secure`
- Updates `last_used_at` timestamp on the used credential
- Increments `sign_count` on the credential (cloning detection)
- ChallengeStore entry is destroyed after successful `Take()` (replay protection)

**Implementation Note:** Backend calls `DiscoverableUserHandler` callback with `userHandle` ([] byte) from response to load user by ID. User lookup fails if `userHandle` is empty or user does not exist.

**Error Responses:**

| Status | Body | Scenario |
|--------|------|----------|
| 401 | `{"error":"invalid_credentials"}` | Challenge invalid, expired (5 min), signature verification failed, user handle empty/invalid, or user not found |
| 429 | `{"error":"rate_limit_exceeded"}` with `Retry-After` header | Too many requests from this IP |

#### POST /api/auth/passkey/register/begin

Initiate passkey registration (requires valid session cookie).

**Request Body:** `{}` (empty)

**Response 200:**
```json
{
  "publicKey": {
    "challenge": "<base64url-string>",
    "rp": {
      "name": "Gregor Zwanzig",
      "id": "gregor20.henemm.com"
    },
    "user": {
      "id": "<base64url-userId>",
      "name": "<userId>",
      "displayName": "<userId>"
    },
    "pubKeyCredParams": [
      {"type": "public-key", "alg": -7},
      {"type": "public-key", "alg": -257}
    ],
    "timeout": 300000,
    "attestation": "direct",
    "authenticatorSelection": {
      "authenticatorAttachment": "platform",
      "residentKey": "preferred",
      "userVerification": "preferred"
    }
  }
}
```

**Error Responses:**

| Status | Body | Scenario |
|--------|------|----------|
| 401 | (via `AuthMiddleware`) | No valid session cookie |
| 429 | `{"error":"rate_limit_exceeded"}` with `Retry-After` header | Too many requests from this IP |

#### POST /api/auth/passkey/register/finish

Complete passkey registration (requires valid session cookie, challenge from `register/begin`).

**Request Body:**
```json
{
  "id": "<base64url-credentialId>",
  "rawId": "<base64url-raw>",
  "response": {
    "clientDataJSON": "<base64url-json>",
    "attestationObject": "<base64url-object>"
  },
  "type": "public-key",
  "label": "MacBook"  // optional: user-provided device name
}
```

**Response 201:**
```json
{
  "id": "<base64url-credentialId>",
  "label": "MacBook",
  "created_at": "2026-05-30T12:00:00Z"
}
```

**Side Effects:**
- `user.json` updated with new entry in `passkey_credentials[]` array
- Profile endpoint now returns `"has_passkey": true`

**Error Responses:**

| Status | Body | Scenario |
|--------|------|----------|
| 400 | `{"error":"challenge_expired_or_missing"}` | Challenge not in store or expired (5 min timeout) |
| 400 | `{"error":"attestation_invalid"}` | WebAuthn library signature/attestation verification failed |
| 401 | (via `AuthMiddleware`) | No valid session cookie |
| 429 | `{"error":"rate_limit_exceeded"}` with `Retry-After` header | Too many requests from this IP |

#### POST /api/auth/passkey/register/public/begin und .../finish

Public (no session required) passkey registration for brand-new, passwordless accounts — Issue
#466 V2 Add-on. **Begin** takes `{"username","email"}`, checks username availability and (Issue
#2147 Scheibe B1) e-mail-address uniqueness, then issues a WebAuthn challenge held in the
`ChallengeStore` (5 min TTL) together with the submitted address. **Finish** re-checks the address
uniqueness of exactly the address stored in the challenge entry (not a client-supplied field) under
`store.LockEmailAddress`, since the address may have been claimed by a different account between
Begin and Finish, before creating the credential-less account.

**Issue #2194 / ADR-0105:** Das neue Konto erhält eine generierte ID `u-<8hex>`
(`store.NewOpaqueUserID`); zwei Registrierungen liefern verschiedene IDs, Kollisionen werden
wiederholt, nie überschrieben.

**Error Responses (both endpoints):**

| Status | Body | Scenario |
|--------|------|----------|
| 409 | `{"error":"user_already_exists"}` | Username already taken |
| 409 | `{"error":"email_taken"}` | The e-mail address already belongs to another real account (Issue #2147 Scheibe B1) — no challenge (Begin) resp. no account/credential (Finish) is created |
| 500 | `{"error":"internal_error"}` | Read failure during the address-uniqueness check (fail-closed, Issue #2147 Scheibe B1) |

#### POST /api/auth/passkey/login/begin

Initiate passkey login (public, no auth required).

**Issue #2194 / ADR-0105 — Kennung = E-Mail-Adresse, Weiche am `@`:** Die Oberfläche fragt nach
der E-Mail-Adresse und reicht die Eingabe unverändert als `username` weiter. Mit `@` löst der
Server das Konto per E-Mail-Adresse auf (`FindUsersByLoginEmail`, nur `email`, ohne Testkonten);
ohne `@` gilt der bisherige ID-Pfad. Unbekannte, mehrfach vergebene oder einem Testkonto gehörende
Adressen liefern dieselbe Antwort wie eine unbekannte Kennung (kein Hinweis auf Existenz).

**Request Body:**
```json
{"username": "alice@example.com"}
```

**Response 200:**
```json
{
  "publicKey": {
    "challenge": "<base64url-string>",
    "timeout": 300000,
    "rpId": "gregor20.henemm.com",
    "allowCredentials": [
      {
        "type": "public-key",
        "id": "<base64url-credentialId-1>",
        "transports": ["platform", "usb"]
      }
    ],
    "userVerification": "preferred"
  }
}
```

**Error Responses:**

| Status | Body | Scenario |
|--------|------|----------|
| 401 | `{"error":"invalid_credentials"}` | User not found or has no passkeys |
| 429 | `{"error":"rate_limit_exceeded"}` with `Retry-After` header | Too many requests from this IP |

#### POST /api/auth/passkey/login/finish

Complete passkey login (public, no auth required).

**Request Body:**
```json
{
  "id": "<base64url-credentialId>",
  "rawId": "<base64url-raw>",
  "response": {
    "clientDataJSON": "<base64url-json>",
    "authenticatorData": "<base64url-data>",
    "signature": "<base64url-sig>"
  },
  "type": "public-key"
}
```

**Response 200:**
```json
{"id": "alice"}
```

**Side Effects:**
- Sets `Set-Cookie: gz_session=<userId>.<sessionId>.<timestamp>.<hmacSig>; HttpOnly; SameSite=Lax; MaxAge=34560000; Secure`
- Updates `last_used_at` timestamp on the used credential
- Increments `sign_count` on the credential (cloning detection)

**Error Responses:**

| Status | Body | Scenario |
|--------|------|----------|
| 401 | `{"error":"invalid_credentials"}` | Challenge invalid, expired (5 min), signature verification failed, or user deleted |
| 429 | `{"error":"rate_limit_exceeded"}` with `Retry-After` header | Too many requests from this IP |

#### DELETE /api/auth/passkey/credentials/{id}

Remove a registered passkey (requires valid session cookie).

**Path Parameter:**
- `id`: Base64URL-encoded credential ID

**Response 200:**
```json
{"status": "deleted"}
```

**Validation & Safety:**
- Returns 400 if user has no password hash AND this is their only credential (lock-out prevention)

**Error Responses:**

| Status | Body | Scenario |
|--------|------|----------|
| 400 | `{"error":"cannot_remove_last_passkey_without_password"}` | User would be locked out (no password, last passkey) |
| 401 | (via `AuthMiddleware`) | No valid session cookie |
| 404 | `{"error":"not_found"}` | Credential ID not found in user's list |
| 429 | `{"error":"rate_limit_exceeded"}` with `Retry-After` header | Too many requests from this IP |

### C) Profile & Session Status

#### GET /api/auth/profile

Returns authenticated user profile (requires valid session cookie).

**Response 200:**
```json
{
  "id": "alice",
  "display_name": "Alice Schmidt",
  "email": "alice@example.com",
  "mail_to": "alice@example.com",
  "sms_to": "+49151XXXXXXXX",
  "tier": "free",
  "sms_allowed": false,
  "requested_tier": "standard",
  "requested_at": "2026-07-07T14:00:00Z",
  "premium_sms_allowed": false,
  "premium_sms_reply_state": "none",
  "premium_sms_reply_to": "15551234567",
  "premium_sms_reply_at": "2026-08-05T12:00:00Z",
  "has_passkey": true,
  "has_password": true,
  "passkeys": [
    {
      "id": "<base64url-credentialId>",
      "label": "MacBook",
      "authenticator_name": "iCloud Keychain",
      "created_at": "2026-05-30T12:00:00Z",
      "last_used_at": "2026-05-30T15:30:00Z"
    },
    {
      "id": "<base64url-credentialId-2>",
      "label": "iPhone",
      "authenticator_name": "Windows Hello",
      "created_at": "2026-05-25T10:00:00Z",
      "last_used_at": "2026-05-29T08:15:00Z"
    }
  ],
  "passkey_prompt_dismissed": false,
  "role": "user"
}
```

**Field Definitions:**

| Field | Type | Description |
|-------|------|-------------|
| id | string | User identifier (immutable; also used as fallback display if `display_name` empty) |
| display_name | string | User's chosen display name (optional, max 50 chars); shown in UI instead of `id` if set; null/empty if not configured |
| email | string | Email address (for display only) |
| email_verified | bool | Abgeleitet aus `user.json` → `email_verified_at` (gesetzt = `true`); **always present** (`internal/handler/auth.go`, `profileResponse`). Der Zeitstempel selbst wird nie ausgeliefert |
| mail_to | string | Email recipient for trip reports (can differ from email) |
| sms_to | string | SMS recipient phone number (international format, e.g. `+49151XXXXXXXX`); empty if not configured. Versand nur, wenn die Nummer bewiesen ist (`sms_verified`) — Wirkstelle `src/app/config.py::with_user_profile` (Issue #2406) |
| sms_verified | bool | Issue #2406: abgeleitet — `sms_verified_number` (getrimmt) nicht leer UND gleich `sms_to` (getrimmt) (`internal/handler/sms_verify.go::smsVerifiziert`); **always present** (kein `omitempty`). Dieselbe Frage wie die Versandsperre in `config.py` |
| pending_sms_to | string | Issue #2406: neue, noch unbestätigte Nummer eines Kontos mit bereits bestätigter Nummer; `omitempty`. Wird erst durch `POST /api/auth/sms/verify` nach `sms_to` befördert |
| telegram_chat_id | string | Verknüpfte Telegram-Chat-ID; `omitempty`. Einziger Schreiber `POST /api/internal/telegram-connect`, `PUT` nimmt nur den Leerstring (Issue #2141, s. u.) |
| tier | string | User's level: `free`/`standard`/`premium` (Issue #1068, Slice 1 of Epic #1067); always present, defaults to `free` if unset on the underlying `user.json` (fallback happens only at read time, never written back); display-only in this slice, no channel or alert-frequency enforcement yet |
| sms_allowed | bool | Whether SMS channel is available for this user (Issue #1069, Slice 2 of Epic #1067); `true` if `tier` is `standard` or `premium`, `false` for `free`; determines server-side channel-gating in report-dispatch and alert-dispatch |
| requested_tier | string | Level change requested by the user via `POST /api/auth/tier-change-request` (Issue #1071, Slice 4 of Epic #1067); `omitempty` — absent/empty if no request is pending. Does not change `tier` itself; only the PO setting `tier` manually clears the pending state (once `requested_tier == tier`, the frontend Pending-hint disappears) |
| requested_notified_at | string (RFC3339) | Issue #2436 — set only after the operator mail was sent successfully for the current request; `omitempty` — absent means the operator was NOT notified (frontend shows a warning). Cleared on every new request and on admin approval |
| requested_at | string (RFC3339) | Timestamp of the pending tier-change request set alongside `requested_tier`; pointer type server-side so it is omitted entirely (not a zero-value timestamp) when no request is pending |
| premium_sms_allowed | bool | Whether the Premium-SMS channel (Garmin inReach) is available (Issue #1717 S3); **always present**. Own tariff gate `model.PremiumSmsAllowed` — `true` **only** for `tier == "premium"`, deliberately NOT derived from `sms_allowed` (which also lets `standard` through). Otherwise a `standard` user could tick a channel the dispatch path blocks anyway (#1676 S2a AC-8) |
| premium_sms_reply_state | string | Server-derived state of the learned reply address (Issue #1717 S3): `none` (device never reported), `stale` (reported but past the expiry), `fresh` (valid); **always present**. Derived from `PremiumSmsReplyTo`/`PremiumSmsReplyAt` via `model.DerivePremiumSmsReplyState` against `model.PremiumSmsReplyTTL` (30 days, Go pendant of `PREMIUM_SMS_REPLY_TTL` in `src/output/channels/premium_sms.py`; drift guard: `tests/test_premium_sms_ttl_drift.py`). The UI follows this field only and never recomputes the deadline — otherwise a third copy of the number would exist |
| premium_sms_reply_to | string | The learned Garmin reply address (Issue #1717 S3, raw value); `omitempty` — absent while the device has never reported. Read-only: the sole writer is the internal endpoint `POST /api/internal/premium-sms-learn` (#1676 S1), `PUT /api/auth/profile` does **not** accept it |
| premium_sms_reply_at | string (RFC3339) | When that address was learned (Issue #1717 S3, raw value — here the timestamp *is* the payload, unlike `email_verified_at` which is never exposed); pointer server-side so it is omitted entirely instead of a zero-value timestamp. Same read-only rule as `premium_sms_reply_to` |
| has_passkey | bool | Whether user has registered any passkeys |
| has_password | bool | Issue #2160 (ADR-0081): Konto hat ein Passwort (abgeleitet aus `password_hash != ""`, der Hash wird nie ausgeliefert); **always present** (Muster `has_passkey`). Der Löschen-Dialog zeigt daran ein Passwortfeld; der Lösch-Code steht immer zur Wahl |
| passkeys | array | List of registered WebAuthn credentials (empty if `has_passkey=false`) |
| passkey_prompt_dismissed | bool | Whether the user has declined the one-time passkey setup offer (Issue #2248); **always present**. Persisted server-side so the dismissal holds across devices; absent/`false` on the underlying `user.json` both mean "not dismissed" |
| pending_contact_address | string | Issue #2147 Scheibe B2: eine noch nicht bestätigte, ausstehende neue Kontaktadresse; `omitempty` — fehlt, solange keine Änderung aussteht. `email`/`mail_to` zeigen bis zur Bestätigung weiterhin die alten, wirksamen Werte; `email_verified` bleibt in dieser Zeit `true`. Wird erst über `POST /api/auth/verify-email` bestätigt (dann verschwindet dieses Feld und `mail_to`/`email` übernehmen den Wert) |
| role | string | Issue #2155 S1 (ADR-0078): abgeleitete Rolle `admin`\|`user`; **always present** in `GET`. `admin` genau dann, wenn die Kennung in `GZ_ADMIN_USER_IDS` steht, sonst `user`. Nicht schreibbar: wird nie aus `user.json` gelesen oder dorthin geschrieben, ein mitgesendetes `role` in `PUT /api/auth/profile` wird ignoriert |
| onboarding_pending | bool | Issue #2521 S2: neues Konto, dem die Startseite Willkommens-Kachel und „Startklar"-Checkliste zeigt; **always present**. Read-only (nur der Anlegeweg setzt es) |
| onboarding_dismissed | bool | Issue #2521 S2: Willkommens-Kachel weggeklickt; **always present**. Über `PUT /api/auth/profile` schreibbar |
| checklist_dismissed | bool | Issue #2521 S2: Checkliste weggeklickt; **always present**. Über `PUT /api/auth/profile` schreibbar |
| test_mail_sent_at | string (RFC3339) | Issue #2521 S2: Zeitpunkt der letzten erfolgreichen Testmail (`POST /api/notify/test`, `channel=email`); `omitempty`, read-only. Nur informativ in der Checkliste |
| first_briefing_at | string (RFC3339) | Issue #2521 S2: Zeitpunkt des ersten **planmäßigen** Briefings (Trip oder Ortsvergleich, nicht on-demand/Testversand); `omitempty`, read-only, wird einmalig gesetzt (`src/services/first_briefing.py`) |

`PUT /api/auth/profile` nimmt von den Onboarding-Feldern **nur** `onboarding_dismissed` und `checklist_dismissed` an (Merge-Semantik, andere Felder bleiben unberührt); `onboarding_pending`, `test_mail_sent_at` und `first_briefing_at` werden ignoriert.

**Error Responses:**

| Status | Body | Scenario |
|--------|------|----------|
| 401 | (via `AuthMiddleware`) | No valid session cookie or session expired |

#### POST /api/notify/test

Issue #2521 S2 (ADR-0092). Body `{"channel": "email"|"telegram"}`. Go proxyt an den Python-Core (`src/services/channel_test_service.py`) mit der `user_id` des Aufrufers.

- `channel=email`: geht über die **normale Versandkette** an die **bestätigte Profiladresse** (`mail_to`, `email_verified_at` gesetzt) des Nutzers — nicht mehr über den Test-Postausgang (löst den entsprechenden Teil von `fix_1412_s4a` ab).
- **Sperren** (Antwort HTTP 200 mit `{"error": "..."}`, kein Versand): fehlende oder unbestätigte Adresse, sowie Kennung `default`.
- Erfolg: `{"status": "ok"}`. Nur dann setzt die Go-Schicht `test_mail_sent_at` im Profil des Aufrufers (Fehler des Core melden HTTP 200 + `error`, HTTP 200 allein genügt nicht).

#### PUT /api/auth/profile

Update authenticated user profile (requires valid session cookie).

**Request Body:**
```json
{
  "display_name": "Alice S.",
  "mail_to": "alice+briefings@example.com",
  "sms_to": "+49151XXXXXXXX"
}
```

**Response 200:**
Returns updated profile object (same as `GET /api/auth/profile`).

**Validation:**
- `display_name`: Optional, max 50 characters; trimmed (leading/trailing whitespace removed); empty or whitespace-only strings unset the field (reverts to fallback: `id`)
- `mail_to`: Optional, any non-empty string (no format validation)
- **`email`/`mail_to` uniqueness (Issue #2147 Scheibe B1):** zwei getrennte Prädikate. **Breit**
  ("Feld geändert"): Feld gesendet UND normalisierter (`TrimSpace`+`ToLower`) Wert ungleich
  normalisiertem Bestand — leer zählt hier als Wert. Löst wie schon vor B1 (Issue #1219) den Reset
  von `email_verified` aus und ruft `dispatchVerificationMail` auf, unverändert auch beim Leeren
  eines Felds — ob dabei tatsächlich eine Mail rausgeht, hängt an der verbleibenden wirksamen
  Kontaktadresse (`mail_to`, Rückfall `email`; sind beide leer, wird kein Token erzeugt und nichts
  versendet). **Schmal** ("geändert UND belegbar"): zusätzlich neuer Wert nicht leer — nur
  dieses engere Prädikat löst die Belegt-Prüfung aus (`store.IsAddressTakenByOtherAccount`,
  `excludeUserID` = eigenes Konto); Leeren kann nie `409` auslösen. Ein reiner
  Schreibweise-Unterschied (`Foo@X.de` → `foo@x.de`) erfüllt **keines** der beiden Prädikate — kein
  Reset, keine Mail, keine Sperre. Alle vom breiten Prädikat betroffenen Adressen — bei Leeren auch
  die frei werdende alte Adresse — werden sortiert+dedupliziert unter `store.LockEmailAddress`
  gesperrt (feste Reihenfolge gegen Verklemmung bei gegenseitigem Adress-Tausch); das eigene Konto
  wird dabei frisch geladen (Read-Modify-Write). Ist die Zieladresse bereits einem anderen, echten
  Konto zugeordnet → `409 {"error":"email_taken"}`, das **gesamte** Update (auch andere
  mitgeschickte Felder) wird verworfen, nichts gespeichert, keine Mail versendet.
- **Ausstehende Änderung statt Sofort-Reset bei bestätigtem Konto (Issue #2147 Scheibe B2):** Ändert
  sich dabei die **wirksame** Kontaktadresse (`mail_to`, Rückfall `email`) eines bereits bestätigten
  Kontos (`email_verified: true`) auf eine neue, nicht belegte Adresse, wird `email`/`mail_to`
  **NICHT** sofort überschrieben und `email_verified` bleibt `true` — statt des früheren
  Sofort-Resets entsteht eine ausstehende Änderung (`pending_contact_address` in der Antwort), die
  Bestätigungsmail geht an die neue Adresse, wirksam wird sie erst über `POST /api/auth/verify-email`.
  Ändert sich nur ein NICHT wirksames Feld, oder ist das Konto noch unbestätigt, gilt weiterhin die
  bisherige Sofort-Logik (Reset/Mail wie oben beschrieben). Details:
  `docs/specs/modules/adresswechsel_nach_bestaetigung.md`.
- `sms_to`: Optional, any string (no format validation). **Nummernwechsel (Issue #2406)** greift nur, wenn der
  neue Wert sich von `sms_to` UND (bei nicht leerem Wert) von `pending_sms_to` unterscheidet — wiederholtes
  Speichern ist ein No-op und löst keinen bezahlten Codeversand aus. Fälle: **leer** → `sms_to`,
  `pending_sms_to`, `sms_verified_number`, `sms_verified_at` und `sms_verification.json` werden gelöscht;
  **keine bestätigte Nummer** → direkt nach `sms_to` (bis zur Bestätigung für den Versand gesperrt);
  **bestätigte Nummer vorhanden** → neue Nummer nur nach `pending_sms_to`, die alte bleibt wirksam. Ein
  Bestätigungscode geht nur bei `sms_allowed` (Tarif ≥ standard) raus, Mengenbremse 3/h (eigener
  `MailFloodLimiter`, `router.go`), sonst `429`. Details s. „SMS-Nummer-Verifikation“ unten
- `passkey_prompt_dismissed`: Optional bool (Issue #2248); sets whether the one-time passkey setup offer stays hidden
- Empty strings allowed (unset field)
- **Not accepted (Issue #1717 S3, AC-7):** `premium_sms_reply_to`, `premium_sms_reply_at`,
  `premium_sms_reply_state`, `premium_sms_allowed`. The decode struct does not contain them, so
  sending them is silently a no-op — the learned reply address stays writable **only** by the
  internal learning endpoint (#1676 S1). Were it editable, the S2a promise "recipient is
  exclusively the learned reply address, never configuration" would collapse: a user could enter a
  foreign number and have paid Premium-SMS delivered there. Guarded by
  `internal/handler/profile_test.go::TestUpdateProfileHandlerIgnoresPremiumSmsReplyFields`
- **`telegram_chat_id` accepts only the empty string (Issue #2141):** die Chat-ID ist eine
  Identitätszuordnung, keine Einstellung, und wird ausschließlich über den localhost-gesperrten
  Einmal-Token-Flow gesetzt (`POST /api/internal/telegram-connect`, siehe unten). Sendet dieser
  Endpoint `{"telegram_chat_id":""}`, wird die bestehende Verknüpfung gelöscht ("Telegram trennen"
  im Konto-Bereich); ein nicht-leerer Wert wird stillschweigend ignoriert — kein 400, die Antwort
  zeigt weiterhin den zuvor gespeicherten Wert. Ohne diese Sperre könnte ein Nutzer die Chat-ID
  eines fremden Kontos übernehmen und dessen Telegram-Nachrichten mitlesen bzw. eigene als dieses
  Konto empfangen (Chat-ID-Hijacking). Guarded by
  `internal/handler/profile_telegram_chat_id_test.go`

**Error Responses:**

| Status | Body | Scenario |
|--------|------|----------|
| 400 | `{"error":"bad_request"}` | JSON not decodable |
| 401 | (via `AuthMiddleware`) | No valid session cookie or session expired |
| 409 | `{"error":"email_taken"}` | changed `email`/`mail_to` already belongs to another real account (Issue #2147 Scheibe B1) — entire update discarded, nothing saved |
| 429 | `{"error":"rate_limit_exceeded"}` with `Retry-After` header | Issue #2404: das interne `MailFloodLimiter`-Kontingent (10 Bestätigungsmails/Stunde je User-ID UND je Zieladresse, unabhängig gezählt) ist ausgeschöpft, wenn diese Anfrage eine wirksame Adressänderung auslösen würde — der **gesamte** Request wird verworfen, `SaveUser` läuft nicht, auch harmlose Felder im selben Request (z. B. `display_name`) bleiben unverändert |
| 500 | `{"code":"internal_error"}` | Lesefehler bei der Adress-Eindeutigkeitsprüfung (fail-closed, Issue #2147 Scheibe B1) |

#### POST /api/internal/telegram-connect

Internal endpoint, localhost-only (`requireLocalOnly`) — called only by the Python
`InboundTelegramReader` after a user sends `/start <token>` to the Telegram bot. Resolves the
one-time deep-link token issued by `GET /api/auth/telegram-link` to a `user_id` and persists the
sending chat's `chat_id` on that user (Issue #2141: erst nach einer Eindeutigkeitsprüfung).

**Request Body:**
```json
{
  "token": "<hex token from GET /api/auth/telegram-link>",
  "chat_id": "55501"
}
```

**Response 200:**
```json
{"status": "ok"}
```

**Error Responses:**

| Status | Body | Scenario |
|--------|------|----------|
| 400 | `{"error":"bad request"}` | JSON not decodable, or `token`/`chat_id` empty |
| 404 | `{"error":"user not found"}` | Token resolved to a `user_id` whose `user.json` no longer exists |
| 409 | `{"error":"chat_id_already_linked"}` | **(Issue #2141)** `chat_id` is already linked to a **different** real user's account — re-connecting the account that already owns it is explicitly not a conflict (200); test users (`model.IsTestAccount`) never trigger this and never win a collision, see `internal/store/user.go::FindUserByTelegramChatID` (#2152, ADR-0072). `SaveUser` does not run in this case, the existing owner's link is untouched |
| 422 | `{"error":"token invalid or expired"}` | Token unknown or past its 24h TTL |
| 500 | `{"error":"lookup failed"}` | `FindUserByTelegramChatID` failed |
| 500 | `{"error":"save failed"}` | `SaveUser` failed |
| 401 | `{"error":"unauthorized"}` | **(Issue #2159)** Header `X-GZ-Core-Auth` fehlt oder ist falsch (`coreauth.RequireCoreAuth`, ADR-0062) |
| 503 | `{"error":"core_auth_not_configured"}` | **(Issue #2159)** Go-seitig ist `GZ_CORE_SHARED_SECRET` nicht gesetzt (fail-closed) |
| 403 | `forbidden` (plain text) | Request did not originate from `127.0.0.1`/`::1`, or arrived via a proxy header (`requireLocalOnly`) |

**Notes:**
- Auth: Header `X-GZ-Core-Auth` (gemeinsames Geheimnis), gesendet von `lib.go_internal.post_internal`. Python-`/health` zeigt die wirksame Go-Basis-URL im Feld `go_api_url` (kein Secret).
- Uniqueness check and `SaveUser` run under the same process-wide mutex (`telegramConnectMu`) to
  close a TOCTOU window between two concurrent connect attempts targeting the same `chat_id`
  (Issue #2141).

#### POST /api/internal/premium-sms-learn

Internal endpoint, localhost-only (`requireLocalOnly`) — called by the Python `InboundSmsReader`
after polling the seven.io journal and finding a message addressed to the service number
(`to == SERVICE_NUMBER`, Issue #2323; previously gated on the Garmin `inreachlink.com` marker in
the message text). Resolves the incoming sender number (`from`) to a `user_id` (checking for a
stored, fresh reply address or a valid link code) and persists the address on that user (Issue
#1676 S1, improved by Issue #2154 Scheibe A, gate corrected by Issue #2323).

**Request Body:**
```json
{
  "from": "491501234567",
  "code": "XXABC234",
  "dry_run": false
}
```

- `from` (string, required): The sender phone number from the SMS.
- `code` (string, optional): Link code in the format `XX` + 5 letters (no I/L/O) + 3 digits (no
  0/1), or the older `XX` + 3 letters + 3 digits, case-insensitive (ADR-0116, Issue #2323)
  issued by `POST /api/auth/premium-sms-link-code`. Since ADR-0116 (Issue #2961) a **valid code
  always wins**, even against a fresh stored reply address of another account; a wrong code
  counts as a failed attempt but does not override the sender's own unique fresh stored match.
  Without code, exactly one fresh stored match (within `PremiumSmsReplyTTL`, 30 days) confirms.
  Rate limit before any comparison: 3 failed attempts per sender number and 30 overall per
  sliding hour (429 `link_code_rate_limited`). On success the address is stored on the target
  and **removed from every other account** (a reply address belongs to at most one account).
- `dry_run` (bool, optional): If `true`, the endpoint returns the resolution outcome without
  calling `SaveUser` — structurally unreachable, independent of success or failure.

**Response 200 (dry_run=false, match found):**
```json
{
  "status": "ok",
  "user_id": "user-123",
  "masked_from": "49150123****7"
}
```

**Response 200 (dry_run=true, match found):**
```json
{
  "status": "dry_run",
  "outcome": "would_learn",
  "user_id": "user-123",
  "masked_from": "49150123****7"
}
```

**Response 200 (dry_run=true, no match):**
```json
{
  "status": "dry_run",
  "outcome": "would_skip",
  "reason": "no_unique_premium_candidate"
}
```

`reason` also takes the value `stored_reply_to_ambiguous` when two or more Premium users hold a
fresh stored match on the same `from` and no resolving `code` was provided (Issue #2328).

**Error Responses:**

| Status | Body | Scenario |
|--------|------|----------|
| 400 | `{"error":"bad_request"}` | JSON not decodable, or `from` empty |
| 401 | `{"error":"unauthorized"}` | **(Issue #2159)** Header `X-GZ-Core-Auth` fehlt oder ist falsch (ADR-0062); der Python-Leser behandelt 401/403/503 als vorübergehend (Lesezeiger rückt nicht vor) |
| 503 | `{"error":"core_auth_not_configured"}` | **(Issue #2159)** Go-seitig ist `GZ_CORE_SHARED_SECRET` nicht gesetzt (fail-closed) |
| 403 | `forbidden` (plain text) | Request did not originate from `127.0.0.1`/`::1`, or arrived via a proxy header (`requireLocalOnly`) |
| 409 | `{"error":"skipped","reason":"no_unique_premium_candidate"}` | No Premium user with a stored match to `from` exists, and no `code` provided, or no single unambiguous Premium candidate exists |
| 409 | `{"status":"skipped","reason":"stored_reply_to_ambiguous"}` | Two or more Premium users hold a fresh stored match on `from` (Garmin reuses reply addresses from a rotating pool) and no `code` resolved the collision — no user record is written (Issue #2328) |
| 409 | `{"status":"skipped","reason":"verified_phone"}` | **(Issue #3652, AC-5)** `from` ist die bestätigte Handynummer (`sms_verified_number`) eines Kontos — sie wird nie als Garmin-Rückadresse gelernt, auch nicht mit gültigem `code` und auch nicht im Trockenlauf; bestehende Rückadressen bleiben unverändert |
| 429 | `{"error":"too_many_requests"}` | Global rate limit for unsuccessful code comparisons exhausted |

#### POST /api/auth/tier-change-request

Requests a level change (Free/Standard/Premium) for the authenticated user (Issue #1071, Slice 4
of Epic #1067). Vermerkt den Antrag per Read-Modify-Write in `user.json`
(`requested_tier`/`requested_at`) und versendet die Benachrichtigungsmail an den PO
(`PO_EMAIL`/`cfg.PoEmail`) **synchron mit 15 s Timeout** (Issue #2436); `requested_notified_at` wird nur
nach erfolgreichem Versand gesetzt und bei jedem neuen Antrag zuerst zurückgesetzt. Das effektive `tier`-Feld wird durch diesen Endpoint **nicht**
verändert — Freigabe erfolgt weiterhin manuell durch den PO.

**Request Body:**
```json
{
  "requested_tier": "standard"
}
```

**Response 200:** (Antrag ist in jedem Fall gespeichert; `po_notified` sagt, ob der Betreiber erreicht wurde — `false` bei fehlendem `PO_EMAIL`/`SMTP_HOST`, Versandfehler oder Timeout)
```json
{"status": "ok", "po_notified": true}
```

**Error Responses:**

| Status | Body | Scenario |
|--------|------|----------|
| 400 | `{"code":"invalid_request"}` | JSON not decodable |
| 400 | `{"error":"invalid_tier"}` | `requested_tier` not one of `free`/`standard`/`premium` |
| 400 | `{"error":"already_current_tier"}` | `requested_tier` equals the user's current effective `tier` |
| 404 | `{"error":"not_found"}` | No user found for the authenticated `user_id` |
| 500 | `{"error":"store_error"}` | `SaveUser` failed |
| 401 | (via `AuthMiddleware`) | No valid session cookie or session expired |

**Notes:**
- Mail-Versand ist "fire and forget" (Goroutine + 20s-Timeout, analog `ForgotPasswordHandler`): ein
  fehlschlagender/timeout-behafteter Mailversand oder ein leeres `PO_EMAIL`/`SMTP_HOST` blockiert
  die bereits gesendete `200`-Antwort nicht — der Antrag ist unabhängig vom Mail-Ergebnis
  persistiert.
- Kein Dedup, kein Clear-Endpoint, kein Rate-Limiting über die Session-Auth hinaus — siehe
  `docs/specs/_archive/modules/issue_1071_tier_change_request.md` (Known Limitations).

#### Kontoloeschung mit Re-Auth (Issue #2160, ADR-0081)

Der frühere Endpunkt `DELETE /api/auth/account` ist entfallen (Route entfernt, 404/405). Beide
neuen Endpunkte sind anmeldepflichtig (nicht in der Public-Allowlist); die Nutzerkennung kommt
ausschließlich aus dem Auth-Kontext.

**POST /api/auth/account/delete** — löscht das eigene Konto nach frischem Nachweis.

Request: `{"password": "…"}` ODER `{"code": "123456"}`. Konten ohne Passwort (`has_password:
false`) können nur den Lösch-Code nutzen. Ist `password` gesetzt, wird nur das Passwort geprüft
(der Lösch-Code bleibt unberührt).

Wirkung bei Erfolg (`200 {"status":"deleted"}`, Sitzungs-Cookie gelöscht): Telegram-Tokens des
Nutzers (persistiert in `data/telegram_tokens.json`), Login-OTPs für `email`, `mail_to` und
`pending_contact_address`, der Lösch-Code und `data/users/<id>/` (inkl. Gästeliste) sind weg.

| Status | Body | Wann |
|--------|------|------|
| 400 | `{"error":"reauth_required"}` | weder `password` noch `code` |
| 401 | `{"error":"unauthorized"}` | nicht angemeldet |
| 403 | `{"error":"wrong_password"}` | falsches Passwort / Passwort bei passwortlosem Konto |
| 403 | `{"error":"invalid_code"}` | Lösch-Code falsch, abgelaufen (15 min), verbraucht oder nach 3 Fehlversuchen gesperrt |
| 404 | `{"error":"not_found"}` | Nutzer existiert nicht (mehr) |
| 429 | `{"error":"rate_limit_exceeded"}` | mehr als 5 Aufrufe je IP in 15 min (geteilte IP-Middleware) |
| 500 | `{"code":"internal_error"}` | Token-Store oder Ordner nicht löschbar — Ordner bleibt, Löschung wiederholbar |

**POST /api/auth/account/delete-code** — verschickt einen 6-stelligen Lösch-Code
ausschließlich an die wirksame Adresse (`mail_to`, sonst `email`; nie an
`pending_contact_address`). Request-Body leer bzw. `{}`. Der Code wird erst nach erfolgreichem
Versand gespeichert (eigener Store je Nutzerkennung, getrennt von Login-OTPs), gilt 15 Minuten,
einmalig, max. 3 Fehlversuche. Eine neue Anforderung ersetzt den alten Code.

| Status | Body | Wann |
|--------|------|------|
| 200 | `{"status":"sent"}` | Code verschickt |
| 401 | `{"error":"unauthorized"}` | nicht angemeldet |
| 404 | `{"error":"not_found"}` | Nutzer existiert nicht (mehr) |
| 429 | `{"error":"rate_limit_exceeded"}` | mehr als 3 Aufrufe je IP in 15 min (geteilte IP-Middleware) |
| 429 | `{"error":"rate_limit_exceeded"}` + `Retry-After` | Mindestpause je Nutzer/Adresse (1 Code pro Minute) |
| 502 | `{"error":"mail_failed"}` | SMTP nicht konfiguriert oder Versand gescheitert — kein Code gespeichert |

Das Frontend behandelt beide 429-Codes gleich.

#### Nachweis vor Kontoänderungen (Issue #2961, ADR-0115)

Verallgemeinert den Nachweis der Kontolöschung. Ohne frischen Nachweis antworten mit
`403 {"code":"reauth_required"}` (Katalogtext DE/EN):

- `PUT /api/auth/profile`, wenn `email` oder `mail_to` gesendet wird und sich normalisiert
  (Trim + Kleinschreibung) vom gespeicherten Wert unterscheidet (auch Leeren). Andere Felder
  und ein unveränderter `mail_to`-Wert brauchen keinen Nachweis.
- `POST /api/auth/passkey/register/begin`, `POST /api/auth/passkey/register/finish`,
  `DELETE /api/auth/passkey/credentials/{id}`.

Ein Nachweis gilt **10 Minuten für genau die Sitzung** (Nutzer + Anmelde-Kennung), in der er
erbracht wurde; mehrere Änderungen direkt hintereinander brauchen keinen zweiten. Eine **frisch
ausgestellte Sitzung** (Anmeldung, Passwortwechsel) trägt ihn bereits. Der Nachweis lebt im
Prozess (Neustart verlangt ihn erneut).

**POST /api/auth/reauth** — Request `{"password": "…"}` ODER `{"code": "123456"}`. Antwort
`200 {"status":"ok","valid_until":"<RFC3339>"}`.

| Status | Body | Wann |
|--------|------|------|
| 400 | `{"code":"reauth_required"}` | weder `password` noch `code` |
| 401 | `{"code":"unauthorized"}` | nicht angemeldet |
| 403 | `{"code":"wrong_password"}` | falsches Passwort / Passwort bei passwortlosem Konto |
| 403 | `{"code":"invalid_code"}` | Code falsch, abgelaufen (15 min), verbraucht oder nach 3 Fehlversuchen gesperrt |
| 429 | `{"code":"rate_limit_exceeded"}` | mehr als 30 Aufrufe je IP in 15 min; oder 5 falsche Passwörter je Nutzer in 15 min (`Retry-After: 900`) |

**POST /api/auth/reauth/code** — wie `POST /api/auth/account/delete-code` (gleiche Antworten,
gleiche Bremsen), aber eigener Code-Store und eigene Mail: der Code bestätigt eine Änderung,
löscht nichts. Ein Lösch-Code ist kein Nachweis-Code und umgekehrt. Empfänger ist die bisherige
wirksame Adresse (`mail_to`, sonst `email`; nie `pending_contact_address`).

**Login-Kennung (`email`, GA9).** Bei einem bestätigten Konto wird eine neue `email` immer zur
ausstehenden Änderung (`pending_contact_field: "email"`, Bestätigungslink an die neue Adresse),
auch wenn `mail_to` gleich bleibt; bis dahin blockiert sie keine fremde Registrierung. Ändern
`email` und `mail_to` zugleich, wartet nur `mail_to`; die neue `email` wird nicht übernommen.

**Hinweis-Mails.** Passwort geändert/zurückgesetzt, Passkey hinzugefügt/entfernt und Google
verknüpft melden sich an die aktuelle bestätigte Adresse; ein wirksam gewordener Adress- bzw.
Kennungswechsel (Einlösen des Bestätigungslinks) an die **alte** bestätigte Adresse.
Zusätzlich meldet sich schon das **Anstoßen** eines Adress- bzw. Kennungswechsels (es entsteht
eine ausstehende Änderung) an die bisherige bestätigte Adresse.
Höchstens 5 je Nutzer und Stunde, fail-soft (ein Mailfehler bricht die Änderung nicht ab).
Hat sich der Adressstand zwischen Laden und Schreiben eines Profil-PUT verändert (z. B.
gleichzeitig eingelöster Bestätigungslink), antwortet der PUT `412 precondition_failed` und
schreibt nichts.

**Passwort-Reset** (`POST /api/auth/reset-password`): optionales Feld `remove_other_access`
(Vorgabe `true`, auch wenn es fehlt). `true` entfernt zusätzlich alle Passkeys und die
Google-Verknüpfung (`oauth_provider`/`oauth_sub`); bei einem unbestätigten Konto geschieht das
immer. Sitzungen werden in jedem Fall geleert. Antwort unverändert `{"status":"ok"}`.

**Registrierung über eine unbestätigte Anmeldung** (`POST /api/auth/register`,
`POST /api/auth/passkey/register/public/*`): halten ausschließlich unbestätigte Anmeldungen
(kein Testkonto, keine bestätigte Adresse, angelegt ab 2026-09-12, mit Bestätigungstoken) **mit
leerem Kontoordner** die Adresse, ersetzt die neue Registrierung diese Konten (201); ihr Ordner
wird nach `<Datenwurzel>/.entfernt-unbestaetigt/` verschoben, nicht gelöscht. `409 email_taken`
gilt weiter, wenn ein anderes Konto oder eine Anmeldung mit Nutzinhalten die Adresse hält. Der
Store-Reaper verschiebt leere unbestätigte Anmeldungen höchstens stündlich in die Ablage, wenn ihr
Bestätigungstoken seit mehr als 24 Stunden abgelaufen ist, und entfernt Ablage-Einträge nach 30
Tagen (Playbook, Betriebs-Backup). Verdrängt wird erst unmittelbar vor der Kontoanlage (scheitert
sie, kommt die Anmeldung zurück); je Adresse höchstens eine Ersetzung pro Stunde, darüber
`409 email_taken`.

#### GET /api/auth/export

Liefert dem angemeldeten Nutzer seinen Datenbestand als ZIP-Archiv aus (DSGVO Art. 20, Issue
#2270) — die lesende Gegenrichtung zur Kontoloeschung `POST /api/auth/account/delete`. Authentifiziert über die
Session (nicht in der Public-Allowlist von `AuthMiddleware`); die Nutzerkennung kommt
ausschließlich aus dem Auth-Kontext, ein Request-Parameter hat keine Wirkung.

**Response 200:**
- `Content-Type: application/zip`
- `Content-Disposition: attachment; filename="gregor-zwanzig-export.zip"`
- Body: ZIP-Archiv des Nutzerbaums, durchgereicht statt gepuffert

**Error Responses:**

| Status | Body | Scenario |
|--------|------|----------|
| 401 | (via `AuthMiddleware`) | Kein gültiges Session-Cookie |
| 401 | `{"error":"unauthorized"}` (`Content-Type: application/json`) | Auth-Kontext ohne Nutzerkennung (leerer String) — ausdrückliche Handler-Prüfung, verhindert die Auslieferung des `default`-Sammelordners |

**Notes:**
- Geheimnisse sind bewusst ausgeschlossen: `sessions.json`, `password_reset.json`,
  `email_verification.json` sowie `password_hash`/`passkey_credentials` aus `user.json` erscheinen
  nirgends im Archiv.
- Das Archiv wird gestreamt: bricht das Packen mitten im Vorgang ab, ist der 200-Statuscode bereits
  gesendet — die Übertragung endet dann mit einem unvollständigen ZIP statt einem korrigierten
  Fehlerstatus.
- Vollständige Erlaubnis-/Ausnahmeliste, Pfadsicherheit im Archiv und Mandantentrennung:
  `docs/specs/modules/user_data_export.md`.

#### POST /api/auth/verify-email

Löst ein Bestätigungs-Token ein (Registrierung, Resend, oder — Issue #2147 Scheibe B2 — eine
ausstehende Adressänderung aus `PUT /api/auth/profile`). Öffentlich (Public-Allowlist).

**Request Body:**
```json
{"user": "henning", "token": "<Klartext-Token>"}
```

**Response 200:** aktualisiertes Konto ist bestätigt; bei einer zuvor ausstehenden Adressänderung
ist sie jetzt die wirksame Kontaktadresse (`mail_to`/`email`), `pending_contact_address` verschwindet
aus dem Profil.

**Error Responses:**

| Status | Body | Scenario |
|--------|------|----------|
| 400 | `{"code":"invalid_token"}` | Token-Hash passt nicht zum gespeicherten Token (und keine ausstehende Änderung liegt vor) |
| 400 | `{"code":"token_expired"}` | Token abgelaufen, ODER (Issue #2147 Scheibe B2) das adressgebundene Token wurde durch eine neuere Adressänderung bereits ersetzt |
| 409 | `{"error":"address_taken"}` | Issue #2147 Scheibe B2: die ausstehende Zieladresse wurde zwischen Anfordern und Einlösen des Links einem anderen, echten Konto zugeordnet — die ausstehende Änderung wird verworfen, nichts übernommen |

Details zur B2-Fallunterscheidung (Alt-Token ohne Adresse, adressgebundenes Token, erneute
Belegt-Prüfung beim Einlösen): `docs/specs/modules/adresswechsel_nach_bestaetigung.md`.

#### POST /api/auth/verify-email/resend

Löst erneut den Versand der Bestätigungsmail aus (Issue #2304, Vorbereitung der Login-Pflicht
aus #2271/Epic #2138). Öffentlich — exakter Pfad in der Public-Allowlist von `AuthMiddleware`
(der Eintrag für `/api/auth/verify-email` ist ein reiner Gleichheitsvergleich und deckt diesen
Unterpfad nicht mit ab, deshalb ein eigener Allowlist-Eintrag). Nutzlast enthält bewusst nur die
Nutzerkennung, keine Adresse — verhindert Adress-zu-Konto-Zuordnung, analog
`ForgotPasswordHandler`.

**Issue #2194 / ADR-0105 — Weiche am `@`:** `username` nimmt die E-Mail-Adresse oder die Konto-ID
auf. Mit `@` sucht der Server das Konto per E-Mail-Adresse (`FindUsersByLoginEmail`, nur `email`,
ohne Testkonten); ohne `@` gilt der bisherige ID-Pfad. Die Bestätigungsmail (Link `?user=<id>`)
geht nur an ein eindeutig gefundenes Konto; unbekannte oder mehrfach vergebene Adressen erhalten
dieselbe neutrale Antwort.

**Request Body:**
```json
{
  "username": "henning@example.com"
}
```

**Response 200 (immer, enumerationsfrei):**
```json
{"status": "ok"}
```

Antwortet identisch — Statuscode und Body — unabhängig davon, ob das Konto existiert, bereits
bestätigt ist, keine Kontaktadresse hinterlegt hat, oder die Nutzlast unparsebar/leer ist. Bei
existierendem, unbestätigtem Konto **mit** Kontaktadresse (`mail_to`, ersatzweise `email`) wird
intern `dispatchVerificationMail` aufgerufen — dieselbe Versandlogik wie beim ursprünglichen
Registrierungsflow, kein neuer Codepfad.

**Error Responses:**

| Status | Body | Scenario |
|--------|------|----------|
| 429 | `{"error":"rate_limit_exceeded"}` with `Retry-After` header | Mehr als 5 Aufrufe/Stunde von derselben IP (`NewIPRateLimiter(5, time.Hour)`, Muster `forgotLimiter`) |

**Notes:**
- Mail-Versand ist "fire and forget" (Goroutine + 20s-Timeout, wie bei `ForgotPasswordHandler`
  und `POST /api/auth/tier-change-request`).
- **Issue #2404 — zusätzliches, unsichtbares Adress-Limit:** Ist das `MailFloodLimiter`-Kontingent
  der Zieladresse (10/Stunde, geteilt mit `PUT /api/auth/profile`) bereits ausgeschöpft, bleibt die
  Antwort unverändert `200 {"status":"ok"}` (Privacy-Invariante bleibt gewahrt), aber
  `dispatchVerificationMail` wird nicht aufgerufen — keine Mail wird verschickt. Dieser Pfad
  konsumiert bewusst **nur** den Adress-Bucket (`AllowAddressOnly`), nie den User-Bucket des per
  `username` benannten Kontos, damit ein Angreifer nicht über wiederholte Resend-Aufrufe das
  Mail-Kontingent eines fremden Opfer-Kontos leerlaufen lassen kann. Details:
  `docs/specs/bugfix/profile_mail_ratelimit.md`.
- Details, Enumerationsschutz-AC, Nachweisführung ohne Live-Mailversand:
  `docs/specs/modules/email_verify_vorbereitung_2304.md`.

#### POST /api/auth/verify-email/staging-token

**Existiert ausschließlich, wenn der Dienst mit `GZ_ENV=staging` läuft** — in Produktion ist die
Route nicht registriert und liefert den normalen Chi-404 (kein Handler-Body). Registrierung:
`internal/router/router.go`, gleiches Muster wie andere `GZ_ENV`-gegateten Routen (#830).

**Anmeldepflichtig** (Session-Cookie via `AuthMiddleware`) — bewusst **nicht** in der Public-
Allowlist und bewusst **nicht** unter einem der pauschal freigeschalteten Präfixe
(`/api/internal/`, `/api/webhooks/telegram/`), da diese die Anmeldepflicht aufheben
würden. `/api/debug/` gehörte früher ebenfalls zu diesen pauschal freigeschalteten
Präfixen, ist seit #2155 S2 aber selbst anmeldepflichtig und zusätzlich hinter
`RequireAdmin` — kein Sonderfall mehr, unter dem sich diese Route hätte verstecken
können.

Zweck: Auf Staging sind Auth-Mails strukturell nicht zustellbar (Egress-Sperre #1337,
Resend-Sperre), zur Laufzeit angelegte E2E-Test-Konten brauchen aber einen Weg an ihr
Verifikations-Token, um die künftige Login-Pflicht (#2271) dort überhaupt prüfbar zu machen.

**Request Body:**
```json
{
  "username": "e2e-758"
}
```

**Response 200:**
```json
{"token": "<Klartext-Verifikations-Token>"}
```

Gibt **nur** das Token heraus und setzt `email_verified_at` **nicht** selbst — einziger Schreiber
dieses Feldes bleibt `POST /api/auth/verify-email` (`VerifyEmailHandler`), der das gelieferte
Token danach entgegennimmt. Der Testweg prüft damit den echten Produktionspfad mit, statt ihn zu
umgehen. Gilt auch für bereits bestätigte Konten (liefert ein Token, ohne den bestehenden
Zeitstempel anzurühren).

**Error Responses:**

| Status | Body | Scenario |
|--------|------|----------|
| 400 | `{"code":"invalid_request"}` | JSON nicht dekodierbar, `username` leer, oder pfad-unsichere Kennung (`store.ValidUserID`) |
| 401 | (via `AuthMiddleware`) | Kein gültiges Session-Cookie |
| 404 | `{"error":"unknown user"}` | Kein Konto zu `username` gefunden |
| 404 | (Chi-Default, kein JSON-Body) | Route nicht registriert — jeder Aufruf außerhalb von `GZ_ENV=staging`, insbesondere Produktion |
| 500 | `{"code":"internal_error"}` | Token-Erzeugung fehlgeschlagen |

**Notes:**
- Ein angemeldeter Staging-Nutzer kann über diesen Weg ein Token für ein beliebiges fremdes
  Konto anfordern — der Handler prüft nur, DASS jemand angemeldet ist, nicht WESSEN Konto
  verifiziert werden soll. Gilt als hinnehmbar, weil der Endpoint in Produktion nicht existiert
  und kein Informationsgewinn gegenüber dem regulären Resend-Weg entsteht (Details/Risiko-
  Abwägung: Spec, Abschnitt „Risiko").
- Spec: `docs/specs/modules/email_verify_vorbereitung_2304.md`.

#### POST /api/auth/premium-sms-link-code

Authenticated endpoint (SessionAuth) — the authenticated user generates or renews their Premium-SMS
link code. This code pairs the user's Garmin inReach device with their account in the inbound
learning path (`POST /api/internal/premium-sms-learn`, Issue #2154 Scheibe A). Resolves the
one-time TTL-less deep-link code to a `user_id` and generates a new link code, returning it
**once** in plaintext in the response. Renewal invalidates the previous code.

**Request Body:**
```json
{}
```

(Empty, user is resolved from SessionAuth)

**Response 200:**
```json
{
  "code": "XXABCDE234"
}
```

The code has a fixed prefix `XX` followed by 5 letters (no I/L/O) and 3 digits (no 0/1),
case-insensitive on input (ADR-0116 / Issue #2961, key space ~3.3e9; Issue #2323 used 3 letters,
and such existing codes stay valid; before that a 7-character alphanumeric code without the fixed
prefix). The code does not expire and may be used repeatedly (it is the only way to re-link a
device without web access); renewing invalidates the previous one. Returned **only once**;
subsequent `GET /api/auth/premium-sms-link-code` calls never expose it.

**Error Responses:**

| Status | Body | Scenario |
|--------|------|----------|
| 401 | (via `AuthMiddleware`) | No valid session cookie or session expired |
| 500 | `{"error":"failed to generate code"}` | Code generation failed (cryptographic randomness unavailable) |

#### GET /api/auth/premium-sms-link-code

Authenticated endpoint (SessionAuth) — checks whether the authenticated user has a Premium-SMS
link code configured. Does **not** return the code or its hash.

**Request Body:**
(None)

**Response 200:**
```json
{
  "exists": true
}
```

or

```json
{
  "exists": false
}
```

**Error Responses:**

| Status | Body | Scenario |
|--------|------|----------|
| 401 | (via `AuthMiddleware`) | No valid session cookie or session expired |

#### SMS-Nummer-Verifikation (Issue #2406)

Go erzeugt und prüft den Code (`internal/handler/sms_verify.go`), versendet wird er ausschließlich
über den internen Python-Endpunkt `POST /api/_internal/sms/verification-code` (`{user_id, to, code}`).
Code: 6 Ziffern aus `crypto/rand`, gültig 10 Minuten, max. 5 Fehlversuche (danach gelöscht);
persistiert wird nur der bcrypt-Hash in `data/users/<id>/sms_verification.json`
(`model.SmsVerificationCode`), gebunden an die zu beweisende Nummer (`pending_sms_to`, sonst `sms_to`).
Alle drei Routen sind anmeldepflichtig; die Kennung kommt ausschließlich aus der Sitzung.

| Route | Request | Antwort 200 | Fehler (`{"error": …}`) |
|---|---|---|---|
| `POST /api/auth/sms/verify` | `{"code": "123456"}` | Profilobjekt wie `GET /api/auth/profile`; `pending_sms_to` → `sms_to`, `sms_verified_number`/`sms_verified_at` gesetzt (Read-Modify-Write) | 400 `invalid request` · 404 `not_found` · 400 `code_expired` (fehlt/abgelaufen/≥5 Fehlversuche) · 400 `invalid_code` (falscher Code oder andere Nummer) · 500 `store_error` |
| `POST /api/auth/sms/resend` | leer | `{"status":"sent"}` (Versand asynchron) | 404 `not_found` · 400 `no_number` · 400 `sms_not_allowed` (Tarif free) · 429 `rate_limit_exceeded` + `Retry-After` |
| `POST /api/auth/sms/staging-code` | ignoriert | `{"code": "123456"}` — mintet frischen Code, **kein** Versand; nur `GZ_ENV=staging` (`internal/handler/staging_sms_code.go`) | 404 `not_found` / `no_number` · 500 `internal error` |

### User Model Extensions

**File:** `internal/model/user.go`

```go
// internal/model/user.go — Struct-Wahrheit (Stand 2026-10-21)
type User struct {
    ID                     string               `json:"id"`
    Email                  string               `json:"email,omitempty"`
    PasswordHash           string               `json:"password_hash,omitempty"`        // optional seit #450
    PasskeyCredentials     []WebAuthnCredential `json:"passkey_credentials,omitempty"`  // #450
    CreatedAt              time.Time            `json:"created_at"`
    MailTo                 string               `json:"mail_to,omitempty"`
    SmsTo                  string               `json:"sms_to,omitempty"`               // #609; Versand nur wenn == SmsVerifiedNumber (#2406)
    TelegramChatID         string               `json:"telegram_chat_id,omitempty"`     // einziger Schreiber POST /api/internal/telegram-connect (#2141)
    OAuthProvider          string               `json:"oauth_provider,omitempty"`
    OAuthSub               string               `json:"oauth_sub,omitempty"`
    DisplayName            string               `json:"display_name,omitempty"`         // #642
    Tier                   string               `json:"tier,omitempty"`                 // #1068; leer = "free" (nur beim Lesen)
    RequestedTier          string               `json:"requested_tier,omitempty"`       // #1071
    RequestedAt            *time.Time           `json:"requested_at,omitempty"`         // #1071; Pointer wegen omitempty
    RequestedNotifiedAt    *time.Time           `json:"requested_notified_at,omitempty"` // #2436
    EmailVerifiedAt        *time.Time           `json:"email_verified_at,omitempty"`    // #1219
    PremiumSmsReplyTo      string               `json:"premium_sms_reply_to,omitempty"` // #1676 S1; einziger Schreiber premium-sms-learn
    PremiumSmsReplyAt      *time.Time           `json:"premium_sms_reply_at,omitempty"` // #1676 S1
    PasskeyPromptDismissed bool                 `json:"passkey_prompt_dismissed,omitempty"` // #2248
    PendingContactAddress  string               `json:"pending_contact_address,omitempty"` // #2147 B2
    PendingContactField    string               `json:"pending_contact_field,omitempty"`   // #2147 B2: "email"|"mail_to"
    IsTestUser             bool                 `json:"is_test_user,omitempty"`            // #2152, ADR-0072
    SmsVerifiedNumber      string               `json:"sms_verified_number,omitempty"`     // #2406: BEWIESENE Nummer
    SmsVerifiedAt          *time.Time           `json:"sms_verified_at,omitempty"`         // #2406
    PendingSmsTo           string               `json:"pending_sms_to,omitempty"`          // #2406: wartet auf Code
    Disabled               bool                 `json:"disabled,omitempty"`                // #2155 S3, ADR-0080
    OnboardingPending      bool                 `json:"onboarding_pending,omitempty"`      // #2521 S2
    OnboardingDismissed    bool                 `json:"onboarding_dismissed,omitempty"`    // #2521 S2
    ChecklistDismissed     bool                 `json:"checklist_dismissed,omitempty"`     // #2521 S2
    TestMailSentAt         *time.Time           `json:"test_mail_sent_at,omitempty"`       // #2521 S2
}

// data/users/<id>/sms_verification.json — Issue #2406
type SmsVerificationCode struct {
    CodeHash       string    `json:"code_hash"`       // bcrypt, nie Klartext
    ExpiresAt      time.Time `json:"expires_at"`      // +10 min
    Number         string    `json:"number"`          // die zu beweisende Nummer
    FailedAttempts int       `json:"failed_attempts,omitempty"` // ab 5 verbrannt
}

// E-Mail-Bestätigung (#1219) bzw. Passwort-Reset — Hash statt Klartext
type EmailVerificationToken struct {
    TokenHash string    `json:"token_hash"`
    ExpiresAt time.Time `json:"expires_at"`
    Address   string    `json:"address,omitempty"` // #2147 B2: zu beweisende Adresse
}

// data/users/<id>/premium_sms_link.json — internal/model/premium_sms_link.go (#2154 A)
type PremiumSmsLinkCode struct {
    CodeHash  string    `json:"code_hash"`
    CreatedAt time.Time `json:"created_at"`
}

type WebAuthnCredential struct {
    ID              []byte                `json:"id"`                  // Credential-ID (raw bytes)
    PublicKey       []byte                `json:"public_key"`          // COSE-encoded
    AttestationType string                `json:"attestation_type"`
    Transport       []string              `json:"transport,omitempty"`
    Flags           webauthn.CredentialFlags `json:"flags"`
    Authenticator   webauthn.Authenticator   `json:"authenticator"`    // AAGUID, SignCount, CloneWarning
    CreatedAt       time.Time             `json:"created_at"`
    LastUsedAt      time.Time             `json:"last_used_at,omitempty"`
    Label           string                `json:"label,omitempty"`    // User-provided device name
}
```

**Backward Compatibility:**
- Existing `user.json` files without `passkey_credentials` field deserialize cleanly (`nil` slice maps to empty list)
- `PasswordHash` field now optional; existing users retain their password hash
- Profile endpoint includes `has_passkey` boolean and `passkeys[]` array (excludes `public_key` and raw crypto fields)
- Passkey profile entry may include optional `authenticator_name` field (Issue #468 — resolved AAGUID mappings; missing if AAGUID unknown or zero)
- Existing `user.json` files without `tier` deserialize with an empty string, treated as `free` at read time only (never written back, no forced rewrite of existing files)
- Existing `user.json` files without `requested_tier`/`requested_at` deserialize cleanly (`omitempty`/`nil` pointer); both fields are absent from the `GET /api/auth/profile` response until the user submits a tier-change request

---

## 20) Preview Endpoints (Issue #189, #483, #1743)

Seit Issue #1743 (PO-Entscheid 22.10.2026: die Briefing-Vorschau je Kanal entfällt
ersatzlos) gibt es nur noch die **Alarm-Vorschau** und die **SMS-Kurzform-Vorschau**
eines Trips. Letztere bleibt, weil die Staging-Specs
`frontend/e2e/metrik-abwahl-schreibt-alle-kanaele-durch.staging.spec.ts` und
`frontend/e2e/metrik-grundauswahl-schneidet-kanal.staging.spec.ts` damit die
zugestellte SMS-Kurzform messen.

**Handler:** `api/routers/preview.py` (SMS), `api/routers/validator.py` (Alarm) | **Routing:** `internal/router/router.go`

Entfernt (Router 404/405, Python-Core wird nicht erreicht):

- `GET /api/briefings/{id}/preview` (#2283 S1) — mit #1743 entfallen (Reiter „Vorschau" abgebaut).
- `GET /api/preview/{trip_id}/email`, `GET /api/preview/{trip_id}/telegram` und
  `POST /api/preview/compare/{preset_id}` (#1270) — mit #1743 entfallen, kein Aufrufer mehr.
  Die Dienste `PreviewService` und `ComparePreviewService` bleiben (Render-Pfad der
  Paritätstests, `scripts/premium_sms_preflight_check.py`, Alarm-Vorschau).
- `GET /api/preview/{trip_id}/signal` (404, #2283 AC-6).

### POST /api/briefings/{id}/alert-preview (Issue #2283 S4)

Kind-neutrale Alarm-Vorschau. Go-Handler
`internal/handler/briefing_preview.go::BriefingAlertPreviewHandler` prüft `kind`
(fehlt/falsch → 400 `{"error":"kind_required"}`) und die ID (`store.ValidEntityID`
verletzt → 400 `{"error":"validation_error"}`, Python wird nicht erreicht), verwirft
einen Client-`user_id` und injiziert die Kennung aus der Anmeldung (ADR-0003).
Körper unverändert durch, Zeitlimit 30 s (`forwardPreview`). Proxy-Ziel: Python `POST /api/briefings/{id}/alert-preview`
(`api/routers/validator.py::briefing_alert_preview`).

- `kind=route`: Body und Antwort exakt wie `POST /api/trips/{id}/alert-preview`
  (Section 22.5); die Alt-Route bleibt als Delegate.
- `kind=vergleich`: orts-bezogener Body, **genau eines** von
  `changes: [{location_id, metric, old_value, new_value, delta, threshold, severity, direction}]`,
  `onsets: [{location_id, onset_minutes, intensity_label, source, is_convective}]`,
  `official: [{source, hazard, level, label, valid_from, valid_to, region_label, location_ids}]`.
  Antwort `{subject, email_html, email_plain, telegram, telegram_bubbles, sms}` aus
  `src/services/compare_alert_preview_service.py` (Wrapper). Nachrichtenbau, Kanal-Rendern,
  SMS-Limit und Telegram-Plan kommen aus dem geteilten Baustein
  `src/services/alert_channel_texts.py`, den auch der Versand nutzt (Vorschau = Versand,
  ADR-0011, Stand 2026-11-17, #2986). Die Antwort-Form ist unverändert.
  Keine Seiteneffekte (kein SMS-Kontingent, kein Versand). Ort nicht im Vergleich/Body ungültig → 422,
  fremder Vergleich → 404. Ungültige `severity` → 422 `schwere_unbekannt` (Issue #2219, gleiche
  Prüfung wie im Trip-Zweig; erlaubt `minor`, `moderate`, `major`).

### GET /api/preview/{trip_id}/sms

SMS-Kurzform-Vorschau eines Trips (`PreviewService.render_sms_preview`, derselbe
Renderpfad wie der Versand). Go-Proxy `internal/handler/preview_proxy.go::PreviewProxyHandler`
(`forwardPreview`, Zeitlimit 30 s; Client-`user_id` wird verworfen, die Kennung aus der
Anmeldung injiziert, ADR-0003).

**Query Parameters:**

| Param | Type | Required | Description |
|-------|------|----------|-------------|
| type | enum | no | Report type: `morning` or `evening` (default: `morning`) |
| date | string | no | Target date ISO-8601 (default: today, format: `YYYY-MM-DD`) |
| demo | boolean | no | Use fixture data instead of live weather (default: `false`, Issue #483) |

**Response 200:**

```json
{"subject": "...", "token_line": "...", "char_count": 137}
```

**Example:**
```
GET /api/preview/gr20/sms?type=morning&date=2026-05-31&demo=1
GET /api/preview/gr20/sms?type=evening
```

**Error Responses:**

| Status | Body | Scenario |
|--------|------|----------|
| 400 | `{"error":"invalid_trip_or_date"}` | Trip not found or date unparseable |
| 400 | `{"error":"invalid_type"}` | `type` parameter not in `["morning", "evening"]` |
| 400 | `{"error":"no_segments"}` | Trip has no stages/segments for the given date |
| 422 | `{"detail":"invalid trip_id: '...'"}` | `trip_id` verletzt `VALID_ENTITY_ID_RE` (Pendant zu `store.ValidEntityID`, Issue #2140 S2) — geprüft in `PreviewService._load_trip`, vor jedem Pfadbau, unabhängig davon, ob der Go-Proxy die Kennung roh durchreicht |
| 503 | `{"error":"weather_unavailable"}` | Weather provider API unreachable (only when `demo=false`) |

**Notes:**

- `demo=1` (or any truthy value) enables fixture-based demo mode (Issue #483): FixtureProvider loads predefined weather data from `fixtures/openmeteo/` instead of calling live APIs
- `demo=0` or absent: live weather via configured provider (GEOSPHERE, MET, etc.)
- If weather fetch fails with `demo=false`, the endpoint returns 503; with `demo=true`, it returns 400 if fixtures are unavailable
- Demo mode is ideal for testing preview rendering on past trips (where live weather is unavailable)

**Notes:**

- Read-only: kein Versand, kein Zustandswechsel.
- Rendering über denselben Report-Formatter und dieselben Kanal-Renderer wie der Scheduler.

---

---

## 21) Briefing History Endpoint (Issue #559)

Lists all sent briefings (morning/evening) for an archived trip, ordered chronologically.

**Handler:** `internal/handler/briefing_history.go` | **Routing:** `internal/router/router.go`

### GET /api/briefings/{id}/briefing-history?kind=route|vergleich

Kind-neutral delivery log (#2281) for a trip (`kind=route`) or a location comparison (`kind=vergleich`). Entries are written by `src/services/briefing_log.py` (locked, atomic) for cron and manual sends of both kinds. `GET /api/trips/{id}/briefing-history` remains as an alias on the same handler with identical response (equals `kind=route`).

**Path Parameter:**
- `id`: Trip or comparison identifier

**Query Parameter:**
- `kind` (required): `route` | `vergleich`

**Status codes:** 401 without user; 400 for missing/invalid `kind` or invalid ID; 200 `[]` for unknown ID.

**Log entry storage** (`briefing_log.json` per user): each entry carries `entity_type` (`"trip"` | `"compare"`) and `entity_id`. Legacy entries without `entity_*` are read by Go with `EntityID := TripID`, `EntityType := "trip"` (in-memory only, `internal/store/log.go`). Archive statistics count briefings per `"<type>:<id>"` (`BriefingCountByEntity`). The double-send guard for trips (`briefing_slots.json`) evaluates trip entries only; compare briefings have their own marker file `briefing_slots_compare.json` (#1777).

**Response 200:**

```json
[
  {
    "sent_at": "2026-06-01T07:00:00Z",
    "kind": "morning",
    "channels": ["email"]
  },
  {
    "sent_at": "2026-06-01T18:15:00Z",
    "kind": "evening",
    "channels": ["email"]
  }
]
```

**Field Definitions:**

| Field | Type | Description |
|-------|------|-------------|
| sent_at | datetime | ISO-8601 UTC timestamp of briefing send |
| kind | enum | Briefing type: `"morning"` or `"evening"` |
| channels | string[] | Delivery channels used (e.g., `["email"]`, `["email", "telegram"]`) |

**Failure Modes:**

- Trip not found or no briefing log: returns empty array `[]` (fail-soft, Issue #559 AC-4)
- Missing log file on disk: returns `[]` (never 500 error)
- Unauthorized (no session): HTTP 401

**Error Responses:**

| Status | Body | Scenario |
|--------|------|----------|
| 401 | (via `AuthMiddleware`) | No valid session cookie |

**Notes:**

- Endpoint is read-only; designed for archive page "Briefing-Verlauf" modal (Issue #559 AC-1)
- Order: chronological ascending (oldest first)
- Returns `[]` if trip ID matches no entries (no 404 distinction for missing logs vs. no entries)

---

## 22) Alert Rules (Issue #638)

**Alerts-Tab Redesign: Karten-Modell, Severity-Falle beseitigen, pro-Alert Kanäle**

Alerts sind personalisierbare Benachrichtigungen bei Wetteränderungen auf einem Trip. Jeder Alert hat eine Metrik (z.B. Wind-Böen), einen Schwellenwert, und wird jetzt mit eigenen Kanälen versandt (vorbelegt aus Briefing-Kanälen).

### AlertRule DTO

```go
// internal/model/trip.go (Go)
type AlertRule struct {
    ID          string   `json:"id"`
    Kind        string   `json:"kind"`                   // "absolute" | "delta"
    Metric      string   `json:"metric"`                 // wind_gust, precipitation_sum, … (AlertMetric-Konstanten, internal/model/trip.go:38-48)
    Threshold   float64  `json:"threshold"`
    Unit        string   `json:"unit,omitempty"`
    Severity    string   `json:"severity"`               // "info", "warning", "critical" (Label nur; nicht mehr für Versand-Entscheidung)
    Enabled     bool     `json:"enabled"`
    PairID      *string  `json:"pair_id,omitempty"`      // Issue #297
    DeltaWindow *string  `json:"delta_window,omitempty"` // Issue #297
    Channels    []string `json:"channels,omitempty"`     // pro-Alert Kanal-Override (empty = erbe Briefing-Kanäle, Issue #638)
}
```

```python
# src/app/models.py (Python)
@dataclass
class AlertRule:
    id: str
    kind: AlertRuleKind         # ABSOLUTE | DELTA
    metric: AlertMetric         # WIND_GUST, PRECIPITATION_SUM, etc.
    threshold: float
    severity: AlertSeverity     # INFO | WARNING | CRITICAL (Label only; not used for send decision)
    enabled: bool
    unit: str = ""
    channels: list[str] = field(default_factory=list)  # NEW: pro-Alert Kanal-Override
```

```typescript
// frontend/src/lib/types.ts
export interface AlertRule {
  id: string;
  kind: "absolute" | "delta";
  metric: string;
  threshold: number;
  severity: "info" | "warning" | "critical";
  enabled: boolean;
  unit?: string;
  channels?: string[];  // NEW: pro-Alert Kanal-Override
}
```

### Feldliste

| Feld | Typ | Beschreibung |
|------|-----|------------|
| id | string | Eindeutige Alert-ID (z.B. `alert-gust-1`) |
| kind | enum | `"absolute"` (Schwellenwert überschritten) oder `"delta"` (Änderung größer als Schwelle) |
| metric | enum | Gemessene Metrik (AlertMetric-Werte, klein): wind_gust, precipitation_sum, temperature_min/max, thunder_level, snow_line, temperature/wind/precipitation_change. Hinweis: `freezing_level` ist KEINE AlertMetric-Konstante, sondern eine Katalog-ID, die via `catalogIDToAlertMetrics` auf `snow_line` mappt (ADR-0019). Seit Issue #1435 Etappe E5 ist `catalogIDToAlertMetrics` (`internal/model/trip.go`) kein Go-Literal mehr, sondern wird per `go:embed` aus der generierten Datei `internal/model/alert_metric_mapping.generated.json` geladen, die wiederum aus der Python-Quelle `catalog_id_to_alert_metrics()` erzeugt wird (ADR-0046). **Neu #1468:** zwei Beginn-Metriken `thunder_onset` und `precipitation_heavy_onset` (Schwelle in **Stunden Verschiebung**, nicht in der Einheit der Größe) — sie hängen an denselben Katalog-Größen `thunder`/`precipitation` wie der Stufen-/Summen-Alarm und erben deren Sichtbarkeits-Gate aus dem Wetter-Reiter. |
| threshold | float | Schwellenwert (z.B. `50.0` für 50 km/h Wind-Böen) |
| severity | enum | `"info"`, `"warning"`, `"critical"` — nur noch Label am Alert, **nicht mehr** für Versand-Filterung (behebt Severity-Falle: Info-Alerts werden nicht mehr still verschluckt) |
| enabled | bool | Alert aktiv? (default: true) |
| unit | string | Einheit (optional, z.B. `"km/h"`, `"mm"`) |
| channels | string[] | **NEW (Issue #638):** Kanäle für diesen Alert (`["email", "telegram"]`). Leer = erbe aktive Briefing-Kanäle aus `TripReportConfig`. Pro Alert überschreibbar. |

### Versand-Logik (Kanal pro Alert)

**Effektive Kanäle eines Alerts:**
- Falls `alert.channels` nicht leer: nutze exakt diese Kanäle
- Falls `alert.channels` leer oder nicht gesetzt: erbe aktive Briefing-Kanäle aus `report_config` (`send_email`, `send_telegram`, `send_sms`)

**Beispiel:**
```json
{
  "report_config": {
    "send_email": true,
    "send_telegram": false,
    "send_sms": false
  },
  "alert_rules": [
    {
      "id": "alert-gust-1",
      "metric": "wind_gust",
      "threshold": 50,
      "channels": [],  // leer → erbe Email (send_email=true)
      "enabled": true
    },
    {
      "id": "alert-thunder-1",
      "metric": "thunder_level",
      "threshold": "HIGH",
      "channels": ["telegram"],  // überschreibe: versand nur über Telegram, auch wenn Email aktiv ist
      "enabled": true
    }
  ]
}
```

### Migration & Backward Compatibility

- **Bestands-Alerts ohne `channels`-Feld:** Laden mit `channels: []` (default). Bei Versand erben sie die aktiven Briefing-Kanäle (RMW — Read-Modify-Write).
- **`severity` bleibt erhalten:** Bestandsdaten mit `"severity":"info"` bleiben lesbar. Die Ableitung von `severity` folgt weiterhin der Logik in `weather_change_detection.py`, wird aber **nicht mehr** für Versand-Filterung genutzt (Severity-Falle beseitigt).

### Frontend Alerts-Tab (JSX / Karten-Modell)

> **Entfernt (2026-11-05, #1895 S4):** `AlertsTab.svelte` und `AlertCard.svelte` existieren nicht mehr; Alarme bedient der geteilte `AlarmeTab`. Der folgende Abschnitt beschreibt das historische Karten-Modell (#638).

**Komponente (historisch):** `AlertsTab.svelte` → `AlertCard.svelte` pro Alert

**Karten-Struktur:**
- Label + `Metrik · Bedingung` (Monospace-Schriftart)
- An/Aus-Switch (`enabled` toggle)
- Kanal-Chips (toggle pro aktivem Briefing-Kanal)
- Infozeile: „Alert-Kanäle werden mit den aktiven Kanälen aus Wetter-Metriken vorgefüllt — jeder Alert kann separate Kanäle haben"
- „+ Neuen Alert hinzufügen"-Button (entfernt die alte Severity-Dropdown-UI)

**Keine Severity-Auswahl mehr:** Die alte UI-Severity-Auswahl ist entfernt (beseitigt die Severity-Falle, die Info-Alerts still verschluckt hat).

### Behavioral Changes (Issue #638)

| Aspekt | Vorher | Nachher |
|--------|--------|---------|
| **Severity-Filter** | `trip_alert.py:_filter_significant_changes` gab nur MODERATE/MAJOR durch; INFO-Alerts wurden still verschluckt | Jeder von einer aktiven Regel ausgelöste Change wird durchgereicht (kein MINOR/INFO-Filter mehr) |
| **Kanal-Routing** | Ein Alert = alle Briefing-Kanäle | Ein Alert = pro-Alert Kanal-Override; vorbelegt aus Briefing-Kanälen |
| **Severity in UI** | User konnte Severity wählen | Severity ist jetzt rein Label; wird von `weather_change_detection.py` abgeleitet |

---

## 22.5) Alert Preview Endpoint (Issue #918, ADR-0011; Testmeldungs-Einspeisung Issue #1948 S2)

Zustandsloser, nicht versionsstabiler Validator-/Vorschau-Endpoint (Python-Core,
`api/routers/validator.py`). Rendert eine Alarm-Meldung über alle Kanäle (Subject, E-Mail
HTML/Plain, Telegram, SMS) aus **testweise eingespeisten** Rohdaten — kein Wetterdaten-Fetch,
kein Versand, keine Nutzerdaten-Persistenz. Ursprünglich nur für Δ-Alarm und Onset-Nowcast
(Issue #918); seit Issue #1948 Scheibe S2 um die zwei amtlichen/Nowcast-Zweige b/c erweitert,
sodass alle drei Alarm-Zweige (a/b/c) testweise durchspielbar sind, gespeist aus dem
S1-Eingangsprotokoll (`src/services/alert_input_capture.py`, siehe
`docs/specs/modules/alarm_eingangsprotokoll.md`).

**Handler:** `api/routers/validator.py::alert_preview` → `src/services/validator_render_service.py::render_alert_preview`

### POST /api/trips/{trip_id}/alert-preview

**Query Parameters:**

| Param | Type | Required | Description |
|-------|------|----------|-------------|
| user_id | string | yes | Session-User; wie bei allen Validator-Endpoints zustandslos verwendet (kein Trip-/Nutzerdaten-Fetch außer Name/Config des geladenen Trips) |

**Request Body (`AlertPreviewBody`) — genau EINER von vier Payload-Typen (sonst HTTP 422):**

| Feld | Typ | Beschreibung |
|------|-----|------|
| changes | `ChangePayload[]` | Zweig a (Δ-Alarm): rohe Änderungswerte je Etappe (`metric`, `old_value`, `new_value`, `delta`, `threshold`, `severity`, `direction`, `segment_id`) |
| segment_times | `SegmentTimePayload[]` | Optional bei `changes` — fehlt es, synthetisiert der Endpoint die Etappen-Zeitfenster aus dem geladenen Trip über dieselbe Produktions-Segmentierung wie der Versandpfad (`convert_trip_to_segments`) |
| onset | `OnsetPayload` \| null | Radar-Onset (Zweig c, Alt-Form vor S2): `onset_minutes`, `onset_time`, `km_from`, `km_to`, `is_convective`, `intensity_label`, `source_label`, `cooldown_display?`, `segment_id?` (additiv seit #1948 S5, AC-15 — ohne Segment-Kennung fiel der Zweig auf den km-Rückfall zurück), `onset_precip_mm?` (additiv seit #2046 — Menge in mm, akkumuliert über 60 Min ab Ereignisbeginn; `None`/fehlend ⇒ SMS-Onset-Token ohne Zahl), `onset_day_offset?: int = 0`, `onset_weekday?: string \| null` (additiv seit #2054 — Tagesbezug des Beginns und sein DE-Wochentagskürzel für die Kurzform-Darstellung; ohne die Felder zeigt die Vorschau einen Zeitpunkt von heute, wo der Versand einen von morgen meldet), `event_end_time?: string \| null`, `event_end_day_offset?: int = 0`, `event_end_weekday?: string \| null` (`event_end_weekday` additiv seit #2054, analog zu `onset_weekday`, aber eigenständig aus dem Ende-Zeitpunkt abgeleitet — Beginn und Ende können an verschiedenen Kalendertagen liegen), `event_ongoing_beyond_horizon?: bool = false` (additiv seit #2051 S1 — Ende des zusammenhängenden nassen Blocks mit eigenem Tagesbezug, analog zu `onset_time`/`onset_day_offset`/`onset_weekday`; ohne `event_end_time` rendert der Vorschauweg die Ausweichform ohne Ende; `event_ongoing_beyond_horizon=true` wählt die Untergrenzen-Form `Regen mindestens bis HH:MM` statt `letzter Regen gegen HH:MM`), `source_reach_time?: string \| null`, `source_reach_day_offset?: int = 0`, `location_sharpness_limit_time?: string \| null`, `location_sharpness_limit_day_offset?: int = 0` (additiv seit #2051 S3 — Reichweite der Radar-Quelle (`Radar reicht bis HH:MM`, sechs Langform-Stellen, entfällt bei `event_ongoing_beyond_horizon=true`) und Güte-Grenzzeit der Ortsangabe (`Ortsangabe ab HH:MM unscharf` in denselben sechs Stellen, `?`-Zeichen zusätzlich in der Kurzform); ohne die Felder zeigt der Vorschauweg keine der beiden Angaben), `km_measured?: bool = false`, `rain_zones?: RainZonePayload[]` (additiv seit #2051 S2b — Feldspiegel von `RainZone`: `km_from: float`, `km_to: float`, `onset_minutes: int`, `event_end_minutes?: int`; speist die räumliche Ausdehnung, die S2a in `_onset_extent_suffix()` einführte, jetzt in allen vier betroffenen Vorschau-Texten `subject`/`email_plain`/`telegram`/`sms`; ohne die beiden Felder zeigt kein Kanal eine Ausdehnungsangabe, auch wenn der eigentliche Alarmpfad sie trägt), `convective_checked?: bool = true` (additiv seit #2050 S4b-2 — Default `true`, weil ein `false`-Default jede Bestandslage, die das Feld nicht setzt, fälschlich als „ungeprüft" beschriften würde; `false` löst in E-Mail/Telegram den Zusatz „ · Gewitter ungeprüft" und in SMS/Premium-SMS/Telegram-Kurzstil den Marker `#` unmittelbar hinter dem Kürzel (`R`/`TH`) aus; ohne das Feld zeigt der Live-Preview-Unterpfad die Kennzeichnung nie, unabhängig vom tatsächlichen `convective_checked`-Wert des echten Laufs — nachgetragen in `OnsetPayload` nach der RED-Phase, sonst verwirft pydantic den Schlüssel still) |
| official | `OfficialAlertPayload[]` \| null | **NEU (#1948 S2), Zweig b:** amtliche Warnung(en), Feldspiegel von `OfficialAlert` — `source`, `hazard`, `level: int`, `label`, `valid_from?`, `valid_to?`, `url?`, `region_label?`, `dedup_id?`, `segment_ids: string[]` |
| nowcast_frames | `NowcastFramesPayload` \| null | **NEU (#1948 S2), Zweig c:** Replay eines S1-Nowcast-Mitschnitts — `source`, `frames: [{timestamp, precip_mm_h, is_convective}]`, `km_from`, `km_to`, `segment_id?` (additiv seit #1948 S5, AC-15, analog zu `OnsetPayload`) |

**Response 200 (`changes`/`onset`/`official`):**

```json
{
  "subject": "...",
  "email_html": "...",
  "email_plain": "...",
  "telegram": "...",
  "sms": "...",
  "bezugstag": "2026-11-19",
  "stundenreihe": false
}
```

- `bezugstag` (additiv seit #2069): ISO-Datum des Tages, dessen **echte** Segmente die Vorschau
  nutzt — heute (Ortstag des Trips), wenn der Trip heute eine Etappe hat; sonst die nächste
  kommende Etappe; sonst (Trip vorbei) die letzte. Gezählt werden nur Etappen mit mindestens
  zwei Wegpunkten. `null` bei `onset` (der Payload ist das
  synthetische Ereignis selbst). Eine Quelle: `services.trip_day.preview_reference_date`.
- `stundenreihe` (additiv seit #2069): `true`, wenn im Zweig `changes` eine echte Stundenreihe
  über den Anker-Pfad (#1737) vorlag; sonst `false` (`onset`, `official`, kein Anker). Damit
  unterscheiden Validatoren „nicht beobachtbar" von „fehlt".
- `changes` ohne Stundenreihe rendert die echten `TripSegment`s des Bezugstags
  (`convert_trip_to_segments`, Distanz/Höhenmeter/Koordinaten/`distance_measured`/km-Spanne
  echt, beschränkt auf die genannten `segment_id`s); `segment_times` überschreiben nur Start
  und Ende (HH:MM in UTC wie die Synthese). Tagesbezug im Text wie bei einem Versand **am**
  Bezugstag (Referenzzeit des Renderers = Bezugstag), nie „morgen" relativ zum realen Heute.
- `official` übergibt `segment_km = measured_segment_km(<Segmente des Bezugstags>)` an
  `build_official_alert_notices` wie der Versand (`trip_alert.py`).

**Response 200 (`nowcast_frames`, additiv):** wie oben, plus `"onset_detected": bool`. Leitet
der eingespeiste Frame-Mitschnitt über dieselbe `_derive_result`-Ableitung wie der Live-Radar-
Pfad **keinen** Onset innerhalb des Fensters ab, ist `onset_detected: false` und alle
Render-Felder (`subject`/`email_html`/`email_plain`/`telegram`/`sms`) sind `null` — expliziter
Leerbefund statt Exception/HTTP 500.

**Error Responses:**
- `404` — Trip nicht gefunden für `user_id`
- `422` — Body enthält nicht genau einen der vier Payload-Typen
- `422` `segment_unbekannt` — eine `segment_id` in `changes` oder `official[].segment_ids`
  existiert am Bezugstag nicht (auch bei einem nicht heute laufenden Trip; seit #2069 kein
  stilles Akzeptieren mehr)
- `422` `trip_ohne_segmente` (neu seit #2069) — der Trip hat keine Etappe mit mindestens zwei
  Wegpunkten, der Payload nennt aber eine `segment_id` (`changes`, oder `official` mit nicht
  leerer `segment_ids`); `official` mit `segment_ids: []` bleibt `200`. Text in Kontosprache.
- `422` Eingangsprüfung (Issue #2219), Antwort `{"detail": "<Text in Kontosprache>", "code": …}`
  wie `metrik_unbekannt`:
  - `schwere_unbekannt` — `changes[].severity` ist keiner der Werte von `ChangeSeverity`
    (`minor`, `moderate`, `major`; der Text nennt sie). Gilt ebenso für
    `POST /api/briefings/{id}/alert-preview?kind=vergleich` (dort Text mit Rahmen
    „Ungültiger Alarm-Körper: …", `code` = `schwere_unbekannt`).
  - `zeitstempel_ohne_zone` — ein `nowcast_frames.frames[].timestamp` ist kein ISO-Zeitpunkt
    oder trägt keine Zeitzone (`Z` und `+00:00` sind gültig).
  - `onset_tagesbezug_unvollstaendig` — `onset.onset_day_offset` bzw.
    `onset.event_end_day_offset` ≠ 0 ohne `onset_weekday` bzw. `event_end_weekday`.
  - `onset_shift_null` — eine Beginn-Verschiebung (`thunder_onset_utc`,
    `precip_heavy_onset_utc`) ist 0 oder kleiner als die kleinste Schwelle ihrer Richtung aus
    `alert_preset.ONSET_SHIFT_BOUNDS` (früher/später, über alle Stufen).

**Notes:**
- Zustandslos wie `compare-email-preview`/`sms-fidelity-preview` — kein Versand, keine
  Persistenz. Ausnahme Zweig `changes` (#1737): die Stundenzeilen entstehen nicht aus dem Body
  (Kopfzeile/Ereignisse bleiben die synthetischen alt/neu-Werte), sondern der Server beschafft
  Anker (alte Reihe) und frische Reihe selbst, **je Nutzer** über die echte `user_id` (nie
  `"default"`, nie Anker eines fremden Nutzers) wie der Versand — Trip über `TripAlertService`,
  Ortsvergleich über `CompareWeatherSnapshotService`/`CompareLocationWeatherSource`, geteilter
  Helfer `src/services/alert_preview_hours.py`. Das ist ein lesender Frisch-Abruf, fail-soft:
  ohne Anker nur der neue Wert, bei Fehler/Zeitüberschreitung oder ohne Reihe unverändert wie
  vorher, nie ein Fehler. Der Endpunkt ist seit #3458 (2026-11-27) kein Oberflächen-Bestandteil mehr (Prüfwerkzeug für
  Validatoren und Staging); die frühere Oberfläche (`alertPreviewHelpers.ts`) sendete `segment_id: "1"`
  (erstes Segment des Tages); die Etappen-Kennung (z. B. „T01") lehnt der Kern mit `422` ab.
- **Entitäts-ID-Guard (Issue #2140 S2):** Verletzt `trip_id` `VALID_ENTITY_ID_RE`, behandelt
  `_load_trip_raw` das wie „nicht gefunden" und der Endpoint antwortet mit dem regulären `404`
  oben — bewusst **kein** eigener Statuscode, damit eine Ausbruchs-Kennung nicht von einem
  existierenden fremden Trip unterscheidbar ist.
- **Zwei verschiedene Dinge heißen „onset".** Der Payload-Typ `onset` hier ist der
  **Radar-Nowcast** („Regen beginnt in ~20 Minuten", Minuten seit jetzt). Die
  **Beginn-Verschiebung** aus #1468 (Uhrzeit, zu der Gewitter/Starkregen im Tagesfenster
  einsetzt) ist davon unabhängig und läuft über den Payload-Typ **`changes`**: `metric` ist dort
  `thunder_onset_utc` bzw. `precip_heavy_onset_utc`, und `old_value`/`new_value`/`delta` sind
  Epochensekunden bzw. Sekunden (s. `WeatherChange` in Story 2).
- `official` ruft `services/official_alerts/*` ausschließlich auf (Render-Sequenz gespiegelt aus
  `notification_service.send_official_alert`), ändert keine Zeile in der #1929-Sperrzone
  (`official_alerts.py:1896-2104`).
- Spec S2 (`official`/`nowcast_frames`, `segment_times`-Synthese): `docs/specs/modules/alarm_testeinspeisung.md`.

---

## 23) Stage-Weather Internal Endpoint (Issue #1212, Slice R1)

Interner, nicht versionsstabiler Endpoint (Python FastAPI, Port 8000, **kein** Go-Proxy in
diesem Slice). Liefert pro Etappe eine Wetter-Zusammenfassung + Risiko-Ampel, berechnet über
die Python-`RiskEngine` — künftige Single Source of Truth der Cockpit-Risiko-Kacheln
(ADR-0015). Ersetzt die eigene Go-Risk-Logik erst in Slice R2 (dann Proxy).

**Handler:** `api/routers/internal.py` | **Service:** `src/services/stage_weather.py::compute_stage_weather()`

### GET /api/_internal/trips/{trip_id}/stages-weather

**Query-Parameter:** `user_id: str` (Pflicht — kein Fallback auf `"default"`)

**Response 200:**

```json
{
  "results": {
    "<stage_id>": {
      "weather_summary": {
        "temp_min_c": 8.5,
        "temp_max_c": 16.0,
        "wind_max_kmh": 42.0,
        "precip_mm": 3.2,
        "wmo_code": 61,
        "is_day": 1
      },
      "risk": "yellow"
    }
  }
}
```

- Nullbare Felder werden **explizit als `null`** serialisiert (nicht weggelassen).
- Ein Stage-Result ist entweder komplett `null` (Fail-soft, s.u.) oder trägt sowohl
  `weather_summary` (non-null) als auch `risk` (non-null).
- `risk` ∈ `"green"` \| `"yellow"` \| `"orange"` \| `"red"` — **Seit Issue #3260 S3b2 (2026-12-03):**
  die schlechteste Stufe des Stunden-Risikopunkts des Briefings derselben Etappe, bewertet
  aus der Abo-Ampel des Trips (`metric_format.zeilen_stufe`, Funktion `_stage_stufe`). Vier
  Stufen wie in der Ampel; RiskEngine und Wind-Exposition färben die Pille nicht mehr (Regel 9
  entfällt für die Pille, der SMS-`WE`-Token bleibt unverändert). Eine Etappe ohne Wetterbasis
  liefert `null` für das Stage-Result (kein Falsch-Grün). Spec:
  `docs/specs/modules/feat_3260_s3b2_pille_abo_ampel.md`.
  *Historisch (überholt durch S3b2):* Maximum über alle Segmente per RiskEngine mit
  Wind-Exposition Regel 9, nur drei Werte.
  **Seit Issue #1474 Folge-Scheibe (`fix-1474-gewitterschwelle-cockpit`, 2026-08-04, überholt durch #3260 S3b2):**
  `green` heißt „kein Segment hatte irgendein erkanntes Risiko"; `yellow` deckt sowohl
  `RiskLevel.MODERATE` als auch `RiskLevel.LOW` ab, sobald **mindestens ein** Segment
  überhaupt ein Risiko hatte (z. B. ein leichtes Gewitter) — vorher zeigte eine Etappe mit
  ausschließlich leichtem Gewitter fälschlich `green`, weil `get_max_risk_level()` bei
  leerer Risikoliste ebenfalls `RiskLevel.LOW` liefert und diese Doppeldeutigkeit ungeprüft
  blieb; `red` unverändert bei `RiskLevel.HIGH`. Implementierung:
  `src/services/stage_weather.py::_compute_one_stage()` (Feld `has_any_risk`). Bewusst
  keine vierte Ampelfarbe für „leicht" — Spec:
  `docs/specs/modules/fix_1474b_gewitterschwelle_cockpit.md`.
- Etappen ohne ID (`stage.id == ""`) erscheinen **nicht** als Schlüssel in `results`.
- Etappen ohne Datum/Waypoints oder mit fehlgeschlagenem Wetter-Fetch liefern `null` statt
  eines 5xx (Fail-soft pro Etappe).

### Error Responses

| Status | Body | Szenario |
|--------|------|----------|
| 404 | `{"error":"not_found"}` | `trip_id` für den gegebenen `user_id` nicht gefunden |
| 500 | `{"error":"store_error"}` | Interner Lade-/Store-Fehler |

### Known Limitations

- Ensemble/Confidence (Regel 10) wird bewusst **nicht** gefetcht — farbneutral, siehe
  `docs/specs/modules/stage_weather_python_endpoint.md` Sektion „Known Limitations".
- Latenz-Parität zum alten Go-Handler wird erst in Slice R2 (Proxy live) verifiziert.

**Spec:** `docs/specs/modules/stage_weather_python_endpoint.md`

---

## 24) Corridor DTO (Issue #1231, Slice 1)

**Wertebereiche-Editor:** vereinheitlicht bisherige Trip-Alert-Schwellwerte (`AlertRule`,
Section 22) und Compare-Idealbereiche (`display_config["ideal_ranges"]`, Section 16) auf **einer**
gemeinsamen, rein additiven Datenstruktur. User-facing Label: „Wertebereich(e)"; Code-/Datenterm
bleibt `corridor`. Ein `Corridor` trägt zwei unabhängig kombinierbare Wirkungen: `notify` (warnen,
wenn ein Wert den Bereich verlässt) und `mark` (seit #2792 S1c-4b ohne Wirkung, früher im Briefing markieren, solange ein Wert im
Bereich liegt).

**`notify` löst seit #1460 T1 (2026-08-03, ADR-0043) KEINEN Alarm mehr aus.** Zwischen #1444 S1
(2026-08-01) und #1460 T1 gab es kurzzeitig einen eigenen, additiven Schwellen-Alarm
(ADR-0040): `services/corridor_threshold.py::evaluate_corridor_thresholds()` prüfte je
Alarm-Lauf die Korridore mit `notify: true` gegen die frische Vorhersage und meldete eine
gerissene Grenze auch bei unveränderter Vorhersage, unabhängig von der Empfindlichkeitsstufe.
Das widersprach ADR-0009 (Alarme sind Abweichungs-Wächter, keine absolute Grenze) und ist mit
#1460 T1 zurückgebaut: Die Empfindlichkeitsstufe (`metric_alert_levels`) ist wieder der
**einzige** Alarm-Regler. Der Aufruf von `_evaluate_corridors()` in `trip_alert.py` ist
entfernt; `corridor_hits` ist strukturell immer eine leere Liste. `services/corridor_threshold.py`
(`evaluate_corridor_thresholds()`, `resolve_corridor_summary_field()`, `CorridorHit`) bleibt
unverändert im Repo bestehen, hat aber keinen Aufrufer mehr — ebenso der Render-Vertrag
(`CorridorEvent`, `to_corridor_events()`) und `alert_log.register_pairs_from_corridor_hits()`.
Eine Tour, deren einzige Alarmquelle Korridore mit `notify` waren, alarmiert seither wieder
gar nicht mehr, bis eine Empfindlichkeitsstufe gesetzt wird — beabsichtigt, nicht stillschweigend
in Kauf genommen. `corridors[].notify` bleibt Feld in Datenmodell und Persistenz (kein
Datenverlust), nur wirkungslos. `corridors[].mark` (Anzeige-Markierung) wirkt seit #2792 S1c-4b (2026-11-06) ebenfalls nicht mehr: die Markierung entfällt, die Ampel ist die einzige Bewertung. Die gespeicherten Werte bleiben erhalten (Migration nach `display_config.ampel`, §11 „Profil-Ampel“).
Spec: `docs/specs/modules/rework_1460_t1_relevanzfilter.md`, ADR: `docs/adr/0043-empfindlichkeitsstufe-als-niveau-statt-zweiter-alarm-typ.md`.

**Alarmquelle Profil-Ampel (#2794 Teil 3, 2026-11-10):** Der Alarm-Lauf (`src/services/trip_alert.py`) wird zusätzlich durch `ampel_alarmquelle_aktiv` freigegeben: hat mindestens eine **aktive** Metrik `display_config.ampel.metrics.<id>.alarm_ab` ≠ `never`, alarmiert der Trip/Vergleich auch ohne Empfindlichkeitsstufen (`metric_alert_levels`). Welche Felder alarmfähig sind, liefert `alarmfaehige_felder()` in `src/services/ampel_alarm.py` (reine Anzeige-Metriken, `display_only`, nie).

**Bei Gefahrenstufen-Größen (aktuell: Gewitter/`thunder_level_max`) wirkt die
Empfindlichkeitsstufe seit #1460 T1 über das erreichte Niveau, nicht über die Sprunggröße**
(löst den Rest des ADR-0040-Anliegens auf, ohne einen zweiten Alarm-Typ zu brauchen):
„sensibel" meldet jeden Stufenwechsel, „standard" das Erreichen/Verlassen der höchsten Stufe,
„entspannt" nur den vollen Sprung zwischen „kein Gewitter" und der höchsten Stufe — **symmetrisch
für Verschärfung UND Entwarnung**. `weather_change_detection.py::detect_changes()` vergleicht für
alle anderen (stetigen) Größen unverändert `abs(delta) > threshold`. Details: ADR-0043.

**Bei den beiden Beginn-Größen (#1468, `thunder_onset`/`precipitation_heavy_onset`) wirkt die
Empfindlichkeitsstufe über ein richtungsabhängiges Schwellen-PAAR** — die dritte Weiche neben
Delta und Niveau, ohne neuen `AlertRuleKind`. Gemeldet wird, sobald sich der Beginn im Vergleich
zum letzten Wetter-Anker um mindestens die für **seine Richtung** geltende Stundenzahl verschiebt:

| Stufe | Beginn vorgezogen | Beginn verzögert |
|---|---|---|
| entspannt | ab 2 h | ab 4 h |
| standard | ab 1 h | ab 3 h |
| sensibel | ab 1 h | ab 2 h |

Die Asymmetrie ist gewollt (PO-Entscheid): wer statt um 17 Uhr schon um 15 Uhr ins Gewitter läuft,
ist bereits im Gelände — ein hinausgezögerter Beginn ist die harmlosere Nachricht. Quelle der
Zahlen: `alert_preset.ONSET_SHIFT_BOUNDS`; die Preset-Tabelle (`_PRESET_TABLE`, gespiegelt nach
`frontend/src/lib/generated/alertPresetThresholds.generated.json`) führt je Stufe die schärfere
der beiden Zahlen. War der Beginn im Anker `None` (Ereignis tauchte neu auf), meldet diese Weiche
nicht — das Erscheinen ist Sache des Stufen-Alarms, sonst stünde derselbe Vorgang zweimal in der
Meldung. Ändern sich Beginn und Stufe gleichzeitig, erscheinen beide **in einer** Nachricht,
im Alarm-Protokoll dagegen als zwei getrennte Register-Paare (`("thunder","onset")` neben
`("thunder","max")`).

**Die Stufe ist für die Beginn-Größen derzeit nicht einzeln einstellbar.** Der Alarme-Reiter
leitet seine Zeilen aus den Auswertungen des Registers ab (`aggregations[].alert_metric` aus
`GET /api/metrics` bzw. `alertMetric` aus `GET /api/compare/metrics`), und die Auswertung `onset`
ist bewusst nicht Teil von `_AGGREGATION_ORDER` — ein Zeitpunkt ist keine wählbare Tages-
Auswertung. Damit erreicht keine Beginn-Zeile die Oberfläche, und der Backfill in
`expand_per_metric_levels()` stellt die beiden Größen still auf **„standard"** (1 h früher /
3 h später), sobald Gewitter bzw. Niederschlag im Wetter-Reiter aktiv ist. Ein explizit
gespeicherter Wert unter `display_config.metric_alert_levels.thunder_onset` /
`.precipitation_heavy_onset` wirkt weiterhin, wird von der Oberfläche aber weder gezeigt noch
gesetzt. Die eigene Bedienbarkeit gehört zu #1462.

**Fehlt `display_config.active_metrics` ganz** (Schlüssel absent oder `None`), greift dieser
Backfill NICHT — er sitzt hinter `if display_config is not None`. Ein Ortsvergleichs-Preset in
diesem Zustand ließ deshalb jede Metrik still, die sein `metric_alert_levels` nicht namentlich
auflistet (#1971). Seit #1971 ergänzt `expand_per_metric_levels()` in genau diesem Fall die
fehlenden `_PRESET_TABLE`-Metriken auf **„standard"** — aktiviert über den Parameter
`supplement_missing_levels`, den **allein** der Vergleichs-Pfad
(`CompareAlertService._build_eval_config`) setzt; der Trip-Pfad lässt den Default `False`.
Ausdrücklich gesetzte Einträge gewinnen dabei immer, auch `"off"`: sie werden übersprungen UND
sperren ihre Summary-Felder gegen Ergänzungen (`claimed_fields`), damit eine Abwahl nicht über
eine zweite Regel mit demselben Feld wieder scharf wird (`wind_change` ⊃ `gust_max_kmh`).
`display_config` bleibt in diesem Fall bewusst `None` — sonst entfiele die CAPE-Regel, deren
Katalog-Größe seit #1585 `selectable=False` trägt.

**Normalisierung Alt-Vokabular beim Laden (Issue #1981):** Bestandsdaten können Alt-Schlüssel im
Summary-Vokabular enthalten (`temp_max_c`, `gust_max_kmh`, `cape_max_jkg`, `precip_sum_mm`,
`visibility_min_m`, `thunder_level_max`, `wind_max_kmh`, `wind_chill_min_c`, `snow_line`).
Diese werden beim Laden in Python (`src/app/loader.py`) und Go (`internal/store/trip.go`,
`internal/store/compare_preset.go`) auf Alarm-Namen übersetzt (`temperature_max`, `wind_gust` …);
`wind_chill_min_c` wird verworfen. Ein existierender Neu-Schlüssel gewinnt bei Doppelbelegung.
Fremde Schlüssel bleiben unverändert. Der Normalisierer ist idempotent. Dies ermöglicht, dass
eine im Editor abgewählte Alarm-Metrik (Stufe „off") auch bei Alt-Datenbestand wirkt.

**`corridors[].metric` trug zwei Namensräume** (#1444 S2a, aus `resolve_corridor_summary_field()`
in `corridor_threshold.py`): eine `AlertMetric`-Kennung (die 5 fest verdrahteten Zeilen, z.B.
`wind_gust`, `snow_line`) ODER einen Katalog-`key` (die 18 seit #1425 aus dem Katalog gespeisten
Zeilen, z.B. `thunder_level_max`, `snow_depth_cm`). Seit #1460 T1 ist dieser Auflösungspfad ohne
Aufrufer aus `trip_alert.py` (s. o.) — die Beschreibung bleibt als Code-Doku für
`corridor_threshold.py` gültig, betrifft aber keinen Alarm-Auslöser mehr. Die doppelte
`corridor:<metrik>:<etappe>`-Namensraum-Problematik (#1455) betraf ausschließlich diesen nun
unerreichbaren Melde-Gedächtnis-Schlüsselraum. **Nachtrag (Audit 2026-10-21):** Seit #2230 (`rework_2230_corridor_path_removal.md`) ist der tote Pfad ganz entfernt — `src/services/corridor_threshold.py`, `CorridorEvent` und `corridor_hits` existieren nicht mehr (Beleg: `tests/tdd/test_alert_ausgabe_nach_korridor_rueckbau.py::test_ac1_modul_corridor_threshold_ist_weg`).
Spec: `docs/specs/modules/feat_1444_s2a_schwellen_namensraum.md`.

```go
// internal/model/trip.go + internal/model/compare_preset.go (Go)
type Corridor struct {
    Metric string     `json:"metric"`           // kontextabhängige Metrik-ID (route: seit #1425 S2 die 6 AlertableMetrics + 17 weitere Katalog-Größen aus GET /api/compare/metrics, thunder_level ausgenommen; vergleich: Compare-Summary-Keys)
    Range  [2]*float64 `json:"range"`            // [min, max]; nil-Seite = offen (einseitig erlaubt)
    Notify bool       `json:"notify"`
    Mark   bool       `json:"mark"`
    Prio   string     `json:"prio,omitempty"`    // "hoch" | "mittel" | "niedrig" — nur Anzeige-Reihenfolge, kein Rang/Score
}
```

```python
# src/app/models.py (Python)
@dataclass
class Corridor:
    metric: str
    range: tuple[float | None, float | None]
    notify: bool
    mark: bool
    prio: str | None = None
```

```typescript
// ehemals frontend/src/lib/components/shared/corridor-editor/corridorMatch.ts
// (Verzeichnis seit #2794 S3a Teil-PR 4a entfernt; Datei nicht mehr im Frontend vorhanden)
export interface Corridor {
  metric: string;
  range: [number | null, number | null];
  notify: boolean;
  mark: boolean;
  prio?: "hoch" | "mittel" | "niedrig";
}
```

### Feldliste

| Feld | Typ | Beschreibung |
|------|-----|------------|
| metric | string | Metrik-ID, kontextabhängig: `route` bot ursprünglich (Issue #1231) nur die 6 `AlertableMetrics` (`wind_gust`, `precipitation_sum`, `temperature_min`, `temperature_max`, `thunder_level`, `snow_line`) — seit #1425 S2 kommen 17 weitere Größen aus dem zentralen Katalog (`GET /api/compare/metrics`) hinzu (23 insgesamt), `thunder_level` bleibt bewusst ausgenommen (weiterhin Prozent-Skala statt Katalog-Ordinalskala; Vereinheitlichung ist ein separater Folge-Workflow). `vergleich` nutzt die 10 Compare-Summary-Keys (`temp_max_c`, `temp_min_c`, `wind_max_kmh`, `gust_max_kmh`, `precip_sum_mm`, `thunder_level_max`, `visibility_min_m`, `snow_new_sum_cm`, `cape_max_jkg`, `freezing_level_m`) für `notify` — diese Liste selbst ist unverändert, ihre Herkunft im Backend seit #1435 E1a-1 aber nicht mehr die eigenständige `alarmCapable`-Prüfung des Compare-Katalogs, sondern dessen register-abgeleitetes `alertMetric` (s. Section 15.1); darüber hinaus stehen beiden Kontexten inzwischen dieselben Katalog-Größen als `mark`-fähige Wertebereiche zur Verfügung. `confidence_pct` (`selectable=false`, #710) darf in keinem der beiden Pools erscheinen. |
| range | `[min\|null, max\|null]` | Wertebereich; jede Seite unabhängig auf `null` (offen) setzbar, mind. eine Seite muss gesetzt sein (Editor-Validierung, UI-seitig — Slice 3+). `corridorInside(v, min, max)`: `v==null → null`; `v<min → false`; `v>max → false`; sonst `true` (`<`/`>` exklusiv geprüft, Grenzwert exakt gilt als „innen"). |
| notify | bool | Seit #1460 T1 (ADR-0043) **ohne Alarm-Wirkung** — verbleibt aus Bestandsschutz im Datenmodell (kein Feld-Entfernen), wird aber von keiner Auswertung mehr gelesen. Alarme laufen ausschließlich über `display_config.metric_alert_levels[metric]` (entspannt/standard/sensibel), unabhängig von diesem Schalter; seit #2793 S2b für die Ampel-Metriken über `display_config.ampel.metrics.<id>.alarm_ab` (§11 „Profil-Ampel“). Die Stufen-Feinwahl war im CorridorEditor (seit #2794 S3a Teil-PR 4a entfernt) nicht einzeln wählbar (Known Limitation, gespeicherter Wert bleibt erhalten). |
| mark | bool | **Ohne Wirkung seit #2792 S1c-4b:** die Wertebereich-Markierung im Compare-Mail-Renderer entfällt (`corridor_mark.py` gelöscht); die Farbe kommt aus der Profil-Ampel. Feld bleibt gespeichert. Kein Einfluss auf `comparison_scoring.py::calculate_score()`. |
| prio | enum \| optional | `"hoch"` \| `"mittel"` \| `"niedrig"` — **nur** Anzeige-Reihenfolge im Editor, kein Rang-/Score-Einfluss. |

### Single-Source-Matchlogik `corridorInside()`

Wortgleich an drei Stellen implementiert (keine Duplikate zulässig):

| Ort | Datei | Zweck |
|---|---|---|
| Frontend-Util (entfernt, Datei nicht mehr vorhanden; Verzeichnis `shared/corridor-editor/` seit #2794 S3a Teil-PR 4a weg) | `frontend/src/lib/components/shared/corridor-editor/corridorMatch.ts` | ersetzt `shared/layout-tab/ltIdealRange.ts::isIdealGood()`, Basis für Editor-Live-Vorschau |
| Python-Port | `src/services/corridor_match.py::corridor_inside()` | Compare-Mail-Renderer (`compare_html.py`) |

```js
function corridorInside(value, min, max) {
  if (value == null) return null;               // kein Messwert → neutral
  if (min != null && value < min) return false; // unter dem Korridor
  if (max != null && value > max) return false; // über dem Korridor
  return true;                                  // im Korridor
}
```

### Additivität & Datenerhalt

- **Trip (`internal/model/trip.go`) und ComparePreset (`internal/model/compare_preset.go`):**
  `corridors` steht **additiv neben** `AlertRules` bzw.
  `display_config["ideal_ranges"]` — beide bestehenden Mechanismen bleiben bis zu einem
  späteren, hier nicht enthaltenen Cutover die technische Wahrheit für den Δ-Wächter. Bestandsdaten
  ohne `corridors` laden mit leerem Slice, kein Feldverlust (Read-Modify-Write beim Speichern).
  Seit Issue #1244 gilt das nicht mehr nur beim Speichern, sondern symmetrisch auch beim Laden
  (`LoadTrip`/`LoadTrips`/`LoadComparePresets`) — s. Invarianten-Hinweis in Section 10.5 und 16.
- **Loader-Normalisierung (`src/app/loader.py`):** ein malformed `range` macht nie den Trip
  unladbar — defensiver Float-Cast, `isfinite`-Prüfung, Skalar/`null`/Kurz-Array-Eingaben werden
  still auf `[None, None]` normalisiert statt einer Exception.
- **Migration (`scripts/migrate_1231_corridors.py`, Slice 2):** überführt Bestands-`AlertRule`s
  nach `corridors[notify]` und Compare-`ideal_ranges` nach `corridors[mark]`, verlustfrei
  (Report `alt → neu` je Eintrag), respektiert #1191-Erhalt (`active_metrics: []` bleibt leer).

**Spec:** `docs/specs/_archive/modules/issue_1231_korridor_editor.md`

---

## 25) Location- und Group-DTO (Struct-Wahrheit, Nachtrag Audit 2026-10-21)

Bis 2026-10-21 hatte das Orts-DTO keinen eigenen Abschnitt; der Drift-Wächter
`tests/test_api_contract_drift.py` prüft nur `trip.go` und `compare_preset.go`. Die Tabellen
geben ausschließlich den Struct-Stand wieder (Typ, `omitempty`), keine neue Semantik.
Endpunkte: Sektion 0.5 (`/api/locations*`, `/api/groups*`).

**`Location`** — `internal/model/location.go`, persistiert unter `data/users/<uid>/locations/<id>.json`

| Feld | Go-Typ | JSON | Python (`src/app/user.py::SavedLocation`) |
|---|---|---|---|
| `id` | `string` | Pflicht | `id` |
| `name` | `string` | Pflicht | `name` |
| `lat` / `lon` | `float64` | Pflicht | `lat` / `lon` |
| `elevation_m` | `*int` | omitempty | `elevation_m` (int, Pflicht) |
| `region` | `*string` | omitempty | `region` (Lawinenregion, z. B. `AT-7`) |
| `bergfex_slug` | `*string` | omitempty | `bergfex_slug` (Bergfex-Slug für Schneedaten) |
| `activity_profile` | `*string` | omitempty | `activity_profile` (Enum `ActivityProfile`) |
| `group` | `*string` | omitempty | `group` |
| `group_id` | `*string` | omitempty | — (nur Go) |
| `display_config` | `map[string]interface{}` | omitempty | `display_config` |
| `timezone` | `string` | omitempty | `timezone` |
| `data_source` | `string` | omitempty | — (nur Go) |
| `created_at` | `*time.Time` | omitempty | `created_at` (str) |

**`Group`** — `internal/model/group.go`

| Feld | Go-Typ | JSON |
|---|---|---|
| `id` | `string` | Pflicht |
| `name` | `string` | Pflicht |
| `default_profile` | `*string` | omitempty |
| `order` | `int` | Pflicht |

**Hinweis:** `src/app/loader.py::save_location()` schreibt `group`, `group_id`, `data_source` und
`created_at` nicht zurück (Replace statt Read-Modify-Write). Ausnahme ist `timezone` (Issue #3120, 2026-11-30):
`load_all_locations()` liest es ein, `save_location()` schreibt es nur, wenn gesetzt (`omitempty`), und
übernimmt bei einem Objekt ohne Zone den Wert der vorhandenen Datei. Stand 2026-10-21 hat die
Funktion in `src/`/`api/` keinen Aufrufer — schreibend ist allein die Go-API.

## 26) Nutzerprofil und Sprache (Issue #2646, Epic #2644)

Sprache ist Eigenschaft des Nutzers (ADR-0104); Werte `de`/`en`, Standard `de`. `language` wird aus dem Auth-Kontext des angemeldeten Nutzers gelesen und geschrieben, nie über einen Fallback `"default"`. Das Profil liefert `GET /api/auth/profile`; einen Endpunkt `/api/me` gibt es nicht.

| Stelle | Feld / Verhalten |
|---|---|
| `GET /api/auth/profile` | `language`: `"de"` oder `"en"`, immer vorhanden. Ein Nutzer ohne gespeichertes Feld erhält `"de"` (ADR-0104 Nr. 9); `user.json` bleibt dabei unverändert |
| `PUT /api/auth/profile` | `language` optional; nur `"de"` oder `"en"`. Anderer Wert (auch leer): 400 `{"error":"invalid_language"}`, nichts wird geschrieben. Merge-Schreibweise: Bestandsfelder bleiben (ADR-0101) |
| `POST /api/auth/register` | `language` optional; fehlt es, bleibt das Feld unbestimmt (= `de`); ungültig: 400 `{"error":"invalid_language"}`, kein Konto |
| Cookie `gz_lang` | Go setzt es bei Login, Registrierung und Profil-Update mit `language` (`Path=/`, `Max-Age=31536000`, `SameSite=Lax`, `Secure` bei https, nicht HttpOnly) |
| `POST /lang` (nur SvelteKit-Frontend, nicht Go) | Formfeld `lang`; setzt `gz_lang` für Besucher (Paket #2648) |
| Fehlerobjekt (Zielbild ab #2675) | `{"code": "...", "message": "..."}`; bis dahin bleibt `{"error": "..."}` |

## 27) MCP-Konnektor „Gregor Wetter“ (Issue #3281, ADR-0128)

Abfrage-Schnittstelle für die Claude-App, **kein Kanal** (ADR-0095 unberührt). Zugang nur für Kennungen in `GZ_MCP_USER_IDS` (leer = niemand), nie für gesperrte Konten (ADR-0080); beides wird bei jedem Token-Gebrauch geprüft. Basis aller Adressen ist `GZ_PUBLIC_HOST`.

| Pfad | Verhalten |
|---|---|
| `GET /.well-known/oauth-protected-resource[/api/mcp]` | RFC 9728: `{"resource": "<Basis>/api/mcp", "authorization_servers": ["<Basis>"], "scopes_supported": ["wetter","offline_access"], "bearer_methods_supported": ["header"]}`; SvelteKit reicht die Wurzelpfade unverändert an Go durch |
| `GET /.well-known/oauth-authorization-server` | RFC 8414: `issuer`, Endpunkte unter `/api/mcp/oauth/`, nur `S256`, `token_endpoint_auth_methods_supported: ["none"]`, `client_id_metadata_document_supported: true`, `authorization_response_iss_parameter_supported: true` |
| `POST /api/mcp/oauth/register` | RFC 7591, JSON `{redirect_uris, client_name?, token_endpoint_auth_method?}`; nur `https://claude.ai/api/mcp/auth_callback` und Loopback (`http://localhost`/`127.0.0.1`, Port frei: leer oder 1–65535), sonst 400 `invalid_redirect_uri`; 201 mit `client_id` (`c_…`); 429 `too_many_requests` (20/h je IP, 500/Tag gesamt) |
| `GET/POST /api/mcp/oauth/authorize` | Parameter `response_type=code`, `client_id` (DCR-Kennung oder CIMD-Adresse auf `claude.ai`), `redirect_uri`, `code_challenge` + `code_challenge_method=S256` (Pflicht), `state`, `scope`, `resource` (= `<Basis>/api/mcp`). Ungültige Anfrage: 400-HTML, nie Weiterleitung. Ohne Sitzung: 302 `/login?redirect=<authorize-Pfad>`. Ohne Freigabe/gesperrt: 403-HTML, kein Code. POST `aktion=erlauben` → 303 an `redirect_uri` mit `code`, `state`, `iss`; sonst `error=access_denied`. Zustimmungsseite mit CSP (`form-action 'self' <Ziel>`, `frame-ancestors 'none'`) |
| `POST /api/mcp/oauth/token` | Formular. `grant_type=authorization_code` (`code`, `redirect_uri`, `client_id`, `code_verifier`; jeder Versuch verbraucht den Code, zweites Einlösen widerruft die Familie) oder `refresh_token` (Rotation; ein rotierter Token entwertet die Familie). 200 `{"access_token","token_type":"Bearer","expires_in":3600,"refresh_token","scope"}`, sonst 400 `invalid_grant`/`unsupported_grant_type`/`invalid_request`, 401 `invalid_client` |
| `POST /api/mcp` | Maschinenpfad (keine Herkunftsprüfung, keine JSON-Pflicht der Schutzschicht); das Sitzungs-Cookie wirkt hier nie als Anmeldung. JSON-RPC 2.0 (auch Liste); ohne/ungültiges Token 401 mit `WWW-Authenticate: Bearer resource_metadata="<Basis>/.well-known/oauth-protected-resource/api/mcp"` (`, error="invalid_token"` bei vorgelegtem Token). Methoden `initialize` (Protokolle `2025-11-25`, `2025-06-18`, `2025-03-26`, `2024-11-05`), `ping`, `tools/list`, `tools/call`; Benachrichtigungen → 202, leerer Batch `[]` oder ungültige Nachricht → `-32600`, kein JSON → 400 `-32700`, unbekannte Methode `-32601` |

**Werkzeuge** (Namen und Felder unübersetzt, Beschreibungen und Fehlertexte in der Kontosprache aus `internal/i18n/messages/{de,en}/mcp.json`):

- `ort_suchen {text}` → `{"kandidaten": [{name, anzeigename, land, lat, lon, zeitzone}]}` (höchstens 5, Mengenbremse `aufloesen`).
- `wetter {ort | lat+lon, von?, bis?, felder?}` → Antwort des Core-Endpunkts `GET /api/_internal/mcp/wetter` (`zeitzone`, `von`, `bis`, `begrenzt`, `einheiten` (Feld → Katalogeinheit), `stunden[]` in Ortszeit mit Offset). Jede Stunde enthält alle wählbaren Katalog-Metriken (abgeleitet aus `get_all_metrics()`, dedupliziert), u. a. `wind_chill_c` (°C), `precip_1h_mm`, `pop_pct`, `sonnenminuten`, `wmo_code`; Schnee (`enrich_snow`) nur im SNOWGRID-Gebiet. Nie `confidence_pct` (#710) oder `cape_jkg` (#1585). `felder` (Liste von Feldnamen, Zeit bleibt immer) reduziert `stunden` und `einheiten`; unbekannter Name → 422 `mcp_feld_unbekannt` mit `feld` und `gueltig` (Werkzeugfehler mit Katalogtext). Plus `ort {name?, land?, lat, lon, zeitzone}` und bei `begrenzt` ein `hinweis`.
- `regen_nowcast {ort | lat+lon}` (#3398) → Antwort des Core-Endpunkts `GET /api/_internal/mcp/nowcast?lat&lon` (intern, `X-GZ-Core-Auth`, ruft `RadarNowcastService.get_nowcast` ohne `user_id`; kein zweiter Quellenabruf). Felder: `beginn_min` (`null` wenn kein Beginn), `ende_min` (`null` wenn unbekannt), `laeuft_bereits`, `intensitaet` (Token `trocken` | `leicht` | `maessig` | `stark` | `gewitter` | `hagel_gewitter`, `null` bei `gedrosselt`/`nicht_verfuegbar`), `konvektiv`, `hagel`, `max_mm_h_erste_stunde`, `summe_erste_stunde_mm` (erste Stunde ab jetzt, nicht das Gesamtfenster), `quelle` (z. B. `radar`, `INCA`, `minutely_15`), `reichweite_min` (höchstens 180), `ueber_horizont_hinaus`, `gedrosselt`, `nicht_verfuegbar`, `trocken`, `frames[]` `{zeit, mm_h, konvektiv, hagel}` in Ortszeit (höchstens 180 Minuten), `zeitzone`, `lat`, `lon`. Go ergänzt `ort {…}`, `intensitaet_text` (Anzeige in der Kontosprache) und `hinweis`. Ohne Daten (gedrosselt/Ausfall) keine erfundenen Werte. Mengenbremse `vorhersage` und Kontingent `user_interactive` wie bei `wetter`; mehrdeutiger/unbekannter Ort wie bei `wetter`. Mehrdeutiger Ort: `{"mehrdeutig": true, "kandidaten": [...], "hinweis"}` ohne Stundenwerte. Unbekannter Ort, ungültige Eingabe (Codes von Go-Prüfung bzw. Core-4xx `mcp_zeitpunkt_ungueltig`, `mcp_bis_vor_von`, `mcp_koordinaten_ungueltig`, `mcp_zeitraum_ausserhalb`, `invalid_params` → eigene Texte in `mcp.json`, der deutsche Core-Text geht nie hinaus), Mengenbremse, erschöpftes Kontingent (`user_interactive`, ADR-0117) und Wetterdienst-Fehler: `isError: true` mit Katalogtext (bei Wartezeiten mit Sekunden bzw. Minuten).

Ablage: `GZ_DATA_DIR/mcp/clients.json` (DCR-Clients) und `GZ_DATA_DIR/mcp/tokens.json` (nur sha256-Hashes); Codes und Client-Dokumente nur im Speicher.

## Changelog

- 2026-12-04: Issue #3718 (Spec `docs/specs/modules/fix_3718_reiter_grundauswahl_ohne_anzeige.md`) — `GET /api/briefings/{id}/placements?kind=route` und die Vorschau (`kind=route`) tragen neu `grundauswahl: {quelle, metrics}`: die vom unveränderten Lader gewählte Grundauswahl des Trips (`display_config` | `weather_config` | `profil`). Der Reiter Wetter zeigt für Trips ohne eigene Anzeige-Einstellung (fehlendes `display_config` oder nur `placements`) diese Auswahl statt des Register-Standards; Speichern aus dem Reiter schreibt Grundauswahl ± die geänderte Größe, `placements` bleiben. Ortsvergleich unverändert (kein Feld). Go reicht die Antwort unverändert durch.
- 2026-12-03: Issue #3260 S3b2 (Spec `docs/specs/modules/feat_3260_s3b2_pille_abo_ampel.md`) — Stage-Weather-DTO `risk` (Abschnitt 23) hat den Wert `orange` als vierte Stufe: `green|yellow|orange|red`. Die Pille wird aus der Abo-Ampel bewertet (Parität mit dem Briefing), nicht mehr über die RiskEngine. Feldnamen und Struktur unverändert; `null` bei fehlender Wetterbasis.
- 2026-11-30: Issue #3120 (Spec `docs/specs/modules/fix_3120_delta_alarm_ortszeitzone.md`) — Das Orts-Feld `timezone` wird von Python gelesen und beim Speichern erhalten (vorher verloren; Abschnitt 25). Kein Schema-Bruch: Feld nur wenn gesetzt, `omitempty` wie Go. Der Abweichungs-Alarm des Ortsvergleichs zeigt Uhrzeiten in der Orts-Zeitzone (Rückfall Koordinaten); Alarm-Felder bleiben unverändert.
- 2026-11-28: Issue #2799 S7a2 (Spec `docs/specs/modules/feat_2799_s7a2_ampel_aktivierung.md`) — `cloud_total`, `cloud_low`, `dewpoint`, `sunshine` färben nach der Abo-Ampel (Pille, Trip-Stundentabelle, Orte-Übersicht/-Stunden, Ausblick, Telegram, SMS/Premium-SMS); Sonnenstunden nur als Tageswert (neue Stelle `telegram_stunde`). SMS-Token `CT`/`CL`/`DP`/`SU` zeigen ihren Wert erst ab Gelb (`sms_format.md` v2.51). Kein Endpunkt, kein Schemafeld geändert; Alarm unverändert.
- 2026-11-27: Issue #3440 (Spec `docs/specs/modules/feat_3440_test_schicken_menue.md`, Scheibe S5a von #2797) — `POST /api/briefings/{id}/send` nimmt optional `channel` (`email|telegram|sms|premium_sms`) und sendet dann nur an diesen Kanal; unbekannt ⇒ 400 `invalid_channel` (Go und Python). Neu: `422 email_unverified` (Einzelversand an E-Mail bei unbestätigter Adresse). Erfolgsantwort für Trip und Vergleich enthält `sent_channels`. Kein Schema-Bruch: ohne `channel` bleibt das bisherige Verhalten. Abschnitt 10.1.
- 2026-11-26: Issue #2989 (Spec `docs/specs/modules/refactor_2989_compare_default_order_ssot.md`) — `GET /api/compare/metrics` liefert zusätzlich `default_order` (Standardfolge der wählbaren Ortsvergleich-Schlüssel aus dem Backend-Katalog, §15.1). `metrics` unverändert. Das Frontend liest die Standardmenge daraus; die Frontend-Liste `COMPARE_METRIC_KEYS` entfällt.
- 2026-11-26: Issue #3398 (Spec `docs/specs/modules/mcp_wetter_vollstaendig.md`) — MCP-Werkzeug `wetter` liefert alle wählbaren Katalog-Metriken stündlich (inkl. `wind_chill_c`, Schnee im SNOWGRID-Gebiet) und nimmt `felder` an (422 `mcp_feld_unbekannt`). Neues Werkzeug `regen_nowcast` mit Core-Endpunkt `GET /api/_internal/mcp/nowcast` (Abschnitt 27). (Spec `docs/specs/modules/mcp_wetter_vollstaendig.md`) — MCP-Werkzeug `wetter` liefert alle wählbaren Katalog-Metriken stündlich (inkl. `wind_chill_c`, Schnee im SNOWGRID-Gebiet) und nimmt `felder` an (422 `mcp_feld_unbekannt`). Neues Werkzeug `regen_nowcast` mit Core-Endpunkt `GET /api/_internal/mcp/nowcast` (Abschnitt 27).
- 2026-11-25: Issue #2988 S2 (Spec `docs/specs/modules/rework_2988_ampel_ableitung.md`) — neu `POST /api/ampel/aufloesung`: der Python-Kern löst bis zu 32 Entwürfe (Vorlage + Abweichungen, Altbestand eigener Vorlagen) zur vollständigen Ampel auf; zustandslos, noch ohne Aufrufer. §11 „Ampel auflösen“.
- 2026-11-25: Issue #3277 (Epic #3122 B6b-3, Spec `docs/specs/modules/feat_3277_altfelder_entfernen.md`) — Die zehn Altfelder `channel_layouts`, `channel_layouts_per_report`, `channel_active_metrics`, `outlook_metrics`, `outlook_metric_formats`, `hourly_metrics`, `hourly_metric_formats`, `show_outlook`, `multi_day_trend_reports`, `outlook_enabled` sind aus Python-Modell (`UnifiedWeatherDisplayConfig`, `TripReportConfig`), Loader, Serialisierung, E-Mail-Renderern (Parameter `show_outlook`) und dem Go-Struct `ComparePreset` (Feld `OutlookEnabled`) entfernt. Gelesen werden sie nicht mehr; jedes Speichern über Python (`save_trip`, `update_trip`, `save_location`, Status-/Pause-Schreiber der Ortsvergleiche) entfernt sie aus oberster Ebene, `display_config` und `report_config` (zentrale Liste `ALTFELDER` in `src/app/loader.py`), alle übrigen Schlüssel bleiben per Merge erhalten (ADR-0101). Ausblick an/aus und „Ausblick erscheint im“ stehen allein in `display_config.placements.outlook_reports`. Go-Schreibwege lassen einen von Clients gesendeten Schlüssel `outlook_enabled` beim Dekodieren fallen; Bestand bleibt bis zum Datenlauf #3351. Request-Felder `hourly_metrics`/`hourly_metric_formats` der Validator-Vorschau bleiben (Request-Parameter ohne Store-Bezug). Für Nutzer ändert sich in keinem Kanal etwas.
- 2026-11-24: Issue #3036 — `GET /api/briefings/{id}/placements?kind=route`: `blocks` (Trip) führt zusätzlich `show_compact_summary` (Kurz-Zusammenfassung) und `show_stability` (Großwetterlage). Beide Schalter stehen unter „Ganze Blöcke ein- und ausschalten“ in der Tabelle „Was steht wo“ und sind bei Kompakt-Format gesperrt; gespeichert werden sie als `report_config.show_compact_summary` bzw. `report_config.show_stability`.
- 2026-11-23: Issue #3304 (Teil A von #3041, Spec `docs/specs/modules/feat_3304_was_steht_wo_vorschau.md`) — neu `POST /api/briefings/placements/vorschau?kind=route|vergleich`: Tabelle „Was steht wo“ für einen noch nicht angelegten Trip bzw. Orts-Vergleich, gleiche Antwort wie `GET /api/briefings/{id}/placements`, immer `stored: false`, kein `ETag`, schreibt nichts. Abschnitt „Tabelle … Lese- und Schreib-Endpoint“.
- 2026-11-23: Issue #3276 (Epic #3122, Spec `docs/specs/modules/feat_3276_vergleich_altfelder_entfernen.md`) — Ortsvergleich sendet beim Anlegen (POST) und Speichern (PUT) die sechs Altschlüssel `channel_layouts`, `outlook_metrics`, `outlook_metric_formats`, `channel_active_metrics`, `hourly_metrics`, `hourly_metric_formats` nicht mehr (auch nicht leer); Bestand bleibt per Merge erhalten (Bereinigung #3277). Bedienflächen Stundenverlauf (`CompareHourlyLayoutControls.svelte`, gelöscht) und Ausblick im Ortsvergleich entfernt; Trip unverändert (#3297).
- 2026-11-23: Issue #3237 (Altpfad entfernt) — Die Tabelle `display_config.placements.rows` ist die einzige Quelle für alle vier Kanäle. Neue Trips und Orts-Vergleiche bekommen die Tabelle bei der Anlage aus der Grundauswahl (`placements_aus_grundauswahl`, Go ruft nur den Kern-Endpunkt `…/placements/erstanlage` auf). Abos ohne `rows` werden aus der Grundauswahl aufgelöst, nie aus `channel_layouts`, `outlook_metrics`, `channel_active_metrics`, `hourly_metrics`, `show_outlook`. Entfernt: `placements_from_legacy`, `scripts/migrate_3157_placements.py`, Begleitfeld `show_stability_off`. Validator-Endpoint `GET /api/_validator/metrics-for-channel`: `source` ist jetzt `"placements"` oder `"grundauswahl"` (statt `per_report|per_channel|global`); Eintrag vom 2026-05-29 (#448) ist insoweit überholt. Wächter: `tests/test_altpfad_import_sperre.py`.
- 2026-11-22: Issue #3281 (ADR-0128) — MCP-Konnektor „Gregor Wetter“: OAuth 2.1 (`/api/mcp/oauth/{register,authorize,token}`, Metadaten unter `/.well-known/oauth-*`) und MCP-Endpunkt `POST /api/mcp` mit den Werkzeugen `ort_suchen` und `wetter` (Abschnitt 27). Neue Env `GZ_MCP_USER_IDS`.
- 2026-11-22: Issue #3275/#3237 (Epic #3122) — Anlage (`POST /api/trips`, `POST /api/compare/presets`, `POST /api/briefings`) schreibt sofort die volle Tabelle `display_config.placements` aus der Grundauswahl (Kern-Endpunkt `GET /api/briefings/{id}/placements/erstanlage` liefert jetzt `{ "placements": {...} }` statt `{ "show_stability_off": bool }`; nur Go). Der Tabellen-PUT fragt den Kern nicht mehr und lässt `report_config` unverändert (kein 502 mehr). Die Orte-Anlage-Marke (`placements` ohne `rows`) entfällt. `GET /api/_validator/metrics-for-channel`: `source` = `placements` | `grundauswahl`, `metric_ids` aus der Tabelle; `channel=premium_sms` folgt der SMS-Spalte, ein Kanal ohne Tabellenspalte ergibt 422. Spec: `docs/specs/modules/feat_3237_altpfad_entfernen.md`.
- 2026-11-20: Issue #3197 (ADR-0108) — Etappen-Feld `stages[].grundtempo_kmh` (optional, 0,5 bis 60 km/h): überschreibt nur das Grundtempo dieser Etappe, Fortbewegung bleibt trip-weit; `arrival_calculated` je Etappe mit diesem Tempo. PUT/POST: außerhalb des Bereichs oder kein Zahlwert → 422 (`invalid_params`); fehlt das Feld, gilt das Trip-Tempo (Zurücknehmen entfernt es). Ungültige gespeicherte Werte werden beim Laden ignoriert. Keine Migration.
- 2026-11-20: Issue #3196 (ADR-0108 Nr. 2/5) — Trip-Feld `tempo {fortbewegung, grundtempo_kmh}` (Abschnitt „Tempo“): `PUT /api/trips/{id}` (Key fehlt = Bestand, gesetzt = nur dieses Feld, `arrival_calculated` neu), `POST /api/trips` prüft `tempo` (422 bei ungültigem Wert). Gehzeit-Formel wechselt auf DAV (DIN 33466): `ComputeStageArrivals`, `compute_stage_arrivals` und `computeArrivalTimes` rechnen identisch über die gemeinsame Falltabelle `tests/fixtures/naismith_dav_paritaet.json`. Bestandstrips ohne `tempo` werden beim Lesen aus `activity` abgeleitet; `scripts/migrate_3196_trip_tempo.py` schreibt `tempo` und rechnet `arrival_calculated` einmalig neu (PO-Entscheidung 2026-11-20: Gehzeiten aller Bestandstrips ändern sich bewusst). `activity` bleibt auf der Platte, wird von der Oberfläche nicht mehr geschrieben.
- 2026-11-20: Issue #3189 — `MetricPreset.herkunft {id, name}` (optional, §15.5): `POST /api/metric-presets` übernimmt die Herkunft (Trip bzw. Orts-Vergleich), Name eingefroren, getrimmt, auf 200 Zeichen gekappt, leer = verworfen; `PATCH` lässt sie unverändert; Bestand ohne Feld bleibt gültig.
- 2026-11-20: Issue #3196 (ADR-0108 Nr. 2/5) — Neues Trip-Feld `tempo = {fortbewegung: "fuss"|"rad"|"mtb"|"ski", grundtempo_kmh}`; Gehzeit und `arrival_calculated` nach DAV (DIN 33466) statt Naismith-Summe, Raten folgen dem Grundtempo. `PUT /api/trips/{id}` merged `tempo` optional (fehlt = Bestand), ungültig → 422 `invalid_params`. `activity` bleibt Altfeld; fehlt `tempo`, wird es beim Lesen abgeleitet (Go `normalizeTrip`, Python-Loader). Abschnitt „Tempo" ersetzt „Activity Types". Migration `scripts/migrate_3196_trip_tempo.py`.
- 2026-11-19: Issue #3172 (ADR-0125) — `GET /api/briefings/{id}/placements`: `sms_example.overflow` entfällt (die Orte-SMS trägt keinen Rest-Zähler `+N` je Ort mehr); `sms_example.max_length` ist für Orte 160 wie beim Trip; Legende der Orte mit festem Eintrag `O1` (`key: "ort_nummer"`, Bedeutung aus dem Server-Katalog).
- 2026-11-19: Issue #3154 (Epic #3122, Spec Teil A Nr. 8, AC-11) — Erstes Speichern der Tabelle „Was steht wo“ ändert die Ausgabe nicht: `PUT /api/briefings/{id}/placements?kind=route` fragt den Kern (`GET …/placements/erstanlage`, neu, nur für Go) und schreibt beim ersten Speichern eines Trips mit `show_outlook: false` (nicht Kompakt) `report_config.show_stability = false` im selben Vorgang mit; Kern-Fehler 502, nichts geschrieben. Umrechnung `placements_from_legacy`: bei Kompakt-Format wird `show_outlook` für `outlook_reports` nicht ausgewertet (die Kompakt-Mail zeigte den Ausblick unabhängig davon); `GET` zeigt ihn entsprechend.
- 2026-11-19: Issue #3154 (Epic #3122) — `GET /api/briefings/{id}/placements`: `rows` führt jede Metrik der Grundauswahl beider Briefing-Typen, auch eine nur morgens oder nur abends gewählte (`morning_enabled`/`evening_enabled`), genau wie `placements`. Beispielwerte und Marken gelten weiter für das gerenderte Briefing; eine dort nicht gewählte Metrik bekommt keine Marke. Keine DTO-Änderung.
- 2026-11-18: Issue #3101 (Epic #3047, ADR-0121 Nachtrag 4) — Ein Vokabular in allen Kanal-Listen: Der Kanal-Listen-Resolver liefert für Orte die Listen `email`, `telegram`, `sms`, `premium_sms` (samt Layout-Kanälen) mit Katalog-ID (`metric_id` = `temperature`) und `aggregation` statt Renderer-Kennung (`temp_max`). Die Übersetzung in die Renderer-Kennung geschieht erst direkt vor dem Renderer (`compare_metric_ids.renderer_kennung`, Gegenrichtung `katalog_paar`). Der Alt/Neu-Vergleich der Platzierungen (`placements`) vergleicht über die Katalog-ID; die Tabelle „Was steht wo“ liest Ausblick-Spalten aus denselben Zeilen wie der Renderer. Keine DTO-, Daten- oder Ausgabeänderung. Section 16.
- 2026-11-18: Issue #3122 B2b — `GET /api/briefings/{id}/placements`: `placements` bei `stored: true` wie gespeichert (unbekannte/reservierte Schlüssel überleben GET → PUT); neu `sms_example.overflow` (Rest-Zähler `+N` je Ort, Trip `null`); Orte ohne gespeicherte Tabelle mit Beispielwerten, Marken und Legende; Legende erklärt `NS` (Orte). Trip-Laden: `display_config` nur mit `placements` = wie fehlend (erstes Speichern tauscht die Grundauswahl nicht aus).
- 2026-11-18: Issue #3122 B2 Fix-Loop — Entitäts-Kennungen sind auf 250 Bytes begrenzt (`store.MaxEntityIDBytes`, Dateiname `<id>.json` ≤ 255 Bytes): überlange Kennung ergibt auf allen Routen 400 `validation_error` statt 500. Statuscode-Tabelle für `GET|PUT /api/briefings/{id}/placements` ergänzt (413, 415, 500, 502, 503).
- 2026-11-19: Issue #3155 (B4 von #3122, ADR-0109 Nr. 4, ADR-0124 Nr. 6) — **kein neues Feld**, Bedeutungsänderung: `outlook_reports` (Tabelle „Was steht wo“, Altbestand über `_legacy_outlook_reports`) ist die eine steuernde Stelle des 3-Tages-Ausblicks je Briefing; `show_outlook` steuert nur noch die Großwetterlage. Der Abschnitt zu `show_outlook` im Trip-Konfigurationsfeld-Katalog ist entsprechend neu gefasst. Die Ausgabe heißt überall „3-Tages-Ausblick“ (Telegram, Mail, Ortsvergleich). Spec: `docs/specs/modules/feat_3155_ein_name_ausblick.md`.
- 2026-11-18: Issue #3122 B2 (ADR-0124) — neu `GET|PUT /api/briefings/{id}/placements?kind=route|vergleich`: Lesen der Tabelle „Was steht wo“ über den Python-Kern (Zeilen, Zustände, Beispielwerte und SMS-Beispiel aus dem echten Renderer mit festem Beispiel-Datensatz, Marken, `outlook_reports`, Blöcke, Kürzel-Legende), Schreiben nur von `display_config.placements` mit `If-Match`. Abschnitt „Tabelle … Lese- und Schreib-Endpoint“, Inventar 0.5.
- 2026-11-17: Issue #3122 (ADR-0124), Doku-Abgleich ohne Codeänderung — `TripReportConfig.show_outlook` richtiggestellt: der Schalter wirkt nur auf die Vollformat-Mail (HTML und Klartext), nicht auf Kompakt-Mail und Telegram; die beiden weiteren Steuerstellen des Ausblicks (`multi_day_trend_reports`, `display_config.outlook_metrics`) sind an derselben Zeile genannt. Belege: `src/output/renderers/email/html.py` (`outlook_active`), `plain.py`, `email/__init__.py` (Aufruf `render_compact` ohne `show_outlook`), `narrow.py` (`render_telegram_bubbles`), `src/services/report_config_resolver.py` (`show_multi_day_trend`). Dazu Soll-Hinweise auf ADR-0124 (eine Tabelle „Was steht wo“, eine steuernde Stelle für den Ausblick, neu geschnittenes Speicherformat); bis zum Bau zu #3122 bleibt der Vertrag unverändert.
- 2026-11-17: Issue #3097 (Epic #3058, Phase 3b, ADR-0121 Nachtrag 3b) — Neues optionales Feld `display_config.hourly_metric_formats: Record<string, boolean>` (Orts-Vergleich): Roh/Einfach je Zeile im Stundenverlauf der Orts-Mail (HTML und Klartext) und der Vorschau; fehlt = Roh, Mail byte-gleich. Der Resolver liefert `hourly[].format` (`simplified`/`raw`/`null`) statt immer `null`. Validator-Vorschau `POST /api/_validator/compare-email-preview` akzeptiert additiv `hourly_metric_formats`. Keine Go-Änderung. Section „Compare Presets" (`hourly_metric_formats`).
- 2026-11-17: Issue #3096 (Epic #3047, Phase 3a, ADR-0121 Nachtrag 3a) — E-Mail (Trip und Orts-Vergleich, HTML und Klartext) liest Spalten und Folge aus `resolve_channel_lists()`; die Orts-Stundenverlauf-Liste (`hourly`) wird jetzt von der Orts-Mail und vom Resolver-Adapter gelesen und ist für Orte nie `None` (die Vorgabe löst `compare_hourly_metric_ids` einmal auf). `None` bleibt nur bei Trip-`hourly` und kanalweise als „kein Filter“. Korrigiert den Satz „Noch kein Renderer liest sie“ aus dem Eintrag 2026-11-16 (#3065) für `hourly`; `outlook` liest weiterhin kein Renderer. Keine DTO-, Schreib- oder Konfigurationsänderung.
- 2026-11-16: Issue #3048 (Altbestand-Trip) — Der Loader ergänzt den Trip-Anlege-Standard (`DEFAULT_TRIP_METRIC_IDS`) nur im Trip-Ladepfad (`_parse_display_config(..., trip_standard_bei_leer=True)`), wenn `display_config.metrics` fehlt oder `[]` ist. Vorhandene, alle ausgeschaltete Einträge (#1394, bewusst leer) bleiben leer. Der Orte-Ladepfad ergänzt keinen Trip-Standardsatz (Ort ohne `metrics` bleibt ohne Liste; Prod-Orte haben keine `display_config`, daher ohne Nutzerwirkung), kein Rückschreiben auf die Platte; Mail-Überblick und Etappen-/Nachttabellen nutzen dieselbe Liste. Keine DTO-Änderung. Issue #3052: Telegram-Kopf eines Trip-Briefings zeigt die Briefing-Art in Nutzersprache (`briefing_typ()`, gemeinsam mit der Mail); keine DTO-Änderung. Spec `docs/specs/modules/fix_3048_altbestand_telegram_kopf.md`.
- 2026-11-16: Issue #3057 (Epic #3047, Phase 2a, ADR-0121) — Kanal-Liste wird über den reinen Resolver `resolve_channel_lists()` gelesen (Trip und Orte, `surface="trip"|"compare"`); `get_metrics_for_channel()` und `resolve_compare_render_options()` sind Adapter mit unveränderten Signaturen. Lesend zusätzlich akzeptiert: Zeilen-Feld `format` (`raw|simplified|null`) und Schlüssel `premium_sms` (Fallback SMS-Liste). Keine Schreibänderung, keine Ausgabeänderung. Section 16.
- 2026-11-21: Issue #3198 (S4b-3) — Anlege-Editor des Orts-Vergleichs ohne Aktivitätsprofil-Auswahl. Neuanlage `POST /api/compare/presets` schickt `display_config.ampel.template` (angezeigte Vorlage) und `profil: "allgemein"`; `?from=<id>` übernimmt `ampel.template` der Quelle, sonst `profil`, sonst `allgemein`. Keine Go- oder Python-Änderung, keine DTO-Änderung. Spec: `docs/specs/modules/feat_3198_s4b3_compare_anlegen_ohne_profil.md`.
- 2026-11-16: Issue #3065 (Phase 2b, ADR-0121 Nachtrag 2b) — Der Kanal-Listen-Resolver liefert zusätzlich die Flächen-Listen `outlook` (Trip und Orte) und `hourly` (nur Orte) als Katalog-IDs; `None` = Renderer-Vorgabe, leeres Tupel = Block entfällt. Der Trip-Ausblick wird auf dem Trip-Modell aus dem Trip-Ladepfad berechnet (Altbestand ohne Grundauswahl erhält dort den Trip-Standardsatz, #3048). Noch kein Renderer liest sie; keine DTO-, Schreib- oder Ausgabeänderung.
- 2026-11-14: Issue #2069 — Alarm-Vorschau (`POST /api/trips/{id}/alert-preview`, `POST /api/briefings/{id}/alert-preview?kind=route`) rendert `changes` und `official` mit den echten Segmenten des Bezugstags (heute, sonst nächste, sonst letzte Etappe) statt Platzhaltern; `official` mit gemessener km-Spanne wie der Versand. Antwort additiv `bezugstag` (ISO oder `null`) und `stundenreihe` (bool). Unbekannte `segment_id` ⇒ `422 segment_unbekannt` auch bei nicht heute laufendem Trip; Trip ohne Etappe mit Wegpunkten ⇒ neuer Code `422 trip_ohne_segmente`. Section 22.5. Spec: `docs/specs/modules/alert_preview_echte_segmente.md`.
- 2026-11-13: Issue #2219 — Alarm-Vorschau (`POST /api/trips/{id}/alert-preview`, `POST /api/briefings/{id}/alert-preview`, beide Zweige) prüft Eingaben vor dem Rendern und antwortet mit lokalisiertem `422` statt `500`: `schwere_unbekannt`, `zeitstempel_ohne_zone`, `onset_tagesbezug_unvollstaendig`, `onset_shift_null` (Section 22.5). Der Replay-Zweig zeigt den Beginn mit Tagesbezug (z. B. `R0.8@Sa0:23 >@Sa0:38`). Stub-Segmente nutzen die Koordinaten des ersten Trip-Orts (Ortszeit statt UTC). Versandpfad unverändert; keine Response-Felder neu. Spec: `docs/specs/modules/fix_2219_alarm_vorschau_haerten.md`.
- 2026-11-09: Issue #2794 S3a Teil-PR 1 (Backend) — `MetricPreset.kind` (`route`|`vergleich`, Default `route`), `is_default` exklusiv je Art, Name eindeutig je Art und Systemvorlagen-Namen gesperrt (409 `name_exists`, auch PATCH), `horizons` entfällt (Migration `scripts/migrate_2794_preset_horizons.py`); `POST /api/trips` / `POST /api/compare/presets` ohne `display_config` übernehmen die Standardvorlage der Art (§15.5); `GET /api/metrics` mit `group`, `alertable`, `is_precursor`, `allowed_sides`, `display_only` (§15); Python `app.ampel.deviation_count` (Abweichungszähler, Fixtures `tests/fixtures/ampel_deviation_cases.json`).
- 2026-11-10: Issue #2794 Teil 3 — Alarmquelle Profil-Ampel (`ampel_alarmquelle_aktiv`, `alarmfaehige_felder()`): Alarm auch ohne Empfindlichkeitsstufen, wenn eine aktive Metrik `alarm_ab` ≠ `never` hat; keine DTO-Änderung.
- 2026-11-06: Issue #2792 S1c-4b — Ampel als einzige Bewertung (ADR-0106): `sms_threshold` und `corridors[].mark` ohne Wirkung (Werte bleiben gespeichert); §11 „Profil-Ampel“ beschreibt die Umschaltung; SMS/Premium-SMS/Telegram-Hervorhebung nach Ampel (s. `sms_format.md` v2.38).
- 2026-11-04: Issue #2792 S1a — Profil-Ampel `display_config.ampel` (Trip, ComparePreset, Weather Config; §11 „Profil-Ampel"), `MetricPreset.ampel` (§15.5), `GET /api/templates` mit `ampel` je Vorlage, Fehlercode `ampel_ungueltig`.
- 2026-10-30: Issue #2645 (S0, Doku) — Abschnitt 26 „Nutzerprofil und Sprache“: `language`, `invalid_language`, Cookie `gz_lang`.
- 2026-10-24: Issue #2359 — Kennungsraum Trip/Ortsvergleich: `POST /api/trips` (neuer Abschnitt „Kennungs-Konflikt“) sowie Compare-Preset POST/PUT antworten bei belegter Kennung mit 409 `id_conflict` (statt 500 `store_error`).
- 2026-10-21: Doku-Drift (kein Code) — Profil-DTO um `email_verified`, `sms_verified`, `pending_sms_to`,
  `telegram_chat_id` ergänzt; neuer Unterabschnitt „SMS-Nummer-Verifikation“ (#2406); `User`-Struct-Block
  auf Struct-Wahrheit inkl. `SmsVerificationCode`/`PremiumSmsLinkCode`; Forecast-Zusatzfelder
  (`wind_dir_deg` → `wind_direction_deg`, +9 Felder) und SegmentWeatherSummary (+8 Felder, Go-Abweichung
  `sunny_hours_h`) nachgezogen; doppelt vergebene „17)“ → 17 / 17.1 / 17.2.
- 2026-10-17: Issue #2521 Scheibe S2 (ADR-0092) — Onboarding: Profil-DTO erhält
  `onboarding_pending`, `onboarding_dismissed`, `checklist_dismissed` (immer vorhanden) sowie
  `test_mail_sent_at`, `first_briefing_at` (`omitempty`, read-only); `PUT /api/auth/profile`
  nimmt nur die beiden Dismiss-Flags. `POST /api/notify/test` (`email`) sendet über die normale
  Versandkette an die bestätigte Profiladresse; gesperrt bei fehlender/unbestätigter Adresse
  oder Kennung `default`. Spec: `docs/specs/modules/onboarding_willkommen_checkliste.md`.
- 2026-10-03: Issue #2160 (Epic #2138, ADR-0081) — Kontoloeschung mit Re-Auth: neuer
  Endpunkt `POST /api/auth/account/delete` (Body `{password?, code?}`) und
  `POST /api/auth/account/delete-code`; der alte DELETE auf `/api/auth/account` ist entfallen
  (404/405). Profil-DTO erhält `has_password` (bool, immer vorhanden). Details Section 19
  „Kontoloeschung mit Re-Auth".
- 2026-09-28: Issue #2155 Scheibe S2 (Epic #2138, ADR-0079) — `GET
  /api/scheduler/status` ist nicht mehr öffentlich: Header `X-GZ-Status-Token`
  (Env `GZ_STATUS_TOKEN`, konstantzeitiger sha256-Vergleich) ist Pflicht, leeres/nicht
  gesetztes Token sperrt den Endpunkt fail-closed für jede Anfrage, auch mit gültiger
  Sitzung; Fehlerfall 401 `{"error":"unauthorized"}`. Neu: `GET
  /api/scheduler/status/me` (Session-Pflicht) liefert nur den eigenen Lauf-Status
  von `trip_reports_hourly`, genutzt von der Konto-Seite. `/api/debug/` ist nicht mehr
  in der Public-Allowlist, sondern zusätzlich anmeldepflichtig und hinter
  `RequireAdmin` (401 ohne Sitzung, 403 Nicht-Admin, 200 Admin); ein mitgeschickter
  fremder `user_id`-Query-Parameter wird durch die Admin-Kennung aus dem
  Auth-Kontext ersetzt.
- 2026-09-28: Issue #2293 Scheibe S2 (Epic #1374/#2345) — `ComparePreset` bekommt das Feld
  `AlertChannels *AlertChannelsConfig` (identischer Typ wie beim Trip), materialisiert beim
  Laden über `store.NormalizeComparePreset`/`normalizeLoadedComparePreset` (reine
  In-Memory-Auflösung, kein Write-Back durch ein GET). Alarm- (`alert_channels`) und
  Briefing-Kanäle (`send_telegram`/`send_sms`/`send_premium_sms`) sind am Ortsvergleich damit
  vollständig entkoppelt — identisch zum Trip, s. „alert_channels" oben. Neuer eigener
  Premium-SMS-Schalter im Versand-Reiter (`send_premium_sms`) löst die bisherige stille
  Kopplung „Alarme-Reiter-Premium-SMS-Klick setzt auch das Briefing-Flag" (#2448) auf.
  Alt-Bestand ohne `alert_channels` mit `send_premium_sms=true`: die Materialisierung deutet
  das als Alarm-Absicht (`alert_channels.premium_sms=true`) und setzt `send_premium_sms` beim
  Laden zusätzlich auf `false` (persistiert mit dem nächsten PUT); Python-seitiger Guard in
  `effective_compare_briefing_channels` (`src/services/compare_alert_channels.py`) deckt
  dasselbe Zeitfenster vor dem ersten Go-Schreibzugriff ab. Details:
  `docs/specs/modules/feat_2293_s2_compare_alarm_kanaele.md`.
- 2026-09-28: Issue #2155 Scheibe S1 (Epic #2138, ADR-0078) — Admin-Rolle über die
  ENV-Liste `GZ_ADMIN_USER_IDS` (komma-getrennt, leer = niemand ist Admin). Neue
  Go-Middleware `RequireAdmin` schützt `POST /api/scheduler/trip-reports`,
  `/api/scheduler/alert-checks` und `/api/scheduler/inbound-commands`: Nicht-Admins
  erhalten 403 `{"error":"forbidden"}`, ohne Sitzung bleibt es 401. Der Cron-Scheduler ist
  nicht betroffen. `GET /api/auth/profile` liefert neu `role` (`admin`|`user`, abgeleitet,
  nicht schreibbar). Der Knopf „Briefing senden" der Trip-Liste nutzt nun
  `POST /api/trips/{id}/send?report_type=morning|evening` für genau den gewählten Trip.
  `GET /api/scheduler/status` und `/api/debug/` zu diesem Zeitpunkt noch unverändert
  (folgte mit S2, siehe Eintrag oben).
- 2026-09-22: Issue #2404 (Scheibe S2 von #2153, Epic #2138) — neuer schlüsselbasierter
  `MailFloodLimiter` (Token-Bucket, Vorbild `IPRateLimiter`) begrenzt Bestätigungsmails aus `PUT
  /api/auth/profile` und `POST /api/auth/verify-email/resend` auf 10/Stunde je User-ID UND je
  Zieladresse, unabhängig gezählt. `PUT /api/auth/profile` bekommt neu `429
  {"error":"rate_limit_exceeded"}` mit `Retry-After`-Header bei ausgeschöpftem Kontingent, gesamter
  Request wird verworfen (kein Teil-Save). `POST /api/auth/verify-email/resend` bleibt aus
  Privacy-Gründen immer `200`, unterdrückt bei ausgeschöpftem Adress-Kontingent nur den
  Mailversand, und konsumiert dabei bewusst ausschließlich den Adress-Bucket, nie das
  User-Kontingent des per `username` benannten (potenziell fremden) Kontos. Details:
  `docs/specs/bugfix/profile_mail_ratelimit.md`.
- 2026-09-21: Issue #2391 (Scheibe S3 von #2150, Epic #2138) — `GET /api/forecast` (Go) bucht
  vor dem Abruf das Tageskontingent beim Python-Core, statt es zu umgehen: neuer interner
  Endpunkt `POST /api/_internal/forecast-budget/reserve` (`api/routers/internal.py`) prüft und
  bucht in einem Aufruf gegen `ForecastBudgetGate`; neue Fehlerantworten `401` (fehlender
  Nutzerkontext, geprüft vor der Parametervalidierung) und `429` mit `Retry-After`-Header bei
  erschöpftem Kontingent. Fail-open bei unerreichbarem Core (unverändertes Verhalten). Details
  Section 13, ADR-0076, `docs/specs/modules/forecast_go_pfad_kontingent.md`.
- 2026-09-20: Issue #1507 Scheibe S5c (Block C von #2257, Epic #1419) — neues optionales Feld
  `hail_potential_mf` auf `ForecastDataPoint`: Hagel-**Rohwert** von Météo-France AROME für
  Frankreich/Korsika (`fr_direct`), Coverage `HAIL__GROUND_OR_WATER_SURFACE`, live gegen
  `GetCapabilities`/`DescribeCoverage` verifiziert (uom `kg kg-1`). Teilt sich denselben
  Sammelabruf-Mechanismus und dasselbe Zeitbudget wie die bestehende Blitzdichte
  (`lightning_density_per_km2_3h`, #1457 S2a); fail-soft, `None` nie `0`. **Bewusst
  unverbunden** von `hail_flag` (#1475 S5a) und `hail_potential_grau_gsp` (DWD) — keine
  Kombination, keine Schwellen-/Flag-Ableitung, kein Renderer-Anschluss (Known Limitation).
  Details: `docs/specs/modules/feat_1507_s5c_hagel_mf_fr.md`.
- 2026-11-01: Issue #1777 — `POST /api/scheduler/compare-presets-daily`: Fälligkeit jetzt als 3-Stunden-Fenster ab Slot-Stunde (statt exakter Stunde), Idempotenz-Vermerk `briefing_slots_compare.json`. Keine Schemaänderung der Response. Details: `docs/specs/modules/fix_1777_compare_faelligkeit_und_idempotenz.md`.
- 2026-09-19: Issue #2151 Scheibe A — `user_id` wird in den Routen `POST /api/scheduler/trips/{trip_id}/send` und `POST /api/scheduler/compare-presets/{preset_id}/send` zur Pflicht (kein Default mehr); fehlender Parameter → HTTP 422. Details: `docs/specs/modules/fix_2151_default_fallbacks_scheibe_a.md`.
- 2026-09-15: Issue #2136/ADR-0068 — **kein neues Feld**, Korrektur einer Aussage in Section 19:
  die Spaltenköpfe des 3-Tages-Ausblicks (Trip UND Ortsvergleich, HTML + Klartext) kommen jetzt
  aus `metric_catalog.col_label` (dieselbe Quelle wie die Etappentabelle), **nicht** mehr aus dem
  deutschen Langnamen des Compare-Katalogs. Das frühere Kollisionsargument (mehrere
  Temperatur-Auswertungen ergäben identisch „Temp") ist durch die seit #1848 A1 bestehende
  Merge-/Dedup-Mechanik entkräftet; ein verbleibender Restkollisionsfall trägt
  `aggregation_label_de()` als Suffix. Löst ADR-0037 „Verworfene Alternativen" Punkt 3 ab.
- 2026-09-14: Issue #2147 Scheibe B2 (Epic #2138) — Adresswechsel eines bestätigten Kontos wirkt
  erst nach Bestätigung: neues Profil-Feld `pending_contact_address` (`omitempty`); `PUT
  /api/auth/profile` legt bei geänderter wirksamer Adresse eines bestätigten Kontos eine
  ausstehende Änderung statt eines Sofort-Resets an; `POST /api/auth/verify-email` bekommt neu
  dokumentierte Fehlercodes `400 token expired` (ersetztes adressgebundenes Token) und `409
  address_taken` (Adresse zwischenzeitlich vergeben). Details:
  `docs/specs/modules/adresswechsel_nach_bestaetigung.md`.
- 2026-09-13: Issue #2248 — Profil-DTO erhält neues Feld `passkey_prompt_dismissed` (bool,
  Muster `has_passkey`: immer vorhanden, kein `omitempty`). `GET`/`PUT /api/auth/profile` geben es
  aus, `PUT` nimmt es optional entgegen. Hält fest, dass der Nutzer das einmalige
  Passkey-Einrichtungsangebot abgelehnt hat, geräteübergreifend persistiert.
- 2026-09-11: Issue #2304 (Epic #2138, S1 von #2271/#2146) — zwei neue Endpunkte: `POST
  /api/auth/verify-email/resend` (öffentlich, enumerationsfrei, 5/h-Ratenlimit, löst erneuten
  Bestätigungsmail-Versand aus) und `POST /api/auth/verify-email/staging-token` (existiert nur
  bei `GZ_ENV=staging`, sonst 404; anmeldepflichtig; liefert ein Verifikations-Token ohne
  Mailversand, setzt `email_verified_at` nicht selbst). Details Section 19,
  `docs/specs/modules/email_verify_vorbereitung_2304.md`.
- 2026-09-09: Issue #2270 (Epic #2138) — neuer Endpoint `GET /api/auth/export` liefert dem
  angemeldeten Nutzer seinen Datenbestand als ZIP-Archiv aus (DSGVO Art. 20), lesende
  Gegenrichtung zu `DELETE /api/auth/account` (seit #2160 entfallen, ersetzt durch POST …/delete). Geheimnisse (`sessions.json`,
  `password_reset.json`, `email_verification.json`, `password_hash`, `passkey_credentials`)
  sind ausgeschlossen. Details Section 19 C) und `docs/specs/modules/user_data_export.md`.
- 2026-09-09: Issue #2263 (Epic #2257) — **kein DTO-/Feld-Wechsel**, nur die interne
  Schwellen-Schlüsselung: `_schwellen_fuer_reihe()` (`src/providers/thunder_enrichment.py`) löst
  die LPI-Leiter für `lightning_potential_lpi_jkg` jetzt über die **liefernde Quelle** auf, nicht
  mehr blind über das geografische Gebiet der Koordinate. Springt bei Ausfall einer Direktquelle
  die benannte Vertretung ein (ADR-0047), wird ihr Wert gegen die für SIE kalibrierte Leiter
  bewertet (`app.model_registry.lpi_schluessel_fuer_quelle()`: `de_direct`→`DE_ALPEN`,
  `eu_direct`→`EU_REST`, `fr_direct`→kein Schlüssel). Vorher verpuffte das Vertretungssignal für
  FR/Korsika vollständig und wurde für DE_ALPEN fälschlich eskaliert (HIGH statt MED).
  `LPI_THRESHOLDS_JKG`/`lpi_thresholds_jkg()` bleiben unverändert. Siehe ADR-0065,
  `docs/specs/modules/fix_2263_lpi_leiter_nach_liefernder_quelle.md`.
- 2026-09-09: Issue #2236 (Doku-Drift, abgespalten aus #1199) — **kein API-Change**, nur Nachzug der
  Doku auf die Code-Wahrheit. Section 15 (`GET /api/metrics`, B2-36): die Antwort ist ein nach
  Kategorien geschluesseltes Objekt ohne `metrics`-Huelle, der Anzeigename heisst `label` (nicht
  `name`), `selectable` wird nicht gesendet; fehlende Felder (`category`, `default_enabled`,
  `has_friendly_format`, `col_label`) ergaenzt, Beispiel aus echtem Aufruf. Section 11
  (`PUT .../weather-config`, C4-45): Hinweis, dass blosse ID-Strings in `metrics[]` keine
  Reihenfolge setzen (Array-Position wird beim Laden verworfen, `auto_distribute()` greift).
- 2026-09-08: Issue #2130 — Passkey-RP-ID/Origins werden nicht mehr auf dem Default `localhost`
  belassen, sondern aus `GZ_PUBLIC_HOST` abgeleitet (`internal/config/webauthn.go`, verdrahtet
  über `cmd/server/main.go`). `GET /api/health` liefert zusätzlich `webauthn_rpid` (effektiver
  Wert, `internal/router/router.go`/`internal/handler/proxy.go`), geprüft vom
  Post-Deploy-Selbsttest. Neu registrierte Passkeys fordern zudem `ResidentKey: preferred`
  (`/register/public/begin`: `required`), damit sie im Autofill-Dialog auffindbar sind. Siehe
  Section B) oben und `docs/specs/modules/passkey_rp_konfiguration.md`.
- 2026-09-07: Issue #2140 Scheibe 2 — Entitäts-Kennungen (Trip-, Orts-, Compare-Preset-ID) werden
  gegen Pfad-Traversal gesperrt (`store.ValidEntityID` in Go, `VALID_ENTITY_ID_RE` in Python,
  Parität über `tests/unit/test_entity_id_pattern_parity.py`). Betroffen: `GET`/`PUT
  /api/trips/{id}/weather-config` und `.../locations/{id}/weather-config` (neu: `400
  validation_error` auch bei `GET`, s. Section 11), `PUT`/`DELETE /api/compare/presets/{id}` (fällt
  unter den bereits dokumentierten generischen `400 validation_error`, s. Section 16), sowie
  `GET /api/preview/{trip_id}/email|sms|telegram` (neu: `422` bei ungültiger `trip_id`, s. Section
  20) und `POST /api/trips/{trip_id}/alert-preview` (fällt bewusst unter den bestehenden `404`, s.
  Section 22.5). Bewusst **keine** ASCII-Zeichen-Whitelist (Begründung und Bestandsorte mit
  Diakritika: `docs/specs/modules/fix_2140_entitaets_id_pfadsperre.md`). Fortsetzung von Scheibe 1
  (Nutzer-Kennungen, `37559f9f`).
- 2026-08-23: Issue #2050 Scheibe S4b-2 — zwei Sachverhalte, die das System bereits kennt und in
  Auslöseentscheidung/Protokoll führt, aber im Alarmtext nicht zeigte, werden jetzt dort
  kenntlich gemacht: ausgefallene Gewitterprüfung (`convective_checked=false` — der Text
  beschriftete das Ereignis bisher trotzdem als „Regen"/`R`) und Messlücken in der
  Radar-Ausdehnung (`gap_km` nicht leer, seit S4b im Protokoll). Langform (E-Mail/Telegram)
  bekommt zwei neue Suffixe (` · Gewitter ungeprüft`, ` · Ausdehnung unvollständig gemessen`),
  Kurzform (SMS/Premium-SMS/Telegram-Kurzstil) zwei neue Marker: `#` unmittelbar hinter dem
  Kürzel (`R#2.5@18:00`) und `>` unmittelbar hinter der Zonen-Liste (`km2-4,9-11>`). Der
  `>`-Marker reserviert sein Zeichenbudget **vor** der Zonenauswahl — sonst entfernt der harte
  140-Zeichen-Sicherungsschnitt genau dieses eine Zeichen wieder, byte-identisch zur fehlerhaften
  Fassung. `OnsetEvent` (`model.py`) und `RadarAlertRequest` (`notification_service.py`) bekommen
  additiv `convective_checked: bool = true` und `gap_km: tuple[float, ...] = ()` — `gap_km` ist
  **kein** Wire-Format-Feld (analog `km_measured`, #2036), steuert nur die Renderer-interne
  Auflösung; `convective_checked` erreicht den Vorschau-Endpoint zusätzlich über `OnsetPayload`
  (Section 22.5, s. oben). Beide Felder werden an allen vier Konstruktionsstellen gesetzt (Trip,
  Ortsvergleich — nur `convective_checked`, `gap_km` ist dort gegenstandslos —, Validator-
  Payload-Replay, Validator-Live-Preview). Reine Wortebenen-Änderung: keine Änderung an
  Auslöseentscheidung, Zonenbildung oder Protokoll. Spec:
  `docs/specs/modules/feat_2050_s4b2_wortebene_kennzeichnung.md`.
- 2026-08-23: Issue #2051 Scheibe S2b — die räumliche Ausdehnung eines Regenereignisses
  (km-Zonen der Reststrecke, S2a) erscheint jetzt in allen sieben Alarm-Textstellen statt
  nur in der E-Mail-Trip-Langform: `_onset_extent_suffix()` (bereits seit S2a fertig) hängt
  zusätzlich am E-Mail-Betreff, an Telegram rich und am Mehr-Orte-Zweig (dort dokumentierter
  No-op — der Ortsvergleich setzt `rain_zones` nie, kein Streckenkonzept). Neu in der
  Kurzform (SMS/Premium-SMS/Telegram-Kurzstil): ein Zonen-Kürzel `km8-12` bzw.
  `km8-12,19-21`, budget-bewusst gebildet — passt es nicht vollständig ins Zeichenbudget,
  entfällt es vollständig statt angeschnitten zu werden. `OnsetPayload` (Section 22.5,
  `POST /api/trips/{trip_id}/alert-preview`) bekommt dafür additiv die Felder
  `km_measured: bool = false` und `rain_zones: RainZonePayload[]` (neuer Feldspiegel von
  `RainZone`) — ohne sie war kein AC dieser Scheibe über den Vorschau-Endpoint messbar (S2a
  hatte die Prüffläche `validator_render_service.py` noch nicht erweitert). Reine additive
  Feld-Ergänzung, kein Formatwechsel; ohne die Felder bleibt jeder Vorschau-Text
  byte-identisch zum Stand vor dieser Spec. Spec:
  `docs/specs/modules/feat_2051_s2b_ausdehnung_kanaele.md`.
- 2026-08-22: Issue #2054 — die Alarm-Kurznachricht (SMS · Premium-SMS · Telegram-Kurzstil)
  schreibt eine Uhrzeit an einem anderen Kalendertag jetzt mit einem vorangestellten
  DE-Wochentagskürzel (`R2.5@Sa0:23`) statt des bisherigen Zahlensuffixes (`R2.5@0:23+1`) —
  dieselbe Schreibweise, die derselbe Kanal für Abweichungsalarme (`@Do15`, #2020 S2) und
  amtliche Warnungen (`Do12-22`, #1948 S5) bereits führt. Beginn und Ende werden unabhängig
  bewertet: `TH@Do18:00@Fr3:00 R2.5`. Bei Tagesversatz 0 ist die Ausgabe byte-identisch zum
  Bestand — der Versatz entscheidet, nicht die Präsenz des Kürzels. `OnsetPayload` (Section
  22.5, `POST /api/trips/{trip_id}/alert-preview`) bekommt dafür additiv die Felder
  `onset_day_offset: int = 0`, `onset_weekday: string | null` sowie `event_end_weekday: string |
  null` (Pendant zum bereits bestehenden `event_end_day_offset`, #2051 S1). Reine additive
  Feld-Ergänzung, kein Formatwechsel der Antwortstruktur; E-Mail- und Telegram-Langform bleiben
  bei der Wortform („morgen 17:00"). Spec: `docs/specs/modules/feat_2054_onset_wochentagskuerzel.md`.
- 2026-08-22: Issue #2051 Scheibe S3 — die Radar-Onset-Meldung trägt zusätzlich zu Beginn/Ende
  (S1) die **Reichweite der Quelle** und eine **Güte-Kennzeichnung** der Ortsangabe.
  `OnsetPayload` (Section 22.5, `POST /api/trips/{trip_id}/alert-preview`) bekommt additiv
  `source_reach_time: string | null`, `source_reach_day_offset: int = 0`,
  `location_sharpness_limit_time: string | null`, `location_sharpness_limit_day_offset: int = 0`.
  Beide Angaben werden aus den bereits abgerufenen Nowcast-Frames bzw. den in S1 bestimmten
  `onset_minutes`/`event_end_minutes` abgeleitet (kein zusätzlicher Quellenabruf). Sechs
  Langform-Stellen (Betreff, E-Mail Trip/Bündel, Telegram rich, Briefing-Kurzfristhinweis,
  Kommando-Antwort) hängen zusätzlich `Radar reicht bis HH:MM` an (entfällt bei
  `event_ongoing_beyond_horizon=true` — die S1-Untergrenzenform trägt die Reichweiten-Aussage
  bereits implizit) sowie `Ortsangabe ab HH:MM unscharf`, wenn Beginn oder Ende jenseits der
  60-Minuten-Güte-Grenze (`LOCATION_SHARPNESS_LIMIT_MIN`) liegen. Die Kurzform (SMS/Premium-SMS/
  Telegram-Kurzstil) trägt **nur** die Güte, als ein Zeichen `?` unmittelbar hinter dem letzten
  Zeit-Token der Zeitgruppe (`R2.5@15:00?`, `TH@18:00@20:00? R2.5`) — die Reichweite bleibt dort
  abgewählt (Zeichenbudget). Reine additive Feld-Ergänzung, kein Formatwechsel der
  Antwortstruktur; ohne die neuen Felder rendert der Vorschauweg unverändert den S1-Stand ohne
  Reichweite/Güte. Spec: `docs/specs/modules/feat_2051_s3_reichweite_und_guete.md`.
- 2026-08-22: Issue #2042 — Ankunftszeiten folgen der **gemessenen Wegstrecke** statt der
  Luftlinie: `ComputeStageArrivals` (`internal/model/naismith.go`) und
  `compute_stage_arrivals` (`src/core/naismith.py`) rechnen die Gehzeit je Abschnitt aus der
  Differenz der `distance_from_start_km` zweier aufeinanderfolgender Wegpunkte. **Kein neues
  Feld, keine Migration** — die Größe existiert seit #2036, sie wird nur nicht mehr ignoriert.
  Rückfall auf Luftlinie gilt **je Abschnitt**, nicht je Etappe: er greift, wenn einer der
  beiden Wegpunkte keine gemessene Strecke trägt oder die Differenz negativ wäre. Etappen ohne
  gemessene Strecke liefern damit byte-identische Zeiten wie zuvor. **Nutzersichtbar:** Auf
  vermessenen Etappen rücken `arrival_calculated` und die daraus abgeleiteten Zeitfenster nach
  hinten — gemessen Faktor 1,17–1,59 gegenüber der Luftlinie; die Zeiten waren vorher
  systematisch zu früh. Python/Go-Parität durch je einen Paritätstest gedeckt
  (`test_ac5_paritaet_erwartungswerte_fuer_die_go_seite`,
  `TestArrivals_2042_ParityWithPython`) — auf Staging ist sie strukturell nicht beobachtbar,
  weil kein API-Pfad Pythons Berechnung unabhängig von Go exponiert. Spec:
  `docs/specs/modules/fix_2042_gehzeit_wegstrecke.md`.
- 2026-08-22: Issue #2051 Scheibe S1 — `OnsetPayload` (Section 22.5, `POST /api/trips/{trip_id}/
  alert-preview`) bekommt additiv die Felder `event_end_time: string | null`,
  `event_end_day_offset: int = 0` und `event_ongoing_beyond_horizon: bool = false`. Ende und Dauer
  des zusammenhängenden nassen Blocks werden aus denselben, bereits abgerufenen Nowcast-Frames
  abgeleitet (kein zusätzlicher Quellenabruf) und in allen sieben Textstellen mitgenannt: Langform
  `letzter Regen gegen HH:MM`, Kurzform (SMS/Premium-SMS/Telegram-Kurzstil) `@HH:MM` direkt hinter
  dem Mengen-Token aus #2046. Reicht der nasse Block über den 180-Min-Horizont hinaus oder bricht
  die Frame-Zeitreihe ab, ist `event_ongoing_beyond_horizon=true` gesetzt und alle Textstellen
  rendern stattdessen die belegte Untergrenzen-Form `Regen mindestens bis HH:MM` bzw. ` >@HH:MM`
  (PO-Entscheid 2026-08-22, v1.1 — kehrt die ursprüngliche Weglass-Entscheidung um). Dieselbe
  Feld-Erweiterung trägt `RadarAlertRequest` (`notification_service.py`) auf dem Trip-/
  Ortsvergleich-Versandpfad. Reine additive Feld-Ergänzung, kein Formatwechsel der Antwortstruktur;
  ohne die neuen Felder rendert der Vorschauweg unverändert die alte Ausweichform ohne Ende. Spec:
  `docs/specs/modules/feat_2051_s1_dauer_und_ende.md`.
- 2026-08-22: Issue #2020 Scheibe 2 — der Abweichungsalarm für
  Niederschlags-Summen-Ereignisse schaut nach vorn statt zurück: statt „stärkste
  Stunde war um X" nennt die Ereigniszeile jetzt die ab Versandzeitpunkt noch
  fallende Restmenge und die letzte noch bevorstehende Regenstunde (E-Mail/
  Telegram: „noch ~N mm, letzter Regen gegen HH:MM"; SMS-Kompakt-Token
  `Rest{mm}@{HH}`). Kommt nichts mehr, wird das ausdrücklich benannt samt
  Fensterende, statt die Zeile stillschweigend wegzulassen. Zusätzlich tragen
  ALLE Zeitangaben im Abweichungsalarm (`AlertEvent`, `OnsetShiftEvent`) jetzt
  ihren Tagesbezug (gestern/heute/morgen im Klartext, Wochentagskürzel `@Do15`
  in der Kurzform) und weisen bereits verstrichene Zeitpunkte als vergangen aus
  (`seit`/`war`). Gerechnet wird aus einer durchgereichten Referenzzeit
  `now_utc`, nicht mehr aus der Systemuhr. Additive `AlertEvent`-Felder
  (`occurred_day_offset`, `occurred_is_past`, `occurred_weekday`,
  `remaining_mm`, `remaining_until_time`/`_day_offset`/`_weekday`,
  `window_end_time`/`_day_offset`) — kein Wire-Format-Feld, steuert nur die
  Renderer-interne Auflösung (Muster #2036). Nicht-Niederschlags-Metriken
  (Wind, Temperatur, ...) behalten die bisherige "stärkste Stunde"-Form
  unverändert. Spec: `docs/specs/modules/fix_2020_alarm_blickrichtung.md`.
- 2026-08-21: Issue #2046 — `OnsetPayload` (Section 22.5, `POST /api/trips/{trip_id}/
  alert-preview`) bekommt additiv das Feld `onset_precip_mm: float | null`. Speist die neue
  Mengenangabe im SMS-/Premium-SMS-/Telegram-Kurzstil-Onset-Token (`R2.5@18:00` bzw.
  `TH@18:00 R2.5`, akkumuliert über 60 Min ab Ereignisbeginn, nicht ab Versandzeitpunkt).
  Reine additive Feld-Ergänzung, kein Formatwechsel der Antwortstruktur; E-Mail- und
  Telegram-Langform unverändert. Spec: `docs/specs/modules/fix_2046_onset_menge.md`.
- 2026-08-21: Issue #2036 — Alarm-Kurzform zeigt als Ortsangabe jetzt eine **gemessene**
  Kilometer-Spanne (`km A-B`), wenn eine belastbare, aus GPX-Trackdaten stammende Distanz
  vorliegt — davor unverändert die Segment-Kennung aus #1744 A1. Neues optionales Waypoint-Feld
  `distance_from_start_km` (Go **und** Python, s. Abschnitt „Waypoint DTO"), neues internes Flag
  `km_measured` an allen vier Alarm-Ereignistypen (`AlertEvent`, `OnsetEvent`, `OnsetShiftEvent`,
  `CorridorEvent`) — kein Wire-Format-Feld, steuert nur die Renderer-interne Auflösung. Aus
  Luftlinie geschätzte Kilometer werden nie als Ortsangabe gezeigt; ohne gemessene Strecke bleibt
  es bei der Segment-Sprache. Neues Modul `src/services/track_resolution.py` ordnet
  Bestandstrips ohne gemessene Distanz einmalig einem passenden GPX-Track im Nutzerbestand zu
  (Read-Modify-Write mit Merge). Spec: `docs/specs/modules/fix_2036_alarm_kilometer_ortsangabe.md`.
- 2026-08-20: Issue #1948 Scheibe S5 — `OnsetPayload` und `NowcastFramesPayload` (Section 22.5,
  `POST /api/trips/{trip_id}/alert-preview`) bekommen additiv das Feld `segment_id: string | null`,
  analog zu `segment_ids` bei `OfficialAlertPayload` (Vorbedingung aus S4, AC-15) — ohne Segment-
  Kennung fielen Onset- und Nowcast-Frame-Replay im gerenderten Ortskopf bislang auf den km-Rückfall
  zurück. Reine additive Feld-Ergänzung, kein Formatwechsel der Antwort. Spec:
  `docs/specs/modules/fix_1948_s5_amtliche_sms_zielbild.md`.
- 2026-08-19: Issue #1468 — der **Beginn** von Gewitter und Starkregen ist eine eigene,
  vergleichbare Alarmgröße. `SegmentWeatherSummary` bekommt zwei additive Felder
  (`thunder_onset_utc`, `precip_heavy_onset_utc`, beide `datetime|None`, naives UTC, gefiltert auf
  das für die Tour konfigurierte Tagesfenster); Bestands-Anker ohne diese Felder laden unverändert
  weiter. Zwei neue `AlertMetric`-Werte (`thunder_onset`, `precipitation_heavy_onset`) mit
  Schwellen in **Stunden Verschiebung** und einem richtungsabhängigen Paar je Empfindlichkeitsstufe
  (2/4 · 1/3 · 1/2 — vorgezogen/verzögert, asymmetrisch nach PO-Entscheid). Sie reisen durch das
  bestehende `WeatherChange`-DTO, dort aber als **Epochensekunden** statt Messwerten (Section
  „WeatherChange"), und erscheinen im Alarm-Protokoll (#1954) als eigenes Register-Paar
  `("thunder","onset")` neben `("thunder","max")`. Die Auswertung `onset` bleibt bewusst aus
  `GET /api/metrics → aggregations[]` heraus; die Stufe ist deshalb heute nicht einzeln
  einstellbar und läuft auf „standard" (offen in #1462). **Nicht verwechseln** mit dem
  Radar-Nowcast-`onset` in Section 22.5 — anderes Konzept, andere Einheit.
  Spec: `docs/specs/modules/feat_1468_onset_verschiebung_alarm.md`.
- 2026-08-18: Issue #1948 Scheibe S2 — `POST /api/trips/{trip_id}/alert-preview` (Section 22.5,
  neu dokumentiert) bekommt zwei additive, exklusive Payload-Typen neben `changes`/`onset`:
  `official` (Zweig b, amtliche Warnung(en) als `OfficialAlertPayload[]`) und `nowcast_frames`
  (Zweig c, Replay eines S1-Nowcast-Mitschnitts, Antwort zusätzlich `onset_detected: bool`).
  `segment_times` ist bei `changes` jetzt optional — fehlt es, synthetisiert der Endpoint die
  Etappen-Zeitfenster aus dem geladenen Trip. Vier-Wege-Exklusivität (`HTTP 422` bei ≠1 gesetztem
  Payload-Typ) ersetzt das alte binäre `onset` XOR `changes`-Gate. Der S1-Nowcast-Mitschnitt
  (`src/services/alert_input_capture.py`) trägt seither zusätzlich `is_convective` je Frame.
  Spec: `docs/specs/modules/alarm_testeinspeisung.md`.
- 2026-08-16: Issue #1678 — `EU_REST` (ICON-EU, `lpi_con_max`) bekommt eine eigene, belegte
  LPI-Schwellenleiter **(7,14 / 23,81 / 86,16 J/kg)** und löst damit den Interim-Wert 5/20/50
  ab, den #1679 dort bewusst stehen ließ. Quelle aller drei Sprossen: Schröder/Göcke/Köhler
  (2022), Reports on ICON Issue 010 — die DWD-Arbeit, mit der `LPI_CON_MAX` für ICON-EU
  eingeführt wurde. Grund: `lpi_con_max` ist eine andere Diagnostik als ICON-D2s `lpi`
  (Konvektionsparametrisierung statt aufgelöster Strömung). `DE_ALPEN` bleibt bei 1/30/50,
  `FR` weiterhin ohne LPI-Signal. Kein DTO-/Feld-Wechsel, nur die interne Schwellenquelle
  (`app.model_registry.LPI_THRESHOLDS_JKG`). Nutzersichtbar: Orte in Nord-, Ost- und
  Südeuropa werden seltener hochgestuft. Siehe
  `docs/specs/modules/feat_1678_lpi_eu_schwellenleiter.md`.
- 2026-08-11: Issue #1745 Scheibe A — Premium-SMS als vierter Kanal in der Alarm-Kanal-Auswahl
  (Alarme-Reiter, Trip UND Ortsvergleich). **Keine DTO-/Feld-Änderung** — `alert_channels.premium_sms`
  und `alert_channel_thresholds.premium_sms` (s. Abschnitte unten) existieren bereits seit #1701 S2b;
  diese Scheibe macht sie erstmals über die Oberfläche bedienbar (vierte Kanalzeile „Premium-SMS
  (Garmin inReach)" direkt unter SMS, gesperrt mit Hinweis unter Tarif `standard`, eigene
  Dringlichkeits-Schwelle). Reines Frontend (`frontend/src/lib/components/shared/AlarmeTab.svelte`
  u.a.), kein Go-/Python-Code geändert. Klarstellung, da leicht zu verwechseln: das gilt nur für den
  **Alarm**-Pfad — der **Versand**-Pfad (`send_premium_sms`, Trip-Briefing) bleibt seit #1676 S2a
  bewusst auf Trips beschränkt, kein Ortsvergleich-Versand; die Alarm-Kanal-Auswahl war schon seit
  #1701 ausdrücklich auch für den Vergleich vorgesehen (#1701 AC-4) und ist das jetzt auch in der
  Oberfläche. Regen-/Radar-Alarme lesen weiterhin nur das Briefing-Flag, unverändert durch diese
  Scheibe (Scheibe B, #1752, offen). Spec: `docs/specs/modules/fix_1745_a_alarm_kanal_premium_sms_ui.md`.
- 2026-08-11: Issue #1717 Scheibe S3 — Premium-SMS in der Oberfläche. `GET /api/auth/profile`
  liefert vier neue, **rein lesende** Felder: `premium_sms_reply_to`/`premium_sms_reply_at`
  (Rohwerte, `omitempty`), `premium_sms_reply_state` (`none`/`stale`/`fresh`, immer vorhanden,
  serverseitig aus `model.PremiumSmsReplyTTL` abgeleitet) und `premium_sms_allowed` (immer
  vorhanden, eigenes Tarif-Gate `model.PremiumSmsAllowed` — nur `premium`, NICHT von
  `sms_allowed` abgeleitet). `PUT /api/auth/profile` nimmt keins davon an (AC-7) — die gelernte
  Rückadresse bleibt allein durch den internen Lernpfad (#1676 S1) schreibbar. `Trip` bekommt
  das vierte abgeleitete Flach-Feld `send_premium_sms` (nicht autoritativ, aus
  `report_config.send_premium_sms` bei jedem Load neu abgeleitet und zuvor auf `nil` zurückgesetzt).
  Die Verfallsfrist existiert damit zwangsläufig zweimal (Python-Sendepfad + Go-Ableitung) und wird
  von `tests/test_premium_sms_ttl_drift.py` gegeneinander bewacht.
- 2026-08-11: Issue #1701 Scheibe S2b — Premium-SMS wird vierter Kanal im
  Alarm- UND Ortsvergleich-Pfad (Vorgänger: S2a #1676, ausschließlich
  Trip-Briefing). `AlertChannelsConfig` bekommt `PremiumSms *bool` — dabei
  entfällt die frühere „All-or-nothing"-Prämisse: alle vier Felder (Email/
  Telegram/Sms/PremiumSms) sind jetzt `*bool` mit **Feld-Level-Merge**
  (Vorbild `AlertChannelThresholdsConfig`), ein PUT ohne ein Feld lässt
  dessen Bestandswert unangetastet statt ihn auf `false` zurückzusetzen.
  `AlertChannelThresholdsConfig` bekommt `PremiumSms *string` als viertes
  Geschwisterfeld (ADR-0046-Pflicht). `ComparePreset.SendPremiumSms *bool`
  neu (eigenes Feld, kein `alert_channels`-Sub-Objekt im Ortsvergleich).
  Tier-Gate `premium_sms_allowed()` (NICHT `sms_allowed()`) an allen drei
  Alarmpfaden (Änderung/Radar/amtlich) und beiden Kontexten (Trip/Compare).
  Siehe `docs/specs/modules/feat_1701_alarm_premium_sms.md`.
- 2026-08-10: Issue #1676 Scheibe S2a (ADR-0049) — `TripReportConfig.send_premium_sms`
  (bool, default `false`) macht Premium-SMS (Garmin inReach) zum vierten, eigenständigen
  Versandkanal `premium_sms` — **ausschließlich fürs Trip-Briefing** (Stand S2a; seit #2275 zusätzlich Ortsvergleich-Briefing über `ComparePreset.send_premium_sms`, Alarm-Kanal seit #1701). Fester Absender
  `4916092172595` (unabhängig von `sms_from`), Empfänger ausschließlich die in Scheibe S1
  gelernte Rückadresse aus `user.json` (nie `sms_to`), Verfall nach 30 Tagen, fail-closed mit
  auswertbarem Grund. Lebt bislang nur im freien `report_config`-Schlüssel, kein eigenes
  Go-Struct-Feld analog `send_sms`/`send_telegram` (folgt erst mit S3). **Ausdrücklich nicht
  betroffen:** `AlertChannelsConfig`/`AlertChannelThresholdsConfig` — Premium-SMS ist bis
  #1701 kein Alarm-Kanal.
- 2026-08-10: Issue #1679 (LPI-Teil) — `lightning_potential_lpi_jkg`-Schwellentabelle in der
  Gewitterstufen-Fusion ist jetzt **gebietsabhängig** statt einer globalen 5/20/50-Leiter:
  DE_ALPEN (ICON-D2) bekommt die belegte 1/30/50 J/kg (Bína et al.), EU_REST (ICON-EU) bleibt
  als Interim unverändert bei 5/20/50, bis #1678 eine eigene Eichung liefert. Kein DTO-/Feld-
  Wechsel, nur die interne Schwellenquelle (`app.model_registry.LPI_THRESHOLDS_JKG`/
  `lpi_thresholds_jkg()`). Siehe `docs/specs/modules/feat_1679_lpi_schwellen_region_tabelle.md`.
- 2026-08-09: Issue #1517 — `POST /api/auth/register` prüft die Existenz des Usernamens
  (`s.UserExists`) jetzt VOR der #1226-E-Mail-Pflichtprüfung; Reihenfolge der reinen
  Format-Validierungen (Username-Länge/-Regex, Passwort-Länge) bleibt unverändert davor.
  Bug: ein Register-Aufruf ohne `email`-Feld gegen einen bereits existierenden Username
  lieferte fälschlich 400 `validation failed` statt 409 `user already exists` — brach u.a.
  `scripts/setup-validator-user.sh`, das nie ein `email`-Feld sendet. Kein neues Feld, keine
  DTO-Änderung, nur Prüfreihenfolge in `internal/handler/auth.go`. Siehe
  `docs/specs/modules/fix_1517_validator_register_order.md`.
- 2026-08-07: Issue #1552 — `GET /api/metrics` liefert je Größe zusätzlich
  `trip_default_enabled` (bool), gesetzt aus dem neuen Registerfeld
  `trip_default_rank` (`src/app/metric_catalog.py`). Es markiert die
  Vorbelegung eines **neu angelegten Trips** und ist bewusst unabhängig von
  `default_enabled` (das weiterhin `build_default_display_config()` und damit
  die Orte-/Abonnement-Konfiguration versorgt und dafür unverändert bleibt).
  Anlass: Anlege-Dialog zeigte bislang `default_enabled` (10 Größen) als
  Vorbelegung, während ein nie eingestellter Trip tatsächlich einen anderen
  Siebener-Satz (`DEFAULT_TRIP_METRIC_IDS`) verschickte — Überschneidung nur
  5. Seit #1552 gilt einheitlich der Sieben-Satz mit expliziter Rangfolge
  (`temperature`(1) … `visibility`(7)); `DEFAULT_TRIP_METRIC_IDS`
  (`src/output/renderers/trip_metric_ids.py`) wird jetzt aus dem Register
  abgeleitet statt hart gelistet. Frontend-Typ `MetricEntry.trip_default_enabled`
  (`frontend/src/lib/types.ts`) ist bewusst optional, um bestehende
  Test-/Mock-Kataloge nicht nachrüsten zu müssen — die echte Serverantwort
  liefert das Feld unbedingt. Section 15 aktualisiert. Siehe
  `docs/specs/modules/fix_1552_neuanlage_metrikauswahl.md`.
- 2026-08-03: Issue #1460 Teil 1 (Epic #1458 Scheibe 2, ADR-0043 löst ADR-0040 ab) —
  `corridors[].notify` fällt als Alarm-Auslöser weg; die Empfindlichkeitsstufe
  (`metric_alert_levels`) ist wieder der einzige Regler. Bei Gefahrenstufen-Größen
  (aktuell Gewitter/`thunder_level_max`) wirkt sie über das erreichte Niveau statt die
  Sprunggröße, symmetrisch für Verschärfung und Entwarnung. `AlertStateService.reset()`
  löscht beim Briefing-Versand nur noch den Änderungs-Schlüsselraum, der amtliche Raum
  (Präfix `official_alert:`) bleibt erhalten. Amtliche Warnungen bekommen für Trip und
  Ortsvergleich ein eigenes Zeitfenster je Ort/Etappe statt jede irgendwann gültige
  Warnung an jeder Koordinate der Restroute zu melden. Reiner Python-Kern-Umbau, kein
  DTO-Feld entfernt/hinzugefügt. Section 24 aktualisiert. Siehe
  `docs/specs/modules/rework_1460_t1_relevanzfilter.md`.
- 2026-08-01: Issue #1406 Scheibe B (E2 von #1435, Epic #1372) — der
  Ortsvergleich-Stundenverlauf schöpft aus dem zentralen Wetterkatalog statt aus
  einem eigenen Zehner-Vokabular. Die Zuordnung Stundenverlaufs-Kennung →
  Wettergröße wurde bis dahin an VIER Stellen gepflegt und ist jetzt EINE:
  `src/output/renderers/compare_hourly_metric_ids.py`. Wire-Format von
  `display_config.hourly_metrics` unverändert `string[]`; geschrieben werden ab
  jetzt Katalog-IDs, die zehn historischen Kurzformen bleiben dauerhaft lesbar
  (keine Migration). Neue, rein additive Felder in der Antwort von
  `GET /api/compare/metrics`: `hourlySelectable`, `hourlyNotSelectableReason`,
  `hourlyDefault`, `hourlyMergeOnly`, `hourly_legacy_keys` — damit die
  Bedienfläche weder eine eigene Alias-Tabelle noch eigenes Wissen über
  Ausnahmen braucht. `POST /api/_validator/compare-email-preview` nimmt neu ein
  optionales `hourly_metrics` entgegen (vorher zeigte die Vorschau immer die
  volle Spaltenmenge). Details:
  `docs/specs/modules/feat_1406b_stundenverlauf_katalog.md`.
- 2026-08-01: Issue #1447 Scheibe S1 — `POST /api/scheduler/alert-checks`
  (Section 14.6, neu dokumentiert) bekommt eine harte Zeitobergrenze
  (`ALERT_RUN_DEADLINE_SECONDS = 90.0`, deutlich unter den 120s des
  Go-Client-Timeouts) und meldet einen Deadline-Abbruch jetzt als
  `status: "partial"` mit `checked`/`skipped`/`reason` statt unverändert
  `status: "ok"`. `TripAlertService.check_all_trips()` liefert dafür ein
  `AlertCheckRunResult` statt eines blossen `int`. Zusätzlich konfiguriert
  `api/main.py::configure_logging()` erstmals den Python-Core-Root-Logger
  (Stufe über `GZ_LOG_LEVEL`) — vorher wurden alle `logger.info`/`.warning`-
  Zeilen aus `src/` verworfen. `httpx`/`httpcore` fest auf `WARNING`
  gehalten (Adversary-Befund F001 — sonst Telegram-Bot-Token im Log, s.
  Section 14.6). ADR-0038. Der Go-Scheduler wertet die neuen
  Felder noch nicht aus (Scheibe S2, separate Spec).
- 2026-07-31: Issue #1435 Etappe E1a-1 — Alarmfähigkeit wird eine
  Eigenschaft des zentralen Wetter-Namensregisters. `MetricDefinition`
  bekommt zwei neue Felder, `alert_metrics` (Auswertung → absolute
  Alarm-Identität) und `change_alert_metric` (Änderungsraten-Alarm der
  Größe, orthogonal zu `alert_metrics`), plus den Resolver
  `alert_metric_for(metric_id, aggregation)`. `GET /api/metrics` liefert
  je Auswertung `alert_metric` und je Größe `change_alert_metric` (beide
  `null` möglich, s. Section 15). `GET /api/compare/metrics` liefert an
  allen 26 Einträgen zusätzlich `alertMetric`; `alarmCapable` ist ab
  jetzt dessen Boolean-Sicht statt einer zweiten, handgepflegten Liste
  (s. Section 15.1). Verhaltensneutral: die register-abgeleitete
  `alarmCapable`-Menge bleibt exakt dieselben 10 Compare-Keys wie zuvor;
  `compare_alert.py::_SUMMARY_KEY_TO_CATALOG_ID` bleibt das tatsächlich
  alarmauslösende Modul, unverändert. Luftfeuchtigkeit bleibt bewusst
  unregistriert (Epic #1374 Invariante 1, „kein Element ohne Wirkung") —
  die Auswertungskette (`weather_change_detection.py`) kennt
  `AlertMetric.HUMIDITY` nicht. Siehe
  `docs/specs/modules/feat_1435_e1a_alarmfaehigkeit_register.md`.
- 2026-07-28: Issue #1357 (Epic #1372 Scheibe S4a) — `MetricConfig.aggregations`
  dokumentiert. Renderer liest das Feld erstmals: bestimmt, welche
  Tagesauswertung (Spanne/Tiefst-/Höchst-/Mittelwert) in der
  Kachelzeile der Trip-Briefing-Mail erscheint — **Einzelwahl über vier
  sich ausschließende Möglichkeiten**, keine Mengen-Wahl (PO 2026-07-28:
  „Es gibt kein zusätzlich: entweder oder"). Betrifft heute Temperatur und
  gefühlte Temperatur (einzige Größen mit mehr als einer berechenbaren
  Auswertung). Siehe `docs/specs/modules/trip_aggregation_selection.md`.
  **Korrektur 2026-08-15 (Issue #1728 Scheibe 1):** Dieser Wirkmechanismus
  ist seither entfallen — die Kachelzeile zeigt für Temperatur/Gefühlte
  Temperatur jetzt unbedingt die Spanne. Details in der `MetricConfig`-
  Feldreferenz oben (`aggregations`-Zeile).
- 2026-07-26: Issues #1366 + #1361 Befund 3 (S3 Scheibe B von Epic #1372) —
  `resolve_enabled_metrics()`/`resolve_hourly_metrics()` unterscheiden jetzt
  „Feld fehlt" (Legacy-Fallback: alle Größen/Spalten) von „Feld vorhanden und
  leer bzw. vollständig unauflösbar" (keine Größen/Spalten) — vorher fielen
  beide Fälle auf „alle" zurück, das genaue Gegenteil einer bewussten
  Leerauswahl. Für den Stundenverlauf bildet `resolve_compare_render_options()`
  eine leere/unauflösbare Auswahl zusätzlich auf `hourly_enabled=False` ab,
  damit der Block ganz entfällt statt einer Tabelle nur mit Uhrzeit-Spalte.
  Unauflösbare Stundenverlauf-Kennungen werden jetzt geloggt statt still
  verworfen. Section 16 (`active_metrics`/`hourly_metrics`) aktualisiert.
  Siehe `docs/specs/modules/compare_empty_metric_selection.md`.
- 2026-07-26: Issue #1373 S2 Scheibe B (`1f413a54`) — Speicherformat von
  `display_config.active_metrics` (Compare-Preset, `kind=vergleich`)
  umgestellt: geschrieben wird ab dieser Lieferung ausschließlich
  `[{"metric_id": ..., "aggregation": ...}, ...]` statt der bisherigen
  Anzeige-Schlüsselliste (`["temp_max_c", ...]`). Das Altformat bleibt
  dauerhaft lesbar (nicht nur übergangsweise, s. Section 16), eine gemischte
  Liste aus Alt- und Neuformat ist gültige Eingabe und wird pro Element
  aufgelöst. Reihenfolge (#1335/#1359) und die #1191-Unterscheidung
  `[]` vs. fehlendes Feld bleiben unverändert. Migration:
  `scripts/migrate_1373_compare_active_metrics_format.py` (s.
  `docs/reference/operations_playbook.md`). Details, Restrisiken (R1
  Mischlisten durch alte Browser-Sitzungen, R2 Rollback-Absturz):
  `docs/specs/modules/feat_1373_s2b_metrik_speicherformat.md`.
- 2026-07-26: Issues #1391/#1392 — `SegmentWeatherSummary` bekommt drei
  additive Felder `cloud_low_avg_pct`/`cloud_mid_avg_pct`/`cloud_high_avg_pct`
  (Optional, Default `None`; Tages-Mittel mit `round()` wie `cloud_avg_pct`).
  Der Ortsvergleich rechnete diese Werte zuvor an zwei Stellen selbst mit
  `int()`-Abschneiden — jetzt eine kanonische Rechnung, von Trip- und
  Compare-Pfad genutzt; `LocationResult` und der Vergleichs-Renderer bleiben
  unverändert (Datenmodell-Konvergenz ist #1230). Zusätzlich trägt
  `snowfall_limit` im zentralen Katalog jetzt `summary_fields={"min":
  "snowfall_limit_m"}`, und `compute_extended_metrics()` befüllt das bereits
  existierende Feld auch im Trip-Pfad — vorher konnte der
  Abweichungs-Alarm der Schneefallgrenze strukturell nie feuern. Keine
  Persistenz-Migration nötig (additiv, Bestands-Schnappschüsse laden mit
  `None`). Damit ist `AGGREGATION_CHECK_EXEMPTIONS` (s. #1373 Scheibe A)
  leer. See `docs/context/fix-1391-1392-tageswerte.md`.
- 2026-07-26: Issue #1373 S2 Scheibe A — `GET /api/compare/metrics` trägt
  pro Eintrag zusätzlich `metric_id` und `aggregation`, gebunden an die
  Größen des zentralen Wetterkatalogs (`src/app/metric_catalog.py`). Der
  Compare-Katalog bleibt eine kuratierte Tabelle — die neuen Felder
  belegen die Beziehung, erzeugen den Katalog aber nicht. `key` bleibt
  unverändert für Rückwärtskompatibilität. Weiterhin genau 26 Einträge.
  Siehe Section 15.1.
- 2026-07-26: Issues #1383/#1385/#1386 — Alarm-Zeitstempel liefen in
  mehreren Renderpfaden in UTC statt Ortszeit (Radaralarm-Ortsvergleich,
  gebündelte Mehr-Orte-Alarme, Abweichungs-Alarm-Ereigniszeit). Ursache
  durchgängig: zu frühe String-Bildung, bevor die ortskennende Schicht die
  Zeitzone auflösen konnte. `WeatherChange.occurred_at` (oben ergänzt,
  vorher in dieser Tabelle fehlend seit #914) ist Teil des Fixes für #1386.
  Dabei die `WeatherChange`-Tabelle auf Vollständigkeit gegen den
  Dataclass-Ist-Stand geprüft: `segment_id` fehlte ebenfalls (seit #131) —
  jetzt ergänzt. Tabelle deckt damit alle neun Felder von `WeatherChange`
  (`src/app/models.py`) ab.
- 2026-07-24: Issue #1351 (Teil 1 + Teil 2) — Zwei unabhängige Compare-
  Änderungen. **Teil 1:** Neuer Katalog-Eintrag `wind_chill_max_c`
  („Gefühlte Temp. max") im Compare-Metrik-Katalog
  (`src/output/renderers/compare_metric_catalog.py`) — `GET
  /api/compare/metrics` liefert damit **26** statt 25 Einträge (Section
  15.1 aktualisiert). Ortsvergleich wählbar und in der Vergleichs-Mail
  (HTML + Plain/SMS) darstellbar; im Trip-Briefing weiterhin NICHT
  verfügbar (ausgegliedert nach #1357 — dem Trip fehlt ein
  Auswahl-Pfad für Aggregationen). **Teil 2:** `channel_layouts` wird im
  Compare-Pfad nicht mehr mitgeführt — `buildComparePresetSavePayload`
  (`compareEditorSave.ts`) entfernt den Key beim Speichern jetzt aktiv aus
  `display_config`, statt ihn wie bisher über den `...original`-Spread
  round-zu-trippen. Einmalige Migration
  `scripts/migrate_1351_drop_compare_channel_layouts.py` (idempotent,
  Backup vor Schreiben, nur `kind=vergleich`) räumt Bestandsdaten (Skript seit #3039 entfernt, siehe ADR-0119; nicht mehr ausführen). **Der
  Trip-Pfad ist unverändert** — dort bleibt `channel_layouts` eine echte,
  gelesene Funktion. Macht die „round-trippt unverändert weiter"-Aussage
  zu `channel_layouts` im #1299/#1291/#1287-Eintrag vom 2026-07-18 (unten)
  für den Compare-Pfad obsolet — die dortige `top_n`-Aussage bleibt
  unverändert gültig. Siehe `docs/specs/modules/rework_1351_compare_catalog.md`.
  **Überholt seit 2026-11-15 (#3039, ADR-0119):** `channel_layouts` ist am
  Vergleich wieder ein gelesenes Feld (§16); das Speichern erhält es, die
  Migration ist gelöscht.
- 2026-07-24: Issue #1350 Teil 3 (SSoT-Abschluss) — `GET /api/compare/metrics`
  trägt pro Eintrag zusätzlich `alarmCapable: bool` (D1 Hybrid). Der
  Schwellen-Editor des Ortsvergleichs (`corridorEditorState.ts`) bezieht seine
  Metrik-Definitionen jetzt aus diesem Endpoint statt aus dem gelöschten
  `compareMetricDefs.ts`. Siehe Section 15.1.
- 2026-07-23: Issue #1350 Teil 1 (Strangler-Migration) — neuer read-only
  Endpoint `GET /api/compare/metrics` liefert den 25-Einträge-Ortsvergleich-
  Metrik-Katalog aus einer einzigen Backend-Quelle
  (`src/output/renderers/compare_metric_catalog.py`), Go-Proxy analog
  `/api/metrics`. Rein additiv — Teil 1 stellt den Endpoint nur bereit, das
  Frontend konsumiert ihn noch nicht (`compareMetricDefs.ts` bleibt Quelle
  bis Teil 2). Siehe Section 15.1.
- 2026-07-23: Issue #1346 — Stiller Briefing-Totalausfall wird laut. Der
  BetterStack-Heartbeat (`HeartbeatComparePresets`) ist von `comparePresetsDaily()`
  nach `briefingDispatch()` verlagert und deckt nun den gesamten stündlichen
  Briefing-Versand ab: Ping nur wenn `trip_reports_hourly` **und**
  `compare_presets_daily` erfolgreich sind (vorher hing er allein am Ortsvergleich
  und verdeckte einen Trip-Totalausfall). Zusätzlich edge-getriggerter MQ-Alarm an
  `infra` bei `trip_reports_hourly` ok→error (high) + Recovery error→ok (normal),
  analog `dataWriteSelftest`. Kein neuer BetterStack-Heartbeat (Kontingent).
  Reine Go-Änderung (`internal/scheduler/scheduler.go`).
- 2026-07-18: Issue #1290 (E1 von Epic #1301, ergänzend #1288/E2) —
  `POST /api/scheduler/compare-presets-daily` liefert jetzt `failed` als neues
  Response-Feld, identisches Schema zu `/api/scheduler/trip-reports` (Issue
  #766): `status` wird `"partial"` sobald `failed > 0`, `count` zählt weiterhin
  nur erfolgreich versendete fällige Presets. `run_compare_presets_daily`/
  `CompareDispatchStrategy.result()` liefern dafür `tuple[int, int]`
  (sent, failed) statt der bisherigen internen `error_count`-Zählung ohne
  Response-Sichtbarkeit. HTTP-Statuscode bleibt immer 200.
- 2026-07-18: Issue #1299/#1291/#1287 (Scheibe C2 von Epic #1301) —
  `display_config.hourly_metrics`/`hourly_enabled` sind jetzt im Hub-
  Layout-Tab (`CompareTabs.svelte`, `activeTab==="layout"`) bedienbar,
  vorher nur über den seit Scheibe S3 weggeleiteten Legacy-`CompareEditor`
  erreichbar. Neue reine Persist-Bridge-Funktionen
  `hydrateLayoutFieldsFromPreset`/`flushPendingLayoutSave`/
  `rollbackLayoutSnapshot` in `compareHubWizardBridge.ts`, Muster wie die
  C1-Wetter-Metriken-Bridge (Issue #1311; die Bridge existiert seit #2276 S6f
  nicht mehr, die Layout-Funktionen liegen seit #2276 S4 in
  `shared/weather-metrics-tab/weatherMetricsCompareSave.ts`). `top_n` und die
  „Spalte/Detail"-Zuordnung (`channel_layouts`) sind aus der Bedienung
  entfernt (Attrappen, #1287/#1291), round-trippen aber unverändert weiter
  (kein Feldverlust, Read-Modify-Write). Kein neues Wire-Format-Feld —
  beide Felder existierten bereits (#1106/#1107), nur der Schreib-Zugang
  ändert sich. Siehe `docs/specs/modules/compare_hub_hourly_metrics.md`.
  **Überholt seit 2026-07-24 (#1351, s.o.) für `channel_layouts`:** das
  Feld round-trippt im Compare-Pfad nicht mehr, sondern wird beim Speichern
  aktiv entfernt. Die `top_n`-Aussage hier bleibt unverändert gültig.
  **Überholt seit 2026-11-15 (#3039, ADR-0119) für `channel_layouts`:** das Feld
  wird am Vergleich wieder gelesen und beim Speichern erhalten; die Migration
  ist entfernt.
- 2026-07-16: Issue #1278 + #1285 (eine Arbeit, gemeinsame Datenbasis) —
  Vergleichs-Mail bekommt je Ort einen Kurz-Zusammenfassungssatz (geteilter
  Trip-Baustein, kein Compare-eigener Formatierungscode) und fünf bisher
  still verworfene Tages-Aggregate werden repariert. **`LocationResult`**
  (`src/app/user.py:117`, rein transientes Objekt, keine Persistenz) bekommt
  fünf neue, **additive optionale Felder mit Default `None`**:
  `precip_sum_mm: float|None`, `thunder_level_max: ThunderLevel|None`,
  `visibility_min_m: int|None`, `uv_index_max: float|None`,
  `pop_max_pct: int|None`. Bestehende Konstruktoren ohne diese Keyword-
  Argumente (`dict_to_comparison_result()`, `validator_render_service.py`)
  funktionieren unverändert; der Renderer leitet den Wert dann live aus
  `hourly_data` ab. `compare_metric_ids.py::FRONTEND_TO_RENDERER_METRIC_ID`
  bekommt fünf neue Einträge (`precip_sum_mm`, `thunder_level_max`,
  `visibility_min_m`, `uv_index_max`, `pop_max_pct`) — vorher wurden diese
  Metriken bei der Matrix-Auswahl still verworfen. Neues additives Frontend:
  eine Katalog-Zeile `pop_max_pct` (Regenwahrscheinlichkeit) in
  `frontend/src/lib/components/compare/compareMetricDefs.ts::ALL_METRICS`
  (kein neues UI-Element, nur ein Datensatz mehr in einer bestehenden Liste).
  Nebenbefund mitgefixt: der Kopf der STUNDEN-Sektion in der Vergleichs-Mail
  (`compare_html.py`) zeigte fest verdrahtet "09–16 Uhr" — ein toter Rest des
  mit #1268 abgeschafften Zeitfensters, jetzt entfernt. Kein Wire-Format-
  Impact auf Go/TS (`ComparisonResult`/`LocationResult`-DTOs sind reine
  Python-interne Render-Objekte, nicht Teil der Go-/REST-Schicht). Siehe
  `docs/specs/modules/compare_location_summary.md` und
  `docs/specs/modules/compact_summary.md`.
- 2026-07-16: Issue #1270 — Echte Kanal-Vorschau + tatsächlicher Telegram/SMS-Versand
  für den Orts-Vergleich. Neuer Endpoint `POST /api/preview/compare/{preset_id}`
  (`api/routers/preview.py`, Go-Proxy `internal/handler/preview_proxy.go::ComparePreviewProxyHandler`,
  `router.go:167`) liefert `{subject, email_html, telegram, sms, sms_char_count}` aus
  **einem** `ComparisonEngine.run()` — ADR-0011-Muster, bewusst EINE Route statt der
  Drei-Routen-Form der älteren Trip-Preview-Endpoints (die vor ADR-0011 entstanden).
  Neuer `src/services/compare_preview_service.py::ComparePreviewService` lädt Preset +
  echte Orte des Nutzers (ersetzt den Stub-Ort aus dem Validator-Endpoint #464 als
  Datenquelle der UI-Vorschau; der Stub selbst bleibt unverändert). Neue Renderer
  `render_compare_telegram`/`render_compare_sms` (`src/output/renderers/comparison.py`,
  kein Score/Rang, Budget über `CHANNEL_LIMITS`). Verhaltensänderung: Compare-Briefings
  waren bis dahin Ende-zu-Ende E-Mail-only (`send_telegram`/`send_sms` wurden
  gespeichert, aber beim Versand nie gelesen) — jetzt sendet
  `NotificationService.send_compare_report(...)` tatsächlich über Telegram/SMS, mit
  Kanal-Gate (Opt-in UND `can_send_*()` UND `sms_allowed()`) und Fail-soft je Kanal;
  `send_one_compare_preset` ist darauf umgehängt. Der Alarm-Pfad
  (`compare_alert.py`/`compare_radar_alert.py`) bleibt unverändert E-Mail-only.
  Bugfix nebenbei: `presetChannels()` (`subscriptionHelpers.ts`) liest jetzt
  `send_telegram`/`send_sms` statt `display_config.channel_layouts`-Keys. Siehe
  Section 20 und `docs/specs/modules/compare_channel_preview_dispatch.md`.
- 2026-07-13: Issue #1250 (Scheibe 1) — die 5 rohen `json.loads`-Lese-Call-Sites für
  `compare_presets.json` (3 Compare-Alert-Services, Scheduler-Dispatch Daily und
  Einzelversand) laufen jetzt über den zentralen Loader `load_compare_presets()` /
  `compare_preset_from_dict()` / `compare_preset_to_dict()` (`src/app/loader.py`, neue
  `ComparePreset`-Dataclass in `src/app/models.py`). Reiner Lese-Kontrakt ohne
  Normalisierung; Rückgabe (Dict-Liste) bleibt für bestehende Konsumenten unverändert.
  Der Schreibpfad (`save_compare_preset_status`) bleibt unverändert Dict-basiert. Kein
  API-/Schema-/Verhaltens-Change. Siehe Abschnitte 17 und 18.
- 2026-07-13: Issue #1244 — Null-Listenfelder brechen den Trip-Loader: `Trip.Stages`,
  `Stage.Waypoints`, `Trip.AlertRules`, `Trip.Corridors` sowie `ComparePreset.Corridors`/
  `LocationIDs`/`Empfaenger` sind jetzt **immer** `[]`, nie `null` — durchgesetzt in beide
  Richtungen (Schreiben UND Lesen, inkl. HTTP-Response) via `normalizeTrip()`
  (`internal/store/trip.go`) und `NormalizeComparePreset()` (`internal/store/compare_preset.go`).
  `SaveTrip` nimmt seit diesem Fix einen Pointer statt eines Value-Receivers, damit der Aufrufer
  die normalisierten Werte sieht. Python-Loader (`src/app/loader.py`) heilt `null` zusätzlich
  fail-soft beim Lesen (`data.get("x") or []`); `load_all_trips()` loggt einen nicht ladbaren
  Trip jetzt als `ERROR` statt `warning`. Bestandsdaten-Migration:
  `scripts/migrate_1244_null_lists.py` (Dry-Run-Default, `--execute`, tar.gz-Backup, idempotent).
  Erweitert die bisherige AlertRules-only-Coercion aus Issue #205. Siehe
  `docs/specs/_archive/modules/fix_1244_null_list_fields.md`.
- 2026-07-12: Issue #1231 (Slice 1 von Epic #29 „Briefing-Abo-Chassis") — neues additives
  Datenmodell `Corridor{metric, range:[min|null,max|null], notify, mark, prio?}` an
  `Trip.Corridors` (Go) und `ComparePreset.Corridors` (Go), Python-Pendant in
  `src/app/models.py`. Vereinheitlicht künftig Trip-Alert-Schwellwerte und Compare-Idealbereiche
  hinter einem gemeinsamen Editor (Slices 3–7, folgen), ohne den bestehenden Δ-Wächter
  (`AlertRule`/`metric_alert_levels`) zu verändern — rein additiv. Single-Source-Matchlogik
  `corridorInside()` in Python (`src/services/corridor_match.py`) und TS
  (TS-Seite `shared/corridor-editor/corridorMatch.ts` nicht mehr vorhanden, Verzeichnis seit #2794 S3a Teil-PR 4a entfernt). Loader normalisiert malformed
  `range` defensiv (nie trip-unladbar). Siehe Section 24 und
  `docs/specs/_archive/modules/issue_1231_korridor_editor.md`.
- 2026-07-11: Issue #1226 — `POST /api/auth/register` bekommt neues Pflichtfeld `email`
  (minimale `strings.Contains(email, "@")`-Prüfung, kein Uniqueness-Check); neue
  Fehlerantworten `validation failed` (fehlend) und `invalid_email` (kein `@`). Bei
  gültiger Adresse wird nach Kontoanlage der bestehende Verifikations-Dispatch
  `dispatchVerificationMail` (aus #1219) ausgelöst — analog dazu jetzt auch bei
  Google-OAuth-Erstanmeldung (`createOAuthUser`) und Passkey-Public-Registrierung
  (`PasskeyRegisterPublicFinishHandler`), nicht mehr nur bei Profil-E-Mail-Änderungen.
  Kein Dispatch bei OAuth-Login eines bestehenden Nutzers. Siehe
  `docs/specs/_archive/modules/fix_1226_register_verify.md`.
- 2026-07-10: Issue #1212 (Slice R1) — neuer interner Endpoint `GET
  /api/_internal/trips/{trip_id}/stages-weather` (`api/routers/internal.py`,
  `src/services/stage_weather.py::compute_stage_weather()`): liefert pro Etappe
  Wetter-Zusammenfassung + Risiko-Ampel (green/yellow/red) über die Python-`RiskEngine`,
  künftige SSoT der Cockpit-Risiko-Kacheln (ADR-0015). Ersetzt die Go-Risk-Logik erst in
  Slice R2 (dann Proxy); R1 ist rein additiv, kein Go/Frontend-Impact. Siehe Section 23 und
  `docs/specs/modules/stage_weather_python_endpoint.md`.
- 2026-07-08: Issue #1110 — Ortsvergleich-Mail v2: Die HTML-/Klartext-Darstellung der
  Compare-E-Mail (`compare_html.py::render_compare_html()`) zeigt keinen Score/Winner mehr —
  Winner-Box, Score-Badge und Winner-Tags (eingeführt in #253/#460) entfallen vollständig,
  ersetzt durch eine Übersichtstabelle (Metriken × Orte, inkl. Zeile „Amtliche Warnungen") und
  Stundentabellen für alle Orte (alphabetisch sortiert). Betrifft ausschließlich die
  Mail-Darstellung: `ComparisonResult`/`LocationResult`-DTOs selbst sind unverändert
  (`.winner`/`.score` bleiben im Modell und in der App-Anzeige erhalten, siehe Section 18
  oben — der `winner`-Response-Wert bei `POST /api/scheduler/compare-presets/{id}/send` ist
  von diesem Issue nicht betroffen). Der Observability-Endpoint aus Issue #464
  (`POST /api/_validator/compare-email-preview`) nimmt das Request-Feld `winner_tags`
  weiterhin an, ignoriert es aber (Parameter im Renderer entfernt; Body-Schema
  unverändert für Abwärtskompatibilität). Siehe `docs/specs/_archive/modules/issue_1110_compare_mail_v2.md`
  (löst `docs/specs/_archive/modules/issue_253_compare_email.md` und
  `docs/specs/_archive/modules/issue_460_compare_email_template.md` ab, beide als `status: superseded`
  markiert).
- 2026-07-07: Issue #1071 (Slice 4 aus Epic #1067 Nutzerlevel Free/Standard/Premium, letztes
  Slice — Epic damit VOLLSTÄNDIG) — neuer Endpoint `POST /api/auth/tier-change-request` für
  Level-Änderungs-Anträge; `GET /api/auth/profile` liefert zusätzlich `requested_tier`/
  `requested_at` (beide `omitempty`, `requested_at` serverseitig Pointer-Typ). Antrag wird per
  Read-Modify-Write in `user.json` vermerkt und löst eine asynchrone Mail an `PO_EMAIL` aus; das
  effektive `tier`-Feld ändert sich dadurch nicht. Siehe
  `docs/specs/_archive/modules/issue_1071_tier_change_request.md`.
- 2026-07-07: Issue #1068 (Slice 1 aus Epic #1067 Nutzerlevel Free/Standard/Premium) — `GET
  /api/auth/profile` liefert neu ein Feld `tier` (`free`/`standard`/`premium`, immer vorhanden,
  Default `free` falls im `user.json` nicht gesetzt, Fallback nur beim Lesen, kein Rückschreiben).
  Reine Anzeige (Badge im Account-Bereich), kein Channel-Gating, keine Alert-Frequenz-Logik in
  diesem Slice. Siehe `docs/specs/_archive/modules/issue_1068_tier_model_display.md`.
- 2026-07-03: Issue #1004 — SSoT-Fix Segment-Startzeit (Re-Fix von #995 Gruppe A, verworfener
  Flag-Ansatz): das nie persistierte `Waypoint.time_window_origin` (siehe Eintrag #995 unten)
  wird ersatzlos entfernt. Es gibt genau EINE massgebliche Startzeit pro Etappe —
  `stage.start_time` — die neue Kette in `convert_trip_to_segments()` ist
  `arrival_override` > `stage.start_time` (Segment 1) > `arrival_calculated` (Naismith) >
  Default 08:00; `time_window` fliegt komplett aus dem Vergleich (bleibt nur Roundtrip-Feld),
  gilt sofort für ALLE Trips inkl. Bestand ohne Migration. Kein Wire-Format-Impact. See
  `docs/specs/_archive/modules/issue_1004_startzeit_ssot.md`.
- 2026-07-03: Issue #1001 — Telegram-Ausgabe neu gebaut (Multi-Bubble-Format): `GET
  /api/preview/{trip_id}/telegram` liefert zusätzlich `bubbles: list[str]` neben dem
  bestehenden `body`-Feld (additiv, rückwärtskompatibel — `body` bleibt die mit
  `"\n\n---\n\n"` verbundene Kette aller Bubbles). Betrifft nur den Telegram-Kanal;
  E-Mail/SMS-Preview unverändert. Siehe `docs/adr/0014-telegram-multi-bubble-format.md`
  und `docs/specs/modules/feat_1001_telegram_redesign.md`.
- 2026-07-03: Issue #995 — E-Mail-Fehler-Bündel: (A) neues Python-internes Feld
  `Waypoint.time_window_origin` (`src/app/trip.py`, Werte `"imported"`/`None`≈"manual") —
  ein GPX-importiertes `time_window` verliert in `convert_trip_to_segments()` seinen Vorrang
  vor einer nachträglich geänderten `stage.start_time`; kein Wire-Format-Feld, kein Go/TS-DTO-
  Impact (siehe Abschnitt „Waypoint DTO"); (B) HTML-Mail-Zellhintergrund jetzt direkt inline auf
  `<td>` statt Span/Negativ-Margin-Trick (`html.py`), keine DTO-Änderung; (C) Python liest jetzt
  auch `Trip.paused_at` (`src/app/loader.py`, Read-Modify-Write analog `archived_at`/#805) und
  `trip_report_scheduler.py::_get_active_trips()` überspringt pausierte Trips beim automatischen
  Versand — das Go-Feld `PausedAt` selbst war bereits seit Issue #153 Teil des Trip-DTOs (siehe
  oben), neu ist nur die Python-seitige Auswertung. Manueller Test-Versand bleibt unberührt.
  (Die Aussage zum Alert-Dispatch ist durch #3186 aufgehoben: ein pausierter Trip unterdrückt
  auch Alarme, siehe `docs/specs/modules/fix_3186_trip_pause_alarme.md`.) See `docs/specs/_archive/modules/issue_995_mail_bugs_bundle.md`.
- 2026-06-11: Issue #733 — Briefing-Mail-Validator (Marker-Headers + Plausibilität-Gate): `build_mime_message()` erweitert um optionale Parameter `mail_type` / `mail_format` (setzen `X-GZ-Mail-Type` / `X-GZ-Format` Header additiv, rückwärts-kompatibel). Scheduler + CLI taggen ausgehende Mails deterministisch: `trip-briefing/full|compact` (Briefing) vs. `compare/full` (Orts-Vergleich). Neuer Validator `.claude/hooks/briefing_mail_validator.py`: dispatcht auf Header, prüft **Trip-Briefing-Mails format-spezifisch auf Plausibilität** (full: multipart/alternative, HTML+Plain, ≥1 Stundentabelle, Werte self-konsistent; compact: single text/plain, 7bit, isascii, <2 KB, keine Stundentabelle). Compare-Mails bekommen No-Op-Klassifikation (Exit 0). Marker-Header ermöglichen deterministische Routing zu kanonischen Validatoren: `email_spec_validator.py` (Orts-Vergleich, fest auf Winner-Box verdrahtet) / `briefing_mail_validator.py` (Briefing). CLAUDE.md Sektion „BRIEFING-MAIL-VALIDATOR" dokumentiert Pflicht-Gate + Scope-Trennung. Siehe `docs/reference/renderer_email_spec.md` Sektion „Marker Headers and Validation Routing" und `docs/specs/modules/briefing_mail_validator.md`.
- 2026-06-11: Issue #722 [#709 Slice 2] — E-Mail-Format Kompakt (Nur-Text, minimal-Byte): Neuer Format-Schalter `TripReportConfig.email_format: 'full' | 'compact'` (default `'full'`). `'full'` = bestehende multipart-HTML-Mail mit stündlichen Werte-Tabellen (byte-identisch unverändert). `'compact'` = reine `text/plain`-Mail (single part, kein HTML, kein multipart), reines ASCII (7bit-CTE), mit fix nur Kopf + Metriken-Überblick + Ausblick + Footer (ohne Baustein-Toggles), ~95% kleiner (~1 KB für Wanderer mit schlechter Konnektivität). Backend: neuer isolierter `render_compact()`-Renderer (`src/output/renderers/email/compact.py`, ~50 LoC), `build_mime_message()` extrahiert (`html=False` → `us-ascii`/7bit), Scheduler leitet Email-Format durch. Frontend: Format-Schalter in `EditReportConfigSection.svelte`, Baustein-Gruppe bei compact deaktiviert (UI-Hinweis). Go-Modell `ReportConfig` Passthrough (no changes). Tests: Backend E2E gegen Staging (AC-1–5 Multipart-Strukturverifizierung + ASCII-Validierung + Baustein-Ignorance), Playwright E2E (AC-6 UI-Persistenz), Multi-User (AC-7). See `docs/specs/_archive/modules/issue_722_email_compact_format.md`.
- 2026-06-10: Issue #702 — Alerts-Tab Mobile-Parität TM2 (Frontend CSS-only, Epic #700 Slice 2/2): `AlertsTab.svelte`, `AlertCard.svelte`, `AlertCooldownCard.svelte`, `AlertQuietHoursCard.svelte` mit `@media (max-width: 899px)` Breakpoint-spezifischen Touch-Target-Sizing: Channel-Chips ≥36px Höhe, Threshold-Input ≥120px breit, Cooldown/Time-Inputs ≥44px Höhe + 16px font-size (verhindert iOS-Auto-Zoom). Desktop Layout bleibt byte-identisch. `.actions`-Bar auf mobil ausgeblendet, Mobile-Footer-Button sichtbar (bestehend). Keine API/DTO-Änderungen. Tests: Playwright E2E gegen Staging @375px Viewport (AC-1/AC-2/AC-3/AC-5 Touch-Targets, AC-4 Desktop-Regression). See `docs/specs/_archive/modules/issue_702_alerts_mobile_parity.md`.
- 2026-06-10: Issue #721 (Slice 1 von #709) — E-Mail-Ausblick verschmolzen: neues additives Feld `TripReportConfig.show_outlook` (bool, default true). Verschmilzt Großwetterlage (als Kopf), Tabelle der nächsten Etappen mit Uhrzeiten (`format_trend_tokens`, #640) und neuer Vorhersage-Sicherheit pro Etappe (`confidence_pct` aus `SegmentWeatherSummary.confidence_pct_min`, propagiert über `_build_stage_trend`) zu **einem** Ausblick-Block. `show_outlook=false` blendet den gesamten Block in HTML **und** Plain-Text aus (Großwetterlage zusätzlich an `show_stability` gekoppelt; fehlt `confidence_pct`, entfällt nur die Prozentangabe — kein „0%"). Altfelder (`show_stability`/`show_compact_summary`/`show_highlights`) bleiben erhalten (kein Schema-Removal). UI-Schalter folgt in Slice 3 (#723). See `docs/specs/_archive/modules/issue_721_email_outlook.md`.
- 2026-06-10: Issue #690 — Eigene Wetter-Metriken-Profile (MetricPreset CRUD): Section 15.5 hinzugefügt. 4 REST-Endpoints: GET/POST/DELETE/PATCH `/api/metric-presets{/{id}}`. MetricPreset DTO mit Name (eindeutig pro Nutzer, case-insensitive, getrimmt), Metrics ([]DisplayMetric mit Horizons), is_default, CreatedAt. POST antwortet mit HTTP 201 bei Erfolg; HTTP 400 bei leerem Name (`"name_required"`); HTTP 409 bei Duplikat-Name (`"name_exists"`, case-insensitive). Bestands-Daten: Single-File Storage `metric_presets.json` pro Nutzer; User-Isolation via Auth-Context (`user_id`). Frontend: Dialog zeigt Client-Validierung (Duplikat-Check), neues Profil wird nach Speichern sofort aktiv auf Trip (`display_config.preset_name = preset.id`), "Eigene"-Markierung in Preset-Leiste (unterscheidet User-Profile von System-Vorlagen), trip-übergreifend sichtbar. See `docs/specs/_archive/modules/issue_690_custom_metric_presets.md`.
- 2026-06-09: Issue #674 — Fahrradtouren als Aktivitätstypen (15 / 20 / 25 km/h): Neue `ActivityType`-Werte `"fahrrad_15"`, `"fahrrad_20"`, `"fahrrad_25"` in Go + TypeScript mit korrekten Naismith-Raten (600 m/h Aufstieg, 1000 m/h Abstieg — doppelt so schnell wie Wanderer). Section 10.5 hinzugefügt (Trip Model und Activity Types). Trip.activity Feld existierte bereits (Epic #136), wird jetzt dokumentiert mit vollständiger Aktivitäts-Tabelle. `ComputeStageArrivals()` Signatur erweitert auf `ActivitySpeeds`-Parameter statt hardcodiert; `ActivitySpeed(trip.activity)` Hilfsfunktion in Go. Frontend: `activityToSpeed(activityType?)` Hilfsfunktion, `computeArrivalTimes()` akzeptiert optionalen `speedFlatKmh`-Parameter. Wizard Step 3 zeigt 3 neue Fahrrad-Optionen im Dropdown. EditStagesPanelNew erhält `activityType`-Prop, leitet Speed weiter. Backward-Compatibility: unbekannte/leere Activity → Wanderer-Default (4.0 km/h, 300/500 Hm/h). Keine Python-Erweiterung (OUT OF SCOPE, Folge-Issue für EtappenConfig). See `docs/specs/_archive/modules/issue_674_aktivitaetstyp_fahrrad.md`.
- 2026-06-09: Issue #680 — Compare-Editor Slice 3 Fidelity-Tabs „Orte" + „Idealwerte" (Epic #677): ComparePreset DTO erweitert um opaque `display_config` field (Section 16). Keys: `active_metrics` ([]string — ausgewählte Metriken pro Vergleich), `ideal_ranges` (min/max-Idealwerte für Bewertung), zukünftig `output_layout` + `schedule_config`. Frontend RMW-Semantik: nur geänderte Felder senden, Server roundtrippt alles (bestandsfelder erhalten). Zero-schema-validation im Backend. Neue UI-Komponenten: `RangeSlider.svelte` (Dual-Handle für range-Metriken), Segmented-Control (Enum-Metriken). compareMetricDefs.ts: `ALL_METRICS`-Katalog + `deriveIdealText()`. compareWizardState.svelte.ts: `activeMetricKeys`, `metricsManuallyEdited`. Step2Orte: nummerierte Picked-Liste mit Entfernen, Region-gruppierte Bibliothek (Checkbox). Step3Idealwerte: Slider, Add/Remove-Metrik, Persistenz. See `docs/specs/_archive/modules/issue_680_compare_editor_slice3.md`.
- 2026-06-09: Issue #675 — Etappen-Startzeiten editierbar (Frontend-only, no API changes): (1) New `StageTimeField.svelte` component (analog `StageDateField`) renders `<input type="time">` within `.box` wrapper with label "STARTZEIT"; (2) Editor displays default `08:00` when `stage.start_time` is unset (displayValue fallback); (3) `EditStagesPanelNew.svelte` handler `handleStartTimeChange()` implements immutable update: setting empty string removes `start_time` (returns to default), otherwise sets to user-chosen time; (4) Component renders in both Desktop header (.stage-header-fields) and Mobile markup (@media ≤899px) for Desktop–Mobile parity; (5) Skipped for pause stages (`activeIsPause === true`); (6) Live Naismith `$derived arrivals` recalculates from changed `start_time` without explicit save (feature display); (7) Existing `Stage.start_time?: string` field (already present in model, Naismith, and Backend RMW) requires no data migration; unset trips remain byte-equal on open+save (alt-treu). ACs 1–7 verified via Playwright E2E + staging_validator. See `docs/specs/_archive/modules/issue_675_etappen_startzeiten.md`.
- 2026-06-09: Issue #638 — Alerts-Tab Karten-Modell + Severity-Falle + pro-Alert Kanäle: (1) Added section 22 — AlertRule DTO with new `channels: list[str]` field (empty = inherit active briefing channels; non-empty = override); (2) `AlertRule.severity` now label-only (not used for send filtering anymore — eliminates severity trap where info-alerts were silently dropped); (3) Frontend Alerts-Tab moved from table paradigm to card model via AlertCard.svelte; Severity dropdown UI removed; Channel chips per alert with toggle UI; (4) Versand-Logik: per-alert kanal-routing via `trip_alert.py:_send_alert()` gruppiert Changes nach effektiven Kanälen; (5) Backward compatibility: bestandsdaten ohne `channels` laden mit leerer Liste (RMW bei Versand); `severity` bleibt lesbar. See `docs/specs/_archive/modules/issue_638_alerts_redesign.md`.
- 2026-06-02: Issue #559 — Archive page completion: (1) Added `GET /api/trips/{id}/briefing-history` endpoint (section 21) to display chronological list of sent briefings (morning/evening) with timestamps and channels; (2) Frontend `BriefingHistoryDialog.svelte` modal with formatted timestamps (DD.MM.YYYY HH:MM) and localized kind labels; (3) "Als Vorlage" (Use as Template) button on archive page copies trip config via query param `?from={id}` to wizard page, with `templateTrip` loaded in `+page.server.ts`; (4) "Was passiert ist" (What Happened) column shows formatted event summary via `formatEventSummary(briefings, alerts)` helper. See `docs/specs/_archive/modules/issue_559_archiv_fertigstellen.md`.
- 2026-06-01: Issue #523 — Code-Debt Cleanup: Removed `Waypoint.Suggested` (bool) and `Waypoint.SuggestionReason` (*string) fields from backend Go model (`internal/model/trip.go`). Legacy normalization block in `ConfirmWaypointHandler` removed. Frontend TypeScript `Waypoint` interface no longer declares `suggested?` and `suggestion_reason?` properties. Utility function `stripSuggested()` and all callers removed from waypoint editor. UI component `WaypointPin.suggested` property and dashed-stroke visualization deleted. Cleanup fulfills Constraint C8 from Issue #506 (Remove AI-Suggestion UI). 13 files edited, ~-190 LoC net deletion. Backward compatibility: bestandsdaten mit `"suggested":true` im JSON bleiben lesbar (Go ignoriert unknown JSON fields bei deserialisierung). See `docs/specs/_archive/modules/issue_523_suggested_flag_cleanup.md`.
- 2026-06-01: Issue #497 (BugFix) — Preview SMS Stage-Name + Fixture Fields: ForecastDataPoint from FixtureProvider now reads all 4 demo-mode fields (`cloud_low_pct`, `pop_pct`, `snowfall_limit_m`, `wind_dir_deg`) from fixture JSONs. Preview SMS rendering fixed: `.split(":", 1)[0].strip()` for correct Stage-Name extraction.
- 2026-05-31: Issue #483 — Demo-Modus im Vorschau-Tab: Added `demo: bool` Query-Parameter to all 4 preview endpoints (`/api/preview/{trip_id}/[email|sms|signal|telegram]`). When `demo=1`, endpoints use FixtureProvider instead of live weather; demo mode ideal for testing preview rendering on past trips. Supports AC-1–AC-6 for demo banner UX and fallback to live weather. See section 20 (new) and `docs/specs/_archive/modules/issue_483_demo_mode_preview.md`.
- 2026-05-31: Issue #495 — MapCanvas Leaflet-Karte: `MapCanvas.svelte` vollständig auf Leaflet 1.9.4 mit OpenTopoMap-Tiles umgestellt. `buildMapPositions()` und `MapPosition`-Typ aus `frontend/src/lib/utils/waypointEditor.ts` entfernt — Leaflet übernimmt Projektion und Zoom. Wegpunkt-Editor zeigt jetzt geografisch korrekte Höhenschichtlinien-Karte mit Marker-Popups und Polyline. 3 Dateien geändert: `package.json` (+leaflet, +@types/leaflet), `MapCanvas.svelte` (~180 LoC Rewrite), `waypointEditor.ts` (-buildMapPositions, -MapPosition).
- 2026-05-30: Issue #467 — Passkey V3 Discoverable Credentials + Conditional UI: 2 new public endpoints (`POST /api/auth/passkey/discoverable/begin` and `/finish`) enable login without username. Browser shows registered passkeys as native autofill suggestions on username field focus via WebAuthn `mediation: 'conditional'`. Begin returns full assertion object with top-level `"mediation":"conditional"` flag. Finish accepts `userHandle` from authenticator and looks up user via `DiscoverableUserHandler` callback. Rate-limit 30/h per IP (same as V1). Frontend: `loginWithDiscoverablePasskey()` function in `passkey.ts` + `onMount` conditional UI init in login page with `autocomplete="username webauthn"` attribute. Tests: 6 mock-free roundtrip tests covering success path, empty userHandle, unknown user, challenge replay, and TTL expiry. See `docs/specs/_archive/modules/issue_467_discoverable_credentials.md`.
- 2026-05-30: Issue #464 — Compare-E-Mail Observability-Endpoint `POST /api/_validator/compare-email-preview` (Tooling-API, nicht versionsstabil): Macht den Compare-HTML-Renderer von außen direkt aufrufbar für Validator-Observability. Go-Proxy + Python-Handler (validator.py). Request-Body: `{profile, time_window, target_date, winner_tags}`. Response: `{html: "..."}` mit gerendertem HTML. Stub-LocationResult mit score=85, keine echten Wetterdaten. AC-1/2/3 prüfbar per `curl | grep`. Siehe `docs/specs/_archive/modules/issue_464_compare_email_preview_validator.md`.
- 2026-05-30: Issue #468 — AAGUID-Labels in der Passkey-Liste: GET `/api/auth/profile` Passkey-Einträge zeigen neu optionales Feld `authenticator_name` (z.B. "iCloud Keychain", "Windows Hello") basierend auf AAGUID-Mapping. Field omitempty bei Zero/Unknown-AAGUID. Frontend zeigt kombiniert `"{authenticator_name} · {label}"`. Siehe `docs/specs/modules/aaguid_labels.md`. Implementation: ~90 LoC (`aaguid.go`, `auth.go`, `account/+page.svelte`).

---

## Backend Services

Diese Sektion dokumentiert interne Service-Klassen, die nicht über REST-Endpoints verfügbar sind.

### WeatherSnapshotService — Dated Snapshot Storage (Issue #747)

**Pfad:** `src/services/weather_snapshot.py`

**Purpose:** Erweitert den bestehenden `WeatherSnapshotService` um datiertes Speichern und Laden von Wetter-Snapshots. Ermöglicht Abruf der gestrigen Vorhersage für Vortag-Vergleich im Trip-Briefing.

**Datei-Schema:**
- **Bestehend (Alert-Nutzung, unverändert):** `data/users/<user_id>/snapshots/{trip_id}.json`
- **Neu (datiert):** `data/users/<user_id>/snapshots/{trip_id}_{YYYY-MM-DD}.json`

**Methoden:**

| Methode | Signatur | Verhalten |
|---------|----------|----------|
| `save_dated()` | `(trip_id: str, target_date: date, segments: List[SegmentWeatherData]) → None` | Schreibt datierte Kopie zu `{trip_id}_{YYYY-MM-DD}.json`. Ruft intern `_prune_dated_snapshots()` auf. Fehler werden geloggt, nicht geworfen. |
| `load_dated()` | `(trip_id: str, target_date: date, *, segment_fetched_at: bool = False) → Optional[List[SegmentWeatherData]]` | Lädt datierte Snapshot-Datei für den angegebenen Tag. Gibt `None` zurück wenn Datei nicht vorhanden (kein Absturz). Deserialisialisiert `SegmentWeatherData` mit Enum-Rekonstruktion. Issue #2050 S6: additiver keyword-only Parameter `segment_fetched_at` (Default `False`, bestehende Aufrufer unverändert). `True` liefert je Segment dessen EIGENEN Erhebungszeitpunkt (aus dem gleichnamigen, additiven `fetched_at`-Feld je Segment im JSON) statt des Schreibzeitpunkts der Datei (`snapshot_at`); fehlt das Feld (Bestandsdateien) oder ist es unlesbar, fällt es fail-soft auf `snapshot_at` zurück. Bewusst opt-in — nur die Alarm-Protokoll-Ableitung (`alert_log.py`, `reference_at`) fragt den genaueren Wert an, alle anderen Leser (Alarm-Footer #1916, rollierender Alarm-Anker) bemessen sich weiter am Schreibzeitpunkt, da `format_reference_at()` am Kalendertag verzweigt. |
| `_prune_dated_snapshots()` | `(trip_id: str) → None` | Löscht älteste datierte Snapshots für diesen Trip, behält maximal 7 (mtime-sortiert). Fehler beim Löschen werden geloggt. |
| `save()` | `(trip_id: str, segments: List[SegmentWeatherData], target_date: date, *, briefing_backed: bool = True) → None` | Speichert auf `{trip_id}.json` für Alert-Pfad, ansonsten unverändert. Issue #1699: zusätzliches keyword-only Feld `briefing_backed` im JSON hält die Herkunft fest — nur ein Snapshot aus einem regulären Briefing taugt als Abweichungs-Alarm-Vergleichsbasis (ADR-0009). Default `True` (bestehende Aufrufer: Briefing-Lauf, Compare-Presets, unverändert); `False` setzt ausschließlich der reine Abfrage-Pfad (`trip_command_processor._fetch_and_save_snapshot`, z. B. `glance`/`gewitter`/`timeline`). |
| `load()` | _(bestehend, unverändert)_ | Lädt von `{trip_id}.json` für Alert-Pfad. Byte-identisch vor/nach Issue #747. |
| `load_briefing_backed()` | `(trip_id: str) → bool` | Issue #1699. Liest ausschließlich das Feld `briefing_backed` aus `{trip_id}.json`, analog zu `load_target_date()`. Liefert `False` NUR, wenn die Datei ausdrücklich `briefing_backed: false` enthält; jeder andere Fall — fehlendes Feld (Altbestand vor #1699), fehlende Datei, korruptes JSON — ergibt `True` (fail-soft, nie `None`). `TripAlertService._get_cached_weather` lehnt bei `False` den undatierten Rückfall (Stufe 3 der #1916-Prioritätskette) mit Ablehnungsgrund `not_briefing_backed` ab — amtliche Warnungen bleiben unberührt, da sie denselben Snapshot nur als Geometrie lesen. |

**Retention-Policy:**

Beim Aufruf von `save_dated()`:
1. Snapshot wird geschrieben
2. `_prune_dated_snapshots()` wird aufgerufen
3. Alle Dateien `{trip_id}_*.json` werden nach `mtime` sortiert
4. Nur die 7 jüngsten Dateien bleiben, älter werden gelöscht
5. Fehler beim Löschen (OSError) werden geloggt, brechen nicht ab

**Integration:**

`trip_report_scheduler.py` ruft nach bestehendem `save()`-Aufruf zusätzlich `save_dated()` auf:
```python
_snapshot_svc = WeatherSnapshotService(self._user_id)
_snapshot_svc.save(trip_id, segment_weather, target_date)        # bestehend
_snapshot_svc.save_dated(trip_id, target_date, segment_weather)  # neu, Issue #747
```

**User-Isolation:**

`WeatherSnapshotService.__init__(user_id)` empfängt `user_id` aus Auth-Kontext. Snapshots pro Nutzer isoliert unter `data/users/<user_id>/snapshots/`.

**Backward Compatibility:**

- Bestehende `save()`-/`load()`-Methoden sind byte-identisch
- Alert-Pfad (`trip_alert.py`) nutzt nur `save()`/`load()` — keine Verhaltensänderung
- Bestandsdaten in `{trip_id}.json` bleiben unverändert
- 2026-08-22: Issue #2050 S6 — `WeatherSnapshotService.load_dated()` bekommt additiven keyword-only Parameter `segment_fetched_at: bool = False`. Segmente im datierten JSON tragen zusätzlich ihren eigenen `fetched_at`-Wert (additiv, `_serialize_segment`). Nur die Alarm-Protokoll-Ableitung setzt `segment_fetched_at=True`; alle anderen Aufrufer unverändert. Details: `docs/specs/modules/alarm_protokoll_vorwarnzeit.md`.
- 2026-08-17: Issue #1699 — `WeatherSnapshotService.save()` bekommt additiven keyword-only Parameter `briefing_backed: bool = True` (Herkunftsmerkmal des undatierten Snapshots) und neue Lesemethode `load_briefing_backed()` (fail-soft auf `True`). `TripAlertService._get_cached_weather` lehnt in Stufe 3 der #1916-Prioritätskette (undatierter Rückfall) einen nicht briefing-gestützten Anker für den Abweichungs-Alarm mit dem vierten Ablehnungsgrund `not_briefing_backed` ab (`diagnostics/alert_anchor_rejected.jsonl`, neben `wrong_day`/`too_old`/`missing` aus #1661); amtliche Warnungen (Geometrie-Lesart) bleiben unberührt. Siehe Zeile 3921 ff. oben und `docs/specs/modules/fix_1699_anker_ohne_briefing.md`.
- 2026-05-30: Issue #461 — Compare-Presets Daily Dispatch (Cronjob): New `POST /api/scheduler/compare-presets-daily` endpoint (section 17.2) triggered daily by Go scheduler at 06:00 UTC. Filters presets by `schedule='daily'`, runs Compare Engine, renders/sends emails via Resend, updates `letzter_versand` and `top_ort_letzter_versand` fields. Per-preset error isolation; BetterStack Heartbeat pinged only on `error_count==0` (Readiness Principle). Config field `HeartbeatComparePresets` added to Go config; Go scheduler job count increased from 5 to 6. Tests: 11 new comprehensive tests in `test_issue_461_compare_preset_dispatch.py`.
- 2026-05-30: Added section 18 — Authentication Endpoints (Issue #450 Passkey/WebAuthn V1): 5 passkey endpoints (register/begin|finish, login/begin|finish, delete), password auth methods (register, login), profile endpoint with `has_passkey`+`passkeys[]`. User model extended with `PasskeyCredentials[]` and `PasswordHash` now optional. Rate-limit 30/h per IP (alle 5 Endpoints), challenge TTL 5 min, RP-ID isolation (prod vs staging), 64 KB body cap.
- 2026-05-30: Issue #459 — Auto-Briefings Sidepanel Frontend (ComparePreset-System): AutoReportsOverview, SavePresetDialog, subscriptionHelpers (presetScheduleLabel, formatLastSent), ComparePreset-Interface in types.ts; +page.server.ts lädt `/api/compare/presets`; AutoReportCard und AutoReportsOverview auf ComparePreset umgebaut mit manuellem Versand-Button. Spec #458-Backend-Endpoints vorausgesetzt (`GET /api/compare/presets`, `/send`).
- 2026-05-31: Issue #475 — OutputLayoutEditor Organisms-Migration (Pure Frontend): OutputLayoutEditor verliert direkten `ui/card`-Import, nutzt stattdessen `atoms/Card.svelte`. Komponente wird als vierter Eintrag in `organisms/index.ts` re-exportiert. Consumer-Imports (Step4Layout×2, WeatherMetricsTab) auf `$lib/components/organisms` umgestellt. Keine API/DTO-Änderungen.
- 2026-05-30: Issue #458 — Compare-Preset Backend (CRUD+Endpoints): Neues `ComparePreset`-Datenmodell (separate Entität von `CompareSubscription`); 5 REST-Endpoints: GET/POST/PUT/DELETE + `/send`-Stub; Single-File Storage `compare_presets.json`; User-Isolation; Validierung. Siehe Abschnitt 16.
- 2026-05-29: Issue #455 — Compare-Hauptbühne Frontend `/compare` route implemented (pure frontend, no API changes). 3-column layout: LocationsRail (left 320px) | CompareMatrix/RecommendationBanner/HourlyMatrix (center flex) | AutoReportsOverview (right 320px). POST `/api/compare/run` contract unchanged; frontend wires existing Go-backend endpoint. See `docs/specs/_archive/modules/issue_455_compare_main_stage.md`.
- 2026-05-29: Issue #448 — Validator-Endpoint `GET /api/_validator/metrics-for-channel` ergänzt (Tooling-API, nicht versionsstabil): Macht die dreistufige Kaskade von `get_metrics_for_channel()` (per_report → per_channel → global) von außen prüfbar. Response: `{"source": "per_report|per_channel|global", "metric_ids": [...]}`. Params: `trip`, `channel`, `report`, `user_id` (via Go-Proxy injiziert).
- 2026-05-29: Issue #442 — Compare-Wizard Step 4 Layout (Pure Frontend): Step4Layout component added to Compare-Wizard, enabling per-channel metric configuration (Email/Telegram/Signal/SMS) with reusable OutputLayoutEditor component (Issue #431). Wizard calls GET /api/metrics (required), GET /api/templates (optional), GET /api/metric-presets (optional) on mount. No backend changes; `channel_layouts` field added to CompareSubscription state (frontend-only persistence via `save()`).
- 2026-05-29: Issue #446 — Format-Mode-Validierung in `_resolve_format_mode()`: Unbekannte `format_mode`-Strings (z.B. `"Symbol"` mit Großbuchstabe, `"raw_v2"`) werden jetzt gegen `MetricDefinition.format_modes` validiert und auf `default_format_mode` zurückgefallen, mit WARNING-Log.
- 2026-05-29: Added section (legacy 16, neu nummeriert) — Google OAuth Login Endpoints (Issue #425): GET /api/auth/google/init (initiates flow, redirect to Google), GET /api/auth/google/callback (code exchange, user creation/lookup, session issuance). User model extended with `OAuthProvider` and `OAuthSub` fields. Feature-gated via `GZ_GOOGLE_CLIENT_ID` config. New User-ID format `g-{8hex}` for OAuth users (prevents session parse errors).
- 2026-05-29: Added section 15 — Metric Catalog Endpoint (Issue #435): GET /api/metrics exposes `format_modes[]` and `default_format_mode` per metric for frontend UI filtering and backward-compatibility mapping.
- 2026-05-29: Issue #440 — Orts-Vergleich-Wizard Phase 1 — Extended CompareSubscription model with `activity_profile` (optional, validProfiles: wintersport|wandern|summer_trekking|allgemein). Frontend: CompareWizard Shell + Step 1 (Name/Region/Profile) + Step 2 (Smart-Import + Library). Stepper component made reusable via testidPrefix + onStepClick props. See `docs/specs/modules/issue_440_compare_wizard_shell_step1_step2.md`.
- 2026-05-10: Epic #136 Trip-Wizard Master-Spec Fundament — Extended Trip model with `shortcode` and `activity` fields; Waypoint.suggested transient flag for wizard UI; Backend Trip.validateTrip() now accepts pause stages (waypoints: []). See `docs/specs/_archive/modules/epic_136_trip_wizard.md`.
- 2026-05-09: Added sections 12, 13, 14 — Scheduler Status, Forecast Query, Trip-Reports Trigger Endpoints (Epic #134). Support for dashboard briefing timeline, non-blocking client-side weather, and manual report trigger via API.
- 2026-04-14: Added section 11 — Weather Config Endpoints (M5c): 6 GET/PUT-Endpoints fuer display_config auf Trip, Location und Subscription als opaque JSON.
- 2026-04-14: Added section 10 — Subscriptions CRUD Endpoints (M5b): 5 REST-Endpoints fuer CompareSubscription, Single-File Storage, Validierung, Legacy-Migration.
- 2026-04-14: Added section 9 — GPX Proxy Endpoint (M5a): POST /api/gpx/parse, Go-to-Python Multipart Proxy, Stage+Waypoints Response DTO.
- 2026-02-18: Added `TripReportConfig.wind_exposition_min_elevation_m` (F7c Wind-Exposition Config) — per-trip configurable elevation threshold for wind exposition detection. Default null uses global 1500m threshold (lowered from 2000m).

- 2026-11-30 (#3342): `display_config.show_yesterday_comparison` (Orte-Abo, bool, Vorgabe false; Trip: `report_config.show_yesterday_comparison`). Neue Dateien `data/users/<id>/compare_weather_snapshots/<abo>__<ort>__vortag_<YYYY-MM-DD>.json` (nur Tagesaggregat, 7 Tage). `GET placements` `blocks.show_yesterday_comparison` auch für Orte.
