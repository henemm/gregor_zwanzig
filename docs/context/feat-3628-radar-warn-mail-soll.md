# Context: feat-3628-radar-warn-mail-soll

Issues: #3628 (Alarm-Mail-Prüfung S4, Epic #3585) gebündelt mit #3716 (Nebenbefund aus #3627).

## Request Summary

- **#3628:** Radar-Mail und amtliche Warn-Mail an der echt zugestellten Staging-Mail
  **gegen die Einstellung** prüfen, nicht nur auf Struktur.
  - Radar: Minutenangabe „höchstens einmal in X" = `alert_cooldown_minutes` der
    Einstellung; Ortsnamen = Orte des Vergleichs.
  - Warn-Mail: Trip- bzw. Vergleichsname in Betreff und Fußzeile, Ortsnamen.
  - Soll von Hand (T6, ADR-0127): kein Import aus `src/` im Prüfer.
- **#3716:** zwei `-m staging`-Tests in `tests/tdd/test_issue_830_radar_alert_validator.py`
  (`test_ac2_validator_exit1_for_missing_segment_label`,
  `test_ac2_validator_exit0_for_valid_radar_alert_mail`) sind rot, weil ihren
  MIMEText-Testmails der seit #2681 verpflichtende Kopf `X-GZ-Lang` fehlt.
  Ziel: `X-GZ-Lang: de` ergänzen, beide grün.

## Related Files

| Datei | Rolle |
|---|---|
| `.claude/hooks/radar_alert_mail_validator.py` (423 Z.) | Radar-Prüfer; P-1 Ort (Segment-Form oder Ortsname aus Betreff-Klammer, #2902), P-2 HH:MM, P-3 Intensität, P-4 nur *Anwesenheit* des Präfixes „höchstens einmal in" — **die Dauer selbst wird nicht geprüft**. Kein `--konfig`. |
| `.claude/hooks/official_alert_mail_validator.py` (624 Z.) | Warn-Mail-Prüfer; S-0..S-2, P-1..P-5 (Struktur, Stufenwort, Gültig, Quelle, Stand). **Kein Namens-/Ortsabgleich, kein `--konfig`.** |
| `.claude/hooks/deviation_alert_mail_validator.py` (675 Z.) | **Vorbild aus S1/S2:** `--konfig <json>` (Pflicht), `--kontext trip|vergleich`, Handtabelle im Modul, Exit 0/1/2, Helfer `_e2e_paths`, `_validator_log`, `_mail_trust`, `_mail_lang`. |
| `scripts/send_gate_test_mails.py` | Gate-Testmails. `--only radar` (Trip, `GATE1241 <token>`), `--only radar-compare` (1 und 2 Orte, #2902), `--only official` (Trip `GATE1233 <token>`, echter Versandpfad `NotificationService.send_official_alert`), `--only deviation` (Fixtures `tests/fixtures/deviation_gate/*.json` als Soll für Sende- UND Prüferseite, `DEVIATION_PRAEFIX`, `deviation_pruefaufruf`). **Radar-Testmails setzen `cooldown_display="2 Stunden"` hart**, nicht aus einer Einstellung; es gibt keinen Ortsvergleich-Warn-Mail-Fall. |
| `src/services/radar_alert_service.py:25-36` | `cooldown_text(min)`: volle Stunden → `alarm.dauer.stunden` (Singular/Plural), sonst `alarm.dauer.minuten`. Trip: `_cooldown_display(trip)` = `alert_cooldown_minutes or 120`. |
| `src/services/compare_radar_alert.py:65,103,232,448` | Vergleich: `preset.get("alert_cooldown_minutes", 120)` → `cooldown_text`. |
| `src/output/renderers/alert/render.py:853` (`_cooldown_text`), `:1360` (`render_subject`), `:1600` (`render_email`, Radar-Zweig `_render_email_onset`) | Radar-Renderer. Satz `alarm.regen.cooldown`: „Cooldown: Du erhältst diese Warnung {praefix} {dauer}. …". Betreff `[{trip_short}] …`; im Vergleich `trip_short` = Ortsnamen-Liste (Klammer). |
| `src/output/renderers/alert/project.py:673-769` | `to_multi_location_onset_alert_message` (Vergleichs-Radar). |
| `src/output/renderers/alert/official_alerts.py:1160` (`render_official_alert_subject`, `[{prefix}] …`), `:1821/1902/2839/2864` (Fußzeile über `build_origin_footer(context_label=…)`) | Warn-Mail-Renderer. |
| `src/output/renderers/email/helpers.py:494-545` | `build_origin_footer`: für `official-alert` Zeile 1 = `"{context_label} · Amtliche Warnung"`. |
| `src/services/notification_service.py:1495-1520` (Trip: `prefix=trip.name`, `context_label=trip.name`), `:1824-1930` (Vergleich: `prefix=preset_name`, `context_label=?` — in der Analyse klären) | Warn-Mail-Versand. |
| `src/i18n/messages/{de,en}/alarm.json` | `alarm.radar.cooldown_praefix`, `alarm.regen.cooldown`, `alarm.dauer.{stunden,minuten}.{one,other}`, `alarm.mail.wo_wann`; `mail.json`: `mail.herkunft.amtliche_warnung`. |
| `tests/tdd/test_issue_830_radar_alert_validator.py:168-256` | #3716: MIMEText-Testmails ohne `X-GZ-Lang`. |
| `tests/fixtures/deviation_gate/{trip,vergleich}.json` | Fixture-Muster (Vergleich trägt `location_ids`, **keine Ortsnamen**). |
| `docs/reference/mail_validators.md` §4, §5 | Doku der beiden Prüfer, muss nachgezogen werden. |

## Existing Patterns

- **S1/S2-Muster (#3625/#3626):** Prüfer bekommt `--konfig` (Trip-/Vergleichs-JSON) und
  optional `--kontext`; das Soll steht als Handtabelle im Prüfer (T6), Testmail-Fixtures
  sind die einzige Quelle für Sende- und Prüferseite; `send_gate_test_mails.py` gibt den
  fertigen Prüfaufruf aus (`deviation_pruefaufruf`); Betreff-Filter über Lauf-Token.
- **#3627:** fremder/fehlender Mailtyp = Exit 1 (No-Op ist kein Bestehen) — gilt bereits
  für beide Prüfer.
- **#2663/#2681:** Erwartungen aus dem Katalog in der Sprache des Kopfes `X-GZ-Lang`
  (`_mail_lang.py`, `_ml().erwartet(...)`); fehlender Kopf = Ablehnung → Ursache von #3716.

## Dependencies / Dependents

- Abhängig: S3 (#3627, geschlossen) — Renderer-Gate verlangt Radar- und
  Abweichungs-Nachweis.
- Dependents: `renderer_mail_gate.py` (liest Validator-Logs), `/e2e-verify`
  (ruft die Prüfer gegen Staging auf), `send_gate_test_mails.py`.
  Ein neues Pflicht-Argument `--konfig` würde bestehende Aufrufer brechen →
  in der Analyse entscheiden: optional (ohne `--konfig` nur Struktur + Warnung?) oder
  Pflicht wie im Abweichungs-Prüfer, dann alle Aufrufer nachziehen
  (`grep -rn "radar_alert_mail_validator\|official_alert_mail_validator"`).

## Existing Specs

- `docs/specs/modules/feat_3585_s1_deviation_alert_validator.md`
- `docs/specs/modules/feat_3626_s2_deviation_staging_pruefweg.md`
- `docs/specs/modules/fix_3627_alarm_gate_abweichung.md`
- `docs/specs/modules/fix_3691_deviation_pruefer_schwellen_aufbau.md`

## Risks / Auffälligkeiten (für die Analyse)

1. **Mögliche echte Abweichung Einstellung ↔ Mail (Produkt):**
   - Trip-Radar: `alert_cooldown_minutes or 120` — Einstellung `0` („keine Begrenzung",
     #181, so behandelt die Drossel in `trip_alert._is_throttled_with_cooldown`)
     erscheint in der Mail als „höchstens einmal in 2 Stunden". `None` zeigt 120,
     gedrosselt wird aber mit `throttle_hours*60`.
   - Vergleich-Radar: `0` → `cooldown_text(0)` → „0 Stunden".
   Der neue Prüfer würde das zu Recht melden. Klären: Wertebereich der Einstellung in
   der Oberfläche (kann 0 überhaupt gesetzt werden?), ggf. Folge-Issue statt
   Scope-Erweiterung.
2. **Vergleich-Fixture ohne Ortsnamen:** Für „Ortsnamen = Orte des Vergleichs" braucht
   das Soll die Namen; die Vergleichs-JSON hat nur `location_ids`. Option: Fixture
   trägt zusätzlich die Orte (Name je ID), wie die Orts-Dateien des Nutzers.
3. **Warn-Mail im Vergleich hat keinen Gate-Testfall** — `send_gate_test_mails.py`
   sendet nur die Trip-Warn-Mail. Für Name/Orte im Vergleich ist ein zweiter Fall nötig
   (`send_multi_location_official_alert` o. ä., echter Versandpfad).
4. **Gate-Testmails mit hartem `cooldown_display="2 Stunden"`** prüfen nicht den Weg
   Einstellung → Text. Testmails müssen über den echten Pfad aus der Fixture-Einstellung
   gebaut werden (Trip: `_cooldown_display(trip)`, Vergleich:
   `_format_cooldown_display(preset["alert_cooldown_minutes"])`), mit einem Wert, der
   nicht der Vorgabe 120 entspricht (z. B. 90 → „90 Minuten"), sonst ist die Prüfung
   zahnlos.
5. Englische Mails: Dauer-Wort in EN (`minutes`/`hours`) — Handtabelle zweisprachig.
6. Prüfer sind Gate-Code (Risiko hoch für Adversary-Runden).

## Analysis

**Type:** Feature (Prüflücke im Gate-Werkzeug, Epic #3585 S4) + kleiner Testfix (#3716).

### Befunde (belegt)

- Vergleichs-Warn-Mail: Versand `NotificationService.send_multi_location_official_alert(preset_name, locations, tagged_alerts, effective_channels, …, mail_sink=…)` (`notification_service.py:1811`). Betreff `[preset_name] …` (`:1866`). **Fußzeile Zeile 1 fest „Orte · Amtliche Warnung"** (`context_label=t("versand.kontext.ortsvergleich")`, `alert_channel_texts.py:206`; EN „Locations"). Der Vergleichsname steht also NUR im Betreff. Ortszeilen im Body aus `id_to_name` (`:1856`); Reichweite im Betreff bei `scope_kind=locations`: 1–2 Orte namentlich, ab 3 „N von M Orten".
- Trip-Warn-Mail: Betreff `[trip.name] …`, Fußzeile `trip.name · Amtliche Warnung` (`:1505-1513`); Body nennt km-Spannen/Segmente, keine Ortsnamen.
- Radar Vergleich: Betreff-Klammer = Ortsnamen `, `-verbunden (`project.py:763-770`); Vergleichsname nirgends. Radar Trip: `[trip.name]`.
- Ruhezeit: Oberfläche erlaubt jede ganze Zahl ≥ 0 (`StilleStunden.svelte:57-68`), Go prüft nicht. Trip-Radar zeigt `alert_cooldown_minutes or 120` → Einstellung 0 („keine Begrenzung", so drosselt `trip_alert`) erscheint als „2 Stunden"; Vergleich-Radar 0 → „0 Stunden". **Produktbefund → Folge-Issue**, nicht Scope.
- Prüfer-Aufrufer: `.claude/commands/e2e-verify.md:194/196`; Tests `tests/unit/test_alarm_mail_validatoren_sprache.py`, `tests/tdd/test_radar_alert_validator_location_forms.py`, `tests/test_amtliche_warnungen_validator_zweisprachig.py`, `tests/tdd/test_official_alert_mail_validator.py`, `tests/tdd/test_alarm_gate_abweichungs_nachweis.py:414-430` (alle ohne Einstellung).
- #3716: `tests/tdd/test_issue_830_radar_alert_validator.py:194-268` setzen nur `Subject` + `X-GZ-Mail-Type`.

### Varianten

| Variante | Aufrufer anzupassen | LoC ca. | Gate-Wirkung | Risiko |
|---|---|---|---|---|
| A: `--konfig` Pflicht | ~12 Dateien inkl. e2e-verify | ~600 | stark | hoch (bricht Altaufrufer) |
| **B: `--konfig` optional, Log vermerkt `einstellung_geprueft`; e2e-verify ruft mit Einstellung** | e2e-verify, Doku | ~450 | stark im Nachweis-Weg | mittel |
| C: optional, nur Hinweis | keine | ~350 | zahnlos | niedrig |

**Entscheidung: Variante B** (Tech Lead). Ohne Einstellung bleibt die Strukturprüfung wie bisher (Altaufrufer und Strukturtests grün), stderr-Zeile „Einstellungs-Abgleich nicht geprüft" und Log-Feld `einstellung_geprueft: false`. Der Nachweisweg (`send_gate_test_mails.py` gibt den fertigen Prüfaufruf mit `--konfig` aus, `/e2e-verify` nutzt ihn) prüft immer mit Einstellung. Ob `renderer_mail_gate.py` zusätzlich `einstellung_geprueft: true` verlangt, entscheidet die Spec anhand des Gate-Codes; Tendenz ja, weil sonst ein Lauf ohne Abgleich als Nachweis zählt (Grundsatz #1282/#3627).

### Technical Approach

1. **#3716:** beiden Testmails `X-GZ-Lang: de` geben (zuerst).
2. **Fixtures** `tests/fixtures/alarm_soll/{trip,vergleich}.json` (eine Quelle für Sende- und Prüferseite, Muster `deviation_gate`): Trip `name`, `alert_cooldown_minutes: 90`; Vergleich `name`, `alert_cooldown_minutes: 120` (Stundenzweig) und `locations: [{id, name}]` (wie die Orts-Dateien des Nutzers).
3. **Prüfer** je `--konfig <json>` + `--kontext trip|vergleich`; Handtabelle zweisprachig im Modul (kein Import aus `src/`):
   - Dauer: Vielfaches von 60 → „N Stunde/Stunden" (EN „hour/hours"), sonst „N Minuten" (EN „minutes"); 0/fehlend → Exit 2 „Soll nicht definiert" (Folge-Issue).
   - Radar: genau diese Dauer direkt nach dem Präfix „höchstens einmal in"; Trip: Betreff-Klammer = Trip-Name; Vergleich: jedes Element der Betreff-Klammer ist ein Ort des Vergleichs, und die genannten Orte stehen an Ortsposition im Body.
   - Warn-Mail Trip: Betreff-Klammer = Trip-Name, Fußzeile „{Trip-Name} · Amtliche Warnung".
   - Warn-Mail Vergleich: Betreff-Klammer = Vergleichsname, Fußzeile „Orte · Amtliche Warnung" (EN aus Katalog-Datei abschreiben), Ortsnamen im Body ⊆ Orte des Vergleichs, mindestens einer genannt.
4. **Gate-Testmails** (`scripts/send_gate_test_mails.py`): Radar Trip/Vergleich und Warn-Mail Trip aus der Fixture über den echten Pfad, hartes `"2 Stunden"` entfällt; neuer Fall `official-compare` über `send_multi_location_official_alert`; Ausgabe des fertigen Prüfaufrufs (Muster `deviation_pruefaufruf`).
5. `/e2e-verify` (`.claude/commands/e2e-verify.md`) und `docs/reference/mail_validators.md` §4/§5 nachziehen.

### Affected Files (Change Type)

| Datei | Change |
|---|---|
| `.claude/hooks/radar_alert_mail_validator.py` | MODIFY |
| `.claude/hooks/official_alert_mail_validator.py` | MODIFY |
| `scripts/send_gate_test_mails.py` | MODIFY |
| `tests/fixtures/alarm_soll/trip.json`, `vergleich.json` | CREATE |
| neue Kern-Tests (Prüfer gegen echt gerenderte Mails aus der Fixture, positiv + je Verfälschung) | CREATE |
| `tests/tdd/test_issue_830_radar_alert_validator.py` | MODIFY (#3716) |
| `.claude/hooks/renderer_mail_gate.py` | MODIFY (falls Spec Gate-Pflicht festlegt) |
| `.claude/commands/e2e-verify.md`, `docs/reference/mail_validators.md` | MODIFY |

**Scope/Risk:** ~8–10 Dateien, ~450 LoC; Risiko hoch (Gate-Code: zu lasch = wertloser Nachweis, zu streng = Gate rot; Namens-Normalisierung in Betreff, HTML-Escaping, Umlaut-Umschrift).

### Open Questions

- Keine Produktfrage an den PO: Das Issue sagt „Vergleichsname in Fußzeile"; tatsächlich steht dort fest „Orte". Soll folgt der heutigen Fußzeilen-Regel (#1241, warnmail AC-5); im Issue kommentieren, nicht still ändern.
- Folge-Issue anlegen: „Ruhezeit 0/leer: Radar-Mail nennt falsche Dauer (Trip „2 Stunden", Vergleich „0 Stunden")", Epic #3585, strang:c-wetter.
