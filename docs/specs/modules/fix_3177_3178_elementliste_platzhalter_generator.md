---
entity_id: fix_3177_3178_elementliste_platzhalter_generator
type: module
created: 2026-11-29
updated: 2026-11-29
status: approved
version: "1.0"
tags: [elementliste, abgleich, e2e-tooling, ci, "#3177", "#3178", "#2913", "ADR-0112"]
---

# Elementlisten-Abgleich: typisierte Platzhalter und Generator-Abgleich in der CI (#3177, #3178)

## Approval

- [x] Approved — Tech Lead (reines Prüfwerkzeug, keine Produktwirkung; Auftrag des Orchestrators, Epic #3466)

## Purpose

Der Elementlisten-Abgleich (ADR-0112) soll neue Texte in der Übersicht zuverlässig als `zusaetzlich` melden.
Zwei Lücken schwächen diese Zusage: (1) Platzhalter in Ausnahme-/Besitzer-Mustern (`elementliste_besitzer.json`)
passen auf beliebigen Text, (2) ob die eingecheckte `elementliste.json` zum Generator passt, prüft kein
Pflichtlauf. Das Produktverhalten ändert sich nicht.

## Source

- **File:** `frontend/e2e/elementliste_abgleich_logik.ts` — **Identifier:** `zielMuster`, `leseAusnahmen`, `leseBesitzer`, `ZIEL_PLATZHALTER`
- **File:** `.github/workflows/ci.yml` — Job `e2e`, neuer Schritt „Elementlisten-Generator ↔ eingecheckte Liste“
- **File:** `frontend/e2e/elementliste-generator.mockup.spec.ts` (unverändert, wird nun in der CI ausgeführt)

## Design

**#3177:** `zielMuster` (Ausnahmen und Besitzer der Gegenrichtung) bildet jeden Platzhalter über eine feste Tabelle ab:

| Typ | Platzhalter | Ausdruck |
|---|---|---|
| Zahl | `zahl`, `anzahl`, `count`, `ausloesend`, `ausgewaehlt`, `ohne` | Zahl-Text (`ZAHL_TEXT`) |
| Datum | `jahr` (2 oder 4 Ziffern), `tag` (1–2), `monat` (1–2 Ziffern oder Monatsname DE/EN, kurz/lang) | eng |
| Uhrzeit | `zeit` (`H:MM`/`HH:MM`), `stunde` (1–2), `minute` (2) | eng |
| Wochentag | `wochentag` | Wochentagsname DE/EN, kurz/lang, optional „.“ |
| Zone | `zone` | Kürzel (2–5 Großbuchstaben) oder `GMT`/`UTC` mit Versatz |
| Freitext (bewusst) | `zeiten`, `naechster` (zusammengesetzte Versandtexte), `region`, `adresse` (Kontodaten) | beliebig |

Ein unbekannter Platzhalter ist ein Fehler beim Einlesen (fail-closed), damit kein neues Muster unbemerkt
wieder beliebigen Text erlaubt. Die Hinrichtung (`musterAlsRegExp` für Elementlisten-Muster) bleibt unverändert;
die im Issue genannten Muster stehen alle in `elementliste_besitzer.json` und laufen über `zielMuster`.

**#3178:** Der CI-Job `e2e` (hat Node, Playwright und Chromium) führt nach der Browser-Installation
`npx playwright test --config playwright.elementliste.mockup.config.ts` aus (file://, kein Server, ~1 min).
Die sechs Pflicht-Checks bleiben unverändert benannt.

## Acceptance Criteria

**AC-1:** Given eine Ausnahme `Morgen {zeit}`, When der Live-Text `Morgen 07:00` geprüft wird, Then gilt er als erklärt; When der Live-Text `Morgen irgendwann` geprüft wird, Then erscheint er als `zusaetzlich`.

**AC-2:** Given die Ausnahme `{wochentag} {tag}.{monat}. {stunde}:{minute} ({zone})`, When `Mo 30.11. 07:00 (MEZ)` geprüft wird, Then gilt er als erklärt; When `Neuer Hinweis 30.11. 07:00 (MEZ)` geprüft wird, Then erscheint er als `zusaetzlich`.

**AC-3:** Given die Ausnahme `20{jahr}-{monat}-{tag}`, When `2026-11-30` geprüft wird, Then ist er erklärt; When `20xx-neu-Text` geprüft wird, Then erscheint er als `zusaetzlich`.

**AC-4:** Given eine Ausnahme oder ein Besitzer mit unbekanntem Platzhalter (z. B. `{irgendwas}`), When die Datei eingelesen wird, Then bricht das Einlesen mit einer Fehlermeldung ab, die den Platzhalter nennt.

**AC-5:** Given die eingecheckte `elementliste_besitzer.json`, When sie mit Elementliste eingelesen wird, Then gelingt das ohne Fehler (alle Platzhalter sind typisiert oder bewusst als Freitext geführt).

**AC-6:** Given ein Pull Request, When die CI läuft, Then führt der Job `e2e` den Generator-Abgleich gegen das Mockup aus, und ein verfälschter Generator (z. B. ein Abschnitt fehlt) lässt den Job rot werden.

## Test Plan

- Kern-Schicht: `frontend/e2e/fix3177_platzhalter_typisiert.test.ts` (AC-1 bis AC-5) über `findeZusaetzliche`, `leseAusnahmen`, `leseBesitzer`.
- AC-6: CI-Lauf des PR; Gegenprobe lokal mit verfälschtem Generator (Ergebnis im PR).
