---
entity_id: fix_3720_ruhezeit_mindestwert
type: bugfix
created: 2026-12-02
updated: 2026-12-02
status: draft
version: "1.0"
workflow: fix-3720-ruhezeit-null
tags: [alarm, ruhezeit, cooldown, radar-mail, trip, vergleich, i18n]
---

# Fix #3720: Ruhezeit mit Mindestwert 15 Minuten, Mail nennt die tatsaechliche Drosselung

## Approval

- [ ] Approved

## Purpose

Die Radar-Alarm-Mail nennt bei Ruhezeit 0 oder leer eine Dauer, die nicht der echten Drosselung entspricht
(Trip: 0 zeigt „höchstens einmal in 2 Stunden“, gedrosselt wird gar nicht; Ortsvergleich: 0 zeigt „0 Stunden“,
leerer Wert im Vorgabe-JSON bricht den Versand mit TypeError ab). Produktentscheidung (PO, 2026-12-02,
bindend): Die Ruhezeit hat künftig einen Mindestwert von 15 Minuten für Trip und Ortsvergleich; Anzeige und
Drossel lesen dieselbe Auflösung, sodass die Mail immer die tatsächlich geltende Dauer nennt.

## Source

- **File:** `src/services/radar_alert_service.py`, `src/services/compare_radar_alert.py`
- **Identifier:** `_cooldown_display`, `_format_cooldown_display` (neu: gemeinsame Funktion „wirksame Ruhezeit“)

Schicht-Hinweis: Frontend (`frontend/src/...`), Go-API (`internal/handler/`), Python-Core (`src/services/`),
Prüfer (`.claude/hooks/`). Die Python-API (`api/`) schreibt `alert_cooldown_minutes` nicht (Grep: nur Lesen in
`src/services/*`, `src/app/loader.py`, `models.py`, `trip.py`); die MCP-Werkzeuge (`internal/mcp/werkzeuge.go`)
enthalten kein Ruhezeit-Feld. Einzige Schreibwege sind daher die Go-Handler für Trip und Vergleich (POST und
PUT/PATCH) sowie der Briefings-Pfad, der denselben Trip-Handler nutzt.

Querschnitts-Prüfpunkte:

- **Trip/Ortsvergleich-Teilung:** Beide Seiten teilen Frontend-Baustein (`StilleStunden.svelte` im geteilten
  Reiter Zustellung; `AlarmeTab.svelte` mit `context`), die Python-Auflösung und denselben Validierungsbaustein
  in Go. Kein neues Pendant, keine einseitige Anlage.
- **Mandantentrennung:** Go-Handler-Tests mit zwei Nutzern (Ablehnung bei Nutzer A ändert Daten von Nutzer B
  nicht); `user_id` aus dem Auth-Kontext.
- **Kanäle:** Der Cooldown-Satz steht im Radar-Alarm (E-Mail-Text); Telegram, SMS und Premium-SMS tragen den
  Satz heute nicht (Kurzformen) und ändern sich nicht. Die Drossel selbst wirkt kanalübergreifend unverändert.

## Estimated Scope

- **LoC:** ca. +260 / -40 (davon Tests ca. 170)
- **Files:** 21 (inkl. 5 Testdateien und 4 i18n-Kataloge)
- **Effort:** medium

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `src/services/throttle_store.py` | module | Drossel; `0`/None bedeutet weiter „keine Drossel“ (#181), bleibt unangetastet |
| `src/services/trip_alert.py` (Z. 1762-1806) | module | Trip-Drossel: `alert_cooldown_minutes` sonst `throttle_hours*60`; nutzt künftig die gemeinsame Auflösung |
| `src/output/renderers/alert/render.py` (Z. 853) | module | Lässt den Cooldown-Satz weg, wenn `cooldown_display` leer ist (bleibt unverändert) |
| `src/i18n/messages/{de,en}/alarm.json` | i18n | bestehender Satz `alarm.radar.cooldown_praefix`, `alarm.dauer.*` (kein neuer Satz nötig) |
| `frontend/src/lib/i18n/messages/{de,en}/zustellung.json`, `alarme.json` | i18n | neuer Hinweistext zum Mindestwert |
| `.claude/hooks/radar_alert_mail_validator.py` | hook | Prüfer #3628, Soll für Ruhezeit |
| `docs/reference/mail_validators.md` | doc | Prüfer-Doku |
| #181, #1213 AC-7, #2667, #3628 | Specs/Issues | Semantik 0, Anzeige = Drossel, geteilter Baustein, Prüfer-Soll |

## Implementation Details

**1. Gemeinsame Auflösung (Python).** Eine Funktion „wirksame Ruhezeit in Minuten“ (z. B. in
`src/services/radar_alert_service.py`, von `compare_radar_alert.py`, `compare_alert_preview_service.py` und
`trip_alert.py` genutzt): `None`/fehlend ⇒ Standard 120 (Trip: `throttle_hours*60`, Vergleich:
`_DEFAULT_COOLDOWN_MINUTES`, beides aus dieser einen Funktion), sonst der Wert. Drossel und Anzeige rufen sie
auf; die Backend-Semantik von `0` („keine Drossel“, #181; ca. 17 Testdateien nutzen sie) bleibt unverändert.

**2. Anzeige.** Wert > 0 ⇒ bestehender Satz „höchstens einmal in <Dauer>“ (DE/EN über Katalog). Wert 0 (nur
Altbestand/Tests) ⇒ `cooldown_display` leer, der Renderer lässt den Satz weg, es erscheint keine falsche Dauer.
`None` im Vergleichs-Preset ⇒ 120 statt TypeError (`_format_cooldown_display`). Die Vorschau
(`compare_alert_preview_service.py`) nutzt dieselbe Funktion.

**3. Frontend (geteilt für Trip und Vergleich).**
- `StilleStunden.svelte`: Feld `min="15"`; die Prüfung `n >= 0` wird an beiden Stellen
  (`cooldownEingabe`, `cooldownUebernehmen`) zu `n >= 15`. Eingaben < 15 werden nicht gemeldet/gespeichert;
  beim Verlassen springt das Feld auf den gespeicherten Wert zurück. Die Mindestwert-Konstante liegt einmal in
  `zustellungModell.ts` und wird an beiden Stellen genutzt.
- `AlertCooldownCard.svelte` ist weiter erreichbar (eingebunden in `shared/AlarmeTab.svelte`, Zeile 587, das
  `TripNewEditor.svelte` und `CompareNewEditor.svelte` im Anlegen-Modus nutzen): `min="15"`; Werte < 15
  werden nicht in `cooldown_minutes` übernommen (leer bleibt `undefined` = Standard).
- Hinweistext (DE/EN, nur über den Katalog): Der bestehende Untertitel im Reiter Zustellung
  („derselben Metrik“) wird um „mindestens 15 Minuten“ ergänzt (`zustellung.anpassen.cooldown_sub`,
  `alarme.cooldown.hinweis`); kein eigener Fehlertext, weil die Rücksetzung beim Verlassen dem heutigen
  Verhalten ungültiger Eingaben entspricht. Test `keine_hartkodierten_nutzertexte` bleibt grün.

**4. Go-API.** Ein gemeinsamer Baustein (neue Datei `internal/handler/alert_cooldown.go`) prüft: neuer Wert
`< 15` ⇒ 400 mit Fehlercode `alert_cooldown_zu_klein` (i18n-Katalog der Fehlermeldungen DE/EN); `nil`/fehlend
bleibt erlaubt (= Standard 120); ein **unveränderter Bestandswert** (neuer Wert == gespeicherter Wert, z. B.
10) bleibt erlaubt, damit das Speichern anderer Felder nie scheitert. Angewendet in
- `internal/handler/trip.go`: Update (Stelle um `ApplyPtr`, Z. ~534, Vergleich gegen `existing`), Anlegen
  (POST, neuer Trip hat keinen Bestand ⇒ jeder Wert < 15 abgelehnt) und der Briefings-Pfad (nutzt denselben
  Handler);
- `internal/handler/compare_preset.go`: Anlegen (vor/neben `validateComparePreset`, Z. ~258) und Update
  (Z. ~453, Vergleich `original` vs `updated`, Muster wie `presetGrenzenVerletzt`).
`null` im Body (Feld leeren) bleibt erlaubt. Keine Datenmigration; Bestandswerte (Prod: 10, 12, 30, 60)
bleiben unverändert, die Mail nennt immer die tatsächlich geltende Dauer.

**5. Prüfer.** `.claude/hooks/radar_alert_mail_validator.py` (`soll_aus_konfig`, `_SOLL_UNDEFINIERT`): leer ⇒
Soll 120 Minuten; 0 ⇒ Soll „kein Cooldown-Satz in der Mail“ statt „Soll nicht definiert (siehe #3720)“;
Doku `docs/reference/mail_validators.md` entsprechend nachziehen. Mail-Inhalt ändert sich ⇒ Renderer-Commit-Gate
(Modus-Matrix-Test + Validator frisch grün) greift.

## Expected Behavior

- **Input:** Ruhezeit leer, 0 (Altbestand), 10/12 (Altbestand), 15, 30, 120 in Trip bzw. Ortsvergleich.
- **Output:** Mail-Satz nennt die tatsächlich geltende Dauer (leer ⇒ „2 Stunden“, 30 ⇒ „30 Minuten“,
  120 ⇒ „2 Stunden“); bei 0 entfällt der Satz. Oberfläche und API lehnen neue Werte < 15 ab.
- **Side effects:** keine Datenänderung an Bestand; keine Änderung der Drossel-Semantik.

## Test Plan

### Automated Tests (TDD RED)

- [ ] Python `tests/test_3720_ruhezeit_mail_satz.py` (neu, ohne Mock): gerenderte Radar-Alarm-Mail DE und EN
  für Trip und Vergleich mit 0, None, 30, 120 — heute rot (0 ⇒ „2 Stunden“ bzw. „0 Stunden“, None ⇒
  TypeError im Vergleich).
- [ ] Python (gleiche Datei): Anzeige und Drossel nutzen dieselbe Auflösung (Leerwert Trip ⇒ 120 in beiden;
  `is_throttled` mit 0 bleibt „nicht gedrosselt“).
- [ ] Python `tests/test_3720_vorschau_ruhezeit.py` (neu): `compare_alert_preview_service` mit None/0/30.
- [ ] Go `internal/handler/alert_cooldown_3720_test.go` (neu): Trip PUT/POST und Vergleich PUT/POST mit 14 ⇒ 400
  `alert_cooldown_zu_klein`, 15 ⇒ 200, fehlend/null ⇒ 200, Bestandswert 10 bei Änderung eines anderen Feldes
  ⇒ 200 und 10 bleibt; zwei Nutzer (Ablehnung bei A lässt B unberührt).
- [ ] Frontend `frontend/src/lib/components/organisms/zustellung-tab/__tests__/ruhezeit_mindestwert_3720.test.ts`
  (neu, `node --test`): Feldlogik — 14 ⇒ nicht gemeldet, 15 ⇒ gemeldet, Verlassen mit 5 ⇒ Rücksetzung auf
  gespeicherten Wert, `min=15`; analog `AlertCooldownCard`.
- [ ] Prüfer-Test `tests/test_radar_alert_mail_validator_3720.py` (neu): `soll_aus_konfig` leer ⇒ 120,
  0 ⇒ „kein Cooldown-Satz“.
- [ ] E2E auf Staging: Radar-Mail-Validator mit `--konfig` gegen echt zugestellte Mail (Trip und Vergleich).

## Acceptance Criteria

- **AC-1:** Given ein Trip ohne eingestellte Ruhezeit / When ein Radar-Alarm per E-Mail versendet wird / Then
  nennt die Mail „höchstens einmal in 2 Stunden“ und die Drossel arbeitet mit denselben 120 Minuten.
  - Test: gerenderte Trip-Mail DE und EN ohne Ruhezeit sowie Drossel-Abfrage mit derselben Auflösung.

- **AC-2:** Given ein Ortsvergleich mit leerer Ruhezeit (Feld fehlt oder `null`) / When ein Radar-Alarm
  versendet wird / Then bricht der Versand nicht ab und die Mail nennt „höchstens einmal in 2 Stunden“.
  - Test: gerenderte Vergleichs-Mail DE und EN mit Ruhezeit None; heute TypeError.

- **AC-3:** Given ein Trip oder Ortsvergleich mit gespeicherter Ruhezeit 30 Minuten / When ein Radar-Alarm
  versendet wird / Then nennt die Mail „höchstens einmal in 30 Minuten“ (DE) bzw. die englische Entsprechung.
  - Test: gerenderte Mail für Trip und Vergleich mit 30 und 120 in beiden Sprachen.

- **AC-4:** Given ein Altbestand mit Ruhezeit 0 (bedeutet weiter „keine Drossel“) / When ein Radar-Alarm
  versendet wird / Then steht in der Mail kein Satz über eine Mindestdauer, weder „2 Stunden“ noch „0 Stunden“.
  - Test: gerenderte Mail Trip und Vergleich mit 0, DE und EN, ohne Cooldown-Satz; Alarm wird nicht gedrosselt.

- **AC-5:** Given der Reiter Zustellung (Trip oder Ortsvergleich) / When der Nutzer im Feld Ruhezeit einen
  Wert unter 15 eintippt und das Feld verlässt / Then wird nichts gespeichert und das Feld zeigt wieder den
  zuletzt gespeicherten Wert; Eingaben ab 15 werden gespeichert.
  - Test: Verhaltenstest der Feldlogik: Eingabe 14, 0 und leer wird nicht gespeichert und springt beim Verlassen
    auf den gespeicherten Wert zurück, 15 wird gespeichert; zusätzlich dasselbe für die Karte im Alarme-Reiter
    beim Anlegen. Das Attribut `min=15` zählt nicht als Verhaltensnachweis.

- **AC-6:** Given ein Nutzer sendet über die API eine Ruhezeit unter 15 für einen Trip oder Ortsvergleich
  (Anlegen oder Ändern) / When der Server die Anfrage verarbeitet / Then antwortet er mit Fehler 400
  (`alert_cooldown_zu_klein`) und speichert nichts; fehlender oder leerer Wert und Werte ab 15 werden
  akzeptiert.
  - Test: Go-Handler-Tests mit 14, 15, fehlend, `null` für Trip und Vergleich, mit zwei Nutzern.

- **AC-7:** Given ein bestehender Trip oder Vergleich mit gespeicherter Ruhezeit 10 / When der Nutzer ein
  anderes Feld speichert und die 10 unverändert mitgesendet wird / Then gelingt das Speichern und die
  Ruhezeit bleibt 10; eine Änderung auf einen anderen Wert unter 15 wird abgelehnt.
  - Test: Go-Handler-Test mit Bestandswert 10 (unverändert 200, geändert auf 12 ⇒ 400).

- **AC-8:** Given eine echt zugestellte Radar-Mail auf Staging / When der Radar-Mail-Prüfer mit `--konfig`
  gegen die Konfiguration läuft / Then gilt bei leerer Ruhezeit „120 Minuten“ als Soll, bei 0 „kein
  Cooldown-Satz“, und der Lauf endet mit Exit 0.
  - Test: Prüfer-Test für `soll_aus_konfig` plus E2E-Lauf auf Staging für Trip und Vergleich.

## Known Limitations

- Bestehende Werte unter 15 (PO-eigene Vergleiche/Briefings mit 10 und 12) bleiben bis zur Änderung durch
  den PO gültig; keine Migration.
- Ruhezeit 0 bleibt im Backend „keine Drossel“ (#181); sie ist über Oberfläche und API nicht mehr neu
  setzbar, nur noch als Altbestand oder in Tests vorhanden.
- Die Ruhezeit begrenzt nur Meldungen derselben Metrik; amtliche Warnungen und Radar greifen sie nicht
  (bestehendes Verhalten, `alarm.regen.cooldown`).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Ergänzung einer Eingabegrenze (PO-Entscheidung 2026-12-02) und Angleichung von Anzeige an
  bestehende Drossel-Semantik (#181, #1213 AC-7); keine Entscheidung über Kanäle, Provider, Datenmodell oder
  Auth wird geändert oder rückgängig gemacht.

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/services/radar_alert_service.py` | MODIFY | gemeinsame Auflösung „wirksame Ruhezeit“, `_cooldown_display` darauf umstellen |
| `src/services/compare_radar_alert.py` | MODIFY | None/0 sicher, gleiche Auflösung, `_format_cooldown_display` |
| `src/services/compare_alert_preview_service.py` | MODIFY | Vorschau nutzt dieselbe Auflösung |
| `src/services/trip_alert.py` | MODIFY | Drossel nutzt gemeinsame Auflösung (Z. 1762-1806, 2241) |
| `frontend/src/lib/components/organisms/zustellung-tab/StilleStunden.svelte` | MODIFY | min=15, Prüfung `n >= 15` an zwei Stellen |
| `frontend/src/lib/components/alerts-tab/AlertCooldownCard.svelte` | MODIFY | min=15, Werte < 15 nicht übernehmen |
| `frontend/src/lib/components/shared/zustellung-tab/zustellungModell.ts` | MODIFY | Konstante Mindest-Ruhezeit |
| `frontend/src/lib/i18n/messages/{de,en}/zustellung.json`, `alarme.json` | MODIFY | Hinweistext Mindestwert DE/EN |
| `internal/handler/alert_cooldown.go` | CREATE | gemeinsame Prüfung (Minimum 15, Bestandswert erlaubt) |
| `internal/handler/trip.go` | MODIFY | Prüfung bei Anlegen und Ändern |
| `internal/handler/compare_preset.go` | MODIFY | Prüfung bei Anlegen und Ändern |
| `internal/i18n` Fehlerkatalog (DE/EN) | MODIFY | Fehlercode `alert_cooldown_zu_klein` |
| `src/services/compare_alert.py` | UNCHANGED | eigene `_DEFAULT_COOLDOWN_MINUTES` (Abweichungs-Alarm, Z. 330) bleibt bewusst außerhalb: dieser Alarm nennt keine Ruhezeit-Dauer in der Mail, also kein Widerspruch Anzeige/Drossel; der Mindestwert 15 greift dort über Oberfläche und API |
| `.claude/hooks/radar_alert_mail_validator.py` | MODIFY | Soll leer = 120, 0 = kein Satz |
| `docs/reference/mail_validators.md` | MODIFY | Prüfer-Soll nachziehen |
| `tests/test_3720_ruhezeit_mail_satz.py`, `tests/test_3720_vorschau_ruhezeit.py`, `tests/test_radar_alert_mail_validator_3720.py` | CREATE | Kern-Schicht Python |
| `internal/handler/alert_cooldown_3720_test.go` | CREATE | Go-Handler-Tests, zwei Nutzer |
| `frontend/src/lib/components/organisms/zustellung-tab/__tests__/ruhezeit_mindestwert_3720.test.ts` | CREATE | Feldlogik (`node --test`) |

## Definition of Done

- AC-1 bis AC-8 durch die im Test Plan genannten Tests grün belegt (Kern-Schicht Python, Go, Frontend `node --test`).
- Radar-Mail-Prüfer kennt das Soll für leer (120) und 0 (kein Satz); kein „Soll nicht definiert (siehe #3720)“ mehr.
- Staging: echt zugestellte Radar-Mail (Trip und Ortsvergleich) besteht den Radar-Mail-Prüfer mit `--konfig`;
  API lehnt auf Staging eine Ruhezeit 14 mit 400 ab und nimmt 15 an.
- Prod-Deploy mit Selftest-Exit 0; Bestandswerte der Nutzer unverändert.

## Changelog

- 2026-12-02: Initial spec created (PO-Entscheidung: Mindest-Ruhezeit 15 Minuten)
- 2026-12-02: Validator-Warnungen eingearbeitet (Dateizahl, compare_alert.py abgegrenzt, AC-5 als Verhaltenstest)
