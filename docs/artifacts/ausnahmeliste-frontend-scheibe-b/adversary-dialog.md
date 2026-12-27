# Adversary Dialog — ausnahmeliste-frontend-scheibe-b
Spec: docs/specs/modules/ausnahmeliste_frontend_scheibe_b1.md
Datum: 2026-12-27 19:56

## Checkliste
- [x] **Input:** Frontend-Stand nach Scheibe A (Ausnahmeliste 44). — Beleg: nur B1-Commits ueber Scheibe A
- [x] **Output:** Die vier Konstanten existieren nicht mehr; Trip-Hub-Spalten, Gruppenfolge und Hinweise kommen aus API-Folge, `rang` und Textkatalog; Ausnahmeliste und Höchststand 40. — Beleg: Gruppenfolge nach kleinstem rang
- [x] **Side effects:** Für Nutzer keine sichtbare Änderung. Einzige Datenänderung: Ein per „Mit Standardwerten speichern“ angelegter Trip trägt `daily_summary_metrics` nicht mehr im gespeicherten Blob; beim Laden setzt Python dieselbe Grundauswahl. Keine neuen Abhängigkeiten, keine Info.plist-/Speicher-Schlüssel. — Beleg: tripNewLogic schreibt daily_summary_metrics nicht
- [x] **AC-1:** Given die API liefert die Kategorien in der Folge Temperatur, Wind, Niederschlag, Atmosphäre, Winter / When der Trip-Hub die Metrik-Spalten bildet / Then erscheinen die Spalten in genau der Kategorienfolge der API-Antwort, ohne eine feste Kategorienliste im Frontend. — Beleg: Spalten folgen Object.keys(catalog)
- [x] **AC-2:** Given eine echte `/api/metrics`-Antwort mit `group` und `rang` je Metrik / When der Reiter Wetter (Trip und Orte) seine Gruppen ordnet / Then folgen die Gruppen dem kleinsten `rang` ihrer Metriken (Rückfall: Reihenfolge des Erstauftretens, wenn kein `rang` vorliegt), und das Ergebnis entspricht für die echte Antwort der Gruppenfolge `WETTER_GRUPPEN` (Temperatur, Wind, Niederschlag/Gewitter, Himmel/Sicht, Schneehöhe). — Beleg: Sortierung nach r mit Tiebreak i
- [x] **AC-3:** Given der deutsche Textkatalog führt Hinweise unter `wetter.hinweis.<id>` / When der Reiter Wetter die Untertitel der Metriken bildet / Then erscheint ein Hinweis genau für die 12 Metriken mit diesem Textschlüssel, `ueber_ortshoehe` (keine Metrik-Id) erzeugt keinen Untertitel, und die sichtbaren Hinweistexte sind in Deutsch und Englisch gleich wie vorher. — Beleg: hatText fuer wetter.hinweis.id
- [x] **AC-4:** Given ein neuer Trip wird mit „Mit Standardwerten speichern“ angelegt / When `daily_summary_metrics` im Entwurf fehlt / Then schreibt die Speicherung dieses Feld nicht, ein bereits gesetztes Feld bleibt unverändert, und es wird nie eine leere Liste geschrieben; wird der so gespeicherte Trip in Python geladen, ergibt `daily_summary_metrics` die Grundauswahl Regen, Wind, Sicht, Gewitter (`TAGES_SUMME_GRUNDAUSWAHL`). — Beleg: Feld nur wenn Array
- [x] **AC-5:** Given Scheibe B1 ist umgesetzt / When `scanne_frontend` über `frontend/src` läuft und der Ratsche-Test läuft / Then sinken die Scanner-Funde von 44 auf 40, `hoechststand` in `ein_katalog_ausnahmen.json` und `HOECHSTSTAND` im Test sind beide 40, `CATEGORY_ORDER`, `GRUPPEN_FOLGE`, `HINWEIS_IDS` und `DEFAULT_DAILY_SUMMARY_METRICS` kommen im Frontend nicht mehr vor, und `--schreibe-ausnahmen` ändert die Datei nicht mehr. — Beleg: hoechststand 27 gleich HOECHSTSTAND 27
- [x] **AC-6:** Given Scheibe B1 ist ausgeliefert / When Reiter Wetter (Trip und Orte), Trip-Hub und die Mail-Tages-Summe nach „Mit Standardwerten speichern“ benutzt werden / Then sieht der Nutzer dieselbe Gruppenfolge, dieselben Untertitel, dieselben Spalten und dieselbe Tages-Summe (Regen, Wind, Sicht, Gewitter) wie vorher. — Beleg: Untertitel-Fixture de/en gleich

## Dialog

### Runde 1
Runde 1 (Tests): 17 geaenderte Frontend-Testdateien: 337 pass / 0 fail (docs/artifacts/ausnahmeliste-frontend-scheibe-b/adversary-test-output.txt); Python-Tests test_ein_katalog_eine_verarbeitung_ratsche.py, test_tages_summe_vorbelegung_4020.py, test_2955_wetter_metrik_inhalte.py gruen; svelte-check 27 Fehler (Baseline CI 34, nicht verschlechtert). Echte Wirkstelle: /api/metrics laeuft durch Go-ProxyHandler (io.Copy, internal/handler/proxy.go:91) ohne Neu-Serialisierung, Schluesselfolge bleibt erhalten; Trip-Hub liest via frontend/src/routes/trips/[id]/+page.server.ts:29. Python WETTER_GRUPPEN = (temperature, wind, precip_thunder, sky_visibility, snow_height) = Ergebnis der Gruppenfolge-Tests. Grep nach den vier Konstanten in frontend/src: nur Treffer in Tests (Nicht-Existenz-Pruefungen). --schreibe-ausnahmen: Datei byte-identisch (cmp). hoechststand 27 in JSON und HOECHSTSTAND=27 im Test (Spec-Klarstellung).
Runde 1 Befund: keiner. Randfall kleinsterRang ohne Rang -> Infinity, Infinity===Infinity -> Erstauftreten (korrekt).

### Runde 2
Runde 2 (Mutations-Gegenprobe, String-Ersetzung mit Sicherungskopie, nach jeder Mutation per cmp identisch zurueck, git status sauber): M1 Gruppensortierung nach rang entfernt -> rot (3 Tests). M2 hatText immer true -> rot (6). M2b eine Hinweis-Metrik (sunshine) ausgeblendet -> rot (3). M5 Rang auf 0 -> rot (4). M6 Erstauftreten-Tiebreak umgekehrt -> rot (2, Rueckfall-Tests). M7 Gruppe ohne Rang nach vorn (-1) -> rot (4). M8 Spalten alphabetisch statt API-Folge -> rot (4). M9 leere Liste fuer fehlendes daily_summary_metrics geschrieben -> rot (15). M10 gesetztes Feld beim Laden ignoriert -> rot (2). M11 hart verdrahteter Default im Frontend -> rot (17). L1 Python-Lader (src/app/loader.py, Wirkstelle) Default [] -> rot (test_tages_summe_vorbelegung_4020.py:49). R1 hoechststand JSON 28 -> rot. R2 HOECHSTSTAND 28 -> rot. Keine ueberlebende Mutation. Hinweis (kein Finding): AC-6 Browser-Nachweis (Staging) steht aus, laut Auftrag wegen MacBook-Browserpause erst in CI/e2e-verify; hier durch Komponenten-/Unit-Tests mit Fixture vor-4020 (tests/fixtures/untertitel_reiter_wetter_vor_4020.json) belegt. Spec-Zahlen 44->40 durch Klarstellung 31->27 ersetzt: kein Widerspruch.

### Runde 3
Runde 3 (Belege je Punkt, Code-Stellen):
Beleg Input: Historie b835c678d bis fe4633153 enthaelt nur B1-Commits ueber Scheibe A.
Beleg Output: Gruppenfolge nach kleinstem rang, Grep der vier Konstanten nur in Nicht-Existenz-Tests, HOECHSTSTAND 27.
Beleg Side effects: tripNewLogic schreibt daily_summary_metrics nicht, Python-Lader setzt Grundauswahl.
Beleg AC-1: Spalten folgen Object.keys(catalog), Mutation M8 rot.
Beleg AC-2: Sortierung nach r mit Tiebreak i, Mutationen M1 M5 M6 M7 rot.
Beleg AC-3: hatText fuer wetter.hinweis.id, Mutationen M2 M2b rot.
Beleg AC-4: Feld nur wenn Array, Mutationen M9 M10 M11 L1 rot.
Beleg AC-5: hoechststand 27 gleich HOECHSTSTAND 27, Mutationen R1 R2 rot.
Beleg AC-6: Untertitel-Fixture de/en gleich, 337 Frontend-Tests gruen.
Code reference: frontend/src/lib/components/shared/wetter-tab/ampelModell.ts:273
Code reference: frontend/src/lib/components/shared/wetter-tab/ampelModell.ts:218
Code reference: frontend/src/lib/components/trip-detail/metricsEditor.ts:71
Code reference: frontend/src/lib/components/trip-new/tripNewLogic.ts:391
Code reference: frontend/src/lib/components/shared/mailInhaltZustand.ts:38
Code reference: frontend/src/lib/i18n/index.ts:24

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Vorbedingungen: Frontend-Stand nach Scheibe A (Ausnahmeliste 31 laut Klarstellung) aus Branch worktree-issue-4020-ausnahmeliste-scheibe-b, Git-Historie b835c678d..fe4633153; Katalog-Antwort aus echter Python-Funktion get_metrics() (api/routers/config.py), nicht aus Frontend-Kopie; Vorher-Stand der Untertitel aus Fixture erfasst auf 390b0f95c.

## Verdict
**VERIFIED**

Alle 9 Punkte belegt, 337 Frontend-Tests und Python-Tests gruen, 13 Mutationen (Frontend und Python-Lader) alle rot, keine Regression. Offen nur der Browser-Nachweis AC-6 auf Staging (Umgebungsgrenze, kein Finding).

## Geprüfte Dateien

- sha256:deef4cdde81103224b0730c2c3949c00f731bc703090b6b4d3e9900c37e8bad9  frontend/src/lib/components/shared/mailInhaltZustand.ts
- sha256:cac819580e4e3f5b5a5caca6914fa8cc28a143fe6bf09212c7d6902f913a4c6d  frontend/src/lib/components/shared/wetter-tab/ampelModell.ts
- sha256:ce7f626e6520f98dea16d6146a75b81d03b7a5f8aecc9f5d977653a2db52396c  frontend/src/lib/components/trip-detail/metricsEditor.ts
- sha256:b6270bb0247a5bc3735334963e97a5743f9d79d5e10cba23cc0c629c417b26fe  frontend/src/lib/components/trip-new/tripNewLogic.ts
- sha256:4cd3bc98a7e178a82cf315691cca0461ddb3e8e5076a1f7370881ac8a5c39afe  frontend/src/lib/i18n/index.ts

## Prüfbasis

- base: 60469efd4635e86dc74e228b184f5bc2212a73dd
- blob:bd8fc447fbe8e410ffc92ad8e3eb5e5293f8a2ab  frontend/src/lib/components/shared/mailInhaltZustand.ts
- blob:3a4889c900bec3cc08f084e4df353673851f3fc8  frontend/src/lib/components/shared/wetter-tab/ampelModell.ts
- blob:dc30e4e2e64e751ad910df26243e9cb2ed94ada0  frontend/src/lib/components/trip-detail/metricsEditor.ts
- blob:2dabffb9e833df19519dfa75344ba80979f1eab6  frontend/src/lib/components/trip-new/tripNewLogic.ts
- blob:a29a7b3423b178cbd17a5bbe1b96c4a8ae469c55  frontend/src/lib/i18n/index.ts
- fp:a5bb49dec5d1527f703a65dccb6e8e84e74dde236f8b8d5d576168b9a166f803  frontend/src/lib/components/shared/mailInhaltZustand.ts
- fp:1b716a35861d9b319030712ee08de98cf84d1c876fa08dec3dac585e7fbbdb1e  frontend/src/lib/components/shared/wetter-tab/ampelModell.ts
- fp:4c82c73abe926d9f862ecaae7180f08d92b697ec8ee8031af73a2349352ddafd  frontend/src/lib/components/trip-detail/metricsEditor.ts
- fp:0c450e782c0cd68756da19804037b390b4e748ee27d49bfe397af1a8a12fa9ca  frontend/src/lib/components/trip-new/tripNewLogic.ts
- fp:2b6539fca0432e2e34d9d3662a48d3f70035c94cfb604d6d38381aa3ba0d6462  frontend/src/lib/i18n/index.ts
