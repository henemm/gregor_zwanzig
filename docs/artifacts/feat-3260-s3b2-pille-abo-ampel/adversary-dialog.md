# Adversary Dialog — feat-3260-s3b2-pille-abo-ampel
Spec: docs/specs/modules/feat_3260_s3b2_pille_abo_ampel.md
Datum: 2026-12-04 06:11

## Checkliste
- [x] **Input:** Trip eines Nutzers mit Abo-Ampel (Vorlage oder eigene Schwellen), Etappe mit Wetterbasis, gewähltes E-Mail-Briefing mit Metrikauswahl.
- [x] **Output:** `risk` je Etappe aus `green|yellow|orange|red` (oder fehlend ohne Wetterbasis), gleich der schlechtesten Farbe des Stunden-Risikopunkts, den das Briefing derselben Etappe zeigt. Unter Allgemein: Böen 46 km/h ergibt orange („Kritisch“), Böen-Orange-Grenze 50 ergibt gelb („Achten“), 85 % Bewölkung ergibt grün, Wind exakt 70 ergibt rot.
- [x] **Side effects:** Mail-Stundenpunkt: eine abgewählte Metrik oder ein fehlender Wert färbt nicht mehr (Korrektur). Wind exakt 70 unter Allgemein ist jetzt „Risiko“ statt „Achten“ (gewollt, das Briefing zeigt rot). Exposition eskaliert die Pille nicht mehr; SMS-`WE` unverändert. Kein Schema-, Daten- oder Speicherformat betroffen.
- [x] **AC-1:** Given ein Trip mit der Ampel „Allgemein“ und eine Etappe mit Böen von 46 km/h / When die Etappen-Pille berechnet wird / Then lautet die Stufe orange („Kritisch“), in derselben Farbe wie die Böen-Zelle im Briefing.
- [x] **AC-2:** Given ein Trip, dessen Ampel die Orange-Grenze für Böen auf 50 km/h setzt, und Böen von 46 km/h / When die Pille berechnet wird / Then lautet die Stufe gelb („Achten“).
- [x] **AC-3:** Given Etappen mit jeweils harmlosem, gelbem, orangem und rotem schlechtesten Stundenwert / When die Pille berechnet wird / Then liefert der Kern je genau eine der vier Stufen `green`, `yellow`, `orange`, `red`.
- [x] **AC-4:** Given zwei Nutzer mit verschiedenen Ampeln und gleicher Wetterlage / When für beide die Pille derselben Art von Etappe berechnet wird / Then bewertet jeder nach seiner eigenen Ampel und sieht keine Stufe des anderen.
- [x] **AC-5:** Given eine Etappe mit echtem Briefing / When Pille und Briefing verglichen werden / Then entspricht die Pille der schlechtesten Farbe der Stunden-Risikopunkte, die das Briefing für dieselbe Etappe zeigt.
- [x] **AC-6:** Given eine Vorlage mit niedrigen Wind-Schwellen, bei der die Windspalte abgewählt ist / When Pille und Mail-Stundenpunkt berechnet werden / Then wird die abgewählte Metrik nicht bewertet und färbt weder Pille noch Stundenpunkt (kein 0.0-Wert, auch nicht bei Temperatur-Paar-Eskalation).
- [x] **AC-7:** Given die Ampel „Allgemein“ und eine Etappe mit 85 % Bewölkung, sonst ruhig / When die Pille berechnet wird / Then lautet die Stufe grün („OK“).
- [x] **AC-8:** Given eine Etappe mit hoher Exposition und ruhigem Wetter / When die Pille berechnet wird / Then eskaliert die Exposition die Pille nicht, während der SMS-`WE`-Token der Etappe unverändert bleibt.
- [x] **AC-9:** Given die Ampel „Allgemein“ und Wind von genau 70 km/h / When die Pille berechnet wird / Then lautet die Stufe rot („Risiko“), wie das Briefing sie zeigt (bewusste Änderung gegenüber „Achten“).
- [x] **AC-10:** Given die Ratsche „Ein Katalog, eine Verarbeitung“ / When sie nach der Änderung läuft / Then ist die Ausnahmeliste (html.py-Funde) kleiner und `HOECHSTSTAND` niedriger als zuvor, und es entsteht kein neuer Fund.
- [x] **AC-11:** Given eine Etappe ohne Wetterbasis / When die Pille berechnet wird / Then erscheint sie ohne Stufe („—“) und nie als Falsch-Grün.

## Dialog

### Runde 1
**Adversary:**
Tests (benannte Dateien, 48 Dateien inkl. aller `_row_risk`/`stage_weather`/`mit_windrichtung`-Treffer): alle gruen, 1 Skip (`test_feat_3228_windrichtung_validatoren.py:270`, vorbestehend). Volle Ausgabe: `docs/artifacts/feat-3260-s3b2-pille-abo-ampel/adversary-test-output.txt`. Hinweis: die Aenderungen liegen im Worktree UNSTAGED (`git diff --cached --stat` leer), nicht staged.

Code gelesen: `zeilen_stufe` (Code reference: src/output/metric_format.py:317), `gewitter_stufe` (Code reference: src/output/metric_format.py:297), `mit_windrichtung` (Code reference: src/output/metric_format.py:285), Metrikmenge (Code reference: src/output/metric_format.py:280); Adapter (Code reference: src/output/renderers/email/html.py:166, Mapping :156); Re-Export (Code reference: src/output/renderers/email/helpers.py:731); Pille (Code reference: src/services/stage_weather.py:116, Briefing-Auswahl :98, Seitenkanal :135, Fenster :124).

Mutationen (String-Ersetzung, Sicherungskopie extern, nach jeder per `diff -q` identisch zurueck; `git diff --stat` identisch zum Vorzustand):
GEFANGEN: M1 None->0.0 in zeilen_stufe; M2 Paar-Eskalation aus; M3 Gewitter aus Worst; M4 Legacy-Schwelle 20->200; M5 Windrichtung aus zeilen_stufe (nur Mail-Test 3228 faengt); M5b Legacy >0 rot; M6 Briefing-Auswahl fest "morning"; M8 Maximum ueber Zeilen -> nur letzte; M11 Basis yellow statt green; M12 Adapter orange->yellow; M16 Re-Export entfernt; M19 Gewitter-Ampelband-Pfad; M20 Temperatur als Paar-Partner entfernt; M21 rain_probability raus; M22 visibility raus.
UNGEFANGEN (Suite gruen): M7 Windrichtungs-Seitenkanal der Pille entfernt; M9 Tagesfenster entfernt (0..24); M10 Bezug (`ampel_mit_bezug`) entfernt; M13 numerische Gewitter-Zellfaerbung in html.py auf None; M14 `row.enabled`-Pruefung in `_pillen_felder` entfernt; M15 None->0.0 in der Pillen-Zeile; M17 Anzeige-Zeitzone -> UTC.
Eigene Sonden (echter Briefing-Pfad als Referenz, Datei im Scratchpad): bei M7 weicht die Pille vom Briefing ab (Pille yellow, Briefing orange, Radtour, Sektor N, Wind 22 km/h) -> der Seitenkanal wirkt, ist aber ungeprueft; bei M9 (Daten um 01/02/22 Uhr UTC) Pille orange, Briefing green -> das Fenster wirkt, ist ungeprueft. M10 ist fuer die jetzige Metrikmenge aequivalent (Bezug wirkt nur auf `freezing_level`/`snowfall_limit`, die nicht in `_ZEILEN_METRIKEN` stehen). M17: Sonde (Rom, UTC 6/7) unterscheidet nicht, nicht belegt.

Finding:
  ID: F001
  Severity: MEDIUM
  Category: spec_violation
  Code reference: src/services/stage_weather.py:135
  Description: Windrichtungs-Seitenkanal `_wind_unerwuenscht_kmh` der Pille wird von keinem Test an der Pille geprueft (M7 bleibt gruen). Mit entferntem Kanal liefert die Pille yellow, das Briefing orange (Sonde).
  Spec requirement: AC-5 — Pille == schlechteste Farbe der Stunden-Risikopunkte des Briefings; Implementation Details 3 (Seitenkanal fuer Wind mit Richtung)
  Conflict: Zusicherung an der Stelle geprueft, wo der Code steht (zeilen_stufe / Mail), nicht dort, wo sie wirkt (Pille); AC-5-Test hat keine Windrichtungs-Lage.
  Remediation: Paritaetsfall mit Radtour/Sektoren-Modus in `test_ac5...` bzw. eigener Test (Pille == Briefing, Pille != Wert ohne Kanal).

Finding:
  ID: F002
  Severity: MEDIUM
  Category: edge_case
  Code reference: src/services/stage_weather.py:124
  Description: Tagesfenster (`resolve_configured_window` + `segment_window_points`) ist an der Pille ungeprueft; die Fixtures liefern konstante 24 Stunden, jede Fensterlogik ist gleichwertig (M9 gruen, M17 gruen). Sonde: Werte ausserhalb des Fensters (01/02 Uhr) -> Pille orange statt green.
  Spec requirement: AC-5 / Implementation Details 3 (Fenster wie im Briefing)
  Conflict: Parit­aet bei zeitlich variierenden Daten nicht belegt; ein Fensterfehler faerbte die Pille mit Nachtwerten, ohne dass ein Test rot wird.
  Remediation: Test mit Boeen nur ausserhalb des Fensters (Soll green, Briefing green) und nur innerhalb (orange), plus Etappe mit Orts-Zeitzone ungleich UTC.

Finding:
  ID: F003
  Severity: MEDIUM
  Category: edge_case
  Code reference: src/services/stage_weather.py:111
  Description: AC-6-Test fuer die Pille (`test_ac6_abgewaehlter_wind...`) bewacht nur eines von zwei Schutzen: M14 (`row.enabled` ignoriert) und M15 (None->0.0 in der Pillenzeile) bleiben je einzeln gruen, weil der Test Wind abwaehlt UND den Wert auf None setzt (doppelte Absicherung). Weder "abgewaehlt, Wert vorhanden" noch "gewaehlt, Wert fehlt" ist an der Pille getestet.
  Spec requirement: AC-6 — abgewaehlte Metrik/fehlender Wert faerbt weder Pille noch Stundenpunkt
  Conflict: Testdaten und Pruefling decken die Einzelzusicherungen nicht ab.
  Remediation: zwei Faelle: (a) Wind abgewaehlt, Wind 50 km/h (Soll green); (b) Wind gewaehlt, Wert None, Wassersport (Soll green).

Finding:
  ID: F004
  Severity: LOW
  Category: edge_case
  Code reference: src/output/renderers/email/html.py:586
  Description: Numerische Gewitter-Zellfaerbung (Legacy-Zahl) ueber `gewitter_stufe` ist ungeprueft (M13 gruen).
  Spec requirement: Spec Scope html.py (Adapter ohne Verhaltensaenderung)
  Conflict: neuer Aufruf `gewitter_stufe` an der Zelle wirkt, aber kein Test haengt daran.
  Remediation: Test, dass `_render_html_table` mit thunder=25 die Zelle rot tint.

Finding:
  ID: F005
  Severity: LOW
  Category: anti_pattern
  Code reference: src/services/stage_weather.py:122
  Description: `ampel_mit_bezug(..., bezug_fuer(stage))` hat auf die Pille keine Wirkung, solange `_ZEILEN_METRIKEN`/Paar-Partner keine relative Metrik enthalten (M10 gruen; aequivalente Mutation). Kein Defekt, aber toter Aufruf; wird er gebraucht (Briefing-Parallelitaet, trip_report.py:195), ist das zu dokumentieren.
  Spec requirement: Dependencies — Ampel mit Bezug je Etappe
  Conflict: keine, nur ungeprueft/ohne Wirkung.
  Remediation: Kommentar oder Test, der die Parallelitaet zum Briefing sichert.

**Implementierer:**
Tests F001-F004 ergaenzt, Kommentar zu F005 gesetzt (siehe Runde 2).

### Runde 2
**Adversary:**
Zweite Runde: Randfaelle gegen die Implementierung (nicht nur Mutationen).
- Deviation `_thunder_risk_level` bleibt als Einzeiler in html.py (Code reference: src/output/renderers/email/html.py:161): akzeptabel, von zwei Tests importiert, delegiert an `gewitter_stufe`; keine zweite Logik. Kein Finding.
- Deviation `zeilen_wert_kmh` aus `services/windrichtung.py` wiederverwendet statt Kopie: besser als Spec (eine Quelle, dieselbe Funktion wie `trip_report.py:575`). Kein Finding.
- Kein Wetterbasis: `_compute_one_stage` liefert weiter `None` vor `_stage_stufe` (AC-11 PROVEN, Test `test_ac11...`); Etappe ohne Zeilen -> green, nicht None, nur wenn Basis existiert.
- `sw is None` / Fehlersegmente: `segment_window_points` gibt [] (Code reference: src/output/renderers/day_window.py:115) -> kein Absturz, kein Falsch-Rot.
- AC-4: zwei Nutzer ueber HTTP (orange vs yellow), `user_id=default` -> 404; PROVEN.
- AC-8: SMS `GratWind` bleibt, Pille green; PROVEN. AC-10: HOECHSTSTAND 382->381, ID_SAMMLUNG 3->2, Ratsche gruen, keine neue Ausnahme; PROVEN. Rest-Referenzen `_safe_float` nur noch in Test-Kommentaren.
- AC-9/AC-7/AC-1/AC-2/AC-3: durch Parametrisierung und Mutationen M1-M5b, M8, M11, M12 belegt.
- Implementierungsfehler im gelesenen und per Sonde geprueften Verhalten wurden NICHT gefunden: Pille == Briefing in allen Sonden (Windrichtung, Nacht, Zeitzone). Die Findings betreffen ausschliesslich Wirksamkeit der Tests.
**Implementierer:**
M14 als aequivalent begruendet (siehe Runde-2-Nachpruefung).

### Runde 2, Nachpruefung der Fix-Loop (Adversary)
Neue Tests gelesen (`tests/tdd/test_feat_3260_s3b2_pille_abo_ampel.py`): echte Objekte (`_KeyedFakeProvider`/`_StundenProvider` als echte WeatherProvider-Implementierung, echter Briefing-Pfad `TripReportFormatter().format_email` als Referenz, Soll als Literale), kein Mock/Patch; sie asserten an `compute_stage_weather` (dort, wo die Pille wirkt) UND am Briefing-Punkt. Zugriff auf die geaenderten Stellen: Code reference: src/services/stage_weather.py:135 (Seitenkanal), src/services/stage_weather.py:124 (Fenster), src/services/stage_weather.py:98 (Auswahl/enabled), src/output/metric_format.py:317 (zeilen_stufe), src/output/renderers/email/html.py:586 (Gewitterzelle), src/output/renderers/email/helpers.py:731 (Re-Export).
Mutationen erneut (Sicherung extern, je `diff -q` identisch, `git diff --stat` unveraendert): M7 GEFANGEN (test_f001); M9 GEFANGEN (test_f002_boeen_nur_im_tagesfenster); M17 GEFANGEN (test_f002_fenster_in_der_ortszeit_nicht_utc); M15 GEFANGEN (test_f003_gewaehlter_wind_ohne_wert); M13 GEFANGEN (test_f004[25.0-red]); M14b (`view.email` durch `dc.metrics` ersetzt, abgewaehlte Metriken zaehlen) GEFANGEN (test_f003_abgewaehlter_wind_mit_wert). M14 (`row.enabled`-Pruefung entfernt) und M14c (`if True`) bleiben gruen: Aequivalenz geprueft, `ChannelRow(...)` wird in `src/` nur an `channel_list_resolver.py:177`, `:189` und `alert_format_modes.py:32` gebaut, jeweils mit `enabled=True`; abgewaehlte Metriken fehlen in `view.email`, die Selektierbarkeit wird zusaetzlich vom Katalog-Filter geteilt. Kein Finding (aequivalent). M10 (Bezug) bleibt gruen: aequivalent, F005 per Kommentar (stage_weather.py:122) dokumentiert, akzeptiert.
Tests: alle benannten Dateien (48) gruen, 1 vorbestehender Skip; Ausgabe `docs/artifacts/feat-3260-s3b2-pille-abo-ampel/adversary-test-output-r2.txt`.
F001-F004 behoben, F005 akzeptiert. Keine neuen Findings. Hinweis: Aenderungen weiterhin unstaged.

### Runde 4 (Fix-Loop nach Validierung)
**Adversary:**
Geprueft: Nachbesserung 1 (`_pillen_felder` sammelt unbekannte `metric_id` und meldet per `logger.warning`; Code reference: src/services/stage_weather.py:116) und Nachbesserung 2 (Registereintraege `_ZEILEN_METRIKEN`, `_PAAR_PARTNER` statt `html.py::severities`; Code reference: src/output/metric_format.py:280 und :282, Nutzung :327). Adapter und Re-Export unveraendert (Code reference: src/output/renderers/email/html.py:166, Code reference: src/output/renderers/email/helpers.py:731).
Tests (benannte Dateien: test_metrik_listen_register_ratchet, test_resolution_loss_guard, test_feat_3260_s3b2_pille_abo_ampel, test_stage_weather_parity, test_stage_weather_endpoint, test_profil_ampel_kette, test_ein_katalog_eine_verarbeitung_ratsche): alle gruen, 0 failed.
Mutationen (String-Ersetzung, Sicherung im Scratchpad, danach per `diff` identisch):
- MA2: `dropped.append(...)` entfernt (stilles `continue`) -> GEFANGEN (test_resolution_loss_guard::test_no_unlisted_resolution_drops).
- MA: gesamter `if dropped: logger.warning(...)`-Block entfernt, Sammlung bleibt -> NICHT GEFANGEN (Guard 9 passed; s3b2-, parity- und endpoint-Tests gruen).
- MB1: `"visibility"` aus `_ZEILEN_METRIKEN` gestrichen -> GEFANGEN (test_profil_ampel_kette[sicht], [neuschnee]).
- MB2: Registereintrag `_ZEILEN_METRIKEN` aus metrik_listen_scan.py entfernt -> GEFANGEN (test_keine_unregistrierte_register_liste_unter_src_und_api).
- MB3: `fresh_snow` aus `_PAAR_PARTNER` gestrichen -> GEFANGEN (test_profil_ampel_kette[neuschnee], `yellow` statt `watch`).
Sonde (c) (Scratchpad, geloescht): View mit `["gust","gibts_nicht_xyz","temperature"]` -> keine Exception, Felder `[gust, temp]`, Pille orange (wie ohne Fremd-ID), Warnung mit der ID erscheint; nur unbekannte ID -> `[]`, Pille green (keine Falschfaerbung, keine Falsch-Rot). Hinweis: unbekannte IDs kommen nur ueber die View-Tabelle (`placements`), nicht ueber `display_config.metrics`.

Finding:
  ID: F006
  Severity: MEDIUM
  Category: edge_case
  Code reference: src/services/stage_weather.py:116
  Description: Die Meldung des verworfenen Eintrags (`logger.warning(... dropped)`) ist durch keinen Test bewacht. Der Resolution-Loss-Guard akzeptiert auch die nur gesammelte, nie protokollierte Liste, weil `dropped.append` in `_loop_finding_lines` als Ausgabesammlung (`outputs`, `_branch_marks_instead_of_dropping`) zaehlt; kein AC-Test prueft per caplog.
  Spec requirement: Regressionsfix Resolution-Loss (#1405): Verworfenes muss gemeldet werden, nicht still verschwinden
  Conflict: Mutation MA (warning-Block entfernt) bleibt in allen Zielsuiten gruen; die Zusicherung "gemeldet" ist ungeprueft, der Verlust waere wieder still.
  Remediation: Test mit caplog: View mit unbekannter ID (monkeypatch von `services.stage_weather.resolve_trip_view`) -> WARNING enthaelt die ID, Pille unveraendert.

**Implementierer:**
Offen, siehe Runde 5.

### Runde 5 (Fix-Loop nach Validierung)
**Adversary:**
Zweiter Durchgang gegen die uebrigen Punkte: Registerlisten-Ratsche ist an der Stelle verankert, an der sie wirkt (Mutation MB2 rot; MB1/MB3 rot ueber die Mail-/Pillen-Kette, nicht nur ueber die Ratsche). Die Nutzung der beiden Tupel liegt in `zeilen_stufe` (Code reference: src/output/metric_format.py:327 und :331), das Briefing und Pille gemeinsam nutzen (Code reference: src/output/renderers/email/html.py:166). AC-1..AC-11 weiter durch die Kern-Tests belegt (alle gruen), AC-10 durch Ratsche (HOECHSTSTAND unveraendert niedriger, Register aktuell). Keine Regression gefunden; einziges offenes Finding ist F006 (Testluecke, kein Laufzeitfehler).
Confirmation:
  AC: AC-1..AC-11
  Code reference: src/services/stage_weather.py:124
  Evidence: Kern-Tests test_feat_3260_s3b2_pille_abo_ampel, parity, endpoint und profil_ampel_kette gruen; Pille ruft zeilen_stufe wie das Briefing.
  Status: CONFIRMED
**Implementierer:**
Offen: F006 (caplog-Test).

### Runde 6 (Schlussrunde F006)
**Adversary:**
Geprueft: neuer Test `test_unbekannte_metrik_in_der_ansicht_wird_gemeldet_und_faerbt_nicht` (tests/tdd/test_feat_3260_s3b2_pille_abo_ampel.py:564). Code reference: src/services/stage_weather.py:116 (Warnung), Code reference: src/services/stage_weather.py:124 (`_stage_stufe`), Code reference: src/services/stage_weather.py:147 (Bewertung per `zeilen_stufe`), Code reference: src/output/metric_format.py:317 (`zeilen_stufe`), Code reference: src/output/renderers/email/helpers.py:731 (Re-Export), Code reference: src/output/renderers/email/html.py:166 (Briefing-Adapter `_row_risk`).

(1) Begruendung "kein echter Datenweg": bestaetigt. `placements._read_row` verwirft IDs ohne Katalogeintrag (src/services/placements.py:78), `_ordered_rows` laesst nur Grundauswahl-IDs zu (placements.py:172-182), `grundauswahl` filtert ueber `_METRICS_BY_ID` und `selectable` (src/services/channel_list_resolver.py:121). Der Test-Monkeypatch ist daher fuer diesen Zweig legitim und schmal: er ruft die echte `resolve_trip_view` und haengt nur die Fremdzeile an.
(2) Kein Mock-Theater: `_pillen_felder`, `get_metric`, `_stage_stufe`, `zeilen_stufe`, Fake-Provider und Ampel laufen echt; Zusicherungen am Nutzerergebnis (Pille == orange) und am Log (caplog, Fremd-ID im WARNING-Text).
(3) Mutationen (String-Ersetzung, Sicherung im Scratchpad, je `diff` identisch zurueck):
- MA gesamter `if dropped: logger.warning`-Block entfernt -> GEFANGEN (Assertion "verworfene Kennung muss gemeldet werden, war []"). Das war der Befund aus F006.
- MD `logger.warning` -> `logger.debug` -> GEFANGEN.
- ME KeyError-Zweig `return []` -> GEFANGEN (Pille nicht mehr orange).
- MF KeyError-Zweig `raise` -> GEFANGEN.
- MC Fremd-ID als ('wind','gust') faerben -> NICHT gefangen, aequivalent: Boeen sind in der Testansicht schon gewaehlt, das Duplikat aendert die Stufe nicht. MG Fremd-ID als ('temp','temp_c') -> NICHT gefangen: Testdaten tragen keine Temperatur, die faerben koennte. Beides schwache Restluecke der Haelfte "faerbt nicht" (Testdaten nur Boeen), Finding F007 LOW, kein Blocker; die Faerbung einer Fremd-ID gaebe es nur durch Absicht im Code, nicht durch Zufall.
(4) Regressionslauf (7 benannte Dateien, 265 Tests): alle gruen, 0 Fehlschlaege; Ausgabe `docs/artifacts/feat-3260-s3b2-pille-abo-ampel/adversary-test-output-r6.txt`.

Finding:
  ID: F007
  Severity: LOW
  Category: edge_case
  Code reference: src/services/stage_weather.py:111
  Description: Der Test belegt "faerbt nicht" nur gegen Mutationen, die das Ergebnis aendern (return/raise); eine Fremd-ID, die als zusaetzliche, bereits vorhandene oder wertlose Zeile gefaerbt wuerde, bleibt unbemerkt, weil die Testdaten nur Boeen enthalten.
  Spec requirement: F006-Remediation: Pille unveraendert bei unbekannter ID
  Conflict: Aequivalente Mutation (MC) und datenlose (MG) bleiben gruen; kein beobachtbarer Nutzerfehler.
  Remediation: Optional zweiten Wert (z. B. Temperatur 40) in die Testwetterdaten legen.

Confirmation:
  AC: F006
  Code reference: src/services/stage_weather.py:116
  Evidence: Warnung mit Fremd-ID ist durch caplog-Test bewacht (MA, MD rot), Pille bleibt orange (ME, MF rot).
  Status: CONFIRMED
Confirmation:
  AC: AC-1..AC-11
  Code reference: src/services/stage_weather.py:147
  Evidence: Pille ruft zeilen_stufe wie das Briefing (src/output/renderers/email/html.py:166, src/output/metric_format.py:317, src/output/renderers/email/helpers.py:731); alle 265 Tests gruen.
  Status: CONFIRMED
**Implementierer:**
Keine offenen Punkte (F007 LOW akzeptiert).

## Herkunft der Vorbedingungen

Keine externen Vorbedingungen ausser Fixtures (`_KeyedFakeProvider`, echte Objekte). Sonden-Datei: Scratchpad `test_probe_adv.py`.

## Verdict

VERDICT: VERIFIED

Schlussrunde: F006 behoben (caplog-Test faengt Entfernen und Abschwaechen der Warnung sowie Fehlverhalten im KeyError-Zweig). Restluecke F007 (LOW, Testdaten nur Boeen) ist kein Blocker. AC-1..AC-11 belegt, 265 Tests gruen, keine Regression.

## Geprüfte Dateien

- sha256:b342a8c396a4d0400ababa15a0e1b380fe85b73a1196b16900e471e9ca37c0c9  src/output/renderers/email/html.py
- sha256:bab743eb07a56938fe9a717f2b621d43985cae00f107733ea4915b22390d768a  src/services/stage_weather.py

## Prüfbasis

- base: fe414497f45c3c4f40cc898bdf9602087f36176c
- blob:2fb9713e8515e43b3e36e07a2be3ced7a1f4d6ee  src/output/renderers/email/html.py
- blob:319346066741cb8b12c13cb75bff2c02a7fcc4cb  src/services/stage_weather.py
- fp:1c765498c5d7218b19d8802bfe4151a76ed6e6b9ac63438d41206b56e5cddbff  src/output/renderers/email/html.py
- fp:d1224f927ceb76105c3c71f8751083ca494de83d0422ad7d73c878b41864b202  src/services/stage_weather.py

## Geprüfte Dateien

- sha256:b342a8c396a4d0400ababa15a0e1b380fe85b73a1196b16900e471e9ca37c0c9  src/output/renderers/email/html.py
- sha256:bab743eb07a56938fe9a717f2b621d43985cae00f107733ea4915b22390d768a  src/services/stage_weather.py

## Prüfbasis

- base: fe414497f45c3c4f40cc898bdf9602087f36176c
- blob:2fb9713e8515e43b3e36e07a2be3ced7a1f4d6ee  src/output/renderers/email/html.py
- blob:319346066741cb8b12c13cb75bff2c02a7fcc4cb  src/services/stage_weather.py
- fp:1c765498c5d7218b19d8802bfe4151a76ed6e6b9ac63438d41206b56e5cddbff  src/output/renderers/email/html.py
- fp:d1224f927ceb76105c3c71f8751083ca494de83d0422ad7d73c878b41864b202  src/services/stage_weather.py

## Code-Referenzen (Zeilenform der oben inline zitierten Stellen)

  Code reference: src/output/metric_format.py:317
  Code reference: src/output/metric_format.py:297
  Code reference: src/output/renderers/email/helpers.py:731
  Code reference: src/output/renderers/email/html.py:166
  Code reference: src/services/stage_weather.py:116

## Geprüfte Dateien

- sha256:603d5e6f2d462679aa77208eca0c4b7cc44d870a23149908f685ddf74d9b2744  src/output/metric_format.py
- sha256:1e417bdce3e0064a1f13a020d426e7d9277fb80e66e1f929f919e6f5c8796ce8  src/output/renderers/email/helpers.py
- sha256:b342a8c396a4d0400ababa15a0e1b380fe85b73a1196b16900e471e9ca37c0c9  src/output/renderers/email/html.py
- sha256:bab743eb07a56938fe9a717f2b621d43985cae00f107733ea4915b22390d768a  src/services/stage_weather.py

## Prüfbasis

- base: fe414497f45c3c4f40cc898bdf9602087f36176c
- blob:56a93b7f012a105df700a0d99d6aedfdb5d781b5  src/output/metric_format.py
- blob:dec9e35df63b14fee83afc680cad5feb0b052fff  src/output/renderers/email/helpers.py
- blob:2fb9713e8515e43b3e36e07a2be3ced7a1f4d6ee  src/output/renderers/email/html.py
- blob:319346066741cb8b12c13cb75bff2c02a7fcc4cb  src/services/stage_weather.py
- fp:c8db14d56b79f8940c08cc932a2d559f7e169b71a22079d64858977c704d6a65  src/output/metric_format.py
- fp:e250b54442e017ae1cf9aa41bcb20c870314083bd2071b86f110d127d2f9246e  src/output/renderers/email/helpers.py
- fp:1c765498c5d7218b19d8802bfe4151a76ed6e6b9ac63438d41206b56e5cddbff  src/output/renderers/email/html.py
- fp:d1224f927ceb76105c3c71f8751083ca494de83d0422ad7d73c878b41864b202  src/services/stage_weather.py

## Geprüfte Dateien

- sha256:603d5e6f2d462679aa77208eca0c4b7cc44d870a23149908f685ddf74d9b2744  src/output/metric_format.py
- sha256:1e417bdce3e0064a1f13a020d426e7d9277fb80e66e1f929f919e6f5c8796ce8  src/output/renderers/email/helpers.py
- sha256:b342a8c396a4d0400ababa15a0e1b380fe85b73a1196b16900e471e9ca37c0c9  src/output/renderers/email/html.py
- sha256:3f160233f93c36d03973b577862d640704ca6f75fcf7b38be4948c9101ea055d  src/services/stage_weather.py

## Prüfbasis

- base: fe414497f45c3c4f40cc898bdf9602087f36176c
- blob:56a93b7f012a105df700a0d99d6aedfdb5d781b5  src/output/metric_format.py
- blob:dec9e35df63b14fee83afc680cad5feb0b052fff  src/output/renderers/email/helpers.py
- blob:2fb9713e8515e43b3e36e07a2be3ced7a1f4d6ee  src/output/renderers/email/html.py
- blob:bb25c4b066279971960f78ed059df118f03c8148  src/services/stage_weather.py
- fp:c8db14d56b79f8940c08cc932a2d559f7e169b71a22079d64858977c704d6a65  src/output/metric_format.py
- fp:e250b54442e017ae1cf9aa41bcb20c870314083bd2071b86f110d127d2f9246e  src/output/renderers/email/helpers.py
- fp:1c765498c5d7218b19d8802bfe4151a76ed6e6b9ac63438d41206b56e5cddbff  src/output/renderers/email/html.py
- fp:6aae6638f5d9d99b99f010f8e2f8f23bc69003c43ffb9d89f2fde17c9c326367  src/services/stage_weather.py

## Geprüfte Dateien

- sha256:603d5e6f2d462679aa77208eca0c4b7cc44d870a23149908f685ddf74d9b2744  src/output/metric_format.py
- sha256:1e417bdce3e0064a1f13a020d426e7d9277fb80e66e1f929f919e6f5c8796ce8  src/output/renderers/email/helpers.py
- sha256:b342a8c396a4d0400ababa15a0e1b380fe85b73a1196b16900e471e9ca37c0c9  src/output/renderers/email/html.py
- sha256:3f160233f93c36d03973b577862d640704ca6f75fcf7b38be4948c9101ea055d  src/services/stage_weather.py

## Prüfbasis

- base: fe414497f45c3c4f40cc898bdf9602087f36176c
- blob:56a93b7f012a105df700a0d99d6aedfdb5d781b5  src/output/metric_format.py
- blob:dec9e35df63b14fee83afc680cad5feb0b052fff  src/output/renderers/email/helpers.py
- blob:2fb9713e8515e43b3e36e07a2be3ced7a1f4d6ee  src/output/renderers/email/html.py
- blob:bb25c4b066279971960f78ed059df118f03c8148  src/services/stage_weather.py
- fp:c8db14d56b79f8940c08cc932a2d559f7e169b71a22079d64858977c704d6a65  src/output/metric_format.py
- fp:e250b54442e017ae1cf9aa41bcb20c870314083bd2071b86f110d127d2f9246e  src/output/renderers/email/helpers.py
- fp:1c765498c5d7218b19d8802bfe4151a76ed6e6b9ac63438d41206b56e5cddbff  src/output/renderers/email/html.py
- fp:6aae6638f5d9d99b99f010f8e2f8f23bc69003c43ffb9d89f2fde17c9c326367  src/services/stage_weather.py
