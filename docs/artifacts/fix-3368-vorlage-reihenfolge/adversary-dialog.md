# Adversary Dialog — fix-3368-vorlage-reihenfolge
Spec: docs/specs/modules/fix_3368_vorlage_reihenfolge.md
Datum: 2026-12-02 17:39

## Checkliste
- [x] **AC-1:** Given ein Trip mit eigener Metrik-Liste in der Folge Wind, Niederschlag, Temperatur, Böen und eine Vorlage mit der Folge Böen, Temperatur, Niederschlag, Wind / When der Nutzer im Hub „Vorlage übernehmen“ wählt und gespeichert wird / Then steht die gespeicherte Folge der Metriken und die Folge der Mail in der Vorlagen-Folge Böen, Temperatur, Niederschlag, Wind.
- [x] **AC-2:** Given ein Orts-Vergleich mit eigener `active_metrics`-Liste in der Folge Wind, Niederschlag, Temperatur, Böen und dieselbe Vorlage / When der Nutzer „Vorlage übernehmen“ wählt und gespeichert wird / Then stehen die gespeicherten `active_metrics` und die Folge der Mail in der Vorlagen-Folge.
- [x] **AC-3:** Given ein Trip ohne eigene Metrik-Liste / When die Vorlage übernommen und gespeichert wird / Then gilt unverändert die Vorlagen-Folge in Stand, Speicherung, Mail und Karte (Katalogfall `D-trip_vorlage-reihenfolge-frontend`).
- [x] **AC-4:** Given ein Abo, in dem der Nutzer eine Metrik entfernt, hinzufügt oder eine Grenze ändert, ohne eine Vorlage zu übernehmen / When gespeichert wird / Then bleibt die Folge der bestehenden Liste und Neues steht hinten (#2794 AC-37 unverändert).
- [x] **AC-5:** Given der ADR-Index und die Spec-Zeilen / When #3368 geliefert ist / Then trägt ADR-0109 den Nachtrag 2026-11-30 (mit Entscheidung 2026-12-01) und die Zeilen #2794 AC-37 und #3047 AC-16 verweisen darauf (keine stille Ablösung).
- [x] **AC-6:** Given ein Trip, dessen Vorlage schon gilt, dessen gespeicherte Liste aber eine andere Folge trägt / When der Nutzer „Zurücksetzen“ wählt und gespeichert wird / Then steht die gespeicherte Folge in der Vorlagen-Folge, genau wie nach „Vorlage übernehmen“ (PO-Entscheidung 2026-12-01).

## Dialog

### Runde 1
**Adversary:** Neu am Mac auf dem Merge-Stand (inkl. #3358) geprueft. Tests: Haupttest editor_standard_gleich_ausgabe_3020.test.ts 30/30 gruen; Regression shared/wetter-tab/__tests__ + rework_3020_rueckbau_waechter 1415 pass / 0 fail; organisms/wetter-tab/__tests__ + shared 1384 pass / 0 fail; pytest tests/test_adr_nachtrag_3368.py, tests/test_adr_index_drift.py, tests/tdd/test_einstellung_gleich_mail_fallliste.py gruen.

Confirmation:
  AC: AC-1
  Code reference: frontend/src/lib/components/shared/wetter-tab/ampelSchreiben.ts:89
  Code reference: frontend/src/lib/components/shared/wetter-tab/wetterTabSpeicherung.ts:77
  Evidence: tripMetriken sortiert mit folgeNeu per inAuswahlFolge (ampelSchreiben.ts:92-103) gewaehlte Eintraege in Auswahl-Folge, bucket primary, fortlaufendes order; Test ..._trip_vorlage_reihenfolge_eigene_liste prueft Stand, gespeicherte Folge, Python-Mail, Karte. Mutation M2/M4 rot.
  Status: CONFIRMED
Confirmation:
  AC: AC-2
  Code reference: frontend/src/lib/components/shared/wetter-tab/ampelSchreiben.ts:158
  Code reference: frontend/src/lib/components/shared/wetter-tab/wetterTabSpeicherung.ts:96
  Evidence: vergleichMetriken sortiert active_metrics stabil nach Auswahl-Rang (Auswertungen einer Groesse beisammen); Weitergabe in wetterTabSpeicherung.ts:96. Test ..._orte_vorlage_reihenfolge_eigene_liste; Mutation M3/M5 rot.
  Status: CONFIRMED
Confirmation:
  AC: AC-3
  Code reference: frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts:190
  Evidence: mitVorlage setzt folgeNeu; Trip ohne Liste: Folge in Stand/Speicherung/Mail/Karte (Katalogfall D-trip_vorlage-reihenfolge-frontend, Test ..._trip_vorlage_reihenfolge gruen). Eigene Sonde: Nutzlast beim Anlegen (createMode, #3358-Effekt WetterTabInhalt.svelte:170) mit folgeNeu=true identisch zur Nutzlast ohne: Metriken schon bucket primary, order 0..n; keine falsche Folge, keine Regression.
  Status: CONFIRMED
Confirmation:
  AC: AC-4
  Code reference: frontend/src/lib/components/shared/wetter-tab/ampelSchreiben.ts:89
  Evidence: ohne folgeNeu unveraenderter Pfad; Tests ..._ohne_vorlage_folge_bleibt (Trip, Orte) plus ac37-Regressionstests. Mutation M6 (Sortierung immer an) schlaegt in 14+ Tests rot, M7 ebenso.
  Status: CONFIRMED
Confirmation:
  AC: AC-5
  Code reference: docs/adr/0109-reiterstruktur-wetter-zustellung.md:43
  Evidence: Nachtrag 2026-11-30 (Issue #3368) mit Entscheidung 2026-12-01; Spec-Zeilen feat_2794_s3a_teil3_wetter.md:250,327 und feat_3047_einstellung_gleich_mail_pruefkatalog.md:286 verweisen auf #3368; tests/test_adr_nachtrag_3368.py gruen.
  Status: CONFIRMED
Confirmation:
  AC: AC-6
  Code reference: frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts:187
  Evidence: Zuruecksetzen ruft dieselbe Funktion mitVorlage (WetterTabInhalt.svelte:303); Test ..._trip_zuruecksetzen_reihenfolge prueft Kennzeichen und Folge, mit Messaufbau. Nur auf Funktionsebene, siehe F002.
  Status: CONFIRMED

Finding:
  ID: F001
  Severity: LOW
  Category: edge_case
  Code reference: frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts:41
  Description: folgeNeu bleibt nach dem Speichern am Stand haengen (kein Zuruecksetzen, neuGeladen nur nach 412-Konflikt, WetterTabInhalt.svelte:172). Jedes spaetere Speichern in derselben Sitzung sortiert erneut nach Auswahl-Folge. Sonde: nach Vorlage und Speichern, wenn das Abo extern die Folge wind, gust, temperature, precipitation traegt, schreibt das naechste Speichern wieder die Vorlagen-Folge (gust, temperature, ...).
  Spec requirement: AC-4 — ohne Vorlage bleibt die bestehende Folge
  Conflict: Gilt nur, wenn die Folge zwischen zwei Speichervorgaengen ausserhalb des Reiters geaendert wird; heute schreibt kein Pfad (Was steht wo) `order`, daher praktisch ohne Wirkung. Latent.
  Remediation: folgeNeu nach erfolgreichem Speichern (uebernehmen-Callback) auf undefined setzen.

Finding:
  ID: F002
  Severity: MEDIUM
  Category: anti_pattern
  Code reference: frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte:303
  Description: Mutation M11 (onZuruecksetzen schreibt folgeNeu: undefined) bleibt von allen 1384 Tests in organisms/wetter-tab und shared/wetter-tab ungefangen. AC-6 wird nur an Z.mitVorlage geprueft, nicht dort, wo der Nutzer klickt (Verdrahtung des Zuruecksetzen-Knopfs). (Der Uebernehmen-Knopf wird dagegen indirekt durch die Anlege-Tests gefangen.)
  Spec requirement: AC-6 — Zuruecksetzen => Vorlagen-Folge wie Vorlage uebernehmen
  Conflict: Zusicherung ist dort geprueft, wo der Code steht, nicht dort, wo sie wirkt. Zurzeit ist die Verdrahtung korrekt (kein Fehler im Ist-Stand).
  Remediation: Komponententest (SSR/Klick) fuer Zuruecksetzen mit eigener Liste, oder Zuruecksetzen als benannte Funktion in wetterZustand.ts, die der Test ruft.

Finding:
  ID: F003
  Severity: LOW
  Category: anti_pattern
  Code reference: frontend/src/lib/components/shared/wetter-tab/ampelSchreiben.ts:98
  Description: Kommentar verweist auf „ADR-0105“, der Nachtrag steht in ADR-0109.
  Spec requirement: AC-5 — Verweis auf den Nachtrag (keine stille Abloesung)
  Conflict: Falscher Verweis im Code-Kommentar; Funktion unberuehrt.
  Remediation: Kommentar auf ADR-0109 korrigieren.
**Implementierer:**

### Runde 2
**Adversary:** Mutations-Gegenprobe (Sicherungen in .../scratchpad/bak, jeweils per String-Ersetzung, danach per Vergleich identisch wiederhergestellt; Ziel: shared/wetter-tab/__tests__ + rework_3020_rueckbau_waechter):
- M1 folgeNeu in mitVorlage entfernt: ROT (8 Tests, u.a. AC-1, AC-2, AC-6).
- M2 Trip-Sortierung in ampelSchreiben ausgelassen: ROT (eigene_liste, zuruecksetzen, erhaelt_bestand).
- M3 Orte-Sortierung ausgelassen: ROT (orte_vorlage_reihenfolge_eigene_liste, AC-15 Anlegen).
- M4 Weitergabe folgeNeu im Trip (wetterTabSpeicherung) entfernt: ROT.
- M5 Weitergabe im Vergleich entfernt: ROT.
- M6 Trip: Sortierung immer an (AC-4-Waechter): ROT (14+ Tests).
- M7 Orte: Sortierung immer an: ROT (viele).
- M8 Tie-Break a.i - b.i entfernt: GRUEN, aequivalente Mutante (Array.sort ist stabil), kein Finding.
- M9 bucket primary entfernt: ROT (erhaelt_bestand).
- M10 nicht gewaehlte Eintraege nach vorn: ROT (erhaelt_bestand).
- M11 Zuruecksetzen-Knopf in WetterTabInhalt.svelte:303 setzt folgeNeu undefined: GRUEN, kein Test faengt es (F002).
- M12 Uebernehmen-Knopf :301 analog: ROT, aber nur ueber AC-15-Anlegetests (Orte).
Wechselwirkung #3358: der Anlege-Effekt (WetterTabInhalt.svelte:170) ruft mitVorlage; Anlegen-Nutzlast mit gesetztem Kennzeichen ist fuer den leeren Entwurf identisch zur Nutzlast ohne (bucket primary, order 0..n, Vorlagen-Folge): keine Regression.
**Implementierer:** (keine Rueckmeldung, Prueflauf ohne Fix-Loop; offene Punkte F001-F003 nicht blockierend)

## Herkunft der Vorbedingungen

Keine Vorbedingungen aus Fremdquellen: Tests und Sonden laufen gegen echte Funktionen (Stand, Nutzlast, Python-Orakel) im Worktree; Eingaben stammen aus den Fixtures der Spec bzw. eigenen Sonden (nach Lauf geloescht).

## Verdict
VERDICT: VERIFIED

Alle 6 ACs bewiesen, Haupttest 30/30, Regression 1415/1384 gruen, ADR/Doku-Tests gruen. 11 von 12 Mutationen rot, M8 aequivalent. F002 (Zuruecksetzen-Verdrahtung ungetestet, MEDIUM) und F001/F003 (LOW) sind Nachbesserungen ohne Fehler im Ist-Verhalten.

## Geprüfte Dateien

- sha256:ab8ac4f719d65d24686666a93e7a162adc05ba6432bc424abf9ecfa1e389b487  docs/adr/0109-reiterstruktur-wetter-zustellung.md
- sha256:7a8435016deb209720ccc5498af614823c8bc73f30425a48df7b015f98193ef2  frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte
- sha256:fea3932334aaf4c6f7bc7ef3f39915ffe5d5a56dba1cc05e3083b83045a29094  frontend/src/lib/components/shared/wetter-tab/ampelSchreiben.ts
- sha256:8aab14cbc2f2f97c1278bdf57cf515d6d9fd2d2fdb8bf3cb9e54a73beb3e3e0a  frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts

## Prüfbasis

- base: 9575747f1d462efd81f00120619b1464167abea2
- blob:e5df75d17c39680f1c895a7344a9efe75bba037e  docs/adr/0109-reiterstruktur-wetter-zustellung.md
- blob:aa542da9de20a0be55b935b58e1da65e1ddbda40  frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte
- blob:893ce65228ca67a294230601382ef5a3b744ca77  frontend/src/lib/components/shared/wetter-tab/ampelSchreiben.ts
- blob:9ab7b156acd5ac2b122d396c4f4d0d5d293d9a36  frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts
- fp:453f83d1de4bda00b970496a7776be53a30e84f31144bc62b1793c9f822753b5  docs/adr/0109-reiterstruktur-wetter-zustellung.md
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte
- fp:6b612aa3266a93157e97fed5af3f4411f7c076e723fb307b566dc9c3ee4bfc10  frontend/src/lib/components/shared/wetter-tab/ampelSchreiben.ts
- fp:0b2579939c0806617af301408873dc5a2dcaea5a2792ad9555eac0e2f8a322c9  frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts

## Geprüfte Dateien

- sha256:ab8ac4f719d65d24686666a93e7a162adc05ba6432bc424abf9ecfa1e389b487  docs/adr/0109-reiterstruktur-wetter-zustellung.md
- sha256:7a8435016deb209720ccc5498af614823c8bc73f30425a48df7b015f98193ef2  frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte
- sha256:fea3932334aaf4c6f7bc7ef3f39915ffe5d5a56dba1cc05e3083b83045a29094  frontend/src/lib/components/shared/wetter-tab/ampelSchreiben.ts
- sha256:b8376a262eb9a18671ab9307e37c2de70e0f3f1a3353a2e600d33b10f9e96af6  frontend/src/lib/components/shared/wetter-tab/wetterTabSpeicherung.ts
- sha256:8aab14cbc2f2f97c1278bdf57cf515d6d9fd2d2fdb8bf3cb9e54a73beb3e3e0a  frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts

## Prüfbasis

- base: 9575747f1d462efd81f00120619b1464167abea2
- blob:e5df75d17c39680f1c895a7344a9efe75bba037e  docs/adr/0109-reiterstruktur-wetter-zustellung.md
- blob:aa542da9de20a0be55b935b58e1da65e1ddbda40  frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte
- blob:893ce65228ca67a294230601382ef5a3b744ca77  frontend/src/lib/components/shared/wetter-tab/ampelSchreiben.ts
- blob:0a3ee680ceb7c8cc75986377c517a9f1d7576a73  frontend/src/lib/components/shared/wetter-tab/wetterTabSpeicherung.ts
- blob:9ab7b156acd5ac2b122d396c4f4d0d5d293d9a36  frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts
- fp:453f83d1de4bda00b970496a7776be53a30e84f31144bc62b1793c9f822753b5  docs/adr/0109-reiterstruktur-wetter-zustellung.md
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte
- fp:6b612aa3266a93157e97fed5af3f4411f7c076e723fb307b566dc9c3ee4bfc10  frontend/src/lib/components/shared/wetter-tab/ampelSchreiben.ts
- fp:93de6b7b93caa31b62e5a07a0f5aee4cba31286ae2f5a53c4ef9a9edba54ba6d  frontend/src/lib/components/shared/wetter-tab/wetterTabSpeicherung.ts
- fp:0b2579939c0806617af301408873dc5a2dcaea5a2792ad9555eac0e2f8a322c9  frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts
