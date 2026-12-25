---
entity_id: fix-3982-anlegen-ohne-altvorbelegung
type: fast
created: 2026-12-25
status: implemented
issue: 3982
epic: 2791
supersedes: []
---

# Mini-Spec: Anlegen ohne die wirkungslose Vorbelegung alter Wertebereiche

## Worum es geht

Wer einen Trip oder Orte neu anlegt, speichert heute unbemerkt alte Wertebereiche mit, bei Orten auch alte Idealwerte und Empfindlichkeiten. Seit der Ampel wertet sie niemand mehr aus. Künftig entsteht beim Anlegen nur noch die Ampel als Bewertung. Sichtbar ändert sich nichts, es kommt kein neuer Text hinzu.

## Ursache

`shared/wetter-tab/anlegeVorbelegung.ts` füllt beim Anlegen `corridors`, `display_config.ideal_ranges` und `display_config.metric_alert_levels` und ergänzt bei schon eingestellter Auswahl `active_metrics`. Beim Trip wartet „Mit Standardwerten speichern“ zusätzlich auf diesen Lauf. Server und Briefing laden und speichern die Altfelder nur, sie werten sie nicht aus.

## Acceptance Criteria

- **AC-1:** Given ein neuer Trip mit Name, Startdatum und Etappen / When der Nutzer ihn mit „Briefing aktivieren“ oder „Mit Standardwerten speichern“ anlegt / Then trägt der gespeicherte Trip keine alten Wertebereiche (`corridors` ist leer) und keine alten Empfindlichkeiten; Auswahl der Wettergrößen und Ampel sind dieselben wie bisher.
- **AC-2:** Given neue Orte mit Name und mindestens einem Ort / When der Nutzer sie mit oder ohne Besuch des Schritts Wetter anlegt (beide Speicherknöpfe) / Then trägt das gespeicherte Abo keine alten Wertebereiche (`corridors` ist leer), kein `ideal_ranges` und kein `metric_alert_levels`; Auswahl der Vorlage und Ampel sind dieselben wie bisher.
- **AC-3:** Given der Nutzer hat im Schritt Wetter der neuen Orte eine Größe entfernt / When er weitergeht, zurückkehrt und speichert / Then wird genau seine Auswahl gespeichert, ohne dass eine Größe hinzukommt.
- **AC-4:** Given ein neuer Trip mit erfüllten Pflichtangaben / When die Wettergrößen noch nicht geladen sind / Then bleibt „Mit Standardwerten speichern“ gesperrt; sobald sie geladen sind, ist der Knopf frei, ohne auf etwas Weiteres zu warten. Bei Orten bleibt die Wartebedingung unverändert.
- **AC-5:** Given eine Kopie bestehender Orte, deren Quelle Altwerte trägt / When sie angelegt wird / Then übernimmt die Kopie die Altwerte und die Auswahl der Quelle unverändert.
- **AC-6:** Given bestehende Trips und Orte mit gespeicherten Altwerten / When der Nutzer sie öffnet und ändert / Then bleiben die Altwerte unverändert gespeichert.
- **AC-7:** Given zwei verschiedene Nutzer legen je einen Trip und je ein Orte-Abo an / When beide gespeichert haben / Then sieht jeder nur die eigenen Einträge, alle ohne Altwerte.

## Was darf sich nicht ändern

- Inhalt des Speicherauftrags außer den genannten Altfeldern; Anlegen und Bearbeiten sehen aus wie bisher.
- Nie eingestellte Auswahl bei Orten kommt weiter aus der Vorlage (#3976).
- Ein Doppelklick legt weiterhin nur einen Eintrag an.

## Scope

3 Dateien App-Code, überwiegend Löschung (rund −220 Zeilen): `trip-new/TripNewEditor.svelte`, `compare-new/CompareNewEditor.svelte`, `shared/wetter-tab/anlegeVorbelegung.ts` (entfällt). Tests, die die Vorbelegung verlangen, prüfen künftig deren Fehlen am Speicherauftrag. Doku: `api_contract.md`, `frontend_components.md`.

Nicht dabei: Altfelder im Datenmodell, Altwerte in Bestandsdaten, die übrigen Funktionen in `corridorEditorState.ts`.

**Alternative:** Der Server verwirft die Altfelder beim Anlegen. Verworfen: Das würde auch Kopien mit Altwerten verändern (AC-5) und ließe den toten Code in der Oberfläche stehen.

**ADR:** keine nötig; setzt ADR-0106 (Ampel als einzige Bewertung) um.

## Test Plan

- AC-1, AC-4: echter Editor-Lauf des Trip-Anlegens; Speicherauftrag beider Knöpfe und Freigabe des Knopfs vor und nach dem Laden der Wettergrößen.
- AC-2, AC-3, AC-5: echter Editor-Lauf des Orte-Anlegens; Speicherauftrag beider Knöpfe, mit und ohne Besuch des Schritts Wetter, sowie als Kopie mit Altwerten.
- AC-6: bestehende Tests zum Erhalt der Altwerte beim Bearbeiten bleiben grün.
- AC-7: Browsertest mit zwei Nutzern (`s3a2794-teil4a-mandanten.spec.ts`), dazu Staging.
- Zuerst rot: AC-1, AC-2 und AC-4 scheitern am heutigen Stand; AC-3, AC-5, AC-6 und AC-7 (Trennung) sichern Bestehendes ab.

## Definition of Done

- Alle Akzeptanzkriterien belegt, betroffene Tests und Volllauf grün, Gegenprüfung bestanden.
- Auf Staging mit zwei Nutzern bestätigt, danach live und dort geprüft.
