# Context: feat-3260-s2b2-orte-mail-nachholen

Issue #3260, Schritt 2, Scheibe S2b2 (Folgescheibe von S2b1, live seit Prod f5bab5c).

## Request Summary

PO-Entscheid 2026-11-30 (Variante C, Issue-Kommentar): Scheitert beim **geplanten** Orts-Vergleich-Briefing nur die Mail, während Telegram/SMS/Premium-SMS zugestellt haben, wird später **nur die Mail** nachgeschickt (Hinweis „Nachgeliefert"), wie beim Trip seit S2b1. Heute (Stand S2a) entsteht in diesem Fall kein Vermerk, die Mail geht verloren (`feat_3260_s2a_orte_zustellbilanz` AC-8).

## Related Files

| Datei | Relevanz |
|---|---|
| `src/services/scheduler_dispatch_service.py` | Einziger Produktcode der Scheibe. `send_one_compare_preset` (:763-1112): Teilerfolg-Zweig :1055-1061 (heute nur Diagnose-Spur), Clear :1066-1067, Fehlerpfade `_mark_compare_undelivered` (:1047-1052 `channels_unreachable`, :1040 Ausnahme). Nachholer: `_compare_marker_groups` (:361), `_catchup_verdict` (:378, `sent` ⇒ drop :397), `_catchup_slot_ausgang` (:404), `_send_catchup` (:422), `process_compare_pending_markers` (:455). |
| `src/services/pending_briefings.py` | Liefert schon `MAIL_ONLY`, `is_mail_only()`, `dispatch_error_hint()` (S2b1) — unverändert nutzbar. |
| `src/services/trip_report_scheduler.py` | Vorbild S2b1: `_mail_nachholen` (:1130-1160), Vermerk NACH dem Clear (:2138-2148), Seiteneffekt-Sperren per `mail_only_catchup`. Nicht ändern. |
| `src/services/user_tier.py:112` | `resolve_restricted_channel_flags("email")` ⇒ nur Mail, ohne Preset-Opt-in-Prüfung ⇒ der Nachholer muss vorher selbst prüfen, ob Mail im Preset noch wirksam ist. |
| `tests/tdd/test_feat_3260_s2a_orte_zustellbilanz.py` | AC-8-Test (:417ff, „kein Vermerk bei Teilerfolg") legt das Alte fest ⇒ umschreiben. |
| `tests/tdd/test_compare_briefing_nachholen.py` | Bestehende Nachhol-Tests (#2587), Fixture-Vorbild, muss grün bleiben. |
| `tests/tdd/test_feat_3260_s2b1_trip_mail_nachholen.py` | Test-Vorbild (echte Transport-Nähte, Zustandsvergleich vorher/nachher). |

## Existing Patterns

- Vermerk-Ablage geteilt Trip+Orte (`pending_briefings.json`, Lock, RMW). Feld `channels` additiv; fehlt = alle Kanäle.
- Nachholer Orte entfernt den Vermerk **vor** dem Senden (AC-6 Absturzschutz); scheitert der Nachholer, schreibt der Fehlerpfad in `send_one_compare_preset` einen frischen (vollen) Vermerk.
- Slot-Ausgangsspeicher (`compare_slot_store`, #1777) vermerkt `sent` für den regulären Slot, auch bei Teilerfolg ⇒ `_catchup_verdict` würde einen Mail-only-Vermerk sofort verwerfen.

## Analyse (Score 2: Context + Analyse kombiniert)

Notwendige Änderungen (alle in `scheduler_dispatch_service.py`, ca. 60-80 Prod-LoC):

1. **Vermerk schreiben:** Im Zeitplan-Versand (`not on_demand`, kein Mail-Nachholen) bei `"email" in failed_channels` nach `_clear_compare_dispatch_error` einen Vermerk mit `channels=MAIL_ONLY` schreiben (`_mark_compare_undelivered` um optionales `channels` erweitern). Reihenfolge wie Trip: nach dem Clear, sonst räumt er ihn im selben Lauf weg.
2. **Nachhol-Urteil:** `slot_ausgang == "sent"` ⇒ drop gilt NICHT für Mail-only-Vermerke (der Slot ist ja wegen der anderen Kanäle `sent`). `wait` bleibt (regulärer Slot desselben Zieltags sendet ohnehin auch die Mail), ebenso Zieltag vorbei / gelöscht / pausiert ⇒ drop.
3. **Gruppen-Vertreter:** Liegen für (preset, Zieltag) ein voller und ein Mail-only-Vermerk vor, gewinnt der volle (er stellt die Mail mit zu). Sortierung: volle vor Mail-only, dann frühste Slot-Stunde.
4. **Mail-Nachholen senden:** `_send_catchup` bei Mail-only-Vermerk mit `restrict_to_channel="email"` und neuem Schalter `mail_only_catchup=True` an `send_one_compare_preset`. Vorab: Mail im Preset nicht mehr wirksam (`email` nicht in `_effective_compare_briefing_channels`) ⇒ Vermerk neutral verwerfen (`no_channels`).
5. **Seiteneffekte im Mail-Modus unterdrücken** (wie Trip AC-3): kein `_anchor_and_reset`, kein `mark_first_briefing`, kein `record_official_alerts_reported`/`_settle_compare_briefing`, kein `_clear_compare_dispatch_error`, kein `save_compare_preset_status`? (Status = letzter Versand mit top_ort; Trip-Parität: Trip überspringt Statusschreiben nicht explizit — Entscheidung in Spec: Status unverändert lassen, da kein neues Briefing). Versand-Historie: genau ein Eintrag nur mit `email`.
6. **Erneutes Scheitern:** Mail scheitert im Mail-Nachholen erneut (Outcome `channels_unreachable` bzw. Ausnahme) ⇒ Mail-only-Vermerk erneut schreiben (nicht den vollen), `attempts`+1, Verfall über Zieltag.

Kein Go-, Frontend- oder Katalog-Code. Ratsche (`test_ein_katalog_eine_verarbeitung_ratsche.py`) unberührt (keine Metrik-Listen/Schwellen).

## Dependencies

- `feat_2587_compare_briefing_nachholen` (:47, :105 AC-8? nein — :47 Planungs-Absatz, :228 Known Limitation „nur wenn kein Kanal zugestellt") ⇒ Nachzug „Abgelöst durch #3260 S2b2".
- `feat_3260_s2a_orte_zustellbilanz` AC-8 (:105) und Known Limitation (:120) ⇒ als abgelöst markieren.
- `feat_3260_s2b1_trip_mail_nachholen` Known Limitations (Zwischenstand) ⇒ als erledigt markieren.
- `docs/reference/api_contract.md:1012` letzter Satz „folgt mit Scheibe B" ⇒ nachziehen.
- ADR: S2b1 hat ADR-0018/0086 bereits für „Trip und Orte gleich" nachgezogen? — in Phase 3 prüfen; sonst Nachtrag.

## Risks

- **Doppelversand:** Mail-only-Nachholen darf keine SMS/Telegram auslösen ⇒ `restrict_to_channel="email"` + Test mit allen vier Transport-Sinks.
- **Anker/Alarm-Gedächtnis:** Mail-Nachholen darf den Alarm-Anker nicht verschieben (sonst Alarm-Lücke) ⇒ Zustandsvergleich vorher/nachher.
- **Slot-Speicher:** `_catchup_verdict`-Ausnahme darf volle Vermerke nicht betreffen (#1777 AC-14 bleibt).
- **Mandantentrennung:** zwei Nutzer, Vermerk nur bei A.
- Mail-Fehlerpfad auf Staging nicht herstellbar (wie S2a/S2b1) ⇒ Nachweis über Kern-Tests an echten Transport-Nähten; Staging-Mail nur als Regressionsnachweis.

## Analysis

**Type:** Feature (Kanal-Parität Trip/Orte, PO-Entscheid Variante C 2026-11-30). Kombinierter Durchgang (Score 2), Grundlage siehe Abschnitt „Analyse" oben; Agenten-Fan-out entfällt, da Vorbild S2b1 1:1 übertragbar und Code vollständig gelesen.

### Affected Files

| Datei | Change | Grund |
|---|---|---|
| `src/services/scheduler_dispatch_service.py` | MODIFY | Vermerk nach Clear, Urteil-Ausnahme, Vertreter-Sortierung, `_send_catchup` Mail-Modus, Parameter `mail_only_catchup` an `send_one_compare_preset` mit Seiteneffekt-Sperren, Mail-only-Vermerk bei erneutem Scheitern |
| `tests/tdd/test_feat_3260_s2b2_orte_mail_nachholen.py` | CREATE | ACs, echte Transport-Nähte (Fixture `aus` aus S2a-Test wiederverwenden) |
| `tests/tdd/test_feat_3260_s2a_orte_zustellbilanz.py` | MODIFY | AC-8-Test (:420) auf neue Regel: alter Vermerk geräumt, neuer Mail-only-Vermerk |
| `docs/specs/modules/feat_3260_s2a_orte_zustellbilanz.md`, `feat_2587_compare_briefing_nachholen.md`, `feat_3260_s2b1_trip_mail_nachholen.md` | MODIFY | abgelöste Stellen markieren |
| `docs/adr/0018-provider-fallback-ohne-kaschieren.md`, `docs/reference/api_contract.md` | MODIFY | „Orts-Vergleich folgt mit S2b2" → gilt seit S2b2 |

### Scope / Risk

~70 Prod-LoC, ~150 Test-LoC, Doku ~20. Risiko mittel (Versandpfad, Doppelversand, Anker). 

### Technical Approach (Entscheidungen Tech Lead)

- `_mark_compare_undelivered(..., channels=None)`: setzt `channels` nur, wenn übergeben (Bestand unverändert).
- `_catchup_verdict(..., mail_only=False)`: `sent` ⇒ drop nur, wenn nicht mail_only.
- `_compare_marker_groups`: Sortierschlüssel `(is_mail_only, slot_hour)` ⇒ voller Vermerk gewinnt.
- `_send_catchup`: Mail-only ⇒ vorab `"email" in _effective_compare_briefing_channels(...)` (mit `mail_to`), sonst `no_channels` (Vermerk ist schon entfernt, neutral). Sonst `send_one_compare_preset(..., restrict_to_channel="email", mail_only_catchup=True)`.
- In `send_one_compare_preset` bei `mail_only_catchup`: Fehler-/`channels_unreachable`-Zweig schreibt Mail-only-Vermerk mit `retry_of` (attempts+1) statt vollem; kein `_anchor_and_reset` (auch nicht im Ausnahme-Zweig), kein Clear, kein first_briefing/Warnungs-Settle, kein `save_compare_preset_status` (kein neuer Lauf, `last_run` gehört dem Briefing); Historie: ein Eintrag nur `email`.
- Regulärer Zeitplan-Versand: nach `_clear_compare_dispatch_error` bei `"email" in failed_channels` Mail-only-Vermerk schreiben.

### Open Questions

Keine Produktfrage offen (PO-Entscheid deckt Trip und Orte gleich ab).
