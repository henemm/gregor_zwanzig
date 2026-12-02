---
entity_id: fix-3590-ziel-wort-en
type: module
created: 2026-11-30
updated: 2026-11-30
status: draft
version: "1.0"
tags: [i18n, telegram, fast-track]
---

# Mini-Spec: Etappenziel heißt auf Englisch überall „Destination“ (#3590)

## Approval

- [ ] Approved

## Was ändert sich

- In der englischen Telegram-Trip-Nachricht heißt die Ziel-Etappe in der Etappentabelle künftig
  „Destination“ statt „Finish“ (Katalogeintrag `telegram.segment.ziel` in
  `src/i18n/messages/en/telegram.json`).
- Damit trägt dasselbe Ding in der ganzen englischen Nachricht ein Wort: Warnung/Alarm
  (`alarm.segment.ziel` = „Destination“), Mail („Weather at destination“) und Telegram-Tabelle.
- Wahl „Destination“ (Formatfrage, vom PO delegiert): Mail und Alarme nutzen das Wort bereits,
  so ändert sich nur eine Stelle.

## Was darf sich nicht ändern

- Deutsche Texte bleiben „Ziel“.
- Andere Kanäle (E-Mail, SMS, Premium-SMS) bleiben unverändert; SMS/Premium-SMS nutzen
  Protokoll-Kürzel, die nie übersetzt werden.
- Interne Kennung der Ziel-Etappe (`"Ziel"`) bleibt unverändert.

## Kanäle

E-Mail und Alarme (alle Kanäle) sagen bereits „destination“; Telegram-Briefing wird angeglichen.
SMS und Premium-SMS tragen kein ausgeschriebenes Wort für das Ziel.

## Acceptance Criteria

**AC-1:** Given ein Nutzer mit Konto-Sprache Englisch und ein Trip-Briefing mit Ziel-Etappe, When die Telegram-Nachricht gerendert wird, Then steht in der Etappentabelle „Destination · …“ und das Wort „Finish“ kommt nirgends in der Nachricht vor.

**AC-2:** Given dieselbe englische Nachricht mit amtlicher Warnung am Ziel, When Warnung und Tabelle verglichen werden, Then nennen beide das Etappenziel mit demselben Wort („Destination“).

**AC-3:** Given ein Nutzer mit Konto-Sprache Deutsch, When dieselbe Nachricht gerendert wird, Then heißt das Etappenziel unverändert „Ziel“.

## Inline-Test

- [ ] Test im echten Renderer (`build_texts(lang="en")`, Golden-Fixture): „Destination · 8.4–14.2 km“ vorhanden, „Finish“ fehlt, Warnung und Tabelle nutzen dasselbe Wort; Deutsch unverändert.
