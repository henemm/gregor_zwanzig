# Adversary Dialog — fix-3335-versandzeit-e2e
Spec: docs/specs/fast/fix-3335-versandzeit-e2e.md
Datum: 2026-12-01
Rohausgaben: docs/artifacts/fix-3335-versandzeit-e2e/adversary-test-run-output.txt (Basis + alle Mutationen)

## Checkliste

| Punkt | Status | Code reference |
|---|---|---|
| AC-1 09:15 im Reiter Zustellung, Reload, kein `versand-abschnitt` | PROVEN | frontend/e2e/versandzeit-stundenwahl.spec.ts:58 |
| AC-2 05:30 bleibt exakt 05:30 (Kern #1379) | PROVEN | frontend/e2e/versandzeit-stundenwahl.spec.ts:77 |
| AC-3 05:50 -> Raster-Meldung, nie gesendet, Wert unveraendert | PROVEN | frontend/e2e/versandzeit-stundenwahl.spec.ts:95 |
| Invariante: AC-4 (Anlegen) unveraendert, kein Produktcode, E2E-GZ-Praefix + Aufraeumen | PROVEN | frontend/e2e/versandzeit-stundenwahl.spec.ts:120 (Seed :24-:25, Aufraeumen :53) |
| Doku-Changelog (#2795 loest AC-1 Stundenliste ab) | PROVEN | docs/specs/modules/versandzeit_stundenwahl.md:193 |

## Dialog

### Runde 1
**Adversary:** Basislauf gegen isolierten Stack (Go 8095, Python 8005, Vorschau 4173, Proxy per GZ_E2E_API_PROXY_TARGET): 5 passed. Einzellaeufe `--grep AC-3` und `--grep AC-2` je 2 passed (Setup + Fall): AC-3 haengt NICHT an AC-1/AC-2, der Ausgangswert kommt aus dem Seed (07:00) und wird als `vorher` gelesen (spec:104-105, :116). Mutations-Gegenprobe (String-Ersetzung, externe Kopie, Diff = identisch nach jeder Rueckname):
- G1 Go, Schreib-Seam kappt auf volle Stunde (internal/store/slot_hour_normalization.go:148): AC-1 und AC-2 ROT (Received 09:00 / 05:00). GEFANGEN.
- G2 Go, Lese-Heilung kappt auf volle Stunde (internal/store/slot_hour_normalization.go:83-91): AC-1 und AC-2 ROT. GEFANGEN.
- F3 Frontend sendet nur die volle Stunde (frontend/src/lib/components/shared/zustellung-tab/zustellungSpeicherung.ts:49): AC-1/AC-2 ROT am gesendeten Body ("05:00:00"). GEFANGEN.
- F4 Frontend-Schreibaufruf entfernt (zustellungSpeicherung.ts:49): AC-1/AC-2 ROT (kein PUT, Timeout). GEFANGEN. AC-3 bleibt gruen (korrekt: es wird nichts gesendet).
- F1 Raster-Pruefung `zeitFehler` immer gueltig (frontend/src/lib/components/shared/zustellung-tab/zustellungModell.ts:358): AC-3 ROT (Meldung fehlt). GEFANGEN.
- F2 `zeitGueltig` immer true, Meldung bleibt (zustellungSpeicherung.ts:30): AC-3 ROT am Sendepruefer ("05:50:00" gesendet). GEFANGEN. Der Sende-Waechter in spec:98-100/:117 ist nicht leer.
- G3 Go, Minuten-Pruefung im Validator entfernt (slot_hour_normalization.go:70): E2E bleibt GRUEN. Bewertet unten (F001), kein Fehler dieser Scheibe.
**Implementierer:** (Auftrag: Tests-only-Aenderung; keine Rueckfrage noetig.)

### Runde 2
**Adversary:** Frage "an der Stelle geprueft, an der es wirkt?": ja, die Hub-Faelle laufen ueber den echten Klickpfad (Eintippen, Tab, PUT, Reload) und lesen nach Reload vom Server. Beide Schichten (Frontend-Schreibpfad, Go-Schreib- und Lese-Seam) sind per Mutation belegt. Frage "pruefen die Tests, was sie behaupten?": AC-3 prueft Verschiedenheit (`toBe(vorher)`, Ausgangswert per Regex :105) und Nicht-Senden (:117); die Pruefer laufen nicht ins Leere (F2). Schwaechen: (a) der `versand-abschnitt`-Zaehler 0 (:61) ist allein nicht mutationsfest (das Element gibt es nie wieder), unkritisch; (b) die Go-Backend-Validierung wird vom E2E nicht erreicht, weil das Frontend vorher blockt; sie ist durch Go-Handlertests TestUpdate_2795_UnzulaessigeMinuteWird400 / TestCreate_2795_UnzulaessigeMinuteWird400 bewacht (mit G3 rot, `go test ./internal/...` gemessen); (c) CI-Positivliste: siehe F002. Stack und Prozesse nach den Laeufen beendet (keine Listener auf 8095/8005/4173), Live 8090/8000 und Staging 8091 nicht beruehrt, Arbeitsbaum zeigt nur die erwarteten Dateien.
**Implementierer:** (keine Gegenrede.)

## Findings

Finding:
  ID: F001
  Severity: LOW
  Category: edge_case
  Code reference: internal/store/slot_hour_normalization.go:70
  Description: Entfernt man die Minuten-Pruefung des Go-Validators, bleibt die E2E-Datei gruen (Frontend blockt 05:50 schon vorher).
  Spec requirement: AC-3 — Meldung, nie gesendet, Wert unveraendert (Frontend-Zusicherung)
  Conflict: Keiner fuer diese Scheibe; die serverseitige Raster-Ablehnung ist durch Go-Handlertests bewacht (G3 dort rot).
  Remediation: Keine.

Finding:
  ID: F002
  Severity: MEDIUM
  Category: anti_pattern
  Code reference: frontend/e2e/versandzeit-stundenwahl.spec.ts:138
  Description: Die Datei steht nicht in der CI-Positivliste ci_e2e_specs.txt (0 Treffer fuer "versandzeit"); die CI fuehrt die umgestellten Faelle nie aus, der Rueckfall-Schutz besteht nur im /e2e-verify-Lauf. Aufnahme ist nicht trivial: AC-4 enthaelt `waitForTimeout(600)` (Zeile 138), was Filter A der e2e-Ratsche ausschliesst. AC-4 ist laut Spec bewusst unveraendert.
  Spec requirement: Spec-Test-Schritt 1 (Lauf gegen Staging in /e2e-verify); Positivliste nicht gefordert
  Conflict: Kein Spec-Verstoss, aber Schutzluecke; vorbestehend (Datei war nie gelistet).
  Remediation: Eigenes Folgeticket: waitForTimeout in AC-4 durch Warten auf Antwort/Zustand ersetzen, dann Datei in Positivliste samt Ratschen-Zahlen (E2E_MIN_SPECS, E2E_MIN_EXECUTED_HAUPT) aufnehmen. Nicht Teil dieser Scheibe.

## Confirmations

Confirmation:
  AC: AC-1
  Code reference: frontend/e2e/versandzeit-stundenwahl.spec.ts:58
  Evidence: gruen im Basislauf; G1, G2, F3, F4 machen den Fall rot.
  Status: CONFIRMED

Confirmation:
  AC: AC-2
  Code reference: frontend/e2e/versandzeit-stundenwahl.spec.ts:77
  Evidence: gruen (auch einzeln); G1, G2, F3, F4 rot mit "Received 05:00".
  Status: CONFIRMED

Confirmation:
  AC: AC-3
  Code reference: frontend/e2e/versandzeit-stundenwahl.spec.ts:95
  Evidence: gruen (auch einzeln per --grep AC-3); F1 und F2 rot.
  Status: CONFIRMED

Confirmation:
  AC: Invariante (AC-4 unveraendert, kein Produktcode)
  Code reference: frontend/e2e/versandzeit-stundenwahl.spec.ts:120
  Evidence: AC-4 gruen, kein Produktcode im Arbeitsbaum geaendert; Changelog docs/specs/modules/versandzeit_stundenwahl.md:193.
  Status: CONFIRMED

## Herkunft der Vorbedingungen

- Ausgangswert 07:00 stammt aus dem Seed (spec:36-43), nicht aus einem Vorgaengerfall; AC-3 liest ihn als `vorher` (spec:104).
- Anmeldezustand: global.setup.ts (Admin des isolierten Stacks), Datenwurzel pro Lauf frisch (Stack-Zustandsordner vorher geloescht).
- Proxy-Ziel: GZ_E2E_API_PROXY_TARGET=http://localhost:8095 (Standard waere 8091 = Staging, deshalb zwingend gesetzt).

## Verdict
VERIFIED. Tests 5 passed (Basis), AC-3/AC-2 einzeln gruen, 6 von 7 Mutationen gefangen, die siebte (G3) ist anderswo bewacht. Befund F002 (nicht in CI-Positivliste, MEDIUM, vorbestehend, Folgeticket) blockiert die Scheibe nicht.

## Geprüfte Dateien

- sha256:b15b785a9f9c333f0a43720e14ebebf1d355ff12c6325e66cefcf5814065452c  frontend/e2e/versandzeit-stundenwahl.spec.ts
- sha256:5427db65fb9e048496f2de10f8c05397abac9af54945e99751b6d1fed7661f02  internal/store/slot_hour_normalization.go

## Prüfbasis

- base: cb8a1478852e64f857362b356210d1efd391c5a5
- blob:d1a18f1f264d3321590aca9a54890ab96019af11  frontend/e2e/versandzeit-stundenwahl.spec.ts
- blob:6e8c40b9aa3b142477e5759ec604420c9912f896  internal/store/slot_hour_normalization.go

VERDICT: VERIFIED

## Geprüfte Dateien

- sha256:b15b785a9f9c333f0a43720e14ebebf1d355ff12c6325e66cefcf5814065452c  frontend/e2e/versandzeit-stundenwahl.spec.ts
- sha256:5427db65fb9e048496f2de10f8c05397abac9af54945e99751b6d1fed7661f02  internal/store/slot_hour_normalization.go

## Prüfbasis

- base: cb8a1478852e64f857362b356210d1efd391c5a5
- blob:d1a18f1f264d3321590aca9a54890ab96019af11  frontend/e2e/versandzeit-stundenwahl.spec.ts
- blob:6e8c40b9aa3b142477e5759ec604420c9912f896  internal/store/slot_hour_normalization.go
