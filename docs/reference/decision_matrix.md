# Decision Matrix — Wetterdaten-Provider (Ist-Stand)

> Stand: 2026-08-02, Registry-Abgleich mit `src/providers/base.py::_load_providers()` am 2026-10-21
> (registriert: `geosphere`, `openmeteo`, `brightsky`, `at_direct`, `fr_direct`, `de_direct`, `eu_direct`;
> `fixture` ist kein Registry-Name, sondern ein Umleitungszweig in `get_provider()`). Ersetzt das MET/MOSMIX-Auswahlmodell der MVP-Ära
> (historisch: ADR-0002, superseded). Quelle der Wahrheit für Details ist der
> Code — dieses Dokument beschreibt nur die Auswahllogik und wo sie liegt.

## Standard-Provider: Open-Meteo

Alle Produktionspfade (Briefings, Orts-Vergleich, Alerts, Vorschau) holen
Wetterdaten über `get_provider("openmeteo")` — Registry in
`src/providers/base.py` (`_load_providers()`).

**Niederschlagsart (`precip_type`, #3245):** Quelle ist der stündliche
OpenMeteo-Wettercode (`_parse_precip_type` in `src/providers/openmeteo.py`):
Regen 51/53/55, 61/63/65, 80/81/82, 95/96/99 · gefrierender Regen 56/57,
66/67 · Schnee 71/73/75, 77, 85/86 · sonst leer; bei bekannter Menge 0,0 mm
leer. Grenze: OpenMeteo liefert **keinen Schneeregen** (`MIXED`), der bleibt
der Radar-/GeoSphere-Quelle vorbehalten. Die Totalausfall-Ersatzprovider
(DWD, Météo-France) liefern keine Art.

**Angleichung an die Temperatur (#3877, ADR-0139):** Am Ausgang des Abrufs
(`OpenMeteoProvider._abschliessen`, Offline-Spiegel `FixtureProvider`) gleicht
`src/app/precip_consistency.py` Wettercode und vorhandene Art an die endgültige
Temperatur `t2m_c` an, auch wenn sie erst aus dem Ersatzmodell kommt:

| Temperatur | Wettercode | vorhandene Art |
|---|---|---|
| unter -2,0 °C | 51/61→71, 53/63→73, 55/65→75, 80/81→85, 82→86; 95/96/99 bleiben | Regen wird Schnee |
| ab 5,0 °C | 71→61, 73→63, 75→65, 77→51, 85→80, 86→82 | Schnee wird Regen |
| dazwischen | Quelle gilt | Quelle gilt |

Gefrierender Regen (56/57, 66/67) und `MIXED` bleiben bei jeder Temperatur;
ohne Temperatur oder ohne Wettercode ändert sich nichts, eine Art wird nie neu
angelegt. **`wmo_code` ist nach dem Abruf deshalb nicht mehr der Rohcode der
Quelle**, auch nicht in MCP- und Vergleichsausgabe.

**Schneefallgrenze (`snowfall_limit_m`, #3941):** Open-Meteo liefert die stündliche Größe
`snowfall_height` (Parameter in `PROBE_PARAMS` und Abrufliste, Zuordnung in `_PARAM_TO_FIELD`).
Sie kommt nur aus dem DWD-ICON-Endpunkt (`icon_d2`, `icon_eu`, auch Korsika); die übrigen
Modelle liefern `null`. Fehlt sie im Hauptmodell, füllt der Lückenfüller (WEATHER-05b) aus ICON
nach, ohne vorhandene Werte zu überschreiben. Ein Verfügbarkeits-Cache ohne `snowfall_height`
bei allen Modellen gilt als veraltet und wird neu geprobt. Außerhalb der ICON-Abdeckung bleibt
die Größe leer („–“). GeoSphere (`snowlmt`) bleibt Totalausfall-Weg.

## Fallback-Kette (in dieser Reihenfolge)

| Stufe | Was | Wo im Code | Referenz |
|---|---|---|---|
| 1 | **Intra-Modell-Fallback** innerhalb Open-Meteo: regionale Modelle → gröbere Modelle, ohne den Ausfall zu kaschieren | `src/providers/openmeteo.py` (`REGIONAL_MODELS`) | ADR-0018, #1115 |
| 2 | **Cross-Provider-Fallback** bei Open-Meteo-Totalausfall: Koordinate → regionale Direktanbindung (AT → `at_direct`/GeoSphere, DE → `de_direct`/ICON-D2-Open-Data-Direktprovider (DWD), FR → `fr_direct`/AROME-WCS-Direktprovider (Météo-France); Prüfreihenfolge AT→DE→FR, Alpenraum fällt bewusst an AT) | `src/providers/region_routing.py` | Epic #1127, #1141, #1143, #1144 |

**Modellende ist kein Ausfall (ADR-0141, #3901):** Endet das Erstmodell mitten im Abrufzeitraum (letzter Punkt mit `t2m_c` vor dem Abrufende), ergänzt `src/providers/modellende.py` die fehlenden Stunden still aus dem nächsten abdeckenden Modell der Rangfolge `REGIONAL_MODELS`. Regeln: anderer Endpunkt als das Erstmodell, kein Endpunkt doppelt, für `/v1/dwd-icon` nur `icon_eu` (nie `icon_d2`, nur 48 h). Ergänzt werden nur leere Felder hinter dem Modellende; Werte davor bleiben unverändert. Die Markierung läuft über eigene `ForecastMeta`-Felder, **nicht** über `fallback_model`, `fallback_reason` oder `fallback_metrics` (sonst erschiene jeden Abend der Ersatzquellen-Hinweis). Gewitterstufen ergänzter Stunden nutzen die CAPE-Schwellen des liefernden Modells (ADR-0048). Scheitern alle Kandidaten, bleibt die Erstvorhersage erhalten. Ergänzt ADR-0018, kippt nichts.

## Weitere registrierte Provider

| Name | Zweck |
|---|---|
| `geosphere` | GeoSphere Austria (Direktanbindung, AT-Fallback-Basis) |
| `at_direct` | Dünner Adapter `GeoSphereDirectProvider` (`src/providers/regional_stubs.py`, #1142) über `geosphere` — AT-Stufe der Cross-Provider-Kette, ruft **ohne** Open-Meteo-Wolkenanreicherung ab |
| `fr_direct` | Météo-France AROME-WCS (Direktanbindung, FR-Fallback, #1143) — liefert seit #1457 S2a zusätzlich zu Temperatur/Wind/Niederschlag die erwartete Blitzdichte (`lightning_density_per_km2_3h`, nur Frankreich/Korsika; eigenes Feld, nicht mit dem DWD-Blitzpotenzial vermischt); seit #1507 S5c zusätzlich einen Hagel-Rohwert (`hail_potential_mf`, Coverage `HAIL__GROUND_OR_WATER_SURFACE`, Massenanteil `kg kg-1`; eigenes Feld, nicht mit `hail_potential_grau_gsp` (DWD) vermischt, **kein** Einfluss auf `hail_flag`); Gewitter-Zuständigkeit läuft über eine eigene Tabelle, s. u. |
| `de_direct` | DWD ICON-D2 Open Data (GRIB2-Direktanbindung, DE-Fallback, #1144) — liefert seit #1457 S2b zusätzlich zu Temperatur/Wind/Niederschlag Blitzpotenzial und Hagel-Potenzial (`lightning_potential_lpi_jkg` und `hail_potential_grau_gsp`, nur Deutschland/Alpen/Österreich; eigene Felder, nicht mit der Météo-France Blitzdichte vermischt); seit #1531 zusätzlich sieben Gewitter-**Roh**größen ohne Einstufung (`supercell_index_sdi2_1s`, `convective_inhibition_jkg`, `cape_ml_jkg`, `lightning_potential_max_lpi_jkg`, `updraft_helicity_max_m2s2`/`_med_m2s2`/`_low_m2s2` — Details `docs/reference/api_contract.md`); Gewitter-Zuständigkeit läuft über eine eigene Tabelle, s. u. |
| `eu_direct` | DWD ICON-EU Open Data (GRIB2-Direktanbindung, ~6,5 km Maschenweite, `src/providers/dwd_eu.py`) — **nur** Gewittersignale, kein `fetch_forecast`. Liefert seit #1457 S2c Blitzpotenzial (`lightning_potential_lpi_jkg`, externer Abrufname `lpi_con_max` bis 30.11.2026, seit 16.12.2026 `LPI_CON_MAX` in der neuen DWD-Ablage (ADR-0138)) als Lückenfüller für alle europäischen Orte außerhalb von FR/Korsika (`fr_direct`) und DE/Alpen/Österreich (`de_direct`); meldet seit #3879 einen Totalausfall wie `de_direct` und `fr_direct` (ADR-0140; eine Vertretung für `eu_direct` gibt es nicht, der Bericht nennt dann „Gewitterdaten fehlen“); kein Hagel-Signal (ICON-EU liefert kein Pendant zu `grau_gsp`, beabsichtigt). Seit #1531 zusätzlich `cape_ml_jkg` und `convective_inhibition_jkg` (Rohgrößen, keine Einstufung); `cape_con` wird providerintern mitabgerufen, bekommt aber bewusst **kein** eigenes Modellfeld. Gewitter-Zuständigkeit läuft über die eigene Tabelle, s. u. — Catch-all, letzte Zeile. |
| `brightsky` | DWD-Daten via BrightSky — genutzt im Radar-Pfad (`src/services/radar_service.py`); liefert nur Niederschlag, die Konvektion (Gewitter/Hagel) kommt seit #2464 aus einem Open-Meteo-Sidecar (ICON-D2, Code 95/96/99), bei Sidecar-Ausfall `convective_checked=False` (ADR-0018) |
| ~~`radar_dpc`~~ | **Seit #1648 ersatzlos entfernt** (2026-08-11). Der Radar-Nowcast Italien lief über die Protezione Civile und lieferte strukturell immer nur eine Vergangenheits-Momentaufnahme, die `_derive_result` nie ins Nowcast-Fenster ließ. Der Italien-Zweig läuft jetzt direkt auf ARPAE ICON-2I (Open-Meteo, kein eigener Provider). **Nicht zu verwechseln** mit der amtlichen DPC-Warnquelle `DpcSource` (`src/services/official_alerts/dpc.py`, Issue #1427) — die bleibt unverändert in Betrieb und war nie Teil dieser Tabelle (s.u.). |
| `fixture` | Offline-Testmodus: aktiv wenn `GZ_TEST_FIXTURE_DIR` gesetzt (#346) — bedient `openmeteo`-Anfragen aus versionierten Fixtures |

**Wegpunkt-Höhe (Issue #1991, ADR-0058):** nur Open-Meteo (alle Endpunkte außer der
Luftqualität/CAMS-Anfrage) nimmt den Wegpunkt-`elevation_m` als Anfrage-Parameter entgegen. Die
Direktanbieter `de_direct` (DWD-GRIB2), `eu_direct` (DWD-EU), `geosphere` (Zeitreihen/INCA) und
`fr_direct` (MeteoFrance-WCS) kennen keinen Höhenparameter — praktisch folgenlos, da diese vier im
Regelbetrieb nur Gewitter-/Schneesignale liefern, keine Temperatur; die Asymmetrie greift nur beim
in ADR-0018 bereits abgesicherten Cross-Provider-Totalausfall.

Amtliche Warnquellen (`official_alerts`-Registry: GeoSphere, **DWD direkt** (`dwd_cap`, Deutschland, seit 2026-12-13, #3842, ADR-0137), MeteoAlarm (IT/AT/CH/NO/SE/FI/ES, seit #1442 S3a auch PT/NL/PL; DE nicht mehr; BE und UK bewusst noch nicht),
DPC, Vigilance, Météo des forêts, Massiv-Sperren, Lawinen-Lagebericht avalanche.report
(EAWS-Stufen 1–5, #1441, ADR-0089), SLF-Lawinenlagebericht Schweiz (`slf_bulletin`,
aws.slf.ch/CAAML, #1441 S3, ADR-0091)) sind **nicht** Teil dieser Tabelle —
sie sind kein Wetter-Provider im Sinne von `get_provider()`, sondern ein eigenständiges,
länderneutrales Warnungs-System. Details: `docs/features/epic-1073-alerts-at-it.md`
(AT/IT) sowie Issue #1681 (DE bis 2026-12-13, `docs/specs/modules/feat_1681_meteoalarm_de.md`, abgelöst).

**Deutschland (seit 2026-12-13, #3842, ADR-0137):** Amtliche Warnungen kommen direkt vom DWD
(Open Data, CAP-ZIP `DISTRICT_DWD_STAT`, Quelle `DwdCapSource` in `src/services/official_alerts/dwd_cap.py`,
Journal-Dienst `dwd_cap:DE`). Grund: der MeteoAlarm-Feed Deutschland (rund 12 MB, bis 45 s, HTTP 500
am 12./13.12.) war nicht verlässlich; der DWD-Weg ist rund 0,8 MB und ~0,2 s. MeteoAlarm bleibt für
alle anderen Länder. Stufe und Gefahrenart werden aus DWD-Severity und Ereigniscode `II` nach einer
festen Regeltabelle abgeleitet; unbekannte Codes gehen ins Drift-Journal. Anzeige-Herkunft „DWD“.
Warnzellen außerhalb der eingecheckten Zonenkarte (Küsten `501…` und Binnenseen `2…` ausgenommen) gehen
als `unknown_warncell` ins Drift-Journal; die Live-Probe vor dem Staging-Gang prüft den Gesamtfeed auf
dieselbe Weise (`dwd_cap.unknown_cells`, Details `docs/reference/gates_und_ratschen.md`, #3852).
Der tote DE-Zweig in `meteoalarm_feed.py` wird mit Folge-Issue #3843 zurückgebaut.

## 🔴 Abrufnamen IMMER gegen das Angebot des Dienstes prüfen (Lehre aus #1457, 2026-08-03)

**Bevor** eine neue Wettergröße angebunden wird — S2b (DWD), S2c, #1474, #1475 —
gilt: den Namen, unter dem sie abgerufen wird, gegen die Auskunftsschnittstelle des
Zielsystems prüfen (`GetCapabilities` bei WCS, Verzeichnislisting bei `opendata.dwd.de`).

Grund: Die Namen in der Konzept-Tabelle von #1419 (`lpi`, `lpi_con_max`, `grau_gsp`,
`cape_ml`, `DIAG_GRELE`, `LITOTA3`) sind **Kurzformen aus der Fachliteratur, keine
Abrufnamen**. Météo-France führt seine 46 Größen ausschließlich unter ausgeschriebenen
Namen. Die Kurzform `LITOTA3` stand bis `c33e7b28` im Code — sie kommt im Angebot des
Dienstes **0-mal** vor, jeder Abruf endete in 404, und weil fail-soft korrekt griff,
blieb das Feld **lautlos** leer. 24 grüne Tests haben es nicht bemerkt: Sie lesen eine
aufgezeichnete Datei, der Name steckt im **Abruf**pfad, nicht im **Lese**pfad.

**`lpi_con_max` (ICON-EU, #1457 S2c): VERIFIZIERT.** Live-Test gegen den echten
Verzeichnislisting-Dienst (`opendata.dwd.de`) bestanden — unter
`.../icon-eu/grib/<HH>/` (alte Ablage, bis 30.11.2026) existierte der Ordner `lpi_con_max` tatsächlich (vorher als
unverifizierte Konzept-Kurzform geführt). Seit 16.12.2026 (#3878) liegt die Größe in der neuen Ablage unter
`.../icon-eu/p/LPI_CON_MAX/r/…` (Abruf mit 200 geprüft, ADR-0138).

Dieselbe Prüfung hat nebenbei geklärt, dass Hagel regulär verfügbar ist
(`HAIL__GROUND_OR_WATER_SURFACE`, `GRAUPEL__GROUND_OR_WATER_SURFACE`) — die als
ungeklärt geführte Kurzform `DIAG_GRELE` existiert dort ebenfalls nicht (#1475).

**`HAIL__GROUND_OR_WATER_SURFACE` (Météo-France WCS, #1507 S5c): VERIFIZIERT.**
Live-Test `tests/tdd/test_hail_coverage_name_live.py` gegen die echte
`GetCapabilities`-Antwort bestanden (2026-09-20); `DescribeCoverage` bestätigt
`<ows:Title>Total hail precipitation</ows:Title>`, uom `kg kg-1` (Massenanteil).
**Bewusst NICHT** `GRAUPEL__GROUND_OR_WATER_SURFACE` verwendet — der Dienst führt
diesen Namen ebenfalls, aber als `Total graupel precipitation`, eine andere
Niederschlagsform.

Für Météo-France erledigt das ab jetzt automatisch der Live-Test
`tests/tdd/test_thunder_coverage_name_live.py` (Marker `live`): Er liest den Namen
**aus dem Produktivcode** und prüft ihn gegen `GetCapabilities`. **S2b braucht ein
Gegenstück für den DWD** — sonst wiederholt sich der Fehler dort.

## Gewitter-Stufen: EINE Fusion, je Signal eine eigene Schwellentabelle (#1474)

Seit #1474 ist die Gewitter-**Stärke** vierstufig — **kein · leicht · mittel · hoch**
(`ThunderLevel`, `NONE/LOW/MED/HIGH`). Sie entsteht **nicht** mehr aus einem einzigen
Wettercode, sondern aus allen vorhandenen Signalen: `output/metric_format.py::thunder_level_from_signals()`
übersetzt **jedes Signal einzeln** über seine **eigene** Schwellentabelle und nimmt dann
das schärfste vorhandene Ergebnis (`max_thunder()`).

| Signal | leicht | mittel | hoch | Gebiet | Quelle der Schwellen |
|---|---|---|---|---|---|
| Blitzdichte `lightning_density_per_km2_3h` | > 0,003 | ≥ 0,015 | ≥ 0,075 | FR/Korsika | ECMWF Forecast User Guide 8.1.13 (0,1 bzw. 0,5 Blitze/100 km²/h über 3 h) — 🔴 **die oberste Grenze ist NICHT publiziert**, dokumentierte Fortschreibung |
| Gewitterenergie `cape_jkg` | **je Modell × Gebiet** (300–850) | — **deckelt** | — | überall, wo die Herkunft bekannt ist | ✅ **geeicht seit #1592** (ADR-0048): `CAPE_THRESHOLDS_JKG` in `src/app/model_registry.py`, 95. Perzentil der Modellklimatologie einer Konvektionssaison (April–September), mindestens 300 J/kg |
| Wettercode (WMO 95/96/99) | — | — | ✓ | überall | unverändert |
| **DWD-Blitzpotenzial** `lightning_potential_lpi_jkg` — **DE_ALPEN (ICON-D2)** | **≥ 1** | **≥ 30** | **≥ 50** | DE/Alpen/AT (`de_direct`) | ✅ **geeicht seit #1679** (Muster analog ADR-0048): `LPI_THRESHOLDS_JKG["DE_ALPEN"]` in `src/app/model_registry.py` — Bína et al., Atmospheric Research 2022 / ASR Copernicus 2022 (COSMO-D2, dieselbe Modellfamilie wie ICON-D2): „skilful forecast … for LPI thresholds 30, 40 and 50 J/kg", Nachweisschwelle 1 J/kg. Alle drei Werte belegt |
| **DWD-Blitzpotenzial** `lightning_potential_lpi_jkg` — **EU_REST (ICON-EU)** | **≥ 5** | **≥ 20** | **≥ 50** | Rest-Europa (`eu_direct`) | ⚠️ **Interim seit #1474c, durch #1679 bewusst unverändert**: `LPI_THRESHOLDS_JKG["EU_REST"]`. 5 J/kg = betrieblicher DWD-Schwellenwert (Blitz-ja/nein), 50 J/kg = oberes Ende der publizierten Verifikationsspanne (~90 % Blitzwahrscheinlichkeit) — [ASR 19, 29 (2022)](https://asr.copernicus.org/articles/19/29/2022/), [DWD ICON-Bericht 2022/10](https://www.dwd.de/EN/ourservices/reports_on_icon/pdf_einzelbaende/2022_10.pdf). 🔴 20 J/kg ("leicht"→"mittel") weiterhin NICHT publiziert, interpoliert (PO-freigegeben 2026-08-04) — eigene Eichung erst mit #1678 |

✅ **Die LPI-Leiter folgt seit #2263 der liefernden Quelle, nicht dem Gebiet der Koordinate
(ADR-0065).** Die Spalte „Gebiet" oben beschreibt nur den Normalfall ohne Vertretung. Springt bei
Ausfall der Primärquelle die benannte Vertretung ein (`de_direct → eu_direct`, `fr_direct →
eu_direct`, ADR-0047), wird ihr Wert gegen die für SIE kalibrierte Leiter bewertet — nicht gegen
die Leiter des ursprünglich zuständigen Gebiets. `app.model_registry.lpi_schluessel_fuer_quelle()`
übersetzt die tatsächlich liefernde Quelle in den Tabellenschlüssel (`de_direct`→`DE_ALPEN`,
`eu_direct`→`EU_REST`, `fr_direct`→kein Schlüssel). Vorher verpuffte das Vertretungssignal für
FR/Korsika vollständig und wurde für DE_ALPEN fälschlich zu HIGH statt MED eskaliert.

🔴 **CAPE deckelt bei „leicht" und eskaliert nie.** Es misst *verfügbare Energie*, kein
Ereignis — ohne Auslöser passiert trotz hoher Werte nichts. „mittel"/„hoch" bleiben
Signalen vorbehalten, die tatsächliche Blitzaktivität vorhersagen. CAPE ist zugleich die
einzige Größe, die „leicht" **außerhalb Frankreichs** überhaupt erreichbar macht.

🔴 **Seit ADR-0064 (#2176) verlässt „leicht" die nutzersichtbare Gewitterleiter.** In keinem
Kanal erscheint für `LOW` noch eine Gewitter-Ereignisbehauptung; statt „Gewitter möglich"
steht eine Luftmassen-Aussage mit dem CAPE-Wert (außer bei Blitzdichte-/Blitzpotenzial-/
Wettercode-Anteil, dann bleibt der tatsächliche Signal-Träger sichtbar). Die vierstufige
Leiter `kein/möglich/wahrscheinlich/akut` beginnt seither bei `MED`. Das Enum `ThunderLevel`
und die Fusionslogik dieses Abschnitts sind davon unberührt — reine Darstellungsänderung.

🔴 **Die CAPE-Schwelle ist modellabhängig — eine Zahl für alle Quellen war ein Fehler
(#1592, ADR-0048).** CAPE ist ein modellabhängiges Konstrukt, kein Messwert: ICON liefert
Mixed-Layer, Météo-France Most-Unstable, GFS Surface-Based. Die frühere feste Grenze von
1000 J/kg löste in Frankreich (AROME) in **0 %** aller Stunden aus und bei ECMWF in **65 %**
— auf dem GR20 war das Signal damit strukturell stumm. Gültige Werte (Stand 2026-08-08):

| Modell | FR/Korsika | DE/Alpen | Rest-Europa |
|---|---|---|---|
| `meteofrance_arome` | 300 | 380 | 310 |
| `icon_d2` | *keine Abdeckung* | 300 | — |
| `icon_eu` | 850 | 360 | 300 |
| `ecmwf_ifs04` | 710 | 650 | 420 |

**Ist die Modell-Herkunft unbekannt, trägt CAPE KEIN Signal bei** — auch kein
`ThunderLevel.NONE`. „Keine Aussage" ist nicht „geprüft, unauffällig". Betroffen sind
dauerhaft der Ortsvergleich (`model="aggregate"`) und der Schnappschuss-Reload
(`model="snapshot"`), die strukturell keine Herkunft führen.

✅ **Fusion, RiskEngine und Δ-Alarme sind inzwischen alle umgestellt** (Vollzugsvermerk in
ADR-0048). Der RiskEngine-Pfad (`risk_engine.py`) zählte CAPE bis Scheibe C2 ein zweites Mal
gegen die feste, unbelegte 1000/2000 — obendrauf zur bereits gedeckelten Fusion; diese zweite
Regel ist gestrichen, die Deckelung auf „leicht" wirkt jetzt ungestört. Die Δ-Alarm-Schwellen
(`weather_change_detection.py`, `alert_preset.py`) rechneten bis Scheibe C3 die nominale
Empfindlichkeitsstufe (1200/600/200, ADR-0043) unverändert gegen jedes Modell; sie übersetzen
die Stufe seither in dieselbe Modellwelt wie die Fusion
(`wirksame Δ-Schwelle = nominale Stufe × cape_threshold_jkg(modell, gebiet) / 1000`). Beide
Scheiben unter #1592.

✅ **Modellwechsel zwischen zwei Läufen unterdrückt den CAPE-Änderungsalarm (#1601).** Die
Modellwelt-Umrechnung oben setzt voraus, dass Alt- und Neu-Wert aus derselben Modellwelt
stammen. Stimmen `cape_model_id` von altem und neuem Stand nicht überein (`None` auf der
Alt-Seite zählt als Abweichung), entsteht **kein** Alarm — sonst würde ein reiner
Modellwechsel (z. B. AROME→ICON beim Open-Meteo-Fallback) als Wetteränderung gemeldet, obwohl
sich am Wetter nichts geändert hat. Guard sitzt in `weather_change_detection.py`, wirkt über
`DeviationAlertEngine` auf Trip- und Ortsvergleich-Alarme gleichermaßen.

**Für jede weitere Quelle (z. B. Hagel, S5/#1475):** Eine neue Größe dockt mit **einer
Tabellenzeile** an — Provider füllt nur Felder, die Einstufung liest nur Felder (Konzept
#1419 Abschnitt 5), wie beim Blitzpotenzial in #1474c geschehen. **Keine eigene
Gewitter-Einstufung im Provider bauen.**

✅ **Hagel (#1475 S5a): LIVE, aber KEIN Fusionssignal.** Anders als Blitzdichte/CAPE/
Wettercode/Blitzpotenzial dockt Hagel **nicht** als fünfte Zeile an diese Tabelle an —
es ist ein eigenständiges, rein deskriptives Kennzeichen (`hail_flag: Optional[bool]`,
`True`=ja/`None`=unbekannt) neben `thunder_level`, nicht Teil von `max_thunder()`. S5a
liest ausschließlich den bereits vorhandenen `wmo_code` (96/99 → `True`). **S5c
(Météo-France, `hail_potential_mf`) ist seit #1507 LIVE** — ebenfalls ein reiner,
unverbundener Rohwert ohne Kombination mit `hail_flag` (Known Limitation, s.
`docs/specs/modules/feat_1507_s5c_hagel_mf_fr.md`). Offen bleibt nur noch S5b (DWD
`grau_gsp`, `status:deferred`, #1506). Details:
`docs/specs/modules/feat_1475_s5a_hagel_wmo_flag.md`.

**`None` ≠ `NONE`:** Liegt **kein** Signal vor, liefert die Fusion `None` („keine
Aussage"). `ThunderLevel.NONE` bedeutet „mindestens ein Signal geprüft, unauffällig".
Leer darf nie als Entwarnung gelesen werden.

🔴 **Die Zuordnung Stufe→Zahl/Text NIE lokal nachbauen.** Über vier Prüfrunden kamen
**neun** solcher Kopien ans Licht — drei mit Absturz (Briefing-Versand, Telegram
`/glance`, Telegram-Tagesleiste), drei mit falscher Aussage (u.a. „leicht" → „Starkes
Gewitter erwartet"). Kanonische Quellen sind ausschließlich `thunder_ordinal()`,
`thunder_label_value()` und `THUNDER_LABEL_DE` (`output/metric_format.py`), für den
Ortsvergleich-Editor `compare_metric_catalog.py::ordinalLabels`. Wächter dagegen: #1480.

**Zweite Achse, seit #1983 intern befüllt, weiterhin kein Nutzer-Renderer:**
`thunder_probability_pct` (0–100 %) liegt im Datenmodell und wird im Trip-Briefing-Pfad seit
Issue #1983 (2026-09-19, ADR-0073) aus dem Open-Meteo-Ensemble befüllt (Anteil der Member mit
Gewittercode). Sie erscheint aber **weiterhin in keiner Ausgabe als Zahl** — der Wert wirkt nur
als fünftes Fusionssignal `modelllauf` auf `thunder_level` (≥ 60 % hebt, < 10 % dämpft die
übrigen vier Signale um eine Stufe). Details: ADR-0073, Spec
`docs/specs/modules/feat_1983_gewitter_modelllauf_mehrheit.md`.

## Gewitter-Zuständigkeit: eigene Tabelle, getrennt von der Grundvorhersage (#1457 S2a)

Seit #1457 S2a gibt es **zwei** Zuständigkeitstabellen, und das ist Absicht:

| Tabelle | Zweck | Datei |
|---|---|---|
| `region_routing.direct_provider_for` | Zuständigkeit für die **Grundvorhersage** (Temperatur/Wind/Schnee) im Cross-Provider-Fallback | `src/providers/region_routing.py` |
| `thunder_routing.thunder_provider_for` | Zuständigkeit für **Gewittersignale** (`lightning_density_per_km2_3h`, `lightning_potential_lpi_jkg`, `hail_potential_grau_gsp`, `hail_potential_mf`) | `src/providers/thunder_routing.py` |

Grund für die Trennung: Die Zuständigkeit ist **größenabhängig** — ein Dienst
kann für Temperatur/Wind/Schnee die beste Quelle sein und trotzdem kein
Gewittersignal führen. Konkreter Zielfall (S2b): Österreich bekommt Schnee/
Temperatur von GeoSphere (`at_direct`), Gewitter aber vom DWD, weil GeoSphere
kein Blitzsignal liefert — beide Tabellen zeigen für denselben Ort dann auf
**verschiedene** Quellen. Verwandtes Muster: ADR-0041 (Zuständigkeit einer
Warn-Quelle wird nach Endpunkt-Art bestimmt).

Der Anschluss ans Datenmodell (`providers/thunder_enrichment.py::enrich_thunder`)
liegt im **regulären** Rückgabeweg von `OpenMeteoProvider.fetch_forecast`
(nicht nur im Totalausfall-Fall) und kennt keinen Providernamen — er schlägt
nur in `thunder_routing.py` nach und ruft das optionale Protokoll
`ThunderSignalProvider` (`src/providers/base.py`). Ein neuer Dienst wird
wirksam, indem er das Protokoll erfüllt und eine Zeile in `thunder_routing.py`
bekommt; die Anreicherungsstelle wird dabei nie angefasst. Heute trägt die
Tabelle drei Provider ein, first-match-wins: `fr_direct` (Frankreich/Korsika, S2a),
`de_direct` (Deutschland/Alpen/Österreich, S2b) und als **letzte, alles treffende
Catch-all-Zeile** `eu_direct` (DWD ICON-EU, ~6,5 km, S2c — Lückenfüller für den Rest
Europas, kein Hagel-Signal). Die Reihenfolge ist tragend: Stünde `EU_REST` vor FR/
DE_ALPEN, verschluckte sie beide bereits produktiven Gebiete (first-match-wins). Damit
ist die Landkarte der Gewittersignal-Beschaffung aus #1419 Schritt S2 vollständig
(#1457). Fehlt ein Wert, bleibt das Feld `None` — „keine Aussage" ist nicht „keine
Gefahr".

**Vertretung bei echtem Ausfall (#1492 S2a, ADR-0047).** Neben der obigen
Primärauswahl existiert eine **zweite, getrennte** Tabelle
`thunder_routing.thunder_vertretung_for`: `de_direct → eu_direct`,
`fr_direct → eu_direct`, `eu_direct → keine`. Sie greift **ausschließlich**, wenn
alle tatsächlich versuchten Abrufe an Verbindungsfehlern scheiterten
(`ThunderSourceUnavailableError`) — eine erfolgreiche, aber leere Antwort
(Gitterrand, kein Gewitter) löst sie nicht aus. Die first-match-wins-Reihenfolge
der Primärauswahl bleibt davon **unangetastet**; „Die Reihenfolge ist tragend"
gilt unverändert. Der Ersatzwert landet strukturell im Feld der *Ersatzquelle*,
nie in dem der Primärquelle — bei `fr_direct → eu_direct` wechselt damit die
Messgröße von Blitz**dichte** auf Blitz**potenzial** (verschiedene Skalen, je
eigene Schwellentabelle).

**Mehrere Quellen je Gebiet, additiv (#1758, ADR-0057).** `_REGIONS` bleibt
first-match-wins für die **primäre** Zuständigkeit (`thunder_provider_for`,
unverändert), trägt aber seit #1758 pro Zeile zusätzlich `zusatzquellen:
tuple`. `DE_ALPEN` (inkl. Österreich) trägt `("geosphere",)` — GeoSphere
(AROME, 2,5 km) liefert dort **zusätzlich** zum DWD `cape`/`cin` als zweites,
unabhängiges Konvektionssignal (eigene Felder `cape_geosphere_jkg`/
`convective_inhibition_geosphere_jkg`, s. `docs/reference/api_contract.md`).
Die neue Funktion `thunder_providers_for(lat, lon) -> tuple[str, ...]`
liefert **alle** zuständigen Quellen; sie baut auf `thunder_provider_for()`
auf und ergänzt Zusatzquellen nur, wenn die Primärquelle nicht von außen
überschrieben wurde (Regressionsschutz für Bestandsaufrufer). Zusatzquellen
bekommen **keinen** Vertretungs-Eintrag (fail-soft, bleiben bei Ausfall
einfach leer) und werden **immer** versucht, sobald sie zuständig sind — der
Fill-only-Wächter in `thunder_enrichment.py` gilt seit #1758 nur noch für
die Primärquelle je Gebiet, sonst käme eine Zusatzquelle nie zum Zug, sobald
die Primärquelle geliefert hat.

**Zusatzquelle gilt nur im EIGENEN Modellgitter, eigenes Zeitbudget (#1758
AC-12/AC-13, Nachbesserung nach initialem GREEN).** Das AROME-Gitter von
GeoSphere (`geosphere.AROME_BOUNDS`, gemessen `bbox = [42.981, 5.498,
51.819, 22.102]`) ist ERHEBLICH kleiner als das `DE_ALPEN`-Rechteck
(43.17–58.09 lat) — Hamburg/Berlin liegen in `DE_ALPEN`, aber außerhalb des
AROME-Gitters. `thunder_providers_for()` prüft deshalb für jede Zusatzquelle
zusätzlich `geosphere.arome_grid_covers(lat, lon)` (Muster
`snowgrid_covers()`), sonst würde außerhalb des Gitters bei jedem Lauf ein
garantiert scheiternder HTTP-400-Abruf entstehen. Der GeoSphere-Zusatzabruf
läuft zudem bewusst OHNE den Retry-Mechanismus der Grundvorhersage (bis zu 5
Versuche, Backoff bis 60s würde ein knappes Budget sprengen) und mit einem
eigenen, kurzen Timeout (`geosphere.THUNDER_FETCH_TIMEOUT_SECONDS`, 3s —
echte Antwortzeit gegen den Produktiv-Endpunkt gemessen 2026-08-18:
~0,25–0,29s, s. ADR-0057) — das Projekt hat bereits bestehende
Timeout-Probleme (#1839, #1539), ein zusätzlicher, fail-soft gedachter
Abruf darf die Gesamtlaufzeit nicht in deren Nähe schieben.

**Schneehöhen-Zusatzabruf: Frist 5 s, Pause 60 s (#3874).** Holt Open-Meteo die
Grundvorhersage, kommt die Schneehöhe im SNOWGRID-Gebiet über
`GeoSphereProvider.fetch_snowgrid_zusatz` mit eigenem Budget von 5 s. Nach einem
Dienstausfall (5xx, Zeitüberschreitung, Verbindungsfehler; nicht bei 4xx/429) wird der
Dienst 60 s lang je Prozess nicht mehr gefragt, das Journal zeigt dann `snowgrid` /
`unavailable` mit Detail `pause_nach_ausfall`. Die GeoSphere-Grundvorhersage
(`fetch_combined`) behält ihre Serienfrist von 180 s und kennt die Pause nicht.

Jede Vertretung wird markiert (`ForecastMeta.fallback_model` /
`fallback_reason="thunder_source_unavailable"` / `fallback_metrics`) und **seit
#1492 S2b im Briefing angezeigt** — E-Mail (Vollversion + Kompakt) und
Telegram-Langform, in Klartext („Gewitterdaten von Ersatzquelle: DWD Europa
(gröbere Auflösung)"), Formulierung zentral in
`src/output/renderers/fallback_notice.py`. ⚠️ `fallback_model` überschreibt
einen bereits vorhandenen Grundvorhersage-Fallback (#1115) **nicht**
(Merge-Schutz) — wer eine Gewitter-Vertretung zuverlässig erkennen will, prüft
`fallback_metrics` auf die Gewitter-Feldnamen, nicht den Modellnamen.

**Auch bei Totalausfall von Open-Meteo (#3892).** Liefert ein Direktanbieter die
Grundvorhersage, läuft derselbe Gewitter-Anschluss samt Vertretung, Journalzeile und
Hinweis „Gewitterdaten fehlen". Hat der Direktanbieter die Gewittersignale schon selbst
geliefert (`fr_direct`), verhindert der Füll-Wächter einen zweiten Abruf.

**Teilausfall einzelner Stunden (#3909, seit 2026-12-18).** Fehlt der Gewitterwert nur für einzelne Stunden (Abruffehler oder leeres Zeitbudget), bucht das Journal für diesen Pfad `partial` statt `ok`, genau eine Zeile je Störung und Quelle. `partial` zählt im Wächter als Erfolg (`last_success_at`, `failing_since`) und löst keinen Alarm aus; ein Totalausfall bleibt `unavailable`. Die betroffenen Stunden tragen `thunder_gap` (Darstellung siehe `renderer_email_spec.md`). Maske/Gitter und Modellreichweite zählen nie als Lücke (ADR-0140/0141). Spec: `docs/specs/modules/feat_3909_gewitter_teilausfall_kennzeichnen.md`.

## Kontingent-Regeln (Open-Meteo)

Der Radar-Pfad dominiert den API-Verbrauch (#1329): geteilter Forecast-Cache +
Budget-/Prioritätssteuerung sind aktiv. Bei Änderungen an Abruf-Pfaden immer
den Kontingent-Effekt mitdenken; Verbrauchslog: `openmeteo_calls.jsonl`
(erfasst den Radar-Pfad NICHT; rotiert ab 8 MiB nach `.1`, Auswertung liest beide Generationen, #2883).

**Gemessene Lastspitze zu `:00`/`:30` (#1628, 9-Tage-Fenster 2026-08-01 bis
08-09):** Radar-Fehlschläge kommen ausschließlich als HTTP 503 mit
Open-Meteos eigenem Antworttext `{"error":true,"reason":"The service is
overloaded"}` — **kein einziger HTTP 429** im gesamten Fenster, das schließt
die eigene Kontingent-Bremse als Ursache aus. Die Fehlerquote häuft sich
scharf auf die Minuten `:00`/`:30` (~60 %) gegenüber `:15`/`:45` (~3 %), bei
gleichmäßig verteilter Anfragezahl über alle vier Zeitpunkte — also eine
externe, zyklische Lastspitze bei Open-Meteo, kein Zählartefakt. Als
Betriebsmaßnahme laufen die beiden Radar-Cron-Jobs (`radar_alert_checks`,
`compare_radar_alert_checks`, `internal/scheduler/scheduler.go`) seither auf
`7,22,37,52 * * * *` statt `*/15 * * * *` — versetzt zu den gemessenen
Spitzenminuten. **Seit #2261 A-2 S2 (ADR-0082):** Takt 5 Minuten,
`3-58/5 * * * *` (Minuten 3, 8, … 58, 3 Minuten Abstand zu :00/:30) mit
Radar-Budget 240/270/600 s. Alle übrigen Scheduler-Jobs bleiben unverändert. **Der
Versatz umgeht die Lastspitze, er behebt sie nicht** — die Restfehlerquote
(~3 %) bleibt bestehen; dafür sorgt `NowcastResult.data_unavailable`
(`src/services/radar_service.py`), das einen echten Abruf-Fehlschlag von
"echt geprüft, trocken" unterscheidet, siehe
`docs/specs/modules/fix_1628_nowcast_datenluecke.md`.

**Ensemble-Abrufe (`ensemble-api.open-meteo.com`, #3834, 2026-12-12):** Der Ensemble-Abruf
(`OpenMeteoProvider._fetch_ensemble_spread`, Spread und Gewitteranteil) läuft über den
In-Prozess-Cache `src/providers/ensemble_cache.py`. Schlüssel: Host, Punkt auf 3 Dezimalen,
gerundete Höhe, Datumsfenster; Erfolg 3 h, leer oder Fehler 10 min, höchstens 256 Einträge.
Gleichzeitige Abrufe desselben Schlüssels gehen als ein Netzaufruf (Single-Flight). Bei 429
pausiert der Abruf: Body mit „Daily“ bis 00:00 UTC, sonst 15 min. Die Pause liegt in
`<Datenwurzel>/diagnostics/ensemble_pause.json` (beschädigte Datei = keine Pause, fail-open)
und erzeugt genau einen `enrichment_health`-Eintrag (Pfad `ensemble`, Ausgang
`self_throttled`, Detail `429_daily` bzw. `429_short`) beim Eintritt. Während der Pause
liefert der Abruf `{}`, der Spread fehlt still. Die Freigabe des Hosts für Staging (#3348)
bleibt bestehen. Kontingent-Hintergrund: Abschnitt „Kontingent-Regeln (Open-Meteo)“.

**Modellende-Ergänzung (ADR-0141, #3901):** Ein zusätzlicher Forecast-Abruf je Ort und Abruf entsteht nur, wenn das Erstmodell vor dem Ende des Abrufzeitraums endet; ein Abruf je Kandidatenmodell, unter der gemeinsamen Frist `deadline_at`. Reicht das Erstmodell bis zum Ende, kein Zusatzabruf.
Für den Trip-Ausblick (Etappen-Trend, Gewitter-Fallback, Issue #3904) endet der Abrufzeitraum erst an der Ortsmitternacht des Ankunftstags (`ergaenzen_bis`); bis dahin fehlende Stunden kommen aus dem nächsten Modell, auch wenn die Ankunft früher liegt. Der Nachtzusatz zeigt so ein Gewitter nach dem Modellende. Etappenwerte, Aufrufer ohne `ergaenzen_bis` und die Abrufzahl ohne Modellende-Lücke bleiben unverändert.
Die Ausblickzeile (`trend_zeile`) zeigt nur Stunden des Ortskalendertags der Etappe (#3918, 2026-12-25): In Zonen westlich von UTC reicht der Abruf in den Ortsvortag und Ortsfolgetag, deren Stunden fließen nicht mehr in Gewitter, Regen, Wind oder Böen dieser Zeile ein. Ohne Startzeit des Segments bleibt die Zeile ungefiltert.

**Blitzpotenzial-Verlängerung hinter der Primärquelle (ADR-0142, #3908):** Eigene Zuständigkeitstabelle `thunder_routing.thunder_verlaengerung_for` (`_VERLAENGERUNG`): `de_direct → eu_direct`, `fr_direct → eu_direct`, `eu_direct → eu_direct`. Sie greift nur für `lpi_con_max` hinter der letzten Stunde mit Leitfeld-Wert (0,0 zählt) bzw. hinter `thunder_gap`, nie mitten in der Reihe und nicht bei Totalausfall (`thunder_unavailable`, dort gilt ADR-0047). Abruf: jüngster Hauptlauf ≤ jetzt − 6 h, Raster stündlich bis +48, 3 h bis +78, 6 h bis +120; eigenes Budget 40 s. Herkunft je Stunde in `ForecastMeta.extension_lpi_hours`; die verlängerten Stunden nutzen die LPI-Leiter von EU_REST.

## Kontingent-Regeln (Météo-France)

Rate-Limit **100 Anfragen/Minute pro API und pro Benutzerkonto** (seit Januar
2026, vorher 50/min; bei Überschreitung HTTP 429) — vom PO 2026-08-02 aus dem
Météo-France-Portal bestätigt. Wir haben genau **ein** Konto, das sich alle
Trips und Ortsvergleiche aller Nutzer teilen.

Für Gewittersignale (#1457 S2a) mildert ein geteilter Zwischenspeicher
`providers/thunder_window_cache.py` (Prozess-Singleton, Kachelgitter, TTL
600s, Deckel 48 Einträge/32 MiB) das Problem: Ein Abruf lädt ein Rechteck,
jeder weitere Ort darin wird daraus bedient — ein 8-Orte-Vergleich sinkt von
192 auf 24 Abrufe. Das hilft aber nur bei **Überlappung** innerhalb desselben
Gebiets; verstreute Nutzer (Korsika, Pyrenäen, Alpen gleichzeitig) addieren
sich weiterhin gebietsweise.

**Zwei bekannte Lücken:**
- Der Zwischenspeicher bündelt **gleichzeitige** Abrufe nicht — zwei Threads,
  die dieselbe Kachel anfordern, laden beide. Heute folgenlos, weil alle
  Aufrufer (Trip wie Ortsvergleich) sequentiell laufen; wird relevant, sobald
  der Alarm-Lauf parallelisiert wird. Noch nicht gebaut.
- Es fehlt weiterhin eine **aktive Drosselung**, die Abrufe je Minute zählt
  und wartet (Muster: `telegram.py` Sende-Drossel), statt auf Einhaltung zu
  hoffen. **Behoben ist nur die Sichtbarkeit (#1993, 2026-09-16):** ein HTTP
  429 auf einen Blitzdichte-Abruf erzeugt jetzt eine eigene Log-Meldung
  („gedrosselt (429) — Meteo-France-Limit erreicht", `meteofrance.py`) statt
  der generischen „nicht abrufbar" — im Betrieb von echtem Datenausfall
  unterscheidbar. Der Abruf wird dabei weiterhin nicht wiederholt und nicht
  aktiv gedrosselt.

## Historie

- MET Norway / MOSMIX (MVP-Auswahlmodell mit Distanz-/Höhen-Gate): entfernt,
  siehe ADR-0002 (superseded) und Git-Historie dieses Dokuments.
- Metrik-Mapping der Provider: steht im jeweiligen Provider-Modul
  (`src/providers/*.py`), nicht mehr in separater Prosa-Referenz.
- 2026-12-25 (#3941): Schneefallgrenze kommt im Normalbetrieb aus Open-Meteo `snowfall_height`
  (ICON-Rückgriff), nicht mehr fest `None`; GeoSphere nur noch beim Totalausfall.
