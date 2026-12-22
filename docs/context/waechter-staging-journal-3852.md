# Context: waechter-staging-journal-3852

Issue #3852 · Refs #3848 #3842 henemm-infra#672 · Stand 2026-12-13

## Request Summary
Vor dem Prod-Deploy soll `/e2e-verify` (Backend-Scope) die Zonen-Drift- und Fehlerzähler
des Staging-Warn-Journals seit dem Staging-Deploy mit derselben Logik wie
`henemm-infra/scripts/check-gregor20.sh` (Abschnitt 2d) auswerten; ein Befund blockt den Nachweis.

## Anlass
#3842 (DWD direkt, Quelle `dwd_cap`) ging live, `check-gregor20.sh` meldete ab 08:45 UTC
`FAIL: dwd_cap: amtliche Warnung keiner Warnzone zuordenbar` (CORE-Heartbeat aus, Incident
henemm-infra#672). Ursache Binnensee-Warnzellen (#3848, geschlossen).

## Related Files
| Datei | Relevanz |
|---|---|
| `.claude/hooks/staging_gate.py` | `write_verdict()` (Zeile ~424) mit Untergates `_telegram_live_gate`, `_frontend_browser_gate` — hier hängt ein neues Untergate ein. Läuft auf dem Server, auch über `ssh henemm-pruefen write-verdict`. |
| `.claude/commands/e2e-verify.md` | Ablauf; Schritt 5 schreibt den Nachweis |
| `internal/scheduler/warn_service_health.go` | aggregiert das Journal zu `warn_service_health` (je Dienst `zone_drift{unmapped_with_warning, unmapped_without_warning, last_with_warning_at, last_without_warning_at}`, `last_attempt_at`, `last_success_at`, `self_throttled`, Sonderschlüssel `journal_read_error`, `meteoalarm_budget`) |
| `henemm-infra/scripts/check-gregor20.sh` 2d (Zeile ~443–560) | Referenzlogik: CORE = journal_read_error oder frische Drift mit Warnung (≤24 h); SOFT = frische Drift ohne Warnung; EXT = Versuch ≤3 h ohne Erfolg ≤3 h, meteoalarm_budget≠ok |
| `.claude/tools/staging_kanal_pruefen.py`, `scripts/staging_pruefkonto_mockupdaten.py` | Muster für Staging-Go-API-Loopback `http://localhost:8091` |

## Fakten vom Server (read-only erhoben)
- Journal `/var/lib/gregor-staging/diagnostics/warn_service_calls.jsonl`: für Nutzer `hem` **nicht lesbar** (Permission denied) → Direktlesen scheidet aus.
- Staging-Go-API `http://localhost:8091/api/scheduler/status` mit Header `X-GZ-Status-Token` (Token `GZ_STATUS_TOKEN` aus `~/gregor_zwanzig_staging/.env`) liefert `warn_service_health` — funktioniert.
- Staging-Deploy-Zeitpunkt ablesbar: `systemctl show gregor-python-staging -p ActiveEnterTimestamp` (heute 11:00:25 UTC).
- Aktueller Staging-Inhalt: nur Altvorkommen (`dpc` 2026-07-31, `meteoalarm_feed` 2026-08-01, beide mit Warnung). **Kein `dwd_cap`-Eintrag** → Staging ruft DWD gar nicht ab (vermutlich keine DE-Orte/-Trips auf Staging oder Scheduler-Abdeckung fehlt). Die Annahme „Staging hatte dieselben Daten“ ist damit nicht belegt.

## Bestehende Muster
- Untergates in `write_verdict` sind fail-soft nur beim Laden des eigenen Moduls, sonst fail-closed mit klarer Meldung und Notausgang-Variable (`GZ_SKIP_FRONTEND_GATE`).
- Frische-Logik ist zeitstempelbasiert, je Kategorie getrennt (Fallstricke 1–3 in check-gregor20.sh).

## Risiken / offene Punkte für die Analyse
1. **Abdeckung:** Ein Wächter auf Staging findet nur, was Staging abruft. Ohne Staging-Abruf der neuen Quelle (hier DWD) bleibt das Gate stumm grün → Abdeckung muss mitgedacht werden (Prüfkonto-Ort in DE? Pflicht „mindestens ein Abruf je Dienst seit Deploy“?).
2. **Zeitfenster:** „seit Staging-Deploy“ statt 24 h, sonst blockieren Altvorkommen jedes Deploy. Direkt nach dem Deploy kann noch kein Abruf gelaufen sein → leeres Ergebnis ist kein Nachweis.
3. **Logik-Duplikat:** check-gregor20.sh lebt in henemm-infra (Inline-Python); eine Kopie im Gate driftet. Alternative: gemeinsame Auswertung in gregor (Python-Modul), check-gregor20.sh ruft es auf.
4. **Ausführungsort:** Gate braucht Server (Loopback 8091, Staging-.env). iMac/Cloud gehen über `henemm-pruefen write-verdict`, das `staging_gate.py` auf dem Server ruft → passt.
5. Gate-Logik = Sicherheitsfläche: fail-closed vs. Verfügbarkeit (kaputtes Gate darf nicht alle Deploys sperren, #1558 AC-8).

## Analysis

### Kernbefund: Der Issue-Ansatz (Staging-Journal auswerten) prüft nichts
- `src/app/egress_guard.py` sperrt auf Staging absichtlich alle echten Warn-Hosts (#1348): zamg, meteoalarm, meteofrance, avalanche.report, slf, … Staging-`warn_service_health` zeigt daher seit August keinen Erfolg (Log: `EgressBlockedError`). Zonen-Drift entsteht erst nach erfolgreichem Abruf echter Warnungen → auf Staging strukturell 0.
- Einzige Ausnahme `opendata.dwd.de` (TEST_ACCESS) → `dwd_cap` wäre erreichbar, wurde aber nie abgefragt: Abfrage nur für Trips/Vergleiche mit Schalter „amtliche Warnungen“ und Punkt in DWD-Zelle (`trip_alert.py:1124`, `compare_official_alert.py:193`, `dwd_cap.covers`). Prüfkonto hat DE-Orte (Münsterland, Nordsee-Archiv), aber offenbar ohne Schalter bzw. ohne aktive Etappe.
- Die Annahme im Issue „Staging hatte dieselben Daten“ ist widerlegt. Variante A (Statusauswertung seit Deploy) wäre immer grün = Scheinsicherheit; mit EXT-Kategorie würde sie jedes Deploy blocken.
- #3848-Ursache war ein Kategorienfehler (Binnensee-Zellen `2…` als Drift). Die Fixture `tests/fixtures/dwd_cap/*.zip` (13.12. 07:04 UTC) enthielt die Seezelle `203464000`; Test T6 hielt sie als erwartete Drift fest. Ein Test „Aufzeichnung gegen Zonenkarte: Drift = 0“ hätte die Entscheidung schon in der Entwicklung erzwungen.
- Offizielle DWD-Zellliste (cap_warncellids_csv, 11 828 Zellen) gegen Geometrie: 91 Küstenkreise (`1…`) fehlen legitim, weil der Feed dort `9…`-Teilzellen nutzt → Volllisten-Test bräuchte Abbildungstabelle, verworfen. Aktuelle Fixture: 0 unbekannte Zellen außer `2…`/`501…`.

### Varianten
| Variante | #3848 vor Live gefangen? | Aufwand | Risiko |
|---|---|---|---|
| A Staging-Status seit Deploy (Issue) | nein (Hosts gesperrt, dwd_cap nie gerufen) | ~120 LoC + Duplikat der Infra-Logik | Scheinsicherheit |
| B Offline-Zonen-Abdeckungstest je Quelle (Aufzeichnung, Drift = 0) + Meta-Test „jede registrierte Warnquelle hat einen“ | ja (Seezellen hätten den Test rot gemacht) | ~60 LoC Test, kleine Extraktion in dwd_cap | sehr gering, deterministisch |
| C Live-Probe in /e2e-verify auf dem Server: Gesamtfeed jeder auf Staging erreichbaren Warnquelle (heute dwd_cap) abrufen, alle Zellen gegen Zonenkarte | ja (realer Feed am Deploy-Tag) | Werkzeug ~80 LoC + Untergate ~50 LoC | mittel: Netz → nur Warnung, Befund → Block |

### Entscheidung (Tech Lead): B + C, A verworfen
1. **B** Kern-Schicht: reine Funktion `unknown_cells(warnings)` aus `_log_unknown_cells` herauslösen; Test „dwd_cap-Aufzeichnung: keine unbekannte Zelle“; Meta-Test: jede in `official_alerts/__init__.py` registrierte Quelle mit Zonenkarte steht in einer Abdeckungs-Liste mit Aufzeichnung (neue Quelle ohne Eintrag = rot).
2. **C** Untergate `_warnquellen_probe_gate` in `staging_gate.write_verdict`, Pflicht, wenn der Änderungssatz `src/services/official_alerts/` berührt: Werkzeug `.claude/tools/warnquellen_probe.py` holt den Gesamtfeed (Host muss TEST_ACCESS sein), wertet mit derselben Funktion aus. Unbekannte Zelle → Verdict verweigert mit Zellliste; Netz-/Abruffehler → laute Warnung, kein Block; Modul nicht ladbar → fail-soft (#1558 AC-8); Notausgang `GZ_SKIP_WARNQUELLEN_PROBE=1`.
3. `journal_read_error` bleibt bei check-gregor20 (Prod), keine zweite Kopie der 2d-Logik.
4. Nebenbefund für eigenes Issue: Prüfkonto ruft auf Staging keine amtlichen Warnungen ab (DE-Ort mit Schalter fehlt).

### Betroffene Dateien
`src/services/official_alerts/dwd_cap.py` (MODIFY, ~10 LoC), `.claude/tools/warnquellen_probe.py` (CREATE), `.claude/hooks/staging_gate.py` (MODIFY), `.claude/commands/e2e-verify.md`, `docs/reference/gates_und_ratschen.md` (MODIFY), Tests `tests/tdd/test_warnquellen_zonenabdeckung.py`, `tests/tdd/test_staging_gate_warnquellen_probe.py` (CREATE). App-Code klein, im Limit.
