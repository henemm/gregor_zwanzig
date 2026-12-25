# Adversary Dialog — refactor-3969-alarme-baustein-loeschen
Spec: docs/specs/modules/rework_3969_alarme_baustein_loeschen.md
Datum: 2026-12-25 01:10

## Checkliste
- [x] **Input:** unverändert
- [x] **Output:** unverändert, gleiche Seiten und gleiche Speicheraufträge
- [x] **Side effects:** keine
- [x] **AC-1:** Given der alte Alarme-Baustein ohne Aufrufer / When der Code nach der Änderung geprüft wird / Then existiert keine der 19 Dateien mehr, kein Code verweist auf sie, und die Liste der bekannten ungenutzten Dateien ist leer mit Obergrenze 0.
- [x] **AC-2:** Given ein neuer Trip und neue Orte, einmal ohne jede Änderung und einmal mit geänderten Alarm-Kanälen, Dringlichkeiten, Stillen Stunden, Mindest-Ruhezeit und amtlichen Warnungen / When gespeichert wird / Then ist der Speicherauftrag feldgleich mit dem Stand vor der Löschung, auch das leere Feld für Alarmstufen beim Trip.
- [x] **AC-3:** Given ein bestehender Trip, an dem in zwei Reitern Änderungen offen sind / When ein Speicherkonflikt auftritt, der Nutzer erneut speichert, den Reiter wechselt oder die Seite verlässt / Then geht keine Eingabe verloren und kein Reiter überschreibt fremde Felder, nachgewiesen über die Reiter Wetter und Zustellung, die es heute gibt.
- [x] **AC-4:** Given ein Test des alten Bausteins, der nebenbei noch lebendes Verhalten absichert (Name der Alarm-Vorlage, Mindest-Ruhezeit, Ortszeit der Stillen Stunden, Kurzstil-Hinweis, Sperre für Premium-SMS, Vorgabe amtlicher Warnungen) / When er gelöscht wird / Then prüft ein Test an der lebenden Stelle dasselbe Verhalten weiter.
- [x] **AC-5:** Given Deutsch oder Englisch als Sprache / When ein Nutzer Anlegen und Bearbeiten von Trip und Orten durchgeht / Then erscheinen alle Texte wie zuvor ohne fehlende oder rohe Textschlüssel, und die Kataloge enthalten keinen Text mehr, den nur der alte Baustein benutzte. — Katalog-Teil bewiesen; der Durchlauf in beiden Sprachen ist HIER NICHT bewiesen und folgt nach Merge auf Staging.
- [x] **AC-6:** Given zwei verschiedene Nutzer mit je einem Trip und Orten auf Staging / When jeder in Wetter und Zustellung eine Alarm-Einstellung ändert und neu lädt / Then stehen die eigenen Werte unverändert da und keiner sieht Werte des anderen. — HIER NICHT bewiesen: laut Spec Durchlauf auf Staging mit zwei Prüfkonten, folgt nach Merge und vor dem Deploy.

## Dialog

### Runde 1
**Adversary:** | Punkt | Beweis | Stand |
|---|---|---|
| Input/Output/Side effects unverändert | Diff der lebenden Dateien unter frontend/src ohne Kommentare: nur entfernte Exporte, Umbenennung alarmeCatalog zu metrikKatalog, in tripNewLogic `metricLevels: {}` statt Zustandsfeld und Wegfall von `baueDiff({}, undefined)` (leerer Diff wurde nie gesendet). Anlege-Referenz grün auf Basis und HEAD | PROVEN für Anlegen; Bearbeiten über Mehrreiter-Tests und unveränderte Speicherdateien |
| AC-1 | 19 Produktionsdateien gelöscht; Wächter und Lösch-Nachweis im Lauf grün; svelte-check HEAD 27 Fehler, Basis 29, keine neuen | PROVEN |
| AC-2 | Basis-Quellcode mit HEAD-Tests (git archive ins Scratchpad): 594/594 grün, darunter anlege_auftraege_unveraendert_3969. Die Referenz beschreibt also das Verhalten vor der Löschung. Commit der Referenz (43546c0e7) liegt vor dem Lösch-Commit | PROVEN |
| AC-3 | 34 Testdateien nutzen den Prüfstand, grün auf Basis und HEAD; Mutationen M10 bis M21 alle gefangen | PROVEN |
| AC-4 | je Verhalten Test an lebender Stelle, Mutationen M31 bis M42 gefangen; Einschränkung F003 | PROVEN mit Anmerkung |
| AC-5 Katalog | je Sprache 84 Schlüssel entfernt, DE/EN gleich, kein geänderter oder neuer Text; kein entfernter Schlüssel im Quelltext benutzt; dynamische Präfixe (alarm_ab.stufe u.a.) verlieren keinen Schlüssel | PROVEN |
| AC-5 Staging-Durchlauf, AC-6 | nach Merge auf Staging | nach Merge auf Staging |

Läufe:
- `npm test -- <65 geänderte Testdateien>`: 1207 bestanden, 0 rot.
- `npm test -- <533 Dateien: components, stores und geänderte>`: 7897 bestanden, 0 rot.
- `uv run pytest` mit den 6 geänderten Python-Testdateien: grün (1 Skip: Live-Test ohne Zugangsdaten).
- `uv run pytest` Golden-Freigabe, Ortszeit der Stillen Stunden, Katalog- und Ableitungs-Wächter: 19 bestanden.

Weitere Prüfungen:
- tests/unit/test_e2e_positivliste_ratschen_bindung.py: Mindestzahl 20 auf 17 entspricht den 3 Bildschirmfotos der entfallenen Klickpfade in feat-1745-a (nicht auf der CI-Liste). Keine Aufweichung der Prüflogik.
- CI-Liste: gelöschte Spezifikationen standen nicht darauf; begriff-erklaerung und hub-save-chip listen vor und nach der Änderung zusammen 30 Fälle, Schwellen bleiben gültig.
- Verbliebene e2e-Nennungen entfallener Testids sind ausschließlich Verneinungen (Anzahl 0) oder Kommentare.
- elementliste.json: 2998 IDs gleich in Reihenfolge; 112 Schlüsselzuordnungen und zweimal EN "Maximum" zu "maximum" geändert. Die neue Prüfsumme passt dazu. Skript-Bedingung `allgemein.i18n_key &&` ist die einzige Logikänderung.

**Implementierer:** Keine Korrektur nötig; Lücken der ersten Runde an Runde 2 gegeben.

### Runde 2
**Adversary:** 1. Umgestellter Prüfstand: "Sendet alle Felder" wurde zu "jede Alarm-Geste sendet exakt ihr Feld" (strenger, entspricht zustellungSpeicherung.ts:61-82). PX3 nutzt statt der Ruhezeit die Premium-SMS-Dringlichkeit als Fremdwert; das ist nötig, weil der lebende Reiter nur geänderte Objekte sendet, und M16/M17 werden gefangen. Kein abgeschwächter Speicherschutz gefunden.
2. Der Prüfstand ruft Handler direkt auf und reicht den Rückkanal selbst an KanalTabelle/StilleStunden. Deshalb Verfälschungen an der Verdrahtung im Markup (N01 bis N07): N01, N02, N05 gefangen; N03, N04, N06, N07 nicht (F001).
3. M38 bis M40 blieben im gezielten Satz grün und wurden erst vom breiten Satz gefangen: vorhandene Tests, keine Lücke.
4. Herkunft der Lücken N03/N04/N06/N07: die betroffenen Produktionsdateien sind im Diff unverändert, und kein gelöschter Test nannte KanalTabelle, WetterTabInhalt, MetrikZeile oder ZustellungTab.svelte. Die Lücken bestanden also schon auf der Basis (statisch belegt, Verfälschung auf der Basis nicht erneut ausgeführt).
5. M30: die Lücke entstand durch die Löschung (alertMetricLevelRowTitleRender prüfte die Reihenfolge direkt), hat aber keine Wirkung (F002).

**Implementierer (Tech Lead):** F001 bestand vor der Löschung und wird Folge-Issue; F002 ohne Wirkung, geht mit ins Folge-Issue; F003 wird im Lieferbericht richtig benannt; F004 wird im Staging-Durchlauf zu AC-6 mitgeprüft.

## Mutationstabelle

String-Ersetzung mit Sicherungskopie im Scratchpad, danach per Kopie zurück und bytegleich geprüft (alle "restored True").
Pfade relativ zu frontend/src/lib/.

| ID | Datei:Zeile | Verfälschung | Rot geworden |
|---|---|---|---|
| M01 | components/trip-new/tripNewLogic.ts:310 | leeres metric_alert_levels weg | anlege_auftraege trip_ohne/mit; "reist weiter als leeres Objekt" |
| M02 | tripNewLogic.ts:305 | Ruhezeit undefined | anlege_auftraege trip_mit; AC-5 Zusatz |
| M03 | tripNewLogic.ts:309 | Dringlichkeiten weg | anlege_auftraege; Kanal-Schwellen |
| M04 | tripNewLogic.ts:306 | quietFrom = quietTo | anlege_auftraege; AC-5 Zusatz |
| M05 | tripNewLogic.ts:304 | Warnungen fest true | anlege_auftraege trip_mit |
| M06 | components/compare/compareEditorSave.ts:399 | Alarm-Kanäle fest Vorgabe | anlege_auftraege orte_mit; #3962 AC-4; #2518 |
| M07 | compareEditorSave.ts:404 | Warnungen fest true | anlege_auftraege orte_mit; F-A1 |
| M08 | compareEditorSave.ts:428 | Dringlichkeiten weg | anlege_auftraege orte_mit; #3962 AC-4 |
| M10 | stores/saveStatusStore.svelte.ts:265 | 412 nur Fehler statt Konflikt | 53 Tests, u.a. Unload-Flush bei Konflikt |
| M11 | saveStatusStore:373 | erneutes Speichern nur erster Eintrag | 14, u.a. Kopf+Zustellung Retry |
| M12 | saveStatusStore:443 | Verlassen ohne keepalive/init | 15, Reiter B Verlassen bei Konflikt |
| M13 | saveStatusStore:366 | Retry-GET ohne ausstehende Eingaben | F001/AC-19; F201 |
| M14 | saveStatusStore:326 | neuester Rumpf ersetzt nicht | "neueste Wert gewinnt"; F201 Wetter |
| M15 | saveStatusStore:423 | fremder Besitzer wird verdrängt | 26, "beide Eingaben stehen auf dem Server" |
| M16 | saveStatusStore:383 | Stempel vor GET nicht zurück | 4 |
| M17 | components/shared/zustellung-tab/zustellungSpeicherung.ts:65 | Dringlichkeit immer senden | 29 |
| M18 | zustellungSpeicherung:177 | Basis vor PUT fortgeschrieben | 26 |
| M19 | zustellungSpeicherung:176 | Nutzlast nicht gemerkt | 6 |
| M20 | zustellungSpeicherung:196 | Teil alarme unter Besitzer versand | 2 |
| M21 | components/shared/tripSpeicherung.ts:153 | Wetter-PUT beim Entladen nicht abgewartet | 1 |
| M30 | components/alerts-tab/alarmAbAnzeige.ts:23 | Rangfolge template/presetName getauscht | KEINER (auch breit), siehe F002 |
| M31 | alarmAbAnzeige.ts:26 | Profil-Abbildung weg | 1 (vorlageName) |
| M32 | zustellungModell.ts:23 | Mindest-Ruhezeit 1 statt 15 | 14/1 nicht gemeldet; Goldens |
| M33 | organisms/zustellung-tab/StilleStunden.svelte:31 | ungültige Eingabe nicht zurückgesetzt | AC-4 Ruhezeit |
| M34 | StilleStunden.svelte:42 | Unterzeile weg | AC-4 Stille Stunden de/en |
| M35 | organisms/wetter-tab/WasStehtWoKarte.svelte:321 | Kurzstil-Hinweis leer | Kurzstil-Hinweis route/vergleich |
| M36 | shared/alarme-tab/premiumSmsAlarmGate.ts:47 | Tarif-Sperre aus | AC-4 Premium-Sperre |
| M37 | premiumSmsAlarmGate.ts:45 | unbekannter Tarif entsperrt | AC-4 Tarif unbekannt |
| M38 | shared/wetter-tab/amtlicheWarnungen.ts:29 | Briefing-Vorgabe aus | 14, AC-20 (nur breit) |
| M39 | amtlicheWarnungen.ts:34 | Altfeld-Vorgabe aus | 15, AC-20 und E4 (nur breit) |
| M40 | compare/compareHubHydration.ts:95 | Hydration-Vorgabe false | 2, AC-29 (nur breit) |
| M41 | compare/compareEditorSave.ts:544 | Neuanlage Warnungen aus | p11; AC-3 Alarm-Standard |
| M42 | trip-new/tripNewLogic.ts:179 | Trip-Neuanlage Warnungen aus | anlege_auftraege; AC-3 |
| N01 | shared/zustellung-tab/ZustellungTab.svelte:112 | KanalTabelle ohne Rückkanal | 23 |
| N02 | ZustellungTab.svelte:113 | StilleStunden ohne Rückkanal | #3020 G18 |
| N03 | organisms/zustellung-tab/KanalTabelle.svelte:117 | Alarm-Schalter ohne Wirkung | KEINER |
| N04 | KanalTabelle.svelte:129 | Dringlichkeits-Wahl ohne Wirkung | KEINER |
| N05 | StilleStunden.svelte:68 | Ruhezeit-Eingabe ohne Wirkung | AC-4 "15 getippt" |
| N06 | organisms/wetter-tab/WetterTabInhalt.svelte:350 | "Alarm ab" je Zeile ohne Wirkung | KEINER |
| N07 | StilleStunden.svelte:53 | Stille-Stunden-Schalter ohne Wirkung | KEINER |

M01 bis M42 liefen gegen die geänderten Testdateien und die Prüfstand-Nutzer, die Überlebenden M30/M38/M39/M40 zusätzlich gegen den breiten Satz. N01 bis N07 liefen gegen diesen Satz plus Dateien zu Zustellung, Wetter, trip-new und compare-new, nicht gegen den breiten Satz.

## Befunde

### F001
- Severity: MEDIUM (schon vor der Löschung vorhanden, nicht blockierend)
- Category: edge_case
Code reference: frontend/src/lib/components/organisms/zustellung-tab/KanalTabelle.svelte:117
- Description: Vier Bedienelemente (Alarm-Schalter Z.117, Dringlichkeit Z.129, "Alarm ab" WetterTabInhalt.svelte:350, Stille-Stunden-Schalter StilleStunden.svelte:53) lassen sich wirkungslos verdrahten, ohne dass ein gezielt ausgeführter Kern-Test rot wird.
- Evidence: N03, N04, N06, N07. Browser-Tests (nicht ausgeführt) können sie teilweise fangen.
- Spec requirement: AC-3 (Nachweis über die Reiter Wetter und Zustellung). Der Speicherweg selbst ist gedeckt, die Geste am Bedienelement nicht.
- Remediation: je Element ein Test, der den im Markup hängenden Handler auswertet (Muster AC-4 Mindest-Ruhezeit), als Folge-Issue.

### F002
- Severity: LOW
- Category: anti_pattern
Code reference: frontend/src/lib/components/alerts-tab/alarmAbAnzeige.ts:17
- Description: `vorlageIdFuer` behält den Parameter `presetName`; der einzige Aufrufer (vorlageName.ts:47) übergibt immer `undefined`. Die früher direkt geprüfte Rangfolge ist ungeprüft (M30).
- Spec requirement: Scope "gekürzt" / AC-4
- Remediation: Parameter entfernen oder Kommentar; kein Nutzereffekt.

### F003
- Severity: LOW
- Category: spec_violation (Wortlaut, nicht Verhalten)
Code reference: frontend/src/lib/components/organisms/zustellung-tab/StilleStunden.svelte:42
- Description: Der gelöschte Test zur Ortszeit prüfte den Text "Ortszeit der Trip / des ersten Orts". Die lebende Karte nennt keine Zone; der als Ersatz benannte neue Test prüft "kommen mit dem nächsten Morgen-Briefing", also etwas anderes.
- Evidence: kein "Ortszeit" in den Katalogen; Datei unverändert. Die Auswertung in Ortszeit ist serverseitig durch tests/tdd/test_alert_quiet_hours_localtime.py gedeckt (ausgeführt, grün).
- Spec requirement: AC-4
- Remediation: Zuordnung im Lieferbericht so benennen. Ob der Zonenhinweis (seit dem Umbau auf den Reiter Zustellung nicht mehr sichtbar) zurück soll, ist eine eigene Produktfrage.

### F004
- Severity: MEDIUM (Restrisiko, nicht blockierend)
- Category: edge_case
Code reference: frontend/e2e/feat-1745-a-alarm-premium-sms.spec.ts:3
- Description: Die drei Klickpfade "Premium-SMS-Haken überlebt Speichern und Neuladen" sind entfallen (sie klickten im toten Baustein); der Kopfkommentar verweist auf die s3b2795-Specs. Dass diese den Premium-SMS-Alarmschalter anklicken, habe ich nicht belegt gefunden.
- Spec requirement: AC-4 / AC-6
- Remediation: im Staging-Durchlauf für AC-6 auch den Premium-SMS-Alarmschalter schalten und neu laden.

## Belege je Datei

Code reference: frontend/src/lib/components/alerts-tab/alarmAbAnzeige.ts:17
nur `vorlageIdFuer` samt Tabelle bleibt; einziger Nutzer vorlageName.ts.
Code reference: frontend/src/lib/components/compare/alarmePropsAus.ts:22
nur `reconstructCompareAlertChannels` bleibt.
Code reference: frontend/src/lib/components/compare/compareEditorSave.ts:399
nur Kommentar geändert; Verhalten durch M06 bis M08, M41 bewacht.
Code reference: frontend/src/lib/components/compare/compareHubHydration.ts:95
nur Kommentare; Vorgabe durch M40 bewacht.
Code reference: frontend/src/lib/components/shared/alarme-tab/aboVorlageId.svelte.ts:17
nur Kommentar.
Code reference: frontend/src/lib/components/shared/alarme-tab/alarmeDeliveryPayload.ts:83
nur Kommentare; Trip-Anlegen nutzt ihn weiter.
Code reference: frontend/src/lib/components/shared/alarme-tab/alertChannelState.ts:19
`ChannelKind` aus dem Zustandstyp abgeleitet, ungenutzte Exporte weg.
Code reference: frontend/src/lib/components/shared/alarme-tab/alertMetricChannels.ts:21
`baueDiff` bleibt, Kanal-Schlüssel-Lader und Hinweise weg.
Code reference: frontend/src/lib/components/shared/alarme-tab/premiumSmsAlarmGate.ts:41
nur Kommentar; M36, M37 gefangen.
Code reference: frontend/src/lib/components/shared/alarme-tab/tripChannelReconstruction.ts:18
nur Kommentar.
Code reference: frontend/src/lib/components/shared/alarmeVergleichSpeicherung.ts:303
nur Kommentare; Datei bleibt (Spec "Nicht dabei"), Brücke durch neuen Frische-Test geprüft.
Code reference: frontend/src/lib/components/shared/infoboxKeys.ts:11
Abschnitt `alarme` und Begriff-Schlüssel entfernt.
Code reference: frontend/src/lib/components/shared/layout-tab/ltChannels.ts:18
nur Kommentar.
Code reference: frontend/src/lib/components/shared/trip-metrics/tripActiveMetricNames.ts:41
nur Kommentar.
Code reference: frontend/src/lib/components/shared/tripSpeicherung.ts:46
nur Kommentar; M21 gefangen.
Code reference: frontend/src/lib/components/shared/wetter-tab/corridorEditorState.ts:23
nur Kommentar.
Code reference: frontend/src/lib/components/shared/zustellung-tab/zustellungModell.ts:23
nur Kommentar; M32 gefangen.
Code reference: frontend/src/lib/components/trip-new/tripNewLogic.ts:310
`metricLevels: {}` erhält das Feld; M01 bis M05, M42 gefangen.
Code reference: frontend/src/lib/i18n/metricLabel.ts:20
`metricAggregationLabel` entfernt, `metricLabel` unverändert.

## Nicht geprüft

- Playwright-Tests (kein lokaler Stack gestartet), Staging AC-5/AC-6, Sichtprüfung hell/dunkel.
- `npm run build`, voller Python- und Go-Lauf (macht der Auftraggeber; kein Go- oder Python-Produktionscode im Diff).
- Gelöschte Tests nicht einzeln zeilenweise gegengelesen; Stichproben entlang der sechs AC-4-Verhalten.
- N03/N04/N06/N07 nicht auf der Basis wiederholt (statischer Beleg), nicht gegen den breiten Satz.
- Edge Cases Nebenläufigkeit/Neustart nur über die vorhandenen Speicher-Mutationen.

## Herkunft der Vorbedingungen

- Trip-Ausgangszustand der Mehrreiter-Tests: `vollerTrip()` im Prüfstand (von Hand gesetzt, nicht vom Server). `metric_alert_levels` darin ist ein Altfeld ohne lebende Bedienung.
- Server: nachgestellter Server im Test (If-Match, Merge), nicht der Go-Server. Fremdänderungen stellt der Test selbst per `foreignWrite` her.
- Gesten: direkte Handler-Aufrufe (`setzeAlarm`, `setzeDringlichkeit`, `cooldownEingabe`, `u.aendern`), der Rückkanal wird vom Prüfstand selbst verdrahtet, keine DOM-Ereignisse (daraus F001).
- Anlege-Referenz: aus dem Ist-Verhalten vor der Löschung erzeugt (unabhängig auf der Basis bestätigt). Name, Startdatum, Etappen, `ready` und Wetter-Stand setzt der Test selbst; der GPX-Upload-Weg wird nicht durchlaufen. Katalog-Abruf ist gestubbt (kein Netz).
- AC-4-Tests: Profile (`profilMit`) und Stände (`tripVoll`, `presetVoll`) sind Testdaten; die Anzeige wird serverseitig gerendert.

## Verdict

VERDICT: VERIFIED

## Geprüfte Dateien

- sha256:940d2d811f15570624092cdf43b7fc9c4c0bf0ca5d5e1538669dd36149be8b66  frontend/e2e/feat-1745-a-alarm-premium-sms.spec.ts
- sha256:8e3da379e1699a421e0e43029b06052dd0210e6367afa18db30dd426fbece4f5  frontend/src/lib/components/alerts-tab/alarmAbAnzeige.ts
- sha256:1ec7f9accfa87ae49caedb81a019d51c0d36ca735e0b0559981bce22d687dfc8  frontend/src/lib/components/compare/alarmePropsAus.ts
- sha256:827c7f024cf9ea54f1d1f687cc9eacf706f1539d3b4099f4de89786fa96560fb  frontend/src/lib/components/compare/compareEditorSave.ts
- sha256:e75c41ddbb9d210b2705997809eb6201a1fb5d50273702f3ec18e3cf5cca4829  frontend/src/lib/components/compare/compareHubHydration.ts
- sha256:bb1e38c1530da2b3d653f5e89b2d1a192cafe08bc446eac80dff59c01d2538a9  frontend/src/lib/components/organisms/zustellung-tab/KanalTabelle.svelte
- sha256:9ce503568b9dde8c00deb4a28e35d0b9a1ee956c22ebdf4c82c2631ecf4290e9  frontend/src/lib/components/organisms/zustellung-tab/StilleStunden.svelte
- sha256:4e78af69ff03894389fe9ef9024f72a813a8cbb175a6db226194132bf1966c9b  frontend/src/lib/components/shared/alarme-tab/aboVorlageId.svelte.ts
- sha256:4e0742aa0ed24be8d37bc4fef2aa5f4730410e7d59955fb1e97a6e38eb3af26f  frontend/src/lib/components/shared/alarme-tab/alarmeDeliveryPayload.ts
- sha256:378f45acb73ab2dfc7a978fd96c6a63c4d034749e4a08c1bb7b47046fdc56b7b  frontend/src/lib/components/shared/alarme-tab/alertChannelState.ts
- sha256:51ffbb48d82d9b2f45a9ae40721a084e642046281a52fcb629899e4ea3eee72f  frontend/src/lib/components/shared/alarme-tab/alertMetricChannels.ts
- sha256:d308fdb8b15170d75a2860ff809bfbe969d36dc2da106083fdbb063ea24dc67e  frontend/src/lib/components/shared/alarme-tab/premiumSmsAlarmGate.ts
- sha256:63f95f470066b0a4e39087b876adbbea2881569a13bcc614c3def36c2d29b29c  frontend/src/lib/components/shared/alarme-tab/tripChannelReconstruction.ts
- sha256:bd471094bb3738bbd5bd70d3b09fc7197aa6bf9169e8c863d66ba99d2f83d2f5  frontend/src/lib/components/shared/alarmeVergleichSpeicherung.ts
- sha256:a519bf2d9481eec3c991b65cc160b14251f4b82fa960b1dd497808bbf9dfc178  frontend/src/lib/components/shared/infoboxKeys.ts
- sha256:5cc5451f4aaafef30175afbb29e706fbff03b8cd7ba2630fe451a0a07d816172  frontend/src/lib/components/shared/layout-tab/ltChannels.ts
- sha256:90c771259c545093dafec60ac36b60a85d967ce447e0eeb288dae849759b3800  frontend/src/lib/components/shared/trip-metrics/tripActiveMetricNames.ts
- sha256:df358ec71fe2950578174dff1516aa0dae9a02609fe58dee935f137ff0fcad03  frontend/src/lib/components/shared/tripSpeicherung.ts
- sha256:ddf9af3f173d084d4e9679199ff74cb501e55602fb4037dcffc4f0b04543c035  frontend/src/lib/components/shared/wetter-tab/corridorEditorState.ts
- sha256:aa8a1023dc03483fc2c96e8814d60d7b956ab82ea92609395ecde62b808c2c9b  frontend/src/lib/components/shared/zustellung-tab/zustellungModell.ts
- sha256:191a472db55f528b90ce0b3d3027178975f87e2a9ce5372fa8dee4d7524eb67d  frontend/src/lib/components/trip-new/tripNewLogic.ts
- sha256:18a768f2000d6383accd640890226fedfb0dc66b28c0076ae6dc5357d3f04f19  frontend/src/lib/i18n/metricLabel.ts

## Prüfbasis

- base: 177ae2f908a6e1d44fd8bbcd9bcb727d1c0bd8be
- blob:45a59381accfaa7f945e52b09aced296160fbdbe  frontend/e2e/feat-1745-a-alarm-premium-sms.spec.ts
- blob:4c91fbb9b238e3ea57ab091e9ac6e2ea5c8f85bc  frontend/src/lib/components/alerts-tab/alarmAbAnzeige.ts
- blob:cdf63f589df5254cd2c33767e48865b37355d511  frontend/src/lib/components/compare/alarmePropsAus.ts
- blob:6557bf6f7ef59ad82b27613e2f85f202355a420c  frontend/src/lib/components/compare/compareEditorSave.ts
- blob:8ca46cdfcbcb9556cd6d7341679766011308cc17  frontend/src/lib/components/compare/compareHubHydration.ts
- blob:62b99aec265e3bae91defa33aa6dfadf85e2cbcc  frontend/src/lib/components/organisms/zustellung-tab/KanalTabelle.svelte
- blob:a80e2fea4f3a413ad97b59e13063c8930e037a44  frontend/src/lib/components/organisms/zustellung-tab/StilleStunden.svelte
- blob:0870944ae4b8ab8e1cff56203f205a8572b132df  frontend/src/lib/components/shared/alarme-tab/aboVorlageId.svelte.ts
- blob:2d962e61367e91f8649935f7bfc3bcc6565dda5a  frontend/src/lib/components/shared/alarme-tab/alarmeDeliveryPayload.ts
- blob:24ffeaccbf301fd9361fb532730560a4b64128ad  frontend/src/lib/components/shared/alarme-tab/alertChannelState.ts
- blob:94770d615aca75bb25fc968afeb5f72ae53a45c7  frontend/src/lib/components/shared/alarme-tab/alertMetricChannels.ts
- blob:36e2154854de309d29fd66d47bafc8faa60ccb42  frontend/src/lib/components/shared/alarme-tab/premiumSmsAlarmGate.ts
- blob:c6422dbf1dae2da845bfb5eb076803590a81cad8  frontend/src/lib/components/shared/alarme-tab/tripChannelReconstruction.ts
- blob:0e3c58816db00240eefc5455027e240e8facde69  frontend/src/lib/components/shared/alarmeVergleichSpeicherung.ts
- blob:986573827694a0848c502ad4a8262fb042b02990  frontend/src/lib/components/shared/infoboxKeys.ts
- blob:4b63aac1cd6948e0eeb52d8760e8ef9aedf58997  frontend/src/lib/components/shared/layout-tab/ltChannels.ts
- blob:4db9355a9a3a5de6dbe21d137be377d68e05f34b  frontend/src/lib/components/shared/trip-metrics/tripActiveMetricNames.ts
- blob:8e423acd6b0c0fb02f5ab27b835a58d012a03d85  frontend/src/lib/components/shared/tripSpeicherung.ts
- blob:6994044963c98f2ab945bc32d17a67dfb2db85ea  frontend/src/lib/components/shared/wetter-tab/corridorEditorState.ts
- blob:87965d2f2bc991fdec7f3e82b681682df57a5c3a  frontend/src/lib/components/shared/zustellung-tab/zustellungModell.ts
- blob:b68307dd2a067719d92a4918edf61d19820fd30c  frontend/src/lib/components/trip-new/tripNewLogic.ts
- blob:9b34ecdf4ed52a8aa7c7156b77e7eabf733381e6  frontend/src/lib/i18n/metricLabel.ts
- fp:62e59b05bd3d1c3160c4dde9b2831a70e7bf510306cb5fc78479055e038fce42  frontend/e2e/feat-1745-a-alarm-premium-sms.spec.ts
- fp:19094854aeb470af879c4feda558805505ee91a6b8aa50f90885cbade855836e  frontend/src/lib/components/alerts-tab/alarmAbAnzeige.ts
- fp:a0aae6b7f885885e53c9343d29e2dea687a7c23c2a3716c2edd4e01ddfa27860  frontend/src/lib/components/compare/alarmePropsAus.ts
- fp:ede40835be98ee8277b7133914020a29343f01d9db22273e5d804031b6d726e0  frontend/src/lib/components/compare/compareEditorSave.ts
- fp:3dc87042b11a173badb10fdb83a44a2ff69a2adf97187180ac6edac74b2f8cc6  frontend/src/lib/components/compare/compareHubHydration.ts
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  frontend/src/lib/components/organisms/zustellung-tab/KanalTabelle.svelte
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  frontend/src/lib/components/organisms/zustellung-tab/StilleStunden.svelte
- fp:57ec66b6a8e012b3687fab9ad88228294680c886f89127a8231876841be84a95  frontend/src/lib/components/shared/alarme-tab/aboVorlageId.svelte.ts
- fp:45be54e7d521153e2cee796ccff5bbcc23f075f08f410e466acea4de5e5110ac  frontend/src/lib/components/shared/alarme-tab/alarmeDeliveryPayload.ts
- fp:e19bd711439cda886c596272fa200e339ac40b5e3464edcc799adbc06955ffbc  frontend/src/lib/components/shared/alarme-tab/alertChannelState.ts
- fp:06c5925109d66a1ed0b9c739df148f91c67455d5ac88d23506d3b051883845cd  frontend/src/lib/components/shared/alarme-tab/alertMetricChannels.ts
- fp:4faf66d1bfb3e135d9461fd7dca4fc2a41303d0e3b60c79bad5b709368ba435a  frontend/src/lib/components/shared/alarme-tab/premiumSmsAlarmGate.ts
- fp:da7e47eba773f1a9a0495c1971fb8b7c6559361ecda0af2eac6fa3211405df9b  frontend/src/lib/components/shared/alarme-tab/tripChannelReconstruction.ts
- fp:281f86c10a605bf886659f5b01eecfc6b3ad3d52c39a38249d76ac7ba4a88bb4  frontend/src/lib/components/shared/alarmeVergleichSpeicherung.ts
- fp:96d9b183de127203c164fce932039061f24a6d19df68ed0c3387db14a32056a5  frontend/src/lib/components/shared/infoboxKeys.ts
- fp:de14a217209b50b32b58fc1e3bcd32851d23bd686dd5503a3386f362c0e8a9c2  frontend/src/lib/components/shared/layout-tab/ltChannels.ts
- fp:9f728fba041482e9995644cc93bcf0681c403f75f12243105e6d1708177a2ba7  frontend/src/lib/components/shared/trip-metrics/tripActiveMetricNames.ts
- fp:e4c3420719bdfca4ab98dbfc173e4074b4d0b6f863b88954d973a589f04714a1  frontend/src/lib/components/shared/tripSpeicherung.ts
- fp:d0b64e915f6a84e1d095f2b59e4efed7b06415bfe62ac7d6d8b45d81d5b36366  frontend/src/lib/components/shared/wetter-tab/corridorEditorState.ts
- fp:966160c0f6704710755d87b8aa707f9e112bef1a5b44a1e0cf235d151c5e9321  frontend/src/lib/components/shared/zustellung-tab/zustellungModell.ts
- fp:acf0ca66204a3b4cd36904d4865a0202e58164e86e2571a03ea3805819d22ea6  frontend/src/lib/components/trip-new/tripNewLogic.ts
- fp:79bb173625401b6b7589511a93de3c6dee46e3e53966063b1792a9aeb22172f6  frontend/src/lib/i18n/metricLabel.ts
