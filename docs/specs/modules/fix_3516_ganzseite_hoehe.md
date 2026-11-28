---
entity_id: fix_3516_ganzseite_hoehe
type: bugfix
created: 2026-11-28
updated: 2026-11-28
status: draft
version: "1.0"
workflow: fix-3516-ganzseite-hoehe
tags: [test-infrastruktur, bildabgleich, e2e]
---

# Ganzseitenaufnahme: vollständige Höhe (Issue #3516)

## Approval

- [ ] Approved

## Purpose

Der gemeinsame Ganzseiten-Aufnahme-Helfer `ganzseite()` soll nie wieder ein unvollständiges Bild an den Bildprüfer geben. Der Abnahme-Lauf #3009 lieferte 1280-px-Staging-Bilder mit exakt 900 px Höhe, obwohl die Seite danach 2231 bis 4929 px hoch wurde: Der Reiter-Inhalt lädt nach Sichtbarwerden der Reiterleiste asynchron nach, der Helfer fotografierte sofort. Der Helfer wartet künftig auf eine stabile Seitenhöhe, klappt zusätzlich jeden scrollenden Bereich auf und scheitert laut, statt ein verfälschtes Bild zu liefern.

## Source

- **File:** `frontend/e2e/ganzseitenaufnahme.ts`
- **Identifier:** `ganzseite(page, datei)` (Signatur und Rückgabe `{ breite, hoehe }` bleiben unverändert)

> Schicht: reine Test-Infrastruktur unter `frontend/e2e/`. Kein Produktcode, keine Nutzerdaten, kein Briefing- oder Alarm-Inhalt. Kein Trip/Vergleich-Pendant (Helfer ist für beide gemeinsam).

## Befund (per Sonde gegen Staging belegt, 28.11.2026)

Details: `docs/context/fix-3516-ganzseite-hoehe.md`.

- Die Vermutung im Issue (innerer Scroll-Container) trifft **nicht** zu: Nach dem Aufklappen hat kein Element verborgenen senkrechten Überlauf.
- Echte Ursache ist ein Wettlauf: `fullPage` misst die Dokumenthöhe zum Fotozeitpunkt (z. B. 900 px); danach wächst das Dokument (trip/wetter bis 4929 px, vergleich/wetter 2231 bis 3206 px).
- Etappen, Orte und ort1-Übersicht bei 1280 px sind vollständig; die Seiten sind kürzer als 900 px. Das ist kein Fehler.
- Das generische Aufklappen und die Überlauf-Zusicherung aus dem Issue werden trotzdem umgesetzt, damit eine künftige Scrollbox nicht still abgeschnitten wird.

## Scope

### Affected Files

| Datei | Änderung | Beschreibung |
|-------|----------|--------------|
| `frontend/e2e/ganzseitenaufnahme.ts` | MODIFY | Generisches Aufklappen, Höhenstabilität, Überlauf-Zusicherung, Bildhöhen-Nachkontrolle |
| `frontend/e2e/ganzseitenaufnahme-selbsttest.spec.ts` | MODIFY | Neue Kern-Selbsttests (AC-1 bis AC-7) auf echten `setContent`-Seiten |
| `docs/reference/workflow_und_agenten.md` | MODIFY | Absatz zum Helfer (Zeile ca. 56 bis 61) um Höhenstabilität und Überlauf ergänzen |
| `docs/specs/modules/fix_3516_ganzseite_hoehe.md` | CREATE | Diese Spec |

### Estimated Scope

- **LoC:** ca. +80 (Helfer) / +140 (Selbsttest) / +6 (Doku)
- **Files:** 4
- **Effort:** low bis medium

**Außerhalb des Scopes:** Produktcode; die Aufrufer-Skripte (bleiben unverändert und profitieren automatisch); Offene Dialoge (gehören in ein Viewport-Foto).

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `docs/specs/fast/fix-2953-aufnahme-breite.md` | spec | Vorgänger: Rahmen-Stile (`data-gz-aufnahme`), Breitenprüfung („breit") |
| `docs/specs/modules/ganzseitenaufnahme_fixed_ausblenden.md` | spec | Vorgänger: fixed-Ausblenden (`data-gz-aufnahme-fixed`), AX-5 byte-gleiches Foto |
| `frontend/e2e/ganzseitenaufnahme-selbsttest.spec.ts` | test | Selbsttest mit Helfer `pixel()`, `rahmen()`, `alleStile()` |
| Playwright `page.evaluate`, `page.screenshot({ fullPage: true })` | library | Messen, Aufklappen, Foto |
| Aufrufer: `abnahme-3009-ganzseite.staging.spec.ts`, `wsw-abnahme-3037`, `s3b2795-zustellung-bilder`, `fix2913-metrikliste-mockup`, `hub-kopf-c2-bildabgleich` | test | Unverändert; werden durch Warten langsamer, aber nie falsch |

## Implementation Details

Reihenfolge in `ganzseite()` (alles im `try`, Wiederherstellung im `finally` wie bisher):

1. **Rahmen aufheben** wie bisher (html, body, `.h-screen`, `main`), dann **fixed ausblenden** (#3013).
2. **Höhenstabilität:** `document.documentElement.scrollHeight` im Takt von 100 ms lesen; stabil, sobald der Wert 1000 ms unverändert blieb. Zeitgrenze gesamt 15 s; danach Fehler, dessen Meldung „Höhe" und „nicht stabil" enthält. Konstanten (Takt, Ruhefenster, Grenze) benannt am Dateikopf.
3. **Generisches Aufklappen** nach der Ruhe: jedes Element unter `body` ohne berechnetes `position: fixed`, dessen berechnetes `overflow-y` in {auto, scroll, hidden, clip} liegt und dessen `scrollHeight > clientHeight`, bekommt `height: auto`, `max-height: none`, `overflow: visible` (je `!important`). Marker `data-gz-aufnahme` wird je Element vor der ersten Stiländerung gesetzt (nur wenn noch nicht gesetzt, damit der Ursprungs-Stil nicht überschrieben wird). Wiederholen, bis keine neuen Kandidaten mehr hinzukommen (verschachtelte Scroller), höchstens 10 Durchläufe. Nach dem Aufklappen kann sich die Höhe ändern: Schritt 2 und 3 laufen danach erneut, bis beide ruhig sind (gemeinsame Zeitgrenze 15 s).
4. **Überlauf-Zusicherung:** Nach dem Aufklappen darf kein Element (ohne fixed) mit berechnetem `overflow-y ≠ visible` und `scrollHeight > clientHeight + 1` übrig sein; sonst wirft `ganzseite()` mit einer Meldung, die „Überlauf" und den Elementnamen (Tag, id, Klasse) enthält.
5. **Foto** (`fullPage: true`), danach **Nachkontrolle:** PNG-Höhe (IHDR Bytes 20 bis 23) muss der aktuellen Dokumenthöhe entsprechen (Toleranz 1 px); sonst Fehler mit „hoch" (Inhalt wuchs während des Fotos). Breitenprüfung #2953 („breit") bleibt unverändert.
6. **Wiederherstellung im `finally`** unverändert (zuerst `data-gz-aufnahme-fixed`, dann `data-gz-aufnahme`; fehlendes `style`-Attribut wird wieder entfernt), auch nach jedem Fehlschlag und jeder Zeitüberschreitung.

**Byte-Gleichheit bei statischer Seite (AX-5 aus #3013):** Auf einer Seite ohne fixed-Elemente und ohne Nachladen ändert der Helfer nichts am Foto. Die Wartezeit ändert nur den Zeitpunkt, nicht das Bild. Das Aufklappen betrifft nur Kandidaten mit echtem Überlauf; gibt es keine, bleibt das Foto byte-gleich zum bisherigen Ablauf.

**Wahl des Falls für die Überlauf-Zusicherung (Selbsttest d):** Ein Überlauf, den der Helfer per Inline-`!important` nicht aufklappen kann, ist mit reinem CSS nicht ehrlich konstruierbar, weil Inline-`!important` jede Stylesheet-Regel schlägt. Gewählt wird daher ein Seiten-Skript, das sich wie ein Framework verhält, das fremde Stiländerungen zurücknimmt: Ein `MutationObserver` auf dem `style`-Attribut eines Elements setzt dort jedes Mal `overflow-y: hidden` und `height: 100px` wieder ein, während der Inhalt 400 px hoch ist. So bleibt nach dem Aufklappen ein echter verborgener Überlauf im echten Browser bestehen. Das Gegenstück ist reproduzierbar und braucht weder Mock noch Gate-Änderung. Kann der Observer-Fall im Browser nicht stabil rot/grün geführt werden, ist die Ausweichwahl ein `<textarea>` mit mehr Zeilen als sichtbar, falls dessen berechnetes `overflow-y` nach `overflow: visible` weiterhin ≠ visible bleibt; die Entscheidung dokumentiert der Entwickler im Testkopf.

## Expected Behavior

- **Input:** Playwright-Seite und Zieldatei, wie bisher.
- **Output:** Ganzseiten-PNG in voller, ruhiger Höhe, Breite gleich Viewport-Breite; Rückgabe `{ breite, hoehe }`.
- **Fehlerfälle (statt falschem Bild):** Höhe nicht stabil (innerhalb 15 s), verborgener Überlauf nach dem Aufklappen, Bildhöhe weicht von Dokumenthöhe ab, Breite weicht ab.
- **Side effects:** Keine bleibenden; nach dem Aufruf, auch bei Fehlschlag, haben alle Elemente exakt ihr ursprüngliches `style`-Attribut.

## Test Plan

### Automated Tests (TDD RED)

Kern-Selbsttests in `frontend/e2e/ganzseitenaufnahme-selbsttest.spec.ts`, echte `page.setContent`-Seiten im Chromium, kein Mock, ohne Login und Netz. Testbefehl: `cd frontend && npx playwright test e2e/ganzseitenaufnahme-selbsttest.spec.ts --workers=1`.

- [ ] Test 1 (Gegenprobe Scroll-Container): GIVEN Seite mit innerem `overflow-y:auto`-Container (Höhe 300 px, Inhalt 1500 px, unterster Block in auffälliger Farbe) WHEN der alte Ablauf (nur html/body/.h-screen/main) fotografiert THEN Bildhöhe entspricht nur dem Viewport und die Farbe fehlt.
- [ ] Test 2: GIVEN dieselbe Seite WHEN `ganzseite()` THEN volle Höhe, Farbe des untersten Blocks im Bild (`pixel()`), alle `style`-Attribute danach byte-identisch.
- [ ] Test 3 (Gegenprobe Nachladen): GIVEN Inhalt, der per `setTimeout` ab ca. 600 ms in Stufen wächst WHEN sofort fotografiert wird THEN Bildhöhe gleich Viewport-Höhe.
- [ ] Test 4: GIVEN dieselbe Seite WHEN `ganzseite()` THEN Bildhöhe gleich Endhöhe der Seite.
- [ ] Test 5: GIVEN Inhalt, der per `setInterval` dauerhaft wächst WHEN `ganzseite()` THEN Fehler mit „stabil" innerhalb von ca. 17 s, Stile exakt zurück.
- [ ] Test 6: GIVEN Element, dessen Überlauf ein Seiten-Skript nach dem Aufklappen wiederherstellt WHEN `ganzseite()` THEN Fehler mit „Überlauf", Stile exakt zurück.
- [ ] Test 7: GIVEN Seite, die während des Fotos wächst (Wachstum direkt nach Ruhefenster ausgelöst) WHEN `ganzseite()` THEN Fehler mit „hoch", Stile exakt zurück.
- [ ] Test 8: bestehende Tests #2953 (Breite) und #3013 AX-1 bis AX-5 bleiben grün (Regression, inklusive byte-gleiches Foto).

Der Selbsttest wird vor der Implementierung rot nachgewiesen (Tests 2, 4, 5, 6, 7 scheitern am heutigen Helfer).

## Acceptance Criteria

- **AC-1:** Given eine Seite mit einem inneren Scroll-Container (`overflow-y: auto`, 300 px hoch, Inhalt 1500 px, unterster Block in auffälliger Farbe) / When die Ganzseitenaufnahme im bisherigen Ablauf (nur html, body, `.h-screen`, `main`) gemacht wird / Then ist das Bild nur so hoch wie der Bildschirm und die Farbe des untersten Blocks fehlt (Gegenprobe: der Aufbau bildet den Fehler nach).
  - Test: Fehler im echten Browser nachgestellt; ohne diese Gegenprobe wäre AC-2 nicht aussagekräftig.

- **AC-2:** Given dieselbe Seite mit innerem Scroll-Container / When `ganzseite()` aufgerufen wird / Then ist das Bild so hoch wie die volle Seite, die Farbe des untersten Blocks ist im Bild sichtbar und alle `style`-Attribute der Seite sind danach byte-identisch zum Zustand vorher.
  - Test: Bildhöhe aus dem PNG-Kopf, Pixelprobe auf den untersten Block, `style`-Attribute vor und nach dem Aufruf vergleichen.

- **AC-3:** Given eine Seite, deren Inhalt erst nach etwa 600 ms in mehreren Stufen auf die Endhöhe wächst / When sofort ein Ganzseitenfoto gemacht wird / Then ist das Bild nur so hoch wie der Bildschirm (Gegenprobe des Wettlaufs aus dem Abnahme-Lauf #3009).
  - Test: Sofortiges `page.screenshot({ fullPage: true })` auf der nachladenden Seite, Bildhöhe gleich Viewport-Höhe.

- **AC-4:** Given dieselbe nachladende Seite / When `ganzseite()` aufgerufen wird / Then wartet der Helfer, bis die Seitenhöhe 1000 ms unverändert blieb, und liefert ein Bild in voller Endhöhe, das auch den zuletzt nachgeladenen Inhalt zeigt.
  - Test: Bildhöhe gleich Endhöhe der Seite, Pixelprobe auf den zuletzt nachgeladenen Block.

- **AC-5:** Given eine Seite, deren Inhalt dauerhaft weiterwächst (`setInterval`) / When `ganzseite()` aufgerufen wird / Then wirft der Helfer nach höchstens etwa 15 s einen Fehler, dessen Meldung „Höhe" und „nicht stabil" enthält, und alle `style`-Attribute sind danach exakt wie vorher.
  - Test: Fehler erwarten (Meldung prüfen), Dauer unter 20 s prüfen, Stile vor und nach vergleichen; Testzeitgrenze entsprechend anheben.

- **AC-6:** Given ein Element, dessen verborgener senkrechter Überlauf sich nicht aufklappen lässt (ein Seiten-Skript setzt `overflow-y: hidden` und feste Höhe nach jeder Stiländerung wieder ein) / When `ganzseite()` aufgerufen wird / Then wirft der Helfer einen Fehler mit „Überlauf" in der Meldung, statt ein abgeschnittenes Bild zu liefern, und stellt alle Stile exakt wieder her.
  - Test: Fehler erwarten, Meldung auf „Überlauf" prüfen, `style`-Attribute vor und nach vergleichen. Wahl des Falls siehe Implementation Details.

- **AC-7:** Given eine Seite, die erst nach dem Ruhefenster, also während des Fotos, höher wird / When `ganzseite()` die Bildhöhe gegen die aktuelle Dokumenthöhe prüft / Then wirft der Helfer einen Fehler mit „hoch" in der Meldung und gibt das verfälschte Bild nicht zurück; die Stile sind danach exakt wie vorher.
  - Test: Seite mit Wachstum, das gezielt nach der Stabilitätsprüfung ausgelöst wird (z. B. über das Foto-Ereignis `resize` des Viewports); Fehler und Stile prüfen.

- **AC-8:** Given eine statische Seite ohne fest positionierte Elemente, ohne Nachladen und ohne Scroll-Container (Mockup-Seite oder Desktop 1280) / When die Ganzseitenaufnahme mit dem neuen Helfer gemacht wird / Then ist das Foto byte-gleich zum Foto des bisherigen Ablaufs und die Breitenprüfung (#2953) sowie das Ausblenden fester Elemente (#3013) verhalten sich unverändert.
  - Test: Bestehende Selbsttests #2953 und #3013 AX-1 bis AX-5 laufen unverändert grün, AX-5 vergleicht die Foto-Bytes.

## Definition of Done

- AC-1 bis AC-8 durch den Selbsttest im echten Browser belegt, vorher rot nachgewiesen
- Doku-Absatz in `docs/reference/workflow_und_agenten.md` ergänzt
- Adversary-Verdict VERIFIED, alle 6 CI-Checks grün, Änderung in `main`
- **Folgeschritt (nicht Teil dieser Lieferung):** Abnahme #3009 erneut laufen lassen; die 1280-px-Wetterbilder (trip/wetter, vergleich/wetter, Übersicht) müssen nun voll sein. Etappen, Orte und ort1 bei 1280 px bleiben kürzer als 900 px und sind kein Fehler.

## Known Limitations

- Die Aufnahme wird langsamer (mindestens 1 s Ruhefenster je Aufruf).
- Ein Inhalt, der sich dauerhaft ändert (Endlos-Animation mit Höhenänderung), lässt die Aufnahme bewusst scheitern; die Ursache gehört dann in die Seite.
- Elemente in Shadow-DOM werden von Aufklappen und Überlauf-Zusicherung nicht erfasst (in der App nicht vorhanden).
- Offene Dialoge und sticky-Elemente verhalten sich wie in #3013 beschrieben.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Erweiterung eines Test-Werkzeugs nach den Mustern aus #2953 und #3013; keine Entscheidungsfläche (Kanäle, Provider, Datenmodell, Auth, Deploy) berührt.

## Changelog

- 2026-11-28: Initial spec created (Issue #3516, Workflow fix-3516-ganzseite-hoehe)
