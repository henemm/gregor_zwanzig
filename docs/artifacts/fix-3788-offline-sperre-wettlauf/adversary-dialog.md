# Adversary Dialog — fix-3788-offline-sperre-wettlauf
Spec: docs/specs/modules/fix_3788_offline_sperre_wettlauf.md
Datum: 2026-12-04 14:16

## Checkliste
- [x] **Input:** `gz-abruf-gelungen` trifft ein, waehrend `navigator.onLine === false`.
- [x] **Output:** `verbindung.offline` bleibt `true`; Probe laeuft weiter; Hinweis bleibt sichtbar.
- [x] **Side effects:** keine; nach `onLine === true` entsperrt der naechste gelungene Abruf bzw. die Probe wie bisher.
- [x] **AC-1:** Given das Geraet meldet offline (`navigator.onLine` ist false) und die App ist gesperrt / When danach eine verspaetete Erfolgsmeldung eines Abrufs eintrifft / Then bleibt die App gesperrt und die Probe laeuft weiter
- [x] **AC-2:** Given das Geraet meldet online (`navigator.onLine` ist true) und die App ist gesperrt / When ein Abruf gelingt / Then wird die App entsperrt wie bisher
- [x] **AC-3:** Given die App ist bei gemeldetem Offline gesperrt und das Geraet meldet danach wieder online / When die Probe oder der naechste Abruf gelingt / Then wird die App entsperrt
- [x] **AC-4:** Given eine live geladene Trip-Seite mit einer noch unbeantworteten Lade-Anfrage / When das Netz wegfaellt und die Antwort erst danach eintrifft / Then bleibt die Seite gesperrt, der Hinweis ist sichtbar und es ging kein Schreibversuch raus

## Dialog

### Runde 1
**Adversary:**
Tests: 14 passed, 0 failed (verbindungWettlauf, verbindungProbe, verbindungProbeStartOffline; Output in adversary-test-output.txt).

Confirmation: Input/Output/Side effects, AC-1, AC-2, AC-3
  Code reference: frontend/src/lib/stores/verbindung.svelte.ts:112
  Evidence: Guard `navigator.onLine === false` => return vor `offline = false` und `#probeAbgleichen()`; Sperre und Probe bleiben. Bei onLine true unveraendert Entsperren + Probe-Stopp (Zeilen 113-114). AC-3: Probe (Zeile 75/82) laeuft weiter und entsperrt nach onLine=true; online-Ereignis allein entsperrt nicht (Kopfkommentar). Unit-Tests belegen jeden Punkt.

Confirmation: AC-4
  Code reference: frontend/src/lib/stores/verbindung.svelte.ts:112
  Evidence: E2E AC-11 strukturell deterministisch: Antwort von /api/next-briefings (laeuft ueber api.ts) wird MIT Netz per route.fetch geholt und zurueckgehalten; Test wartet auf Eintreffen, schaltet setOffline(true), wartet auf Sperre, gibt dann frei, wartet per Zaehler auf gz-abruf-gelungen im Store, prueft stabilen Zustand (kein Retry bis gruen), Schreibmitschnitt leer. Ohne Fix wuerde das Ereignis offline=false setzen und kebab enabled => rot. Nachweis lauffaehig erst in CI e2e und /e2e-verify (lokal Vite-Proxy auf Staging): NACHWEIS FOLGT.

Mutations-Gegenprobe (Sicherungskopie im Scratchpad, Rueckkopie per diff identisch):
- M1 Guard entfernt: 3 rot (AC-1 beide Tests + StartOffline).
- M2 Guard invertiert (onLine === true): StartOffline rot, Lauf hing danach (Probe laeuft endlos) => gefangen.
- M4 Guard setzt offline=false: 3 rot.
- M3 Guard mit `#probeAbgleichen()` vor return: 14 gruen. Aequivalente Mutation (offline bleibt true => Abgleichen aendert nichts), kein Finding.

Edge cases: onLine undefined (SSR/Test) => Guard greift nicht, altes Verhalten; Gerät meldet dauerhaft offline => bleibt gesperrt (Known Limitation, deckt sich mit starte() Zeile 100). Seite versteckt waehrend online-Rueckkehr: Probe startet bei visibilitychange (Zeile 117).
**Implementierer:** (Tech-Lead-Entscheidung StartOffline-Test s. Runde 2)

### Runde 2
**Adversary:**
Pruefung der Absicht von #2361 F004 (Probe laeuft beim Start offline ohne weiteres Ereignis an, App entsperrt nach Rueckkehr der Verbindung von selbst): Der angepasste Test prueft weiterhin, dass die Probe ohne Ereignis anlaeuft (health >= 1), setzt dann onLine=true OHNE jedes Ereignis und verlangt Entsperren durch die naechste Probe plus Stopp der Probe. Selbsttaetiges Entsperren bleibt also erhalten; nur die Bedingung (Geraet meldet online) ist neu und mit Spec Known Limitations und Store-Kopfkommentar vereinbar. Mutation M1 laesst genau diesen Test rot werden => er bewacht die neue Zusicherung. Kein Finding. Restrisiko (LOW, kein Finding): Test setzt onLine ohne online-Event; im Browser feuert das Ereignis, der Store ignoriert es ohnehin, Verhalten identisch.
**Implementierer:** Keine Aenderung noetig.

## Herkunft der Vorbedingungen

Vorbedingungen (navigator.onLine, Store-Zustand) werden im Unit-Test vom Test selbst hergestellt; E2E-Vorbedingung (zurueckgehaltene Antwort) vom Test per page.route, nicht vom Produktivcode.

## Verdict

VERDICT: VERIFIED
Begruendung: 14/14 Unit-Tests gruen, Guard-Mutationen (entfernen, invertieren, Wirkung ersetzen) werden gefangen, einzige ueberlebende Mutation ist aequivalent. AC-4 (E2E) strukturell deterministisch, Nachweis folgt in CI/Staging.

## Geprüfte Dateien

- sha256:a50dd02b5518447c9c7ee4a5fc89ecb1f513c538f1f00a4333e2aa3d67121321  frontend/src/lib/stores/verbindung.svelte.ts

## Prüfbasis

- base: 0c94de18a0d4fdca2ca870eb3cda38409fb9ef50
- blob:4d6b5242f62fbc461b3102a4836e30c5b88d25ea  frontend/src/lib/stores/verbindung.svelte.ts
- fp:8a454fe29431469e071630857b4b4146c4afdc5578f63fb209a63337968e3e58  frontend/src/lib/stores/verbindung.svelte.ts
