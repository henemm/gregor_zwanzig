# Adversary Dialog — fix-3363-abgeleitete-mit-abwaehlen
Spec: docs/specs/bugfix/bug_3363_abgeleitete_mit_abwaehlen.md
Datum: 2026-11-30 21:24

## Checkliste
- [x] **AC-1:** Given ein Trip mit Temperatur, Nacht-Tiefst, Tagestief und Tageshoch in der Auswahl, When der Nutzer „−" an Temperatur drückt, Then stehen Tagestief und Tageshoch (mitgelaufen) weder in der Auswahl noch in der Mail.
- [x] **AC-2:** Given ein Trip, in dem Nacht-Tiefst einzeln vor der Temperatur steht, When der Nutzer „−" an Temperatur drückt, Then bleibt Nacht-Tiefst in Auswahl und Mail stehen.
- [x] **AC-3:** Given ein Trip mit gefühlter Temperatur und ihren abgeleiteten Größen, When der Nutzer „−" an gefühlter Temperatur drückt, Then gehen die mitgelaufenen abgeleiteten Größen mit, einzeln umgezogene bleiben.
- [x] **AC-4:** Given ein Orts-Vergleich mit Temperatur in der Auswahl, When der Nutzer „−" an Temperatur drückt, Then wird nur die Temperatur entfernt und keine andere Größe.

## Dialog

### Runde 1
**Adversary (unabhaengig):** Tests (alle 28 Dateien unter shared/wetter-tab/__tests__): 1367 pass, 0 fail, 1 todo (fremd, #3362). Mutationen per String-Ersetzung, Sicherung im Scratchpad, danach per diff identisch wiederhergestellt: M1 route-Mitnahme auf `() => []` -> gefangen (p5c Faelle 10-12, Verdrahtungstest, Zaehler-Referenz). M2 vergleich leitet Kinder mit -> gefangen (Fall 13). M4 Adjazenz entfernt (Kinder egal wo) -> gefangen. M5 Mitnahme ganz entfernt -> gefangen. **M3: `WetterTabInhalt.svelte:203` ohne `context` (`Z.ohneMetrik(stand!, id)`) -> ALLE Tests gruen, Mutation ueberlebt.** Der einzige Verdrahtungstest laeuft nur fuer `route`; der Default `context = 'route'` in `wetterZustand.ts:218` laesst das Vergessen des Kontexts im Orts-Vergleich still durchrutschen. Genau die Frage "an der Stelle geprueft, wo es WIRKT": AC-4 ist nur an der Funktion, nicht am Reiter geprueft.
Fixture: 23/23 Zeilen geaendert; 22 Faelle route|*|metrik_weg*/elter_weg* (Zaehler 1 -> 4, Speicher-Nutzlast mit vier abgewaehlten Eintraegen) plus der `_quelle`-Text, der die Ausnahme #3363 ausdruecklich benennt. vergleich-Faelle und alle anderen route-Faelle unveraendert. Fachlich folgerichtig (erste Auswahl ist temperature, Kinder laufen jetzt mit; Zaehler zaehlt vier Abweichungen). Einschraenkung: die neuen Sollwerte stammen aus dem neuen Code (Spiegelrisiko); unabhaengig abgesichert ist nur der Python-Mail-Weg in `minus_elter_nimmt_mitgelaufene_kinder_mit` (echte Python-Ausgabe, Mail = temperature_night, wind) - das ist belastbar. Die Ausnahme von der Regel "nie nacherzeugen" ist dokumentiert und auf die betroffenen Faelle begrenzt.
**Implementierer:** offen (F001). **Adversary schliesst F001 selbst:** Test `vergleich_minus_temperatur_nimmt_nur_temperatur_verdrahtet` in p5c_ableitung_hub_orte_ausgabe.test.ts (Kontext vergleich, Tagestief direkt hinter Temperatur, entfernen, Tagestief und wind bleiben). Erster Entwurf (Tagestief VOR Temperatur) liess M3 ueberleben; nach Umstellung auf Adjazenz: M3 rot, Original gruen (29 pass). M1/M2/M4/M5 erneut gefangen.

### Runde 2
**Adversary:** Grenzfaelle gelesen: Elter nicht in der Auswahl (`indexOf` = -1, Start bei 0, `i > 0` verhindert Entfernen), Elter am Ende, leere Auswahl, zweiter Elter (gefuehlte Temperatur), Kind eines anderen Elters direkt dahinter bleibt. Einziger Produktivaufrufer ist `WetterTabInhalt.svelte:203`. Kein Zwei-Nutzer-Bezug (reine Zustandsfunktion ohne Daten-Endpoint, user_id nicht beruehrt). Restrisiko: Adjazenz-Heuristik statt Bucket-Semantik aus #2454 - ein Kind, das nach Elter-Verschiebung zufaellig direkt hinter dem Elter landet, geht mit; vertretbar, nicht als Finding.
**Adversary:** Weitere Luecken gesucht (Gefuehlte Temperatur im Vergleich, Elter-Reihenfolge Kinder vertauscht: durch Set abgedeckt, M4/M5 fangen); keine offen.

## Herkunft der Vorbedingungen

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict

Finding:
  ID: F001
  Severity: MEDIUM
  Category: edge_case
  Code reference: frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte:203
  Description: Mutation ohne context-Durchreichung ueberlebte; Verdrahtungstest deckte nur route. BEHOBEN durch Test vergleich_minus_temperatur_nimmt_nur_temperatur_verdrahtet (M3 jetzt rot).
  Spec requirement: AC-4 - Orts-Vergleich entfernt bei "-" nur die Temperatur.
  Conflict: war nur auf Funktionsebene geprueft.
  Remediation: umgesetzt (frontend/src/lib/components/shared/wetter-tab/__tests__/p5c_ableitung_hub_orte_ausgabe.test.ts).

Confirmation:
  AC: AC-1
  Code reference: frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts:219
  Evidence: Elter plus lueckenlos nachfolgende Kinder entfernt; Python-Mail-Test gruen; M1, M5 gefangen
  Status: CONFIRMED

Confirmation:
  AC: AC-2
  Code reference: frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts:203
  Evidence: nur Kinder direkt hinter dem Elter; M4 gefangen
  Status: CONFIRMED

Confirmation:
  AC: AC-3
  Code reference: frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts:203
  Evidence: wind_chill-Kinder in DERIVED_METRIC_RULES; Test gruen
  Status: CONFIRMED

Confirmation:
  AC: AC-4
  Code reference: frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte:203
  Evidence: Funktionsebene (M2 gefangen) und Reiter-Verdrahtung (M3 gefangen)
  Status: CONFIRMED

═══════════════════════════════════════
VERDICT: VERIFIED
═══════════════════════════════════════
The implementation withstood adversary testing.
Tests: 1368 passed, 0 failed, 1 todo (fremd, #3362)
Edge cases: All checked, none broken
Regressions: None found
Checklist: 4/4 points proven

## Geprüfte Dateien

- sha256:24a53d24fa202f0421a5e8a793d2df03dbc624052d57f8f4aefd9aa528532e32  frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte
- sha256:fa8dd3c60685ca78bd94615f62f6e7556e9d6d9a42be3c297c6417c40a92f396  frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts

## Prüfbasis

- base: f6b5152b0192c75794f2b5abed754f2d0e9fab59
- blob:3b0206a71cfe3e33258c40572f31dce274a1063f  frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte
- blob:e75b2ea4185357be4e828e42668c23a825ffb597  frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts

## Geprüfte Dateien

- sha256:24a53d24fa202f0421a5e8a793d2df03dbc624052d57f8f4aefd9aa528532e32  frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte
- sha256:fa8dd3c60685ca78bd94615f62f6e7556e9d6d9a42be3c297c6417c40a92f396  frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts

## Prüfbasis

- base: f6b5152b0192c75794f2b5abed754f2d0e9fab59
- blob:3b0206a71cfe3e33258c40572f31dce274a1063f  frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte
- blob:e75b2ea4185357be4e828e42668c23a825ffb597  frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts
