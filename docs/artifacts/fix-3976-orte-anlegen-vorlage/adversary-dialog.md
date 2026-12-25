# Adversary Dialog — fix-3976-orte-anlegen-vorlage
Spec: docs/specs/fast/fix-3976-orte-anlegen-vorlage.md
Datum: 2026-12-25 05:58

## Checkliste
- [x] **AC-1:** Given neue Orte ohne jede Eingabe im Schritt Wetter / When der Schritt am Computer oder am Handy angezeigt wird / Then steht bei der Vorlage „Allgemein“ „unverändert“, und eingeschaltet sind genau die Größen der Vorlage, die ein Orte-Briefing ausgeben kann.
- [x] **AC-2:** Given neue Orte mit Name und mindestens einem Ort, Schritt Wetter nie geöffnet / When der Nutzer „Mit Standardwerten speichern“ wählt / Then trägt das angelegte Abo ausdrücklich die Auswahl der Vorlage, gleich in Größen, Reihenfolge und Auswertung wie nach einem unveränderten Besuch des Schritts Wetter mit anschließendem Aktivieren.
- [x] **AC-3:** Given der Nutzer hat im Schritt Wetter eine Größe entfernt oder eine andere Vorlage gewählt / When er weitergeht, zurückkehrt und speichert (mit „Briefing aktivieren“ oder „Mit Standardwerten speichern“) / Then bleibt seine Auswahl angezeigt und wird genau so gespeichert; auch eine bewusst leere Auswahl bleibt leer.
- [x] **AC-4:** Given eine Kopie bestehender Orte, deren Quelle nie eine Auswahl gespeichert hat / When der Schritt Wetter angezeigt oder direkt gespeichert wird / Then gelten wie bei der Quelle alle Größen, unabhängig davon, ob die Quelle Wertebereiche trägt.
- [x] **AC-5:** Given eine Kopie bestehender Orte mit gespeicherter oder bewusst leerer Auswahl / When der Schritt Wetter angezeigt oder direkt gespeichert wird / Then gilt genau die Auswahl der Quelle.
- [x] **AC-6:** Given die Vorlage lässt sich beim Klick auf „Mit Standardwerten speichern“ nicht laden / When der Nutzer den Knopf wählt / Then wird kein Abo mit falscher Auswahl angelegt, die Eingaben bleiben stehen, und der Knopf lässt sich erneut wählen.
- [x] **AC-7:** Given zwei verschiedene Nutzer legen Orte mit Standardwerten an / When beide gespeichert haben / Then sieht jeder nur die eigenen Orte, beide mit der Auswahl der Vorlage.

## Dialog

### Runde 1
**Adversary:** Belege je AC gefordert, Diff der Bestandstests auf Abschwächung geprüft, 24 Mutationen gefahren.
**Implementierer:** 3632 Tests der betroffenen Ordner grün, 0 rot.
- AC-1 CONFIRMED. (null bleibt null). Mutationen M2, M14 rot.
Code reference: frontend/src/lib/components/shared/wetter-tab/anlegeVorbelegung.ts:129
- AC-2 CONFIRMED. M7, M11, M12, M20, M23 rot.
Code reference: frontend/src/lib/components/shared/wetter-tab/wetterTabLaden.ts:157
- AC-3 CONFIRMED.
Code reference: frontend/src/lib/components/compare-new/CompareNewEditor.svelte:353
- AC-4 CONFIRMED. M1, M8 rot.
Code reference: frontend/src/lib/components/compare-new/CompareNewEditor.svelte:150
- AC-5 CONFIRMED. M10, M15, M16 rot.
- AC-6 CONFIRMED. M13 rot; zweiter Klick speichert.
Code reference: frontend/src/lib/components/compare-new/CompareNewEditor.svelte:366
- AC-7: nur auf Staging mit zwei Konten prüfbar, folgt in /e2e-verify.

### Runde 2
**Adversary:** Überlebende Mutationen untersucht; F001 (M6, später gemeldete Vorlage), F002 (M4, Getter), F003 (M17/M19, leerer Katalog) als Testlücken, F004 (Doku, Kürzungsregel). Kein Verhaltensfehler. M3, M9, M18, M21, M22, M24 im Ergebnis gleichwertig.
**Implementierer:** F004 berichtigt; F001 bis F003 geschlossen: je ein Test, der bei der zugehörigen Mutation (M6, M4, M19) einzeln rot wird; 106 gezielte Tests grün, App-Code unverändert (sha256).

### Runde 3 (AC-7)
**Adversary:** Die Einschränkung aus Runde 1 („nur auf Staging") hält nicht: der isolierte Stack fährt den gebauten Server und die gebaute Oberfläche dieses Stands mit zwei echten Konten, getrennten Anmeldungen und eigener Datenablage je Konto. Die Nutzertrennung liegt in Code, den diese Änderung nicht anfasst. Selbst ausgeführt: Testentwurf unverändert (5 passed), dazu eine verschärfte Fassung mit frischer Datenwurzel (5 passed), weil der Entwurf Trennung nur über die Schnittstelle prüft, nicht in der Seitenansicht.
- AC-7 CONFIRMED. Konto A (admin) und das neu registrierte Konto B speichern gleichzeitig mit „Mit Standardwerten speichern". Beide Stände tragen die 8 Größen der Vorlage „Allgemein" (von 23 im Katalog), B gleich A in Größen, Reihenfolge und Auswertung. Jeder hat genau das eigene Abo (Schnittstelle und Liste „Orte"), sieht auf der Ortsseite keinen fremden Ort, die fremde Detailseite antwortet 404, die eigene zeigt im Reiter Wetter „unverändert" und lässt die Auswahl unverändert. Auf der Platte liegt jedes Abo nur im Ordner seines Kontos.
Code reference: frontend/src/routes/compare/+page.server.ts:8
Belege: docs/artifacts/fix-3976-orte-anlegen-vorlage/ac7-lokal/ (adv.spec.ts.txt, pw.log, adv-liste-0.png, adv-liste-1.png, adv-hub-wetter-1.png)
Nicht abgedeckt: Staging-Umgebung selbst (Vorschaltserver, Bestandsdaten); der Staging-Lauf folgt nach dem Merge.

## Herkunft der Vorbedingungen

Netz-Antworten der Tests stammen aus echten Kern-Antworten (Helfer in wetterTabDaten.ts); Browser-Fall AN-neu-3 liest Vorlage und Katalog aus der laufenden API.

## Verdict
**VERIFIED**

## Geprüfte Dateien

- sha256:c09913fc72a518169c5d871e854add20835849a2b898aeb03c9a03fb83b53b0b  frontend/src/lib/components/compare-new/CompareNewEditor.svelte
- sha256:d4e3bfbfb92821a642ffbcb6788b96ff7e4f5098ec641b84063d75a7eb4cffe5  frontend/src/lib/components/shared/wetter-tab/anlegeVorbelegung.ts
- sha256:a2d080a9a6821e8a8be1687684f5d5bf655ce83001fc42da4898b6919532baac  frontend/src/lib/components/shared/wetter-tab/wetterTabLaden.ts

## Prüfbasis

- base: f7d8e37421d0a117716e81fd7e0f4096d6cce996
- blob:3997a80fca35a20ca8420eae3c9163e0e7bc71d5  frontend/src/lib/components/compare-new/CompareNewEditor.svelte
- blob:13c145d1bbac31f993e9b7fb3ad27067eaa61cd1  frontend/src/lib/components/shared/wetter-tab/anlegeVorbelegung.ts
- blob:2b7e64701f0a64fe0582a3aa41536bd3dcf7f07d  frontend/src/lib/components/shared/wetter-tab/wetterTabLaden.ts
- fp:4140c09cf53f8f2c7b64b19aa0494e970fd5627085ad5c6cd2460db6ad1e5d45  frontend/src/lib/components/compare-new/CompareNewEditor.svelte
- fp:1b36a5adc7ede8236b79045aa2607899fb8980a15dfafde3120a407c738d1429  frontend/src/lib/components/shared/wetter-tab/anlegeVorbelegung.ts
- fp:e43af549d45f6b97e3d5b52f426c2805f2bd105e86495213f21f55a50621014e  frontend/src/lib/components/shared/wetter-tab/wetterTabLaden.ts

## Geprüfte Dateien

- sha256:c09913fc72a518169c5d871e854add20835849a2b898aeb03c9a03fb83b53b0b  frontend/src/lib/components/compare-new/CompareNewEditor.svelte
- sha256:d4e3bfbfb92821a642ffbcb6788b96ff7e4f5098ec641b84063d75a7eb4cffe5  frontend/src/lib/components/shared/wetter-tab/anlegeVorbelegung.ts
- sha256:a2d080a9a6821e8a8be1687684f5d5bf655ce83001fc42da4898b6919532baac  frontend/src/lib/components/shared/wetter-tab/wetterTabLaden.ts
- sha256:674ab19f3d01239516438719f6f1a03695e817390119d72e5fccae3db0b317a8  frontend/src/routes/compare/+page.server.ts

## Prüfbasis

- base: f7d8e37421d0a117716e81fd7e0f4096d6cce996
- blob:3997a80fca35a20ca8420eae3c9163e0e7bc71d5  frontend/src/lib/components/compare-new/CompareNewEditor.svelte
- blob:13c145d1bbac31f993e9b7fb3ad27067eaa61cd1  frontend/src/lib/components/shared/wetter-tab/anlegeVorbelegung.ts
- blob:2b7e64701f0a64fe0582a3aa41536bd3dcf7f07d  frontend/src/lib/components/shared/wetter-tab/wetterTabLaden.ts
- blob:85fa4f1fb564c6f91dc6963cb77022e518722862  frontend/src/routes/compare/+page.server.ts
- fp:4140c09cf53f8f2c7b64b19aa0494e970fd5627085ad5c6cd2460db6ad1e5d45  frontend/src/lib/components/compare-new/CompareNewEditor.svelte
- fp:1b36a5adc7ede8236b79045aa2607899fb8980a15dfafde3120a407c738d1429  frontend/src/lib/components/shared/wetter-tab/anlegeVorbelegung.ts
- fp:e43af549d45f6b97e3d5b52f426c2805f2bd105e86495213f21f55a50621014e  frontend/src/lib/components/shared/wetter-tab/wetterTabLaden.ts
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  frontend/src/routes/compare/+page.server.ts

## Geprüfte Dateien

- sha256:c09913fc72a518169c5d871e854add20835849a2b898aeb03c9a03fb83b53b0b  frontend/src/lib/components/compare-new/CompareNewEditor.svelte
- sha256:d4e3bfbfb92821a642ffbcb6788b96ff7e4f5098ec641b84063d75a7eb4cffe5  frontend/src/lib/components/shared/wetter-tab/anlegeVorbelegung.ts
- sha256:a2d080a9a6821e8a8be1687684f5d5bf655ce83001fc42da4898b6919532baac  frontend/src/lib/components/shared/wetter-tab/wetterTabLaden.ts
- sha256:674ab19f3d01239516438719f6f1a03695e817390119d72e5fccae3db0b317a8  frontend/src/routes/compare/+page.server.ts

## Prüfbasis

- base: f7d8e37421d0a117716e81fd7e0f4096d6cce996
- blob:3997a80fca35a20ca8420eae3c9163e0e7bc71d5  frontend/src/lib/components/compare-new/CompareNewEditor.svelte
- blob:13c145d1bbac31f993e9b7fb3ad27067eaa61cd1  frontend/src/lib/components/shared/wetter-tab/anlegeVorbelegung.ts
- blob:2b7e64701f0a64fe0582a3aa41536bd3dcf7f07d  frontend/src/lib/components/shared/wetter-tab/wetterTabLaden.ts
- blob:85fa4f1fb564c6f91dc6963cb77022e518722862  frontend/src/routes/compare/+page.server.ts
- fp:4140c09cf53f8f2c7b64b19aa0494e970fd5627085ad5c6cd2460db6ad1e5d45  frontend/src/lib/components/compare-new/CompareNewEditor.svelte
- fp:1b36a5adc7ede8236b79045aa2607899fb8980a15dfafde3120a407c738d1429  frontend/src/lib/components/shared/wetter-tab/anlegeVorbelegung.ts
- fp:e43af549d45f6b97e3d5b52f426c2805f2bd105e86495213f21f55a50621014e  frontend/src/lib/components/shared/wetter-tab/wetterTabLaden.ts
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  frontend/src/routes/compare/+page.server.ts
