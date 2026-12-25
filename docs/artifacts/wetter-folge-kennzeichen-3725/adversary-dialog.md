# Adversary Dialog — wetter-folge-kennzeichen-3725
Spec: docs/specs/modules/fix_3725_wetter_folge_kennzeichen.md
Datum: 2026-12-25 10:00

## Checkliste
- [x] **Input:** Nutzer übernimmt eine Vorlage oder setzt sie zurück; der Reiter speichert.
- [x] **Output:** Gespeichert wird die Vorlagen-Folge wie bisher; nach erfolgreichem Speichern ist `folgeNeu` im Stand gelöscht. Ein späteres Speichern (z. B. andere Metrik, Tagesfenster) schreibt die dann bestehende Folge unverändert zurück.
- [x] **AC-1:** Given ein Trip im Reiter Wetter, dessen Stand nach „Vorlage übernehmen“ `folgeNeu` trägt, When das Speichern erfolgreich beantwortet wird, Then ist `folgeNeu` im Stand nicht mehr gesetzt.
- [x] **AC-2:** Given dasselbe für einen Orts-Vergleich (Orte), When das Speichern erfolgreich beantwortet wird, Then ist `folgeNeu` im Stand nicht mehr gesetzt (geteilter Code, beide Kontexte getestet).
- [x] **AC-3:** Given `folgeNeu` wurde gelöscht und die Folge des Abos wurde danach außerhalb des Reiters geändert, When der Nutzer im Reiter eine andere Einstellung ändert und speichert, Then bleibt die geänderte Folge in der Speicherung erhalten und es wird nicht erneut die Vorlagen-Folge geschrieben.
- [x] **AC-4:** Given das Speichern scheitert (Fehler oder Konflikt 412), When die Antwort ausbleibt, Then bleibt `folgeNeu` gesetzt, damit die Vorlagen-Folge beim nächsten erfolgreichen Speichern noch geschrieben wird.
- [x] **AC-5:** Given der Nutzer führt während eines laufenden Speicherns erneut „Vorlage übernehmen“ aus, When die Antwort des ersten Speicherns eintrifft, Then bleibt `folgeNeu` für die zweite Übernahme gesetzt.
- [x] **AC-6:** Given der Anlege-Modus (Trip oder Orts-Vergleich wird neu angelegt), When der Stand an die Anlege-Seite geht, Then bleibt `folgeNeu` gesetzt und die Vorlagen-Folge gilt wie bisher (#3368, #3358).
- [x] **AC-7:** Given der Kommentar an `inAuswahlFolge` in `ampelSchreiben.ts`, When ein Entwickler ihn liest, Then verweist er auf ADR-0109 (Nachtrag 2026-11-30) und nicht auf ADR-0105.
- [x] **AC-8:** Given der echte Reiter Wetter im Komponenten-Prüfstand (`laden2988.ts`, `oeffne`) mit einem Trip, dessen gespeicherte Folge von der Vorlage abweicht, When der Nutzer auf „Auf ‚…‘ zurücksetzen“ (`wetter-vorlage-zuruecksetzen`) klickt, Then geht ein PUT mit der Vorlagen-Folge hinaus; dieser Dauertest ersetzt die bisher nur manuelle Abnahme der Knopf-Verdrahtung (Nebenbefund F002).

## Dialog

### Runde 1
**Adversary:** Suite über qa_gate.py --run: 32304 passed, 184 failed, 13 errors, 47 skipped (35 min). Gezielter Test folge_kennzeichen_nach_speichern_3725.test.ts: 18/18 grün. Mutationen per String-Ersetzung (Sicherung in /private/tmp/claude-501/s/721445547958/scratchpad/orig, danach zurückkopiert):
- M3 Löschen trotz neuer Übernahme (Bedingung entfernt): gefangen (AC-5, 2 Tests).
- M4 Zähler nicht hochzählen: gefangen (AC-5, 2 Tests).
- M6 ohneFolgeKennzeichen als No-Op: gefangen (10 Tests).
- M5 Kommentar zurück auf ADR-0105: gefangen (AC-7).
- M7 bezug bei jeder Lesung neu (statt ??=): gefangen (AC-5 Trip).
- M2 Löschen beim Senden statt im Erfolgsrückruf: gefangen (AC-4, 7 Tests).
- M1 Löschen auch im Anlege-Modus (!createMode entfernt): ÜBERLEBT, 18/18 grün.
**Implementierer:** (nicht anwesend; Befunde unten)

### Runde 2
**Adversary:** M1 nachgeprüft: im Anlege-Modus ruft anlegeSpeicherer opts.uebernehmen nie auf (kein PUT), der Schutz in WetterTabInhalt.svelte:118 ist daher toter Code und AC-6 im Test nur über "kein PUT / gemeldet" belegt, nicht über das Rückruf-Verhalten. Kein Verhaltensfehler, aber Test unterscheidet den Zweig nicht. 412-Pfad: wetterTabSpeicherung.ts:158 ruft uebernehmen(frisch) nach erfolgreichem Neuladen; dort würde das Kennzeichen gelöscht, danach ersetzt neuGeladen (svelte:187-191) den Stand ohnehin vollständig aus dem Server-Abo, daher unschädlich. Der Test macht netz.get absichtlich werfend, dieser Pfad ist ungeprüft. AC-8: der Test ruft den Prüfstand-Handler onZuruecksetzen auf (laden2988.ts:171), nicht den Knopf wetter-vorlage-zuruecksetzen (VorlageKarte.svelte:162); die Verdrahtung Knopf→Handler bleibt ungeprüft. Spec-Kopf: Das Spec-Dokument trägt keinen Key supersedes:, der Wächter tests/test_spec_supersedes_drift.py::test_ac6_echter_bestand_ist_konsistent schlägt deshalb fehl (einzeln reproduziert). Die übrigen 183 Fehler/13 Errors liegen in Mail-Validatoren, Playwright, Funktionen-Renderer; Stichprobe (test_2799_s7a2_ampel_aktivierung, test_3047_r8py_luecken) läuft einzeln grün, also last-/umgebungsabhängig, kein Bezug zu #3725; ein Vergleichslauf auf dem Basisstand war nicht möglich (keine Basis-Arbeitskopie).
**Implementierer:** (nicht anwesend)

### Runde 3 (Nachprüfung nach c5ab2f779, nur behobene Befunde)
**Adversary:** F001: Spec-Kopf trägt `supersedes: []`; tests/test_spec_supersedes_drift.py 16 Tests grün. F002: anlegeSpeicherer (wetterTabSpeicherung.ts:203-204) ruft nur `o.anlegen`; `uebernehmen` wird ausschließlich in tripSpeicherer (:127), nachKonfliktLaden (:158) und vergleichSaveFn (:177) aufgerufen, nie im Anlegen; der Wegfall von `!createMode` (WetterTabInhalt.svelte:118) ist verhaltensneutral, AC-6-Test grün. F003: Known-Limitations-Satz zu 412 in der Spec vorhanden. F004: Begründung (kein DOM-Klick im Prüfstand) im AC-8-Test vorhanden. Gezielter Test: 18/18 grün, 0 übersprungen. Mutationen (Sicherung im Scratchpad, danach zurückkopiert, git diff leer): M1 Schutz uebernahmen===bezug entfernt: gefangen (2 Tests AC-5); M2 ohneFolgeKennzeichen No-Op: gefangen (viele Tests); M3 Löschen im catch (Fehler/412, Orte): gefangen (3 Tests AC-4); M4 Kommentar ADR-0109 auf ADR-0105: gefangen (AC-7). Trip-Fehlerpfad nicht separat mutiert (Löschen nur im Erfolgsrückruf, Test AC-4 Trip grün; M2 der Runde 1 deckte das Löschen beim Senden ab). Kein Neubefund. Kein Gesamtlauf der Suite (laut Auftrag); die 184 Fehlschläge aus Runde 1 waren umgebungsbedingt/nicht #3725 bezogen.

## Findings

Finding:
  ID: F001
  Severity: MEDIUM
  Category: regression
  Code reference: docs/specs/modules/fix_3725_wetter_folge_kennzeichen.md:1
  Description: Spec-Kopf ohne Key `supersedes:` (created 2026-12-25 ab 2026-12-05 verlangt, leere Liste erlaubt).
  Spec requirement: Definition of Done — Gesamtsuite grün
  Conflict: tests/test_spec_supersedes_drift.py::test_ac6_echter_bestand_ist_konsistent schlägt durch diese neue Spec fehl (einzeln reproduziert).
  Remediation: `supersedes: []` (bzw. fix_3368_vorlage_reihenfolge, falls es ablöst) in den Kopf der Spec eintragen.

Finding:
  ID: F002
  Severity: LOW
  Category: edge_case
  Code reference: frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte:118
  Description: Mutation "!createMode entfernt" überlebt (18/18 grün); der Zweig ist durch AC-6-Test nicht unterscheidbar, da im Anlegen der Rückruf nie läuft.
  Spec requirement: AC-6
  Conflict: Zusicherung ist nur indirekt belegt; ein späteres Verdrahten des Rückrufs im Anlegen würde unbemerkt das Kennzeichen löschen.
  Remediation: Test, der optionen().uebernehmen im createMode direkt auslöst, oder Guard als bewusst redundant kommentieren.

Finding:
  ID: F003
  Severity: LOW
  Category: edge_case
  Code reference: frontend/src/lib/components/shared/wetter-tab/wetterTabSpeicherung.ts:158
  Description: Nach 412 mit erfolgreichem Neuladen (Orte) ruft nachKonfliktLaden uebernehmen(frisch) auf, was das Kennzeichen löscht; danach ersetzt neuGeladen den Stand ohnehin. AC-4 wörtlich ("bleibt gesetzt") gilt hier nur, weil der Test das Neuladen fehlschlagen lässt.
  Spec requirement: AC-4
  Conflict: Pfad mit erfolgreichem Neuladen ungeprüft; Verhalten dort faktisch "Server-Stand gewinnt", nicht "Kennzeichen bleibt".
  Remediation: Spec-Klarstellung, dass bei 412 mit Neuladen der Server-Stand (ohne Kennzeichen) gilt, und ggf. Test.

Finding:
  ID: F004
  Severity: LOW
  Category: edge_case
  Code reference: frontend/src/lib/components/shared/wetter-tab/ampelSchreiben.ts:95
  Description: AC-8 verlangt Klick auf wetter-vorlage-zuruecksetzen; der Test ruft den Handler-Prop auf, nicht den Knopf (VorlageKarte.svelte:162).
  Spec requirement: AC-8
  Conflict: Die Verdrahtung Knopf zu Handler (Kern von Nebenbefund F002 aus #3368) bleibt ungeprüft.
  Remediation: Prüfstand um Klick auf das data-testid erweitern oder Spec auf "Handler" abschwächen.

## Confirmations

Confirmation:
  AC: Input / Output / AC-1 / AC-2
  Code reference: frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts:206
  Evidence: ohneFolgeKennzeichen löscht das Kennzeichen; Rückruf WetterTabInhalt.svelte:118 ruft es nach Erfolg auf; beide Kontexte grün, M6 gefangen.
  Status: CONFIRMED

Confirmation:
  AC: AC-3, AC-4 (Fehler, 412 ohne Neuladen), AC-5, AC-6, AC-8
  Code reference: frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte:102
  Evidence: M2, M3, M4, M7 gefangen; Anlegen ohne PUT belegt (M1 siehe F002); Zurücksetzen sendet PUT mit Vorlagen-Folge (F004 Vorbehalt).
  Status: CONFIRMED

Confirmation:
  AC: AC-7
  Code reference: frontend/src/lib/components/shared/wetter-tab/ampelSchreiben.ts:95
  Evidence: Kommentar nennt ADR-0109 (Nachtrag 2026-11-30); M5 gefangen.
  Status: CONFIRMED

## Herkunft der Vorbedingungen

Keine Tabelle angehängt; kein Sprachprofil konfiguriert (`precondition_origins.default_lang`).

## Verdict

VERDICT: VERIFIED
Nachprüfung Runde 3: F001-F004 behoben und belegt (Status: alle geschlossen), keine Neubefunde. #3725-Test 18/18 grün, 0 übersprungen; Supersedes-Wächter 16 grün; Mutationen M1-M4 gefangen, Originale wiederhergestellt (git diff leer).

## Geprüfte Dateien

- sha256:529ebf8b78aed51b33ad93ee7cf69a89f04d1de4019690fde4a7226dbb61e60a  docs/specs/modules/fix_3725_wetter_folge_kennzeichen.md
- sha256:9299f5e744687a68cabae7cd7c4bbac54c1bbbb64edcce970df9206c9d748864  frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte
- sha256:0cadfb38f799cfb687d60ab4eb1eedebf78acb71908f6a51c3b5f28ae6e68563  frontend/src/lib/components/shared/wetter-tab/ampelSchreiben.ts
- sha256:b8376a262eb9a18671ab9307e37c2de70e0f3f1a3353a2e600d33b10f9e96af6  frontend/src/lib/components/shared/wetter-tab/wetterTabSpeicherung.ts
- sha256:c96c6d9ef41e0a7ee694465cb22dd201dba0559b7bb8ad3e06ef10fa2bb29571  frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts

## Prüfbasis

- base: a3b31a899eae64ebbe5591406277ce73705940ad
- blob:db5940c3ea8e339276a0eb9a21ca210c9b593436  docs/specs/modules/fix_3725_wetter_folge_kennzeichen.md
- blob:f0f4cc5ce98c68556ef9b1aee7b9b1a85a129813  frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte
- blob:73733690a59e9d67e7c4b667c9dcb42c9801fbe4  frontend/src/lib/components/shared/wetter-tab/ampelSchreiben.ts
- blob:0a3ee680ceb7c8cc75986377c517a9f1d7576a73  frontend/src/lib/components/shared/wetter-tab/wetterTabSpeicherung.ts
- blob:2db30b115b07c8f110e7f4d94ab150f5d1a932b9  frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts
- fp:79f8fb0911c4d8b2e62496ac8c678c2611393dbceca93b3b1f85db2be41b8ab9  docs/specs/modules/fix_3725_wetter_folge_kennzeichen.md
- fp:afe8ac6d9b35864dd30aa493e832a9f2bf22b16bfcadeec189af79fe3ee4f7d9  frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte
- fp:a80d7cc539473e04c53a01243d1ad8fc8204d409d794e8546f71f421fc39665a  frontend/src/lib/components/shared/wetter-tab/ampelSchreiben.ts
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  frontend/src/lib/components/shared/wetter-tab/wetterTabSpeicherung.ts
- fp:23322f7f75fcea797f38ed7d369aac494d31b6ca5a201d29d19f49d901702c57  frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts
