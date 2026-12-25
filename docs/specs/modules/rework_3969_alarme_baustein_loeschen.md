---
entity_id: rework_3969_alarme_baustein_loeschen
type: refactor
created: 2026-12-25
updated: 2026-12-25
status: implemented
workflow: refactor-3969-alarme-baustein-loeschen
issue: 3969
epic: 2791
supersedes: []
version: "1.0"
tags: [frontend, waisen, loeschen, alarme, "#3969", "#3962", "#3094"]
---

# Rework #3969: Toten Alarme-Baustein löschen

## Approval

- [ ] Approved

## Purpose

Seit #3962 baut keine Seite mehr den alten Alarme-Baustein ein. Er und alles, was nur er benutzt, verschwinden aus dem Code, damit keine zweite Stelle für Alarm-Einstellungen vorgetäuscht wird (ADR-0097). Für Nutzer ändert sich nichts Sichtbares, und jeder Speicherauftrag bleibt gleich.

## Source

- **File:** `frontend/src/lib/components/shared/AlarmeTab.svelte` samt den 18 weiteren Dateien in `BEKANNTE_WAISEN` (`frontend/src/lib/__tests__/waisen_waechter.test.ts`)
- **Identifier:** `BEKANNTE_WAISEN`, `OBERGRENZE_WAISEN`, `alarmeReiter` (`tripMehrreiterPruefstand.ts`), `applyAlarm*` (`tripNewLogic.ts`), `alarmePropsAus`

Schicht: nur Frontend, dazu Testdaten und Doku. Kein Go-, kein Python-Produktionscode. Trip/Vergleich-Teilung: kein neuer Baustein. Mandantentrennung: keine Nutzerdaten bewegt. Kanäle: kein Inhalt betroffen.

## Estimated Scope

- **LoC:** neu unter 100 Zeilen App-Code, Löschung rund 2 500 Zeilen App-Code samt Tests und Goldens zusätzlich
- **Files:** 19 Produktionsdateien gelöscht, rund 8 gekürzt, dazu Tests
- **Effort:** medium

## Scope

### Gelöscht (19 Dateien, unter `frontend/src/lib/`)

- `components/alerts-tab/`: `AlertCooldownCard`, `AlertMetricChannelsBlock`, `AlertMetricLevelRow`, `AlertMetricLevelTable`, `AlertQuietHoursCard` (`.svelte`), `alertMetricTable.ts`
- `components/molecules/BegriffErklaerung.svelte`
- `components/shared/`: `AlarmeTab`, `AlertChannelPicker`, `ChannelToggle`, `TelegramKurzstilToggle` (`.svelte`)
- `components/shared/alarme-tab/`: `activeAlertMetricsFromCatalog.ts`, `alarmeTabSections.ts`, `tripAlertMetricsFromCatalog.ts`
- `components/ui/popover/` (vier Dateien)
- `utils/alertMetricLabels.ts`

### Gekürzt (nur, was durch die Löschung keinen Aufrufer mehr hat)

| Datei | Entfällt |
|---|---|
| `components/trip-new/tripNewLogic.ts` | `applyAlarm*`, Feld `metricChannels`, Feld `metricLevels` (der Auftrag trägt weiter `metric_alert_levels: {}`) |
| `components/compare/alarmePropsAus.ts` | `alarmePropsAus` samt nur dort benutzter Helfer; `reconstructCompareAlertChannels` bleibt |
| `alerts-tab/alarmAbAnzeige.ts`, `alarme-tab/alertMetricChannels.ts`, `alarme-tab/alertChannelState.ts`, `i18n/metricLabel.ts`, `shared/infoboxKeys.ts` | Exporte, die nur der alte Baustein aufrief |
| Kataloge DE und EN | `info.alarme.*`, `tip.*` und alle `alarme.*`-Texte ohne Verwender; dynamisch gebildete Schlüssel (`alarm_ab.stufe.*`, `kanaele.stufe.*`) bleiben |
| `TripNewEditor.svelte`, `CompareNewEditor.svelte` | nur veraltete Kommentare und der Name `alarmeCatalog` |
| Doku `frontend_components.md`, `architecture.md`, `api_contract.md`, `gates_und_ratschen.md` | Nennungen des Bausteins als Bedienstelle |

### Tests

- Reine Tests des Bausteins, ihr Prüfstand `f7Pruefstand.ts` und `tests/golden/f7_alarme_tab/` entfallen. Vor jedem Löschen wird geprüft, ob der Test nebenbei Lebendes absichert. Fehlt dafür ein anderer Test, zieht die Zusicherung an die lebende Stelle um (Liste im Issue-Kommentar „Löschkarte“, Abschnitt 1, als „unsicher“ markierte Fälle).
- `tripMehrreiterPruefstand.ts` verliert `alarmeReiter`. Die 13 Testdateien nutzen danach die lebenden Reiter Zustellung (Alarm-Kanäle, Dringlichkeit, Stille Stunden, Mindest-Ruhezeit) und Wetter (Alarm ab, amtliche Warnungen). Zahl und Sinn der Szenarien (Konflikt, Wiederholung, Reiterwechsel, Verlassen der Seite) bleiben.
- Der eingefrorene Übersetzungs-Golden wird nicht geändert; entfallene Schlüssel stehen in einer benannten Liste im Test.
- Browser-Tests, die den Baustein noch erwarten, werden bereinigt oder gelöscht; Zahlen der CI-Liste werden im selben Zug nachgezogen.

### Nicht dabei

- Ungenutzte Speicherwege der Orte (`alarmeVergleichSpeicherung.ts`, `wertebereicheVergleichSpeicherung.ts`). Sie bleiben in #3094; das Issue bleibt mit diesem Rest offen.
- Jede Änderung an Alarmen, Versand oder Einstellungen.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `docs/specs/fast/feat-3962-anlegen-ohne-alarme-baustein.md` | spec | Vorgänger, Ausbau aus dem Anlegen |
| `docs/specs/modules/rework_3384_waisen_s4.md` | spec | Vorbild für Löschscheiben |
| `waisen_waechter.test.ts`, `katalog_schluessel_haben_verwender.test.ts` | test | melden Reste |

## Implementation Details

1. Rot: Waisen-Liste leer, Obergrenze 0, Lösch-Nachweis (`trip_pfad_altfeld_loeschnachweis_3297.test.ts`) um einen Block für die 19 Pfade ergänzen, Anlege-Aufträge als feldgenaue Referenz festhalten (diese ist schon vor der Löschung grün).
2. Prüfstand auf lebende Reiter umstellen, solange der alte Baustein noch da ist; die 13 Dateien müssen gegen unveränderten Produktionscode grün sein.
3. Löschen und kürzen, Ratschenzahlen messen und senken, Kataloge und Doku nachziehen.

Alternative: den Baustein liegen lassen und nur im Wächter ausnehmen. Verworfen, weil das eine dauerhafte Ausnahme schafft und ADR-0097 (eine Oberfläche) widerspricht.

## Expected Behavior

- **Input:** unverändert
- **Output:** unverändert, gleiche Seiten und gleiche Speicheraufträge
- **Side effects:** keine

## Acceptance Criteria

- **AC-1:** Given der alte Alarme-Baustein ohne Aufrufer / When der Code nach der Änderung geprüft wird / Then existiert keine der 19 Dateien mehr, kein Code verweist auf sie, und die Liste der bekannten ungenutzten Dateien ist leer mit Obergrenze 0.
  - Test: Waisen-Wächter und Lösch-Nachweis über den echten Importgraphen (Architektur-Wächter), vorher rot.

- **AC-2:** Given ein neuer Trip und neue Orte, einmal ohne jede Änderung und einmal mit geänderten Alarm-Kanälen, Dringlichkeiten, Stillen Stunden, Mindest-Ruhezeit und amtlichen Warnungen / When gespeichert wird / Then ist der Speicherauftrag feldgleich mit dem Stand vor der Löschung, auch das leere Feld für Alarmstufen beim Trip.
  - Test: feldgenauer Vergleich der gebauten Aufträge gegen eine vor der Löschung festgehaltene Referenz.

- **AC-3:** Given ein bestehender Trip, an dem in zwei Reitern Änderungen offen sind / When ein Speicherkonflikt auftritt, der Nutzer erneut speichert, den Reiter wechselt oder die Seite verlässt / Then geht keine Eingabe verloren und kein Reiter überschreibt fremde Felder, nachgewiesen über die Reiter Wetter und Zustellung, die es heute gibt.
  - Test: die 13 Mehrreiter-Testdateien mit umgestelltem Prüfstand; je Szenario fängt eine gezielte Verfälschung des lebenden Speicherwegs mindestens ein Test.

- **AC-4:** Given ein Test des alten Bausteins, der nebenbei noch lebendes Verhalten absichert (Name der Alarm-Vorlage, Mindest-Ruhezeit, Ortszeit der Stillen Stunden, Kurzstil-Hinweis, Sperre für Premium-SMS, Vorgabe amtlicher Warnungen) / When er gelöscht wird / Then prüft ein Test an der lebenden Stelle dasselbe Verhalten weiter.
  - Test: je Verhalten ein benannter Test an der lebenden Stelle; Zuordnung steht im Lieferbericht am Issue.

- **AC-5:** Given Deutsch oder Englisch als Sprache / When ein Nutzer Anlegen und Bearbeiten von Trip und Orten durchgeht / Then erscheinen alle Texte wie zuvor ohne fehlende oder rohe Textschlüssel, und die Kataloge enthalten keinen Text mehr, den nur der alte Baustein benutzte.
  - Test: Katalog-Wächter (Verwender, Parität DE/EN, Deutsch unverändert) und Durchlauf auf Staging in beiden Sprachen ohne Konsolenfehler.

- **AC-6:** Given zwei verschiedene Nutzer mit je einem Trip und Orten auf Staging / When jeder in Wetter und Zustellung eine Alarm-Einstellung ändert und neu lädt / Then stehen die eigenen Werte unverändert da und keiner sieht Werte des anderen.
  - Test: Durchlauf auf Staging mit zwei Prüfkonten über Anlegen und Bearbeiten.

## Test Plan

- [ ] Waisen-Wächter und Lösch-Nachweis zuerst rot, nach der Löschung grün
- [ ] Referenzvergleich der Anlege-Aufträge vor und nach der Löschung grün
- [ ] 13 Mehrreiter-Testdateien vor und nach der Löschung grün, mit Verfälschungsprobe
- [ ] Betroffene Python-Wächter (Goldens, ein Katalog, CI-Liste) benannt grün
- [ ] Frontend-Suite, `svelte-check`, Build und Volllauf grün
- [ ] Staging- und Live-Durchlauf Anlegen und Bearbeiten, hell und dunkel, Computer und Handy

## Definition of Done

- Alle Akzeptanzkriterien belegt, Gegenprüfung bestanden, Volllauf grün.
- Live, Anlegen und Bearbeiten nach dem Livegang kurz geprüft.
- In #3094 steht, was erledigt ist und welcher Rest offen bleibt.

## Known Limitations

- Der Wächter erkennt ungenutzte Dateien, nicht ungenutzte Funktionen in lebenden Dateien; diese werden einmalig per Suche geprüft.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Vollzug von ADR-0097, keine neue Entscheidung.

## Changelog

- 2026-12-25: Erstfassung
