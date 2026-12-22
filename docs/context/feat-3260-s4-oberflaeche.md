# Context: feat-3260-s4-oberflaeche

Paket aus Auftrag #3260 Schritt 4 („Oberfläche"), PO-Freigabe 2026-11-21 (E1–E5, T1–T9, „alles ohne Rückfrage").
Issues: #3813 (S4a Checkliste), #3814 (S4b Kürzel-Hilfe ohne „C"), #3815 (S4c Orte-Texte, Roh/Einfach-Dialog).
Stand main 34c6f5f05.

## Request Summary

- **S4a / AC-4.3:** Einrichtungs-Schritte der Startseiten-Kacheln nennen nur noch Reiter, die es gibt (ADR-0109: Übersicht · Etappen bzw. Orte · Wetter · Zustellung). Kein „Layout je Kanal", „Reports", „Vergleich". Orte-Schritt ab einem Ort erledigt (bereits so, #3587).
- **S4b / AC-4.4:** KUERZEL/CODES-Antwort ohne „C" (Vorhersage-Verlässlichkeit, ADR-0093, #2233); allgemein kein Kürzel, das in keiner SMS vorkommt. Danach #2233 schließen.
- **S4c:** (1) `vergleich.aktivierung.entwurf_text` nennt „Idealwerte"/„target ranges" → raus. (2) Orte-Liste: Dialog „Wetter" (`WeatherConfigDialog`) speichert `display_config` am einzelnen Ort; **am Code bestätigt: kein Renderer/Alarm liest Orts-`display_config`** (Orte-Pfad liest nur `preset.display_config`: `compare_alert.py:957-961`, `compare_alert_channels.py:77`, `compare_metric_catalog.py:217`; `loader.py:1723` serialisiert nur). (3) #2798-Body: überholter Soll-Satz „Vergleichstabelle ab zwei Orten" korrigieren.
- **Bereits erledigt (nicht bauen, nur belegen):** AC-4.1/4.2/4.5 Schalter Großwetterlage/Kurz-Zusammenfassung stehen unter „Was steht wo" (`WasStehtWoKarte.svelte:56-62`, Rework #3020), wirken in Mail (`email/html.py:1184`, `plain.py:284`) und Telegram über gemeinsamen Briefing-Aufbau (`trip_briefing_aufbau.py:216`). Text „Ab zwei Orten…" im Hub-Kopf ist bereits korrigiert (`vergleich.hub.kopf.orte_erklaer`).

## Related Files

| Datei | Relevanz |
|---|---|
| `frontend/src/lib/utils/cockpitHelpers568.ts:55-120` | `setupStepTrip` (Route, Etappen, Wetter, Layout je Kanal, Reports), `setupStepCompare` (Vergleich, Orte, Wetter, Layout je Kanal, Versand) |
| `frontend/src/routes/+page.svelte:139-148, 589-599` | Verbraucher der Setup-Schritte (`firstOpen`-Index!) |
| `frontend/src/lib/i18n/messages/{de,en}/bausteine.json:58-65` | Texte `bausteine.checkliste.*` |
| `src/services/trip_command_processor.py:481-488, 507-540` | `_CODES_WETTER`, `_CODES_WEITERE = (("SD",), ("C",), ("Z:","MAX","M:"))`, `codes_text()` |
| `src/app/metric_catalog.py:491-505` | Metrik `confidence` mit `kuerzel_bedeutung_{de,en}={"C": …}` (auch von `codes_text` über `bed` eingesammelt) |
| `src/services/placements_view_service.py:392-404` | Legende in „Was steht wo" nutzt `kuerzel_bedeutung` (nur für Metriken mit SMS-Haken; confidence nicht wählbar) |
| `tests/golden/inbound/kuerzel.{de,en}.txt` | Goldens mit „C" |
| `frontend/src/lib/i18n/messages/{de,en}/vergleich.json:18` | `entwurf_text` |
| `frontend/src/routes/locations/+page.svelte:10, 100-112, 168, 211-218` | Wetter-Knopf + Dialog + PUT `/api/locations/{id}/weather-config` |
| `frontend/src/lib/components/WeatherConfigDialog.svelte` | nur von Orte-Liste gemountet |
| `internal/router/router.go:345-346`, `internal/handler/*` | Location-weather-config-Endpunkte (Go) |

## Existing Patterns

- Checkliste: Labels per `tr()` aus Katalog, `done` aus Trip-/Preset-Feldern; Index-Reihenfolge wird in `+page.svelte` ausgewertet.
- Kürzel-Hilfe: eine Quelle je Zeichen (Katalog + `builder`/`hazard_symbols`), Golden-Vergleich in Tests.
- Toter UI-Code wird mit Aufrufer-Prüfung entfernt (#3774 Muster), gespeicherte Daten bleiben unangetastet (Daten-Schema-Regel).

## Dependencies / Dependents

- Tests mit alten Labels: `frontend/src/lib/issue_568_home_redesign.test.ts:88-176`, `utils/__tests__/report_slot_aktiv.test.ts:126` (sucht `'Reports'`), `i18n/__tests__/deutsch_unveraendert.test.ts:374-376`, `i18n/__tests__/keine_alten_reiternamen.test.ts:132`.
- Kürzel: `tests/test_i18n_kuerzel_legende_und_aktionsknoepfe.py`, `tests/test_kanal_parser_register_drift.py`, Goldens.
- WeatherConfigDialog: Erwähnungen in Wächter-/Testhilfen (`__tests__/dialogRahmenHook.mjs`, `f12KatalogAnker.ts`, `f12_reste_sprache.test.ts`, `bausteine_waechter_regeln.ts`, `issue_392_category_labels.test.ts`, `bug_499_skala_label.test.ts`, `MTabBar.svelte` Kommentar, `types.ts`).
- Specs: `docs/specs/_archive/modules/issue_568_home_redesign.md`, `docs/specs/modules/fix_2794_s3a_teil4b_befunde.md`; ADR-0109, ADR-0093, ADR-0097, ADR-0107 Nr. 1.

## Risks

- `+page.svelte` nutzt Schritt-Positionen (`firstOpen`) → Reihenfolge/Anzahl ändern prüfen.
- Kürzel „C" kollidiert mit Bewölkung `compact_label="C"` (`metric_catalog.py:602`) — das ist kein SMS-Kürzel (SMS nutzt CT); sicherstellen, dass nach Entfernen kein anderes „C" in die Hilfe rutscht (`bed` sammelt alle Katalog-Bedeutungen ein → Eintrag am Katalog entfernen, nicht nur Gruppe).
- Entfernen des Orte-Dialogs: Go-Endpunkte und gespeicherte `display_config` an Orten bleiben (keine Datenlöschung); ob Endpunkte mit entfernt werden → Analyse (Aufrufer).
- Zweisprachigkeit: neue/angepasste Texte DE+EN über Katalog (ADR-0104).
- Zwei-Nutzer-Test: Checkliste und Kürzel sind nutzerbezogen gerendert, aber ohne datenbewegenden Endpunkt; Dialog-Entfernung reduziert Endpunkt-Nutzung.

## Analysis

**Type:** Feature/Rework (Texte und Setup-Logik nach ADR-0109/ADR-0093), Auftrag #3260 Schritt 4.

**Schnitt (Tech-Lead-Entscheidung, LoC-Grenze ±250):**
- **Scheibe 1 (dieser Workflow, ~170 LoC):** #3813 (Checkliste) + #3814 (Kürzel-Hilfe ohne C) + aus #3815 nur der Text „Idealwerte“.
- **Scheibe 2 (eigener Workflow danach, ~290 LoC):** Rest #3815 — Orte-Liste: Wetter-Knopf + `WeatherConfigDialog.svelte` entfernen (nur UI; Daten bleiben; Go-Endpunkte `/api/locations/{id}/weather-config` bleiben und gehen an #3819, da `weather_config.go` Trip+Ort teilt und ~10 Go-Testdateien betroffen) + #2798-Body korrigieren.

### Affected Files (Scheibe 1)
| Datei | Change |
|---|---|
| `frontend/src/lib/utils/cockpitHelpers568.ts` | MODIFY: Trip = Etappen (mind. eine Etappe mit Datum) · Wetter (nur `hasMetrics`) · Zustellung (morning‖evening); Compare = Orte (≥1) · Wetter (`hasWetter`) · Zustellung (`hasActiveSend`); Kommentare |
| `frontend/src/routes/+page.svelte:139-158` | MODIFY: `TRIP_TAB_MAP = ['etappen','wetter','zustellung#versand']`; CTA `/trips/new` nur wenn `stages.length===0` (nicht mehr `firstOpen===0`); `compareCta.ts` ist nicht index-basiert, bleibt |
| `frontend/src/lib/i18n/messages/{de,en}/bausteine.json` | MODIFY: neu `bausteine.checkliste.zustellung` (Zustellung/Delivery); entfernen route, layout, reports, vergleich; `versand` bleibt (HubUebersicht.svelte:184,210) |
| `frontend/src/lib/i18n/messages/{de,en}/vergleich.json:18` | MODIFY: entwurf_text ohne Idealwerte/target ranges |
| `src/services/trip_command_processor.py:488` | MODIFY: `_CODES_WEITERE` ohne ("C",) |
| `src/app/metric_catalog.py:497-499` | MODIFY: confidence ohne `kuerzel_bedeutung_*` (Metrik bleibt, intern + Mail-Hinweis) |
| Tests/Goldens | MODIFY: `issue_568_home_redesign.test.ts`, `utils/__tests__/report_slot_aktiv.test.ts:126`, `i18n/__tests__/deutsch_unveraendert.test.ts:374-376`, `compare/__tests__/f10KatalogAnker.ts:41`, ggf. `checkliste_schluessel_im_katalog.test.ts`, `startseite_onboarding_render`, Glossar-Test; `tests/golden/inbound/{kuerzel,weitere,kurz_codes,kurz_weitere}.*`, `tests/tdd/test_kuerzel_eindeutig.py` (101, 283, 292, 402), `tests/tdd/test_kurzform_befehle_englisch.py`, Schnappschüsse `docs/context/einstellungen_neu/daten/{kuerzel_bedeutung,metriknamen}.json` |

### Scope / Risk
~170 LoC, davon ~80 Tests. Risiko mittel bei A (Index-Abhängigkeit CTA, viele Label-Tests), niedrig bei B/Text. Kein datenbewegender Endpunkt; nichts wird gespeichert oder gelöscht.

### Technical Approach / Entscheidungen
- **Wetter-Schritt Trip = nur Metriken**, nicht Metriken UND Layout: „Was steht wo“ ist Teil des Reiters Wetter (ADR-0109/0124), Compare prüft ebenfalls nur Metriken; UND ließe einen eingerichteten Trip als offen erscheinen.
- **Etappen-Schritt** behält das Kriterium „mind. eine Etappe mit Datum“ (Route-Schritt entfällt, ist kein Reiter). CTA: keine Etappen → Anlegen; sonst Reiter des ersten offenen Schritts.
- **Kürzel „C“** am Katalog entfernen, nicht nur in der Gruppe (`codes_text` sammelt alle Katalog-Bedeutungen ein); Test prüft, dass jedes Kürzel der Hilfe in einer SMS vorkommen kann (alle übrigen laut Builder-Prüfung erzeugbar: Z:/MAX/M:, SD, VS, HP, FZ …).
- Überholte Spec-Aussagen: `feat_2417_kurzform_englisch.md` AC-9/AC-10 („C“ in CODES/KUERZEL), `feat_3297_trip_pfad_ohne_altfelder.md` AC-5 (Layout-Schritt), `issue_568_home_redesign.md` (5 Schritte) → in Spec als überholt benennen.

### Dependencies
`SetupResumeCard.svelte` (rendert Chips keyed by label, nur Anzeige), `compareCta.ts` (id-basiert), `HubUebersicht.svelte` (nutzt `bausteine.checkliste.versand`).

### Open Questions
Keine Produktfrage offen: alles aus E1–E5/T1–T9, ADR-0109, ADR-0093 ableitbar. Bereits erledigt und nur zu belegen: AC-4.1/4.2/4.5 (Schalter unter „Was steht wo“, Rework #3020).
