---
entity_id: mail_fusszeile_sprache
type: bugfix
created: 2026-11-29
updated: 2026-11-29
status: draft
version: "1.0"
workflow: fix-3074-mail-fuss-de
tags: [i18n, mail, renderer, validator]
---

# Sprachgerechter Klartext-Fuß der Trip-Briefing-Mail (#3074)

## Approval

- [ ] Approved

## Purpose

Die Fußzeilen "Generated: <Zeitstempel> UTC" und "Data: <Provider> (<Modell>)" der Trip-Briefing-Klartextmail (Vollformat und Kurzformat) stehen heute fest auf Englisch, auch in deutschen Mails. Sie kommen künftig aus dem Textkatalog (ADR-0104): Deutsch "Erstellt: …" / "Daten: …", Englisch unverändert wie bisher.

## Source

- **File:** `src/output/renderers/email/plain.py`, `src/output/renderers/email/compact.py`
- **Identifier:** Fußzeilen-Block im Vollformat-Renderer (Zeilen ~423/425); Guard-Pfad (~170) und Normalfuß (~318/320) im Kurzformat-Renderer

Schicht: Python-Core (Renderer `src/output/`), Katalog `src/i18n/messages/{de,en}/mail.json`, Prüfwerkzeug `.claude/hooks/briefing_mail_validator.py`. Kein Frontend, keine Go-API.

Querschnitt: Kein Trip/Compare-Pendant betroffen (nur Trip-Briefing-Fuß; die Risk-Legende der HTML-Mails ist abgespalten nach #3576). Keine Nutzerdaten bewegt, keine Mandantenfrage. Kanäle: nur E-Mail-Klartext betroffen; Telegram, SMS und Premium-SMS tragen diesen Fuß nicht, Kanal-Parität unberührt.

## Scope

**Im Scope:** Fußzeilen „Generated:“/„Data:“ der Trip-Briefing-Mail im Klartext-Vollformat und Kurzformat (inkl. Guard-Pfad) aus dem Katalog; Briefing-Validator erwartet den Fuß in der Mailsprache; Test-Helper/Masken erkennen beide Präfixe; DE-Goldens einzeln freigegeben.

**Nicht im Scope:** Legende „Risk“/„RISK“ der HTML-Mails (→ #3576), Orts-Kopf „ORT“ (erledigt #2923), HTML-Footer (enthält kein „Generated“-Wort).

## Estimated Scope

- **LoC:** ~150 handgeschrieben (5 Quelldateien) plus mechanische Test- und Golden-Nachzüge
- **Files:** 5 Quelldateien, ~12 Testdateien, DE-Goldens einzeln freigegeben
- **Effort:** medium (Hook-Code des Validators = hohes Risiko, Adversary 2 Runden)

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `src/i18n` (`t()`) | module | Katalog-Zugriff mit Platzhaltern |
| `src/i18n/messages/{de,en}/mail.json` | data | neue Keys `mail.fusszeile.erstellt`, `mail.fusszeile.daten` |
| `_ascii()` in `compact.py` | function | ASCII-Faltung des Kurzformat-Bodys |
| `.claude/hooks/_mail_lang.py` (`mail_lang`) | hook | Mailsprache aus `X-GZ-Lang` für den Validator |
| `tests/helpers/mail_zeitstempel.py` | test helper | Zeitstempel-Maske und Zeilenfilter |
| `tests/golden/FREIGABE.json` | golden gate | einzelne Freigabe der geänderten DE-Goldens |
| ADR-0104, `docs/reference/i18n_konventionen.md` | docs | Katalog-Pflicht, Golden-Regel |

## Implementation Details

1. Katalog: `mail.fusszeile.erstellt` = DE "Erstellt: {zeit}", EN "Generated: {zeit}"; `mail.fusszeile.daten` = DE "Daten: {provider} ({modell})", EN "Data: {provider} ({modell})". Platzhalter in beiden Sprachen gleich (Paritätstest). Das Zeitformat `%Y-%m-%d %H:%M UTC` bleibt; `provider` und `modell` sind Eigennamen und werden nicht übersetzt.
2. `plain.py` und `compact.py` (inkl. Guard-Pfad bei leeren Segmenten) rufen `t("mail.fusszeile.erstellt", lang, zeit=…)` bzw. `t("mail.fusszeile.daten", lang, provider=…, modell=…)`. Die Sprache wird wie bei den übrigen Texten dieser Renderer durchgereicht. Im Kurzformat läuft das Ergebnis weiter durch `_ascii()`; "Erstellt"/"Daten" enthalten keine Umlaute, das Ergebnis bleibt ASCII.
3. Validator (`briefing_mail_validator.py`, Kurzformat-Prüfung): statt des festen Literals `Generated:` wird das Präfix aus dem Katalog in der Mailsprache gebildet (`mail.fusszeile.erstellt`, Teil vor `{zeit}`). Fehlt der Fuß, meldet der Validator den Fehler in DE- wie EN-Mail. Die Fehlermeldung nennt das erwartete Präfix.
4. Test-Helper `tests/helpers/mail_zeitstempel.py`: die Maske erkennt beide Präfixe (`Generated:` und `Erstellt:`) und erhält das Präfix; ein gemeinsamer Zeilenfilter-Helper ersetzt die verstreuten `startswith("Generated:")`-Filter. Golden-Normalisierung und Charakterisierungstests nutzen ihn, damit keine Maske still leerläuft.
5. Goldens: DE-Goldens (Vollformat, Kurzformat, Trip-Briefing-Aufbau) werden einzeln über `FREIGABE.json` freigegeben, nicht pauschal neu eingefroren. EN-Goldens bleiben byte-gleich (Hash unverändert), da der EN-Katalogtext die alte Zeile exakt reproduziert.

Renderer-Mail-Gate: Modus-Matrix-Test plus `briefing_mail_validator` gegen echt zugestellte Staging-Mail (DE und EN) sind Pflicht vor dem Commit-Gate. Es werden keine Gate-Konfigurationen geändert.

## Expected Behavior

- **Input:** Trip-Briefing wird als Klartextmail (Vollformat oder Kurzformat) für einen Nutzer mit `language` de oder en gerendert.
- **Output:** DE-Mail endet mit "Erstellt: <ts> UTC" und "Daten: <Provider> (<Modell>)"; EN-Mail endet unverändert mit "Generated: …" und "Data: …".
- **Side effects:** keine; HTML-Teil, Telegram, SMS unberührt.

## Test Plan

### Automated Tests (TDD RED)

- [ ] GIVEN Nutzer mit Sprache de / WHEN Vollformat gerendert / THEN Fuß beginnt mit "Erstellt:" und "Daten:" und enthält weder "Generated:" noch "Data:".
- [ ] GIVEN Sprache de / WHEN Kurzformat gerendert / THEN Fuß deutsch und der ganze Body ASCII.
- [ ] GIVEN Kurzformat mit leeren Segmenten (Guard-Pfad) / WHEN de gerendert / THEN Guard-Fuß beginnt mit "Erstellt:".
- [ ] GIVEN Sprache en / WHEN beide Formate gerendert / THEN Ausgabe byte-gleich zu den unveränderten EN-Goldens.
- [ ] GIVEN zugestellte DE- und EN-Kurzmail / WHEN Validator läuft / THEN Exit 0; GIVEN Mail ohne Fuß / THEN Fehler "Footer fehlt" in beiden Sprachen.
- [ ] GIVEN Texte mit "Erstellt:" bzw. "Generated:" und ISO-Zeitstempel / WHEN Maske angewandt / THEN Zeitstempel maskiert, Präfix erhalten (Positivkontrolle für beide Präfixe).
- [ ] Katalog-Paritätstest (Schlüssel und Platzhalter de/en) bleibt grün.

## Acceptance Criteria

- **AC-1:** Given ein Nutzer mit Sprache Deutsch und ein Trip mit Wetterdaten / When die Trip-Briefing-Mail im Vollformat (Klartext) erzeugt wird / Then enden die Fußzeilen mit "Erstellt: <Datum Uhrzeit> UTC" und "Daten: <Provider> (<Modell>)", und die englischen Wörter "Generated" und "Data" kommen im Fuß nicht mehr vor.
  - Test: Vollformat-Mail für einen DE-Nutzer rendern und die letzten Zeilen prüfen.
- **AC-2:** Given ein Nutzer mit Sprache Deutsch / When die Trip-Briefing-Mail im Kurzformat erzeugt wird / Then trägt der Fuß "Erstellt:" und "Daten:" auf Deutsch, und der gesamte Mailtext besteht weiterhin nur aus ASCII-Zeichen.
  - Test: Kurzformat für DE-Nutzer rendern, Fuß prüfen und `isascii()` auf den Body.
- **AC-3:** Given ein deutsches Kurzformat, bei dem keine Segmente vorliegen (Guard-Pfad) / When die Mail erzeugt wird / Then beginnt die Zeitstempel-Zeile des Guard-Fußes mit "Erstellt:" und nicht mehr mit "Generated:".
  - Test: Kurzformat mit leerer Segmentliste für DE-Nutzer rendern und die Zeitstempel-Zeile prüfen.
- **AC-4:** Given ein Nutzer mit Sprache Englisch / When die Trip-Briefing-Mail im Voll- und im Kurzformat erzeugt wird / Then ist die Ausgabe byte-gleich zu vorher: der Fuß lautet weiterhin "Generated: …" und "Data: …", und die EN-Goldens bleiben unverändert.
  - Test: EN-Golden-Vergleiche laufen ohne Änderung an den EN-Golden-Dateien und deren Hashes grün.
- **AC-5:** Given eine echt zugestellte DE- und eine echt zugestellte EN-Kurzmail im Staging-Postfach / When der Briefing-Mail-Validator läuft / Then besteht er für beide Mails mit Exit 0, und bei einer Mail ohne Trennlinie oder ohne Fuß meldet er den fehlenden Fuß in beiden Sprachen als Fehler.
  - Test: Validator gegen die Staging-Mails DE und EN sowie gegen je eine Mail mit entferntem Fuß (Negativkontrolle) ausführen.
- **AC-6:** Given Mailtexte mit dem Fuß "Erstellt: <ts> UTC" bzw. "Generated: <ts> UTC" / When die Zeitstempel-Maskierung der Test-Helper angewandt wird / Then wird der Zeitstempel in beiden Fällen maskiert und das Präfix bleibt erhalten, sodass keine Maske unbemerkt leerläuft.
  - Test: Positivkontrolle mit je einem DE- und EN-Beispieltext, die Maskierung muss tatsächlich etwas ersetzen.
- **AC-7:** Given die geänderten deutschen Golden-Dateien / When die Goldens freigegeben werden / Then wird jede DE-Golden-Datei einzeln in `FREIGABE.json` bestätigt und die Golden-Tests sind grün; die Modus-Matrix deckt Voll- und Kurzformat in beiden Sprachen ab.
  - Test: Golden-Tests und Modus-Matrix-Test laufen grün, ohne pauschales Neu-Einfrieren.

## Definition of Done

- AC-1 bis AC-7 durch automatisierte Tests grün belegt; EN-Golden-Hashes unverändert.
- Briefing-Validator gegen echt zugestellte Staging-Kurzmail DE und EN Exit 0.
- CI 6/6 grün, Prod-Deploy mit Selftest Exit 0.

## Known Limitations

- Die "Risk"/"RISK"-Legende der HTML-Mails (Vergleichs- und Trip-Mail) ist nicht Teil dieser Spec (Folgeticket #3576).
- "ORT" in der EN-Orte-Mail ist bereits durch #2923 erledigt.
- Der Zeitstempel bleibt UTC im Format `YYYY-MM-DD HH:MM UTC`; eine Lokalzeit-Umstellung ist nicht Gegenstand.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue; folgt ADR-0104
- **Rationale:** Umsetzung der bestehenden Katalog-Pflicht für Nutzertexte; keine neue Entscheidungsfläche.

## Changelog

- 2026-11-29: Initial spec created (Issue #3074, Split Risk-Legende nach #3576)
