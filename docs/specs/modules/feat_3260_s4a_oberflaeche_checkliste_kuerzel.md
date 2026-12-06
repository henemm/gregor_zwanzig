---
entity_id: feat_3260_s4a_oberflaeche_checkliste_kuerzel
type: feature
created: 2026-12-05
updated: 2026-12-05
status: draft
supersedes: [feat_2417_kurzform_englisch (AC-9, AC-10), feat_3297_trip_pfad_ohne_altfelder (AC-5), issue_568_home_redesign (5 Schritte)]
version: "1.0"
workflow: feat-3260-s4-oberflaeche
tags: [startseite, checkliste, kuerzel, i18n, issue-3260, issue-3813, issue-3814, issue-3815]
---

# Oberfläche Scheibe 1: Startseiten-Checkliste, Kürzel-Hilfe ohne „C", Orte-Text (Issue #3260, Schritt 4)

## Approval

- [ ] Approved

PO-Freigabe des Auftrags 2026-11-21 (E1 bis E5, T1 bis T9). Diese Spec deckt nur Scheibe 1 ab: #3813, #3814 und aus #3815 den Teil (1). Die ACs sind aus AC-4.3 und AC-4.4 verfeinert.

## Purpose

Die Startseite soll bei jedem Trip und Orts-Vergleich nur Einrichtungs-Schritte nennen, die es als Reiter wirklich gibt (ADR-0109), und die Kürzel-Hilfe (KUERZEL/CODES) soll nur Kürzel erklären, die in einer SMS vorkommen können. Ein Rest-Text der Orte-Aktivierung („Idealwerte") wird auf die heutige Begriffswelt gebracht.

## Source

- **File:** `frontend/src/lib/utils/cockpitHelpers568.ts`
- **Identifier:** `setupStepTrip`, `setupStepCompare`
- **Weitere Stellen:** `frontend/src/routes/+page.svelte` (`TRIP_TAB_MAP`, CTA), `frontend/src/lib/i18n/messages/{de,en}/bausteine.json` und `vergleich.json`, `src/services/trip_command_processor.py` (`_CODES_WEITERE`, `codes_text`), `src/app/metric_catalog.py` (Metrik `confidence`)

Schicht: Frontend (SvelteKit) und Python-Core (`src/services/`, `src/app/`). Keine Go-API, kein Go-Proxy.

## Ist / Soll

| Stelle | Ist | Soll |
|---|---|---|
| Trip-Checkliste | Route · Etappen · Wetter · Layout je Kanal · Reports | Etappen · Wetter · Zustellung |
| Vergleich-Checkliste | Vergleich · Orte · Wetter · Layout je Kanal · Versand | Orte · Wetter · Zustellung |
| Start-Kachel Trip ohne Etappen | CTA nach Index des ersten offenen Schritts | CTA „/trips/new" nur wenn keine Etappen; sonst Reiter des ersten offenen Schritts |
| KUERZEL/CODES-Antwort | enthält „C" (Vorhersage-Verlässlichkeit) | ohne „C"; jedes Kürzel ist in einer SMS erzeugbar |
| `vergleich.aktivierung.entwurf_text` | nennt „Idealwerte" / „target ranges" | ohne diese Begriffe, DE und EN |

## Entscheidungen (Tech Lead, aus der Analyse übernommen)

- Trip-Schritte: **Etappen** (mindestens eine Etappe mit Datum) · **Wetter** (nur: Metriken gewählt; „Was steht wo" gehört zum Reiter Wetter, ADR-0109/0124) · **Zustellung** (Morgen- oder Abend-Report aktiv).
- Vergleich-Schritte: **Orte** (mindestens ein Ort, bereits so seit #3587) · **Wetter** · **Zustellung** (aktiver Versand).
- Neuer Katalog-Schlüssel `bausteine.checkliste.zustellung` (Zustellung / Delivery). Entfallen: `route`, `layout`, `reports`, `vergleich`. Bleibt: `versand` (wird von `HubUebersicht.svelte` genutzt).
- `TRIP_TAB_MAP` in `+page.svelte` folgt der neuen Reihenfolge; die CTA-Entscheidung hängt nicht mehr am Index 0.
- „C" wird am Metrik-Katalog (`confidence`, `kuerzel_bedeutung_*`) und in `_CODES_WEITERE` entfernt, weil `codes_text` alle Katalog-Bedeutungen einsammelt. Die Metrik `confidence` bleibt intern und als Verlässlichkeits-Hinweis in der Mail (ADR-0093, #2233, #710).
- Zweisprachigkeit nur über den Katalog (ADR-0104); Protokoll-Token werden nicht übersetzt.

## Estimated Scope

- **LoC:** ca. 170, davon ca. 80 Tests (Grenze 250 eingehalten)
- **Files:** 7 Produktdateien, dazu Tests, Goldens, Schnappschüsse
- **Effort:** medium

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `frontend/src/lib/utils/cockpitHelpers568.ts` | MODIFY | Trip: Etappen · Wetter (nur Metriken) · Zustellung (morning oder evening); Vergleich: Orte (≥1) · Wetter · Zustellung (aktiver Versand); Kommentare nachziehen |
| `frontend/src/routes/+page.svelte` | MODIFY | `TRIP_TAB_MAP = ['etappen','wetter','zustellung#versand']`; CTA `/trips/new` nur bei `stages.length===0`; `compareCta.ts` bleibt (id-basiert) |
| `frontend/src/lib/i18n/messages/de/bausteine.json`, `en/bausteine.json` | MODIFY | neu `checkliste.zustellung`; entfernt `route`, `layout`, `reports`, `vergleich`; `versand` bleibt |
| `frontend/src/lib/i18n/messages/de/vergleich.json`, `en/vergleich.json` | MODIFY | `aktivierung.entwurf_text` ohne „Idealwerte" / „target ranges" |
| `src/services/trip_command_processor.py` | MODIFY | `_CODES_WEITERE` ohne `("C",)` |
| `src/app/metric_catalog.py` | MODIFY | `confidence` ohne `kuerzel_bedeutung_de/en` |
| `frontend/src/lib/issue_568_home_redesign.test.ts` | MODIFY | Soll auf drei Schritte, neue Labels |
| `frontend/src/lib/utils/__tests__/report_slot_aktiv.test.ts` | MODIFY | Suche nach `'Reports'` auf `'Zustellung'` |
| `frontend/src/lib/i18n/__tests__/deutsch_unveraendert.test.ts`, `keine_alten_reiternamen.test.ts` | MODIFY | Labels nachziehen |
| `frontend/src/lib/components/compare/__tests__/f10KatalogAnker.ts` | MODIFY | Katalog-Anker nachziehen |
| `tests/tdd/test_3260_s4a_oberflaeche.py` | CREATE | RED-Tests Kürzel (jedes Hilfe-Kürzel in einer SMS erzeugbar, kein „C") |
| `frontend/src/lib/utils/__tests__/startseite_checkliste_s4a.test.ts` | CREATE | RED-Tests Checkliste (Reihenfolge, done-Kriterien, CTA) mit echter Funktion, ohne Mock |
| `tests/tdd/test_kuerzel_eindeutig.py`, `tests/tdd/test_kurzform_befehle_englisch.py`, `tests/test_i18n_kuerzel_legende_und_aktionsknoepfe.py`, `tests/test_kanal_parser_register_drift.py` | MODIFY | „C" aus dem Soll nehmen |
| `tests/golden/inbound/kuerzel.{de,en}.txt`, `weitere.*`, `kurz_codes.*`, `kurz_weitere.*` | MODIFY | Goldens ohne „C" neu aufnehmen, Diff prüfen (nur die „C"-Zeile entfällt) |
| `docs/context/einstellungen_neu/daten/kuerzel_bedeutung.json`, `metriknamen.json` | MODIFY | Schnappschüsse nachziehen |
| `docs/specs/modules/feat_2417_kurzform_englisch.md`, `feat_3297_trip_pfad_ohne_altfelder.md`, `docs/specs/_archive/modules/issue_568_home_redesign.md` | MODIFY | überholte Aussagen markieren (siehe unten) |

### Nicht im Scope (Scheibe 2, eigener Workflow)

- #3815 Teil (2): Orte-Liste, Wetter-Knopf und `WeatherConfigDialog.svelte` entfernen (nur UI; gespeicherte `display_config` an Orten und Go-Endpunkte `/api/locations/{id}/weather-config` bleiben, Endpunkte gehen an #3819).
- #3815 Teil (3): Body von #2798 (überholter Soll-Satz „Vergleichstabelle ab zwei Orten") korrigieren.
- Keine Daten werden gespeichert, migriert oder gelöscht; kein datenbewegender Endpunkt.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `frontend/src/lib/components/molecules/SetupResumeCard.svelte` | Komponente | rendert die Schritte als Chips nach Label, nur Anzeige |
| `frontend/src/routes/_home/compareCta.ts` | Modul | id-basierte CTA des Vergleichs, bleibt unverändert |
| `frontend/src/lib/components/shared/hub-uebersicht/HubUebersicht.svelte` | Komponente | nutzt `bausteine.checkliste.versand`, Schlüssel bleibt |
| `src/app/metric_catalog.py` (`kuerzel_bedeutung_*`) | Modul | Quelle der Kürzel-Bedeutungen; `codes_text` sammelt alle ein |
| `src/services/placements_view_service.py` | Modul | Legende „Was steht wo" nutzt `kuerzel_bedeutung`; confidence ist nicht wählbar, daher keine Änderung |
| ADR-0109 (Reiter), ADR-0093 und #2233 (Verlässlichkeit), ADR-0104 (Zweisprachigkeit), ADR-0095 (Kanal-Parität) | ADR | Begründung der Entscheidungen |

## Implementation Details

1. `setupStepTrip` liefert drei Schritte (Etappen, Wetter, Zustellung) mit den oben genannten `done`-Kriterien; `setupStepCompare` ebenso (Orte, Wetter, Zustellung). Labels nur über `tr()` aus dem Katalog.
2. `+page.svelte`: `TRIP_TAB_MAP` auf die drei Reiter; „erster offener Schritt" bestimmt den Reiter. Für einen Trip ohne Etappen führt die CTA zu `/trips/new`, sonst in den Reiter des ersten offenen Schritts. Alle Stellen prüfen, die `firstOpen` als Index nutzen (Risiko: Index-Abhängigkeit).
3. Katalog DE und EN: Schlüssel anlegen bzw. entfernen; vor dem Entfernen Aufrufer jedes Schlüssels per Suche prüfen.
4. `confidence`-Eintrag im Metrik-Katalog verliert nur `kuerzel_bedeutung_*`, die Metrik selbst bleibt. `_CODES_WEITERE` wird `(("SD",), ("Z:","MAX","M:"))`. Es darf kein anderes „C" in die Hilfe rutschen: die Bewölkung hat `compact_label="C"`, in der SMS steht aber CT (Test sichert das).
5. `entwurf_text` neu formulieren mit den heutigen Begriffen (Metriken, Wertebereiche statt „Idealwerte"), DE und EN.
6. Goldens und Schnappschüsse neu aufnehmen, Diff prüfen.
7. Keine Funktion über 50 Zeilen; keine Gate-Konfiguration und keine menschliche Sperre nötig.

## Expected Behavior

- **Input:** Startseite eines angemeldeten Nutzers (DE oder EN) mit Trips und Orts-Vergleichen; Kürzel-Anfrage KUERZEL oder CODES über E-Mail, Telegram oder Premium-SMS (SMS-Eingang ist derselbe Befehls-Parser).
- **Output:** Kacheln zeigen genau drei Schritte, die den Reitern entsprechen; die Kürzel-Antwort nennt nur Kürzel, die in einer SMS vorkommen können.
- **Side effects:** keine; es werden keine Daten gespeichert oder gelöscht.

## Test Plan

### Automated Tests (TDD RED)

Kern-Schicht, deterministisch, ohne Netz, ohne Mock-Theater. Rot nachgewiesen vor der Änderung.

- [ ] GIVEN Trip mit Etappe samt Datum, ohne Metriken, ohne Report WHEN `setupStepTrip` aufgerufen THEN genau drei Schritte in der Reihenfolge Etappen, Wetter, Zustellung; nur der erste erledigt.
- [ ] GIVEN Trip mit Metriken, aber ohne aktiven Morgen- oder Abend-Report WHEN `setupStepTrip` THEN Wetter erledigt, Zustellung offen; mit aktivem Abend-Report Zustellung erledigt.
- [ ] GIVEN Orts-Vergleich mit einem Ort, Metriken und aktivem Versand WHEN `setupStepCompare` THEN Orte, Wetter, Zustellung alle erledigt; ohne Ort ist Orte offen.
- [ ] GIVEN Trip ohne Etappen WHEN Start-Kachel erzeugt THEN CTA führt zu `/trips/new`; mit Etappen zum Reiter des ersten offenen Schritts.
- [ ] GIVEN Katalog DE und EN WHEN alle Schritt-Labels gelesen THEN keines lautet Route, Layout je Kanal, Reports oder Vergleich; `checkliste.zustellung` existiert in beiden Sprachen, `checkliste.versand` bleibt.
- [ ] GIVEN `codes_text()` in DE und EN WHEN die Antwort erzeugt THEN enthält sie kein „C" als Kürzel; Golden `kuerzel.*`, `weitere.*`, `kurz_codes.*`, `kurz_weitere.*` stimmen.
- [ ] GIVEN jedes in `codes_text()` genannte Kürzel WHEN ein SMS-Text mit dem passenden Wetter über den echten Builder erzeugt wird THEN kommt das Kürzel in einer SMS vor (Gegenprobe: ein erfundenes Kürzel lässt den Test rot werden).
- [ ] GIVEN `entwurf_text` in DE und EN WHEN gelesen THEN enthält er weder „Idealwerte" noch „target ranges".
- [ ] GIVEN KUERZEL-Anfrage über E-Mail, Telegram und Premium-SMS WHEN beantwortet THEN gleicher Inhalt (ADR-0095).
- [ ] Umgeschriebene Altfälle (`issue_568_home_redesign`, `report_slot_aktiv`, `deutsch_unveraendert`, `keine_alten_reiternamen`, `test_kuerzel_eindeutig`) grün; `svelte-check` und `node --test` grün.

Adversary-Gegenprobe: Wiedereinfügen von `("C",)` in `_CODES_WEITERE` oder von `kuerzel_bedeutung` an `confidence` muss den Erreichbarkeits-Test brechen; ein zusätzlicher vierter Schritt muss den Checklisten-Test brechen.

Staging: `/e2e-verify` prüft die Startseite DE und EN sowie eine echte KUERZEL-Antwort.

## Acceptance Criteria

- **AC-1:** Given ein angemeldeter Nutzer mit einem Trip, der eine Etappe mit Datum hat / When er die Startseite auf Deutsch öffnet / Then zeigt die Trip-Kachel genau die Schritte Etappen, Wetter und Zustellung, und nur Etappen ist erledigt.
  - Test: echte Funktion `setupStepTrip` mit echtem Trip-Objekt; Labels aus dem deutschen Katalog.

- **AC-2:** Given derselbe Trip / When der Nutzer die Startseite auf Englisch öffnet / Then lauten die drei Schritte aus dem englischen Katalog, und keiner heißt Route, Layout, Reports oder Vergleich.
  - Test: Sprache EN, Schritt-Labels gegen Katalogwerte; Alt-Labels dürfen nirgends auftauchen.

- **AC-3:** Given ein Trip mit gewählten Metriken, aber ohne aktiven Morgen- oder Abend-Report / When die Startseite die Schritte bewertet / Then ist Wetter erledigt und Zustellung offen; schaltet der Nutzer den Abend-Report ein, ist Zustellung erledigt.
  - Test: zwei Zustände desselben Trips; Wetter richtet sich nur nach den Metriken, nicht nach „Was steht wo".

- **AC-4:** Given ein Orts-Vergleich mit mindestens einem Ort / When die Startseite ihn bewertet / Then sind die Schritte Orte, Wetter und Zustellung, Orte ist ab dem ersten Ort erledigt, und Zustellung ist erledigt, sobald ein Versand aktiv ist.
  - Test: echte Funktion `setupStepCompare`; Fälle ohne Ort, mit einem Ort, mit aktivem Versand.

- **AC-5:** Given ein Trip ohne Etappen / When der Nutzer auf der Startseite die Aktion der Kachel wählt / Then führt sie zum Anlegen von Etappen (`/trips/new`); hat der Trip Etappen, führt sie in den Reiter des ersten offenen Schritts.
  - Test: CTA-Auswahl mit beiden Zuständen; kein Index-Vergleich mehr auf 0.

- **AC-6:** Given ein Nutzer fragt per E-Mail, Telegram oder Premium-SMS nach KUERZEL oder CODES / When die Antwort erzeugt wird / Then enthält sie kein Kürzel „C" (Vorhersage-Verlässlichkeit), und der Inhalt ist in allen Kanälen gleich.
  - Test: echter Befehls-Parser je Kanal-Eingang; Goldens `kuerzel.*` und `kurz_codes.*` in DE und EN ohne „C".

- **AC-7:** Given die Kürzel-Hilfe in Deutsch und Englisch / When jedes dort genannte Kürzel mit einem passenden Wetterbild über den echten SMS-Builder erzeugt wird / Then kommt jedes Kürzel in mindestens einer SMS vor, es gibt kein Kürzel, das nie erscheint.
  - Test: Erreichbarkeits-Test über alle Kürzel der Hilfe; Gegenprobe mit erfundenem Kürzel rot.

- **AC-8:** Given der Aktivierungs-Entwurf des Orts-Vergleichs / When der Nutzer den Text auf Deutsch oder Englisch sieht / Then kommen die Wörter „Idealwerte" und „target ranges" nicht mehr vor, und der Text beschreibt die heutigen Einstellungen.
  - Test: Katalogtext beider Sprachen gelesen; ohne Dateiinhalt-Prüfung des Quelltextes.

- **AC-9:** Given die Metrik Verlässlichkeit (`confidence`) / When Mail oder Metrik-Auswahl erzeugt werden / Then bleibt sie unverändert als Verlässlichkeits-Hinweis in der Mail und ist weiterhin nicht wählbar, nur ohne SMS-Kürzel.
  - Test: bestehende Tests zu #710 und #2233 grün; Katalogeintrag ohne `kuerzel_bedeutung_*`.

- **AC-10:** Given die bereits umgesetzten Punkte AC-4.1, AC-4.2 und AC-4.5 (Schalter Großwetterlage und Kurz-Zusammenfassung unter „Was steht wo") / When der Workflow sie prüft / Then sind sie mit Beleg als erfüllt dokumentiert und werden nicht neu gebaut.
  - Test: bestehende Tests zu `WasStehtWoKarte` und zum Briefing-Aufbau (Mail `html.py`, `plain.py`, Telegram `trip_briefing_aufbau.py`) laufen grün; Belege stehen im Issue-Kommentar.

## Bereits erfüllt (nur Beleg, nicht bauen)

- **AC-4.1/4.2/4.5:** Schalter Großwetterlage und Kurz-Zusammenfassung stehen unter „Was steht wo" (`WasStehtWoKarte.svelte:56-62`, Rework #3020), wirken in der Mail (`email/html.py:1184`, `plain.py:284`) und in Telegram über den gemeinsamen Briefing-Aufbau (`trip_briefing_aufbau.py:216`).
- **Orte-Hub-Kopf:** Text „Ab zwei Orten …" ist bereits korrigiert (`vergleich.hub.kopf.orte_erklaer`).

## Überholte Specs/ADR

- `docs/specs/modules/feat_2417_kurzform_englisch.md`, AC-9 und AC-10 („C" in CODES/KUERZEL): überholt, „C" entfällt (ADR-0093, #2233).
- `docs/specs/modules/feat_3297_trip_pfad_ohne_altfelder.md`, AC-5 (Schritt „Layout"): überholt, der Layout-Schritt entfällt.
- `docs/specs/_archive/modules/issue_568_home_redesign.md`: Aussage „5 Schritte" überholt, jetzt drei (ADR-0109).

## Known Limitations

- Die gespeicherten Daten bleiben unangetastet; Trips mit altem Stand zeigen nur die neue Bewertung, es wird nichts migriert.
- Teil (2) und (3) von #3815 folgen in Scheibe 2.

## Risiken

- `+page.svelte` nutzt Schritt-Positionen (`firstOpen`); Reihenfolge und Anzahl ändern sich, alle Verwendungen sind zu prüfen.
- Viele Label-Tests im Frontend hängen an alten Texten; jeder Treffer wird mit Aufrufer-Prüfung umgestellt.
- „C" taucht über den Katalog wieder auf, wenn nur die Gruppe gestrichen wird; deshalb Katalogeintrag entfernen.
- Goldens ändern sich; der Diff darf nur die „C"-Zeile zeigen.

## Definition of Done

- Neue und umgeschriebene Tests rot vor, grün nach der Änderung; Kern-Schicht komplett grün, `svelte-check` und Frontend-Tests grün.
- Adversary mit Mutations-Gegenprobe (Wirkort: `codes_text` und `setupStepTrip`).
- Deploy: Staging, `/e2e-verify` (Startseite DE und EN, KUERZEL-Antwort), Prod-Deploy, Selftest Exit 0. Issue #2233 wird danach geschlossen; #3815 bleibt offen bis Scheibe 2.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue; setzt ADR-0109 und ADR-0093 um
- **Rationale:** Die Checkliste folgt den vorhandenen Reitern, die Kürzel-Hilfe der tatsächlichen SMS; beides sind Folgen bestehender Entscheidungen, keine neue Architektur.

## Changelog

- 2026-12-05: Initial spec created (Scheibe 1: #3813 Checkliste, #3814 Kürzel-Hilfe ohne „C", #3815 Teil 1; PO-Freigabe 2026-11-21)
