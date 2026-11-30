---
entity_id: feat_3260_s2b2_orte_mail_nachholen
type: module
created: 2026-11-30
updated: 2026-11-30
status: approved
version: "1.0"
workflow: feat-3260-s2b2-orte-mail-nachholen
supersedes: [feat_3260_s2a_orte_zustellbilanz (AC-8), feat_2587_compare_briefing_nachholen (Known Limitation Teilerfolg)]
tags: [orts-vergleich, zustellbilanz, nachholen, kanal-paritaet, issue-3260]
---

# Orts-Vergleich-Briefing: gescheiterte Mail nachholen (Issue #3260, Schritt 2, Scheibe S2b2)

## Approval

- [x] Approved

PO-Freigabe 2026-11-21, Issue #3260 (Auftrag autark) + PO-Entscheid Variante C 2026-11-30 im Issue-Kommentar (Trip und Orte gleich).

## Purpose

Scheitert beim geplanten Orts-Vergleich-Briefing nur die Mail, während Telegram, SMS oder Premium-SMS zugestellt haben, wird später NUR die Mail nachgeschickt (mit „Nachgeliefert"-Hinweis). Heute (Stand S2a) hinterlässt dieser Teilerfolg keinen Vermerk, die Mail geht verloren. Das ist die Orts-Fassung derselben Regel, die für den Trip seit S2b1 live ist (Kanal-Parität nach ADR-0095).

## Source

- **File:** `src/services/scheduler_dispatch_service.py`
- **Identifier:** `send_one_compare_preset`, `_mark_compare_undelivered`, `_compare_marker_groups`, `_catchup_verdict`, `_send_catchup`, `process_compare_pending_markers`
- **Weitere Stellen (unverändert genutzt):** `src/services/pending_briefings.py` (`MAIL_ONLY`, `is_mail_only`, `dispatch_error_hint`, aus S2b1), `src/services/user_tier.py` (`resolve_restricted_channel_flags("email")`)

## Estimated Scope

- **LoC:** ca. 70 Prod-LoC in einer Prod-Datei, Tests ca. 150-200 LoC, Doku ca. 20 (Limit ±250 ohne Doku/Tests-Aufteilung wird eingehalten: Prod-Änderung bleibt klein)
- **Files:** 1 Prod-Datei, 1 neue und 1 geänderte Testdatei, 6 Doku-Dateien
- **Effort:** medium (Versandpfad, Risiko Doppelversand und Anker-Verschiebung)

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/services/scheduler_dispatch_service.py` | MODIFY | (a) `_mark_compare_undelivered` bekommt optionales `channels`; (b) Zeitplan-Versand schreibt bei `email in failed_channels` NACH `_clear_compare_dispatch_error` einen Mail-only-Vermerk; (c) `_catchup_verdict` mit `mail_only`: `sent` ⇒ kein drop; (d) `_compare_marker_groups`: voller Vermerk vor Mail-only; (e) `_send_catchup`: Vorab-Prüfung Mail wirksam, dann `restrict_to_channel="email"` und `mail_only_catchup=True`; (f) `send_one_compare_preset` mit neuem Schalter `mail_only_catchup` (Seiteneffekt-Sperren, Mail-only-Vermerk bei erneutem Scheitern). |
| `tests/tdd/test_feat_3260_s2b2_orte_mail_nachholen.py` | CREATE | Neue Tests aller ACs, echte Transport-Nähte (Fixture `aus` nach `test_feat_3260_s2a_orte_zustellbilanz.py`). |
| `tests/tdd/test_feat_3260_s2a_orte_zustellbilanz.py` | MODIFY | `test_ac8_teilerfolg_hinterlaesst_keinen_vermerk_und_raeumt_alten` (:420) auf die neue Regel umschreiben: alter voller Vermerk geräumt, genau ein Mail-only-Vermerk liegt vor. |
| `docs/specs/modules/feat_3260_s2a_orte_zustellbilanz.md` | MODIFY | AC-8 (:105) und Known Limitation (:120) durchstreichen, „Abgelöst durch #3260 S2b2", `superseded_by` im Frontmatter. |
| `docs/specs/modules/feat_2587_compare_briefing_nachholen.md` | MODIFY | :47 und Known Limitation :228 durchstreichen, „Abgelöst durch #3260 S2b2", `superseded_by`. |
| `docs/specs/modules/feat_3260_s2b1_trip_mail_nachholen.md` | MODIFY | Known Limitation „Zwischenstand" (:144) als erledigt markieren; Abschnitt „Out of Scope" bleibt als Historie. |
| `docs/adr/0018-provider-fallback-ohne-kaschieren.md` | MODIFY | Nachtrag 2026-11-30 (:42): „Orts-Vergleich folgt mit S2b2" ⇒ „Orts-Vergleich seit S2b2". |
| `docs/reference/api_contract.md` | MODIFY | Satz bei :1012 „Kanal-genaues Nachholen der Mail folgt mit Scheibe B" auf den Ist-Stand (Trip seit S2b1, Orte seit S2b2) aktualisieren. |

Nicht betroffen: Go-API, Frontend, Gate-Config, Katalog (kein neuer Nutzertext: der Hinweis „Nachgeliefert" kommt aus `dispatch_error_hint`).

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `feat_3260_s2b1_trip_mail_nachholen` | Spec | Schwester-Spec, Trip-Fassung derselben Regel; liefert `channels`-Feld, `MAIL_ONLY`, `is_mail_only` |
| `feat_2587_compare_briefing_nachholen` | Spec | Bestehender Nachholer und Vermerk-Ablage des Orts-Vergleichs; Teilerfolg-Beschränkung wird abgelöst |
| `feat_3260_s2a_orte_zustellbilanz` | Spec | `email` in `failed_channels`, Diagnose-Spur; AC-8 wird abgelöst |
| `src/services/pending_briefings.py` | Modul | Vermerk-Ablage mit Lock und Read-Modify-Write, geteilt mit Trip |
| `src/services/user_tier.py` (`resolve_restricted_channel_flags`) | Modul | Kanal-Einschränkung `"email"`; prüft das Preset-Opt-in nicht |
| `src/services/compare_slot_store` / `briefing_slots` | Modul | Slot-Ausgang `sent` (#1777), im Mail-only-Urteil übergangen |
| `src/services/send_outcomes.py` | Modul | Erfolg = mindestens ein Kanal zugestellt |
| `src/services/briefing_log.py` | Modul | Versand-Historie nur mit zugestellten Kanälen |
| ADR-0018, ADR-0086, ADR-0095 | ADR | Nachhol-Regel, Erfolg heißt Zustellung, Kanal-Parität |

Kanäle: E-Mail (nachgeholt); Telegram, SMS und Premium-SMS bleiben im Mail-Nachholen unberührt (kein Doppelversand).

## Implementation Details

1. **Vermerk schreiben:** Im Zeitplan-Versand (`not on_demand`, nicht im Mail-Nachholen) wird bei `"email" in send_result.failed_channels` (Ausgang `sent`) ein Vermerk mit `channels=pb.MAIL_ONLY` geschrieben. Reihenfolge zwingend: ERST `_clear_compare_dispatch_error`, DANN der Mail-only-Vermerk, sonst räumt der Erfolgs-Clear ihn im selben Lauf wieder (der Clear räumt dabei einen älteren vollen Vermerk desselben Slots, AC-1). `_mark_compare_undelivered(..., channels=None)` setzt das Feld nur, wenn übergeben (Bestand unverändert). Die bisherige Diagnose-Spur im Teilerfolg-Zweig (:1055-1061) bleibt.
2. **Nachhol-Urteil:** `_catchup_verdict(..., mail_only=False)`: `slot_ausgang == "sent"` ⇒ `drop` gilt nur, wenn nicht `mail_only` (der Slot ist wegen der anderen Kanäle `sent`). Alle übrigen Regeln gelten unverändert: Zieltag vorbei, Preset gelöscht, pausiert oder abgelaufen ⇒ `drop`; regulärer Slot desselben Zieltags fällig oder Claim lebendig ⇒ `wait`. Volle Vermerke behalten `sent` ⇒ `drop` (#1777 AC-14).
3. **Gruppen-Vertreter:** `_compare_marker_groups` sortiert je (preset, Zieltag) nach `(is_mail_only, slot_hour)`: voller Vermerk gewinnt, weil er die Mail mit zustellt; danach frühste Slot-Stunde. Der Nachholer entfernt wie bisher die ganze Gruppe, es gibt genau einen Nachholversand je Gruppe.
4. **Mail-Nachholen senden:** `_send_catchup` prüft bei Mail-only-Vermerk vorab, ob `"email"` in `_effective_compare_briefing_channels(...)` steht und `mail_to` vorhanden ist; sonst Ausgang `no_channels` (Vermerk ist bereits entfernt, zählt neutral). Sonst Aufruf `send_one_compare_preset(..., restrict_to_channel="email", mail_only_catchup=True)`.
5. **Seiteneffekt-Sperren bei `mail_only_catchup`** (nicht über `on_demand`, das den Fehler-Vermerk zugleich unterdrücken würde): kein `_anchor_and_reset` (auch nicht im Ausnahme-Zweig), kein `mark_first_briefing`, kein `record_official_alerts_reported`, kein `_settle_compare_briefing`, kein `_clear_compare_dispatch_error`, kein `save_compare_preset_status` (kein neuer Lauf; `last_run` und `top_ort` gehören dem Briefing). Die Versand-Historie erhält genau einen Eintrag nur mit Kanal `email`. Die Steuerung geschieht über einen kleinen Helfer, damit `send_one_compare_preset` nicht um viele Verzweigungen wächst (Funktionen ≤50 LoC für neue Teile).
6. **Erneutes Scheitern:** Scheitert die Mail im Mail-Nachholen erneut (Ausgang `channels_unreachable` oder Ausnahme), schreibt der Fehlerpfad einen Mail-only-Vermerk (nicht den vollen) mit `retry_of` (`created_at` bleibt, `attempts` +1). Verfall über den Zieltag begrenzt die Versuche. Andere Kanäle bleiben unberührt, da sie im Mail-Modus nie angesprochen werden.
7. **Handversand:** `on_demand` schreibt weiterhin keinen Vermerk (Bestand, AC-3 aus `feat_2587`).
8. **Mandanten:** Vermerk, Nachholen, Historie und Mail-Empfänger laufen ausschließlich über die `user_id` des Nutzers; kein Fallback auf `"default"` (Bestand von `_mark_compare_undelivered`).

## Expected Behavior

- **Input:** Geplanter Orts-Vergleich-Versand (nicht on_demand), Mail scheitert, mindestens ein anderer Kanal stellt zu.
- **Output:** Briefing gilt als zugestellt; beim nächsten stündlichen Vorlauf genau eine Nachhol-Mail mit „Nachgeliefert"-Hinweis an die Empfänger dieses Nutzers.
- **Side effects:** Ein Vermerk in `data/users/<user_id>/pending_briefings.json` mit `channels: ["email"]`; Go `BriefingHealth` zählt ihn als offen (sachlich richtig, Go ignoriert das Feld). Im Mail-Nachholen keine Anker-, Alarm-, Warnungs-, first_briefing- oder Preset-Status-Wirkung.

## Test Plan

### Automated Tests (TDD RED)

Neue Datei `tests/tdd/test_feat_3260_s2b2_orte_mail_nachholen.py`: echte Transport-Nähte (Mail-/SMS-/Telegram-/Premium-SMS-Sinks, Fixture `aus` nach dem S2a-Test), Zustandsvergleich vorher/nachher, kein Mock-Theater, kein Dateiinhalt-Check.

- [ ] GIVEN Mail scheitert, Telegram stellt zu WHEN geplanter Versand läuft THEN Ausgang sent, genau ein Mail-only-Vermerk, älterer voller Vermerk desselben Slots geräumt.
- [ ] GIVEN Mail-only-Vermerk, Mail funktioniert WHEN Nachholer läuft THEN nur Mail mit Hinweis, kein Telegram-/SMS-/Premium-SMS-Versand, Vermerk weg, ein Historien-Eintrag nur `email`.
- [ ] GIVEN Mail-Nachholen WHEN Lauf endet THEN Alarm-Anker, Melde-Gedächtnis, Warnungs-Stand, first_briefing und Preset-Status unverändert.
- [ ] GIVEN Mail scheitert beim Nachholen erneut THEN Mail-only-Vermerk mit altem `created_at` und attempts +1.
- [ ] GIVEN Mail im Abo ausgeschaltet bzw. `mail_to` fehlt THEN Vermerk verworfen, nichts gesendet, neutral gezählt.
- [ ] GIVEN Zieltag vorbei, Preset gelöscht oder pausiert THEN verworfen; GIVEN regulärer Slot fällig THEN gewartet.
- [ ] GIVEN Slot-Speicher `sent` THEN voller Vermerk verworfen, Mail-only-Vermerk nachgeholt.
- [ ] GIVEN voller und Mail-only-Vermerk für dasselbe Preset/Zieltag THEN genau ein Nachholversand über alle Kanäle.
- [ ] GIVEN Handversand mit Mail-Ausfall THEN kein Vermerk.
- [ ] GIVEN zwei Nutzer THEN Vermerk und Nachholen nur bei A, B unverändert, Mail nur an Empfänger von A.

Umgeschriebener Alt-Test: `test_ac8_teilerfolg_hinterlaesst_keinen_vermerk_und_raeumt_alten` in `tests/tdd/test_feat_3260_s2a_orte_zustellbilanz.py` (:420), bisher „kein Vermerk bei Teilerfolg", künftig „Mail-only-Vermerk liegt vor, alter voller Vermerk geräumt".

Regression (grün): `tests/tdd/test_compare_briefing_nachholen.py`, `tests/tdd/test_compare_briefing_anchor_survives_dispatch_failure.py`, `tests/tdd/test_feat_3260_s2b1_trip_mail_nachholen.py`, Ratsche `tests/test_ein_katalog_eine_verarbeitung_ratsche.py` ohne neue Ausnahme.

## Acceptance Criteria

- **AC-1:** Given ein geplanter Orts-Vergleich-Versand (nicht von Hand), bei dem die Mail scheitert und Telegram zustellt / When der Versandlauf endet / Then liegt genau ein offener Vermerk mit `channels: ["email"]` für Preset, Slot und Zieltag vor, und ein älterer voller Vermerk desselben Slots ist geräumt.
  - Test: Mail-Transport scheitern lassen, Telegram zustellen, danach Vermerk-Datei des Nutzers lesen und Anzahl, Kanalfeld und geräumten Altvermerk prüfen.

- **AC-2:** Given ein offener Mail-only-Vermerk und die Mail funktioniert wieder / When der nächste stündliche Vorlauf läuft / Then wird nur die Mail mit Nachgeliefert-Hinweis zugestellt, Telegram, SMS und Premium-SMS erhalten nichts, der Vermerk ist weg und die Versand-Historie hat genau einen neuen Eintrag nur mit Kanal email.
  - Test: Transport-Nähte aller vier Kanäle zählen, danach Vermerk-Datei und Versand-Historie lesen.

- **AC-3:** Given ein Mail-Nachholen läuft und die Mail wird zugestellt / When der Lauf endet / Then bleiben Alarm-Anker und Melde-Gedächtnis, der Warnungs-Stand (official alerts reported/settle), first_briefing und der Preset-Status (last_run, top_ort) unverändert.
  - Test: Zustand von Anker, Melde-Gedächtnis, Warnungs-Stand, first_briefing und Preset-Status vor und nach dem Nachholen vergleichen.

- **AC-4:** Given die Mail scheitert beim Nachholen erneut / When der Lauf endet / Then liegt wieder ein Mail-only-Vermerk (nicht ein voller) mit erhaltenem `created_at` und um 1 erhöhten `attempts` vor, und die anderen Kanäle sind unberührt.
  - Test: Nachholen mit scheiterndem Mail-Transport, danach Vermerk (Kanalfeld, created_at, attempts) und die drei anderen Transport-Nähte prüfen.

- **AC-5:** Given ein Mail-only-Vermerk, die Mail ist im Abo inzwischen ausgeschaltet oder `mail_to` fehlt / When der Nachhollauf läuft / Then wird der Vermerk verworfen, nichts gesendet und der Lauf zählt neutral (weder gesendet noch gescheitert).
  - Test: Mail im Preset nach Vermerk-Anlage abschalten, Nachholen auslösen, Vermerk, Transporte und Zählergebnis prüfen.

- **AC-6:** Given ein Mail-only-Vermerk, der Zieltag ist vorbei oder das Preset ist gelöscht oder pausiert / When der Nachhollauf läuft / Then wird der Vermerk wie bei #2587 verworfen; Given der reguläre Slot desselben Zieltags ist gerade fällig / Then wird gewartet und der Vermerk bleibt.
  - Test: Drei Konstellationen (Zieltag vorbei, Preset pausiert/gelöscht, regulärer Slot fällig) laufen lassen, jeweils Vermerk und Versand prüfen.

- **AC-7:** Given der Slot-Speicher meldet für den regulären Slot „sent" (#1777) / When der Nachhollauf läuft / Then wird ein voller Vermerk wie bisher verworfen, ein Mail-only-Vermerk dagegen nachgeholt.
  - Test: Slot-Ausgang `sent` setzen, je einen vollen und einen Mail-only-Vermerk nachholen lassen und Versand sowie Vermerk-Zustand vergleichen.

- **AC-8:** Given für dasselbe Preset und denselben Zieltag liegen ein voller und ein Mail-only-Vermerk vor / When der Nachhollauf läuft / Then erfolgt genau ein Nachholversand und zwar über alle Kanäle, weil der volle Vermerk gewinnt, und beide Vermerke sind danach weg.
  - Test: Beide Vermerke anlegen, Nachholen auslösen, Transport-Nähte aller vier Kanäle und Vermerk-Datei prüfen.

- **AC-9:** Given ein Handversand („jetzt senden") mit Mail-Ausfall bei zustellendem anderem Kanal / When der Versand endet / Then entsteht kein Vermerk (Bestand on_demand).
  - Test: Handversand mit scheiterndem Mail-Transport auslösen, danach Vermerk-Datei prüfen.

- **AC-10:** Given zwei verschiedene Nutzer A und B mit je einem Preset / When bei A die Mail scheitert und nachgeholt wird / Then entsteht der Vermerk nur bei A, B bleibt unverändert, und die Nachhol-Mail geht nur an die Empfänger von A.
  - Test: Zwei Nutzerverzeichnisse, Vermerk und Nachholen bei A, Zustand und Transporte von B vorher/nachher vergleichen, Mail-Empfänger prüfen.

## Definition of Done

- Neue Kern-Tests (AC-1 bis AC-10) rot vor, grün nach der Änderung; umgeschriebener S2a-Test und die Regressionstests (siehe Test Plan) grün; `tests/test_success_status_guard.py` grün; Ratsche ohne neue Ausnahme.
- Doku-Nachzug erledigt (siehe Affected Files), `tests/test_adr_index_drift.py` grün.
- Nachweis auf Staging per `/e2e-verify` als Regressionsnachweis (Orts-Vergleich mit E-Mail und Telegram, beide zugestellt, kein Vermerk).

## Known Limitations

- Mail-Ausfall ist auf Staging nicht herstellbar; der Nachweis der neuen Regel läuft über Kern-Tests an den echten Transport-Nähten. Die Staging-Mail ist nur Regressionsnachweis für den Normalfall.
- Wetter wird beim Nachholen neu geholt (wie beim bestehenden Nachholer); die Nachhol-Mail kann neuere Werte enthalten.
- Der Nachhol-Hinweis erscheint nur in E-Mail und Telegram; im Mail-Nachholen ist das nur die Mail (SMS/Premium-SMS-Lücke bleibt Nebenbefund #1199).
- Kein Nachhol-Fenster über den Zieltag hinaus (#1777 bleibt eigenes Thema).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** ADR-0018 (Nachtrag aus S2b wird auf „Orts-Vergleich seit S2b2" gestellt); kein neues ADR
- **Rationale:** PO-Entscheid Variante C (Trip und Orte gleich) ergänzt die Nachhol-Regel um den Teilerfolgs-Fall, gestützt auf Kanal-Parität (ADR-0095); die Abweichung von `feat_3260_s2a` AC-8 und `feat_2587` wird per „Abgelöst durch" dokumentiert, nicht still geändert.

## Changelog

- 2026-11-30: Initial spec created (Scheibe S2b2: Mail-Nachholen für den Orts-Vergleich, Gegenstück zu S2b1)
