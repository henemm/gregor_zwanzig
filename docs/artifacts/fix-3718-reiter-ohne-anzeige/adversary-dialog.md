# Adversary Dialog — fix-3718-reiter-ohne-anzeige
Spec: docs/specs/modules/fix_3718_reiter_grundauswahl_ohne_anzeige.md
Datum: 2026-12-04 08:09

## Checkliste
- [x] **Input:** Trip ohne `display_config`, mit nur `placements`, oder mit `weather_config`, geöffnet im Reiter Wetter.
- [x] **Output:** Reiter zeigt dieselben Metriken in derselben Folge wie Karte und Mail. Antwortfeld `grundauswahl` mit `quelle` und `metrics`.
- [x] **Side effects:** Keine beim Öffnen. Beim Ändern wird die Grundauswahl mit genau einer Änderung gespeichert, `placements` bleiben.
- [x] **AC-1:** Given ein Trip ohne eigene Anzeige-Einstellung mit Profil "wandern" / When der Nutzer den Reiter Wetter öffnet / Then zeigt der Reiter genau die Metriken der Profil-Vorlage in derselben Folge wie Karte und Mail
- [x] **AC-2:** Given ein Trip, dessen Anzeige-Einstellung nur aus der Tabelle "Was steht wo" besteht / When der Nutzer den Reiter Wetter öffnet / Then entspricht die Auswahl der Profil-Vorlage und nicht dem Register-Standard
- [x] **AC-3:** Given ein Trip mit alter Wetter-Konfiguration (weather_config) und ohne Anzeige-Einstellung / When der Nutzer den Reiter öffnet / Then zeigt der Reiter die aus der alten Konfiguration übernommene Auswahl wie die Mail
- [x] **AC-4:** Given ein Trip mit leerer Anzeige-Einstellung (`{}`, `metrics: []` oder `null`) / When der Nutzer den Reiter öffnet / Then zeigt der Reiter weiterhin den Register-Standard wie die Mail
- [x] **AC-5:** Given ein Trip ohne eigene Anzeige-Einstellung / When der Nutzer den Reiter nur öffnet, ohne etwas zu ändern / Then wird am Trip nichts gespeichert
- [x] **AC-6:** Given ein Trip ohne Anzeige-Einstellung, aber mit Tabelle "Was steht wo" / When der Nutzer im Reiter genau eine Metrik hinzufügt oder entfernt / Then enthält die gespeicherte Auswahl die Profil-Grundauswahl plus oder minus genau diese Metrik und die Tabelle bleibt unverändert
- [x] **AC-7:** Given die Antwort der Server-Grundauswahl scheitert / When der Reiter Wetter geladen wird / Then zeigt er Ladezustand oder Fehler und nicht den Register-Standard
- [x] **AC-8:** Given zwei verschiedene angemeldete Nutzer / When Nutzer B die Grundauswahl des Trips von Nutzer A abruft / Then erhält B den Status 404 und keine Daten von A, A erhält seine eigene Grundauswahl

## Dialog

### Runde 1
**Adversary:** Tests gelaufen (Artefakte pytest_adversary_r2.txt: 141 Python-Tests gruen; node_adversary_r1.txt 355 pass; node_adversary_breit.txt 3072 pass / 0 fail; node_ratsche.txt 28 pass). Lader src/app/loader.py unveraendert (git status), Go reicht die Antwort roh durch (internal/handler/placements.go:83-108). Fixture-Umstellung route|ohne_display_config ist echte Korrektur (alter Sollwert = Register-Standard = der Fehler #3718; jetzt Profil allgemein; Ampel unveraendert, Ausnahme im _quelle vermerkt; RED-Tests und editor_standard.json nicht angefasst). test_3304/3305: nur Schluesselmenge um `grundauswahl` erweitert (SCHLUESSEL_TRIP), keine Abschwaechung; BEFUND_B9-Ausnahme entfernt, Test gruen. Keine user_id-"default"-Fallbacks (placements_view_service.py:6,95).

Confirmation: AC-1, Code reference: src/services/placements_view_service.py:462 (_trip_grundauswahl, quelle profil, metrics aus Lader) und frontend/src/lib/components/shared/wetter-tab/ampelModell.ts:454 (auswahlLesen nimmt grundauswahl.metrics). CONFIRMED.
Confirmation: AC-2, Code reference: frontend/src/lib/components/shared/wetter-tab/ampelModell.ts:431 (GRUNDAUSWAHL_GILT route: undefined oder nurPlacements). CONFIRMED (Mutation nurPlacements raus: 10 rot).
Confirmation: AC-3, Code reference: src/services/placements_view_service.py:462 (quelle weather_config). CONFIRMED (Mutation rot).
Confirmation: AC-4, Code reference: frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts:112 (null -> {} bleibt Register-Standard) und placements_view_service.py:471ff. CONFIRMED (Mutationen rot).
Confirmation: AC-5, Code reference: frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte:130 (Erst-Hydration setzt gemeldet = signatur(stand), nichts gespeichert). CONFIRMED (Mutation Grundauswahl nicht laden: oeffnen_speichert_nichts rot).
Confirmation: AC-6, Code reference: ampelModell.ts:454 (Nutzlast aus stand.auswahl, placements unberuehrt); Mutation +dewpoint: 12 rot. CONFIRMED.
Confirmation: AC-7 (Reiter), Code reference: frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts:93,112 (GrundauswahlFehlt statt Register-Standard); Mutation: 3 rot. Hub-Teil siehe F001. 
Confirmation: AC-8, Code reference: src/services/placements_view_service.py:95 (user_id aus Aufruf, 404 ueber _trip_laden). CONFIRMED (test_ac8 gruen, Go-404 placementsAboVorhanden).
Confirmation: Vergleich/Anlege-Kette unveraendert, Code reference: ampelModell.ts:431-438 (vergleich: () => false; !alsVorlage); Mutationen rot. Ratsche context_herkunft_* gruen, keine neue context-Weiche.

Mutations-Gegenprobe (externe Sicherung im Scratchpad, je per Vergleich identisch zurueckgespielt; Rohausgabe mutationen_ts.txt):
Python ROT: weather_config->profil; enabled-Filter weg; "in roh"->truthy; Vorschau-Feld konstant; GET-Feld konstant. Python NICHT GEFANGEN: `roh = roh.get("trip", roh)` entfernt (placements_view_service.py:471).
TS ROT: nurPlacements raus; vergleich-Zweig; alsVorlage-Weiche; +dewpoint; Throw in standAusAbo; null->{}; ladeGrundauswahl ohne Bedarfspruefung; Erst-Hydration ohne Grundauswahl.
TS NICHT GEFANGEN: (a) wetterTabLaden.ts:149 `?? null` -> leere Liste; (b) WetterTabInhalt.svelte:193 Grundauswahl in neuGeladen entfernt; (c) WetterTabInhalt.svelte:199 `stand = null` entfernt; (d) hubUebersichtModell.ts:158 catch -> rethrow; (e) hubUebersichtModell.ts:155 grundauswahl nicht uebergeben; (f) HubOverview.svelte:73 ladeGrundauswahl nicht aufgerufen; (g) HubOverview.svelte:77 4. Argument weggelassen; (h) ampelModell.ts:432 null-Zweig (aequivalent, da standAusAbo null->{} wandelt).
**Implementierer:** (keine Rueckmeldung im Pruefauftrag)

### Runde 2
**Adversary:** Zweite Sichtung der vom Nutzer erreichten Stellen. Die Hub-Alarm-Zeile (HubOverview.svelte:73-77, hubUebersichtModell.ts:155-158) ist, was Henning sieht; kein Test ruft tripAlarmAbText mit 4. Argument (grep: alle Aufrufe nur 3 Argumente) oder rendert HubOverview fuer einen Trip ohne display_config. AC-7 "auch in der Hub-Uebersicht" steht nur im Code, nicht im Test. Gleiches gilt fuer die Nachlade-/Fehlerzweige von neuGeladen. Code-Lesen: Logik korrekt (undefined -> "—", Fehler -> null -> "—", Stale-Guard id === trip?.id), kein Fehlverhalten nachweisbar; wetterTabLaden.ts:141-149 fragt nur bei Bedarf an (kein Abruf bei {}/null/Vergleich/Anlege-Kette), wetterZustand.ts:112 wirft statt Register-Standard.
**Implementierer:** (F001-F004 mit neuen Tests geschlossen, Produktcode unveraendert; von mir gegengeprueft, siehe Runde 2 Nachtrag)

## Findings

Finding F001: Severity MEDIUM, Category edge_case (Testluecke), Code reference: frontend/src/lib/components/shared/hub-uebersicht/hubUebersichtModell.ts:155 (und :158) sowie frontend/src/lib/components/trip-detail/HubOverview.svelte:73,77. Description: Hub-Alarm-Zeile bezieht die Grundauswahl, die Spec nennt die Hub-Uebersicht in Scope und AC-7. Conflict: Verfaelschungen (nicht uebergeben / nicht geladen / 4. Argument weg / catch -> rethrow) bleiben gruen; ein Trip ohne display_config zeigte dauerhaft "—" bzw. stuerzte, ohne roten Test. Remediation: Test tripAlarmAbText(Trip ohne display_config, aufgeloest, EIG, grundauswahl aus placementsOrakel) = Reiter-Zaehler; ohne Grundauswahl = "—" ohne Wurf; Verdrahtungstest, dass HubOverview.svelte ladeGrundauswahl aufruft und das Ergebnis weiterreicht.

Finding F002: Severity MEDIUM, Category edge_case (Testluecke), Code reference: frontend/src/lib/components/shared/wetter-tab/wetterTabLaden.ts:149. Description: fehlendes Feld grundauswahl -> null (Fehler). Conflict: Verfaelschung auf leere Liste bleibt gruen; "kein stiller Ersatz" (AC-7) fuer "Antwort ohne Feld" ungeprueft. Remediation: Test ladeGrundauswahl mit Antwort {} bzw. null -> null, standAusAbo wirft.

Finding F003: Severity MEDIUM, Category edge_case (Testluecke), Code reference: frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte:193-199. Description: neuGeladen holt die Grundauswahl nach, bei Fehler phase 'fehler', stand = null. Conflict: Entfernen der Nachladung oder von `stand = null` faengt kein Test (Spec nennt neuGeladen ausdruecklich). Remediation: Komponententest: neu geladenes Abo ohne display_config, Antwort scheitert -> Fehlerphase ohne Stand; Antwort ok -> Auswahl = Grundauswahl.

Finding F004: Severity LOW, Category edge_case, Code reference: src/services/placements_view_service.py:471. Description: `roh.get("trip", roh)` (Wrapper-Format des Laders) ungetestet; Verfaelschung aendert nur die Beschriftung `quelle`, nicht `metrics`. Remediation: Test mit Wrapper-Trip und eigener display_config -> quelle display_config.

### Runde 2 (Nachpruefung nach Fix-Loop 1)
**Adversary:** Produktcode gegen meine Sicherung byte-gleich (nur Tests neu). Alle in Runde 1 nicht gefangenen Mutationen (a)-(g) und F004 selbst wiederholt (Scratchpad-Sicherung, jeweils identisch zurueckgespielt; mutationen_runde2.txt). Basis 13 pass / 0 fail.
ROT jetzt: wetterTabLaden.ts:149 (3 Tests, F002); WetterTabInhalt.svelte:193 Nachladen weg (2 rot) und :199 stand=null weg (1 rot); hubUebersichtModell.ts:158 rethrow (2 rot) und :155 grundauswahl nicht uebergeben (2 rot); HubOverview.svelte:73 nicht geladen (2 rot) und :77 4. Argument weg (1 rot); placements_view_service.py:471 Huelle (test_altes_dateiformat_mit_trip_huelle... rot, F004).
Echtheit der Tests: hub_grundauswahl_3718.test.ts fuehrt das echte Instanz-Skript von HubOverview.svelte aus (onMount/$effect), nur der Fetch-Ausgang ist ersetzt, placements und Aufloesung rechnet echtes Python (placementsOrakel/pythonAufloesung); Erwartung = Zaehler des echten Reiters, Messaufbau prueft Verschiedenheit von Register-Standard. grundauswahl_nachladen_3718.test.ts ruft neuGeladen des echten Reiters, Netzfehler als Rejection am api.get, Soll aus echtem Python; Kontrolltest mit eigener Liste. Kein Mock-Theater. Python-Test schreibt echte Huelle-Datei auf die Platte.
Tests: Python 3718/3304/3305 gruen; Frontend hub-uebersicht + wetter-tab grundauswahl/laden: 412 pass / 0 fail (node_runde2.txt, pytest_runde2.txt).
Code references Pflichtdateien: frontend/src/lib/components/shared/hub-uebersicht/hubUebersichtModell.ts:155,158; frontend/src/lib/components/shared/wetter-tab/ampelModell.ts:431,454; frontend/src/lib/components/shared/wetter-tab/wetterTabLaden.ts:149; frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts:93,112; src/services/placements_view_service.py:462,471.
Verbleibend: Finding F005 LOW, Code reference frontend/src/lib/components/trip-detail/HubOverview.svelte:74-75, Stale-Guard `id === trip?.id` (Antwort eines frueheren Trips) entfernt: kein Test rot. Nicht blockierend (Race nur bei schnellem Trip-Wechsel, Komponente wird pro Trip neu aufgebaut).
**Implementierer:** -

## Herkunft der Vorbedingungen
Testdaten sind echte Trip-JSONs im Test-Datenbaum bzw. das Python-Orakel (placementsOrakel, echtes Python), keine Mocks. Fixture route|ohne_display_config von Hand auf den Lader-Wert umgestellt und gegen echten Lader geprueft (test_3718, editor_standard-Paritaet gruen).

## Verdict
**VERIFIED**

F001-F004 geschlossen (Mutationen nun rot, Tests pruefen am Wirkort), keine funktionale Abweichung von AC-1..AC-8; offen nur F005 (LOW, Stale-Guard im Hub ungetestet).

## Belegstellen (Zeilenform der Code references aus Runde 1 und 2, für Stempel)

Code reference: frontend/src/lib/components/shared/hub-uebersicht/hubUebersichtModell.ts:155
Code reference: frontend/src/lib/components/shared/hub-uebersicht/hubUebersichtModell.ts:158
Code reference: frontend/src/lib/components/shared/wetter-tab/ampelModell.ts:431
Code reference: frontend/src/lib/components/shared/wetter-tab/ampelModell.ts:454
Code reference: frontend/src/lib/components/shared/wetter-tab/wetterTabLaden.ts:149
Code reference: frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts:93
Code reference: frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts:112
Code reference: src/services/placements_view_service.py:462
Code reference: src/services/placements_view_service.py:471
Code reference: frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte:193
Code reference: frontend/src/lib/components/trip-detail/HubOverview.svelte:73

## Geprüfte Dateien

- sha256:5041151db40a18cde2810e3772506005a8d3c70d8de4a22b187a909b3bfc920d  frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte
- sha256:55f8ae48d872b568fb13f0ae071db3a04c16c6f066bd3a072324a074fa47947c  frontend/src/lib/components/shared/hub-uebersicht/hubUebersichtModell.ts
- sha256:cee44563d35ce9f3963437986c81a73a51073ded5780fcec148aba5cee1d4596  frontend/src/lib/components/shared/wetter-tab/ampelModell.ts
- sha256:a96f852b52b7edbfa72623686d9f6bc29ce56f11cf60e44c0617902461e90921  frontend/src/lib/components/shared/wetter-tab/wetterTabLaden.ts
- sha256:083608e72012008c9e2456d7b06e44f96ca38abceaa9474b19b568832440f3b5  frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts
- sha256:a25fa9e3bd7bf784475c2d2154005ae3c0d0b60dfc6c757b5907c9bf7de549d4  frontend/src/lib/components/trip-detail/HubOverview.svelte
- sha256:497be6ce03ae9ab0b66949ecfad06331ece11cb07d3d2fd63bc9e66b8923037b  src/services/placements_view_service.py

## Prüfbasis

- base: 11947a333fa527228479a21503972ddfb4bfeef6
- blob:8738dd65bfb15a78f69686617995329f04b3db32  frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte
- blob:e14d6aac2422e19233f4092a8c0efad14c4d51e6  frontend/src/lib/components/shared/hub-uebersicht/hubUebersichtModell.ts
- blob:994f68bb36592e4acd9aea4cd9839f11437aac9c  frontend/src/lib/components/shared/wetter-tab/ampelModell.ts
- blob:5544cdbac37c475adc3ce0e0442b6939598c1640  frontend/src/lib/components/shared/wetter-tab/wetterTabLaden.ts
- blob:709683f0df8a36b48f6656629063972691306631  frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts
- blob:19e68f3334bbd399145652695688971aef67a124  frontend/src/lib/components/trip-detail/HubOverview.svelte
- blob:de0e76d12baf174e024c7a414e29d25e1e8f7907  src/services/placements_view_service.py
- fp:6450b45cfcfebb9b76233be2642477b929dfb9d2df56f202f73ef96b5cc2bb43  frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte
- fp:8694621311c66228141184134fa4f04e4a80275c906043feb3a9482c8f01cb9d  frontend/src/lib/components/shared/hub-uebersicht/hubUebersichtModell.ts
- fp:5c96ad710df8e1f65edbe13bbb8a948bf20edbea779673dcb3845b95741f1204  frontend/src/lib/components/shared/wetter-tab/ampelModell.ts
- fp:3b12563ee7a4815ed0e2361ec4d94e204ed1964bd620deeb17a3efc19026ee59  frontend/src/lib/components/shared/wetter-tab/wetterTabLaden.ts
- fp:fe9dfeb1980368c5f9fb5f3e63c146d0d44abeef34d403edc35c3161dd3f2874  frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts
- fp:3b8535ee8f3a9f12239ba71011498e4acc72d596ae01f75e8e2e089dc50a8650  frontend/src/lib/components/trip-detail/HubOverview.svelte
- fp:7e69f5cca71c01c05cd2e0dc5a1461c6e11dc05fc348bbf763c6e752a77069de  src/services/placements_view_service.py

## Geprüfte Dateien

- sha256:5041151db40a18cde2810e3772506005a8d3c70d8de4a22b187a909b3bfc920d  frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte
- sha256:55f8ae48d872b568fb13f0ae071db3a04c16c6f066bd3a072324a074fa47947c  frontend/src/lib/components/shared/hub-uebersicht/hubUebersichtModell.ts
- sha256:cee44563d35ce9f3963437986c81a73a51073ded5780fcec148aba5cee1d4596  frontend/src/lib/components/shared/wetter-tab/ampelModell.ts
- sha256:a96f852b52b7edbfa72623686d9f6bc29ce56f11cf60e44c0617902461e90921  frontend/src/lib/components/shared/wetter-tab/wetterTabLaden.ts
- sha256:083608e72012008c9e2456d7b06e44f96ca38abceaa9474b19b568832440f3b5  frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts
- sha256:a25fa9e3bd7bf784475c2d2154005ae3c0d0b60dfc6c757b5907c9bf7de549d4  frontend/src/lib/components/trip-detail/HubOverview.svelte
- sha256:497be6ce03ae9ab0b66949ecfad06331ece11cb07d3d2fd63bc9e66b8923037b  src/services/placements_view_service.py

## Prüfbasis

- base: 11947a333fa527228479a21503972ddfb4bfeef6
- blob:8738dd65bfb15a78f69686617995329f04b3db32  frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte
- blob:e14d6aac2422e19233f4092a8c0efad14c4d51e6  frontend/src/lib/components/shared/hub-uebersicht/hubUebersichtModell.ts
- blob:994f68bb36592e4acd9aea4cd9839f11437aac9c  frontend/src/lib/components/shared/wetter-tab/ampelModell.ts
- blob:5544cdbac37c475adc3ce0e0442b6939598c1640  frontend/src/lib/components/shared/wetter-tab/wetterTabLaden.ts
- blob:709683f0df8a36b48f6656629063972691306631  frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts
- blob:19e68f3334bbd399145652695688971aef67a124  frontend/src/lib/components/trip-detail/HubOverview.svelte
- blob:de0e76d12baf174e024c7a414e29d25e1e8f7907  src/services/placements_view_service.py
- fp:6450b45cfcfebb9b76233be2642477b929dfb9d2df56f202f73ef96b5cc2bb43  frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte
- fp:8694621311c66228141184134fa4f04e4a80275c906043feb3a9482c8f01cb9d  frontend/src/lib/components/shared/hub-uebersicht/hubUebersichtModell.ts
- fp:5c96ad710df8e1f65edbe13bbb8a948bf20edbea779673dcb3845b95741f1204  frontend/src/lib/components/shared/wetter-tab/ampelModell.ts
- fp:3b12563ee7a4815ed0e2361ec4d94e204ed1964bd620deeb17a3efc19026ee59  frontend/src/lib/components/shared/wetter-tab/wetterTabLaden.ts
- fp:fe9dfeb1980368c5f9fb5f3e63c146d0d44abeef34d403edc35c3161dd3f2874  frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts
- fp:3b8535ee8f3a9f12239ba71011498e4acc72d596ae01f75e8e2e089dc50a8650  frontend/src/lib/components/trip-detail/HubOverview.svelte
- fp:7e69f5cca71c01c05cd2e0dc5a1461c6e11dc05fc348bbf763c6e752a77069de  src/services/placements_view_service.py
