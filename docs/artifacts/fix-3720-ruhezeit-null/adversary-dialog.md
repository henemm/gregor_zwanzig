# Adversary Dialog — fix-3720-ruhezeit-null
Spec: docs/specs/modules/fix_3720_ruhezeit_mindestwert.md
Datum: 2026-12-03 06:18

## Checkliste
- [x] **Input:** Ruhezeit leer, 0 (Altbestand), 10/12 (Altbestand), 15, 30, 120 in Trip bzw. Ortsvergleich.
- [x] **Output:** Mail-Satz nennt die tatsächlich geltende Dauer (leer ⇒ „2 Stunden“, 30 ⇒ „30 Minuten“,
- [x] **Side effects:** keine Datenänderung an Bestand; keine Änderung der Drossel-Semantik.
- [x] **AC-1:** Given ein Trip ohne eingestellte Ruhezeit / When ein Radar-Alarm per E-Mail versendet wird / Then nennt die Mail „höchstens einmal in 2 Stunden“ und die Drossel arbeitet mit denselben 120 Minuten.
- [x] **AC-2:** Given ein Ortsvergleich mit leerer Ruhezeit (Feld fehlt oder `null`) / When ein Radar-Alarm versendet wird / Then bricht der Versand nicht ab und die Mail nennt „höchstens einmal in 2 Stunden“.
- [x] **AC-3:** Given ein Trip oder Ortsvergleich mit gespeicherter Ruhezeit 30 Minuten / When ein Radar-Alarm versendet wird / Then nennt die Mail „höchstens einmal in 30 Minuten“ (DE) bzw. die englische Entsprechung.
- [x] **AC-4:** Given ein Altbestand mit Ruhezeit 0 (bedeutet weiter „keine Drossel“) / When ein Radar-Alarm versendet wird / Then steht in der Mail kein Satz über eine Mindestdauer, weder „2 Stunden“ noch „0 Stunden“.
- [x] **AC-5:** Given der Reiter Zustellung (Trip oder Ortsvergleich) / When der Nutzer im Feld Ruhezeit einen Wert unter 15 eintippt und das Feld verlässt / Then wird nichts gespeichert und das Feld zeigt wieder den zuletzt gespeicherten Wert; Eingaben ab 15 werden gespeichert. auf den gespeicherten Wert zurück, 15 wird gespeichert; zusätzlich dasselbe für die Karte im Alarme-Reiter beim Anlegen. Das Attribut `min=15` zählt nicht als Verhaltensnachweis.
- [x] **AC-6:** Given ein Nutzer sendet über die API eine Ruhezeit unter 15 für einen Trip oder Ortsvergleich (Anlegen oder Ändern) / When der Server die Anfrage verarbeitet / Then antwortet er mit Fehler 400 (`alert_cooldown_zu_klein`) und speichert nichts; fehlender oder leerer Wert und Werte ab 15 werden akzeptiert.
- [x] **AC-7:** Given ein bestehender Trip oder Vergleich mit gespeicherter Ruhezeit 10 / When der Nutzer ein anderes Feld speichert und die 10 unverändert mitgesendet wird / Then gelingt das Speichern und die Ruhezeit bleibt 10; eine Änderung auf einen anderen Wert unter 15 wird abgelehnt.
- [x] **AC-8:** Given eine echt zugestellte Radar-Mail auf Staging / When der Radar-Mail-Prüfer mit `--konfig` gegen die Konfiguration läuft / Then gilt bei leerer Ruhezeit „120 Minuten“ als Soll, bei 0 „kein Cooldown-Satz“, und der Lauf endet mit Exit 0.

## Dialog

### Runde 1
**Adversary:** Tests im Worktree (Ausgaben: adversary-pytest.txt, adversary-go.txt, adversary-node.txt, adversary-regression.txt): Python 3 neue Dateien + Einstellungs-Abgleich gruen, Go `-run 3720` ok, Frontend `node --test` 23/23 pass, Regression (integration/test_trip_alert, stumme_ausfaelle, alarm_zweisprachig, alarm_bausteine_nutzersprache) ohne Fehler. Code-Pruefung je Datei:
Code reference: src/services/radar_alert_service.py:33 (`effective_cooldown_minutes`, None => Default, 0 bleibt 0) und :46 (`cooldown_display_text`: wirksam <=0 => leerer Satz, Renderer laesst ihn weg). AC-1/AC-4 belegt; Drossel-Semantik #181 unveraendert (0 wird nicht auf Default gebogen).
Code reference: src/services/trip_alert.py:1762 (`_effective_cooldown`, Standard throttle_hours*60) und :2748 (Mail nutzt `_cooldown_display` mit demselben throttle_hours): Anzeige und Drossel lesen EINE Aufloesung (AC-1).
Code reference: src/services/compare_radar_alert.py:103 (`_format_cooldown_display(None)` => Standard statt TypeError) und :235 (Versand-Drossel gleiche Aufloesung): AC-2.
Code reference: src/services/compare_alert_preview_service.py:176 (Vorschau reicht None unveraendert, gleiche Aufloesung).
Code reference: .claude/hooks/radar_alert_mail_validator.py:203 (leer/None => 120, 0 zulaessig, negativ/Nicht-Ganzzahl => Exit 2), :232 (`_dauer_fehler`: bei 0 ist jeder Cooldown-Satz ein Fehler) und :342 (P-4 entfaellt bei Soll 0): AC-8 Logik.
Code reference: internal/handler/alert_cooldown.go:17 (nil ok, unveraenderter Bestand ok, sonst <15 => 400 `alert_cooldown_zu_klein`).
Code reference: internal/handler/trip.go:299 (POST/Upsert, Bestand nur aus der Ablage des eigenen Nutzers) und :473 (PUT, nur wenn Set und nicht Null).
Code reference: internal/handler/compare_preset.go:267 (POST, Bestand nil) und :465 (PUT/PATCH, original gegen updated); internal/handler/briefing_subscription.go:297 (Briefings-PUT).
Code reference: frontend/src/lib/components/shared/zustellung-tab/zustellungModell.ts:23 (EINE Konstante, `ruhezeitGueltig` mit Ganzzahlpruefung); StilleStunden.svelte und AlertCooldownCard.svelte (Anlegen-Pfad ueber AlarmeTab) nutzen sie.
Code reference: internal/handler/briefing_subscription.go:297 (Briefings-PUT, gleicher Baustein wie Vergleichs-PUT)
Code reference: src/services/trip_alert.py:2748 (Trip-Mail nutzt gemeinsame Anzeige-Aufloesung)
Schreibwege-Inventur: Aufrufer von SaveTrip/SaveComparePreset gegrept; weather_config.go, Archiv-/Status-Handler und Migrationen fassen die Ruhezeit nicht an. Das Frontend sendet in Zustellung nur geaenderte Felder (zustellungSpeicherung.ts:78), der Alarme-Tab sendet den Bestand unveraendert (erlaubt).
Edge Cases: 0/negativ/1/14 abgelehnt, 15/leer/null ok, Upsert mit Bestand 10 ok, Aenderung 10->12 400, Bestand eines anderen Nutzers zaehlt nicht (Test BestandFremdesNutzersZaehltNicht), DE/EN ueber Katalog (AC-3-Tests).
**Implementierer:** keine Rueckfrage noetig.

### Runde 2 - Mutations-Gegenprobe
**Adversary:** 28 Verfaelschungen per String-Ersetzung, Sicherungskopien im Scratchpad, nach jeder Mutation Byte-Vergleich gegen die Kopie und am Ende `git diff` ohne unstaged Aenderungen. ALLE 28 von den Tests gefangen:
- Aufloesung: 0 => Default (M01), 0 zeigt Satz (M02), Trip-Anzeige ignoriert throttle_hours (M03), Trip-Mail ohne gemeinsame Anzeige (M04), Drossel-Default hartverdrahtet (M05), Vergleich Anzeige-Default 0 (M06), Versand-Default 60 (M07), Vorschau-Default 0 (M08).
- Pruefer: leer => undefiniert (M09), 0 abgelehnt (M10), P-4 immer erzwungen (M11), 0 mit Satz erlaubt (M12).
- Go: Minimum 10 (M13), Bestandsausnahme entfernt (M14), nil abgelehnt (M15), Trip-PUT-Pruefung entfernt (M16), Trip-POST entfernt (M17), Upsert-Bestand nil (M18), Vergleich-POST entfernt (M19), Vergleich-PUT entfernt (M20), Briefings-PUT entfernt (M21), Vergleich-PUT Bestand nil (M22).
- Frontend: Konstante 0 (M23), Ganzzahlpruefung weg (M24), Karte ohne Ruecksetzung (M25), Karte nimmt <15 an (M26), Zustellung ohne Ruecksetzung (M27), Zustellung nimmt >=0 an (M28).
Zweite Pflichtfrage: Tests pruefen an der Wirkungsstelle (echter TripAlertService-Lauf mit gerenderter Mail plus Sperrzeit-Drossel, echte Go-Handler mit Dateistore); kein Mock-Theater erkennbar.
**Implementierer:** keine offenen Punkte.

## Herkunft der Vorbedingungen

| Feld | Test-Zuweisung | Produktions-Schreibstellen | Bedingung davor | Test für diesen Weg |
|---|---|---|---|---|
| alert_cooldown_minutes | tests/test_3720_ruhezeit_mail_satz.py (Trip/Vergleich mit None, 0, 30, 120) | 5 — internal/handler/trip.go (POST, PUT), compare_preset.go (POST, PUT), briefing_subscription.go (PUT) | neuer Wert unter 15 abgelehnt; None und unveraenderter Bestand des eigenen Nutzers erlaubt | internal/handler/alert_cooldown_3720_test.go (Upsert, PUT, zwei Nutzer) |


- Testdaten (Ruhezeit None/0/30/120/10) werden in den Tests selbst erzeugt, kein Bestand aus Prod/Staging; frische Test-Nutzer je Lauf.
- Bestandswert 10/12 stammt aus der Spec (Prod-Altbestand), im Test als vorab gespeicherte Datei nachgestellt.
- AC-8 (echt zugestellte Staging-Mail mit `--konfig`): hier NICHT pruefbar (Push noetig). Validator-Logik ueber tests/test_radar_alert_mail_validator_3720.py belegt, Staging-Lauf offen fuer /e2e-verify.

## Findings

Keine CRITICAL/HIGH/MEDIUM.
- F001 LOW (edge_case, bewusst):
Code reference: src/services/compare_alert.py:328 behaelt eigene Aufloesung (Spec: Abweichungs-Alarm nennt keine Dauer). Kein Handlungsbedarf.
- F002 LOW (offen): Frontend nur per node --test auf Logikebene belegt, nicht im Browser; Sichtpruefung in /e2e-verify.

## Verdict

VERDICT: VERIFIED (Vorbehalt: AC-8 Staging-Lauf offen fuer /e2e-verify)
Tests: Python 3 Dateien + Abgleich gruen, Go -run 3720 ok, node 23/23 pass. Mutationen 28/28 gefangen. Regressionen: keine.

## Geprüfte Dateien

- sha256:ecb8825865615487eabb778f93910e3267aa449841a961cc77a821dad0e35547  .claude/hooks/radar_alert_mail_validator.py
- sha256:cf1f6b5461053a2acadee6ea5b190883edb5b7643031f15f4603508066b2c1a8  frontend/src/lib/components/shared/zustellung-tab/zustellungModell.ts
- sha256:433f52334b9580cc851180de6e6300f935ddda1c18b45c32da834d6bfd94b9f9  internal/handler/alert_cooldown.go
- sha256:9300879f744ef974a084877ad555832ce695abc1bc4371b429487566e05878e1  internal/handler/briefing_subscription.go
- sha256:9e8175cdf84a8526976b1eb973b446ac2c37ccbe7974c941e92f8d389d67ef26  internal/handler/compare_preset.go
- sha256:4f78921da9b77b93ef3b3c796cf213785aefdee14addd21bb39b433cfdb59e1c  internal/handler/trip.go
- sha256:e2b7d74c43ce1007d1b29e40d116e1754c299d231c7a1d0c07ce66aedc8a6464  src/services/compare_alert.py
- sha256:24ce38f42c9cd7e66112ec09a8f7b261e7b3ad0dbcc26e7184f8c2d94682b224  src/services/compare_alert_preview_service.py
- sha256:5bf1b3054b8d67102b5014cd3cf6b78e597d328513d5a5eb0f4e2daf8aa641f7  src/services/compare_radar_alert.py
- sha256:912abf200f9906765708eae78898926f56736d2a105d53a2fcd731bc5c9d83b7  src/services/radar_alert_service.py
- sha256:d393118e2cb3ca721fdb090b2662696cd8ce7cab3175f9e8777af32f9b0423f1  src/services/trip_alert.py

## Prüfbasis

- base: 455eaf749fa2d2b5643eebe4420898098b3a4b11
- blob:f205dc49b9a0a5a4e532192c8dbd1c654bd68e1f  .claude/hooks/radar_alert_mail_validator.py
- blob:f7ac4e6dce8a5198968e7b0c4a7e299f233e5cd9  frontend/src/lib/components/shared/zustellung-tab/zustellungModell.ts
- blob:925590c87e578da438169039658c18a343784e32  internal/handler/alert_cooldown.go
- blob:dbb5920cc243ecb580db29d57f7130b9a68ec6e2  internal/handler/briefing_subscription.go
- blob:1b224344bae795f931bef0220e2bfc99db9c222b  internal/handler/compare_preset.go
- blob:dda46723f9660d3eab93cebe51f560e70f1c30cf  internal/handler/trip.go
- blob:99b1f1c1f15718de7aa3498987c611e1190d5992  src/services/compare_alert.py
- blob:8bdfd238a4a6e37cf5743779e64e76c603402ac5  src/services/compare_alert_preview_service.py
- blob:2f9069996e5f32444fcd74d73e48fa27b128deb7  src/services/compare_radar_alert.py
- blob:7dded570d21ec6bf3a95b35f58b2d8bcf312d235  src/services/radar_alert_service.py
- blob:bed47f2ef68be122b0a71dcdb3c14291587dafda  src/services/trip_alert.py
- fp:4a5851fcf7af0ce6a7ab8e60c7599d3f2c25672b83881bb512560023588e0244  .claude/hooks/radar_alert_mail_validator.py
- fp:6e065b8ebc9967f6f3f498975decfa7e2e62fc9431e14ff305c04aff4a6e7913  frontend/src/lib/components/shared/zustellung-tab/zustellungModell.ts
- fp:f1d7f7ec0c65c1df1d6444b7692d1df45ea9c1c47841af056d9650a8b676d2b8  internal/handler/alert_cooldown.go
- fp:27b56a45e00b1c0f190185df3ce521f5eb50c318d9ffa62f29e4258285b7d4b0  internal/handler/briefing_subscription.go
- fp:2de727162ca1db366944bbc8fe3f209c813c9650719f9390b46f067c038d091e  internal/handler/compare_preset.go
- fp:3ccf24aaf1bd730a8b95a212b0512264c00326f90fa50e69ec7b515512b22f20  internal/handler/trip.go
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  src/services/compare_alert.py
- fp:47120483119c305839a24fa4b6407259d9a5c477cf2f052cddee39dd72dc0764  src/services/compare_alert_preview_service.py
- fp:4106486f198bbe389c51d78dd08e46cc65645e5780e921cd6f49067507115ecc  src/services/compare_radar_alert.py
- fp:dacd7b753f8da4580682fa0e5c012afeb302bf79a9911d7c012dcb37d7e97097  src/services/radar_alert_service.py
- fp:0bf403e7189f57962544fd1445310c1c06b3c59903d2a346eae0612b01f728cf  src/services/trip_alert.py

## Geprüfte Dateien

- sha256:ecb8825865615487eabb778f93910e3267aa449841a961cc77a821dad0e35547  .claude/hooks/radar_alert_mail_validator.py
- sha256:cf1f6b5461053a2acadee6ea5b190883edb5b7643031f15f4603508066b2c1a8  frontend/src/lib/components/shared/zustellung-tab/zustellungModell.ts
- sha256:433f52334b9580cc851180de6e6300f935ddda1c18b45c32da834d6bfd94b9f9  internal/handler/alert_cooldown.go
- sha256:9300879f744ef974a084877ad555832ce695abc1bc4371b429487566e05878e1  internal/handler/briefing_subscription.go
- sha256:9e8175cdf84a8526976b1eb973b446ac2c37ccbe7974c941e92f8d389d67ef26  internal/handler/compare_preset.go
- sha256:4f78921da9b77b93ef3b3c796cf213785aefdee14addd21bb39b433cfdb59e1c  internal/handler/trip.go
- sha256:e2b7d74c43ce1007d1b29e40d116e1754c299d231c7a1d0c07ce66aedc8a6464  src/services/compare_alert.py
- sha256:24ce38f42c9cd7e66112ec09a8f7b261e7b3ad0dbcc26e7184f8c2d94682b224  src/services/compare_alert_preview_service.py
- sha256:5bf1b3054b8d67102b5014cd3cf6b78e597d328513d5a5eb0f4e2daf8aa641f7  src/services/compare_radar_alert.py
- sha256:912abf200f9906765708eae78898926f56736d2a105d53a2fcd731bc5c9d83b7  src/services/radar_alert_service.py
- sha256:d393118e2cb3ca721fdb090b2662696cd8ce7cab3175f9e8777af32f9b0423f1  src/services/trip_alert.py

## Prüfbasis

- base: 455eaf749fa2d2b5643eebe4420898098b3a4b11
- blob:f205dc49b9a0a5a4e532192c8dbd1c654bd68e1f  .claude/hooks/radar_alert_mail_validator.py
- blob:f7ac4e6dce8a5198968e7b0c4a7e299f233e5cd9  frontend/src/lib/components/shared/zustellung-tab/zustellungModell.ts
- blob:925590c87e578da438169039658c18a343784e32  internal/handler/alert_cooldown.go
- blob:dbb5920cc243ecb580db29d57f7130b9a68ec6e2  internal/handler/briefing_subscription.go
- blob:1b224344bae795f931bef0220e2bfc99db9c222b  internal/handler/compare_preset.go
- blob:dda46723f9660d3eab93cebe51f560e70f1c30cf  internal/handler/trip.go
- blob:99b1f1c1f15718de7aa3498987c611e1190d5992  src/services/compare_alert.py
- blob:8bdfd238a4a6e37cf5743779e64e76c603402ac5  src/services/compare_alert_preview_service.py
- blob:2f9069996e5f32444fcd74d73e48fa27b128deb7  src/services/compare_radar_alert.py
- blob:7dded570d21ec6bf3a95b35f58b2d8bcf312d235  src/services/radar_alert_service.py
- blob:bed47f2ef68be122b0a71dcdb3c14291587dafda  src/services/trip_alert.py
- fp:4a5851fcf7af0ce6a7ab8e60c7599d3f2c25672b83881bb512560023588e0244  .claude/hooks/radar_alert_mail_validator.py
- fp:6e065b8ebc9967f6f3f498975decfa7e2e62fc9431e14ff305c04aff4a6e7913  frontend/src/lib/components/shared/zustellung-tab/zustellungModell.ts
- fp:f1d7f7ec0c65c1df1d6444b7692d1df45ea9c1c47841af056d9650a8b676d2b8  internal/handler/alert_cooldown.go
- fp:27b56a45e00b1c0f190185df3ce521f5eb50c318d9ffa62f29e4258285b7d4b0  internal/handler/briefing_subscription.go
- fp:2de727162ca1db366944bbc8fe3f209c813c9650719f9390b46f067c038d091e  internal/handler/compare_preset.go
- fp:3ccf24aaf1bd730a8b95a212b0512264c00326f90fa50e69ec7b515512b22f20  internal/handler/trip.go
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  src/services/compare_alert.py
- fp:47120483119c305839a24fa4b6407259d9a5c477cf2f052cddee39dd72dc0764  src/services/compare_alert_preview_service.py
- fp:4106486f198bbe389c51d78dd08e46cc65645e5780e921cd6f49067507115ecc  src/services/compare_radar_alert.py
- fp:dacd7b753f8da4580682fa0e5c012afeb302bf79a9911d7c012dcb37d7e97097  src/services/radar_alert_service.py
- fp:0bf403e7189f57962544fd1445310c1c06b3c59903d2a346eae0612b01f728cf  src/services/trip_alert.py
