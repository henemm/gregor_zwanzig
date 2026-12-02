# Adversary Dialog - feat-3639-orte-namen
Spec: docs/specs/modules/feat_3639_orte_namen_oberflaeche.md
Datum: 2026-12-02

## Checkliste
- [x] **AC-1:** Given die deutsche bzw. englische Oberfläche, When der Nutzer das Hauptmenü oder die Handy-Leiste sieht, Then heißt der Menüpunkt „Orte“ bzw. „Locations“.
- [x] **AC-2:** Given die Liste der Orte-Abos, When sie geöffnet wird, Then lautet die Überschrift „Orte“ bzw. „Locations“, ebenso der Elternteil der Brotkrumen im Hub und im Anlegen.
- [x] **AC-3:** Given der Anlege-Assistent der Orte, When er geöffnet wird, Then stehen dort „Neues Orte-Abo“, der erste Reiter „Name“ mit Sperrhinweis „erst Namen vergeben“, der Spaltenkopf „Ausgewählt · n“ und der Knopf „＋ Hinzufügen“ (EN „New locations subscription“, „Name“, „enter a name first“, „Selected · n“, „＋ Add“); im sichtbaren Text des Anlege-Assistenten steht nirgends „Vergleich“ oder „comparison“ (Hilfe- und Erklärtexte außerhalb des Assistenten sind nicht Teil dieser Scheibe).
- [x] **AC-4:** Given die Startseite mit Willkommen-Karte, When der Anlege-Knopf der Orte erscheint, Then lautet er „+ Neues Orte-Abo“ bzw. „+ New locations subscription“.
- [x] **AC-5:** Given die Orte-Liste bzw. das Archiv in DE oder EN, When sie leer, gefiltert oder mit Löschen-Rückfrage erscheint, Then nennen Kopfzeile, Einleitung, Leertext, Zähler, Typ-Spalte, Archiv-Reiter und Löschen-Rückfrage den Bereich „Orte“ bzw. das „Orte-Abo“ (EN „Locations“/„locations subscription“), nirgends „Vergleich“ oder „comparison“.

## Dialog

### Runde 1
**Adversary:** Tests auf dem Stand nach Zusammenfuehrung mit #3587: 14 geaenderte Frontend-Testdateien 867 bestanden / 0 fehlgeschlagen; Golden-Freigabe-Test in Python 6 bestanden (test-output.txt). Pruefung der Zusammenfuehrung: reiter=Name, sperre_orte=erst Namen vergeben / enter a name first (#3639), sperre_wetter=erst einen Ort auswaehlen / select a location first (#3587); Einzahl-Schluessel (wertebereiche_lang.one, _ein_ort) unveraendert; kein "mind. 2" im Frontend; keine Zuruecknahme einer Umbenennung.

### Runde 2
**Adversary:** Mutations-Gegenprobe, 18 Verfaelschungen per Stringersetzung mit externer Sicherung, jeweils byte-identisch zurueckgesetzt, alle gefangen (Menue und Handy-Leiste DE/EN, sperre_wetter DE/EN, reiter DE/EN, Ausgewaehlt DE/EN, sperre_orte DE/EN, Hinzufuegen DE, Onboarding-Knopf DE, Archiv-Reiter EN, Typ-Spalte DE, Loeschen-Dialog DE, neuer_vergleich DE). Nicht gefangen: keine.

Confirmation:
  AC: AC-1
  Code reference: frontend/src/lib/i18n/messages/de/nav.json:5
  Evidence: nav.hauptmenue.vergleich und nav.unten.vergleich (nav.json:14) sind Orte bzw. Locations (DE/EN); SSR-Test Navigation ueber das echte Layout. Gefangene Mutationen: Menue DE/EN auf Orts-Vergleiche / Location comparisons, Handy-Leiste DE/EN auf Vergleich / Comparison (je 5-6 Tests rot).
  Status: CONFIRMED
Confirmation:
  AC: AC-2
  Code reference: frontend/src/lib/i18n/messages/de/listen.json:9
  Evidence: listen.vergleiche.titel = Orte / Locations; Brotkrumen-Elternteil in Hub und Anlegen ueber nav.hauptmenue.vergleich; Test orte_bereichsname_oberflaeche_3639. Gefangene Mutationen: Menue, Typ-Spalte.
  Status: CONFIRMED
Confirmation:
  AC: AC-3
  Code reference: frontend/src/lib/i18n/messages/de/vergleich.json:2
  Evidence: reiter=Name (Z.2), sperre_orte=erst Namen vergeben (Z.3), neuer_vergleich=Neues Orte-Abo (Z.97), im_vergleich=Ausgewaehlt (Z.64), zum_vergleich=Hinzufuegen (Z.63), EN analog; sperre_wetter=erst einen Ort auswaehlen (Z.4) aus #3587 erhalten. Gefangene Mutationen: reiter DE/EN, Ausgewaehlt DE/EN, sperre_orte DE/EN, Hinzufuegen DE, neuer_vergleich DE, sperre_wetter DE (mind. 2) und EN (at least 2).
  Status: CONFIRMED
Confirmation:
  AC: AC-4
  Code reference: frontend/src/lib/i18n/messages/de/home.json:108
  Evidence: onboarding.willkommen.neuer_vergleich = + Neues Orte-Abo / + New locations subscription. Mutation auf + Neuer Vergleich liess 12 Tests rot werden.
  Status: CONFIRMED
Confirmation:
  AC: AC-5
  Code reference: frontend/src/lib/i18n/messages/de/listen.json:24
  Evidence: listen.archiv.intro und .vergleiche, listen.typ.vergleich, listen.leer.*, listen.zaehler.*, listen.dialog.vergleich_loeschen tragen Orte / Orte-Abo (DE) bzw. Locations / locations subscription (EN); Test Listen- und Archivtexte. Gefangene Mutationen: Archiv-Reiter EN, Typ-Spalte DE, Loeschen-Dialog DE.
  Status: CONFIRMED

Finding:
  ID: F001
  Severity: MEDIUM
  Category: spec_violation
  Code reference: frontend/src/lib/i18n/messages/de/home.json:49
  Description: Startseite zeigt weiter "Orts-Vergleich" (home.json:49) und "Neuer Orts-Vergleich" (home.json:51), EN analog; verwendet in frontend/src/routes/+page.svelte:597 und :623. Das Glossar behauptete, der Startseiten-Knopf sei umgestellt. Weitere Reste: vergleich.hub.nicht_gefunden (vergleich.json:38), home.cockpit.nebenher.* (home.json:5/6).
  Spec requirement: AC-4 — Startseite, Anlege-Knopf der Orte (Willkommen-Karte)
  Conflict: Die Schluessel stehen nicht in der Schluesselliste der Spec, daher kein AC-Bruch; nur die Glossar-Aussage war falsch (inzwischen korrigiert, Folge-Issue #3734 angelegt).
  Remediation: Schluessel in #3734 auf Orte / Neues Orte-Abo umstellen und testseitig verankern.

Finding:
  ID: F002
  Severity: LOW
  Category: anti_pattern
  Code reference: frontend/src/lib/brand/BrandSidebar.svelte:19
  Description: Literal 'Orts-Vergleich'. Nur ueber BrandShell eingebunden, BrandShell ist in keiner Route verwendet (toter Code, nicht nutzersichtbar).
  Spec requirement: AC-1 — Menuepunkt heisst Orte
  Conflict: Kein Nutzerpfad betroffen.
  Remediation: Literal bei Gelegenheit umstellen oder Komponente entfernen.

═══════════════════════════════════════
VERDICT: VERIFIED
═══════════════════════════════════════
The implementation withstood adversary testing.
Tests: 867 passed, 0 failed (plus 6 Python golden tests passed)
Edge cases: All checked, none broken
Regressions: None found
Checklist: 5/5 points proven

## Geprüfte Dateien

- sha256:4ee2aec926b25fd4ba8fb67eea46142853db780dce4d13c736f8bc9c5eb0e20d  frontend/src/lib/brand/BrandSidebar.svelte
- sha256:3f6a3087f7905c328d81ac3425657e89aa43838b8f47d67a7a53c0044bdefbcf  frontend/src/lib/i18n/messages/de/home.json
- sha256:0230c6c3032ea823bc258c8c66c8c6ec2acf8061fb98671b4a9d55ddaaaa84cb  frontend/src/lib/i18n/messages/de/listen.json
- sha256:5184a9076ef5b77a6f02695ea16fc0d46b69ca6057bf9055c9648136b59c38ac  frontend/src/lib/i18n/messages/de/nav.json
- sha256:89847f5c4cd2baf6207e692cd2263330a0d078b1f127ee54e7a6b1151cd1388d  frontend/src/lib/i18n/messages/de/vergleich.json

## Prüfbasis

- base: 455eaf749fa2d2b5643eebe4420898098b3a4b11
- blob:4eedbba361af92360c70bfc0ca80ff34a8d5df4b  frontend/src/lib/brand/BrandSidebar.svelte
- blob:8a5f5d2a2b949c8a2e5a2dbf8d5a33b5cc042fdb  frontend/src/lib/i18n/messages/de/home.json
- blob:39d1e5e8749135c34c1e7ce8cd7115639a16a257  frontend/src/lib/i18n/messages/de/listen.json
- blob:0b2f0b3852d60324307cf36c9ebb8418a713f19f  frontend/src/lib/i18n/messages/de/nav.json
- blob:ca9e1f994d77927298016fe0c4559d39618f210c  frontend/src/lib/i18n/messages/de/vergleich.json
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  frontend/src/lib/brand/BrandSidebar.svelte
- fp:99cf8d8e7da78975d7ade5852b65aa081cb469527f0237ddf3d3e639f780028d  frontend/src/lib/i18n/messages/de/home.json
- fp:902daad2b051df613cba78bdcf7b9fb0c733826347a9191677ce088028eeb20f  frontend/src/lib/i18n/messages/de/listen.json
- fp:a515b89cdfec5a130cfb8e19ea50a39bf800a1246677d5b4bc8bda8c79a61d11  frontend/src/lib/i18n/messages/de/nav.json
- fp:66a86190df1061ae2ac569ffeae846b515cd34cb820a11748521307d44c2418e  frontend/src/lib/i18n/messages/de/vergleich.json
