---
entity_id: fix-3976-orte-anlegen-vorlage
type: fast
created: 2026-12-25
status: implemented
issue: 3976
epic: 2791
supersedes: []
---

# Mini-Spec: Neue Orte starten mit der Auswahl der Vorlage

## Worum es geht

Wer Orte neu anlegt, sieht im Schritt Wetter heute alle Wettergrößen eingeschaltet, und die Vorlage „Allgemein“ meldet sofort „15 Abweichungen“. Beim Trip steht dort „unverändert“. Künftig startet auch das Anlegen von Orten genau mit der Vorlage. „Mit Standardwerten speichern“ speichert dieselbe Auswahl. Es kommt kein neuer Text hinzu.

## Ursache

`vergleichVorbelegung` macht aus „nie eingestellt“ die volle Katalogliste. Der Anlege-Editor reicht sie als gespeicherte Auswahl an den Reiter Wetter, der deshalb nicht mehr die Vorlage liest. Fällt die Liste nur weg, sendet „Mit Standardwerten speichern“ keine Auswahl, und ohne Auswahl zeigt das Briefing alle Größen. Der Knopf muss die Auswahl der Vorlage daher ausdrücklich mitsenden.

## Acceptance Criteria

- **AC-1:** Given neue Orte ohne jede Eingabe im Schritt Wetter / When der Schritt am Computer oder am Handy angezeigt wird / Then steht bei der Vorlage „Allgemein“ „unverändert“, und eingeschaltet sind genau die Größen der Vorlage, die ein Orte-Briefing ausgeben kann.
- **AC-2:** Given neue Orte mit Name und mindestens einem Ort, Schritt Wetter nie geöffnet / When der Nutzer „Mit Standardwerten speichern“ wählt / Then trägt das angelegte Abo ausdrücklich die Auswahl der Vorlage, gleich in Größen, Reihenfolge und Auswertung wie nach einem unveränderten Besuch des Schritts Wetter mit anschließendem Aktivieren.
- **AC-3:** Given der Nutzer hat im Schritt Wetter eine Größe entfernt oder eine andere Vorlage gewählt / When er weitergeht, zurückkehrt und speichert (mit „Briefing aktivieren“ oder „Mit Standardwerten speichern“) / Then bleibt seine Auswahl angezeigt und wird genau so gespeichert; auch eine bewusst leere Auswahl bleibt leer.
- **AC-4:** Given eine Kopie bestehender Orte, deren Quelle nie eine Auswahl gespeichert hat / When der Schritt Wetter angezeigt oder direkt gespeichert wird / Then gelten wie bei der Quelle alle Größen, unabhängig davon, ob die Quelle Wertebereiche trägt.
- **AC-5:** Given eine Kopie bestehender Orte mit gespeicherter oder bewusst leerer Auswahl / When der Schritt Wetter angezeigt oder direkt gespeichert wird / Then gilt genau die Auswahl der Quelle.
- **AC-6:** Given die Vorlage lässt sich beim Klick auf „Mit Standardwerten speichern“ nicht laden / When der Nutzer den Knopf wählt / Then wird kein Abo mit falscher Auswahl angelegt, die Eingaben bleiben stehen, und der Knopf lässt sich erneut wählen.
- **AC-7:** Given zwei verschiedene Nutzer legen Orte mit Standardwerten an / When beide gespeichert haben / Then sieht jeder nur die eigenen Orte, beide mit der Auswahl der Vorlage.

## Was darf sich nicht ändern

- Bestehende Orte und die Seiten zum Bearbeiten; Anlegen und Bearbeiten eines Trips.
- Inhalt des Speicherauftrags außer der Auswahl und der dazugehörigen Vorlagen-Angabe.
- Ein Doppelklick legt weiterhin nur ein Abo an.

## Scope

Etwa 3 Dateien App-Code, rund 60 Zeilen: `compare-new/CompareNewEditor.svelte`, `shared/wetter-tab/anlegeVorbelegung.ts` und der Ladepfad des Reiters Wetter unter `shared/wetter-tab/`. „Mit Standardwerten speichern“ nutzt denselben Lade- und Nutzlastweg wie der Reiter Wetter (`ladeWetterDaten`, `standAusAbo` mit `alsVorlage`, `vergleichNutzlast`), keine zweite Berechnung.

Nicht dabei: die wirkungslose Vorbelegung von `corridors`, `ideal_ranges`, `metric_alert_levels` (betrifft Trip und Orte, kein Nutzerbezug; wird bei der Abnahme von #2791 als eigenes Issue eingeordnet); eine sichtbare Fehlermeldung bei gescheitertem Speichern (besteht heute nirgends in diesem Editor).

**Alternative:** Der Server füllt eine fehlende Auswahl beim Anlegen aus der Vorlage. Verworfen: „keine Auswahl“ bedeutet dort heute „alle Größen“, das würde die Kopie (AC-4) brechen.

**ADR:** keine nötig; setzt ADR-0097 und ADR-0108 um.

## Definition of Done

- Alle Akzeptanzkriterien belegt, betroffene Tests und Volllauf grün, Gegenprüfung bestanden.
- Auf Staging mit Bild (Handy und Computer, hell) bestätigt, danach live und dort geprüft.

## Test Plan

Prüf-Schritte auf Staging (Claude):

1. Orte am Computer und Handy anlegen, Schritt Wetter aufnehmen.
2. Mit und ohne Besuch des Schritts Wetter speichern und die gespeicherten Stände vergleichen, mit zwei Nutzern.
3. Kopien einer Quelle ohne, mit leerer und mit eigener Auswahl anlegen.

Automatische Tests:

- [ ] Vorbelegung schreibt bei neuen Orten keine Auswahl; echter Editor-Zustand gibt dem Reiter keine Liste (zuerst rot)
- [ ] Speicherauftrag „Mit Standardwerten“ gleich dem nach unverändertem Besuch (zuerst rot), dazu Ladefehler ohne Speicherauftrag und Doppelklick
- [ ] AC-3: eine selbst geänderte Auswahl, eine andere Vorlage und eine bewusst leere Auswahl bleiben nach Verlassen und Zurückkehren stehen und werden über beide Knöpfe genau so gespeichert
- [ ] AC-7: zwei Nutzer speichern mit Standardwerten, jeder sieht nur die eigenen Orte (Staging, zwei Konten)
- [ ] Kopie: ohne Auswahl mit und ohne Wertebereiche, leere und eigene Auswahl
- [ ] Browser-Ablauf in der CI-Liste: Schritt Wetter zeigt „unverändert“, Speicherauftrag geprüft
