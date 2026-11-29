# Adversary Dialog — abnahme-3009-abschluss
Spec: docs/specs/modules/feat_3009_abnahme_ganzseite.md
Datum: 2026-11-29 10:35

## Checkliste
- [x] **Input:** Prüfkonto auf Staging, frisch geseedet (Trip, Orte mit drei Orten), dazu ein Wegwerf-Abo mit einem Ort; Mockup Fassung 4.
- [x] **Output:** 24 Mockup-Bilder, 48 Staging-Bilder, Soll/Ist-Bilder, Messberichte DE und EN, Bildprüfer-Befunde mit Besitzern.
- [x] **Side effects:** Wegwerf-Abo und Sprachumschaltung im Prüfkonto während des Laufs (danach entfernt bzw. zurück auf DE); Issues #3177/#3178 wechseln das Epic; #3009 und #2913 werden geschlossen. [Belegt: Wegwerf-Abo entfernt, Sprache zurück auf DE (AC-5, 6/6 grün), #3177/#3178 unter #3466. Steht aus: Schließen von #3009/#2913 – Live-Abschluss nach Auslieferung, PO-Entscheid 29.11.]
- [x] **AC-1:** Given das Prüfkonto ist auf Staging frisch geseedet und Staging steht auf aktuellem `main` / When `npm run elementliste:abgleich -- --strict --abnahme` auf Deutsch und mit `--sprache en` läuft / Then melden beide Läufe abweichend plus nicht prüfbar gleich 0, ohne Besitzer gleich 0 und Exit 0, und in `docs/context/einstellungen_neu/elementliste_besitzer.json` steht kein Sammel-Eintrag `{text}`.
- [x] **AC-2:** Given das Mockup Fassung 4 / When es für die Kontexte trip, orte und ort1 mit je vier Reitern bei 1280 px und 390 px in Deutsch aufgenommen wird / Then liegen 24 Mockup-Bilder vor, jedes in der Breite seines Fensters, und auf jedem sind der gewählte Kontext und der gewählte Reiter aktiv.
- [x] **AC-3:** Given das Prüfkonto ist auf Staging angemeldet und Trip, Orte-Vergleich und Ein-Ort-Abo sind geöffnet / When jeder Reiter (Trip: Übersicht, Etappen, Wetter, Zustellung; Orte und ein Ort: Übersicht, Orte, Wetter, Zustellung) bei 1280 px und 390 px, je Deutsch und Englisch, als Ganzseitenbild aufgenommen wird / Then liegen 48 Staging-Bilder vor, jedes in der Breite seines Fensters, und auf jedem ist der richtige Reiter aktiv und der Titel im Hub-Kopf stimmt.
- [x] **AC-4:** Given ein Wegwerf-Abo mit genau einem Ort existiert im Prüfkonto / When die Seiten dieses Orte-Vergleichs in Deutsch und Englisch geöffnet werden / Then heißt der Bereich in der Oberzeile „Orte“ bzw. „Locations“, und kein sichtbarer Text enthält Mehrzahlformulierungen wie „alle Orte“ oder „1 Orte“ (englisches Pendant im Plural eingeschlossen).
- [x] **AC-5:** Given ein Zweitkonto neben dem Prüfkonto und ein Wegwerf-Abo mit dem Präfix „ABN-3009-“ im Prüfkonto / When der Test endet, auch nach einem Fehler, und das Zweitkonto seine Abos abruft / Then hat das Zweitkonto das Wegwerf-Abo nie gesehen, im Prüfkonto ist kein Abo mit dem Präfix mehr vorhanden, und die Prüfkonto-Sprache ist wieder Deutsch.
- [x] **AC-6:** Given je Kontext × Breite × Reiter ein Mockup-Bild und ein Staging-Bild / When der `mockup-bildpruefer` beide von oben nach unten liest (höchstens zwei Runden) / Then ist jede Abweichung entweder „gleich“, durch eine Freigabe mit Spec-Stelle gedeckt oder hat ein offenes Issue als Besitzer, und keine Abweichung bleibt ohne Besitzer. [Belegt: Runde-1-Zuordnung lückenlos, Spec-Stellen geprüft und korrigiert. Steht aus: Bildprüfer-Runde 2 – Live-Abschluss nach Auslieferung, PO-Entscheid 29.11.]
- [x] **AC-7:** Given alle Staging-Bilder und ihre Mockup-Gegenbilder / When `scripts/soll_ist_bild.py` läuft / Then liegt zu jedem Staging-Bild ein Soll/Ist-Bild (links Mockup, rechts Staging) in `docs/artifacts/abnahme-3009-strict/soll-ist/`, und die Auswahl (Trip, Orte, ein Ort, je Computer und Handy, Deutsch) geht per SendUserFile an den PO.
- [x] **AC-8:** Given AC-1 bis AC-7 sind erfüllt / When der Epic-Abschluss ausgeführt wird / Then hängen #3177 und #3178 unter Epic #3466 „Werkzeuge und Lieferweg“, danach sind #3009 und #2913 geschlossen, und der Abschlusskommentar nennt Messzahlen und Bildbefunde. [Belegt: Vorbedingung #3177/#3178 unter #3466. Steht aus: Schließen von #3009/#2913 und Abschlusskommentar – Live-Abschluss nach Auslieferung, PO-Entscheid 29.11.]

## Dialog

### Runde 1
**Adversary:**
Code reference: frontend/src/lib/components/molecules/EinstellTabelle.svelte:206 (`.et-name` hyphens:auto + break-word), :183 (`.et-kopfzelle`), :278 (`.et-marke`), :342 (@media haken-grund break-word); `.et-fest .et-name` entfernt (vorher :216ff).
Code reference: frontend/src/lib/components/organisms/wetter-tab/VorlageKarte.svelte:160 (data-tap="true"), :306-311 (28px-Regel).
Code reference: frontend/src/lib/__tests__/optik_paket_3527.test.ts:532 (AC-10 Worttrennung), :752 (#3009 Abnahme-Fix Runde 1).
Code reference: docs/specs/modules/feat_3527_optik_paket.md:126 (AC-10 Test-Zeile, siehe F002).
Code reference: docs/specs/modules/feat_3009_abnahme_ganzseite.md:27 (Schicht, <=3 Dateien), :125 (AC-7 Ordner).
Hinweis (Basis): (dieses Protokoll; `required-files` lieferte nur die Basiszeile, da noch keine Commits gegen den Merge-Base liegen. Es wurden die vier geaenderten Dateien laut `git diff --name-only` zitiert).

Testlauf (benannte Dateien): optik_paket_3527 + was_steht_wo_karte + einstell_tabelle: 74 pass / 0 fail (adv-test-basis.txt). Mutationslauf-Suite zusaetzlich bausteine_waechter.test.ts und bausteine_waechter_wirkort.test.ts. `uv run pytest tests/tdd/test_soll_ist_bild.py`: gruen, 10 Punkte (adv-soll-ist-pytest.txt).

Mutations-Gegenprobe (Sicherung in mutation-backup/, String-Ersetzung, danach diff = identisch, git diff --stat unveraendert 4 Dateien):
- M1 `.et-name` hyphens:manual -> ROT (2 Tests AC-10 Desktop/Handy)
- M2 @media `.et-marke/haken-grund` overflow-wrap:anywhere -> ROT (Handy-Test + anywhere-Test)
- M2b `.et-marke` Basis anywhere -> ROT; M2c `.et-kopfzelle` anywhere -> ROT (3 Tests)
- M3 data-tap am Vorlage-Knopf entfernt -> ROT (3 Tests)
- M4 `.et-fest .et-name {500}` wieder eingefuegt -> ROT (B Desktop+Handy)
- M5 Kompakt-Hoehe = --g-tap-min -> ROT (A Desktop+Handy)
- M6 28px-Token durch Literal -> ROT (Token-Test und Bausteine-Waechter)
- M7 `hyphens:auto` von `.et-marke` entfernt -> GRUEN, kein Test faengt es (F001, LOW).
Wirkungsort: die Zusicherungen pruefen die wirksame CSS-Kaskade (`wirksam(...)` inkl. app.css `[data-slot=btn]...::before`), nicht nur die Quelle; `%lang%` wird in hooks.server.ts:47 gesetzt, daher greift hyphens:auto (Silbentrennung braucht html lang). Echte Wirkung im Browser (Trennstrich sichtbar) ist erst nach Auslieferung per Bildpruefer Runde 2 beweisbar, nicht jetzt.

Pruefung AC-1: lauf.txt DE gefunden 2912 / abweichend 0 / nicht_pruefbar 0 / ohne Besitzer 0 / Exit 0; EN 2904/0/0/0/Exit 0. `elementliste_besitzer.json` enthaelt keinen `{text}`-Eintrag (grep leer; Eintraege sind konkrete Texte). Gemessen auf Staging VOR dem uncommitteten Fix (Fix nicht deployt).
Pruefung AC-2/3: Bilder 24 mockup (12 x1280, 12 x390) + 48 staging (24/24), PIL-Breite jeweils = Fensterbreite, keine Ausreisser. abnahme-lauf.txt 6/6 gruen.
Pruefung AC-4/5: im Lauf 6/6 (ort1-Test und AC-5-Test gruen); nicht unabhaengig neu ausgefuehrt (Staging-Lauf), nur Artefakt gelesen.
Pruefung AC-6: Spec-Stellen nachgeschlagen: echt und passend: feat_2913_c2_seitenkopf.md:277 (AC-25 Kebab), feat_3439_abgleich_freigaben.md:90 (AC-3: „Aktiv“, „Laeuft automatisch“, „Pausieren“), feat_2795_s3b_teil1_zustellung.md:221 (AC-17), feat_3007_etappen_orte_listen.md:150 (AC-8), fix_3438_wetter_ganzseite.md:56/82 (2c), fix_2277_s2b_mobile_rahmen_angleichung.md:377/383 (16px Fade-Maske, AC-8), feat_2913_s3_bausteine.md:151 (#b98100), feat_2281_vergleich_versand_historie.md:128 (AC-2), mobile_stages_tab_listen_only.md:17/107 (F5). Nicht tragend: „feat_2794 §4, Variante B“ fuer Ampel-Teilung (F003); „feat_2913_s3_bausteine Z.159 K-5“ fuer Abstand Alarm ab/Grenzen aendern traegt nur indirekt (F004). Ausserdem „feat_3443 Z.81“ in der Kommentarzeile traegt den Bildbefund „Aktiv/Pausieren“ nur ueber feat_3439 AC-3 (dort echt belegt), Z.81 allein nennt es nicht.
Pruefung AC-7: 48 Dateien in soll-ist/, Test gruen. Spec nennt `abnahme-3009-strict`; die Artefakte liegen unter `abnahme-3009-abschluss` (Workflow-Name der Abschlusssitzung). Wertung: Abweichung nur im Pfad, geringfuegig (F002); SendUserFile an den PO ist per Artefakt nicht pruefbar (nur der Kommentar behauptet es).
Pruefung AC-8 Vorbedingung: `gh api` zeigt fuer #3177 und #3178 parent_issue_url = Issue #3466; #3466 und #3009 offen: Vorbedingung erfuellt, AC-8 selbst noch offen.

**Implementierer:** (Fixes sind Teil der Pruefung; Antworten stehen in Runde 2.)

### Runde 2
**Adversary:** Nachpruefung der Umsetzung (Stellen geoeffnet).
Code reference: docs/specs/modules/feat_3527_optik_paket.md:79 und :195 (Freigabe Ampel-Teilung/Variante B steht dort wortlich), :127 (Testzeile AC-10 jetzt „hyphens: auto am .et-name ... Fehlen von overflow-wrap: anywhere“, F002 behoben).
Code reference: docs/context/einstellungen_neu/elementliste_besitzer.json:1191 (Eintrag „gruen“, grund nennt Variante B, spec feat_2794_s3a_teil3_wetter.md §4: Stelle existiert, F003 tragend).
Code reference: docs/specs/modules/feat_3439_abgleich_freigaben.md:90 (AC-3 deckt „Aktiv“, „Laeuft automatisch“, „Pausieren“).
Code reference: docs/specs/modules/feat_3009_abnahme_ganzseite.md:125 (AC-7 Ordner unveraendert, Abweichung im Kommentar vermerkt).
Neuer #3009-Kommentar „Korrektur zur Zuordnung“ gelesen: F003/F004/F005 beantwortet, Lesart „3 Produktdateien“ festgehalten. Tests nach den Aenderungen: optik_paket_3527 74 pass / 0 fail; git diff --stat 4 Dateien.
F001 bewusst nicht geschuetzt (Spec fordert hyphens nur am Metriknamen): akzeptiert, LOW. F004 akzeptiert (Begruendung K-5 plausibel). 
**Implementierer:** F003/F002 behoben, F001/F004/F005 begruendet.

## Herkunft der Vorbedingungen
- Prueffonto/Seed, Staging-Stand und Messlaeufe stammen aus dem Workflow (abnahme-lauf.txt, lauf.txt); vom Adversary nicht neu erzeugt, nur Artefakte und Zahlen geprueft. Spec-Stellen, Issue-Eltern (#3466) und Bildbreiten vom Adversary selbst nachgeschlagen.

## Findings
Finding: F001 | Severity: LOW | Category: edge_case | Code reference: frontend/src/lib/components/molecules/EinstellTabelle.svelte:278 | Description: `.et-marke` hyphens:auto (und `.et-kopfzelle` :183) entfernbar, ohne dass ein Test rot wird (Mutation M7, 74 pass). | Spec requirement: AC-10 fordert hyphens nur am Metriknamen | Conflict: gelieferte Zusatzwirkung ungeschuetzt | Remediation: Test um hyphens:auto fuer Marke/Kopfzelle erweitern oder die Zeilen streichen.
Finding: F002 | Severity: LOW | Category: spec_violation | Code reference: docs/specs/modules/feat_3527_optik_paket.md:126 | Description: Test-Zeile von AC-10 sagt noch „Fehlen von hyphens:auto am .et-name“, die AC selbst fordert jetzt hyphens:auto. Ausserdem nennt feat_3009_abnahme_ganzseite.md:125 den Ordner abnahme-3009-strict, die Artefakte liegen in abnahme-3009-abschluss. | Remediation: Test-Zeile angleichen; in feat_3009 Pfad nachziehen oder Abweichung im Abschlusskommentar nennen.
Finding: F003 | Severity: MEDIUM | Category: spec_violation | Code reference: docs/specs/modules/feat_3527_optik_paket.md:79 | Description: Zuordnung „Ampel-Teilung: Freigabe feat_2794 §4, Variante B“: in feat_2794_s3a_reiter_wetter.md steht kein „Variante B“ (§4 Punkt 4 nennt nur Ampel-Leiste mit Grenzzahlen); „Variante B“ gehoert dort zu rework_2988 (Ampel-Ableitung). Tragend ist allenfalls feat_3527 Z.79/195 selbst, das die Freigabe nur behauptet. | Spec requirement: AC-6 „durch eine Freigabe mit Spec-Stelle gedeckt“ | Conflict: zitierte Stelle existiert so nicht. | Remediation: im #3009-Kommentar auf feat_3527 Z.195 bzw. eine echte Stelle (feat_2794 §4 Punkt 4 plus Entscheidung dokumentieren) umstellen, sonst Fix/Issue.
Finding: F004 | Severity: LOW | Category: spec_violation | Code reference: docs/specs/modules/feat_2913_s3_bausteine.md:159 | Description: K-5 (Touch-Ziele >=44 px) deckt den groesseren Abstand „Alarm ab“ ↔ „Grenzen aendern“ nur indirekt. | Remediation: Zuordnung praezisieren (Knopf-Hoehe, nicht Abstand).
Finding: F005 | Severity: LOW | Category: spec_violation | Code reference: docs/specs/modules/feat_3009_abnahme_ganzseite.md:27 | Description: „hoechstens 3 Dateien“: Fix aendert 4 Dateien (2 Produkt, 1 Test, 1 Spec). | Remediation: Lesart (Produktdateien) im Abschlusskommentar festhalten.

## Verdict
Confirmations: AC-1 (lauf.txt DE/EN, besitzer.json ohne {text}), AC-2/AC-3 (72 Bilder, Breiten stimmen), AC-4/AC-5 (abnahme-lauf.txt 6/6, nur Artefakt gelesen), AC-7 (48 Bilder, test_soll_ist_bild gruen; Pfadabweichung F002), AC-8 Vorbedingung (#3177/#3178 unter #3466). Fix: alle 7 relevanten Mutationen ausser M7 gefangen.

═══════════════════════════════════════
VERDICT: VERIFIED
═══════════════════════════════════════
Fix (Worttrennung, Vorlage-Knopf, Amtliche Warnungen) und Zuordnung Runde 1 halten stand. F001 und F004/F005 als LOW akzeptiert; AC-6 Runde 2 (Bildpruefung) und AC-8 folgen nach dem Ausliefern und sind nicht Gegenstand dieses Verdicts.
Tests: 74 passed, 0 failed; Mutationen: 7 von 8 gefangen (M7 LOW akzeptiert)
Regressions: None found

## Geprüfte Dateien

- sha256:ed8270e76c2556a22c2366a415265ca196d0a273a26ce985ec20c33dfd9528d8  docs/context/einstellungen_neu/elementliste_besitzer.json
- sha256:ec017c09b47c8aaf0b8ba80e1a3e88fa839f3d2166ea945d4cd16a5624febdb1  docs/specs/modules/feat_3009_abnahme_ganzseite.md
- sha256:57ff8c85a0ff7bee1360a8c08d9011dcca8707a423c12363297ce3342e3d57fb  docs/specs/modules/feat_3439_abgleich_freigaben.md
- sha256:1ad8036a4d6bfcfe81a46ac71f0f676e4327a954e65ab6813f1dd2838c85573d  docs/specs/modules/feat_3527_optik_paket.md
- sha256:07237a13ea42296389bf1a1b0ad0de0486902d8d526b47de4625553655f8f8dc  frontend/src/lib/__tests__/optik_paket_3527.test.ts
- sha256:ee9d512fc503636b386fce2eaa067b4f965d34bbe6fac3eeb379b5f8a6e967e0  frontend/src/lib/components/molecules/EinstellTabelle.svelte
- sha256:b366eb10d7d22ccae3fed82afd06789ca63d56c7876033eeb9d5af5a05d63769  frontend/src/lib/components/organisms/wetter-tab/VorlageKarte.svelte

## Prüfbasis

- base: 8e12e50d4386c7e32961ad100fbfa24badcfbb5e
- blob:3fa4b1b8b4ac5197f0e1bf33f8731e95a09035c3  docs/context/einstellungen_neu/elementliste_besitzer.json
- blob:3f7353cd3ba262947cbff8904c83235d70350971  docs/specs/modules/feat_3009_abnahme_ganzseite.md
- blob:a0665fbe703c0fcaaddabbf2344124e8fd814fef  docs/specs/modules/feat_3439_abgleich_freigaben.md
- blob:3aa404b64a2eae3f8dbd01c4a1f29b74f38a880f  docs/specs/modules/feat_3527_optik_paket.md
- blob:88c2d46d950b75a404fbc6bdf5ede4cbc06a2e46  frontend/src/lib/__tests__/optik_paket_3527.test.ts
- blob:10953712c5e873534a8b48d39ce69f61b1e2d9da  frontend/src/lib/components/molecules/EinstellTabelle.svelte
- blob:ab8acf1f0496e4bb90590d7531b8a3b208ff0440  frontend/src/lib/components/organisms/wetter-tab/VorlageKarte.svelte
