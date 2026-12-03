# Context: fix-3720-ruhezeit-null (Issue #3720)

## Request Summary

Radar-Alarm-Mail nennt bei Ruhezeit (Cooldown) 0 oder leer eine Dauer, die nicht der
tatsächlichen Drosselung entspricht. Trip: 0 → Mail „höchstens einmal in 2 Stunden“, gedrosselt
wird gar nicht. Ortsvergleich: 0 → „höchstens einmal in 0 Stunden“. Ziel: Mail-Satz und Drossel
lesen dieselbe Einstellung; für 0 ein sinnvoller Satz (oder 0 in der Oberfläche verbieten,
Produktentscheidung).

## Related Files

| Datei | Rolle |
|---|---|
| `src/services/radar_alert_service.py:25-36` | `cooldown_text()` (geteilt) und `_cooldown_display(trip)` mit `or 120` — Ursache Trip: `0 or 120` = 120 |
| `src/services/compare_radar_alert.py:65,103-112,232,448` | `_DEFAULT_COOLDOWN_MINUTES=120`, `preset.get(..., 120)`, `_format_cooldown_display(cooldown_minutes)` — Ursache Vergleich: 0 % 60 == 0 → „0 Stunden“; `None` im JSON → `cooldown_text(None)` TypeError |
| `src/services/compare_alert_preview_service.py:161-179` | Vorschau nutzt denselben Formatierer |
| `src/services/trip_alert.py:1762-1806,2241` | Drossel: `alert_cooldown_minutes if not None else throttle_hours*60` (throttle_hours Default 2, nirgends überschrieben) |
| `src/services/throttle_store.py:104-114` | `if not cooldown_minutes: return False` — 0/None = keine Drossel |
| `src/output/renderers/alert/render.py:853-863` | `_cooldown_text`: leerer `cooldown_display` ⇒ Satz entfällt komplett |
| `src/i18n/messages/{de,en}/alarm.json` | `alarm.radar.cooldown_praefix`, `alarm.dauer.*`, `alarm.regen.cooldown` |
| `.claude/hooks/radar_alert_mail_validator.py:179-215` | Prüfer #3628: Ruhezeit < 1 / leer ⇒ „Soll nicht definiert (siehe #3720)“ |
| `frontend/.../zustellung-tab/StilleStunden.svelte:20-33,57-64` | Ruhezeit-Feld, akzeptiert `n >= 0` |
| `frontend/.../alerts-tab/AlertCooldownCard.svelte:21` | `min="0"` |
| `internal/model/trip.go:131`, `internal/model/compare_preset.go:75` | `*int` omitempty — leer = Feld fehlt |

## Existing Patterns

- #181: `alert_cooldown_minutes = 0` bedeutet bewusst „keine Begrenzung“ (Drossel aus).
- #1213 AC-7: Anzeige und Drossel müssen denselben Cooldown-Wert lesen (Präzedenz für genau diesen Fehlertyp).
- #2667: ein geteilter Baustein `cooldown_text` für Trip und Vergleich.
- Renderer lässt den Cooldown-Satz weg, wenn `cooldown_display` leer ist.

## Dependencies / Dependents

- Mail-Inhalt ⇒ Renderer-Commit-Gate + Radar-Mail-Validator (#3628) betroffen; Validator muss danach für 0 ein Soll kennen (Handtabelle) statt „Soll nicht definiert“.
- Leerwert: Trip-Drossel nimmt `throttle_hours*60` (=120), Anzeige 120 — heute zufällig gleich, aber über zwei getrennte Konstanten.

## Existing Specs

- `docs/specs/modules/feat_3628_s4_radar_warn_mail_soll.md` (Prüfer-Soll)
- `docs/specs/modules/feat_2800_trip_radar_alarm.md`

## Risks

- Produktentscheidung offen: (A) 0 erlaubt lassen, Mail-Satz „bei jeder neuen Meldung / ohne Mindestabstand“ bzw. Satz weglassen; (B) 0 verbieten (Oberfläche min=1 + Bestandsdaten mit 0 migrieren, widerspricht #181).
- Bestandsdaten mit 0 dürfen nicht verändert werden ohne Merge-Regel.
- Zweisprachigkeit: neuer Satz über Katalog DE/EN.

## Analysis

**Type:** Bug (Mail-Text widerspricht Drossel-Verhalten).

**Reproduktion (2026-12-02, lokal):** `_cooldown_display(trip mit 0)` → `'2 Stunden'`;
`_cooldown_display(trip mit None)` → `'2 Stunden'`; `_format_cooldown_display(0)` → `'0 Stunden'`;
`_format_cooldown_display(None)` → `TypeError` (Vergleich mit explizitem `null` im Preset-JSON würde beim Versand abbrechen).
Drossel: `throttle_store.is_throttled` — `0`/`None` ⇒ nie gedrosselt; Trip-Leerwert ⇒ `throttle_hours*60` = 120.

**Prod-Bestand (sudo claude-gregor, /var/lib/gregor/users):** kein Trip/Vergleich mit Ruhezeit 0; Werte 10, 12, 30, 30, 30, 30, 60.
0 wird aber in ~17 Testdateien als „keine Drossel“ genutzt (#181) — die Backend-Bedeutung von 0 bleibt in jedem Fall.

### Affected Files (Change Type)
| Datei | Änderung |
|---|---|
| `src/services/radar_alert_service.py` | MODIFY: Anzeige-Wert über dieselbe Auflösung wie die Drossel (Leer ⇒ Default 120, 0 ⇒ eigener Satz statt Dauer) |
| `src/services/compare_radar_alert.py` | MODIFY: `None`/0 sicher behandeln, gleiche Regel |
| `src/i18n/messages/{de,en}/alarm.json` | MODIFY (nur Variante A): neuer Satz für „ohne Mindestabstand“ |
| `src/output/renderers/alert/render.py` | evtl. MODIFY (Variante A): Satz-Wahl bei 0 |
| `.claude/hooks/radar_alert_mail_validator.py` | MODIFY: Soll für 0 (Variante A) bzw. Leerwert = 120 statt „Soll nicht definiert“ |
| Frontend `StilleStunden.svelte`, `AlertCooldownCard.svelte` | MODIFY nur Variante B (min 1) |
| Tests: neue Testdatei für Trip+Vergleich, DE+EN | CREATE |

### Scope / Risk
3–6 Dateien, ~60 LoC. Risiko mittel: Mail-Inhalt (Renderer-Gate, Mail-Validator), sonst isoliert; Drossel-Verhalten selbst bleibt unverändert.

### Technical Approach
Eine geteilte Funktion „wirksame Ruhezeit“ (Leerwert ⇒ 120, sonst Wert) liefert Drossel UND Anzeige; Anzeige-Text:
>0 ⇒ bestehender Satz „höchstens einmal in …“; 0 ⇒ Variante A neuer Satz / Variante B nicht erreichbar über UI (Backend trotzdem ehrlich, Satz entfällt oder neuer Satz).

### Open Questions
- **Produktentscheidung (PO):** A) 0 bleibt erlaubt = „kein Mindestabstand“, Mail sagt das ehrlich; B) 0 in der Oberfläche nicht mehr zulassen (kleinster Wert 1 Minute). Empfehlung A (bestehende Entscheidung #181, kein Bestand betroffen, kleinste Änderung).

## PO-Entscheidung (2026-12-02, per Rückfrage)

Erste Rückfrage (0 erlauben vs. 0 verbieten mit Minimum 1 Minute) → PO: „Ist 1 Minute sinnvoll? Nicht eher mindestens 15 oder 30?“
Zweite Rückfrage mit Prüftakt-Begründung (Radar alle 5 Min, übrige Wetter-Alarme alle 15 Min) → **PO wählt: Mindest-Ruhezeit 15 Minuten.**
Bestehende Werte unter 15 (PO-eigene Vergleiche/Briefings mit 10 und 12) bleiben unverändert, bis der PO sie selbst ändert; die Mail nennt immer die tatsächlich geltende Dauer.

### Folgerungen für die Spec
- Oberfläche (Reiter Zustellung, Feld Ruhezeit; `StilleStunden.svelte`, ggf. `AlertCooldownCard.svelte`): kleinster annehmbarer Wert 15; Eingaben < 15 werden nicht gespeichert (wie heute ungültige Eingaben).
- Go-API (`internal/handler/trip.go`, `internal/handler/compare_preset.go`): neuer Wert < 15 ⇒ 400; **unveränderter Bestandswert** (z. B. 10) beim Speichern anderer Felder bleibt erlaubt (sonst scheitert jedes Speichern des PO).
- Python-Anzeige: dieselbe Auflösung wie die Drossel — leer ⇒ 120 (Trip `throttle_hours*60`, Vergleich `_DEFAULT_COOLDOWN_MINUTES`), Wert > 0 ⇒ „höchstens einmal in <Wert>“; 0 (nur Altbestand/Tests, „keine Drossel“ #181) ⇒ Cooldown-Satz entfällt (keine falsche Dauer). `None` im Vergleich ⇒ 120, kein TypeError.
- Prüfer #3628: leer ⇒ Soll 120; 0 ⇒ Soll „kein Cooldown-Satz“ statt „Soll nicht definiert“.
