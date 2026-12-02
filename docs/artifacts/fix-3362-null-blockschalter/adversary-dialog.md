# Adversary Dialog — fix-3362-null-blockschalter
Spec: docs/specs/modules/fix_3362_null_blockschalter.md
Datum: 2026-12-02 13:19

## Checkliste
- [x] **AC-1:** Given ein Blockschalter (Etappen-Kennzahlen, Vergleich zu gestern, Nacht-Block, Kurzfassung, Stabilität) steht gespeichert als `null`, When der Reiter Wetter lädt, Then zeigt der Schalter aus, wie die Mail ihn auswertet.
- [x] **AC-2:** Given der Schlüssel fehlt in den Daten, Then gilt weiter die Vorgabe an; `false` bleibt aus, `true` an.

## Dialog

### Runde 1
**Adversary:** Code reference: frontend/src/lib/components/shared/wetter-tab/wasStehtWoSpeicherung.ts:199 (`an = v !== false && v !== null`) und :205-209 (alle fuenf Schalter ueber `an()`). Renderer-Gegenpruefung: src/services/report_config_resolver.py:141 (`getattr(rc, f, True)` reicht gespeichertes None durch), src/output/renderers/trip_report.py:246 (`if not options.show_yesterday_comparison`), email/html.py:904 (`and show_stage_stats`) werten None per Wahrheitswert als aus; Nacht-Block: loader.py:1146 `data.get(..., True)` liefert bei null None, segment_weather.py:572 `if getattr(dc, ...)` = aus. placements_view_service.py:455-460 reicht den Wert unveraendert in `blocks`. Editor: WasStehtWoKarte.svelte:88, :170, :217 lesen ausschliesslich ueber `felderAusAntwort`. AC-1 stimmt also wie die Mail. Tests: 13/13 in rework_3036_bloecke_speicherung, breiter wetter-tab/__tests__: 1366 Tests, 1365 pass, 0 fail, 1 todo (nicht dieser Fall). Mutationen M1-M8 (22 Verfaelschungen, siehe Verdict) alle gefangen. Offene Frage: Fall `undefined` explizit vs. fehlend – JSON kennt keins, folgenlos.
Code reference: frontend/src/lib/components/shared/wetter-tab/wasStehtWoSpeicherung.ts:199
Code reference: frontend/src/lib/components/shared/wetter-tab/wasStehtWoSpeicherung.ts:205
Code reference: src/services/report_config_resolver.py:141

**Implementierer:** (nicht beteiligt, Kontextisolation)

### Runde 2
**Adversary:** Zweite Runde, Randfaelle. (a) Speichern nach null: Nutzer sieht aus, aendert anderen Schalter; `felderNutzlast` sendet nur Differenz zu `bezug` (= Anzeige aus), null wird nicht ueberschrieben – gewollt. Einschalten sendet `true`. (b) `hourly` und `email_format`/`telegram_style` bleiben bei null unveraendert (hourly null = an; Mutation M9 ueberlebt, aber ausserhalb Scope/Spec Out, daher LOW-Hinweis, kein Finding). (c) Sicherungskopie orig.ts per diff identisch, `git diff --stat -- frontend` leer. Keine Verfaelschung ueberlebt, im Scope.
**Implementierer:** (nicht beteiligt)

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict
**VERIFIED**

AC-1 und AC-2 bewiesen; 22 Mutationen gefangen, M9 (hourly, out of scope) ueberlebt als Hinweis.

## Geprüfte Dateien

- sha256:94c42fc79e58a3ace35bc6084cb5d4c89f91a2de8c85b4d81d89af15e0139f45  frontend/src/lib/components/shared/wetter-tab/wasStehtWoSpeicherung.ts
- sha256:8f611f499965bfcd4630fe1feb83260c85fbb481a1e4bef30e303fc200812b07  src/services/report_config_resolver.py

## Prüfbasis

- base: 9cbfced8949255bf75ddebc8cba961e4f98fb150
- blob:ae88a61c567b253277f78b4ac5feec299f56d57e  frontend/src/lib/components/shared/wetter-tab/wasStehtWoSpeicherung.ts
- blob:6d9da3bcc06b620d4d8ab14f0c3923733be9b64d  src/services/report_config_resolver.py
- fp:c924986b9b27e6cd64d3d3499491fd4ecdb835662b2aef7b5ea94065c41c05ca  frontend/src/lib/components/shared/wetter-tab/wasStehtWoSpeicherung.ts
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  src/services/report_config_resolver.py
