---
entity_id: feat-3962-anlegen-ohne-alarme-baustein
type: fast
created: 2026-12-24
status: implemented
issue: 3962
epic: 2791
supersedes:
  - feat_3332_zustellung_anlegen_trip (AC-9 und AC-11, Alarme-Block im Anlegen)
  - feat_3333_zustellung_anlegen_orte (AC-12, Alarme-Block im Anlegen)
  - fix_2277_s1_alarme_tab_route (Einbau AlarmeTab in TripNewEditor)
  - begriff_erklaerung_infobox (Alarme-Infobox im Anlegen)
---

# Mini-Spec: Anlegen von Trip und Orten ohne den alten Alarme-Block

## Worum es geht

Beim Anlegen steht im Schritt Zustellung unter „Stille Stunden“ noch der alte Alarme-Block. Er zeigt nur doppelt, was im Schritt Wetter eingestellt wird. Er entfällt ersatzlos (Entwurf A im Issue), damit Anlegen und Bearbeiten gleich aussehen (ADR-0097). Es kommt kein neuer Text hinzu.

Was mit dem Block verschwindet, und wo es stattdessen steht:

| Im alten Block | Danach |
|---|---|
| Schalter „Amtliche Warnungen“ | Schritt Wetter, Karte Warnungen und Radar |
| Schalter „Radar-Alarm“ (nur Orte) | Schritt Wetter, dieselbe Karte |
| Tabelle „Alarm ab“ (nur lesbar) mit Umbau-Hinweis | Schritt Wetter, dort bedienbar |
| Kanäle je Wettergröße | entfällt, vom PO am 2026-11-12 gestrichen (`feat_2795_s3b_teil1_zustellung.md`, AC-27) |
| Hinweis „Größen ohne Alarm“ (nur Orte) | entfällt mit der Tabelle |
| Kasten „Kannst du überspringen, Standard: …“ | entfällt; die Vorgaben stehen sichtbar in der Kanal-Tabelle darüber, ein nicht verbundener Kanal ist dort gesperrt |

## Acceptance Criteria

- **AC-1:** Given ein neuer Trip im Schritt Zustellung / When die Seite am Computer oder am Handy angezeigt wird / Then endet der Schritt nach dem Reiter Zustellung (letzte Karte „Stille Stunden“ mit „Anpassen“), und weder der alte Alarme-Block noch sein Hinweiskasten ist auf der Seite vorhanden, auch nicht verborgen.
- **AC-2:** Given neue Orte im Schritt Zustellung mit fertig geladenem Größen-Katalog / When die Seite am Computer oder am Handy angezeigt wird / Then endet der Schritt ebenfalls nach dem Reiter Zustellung, ohne den alten Alarme-Block.
- **AC-3:** Given ein neuer Trip / When der Nutzer im Schritt Wetter die amtlichen Warnungen ausschaltet, für eine Größe „Alarm ab“ ändert, danach die Zustellung ansieht und speichert / Then trägt der angelegte Trip beide Änderungen, und beim Zurückgehen in den Schritt Wetter stehen sie unverändert da.
- **AC-4:** Given neue Orte / When der Nutzer im Schritt Wetter amtliche Warnungen ausschaltet, Radar umschaltet und für eine Größe „Alarm ab“ ändert, danach die Zustellung ansieht und aktiviert / Then tragen die angelegten Orte alle drei Änderungen.
- **AC-5:** Given ein neuer Trip oder neue Orte ohne jede Änderung an Warnungen, Radar, „Alarm ab“ und Zustellung / When gespeichert wird / Then ist der Inhalt des Speicherauftrags feldgleich mit dem Stand vor dieser Änderung (amtliche Warnungen an, Alarm-Kanäle und Dringlichkeiten nach Vorgabe).
- **AC-6:** Given eine Änderung im Reiter Zustellung (Alarm-Kanal, Dringlichkeit, Stille Stunden, Mindestabstand) / When gespeichert wird / Then kommen genau diese Werte beim angelegten Trip bzw. den Orten an, wie vor dieser Änderung.
- **AC-7:** Given zwei verschiedene Nutzer, die je einen Trip und Orte mit unterschiedlichen Warn-Einstellungen anlegen / When beide gespeichert haben / Then sieht jeder nur die eigenen Einträge mit den eigenen Einstellungen.

## Was darf sich nicht ändern

- Wann, worüber und mit welchem Inhalt Alarme verschickt werden.
- Bestehende Trips und Orte sowie die Seiten zum Bearbeiten.
- Reihenfolge und Namen der Schritte, die Knöpfe zum Weitergehen, Speichern und Aktivieren.
- Beim Wechsel zwischen Computer- und Handybreite bleiben alle Eingaben erhalten.

## Scope

Zwei Dateien App-Code (`TripNewEditor.svelte`, `CompareNewEditor.svelte`), nur Entfernen: Einbindung und die dadurch ungenutzten Rückrufe und Ladevorgänge. Nicht dabei: Löschen des danach toten Bausteins (eigenes Kind-Issue von #2791, direkt im Anschluss).

## Definition of Done

- Alle Akzeptanzkriterien belegt, betroffene Tests und Volllauf grün, Gegenprüfung bestanden.
- Auf Staging mit Bild gegen Entwurf A bestätigt, danach live und dort geprüft.
- Kind-Issue für das Löschen des toten Bausteins angelegt.

## Test Plan

Prüf-Schritte auf Staging (Claude):


1. Trip und Orte je am Computer und Handy anlegen, Schritt Zustellung aufnehmen (hell), gegen Entwurf A vergleichen.
2. AC-3 und AC-4 durchspielen und den gespeicherten Stand abfragen, mit zwei Nutzern.

Automatische Tests:

- [ ] Beide Editoren, Computer und Handy: Block nicht mehr eingebaut, Reiter Zustellung genau einmal (zuerst rot)
- [ ] Anlege-Speicherauftrag ohne Geste feldgleich, Warn-Schalter aus dem Schritt Wetter im Speicherauftrag
- [ ] AC-6: Alarm-Kanal, Dringlichkeit, Stille Stunden und Mindestabstand im Reiter Zustellung geändert, Speicherauftrag trägt genau diese Werte, je für Trip und Orte (Browser-Ablauf `trip-anlegen-zustellung-3332` TZ-1 und `orte-anlegen-zustellung-3333` OZ-1, auf Staging; dazu die Verdrahtungstests beider Editoren)
- [ ] AC-7: Anlegen mit zwei Prüfkonten auf Staging, jeder sieht nur die eigenen Einträge
