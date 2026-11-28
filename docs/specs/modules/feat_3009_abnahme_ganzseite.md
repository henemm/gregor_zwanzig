---
entity_id: feat_3009_abnahme_ganzseite
type: feature
created: 2026-11-28
updated: 2026-11-28
status: approved
version: "1.0"
workflow: abnahme-3009-strict
tags: [abnahme, elementliste, ganzseite, soll-ist-bild, mockup, "#3009", "#2913"]
---

# Abschlussabnahme Einstellungen-neu: Elementliste DE/EN und Ganzseitenbilder aller Reiter (#3009)

## Approval

- [x] Approved

## Purpose

Schließt Epic #2913 ab: Die Elementliste wird auf Staging mit frisch geseedetem Prüfkonto in Deutsch und Englisch streng gemessen (`--strict --abnahme`), und alle Reiter der Hub-Seiten (Trip, Orte-Vergleich, Vergleich mit einem Ort) werden als Ganzseitenbild von oben gegen das Mockup Fassung 4 gelegt, am Computer (1280 px) und am Handy (390 px). Jede Abweichung bekommt einen Besitzer, und Henning erhält ein Soll/Ist-Bild (links Mockup, rechts Staging). Danach werden #3009 und #2913 geschlossen.

## Source

- **File:** `frontend/e2e/abnahme-3009-ganzseite.staging.spec.ts`, `frontend/playwright.3009-abnahme.staging.config.ts`
- **Identifier:** Playwright-Testdatei der Abnahme (Vorbild `frontend/e2e/wsw-abnahme-3037.staging.spec.ts`), Bildfunktion `ganzseite()` aus `frontend/e2e/ganzseitenaufnahme.ts`, `scripts/soll_ist_bild.py` (unverändert)

> **Schicht:** reine Test- und Werkzeugschicht (Staging-E2E, Messläufe, Bildprüfung). Kein Frontend-Produktcode, kein Go, kein Python-Core. Ein Produktfix entsteht nur, wenn Messung oder Bildprüfer eine Abweichung ohne Besitzer finden: dann klein (höchstens 3 Dateien) im selben Workflow, sonst eigenes Issue in Epic #2913 vor dem Schließen. Keine Änderung an Gate-Konfiguration, kein Schritt, der eine menschliche Sperre braucht.
>
> - **Trip/Ortsvergleich-Teilung:** unberührt; der Test prüft Kontext `route` (Trip) und `vergleich` (Orte, ein Ort) an derselben geteilten Seite.
> - **Mandantentrennung:** Das Prüfkonto meldet sich einmal per `/api/auth/login` an (echte `user_id`, nie `"default"`). Das Wegwerf-Abo entsteht nur im Prüfkonto; AC-5 prüft mit einem Zweitkonto, dass es dort nie sichtbar war.
> - **Kanäle:** Betroffen ist die Einstellung für alle vier Kanäle (E-Mail, Telegram, SMS, Premium-SMS); der Reiter Zustellung zeigt sie gleichrangig und wird als Bild geprüft.

## Estimated Scope

- **LoC:** ca. 250-300 (Playwright-Spec ~230, Config ~30), dazu Bilder und Berichte unter `docs/artifacts/abnahme-3009-strict/`
- **Files:** 2 neue Code-Dateien (plus Artefakte, Umhängen von #3177/#3178)
- **Effort:** medium

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `frontend/e2e/wsw-abnahme-3037.staging.spec.ts` | Vorbild | Prüfkonto-Login, Seed-IDs, Wegwerf-Abo, Zweitkonto, Aufräumen |
| `frontend/playwright.3037-wsw-abnahme.staging.config.ts` | Vorbild | Staging-Konfiguration (Basic-Auth, `workers: 1`, kein storageState) |
| `frontend/e2e/ganzseitenaufnahme.ts` | Hilfe | `ganzseite(page, datei)`, Bildbreite = Viewport |
| `frontend/e2e/pruefkontoZugang.ts`, `frontend/e2e/was-steht-wo.helpers.ts` | Hilfe | Login, Seed-IDs, `seedAbo(..., {orte:1})` |
| `docs/context/einstellungen_neu/seiten/mockup-hub-fassung4.html` | Mockup | Soll-Bild; Kontextknöpfe `[data-ctx=trip\|orte\|ort1]`, Reiterknöpfe `[data-tab=...]` |
| `scripts/soll_ist_bild.py` | Skript | Soll/Ist-Bild; Dateimuster `staging-<ctx>-<lang>-<breite>.png` mit ctx nur `[a-z0-9]+`, unverändert |
| `scripts/elementliste_abgleich.ts`, `frontend/e2e/elementliste_abgleich_logik.ts` | Skript | Messung `--strict --abnahme`, `--sprache en` |
| `scripts/staging_pruefkonto_mockupdaten.py`, `docs/runbooks/staging_pruefkonto_seed.md` | Skript/Doku | frischer Seed des Prüfkontos |
| `docs/context/einstellungen_neu/elementliste_besitzer.json` | Daten | Besitzer und Ausnahmen; keine Sammel-Einträge `{text}` |
| `feat_3037_was_steht_wo_abnahme.md`, `feat_3439_abgleich_freigaben.md`, `feat_2913_abgleich_ganzseite.md`, `feat_2969_elementliste_uebersicht.md` | Specs | Muster, Ausgangsmessung, Abschlussbedingung, Übersicht-Ausnahme |
| `mockup-bildpruefer` | Agent | Bildvergleich von oben nach unten, höchstens zwei Runden |
| Epic #3466, Issues #3177, #3178 | GitHub | Umhängen der zwei Prüfwerkzeug-Issues |
| Staging auf aktuellem `main` (bd634279), Zweitkonto `GZ_ZWEITKONTO_*` bzw. `GZ_AUTH_*` | Umgebung | Messläufe |

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `frontend/e2e/abnahme-3009-ganzseite.staging.spec.ts` | CREATE | Mockup- und Staging-Ganzseitenbilder aller Reiter, Ein-Ort-Prüfung, Zweitkonto-Gegenprobe, Aufräumen |
| `frontend/playwright.3009-abnahme.staging.config.ts` | CREATE | Staging-Konfiguration nach Vorbild 3037 |
| `docs/artifacts/abnahme-3009-strict/` | CREATE | Bilder, Soll/Ist-Bilder, Messberichte (Artefakte, kein Code) |

Nicht im Scope: Produktcode (außer kleinem Fix nach Regel oben), `scripts/soll_ist_bild.py`, Gate-Konfiguration, die Issues #3177/#3178 inhaltlich (sie werden nur umgehängt).

## Implementation Details

1. **Config:** wie 3037 (nginx-Basic-Auth, Staging-Adresse, `workers: 1`, kein Setup-Projekt, kein storageState).
2. **Login und IDs:** Prüfkonto wird einmal per `/api/auth/login` angemeldet (Cookies geteilt, wegen Ratenbremse 429). Trip und Orte über die Seed-IDs. Ist Konto oder ID nicht erreichbar, klarer Abbruch.
3. **Ein-Ort-Kontext:** Wegwerf-Abo mit Namenspräfix `ABN-3009-` über `seedAbo(..., {orte:1})`; Aufräumen im `finally` und in `afterAll` (alle Abos mit dem Präfix); vorher Quota prüfen, bei Erschöpfung klarer Abbruch.
4. **Reiter je Kontext:** trip = uebersicht, etappen, wetter, zustellung; orte und ort1 = uebersicht, orte, wetter, zustellung.
5. **Mockup-Bilder (24):** Mockup Fassung 4 je Kontext (`[data-ctx]`) × Reiter (`[data-tab]`) × 1280/390, Deutsch, Dateiname `mockup-<ctx><reiter>-de-<breite>.png`. Je Bild wird belegt, dass Kontext- und Reiterknopf aktiv sind.
6. **Staging-Bilder (48):** je Kontext × Reiter × DE/EN × 1280/390, Dateiname `staging-<ctx><reiter>-<lang>-<breite>.png` (z. B. `staging-tripuebersicht-de-1280.png`), Aufnahme über `ganzseite()`. Je Bild wird belegt, dass der richtige Reiter aktiv ist (`aria-current` bzw. aktiver Reiter) und der Titel im Hub-Kopf stimmt.
7. **Ordner:** `docs/artifacts/abnahme-3009-strict/bilder`, überschreibbar über `BILD_DIR`.
8. **Sprache:** Die Prüfkonto-Sprache wird für EN umgeschaltet und am Ende immer (auch nach Fehlern) auf DE gesetzt.
9. **Soll/Ist-Bilder:** `scripts/soll_ist_bild.py` erzeugt aus allen Staging-Bildern die Bilder nach `docs/artifacts/abnahme-3009-strict/soll-ist/`. Dateimuster passt ohne Änderung. EN-Staging wird gegen das DE-Mockup auf Layout geprüft (kein EN-Mockup vorhanden).
10. **Messläufe (keine Code-Dateien):** `npm run elementliste:abgleich -- --strict --abnahme` einmal DE, einmal mit `--sprache en`, mit frisch geseedetem Prüfkonto und Seed-IDs. Die Messung wiederholt sich nach #3510 (Mockup und Elementliste neu erzeugt).
11. **Bildprüfung:** `mockup-bildpruefer` liest je Kontext × Breite × Reiter Mockup- und Staging-Bild von oben nach unten, höchstens zwei Runden. Jede Abweichung ist „gleich“, per Freigabe mit Spec-Stelle gedeckt oder hat ein offenes Issue als Besitzer. Der Ziehgriff-Befund aus #3510 (Punktspalten bei Orte/ein Ort etwas enger) wird hier beurteilt.
12. **Test-Schichten:** Die Playwright-Datei ist Live-Schicht, läuft nur in `/e2e-verify` gegen Staging und steht nicht in der CI-Positivliste. Die Kern-Schicht bleibt unverändert: `tests/tdd/test_soll_ist_bild.py` (besteht bereits, prüft die Bildfunktion ohne Netz) läuft als Regressionsprüfung mit, da der Dateiname-Muster-Vertrag hier genutzt wird.
13. **Epic-Abschluss:** #3177 und #3178 (`priority:low`, `nach-go-live`, Prüfwerkzeug) werden in Epic #3466 „Werkzeuge und Lieferweg“ umgehängt (umhängen, nicht abspalten). Danach #3009 und #2913 schließen, Abschlusskommentar mit Messzahlen und Bildbefunden.

## Expected Behavior

- **Input:** Prüfkonto auf Staging, frisch geseedet (Trip, Orte mit drei Orten), dazu ein Wegwerf-Abo mit einem Ort; Mockup Fassung 4.
- **Output:** 24 Mockup-Bilder, 48 Staging-Bilder, Soll/Ist-Bilder, Messberichte DE und EN, Bildprüfer-Befunde mit Besitzern.
- **Side effects:** Wegwerf-Abo und Sprachumschaltung im Prüfkonto während des Laufs (danach entfernt bzw. zurück auf DE); Issues #3177/#3178 wechseln das Epic; #3009 und #2913 werden geschlossen.

## Test Plan

### Automated Tests (TDD RED)

- [ ] Staging-Lauf (`frontend/e2e/abnahme-3009-ganzseite.staging.spec.ts`, nur `/e2e-verify`): GIVEN die Datei fehlt WHEN der Lauf startet THEN rot (Datei fehlt); danach grün mit 24 Mockup- und 48 Staging-Bildern (AC-2, AC-3), Ein-Ort-Texte (AC-4), Zweitkonto, Aufräumen, Sprache DE (AC-5)
- [ ] Kern-Schicht: `uv run pytest tests/tdd/test_soll_ist_bild.py` bleibt grün (Bildfunktion, Dateinamen-Muster, kein Netz)

### Messläufe und Prüfungen (Abnahme, kein Code)

- [ ] `elementliste:abgleich --strict --abnahme` DE und EN (AC-1)
- [ ] `mockup-bildpruefer` je Kontext × Breite × Reiter (AC-6)
- [ ] Soll/Ist-Bilder erzeugt und an den PO gesendet (AC-7)
- [ ] Umhängen und Schließen (AC-8)

## Acceptance Criteria

- **AC-1:** Given das Prüfkonto ist auf Staging frisch geseedet und Staging steht auf aktuellem `main` / When `npm run elementliste:abgleich -- --strict --abnahme` auf Deutsch und mit `--sprache en` läuft / Then melden beide Läufe abweichend plus nicht prüfbar gleich 0, ohne Besitzer gleich 0 und Exit 0, und in `docs/context/einstellungen_neu/elementliste_besitzer.json` steht kein Sammel-Eintrag `{text}`.
  - Test: Abgleichlauf DE und EN gegen Staging mit Prüfkonto-Login und Seed-IDs; Messzahlen im Bericht und im Abschlusskommentar; Suche in der Besitzer-Datei nach Sammel-Einträgen ohne Treffer.

- **AC-2:** Given das Mockup Fassung 4 / When es für die Kontexte trip, orte und ort1 mit je vier Reitern bei 1280 px und 390 px in Deutsch aufgenommen wird / Then liegen 24 Mockup-Bilder vor, jedes in der Breite seines Fensters, und auf jedem sind der gewählte Kontext und der gewählte Reiter aktiv.
  - Test: Playwright-Aufnahme über die Knöpfe `[data-ctx]` und `[data-tab]`, Zählung der 24 Dateien, Bildbreite gleich Fensterbreite, Prüfung der aktiven Knöpfe vor jeder Aufnahme.

- **AC-3:** Given das Prüfkonto ist auf Staging angemeldet und Trip, Orte-Vergleich und Ein-Ort-Abo sind geöffnet / When jeder Reiter (Trip: Übersicht, Etappen, Wetter, Zustellung; Orte und ein Ort: Übersicht, Orte, Wetter, Zustellung) bei 1280 px und 390 px, je Deutsch und Englisch, als Ganzseitenbild aufgenommen wird / Then liegen 48 Staging-Bilder vor, jedes in der Breite seines Fensters, und auf jedem ist der richtige Reiter aktiv und der Titel im Hub-Kopf stimmt.
  - Test: Staging-Playwright als Prüfkonto, Zählung der 48 Dateien, Bildbreite gleich Fensterbreite, Prüfung des aktiven Reiters (`aria-current`) und des Hub-Kopf-Titels je Bild.

- **AC-4:** Given ein Wegwerf-Abo mit genau einem Ort existiert im Prüfkonto / When die Seiten dieses Orte-Vergleichs in Deutsch und Englisch geöffnet werden / Then heißt der Bereich in der Oberzeile „Orte“ bzw. „Locations“, und kein sichtbarer Text enthält Mehrzahlformulierungen wie „alle Orte“ oder „1 Orte“ (englisches Pendant im Plural eingeschlossen).
  - Test: Nutzer öffnet den Ein-Ort-Vergleich in DE und EN, Seitentext enthält die Bereichsüberschrift und keine der verbotenen Formulierungen (Liste wie in #3037).

- **AC-5:** Given ein Zweitkonto neben dem Prüfkonto und ein Wegwerf-Abo mit dem Präfix „ABN-3009-“ im Prüfkonto / When der Test endet, auch nach einem Fehler, und das Zweitkonto seine Abos abruft / Then hat das Zweitkonto das Wegwerf-Abo nie gesehen, im Prüfkonto ist kein Abo mit dem Präfix mehr vorhanden, und die Prüfkonto-Sprache ist wieder Deutsch.
  - Test: Abruf der Abos mit beiden Konten vor, während und nach dem Lauf (inklusive absichtlich abgebrochenem Lauf); Anmeldung stets mit echter `user_id`, nie `"default"`; Sprache gleich DE.

- **AC-6:** Given je Kontext × Breite × Reiter ein Mockup-Bild und ein Staging-Bild / When der `mockup-bildpruefer` beide von oben nach unten liest (höchstens zwei Runden) / Then ist jede Abweichung entweder „gleich“, durch eine Freigabe mit Spec-Stelle gedeckt oder hat ein offenes Issue als Besitzer, und keine Abweichung bleibt ohne Besitzer.
  - Test: Bildprüfer-Bericht je Kontext × Breite, Zuordnungstabelle Befund → Gleich/Freigabe/Issue im Abschlusskommentar von #3009.

- **AC-7:** Given alle Staging-Bilder und ihre Mockup-Gegenbilder / When `scripts/soll_ist_bild.py` läuft / Then liegt zu jedem Staging-Bild ein Soll/Ist-Bild (links Mockup, rechts Staging) in `docs/artifacts/abnahme-3009-strict/soll-ist/`, und die Auswahl (Trip, Orte, ein Ort, je Computer und Handy, Deutsch) geht per SendUserFile an den PO.
  - Test: Zählung der Soll/Ist-Dateien gleich Zahl der Staging-Bilder; Bildfunktion bleibt per `tests/tdd/test_soll_ist_bild.py` ohne Netz grün; Versand der Auswahl im Lauf nachgewiesen.

- **AC-8:** Given AC-1 bis AC-7 sind erfüllt / When der Epic-Abschluss ausgeführt wird / Then hängen #3177 und #3178 unter Epic #3466 „Werkzeuge und Lieferweg“, danach sind #3009 und #2913 geschlossen, und der Abschlusskommentar nennt Messzahlen und Bildbefunde.
  - Test: Abfrage der Sub-Issues von #3466 und des Status von #3009 und #2913 per GitHub; Abschlusskommentar enthält die Messzahlen aus AC-1 und die Zuordnung aus AC-6.

## Definition of Done

- [ ] Messung `--strict --abnahme` DE und EN mit frisch geseedetem Prüfkonto grün, Zahlen im Issue #3009 (AC-1)
- [ ] Abnahme-Playwright-Datei und Config vorhanden; Lauf gegen Staging erzeugt 24 Mockup- und 48 Staging-Bilder mit Reiter-/Titel-Nachweis (AC-2 bis AC-5)
- [ ] `mockup-bildpruefer` über alle Kontexte, Reiter und Breiten: jede Abweichung gleich, freigegeben oder mit offenem Issue als Besitzer (AC-6)
- [ ] Soll/Ist-Bilder erzeugt und Auswahl an den PO geschickt (AC-7)
- [ ] #3177/#3178 in Epic #3466 umgehängt; #3009 und #2913 mit Abschlusskommentar geschlossen (AC-8)
- [ ] Adversary-Verdict VERIFIED; alle 6 CI-Checks grün; ausgeliefert, Selftest grün

## Known Limitations

- Die Übersicht ist bewusst nicht in der Elementliste (#2969); dort zählt allein das Bild.
- Ein EN-Mockup gibt es nicht; EN-Staging wird gegen das DE-Mockup nur auf Layout geprüft.
- Chromium trennt großgeschriebene EN-Wörter nicht (#3510).
- Zeitabhängige Texte (Übersicht-Versandprotokoll) sind durch die Ausnahmen aus #3439 gedeckt.
- Die Playwright-Datei ist Live-Schicht und läuft nur in `/e2e-verify`, nicht in der CI-Positivliste.
- Quota des Prüfkontos oder die Ratenbremse (429) können Läufe verhindern; der Test bricht dann klar ab.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine (prüft ADR-0112 und die bestehenden Hub-Entscheidungen)
- **Rationale:** Reine Abnahme mit Prüfwerkzeug ohne neue Entscheidung; das Wegwerf-Abo ersetzt einen dauerhaften Ein-Ort-Seed, weil der Abgleich nur Trip- und Orte-IDs kennt.

## Changelog

- 2026-11-28: Initial spec created
