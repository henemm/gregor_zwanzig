---
entity_id: fix_3064_briefing_typ_de
type: bugfix
created: 2026-11-29
updated: 2026-11-29
status: draft
issue: 3064
workflow: fix-3064-briefing-typ-de
tags: [i18n, inbound, servicefehler, epic-3047]
---

# Mini-Spec: Briefing-Art in Befehlsantwort und Servicefehler-Mail in Nutzersprache (#3064)

## Approval

- [ ] Approved

## Was ändert sich

- Antwort auf den Befehl „Report auslösen“ (`_report_reply_body` in `src/services/trip_command_processor.py`):
  Die Briefing-Art kommt aus dem geteilten Helfer `briefing_typ` (`src/output/renderers/briefing_typ.py`)
  statt aus `report_type.title()`. Sprache = dieselbe wie der restliche Antworttext (`_m`: Kurzform-Kanal → en, sonst Kontosprache).
- Deutsche Katalogtexte `inbound.antwort.report.*` (`src/i18n/messages/de/inbound.json`): „{typ} Report …“ wird zu
  „{typ}-Report …“, damit „Abend-Report wird jetzt gesendet.“ grammatisch stimmt. Englisch bleibt unverändert.
- Servicefehler-Mail (`build_service_error_email_html` in `src/services/notification_service.py`): Zeile „Report:“
  zeigt die Briefing-Art über `briefing_typ(report_type, lang)`.

## Was darf sich nicht ändern

- Englische Texte („Evening report is being sent now.“) bleiben wortgleich.
- Protokoll-Token (Befehlswörter `morning`/`evening` in `typ_text`) werden nicht übersetzt (ADR-0104).
- Unbekannte Report-Typen fallen weiter auf `report_type.title()` zurück (Verhalten des Helfers).
- Kanäle: betroffen ist nur der Antworttext auf Befehle (alle Antwortkanäle teilen `_report_reply_body`) und die
  Servicefehler-Mail; Briefing- und Alarm-Inhalte der vier Kanäle bleiben unberührt.

## Acceptance Criteria

**AC-1:** Given ein deutscher Nutzer (language=de) auf einem Langform-Kanal, When er per Befehl einen Abend-Report auslöst und der Versand gelingt, Then lautet die Antwort „Abend-Report wird jetzt gesendet.“ und enthält kein „Evening“.

**AC-2:** Given ein deutscher Nutzer, When der ausgelöste Morgen-Report nicht gesendet werden kann (z. B. keine Etappe), Then beginnt die Antwort mit „Morgen-Report nicht gesendet:“.

**AC-3:** Given ein englischer Nutzer, When er einen Abend-Report auslöst, Then lautet die Antwort unverändert „Evening report is being sent now.“

**AC-4:** Given ein Trip eines deutschen Nutzers mit Anbieterfehlern, When die Servicefehler-Mail mit lang=de für report_type „evening“ erzeugt wird, Then zeigt die Zeile „Report:“ den Wert „Abend“ und nicht „Evening“; mit lang=en zeigt sie „Evening“.

## Inline-Test (wird während Implementierung geschrieben)

- [ ] Test für AC-1..AC-3 über den echten `TripCommandProcessor._report_reply_body` (de/en)
- [ ] Test für AC-4 über `build_service_error_email_html` (de/en)
