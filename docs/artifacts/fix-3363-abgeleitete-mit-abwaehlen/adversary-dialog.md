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
**Adversary:** Mutation M1 (Kinder egal wo in der Auswahl entfernen, Vergleich unveraendert) in `wetterZustand.ts:203` ueberlebte alle Tests: nur Kinder VOR dem Elter waren getestet, kein Kind hinter anderen Eintraegen. Finding F001 (MEDIUM, edge_case, Code reference: frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts:203): AC-2 (einzeln umgezogenes Kind bleibt) ungeprueft fuer ein Kind NACH dem Elter. Mutation M2 (Vergleich leitet ab, `ABWAHL_MIT_KINDERN.vergleich`, Zeile 211) wurde gefangen (AC-4). Alte Funktion ohne Kinder (RED) wurde gefangen (AC-1, AC-3). Referenz-Fixture #2988: nur route|*|metrik_weg*/elter_weg* nachgezogen, vergleich- und alle anderen Faelle byte-gleich.
**Implementierer:** Test `minus_elter_laesst_kind_stehen_das_nicht_direkt_hinter_ihm_steht` ergaenzt; M1 faellt jetzt (rot), Original gruen. Zusaetzlich Verdrahtungstest `trip_minus_temperatur_nimmt_kinder_mit_verdrahtet` ueber den echten Reiter (`WetterTabInhalt.svelte` entfernen -> ohneMetrik mit context).

### Runde 2
**Adversary:** Grenzfaelle: Elter nicht in der Auswahl (indexOf -1, Schleife startet bei 0, `i > 0` verhindert Entfernen), Elter am Listenende (Schleife leer), leere Auswahl, zweiter Elter (gefuehlte Temperatur) mit eigenen Kindern, Kind eines anderen Elters direkt dahinter bleibt (nur Kinder dieses Elters in der Menge). Aufrufer: einziger Aufrufer ist `WetterTabInhalt.svelte:203`, reicht `context` durch; Default `route` bricht kein bestehendes Testaufruf (alle 1365 Tests gruen, 1 fremdes todo #3362). Mail-Seite: p5c-Fall prueft echte Python-Ausgabe (`pythonAusgabe`), Mail = [temperature_night, wind].
**Implementierer:** Keine weiteren Aenderungen noetig.

## Herkunft der Vorbedingungen

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict

Confirmation:
  AC: AC-1
  Code reference: frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts:219
  Evidence: ohneMetrik entfernt Elter plus lueckenlos nachfolgende Kinder; p5c-Test inkl. Python-Mail gruen
  Status: CONFIRMED

Confirmation:
  AC: AC-2
  Code reference: frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts:203
  Evidence: nur Kinder direkt hinter dem Elter; Kind davor und nicht-direkt-dahinter bleiben (zwei Tests, M1 gefangen)
  Status: CONFIRMED

Confirmation:
  AC: AC-3
  Code reference: frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts:203
  Evidence: DERIVED_METRIC_RULES enthaelt wind_chill-Kinder; Test minus_gefuehlte_temperatur_... gruen
  Status: CONFIRMED

Confirmation:
  AC: AC-4
  Code reference: frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts:211
  Evidence: vergleich: () => [] ; Test minus_elter_im_vergleich_... gruen, M2 gefangen
  Status: CONFIRMED

═══════════════════════════════════════
VERDICT: VERIFIED
═══════════════════════════════════════
The implementation withstood adversary testing.
Tests: 1365 passed, 0 failed, 1 todo (fremd, #3362)
Edge cases: All checked, none broken
Regressions: None found
Checklist: 4/4 points proven

## Geprüfte Dateien

- sha256:fa8dd3c60685ca78bd94615f62f6e7556e9d6d9a42be3c297c6417c40a92f396  frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts

## Prüfbasis

- base: f6b5152b0192c75794f2b5abed754f2d0e9fab59
- blob:e75b2ea4185357be4e828e42668c23a825ffb597  frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts
