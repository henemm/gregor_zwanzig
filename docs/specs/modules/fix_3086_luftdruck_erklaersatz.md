---
entity_id: fix_3086_luftdruck_erklaersatz
type: module
created: 2026-11-30
updated: 2026-11-30
status: draft
version: "1.0"
workflow: fix-3086-luftdruck-erklaersatz
tags: [wetter, i18n, bugfix, epic-2791]
---

# Fix #3086: Erklärsatz für Vorboten ohne Ampel (Luftdruck)

## Approval

- [ ] Approved

## Purpose

Die Luftdruck-Zeile im Reiter Wetter zeigt „keine Ampel, nur Anzeige“ und zugleich „Nur im Briefing gefärbt“.
Luftdruck hat keine Ampel. Vorboten, die reine Anzeige sind, bekommen einen eigenen, widerspruchsfreien
Erklärsatz, in Deutsch und Englisch über den Nachrichtenkatalog.

## Source

- **File:** `frontend/src/lib/components/shared/wetter-tab/ampelModell.ts`
- **Identifier:** `erklaersatz`, Typ `ErklaerArt`
- **Katalog:** `frontend/src/lib/i18n/messages/de/wetter.json`, `.../en/wetter.json`

> **Trip/Ortsvergleich:** ein Code (`MetrikZeile` mit `context`), keine neue Komponente.
> **Mandantentrennung/Kanäle:** nicht betroffen (reine Editor-Oberfläche, keine Nutzerdaten, keine Briefing-Inhalte).
> **i18n:** nur Katalog (`docs/reference/i18n_konventionen.md`); Protokoll-Token werden nicht übersetzt.

## Scope

Reines Frontend. Neuer Schlüssel `wetter.erklaer.vorbote_anzeige`:

- de: „Vorbote ohne Ampel: nur zur Anzeige, kein Alarm. Roh oder Einfach stellst du unten unter „Was steht wo“ ein.“
- en: „Precursor without a traffic light: display only, no alert. You set raw or simple below under ‘What goes where’.“

`erklaersatz()` wählt ihn, wenn die Metrik Vorbote und `display_only` ist. Vorboten mit Ampel behalten
`wetter.erklaer.vorbote`; reine Anzeige ohne Vorbote behält `wetter.erklaer.anzeige`. Untertitel und rechte
Beschriftung bleiben unverändert.

## Estimated Scope

- **LoC:** ca. 10 Produktivcode, 1 neue Testdatei, 2 angepasste Testdateien.
- **Files:** 3 Produktivdateien (ampelModell.ts, de/en wetter.json), 4 Testdateien
- **Effort:** low

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `MetrikZeile.svelte` | component | rendert den Erklärsatz (Trip und Orte) |
| `/api/metrics` (`src/app/metric_catalog.py`) | API | liefert `is_precursor`, `display_only`, `alertable` |

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** reine Textauswahl innerhalb der bestehenden Reiter-Wetter-Logik; der neue Text läuft über den Katalog nach ADR-0104, keine Entscheidungsfläche berührt.

## Definition of Done

- Luftdruck zeigt in Trip und Orte, DE und EN, den neuen Satz und nicht mehr „Nur im Briefing gefärbt“.
- Gefühlte Temperatur, Bewölkung, Taupunkt zeigen weiter den Vorbote-Satz.
- Katalog-Parität de/en grün, bestehende Wetter-Tab-Tests grün.

## Test Plan

Frontend-Test `frontend/src/lib/components/shared/wetter-tab/__tests__/fix3086_luftdruck_erklaersatz.test.ts`
rendert die echte `MetrikZeile` mit den Eigenschaften aus der echten Python-Antwort von `/api/metrics`.
Zusätzlich angepasst: `fix2955_metrik_inhalte.test.ts` (AC-1 Luftdruck).

## Acceptance Criteria

- **AC-1:** Given Luftdruck ist ein Vorbote ohne Ampel (reine Anzeige) / When die Zeile im Reiter Wetter in Deutsch angezeigt wird / Then lautet der Erklärsatz „Vorbote ohne Ampel: nur zur Anzeige, kein Alarm. Roh oder Einfach stellst du unten unter „Was steht wo“ ein.“ und enthält nicht „gefärbt“.
- **AC-2:** Given dieselbe Zeile / When die Sprache Englisch ist / Then lautet der Erklärsatz „Precursor without a traffic light: display only, no alert. You set raw or simple below under ‘What goes where’.“ aus dem Nachrichtenkatalog.
- **AC-3:** Given Gefühlte Temperatur, Bewölkung und Taupunkt (Vorboten mit Ampel) / When die Zeilen angezeigt werden / Then zeigen sie unverändert „Nur im Briefing gefärbt. Vorboten lösen keinen Alarm aus.“
- **AC-4:** Given eine reine Anzeige-Metrik, die kein Vorbote ist (z. B. Windrichtung) / When die Zeile angezeigt wird / Then zeigt sie unverändert den Anzeige-Satz „Nur Anzeige: keine Ampel und kein Alarm. …“
- **AC-5:** Given die Luftdruck-Zeile / When sie angezeigt wird / Then bleiben Untertitel „Vorbote, kein Alarm“ und rechte Beschriftung „kein Alarm (Vorbote)“ erhalten (AC-1 #2955).
- **AC-6:** Given der Schlüssel `wetter.erklaer.vorbote_anzeige` / When die Kataloge de und en verglichen werden / Then existiert er in beiden mit derselben Platzhaltermenge (keine).

## Changelog

- 2026-11-30: Initiale Spec (Cloud-Sitzung, #3086).
- 2026-12-02: Pflichtabschnitte Dependencies/ADR/Changelog ergänzt, Mac-Abnahme (#3648); ACs unverändert.
