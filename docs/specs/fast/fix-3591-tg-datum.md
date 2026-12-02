---
entity_id: fix_3591_tg_datum
type: fast
created: 2026-12-01
status: draft
---

# Mini-Spec: Telegram-Trip-Kopf schreibt das Datum in der Kontosprache (#3591)

**Issue #3591** (Epic #3047). Die englische Telegram-Trip-Nachricht zeigt im Kopf
`Morning 29.10.2026`, die Orte-Nachricht dagegen `29 Oct 2026`. Ursache:
`src/output/renderers/narrow.py:891` formatiert das Kopfdatum fest mit
`%d.%m.%Y` statt über die geteilte Datumsfunktion `fmt_date_numeric`
(`src/i18n/format.py:59`), die der Ortsvergleich schon nutzt.

## Was ändert sich
- Der Kopf der Telegram-Trip-Nachricht formatiert das Datum (Ortszeit des
  ersten Segments, wie bisher, Bug #397) mit `fmt_date_numeric(…, lang)`:
  Englisch `29 Oct 2026`, Deutsch unverändert `29.10.2026`.
- Golden-Datei der englischen Telegram-Ausgabe wird auf `Morning 29 Oct 2026`
  nachgezogen.

## Was darf sich nicht ändern
- Deutsche Ausgabe bleibt `Morgen 29.10.2026` (alle deutschen Golden-Dateien
  unverändert).
- Kopfdatum bleibt in Ortszeit (Bug #397).
- Andere Kanäle (Mail, SMS, Premium-SMS) sind nicht betroffen.

## Tech-Lead-Entscheidung zur Warnzeile (Formatfrage, nicht PO-pflichtig)

Das Issue zählt die Warnzeile `Thu 29 Oct` als dritte Schreibweise. Sie ist aber
schon englisch; sie ist die Kurzform mit Wochentag und ohne Jahr, das genaue
Gegenstück der deutschen Warnzeile `Do 29.10.` (beide aus `fmt_date`,
`src/i18n/format.py:43`). Die Sprach-Inkonsistenz, die das Issue meint
(deutsches Zahlenformat in englischer Nachricht), steckt allein im Trip-Kopf.
Ein Jahr in der Warnzeile wäre auf dem kleinen Bildschirm nur Ballast, die
Wochentags-Kurzform ist in beiden Sprachen gewollt. Entscheidung: Warnzeile
bleibt unverändert. Nach dieser Änderung gibt es in englischen Nachrichten nur
noch englische Datumsformen: lang `29 Oct 2026` (Kopf Trip und Orte), kurz
`Thu 29 Oct` (Warnzeile). Festgehalten im Issue #3591.

## Acceptance Criteria

**AC-1:** Given ein Nutzer mit Kontosprache Englisch und ein Trip mit erstem
Segment am 29.10.2026 / When das Telegram-Briefing erzeugt wird / Then lautet die
Kopfzeile `Morning 29 Oct 2026` (kein `29.10.2026` mehr in der englischen Nachricht).

**AC-2:** Given ein Nutzer mit Kontosprache Deutsch und derselbe Trip / When das
Telegram-Briefing erzeugt wird / Then lautet die Kopfzeile unverändert
`Morgen 29.10.2026`.

**AC-3:** Given ein Segmentstart kurz vor Mitternacht UTC, der in Ortszeit schon
auf den Folgetag fällt / When der englische Kopf erzeugt wird / Then zeigt er das
Datum des Folgetags (Ortszeit), nicht das UTC-Datum.

## Inline-Test (wird während Implementierung geschrieben)
- [ ] Englischer Kopf `29 Oct 2026` über die echte Render-Funktion (Golden
      `tests/golden/telegram_briefing/briefing_normalstil.en.txt`)
- [ ] Deutscher Kopf unverändert (bestehende deutsche Golden-Dateien)
- [ ] Ortszeit-Grenzfall für den englischen Kopf
