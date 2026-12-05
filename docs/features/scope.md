# Gregor Zwanzig – Scope & Vision

> Stand: 2026-07-21 (Doku-Audit #1341), 2026-08-10 (Issue #1676 S2a — Premium-SMS
> ergänzt), Kanal-Reichweite 2026-10-21 nachgezogen. Ersetzt die MVP-/CLI-Ära-Fassung (Git-Historie). Offene Arbeit steht
> ausschließlich in GitHub Issues.

## Produkt

Wetter-Risiko-Briefings für Weitwanderungen und Orts-Vergleiche — als
Multi-User-Webprodukt (SvelteKit-Frontend) mit automatischem Versand über
E-Mail, Telegram und SMS (seven.io), seit Issue #1676 S2a zusätzlich
Premium-SMS (Garmin inReach, ADR-0049) — heute (Stand 2026-10-21) als Versandkanal im
Trip-Briefing (#1676 S2a) **und** im Ortsvergleich-Briefing (#2275), als Alarm-Kanal in beiden
Flächen für alle Alarmarten (#1701, #1745, #1752). Die frühere Einschränkung „ausschließlich
fürs Trip-Briefing" galt nur für S2a. Alle vier Kanäle sind gleichrangig (CLAUDE.md).
Signal wurde entfernt (#610).

## Nutzer & Kontext

- Mehrtägige Treks (z. B. GR20): eingeschränkte Konnektivität, kurze Kanäle,
  Entscheidung unter Zeitdruck.
- Orte: Vor-Ort-Urlauber, die täglich das Wetter an einem oder mehreren Orten
  sehen wollen und selbst entscheiden, wohin der Tagesausflug geht (keine
  Rangfolge, ADR-0107).
- Es gibt derzeit keine aktiven Produktiv-User außer dem PO — Datenmigrationen
  bleiben trotzdem Pflicht (Bestandsdaten erhalten).

## Kern-Erkenntnis (unverändert gültig)

Gregor Zwanzig differenziert sich nicht durch MEHR Daten, sondern durch **die
richtige Information im richtigen Moment über den richtigen Kanal**: kompakt
(30 Sekunden reichen), asynchron (Reports kommen zum User), Low-Connectivity-
tauglich, unterwegs steuerbar (Inbound-Kommandos), kontextbezogen (Profil).

## Was das Produkt heute leistet

- **Trip-Briefings:** Abend-/Morgen-Briefings pro Etappe (E-Mail full/compact,
  Telegram-Bubbles, SMS ≤160 Zeichen, seit #1676 S2a zusätzlich Premium-SMS
  für Garmin-inReach-Nutzer mit Premium-Tier; Kanal-Schalter für Briefing und Alarme im
  Reiter Zustellung, ADR-0109), Zeitpläne pro Nutzer.
- **Orte:** Briefing ab einem Ort (1..n Orte, ADR-0107), Tabelle „Übersicht“
  mit Orten als Spalten, ohne Rangfolge, Profil-Ampel wie beim Trip, eigenes
  Mail-Template, Zeitplan-Versand.
- **Alerts als Abweichungs-Wächter:** Nowcast/aktueller Forecast vs. letztes
  Briefing (Deviation-Engine), Radar-Nowcast, amtliche Warnungen (FR/AT/IT/DE,
  DE seit #1681 über den MeteoAlarm-Feed) — für Trips und Orts-Vergleiche.
- **Steuerung unterwegs:** Inbound-Kommandos per E-Mail/Telegram (Umplanung,
  Zoom), Webhook-basierter Telegram-Bot.
- **Planungs-Frontend:** Trip- und Orte-Verwaltung, progressive Anlege-Editoren,
  Testversand je Kanal („Test schicken“, #3440; die frühere Vorschau ist
  entfallen). Das Frontend ist Planungswerkzeug — KEIN
  Live-Wetter-Portal.

## Nicht-Ziele (weiterhin gültig)

- Keine eigene meteorologische Modellierung (Provider: Open-Meteo + Fallbacks,
  siehe `docs/reference/decision_matrix.md`).
- Keine paternalistischen Empfehlungen (Go/No-Go) — der User entscheidet.
- Kein Trip-Sharing, kein Wetter-Tagebuch, kein Live-Wetter-Dashboard.

## Qualitätskriterien

- TDD mit Zwei-Schichten-Testpolitik (Kern deterministisch, Live-E2E gegen
  Staging), kleine Commits, Staging-Verifikation vor Prod-Deploy, klarer
  Rollback-Pfad. Details: CLAUDE.md + `docs/reference/operations_playbook.md`.
