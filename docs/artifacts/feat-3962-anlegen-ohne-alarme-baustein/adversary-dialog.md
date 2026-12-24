# Adversary Dialog — feat-3962-anlegen-ohne-alarme-baustein
Spec: docs/specs/fast/feat-3962-anlegen-ohne-alarme-baustein.md
Datum: 2026-12-24 15:49

## Checkliste
- [x] **AC-1:** Given ein neuer Trip im Schritt Zustellung / When die Seite am Computer oder am Handy angezeigt wird / Then endet der Schritt nach dem Reiter Zustellung (letzte Karte „Stille Stunden“ mit „Anpassen“), und weder der alte Alarme-Block noch sein Hinweiskasten ist auf der Seite vorhanden, auch nicht verborgen.
- [x] **AC-2:** Given neue Orte im Schritt Zustellung mit fertig geladenem Größen-Katalog / When die Seite am Computer oder am Handy angezeigt wird / Then endet der Schritt ebenfalls nach dem Reiter Zustellung, ohne den alten Alarme-Block.
- [x] **AC-3:** Given ein neuer Trip / When der Nutzer im Schritt Wetter die amtlichen Warnungen ausschaltet, für eine Größe „Alarm ab“ ändert, danach die Zustellung ansieht und speichert / Then trägt der angelegte Trip beide Änderungen, und beim Zurückgehen in den Schritt Wetter stehen sie unverändert da.
- [x] **AC-4:** Given neue Orte / When der Nutzer im Schritt Wetter amtliche Warnungen ausschaltet, Radar umschaltet und für eine Größe „Alarm ab“ ändert, danach die Zustellung ansieht und aktiviert / Then tragen die angelegten Orte alle drei Änderungen.
- [x] **AC-5:** Given ein neuer Trip oder neue Orte ohne jede Änderung an Warnungen, Radar, „Alarm ab“ und Zustellung / When gespeichert wird / Then ist der Inhalt des Speicherauftrags feldgleich mit dem Stand vor dieser Änderung (amtliche Warnungen an, Alarm-Kanäle und Dringlichkeiten nach Vorgabe).
- [x] **AC-6:** Given eine Änderung im Reiter Zustellung (Alarm-Kanal, Dringlichkeit, Stille Stunden, Mindestabstand) / When gespeichert wird / Then kommen genau diese Werte beim angelegten Trip bzw. den Orten an, wie vor dieser Änderung. — Beweis: Speicheraufträge in f002_trip_anlegen_ampel_im_post.test.ts und f001_f002_vergleich_anlegen_ampel.test.ts tragen Kanal, Dringlichkeit, Stille, Abstand; Browser-Ablauf zusätzlich auf Staging vor dem Livegang
- [x] **AC-7:** Given zwei verschiedene Nutzer, die je einen Trip und Orte mit unterschiedlichen Warn-Einstellungen anlegen / When beide gespeichert haben / Then sieht jeder nur die eigenen Einträge mit den eigenen Einstellungen. — Beweis: TestAnlage3237TripUndOrteSchreibenKernTabelleZweiNutzer und die Zwei-Nutzer-Tests für Warn- und Alarmfelder grün, Backend unverändert; Ablauf mit zwei Konten zusätzlich auf Staging vor dem Livegang

## Dialog

### Runde 1 (Testlauf und Code)
**Adversary:** Alle Tests aus trip-new, compare-new und die geänderten in shared: 602 bestanden, 0 rot. AC-1 
Code reference: frontend/src/lib/components/trip-new/TripNewEditor.svelte:927
, AC-2 
Code reference: frontend/src/lib/components/compare-new/CompareNewEditor.svelte:544
. AC-3 und AC-4 über die POST-Tests belegt. AC-5: Speicherauftrag alt gegen neu ohne Änderung identisch (Trip und Orte). AC-6 Kernteil belegt, Browserteil und AC-7 auf Staging.
Befund F001 (CRITICAL): `frontend/e2e/begriff-erklaerung.spec.ts:94` erwartet noch den Hinweiskasten des entfernten Blocks. F002/F003 (LOW): toter Code und alte Kommentare, gehören zu #3969. F004 (LOW): Laden des Größen-Katalogs nur über die Messaufbau-Prüfung bewacht.
**Implementierer:** F001 behoben, alle 88 CI-Specs auf weitere Erwartungen geprüft; im isolierten Browser-Stack begriff-erklaerung 17/17 und 16 weitere CI-Specs 196/196 grün. F004: neuer Test in `f001_f002_vergleich_anlegen_ampel.test.ts`, ohne die Ladezeile rot. F002/F003 in #3969 vermerkt.

### Runde 2 (Mutationen)
**Adversary:** 8 Verfälschungen (WetterTab/ZustellungTab ohne Rückmeldung je Breite, Zustellungs-Alarmstand verworfen, Radar und Warn-Schalter nicht übernommen, Katalog nicht geladen): 7 vom Wirktest gefangen, M5 (Katalog) nur über den Messaufbau, siehe F004.
**Implementierer:** M5 fängt jetzt der neue Test.

### Runde 3 (Nachprüfung F001 und F004)
**Adversary:** F001 behoben: erwartete Infobox-Liste leer, dafür Reiter sichtbar, 0 Infoboxen und `infobox-alarme-*` auch verborgen 0; Zustandslos-Fall läuft über die Wegpunkte-Infobox. Keine der 88 CI-Specs erwartet im Anlegen noch Elemente des alten Blocks (statisch geprüft, Browserlauf nicht wiederholt). F004 behoben: ohne die Ladezeile 5/6 mit AssertionError, wiederhergestellt (cmp) 6/6.

Confirmation: AC-1 (Code, Browser-Zusicherung) 
Code reference: frontend/e2e/begriff-erklaerung.spec.ts:258

Code reference: frontend/src/lib/components/trip-new/TripNewEditor.svelte:927

Confirmation: AC-2 
Code reference: frontend/src/lib/components/compare-new/CompareNewEditor.svelte:544

Code reference: frontend/src/lib/components/compare-new/CompareNewEditor.svelte:125

Confirmation: AC-3, AC-5 (Runde 1) 
Code reference: frontend/src/lib/components/trip-new/TripNewEditor.svelte:927

Confirmation: AC-4, AC-6 (Code-Teil) 
Code reference: frontend/src/lib/components/compare-new/__tests__/f001_f002_vergleich_anlegen_ampel.test.ts:236

AC-6 Browserteil und AC-7: laut Testplan erst auf Staging zu belegen, hier nicht bewiesen.

**Nachtrag Hauptsitzung (nach Runde 3, nicht vom Prüfer):** Der Frontend-Volllauf meldete den Waisen-Wächter rot: 19 Dateien des alten Bausteins haben keinen Aufrufer mehr. Die Löschung ist laut Spec #3969; bis dahin stehen sie sichtbar in `BEKANNTE_WAISEN`, die exakte Gleichheit bleibt geprüft. Danach Frontend-Volllauf in vier Teilen: 0 rot. Der erste Python-Volllauf fand 3 Rote (Testtitel in der Fallliste, `supersedes:` im Spec-Kopf), beide Ursachen nachgezogen.

Code reference: frontend/src/lib/__tests__/waisen_waechter.test.ts:59

### Runde 4 (Nachprüfung der Nachbesserungen)
**Adversary:** Waisen-Liste: genau die 19 durch den Ausbau verwaisten Dateien, eine erfundene 20. wird rot. Fallliste trifft den umbenannten Test. Kein verlorener Wächter. F001 (MEDIUM): `supersedes: []` nennt die vier teilweise abgelösten Specs nicht. F002 (LOW): alter Staging-Browsertest für das Bearbeiten, gehört zu #3969. VERDICT: VERIFIED.
**Implementierer:** F001 in allen fünf Spec-Köpfen gegenseitig nachgetragen (nach dem Volllauf, nur Spec-Köpfe, Drift-Test gezielt grün). F002 in #3969 vermerkt. Zweiter Python-Volllauf: 32518 bestanden, 0 rot.

## Herkunft der Vorbedingungen

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict

VERDICT: VERIFIED
Umfang: F001 und F004 nachgeprüft; AC-6 (Browser) und AC-7 folgen auf Staging.

## Geprüfte Dateien

- sha256:08243940495663048c62eef2f7a15dda38b60fe9239efd81ab7359c22f57d047  frontend/e2e/begriff-erklaerung.spec.ts
- sha256:db5349d88b8da4551a491100a7e3910cfde03e9683a0a35abe0e055f6138262b  frontend/src/lib/components/compare-new/CompareNewEditor.svelte
- sha256:7b069af52a2232f19661bfe6c89b7c1f5864b887bbce7278149cadc67dc4e733  frontend/src/lib/components/compare-new/__tests__/f001_f002_vergleich_anlegen_ampel.test.ts
- sha256:c7ef5b7cf59728c7148547ed19f7f9fb3040c30d24105a4135fe365b4026c2e8  frontend/src/lib/components/trip-new/TripNewEditor.svelte

## Prüfbasis

- base: bef4b437cfe67fc1610114cf18de2fc41df1d095
- blob:625050a61c0d2223a9fd34f26a2bbbd5581e33a5  frontend/e2e/begriff-erklaerung.spec.ts
- blob:978ba5bd1fa8e6be3e359963d88c8fbed350c3ce  frontend/src/lib/components/compare-new/CompareNewEditor.svelte
- blob:761af6ec59bf1241193c0df79ab810f9d3caa900  frontend/src/lib/components/compare-new/__tests__/f001_f002_vergleich_anlegen_ampel.test.ts
- blob:4b2e4bb6c9aa36600d63876d14a1ddf10ef26606  frontend/src/lib/components/trip-new/TripNewEditor.svelte
- fp:6fde97f231558e1743289b0a639ab31b0e98a056d005662b556051ed397d7e9f  frontend/e2e/begriff-erklaerung.spec.ts
- fp:96815c985e8eab0da304a600071757388b679ec99767401b2d64f8e80dd771e4  frontend/src/lib/components/compare-new/CompareNewEditor.svelte
- fp:f448803103c764c9a90e7b3d0005ff0a91a7adebe694a285c299f5284ba932d2  frontend/src/lib/components/compare-new/__tests__/f001_f002_vergleich_anlegen_ampel.test.ts
- fp:7790f28aba06aabcb9c8055893437cf2de401acaf4e3f7151bc30ed84fa22285  frontend/src/lib/components/trip-new/TripNewEditor.svelte

## Geprüfte Dateien

- sha256:08243940495663048c62eef2f7a15dda38b60fe9239efd81ab7359c22f57d047  frontend/e2e/begriff-erklaerung.spec.ts
- sha256:703c4eab162a2287d39c1eb316fefb66e9a6bb62f3384932d004ba9e88c15397  frontend/src/lib/__tests__/waisen_waechter.test.ts
- sha256:db5349d88b8da4551a491100a7e3910cfde03e9683a0a35abe0e055f6138262b  frontend/src/lib/components/compare-new/CompareNewEditor.svelte
- sha256:7b069af52a2232f19661bfe6c89b7c1f5864b887bbce7278149cadc67dc4e733  frontend/src/lib/components/compare-new/__tests__/f001_f002_vergleich_anlegen_ampel.test.ts
- sha256:c7ef5b7cf59728c7148547ed19f7f9fb3040c30d24105a4135fe365b4026c2e8  frontend/src/lib/components/trip-new/TripNewEditor.svelte

## Prüfbasis

- base: bef4b437cfe67fc1610114cf18de2fc41df1d095
- blob:625050a61c0d2223a9fd34f26a2bbbd5581e33a5  frontend/e2e/begriff-erklaerung.spec.ts
- blob:6fcd6fe5a41f9f78fddee1f414fb767ace121abe  frontend/src/lib/__tests__/waisen_waechter.test.ts
- blob:978ba5bd1fa8e6be3e359963d88c8fbed350c3ce  frontend/src/lib/components/compare-new/CompareNewEditor.svelte
- blob:761af6ec59bf1241193c0df79ab810f9d3caa900  frontend/src/lib/components/compare-new/__tests__/f001_f002_vergleich_anlegen_ampel.test.ts
- blob:4b2e4bb6c9aa36600d63876d14a1ddf10ef26606  frontend/src/lib/components/trip-new/TripNewEditor.svelte
- fp:6fde97f231558e1743289b0a639ab31b0e98a056d005662b556051ed397d7e9f  frontend/e2e/begriff-erklaerung.spec.ts
- fp:1a2b93e0924f9f3a2d67490aad16629d2bc3b3b6964dab9af1055f67ddc6b3d6  frontend/src/lib/__tests__/waisen_waechter.test.ts
- fp:96815c985e8eab0da304a600071757388b679ec99767401b2d64f8e80dd771e4  frontend/src/lib/components/compare-new/CompareNewEditor.svelte
- fp:f448803103c764c9a90e7b3d0005ff0a91a7adebe694a285c299f5284ba932d2  frontend/src/lib/components/compare-new/__tests__/f001_f002_vergleich_anlegen_ampel.test.ts
- fp:7790f28aba06aabcb9c8055893437cf2de401acaf4e3f7151bc30ed84fa22285  frontend/src/lib/components/trip-new/TripNewEditor.svelte

## Geprüfte Dateien

- sha256:08243940495663048c62eef2f7a15dda38b60fe9239efd81ab7359c22f57d047  frontend/e2e/begriff-erklaerung.spec.ts
- sha256:703c4eab162a2287d39c1eb316fefb66e9a6bb62f3384932d004ba9e88c15397  frontend/src/lib/__tests__/waisen_waechter.test.ts
- sha256:db5349d88b8da4551a491100a7e3910cfde03e9683a0a35abe0e055f6138262b  frontend/src/lib/components/compare-new/CompareNewEditor.svelte
- sha256:7b069af52a2232f19661bfe6c89b7c1f5864b887bbce7278149cadc67dc4e733  frontend/src/lib/components/compare-new/__tests__/f001_f002_vergleich_anlegen_ampel.test.ts
- sha256:c7ef5b7cf59728c7148547ed19f7f9fb3040c30d24105a4135fe365b4026c2e8  frontend/src/lib/components/trip-new/TripNewEditor.svelte

## Prüfbasis

- base: bef4b437cfe67fc1610114cf18de2fc41df1d095
- blob:625050a61c0d2223a9fd34f26a2bbbd5581e33a5  frontend/e2e/begriff-erklaerung.spec.ts
- blob:6fcd6fe5a41f9f78fddee1f414fb767ace121abe  frontend/src/lib/__tests__/waisen_waechter.test.ts
- blob:978ba5bd1fa8e6be3e359963d88c8fbed350c3ce  frontend/src/lib/components/compare-new/CompareNewEditor.svelte
- blob:761af6ec59bf1241193c0df79ab810f9d3caa900  frontend/src/lib/components/compare-new/__tests__/f001_f002_vergleich_anlegen_ampel.test.ts
- blob:4b2e4bb6c9aa36600d63876d14a1ddf10ef26606  frontend/src/lib/components/trip-new/TripNewEditor.svelte
- fp:6fde97f231558e1743289b0a639ab31b0e98a056d005662b556051ed397d7e9f  frontend/e2e/begriff-erklaerung.spec.ts
- fp:1a2b93e0924f9f3a2d67490aad16629d2bc3b3b6964dab9af1055f67ddc6b3d6  frontend/src/lib/__tests__/waisen_waechter.test.ts
- fp:96815c985e8eab0da304a600071757388b679ec99767401b2d64f8e80dd771e4  frontend/src/lib/components/compare-new/CompareNewEditor.svelte
- fp:f448803103c764c9a90e7b3d0005ff0a91a7adebe694a285c299f5284ba932d2  frontend/src/lib/components/compare-new/__tests__/f001_f002_vergleich_anlegen_ampel.test.ts
- fp:7790f28aba06aabcb9c8055893437cf2de401acaf4e3f7151bc30ed84fa22285  frontend/src/lib/components/trip-new/TripNewEditor.svelte

## Geprüfte Dateien

- sha256:08243940495663048c62eef2f7a15dda38b60fe9239efd81ab7359c22f57d047  frontend/e2e/begriff-erklaerung.spec.ts
- sha256:703c4eab162a2287d39c1eb316fefb66e9a6bb62f3384932d004ba9e88c15397  frontend/src/lib/__tests__/waisen_waechter.test.ts
- sha256:db5349d88b8da4551a491100a7e3910cfde03e9683a0a35abe0e055f6138262b  frontend/src/lib/components/compare-new/CompareNewEditor.svelte
- sha256:7b069af52a2232f19661bfe6c89b7c1f5864b887bbce7278149cadc67dc4e733  frontend/src/lib/components/compare-new/__tests__/f001_f002_vergleich_anlegen_ampel.test.ts
- sha256:c7ef5b7cf59728c7148547ed19f7f9fb3040c30d24105a4135fe365b4026c2e8  frontend/src/lib/components/trip-new/TripNewEditor.svelte

## Prüfbasis

- base: bef4b437cfe67fc1610114cf18de2fc41df1d095
- blob:625050a61c0d2223a9fd34f26a2bbbd5581e33a5  frontend/e2e/begriff-erklaerung.spec.ts
- blob:6fcd6fe5a41f9f78fddee1f414fb767ace121abe  frontend/src/lib/__tests__/waisen_waechter.test.ts
- blob:978ba5bd1fa8e6be3e359963d88c8fbed350c3ce  frontend/src/lib/components/compare-new/CompareNewEditor.svelte
- blob:761af6ec59bf1241193c0df79ab810f9d3caa900  frontend/src/lib/components/compare-new/__tests__/f001_f002_vergleich_anlegen_ampel.test.ts
- blob:4b2e4bb6c9aa36600d63876d14a1ddf10ef26606  frontend/src/lib/components/trip-new/TripNewEditor.svelte
- fp:6fde97f231558e1743289b0a639ab31b0e98a056d005662b556051ed397d7e9f  frontend/e2e/begriff-erklaerung.spec.ts
- fp:1a2b93e0924f9f3a2d67490aad16629d2bc3b3b6964dab9af1055f67ddc6b3d6  frontend/src/lib/__tests__/waisen_waechter.test.ts
- fp:96815c985e8eab0da304a600071757388b679ec99767401b2d64f8e80dd771e4  frontend/src/lib/components/compare-new/CompareNewEditor.svelte
- fp:f448803103c764c9a90e7b3d0005ff0a91a7adebe694a285c299f5284ba932d2  frontend/src/lib/components/compare-new/__tests__/f001_f002_vergleich_anlegen_ampel.test.ts
- fp:7790f28aba06aabcb9c8055893437cf2de401acaf4e3f7151bc30ed84fa22285  frontend/src/lib/components/trip-new/TripNewEditor.svelte

## Geprüfte Dateien

- sha256:08243940495663048c62eef2f7a15dda38b60fe9239efd81ab7359c22f57d047  frontend/e2e/begriff-erklaerung.spec.ts
- sha256:703c4eab162a2287d39c1eb316fefb66e9a6bb62f3384932d004ba9e88c15397  frontend/src/lib/__tests__/waisen_waechter.test.ts
- sha256:db5349d88b8da4551a491100a7e3910cfde03e9683a0a35abe0e055f6138262b  frontend/src/lib/components/compare-new/CompareNewEditor.svelte
- sha256:7b069af52a2232f19661bfe6c89b7c1f5864b887bbce7278149cadc67dc4e733  frontend/src/lib/components/compare-new/__tests__/f001_f002_vergleich_anlegen_ampel.test.ts
- sha256:c7ef5b7cf59728c7148547ed19f7f9fb3040c30d24105a4135fe365b4026c2e8  frontend/src/lib/components/trip-new/TripNewEditor.svelte

## Prüfbasis

- base: bef4b437cfe67fc1610114cf18de2fc41df1d095
- blob:625050a61c0d2223a9fd34f26a2bbbd5581e33a5  frontend/e2e/begriff-erklaerung.spec.ts
- blob:6fcd6fe5a41f9f78fddee1f414fb767ace121abe  frontend/src/lib/__tests__/waisen_waechter.test.ts
- blob:978ba5bd1fa8e6be3e359963d88c8fbed350c3ce  frontend/src/lib/components/compare-new/CompareNewEditor.svelte
- blob:761af6ec59bf1241193c0df79ab810f9d3caa900  frontend/src/lib/components/compare-new/__tests__/f001_f002_vergleich_anlegen_ampel.test.ts
- blob:4b2e4bb6c9aa36600d63876d14a1ddf10ef26606  frontend/src/lib/components/trip-new/TripNewEditor.svelte
- fp:6fde97f231558e1743289b0a639ab31b0e98a056d005662b556051ed397d7e9f  frontend/e2e/begriff-erklaerung.spec.ts
- fp:1a2b93e0924f9f3a2d67490aad16629d2bc3b3b6964dab9af1055f67ddc6b3d6  frontend/src/lib/__tests__/waisen_waechter.test.ts
- fp:96815c985e8eab0da304a600071757388b679ec99767401b2d64f8e80dd771e4  frontend/src/lib/components/compare-new/CompareNewEditor.svelte
- fp:f448803103c764c9a90e7b3d0005ff0a91a7adebe694a285c299f5284ba932d2  frontend/src/lib/components/compare-new/__tests__/f001_f002_vergleich_anlegen_ampel.test.ts
- fp:7790f28aba06aabcb9c8055893437cf2de401acaf4e3f7151bc30ed84fa22285  frontend/src/lib/components/trip-new/TripNewEditor.svelte
