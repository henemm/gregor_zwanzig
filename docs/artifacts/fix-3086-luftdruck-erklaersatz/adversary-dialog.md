# Adversary Dialog — fix-3086-luftdruck-erklaersatz
Spec: docs/specs/modules/fix_3086_luftdruck_erklaersatz.md
Datum: 2026-11-30 21:53

## Checkliste
- [x] **AC-1:** Given Luftdruck ist ein Vorbote ohne Ampel (reine Anzeige) / When die Zeile im Reiter Wetter in Deutsch angezeigt wird / Then lautet der Erklärsatz „Vorbote ohne Ampel: nur zur Anzeige, kein Alarm. Roh oder Einfach stellst du unten unter „Was steht wo“ ein.“ und enthält nicht „gefärbt“.
- [x] **AC-2:** Given dieselbe Zeile / When die Sprache Englisch ist / Then lautet der Erklärsatz „Precursor without a traffic light: display only, no alert. You set raw or simple below under ‘What goes where’.“ aus dem Nachrichtenkatalog.
- [x] **AC-3:** Given Gefühlte Temperatur, Bewölkung und Taupunkt (Vorboten mit Ampel) / When die Zeilen angezeigt werden / Then zeigen sie unverändert „Nur im Briefing gefärbt. Vorboten lösen keinen Alarm aus.“
- [x] **AC-4:** Given eine reine Anzeige-Metrik, die kein Vorbote ist (z. B. Windrichtung) / When die Zeile angezeigt wird / Then zeigt sie unverändert den Anzeige-Satz „Nur Anzeige: keine Ampel und kein Alarm. …“
- [x] **AC-5:** Given die Luftdruck-Zeile / When sie angezeigt wird / Then bleiben Untertitel „Vorbote, kein Alarm“ und rechte Beschriftung „kein Alarm (Vorbote)“ erhalten (AC-1 #2955).
- [x] **AC-6:** Given der Schlüssel `wetter.erklaer.vorbote_anzeige` / When die Kataloge de und en verglichen werden / Then existiert er in beiden mit derselben Platzhaltermenge (keine).

## Dialog

### Runde 1
**Adversary:** Tests der 5 beruehrten/neuen Dateien: 104 pass, 0 fail. Mutationen per String-Ersetzung (Sicherung im Scratchpad, danach per diff identisch):
M1 Zeile entfernen: 4 rot. M2 display_only-Bedingung weg: 10 rot (AC-3, AC-15/16/18). M3 is_precursor weg: 2 rot (AC-4). M5 falscher Schluessel: 4 rot. M6 EN-Text deutsch: 3 rot. M7 Platzhalter in DE: 3 rot. M4 `!alertable`-Klausel entfernt: 0 rot (ueberlebte, F001).
Wirkungsort: Der Satz entsteht in `erklaersatz()` und wird allein von MetrikZeile.svelte (Reiter Wetter) angezeigt; der Test rendert die echte MetrikZeile mit Eigenschaften aus der echten /api/metrics-Antwort. MetrikZeile/WetterTabInhalt sind kontextfrei (context nur fuer Speicher/Vorlagen), also gleicher Pfad fuer Trip und Orts-Vergleich; der Staging-E2E (HUB_KINDS) deckt beide.
Code reference: frontend/src/lib/components/shared/wetter-tab/ampelModell.ts:248
Code reference: frontend/src/lib/components/organisms/wetter-tab/MetrikZeile.svelte:44
Code reference: frontend/src/lib/i18n/messages/de/wetter.json:84
Code reference: frontend/src/lib/i18n/messages/en/wetter.json:84
Code reference: frontend/src/lib/components/shared/wetter-tab/__tests__/fix3086_luftdruck_erklaersatz.test.ts:55
**Implementierer:** (Entwurf der Spec/Implementierung, siehe Diff)

### Runde 2
**Adversary:** Bestandstests geprueft: fix2955 AC-1 wurde nur fuer pressure auf den neuen Satz umgestellt, die uebrigen drei Vorboten (wind_chill, cloud_total, dewpoint) pruefen weiter den alten Satz, Untertitel und rechte Beschriftung unveraendert: aussagekraeftig, kein Spiegel. wetter_tab_i18n und deutsch_unveraendert: nur der neue Schluessel in den Freigabelisten, jede andere Aenderung bleibt rot. Protokoll-Token: `werte: {}`, kein Token im Satz, Katalog-Platzhaltermenge leer in beiden Sprachen. Andere Metriken: M2/M3 zeigen, dass AC-3 und AC-4 jede Ausweitung fangen. Luecke F001 geschlossen: Test `Adversary: Weiche des Erklaersatzes` in fix3086_luftdruck_erklaersatz.test.ts; mit M4 rot, Original gruen (10 pass).
Code reference: frontend/src/lib/components/shared/wetter-tab/ampelModell.ts:249
Code reference: frontend/src/lib/components/shared/wetter-tab/__tests__/fix2955_metrik_inhalte.test.ts:127
Code reference: frontend/src/lib/components/organisms/__tests__/wetter_tab_i18n.test.ts:175
Code reference: frontend/src/lib/i18n/__tests__/deutsch_unveraendert.test.ts:565
**Implementierer:** keine Rueckfrage.

## Herkunft der Vorbedingungen

Keine Vorbedingungen aus Fremdquellen: Eigenschaften (is_precursor, display_only) stammen aus der echten /api/metrics-Antwort (live()), nicht aus Annahmen.

## Findings
Finding: F001 | Severity: LOW | Category: edge_case | Code reference: frontend/src/lib/components/shared/wetter-tab/ampelModell.ts:248 | Description: Die Klausel `!eig?.alertable` der neuen Zeile liess sich entfernen, ohne dass ein Test rot wurde (M4, 104 pass). | Spec requirement: AC-3/AC-4 (Satzwahl nur fuer Vorbote ohne Ampel) | Conflict: ungeschuetzte Weiche. | Remediation: behoben, Test `Adversary: Weiche des Erklaersatzes` (M4 rot, Original gruen).

## Confirmations
Confirmation: AC: AC-1 | Code reference: frontend/src/lib/components/shared/wetter-tab/ampelModell.ts:248 | Evidence: 248 / fix3086 Test AC-1 Deutsch | Status: CONFIRMED
Confirmation: AC: AC-2 | Code reference: frontend/src/lib/components/shared/wetter-tab/ampelModell.ts:248 | Evidence: 248 / Test AC-2 Englisch | Status: CONFIRMED
Confirmation: AC: AC-3 | Code reference: frontend/src/lib/components/shared/wetter-tab/ampelModell.ts:248 | Evidence: 249 / Test AC-3, M2 rot | Status: CONFIRMED
Confirmation: AC: AC-4 | Code reference: frontend/src/lib/components/shared/wetter-tab/ampelModell.ts:248 | Evidence: 250 / Test AC-4, M3 rot | Status: CONFIRMED
Confirmation: AC: AC-5 | Code reference: frontend/src/lib/components/shared/wetter-tab/ampelModell.ts:248 | Evidence: unveraendert / Test AC-5 und fix2955 | Status: CONFIRMED
Confirmation: AC: AC-6 | Code reference: frontend/src/lib/components/shared/wetter-tab/ampelModell.ts:248 | Evidence: de/en wetter.json:84 / Test AC-6, M6/M7 rot | Status: CONFIRMED

## Verdict

═══════════════════════════════════════
VERDICT: VERIFIED
═══════════════════════════════════════
Tests: 104 pass (plus 1 neuer Adversary-Test, 10 pass in der Neuen Datei), 0 failed
Mutationen: 7, alle rot ausser M4 (jetzt geschlossen)
Checklist: 6/6 points proven

## Geprüfte Dateien

- sha256:5e834bb7e2801785ce8dae624b82bf2ac34b6d68a37a8ec0f09a61bcd4fe93a6  frontend/src/lib/components/organisms/__tests__/wetter_tab_i18n.test.ts
- sha256:6fbbd8cad48d351d03b794d17fa234f2c083ad78a4e35b084a39a362dee85762  frontend/src/lib/components/organisms/wetter-tab/MetrikZeile.svelte
- sha256:4dad0fd77b6a4d0d0b36a5e53da09e9134fd859408d3a77bdb898cf36e1eb2fe  frontend/src/lib/components/shared/wetter-tab/__tests__/fix2955_metrik_inhalte.test.ts
- sha256:0df25d28583acf5136756b8894a0eccd43d511f336b3f57c176bae824ad3452c  frontend/src/lib/components/shared/wetter-tab/__tests__/fix3086_luftdruck_erklaersatz.test.ts
- sha256:b7b5fa13675c936f61faad84fc693848340e58351b5358f84bbba89e1296fe52  frontend/src/lib/components/shared/wetter-tab/ampelModell.ts
- sha256:89b4b13caa49ef50e05d7664628804a727469a4f28bbaa3e52e8aa0c8f354374  frontend/src/lib/i18n/__tests__/deutsch_unveraendert.test.ts
- sha256:27c8858d2e2e152ec777d8db83eb6fec2a976c0fa0858ffb09d0d75d3f8eb160  frontend/src/lib/i18n/messages/de/wetter.json
- sha256:2e4b589f0e225769c051f30cd6117bda7274244647800d0f837bd01ee15e32c6  frontend/src/lib/i18n/messages/en/wetter.json

## Prüfbasis

- base: f6b5152b0192c75794f2b5abed754f2d0e9fab59
- blob:e55e7e76bd033af78866de2ba961ca14ef3a4ac4  frontend/src/lib/components/organisms/__tests__/wetter_tab_i18n.test.ts
- blob:05528a50f4acfe04f3f8fc37792f68bebdedfbc4  frontend/src/lib/components/organisms/wetter-tab/MetrikZeile.svelte
- blob:aa84ae3eb4999d3d1a8d11a6c9d451c3d900cf5a  frontend/src/lib/components/shared/wetter-tab/__tests__/fix2955_metrik_inhalte.test.ts
- blob:dceff66a7ef8e8c57f10cc7483e6fbf20d3331b5  frontend/src/lib/components/shared/wetter-tab/__tests__/fix3086_luftdruck_erklaersatz.test.ts
- blob:1055f75fa59edfe81bc7b3312c7d901f0baf69af  frontend/src/lib/components/shared/wetter-tab/ampelModell.ts
- blob:af3fae8ab264f38ae39910c4d1024fdc8873b431  frontend/src/lib/i18n/__tests__/deutsch_unveraendert.test.ts
- blob:5f6f8c93cdf52ae0f98bc682cdac3c3aa111a6da  frontend/src/lib/i18n/messages/de/wetter.json
- blob:dbdc9e560c40c86285185cac8004d8e074f8fef9  frontend/src/lib/i18n/messages/en/wetter.json
