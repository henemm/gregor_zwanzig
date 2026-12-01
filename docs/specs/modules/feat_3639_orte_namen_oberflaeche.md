---
entity_id: feat_3639_orte_namen_oberflaeche
type: feature
created: 2026-12-01
updated: 2026-12-01
status: draft
version: "1.0"
workflow: s6c-orte-anlegen-namen
tags: [frontend, i18n, orte, bereichsname, epic-2791, s6]
---

# Bereichsname „Orte“ in Anlegen, Menü und Liste (S6c, #3639)

## Approval

- [ ] Approved

Freigabe-Grundlage: PO-Entscheidung ADR-0124 Nr. 10 (PO 2026-11-17): „Der Bereich heißt einheitlich ‚Orte‘ (EN ‚Locations‘) … ‚Vergleich‘, ‚Orts-Vergleich‘ und ‚Orts-Briefing‘ entfallen als Name in Oberfläche …“; #2798 Umfang 1 und AC-4 („Given die englische Oberfläche, Then heißt der Menüpunkt ‚Locations‘“); Glossar `docs/reference/i18n_glossar.md` („Orte“, „Orte-Abo“).

## Purpose

Mail, Telegram und SMS nennen den Bereich seit #3122 „Orte“. Anlege-Assistent, Menü, Liste und Startseite zeigen noch „Orts-Vergleich(e)“, „Neuer Vergleich“, „Im Vergleich“. Diese Scheibe stellt die sichtbaren Namen dort auf „Orte“ um, DE und EN.

## Source

- **File:** Kataloge `frontend/src/lib/i18n/messages/{de,en}/{vergleich,listen,nav,home}.json`; Glossar `docs/reference/i18n_glossar.md`
- **Identifier:** `vergleich.anlegen.reiter`, `vergleich.anlegen.sperre_orte`, `vergleich.neu.neuer_vergleich`, `vergleich.neu.name`, `vergleich.orte.zum_vergleich`, `vergleich.orte.im_vergleich`, `listen.vergleiche.titel`, `nav.hauptmenue.vergleich`, `nav.unten.vergleich`, `onboarding.willkommen.neuer_vergleich`

> **Schicht-Hinweis:** Nur Katalogwerte (Frontend) und Glossar. Schlüsselnamen, Komponenten, Route `/compare` bleiben (ADR-0107 Nr. 6).

> **Querschnitts-Prüfpunkte:**
> - **Trip/Orte-Teilung (ADR-0097):** keine Komponente neu oder geändert.
> - **Mandantentrennung:** keine Datenbewegung.
> - **Kanäle (ADR-0095):** Kanäle bereits seit #3122 auf „Orte“; unberührt.
> - **DE/EN (ADR-0104):** jeder Wert in beiden Katalogen.

## Estimated Scope

- **LoC:** ca. 20 Katalogzeilen, 2 Glossarzeilen; Tests/Goldens/E2E-Texte ca. 15 Dateien nachziehen
- **Effort:** small

## Scope

**In:** die zehn Schlüssel oben plus die Listen- und Archivtexte (`listen.vergleiche.eyebrow`, `.intro`, `listen.archiv.intro`, `.vergleiche`, `listen.typ.vergleich`, `listen.leer.vergleich`, `.vergleich_suche`, `listen.zaehler.vergleiche`, `listen.dialog.vergleich_loeschen`; Haupt-Sitzung 2026-12-01, ADR-0124 Nr. 10). **Out:** Hilfe- und Erklärtexte mit „Ortsvergleich“ (z. B. `hilfe.*`), Fachwörter wie „Vortag-Vergleich“; sie werden im Issue als Rest gelistet.

## Dependencies

| Abhängigkeit | Art | Zweck |
|---|---|---|
| Katalog-Mechanik `$t`/`$tn` | bestehend | Anzeige |
| Golden-Freigabe #1996 | Regel | geänderte Goldens fachlich freigeben |

## Implementation Details

Neue Werte (DE / EN):

| Schlüssel | DE | EN |
|---|---|---|
| `vergleich.anlegen.reiter` | Name | Name |
| `vergleich.anlegen.sperre_orte` | erst Namen vergeben | enter a name first |
| `vergleich.neu.neuer_vergleich` | Neues Orte-Abo | New locations subscription |
| `vergleich.neu.name` | Name des Orte-Abos | Name of the locations subscription |
| `vergleich.orte.zum_vergleich` | ＋ Hinzufügen | ＋ Add |
| `vergleich.orte.im_vergleich` | Ausgewählt · {anzahl} | Selected · {anzahl} |
| `listen.vergleiche.titel` | Orte | Locations |
| `nav.hauptmenue.vergleich` | Orte | Locations |
| `nav.unten.vergleich` | Orte | Locations |
| `onboarding.willkommen.neuer_vergleich` | + Neues Orte-Abo | + New locations subscription |
| `listen.vergleiche.eyebrow` | Workspace · Orte | Workspace · Locations |
| `listen.vergleiche.intro` | … Einmal eingerichtet, läuft jedes Orte-Abo, bis du es stoppst. (Rest unverändert) | … Once set up, each locations subscription runs until you stop it. (rest unchanged) |
| `listen.archiv.intro` | Abgelegte Trips und Orte-Abos. … (Rest unverändert) | Stored trips and locations subscriptions. … (rest unchanged) |
| `listen.archiv.vergleiche` | Orte | Locations |
| `listen.typ.vergleich` | Orte | Locations |
| `listen.leer.vergleich` | Noch keine Orte-Abos angelegt. | No locations subscriptions yet. |
| `listen.leer.vergleich_suche` | Keine Orte-Abos für »{suche}« gefunden. | No locations subscriptions found for »{suche}«. |
| `listen.zaehler.vergleiche` | {gefiltert} von {gesamt} Orte-Abos | {gefiltert} of {gesamt} locations subscriptions |
| `listen.dialog.vergleich_loeschen` | Orte-Abo löschen? | Delete locations subscription? |

Glossar: Zeile „Ortsvergleich“ und Absatz „Nur die Oberfläche … trägt den alten Namen noch“ auf den neuen Stand (Anlegen, Menü, Liste umgestellt; Rest Hilfetexte). Bestands-Tests, Katalog-Anker, Goldens und E2E-Texte sinngemäß nachziehen; Glossar-Konformitätstest so anpassen, dass er die neue Regel prüft (kein „Vergleich“ als Bereichsname in diesen Schlüsseln).

## Expected Behavior

- **Input:** Nutzer öffnet Menü, Orte-Liste, Startseite oder Anlege-Assistent in DE oder EN.
- **Output:** Überall „Orte“ / „Locations“ als Bereichsname; Anlegen zeigt „Neues Orte-Abo“, Reiter „Name“, Spaltenkopf „Ausgewählt · n“, Knopf „＋ Hinzufügen“.
- **Side effects:** keine.

## Test Plan

### Automated Tests (TDD RED)

Neue Datei `frontend/src/lib/i18n/__tests__/orte_bereichsname_oberflaeche_3639.test.ts` (Katalog + SSR der echten Komponenten, kein Mock):
- `ac1_katalog_de_en` – die zehn Schlüssel haben die Werte aus der Tabelle, kein Wert enthält „Vergleich“/„comparison“.
- `ac2_anlegen_gerendert` – `CompareNewEditor` (DE/EN) enthält „Neues Orte-Abo“, Reiter „Name“, „Ausgewählt ·“, „Hinzufügen“, Brotkrumen „Orte“; kein „Vergleich“/„comparison“ im sichtbaren Text.
- `ac2_liste_und_hub_gerendert` – Orte-Liste (`routes/compare/+page.svelte`, SSR mit leerer Liste) zeigt die Überschrift „Orte“/„Locations“; `HubKopf` mit `context="vergleich"` zeigt als Elternteil der Brotkrumen „Orte“/„Locations“.
- `ac1_menue_gerendert` – Hauptmenü- und Handy-Leisten-Komponente (SSR) zeigen den Menüpunkt „Orte“/„Locations“.
- `ac5_liste_texte` – Orte-Liste (leer, mit Suche ohne Treffer) und Archiv (SSR) zeigen die neuen Texte; die neun Schlüssel tragen in DE/EN kein „Vergleich“/„comparison“.
- `ac4_startseite` – Willkommen-Karte der Startseite zeigt „+ Neues Orte-Abo“/„+ New locations subscription“.

## Acceptance Criteria

- **AC-1:** Given die deutsche bzw. englische Oberfläche, When der Nutzer das Hauptmenü oder die Handy-Leiste sieht, Then heißt der Menüpunkt „Orte“ bzw. „Locations“.
- **AC-2:** Given die Liste der Orte-Abos, When sie geöffnet wird, Then lautet die Überschrift „Orte“ bzw. „Locations“, ebenso der Elternteil der Brotkrumen im Hub und im Anlegen.
- **AC-3:** Given der Anlege-Assistent der Orte, When er geöffnet wird, Then stehen dort „Neues Orte-Abo“, der erste Reiter „Name“ mit Sperrhinweis „erst Namen vergeben“, der Spaltenkopf „Ausgewählt · n“ und der Knopf „＋ Hinzufügen“ (EN „New locations subscription“, „Name“, „enter a name first“, „Selected · n“, „＋ Add“); im sichtbaren Text des Anlege-Assistenten steht nirgends „Vergleich“ oder „comparison“ (Hilfe- und Erklärtexte außerhalb des Assistenten sind nicht Teil dieser Scheibe).
- **AC-5:** Given die Orte-Liste bzw. das Archiv in DE oder EN, When sie leer, gefiltert oder mit Löschen-Rückfrage erscheint, Then nennen Kopfzeile, Einleitung, Leertext, Zähler, Typ-Spalte, Archiv-Reiter und Löschen-Rückfrage den Bereich „Orte“ bzw. das „Orte-Abo“ (EN „Locations“/„locations subscription“), nirgends „Vergleich“ oder „comparison“.

- **AC-4:** Given die Startseite mit Willkommen-Karte, When der Anlege-Knopf der Orte erscheint, Then lautet er „+ Neues Orte-Abo“ bzw. „+ New locations subscription“.

## Definition of Done

- [ ] AC-1 bis AC-5 durch den neuen Test belegt, vorher rot
- [ ] Glossar `docs/reference/i18n_glossar.md` nachgezogen (Zeile „Ortsvergleich“, Absatz Bereichsname): Anlegen, Menü, Liste umgestellt, Rest Hilfetexte im Issue gelistet
- [ ] Bestands-Tests, Goldens (Freigabe fachlich durch PO) und E2E-Texte nachgezogen, Frontend-Suite grün
- [ ] Adversary VERIFIED mit Mutations-Gegenprobe
- [ ] PR mit 6 CI-Checks grün, Label `wartet-staging-abnahme`

## Changelog

- 2026-12-01: Umfang um Listen-/Archivtexte erweitert (AC-5), Auftrag Haupt-Sitzung.
- 2026-12-01: Erstfassung (Cloud-Sitzung, Epic #2791 S6).
