# Context: fix-2851-dauerregen-anker (Issue #2851)

## Request Summary

Dauerregen > 3 h löst heute einen zweiten Radar-Alarm für dasselbe andauernde Ereignis aus (gemessen in #2009, Wächter 3: 4 h Regen, Läufe alle 5 Min → Alarme 10:03 und 13:08). Ziel: genau ein Alarm über die ganze Dauer eines ununterbrochenen Regenereignisses, in Trip UND Ortsvergleich (geteilter Code, ADR-0021), wirksam für alle Kanäle (ADR-0095). Herkunft: PO-Entscheid 2026-11-08 in #2009 (dort AC-3 eingegrenzt auf „höchstens einer je 3 h").

## Root Cause (aus Code belegt)

- `src/services/alert_gate.py:619` `_times_overlap`: Punkt-gegen-Punkt-Vergleich `|point_at - entry_point_at| <= cooldown_minutes`, Default `NOWCAST_HORIZON_MIN` (180). Beide Radar-Aufrufer übergeben kein `cooldown_minutes` → Grenze 180 Min.
- Der Anker eines laufenden Regens ist seit #2009 „jetzt" (`alert_log.nowcast_onset_at`, Variante B) — er wandert mit jedem Lauf.
- `record_event_identity` (`alert_gate.py:872`) schreibt den Registereintrag NUR nach erfolgreicher Zustellung (F001-Symmetrie). Unterdrückte Läufe schreiben nichts → `entry.point_at` bleibt bei 10:03 stehen; ab 13:03+5 Min > 180 Min → kein Match → zweiter voller Alarm.
- `check_event_identity_gate` ist per Spec #1467 S4b-1 AC-3 ein **reiner Lesevorgang** — ein Fortschreiben muss deshalb eine eigene Funktion sein, die der Aufrufer im Unterdrückungs-Zweig aufruft (oder das Gate liefert den Schlüssel des Treffers zurück).

## Related Files

| Datei | Rolle |
|---|---|
| `src/services/alert_gate.py` | `_times_overlap`, `_find_matching_entry` (gibt heute nur Severity/covered_until/source/reported_at zurück, nicht den Schlüssel), `_covers_materially_more` (V1), `check_event_identity_gate`, `record_event_identity` |
| `src/services/trip_alert.py:2834` | Trip-Radar: Gate mit `point_at=_onset_dt`, Segmente `radar_ereignis_segmente(...)`; Unterdrückungs-Zweig ab ~2845; Registrierung `:3014` |
| `src/services/compare_radar_alert.py:324` | Ortsvergleich-Radar: Gate je Ort, `entity_id=f"{preset_id}:{loc.id}"`, `segment_ids=[loc.id]`; Registrierung `:500`; `_identity_inputs` `:77` (geteilte Ableitung) |
| `src/services/alert_state.py` | Speicher (`AlertStateService.load/save`), Read-Modify-Write |
| `src/services/compare_official_alert.py`, `trip_alert.py:964/3468` | Amtlich/Abweichung nutzen dasselbe Register (Intervall-Einträge) — dürfen durch die Änderung nicht verändert werden |
| `tests/tdd/test_2009_laufender_regen_vorlauf_entdopplung.py` | Wächter 3 (heute `<= 2` Alarme, Abstand > 180) und Wächter 4 — Messstrecke für AC; echte Läufe über `AlarmPruefstrecke` und `CompareRadarAlertService` |
| `tests/tdd/test_compare_radar_alert_event_identity.py`, `test_compare_alert_event_identity_unberuehrt.py`, `test_compare_official_alert_event_identity.py` | bestehende Identitäts-Tests (Regression) |

## Existing Patterns

- Geteilter Baustein in `alert_gate.py`, beide Pfade rufen ihn auf (ADR-0021, #1467 S4b-1 / #1917 S4b-2).
- Eskalation (V2) immer zuerst, dann V1-Ausnahme (`_covers_materially_more`), dann Unterdrückung — Reihenfolge strukturell fest.
- Read-Modify-Write mit Merge im Alarm-Zustand (CLAUDE.md, Daten-Schema-Reworks).
- Fail-soft bei kaputten Registereinträgen (AC-7/AC-19 #1467).

## Existing Specs

- `docs/specs/modules/rework_1467_s4b_entdopplung.md` (Gate-Semantik, „reiner Lesevorgang")
- `docs/specs/modules/rework_1917_s4b2_compare_entdopplung.md`
- `docs/specs/modules/fix_2009_laufender_regen_vorlauf.md` (Variante C „stabiler Anker" als Folgeticket genannt, Abgrenzung)
- `docs/specs/modules/fix_2848_radar_verschaerfung_kennzeichnen.md` (Mengen-Verschärfung bricht durch — muss erhalten bleiben)

## Lösungsrichtung (Issue)

„Ereignis dauert an"-Fortschreiben: bei einem unterdrückten Radar-Lauf den Anker des gefundenen Registereintrags auf den aktuellen Lauf nachziehen (z. B. Feld `last_seen_at`/`point_at` fortschreiben). Slot-Start allein (Variante C) reicht nicht.

## Risks

- **Fehlerrichtung „Alarm bleibt aus":** Fortschreiben darf Eskalation (V2, inkl. `quantitative_escalation` #2065/#2848) nicht schlucken; Regen, der aufhört und Stunden später neu beginnt, muss wieder alarmieren („ununterbrochen" definieren: Lücke = keine Regen-Läufe).
- Nur Radar-(`nowcast`)-Einträge fortschreiben? Ein amtliches Intervall darf nicht durch Radar-Läufe künstlich verlängert werden (Quelle bleibt). Klären in der Analyse.
- Gate bleibt reiner Lesevorgang (#1467 AC-3) → separates Fortschreiben im Unterdrückungs-Zweig beider Aufrufer.
- Unterdrückung durch andere Gates (Sperrzeit, Tagesbudget) vor dem Identitäts-Gate schreibt nicht fort → Lücke? Prüfen, welche Gates vor dem Identitäts-Gate liegen.
- V1-Ausnahme (`_covers_materially_more`) nutzt `covered_until` des Eintrags; mit fortgeschriebenem Anker ändert sich das Verhalten — muss bewusst sein.
- Bestandsdaten: neues optionales Feld, alte Einträge ohne Feld fail-soft lesbar.

## Analysis

**Type:** Bugfix (Bug-Intake + Plan-Bewertung, 2026-11-30)

### Root Cause (bestätigt)
- `alert_gate.py:639-643` Punkt-vs-Punkt-Grenze 180 Min gegen `entry.point_at`; Eintrag nur bei Zustellung geschrieben (`trip_alert.py:3014`, `compare_radar_alert.py:500`); unterdrückte Läufe schreiben nichts fort.
- Ablauf bei Default-Sperrzeit 120: Läufe 10:08–12:03 enden an der Sperrzeit (Trip `:2542` continue, Compare Hardstop `:255-289`), ab 12:08 unterdrückt das Identitäts-Gate (Abstand 125), ab 13:08 Abstand 185 → kein Match → zweiter voller Alarm.

### Gewählter Ansatz: Variante C (Tech-Lead-Entscheid)
- Neues optionales Feld `last_seen_at` im Registereintrag, nur `source == "nowcast"`. Fehlt/unparsbar → fail-soft Rückfall auf `point_at` (Bestandsdaten unverändert gültig).
- `_times_overlap` Punkt-gegen-Punkt vergleicht gegen `max(entry_point_at, entry_last_seen_at)`; Intervall-Fälle (amtlich/Δ) bit-identisch.
- Kandidaten-Dict aus `_find_matching_entry` erhält zusätzlich `key`; `GateResult` erhält `match_key` (Default None) — rückwärtskompatibel (Tests lesen Einzelfelder).
- Gate bleibt reiner Lesevorgang (#1467 AC-3). Neue Funktion `touch_event_identity(user_id, entity_id, key, now)`: Read-Modify-Write, schreibt nur bei existierendem Eintrag mit `source=="nowcast"`, nur vorwärts, fängt Fehler (Log, kein Crash). `point_at`, `reported_at`, `covered_until` bleiben unverändert (V1-Semantik, Nachtragszitat #2018 unberührt).
- Aufruf im Unterdrückungszweig beider Radar-Pfade bei `reason == REASON_EVENT_DUPLICATE`: Trip (~`trip_alert.py:2845`), Compare je Ort (~`compare_radar_alert.py:330`). Eigener try-Block vor dem Protokolleintrag.
- Eskalation (V2, #2065/#2848) und V1 unverändert: diese Läufe liefern `_ALLOWED`, stellen zu, `record_event_identity` legt neuen Eintrag an.

### Lückengrenze
180 Min (`NOWCAST_HORIZON_MIN`) ab letztem gesehenen (unterdrückten) Regenlauf — entspricht der Ist-Logik („Neubeginn innerhalb 3 h nach Anker = dasselbe Ereignis"), nur relativ zum zuletzt gesehenen Regen statt zum letzten Alarm. Regen, der > 3 h pausiert, alarmiert neu.

### Bewusste Grenzen (in Spec dokumentieren)
- Sperrzeit ≥ 180 Min (nutzerkonfiguriert): Läufe in der Sperrzeit erreichen das Gate nicht; nach Ablauf kann ein zweiter Alarm kommen. Bewusst ausgeklammert, symmetrisch für Trip UND Compare (Compare hat dort strukturell kein Regenwissen, Hardstop vor Nowcast-Abruf). Begründung: der Nutzer hat damit ein Wiederholungsintervall ≥ 3 h gewählt. Variante C+ (Touch vor Trip-Sperrzeit-continue) verworfen: asymmetrisch zu Compare (ADR-0021), zusätzlicher Registerzugriff je Lauf.
- Register-Reset nach Briefing (`alert_state.py:108-140`, bewusst #1467 AC-14) löscht den Anker → außerhalb Scope.

### Verworfene Varianten
| | Kern | Problem |
|---|---|---|
| A | Kette ohne 180-Min-Obergrenze, Lücke 20 Min | Sperrzeit-Lücken (120 Min ohne Touch) reißen die Kette; Verhaltensänderung bei kurzen Pausen |
| B/C+ | Touch zusätzlich in Sperrzeit/Budget-Läufen | Compare ohne Regenwissen → asymmetrisch; mehr Code |

### Affected Files
| Datei | Change |
|---|---|
| `src/services/alert_gate.py` | MODIFY (~50 LoC): `last_seen_at`, `key`/`match_key`, `touch_event_identity` |
| `src/services/trip_alert.py` | MODIFY (~10 LoC): Touch im Identitäts-Unterdrückungszweig |
| `src/services/compare_radar_alert.py` | MODIFY (~8 LoC): Touch je Ort |
| `tests/tdd/test_2851_dauerregen_ein_alarm.py` | CREATE: RED aus Nutzersicht (4 h Regen, Sperrzeit 0 und 120, Trip + Compare → genau 1 Alarm; Pause > 3 h → 2 Alarme; Eskalation bricht durch; amtliche Einträge unberührt; Gate bleibt Lesevorgang) |
| `tests/tdd/test_2009_laufender_regen_vorlauf_entdopplung.py` | MODIFY: Wächter 3 von „≤ 2" auf „genau 1" |

**Scope/Risk:** 3 src-Dateien, ~70 LoC src; Risiko mittel (kritischer Alarmpfad, Fehlerrichtung „Alarm bleibt aus" durch Eskalations-Tests abgesichert).

**Regression:** `test_alert_gate.py`, `test_alarm_szenario_ein_ereignis_ein_alarm.py`, `test_alarm_szenario_laufendes_ereignis.py`, `test_radar_verschaerfung_kennzeichnung_mehrlauf.py`, `test_compare_radar_alert_event_identity.py`, `test_compare_alert_event_identity_unberuehrt.py`, `test_compare_official_alert_event_identity.py`, `test_2009_*`.

### Open Questions
Keine PO-Frage offen — Lückengrenze = Ist-Semantik, Sperrzeit-Grenze wird in der Spec transparent gemacht und mit der Spec freigegeben.

## Stand Phase 6 (Übergabe 2026-11-30)

- RED committed (`test(#2851)`), GREEN durch Developer Agent im Worktree umgesetzt, **noch uncommitted** (Commit-Hook verlangt Adversary VERIFIED): `alert_gate.py` (+59/-4: `match_key`, `last_seen_at` im Overlap und in `_covered_until`-Anker, `touch_event_identity`), `trip_alert.py` (+14), `compare_radar_alert.py` (+14).
- Tests: neue + #2009 21/21 grün (`docs/artifacts/fix-2851-dauerregen-anker/test-green-output.txt`), Regression 149 + 57 grün.
- Abweichung (Tech-Lead akzeptiert, Spec nachgetragen): V1-Abdeckung rechnet für Radar ab `max(point_at, last_seen_at)`.
- `qa_gate.py --run` scheitert: `qa_gate.test_command` nicht konfiguriert → klären (wie andere Workflows im Projekt das Gate fahren, z. B. `docs/reference/gates_und_ratschen.md`).
- Offen: Step 6 GREEN-Freigabe (`workflow.py autonomy` / `auto-green`), Step 7/8 Adversary mit Mutations-Gegenprobe (Mutationen aus Developer-Bericht: Touch-Aufruf Trip/Compare entfernen, Vorwärts-Prüfung entfernen, Touch auch amtlich, Anker in `_covered_until` entfernen).
