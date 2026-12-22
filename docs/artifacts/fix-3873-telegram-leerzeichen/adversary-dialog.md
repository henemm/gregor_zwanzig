# Adversary Dialog — fix-3873-telegram-leerzeichen
Spec: docs/specs/modules/fix_3873_telegram_ausblick_leerzeichen.md
Datum: 2026-12-16 17:15

## Checkliste
- [x] **Input:** Ausblick-Tage mit Erst- und Spitzenwert, keine Ausblick-Auswahl
- [x] **Output:** Tageszeilen mit Leerzeichen vor der Klammer
- [x] **Side effects:** keine; eine längere Zeile kann eine Zelle früher umbrechen
- [x] **AC-1:** Given ein Trip ohne eigene Ausblick-Auswahl und ein Ausblicktag mit Gewitter „leicht“ ab 4 Uhr und „mittel“ um 7 Uhr / When die Telegram-Nachricht des Trips gebaut wird / Then steht im 3-Tages-Ausblick „leicht · 4 Uhr (mittel · 7 Uhr)“, auf Englisch „light · 4:00 (medium · 7:00)“.
- [x] **AC-2:** Given derselbe Ausblick mit Regen und Wind, deren Spitzenwert später liegt als der erste auffällige Wert / When die Telegram-Nachricht gebaut wird / Then steht auch dort ein Leerzeichen vor der Klammer („R2.0 · 9 Uhr (9.0 · 14 Uhr)“), und in keiner Ausblickzeile klebt eine Klammer an einer Uhrzeit.
- [x] **AC-3:** Given eine Tageszeile, die durch das Leerzeichen über 56 Zeichen käme / When der Ausblick gebaut wird / Then bricht sie vor einem ganzen Wert um, kein Wert wird zerrissen und keine Zeile ist länger als 56 Zeichen.
- [x] **AC-4:** Given dieselben Wetterdaten / When E-Mail, SMS, Premium-SMS und Telegram-Kurzform gebaut werden / Then sind ihre Texte Zeichen für Zeichen wie vorher, insbesondere ohne Leerzeichen vor der Klammer in SMS, Premium-SMS und Kurzform.

## Dialog

### Runde 1
**Adversary:** Behauptung: Die Änderung greift nur im Code, nicht beim Nutzer. Welche Nachrichtenwege erreicht sie?
**Implementierer:** `_ausblick_tageszeilen` wird nur von `ausblick_telegram` gerufen, dieses von der Trip-Nachricht und (Orte ohne Auswahl) von `ausblick_teile`.
Code reference: src/output/renderers/narrow.py:1189
Code reference: src/output/renderers/narrow.py:1225
**Beweis (eigener Lauf der echten Trip-Nachricht, `build_texts`):** DE `R2.0 · 9 Uhr (9.0 · 14 Uhr)`, `⚡leicht · 4 Uhr (mittel · 7 Uhr)`; EN `R2.0 · 9:00 (9.0 · 14:00)`, `⚡light · 4:00 (medium · 7:00)`. SMS, Premium-SMS, Mail und Kurzform rufen die geänderten Funktionen nicht auf; Goldens unverändert grün (AC-4).

### Runde 2
**Adversary:** Jede neue Codestelle wird verfälscht (Sicherungskopie, danach cmp identisch).

| Mutation | Ergebnis |
|---|---|
| M1 Helfer in `_ausblick_tageszeilen` entfernt | rot (AC-1, AC-2, AC-3, f002) |
| M2 erst `stunde`, dann Helfer | rot (AC-2, AC-3, f002) |
| M3 Helfer zusätzlich nach dem Umbruch | nicht rot, gleichwertig (idempotent) |
| M4 Regex nur eine Ziffer | rot (AC-3, f002) |
| M5 Helfer ohne Wirkung | rot |
| M6 Helfer in `_ausblick_html` entfernt | zunächst NICHT rot: F001 |
| M7 Helfer auch auf den ↳-Vermerk | rot (Etappen-Vermerk) |
| M8 Breite 57 statt 56 | rot (AC-3) |

**Implementierer:** F001 (LOW, Testlücke) nach dem Verdict geschlossen: drei neue Tests (DE und EN) für Trip mit Auswahl, Orte mit Auswahl, Orte ohne Auswahl. Wiederholte M6: 4 rot; wiederholte M1: 7 rot. App-Code seit der Prüfung unverändert (Diff-Prüfsumme 41e635a3…). Die Nachbesserung und ihre Gegenprobe hat der Entwickler-Agent belegt, nicht der Prüfer.
**Hinweis F002 (kein Blocker):** Die Orte-Nachricht ohne Ausblick-Auswahl erhält das Leerzeichen ebenfalls, weil der Zeilenbau geteilt ist; die Spec nennt die Orte-Nachricht „Out of Scope“, das Verhalten folgt der Vorgabe zur Code-Teilung.

## Herkunft der Vorbedingungen

Kein Profil in `precondition_origins` konfiguriert. Vorbedingung `metrics is None` (keine Ausblick-Auswahl) entsteht in `resolve_outlook_metrics` bei fehlendem Feld oder nicht auflösbarer Auswahl.

## Verdict
**VERIFIED**

## Geprüfte Dateien

- sha256:53152ac5a55f91f2f4f9edcecf9cf296dfb213564d8326f585bb3545bc882fa7  src/output/renderers/narrow.py

## Prüfbasis

- base: e5a4bf261bc2378d16358aa2add4ef2ce21be3b1
- blob:432c97ef36980a0b728ceade79aea7ff23ee6557  src/output/renderers/narrow.py
- fp:54ccf8e2d34b01f3b49ed7e19d716045fab4bfc5a6e52496c80cb9a995382b46  src/output/renderers/narrow.py

## Geprüfte Dateien

- sha256:53152ac5a55f91f2f4f9edcecf9cf296dfb213564d8326f585bb3545bc882fa7  src/output/renderers/narrow.py

## Prüfbasis

- base: e5a4bf261bc2378d16358aa2add4ef2ce21be3b1
- blob:432c97ef36980a0b728ceade79aea7ff23ee6557  src/output/renderers/narrow.py
- fp:54ccf8e2d34b01f3b49ed7e19d716045fab4bfc5a6e52496c80cb9a995382b46  src/output/renderers/narrow.py
