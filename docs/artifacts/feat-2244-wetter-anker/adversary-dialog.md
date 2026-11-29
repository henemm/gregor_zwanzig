# Adversary Dialog — feat-2244-wetter-anker
Spec: docs/specs/modules/feat_2244_staging_wetter_anker.md
Datum: 2026-11-29 07:19

## Checkliste
- [x] **Input:** angemeldeter Aufruf mit JSON-Body (siehe oben).
- [x] **Output:** 200 mit Referenz- und Ankerwerten, `target_date`, `warnings`; 400 (Validierung), 401 (ohne Login), 404 (Prod, fremde/unbekannte ID), 409 (`trip_not_active_today`), 502 (Core nicht erreichbar).
- [x] **Side effects:** nur Anker-Dateien, Kanal-Anker/Merker und (bei `reset`) Throttle-/alert_state-/Tageszähler-Einträge des Ziels beim eigenen Konto. Kein anderes Konto, keine Nutzerdaten (Trips, Presets) werden verändert.
- [x] **AC-1:** Given der Server läuft in Produktionslage (`GZ_ENV` nicht `staging`) / When ein eingeloggter Nutzer `POST /api/auth/staging-weather-anchor` bzw. jemand den Core-Pfad `POST /api/_internal/staging/weather-anchor` (auch mit gültigem Core-Auth-Header) aufruft / Then antwortet Go mit 404 (Route nicht registriert), der Core mit 404 (Laufzeitprüfung mit exaktem Vergleich `== "staging"`, auch bei `GZ_ENV="Staging"`/`"staging "`), und es wird keine Datei geschrieben; die Gegenprobe mit `GZ_ENV=staging` liefert denselben Aufruf mit 200.
- [x] **AC-2:** Given ein Prüfkonto-Trip mit Etappe heute und ein gesetztes Delta von mindestens der doppelten Schwelle (z. B. `gust_max_kmh` +40) / When der Anker gesetzt und danach der echte Lauf über `/api/scheduler/alert-checks` ausgelöst wird / Then wird ein Abweichungsalarm für diesen Trip zugestellt und im Alarm-Protokoll festgehalten, mit dem gesetzten Delta als erkannter Änderung.
- [x] **AC-3:** Given derselbe Trip und ein Delta von 0 für alle gesetzten Felder / When der Anker gesetzt und der echte Lauf ausgelöst wird / Then löst der Lauf keinen Alarm aus und protokolliert `no_significant_changes`, und es wird keine Alarm-Nachricht zugestellt.
- [x] **AC-4:** Given ein Preset mit mehreren Orten, davon ein Anker mit Delta über der Schwelle nur für Ort X gesetzt / When `/api/scheduler/compare-alert-checks` ausgelöst wird / Then entsteht ein Alarm genau für Ort X, und die übrigen Orte des Presets lösen keinen Alarm aus.
- [x] **AC-5:** Given zwei Nutzer A und B, B mit eigenem Trip, Preset, Snapshots, `alert_state`, Throttle-Eintrag und Tageszähler / When A eine Trip- oder Preset-ID von B bzw. eine unbekannte ID sendet / Then antwortet die API mit 404 und keine Datei bei B ändert sich; und When A einen gültigen Aufruf für den eigenen Trip macht (auch mit `user_id`/`username` von B im Body) / Then bleiben bei B Snapshots, `alert_state`, Throttle und Tageszähler byte-identisch, und es entsteht kein Verzeichnis `default`.
- [x] **AC-6:** Given ein Trip ohne Etappe am heutigen Tag oder ein bereits abgelaufener Trip / When der Anker gesetzt werden soll / Then antwortet die API mit 409 und der Fehlerkennung `trip_not_active_today`, es wird keine Datei geschrieben, und Etappen/Daten des Trips bleiben unverändert.
- [x] **AC-7:** Given ein Ziel, bei dem bereits ein Alarm samt Cooldown, Dedup-Gedächtnis und Tageszähler wirkt / When mit Default `reset=true` direkt nach einem ersten Anker-und-Lauf-Durchgang erneut Anker gesetzt und der Lauf ausgelöst wird / Then löst der zweite Lauf erneut einen Alarm aus (kein Cooldown, kein Dedup, Tageszähler zurückgesetzt); und When `reset=false` gesetzt ist / Then bleiben Throttle, `alert_state` und Tageszähler unverändert bestehen und der zweite Lauf wird unterdrückt.
- [x] **AC-8:** Given ein gültiger Aufruf bei aktiver Ruhezeit, anstehendem Briefing, pausiertem Trip bzw. stummem Preset / When die Antwort gelesen wird / Then enthält sie in `warnings` die jeweils zutreffende Kennung (`quiet_hours_active`, `briefing_due`, `trip_paused`, `preset_muted`) und immer `target_date`, die frischen Referenzwerte (`fresh`) und die geschriebenen Ankerwerte (`anchor`) je Delta-Feld, wobei `anchor` = `fresh` − Delta gilt.
- [x] **AC-9:** Given ein vom Endpunkt geschriebener Anker und vorher vorhandene rollierende Kanal-Anker bzw. Kanal-Merker des Ziels / When die Produktions-Lesepfade `_get_cached_weather(tagesgleicher_anker_noetig=True)` (Trip) bzw. `resolve_compare_anchor` (Vergleich) den Anker laden / Then liefern sie den gesetzten Anker als gültigen Anker (nicht einen älteren Kanal-Anker), und die Kanal-Anker des Ziels sind entfernt.
- [x] **AC-10:** Given das Prüfkonto auf Staging / When das Seed-Skript läuft (auch ein zweites Mal an einem späteren Tag) / Then existiert ein Alarm-Prüf-Trip mit Etappen heute und morgen relativ zum Laufdatum, der erneute Lauf frischt die Daten auf ohne Duplikate, und die bisherigen Seed-Daten (Trip `gz2967-gr221-mallorca`, Preset „Münsterland") bleiben unverändert erhalten.
- [x] **AC-11:** Given ein gültig angemeldeter Nutzer in Staging-Lage / When er eine unbekannte Metrik in `deltas`, ein nicht-numerisches Delta, ein unbekanntes `surface` oder bei `surface=compare` keine `location_id` sendet / Then antwortet die API mit 400 und einer klaren Fehlerkennung (`unknown_metric`, `invalid_delta`, `invalid_surface`, `location_id_required`), und es wird nichts geschrieben (weder Anker noch Zustand).
- [x] **AC-12:** Given ein Aufruf ohne gültige Anmeldung oder ein nicht erreichbarer Python-Core in Staging-Lage / When der Endpunkt aufgerufen wird / Then antwortet die Go-API mit 401 bzw. 502 `core_unavailable`, ohne stilles 200 und ohne geschriebene Datei.

## Dialog

### Runde 1
**Adversary:** Tests gelaufen (pytest 6 Dateien: alle gruen, siehe pytest-adversary.txt; go test ./internal/...: ok). Alle Punkte der Checkliste einzeln gegen den Code gelesen.
Confirmation AC-1: Code reference: api/routers/internal.py:321 (exakter Vergleich zur Laufzeit; Mutation lower/strip/in/entfernt je rot durch test_ac1_core_route_ausserhalb_staging_404). Go-Seite: internal/router/router.go:199 (nur im GZ_ENV==staging-Block; Mutation "unbedingt registriert" rot).
Confirmation AC-2/3/4/7/9: Code reference: src/services/staging_weather_anchor.py:243 (Kanal-Anker entfernen), :160 (Reset), :316 (Vergleichsanker); Mutationen frisch+delta, Reset-Teile, Merker-Entfernung, reset=false je rot.
Confirmation AC-5/12: Code reference: internal/handler/staging_weather_anchor.go:36 (user_id nur aus Kontext) und :43 (Nutzerfelder entfernt); :54 (2xx/4xx durchreichen, sonst 502). Mutationen Body-Nutzer, Felder behalten, Fehler->200, Fehler-Durchreichung geaendert: rot.
Confirmation AC-6/8/11: Code reference: src/services/staging_weather_anchor.py:232 (409), :61 (Validierung vor Lesen/Schreiben); 409 entfernt, vier Warnungen leer (ausser compare-Ruhezeit), Onset-Felder, bool, inf, location_id: rot.
Confirmation AC-10: Code reference: scripts/staging_pruefkonto_mockupdaten.py:295 (soll_alarm_trip), :576 (Aufruf). Duplikat, morgen->heute, Trip entfernt, Laufdatum ignoriert: rot. Die zwei Bestandstests (2 -> 3 Trips, aktiv {GR221, ALARM}) sind berechtigt (AC-10 verlangt den dritten Trip; nur die Erwartung angepasst, Pruefschaerfe unveraendert).
Erste Mutationslaeufe M1-M4 (GZ_ENV) waren fehlerhaft (traf den vorhandenen staging-seed-Check Z.306 statt Z.321); korrekt wiederholt in mutations-py-rerun2.txt: alle vier gefangen. Go-Mutation G3 war aequivalent (Feld vor Nutzung geloescht); als G3b wiederholt: gefangen.
Ueberlebende Mutationen (kein Test rot), siehe Findings F001-F005.
**Implementierer:** (nicht beteiligt)

### Runde 2
**Adversary:** Gegenprobe der Ueberlebenden mit eindeutigem Treffer und Relevanzpruefung im Produktivcode.
- F001 MEDIUM edge_case/test-gap, Code reference: scripts/staging_pruefkonto_mockupdaten.py:311 -- `alert_on_changes: True` im Alarm-Pruef-Trip auf False: kein Test rot. Der Alarm-Prueftrip hat keine Regeln/Ampel, daher entscheidet allein dieses Flag (src/services/trip_alert.py:720-725 `return False`): der Seed-Trip wuerde nie alarmieren, und der Test prueft report_config nicht. Spec AC-10/Purpose. Remediation: Test, der report_config.alert_on_changes und send_email des Soll-Trips prueft.
- F002 MEDIUM test-gap, Code reference: src/services/staging_weather_anchor.py:262 -- Pruefung `location_id in preset.location_ids` entfernt: kein Test rot. Ein eigener Ort ausserhalb des Presets wuerde einen Anker (und Reset) bekommen statt 404. Spec Ablauf Vergleich ("Preset und Ort pruefen, 404"). Remediation: Test mit eigenem Ort, der nicht im Preset liegt, erwartet 404 und unveraenderten Baum.
- F003 LOW test-gap, Code reference: src/services/staging_weather_anchor.py:~275 (_vergleich_warnungen, quiet_hours_active im Vergleich) -- Mutation "Warnung nie anhaengen" bleibt gruen; AC-8 nennt quiet_hours_active fuer beide Flaechen, getestet nur Trip. Remediation: Compare-Ruhezeit-Test.
- F004 LOW test-gap, Code reference: internal/handler/staging_weather_anchor.go:54 -- `durchreichen` auf true (Core-5xx unveraendert durchreichen statt 502) bleibt gruen; kein Go-Test fuer Core 5xx. Spec nennt 502 nur fuer "nicht erreichbar"; Verhalten ist aber im Handler-Kommentar zugesichert. Remediation: Go-Test mit Core-Stub 500 => 502.
- F005 LOW test-gap, Code reference: src/services/staging_weather_anchor.py:353 (Guard user_id=="default") und :104 (Gewitterstufe klemmen) und :316 (fetched_at=now): drei Mutationen bleiben gruen. Der Guard ist Tiefenverteidigung (Go setzt immer echte Kennung; `?user_id=default` direkt am Core waere ohne Guard erlaubt, Core ist aber nicht oeffentlich). Remediation: je ein kleiner Test (user_id="default" => ValueError/kein Verzeichnis; Gewitter-Delta ueber Skala; Anker-fetched_at frisch).
Weitere Proben ohne Befund: Pfad-Traversal ueber entity_id (Dateien nur nach gefundener Entitaet, ID-Vergleich per ==); NaN/inf/bool Deltas; reset als Nicht-Bool wird als true behandelt (`reset is not False`, LOW, akzeptabel); Go-Body null/kein Objekt => 400; Fremde ID => 404 ohne Schreiben (Zwei-Nutzer-Test, B byte-identisch).
Mutation Anker Zeile: Core-Route-Registrierung internal.py:321 verifiziert. Originaldateien nach jeder Mutation per sha256 identisch zur Sicherung (letzter Stand geprueft).
**Implementierer:** (nicht beteiligt)

### Runde 3 (Re-Verifikation nach Fix-Loop, nur Testdateien geaendert)
**Adversary:** Produktivdateien byte-identisch zur Sicherung (cmp). Alle fuenf Findings erneut als Mutation eingebaut, jetzt rot (siehe mutations-runde2.txt, sha256 nach jeder Mutation identisch):
- F001 Code reference: scripts/staging_pruefkonto_mockupdaten.py:311 (alert_on_changes aus) -> rot durch test_ac10_f001_seed_alarm_trip_ist_fuer_den_echten_alarmlauf_alarmfaehig (echte Alarm-Entscheidung check_and_send_alerts ueber den vom Seed erzeugten, per Produktions-Parser geladenen Trip, mit Gegenprobe).
- F002 Code reference: src/services/staging_weather_anchor.py:262 -> rot durch test_ac5_f002_eigener_ort_ausserhalb_des_vergleichs_404_und_nichts_geschrieben (Hash des Nutzerbaums vorher/nachher plus Positivkontrolle).
- F003 Code reference: src/services/staging_weather_anchor.py (_vergleich_warnungen) -> rot durch test_ac8_f003_vergleich_ruhezeit_wird_als_warnung_gemeldet.
- F004 Code reference: internal/handler/staging_weather_anchor.go:54 -> rot durch TestStagingWeatherAnchorCore5xxLiefert502CoreUnavailable (echter Router, Core-Stub 500; prueft 502, Kennung und dass der Core-Rumpf nicht durchschlaegt).
- F005 Code reference: src/services/staging_weather_anchor.py:353/:104/:316 -> rot durch test_f005_dienst_lehnt_user_default_ab_und_schreibt_nichts, test_f005_gewitterstufe_bleibt_bei_grossem_delta_auf_der_skala[10,2,-10], test_ac9_f005_vergleichsanker_ist_frisch_gestempelt_auch_bei_cache_treffer.
Wirkort-Pruefung: Die neuen Tests laufen gegen echte Dienste/App/Router, kein Mock-Theater. F005-Gewitter liest ueber den Produktions-Lesepfad _get_cached_weather, fetched_at ueber resolve_compare_anchor mit kuenstlich gealtertem Cache (Test greift auf das private _cache-Attribut zu; akzeptabel, Fixtur-Schutz vorhanden). Router-Registrierung internal/router/router.go:199 und Core-Sperre api/routers/internal.py:321 durch die Bestandstests weiter bewacht.
Volllaeufe: pytest 6 Dateien alle gruen (pytest-runde2.txt), go test ./internal/... alle ok (go-runde2.txt). Keine neuen Findings. Hinweis: Das Mutations-Skript mut.py im Scratchpad wurde zwischenzeitlich von aussen ueberschrieben; Runde 3 lief mit eigenem Skript adv_mut.py.
**Implementierer:** Tests fuer F001-F005 ergaengt.

## Herkunft der Vorbedingungen

Keine uebernommenen Vorbedingungen: Testdaten stammen aus den Tests selbst (echte Dienste, FixtureProvider), Spec und Quellcode wurden vom Adversary direkt gelesen.

## Verdict
**VERIFIED**

Alle 15 Checklistenpunkte belegt, F001-F005 behoben und per Mutation nachgewiesen, Tests gruen (pytest 6 Dateien, go test ./internal/...), keine neuen Findings.

## Code-Referenzen (Zeilenanfang-Form für den Stempel; Inhalt wie in Runde 1–3 zitiert)
Code reference: api/routers/internal.py:321
Code reference: internal/handler/staging_weather_anchor.go:54
Code reference: internal/router/router.go:199
Code reference: src/services/staging_weather_anchor.py:262
Code reference: src/services/staging_weather_anchor.py:353
Code reference: scripts/staging_pruefkonto_mockupdaten.py:311

## Geprüfte Dateien

- sha256:7931398356e96f90e208ae2e1d163b0028cc8ae5765240800aa8adfc2c412a77  api/routers/internal.py
- sha256:fcff49cdf0d5b1b9dedbd70257ccf139a03390046801eb7a4cd8e5b89b61c0cf  internal/handler/staging_weather_anchor.go
- sha256:1f8656bd05464110df20bf17382a16eb4ee673b5d5a53845b244684c2aec5549  internal/router/router.go
- sha256:ac15e3df48ec0439beb778f346de4652c373d72911bb5d5fbe7eafb8ef05b894  scripts/staging_pruefkonto_mockupdaten.py
- sha256:596a579a781da801a6287ff7268812ed7e59e5f6366ee3d5f05c07613c85c41e  src/services/staging_weather_anchor.py

## Prüfbasis

- base: 6976cada32b3552e4378d6c6a1f721db3589a187
- blob:1cc4162bd6f0a6279852d293a41e864fea3b95e4  api/routers/internal.py
- blob:ac7418ff51d378bef134534cd9e0efaed82d8eb1  internal/handler/staging_weather_anchor.go
- blob:5bc9f2bc61033abe2dca6e5a0fd9ee19dfb28a00  internal/router/router.go
- blob:c7da3041c28da660f16461f355531035b5b88141  scripts/staging_pruefkonto_mockupdaten.py
- blob:955cc4a641edeff754d87b149d836b9a4667feba  src/services/staging_weather_anchor.py

## Geprüfte Dateien

- sha256:7931398356e96f90e208ae2e1d163b0028cc8ae5765240800aa8adfc2c412a77  api/routers/internal.py
- sha256:fcff49cdf0d5b1b9dedbd70257ccf139a03390046801eb7a4cd8e5b89b61c0cf  internal/handler/staging_weather_anchor.go
- sha256:1f8656bd05464110df20bf17382a16eb4ee673b5d5a53845b244684c2aec5549  internal/router/router.go
- sha256:ac15e3df48ec0439beb778f346de4652c373d72911bb5d5fbe7eafb8ef05b894  scripts/staging_pruefkonto_mockupdaten.py
- sha256:596a579a781da801a6287ff7268812ed7e59e5f6366ee3d5f05c07613c85c41e  src/services/staging_weather_anchor.py

## Prüfbasis

- base: 6976cada32b3552e4378d6c6a1f721db3589a187
- blob:1cc4162bd6f0a6279852d293a41e864fea3b95e4  api/routers/internal.py
- blob:ac7418ff51d378bef134534cd9e0efaed82d8eb1  internal/handler/staging_weather_anchor.go
- blob:5bc9f2bc61033abe2dca6e5a0fd9ee19dfb28a00  internal/router/router.go
- blob:c7da3041c28da660f16461f355531035b5b88141  scripts/staging_pruefkonto_mockupdaten.py
- blob:955cc4a641edeff754d87b149d836b9a4667feba  src/services/staging_weather_anchor.py
