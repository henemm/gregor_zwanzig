# Architektur – Gregor Zwanzig

**Updated:** 2026-10-22 (Issue #1743 — Hub-Reiter auf fünf verkürzt: Reiter „Versand" entfällt, Versand ist
Abschnitt unter Wetter-Metriken (Anker `#versand`); Reiter „Vorschau" und Endpoint `GET /api/briefings/{id}/preview`
entfallen ersatzlos; Details `docs/reference/navigation.md`). Vorheriger Stand 2026-09-28 (Issue #2293 Scheibe S2, Epic #1374/#2345 — Ortsvergleich bekommt
ein eigenes, persistiertes `alert_channels`-Objekt für den Alarm-Versand, entkoppelt von
den Briefing-Flags `send_telegram`/`send_sms`/`send_premium_sms`; neuer eigener
Premium-SMS-Schalter im Versand-Abschnitt des Ortsvergleichs, löst die stille Kopplung
„Alarm-Premium-SMS-Klick schaltet Briefing-Premium-SMS mit" (#2448) auf; Alt-Bestand ohne
`alert_channels` wird beim Laden in-memory materialisiert (kein Write-Back), ein Legacy
`send_premium_sms=true` wird dabei als Alarm-Absicht gedeutet und das Briefing-Flag beim
nächsten Speichern bereinigt; siehe „Premium-SMS als Versandkanal" unten, Spec
`docs/specs/modules/feat_2293_s2_compare_alarm_kanaele.md`); 2026-09-14 (Issue #2317 — Speichern beim Entladen/„Aktualisieren"/Anzeige nach
Neuladen: Trip-Reiter reichen `init` (keepalive) über `shared/tripSpeicherung.ts` durch statt es zu
verschlucken; `+layout.svelte` stellt per Svelte-Context (`stores/aktiveSpeicherung.ts`) eine
Anmeldestelle bereit, an der `serviceWorkerUpdate.ts` vor `SKIP_WAITING` eine ausstehende
Speicherung regulär abwartet (`SaveStatus.laufendeSpeicherung`); `stores/nachEntladenNachladen.ts`
holt nach einem per Merker (`geraetespeicher.ts`, `gz-nachladen`) erkannten Entladen-Speichern bis
zu 6× den Server-Stand nach, ohne eine neue lokale Eingabe zu überschreiben; siehe „Trip-Editor &
Compare-Editor Save-Strategien" und „PWA" unten, Spec `docs/specs/modules/speicherung_beim_neuladen.md`);
2026-08-11 (Issue #1745 Scheibe A — Premium-SMS ist jetzt auch im
Alarme-Reiter als vierter Kanal sichtbar/schaltbar, mit eigener Dringlichkeits-Schwelle, in
**beiden** Flächen (Trip UND Ortsvergleich); wirkt sofort für Gewitter-, Änderungs- und
amtliche Alarme, **nicht** für Regen-/Radar-Alarme, die weiterhin am Briefing-Flag hängen
(Scheibe B, #1752, noch offen); reines Frontend, keine Backend-Änderung — löst die
„Alarm-/Vergleichspfad und Oberfläche folgen erst mit S2b/#1701 bzw. S3"-Aussage der
#1676-S2a-Zeile unten ab, die inzwischen von #1701 (Backend) und #1745 (Oberfläche)
eingeholt wurde; siehe „Premium-SMS als Versandkanal" unten); 2026-08-11 (Issue #1667 S3 — Radar-/NowCast-Alarm-Segmentauswahl in `check_radar_alerts` tagesübergreifend: `trip_segments.py::resolve_current_segment()` fällt bei einer Etappe mit Ankunft nach Mitternacht auf das noch aktive Ziel-Segment des Vortags zurück (aktiv heute → aktiv gestern → Vorschau heute[0] → nichts) statt `[]`/Falsch-Ortung zu liefern; der Briefing-Schnappschuss-Vergleich liest fortan unter dem Datum des gewählten Segments statt starr unter `today`; Issue #1667 damit vollständig geschlossen); 2026-08-10 (Issue #1676 Scheibe S2a — Premium-SMS wird vierter Versandkanal `premium_sms`, ausschließlich fürs Trip-Briefing: fester Absender `4916092172595`, Empfänger die in S1 gelernte Rückadresse aus `user.json`, Verfall nach 30 Tagen ohne Nachlernen, fail-closed mit auswertbarem Grund statt stillem Ausbleiben, eigenes Tier-Gate nur `premium`; ADR-0049 schreibt ADR-0004 fort — Kanalliste jetzt E-Mail · Telegram · SMS · Premium-SMS; Alarm-/Vergleichspfad und Oberfläche folgen erst mit S2b/#1701 bzw. S3); 2026-08-10 (Issue #1676 Scheibe S1 — neuer Premium-SMS-Rückkanal: `InboundSmsReader` pollt das seven.io-Journal auf Garmin-inReach-Antworten und lernt die Rückadresse über den neuen internen Go-Endpoint `POST /api/internal/premium-sms-learn`; kein Trip-Befehlskanal, kein Frontend); 2026-08-03 (Issue #1460 Teil 1, ADR-0043 löst ADR-0040 ab — Wertebereich (`corridors[].notify`) fällt als Alarm-Auslöser weg, Empfindlichkeitsstufe bleibt einziger Regler und wirkt bei Gewitter über das erreichte Niveau statt die Sprunggröße, symmetrisch für Verschärfung und Entwarnung; Melde-Gedächtnis-Reset löscht beim Briefing nur noch den Änderungs-Raum, der amtliche Raum bleibt erhalten); 2026-07-21 (Doku-Audit #1341 — Frontend-Sektionen auf Ist-Stand: Wizards entfernt, Organisms-Barrel korrigiert, /api/subscriptions → /api/compare/presets + /api/briefings); 2026-07-03 (Issue #1001 — Telegram-Ausgabe neu gebaut: `render_telegram_bubbles()` ersetzt `render_narrow()` für den Telegram-Kanal, Multi-Bubble-Versand statt Prosa-Nachricht, echte Monospace-Segment-Tabellen, Inline-Keyboard-Aktionen-Bubble); 2026-06-30 (Issue #919 — Radar-Alert auf kanonischen Renderer migriert: `OnsetEvent`-Datenklasse + `cooldown_display` in `model.py`, Onset-Zweige in alle vier `render_*`-Funktionen, `check_radar_alerts` baut jetzt `AlertMessage(OnsetEvent(...))`, `src/outputs/radar_alert.py` gelöscht); 2026-06-26 (Issue #887 — SMS/Telegram Report-Konsistenz: SMS `pop_hourly` aus `agg.pop_max_pct`, Telegram Detail-Zeile mit config-gesteuerten Metriken; Issue #884 — HTML-Mail Fidelity: 8-Sektion-Layout mit zweispaltigem Header + Stats-Grid, Ziel-Sektion, Ausblick mit Risk-Dot, Kommandos-Sektion, zweigeteilt Footer); 2026-06-15 (Issue #822 — Radar-/Regen-Nowcast-Alert segmentbewusst: gemeinsamer Segment-Helfer, aktives/nächstes Segment nach Tageszeit, Ort-Label via build_segment_label, Tour-TZ via tz_for_coords, dynamischer Cooldown-Text); 2026-06-14 (Issue #816 — Alert-Abweichungs-Kern: read-only Snapshot, alert_state Melde-Gedächtnis, knapper Render-Pfad); 2026-06-12 (Issue #758 — Einheitlicher Speicher-Status-Indikator + Trip-Editor Auto-Save; #733 Briefing-Mail-Validator Marker-Header); 2026-06-11 (Issue #749 — Day Comparison Renderer: render_day_comparison_html/plain für Vortag-Vergleich-Sektion); 2026-06-09 (Issue #675 — Etappen-Startzeiten Editor-Widget; Issue #671 — Bot-Menü automatisch beim Service-Start + Live-Selftest); 2026-06-08 (Issue #655 — Telegram callback_query + editMessageText Zoom-Navigation); 2026-06-07 (Issue #637 — Telegram Webhook Migration); 2026-06-03 (Issue #572 — Inbound-Handler Multi-User Routing); 2026-05-31 (Issue #483 — Demo-Modus im Vorschau-Tab; Issue #495 — MapCanvas Leaflet-Karte; Issue #475 — OutputLayoutEditor zu Organisms)

## Überblick
Gregor Zwanzig ist ein verteiltes System mit separatem Frontend (SvelteKit) und einem Dual-Stack-Backend (Go + Python):

- **Go-API:** REST-API (Port 8090), Auth/Sessions, Mandantentrennung, Persistenz/Store, Proxy zum Python-Core, **Cron-Taktgeber** (einzige Zeitsteuerung, ruft die Python-Job-Endpunkte auf)
- **Python-Core:** Wetter-Domäne (Provider, Risk Engine, Aggregation), alle Kanal-Renderer und -Transporte, **Job-Ausführung** (Fälligkeit je Trip/Vergleich, Versand), Alerts, Inbound-Handler (FastAPI, Port 8000) — ohne eigenen Timer
- **Frontend:** SvelteKit Web-UI für Trip-Management, Konfiguration und Orts-Vergleiche
- **Channels:** E-Mail (SMTP), Telegram, SMS (seven.io), Premium-SMS (seven.io, Garmin
  inReach) — als **Versandkanal** seit Issue #1676 S2a im Trip-Briefing UND seit #2275
  (Backend) bzw. #2293 S2 (eigener Schalter im Versand-Abschnitt) im Ortsvergleich-Briefing
  verdrahtet — zwei getrennte Felder (`Trip.report_config.send_premium_sms`,
  `ComparePreset.SendPremiumSms`); als **Alarm-Kanal** seit #1701 (Backend) und #1745
  Scheibe A (Oberfläche, Alarme-Reiter) in **beiden** Flächen verdrahtet — Trip UND
  Ortsvergleich, für Gewitter-, Änderungs- und amtliche Alarme; seit #1752 (Scheibe B)
  auch für Regen-/Radar-Alarme. Seit #2293 S2 ist der Alarm-Kanal (`alert_channels`) am
  Ortsvergleich vom Briefing-Kanal (`send_premium_sms`) vollständig entkoppelt, identisch
  zum Trip; siehe ADR-0049
- **Abo-Objekte:** Briefing-Subscriptions für Trips (ADR-0023) und Compare-Presets für Orts-Vergleiche — getrennte Domänenobjekte, keine gemeinsame „Subscription“-Abstraktion mehr

Siehe `docs/adr/0015-dual-stack-zielarchitektur.md` für die verbindliche Zuständigkeitsgrenze.

---

## Backend Architecture (Dual-Stack)

Das Backend besteht aus zwei klar getrennten Schichten (siehe `docs/adr/0015-dual-stack-zielarchitektur.md`):

- **Go-API (`gregor-api`, Port 8090):** REST-API, Auth/Sessions, Mandantentrennung,
  Persistenz/Store (`internal/store/`), Proxy zum Python-Core und Cron-Taktgeber
  (`internal/scheduler/`, s. „Scheduler-Zuständigkeit“).
- **Python-Core (`api/` + `src/`, interner Port 8000):** Wetter-Domäne
  (Provider, Normalisierung, Risk Engine, Aggregation), alle Kanal-Renderer und -Transporte,
  Job-Ausführung der Scheduler-Endpunkte (ohne eigenen Timer), Alert-System, Inbound-Handler.

### Scheduler-Zuständigkeit (Ist-Stand, Code-belegt 2026-10-21)

**Go löst aus, Python führt aus.** Die einzige Zeitsteuerung ist der Go-Cron in
`internal/scheduler/scheduler.go` (robfig/cron, Zone `cfg.SchedulerTimezone`, Jobtabelle
`scheduler.go:341-360`, 8 Cron-Einträge / 9 Jobs). Der Python-Core hat **keinen eigenen Timer**
(kein APScheduler o. ä.); er stellt je Job einen `POST /api/scheduler/<job>`-Endpunkt
(`api/routers/scheduler.py`) und entscheidet dort selbst die **Fälligkeit** (welcher Trip/Vergleich
in seiner Ortszeit jetzt dran ist: `trip_report_scheduler.py`, `compare_slot_scheduler.py`,
Idempotenz `briefing_slots.py`), rendert und versendet. Trip **und** Ortsvergleich sind ab der
Slot-Stunde (Ortszeit) 3 Stunden lang fällig (gemeinsames Fensterprädikat, fängt ausgefallene oder
doppelte Ticks an Zeitumstellungstagen auf); Doppelversand verhindert je ein Vermerk
(`briefing_slots.json` Trip, `briefing_slots_compare.json` Ortsvergleich je Vergleich/Slot/Ortstag/Zone,
#1777).

| Go-Job (`jobID`) | Takt | Python-Endpunkt | Aufruf |
|---|---|---|---|
| `briefing_dispatch` → `trip_reports_hourly` + `compare_presets_daily` | `*/15 * * * *` (seit #2795, vorher `0 * * * *`; Viertelstunden-Raster, Nachholfenster 3 h) | `/trip-reports`, `/compare-presets-daily` | je Nutzer (`runForAllUsers`) |
| `alert_checks` | `*/15` | `/alert-checks` | je Nutzer |
| `compare_alert_checks` | `*/15` | `/compare-alert-checks` (Abweichung + amtliche Warnungen, seit #2286) | je Nutzer |
| `radar_alert_checks` | `3-58/5` | `/radar-alert-checks` | je Nutzer |
| `compare_radar_alert_checks` | `3-58/5` | `/compare-radar-alert-checks` | je Nutzer |
| `inbound_command_poll` | `*/5` + Push-Kick `/api/webhooks/mail/{secret}` | `/inbound-commands` (IMAP) | global |
| `premium_sms_poll` | `*/5` + Push-Kick `/api/webhooks/sms/{secret}` | `/inbound-sms` (seven.io-Journal) | global |
| `data_write_selftest` | `*/15` | — (Go-intern, `probeDataWritable`) | — |

Telegram-Eingang hat keinen Cron-Job: Push über `POST /api/webhooks/telegram/inbound` (Go;
Auth allein per Header `X-Telegram-Bot-Api-Secret-Token`, kein Secret im Pfad, #1814) →
`POST /api/internal/telegram-webhook` (Python). Status/Observability: `GET /api/scheduler/status`
(Go). Manuelle Sofortversände (`/api/scheduler/trips/{id}/send`, `.../compare-presets/{id}/send`)
laufen nicht über den Cron.

**Schreib-Autorität (#2158, ADR-0083):** Go ist **nicht** alleiniger Schreiber — auch der
Python-Kern schreibt `data/users/<uid>/briefings/<id>.json` (Telegram-/SMS-Kommandos,
`skip_next`, Distanz-Backfill, Compare-Preset-Status). Beide Prozesse sperren dieselbe Datei
`briefings/<id>.json.lock` per `flock` (Go `LockBriefing`, Python `src/services/file_lock.py`);
Python schreibt atomar (tmp + `os.replace`) über `update_trip` (frisch lesen unter Sperre).
Fristablauf (~5 s) ⇒ Go antwortet 503 + `Retry-After`. Orte, Gruppen und Metrik-Vorlagen
haben In-Prozess-Sperren je Nutzer. Lock-Reihenfolge: Quota → Gruppen/Vorlagen → Ort →
Briefing-Mutex → flock. Gilt nur auf lokalem Dateisystem. Ersetzt ADR-0031.

Die Vertragsgrenze zwischen Go und Python ist HTTP mit den DTOs aus
`docs/reference/api_contract.md`. Seit Issue #2142 authentifiziert sich die Go-API gegenüber
dem Python-Core mit einem gemeinsamen Geheimnis (`GZ_CORE_SHARED_SECRET`, Header
`X-GZ-Core-Auth`) — Details siehe `docs/adr/0062-python-core-authentifiziert-gegenueber-go.md`. Seit #2159 gilt dasselbe
Geheimnis in Gegenrichtung: Die internen Go-Endpunkte (`/api/internal/premium-sms-learn`,
`/api/internal/telegram-connect`) verlangen zusätzlich zum Localhost-Guard `X-GZ-Core-Auth`;
Python ruft sie über `src/lib/go_internal.py::post_internal` (Basis-URL `GZ_GO_API_URL`).
Seit #2190 verweigert der Python-Core den Start, wenn seine uvicorn-Config auf etwas anderes als
`127.0.0.1` bindet (auch `localhost`, `::1`, `0.0.0.0`, Unix-Socket, übergebener FD); die Prüfung
läuft als erster Schritt im FastAPI-Lifespan, bevor uvicorn den Port öffnet, und hat bewusst keinen
Override (`api/bind_guard.py`, Spec `docs/specs/modules/core_bind_guard.md`).

### Python-Core: Wetter-Pipeline und Rendering

Die folgenden Komponenten leben im Python-Core:

1. **Business-Logik**
   - **Provider-Adapter**: holen Rohdaten von Wetter-APIs — Standard Open-Meteo, Fallback-Kette siehe `docs/reference/decision_matrix.md`; endet das Erstmodell vor dem Abrufende, ergänzt `src/providers/modellende.py` die Stunden still aus dem nächsten Modell (ADR-0141, kein Ausfall); Ensemble-Abrufe laufen über einen Cache mit 429-Pause (`src/providers/ensemble_cache.py`, #3834)
   - **Normalizer**: wandelt Daten in ein gemeinsames DTO ([api_contract.md](../reference/api_contract.md))
   - **Risk Engine**: bewertet Forecasts anhand Schwellen (Regen, Gewitter, Wind, Hitze)
   - **Report Formatter**: erzeugt kurze Texte + Debug-Anhang
   - **DebugBuffer**: gemeinsame Quelle für Console + E-Mail-Debug

2. **Render-Pipeline**
   - **Channel Renderers** (`src/output/renderers/`) – β3: Pure-Function Renderer für E-Mail + SMS
   - `render_email()` – HTML + Plain-Text Körper (aus Token-Zeilen)
   - `render_sms()` – Kompaktes Format ≤160 Zeichen (v2.0 Wire-Format)
   - `render_telegram_bubbles()` – Telegram-Format (`src/output/renderers/narrow.py`,
     seit Issue #1001, ersetzt `render_narrow()` für `channel == "telegram"` vollständig):
     rendert eine Liste von `TelegramBubble`-Objekten statt eines Prosa-Textblocks —
     Trip: erste Nachricht (Kopf, Achtung-Block, „Auf einen Blick“, Datenhinweise, seit
     ADR-0136), je Segment-, Ziel-, optional Ausblick- und Aktionen-Bubble
     (mit Inline-Keyboard). Segment-/Ziel-/Ausblick-Bubbles enthalten echte
     spaltenausgerichtete Monospace-Tabellen (`_narrow_table()`, `<pre>` +
     `parse_mode="HTML"`) statt der früheren `_tg_segment_line()`-Prosa-Zeile. Versand
     erfolgt als mehrere einzelne `sendMessage`-Aufrufe (`trip_report_scheduler.py`).
     Siehe `docs/adr/0014-telegram-multi-bubble-format.md`.
   - **Day Comparison Renderers** (Issue #749) – neue Pure Functions für Vortag-Vergleich-Sektion:
     - `render_day_comparison_html(comparison)` – HTML mit farblicher Richtungscodierung (BETTER/WORSE/EQUAL)
     - `render_day_comparison_plain(comparison)` – Plain-Text Variante mit Pfeilen
   - Schnittstelle: TokenLine (aus Report Formatter) → Channel-spezifischer Output

3. **Channels**
   - **SMTP-Mailer** (`src/output/channels/email.py`) – E-Mail-Versand
   - **Telegram-Bot** (`src/output/channels/telegram.py`) – Telegram-Versand.
     Alle Schreibzugriffe laufen über einen einzigen privaten Transportweg (`_post`)
     mit **Drossel-Bremse** und **429-Behandlung** (Issue #1370): gleitendes Fenster
     von `telegram_rate_limit_window_seconds` (60) pro Chat mit Obergrenze
     `telegram_rate_limit_max_per_window` (18) — unterhalb der Grenze wird **nicht**
     gewartet, reale Briefings (5–13 Nachrichten) bleiben unverzögert. Bei HTTP 429
     wird `parameters.retry_after` aus dem JSON-Rumpf gelesen, auf
     `telegram_retry_after_cap_seconds` (45) gedeckelt und **genau einmal** erneut
     gesendet. Die Egress-Guards (#1288/#1363; Herkunft, Test-Bot-Token,
     Settings-Chat via `bound_chat`, Ziel-Chat) laufen seit #1412 S3b zentral in
     `_post` **vor** der Drossel-Reservierung — jede (auch künftige) Telegram-Methode
     ist damit geschützt, auch `answer_callback_query`/`get_my_commands`; `_post`
     wertet keine Statuscodes aus. SMS/Premium-SMS: `httpx.post` nur noch in
     `SevenIoChannelBase._post` (reiner Transport), Prüfungen bleiben in `send`.
     Specs: `docs/specs/modules/telegram_send_pacing.md`,
     `docs/specs/modules/fix_1412_s3b_telegram_sms_ausgang.md`.
   - **SMS** (`src/output/channels/sms.py`) – SMS-Versand via seven.io
   - **Premium-SMS** (`src/output/channels/premium_sms.py`, `PremiumSmsOutput`,
     `name == "premium_sms"`, seit Issue #1676 S2a) – als **Versandkanal** im
     **Trip-Briefing** (seit #1676 S2a) UND im **Ortsvergleich-Briefing** (Backend seit
     #2275, eigener Schalter im Versand-Abschnitt seit #2293 S2) verdrahtet — getrennte Felder,
     kein gemeinsamer Schalter. Als **Alarm-Kanal** seit #1701 (Backend) für Gewitter-,
     Änderungs- und amtliche Alarme verdrahtet, in Trip **und** Ortsvergleich;
     seit #1752 (Scheibe B) gilt das auch für **Regen-/Radar-Alarme** — sie lösen ihre Kanäle
     über denselben `_effective_alert_channels()` auf wie alle anderen Alarmtypen. Die frühere
     Sonderfassung `_radar_effective_channels()`, die ausschließlich die Briefing-Flags las, ist
     ersatzlos entfallen. Fester Absender `4916092172595` (unabhängig von `sms_from`), Empfänger
     ausschließlich die in S1 gelernte Rückadresse aus `user.json` (nie `sms_to`), Fail-Closed
     bei fehlender oder >30 Tage alter Rückadresse mit auswertbarem Grund in
     `NotificationResult.blocked_channels`, eigenes Tier-Gate (`premium_sms_allowed()`,
     ausschließlich Tier `premium`). Teilt sich mit `SMSOutput` die Basisklasse
     `SevenIoChannelBase` (Sicherheitssperren + HTTP-Transport genau einmal statt zweimal).
     Kein eigener Render-Pfad — Text kommt unverändert aus `report.sms_text`. Frontend-Schalter
     im Versand-Abschnitt unter Wetter-Metriken (seit #1743; vormals Reiter Versand; #1717 S3 Trip, #2293 S2 Ortsvergleich, eigener Schalter,
     löst #2448 ab), im Alarme-Reiter (Trip UND Ortsvergleich) seit #1745 Scheibe A. Details:
     ADR-0049, `docs/specs/modules/feat_1676_s2a_premium_sms_versand.md`,
     `docs/specs/modules/feat_2293_s2_compare_alarm_kanaele.md`.
   - **SMS-/Premium-SMS-Tageslimit** (`src/services/sms_daily_limit.py`, seit Issue #2412 S4a,
     2026-09-24) – kanal-eigener Kosten-Deckel, getrennt vom Alarm-Frequenz-Limit
     (`alert_daily_limit.py` für Free/Standard bzw. dem Premium-Mindestabstand): je Nutzer
     UTC-getaktete Tageszähler `sms`, `premium_sms` (Briefings/Alarme) und `sms_reply` (seit #3652,
     Befehlsantworten per normaler SMS) mit fester Alarm-Reserve, geprüft/
     reserviert an allen 12 Sendestellen in `notification_service.py`. Gesperrte Versuche
     landen mit `reason_code="sms_daily_limit_exceeded"` in `NotificationResult.blocked_channels`/
     `blocked_reason_codes`; E-Mail/Telegram bleiben unberührt. Sichtbarkeit im Konto (S4b, seit
     Issue #2412, 2026-09-25) zeigt den Zählerstand je Kanal auf `/account` ("3 von 10") über
     `GET /api/auth/sms-daily-usage` — reiner Lese-/Anzeige-Pfad, S4a bleibt alleinige
     Durchsetzungsinstanz. Details: `docs/specs/modules/sms_daily_limit.md`,
     `docs/specs/modules/sms_daily_usage_anzeige.md`.

### Datenfluss (Produktiv)

Der Produktivpfad wird vom Go-Cron ausgelöst (`internal/scheduler/scheduler.go`) und im
Python-Core ausgeführt (`POST /api/scheduler/*`, s. „Scheduler-Zuständigkeit“):

```
Scheduler / API-Trigger
  ↓
Trip + DisplayConfig (aus Go-Store)
  ↓
Provider-Adapter
  ↓
Normalisierung
  ↓
Risk Engine
  ↓
Formatter → TokenLine
  ↓
Channel Renderers
  ├─→ render_email() → (HTML, Plain)
  ├─→ render_telegram_bubbles() → TelegramBubble-Liste
  ├─→ render_sms() → Wire-Format ≤160 Zeichen
  └─→ DebugBuffer
  ↓
Channel (E-Mail / Telegram / SMS / Premium-SMS / Console)
```

**Report-Config-Resolver (Issue #1208, Scheibe A):** Für Trip-Briefings löst
`resolve_report_render_options()` (`src/services/report_config_resolver.py`)
vor dem `Formatter`-Schritt `TripReportConfig`/`UnifiedWeatherDisplayConfig`
eines Trips zentral und an EINER Stelle in ein frozen `ReportRenderOptions`-Objekt
(7 render-wirksame Felder, z. B. `email_format`) auf. `show_outlook` ist seit #3237 ohne Wirkung: der Ausblick folgt allein der Tabelle „Was steht wo“ (`placements`). Der
Scheduler-Versandpfad (`trip_report_scheduler.py` → `notification_service.py` →
`TripReportFormatter.format_email()`) reicht nur noch dieses Objekt durch statt
einzelner Config-Felder; `format_email()` hat bei `render_options=None` einen
internen Resolver-Fallback für Bestandsverhalten. Der Aufbau des Trip-Briefings
(Segmente, Wetterabruf, Anreicherung, Render-Aufruf) liegt seit #3128 in EINEM
Baustein `src/services/trip_briefing_aufbau.py`; Versand (`trip_report_scheduler.py`)
und Vorschau (`preview_service.py`, Fassade) rufen ihn auf, Details:
`docs/specs/modules/trip_briefing_aufbau.md`. Details:
`docs/specs/modules/report_config_resolver.md`. Scheibe B (Issue #1209) 
stellt zusätzlich Preview- und Compare-Pfad auf einen parallelen 
`CompareRenderOptions`-Resolver um und ergänzt ein src-weites Struktur-Gate gegen 
Direktzugriffe auf render-wirksame Felder.

**Slot-Regel (Issue #2422 S3, 2026-09-28):** Ob ein Trip-Briefing-Slot (Morgen/Abend)
ausgeliefert wird, entscheidet EINE Regel `slot_aktiv(rc, report_type)`
(`src/app/models.py`): ohne `report_config` aktiv; `enabled=false` = Master über
beide Slots; sonst der Einzel-Schalter `morning_enabled`/`evening_enabled`, fehlend =
aktiv. Sie wirkt im Scheduler (`_get_active_trips`), im Alarm-Vorlauf
(`trip_briefing_due_at`), in der abgeleiteten flachen Ableitung (Python-Loader,
Go `deriveFlatFields`) und im Frontend (`reportSlotAktiv`, Editor-Startzustand und
Trip-Übersicht). Die drei Fassungen prüft eine geteilte Fallzeilen-Tabelle
(`tests/fixtures/report_config_slot_faelle.json`). Spec:
`docs/specs/modules/fix_2422_s3_kanal_an_aus_kette.md`.

### Datenfluss (Legacy-CLI)

Für lokale Entwicklung und Debugging existiert weiterhin die CLI in `src/app/cli.py`
(`--report`, `--channel`, `--dry-run`, `--config`, `--debug`). Dieser Pfad ist nicht
mehr der Produktivpfad.

**Analyse-Werkzeuge (kein Produktivpfad):** `src/analysis/` enthält reine
Auswertungswerkzeuge für bereits vorhandene Wetter-Mitschnitte bzw. Archivdaten, aktuell
`thunder_replay.py` (Issue #2181 Scheibe S2a) und `thunder_ablation.py` (Issue #2181
Scheibe S2c). Kein anderer Code importiert das Paket und es hat keinen Netz-, Datei-,
DB- oder Umgebungszugriff — es läuft ausschließlich, wenn jemand es gezielt für eine
Auswertung aufruft. Specs:
`docs/specs/modules/feat_2181_s2a_gewitter_mitschnitt_auswertung.md`,
`docs/specs/modules/feat_2181_s2c_gewitter_archiv_ablation.md`.

## Debug-Prinzip
- Alle Schritte schreiben standardisierte Debug-Zeilen in den DebugBuffer
- Console = vollständige Ausgabe
- E-Mail = 1:1 identisches Subset
- Kern-Debug-Zeilen (immer enthalten): `cfg.path`, `report`, `channel`, `debug`, `dry_run`

## Inbound-Handler (Multi-User Routing)

**Komponenten:** `src/services/inbound_email_reader.py`, `src/services/inbound_telegram_reader.py`

**Zweck:** Eingehende Befehle (E-Mail-Replies, Telegram-Nachrichten) dem richtigen User zuordnen und verarbeiten.

**Workflow:**

1. **Email-Handler** (`InboundEmailReader.poll_and_process()`)
   - Liest IMAP-Inbox (shared mailbox)
   - Pro Nachricht: `lookup_user_by_email(from_addr)` → sucht User-Profil mit passender, **bestätigter
     wirksamer** Kontaktadresse (`mail_to`, ersatzweise `email`; Issue #2147 Scheibe B2)
   - Kein Treffer/mehrdeutig: `user_id = None` (bis Scheibe B2: Fallback `"default"`) — Gate
     `_process_single` verwirft ohne Antwort, kein Rückfall auf ein Sammelkonto
   - Ladet Trips des Nutzers via `load_all_trips(user_id)`
   - Verarbeitet Befehl (z. B. "status", "help")
   - Antwortet an die aufgelöste User-Adresse

2. **Telegram-Handler** (`InboundTelegramReader._process_update()`)
   - **Empfängt Telegram-Updates per Webhook** (Push-basiert seit Issue #637; Polling entfernt)
   - Go-Endpoint `/api/webhooks/telegram/inbound` mit Secret-Header-Validierung (einziger Auth-Träger) → Python-Weiterleitung; kein Secret im Pfad, frühere Pfad-Route entfernt (#1814)
   - Extrahiert Chat-ID
   - `lookup_user_by_telegram_chat_id(chat_id)` → findet User-Profil
   - Fallback: `user_id = "default"` wenn kein User gefunden
   - Ladet Trips des Nutzers und verarbeitet Befehl
   - Idempotenz via `update_id`-Watermark → keine Doppel-Zustellung
   - **Hybrid-Navigation via callback_query** (seit Issue #655):
     - Button-Klicks (Tier-1 Glance, Tier-2 Timeline, Tier-3 Drilldown, Zurück) kommen als `callback_query`
     - `_process_callback_query()` mappt `callback_data` → Processor-Body (z.B. `tl_today` → `### query: timeline_heute`)
     - `TelegramOutput.edit_message_text()` ersetzt Nachricht in-place (statt neue zu senden) → Zoom-Navigation
     - `TelegramOutput.answer_callback_query()` wird immer aufgerufen → Telegram-Lade-Spinner stoppt (auch bei unbekannten Buttons)

**Lookup-Funktionen** (`src/app/loader.py`):
- `list_all_user_ids(data_dir)` – alle User-IDs unter `data/users/` (ausschließt test_ / _ Präfixe)
- `lookup_user_by_email(email)` – sucht User mit passender, **bestätigter wirksamer** Kontaktadresse
  (`mail_to`, ersatzweise `email`; case-insensitive); mehrdeutig oder unbestätigt → `None` (Issue
  #2147 Scheibe B2)
- `lookup_user_by_telegram_chat_id(chat_id)` – sucht User mit `telegram_chat_id == chat_id`; tragen
  mehrere echte Nutzer dieselbe Chat-ID (Bestandsdaten von vor Issue #2141), liefert die Funktion
  `None` statt einer der beiden IDs und protokolliert die Kollision (`logger.error`) — ein echter
  Treffer hat weiterhin Vorrang vor Test-Nutzern (Issue #1013)

**Konfiguration:** Nutzer-Profile liegen in `data/users/<user_id>/user.json` mit Feldern `mail_to` und `telegram_chat_id`.

### Telegram-Empfängervertrag (Issue #1412, Scheibe S4a)

`TelegramOutput` (`src/output/channels/telegram.py`) sendet nur noch an einen **ausdrücklich
belegten Empfänger** (`TelegramRecipient`, `src/output/channels/recipient.py`) — es gibt keinen
Rückfall auf den globalen `.env`-Chat:
- `TelegramRecipient.for_user(user_id, settings)` liest den Chat frisch aus
  `data/users/<uid>/user.json`; im Testmodus (`is_test_mode`) gilt `telegram_test_chat_id`.
- `TelegramRecipient.inbound_reply(chat_id)` ist nur innerhalb eines eingehenden Updates und nur
  an den Absender zulässig (ContextVar-Herkunftsbeleg in `inbound_telegram_reader`).
- Die Chat-ID wird vor jedem HTTP-Call auf die Form `-?\d{1,20}` geprüft.
- Ohne Empfänger: Block mit Reason-Code `telegram_no_recipient` bzw. `telegram_no_chat_id`,
  0 HTTP-Calls.
- `set_my_commands` / `answer_callback_query` brauchen keinen Empfänger.
- Test-Knopf „Telegram testen“ (`channel_test_service`) geht an den **Profil-Chat** des Nutzers über
  den Produktions-Bot (vorher Betreiber-Test-Chat).
- Debug-CLI lehnt den Kanal `telegram` mit `OutputConfigError` ab.

Spec: `docs/specs/modules/fix_1412_s4a_empfaengervertrag_telegram.md`.

### SMS-/Premium-SMS-Empfängervertrag (Issue #1412, Scheibe S4b)

Analog zu Telegram gehen SMS und Premium-SMS nur noch an eine **belegte Nummer**
(`src/output/channels/recipient.py`); `settings.sms_to` / `GZ_SMS_TO` werden nie gelesen
(`Settings.with_user_profile` setzt `sms_to=None`):
- `SmsRecipient.for_user(user_id, settings)`: bestätigte Nummer frisch aus `user.json`
  (`sms_verified_number == sms_to`, #2406).
- `SmsRecipient.verification(...)`: Bestätigungscode nur an `pending_sms_to` bzw. `sms_to` (E.164).
- `PremiumSmsRecipient.for_user(...)`: gelernte Rückadresse `premium_sms_reply_to`.
- Prüfung vor jedem Draht in `SevenIoChannelBase.send` (`seven_io_base.py`), Reihenfolge:
  Empfänger → Code-Herkunft → Testmodus-Sandbox → `_post` mit Payload-Abgleich.
- Block-Codes: `sms_no_recipient`, `sms_verification_number_not_bound` sowie die bestehenden
  `premium_sms_*`-Codes; 0 HTTP-Calls.
- `get_channel('sms'|'premium_sms')` wirft `OutputConfigError` — Zugriff nur über die Nutzer-Fabrik.

Spec: `docs/specs/modules/fix_1412_s4b_empfaengervertrag_sms.md`.

### Premium-SMS-Rückkanal (Issue #1676, Scheibe S1 — Rückadresse lernen)

**Komponente:** `src/services/inbound_sms_reader.py` (`InboundSmsReader.poll_and_process()`),
getriggert vom Go-Cron-Job `premium_sms_poll` (`*/5 * * * *`) über
`POST /api/scheduler/inbound-sms`. Seit #2439 weckt zusätzlich ein Webhook
(`/api/webhooks/sms/{secret}`, E-Mail analog `/api/webhooks/mail/{secret}`) den Poll sofort
(`Scheduler.Kick`); der Poll bleibt Wahrheit, Cron Fallback (ADR-0088,
`docs/runbooks/inbound-webhooks.md`).

**Zweck:** Der Reader pollt das seven.io-Journal (`GET journal/inbound`) und
entscheidet seit #2323 anhand des strukturell immer vorhandenen `to`-Felds
(`to == SERVICE_NUMBER`), ob eine Nachricht überhaupt zur Auflösung vorgelegt
wird — nicht mehr am abschaltbaren Garmin-Kartenlink-Text `inreachlink.com`
im Nachrichteninhalt. Die Zuordnung zum Nutzer entscheidet unverändert der
Go-Lern-Endpunkt: Bis #2154: bei gespeicherter Rückadresse oder genau einem
Premium-Nutzer; seit #2154: bei gespeicherter, frischer Adresse (TTL-Abgleich)
oder validem Verknüpfungs-Code im Format `XX`+3 Buchstaben+3 Ziffern (s.
`docs/specs/modules/fix_2154_premium_sms_verknuepfungscode.md`,
Format-Änderung durch `docs/specs/modules/fix_2323_premium_sms_gate_generisch.md`);
seit #2328: die frische Adresse zieht nur bei **genau einem** Treffer — bei zwei
oder mehr frischen Treffern auf dieselbe Nummer (Garmin vergibt Rückadressen aus
einem rotierenden Pool erneut) lehnt der Endpunkt mit 409/`stored_reply_to_ambiguous`
ab, auflösbar allein per Verknüpfungs-Code (s.
`docs/specs/modules/fix_2328_premium_sms_rueckkanal_kollision.md`).
Die aktuelle, gültige Rückadresse wird per Read-Modify-Write in `user.PremiumSmsReplyTo`/
`PremiumSmsReplyAt` gespeichert — ausschließlich über den localhost-only Go-Endpoint
`POST /api/internal/premium-sms-learn` (`internal/handler/premium_sms_connect.go`). Außerhalb Produktion pollt der
Reader nicht (Sandbox-Key liefert auf dem Lesepfad dasselbe Produktiv-Journal
wie der Prod-Key — siehe `docs/specs/modules/egress_guard_sms.md` → Known
Limitations), außer der Trockenlauf-Schalter `GZ_PREMIUM_SMS_POLL_DRYRUN=1`
ist gesetzt. Details: `docs/specs/modules/feat_1676_s1_premium_sms_rueckkanal.md`.
Der Versand über diese gelernte Rückadresse ist seit Scheibe S2a live (s. u.) —
zunächst **nur fürs Trip-Briefing**; seit #2275 auch im Ortsvergleich-Briefing, als Alarm-Kanal
seit #1701/#1745/#1752 in beiden Flächen (s. „Channels" oben).

🔴 **Nachtrag (#2184, S4 Epic #2133, 2026-09-08):** „Kein Frontend, keine
Befehlsausführung" galt nur bis hierhin. Seit #2184 wird der vor dem Kennzeichen
stehende Nachrichtentext im selben Poll-Durchlauf — **nach** dem unveränderten
Lernaufruf, in einem eigenen, nachgelagerten `try/except` — als Befehl an
`TripCommandProcessor` gegeben; die Antwort geht per neuer
`NotificationService.send_command_reply_premium_sms` an die soeben gelernte
Rückadresse zurück. Premium-SMS ist damit der dritte Erzeuger von
`InboundMessage` (neben E-Mail, Telegram) und schließt den letzten der vier
Eingangswege aus Epic #2133 (`channel="premium_sms"`, kanalneutral bereits seit
S3/#2126). Kein Frontend weiterhin, aber Befehlsausführung ja. Details:
`docs/specs/modules/feat_2184_s4_premium_sms_kommandoverarbeiter.md`,
`docs/specs/modules/inbound_command_channels.md`.

### Premium-SMS als Versandkanal (Issue #1676 Scheibe S2a; Ortsvergleich seit #2275/#2293 S2)

Aufbauend auf der gelernten Rückadresse aus S1 ist Premium-SMS seit S2a ein
vierter, eigenständiger Versandkanal `premium_sms` (s. „Channels" oben und
ADR-0049). S2a selbst verdrahtete bewusst **nicht**: Alarmpfad und Ortsvergleich
(folgten mit #1701), Oberfläche (folgte mit #1717 S3 für den Versand-Reiter).
`send_premium_sms` war bis dahin nur über den freien `report_config`-Schlüssel
setzbar, noch kein Go-Flach-Feld analog `send_sms`/`send_telegram`.

🔴 **Nachtrag (der Absatz oben beschreibt den Stand von S2a, 2026-08-10 — inzwischen
überholt):** Der Alarmpfad ist seit #1701 (Backend) verdrahtet — für Gewitter-,
Änderungs- und amtliche Alarme, in **beiden** Flächen (Trip UND Ortsvergleich), nicht
nur Trip. Die zugehörige Oberfläche (Alarme-Reiter, vierte Kanalzeile + eigene
Dringlichkeits-Schwelle) ist seit #1745 Scheibe A live, ebenfalls in beiden Flächen.
Mit **#1752 (Scheibe B)** folgen auch **Regen-/Radar-Alarme** dem Alarm-Kanal-Satz: Die
Sonderfassung `_radar_effective_channels()`, die ausschließlich die Briefing-Flags las, ist
ersatzlos entfallen; das Kanal-Set wird einmal über `_effective_alert_channels()` aufgelöst
und im ganzen Radar-Pfad geteilt (Unterdrückungs-Protokoll, Leer-Check, Versand). Damit gibt
es **einen** Auflösungsweg für alle Alarmtypen — die zwei konkurrierenden Wege waren die
Ursache von #1745. Der Versand-Pfad selbst (dieser Abschnitt) blieb bis #2275 unverändert
Trip-Briefing-only. Details:
`docs/specs/modules/feat_1701_alarm_premium_sms.md`,
`docs/specs/modules/fix_1745_a_alarm_kanal_premium_sms_ui.md`,
`docs/specs/modules/fix_1752_radar_folgt_alarm_kanaelen.md`.

🔴 **Nachtrag 2 (2026-09-28, Issue #2293 Scheibe S2 — aktueller Stand; der Versand-Satz im
Nachtrag oben ist damit überholt):** Der
Versand-Pfad ist seit **#2275** (Backend) und **#2293 S2** (eigener Schalter im
Versand-Abschnitt des Ortsvergleichs unter Wetter-Metriken, löst #2448 ab) **kein** Trip-Briefing-only mehr —
Premium-SMS ist jetzt Versandkanal in **beiden** Flächen, über getrennte, nicht mehr
gekoppelte Felder: `ComparePreset.SendPremiumSms` (Briefing) und
`ComparePreset.AlertChannels.PremiumSms` (Alarm, identischer Typ wie beim Trip). Vor
#2293 S2 gab es am Ortsvergleich nur den Alarme-Reiter-Schalter, der still auch
`send_premium_sms` (Briefing) mitsetzte; das ist mit dieser Scheibe aufgehoben.
Alt-Bestand ohne `alert_channels` wird beim Laden deterministisch materialisiert
(reine In-Memory-Auflösung, kein Write-Back durch ein GET) — ein Legacy
`send_premium_sms=true` ohne vorhandenes `alert_channels` wird dabei als Alarm-Absicht
gedeutet: `alert_channels.premium_sms` wird `true`, `send_premium_sms` wird beim ersten
Go-Schreibzugriff auf `false` zurückgesetzt (Python-seitig deckt derselbe Zeitraum ein
Guard in `effective_compare_briefing_channels`, `src/services/compare_alert_channels.py`,
ab). Details: `docs/specs/modules/fix_2275_compare_premium_sms_versand.md`,
`docs/specs/modules/feat_2293_s2_compare_alarm_kanaele.md`.

### Telegram Bot-Menü (Automatisches Setup)

**Neu seit Issue #671 (2026-06-09):** Das Telegram-Bot-Menü wird **automatisch beim FastAPI-Service-Start**
aus `BOT_COMMANDS` gesetzt und verifiziert:

- **Startup-Hook** (`api/main.py`, Lifespan): ruft `TelegramOutput.set_my_commands()` auf
- **Quelle:** `BOT_COMMANDS` in `src/output/channels/telegram.py` (29 Befehle: glance, heute, morgen, now, heute_gewitter, timeline_heute, timeline_morgen, hilfe, jetzt, gewitter, strecke, ruhetag, status, pause, skip, stop, weiter, kuerzel, today, tomorrow, storms, route, restday, resume, help, codes, startdatum, startdate, report) — seit #2417 AC-21 (deutsche Vereinigung) bzw. AC-20 (englische Slash-Befehle + `kuerzel`/`codes`) mit allen `_COMMAND_SPECS`-Wörtern
- **Idempotent:** jeder Deploy/Restart stellt das Menü sicher
- **Fail-soft:** fehlender Bot-Token blockt den Service-Start nicht
- **Live-Verifikation (Post-Deploy):** Der Selftest prüft via `getMyCommands` gegen den Prod-Bot,
  ob das Live-Menü dem erwarteten Stand entspricht (Issue #671, AC-4)

Manuelle Verwaltung ist nur noch im Notfall nötig — siehe `docs/runbooks/telegram-webhook.md` → „Bot-Menü".

### Alert-System (Deviation-Kern, Issue #816)

**Komponenten:** `src/services/alert_state.py`, `src/services/trip_alert.py`, `src/services/deviation_alert_engine.py`, `src/services/point_weather.py`, `src/services/weather_change_detection.py`, `src/output/renderers/alert/` (kanonischer Renderer seit #917); zweiter Consumer seit #1169: `src/services/compare_alert.py`, `src/services/compare_location_weather_source.py`, `src/services/compare_weather_snapshot.py`

**Zweck:** Meldet **Abweichungen gegenüber dem letzten Briefing-Snapshot** statt absoluter Schwellwerte.

**Location-generischer Auswertungskern (Issue #1168, Epic #1095 Scheibe 1):** Die eigentliche
Auswertungslogik (Change-Detection-Aufruf, Filter significant, Filter gegen Melde-Gedächtnis,
Severity-Bestimmung, Quiet-Hours, Cooldown, Kanalwahl, Detektor-Wahl) lebt seit Issue #1168 in
`DeviationAlertEngine.evaluate()` (`src/services/deviation_alert_engine.py`) und operiert auf
generischen DTOs (`PointWeatherData`, `AlertEvaluationConfig`, `src/services/point_weather.py`)
statt auf `Trip`-Strukturen. `TripAlertService` ist nur noch ein dünner Adapter (baut
`AlertEvaluationConfig` aus Trip-Feldern via `TripSegmentWeatherAdapter`, ruft die Engine auf,
delegiert Rendering/Versand unverändert weiter). Trip ist der erste Consumer. Details/Alternativen:
`docs/adr/0021-shared-deviation-alert-engine.md`.

**Zweiter Consumer — Orts-Vergleich (Issue #1169, Epic #1095 Scheibe 2, live seit 2026-07-09):**
`CompareAlertService` (`src/services/compare_alert.py`) ruft dieselbe `DeviationAlertEngine`
für `ComparePreset`-Orte auf, ohne die Auswertungslogik zu duplizieren. Wetter-Beschaffung
über `compare_location_weather_source.py` (synthetisches Ein-Punkt-`TripSegment` +
`SegmentWeatherService`, damit Anker-Snapshot und Fresh-Wetter formidentisch sind). Der
Δ-Anker (ADR-0009: Abweichung vom zuletzt **gemeldeten** Stand) wird pro Ort in
`compare_weather_snapshot.py` persistiert (`data/users/<user_id>/compare_weather_snapshots/`)
und beim Report-Versand (`send_one_compare_preset()`) aktualisiert; der 15-Minuten-Check liest
nur. Seit #1987 S2 (2026-11-27, ADR-0056 Amendment) führt der Ortsvergleich zusätzlich je Ort und
Kanal einen Alarm-Merker (`{preset}__{ort}__alarm_{kanal}.json`), der nach zugestelltem Alarm
geschrieben wird; die Vergleichsbasis je Kanal wählt `resolve_compare_anchor()` (`compare_alert.py`,
reine Regel in `src/services/alarm_anchor_basis.py`). Versand ohne Trip-Bindung über `NotificationService.send_location_deviation_alert()`; der
geteilte Alert-Renderer löst den Ortsbezug seit #1744 A1 in **einer** Funktion
(`renderers/alert/segments.py::format_alert_location`) auf, seit **#2036** (2026-08-21) vier
Stufen statt drei: gesetztes `location_label` → Ortsname (Ortsvergleich), sonst **gemessene**
km-Spanne (`km A-B`, nur wenn `km_measured=True` — die Distanz stammt aus echter GPX-Wegstrecke,
nie aus Luftlinie), sonst Segment-Kennung über `format_segment_reference` (`Segment 3–5`,
`🏁 Ziel` — dieselbe Sprache wie die amtliche Warnung), sonst km-Spanne (ungemessen) als
letzter Rückfall für Altdaten ohne Segment-Kennung. Die Kurznachricht (SMS/Premium-SMS) nennt bewusst
weiterhin keinen Ortsbezug. Alarmkonfiguration ist in Scheibe 2 hartkodiert
(Default-Sensitivität „standard", 120 Min Cooldown, nur E-Mail) — editierbare UI folgt in
Scheibe 3 (#1170). Scheduler: `POST /api/scheduler/compare-alert-checks`, Go-Cron-Job
`compare_alert_checks` (`*/15 * * * *`, 7. registrierter Job). Details:
`docs/specs/_archive/modules/issue_1169_compare_alert_consumer.md`.

**Radar-Alarm-Takt (Epic #2261 A-2 S2, ADR-0082):** die Jobs `radar_alert_checks` und `compare_radar_alert_checks` laufen im 5-Minuten-Takt (`3-58/5 * * * *`) mit eigenem Budget (Wartebudget 240 s, Laufbudget 270 s, Deckel 600 s); die übrigen Alarm-Jobs behalten 300/720/1800 s. Die Radar-Zeitgrenze `RADAR_RUN_DEADLINE_SECONDS = 45` reicht per `deadline_at` in die Quellenkette; Reihenfolge je Lauf über `alert_last_checked_radar.json` bzw. `alert_last_checked_compare_radar.json`; Radar-Cache-TTL 240 s.

**Architektur:**

0. **Faire Reihenfolge im Alarmlauf (#2261 A-2 S1, 2026-10-05)**
   - `check_all_trips` sortiert die Trips nach dem Zeitpunkt der letzten Prüfung (am längsten ungeprüft zuerst, Trip-ID als Tie-Break). Persistenz: `data/users/<user_id>/alert_last_checked.json` (`src/services/alert_check_state.py`; Max-Merge, Prune gelöschter Trips, fail-open).
   - Zeitgrenze des Laufs 180 s; nicht erreichte Trips erscheinen als `skipped_ids` (Ergebnis, WARNING-Log, Scheduler-Endpoint → `docs/reference/api_contract.md` §14.6). Status `partial` nur bei erreichter Zeitgrenze.
   - Abgeschottet (#2217, 2026-10-07): Eine Ausnahme bei einem Trip/Preset reißt die Folgenden nicht mehr mit — in allen Alarmläufen und im Briefing-Sammellauf wird sie als `failed` gezählt und mit ID + Stacktrace geloggt (`report_unit_failure`). Go-Scheduler: Panic in `recordRun`/`callUserWithBudget` → Fehler `panic in <jobID>`, Lock freigegeben.

1. **Read-Only Briefing-Snapshot**
   - `WeatherSnapshotService.save()` wird NUR vom Briefing-Scheduler aufgerufen (nicht vom Alert-Pfad)
   - Snapshot bleibt stabil zwischen Briefings → erlaubt konsistente Δ-Vergleiche über mehrere Alert-Läufe

2. **Melde-Gedächtnis (`alert_state`)**
   - Persistenz: `data/users/<user_id>/alert_state/<trip_id>.json`
   - Eine Datei, **drei Schlüsselräume** (der Ereignis-Raum kam mit #1467 S4b, der Anker `last_seen_at` mit #2851, 2026-11-30):
     - Änderungs-Raum: `{ "<metric>:<segment_id>": { "last_reported_value": float, "reported_at": ISO-8601 } }`
     - Amtlicher Raum: `{ "official_alert:<ident>:<hazard>:<valid_from>:<valid_to>": { "last_reported_value": float, "reported_at": ISO-8601, "valid_from": ISO-8601|null, "valid_to": ISO-8601|null } }`
       — Schlüsselbildung `official_alert_state_key()`, `ident` nach Präzedenz `dedup_id` >
       `region_label` > `label`; Präfix-Konstante `OFFICIAL_ALERT_KEY_PREFIX` in
       `services/alert_state.py`. Die Felder `valid_from`/`valid_to` kamen mit **#1685**;
       Bestandseinträge ohne sie bleiben gültig (Read-Modify-Write mit Merge).
       Mit **#1441 S2** (ADR-0090) kommen additiv `source`, `scope`, `level`, `absent_since` und
       `ended_at` (Tombstone) hinzu; Bestandseinträge ohne `source`
       erzeugen bewusst keine Entwarnung (einmalige Lücke).
     - Ereignis-Raum (Radar-Nowcast, `event_identity:<hazard_class>:<segmente>:<zeit>`, Präfix `EVENT_IDENTITY_KEY_PREFIX`): Registereintrag eines zugestellten Radar-Alarms mit `source == "nowcast"`, Felder `point_at` (Anker des Ereignisses beim Erstalarm), `reported_at`, `severity` und ab #2851 optional `last_seen_at`. Die Entdopplung (`alert_gate.check_event_identity_gate`) ist ein reiner Lesevorgang und liefert nur den Schlüssel (`GateResult.match_key`). Unterdrückte Duplikat-Läufe schreiben `last_seen_at` über `alert_gate.touch_event_identity` fort (Read-Modify-Write, nur vorwärts, fail-soft; nur Radar-Einträge, amtliche und Abweichungs-Einträge bleiben unberührt). Ein neuer Radar-Lauf gilt als dasselbe Ereignis, wenn er höchstens 180 Min (`NOWCAST_HORIZON_MIN`) vom späteren der beiden Zeitpunkte `point_at` und `last_seen_at` entfernt liegt; fehlt `last_seen_at` (Bestandsdaten), gilt `point_at`. Dadurch meldet ein durchgehender Regen von mehr als 3 h genau einmal; Neubeginn nach mehr als 180 Min Pause und Verschärfung (#2065/#2848) alarmieren weiter. Trip (`trip_alert.check_radar_alerts`) und Ortsvergleich (`compare_radar_alert.py`) nutzen denselben Baustein. Spec: `docs/specs/modules/fix_2851_dauerregen_ein_alarm.md`.
   - **Entwarnung amtlicher Warnungen seit #1441 S2 (ADR-0090):** Wird eine gemeldete Warnung
     gesenkt (z. B. 4 → 2) oder ist sie bei gesunder Quelle in zwei aufeinanderfolgenden
     Alarm-Läufen verschwunden („vorzeitig beendet"), geht eine Entwarnung über alle vier Kanäle
     (Trip und Ortsvergleich, geteilter Pfad in `services/official_alert_allclear.py` und
     `output/renderers/alert/official_alerts.py`); Dringlichkeit = alte Stufe, SMS-Block `+`
     (`+TS:H>L`, `+AV4>2`, `+TS:H>0`). Planmäßiger Ablauf und Quellenausfall sind keine
     Entwarnung; ein zugestelltes Briefing, das die Senkung schon zeigte, senkt das Gedächtnis
     ⇒ kein Entwarnungs-Alarm. Spec: `docs/specs/modules/feat_1441_s2_entwarnung.md`.
     **Entdopplung seit #3470 (2026-11-27):** Entwarnungen derselben Warnung (Identität,
     Gefahr, plus Ort/Quelle) werden im Notice-Builder (`build_official_allclear_notices`)
     zu einer zusammengefasst: alte Stufe = Maximum, neue Stufe = Minimum. Trip vereinigt
     die betroffenen Segmente, der Ortsvergleich je Ort. Das Gedächtnis senkt sich weiterhin
     je Periode.
   - **Re-Alert-Logik (Änderungs-Raum):**
     - Neu (kein Eintrag): Alert sent, Eintrag angelegt
     - Stagnation (`|current - last| < threshold`): unterdrückt
     - Eskalation (`|current - last| >= threshold`): erneut Alert, Wert aktualisiert
   - **Re-Alert-Logik (amtlicher Raum) seit #1685 (2026-08-11), präzisiert durch #1657
     (2026-08-17):** entscheidet `official_alert_revision_verdict()` in
     `output/renderers/alert/official_alerts.py` — **geteilt** von Trip
     (`trip_alert.check_official_alert_triggers`) und Ortsvergleich
     (`compare_official_alert._detect`). Überlappt das Gültigkeitsfenster einer Warnung mit
     dem eines gemeldeten Eintrags gleicher Identität + Gefahr, bleibt sie **still**;
     Ausnahmen: Stufe gestiegen ODER Beginn **≥ 2 h früher** (PO-Entscheidung: ein früher
     eintretendes Ereignis zwingt zum Umplanen). **Seit #1657 zählt Berührung als
     Überlappung** (`<=` statt `<`): aneinandergrenzende Fenster (A endet 14:00, B beginnt
     14:00) gelten als dieselbe Warnung und bleiben still — das revidiert die vormalige
     #1245-AC-4-Präzisierung „T2 überlappt T1 nicht". Nur eine echte Lücke, und sei sie nur
     eine Sekunde, bleibt eigenständig und meldet weiterhin. Zusätzlich erkennt #1657
     **Containment**: umschließt das neue Fenster einen Bestandskandidaten vollständig UND
     ist dessen `reported_at` höchstens 6 h alt, entfällt die ≥2h-Vorverlegungs-Ausnahme —
     der Fall gilt als reiner Granularitätswechsel und bleibt still (die
     Eskalations-Ausnahme bei Stufenanstieg bleibt davon unberührt wirksam). Ist der
     Kandidat älter als 6 h, greift Containment nicht — Schutz gegen einen nie bereinigten
     Alt-Eintrag (#1614), der sonst eine echte neue Warnung verschlucken würde. Bei stiller
     Revision wird fortgeschrieben (alter Schlüssel entfällt, `reported_at` bleibt das Datum
     der tatsächlichen Meldung); ohne diese Fortschreibung meldete das dritte Glied einer
     Revisionskette fälschlich erneut. Die **Anzeige** (`dedupe_official_alerts`) ist davon
     unberührt — beide Perioden bleiben in der Mail sichtbar.
     **Seit #3470 (2026-11-27):** Liefert der Feed dieselbe Warnung als zwei gleichzeitig
     gültige, aneinandergrenzende Perioden (A 12–16 Uhr, B 16–12 Uhr Folgetag), wurde sie im
     Wechsel der Läufe immer wieder neu gemeldet (Ping-Pong). Jetzt gilt in
     `official_alert_revision_verdict()`: (1) Steht der eigene Schlüssel exakt im Gedächtnis,
     meldet nur eine Eskalation (höhere Stufe); der Eintrag bleibt unverändert. (2) Der
     optionale Parameter `feed_keys` (Schlüssel der aktuellen Feed-Warnungen, je Ort im
     Ortsvergleich) verhindert, dass ein Kandidat, der noch im Feed steht, verbraucht wird:
     Rückgabe `stale_key=None`; der Aufrufer legt den neuen Eintrag nur daneben ab und löscht
     nur bei gesetztem `stale_key`. (3) Reine Randberührung (Ende = Beginn) unterdrückt die
     Vorverlegungs-Meldung, wenn der Kandidat im Feed steht; echte Innenüberlappung und
     Kandidaten außerhalb des Feeds laufen wie bisher. Das schützt auch Bestandsgedächtnis
     nach dem Deploy vor einem letzten Doppel-Alarm. Die Entscheidungen #1657 und #1685 bleiben
     unverändert. Spec: `docs/specs/modules/fix_3470_amtlich_nachbarperioden.md`.
   - **Reset seit #1460 T1 (2026-08-03, ADR-0043):** beim Briefing-Versand wird nur noch der
     Änderungs-Raum (`<feld>:<segment>`) gelöscht — der amtliche Raum überlebt den Reset, damit
     dessen Entprellung nicht bei jedem Briefing verlorengeht.
     Vorher löschte `AlertStateService.reset()` die komplette Datei.

3. **Symmetrische Δ-Erkennung**
   - `WeatherChangeDetectionService.detect_changes(cached, fresh, include_absolute=False)` — nur Δ, keine absoluten Regeln im Alert-Pfad
   - Schwellen Slice 1 (MetricCatalog-Defaults): Temp ±5°C, Wind/Böen ±20 km/h, Regen ±10 mm, Nullgradgrenze ±200 m (Issue #959/ADR-0019: einzige Winter-Alert-Metrik war `freezing_level`; seit #3944 alarmieren Nullgrad- und Schneefallgrenze nach Farbwechsel, siehe ADR-0019 Nachtrag)
   - **Gewitter (`thunder_level_max`) ist seit #1460 T1 (ADR-0043) kein Δ-Schwellenwert mehr,
     sondern eine Niveau-Prüfung:** einzige Gefahrenstufen-Größe (`ThunderLevel` NONE/MED/HIGH),
     die Empfindlichkeitsstufe (`entspannt`/`standard`/`sensibel`) entscheidet, welches Niveau
     erreicht bzw. verlassen werden muss — symmetrisch für Verschärfung UND Entwarnung. Vorher
     trug die Stufen-Tabelle für alle drei Stufen denselben Delta-Wert `1`, wodurch kein
     Stufensprung um genau eine Stufe meldete (löst ADR-0040 ab). **Überholt:** seit #2793 S2b
     folgt der Gewitter-Alarm der Ampel „Alarm ab“ (ADR-0106), seit #3960 auch der Alarm
     „Beginn früher/später“; die Empfindlichkeitsstufen wirken auf keinen Alarm mehr.
   - `AlertEvent.threshold` ist immer die Δ-Auslöseschwelle, nie ein Absolut-Referenzwert — „über/unter Schwelle" heißt `abs(value_to − value_from) ≥ threshold` (ADR-0013)

4. **Kanonischer Alert-Render-Pfad (Issue #917)**
   - Renderer: `src/output/renderers/alert/` (model.py, project.py, render.py) — ersetzt das gelöschte `alert_compact.py`
   - 4 Render-Pfade: `render_subject()`, `render_email()`, `render_telegram()`, `render_sms()`
   - Projektion: `to_alert_message()` erzeugt `AlertMessage` aus `WeatherChange`-Events
   - Dynamischer Betreff: `Trip · Ortsangabe · Richtung · Metrik`; faktisch-generische H1.
     Die Ortsangabe kommt aus der **einen** Auflösung `_location_of` (`render.py:101`, seit #1744 A1,
     erweitert um die gemessene km-Stufe in **#2036**):
     `location_label` (Ortsvergleich) → gemessene km-Spanne (`km_measured=True`) → Segment-Kennung
     → km-Spanne (ungemessen) als Rückfall. Der Funktionsname
     `_km_str` ist ein Relikt — hier stand bis 2026-08-13 noch `km`, das war seit A1 überholt
   - Severity-Sortierung pro Metrik; ASCII-SMS ≤140 Zeichen mit Überlauf-Marker
   - Enthält NICHT: Stundentabellen, Ausblick, Gewitter-Vorschau, Pills, Vortag-Vergleich, Statistik
   - km-Erweiterung: `build_segment_label()` zeigt `"Etappe N, km X–Y, HH–HH"` wenn km vorhanden (Issue #801)
   - Mail-Header: `X-GZ-Mail-Type: deviation-alert` (unterscheidet von `trip-briefing` und `compare`)
   - **Nicht zu verwechseln mit** `src/output/renderers/alert/official_alerts.py` (Issue #1087) —
     eigenständiges Modul im selben Verzeichnis für **amtliche** Behörden-Warnungen (Epic #1033/#1073,
     Compare UND Trip-Briefing), keine Δ-Abweichungslogik

5. **Radar-/Regen-Nowcast-Alert segmentbewusst (Issue #822) — kanonischer Renderer seit Issue #919**
   - **Verfeinerungskette des Abfrage-Messpunkts:** `waypoints[0]` (#656) → `active.start_point`
     (#822, dieser Punkt) → seit **#2017** die zur Mitte des jeweiligen Vorwarnfensters
     interpolierte Position (`services.trip_segments.position_at_time()`, inkl. Höhe) —
     s. Punkt „Nowcast + Ort-Label" unten und `docs/specs/modules/fix_2017_nowcast_messpunkt.md`.
   - Gemeinsamer Segment-Helfer: `src/services/trip_segments.py:convert_trip_to_segments(trip, target_date) -> List[TripSegment]`
     - Extrahiert SSoT-Segmentlogik aus dem Briefing-Scheduler
     - Erzeugt konsistente Segmente mit `segment_id`, `start_point`/`end_point`, `start_time`/`end_time`
   - **Segment-Auswahl in `check_radar_alerts` (tagesübergreifend seit Issue #1667 S3):**
     - Basisregel unverändert (`trip_segments.py::select_active_segment`, 1:1 extrahiert
       aus der ursprünglichen Inline-Logik): aktives Segment = `seg.start_time <= now_utc
       <= seg.end_time`; sonst Vorschau auf `segments[0]`, wenn `now_utc` noch davor liegt;
       sonst kein Alert
     - Seit #1667 S3 wählt `trip_segments.py::resolve_current_segment(trip, now_utc, today)`
       zusätzlich vorrangig: (1) aktives Segment von `today` → (2) aktives Segment von
       `today - 1 Tag` → (3) Vorschau `today[0]` → (4) nichts. Deckt eine Etappe mit
       Ankunft nach Mitternacht ab, deren Ziel-Segment am heutigen Kalendertag sonst nicht
       gefunden würde (`Trip.get_stage_for_date` löst strikt per `==` auf)
     - Rückgabe ist `(Segment, Datum)` — der Briefing-Schnappschuss-Vergleich
       (`WeatherSnapshotService.load_dated`, Punkt „Konvektiver Sicherheits-Override" unten)
       liest unter diesem Segment-Datum, nicht mehr zwingend unter `today`
   - **Nowcast + Ort-Label:**
     - Ein `get_nowcast()`-Call — seit **#2017** an der Position, die `position_at_time(trip,
       active, segment_date, at=now + RADAR_MEASURE_OFFSET_MIN)` (27 Min) auf dem aktiven
       Segment interpoliert (inkl. Höhe), statt wie zuvor (#822) fest am `segment.start_point`.
       Seit **#2261 A-1** ist der Messpunkt-Versatz (`RADAR_MEASURE_OFFSET_MIN = 27`) von der
       Auslöseschwelle entkoppelt: `RADAR_ONSET_THRESHOLD_MIN` (vorher 55) = `NOWCAST_HORIZON_MIN`
       = 180 Min, der Alarm meldet so früh, wie die Quelle sieht. Der Messort liegt zur
       Ereigniszeit (Passierzeit-Fenster); ein Ereignis = ein Alarm über Segmentwechsel;
       Cooldown-Überholung nur bei vergleichbarer Menge (Onset < 60 Min); die Menge entfällt bei
       am Horizont abgeschnittenem Fenster; der Alarmkopf nennt bei Beginn > 60 Min die Uhrzeit
       statt „in N Min" (alle vier Kanäle + Ortsvergleich). Spec:
       `docs/specs/modules/feat_2261_a1_radar_vorlauf.md`
     - **Positionsquelle mit GPS-Fix (Issue #2327, ADR-0102, 2026-10-26):** `position_at_time` und
       `points_with_passage_times` starten bei einem plausiblen Positions-Fix (höchstens 100 m neben
       der Heute-Etappe, aus einer Premium-SMS mit Koordinaten) und schreiben ihn nach Plan-Tempo bis
       Etappenende fort; danach bzw. am Folgetag gilt wieder die Planposition. Gespeichert je Nutzer in
       `data/users/<user_id>/position_fix.json`. Ohne `user_id` unverändert.
     - `tz_for_coords(lat, lon)` bestimmt Tour-Zeitzone; `format_now_text(result, tz=tz)` gibt Onset-Zeit in Tour-TZ aus
     - **Exakte Radar-Uhrzeiten (Issue #2063, 2026-11-27):** `NowcastResult` trägt additiv die UTC-Zeitpunkte `onset_at`, `event_end_at` und `source_reach_at` (aus den Frame-Zeitpunkten in `_derive_result`). Alle Kanäle, `format_now_text` (DE/EN) und der Briefing-Starkregenhinweis zeigen Beginn, Ende und Reichweite exakt am Frame-Zeitpunkt, unabhängig von der Sekunde des Laufs. Ist das Feld `None` (Replay, Vorschau, alte Daten), gilt weiter `jetzt + Minuten` (Fallback in `alert_log.nowcast_onset_at` / `nowcast_event_end_at`). `onset_minutes` und die Fälligkeit bleiben unverändert. Spec: `docs/specs/modules/fix_2063_onset_minute_exakt.md`
     - `build_segment_label()` erzeugt „Etappe N, km X–Y" mit echten Strecken-Kilometern
   - **Kanonischer Render-Pfad (Issue #919, Baustein seit #2982):** `check_radar_alerts` baut den Alarm-Beginn über den Baustein `onset_event_from_nowcast` (`src/output/renderers/alert/project.py`) zu `AlertMessage(OnsetEvent)` und leitet durch dieselben vier Renderer wie der Abweichungs-Alert. `OnsetEvent(` wird im Produktivcode nur in `project.py` gebaut:
     - `render_subject(msg)` — Betreff: `[<trip>] <Ortsangabe> · Regen/Gewitter in <m> Min` (bei Beginn > 60 Min seit #2261 A-1 mit Uhrzeit statt Minuten),
       an einer echt zugestellten Mail gemessen z.B. `[KHW 403] 🏁 Ziel · Regen in 25 Min`.
       Ortsangabe nach derselben (seit #2036 vierstufigen) Auflösung wie oben (seit #1744 A1;
       hier stand bis 2026-08-13 noch die km-Spanne)
     - `render_email(msg)` — HTML + Plain mit Onset-Uhrzeit, Intensity-Label, Quellenangabe, Cooldown-Block
     - `render_telegram(msg)` — Fettzeile + Detail mit Onset-Uhrzeit und Quelle
     - `render_sms(msg)` — Token `R@<hh:mm>` (Regen) oder `TH@<hh:mm>` (Gewitter), Zeitpunkt statt
       Countdown (seit #1948 S4; Kurznachricht kürzt bei der Stunde die führende Null,
       `TH@9:05` statt `TH@09:05`), ≤140 Zeichen GSM-7. **Seit #2046** trägt der Token bei
       belastbarer Menge (≥ 0,1 mm, akkumuliert über 60 Min **ab dem Beginn**, nicht ab
       Versandzeitpunkt) zusätzlich die erwartete Regenmenge: `R2.5@18:00` (Regen, Zahl
       direkt hinter dem Kürzel) bzw. `TH@18:00 R2.5` (Gewitter, Zahl als eigenes Token
       nach der Zeit — hinter `TH` bleibt die Stufen-Position frei). Ohne belastbare Zahl
       (`None`, unter 0,1 mm, Daten nicht verfügbar) bleibt die zahlenlose Form
       (`R@18:00`/`TH@18:00`) erhalten; E-Mail- und Telegram-Langform sind unverändert und
       zeigen weiterhin `intensity_label` als Wort. **Seit #2051 S1** trägt der Token
       zusätzlich das Ende des zusammenhängenden nassen Blocks, abgeleitet aus denselben
       bereits abgerufenen Nowcast-Frames: `@HH:MM` direkt hinter dem Mengen-Token
       (`R2.5@18:00@20:00`). Reicht der nasse Block über den 180-Min-Horizont hinaus oder
       bricht die Frame-Zeitreihe ab, wird stattdessen eine belegte Untergrenze angezeigt
       (` >@HH:MM`, PO-Entscheid 2026-08-22 — kehrt die ursprüngliche Weglass-Entscheidung
       um). Dieselbe Unterscheidung gilt in der Langform: `letzter Regen gegen HH:MM` bzw.
       `Regen mindestens bis HH:MM`, in allen sieben Textstellen (E-Mail-Betreff, E-Mail
       Trip/Mehr-Orte, Telegram rich, SMS/Premium-SMS/Telegram-Kurzstil, Briefing-
       Kurzfristhinweis, Inbound-Kommando-Antwort). **Seit #2054** trägt eine Uhrzeit, die an
       einem anderen Kalendertag als der Versandzeitpunkt liegt, in der Kurzform ein
       vorangestelltes DE-Wochentagskürzel statt des vorherigen Zahlensuffixes: `R2.5@Sa0:23`
       statt `R2.5@0:23+1`, Beginn und Ende unabhängig bewertet (`TH@Do18:00@Fr3:00 R2.5`) —
       dieselbe Schreibweise, die derselbe Kanal für Abweichungsalarme (#2020 S2) und amtliche
       Warnungen (#1948 S5) bereits führt. Bei Tagesversatz 0 bleibt die Ausgabe byte-identisch.
       **Seit #2051 S3** tragen die sechs Langform-Stellen (Betreff, E-Mail Trip/Mehr-Orte,
       Telegram rich, Briefing-Kurzfristhinweis, Kommando-Antwort) zusätzlich, in dieser
       Reihenfolge hinter der Ende-Angabe, die **Reichweite der Radar-Quelle**
       (` · Radar reicht bis HH:MM`, entfällt bei gesetztem `event_ongoing_beyond_horizon` —
       die Untergrenzenform trägt die Aussage bereits implizit) und die **Güte der
       Ortsangabe** (` · Ortsangabe ab HH:MM unscharf`, wenn Beginn oder Ende jenseits von
       `LOCATION_SHARPNESS_LIMIT_MIN = 60` Minuten Vorlauf liegen). Die Kurzform (SMS/
       Premium-SMS/Telegram-Kurzstil) trägt davon **nur** die Güte, als ein Zeichen `?`
       unmittelbar hinter dem letzten Zeit-Token der Zeitgruppe — `R2.5@15:00?` (ein Token),
       `TH@18:00@20:00? R2.5` (Beginn+Ende), `R2.5 now@20:00?` (laufendes Ereignis, #2050 S2b),
       `TH@18:00 >@20:00?` (Horizont-Überlauf). Bewusst `?`, nicht `~`: `~` fällt in der
       ASCII-Faltung auf `-`, was hinter einer Uhrzeit wie ein abgeschnittener Zeitbereich
       läse. Die Reichweite selbst bleibt in der Kurzform abgewählt (Zeichenbudget).
       **Seit #2051 S2a/S2b** trägt der Token zusätzlich die räumliche Ausdehnung des
       Regenereignisses als km-Zonen der Reststrecke: `derive_rain_zones()`
       (`src/services/rain_extent.py`) bildet aus den bereits abgerufenen Nowcast-Frames
       zusammenhängend nasse km-Spannen; der Baustein `_onset_extent_suffix()` hängt sie in
       der Langform an (`Nass km 8-12` bzw. bei mehreren getrennt gezählten Zonen
       `Nass km 8-12, km 19-21` — die trockene Strecke dazwischen erscheint bewusst nicht
       als zusammengefasste Spanne). S2a bespielte damit zunächst nur die E-Mail-Trip-
       Langform; S2b (2026-08-23) hängt denselben Baustein zusätzlich an E-Mail-Betreff,
       Telegram rich und den Mehr-Orte-Zweig (dort dokumentierter No-op — der Ortsvergleich
       hat kein Streckenkonzept und setzt `rain_zones` nie) und ergänzt die Kurzform
       (SMS/Premium-SMS/Telegram-Kurzstil) um ein eigenes, budget-bewusstes Zonen-Kürzel
       `km8-12` bzw. `km8-12,19-21` — als **letztes** Element angehängt und, anders als der
       Rest der Kurzform, budget-abhängig: passt es nicht vollständig ins verbleibende
       140-Zeichen-Budget, entfällt es komplett statt angeschnitten zu werden. Sichtbar nur
       bei vermessener Etappe (`km_measured=True`, echte GPX-Wegstrecke) und nicht-leeren
       `rain_zones`; ohne beides bleibt jeder betroffene Text byte-identisch zum Stand vor
       #2051. Spec: `docs/specs/modules/feat_2051_s2a_raeumliche_ausdehnung.md`,
       `docs/specs/modules/feat_2051_s2b_ausdehnung_kanaele.md`.
       **Seit #2050 S4b-2** trägt der Token zwei zusätzliche Ein-Zeichen-Marker für
       Sachverhalte, die das System schon kennt, aber bis dahin im Alarmtext verschwieg: `#`
       unmittelbar hinter dem Kürzel (`R`/`TH`), wenn die Gewitterprüfung ausgefallen ist
       (`convective_checked=False`, z.B. `R#2.5@18:00`), und `>` unmittelbar hinter der
       Zonen-Liste, wenn ein Teil der Ausdehnung nicht gemessen wurde (`gap_km` nicht leer,
       z.B. `km2-4,9-11>`). Der `>`-Marker reserviert sein Zeichenbudget **vor** der
       Zonenauswahl, nicht danach — sonst entfernt der harte 140-Zeichen-Sicherungsschnitt bei
       Überlänge genau dieses eine Zeichen wieder, byte-identisch zur fehlerhaften Fassung; im
       Zweifelsfall entfällt stattdessen die letzte Zone. Dieselben zwei Sachverhalte tragen in
       E-Mail/Telegram-Langform die Suffixe ` · Gewitter ungeprüft` bzw.
       ` · Ausdehnung unvollständig gemessen`. Spec:
       `docs/specs/modules/feat_2050_s4b2_wortebene_kennzeichnung.md`.
     - `OnsetEvent`-Datenklasse: `onset_minutes`, `onset_time`, `km_from`/`km_to`, `is_convective`, `intensity_label`, `source_label`, `onset_precip_mm` (additiv, #2046 — Menge ab Ereignisbeginn, getrennt von `NowcastResult.window_precip_mm`, das ab „jetzt" misst), `onset_day_offset`/`onset_weekday` (additiv, #2054 — Tagesbezug des Beginns und sein DE-Wochentagskürzel, `onset_day_offset` selbst existiert bereits seit #2009), `event_end_time`/`event_end_day_offset`/`event_end_weekday`/`event_ongoing_beyond_horizon` (additiv — `event_end_time`/`event_end_day_offset`/`event_ongoing_beyond_horizon` seit #2051 S1, `event_end_weekday` seit #2054 analog zu `onset_weekday`, aber eigenständig aus dem Ende-Zeitpunkt abgeleitet, da Beginn und Ende an verschiedenen Kalendertagen liegen können — Ende desselben Ereignisses aus `NowcastResult.event_end_minutes`/`.event_ongoing_beyond_horizon` abgeleitet), `source_reach_time`/`source_reach_day_offset`/`location_sharpness_limit_time`/`location_sharpness_limit_day_offset` (additiv, #2051 S3 — Reichweite bzw. Güte-Grenzzeit, aus `NowcastResult.source_reach_minutes` bzw. der `LOCATION_SHARPNESS_LIMIT_MIN`-Prüfung über `onset_minutes`/`event_end_minutes` abgeleitet; `None`, wenn die jeweilige Angabe nicht erscheinen soll), `km_measured`/`rain_zones` (additiv, #2051 S2a — `rain_zones: tuple[RainZone, ...]`, Feldspiegel `km_from`/`km_to`/`onset_minutes`/`event_end_minutes`; S2b konsumiert beide Felder zusätzlich in Betreff, Telegram rich, Mehr-Orte-Zweig und Kurzform, ändert sie selbst nicht), `convective_checked`/`gap_km` (additiv, #2050 S4b-2 — `convective_checked: bool = True`, Default bewusst „geprüft", sonst würde jede Bestandslage ohne das Feld fälschlich als „ungeprüft" gelten; `gap_km: tuple[float, ...] = ()`, km-Lage der ausgefallenen Messpunkte aus `trip_alert._messluecken_felder()`, seit S4b im Protokoll — beide Felder speisen nur die Textkennzeichnung, keine Änderung an Auslöseentscheidung oder Zonenbildung)
     - `AlertMessage.cooldown_display` trägt den dynamischen Cooldown-Text (z.B. „2 Stunden")
     - `src/outputs/radar_alert.py` ist gelöscht — kein separater Inline-Body-Bau mehr
   - **Throttle-Semantik seit #1405 S1 geändert (ADR-0086, 2026-10-11):** Ein Alarm gilt nur als versendet, wenn mindestens ein Kanal ihn zugestellt hat. Nur dann werden `radar_alert_throttle.json` und `alert_log` gebucht. Bei Totalausfall (kein Kanal hat zugestellt) wird nichts gebucht, stattdessen setzt der geteilte Baustein `src/services/alert_retry_backoff.py` einen 30-Minuten-Backoff je Ereignis und der Alarm wird später erneut versucht. Gilt für alle 7 Alarmpfade (Trip und Ortsvergleich). Der Befehl `report` und `heute`/`morgen` melden das tatsächliche Ergebnis statt pauschal Erfolg. Vorher (#773): Buchung auch bei Versandfehlern. Spec: `docs/specs/modules/fix_1405_s1_alarm_zustellung.md`.
   - **Zweiter Schreiber seit Issue #1439:** Der planmäßige Briefing-Versand (`_send_briefing_report()`, s. Datenfluss unten) kann denselben Throttle-Eintrag (`ThrottleStore`, Scope `"radar"`) schreiben, wenn er einen Starkregen-Kurzfristhinweis versendet — dieselbe Cooldown-Prüfung in `check_radar_alerts` unterdrückt dadurch einen widersprüchlichen Folge-Alert im Cooldown-Fenster, ohne dass diese Stelle selbst geändert wurde.
   - **Alle Messpunkte statt nur Punkt 0 (Bugfix #2480, 2026-10-03):** `check_radar_alerts` (`src/services/trip_alert.py`) wertet den Radar-Nowcast an allen Messpunkten des Trips aus, nicht mehr nur am ersten. Aus den Treffern wählt `waehle_massgeblichen_punkt` genau einen maßgeblichen Punkt (Reihenfolge: frühester Beginn → Dringlichkeit → Index); es entsteht eine Meldung ohne Mischwerte aus mehreren Punkten. Ein Ausfall an Punkt 0 blockiert die Folgepunkte nicht mehr; ist Punkt 0 gedrosselt (Throttle), erfolgt kein Zusatzabruf. Sperren, Tageslimit und Identität sind unverändert, alle vier Kanäle laufen über denselben Pfad, der Ortsvergleich ist unberührt. Das Alarmprotokoll (`alert_log.py`) trägt dafür das neue, rückwärtskompatible Feld `trigger_point_km` (km-Lage des auslösenden Messpunkts). Spec: `docs/specs/modules/fix_2480_radar_alle_messpunkte.md`.

6. **Konvektiver Sicherheits-Override (Issue #883, Epic #813 Slice 4)**
   - Der Radar-Wächter unterdrückt einen Alert normalerweise, wenn das Briefing den Regen für die Onset-Stunde bereits angekündigt hatte (`_briefing_precip >= 0.5` → kein Alert).
   - **Ausnahme:** Ist der Nowcast konvektiv (`NowcastResult.is_convective=True`, d.h. Gewitter/Hagel), durchbricht dieser Override die Briefing-Unterdrückung — ein aufziehendes Gewitter ist ein anderer Entscheidungsmoment als eine Briefing-Zeile vom Morgen.
   - Normaler Regen, Quiet Hours, Cooldown/Throttle und der Doppel-Alert-Guard bleiben weiterhin wirksam.
   - **Mail-Wording fallabhängig:** `"jetzt akut"` (Override, Regen war angekündigt) vs. `"im Briefing nicht angekündigt"` (normaler Nicht-Ankündigungsfall).
   - **Scope:** Eingriff ausschließlich in `check_radar_alerts()` (~2 Zeilen); `check_and_send_alerts` (Δ-Pfad) bleibt strikt unverändert.

7. **Wertebereiche-Editor Single-Source `corridorInside()` (Issue #1231 Slice 1, C5)**
   - Vereint Trip-Alert-Schwellwerte (`AlertRule`) und Compare-Idealbereiche
     (`display_config["ideal_ranges"]`) auf einer gemeinsamen `Corridor`-Datenstruktur.
   - **Seit #1460 T1 (2026-08-03, ADR-0043) löst `notify` KEINEN Alarm mehr aus.**
     Zwischen #1444 S1 (2026-08-01) und #1460 T1 gab es kurzzeitig einen eigenen
     Korridor-Wächter (`services/corridor_threshold.py::evaluate_corridor_thresholds()`,
     ADR-0040), der eine gerissene Grenze unabhängig von der Empfindlichkeitsstufe meldete.
     Das ist zurückgebaut (ADR-0009/ADR-0013 bestätigt). Alarm-Regler war danach die
     Empfindlichkeitsstufe (`metric_alert_levels`), heute ist es allein „Alarm ab“ der
     Profil-Ampel (ADR-0106; die alten Stufen wirken seit #3960 nicht mehr).
     Der Aufruf von `_evaluate_corridors()` in `trip_alert.py` ist entfernt; `corridor_hits`
     ist strukturell immer leer, der Render-Vertrag (`CorridorEvent`) bleibt bestehen, wird
     aber nie mehr gefüttert. `corridor_threshold.py` blieb zunächst ohne Aufrufer im Repo.
     **Nachtrag (Audit 2026-10-21):** Seit #2230 (`rework_2230_corridor_path_removal.md`) ist der tote Pfad ganz entfernt — `src/services/corridor_threshold.py`, `CorridorEvent` und `corridor_hits` existieren nicht mehr (Beleg: `tests/tdd/test_alert_ausgabe_nach_korridor_rueckbau.py::test_ac1_modul_corridor_threshold_ist_weg`). Ein Trip, der bisher AUSSCHLIESSLICH über Korridore alarmiert wurde,
     alarmiert seither gar nicht mehr — das ist beabsichtigt, nicht stillschweigend in Kauf
     genommen. `Corridor.notify` bleibt Feld in Datenmodell/Persistenz (kein Datenverlust),
     nur wirkungslos. `Corridor.range`/`.mark` (Anzeige-Markierung) sind davon unberührt —
     sie waren nie ein Alarm-Auslöser.
     Spec: `docs/specs/modules/rework_1460_t1_relevanzfilter.md`.
   - Match-Logik `corridorInside(value, min, max)` an genau einer Stelle: TS
     `frontend/src/lib/components/shared/corridor-editor/corridorMatch.ts`. Die frühere Python-Fassung
     `src/services/corridor_match.py::corridor_inside()` ist seit #3819 (2026-12-06) ohne Aufrufer
     entfernt; die Match-Logik steht damit nur noch in TypeScript.
     Diese Anzeige-Markierung ist von der oben beschriebenen Alarm-Abschaltung unberührt.

8. **Alarm-Eingangsprotokoll (Issue #1948 Scheibe S1)**
   - Rollierendes Begleit-Log des ROHEN Eingangszustands jeder Alarm-Meldung
     (`src/services/alert_input_capture.py`), zusätzlich zum bestehenden
     Entscheidungs-Log `alert_log.py` (#1459) — reines Beobachtungs-Feature, kein
     Versand-/Format-Verhalten geändert.
   - **Laufender Regen im Entscheidungs-Log (#2009):** Bei bereits laufendem Regen schreibt
     `alert_log.py` Vorlauf `lead_time_minutes = 0` und Beginn = Zeitpunkt des Laufs
     (`nowcast_onset_at` zieht `already_running` vor; kein Pseudo-Vorlauf, kein wandernder
     Viertelstunden-Anker). Trip (`trip_alert.py`) und Ortsvergleich (`compare_radar_alert.py`)
     nutzen dieselbe Ableitung. Erwartete Vorläufe im 5-Min-Takt `3-58/5` gegen 15-Min-INCA-Frames:
     2/7/12 mod 15. Nutzertext unverändert („läuft bereits").
   - **Dauerregen > 3 h: ein Radar-Alarm (#2851, 2026-11-30):** Ein durchgehender Regen meldete
     nach 3 Stunden erneut, weil die Entdopplung nur gegen den Zeitpunkt des Erstalarms maß. Jeder
     als Duplikat unterdrückte Radar-Lauf schreibt nun den Anker `last_seen_at` des Ereignis-Eintrags
     fort (Ereignis-Raum von `alert_state`, s. Punkt 2). Ein Neubeginn nach mehr als 180 Min Pause und
     Verschärfungen bleiben alarmfähig. Trip und Ortsvergleich identisch. Spec: `docs/specs/modules/fix_2851_dauerregen_ein_alarm.md`.
   - **Radar-Verschärfung im Entscheidungs-Log (#2848):** Bricht ein Trip-Radar-Alarm per
     Mengen-Durchbruch (#2065) gegen einen Radar-Alarm desselben Ereignisses durch, trägt der
     Eintrag zusätzlich die optionalen Felder `escalation_from_mm` / `escalation_to_mm`
     (`alert_log.append_entry`, additiv wie `is_addendum`; Absenz = Normalfall, Alt-Einträge
     und Ortsvergleich unverändert). Der Alarm selbst nennt „Dasselbe Ereignis, jetzt stärker:
     X statt Y mm" bzw. SMS-Token `UP Y>X` (`sms_format.md` §3.4g). Entscheidung zu senden
     bleibt unberührt.
   - Drei Mount-Punkte: Zweig a (Δ-Alarm, vor `_send_alert` in `trip_alert.py`,
     nutzerskopiert) · Zweig b (amtliche Warnung, `official_alerts/warn_egress.py::cached_fetch`,
     System-Ablage) · Zweig c (Radar-Nowcast, vor `_derive_result` in
     `radar_service.py::get_nowcast`, System-Ablage).
   - Persistenz: `data/users/<user_id>/alert_input/` (Zweig a) bzw.
     `data/debug/alert_input/<branch>/` (Zweig b/c, bewusst außerhalb `data/users/` —
     an diesem Mount-Punkt koordinaten-, nicht nutzerskopiert). Retention 50 Dateien
     je Ablage-Verzeichnis (Vorlage `WeatherSnapshotService._prune_dated_snapshots`),
     fail-open (Schreibfehler loggt nur eine Warnung, blockiert nie den Alarmversand).
   - Korrelation zum Entscheidungs-Eintrag über ein neues, additives, optionales
     `capture_id`-Feld in `alert_log.append_entry`/`append_suppressed_entry`: Zweig a
     reicht die `capture_id` direkt durch, Zweig c löst sie per Zeitfenster-Lookup
     (`latest_capture_id()`) auf; für Zweig b ist die Korrelation in S1 zurückgestellt
     (an der Aufrufstelle liegt kein provider-spezifischer Cache-Schlüssel vor).
   - **Nachtrag #1944 (Scheibe 2 aus #1929):** Zweig b ist inzwischen korreliert — NICHT
     per Zeitfenster-Lookup wie hier ursprünglich vorgesehen (verworfen: `OfficialAlert.source`
     und der Mitschnitt-`service`-Schlüssel stimmen strukturell nicht überein, siehe
     „Verworfene Alternative" in der Folge-Spec), sondern indem die `capture_id` vom Abruf
     bis zum Versandpunkt MITGEFÜHRT wird (Rückkanal in `warn_egress.cached_fetch`, additive
     Anreicherung an der `base.py`-Naht). `alert_log.append_entry` bekommt dafür zusätzlich
     einen `capture_ids`-Listenparameter für den Fall mehrerer gebündelter Mitschnitte (z.B.
     mehrere Warnquellen im selben Trip). Spec:
     `docs/specs/modules/feat_1944_warn_mitschnitt_herkunft.md`.
   - **Nachtrag #2050 Sz.12 (2026-10-02): fehlende Vergleichsbasis.** Kann ein Alarm-Check
     mangels gültiger Vergleichsbasis nicht prüfen (kein/abgelehnter Briefing-Anker:
     `missing`, `not_briefing_backed`, `too_old`, `wrong_day`), steht das als Unterdrückung
     mit Grund `no_reference_basis` im Alarm-Protokoll (Felder `reference_gap`,
     `reference_day`, optional `reference_at`; `alert_log.py`). Je Trip/Ortsvergleich, laufendem
     Tag und Untergrund nur einmal (Entdopplung), mandantengetrennt, fail-soft. Gilt für
     Trip-Alarm (nur laufender Trip, nur Abweichungszweig, `trip_alert.py`) und Ortsvergleich
     (`compare_alert.py`); es gibt weiterhin keinen frischen Wetterabruf ohne Anker, die
     bisherige Diagnosedatei schreibt unverändert. Im nächsten Briefing erscheint unter
     „FEHLGESCHLAGEN" das Label „Kein Alarm möglich: keine gültige Vergleichsbasis"
     (`undelivered_hint.py`); ohne Briefing-Zeitstempel liefert das Ersatz-Fenster nur diese
     Einträge. Spec: `docs/specs/modules/feat_2050_sz12_fehlende_vergleichsbasis.md`.
   - Spec: `docs/specs/modules/alarm_eingangsprotokoll.md`.

**Datenfluss:**
```
check_and_send_alerts(trip, cached_weather)
  ↓ load alert_state (leer oder mit Einträgen)
  ↓ detect_changes(cached, fresh, include_absolute=False)
  ↓ pro Change: Re-Alert-Logik (Neu/Stagnation/Eskalation)
  ↓ render_deviation_alert() → (html, plain)
  ↓ Versand + alert_state updaten

check_radar_alerts(user_id)  [Issue #822 + #919, tagesübergreifend seit #1667 S3]
  ↓ pro Trip: resolve_current_segment(trip, now_utc, today)  [heute → gestern → Vorschau → nichts]
  ↓ position_at_time(trip, active, segment_date, now + RADAR_MEASURE_OFFSET_MIN)  [#2017, #2261 A-1, s. Punkt 5]
  ↓ get_nowcast(pos.lat, pos.lon, elevation_m=pos.elevation_m)
  ↓ build_segment_label() + format_now_text(tz=tour_tz)
  ↓ onset_event_from_nowcast(...) → AlertMessage(OnsetEvent)  [seit #919, Baustein #2982]
  ↓ render_subject / render_email / render_telegram / render_sms
  ↓ Versand + throttle/log setzen (Schnappschuss-Vergleich liest unter dem Segment-Datum)

_send_briefing_report() [trip_report_scheduler.py]
  ↓ WeatherSnapshotService.save(snapshot)
  ↓ AlertStateService.reset(trip_id)
  ↓ _build_starkregen_hint() → Nähe-Guard (180 Min, #1945) + Budget-Gate ("nowcast") → get_nowcast() [Issue #1439]
  ↓ bei Treffer: Hinweiszeile in E-Mail/Telegram + ThrottleStore("radar").record(trip_id) (s. Punkt 5 oben)

check_all_compare_presets(user_id)  [CompareAlertService, Issue #1169]
  ↓ pro Preset × Ort: resolve_compare_anchor(...) je Kanal  (Briefing-Anker vs. Alarm-Merker, #1987 S2; ggf. leer)
  ↓ compare_location_weather_source.fetch(location) → fresh PointWeatherData
  ↓ DeviationAlertEngine.evaluate(cached, fresh, AlertEvaluationConfig(defaults), alert_state)
  ↓ Cooldown-Check (preset_id-Store, 120 Min) + AlertStateService-Dedup ("preset_id:location_id")
  ↓ to_point_alert_message() → NotificationService.send_location_deviation_alert()
  ↓ nach Zustellung: _schreibe_alarm_anker() → compare_weather_snapshot.save_alarm_anchor(...) je Ort × zugestelltem Kanal (#1987 S2)

send_one_compare_preset() [scheduler_dispatch_service.py, nach Report-Versand]
  ↓ compare_weather_snapshot.save(preset_id, location_id, fresh)  je Ort im Preset (Δ-Anker-Update)
```

**Mandantentrennung:** `AlertStateService(user_id=...)`, `TripAlertService(user_id=...)` laden/speichern strikt unter `data/users/{user_id}/alert_state/` resp. `data/users/{user_id}/radar_alert_throttle.json`.

**Berichtsaufbau Ortsvergleich (Issue #2983, 2026-11-17; Spec `docs/specs/modules/compare_briefing_aufbau.md`):** Den Inhalt eines Ortsvergleichs-Berichts (Bewertungsprofil aus der Vorlage, Wetterlauf je Ort, Render-Optionen, Betreff, E-Mail, SMS- und Telegram-Text, Zieltag) setzt ausschließlich `src/services/compare_briefing_aufbau.py` zusammen. Der Versand (`send_one_compare_preset()`) ergänzt Kontingent, Nachhol-Hinweis, Anker und Zustellung; die Vorschau (`ComparePreviewService.render_all_channels`) ist nur noch eine dünne Hülle um denselben Baustein. Der Baustein importiert weder `scheduler_dispatch_service` noch `compare_preview_service`; `order_locations_by_ids` und `build_compare_preset_subject` bleiben über die alten Module importierbar. Folge: Vorschau und Versand können beim Berichtsinhalt nicht mehr auseinanderlaufen; Telegram folgt in beiden dem Telegram-Stil des Presets (Kurzform = SMS-Text).

**Abruf-Baustein (Issue #1539 S1b+S2, 2026-10-08; Verdrahtung: Segment-Wetter, Radar-Zonenpunkte Trip und Ortsvergleich ab S4, 2026-10-30):**
- *Single-flight* (`src/services/single_flight.py`): parallele Abrufe desselben Schlüssels (Warn-Feeds über `warn_egress.cached_fetch`, Segment-Wetter) teilen sich EINEN Upstream-Abruf; Wartende bedienen ihre eigenen Senken und ihr eigenes Budget-Gate, die Wartefrist ist begrenzt, danach Fail-open-Selbstabruf.
- *Atomares Budget-`reserve()`*: `forecast_budget.reserve()` (vormals auch `meteoalarm_budget.reserve()`, mit #2266 samt MeteoAlarm-EDR-Klasse zurückgebaut) entscheidet und bucht in EINER Dateisperre (kein Überbuchen bei Parallelität); ein Lock-Timeout ist laut (WARNING + Verlustzähler). `POST /api/_internal/forecast-budget/reserve` nutzt `reserve()`, Antwortform unverändert.
- *`parallel_fetch`* (`src/services/parallel_fetch.py`): Ergebnisse in Eingabereihenfolge, Teilausfall isoliert, Slot-Semaphore je Provider, Deadline und Timeout unterscheidbar, verschachtelte Aufrufe laufen inline, `contextvars` werden je Aufgabe kopiert. Spec: `docs/specs/modules/feat_1539_s1b_s2_abruf_baustein.md`.
- *Radar-Abrufe (#1539 S4, 2026-10-30, Spec `docs/specs/modules/feat_1539_s4_radar_parallel.md`):* Trip-Zonenpunkte (ab dem zweiten Punkt) und Ortsvergleich-Orte laufen über `fetch_ordered(provider="open_meteo")`. Je Abruf eine eigene `RadarNowcastService`-Instanz (eigene Flags, geteilter Radar-Cache); Single-flight um den Cache-Miss je Kachel; Open-Meteo-Budget atomar über `reserve()`. `RadarDeadlineExceeded` wird im Hauptfaden neu geworfen (Trip: Radar-Einheit abbrechen; Ortsvergleich: Preset gilt als nicht erreicht, ohne Ausfall-Eintrag). `skipped` (Frist/Zeitüberschreitung) zählt als gescheitert und wird geloggt.
- *Briefing-Abrufe (#1539 S5, 2026-10-30, Spec `docs/specs/modules/feat_1539_s5_briefing_parallel.md`):* Im Trip-Briefing (`src/services/trip_report_scheduler.py`) laufen Warn-Abrufe, Trend-Etappen-Abrufe und der Gewitter-Fallback über `parallel_fetch` statt nacheinander (Provider-Semaphoren, Mandantentrennung je Nutzer, gemeinsame Frist, fail-soft je Etappe).
- *Ortsvergleich-Alarme (#1539 S6, 2026-10-30, Spec `docs/specs/modules/feat_1539_s6_compare_parallel.md`):* Änderungs-Alarm (`compare_alert.py`, Frisch-Abruf je Ort, `provider="open_meteo"`) und Warn-Alarm (`compare_official_alert.py`, Warn-Abruf je Ort mit eigener Quellen-Senke, `provider="official_alerts"`) laufen dreiphasig: vorbereiten seriell, nur der Abruf parallel, auswerten seriell in Eingabereihenfolge. Frist 60 s je Preset, höchstens 180 s Lauf-Frist (Konstanten aus `trip_alert`). Änderungs-Alarm: Fehler/`skipped` je Ort geloggt und als `unavailable` gebucht, andere Orte laufen weiter; Warn-Alarm: Fehler/`skipped` lässt das Preset scheitern (nie Entwarnung aus Quellenausfall, ADR-0021).
- *Segment-Wetter-Cache unveränderlich (#3891, 2026-12-17, Spec `docs/specs/modules/fix_3891_cache_unveraenderlich.md`):* Jeder Wetterabruf von `SegmentWeatherService.fetch_segment_weather` (frisch, Cache-Treffer, Mitwartender im Single-flight) bekommt eine eigene tiefe Kopie der Zeitreihe. Der gemeinsame Wetter-Cache behält die Rohwerte; Ensemble-Anpassungen (z. B. der Gewitterstufe) verändern nie Cache-Punkte, sonst würden sie bei jedem weiteren Versand erneut angewendet.

Siehe: `docs/features/issue-816-alert-deviation-core.md`, `docs/specs/_archive/modules/issue_816_alert_deviation_core.md`, `docs/specs/_archive/modules/issue_822_radar_nowcast_segment.md`, `docs/specs/modules/issue_883_acute_danger_override.md`, `docs/specs/modules/alarm_eingangsprotokoll.md`

---

## Frontend Architecture (SvelteKit)

**Stack:** SvelteKit 2 mit Svelte 5 (Runes), Tailwind CSS, Playwright E2E

**Location:** `frontend/` (SvelteKit project root)

### Directory Structure

```
frontend/
├── src/
│   ├── app.css                    # Global design tokens (@layer base) + atom styles (@layer components)
│   ├── app.html                   # HTML shell (Fonts: Inter Tight, JetBrains Mono)
│   ├── lib/
│   │   ├── components/
│   │   │   ├── ui/               # Atom Library (shadcn + Gregor atoms)
│   │   │   │   ├── button/, card/, dialog/, badge/  # shadcn imports
│   │   │   │   ├── btn/, g-card/, pill/, eyebrow/, dot/, topo/, elev-sparkline/  # Gregor atoms (Epic #133)
│   │   │   │   └── sidebar/      # Main navigation (Issue #145)
│   │   │   ├── atoms/             # Atom-Schicht (Atomic Design Level 1, Epic #371)
│   │   │   │   └── *.svelte       # Token-basierte UI-Primitive (Button, Label, Badge, etc.)
│   │   │   ├── molecules/         # Molecule-Schicht (Atomic Design Level 2, Epic #372)
│   │   │   │   └── *.svelte       # Combinations of atoms (FieldGroup, StatCard, Infobox, etc.)
│   │   │   ├── organisms/         # Organism-Schicht (Atomic Design Level 3, Epic #471)
│   │   │   │   ├── index.ts       # Barrel re-export (19 Organisms — Datei lesen, nicht raten)
│   │   │   │   └── organisms.test.ts  # Source-inspection tests (no ui/ imports)
│   │   │   ├── trip-new/          # Progressiver Anlege-Editor /trips/new (TripNewEditor, #622)
│   │   │   ├── compare-new/       # Progressiver Anlege-Editor /compare/new (CompareNewEditor, #1301 F2)
│   │   │   ├── trip-detail/       # Trip display & editing
│   │   │   │   ├── TripHeader.svelte
│   │   │   │   ├── TripTabs.svelte
│   │   │   │   ├── waypoints/
│   │   │   │   │   ├── MapCanvas.svelte    # Leaflet-Karte mit OpenTopoMap-Tiles (Issue #495)
│   │   │   │   │   └── ...
│   │   │   │   └── index.ts       # Barrel (TripHeader re-exported in organisms/)
│   │   │   ├── compare/           # Vergleichs-Screen (CompareTabs, CompareDetail, CompareMatrix, …)
│   │   │   ├── shared/            # Geteilte Tab-Organismen route|vergleich (WeatherMetricsTab,
│   │   │   │                      #   layout-tab/, versand-tab/, alarme-tab/,
│   │   │   │                      #   subscription-header/ = Hub-Kopf-Inhalt, #2284;
│   │   │   │                      #   hub-kopf/ = geteilter Hub-Kopf-Rahmen, #2837)
│   │   │   ├── preview/           # Email/SMS preview renderers
│   │   │   ├── email-preview/     # Email rendering
│   │   │   ├── mobile/            # Mobile-only components
│   │   │   ├── edit/              # Form & edit views
│   │   │   ├── briefings-tab/     # Briefings configuration
│   │   │   ├── alerts-tab/        # „Alarm ab“-Anzeigelogik (alarmAbAnzeige.ts; Oberfläche entfiel mit #3969)
│   │   │   └── utils/             # Helpers (cn(), type utilities)
│   │   ├── types.ts               # Shared TypeScript types
│   │   └── stores/                # Svelte Stores (auth, theme, etc.)
│   └── routes/
│       ├── +layout.svelte         # Root layout (includes Sidebar)
│       ├── +page.svelte           # Home (Trip Cockpit Dashboard, Epic #134)
│       ├── trips/                 # Trip-Liste, Detail-Hub (?tab=), /trips/new (TripNewEditor)
│       ├── compare/               # Vergleichs-Liste, Detail-Hub, /compare/new (CompareNewEditor)
│       ├── locations/ · settings/ · subscriptions/ · archiv/ · gpx-upload/ · account/
│       ├── hilfe/                 # Hilfeseite (nur eingeloggt, #2521 S3): Briefing, Alarme, vier Kanäle, Antwort-Befehle
│       ├── admin/                 # Admin-Seite (#2155 S4): Nutzerliste, Tier, Konto sperren; Load antwortet 403 für Nicht-Admins
│       ├── login/ · register/ · logout/ · magic-link/ · forgot-password/ · reset-password/ · verify-email/
│       ├── _home/                 # Route-lokale Cockpit-Kacheln (inkl. Willkommen/StartklarCheckliste, #2521 S2)
│       ├── _design/ · _design-system/  # Component showcases (dev-only)
│       └── email-preview-dev/     # Mail-Vorschau (dev-only)
│       (URL-Konvention ?tab= statt #hash: docs/reference/navigation.md)
├── e2e/                           # Playwright E2E tests
│   ├── helpers.ts                 # Auth helpers, shared utilities
│   ├── design-system-lauf-a.spec.ts
│   ├── design-system-lauf-b.spec.ts
│   └── *.spec.ts                  # Feature tests
└── package.json                   # Dependencies (SvelteKit, Tailwind, shadcn, bits-ui, etc.)
```

### Atomic Design Layers (Epic #368, #371, #372, #471)

Frontend components follow Atomic Design principles with 3 explicit layers:

| Layer | Location | Purpose | Examples | Epic |
|-------|----------|---------|----------|------|
| **Atoms** | `components/atoms/` | Base UI primitives | Button, Label, Badge, Icon | #371 |
| **Molecules** | `components/molecules/` | Combinations of atoms | FieldGroup, StatCard, Tabs | #372 |
| **Organisms** | `components/organisms/` | Complex page sections | TripHeader, ListTable, WetterTabInhalt | #471 |

**Import Rules:**
- **Atoms** may import from `ui/` (shadcn + gregor primitives)
- **Molecules** may import from `atoms/` and `ui/`
- **Organisms** may import from `atoms/`, `molecules/`, and other `organisms/` — **never** directly from `ui/`
- **Routes** should prefer importing from `organisms/` and `molecules/`, using `atoms/` only for rare custom layouts

**Organism Barrel** (`components/organisms/index.ts`):
Re-exportiert die Organisms (aktuell 14, u. a. `TripHeader`, `ListTable*`,
`ListActionsMenu`, `WetterTabInhalt` samt Wetter-Reiter-Karten). Die Datei selbst ist
die Wahrheit — Exporte hier nicht duplizieren. `OutputLayoutEditor`, `OutboxCard`,
`AlertsCard`, `PresetRail` und `MetricOffShelf` sind mit #3020 R2 gelöscht.

Consumers import via: `import { TripHeader, ListTable } from '$lib/components/organisms'`

See `docs/design-system/COMPONENTS.md` for the canonical component catalog.

### Component Library (Epic #133)

#### Design-System Lauf A (Issues #141, #142, #145)

- **Design Tokens:** `--g-*` namespace in `app.css @layer base`
  - Primary colors: `--g-accent`, `--g-paper`, `--g-ink`
  - Surfaces: `--g-surface-0`, `--g-surface-1`, `--g-surface-2`
  - Semantic: `--g-success`, `--g-warning`, `--g-danger`, `--g-info`
  - Weather: `--g-wx-rain`, `--g-wx-sun`, `--g-wx-wind`, `--g-wx-snow`, `--g-wx-thunder`, `--g-wx-fog`
  - Typography: `--g-font-ui` (Inter Tight), `--g-font-data` (JetBrains Mono)
  - Layout: `--g-radius-*`, `--g-elev-*` (shadows)

- **Sidebar Component:** `$lib/components/ui/sidebar/Sidebar.svelte`
  - Main navigation container
  - Responsive design, icon-based nav items
  - Extracted from `+layout.svelte` (Issue #145)

### Trip-Editor & Compare-Editor Save-Strategien (Issue #758, konsolidiert #1234/#1261/#1269)

**Beide Editoren: Auto-Save (Ortsvergleich seit #1261, vorher expliziter Speichern-Button):**
- Trip und Ortsvergleich: seit #2284 S2 rendert der geteilte Kopf-Baustein `SubscriptionHeader` den einzigen `SaveIndicator` (Prop `saveController`: Trip `tripSaveCtl`, Vergleich `hubSaveCtl`; zentral sichtbar über allen Tabs)
- Alle Änderungen triggern **Auto-Save** mit Debounce (~700 ms): Trip (Name, Etappen, Briefing, Metriken), Ortsvergleich (Orte, Wertebereich, Layout, Versand, Alarme)
- Zustände: `idle` (sauber) → `dirty` → `saving` (API-Call läuft) → `idle` (erfolgreich, `savedAt` gesetzt) oder `error` (Fehler)
- Seit #1395 S4 (Trip, seit #2276 S1 `createSaveStatus({ typ: 'trip', id })`): bei einem `412`-ETag-Konflikt zusätzlicher Zustand `conflict` statt generischem `error` — der `SaveIndicator` zeigt „Nochmal speichern"; der Klick frischt den ETag-Stand still auf (`refreshResourceEtag(id, kind)`) und wiederholt danach automatisch den abgelehnten Speichervorgang (`retryConflict()`). Die Adresse des Auffrischens folgt ausschließlich der übergebenen Art (`NachladeKennung.typ`: `'trip'` → `/api/trips/{id}`, `'vergleich'` → `/api/compare/presets/{id}`), nie der Form der Kennung — Alt-Ortsvergleiche tragen Slugs ohne `cp-`-Präfix. **Stand Ortsvergleich:** der Mechanismus ist seit #2276 S1 entitätsneutral bereit; der Hub (`compare/[id]/+page.svelte`) ruft `createSaveStatus({ typ: 'vergleich', id })` seit #2276 S1 mit Kennung auf. Real „Nochmal speichern"-fähig sind inzwischen vier der fünf ursprünglichen Hub-Commit-Handler — seit #2276 S2 (Alarme), S3 (Wertebereiche), S4 (Wetter-Metriken/Layout) und S5 (Versand) —, weil sie über `saveController.schedule()` laufen (analog dem Trip-Zweig, `shared/alarmeVergleichSpeicherung.ts`, `shared/wetter-tab/wertebereicheVergleichSpeicherung.ts` (vor #2794 S3a Teil-PR 4a: `shared/corridor-editor/`), `shared/weather-metrics-tab/weatherMetricsCompareSave.ts` bzw. `shared/versandVergleichSpeicherung.ts`) und damit `doSave()`s Konflikt-Erkennung durchlaufen. Nur noch Orte/Aktiv-Status melden einen `412` manuell über `setError()` (kein `schedule()`-Pfad) und landen dort bei generischem `error`, nicht bei `conflict`. Scheitert das stille Nachladen (auch ein im Rumpf abgebrochener `200` mit ETag), legt `legeStempelZurueck` (`etagRegistry.ts`) wieder den Stempel von vor dem GET bzw. einen Platzhalter ab, sodass die nächste Eingabe erneut auf `412` trifft und nichts Fremdes still überschreibt (#3378; gilt für `retryConflict` und den Reiter Wetter des Ortsvergleichs, `nachKonfliktLaden`). Siehe `docs/specs/modules/issue_1395_s4_conflict_retry.md`, `docs/specs/modules/rework_2276_s1_netz_und_fundament.md`, `docs/specs/modules/rework_2276_s2_alarme.md`, `docs/specs/modules/rework_2276_s3_wertebereiche.md`, `docs/specs/modules/rework_2276_s4_wetter_metriken.md` und `docs/specs/modules/rework_2276_s5_versand.md`.
- Flush vor Navigation: `beforeNavigate` leert die Debounce-Queue (Datenverlust-Schutz)
- **Store:** `saveStatusStore.svelte.ts` (Klasse `SaveStatus`) — pro Editor-Instanz ein eigenes Objekt, kein globales Sharing

**Ausnahme vom Debounce: offene Rückfragen (Issue #1389).** Steht eine Rückfrage aus, deren Antwort denselben Datensatz betrifft, darf der Debounce **nicht** feuern — sonst konkurrieren zwei Schreibvorgänge um dieselben Felder. Dafür gibt es `SaveStatus.defer(fn)`: der Speichervorgang wird **ohne Timer** vorgemerkt, zählt als `hasPending` (also greift `beforeNavigate` weiter) und wird erst ausgelöst, wenn die Rückfrage beantwortet ist. Angewandt beim Etappen-Datum: `handleDateChange()` stellt zurück, `applyCascade()` bzw. `dismissCascade()` schreiben — **genau ein** PUT je Entscheidung.

**Bauliche Etappen-Änderungen speichern sofort (Issue #2213, 2026-10-18).** Im Etappen-Tab (`EditStagesPanelNew.svelte`, Auto-Save-Modus, Desktop und Mobil) lösen Etappe hinzufügen/löschen, Pausentag einfügen und Wegpunkt hinzufügen (Höhenprofil-Klick)/umbenennen/löschen den Speichervorgang sofort aus, nicht erst beim Seitenwechsel. Alle Wege laufen über den gemeinsamen Helfer `speichereBaulicheAenderung`, den auch das Umsortieren (#2288) nutzt. Ist die Datums-Rückfrage der Kaskade offen, wird nur vorgemerkt (`deferSave`) und beim Beantworten bzw. Verlassen der Seite geschrieben. Während die Kaskade läuft (`cascadeBusy`), sind Höhenprofil und Wegpunktliste gesperrt (Klasse `cascade-locked`, `aria-busy`). Spec: `docs/specs/modules/etappen_bauliche_aenderung_speichern.md`.

Warum das nötig ist: Das Backend ersetzt die Etappen bei jedem PUT vollständig, ohne Version oder Sperre (`internal/handler/trip.go`). Bei zwei gleichzeitigen Schreibvorgängen gewinnt der, der **zuletzt ankommt** — nicht der, der zuletzt abgeschickt wurde. Auf schnellem Netz fällt das nicht auf, bei asymmetrischer Verzögerung (Funkloch, Netzwechsel, Wiederholung nach Paketverlust) schon. Die Ordnungsgarantie trägt seit Issue #1395 S3 ausschließlich `api.ts`s zentrale Schreib-Warteschlange je Tour (`enqueueTripWrite` in `frontend/src/lib/etagRegistry.ts`): Jeder `PUT` auf `/api/trips/{id}` läuft serialisiert, unabhängig vom Aufrufer, sodass kein späterer Schreibvorgang von einem noch laufenden früheren überholt werden kann. Der frühere clientseitige Wartemechanismus im Panel (`SaveStatus.settle()`, `SETTLE_TIMEOUT_MS`) ist damit redundant geworden und wurde in Issue #1395 S5 entfernt.

Solange zurückgestellt wird, zeigt der `SaveIndicator` ehrlich `dirty`/„Nicht gespeichert" — keine Erfolgsmeldung auf Verdacht.

**Schreib-Gate (Issue #1234, ausgeweitet #1269):** Ein PUT darf nur nach einer echten Nutzergeste (`userTouched`) bei geladenem Katalog ausgelöst werden (`trip-detail/weatherSaveGate.ts`, `compare/compareAutosave.ts`). Gilt für alle drei Auto-Save-Flächen: Trip-Inhalt, Ortsvergleich (Layout/Wertebereich/...) und seit #1269 auch Trip-Versand (`BriefingScheduleTab.svelte`) — vorher dort gar nicht gegatet, was einen ungewollten PUT allein durchs Öffnen des Tabs auslösen konnte.

**Anzeige-Ehrlichkeit (Issue #1269):** Die „geändert?"-Erkennung läuft über eine geteilte, normalisierungsbewusste Diff-Funktion (`shared/reportConfigDirty.ts::reportConfigChangedByUser`, Trip **und** Ortsvergleich) statt eines rohen Werte-/JSON-Vergleichs — Mount-Kanonisierung (z. B. Zeitformat `"07:00"` → `"07:00:00"`, materialisierte Default-Felder) erzeugt dadurch kein falsches „dirty" mehr. `setSaved()` (stempelt `savedAt`) ist ausschließlich über `doSave()` nach echtem PUT-Erfolg erreichbar; `SaveStatus.markPristine()` erlaubt dirty→idle **ohne** `savedAt` neu zu stempeln, wenn der Zustand ohne echten Speichervorgang wieder sauber wird.

**Implementierungs-Details:**
- `SaveIndicator.svelte` ist Atom-Komponente (rendert nur UI-State)
- `saveStatusStore.svelte.ts` exportiert `setSaving()`, `setSaved()`, `setDirty()`, `setError()`, `markPristine()` (#1269), `cancel()` (#1261)
- Auto-Save nutzt Try-Catch mit explizitem Error-Reporting statt `console.error`
- Alle PUT-Endpunkte nutzen Read-Modify-Write-Semantik (Backend, `api.ts`), kein partielles Überschreiben

Siehe `docs/specs/_archive/modules/issue_758_save_indicator.md`, `docs/specs/_archive/modules/issue_1234_autosave_hydration_gate.md`, `docs/specs/_archive/modules/issue_1269_save_status_lie.md` für technische Details.

**Verlässlich beim Entladen (Issue #2317):** Die Speicherfunktionen der Trip-Reiter
(Wertebereiche, Alarme, Wetter-Metriken) reichen den vom Speicher-Wächter
(`ausstehendeSpeicherungSichern.ts::willUnload` → `flush({keepalive:true})`) hereingereichten
`init`-Parameter jetzt an `api.put(url, body, init)` durch, statt ihn zu verschlucken — gebaut
über `shared/tripSpeicherung.ts` (svelte-frei, `baueTripSpeicherung`/`baueWetterMetrikenSpeicherung`).
Bei Wetter-Metriken laufen die beiden PUTs (`/weather-config`, `/api/trips/{id}`) nur beim
Entladen parallel; regulär bleiben sie strikt nacheinander (#850). `SaveStatus` bekommt einen
Getter `laufendeSpeicherung` (den gerade im Netz laufenden PUT); `+layout.svelte` stellt darüber
per Svelte-Context (`stores/aktiveSpeicherung.ts`, Schlüssel `'aktive-speicherung'`) eine
Anmeldestelle bereit, an der `trips/[id]`/`compare/[id]` ihren `SaveStatus` an-/abmelden — der
Update-Hinweis (#2316) wartet darüber vor `SKIP_WAITING` eine ausstehende Speicherung regulär
(ohne keepalive, mit If-Match; der Unload-Flush selbst traegt seit #1433 ebenfalls If-Match) ab, statt einen laufenden PUT durch den Reload abzuschneiden. Im
Ortsvergleich wirft die Idealwerte-Speicherfunktion einen gescheiterten PUT jetzt an den
aufrufenden Speicher-Takt weiter, statt ihn selbst zu schlucken — sonst hätte `SaveStatus`
fälschlich „gespeichert" gemeldet. Seit #2276 S3 lebt diese Funktion in
`shared/wetter-tab/wertebereicheVergleichSpeicherung.ts` (seit #2794 S3a Teil-PR 4a dorthin umgezogen, vorher `shared/corridor-editor/`; Nachfolger des inzwischen
gelöschten `compare/korridorCommit.ts`); die `init`-Weiterreichung (Keepalive) blieb beim Umzug
erhalten. Seit #2276 S4 gilt dasselbe für den Wetter-Metriken/Layout-Reiter: die vormals zwei
getrennten Commit-Funktionen (`handleWetterMetrikenCommit`/`handleLayoutCommit`) sind zu einer
kombinierten Orchestrierung `erstelleWetterMetrikenVergleichSpeicherung()` in
`shared/weather-metrics-tab/weatherMetricsCompareSave.ts` zusammengeführt (ein Snapshot über
beide Domänen, ein `schedule()`-Aufruf pro Geste); die `init`-Weiterreichung bleibt erhalten.
Details: `docs/specs/modules/speicherung_beim_neuladen.md`,
`docs/specs/modules/rework_2276_s3_wertebereiche.md` und
`docs/specs/modules/rework_2276_s4_wetter_metriken.md`.

#### Design-System Lauf B (Issues #143, #144, #146)

**Atom Components** — lightweight, token-based UI primitives:

| Component | Slot | Props | Purpose |
|-----------|------|-------|---------|
| `<Btn>` | `btn` | `variant`, `size` | Interactive button |
| `<GCard>` | `g-card` | - | Surface container with elevation |
| `<Pill>` | `pill` | `tone` | Compact label (semantic colors) |
| `<Eyebrow>` | `eyebrow` | - | All-caps metadata text |
| `<Dot>` | `dot` | `tone`, `size` | Circular indicator (weather/status) |
| `<TopoBg>` | `topo-bg` | `opacity` | Topographic background pattern |
| `<ElevSparkline>` | `elev-sparkline` | `data`, `width`, `height`, `active` | SVG elevation sparkline |

**Styling Approach:**
- `data-slot="<name>"` + `data-variant`/`data-tone`/`data-size` attributes
- Global CSS selectors in `app.css @layer components`
- Token references only (no arbitrary Tailwind values)
- Safer for Tailwind 4 scanning

**Reference:** `docs/reference/frontend_components.md`, `docs/reference/sveltekit_best_practices.md`

### Data Flow

```
User Action (Route/Form)
  ↓
SvelteKit Handler (+layout.server.ts, +page.server.ts)
  ↓
REST API Call (gregor-api)
  ↓
Go Backend (Business Logic)
  ↓
JSON Response
  ↓
SvelteKit Page Component (load() data → Svelte $state)
  ↓
Component Render (Atoms + Slots + Effects)
  ↓
HTML + Client-Side Interactivity
```

### Authentication & Authorization

**Auth Methods:**
- **E-Mail/Password:** `/api/auth/register` + `/api/auth/login` (bcrypt-hashed). Seit Issue #2194 (ADR-0105) melden sich Nutzer mit ihrer E-Mail-Adresse an; das Request-Feld heißt technisch weiter `username` (Weiche am `@`, siehe `api_contract.md` §19). Neue Konten erhalten eine opake ID, nur Testkonten (`is_test_user`) eine feste.
- **Passkey/WebAuthn (Issues #450, #467):** 
  - V1 Identifier-First: `/api/auth/passkey/register/begin|finish` (Face ID, Touch ID, Windows Hello, YubiKey), `/api/auth/passkey/login/begin|finish`, `/api/auth/passkey/credentials/{id}` (delete)
  - V3 Discoverable (login without username): `/api/auth/passkey/discoverable/begin|finish` (Conditional UI with native autofill picker)
- **Google OAuth (Issue #425, feature-gated via `GZ_GOOGLE_CLIENT_ID`):** OAuth 2.0 Authorization Code flow
  - Init: GET `/api/auth/google/init` → redirect to Google consent
  - Callback: GET `/api/auth/google/callback?code=...&state=...` → create/lookup user, issue session
  - User-ID format for OAuth users: `g-{8hex}` to prevent session parsing errors
  - Unbekannter `sub` + Adresse gehört bereits einem bestätigten Konto → Verknüpfung statt Zweitkonto (Hinweis-Mail); mehrdeutige Lage → neutrale Ablehnung `/login?error=oauth_link_failed`; `email_verified=false` bleibt immer `oauth_failed` (ADR-0067, Issue #2147 Scheibe C)
- **Magic Link (Issue #449):** `/api/auth/magic-link` + `/api/auth/magic-link/verify` (6-digit OTP per E-Mail)

**Session Format (ADR-0060, löst ADR-0030 ab):** Server-side-signed cookie `gz_session = <userId>.<sessionId>.<timestamp>.<hmacSig>` (HttpOnly, SameSite=Lax, Secure on HTTPS, Cookie-Lebensdauer 400 Tage) — identisch über alle Auth-Methoden hinweg. Gültig, solange `sessionId` in `data/users/<user_id>/sessions.json` steht, keine Ablaufprüfung. Abmelden entfernt den Eintrag; `POST /api/auth/logout-all` leert die Liste. Alte dreiteilige Merkmale (`<userId>.<timestamp>.<hmacSig>`) werden seit dem 2026-09-15 (#2262) an beiden Prüfstellen wie jedes unbekannte Cookie mit 401 abgewiesen — der Übergangszweig (stille Hebung, 24h-TTL) ist ersatzlos entfernt. Kann die Gästeliste nicht gelesen werden (Serverfehler), antwortet die Middleware mit 503 statt 401; das Frontend bleibt dann auf der Seite (#2353).

**User Model Extensions (Issues #425, #450):**
- `PasswordHash` field optional (`omitempty` JSON tag) — leerer Hash für reine OAuth/Passkey-User
- `PasskeyCredentials[]` array für FIDO2 credentials (Credential-ID, Public-Key, Attestation-Type, Transport, AAGUID, SignCount, Label, timestamps)
- `OAuthProvider` + `OAuthSub` für externe Identitäten
- Profile endpoint (`GET /api/auth/profile`) returns `has_passkey: bool` + `passkeys[]` array (public metadata only, no secret key material)

**Server-side Validation:**
- `hooks.server.ts` verifies session cookie signature
- Protected Routes: All routes except `/login`, `/register`, `/magic-link`, `/api/auth/google/*` require valid session
- Öffentliche Seiten für Ausgeloggte (exakte Pfade, kein Präfix-Vergleich, #2520 / #3319 / #4133): `/` (Startseite), `/funktionen` und die neun Unterseiten `/funktionen/<slug>` aus `frontend/src/lib/funktionen_seiten.ts`, dazu `/datenschutz` (Datenschutzseite, #4133, Set `OEFFENTLICHE_SEITEN` in `hooks.server.ts`). Details: `docs/features/oeffentliche-funktionsuebersicht.md`
- Client-side: Svelte Stores track auth state; components react to changes
- Development: `/_design` showcase is auth-protected (development convenience)

### Testing Strategy

**E2E Tests (Playwright):**
- All UI features must have E2E tests
- Use `[data-testid="..."]` for stable selectors
- Validate component structure via `[data-slot="..."]`
- Test token application (computed styles, not hardcoded colors)

**Example:** `frontend/e2e/design-system-lauf-b.spec.ts` (10 tests)

### Frontend Dependencies

**Key libraries:**
- **SvelteKit 2:** Svelte-Meta-Framework — Routing, Load-Funktionen + SSR
- **Svelte 5:** Runes-based reactivity
- **Tailwind CSS:** Utility-first styling
- **Leaflet (~1.9.4):** Interactive maps for waypoint editing (Issue #495)
  - Tile layer: OpenTopoMap (topographic tiles with contour lines)
  - Waypoint markers and polyline routing
  - Zoom control and bounds fitting
- **@types/leaflet:** TypeScript types for Leaflet
- **shadcn/svelte:** Pre-built accessible components (buttons, dialogs, etc.)
- **bits-ui:** Headless component library
- **@lucide/svelte:** Icon library
- **svelte-dnd-action:** Drag-and-drop utilities

### Build & Deployment

- **Build:** `npm run build` → static SvelteKit app (Node adapter)
- **Development:** `npm run dev` → local server (port 5173)
- **Production:** Systemd service `gregor-frontend.service` (port 5173)
- **Nginx Reverse-Proxy:** Routes `/` to SvelteKit frontend

### PWA (installierbar, Issue #2128, ADR-0061)

Das Frontend ist eine installierbare Progressive Web App:

- **Service Worker:** `frontend/src/service-worker.ts` — handgeführt (kein `vite-plugin-pwa`),
  fünf Speicherregeln (seit #2131 Regel 2 eingefügt): `/api/*` nie im Speicher, Positivliste
  vorgehaltener Ansichten (`/trips/[id]`, `/compare/[id]`) mit Stand-Kennzeichnung, übrige
  Seitenaufrufe (Navigations-Requests) nie abgelegt, Programmdateien (Build-Assets) aus dem
  Speicher, alles Übrige ohne Ablage. Details: ADR-0061 §3.
- **Update-Verhalten:** Der Download einer neuen Fassung passiert erst auf Antippen des
  Update-Hinweises (`frontend/src/lib/pwa/serviceWorkerUpdate.ts`), nicht schon beim Erkennen
  (PO-Entscheid Epic #2127 — kein ungefragtes Datenvolumen im Funkloch). Seit #2316 prüft das
  Modul aktiv statt nur beim zufälligen Neustart: bei Sichtbarwerden, `pageshow` und alle 30
  Minuten (nur solange die Seite sichtbar ist), gedrosselt auf höchstens eine echte Prüfung pro
  60 Sekunden; „Später" blendet den Hinweis bis zum nächsten Kaltstart aus. Ungespeicherte
  Änderungen auf `/trips/[id]`/`/compare/[id]` sichert vor dem Reload der geteilte Speicher-Wächter
  `frontend/src/lib/stores/ausstehendeSpeicherungSichern.ts` (ein Baustein für Trip und
  Ortsvergleich, Trip/Vergleich-Code-Teilung) — er hinterlässt beim Entladen zusätzlich einen
  reinen Kennungs-Merker (`geraetespeicher.ts`, `gz-nachladen`: `{typ, id}`, keine Werte).
  Räumen des Geräte-Speichers beim Abmelden: `frontend/src/lib/pwa/geraetespeicher.ts`.
  Seit #2317 wartet `serviceWorkerUpdate.ts` vor `SKIP_WAITING` außerdem eine noch ausstehende
  Speicherung der offenen Detailseite regulär ab (`stores/aktiveSpeicherung.ts`); schlägt sie fehl
  oder liegt ein Konflikt vor, bleibt die alte Fassung aktiv und die Reiter-Fehleranzeige stehen.
  Findet die neu geladene Seite den Kennungs-Merker vor, holt `stores/nachEntladenNachladen.ts`
  bis zu 6× im Abstand von 500 ms den Server-Stand nach und übernimmt ihn nur, wenn er sich
  unterscheidet und der Nutzer seither nichts geändert hat (Trip: ETag-Vergleich über
  `api.ts::getMitFassung`; Ortsvergleich: Inhalts-Fingerabdruck, da kein ETag existiert) — behebt
  das Zeitfenster, in dem eine neu geladene Seite trotz erfolgreicher `keepalive`-Speicherung noch
  den alten Stand zeigte. Details: `docs/specs/modules/speicherung_beim_neuladen.md`.
- **Rangfolge der Systemhinweise (2026-12-28, Issue #4147, Scheibe S0 von Epic #4120):** Am unteren
  Bildschirmrand erscheint nie mehr als ein Systemhinweis gleichzeitig. Reihenfolge: Neue Version
  (Update-Hinweis) → Installieren (iOS) → übrige Angebote (Passkey). Auf den Anlege-Seiten bleibt der
  Update-Hinweis zurückgehalten (#2316 AC-8), dann gilt der nächste Rang. Die Entscheidung trifft
  `frontend/src/lib/pwa/systemhinweisRang.ts` (`sichtbarerSystemhinweis`), `+layout.svelte` zeigt nur
  das Ergebnis. Grundlage: BED-02 in `docs/specs/modules/was_ist_neu.md`.
- **Offline-Seite:** `frontend/static/offline.html` — seit #2131 keine Sackgasse mehr, sondern
  eine Übersicht der offline vorgehaltenen Ansichten (Titel + Stand), Einstiegspunkt auch für den
  Homescreen-Start (`start_url: "/"`).
- **„Kein Netz“ und „Dienst gestört“ (Issue #4128, PWA-07, Spec `docs/specs/modules/pwa_dienst_gestoert.md`):**
  Zwei getrennte Zustände. Ohne Netz des Geräts zeigt `offline.html` „Kein Netz“ (DE/EN nach
  Gerätesprache). Antwortet der Server mit Status ≥ 500, legt der Service Worker nichts ab und liefert
  `frontend/static/stoerung.html` („Dienst gestört“, Status 503, `cache-control: no-store`). Die Seite
  fragt `/api/health` alle 15 s ab (10 s Zeitgrenze) und lädt erst bei einer 2xx-Antwort neu. Bei
  Trip-/Vergleichsansichten hat ein abgelegter Stand Vorrang. Die Weiche liegt in
  `frontend/src/lib/pwa/stoerung.ts` (`istDienstStoerung`, `antwortWahl`); die App-interne Fehlerseite
  `frontend/src/routes/+error.svelte` zeigt bei Status ≥ 500 denselben Text aus dem Katalog
  `messages/{de,en}/fehler.json`. ADR-0061 bleibt gültig.
- **Fonts:** lokal ausgeliefert statt über Google Fonts geladen (kein externer Ladepfad mehr).
- **Icon:** maskable Symbol für die Installation.

Details, Speicherregeln im Volltext und die 24 Acceptance Criteria: `docs/specs/modules/pwa_installierbar_offline_start.md`,
aktive Update-Erkennung und geteilter Speicher-Wächter: `docs/specs/modules/pwa_update_erkennung.md`,
Bauform-Entscheidung: `docs/adr/0061-pwa-service-worker-bauform.md`.

**Offline-Ansicht mit Stand-Kennzeichnung (Issue #2131, Scheibe 4 zu Epic #2127):** Trip- und
Ortsvergleichs-Ansicht (`/trips/[id]`, `/compare/[id]`) bleiben ohne Netz aus dem Gerätespeicher
sichtbar — mit allen anderen Routen ausdrücklich **nicht**:

- **Ablage-Positivliste statt Feldfilter:** nur `/trips/[id]` und `/compare/[id]` (Seitenantwort
  **und** `__data.json` für die clientseitige Navigation) werden abgelegt. Startseite/Cockpit
  (`/`), `/archiv` sowie `/api/cockpit/status` und `/api/archive/stats` sind dauerhaft
  ausgeschlossen, weil sie Alarm-Historie zeigen — ein veralteter Alarmstand wäre gefährlicher als
  gar keiner.
- **Stand-Kennzeichnung im Byte-Strom:** Der Worker schreibt die Stand-Zeile („Stand: TT.MM.,
  HH:MM — offline, aus dem Gerätespeicher") beim Ablegen in die Antwortkopie ein, nicht erst
  client-seitig beim Anzeigen — es gibt kein Zeitfenster mit ungekennzeichnet sichtbarem Altstand.
- **Zweiter Cache-Bucket, mandantengetrennt:** `gz-daten-<mandanten-hash>` neben dem
  Programm-Cache `gz-${version}` aus #2128; die Kennung kommt über einen Antwort-Header aus
  `frontend/src/hooks.server.ts`, fail-closed (fehlt der Header, wird nicht abgelegt). Fester
  Obergrenzen-Bestand mit Ältestes-zuerst-Verdrängung; Nutzerwechsel auf demselben Gerät räumt den
  Bucket des vorherigen Nutzers beim ersten Online-Abruf des neuen.
- **Schreib-Sperre statt Ausblenden:** Bearbeitungs- und Speichern-Elemente bleiben sichtbar, sind
  aber gesperrt und tragen eine sichtbare Begründung (`OfflineSperre.svelte`, `offlineGate.ts`,
  Vorbild `premiumSmsAlarmGate.ts`) — sowohl bei aus dem Speicher gezeigten Ansichten als auch bei
  Netzverlust während einer live geladenen Sitzung (`frontend/src/lib/stores/verbindung.svelte.ts`).
  Zentrales Zeitlimit in `send()` (`frontend/src/lib/api.ts`, Issue #2361): abgelaufenes Limit = `TimeoutError` und Store „offline"; bei „offline" entsperrt eine Verbindungs-Probe (`GET /api/health`, alle 15 s, nur bei sichtbarer Seite) wieder. Spec: `docs/specs/modules/fix_2361_abruf_zeitlimit.md`.
- Programm-Update lässt den Inhalts-Bucket unangetastet; Abmelden über beide bekannten Wege leert
  ihn vollständig mit.

Details, Entscheidungsbegründung (Positivliste, Header-Ablauf, Verdrängung, Sperr-Design) und die
18 Acceptance Criteria: `docs/specs/modules/pwa_offline_ansicht_letzter_stand.md`.

### Anlege- und Bearbeitungs-Editoren (Wizards abgeschafft)

Die früheren Multi-Step-Wizards (Trip-Wizard Epic #136, Compare-Wizard Epic #438)
wurden ersatzlos entfernt (#622, Epic #1273/#1301; Absicherung:
`shared/__tests__/legacy_wizard_removed.test.ts`). Heute gilt das geteilte
Editor-Muster (PO-Invariante, CLAUDE.md „Trip/Ortsvergleich-Code-Teilung“):

- **Anlegen:** `/trips/new` → `trip-new/TripNewEditor.svelte`; `/compare/new` →
  `compare-new/CompareNewEditor.svelte` — progressive Tab-Anlege-Seiten aus den
  geteilten Tab-Organismen (`shared/`, `context="route"|"vergleich"`), Auto-Save.
- **„Mit Standardwerten speichern“ (#2521 S3, 2026-10-17):** Beide Anlege-Seiten haben den
  geteilten Knopf `shared/StandardwerteSpeichernKnopf.svelte`. Er speichert ohne Durchklicken
  aller Reiter mit denselben Werten, die das Durchklicken ergäbe. Aktiv wird er über das Gate
  `canFinishMitStandardwerten` (`shared/anlegeLockEngine.ts`): Trip = Name, Startdatum und alle
  Etappen mit GPX; Vergleich = Name + mindestens 1 Ort (#3587, ADR-0107 Nr. 1); jeweils erst, wenn der Metrik-Katalog
  geladen ist. Vorbelegung: `ergaenzeStandardwerteReportConfig` (`trip-new/tripNewLogic.ts`)
  bzw. `belegeWertebereicheVor` (`compare-new/CompareNewEditor.svelte`).
  Größen neuer Orte (#3976, 2026-12-25): ohne Besuch des Reiters Wetter sendet der Knopf ausdrücklich
  die Auswahl der Vorlage (`vergleichVorlagenNutzlast`, `shared/wetter-tab/wetterTabLaden.ts`); scheitert
  das Laden, wird nichts angelegt. Eine Kopie ohne gespeicherte Auswahl behält „alle Größen“.
- **Hilfeseite `/hilfe` (#2521 S3):** Abschnitte Briefing, Alarme, vier Kanäle
  (E-Mail/Telegram/SMS/Premium-SMS) und Antwort-Befehle; nur eingeloggt. Erreichbar über
  Sidebar, Konto-Sheet und Startklar-Checkliste. Die Befehlsliste wird durch
  `tests/test_hilfe_befehle_drift.py` gegen die Python-Befehle abgesichert.
  Spec: `docs/specs/modules/onboarding_standardwerte_hilfe.md`.
- **Bearbeiten:** Detail-Hub mit `?tab=`-Navigation (`trip-detail/` bzw.
  `compare/CompareTabs.svelte`/`CompareDetail.svelte`).
- **Hub-Kopf (#2284 S1, Epic #2345 Etappe P2):** `shared/subscription-header/SubscriptionHeader.svelte`
  ist der geteilte Kopf-Baustein des Detail-Hubs. Name/Region/Profil sind inline editierbar;
  gesteuert wird er ausschließlich über Props (kein Kontext-Zweig im Markup, kein API-Import),
  ein Markup für Desktop und Mobil. Snippet-Slots: `eyebrow`, `badges`, `meta`, `actions`.
  Gespeichert wird über den Prop `onSaveField(field, value, schliessen)`, der drei Ausgänge
  meldet: übernommen, Konflikt (HTTP 412) oder Fehler. Der Vergleich-Hub
  (`routes/compare/[id]/+page.svelte`) nutzt ihn bereits (doppelter Desktop-/Mobil-Kopf entfällt;
  Orte-Anzahl mit `compare-hub-orte-anzahl-desktop`/`-mobil`). Seit S2 nutzt ihn auch der Trip-Hub:
  `TripHeader.svelte` ist nur noch Hülle (Status-/Meta-Zeile, Mobil-Kacheln) und mountet den Baustein
  mit `titleTestid="trip-detail-h1"`, Snippet `namePrefix` (Shortcode) und Eyebrow nur Datumsbereich.
  Die Aktivitäts-Kacheln im Kopf sind seit #3196 (ADR-0108) entfallen; das Tempo (Fortbewegung und
  Grundtempo) steht im Etappen-Reiter (`shared/TempoKarte.svelte`). Konflikt-Schlüssel `kopf-name`/`kopf-region`/`kopf-profil`.
  Trip-Speicherweg: `speichereKopfFeld` in `shared/tripSpeicherung.ts` (412 ⇒ Konfliktbehandlung).
  Titelgröße (v1.3): mobil in beiden Hubs 20 px einzeilig mit Ellipsis; Desktop über Prop `titleSize`
  (Trip 38 px, Vergleich 30 px). Etappenliste mobil nicht tiefer als vorher (≤474 px).
  Region leer wird als „—" gezeigt. Specs: `docs/specs/modules/feat_2284_s1_subscription_header.md`,
  `docs/specs/modules/feat_2284_s2_trip_kopf.md`.
  **Abgelöst durch #2837 S1 (ADR-0110, 2026-11-06):** Der Kopf beider Hubs ist jetzt der Baustein
  `shared/hub-kopf/HubKopf.svelte` (`context="route"|"vergleich"`). Der Sende-Knopf sitzt in der obersten
  Leiste rechts (Ink; Vergleich-Entwurf: „Setup abschließen", Trip-Entwurf und archiviert: gesperrt).
  Breadcrumb „Trips / Name" bzw. „Orte / Name" (kein „Hub"-Krümel, mobil Zurück-Pfeil). Status als Badge
  in der Titelzeile (keine eigene Statuszeile). Kebab mobil vertikal (`SubscriptionKebab`).
  **Scheibe c2 (#2913, 2026-11-13, Spec `docs/specs/modules/feat_2913_c2_seitenkopf.md`):** Kopf nach
  Mockup Fassung 3 (seit 2026-11-17 Fassung 4). Der Sende-Knopf heißt „Test schicken ▾“ (Beschriftung per Prop `sendLabel`; das
  Menü dazu seit #3440, siehe Aktionsmodell unten; Eintrag „Test-Alarm“ seit #3441: `POST /api/briefings/{id}/test-alert?kind=route|vergleich` schickt einen Beispiel-Alarm mit [TEST]-Kennung an alle bedienbaren Alarm-Kanäle, ohne Alarm-Zustand zu schreiben, Kontingent `manueller_abruf`, Spec `docs/specs/modules/feat_3441_test_alarm.md`). In der Leiste steht das Kebab „Weitere Aktionen“ links vom Knopf (Reihenfolge nach Mockup). Eyebrow „Trip · Region" bzw. „Orte · Region" und Meta-Zeile („Datum · N Etappen ·
  km · ↑m" bzw. „N Orte · Briefing HH:MM", seit #3438 ohne „Vergleichstabelle") sind reiner Text (Props `eyebrowText`,
  `metaTeile`). Seit #3438 (2026-11-28, Spec `docs/specs/modules/fix_3438_wetter_ganzseite.md`) gibt es keine eigene Regionszeile unter dem Titel mehr: Der Region-Stift sitzt an der Eyebrow-Zeile, der Name-Stift am Titel. Im Entwurf steht neben der Status-Pill ein Akzent-Knopf „Aktivieren" (`onAktivieren`, seit #3443,
  2026-11-27; ein `<button>`, kein Link mehr). Der Klick schreibt nichts: Er nennt, was fehlt (Trip: Datum an den
  Etappen; Vergleich: Name und/oder Orte), und öffnet die Stelle (Trip Reiter Etappen, Vergleich Reiter Orte; fehlt
  nur der Name, keine Navigation). Wechselt der Entwurf danach auf aktiv, zeigt der Kopf „Aktiviert. Das erste
  Briefing kommt {wann}." (Modell `shared/entwurfAktivieren.ts`, Wechsel `shared/aktivierungsWechsel.svelte.ts`;
  Spec `docs/specs/modules/feat_3443_entwurf_aktivieren.md`). Reiter-Zähler „Etappen (N)" / „Orte (N)" über
  den Badge der `MTabBar`.
- **Persistenz:** `/api/trips` bzw. `/api/compare/presets` (nicht
  `/api/subscriptions` — entfernt, 404).

**Key Data Structures:**
- `ActivityProfile` — Enum type for activity categories (WINTERSPORT, ALPINE_TOURING, SUMMER_TREKKING, ALLGEMEIN)
- `MetricDef` — Descriptor for a weather metric (label, unit, range, input kind)
- `IdealRange` — Min/max thresholds for a metric (numeric or enum)
- `PROFILE_METRICS_WITH_SCALES` — Metric definitions indexed by profile
- `IDEAL_DEFAULTS` — Default ranges per profile (populated on first render)

### Aktionsmodell für Trips und Ortsvergleiche (Issue #2278, 2026-10-18)

Ein gemeinsames Aktionsmodell für Liste, Detail-Hub und Mobil (Spec: `docs/specs/modules/feat_2278_aktionsmodell.md`).

- **Tabelle:** `shared/subscriptionActions.ts` leitet die Aktionen aus Art (Trip/Ortsvergleich) × Status × Fläche (Liste/Hub/Mobil) ab.
- **Ausführung:** `shared/subscriptionExec.ts` (Adapter); Pausieren/Fortsetzen per Read-Modify-Write.
- **Senden in den Listen (`/trips`, `/compare`):** nur nach Bestätigung im `SendConfirmDialog`. Er zeigt das Versandziel, sperrt ohne zustellbaren Kanal; Morgen/Abend gibt es nur beim Trip (Default Morgen). Das Profil lädt `lib/server/profileLoader.ts` serverseitig aus der Session, ohne Default-Fallback.
- **Senden im Hub (#3440, 2026-11-27):** „Test schicken ▾“ öffnet das Menü `molecules/TestSchickenMenue.svelte` (ein Baustein für Trip und Orte, `context="route"|"vergleich"`; Desktop Dropdown, ≤899 px Sheet). Der Dialog entfällt dort. Zeilen je Kanal (E-Mail, Telegram, SMS, Premium-SMS) mit Ziel bzw. Sperrgrund aus `kanalStatus` (Zeilenmodell `testSchickenModell.ts`), Trip zusätzlich Segment Morgen/Abend, unten „Alle eingerichteten Kanäle“. Ein Klick auf eine Kanalzeile sendet an genau diesen Kanal (`channel`-Parameter, siehe `api_contract.md` §10.1), ohne Bestätigungsschritt. Rückmeldung 5 s (`test-schicken-ok` / `test-schicken-fehler`) in beiden Hubs gleich. Spec: `docs/specs/modules/feat_3440_test_schicken_menue.md`; Fortschreibung der Dialog-ACs in `feat_2278_aktionsmodell.md`.
- **Hub:** Lebenszyklus-Kebab (Pausieren/Fortsetzen, Archivieren/Reaktivieren, Löschen mit Bestätigung); „Senden" ist der Primärknopf (seit #2837/ADR-0110 in der obersten Leiste rechts, Ink).
  Im Entwurf (#3443, 2026-11-27) steht „Aktivieren" als erster Eintrag vor „Löschen …" (Aktion `activate`, ohne Rückfrage); Kopf-Knopf und Kebab rufen dieselbe Seitenfunktion. Die Listen (`/trips`, `/compare`) behalten im Entwurf „Einrichtung fortsetzen" und „Löschen". Spec: `docs/specs/modules/feat_3443_entwurf_aktivieren.md`.
- **Gemeinsame Bausteine:** `SubscriptionCard`, `SubscriptionActionSheet`, `SubscriptionKebab`, `StatusFilterPills`.
- **Entfallen:** `CompareTile`, `MCompareActionSheet`, `ReportConfigDialog`, `TestReportDialog`, `tripListSend`. Alarme und Wetter-Metriken liegen auf den Editor-Reitern. Die Startseiten-Kachel hat nur „Bearbeiten"; archivierte Trips verschwinden aus der Liste.
- **Wächter:** Ein Kern-Test übersetzt jede `.svelte`-Datei unter `frontend/src` mit dem Svelte-Compiler und parst das JS (fängt Build-Brüche, die `svelte-check` nicht sieht).

---

## Integration Points

### Backend ↔ Frontend

**REST API Contracts:**

*Authentication:*
- `/api/auth/register`, `/api/auth/login`, `/api/auth/logout` — Password-based auth
- `/api/auth/passkey/register/begin|finish` — WebAuthn passkey registration (Issue #450)
- `/api/auth/passkey/login/begin|finish` — WebAuthn passkey login (Identifier-First)
- `/api/auth/passkey/discoverable/begin|finish` — WebAuthn passkey login (Conditional UI, login without username) (Issue #467)
- `/api/auth/passkey/credentials/{id}` — Passkey management (delete)
- `/api/auth/google/init|callback` — Google OAuth (Issue #425, feature-gated)
- `/api/auth/magic-link`, `/api/auth/magic-link/verify` — Magic Link OTP (Issue #449)
- `/api/auth/profile` — User profile + passkey list

*Data:*
| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/trips` | GET/POST | Trip CRUD |
| `/api/trips/{id}` | GET/PUT/DELETE | Individual trip |
| `/api/trips/{id}/stages` | GET/POST | Stage management |
| `/api/trips/{id}/briefing-history` | GET | Briefing delivery log for archived trip (Issue #559); Alias of `/api/briefings/{id}/briefing-history?kind=route` (kind-neutral, trip + comparison, #2281) |
| `/api/locations` | GET/POST | Location library (for compare) |
| `/api/compare/presets` | GET/POST | Compare-Presets (Orts-Vergleich) |
| `/api/compare/presets/{id}` | GET/PUT/DELETE | Einzelnes Compare-Preset (`PATCH …/state`, `POST …/send`) |
| `/api/briefings/{id}/alert-preview?kind=route\|vergleich` | POST | Alarm-Vorschau Trip und Ortsvergleich (#2283); seit #3458 ohne Oberflächen-Knopf, nur noch Prüfwerkzeug |
| `/api/briefings` | GET | Briefing-Subscriptions (Trip-Briefing-Abos, ADR-0023) |
| `/api/preview/{id}/sms` | GET | SMS-Kurzform-Vorschau (demo mode optional); email/telegram/compare entfallen (#1743), `/signal` entfernt (#2283) |
| `/api/account` | GET/PUT | User account |
| `/api/scheduler/status` | GET | Job status monitoring |

**Abo-Objekte:** getrennte Domänenobjekte statt einer `subscription`-Abstraktion
mit `type`-Feld — Compare-Presets und Briefing-Subscriptions (ADR-0023).
Feld-Definitionen: `internal/model/` und `docs/reference/api_contract.md` Sektion 10.

**Format:** JSON, standard HTTP methods (GET, POST, PUT, DELETE)

**Auth:** Session cookies (format: `<userId>.<sessionId>.<timestamp>.<hmacSig>`, set by Login or Passkey endpoints, gültig bis Abmeldung — Details ADR-0060)

### Frontend → Channels

Frontend **does not** directly call E-Mail/SMS channels. Instead:
- User configures subscriptions in `/account`
- Go-Cron (`internal/scheduler/`) triggers, Python-Core (`/api/scheduler/*`) decides due-ness and sends
- Frontend displays subscription status + last-send timestamps

---

## Monitoring & Observability

- **Frontend Errors:** Client-side error logging (future: Sentry)
- **Backend Metrics:** BetterStack heartbeats for jobs (morning/evening reports, trip alerts, compare subscriptions)
- **Health Checks:** `/api/health` (backend), `/` (frontend)
- **Scheduler Status:** `/api/scheduler/status` shows per-job status + per-user aggregates (since #2149 Scheibe A: `users{total, failing, partial}` pro Fan-out-Job; `last_run.error` trägt keine Nutzerkennung mehr); Zustandsdatei `scheduler_user_state.json` unter `store.DataDir` persistiert `(jobID, userID)`-Paare mit letztem Lauf, Status, Fehler und Zähler für Fehler-/Teilerfolgs-Folgen

**Compare-Specific:**
- Frontend validiert die Editor-Tabs vor dem Speichern (Schreib-Gate, s. Save-Strategien)
- Backend accepts any `display_config` (opaque, no schema enforcement)
- No server-side validation of `ideal_ranges` values yet (future enhancement)

See `~/.claude/CLAUDE.md` → Monitoring for details.

---

## Feature Documentation

- **Epic #134 (Trip Cockpit Dashboard):** `docs/features/epic-134-cockpit-dashboard.md`
- **Epic #1033 (Amtliche Alerts im Orts-Vergleich):** `docs/features/epic-1033-compare-official-alerts.md` — additives `src/services/official_alerts/`-Modul (Slices 1, 2, 5 implementiert), Registry-Pattern analog Provider-Adapter, Fail-soft-Garantie, pro Orts-Vergleich ein-/ausschaltbar (Slice 5)
- **Epic #1073 (Amtliche Alerts AT/IT + querschnittliche Nutzung):** `docs/features/epic-1073-alerts-at-it.md` — Slice 1 (#1085, implementiert): `GeoSphereWarnSource` (AT), erste Nicht-FR-Quelle im Registry, auth-frei, koordinatenbasiert, `warnstufeid`→`level`-Mapping; Slice 3 (#1087, implementiert): amtliche Warnungen jetzt auch in Trip-Briefings, gemeinsame Renderer-Komponente `src/output/renderers/alert/official_alerts.py` (Compare + Trip, keine Kopie), Trip-Toggle `official_alerts_enabled`
- **Issue #1681 (Amtliche Alerts Deutschland):** `docs/specs/modules/feat_1681_meteoalarm_de.md` — `MeteoAlarmFeedSource("DE")` im selben Registry (registriert nach AT, vor DPC), kontingentfreier MeteoAlarm-Feed statt EDR-Index; Punkt→Warngebiet über eingecheckte DWD-Kreisgeometrie (`src/services/official_alerts/data/dwd_warngebiete_kreise.json`, 402 Kreise, Loader `dwd_zones.py`); neues generisches Signal `warn_egress.mark_not_covered()` (base.py) verhindert, dass „nicht zuständig"-Antworten anderer Quellen einen Ausfall der eigentlich zuständigen Quelle kompensieren
- **Epic #1127 (Cross-Provider-Fallback bei Open-Meteo-Total-Ausfall):** `docs/features/epic-1127-cross-provider-fallback.md` — zweite Redundanz-Stufe nach dem Intra-Open-Meteo-Modell-Fallback (#1115, ADR-0018): greift nur, wenn Open-Meteo als Verteiler komplett ausfällt. Slice 0 (#1141, implementiert): Routing-Unterbau `src/providers/region_routing.py` (Land/Alpen-Rechtecke AT/DE/FR) + Stub-Direktprovider `src/providers/regional_stubs.py`, Einhängepunkt `src/providers/openmeteo.py:864`, neuer `fallback_reason="cross_provider_total_outage"`; Slice AT (#1142, implementiert): `GeoSphereDirectProvider` ersetzt `at_direct`-Stub; FR/DE (#1143/#1144) offen
- **Design System:** `docs/design-system/` (CHARTER, COMPONENTS, TOKENS, SCREENS)
- **API Contract:** `docs/reference/api_contract.md`

---

## Related Issues

- **#559:** Archive page completion — Briefing-Verlauf modal, Template copy, Event summary ✓
- **#440–#443:** Compare Wizard ✓ (historisch — Wizard-System inzwischen durch progressive Editoren ersetzt, s. o.)
- **#134:** Trip Cockpit Dashboard ✓
- **#136:** Trip Wizard ✓ (historisch — ersetzt durch TripNewEditor, #622)
- **#133:** Design System (Atoms + Tokens) ✓