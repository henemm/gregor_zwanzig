---
entity_id: fix_3725_wetter_folge_kennzeichen
type: bugfix
created: 2026-12-25
updated: 2026-12-25
status: draft
version: "1.0"
workflow: wetter-folge-kennzeichen-3725
supersedes: []
tags: [frontend, wetter-reiter, vorlage, nebenbefund-3368]
---

# Reiter Wetter: Kennzeichen „Vorlagen-Folge“ nach dem Speichern zurücksetzen (#3725)

## Approval

- [ ] Approved

## Purpose

Nach „Vorlage übernehmen“ oder „Zurücksetzen“ trägt der Stand des Reiters Wetter das Kennzeichen `folgeNeu`; es bewirkt, dass beim Speichern die Folge der Vorlage geschrieben wird (ADR-0109 Nachtrag 2026-11-30, #3368). Das Kennzeichen bleibt heute nach dem erfolgreichen Speichern stehen. Wird die Folge danach außerhalb des Reiters geändert, schriebe das nächste Speichern die Vorlagen-Folge erneut und überstimmte die neuere Folge. Heute schreibt kein Pfad `order`, daher ist das Risiko latent. Dazu: ein falscher Kommentarverweis und ein fehlender Dauertest für den Knopf „Zurücksetzen“ (Nebenbefunde F001–F003 aus #3368).

## Source

- **File:** `frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts` (Typ `WetterStand`, neue Funktion `ohneFolgeKennzeichen`)
- **File:** `frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte` (Rückruf `uebernehmen` in `optionen()`)
- **File:** `frontend/src/lib/components/shared/wetter-tab/ampelSchreiben.ts` (Kommentar an `inAuswahlFolge`)

> Schicht: reines Frontend (SvelteKit). Geteilter Code für `context="route"|"vergleich"`, keine neue Komponente, kein Pendant nötig. Kein Endpoint, keine Nutzerdaten-Änderung am Datenmodell; Mandantentrennung unberührt. Kanäle: Der gespeicherte Inhalt ändert sich nicht (E-Mail, Telegram, SMS, Premium-SMS folgen derselben gespeicherten Folge wie bisher).

## Scope

Nur das Kennzeichen `folgeNeu` im Reiter Wetter (Trip und Orte), ein Kommentarverweis, ein Dauertest. Nicht dabei: Änderungen an der Speicherlogik der Folge, an „Was steht wo“, am Datenmodell.

## Estimated Scope

- **LoC:** ca. 15 Produktivcode (ohne Tests)
- **Files:** 3 Produktiv-/Kommentardateien, 1 Doku-Zeile (ADR-0109 Nachtrag), 1 neue Testdatei
- **Effort:** low

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| fix_3368_vorlage_reihenfolge | Spec | führt `folgeNeu` ein |
| ADR-0109 Nachtrag 2026-11-30 | ADR | Regel „Vorlage übernehmen übernimmt die Folge“ |

## Implementation Details

```
wetterZustand.ts:
  export function ohneFolgeKennzeichen(s: WetterStand): WetterStand
    -> { ...s, folgeNeu: undefined }   (gibt s selbst zurück, wenn folgeNeu nicht gesetzt)

WetterTabInhalt.svelte, optionen().uebernehmen(a, gesendet):
  nach dem erfolgreichen PUT (Trip: /weather-config + Trip-Felder, Orte: Preset-PUT) —
  Rückruf läuft nur im Erfolgsfall: wurde seit dem Aufbau der gesendeten Nutzlast kein neues
  „Vorlage übernehmen/Zurücksetzen“ ausgeführt (derselbe Stand wie beim Senden),
  gilt stand = ohneFolgeKennzeichen(stand).
  Im Anlege-Modus (createMode, kein PUT) bleibt das Kennzeichen unverändert.
  Das Löschen ändert die Signatur nicht: kein erneutes Speichern.

ampelSchreiben.ts: Kommentar „(ADR-0105)“ -> „(ADR-0109, Nachtrag 2026-11-30)“.
```

Erkennung „neue Übernahme seit dem Senden“: die gesendete Nutzlast merkt sich den Stand, aus dem sie gebaut wurde; ist der Stand beim Eintreffen der Antwort ein anderer Stand mit gesetztem `folgeNeu` (neue Übernahme dazwischen), bleibt das Kennzeichen erhalten, damit diese Übernahme beim nächsten Speichern noch gilt.

## Expected Behavior

- **Input:** Nutzer übernimmt eine Vorlage oder setzt sie zurück; der Reiter speichert.
- **Output:** Gespeichert wird die Vorlagen-Folge wie bisher; nach erfolgreichem Speichern ist `folgeNeu` im Stand gelöscht. Ein späteres Speichern (z. B. andere Metrik, Tagesfenster) schreibt die dann bestehende Folge unverändert zurück.

## Acceptance Criteria

- **AC-1:** Given ein Trip im Reiter Wetter, dessen Stand nach „Vorlage übernehmen“ `folgeNeu` trägt, When das Speichern erfolgreich beantwortet wird, Then ist `folgeNeu` im Stand nicht mehr gesetzt.
- **AC-2:** Given dasselbe für einen Orts-Vergleich (Orte), When das Speichern erfolgreich beantwortet wird, Then ist `folgeNeu` im Stand nicht mehr gesetzt (geteilter Code, beide Kontexte getestet).
- **AC-3:** Given `folgeNeu` wurde gelöscht und die Folge des Abos wurde danach außerhalb des Reiters geändert, When der Nutzer im Reiter eine andere Einstellung ändert und speichert, Then bleibt die geänderte Folge in der Speicherung erhalten und es wird nicht erneut die Vorlagen-Folge geschrieben.
- **AC-4:** Given das Speichern scheitert (Fehler oder Konflikt 412), When die Antwort ausbleibt, Then bleibt `folgeNeu` gesetzt, damit die Vorlagen-Folge beim nächsten erfolgreichen Speichern noch geschrieben wird.
- **AC-5:** Given der Nutzer führt während eines laufenden Speicherns erneut „Vorlage übernehmen“ aus, When die Antwort des ersten Speicherns eintrifft, Then bleibt `folgeNeu` für die zweite Übernahme gesetzt.
- **AC-6:** Given der Anlege-Modus (Trip oder Orts-Vergleich wird neu angelegt), When der Stand an die Anlege-Seite geht, Then bleibt `folgeNeu` gesetzt und die Vorlagen-Folge gilt wie bisher (#3368, #3358).
- **AC-7:** Given der Kommentar an `inAuswahlFolge` in `ampelSchreiben.ts`, When ein Entwickler ihn liest, Then verweist er auf ADR-0109 (Nachtrag 2026-11-30) und nicht auf ADR-0105.
- **AC-8:** Given der echte Reiter Wetter im Komponenten-Prüfstand (`laden2988.ts`, `oeffne`) mit einem Trip, dessen gespeicherte Folge von der Vorlage abweicht, When der Nutzer auf „Auf ‚…‘ zurücksetzen“ (`wetter-vorlage-zuruecksetzen`) klickt, Then geht ein PUT mit der Vorlagen-Folge hinaus; dieser Dauertest ersetzt die bisher nur manuelle Abnahme der Knopf-Verdrahtung (Nebenbefund F002).

## Test Plan

Siehe nächster Abschnitt.

## Tests (TDD, zuerst rot)

Neue Datei `frontend/src/lib/components/shared/wetter-tab/__tests__/folge_kennzeichen_nach_speichern_3725.test.ts`, echter Reiter über den Prüfstand `oeffne` (kein Mock-Theater): AC-1/2 (beide Kontexte), AC-3, AC-4 (PUT-Fehler und 412), AC-5, AC-6, AC-8; AC-7 als `# doc-compliance-test`. Rot-Nachweis aus Nutzersicht: ohne Änderung bleibt `folgeNeu` nach dem Speichern gesetzt, AC-3 schreibt die alte Vorlagen-Folge zurück.

## Definition of Done

- AC-1 bis AC-8 durch grüne Tests belegt, zuvor rot nachgewiesen.
- Betroffene Frontend-Tests der Reiter-Wetter-Gruppe grün, `svelte-check` grün.
- Reiter im Simulator-/Staging-Durchlauf benutzt: Vorlage übernehmen, speichern, danach andere Einstellung ändern.
- ADR-0109 Nachtrag um einen Satz zum Löschen des Kennzeichens ergänzt.

## Known Limitations

- Heute schreibt kein Pfad `order` außerhalb des Reiters; das Risiko ist latent, die Änderung ist Vorsorge ohne sichtbare Wirkung für Nutzer.
- Ein „Zurücksetzen“ auf dieselbe Vorlage ohne Änderung der Signatur löst kein Speichern aus; das Kennzeichen bleibt dann bis zum nächsten Speichern stehen (bestehendes Verhalten, nicht Gegenstand).
- Bei 412 mit erfolgreichem Neuladen ersetzt `neuGeladen` den Stand ohnehin vollständig aus dem Server-Abo; das Löschen des Kennzeichens ist dort folgenlos.
- Im Anlege-Modus läuft der Rückruf `uebernehmen` nie (der Anlege-Speicherer ruft nur `anlegen`), daher gibt es dort keinen eigenen Schutz; AC-6 sichert das Verhalten ab.

## Changelog

- 2026-12-25: Erstfassung (#3725).
