# Adversary-Dialog (Mac) fix-3378-stempel-nach-nachladen

Lauf: 3 Testdateien, 92 pass / 0 fail. Mutationen per String-Ersetzung, Sicherung im Scratchpad, danach cmp IDENTISCH, git diff der Quelle unveraendert.

| Mutation | Ergebnis |
|---|---|
| M1 GET-Fehler: Ruecklage entfernt (wetterTabSpeicherung.ts) | gefangen (1 rot) |
| M2 Aufloesungs-Fehler: Ruecklage entfernt | gefangen (33 rot) |
| M3 retryConflict-catch: Ruecklage entfernt | gefangen (1 rot) |
| M4 retryConflict-Teilfehler: Ruecklage entfernt | gefangen (2 rot) |
| M5 Platzhalter leerer String | gefangen (1 rot) |
| M6 kein Stempel => nichts tun | gefangen (1 rot) |
| M7 loeschen statt zuruecklegen | gefangen (42 rot) |
| M8 legeStempelZurueck ohne bumpVersion (direktes Map.set) | NICHT gefangen (LOW F001) |
| M10 Stempel erst nach dem GET gelesen | gefangen (34 rot) |
| M11 stempelVorGet in retryConflict entfernt | gefangen (9 rot) |
| M12 Teilfehler: aktueller statt Vor-GET-Stempel | gefangen (2 rot) |
| M13 catch: aktueller statt Vor-GET-Stempel | gefangen (1 rot) |
| M14 Aufloesung: aktueller statt Vor-GET-Stempel | gefangen (33 rot) |

Findings
- F001 LOW (edge_case): etagRegistry.ts:253 legeStempelZurueck nutzt setKnownEtag (bumpVersion). Test fuer den Versionszaehler fehlt (M8 gruen): ein spaet eintreffender, nicht serialisierter Lesevorgang koennte nach der Ruecklage den Stempel wieder ueberschreiben. Heutige Pfade sind serialisiert, kein Nutzerfehler nachweisbar.
- F002 INFO: Ruecklage ueberschreibt unbedingt, auch einen inzwischen von parallelem Speichern gesetzten neueren Stempel. Folge: hoechstens ein unnoetiges 412 (sichere Richtung), kein Datenverlust. nachKonfliktLaden laeuft in der Hub-Schlange (enqueueHubWrite), retryConflict mit Zustand saving; Fenster klein. Gleiches Verhalten wie vor #3378 (Altcode setzte ebenfalls bedingungslos).
- F003 INFO: refreshResourceEtagMitTrip (api.ts:362) hat genau einen Aufrufer, retryConflict (saveStatusStore:351). Dort ist die Ruecklage gesetzt (AC-2). Keine weitere Luecke; refreshResourceEtag (void, api.ts:351) hat ausserhalb von Tests keinen Aufrufer.

Wirkungsort: die Tests pruefen Folge-PUT gegen den Fake-Server (412), nicht nur die Registry.
Hinweis: .claude/gate-events.jsonl ist unversioniert, stammt vom Hook, nicht von mir.

VERDICT: VERIFIED

## F001 geschlossen (2026-12-02T11:32:22Z)

Neuer Test in frontend/src/lib/__tests__/etagRegistryStempelZurueck3378.test.ts (zwei Faelle: Stempel vor dem GET vorhanden / Platzhalter):
Version vor legeStempelZurueck merken, Ruecklage, dann erwarten (a) etagVersion gestiegen, (b) ein spaeter Leser mit der alten
Version (setKnownEtagIfUnchanged) wird abgewiesen, (c) der zurueckgelegte Stempel bleibt stehen. Echte Registry, kein Mock.

Mutationsbeleg M8 (String-Ersetzung, Sicherungskopie im Scratchpad, kein git checkout/stash/reset):
- vorher:  `setKnownEtag(tripId, stempelVorGet ?? KEIN_STEMPEL_PLATZHALTER);`
- mutiert: `knownEtags.set(tripId, stempelVorGet ?? KEIN_STEMPEL_PLATZHALTER);` (ohne bumpVersion)
- Ergebnis: exit=1, 2 rot / 2 gruen
  ✖ Ruecklage erhoeht den Versionszaehler, spaeter Leser kann nicht ueberschreiben: mit Stempel vor dem GET (0.617667ms)
  ✖ Ruecklage erhoeht den Versionszaehler, spaeter Leser kann nicht ueberschreiben: ohne Stempel vor dem GET (Platzhalter) (0.064292ms)
- Wiederherstellung: Sicherungskopie zurueckkopiert, `cmp` identisch.

Gruenlauf danach (3 Dateien): 94 Tests, 94 pass, 0 fail (test-green-mac.txt).
M8 jetzt: gefangen (2 rot). F001: geschlossen.
