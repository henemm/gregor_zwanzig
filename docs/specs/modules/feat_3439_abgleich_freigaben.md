---
entity_id: feat_3439_abgleich_freigaben
type: feature
created: 2026-11-28
updated: 2026-11-28
status: draft
version: "1.0"
workflow: feat-3439-abgleich-freigaben
tags: [elementliste, abgleich, freigaben, pruefkonto, "#3439", "#2913"]
---

# Elementlisten-Abgleich: restliche Abweichungen auflösen (Issue #3439)

## Approval

- [ ] Approved

## Purpose

Der Elementlisten-Abgleich `--strict --abnahme` (Staging, Prüfkonto geseedet, DE und EN) soll `abweichend + nicht_pruefbar = 0` liefern und keinen Zusatztext ohne Besitzer mehr zeigen. Die übrigen Abweichungen sind keine Produktfehler, sondern Prüfkonto-Daten, bewusste Entscheidungen oder geteilte Textknoten; sie werden per Abgleich-Logik, Seed, Freigabe oder Ausnahme je mit Spec-Stelle aufgelöst. Das Produktverhalten ändert sich nicht.

## Source

- **File:** `frontend/e2e/elementliste_abgleich_logik.ts`
- **Identifier:** `bewerteAbschnitt`, `findeZusaetzliche`, `wendeFreigabenAn`

> **Schicht:** reines Prüfwerkzeug und Prüfdaten (Frontend-Testschicht `frontend/e2e/`, `scripts/`, `docs/context/einstellungen_neu/`, Seed für das Staging-Prüfkonto). Kein Go-API-, Python-Core- oder UI-Code. Trip/Ortsvergleich-Teilung nicht berührt; keine Briefing- oder Alarm-Inhalte (Kanäle nicht betroffen). Der Seed bewegt nur Prüfkonto-Daten (RMW mit Merge, echte `user_id` des Prüfkontos, kein `"default"`).

## Estimated Scope

- **LoC:** ca. 150-200 Code (Logik ~60, Generator ~20, Seed ~10) + ~150 Tests; Daten-JSON ca. +150/-150
- **Files:** 8 (siehe Implementation Details)
- **Effort:** medium

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `frontend/e2e/elementliste_abgleich_logik.ts` | module | Abgleich-Logik (Cluster 1) |
| `scripts/elementliste_aus_mockup.ts` | script | Generator der Elementliste (EN-Lücken, Hash-Check) |
| `scripts/staging_pruefkonto_mockupdaten.py` | script | Seed des Prüfkontos (Orte-`group`) |
| `docs/context/einstellungen_neu/elementliste_freigaben.json` | data | Freigaben mit Spec-Stelle |
| `docs/context/einstellungen_neu/elementliste_besitzer.json` | data | Besitzer und Ausnahmen mit Spec-Stelle |
| `feat_3443_entwurf_aktivieren.md` | spec | Beleg: Entwurf mit Orten ist im Datenmodell unmöglich (Z.81) |
| `feat_2969_elementliste_uebersicht.md` | spec | Übersicht bewusst nicht in der Elementliste |
| `feat_2913_abgleich_ganzseite.md` | spec | Abschluss verlangt `--strict` grün |

## Implementation Details

Ausgangsmessung 28.11.2026 (Staging, `--strict --abnahme`): DE abweichend 80, ohne Besitzer 28; EN abweichend 60, nicht prüfbar 28, ohne Besitzer 29. Entscheidungen je Cluster (Tech Lead):

1. **Geteilte Textknoten:** Abgleich-Logik. In `bewerteAbschnitt` werden direkt benachbarte Textblöcke im selben Abschnitt (höchstens 3) zusammengeführt, wenn ihre Verkettung mit Leerzeichen genau ein Soll trifft und kein Einzelblock dieses Soll trifft (Einzelblock hat Vorrang). Verbrauchte Blöcke zählen nicht zusätzlich in `findeZusaetzliche`. `sichtbareTextBloecke` bleibt unverändert.
2. **Status „Fertig“:** Freigabe plus Ausnahme (Produkt behält „Fertig“, Mockup „fertig“).
3. **Orts-Vergleich „Entwurf“/„Aktivieren“:** Freigabe plus Ausnahmen; Seed kann keinen Entwurf mit Orten herstellen.
4. **aria-Beschriftungen** Briefing-Zeiten und Stille Stunden: Freigabe plus Ausnahmen für die Live-Texte.
5. **Prüfkonto-Adresse:** Muster mit engem Präfix `bestätigt · gregor-test+`, nicht `{adresse}` allein.
6. **Orte-Zweitzeile:** Seed setzt `group` (Stadt, Ems, Teutoburger Wald) per Read-Modify-Write mit Merge.
7. **EN-Lücken:** Generator entfernt den „▾ “-Präfix vor der Katalogsuche auch in Kopf/Vorlage; Meta-Zeile und Vorlagenname per Freigabe mit Muster bzw. Eigennamen; „eigene · aus GR221 gespeichert“ per Ausnahme.
8. **Übersicht-Zusatztexte:** Ausnahmen mit Muster (Zeitstempel als Muster) und Spec-Stelle.
9. **Besitzer #2913** (schließt mit der Abnahme): Einträge werden zu Ausnahmen mit Spec-Stelle; Besitzer-Einträge ohne Treffer oder mit Verweis auf geschlossene Issues werden entfernt (erst nach der Messung).

Betroffene Dateien:

| Datei | Änderung |
|-------|----------|
| `frontend/e2e/elementliste_abgleich_logik.ts` | MODIFY (Cluster 1) |
| `frontend/src/lib/__tests__/elementliste_geteilte_knoten_3439.test.ts` | CREATE (Unit-Test, node --test) |
| `scripts/elementliste_aus_mockup.ts` | MODIFY (▾-Präfix) |
| `docs/context/einstellungen_neu/elementliste.json` | REGENERATE nur über Generator |
| `scripts/staging_pruefkonto_mockupdaten.py` und `tests/tdd/test_staging_pruefkonto_mockupdaten.py` | MODIFY (`group`) |
| `docs/context/einstellungen_neu/elementliste_freigaben.json` | MODIFY |
| `docs/context/einstellungen_neu/elementliste_besitzer.json` | MODIFY |

Reihenfolge: Spec, TDD rot, Seed, Logik, Generator, Freigaben/Ausnahmen, Neumessung DE+EN, Besitzer-Bereinigung, zweite Neumessung. Jede neue Freigabe/Ausnahme trägt `spec: docs/specs/modules/feat_3439_abgleich_freigaben.md AC-n`. Es werden keine Schritte benötigt, die eine menschliche Sperre oder eine Änderung der Gate-Konfiguration verlangen.

## Expected Behavior

- **Input:** Staging-Seite mit geseedetem Prüfkonto, Elementliste, Freigaben, Besitzer-Datei.
- **Output:** Abgleich-Bericht DE und EN mit `abweichend + nicht_pruefbar = 0` und ohne Besitzer = 0 (Exit 0 bei `--strict`).
- **Side effects:** Prüfkonto-Orte erhalten `group`; keine Änderung am Produktverhalten.

## Acceptance Criteria

- **AC-1:** Given ein Soll-Element wie „Trips /“ oder „▾ 1 Abweichung“, das live in zwei bis drei direkt benachbarten Textknoten im selben Abschnitt steht / When der Abgleich läuft / Then wird es als ein Treffer gewertet und die verbrauchten Knoten erscheinen nicht zusätzlich als Zusatztext; bei vertauschter Reihenfolge, einer Lücke dazwischen, fehlendem Block, mehr als 3 Blöcken oder wenn ein Einzelblock das Soll bereits trifft, bleibt es bei der bisherigen Bewertung (nichts wird maskiert).
  - Test: node --test Kern (`elementliste_geteilte_knoten_3439.test.ts`, Positiv- und Negativfälle mit echter Abgleich-Logik, kein Mock)

- **AC-2:** Given das gemeinsame Status-Schild zeigt live „Fertig“ (EN „Finished“), das Mockup „fertig“ / When der Abgleich läuft / Then ist die Abweichung durch eine Freigabe mit dieser Spec-Stelle gedeckt, der Produkttext bleibt „Fertig“, und das Live-Vorkommen „Fertig“ in Zustellung/Etappen ist eine Ausnahme mit dieser Spec-Stelle.
  - Test: Staging-Messung (`--strict --abnahme` DE und EN) plus node --test Kern (Freigabe wird angewandt, Muster trifft nur diesen Text)

- **AC-3:** Given ein Orts-Vergleich, der im Mockup als Entwurf mit Orten gezeigt wird, das Datenmodell aber keinen Entwurf mit Orten zulässt (feat_3443_entwurf_aktivieren.md Z.81) / When der Abgleich läuft / Then sind „Entwurf“ und „Aktivieren“ per Freigabe gedeckt und die Live-Texte „Aktiv“, „Läuft automatisch …“, „Pausieren“ per Ausnahme, je mit dieser Spec-Stelle; der Seed legt den Vergleich weiterhin aktiv an.
  - Test: Staging-Messung (`--strict --abnahme` DE und EN); Seed-Verhalten pytest Seed (Vergleich bleibt aktiv)

- **AC-4:** Given die Eingabefelder der Briefing-Zeiten und der Stillen Stunden tragen live aria-Beschriftungen wie „Uhrzeit Morgen-Briefing“ oder „Stille Stunden von“, das Mockup „Uhrzeit Morgen“, „von“, „bis“ / When der Abgleich läuft (DE und EN) / Then sind Soll-Abweichung und EN-Lücke per Freigabe mit dieser Spec-Stelle gedeckt und die Live-Texte per Ausnahme mit dieser Spec-Stelle, nicht mehr per Besitzer #2795.
  - Test: Staging-Messung (`--strict --abnahme` DE und EN) plus node --test Kern (Freigabe deckt EN-Lücke)

- **AC-5:** Given der Kanal-Reiter des Prüfkontos zeigt „bestätigt · gregor-test+pruefkonto@…“ statt der Mockup-Adresse / When der Abgleich läuft / Then ist die Abweichung durch ein Muster mit festem Präfix `bestätigt · gregor-test+` gedeckt (kein offenes `{adresse}`), und ein anderer Präfix bleibt abweichend.
  - Test: node --test Kern (Muster trifft Prüfkonto-Adresse, trifft fremden Präfix nicht) plus Staging-Messung

- **AC-6:** Given das Prüfkonto wurde mit dem Seed angelegt oder erneut geseedet / When die Orte-Liste geöffnet wird / Then zeigt jeder Seed-Ort die Zweitzeile mit Gruppe und Höhe („Stadt · 60 m“, „Ems · 52 m“, „Teutoburger Wald · 235 m“), weil der Seed `group` setzt; bestehende Felder eines vorhandenen Orts bleiben beim erneuten Seeden erhalten (Read-Modify-Write mit Merge).
  - Test: pytest Seed (`tests/tdd/test_staging_pruefkonto_mockupdaten.py`: `group` gesetzt, Merge erhält Fremdfelder, zwei verschiedene Nutzer ohne Vermischung) plus Staging-Messung

- **AC-7:** Given die EN-Elementliste enthält Soll-Texte mit „▾ “-Präfix und sprachspezifische Kopf-/Vorlagentexte (Meta-Zeile, Vorlagenname „Mallorca Frühling“, „eigene · aus GR221 gespeichert“) / When die Elementliste generiert und der EN-Abgleich gemessen wird / Then findet der Generator den Katalogschlüssel auch in Kopf und Vorlage (keine EN-Lücke für „▾ 1 Abweichung“, „▾ unverändert“), die übrigen Texte sind per Freigabe mit Muster, Eigennamen oder Ausnahme mit dieser Spec-Stelle gedeckt, und `elementliste.json` entsteht nur über den Generator (Hash-Check grün).
  - Test: node --test Kern (`elementliste_aktuell.test.ts` Hash-Check, Generator-Test für ▾-Präfix) plus Staging-Messung EN

- **AC-8:** Given die Übersicht zeigt datenabhängige Versandprotokoll-Texte („Email · Telegram“, „✈“, „◆“, „Morgen“/„Morning“, „· von Hand“/„· sent manually“, Zeitstempel, „email, telegram“, „Allgemein“/„General“), die bewusst nicht in der Elementliste stehen (#2969) / When der Abgleich läuft / Then sind sie durch Ausnahmen mit Muster (Zeitstempel als Muster) und dieser Spec-Stelle gedeckt und die Messung bricht beim nächsten Versand nicht.
  - Test: Staging-Messung (`--strict --abnahme` DE und EN) plus node --test Kern (Zeitstempel-Muster trifft DE- und EN-Format, nicht beliebigen Text)

- **AC-9:** Given Zusatztexte wie „Gespeichert“/„Saved“, „−“ und „Aktiv“ trugen Besitzer #2913, das mit der Abnahme geschlossen wird / When die Besitzer-Datei bereinigt ist / Then sind diese Texte Ausnahmen mit Spec-Stelle dieser Spec und kein Eintrag verweist mehr auf #2913.
  - Test: Daten-Invariante der JSON-Dateien, pytest und node --test Kern (kein Besitzer mit #2913, jede Ausnahme trägt `spec: … AC-n` mit existierender AC) plus Staging-Messung

- **AC-10:** Given die Besitzer-Datei enthält Einträge ohne Treffer in der Messung oder mit Verweis auf geschlossene Issues / When die Bereinigung nach der Messung erfolgt ist / Then sind diese Einträge entfernt, jeder verbleibende Besitzer verweist auf ein offenes Issue und hat einen Treffer, und die bestehenden Invarianten-Tests (`test_3007_besitzerliste.py`, `test_2913_c2_besitzerliste.py`, `elementliste_abgleich_fixloop2.test.ts`) bleiben grün.
  - Test: Daten-Invariante der JSON-Dateien (node --test Kern und pytest) plus zweite Staging-Messung ohne neue Abweichung

- **AC-11:** Given das Prüfkonto ist frisch geseedet / When `npm run elementliste:abgleich -- --strict --abnahme` auf Staging in DE und in EN (`--sprache en`) läuft / Then ist in beiden Berichten abweichend + nicht_pruefbar = 0, die Zahl „ohne Besitzer“ ist 0 und der Exit-Code ist 0.
  - Test: Staging-Messung (beide Sprachen, Berichte im Issue #3439 festgehalten)

## Definition of Done

- [ ] Abgleich erkennt geteilte Textknoten nach den engen Regeln (AC-1), mit Positiv- und Negativtests
- [ ] Seed setzt `group` der Prüfkonto-Orte per Read-Modify-Write mit Merge (AC-6)
- [ ] Generator schließt die EN-Lücke der „▾ …“-Texte, `elementliste.json` neu generiert, Hash-Check grün (AC-7)
- [ ] Jede neue Freigabe und Ausnahme verweist auf eine AC dieser Spec; kein Besitzer mit #2913 oder geschlossenem Verweis, jeder verbleibende Besitzer greift (AC-2 bis AC-5, AC-8 bis AC-10)
- [ ] Staging `--strict --abnahme` DE und EN mit frisch geseedetem Prüfkonto: abweichend + nicht_pruefbar = 0, ohne Besitzer = 0, Ergebnis im Issue #3439 festgehalten (AC-11)
- [ ] Kein Produktverhalten geändert; Adversary-Verdict VERIFIED mit Mutations-Gegenprobe; alle 6 CI-Checks grün; ausgeliefert, Selftest grün

## Test Plan

### Automated Tests (TDD RED)

Kern-Schicht (deterministisch, ohne Netz, kein Mock-Theater; echte Abgleich-Logik mit echten Elementlisten-Einträgen):

- [ ] Neu `frontend/src/lib/__tests__/elementliste_geteilte_knoten_3439.test.ts` (`node --test`): GIVEN Soll „Trips /“ bzw. Muster `▾ {zahl} Abweichung` und Live-Blöcke WHEN `bewerteAbschnitt` + `findeZusaetzliche` THEN gefunden und kein Zusatztext für die verbrauchten Blöcke; Negativfälle vertauscht, Lücke, fehlender Block, mehr als 3 Blöcke, Einzelblock-Vorrang bleiben abweichend (AC-1)
- [ ] Im selben Test bzw. neu `elementliste_freigaben_3439.test.ts`: Freigaben/Ausnahmen aus den echten JSON-Dateien wirken über `wendeFreigabenAn`/`findeZusaetzliche` auf die konkreten Texte (Fertig, Entwurf/Aktivieren, aria-Texte, Prüfkonto-Adresse, Übersicht-Zeitstempel DE/EN) und treffen einen Fremdtext nicht (AC-2 bis AC-5, AC-8)
- [ ] Daten-Invariante (Daten, kein Verhaltensersatz): kein Besitzer mit Verweis #2913 oder auf geschlossene Issues aus der Liste der Spec, jede `spec`-Angabe mit `feat_3439_abgleich_freigaben.md AC-n` nennt eine existierende AC (AC-9, AC-10)
- [ ] Generator: Test für den ▾-Präfix (EN-Text gefunden, keine Lücke) plus bestehender Hash-Check `elementliste_aktuell.test.ts` (AC-7)
- [ ] Seed-Test in `tests/tdd/test_staging_pruefkonto_mockupdaten.py`: Soll-Orte tragen `group`; Merge erhält vorhandene Fremdfelder; Vergleich bleibt aktiv (AC-3, AC-6)

### Staging (Live-Schicht, nach dem Push)

- [ ] Prüfkonto seeden, `npm run elementliste:abgleich -- --strict --abnahme` DE und `--sprache en`, Berichte auswerten (AC-11); nach Besitzer-Bereinigung zweite Messung (AC-10)

## Scope (Affected Files)

| File | Change Type | LoC (ca.) | Description |
|------|-------------|-----------|-------------|
| `frontend/e2e/elementliste_abgleich_logik.ts` | MODIFY | +60 | Geteilte Textknoten in `bewerteAbschnitt`, verbrauchte Blöcke in `findeZusaetzliche` ausnehmen |
| `scripts/elementliste_aus_mockup.ts` | MODIFY | +15 | `ohneAuswahlpfeil` vor `ermittleEn` in Kopf/Vorlage |
| `docs/context/einstellungen_neu/elementliste.json` | REGENERATE | +/-20 | nur über Generator |
| `scripts/staging_pruefkonto_mockupdaten.py` | MODIFY | +10 | `group` je Prüfkonto-Ort |
| `docs/context/einstellungen_neu/elementliste_freigaben.json` | MODIFY | +60 | Freigaben mit Spec-AC |
| `docs/context/einstellungen_neu/elementliste_besitzer.json` | MODIFY | +90/-150 | Ausnahmen mit Spec-AC, Besitzer bereinigt |
| `frontend/src/lib/__tests__/elementliste_geteilte_knoten_3439.test.ts` (+ ggf. `elementliste_freigaben_3439.test.ts`) | CREATE | +150 | Kern-Tests |
| `tests/tdd/test_staging_pruefkonto_mockupdaten.py` | MODIFY | +20 | Seed-Test `group` |

## Known Limitations

- Die Zusammenführung (AC-1) gilt nur für höchstens 3 benachbarte Blöcke im selben Abschnitt; weitere Fälle bleiben bewusst abweichend.
- Ausnahmen und Freigaben sind Prüfdaten und ersetzen keine Produktentscheidung; „Fertig“ bleibt im Produkt.
- Die Messung hängt vom Staging-Zustand des Prüfkontos ab (Seed vorher laufen lassen).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Prüfwerkzeug und Prüfdaten, keine neue Architekturentscheidung; die Entscheidungen je Cluster sind oben dokumentiert.

## Changelog

- 2026-11-28: Initial spec created (Issue #3439, Epic #2913)
