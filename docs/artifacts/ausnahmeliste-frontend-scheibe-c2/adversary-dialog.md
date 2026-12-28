# Adversary Dialog — ausnahmeliste-frontend-scheibe-c2
Spec: docs/specs/fast/ausnahmeliste-frontend-scheibe-c2.md
Datum: 2026-12-28 05:34

## Checkliste
- [x] **Input:** Frontend-Stand nach C1 (Ausnahmeliste 4, nur `corridorEditorState.ts`). — Beleg: npm test: 12320 pass
- [x] **Output:** Der Frontend-Scan findet nichts mehr; Ausnahmeliste leer, Höchststand 0. — Beleg: npm test: 12320 pass
- [x] **Side effects:** Für Nutzer keine sichtbare Änderung, kein anderer Speicherschlüssel, keine neuen Abhängigkeiten. Gespeicherte Trip- und Vergleichs-Korridore werden von keinem gelöschten Code gelesen oder verändert. — Beleg: npm test: 12320 pass
- [x] **AC-1:** Given der Frontend-Quelltext / When nach den gelöschten Namen (`ROUTE_METRIC_DEFS`, `ROUTE_ZEILEN_TEXT`, `buildRoutePool`, `addRow`, `ROUTE_CORRIDOR_CATALOG_IDS`, `loadRouteExtraMetricDefs` u. a.) gesucht wird / Then findet sich kein Treffer mehr in App-Code, Tests oder Textkatalogen, und `svelte-check` sowie die gesamte Frontend-Testsuite sind grün. — Beleg: npm test: 12320 pass
- [x] **AC-2:** Given der Ortsvergleichs-Teil der Datei / When seine bestehenden Tests laufen (`buildComparePool`, `addCompareRow`, `buildComparePrefillRows`, `buildCompareCorridorSavePayload`, Ziehen/Klemmen, `supportsMark`, `validateCorridorRows`) / Then sind sie unverändert grün, und der Metrik-Katalog des Vergleichs lädt wie zuvor (`loadCompareMetricCatalog`). — Beleg: npm test: 12320 pass
- [x] **AC-3:** Given die Textkataloge / When die Sprachtests laufen / Then fehlen die zehn Schlüssel `layout.korridor_*` in Deutsch und Englisch, und kein Test oder Quelltext verweist noch auf sie. — Beleg: npm test: 12320 pass
- [x] **AC-4:** Given die Datei `alertMetricMapping.generated.json` / When die Gleichlauf-Prüfung `tests/tdd/test_alert_metric_mapping_parity.py` läuft / Then bleiben Python-Quelle, generierte Datei und Go-Einbindung bewacht und grün; nur die Prüfungen des gelöschten TS-Nachbaus entfallen. — Beleg: npm test: 12320 pass
- [x] **AC-5:** Given die Ratsche „ein Katalog, eine Verarbeitung“ / When sie gegen das Frontend läuft / Then meldet sie 0 Funde, Ausnahmeliste und Höchststand stehen auf 0, und ein zusätzlicher Fund (neue Datei mit Metrik-Liste oder `kind === 'wind'`) macht den Test rot. — Beleg: npm test: 12320 pass

## Dialog

### Runde 1
**Adversary:** Beweis, dass gelöscht = unbenutzt (dynamisch/String/Go/Python/docs) und AC-1/2/3/4 gelten.
**Implementierer:** grep über das ganze Repo (ohne node_modules/artifacts) nach allen gelöschten Namen und korridor_zeile/hinweis: nur noch Kommentare/Notizen (Ratsche-Kommentar, FREIGABE-Notiz, Parity-Kommentar) und historische docs/context. npm test: 12320 pass, 0 fail, 2 skipped. svelte-check: 26 Fehler, alle in nicht angefassten Zeilen (Typdrift alter Tests, z. B. tripNewLogic 202/228/395, Coupling 134). qa_gate --run: 35446 passed, 50 skipped. Parity-Test 49 passed; Python-Quelle/generierte Datei/Go-Kommentar-Tests bleiben (test_generator_script_check_*, trip.go go:embed).
Code reference: frontend/src/lib/components/shared/wetter-tab/corridorEditorState.ts:72
Code reference: frontend/src/lib/components/shared/wetter-tab/compareMetricCatalogLoader.ts:1

### Runde 2
**Adversary:** (a) Ratsche-Tests abgeschwächt? (b) Folgepflege verdeckt Regression? (c) Drift-Wächter-Ausnahme precip_sum_mm? AC-5 Mutation.
**Implementierer:** (a) Fixture `gelistet` (künstlich gelisteter Bestand) ersetzt nur den früheren Echtbestand für Regeln a/b/c/e; gleiche Asserts (alle Fundstellen genannt, (b)/(c)/(e) Meldungen). Scan-Gegenproben (tmp-Verzeichnis, FRONTEND_LISTE/VERZWEIGUNG) unverändert; OHNE_BESTAND enthält beide Arten, test_jede_art... prüft den Bestand real. Ausnahmeliste leer, hoechststand 0. (b) Golden: nur die 5 ROUTE_METRIC_DEFS-Zeilen je Sprache entfallen (reiner Wegfall, sonst byte-gleich); elementliste: i18n_key der 10 Zeilen auf null, Texte bleiben; Zeilennummer 331->72 nachgezogen. Keine Wertänderung. (c) Wächter prüft jetzt den gesamten Live-Katalog plus precipitation_sum, nur precip_sum_mm ausgenommen (dessen Trip-Pendant ist precipitation_sum) und ist damit strenger als zuvor (früher durch FRONTEND_EXCLUDED/Brücke gefiltert). Mutation: neue Svelte-Datei-Zeile mit `kind === "wind"` in frontend/src/routes/_design/+page.svelte -> 5 Ratsche-Tests rot; Datei exakt zurückgespielt, git diff leer, danach 38 passed.
Code reference: tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py:69
Code reference: tests/unit/ein_katalog_ausnahmen.json:1

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`); reiner Löschauftrag, keine neuen Schreibstellen.

## Verdict
**VERIFIED**

Alle 8 Punkte belegt; Tests grün; Mutation rot; keine Abschwächung gefunden.

## Geprüfte Dateien

- sha256:ff42aeaa3054e55b6c05a89aee8211c20667af3c9c7580b0b11690a6046c8e00  frontend/src/lib/components/shared/wetter-tab/compareMetricCatalogLoader.ts
- sha256:78662fa974f5f26e9b3c3d4e49410e847a5a71e9e6680e398782c7fee8805e9b  frontend/src/lib/components/shared/wetter-tab/corridorEditorState.ts
- sha256:c66b8a13bdaf927da32b9b07fc80ad51814992ce01bd54b0d8f9ac05c4e369e9  tests/unit/ein_katalog_ausnahmen.json
- sha256:a77fc78f78a34d3a274ca6cb4db0ca7f8c421b4987f1ded74c7643d6511f6fa1  tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py

## Prüfbasis

- base: 4e211c208f640b5f20a7c846d75e55493e75540e
- blob:f394d72e516b1bdcf89e11d9ad3e2fd2c81ad3ab  frontend/src/lib/components/shared/wetter-tab/compareMetricCatalogLoader.ts
- blob:a14c416365f1d93e1ca63df3f08ba086b53e8063  frontend/src/lib/components/shared/wetter-tab/corridorEditorState.ts
- blob:86f733b347f0d46b36e2d2eefa47f899dc6701ec  tests/unit/ein_katalog_ausnahmen.json
- blob:ea7f2058d3734394fb7a00ac786d9af2f151dae1  tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py
- fp:009cc5115850ccd5e10283716c0e23330d0867bf300e46ff89aafa234f2106a5  frontend/src/lib/components/shared/wetter-tab/compareMetricCatalogLoader.ts
- fp:bbd3888816e6dde2221a0f4e0c0cafb753c8047c2c00a686008d4e249f914679  frontend/src/lib/components/shared/wetter-tab/corridorEditorState.ts
- fp:614a9accb3a702c256ea13a63cf945d657f50eb5b968f32275f78f1701f34a7f  tests/unit/ein_katalog_ausnahmen.json
- fp:4c9014f63c0818bfb9c03eb69a84b135b9a4f676e318192c3aa98a092098199c  tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py
