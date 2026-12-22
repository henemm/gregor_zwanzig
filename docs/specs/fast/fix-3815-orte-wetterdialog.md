# Mini-Spec: fix-3815-orte-wetterdialog

Issue #3815 (Teil von #3260, Schritt 4 – Oberfläche, PO-Freigabe 2026-11-21 über #3260).

## Befund (am Code bestätigt, 2026-12-05)

- **Teil 1 („Idealwerte“ im Entwurfstext):** bereits mit #3813 erledigt (live seit 2026-12-05).
  `vergleich.aktivierung.entwurf_text` nennt DE/EN keine „Idealwerte“/„target ranges“ mehr.
  Die übrigen EN-Fundstellen „target ranges“ (`info.wertebereiche.*`, `tip.wertebereiche`,
  `tip.aria.wertebereiche`) beschreiben den bestehenden Begriff „Wertebereich“ (Glossar
  DE „Wertebereich“ = EN „target range“) und bleiben unverändert.
- **Teil 2 (Dialog „Wetter-Anzeige“ in der Orte-Liste):** Der Wolken-Knopf je Ort
  (`frontend/src/routes/locations/+page.svelte:168`) öffnet `WeatherConfigDialog`, der per
  `PUT /api/locations/{id}/weather-config` Metrik-Auswahl und Roh/Einfach am einzelnen Ort
  speichert. Im Python-Core liest **kein** Renderer, Alarm- oder Versandpfad die
  `display_config` eines Orts: einzige Zugriffe sind Laden/Speichern in `src/app/loader.py`
  (Zeilen ~1661 und ~1723). Ortsvergleich-Mails nehmen Metriken und Darstellung aus dem
  Vergleich (`display_config` des Vergleichs). Der Dialog hat damit **keine Wirkung**.
  Entscheidung (Issue-Ziel „entfernen oder anschließen, nach Befund“): **entfernen**, weil die
  Darstellung je Vergleich bereits im Wetter-Reiter des Vergleichs eingestellt wird
  (Trip/Vergleich-Code-Teilung; eine zweite Einstellstelle je Ort wäre ein Widerspruch).
- **Teil 3 (#2798):** überholter Satz „Vergleichstabelle ab zwei Orten“ im Issue-Text wird
  per Hinweis auf ADR-0124 Nr. 13 korrigiert (kein Code).

## Was ändert sich
- Orte-Liste (`/locations`): Wolken-Knopf „Wetter“ je Ort und der Dialog
  `WeatherConfigDialog` entfallen (Import, Zustand `weatherTarget`, `handleWeatherSave`,
  Komponentendatei `frontend/src/lib/components/WeatherConfigDialog.svelte`).
- Katalogschlüssel, die danach nirgends mehr verwendet werden (z. B. `listen.orte.wetter`),
  werden in DE und EN entfernt; Tests/Anker, die die gelöschte Datei lesen, werden angepasst
  oder entfernt (nur soweit sie den Dialog betreffen).
- Hilfsmodul `frontend/src/lib/utils/scoreToggleHelpers.ts` (samt Test), dessen einziger
  Verwender der Dialog war, entfällt (Waisen-Wächter).
- Kommentare, die auf `WeatherConfigDialog` verweisen (`MTabBar.svelte`, `types.ts`),
  werden sachlich angepasst.
- Issue #2798: Kommentar mit Korrektur (Vergleichstabelle „Übersicht“ steht auch bei genau
  einem Ort, ADR-0124 Nr. 13).

## Was darf sich nicht ändern
- Gespeicherte Orte behalten ihre Daten inklusive einer vorhandenen `display_config`
  (keine Migration, kein Löschen; Go-Endpunkte `/api/locations/{id}/weather-config` bleiben
  für Bestandsclients unverändert).
- Orte-Liste behält Bearbeiten, Löschen (inkl. In-Verwendung-Hinweis) und Anlegen.
- Wetter-Reiter von Trip und Vergleich (Roh/Einfach-Umschalter, Segmented-Atom) bleiben
  unverändert.
- Kein Mailinhalt, kein Python-Renderer geändert.

## Acceptance Criteria
- **AC-1:** Given ein angemeldeter Nutzer mit mindestens einem gespeicherten Ort, When er die Orte-Liste öffnet, Then gibt es je Ort keinen Knopf „Wetter“/„Weather“ und keinen Dialog „Wetter-Anzeige“ mehr, Bearbeiten und Löschen sind weiterhin je Ort vorhanden.
- **AC-2:** Given ein Ort mit gespeicherter `display_config` in seiner Datei, When der Nutzer den Ort über die Orte-Liste bearbeitet und speichert, Then bleibt die `display_config` in der Ortsdatei erhalten (kein Datenverlust).
- **AC-3:** Given der Frontend-Quellbaum nach der Änderung, When nach `WeatherConfigDialog` und nach dem Katalogschlüssel `listen.orte.wetter` gesucht wird, Then gibt es keine Verwendung mehr, und die Katalog-Konsistenztests (DE/EN-Gleichstand, ungenutzte Schlüssel) sind grün.

## Manuelle Test-Schritte
1. Staging, Prüfkonto, `/locations` öffnen: je Ort nur Bearbeiten/Löschen, kein Wolken-Knopf.
2. Einen Ort bearbeiten und speichern; Ortsdatei enthält weiterhin ihre `display_config`.

## Inline-Test (wird während Implementierung geschrieben)
- [ ] Frontend-Test: Orte-Seite rendert keinen Wetter-Knopf/Dialog mehr (AC-1, AC-3).
- [ ] Bestehende Go-/Python-Tests zum Erhalt der Orts-`display_config` beim Speichern
      bleiben grün (AC-2); fehlt einer, wird er ergänzt.
