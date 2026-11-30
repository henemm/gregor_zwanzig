---
entity_id: feat_3574_kanal_pruefung_s4_telegram_orte
type: feature
created: 2026-11-30
updated: 2026-11-30
status: draft
version: "1.1"
issue: 3574
epic: 3090
parent: 3047
workflow: feat-3574-telegram-orte
tags: [validator, telegram, staging, mitschrift, orte, vergleich]
---

# Kanal-Prüfung S4: Telegram-Prüfung für den Orts-Vergleich

## Approval

- [ ] Approved (Freigabe: Auftrag des PO-Vorhabens #3047 / Epic #3090, Scheibe S4; Muster S3 #3573)

## Abhängigkeit

S3 (#3573, Telegram Trip) und #3572 (SMS/Premium-SMS der Orte) sind auf `main`. `kanal_validator.py` kennt dort `--kontext auto|trip|orte|route|vergleich` (`trip`=`route`, `orte`=`vergleich`, `auto` erkennt Orte an `location_ids`/`kind`, `ist_orte_kontext`) und lehnt Telegram im Orte-Kontext mit Exit 2 („folgt mit S4“) ab. S4 schaltet Telegram für **jeden** Orte-Kontext (`orte`, `vergleich`, `auto` mit Orts-Konfiguration) frei; das Kontextschema von #3572 bleibt unverändert. Der Orte-Telegram-Code liegt in einem eigenen Modul.

**Übernahme (Server-Sitzung):** Eine Cloud-Sitzung hat Prüfer und Tests auf dem Stand vor #3572 gebaut (Zweig `claude/3574-telegram-pruefung-orte`, Hook-Dateien als Volltext unter `tools/hook_patches/3574/`). Diese Volltexte werden NICHT kopiert (sie würden #3572 überschreiben), sondern per Drei-Wege-Abgleich auf `main` eingespielt; `tools/hook_patches/3574/` wird nicht ausgeliefert.

## Purpose

S3 prüft das Trip-Briefing auf Telegram. S4 prüft das echt ausgegangene Telegram-Briefing des **Orts-Vergleichs** (`render_compare_telegram`, `docs/reference/telegram_format.md` §2 „Ortsvergleich-Briefing“): EINE Nachricht, je Ort ein Block. Geprüft wird gegen die gespeicherte Konfiguration (rohes `display_config.placements.rows`, Spalte `telegram`, `formats.telegram`) und ein statisches Register, nie über einen Produkt-Resolver: Plätze 1 bis 7 in Zeile 1 je Ort, ab Platz 8 in Zeile 2 (kein Wegfall, kein Kappungshinweis), Auswahl, Folge und Roh/Einfach je Zeile, der 3-Tages-Ausblick samt Kopf („3-Tages-Ausblick“ / „3-day outlook“, nur wenn der Ausblick des Briefings an ist), der Kopf `ORTE — {Name}` / `LOCATIONS — {Name}` und der Kurzstil (Text = Orte-SMS, unübersetzt).

## Source

- **File:** `.claude/hooks/_telegram_pruefung_orte.py` (neu), `.claude/hooks/kanal_validator.py`, `.claude/hooks/_kanal_parser.py`, `.claude/tools/staging_kanal_pruefen.py`, `tests/helpers/einstellung_auslieferung_orakel.py`, `docs/reference/mail_validators.md`, `.claude/commands/e2e-verify.md`
- **Identifier:** `telegram_orte_soll(daten, lang, ortsnamen)`, `pruefe_telegram_orte(text, soll, lang, briefing)`, `pruefe_kurzstil_orte(text)`, `telegram_ortsbloecke`, `telegram_zellen`, `parse_compare_telegram`

## Estimated Scope

- **LoC:** ca. 500 inklusive Tests (über dem 250er-Richtwert: neuer Prüfer, Orakel-Verlegung und Staging-Pfad sind ein Paket, Override durch den Auftrag)
- **Files:** 8 Quell-/Doku-Dateien plus Tests
- **Effort:** high

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `.claude/hooks/kanal_validator.py` (S1/S3) | script | `--kontext vergleich` wird freigeschaltet |
| `.claude/hooks/_soll_aus_konfiguration.py` | module | wiederverwendet: Grundauswahl-Tabelle (`_mit_grundauswahl_tabelle`), Auswahl der Orte-Tabelle, Ortsfolge, Ausblick je Briefing; unverändert |
| `.claude/hooks/_kanal_parser.py` (S1/S3) | module | neu: Zerlegung der Vergleichsnachricht, Zellen, Verlegung der Orakel-Parser |
| `src/output/channels/staging_mitschrift.py` (S1) | module | liefert die ausgegangene Nachricht |
| `docs/reference/telegram_format.md` | doc | Format des Orte-Briefings (#3156, #3260, AC-24) |
| `src/i18n/messages/{de,en}/vergleich.json`, `telegram.json`, `allgemein.json` | catalog | Kopf, Zeilennamen, Ausblick-Kopf, Hinweis „ohne Wert“ |

## Implementation Details

**Soll (`telegram_orte_soll`).** Allein aus dem ROHEN Preset (oder der Hülle `{"preset": ..., "orte": {...}}`): Grundauswahl `active_metrics` (nie eingestellt: alle 25 Zeilen der Vergleichstabelle), Tabelle `placements.rows` (ohne `rows` die Grundauswahl-Tabelle wie die Mail-Prüfung), erste Zeile je Metrik zählt, `places.telegram is False` nimmt die Zeile heraus, jede Zeile der Grundauswahl ohne eigene Tabellenzeile steht hinten (überall an). Die Katalog-ID wird auf ihre Auswertungen der Grundauswahl aufgeweitet (Temperatur: Höchst-, dann Tiefstwert); Paar → Renderer-Zeile und Beschriftung (`vergleich.zeile.<key>` in der Kontosprache) über ein von Hand gepflegtes Register mit Drift-Wächter. Roh/Einfach je Zeile (`formats.telegram`, ohne Wahl der Katalog-Standard) nur bei Größen mit zwei Telegram-Formen (Wind, Böen, Regen, Regenwahrscheinlichkeit, Wolken gesamt/tief/mittel/hoch, Sonne, Windrichtung). Stil `kurzform` aus `display_config.telegram_style`. Ausblick je Briefing aus der einen Regel der Mail-Prüfung.

**Prüfer (`_telegram_pruefung_orte.py`).** Zerlegt die Nachricht in Kopf und Ortsblöcke; Zellen einer Wertzeile sind durch ` · ` getrennt, ein Bruchstück ohne Beschriftung (Herkunft des Gewitters: `Gewitter mittel · CAPE, Blitzdichte · Hagel: ja`) gehört zur Zelle davor, die längste Beschriftung gewinnt. Je Ort: Zellen in Soll-Folge, Platz n ≤ 7 in Zeile 1, Platz n ≥ 8 in Zeile 2, höchstens zwei Wertzeilen, keine nicht gewählte und keine doppelte Zeile, Roh/Einfach. Eine Zeile ohne Wert an einem Ort entfällt nur mit dem Renderer-Hinweis „+N gewählte Wettergrößen ohne Wert an diesem Ort“ (N = fehlende Zeilen, bei nicht abbildbaren Auswahl-Einträgen bis zu deren Zahl mehr); jeder andere „…“-Hinweis (alter Kappungshinweis) ist ein Verstoß. Ausblick: Kopf je Ort in Kontosprache, nur wenn der Ausblick des Briefings an ist (`--briefing`, ohne Angabe: irgendein Briefing). Kopf `ORTE — {Name}` bzw. `LOCATIONS — {Name}` und Datumszeile in Kontosprache; Zeilennamen der anderen Sprache sind ein Sprachverstoß. Ortsfolge gegen `location_ids` und Ortsnamen (`--orte`/Hülle), eine Orts-Kürzung braucht den Hinweis „… +N weitere Orte“. Ein Ort mit Abruffehler trägt keinen Werteblock. Kurzstil: die eine Nachricht ist der Orte-SMS-Text (`O1 … O2 … +k Orte X?`), höchstens 160 Zeichen, Ortsteile aufsteigend, jedes Token ein Register-Kürzel (`_kanal_parser.sms_tokens`), kein Normalstil-Kopf. Die volle Soll-Prüfung des Orte-SMS-Inhalts gehört der Orte-SMS-Prüfung (#3572).

**Validator.** `kanal_validator.py --kanal telegram --kontext orte|vergleich|auto --konfig PFAD (--text-datei PFAD | --mitschrift PFAD [--user-id U] [--seit ISO]) --lang de|en [--orte PFAD] [--briefing morning|evening] [--log-dir DIR]`. Mitschrift-Modus: jüngster Telegram-Eintrag des Nutzers ab `--seit` (die Nachricht ist eine). Exit 0 bestanden, 1 Verstoß, 2 Lade-/Argumentfehler (auch: `--kontext orte|vergleich` mit Trip-Konfiguration, `--lang` fehlt, kein Eintrag, leerer Text). `--orte`/`--briefing` sind neue Argumente; das übrige Kontextschema von #3572 bleibt.

**Orchestrierung.** Der bestehende Orte-Lauf von `staging_kanal_pruefen.py` (#3572, `--kontext orte|beide`: derselbe Wegwerf-Nutzer, 8 Orte, zwei Orts-Vergleiche mit 3 und 8 Orten, Aufräumen im `finally`) prüft zusätzlich Telegram, wenn `telegram` unter den Kanälen ist (`--kanal telegram|alle`): Telegram-Verbindung mit erfundener Chat-ID, `POST /api/briefings/{id}/send?kind=vergleich&channel=telegram` je Orts-Vergleich, jüngster Telegram-Eintrag des Nutzers ab Auslösezeit aus der Mitschrift, Validator mit `--kontext orte`, gespeichertem Preset, Ortsnamen (`--orte`) und Konto-Sprache. Kein zweiter Orte-Pfad. Nur Stil `rich`; Kurzstil der Orte wird vom Werkzeug nicht ausgelöst. Der bisherige Hinweis „Telegram der Orts-Vergleiche folgt mit S4“ entfällt. Live-Lauf gegen Staging offen (Server).

**Verlegung.** `compare_parse_telegram` und `compare_telegram_erwartung` aus dem Test-Orakel wandern als `parse_compare_telegram`/`compare_telegram_erwartung` nach `_kanal_parser.py`; das Orakel ruft sie von dort (nur sein Beschriftungs-Register bleibt im Orakel). Kein Hook importiert `tests/`.

## Expected Behavior

- **Input:** gespeichertes Orte-Preset (roh, ggf. Hülle mit Ortsnamen), die eine Telegram-Nachricht des echten Versands.
- **Output:** Exit 0/1/2 mit lesbarer Meldung (nennt Ort und Zeile bzw. Platz) und YAML-Log `*_kanal_validation.yaml`.
- **Side effects:** keine; der Prüfer liest nur. Das Staging-Werkzeug legt Wegwerf-Daten an und räumt sie im `finally` weg.

## Scope

Im Umfang: Telegram-Briefing des Orts-Vergleichs (ausführlich und Kurzstil-Aufbau), Validator-Freischaltung für den Orte-Kontext, Telegram im bestehenden Orte-Lauf des Staging-Werkzeugs, Verlegung der Orakel-Parser, Doku.

## Out of Scope

- Wetterwerte, `@h`-Marken, Warn-Text, Zeilen des 3-Tages-Ausblicks.
- Volle Soll-Prüfung des Orte-SMS-Inhalts im Kurzstil (gehört #3572).
- Kurzstil-Telegram der Orte im Staging-Werkzeug (nur Stil `rich` wird live ausgelöst).

## Test Plan

### Automated Tests (TDD RED, Kern-Schicht, ohne Netz, ohne Mock-Theater)

Echte Renderer-Ausgänge (`render_compare_telegram`), Validator als Unterprozess; Fehlerfälle durch gezielte Verfälschung eines gültigen Textes. Testdateien: `tests/tdd/test_3574_telegram_orte_validator.py`, `tests/tdd/test_3574_staging_kanal_pruefen.py`, `tests/tdd/test_3574_doku.py`.

- [ ] AC-1..AC-8: bestanden und je Verstoß einzeln (siehe Test-Zeilen der ACs), DE und EN.
- [ ] AC-9: Mitschrift-Modus mit zwei Nutzern, Exit-2-Fälle; zusätzlich `--kontext orte` und `auto` gleichwertig zu `vergleich`.
- [ ] AC-10: Drift-Wächter und Orakel-Kettentests grün.
- [ ] AC-11: Orte-Lauf mit Telegram im Ersatz-Staging (echte Klasse), DE und EN, Aufräumen auch bei Fehlschlag.
- [ ] Regression: `test_3571_*`, `test_3572_*`, `test_3573_*` grün.

### Live-E2E (nur in /e2e-verify)

- [ ] `staging_kanal_pruefen.py --kanal telegram --kontext orte` gegen Staging, DE und EN, Exit 0.

## Acceptance Criteria

- **AC-1:** Given ein Orts-Vergleich mit gespeicherter Telegram-Spalte (Auswahl, Folge ungleich Katalog, Zeilen mit `places.telegram = false`, begrenzte Grundauswahl, nie eingestellt) / When das echt gerenderte Briefing mit `--kontext vergleich` geprüft wird / Then endet der Validator mit Exit 0, in Deutsch und Englisch.
  - Test: 5, 7, 8, 10, 25 Zeilen und umgekehrte Folge, DE und EN, Exit 0.

- **AC-2:** Given dieselbe Konfiguration / When Platz 8 in Zeile 1 oder Platz 7 in Zeile 2 steht, Zeile 2 oder eine Zelle ohne Hinweis wegfällt, ein Kappungshinweis (alt oder „ohne Wert“) bei vollständigen Zeilen steht, die Folge vertauscht, eine nicht gewählte oder doppelte Zeile erscheint oder drei Wertzeilen entstehen / Then endet er mit Exit 1, und die Meldung nennt Ort und Zeile bzw. Platz; jeder Verstoß wird einzeln erkannt.
  - Test: je ein Verfälschungsfall.

- **AC-3:** Given Zeilen mit zwei Telegram-Formen / When die Zeile auf Roh oder Einfach gespeichert ist (ohne Wahl: Katalog-Standard) / Then zeigt jede Zelle genau diese Form; die andere Form ist ein Verstoß, der die Zeile nennt.
  - Test: sieben Zeilen je Richtung, Standardfall, Einzelzelle.

- **AC-4:** Given der 3-Tages-Ausblick / When er laut Tabelle (je Briefing) an ist / Then steht je Ort der Kopf „3-Tages-Ausblick“ bzw. „3-day outlook“ in der Kontosprache; fehlt er, steht er bei ausgeschaltetem Ausblick, oder ist sein Kopf in der falschen Sprache, ist das ein Verstoß.
  - Test: an/aus, ein Ort ohne Ausblick, falscher Kopf, Morgen/Abend je `--briefing`.

- **AC-5:** Given ein Konto in Deutsch oder Englisch / When geprüft wird / Then lautet der Kopf `ORTE — {Name}` bzw. `LOCATIONS — {Name}`, Datumszeile und Zeilennamen stehen in der Kontosprache; eine andere Sprache, ein falscher Name im Kopf oder ein fehlender Name ist ein Verstoß.
  - Test: DE-Text im EN-Konto und umgekehrt, Kopfname, Zeilenname, Datumszeile.

- **AC-6:** Given eine Größe ohne Wert an einem Ort, ein Ort mit Abruffehler oder eine leere Telegram-Spalte / When geprüft wird / Then besteht der Text mit dem Renderer-Hinweis „+N gewählte Wettergrößen ohne Wert“ (N passend, auch mit nicht abbildbaren Auswahl-Einträgen), der Ort mit Fehler ohne Werteblock und die leere Spalte mit „keine Werte“; der Wegfall ohne Hinweis, ein falsches N und fehlendes „keine Werte“ sind Verstöße.
  - Test: je Fall.

- **AC-7:** Given die Ortsfolge des Abos / When die Namen bekannt sind (`--orte` oder Hülle) / Then stehen die Orte in dieser Folge, ein fehlender Ort braucht den Hinweis „… +N weitere Orte“; ohne Namen bleibt die Folge ungeprüft (Hinweis, kein Verstoß).
  - Test: vertauschte Folge, fehlender Ort, Hülle, ohne Namen.

- **AC-8:** Given `display_config.telegram_style = kurzform` / When geprüft wird / Then ist die eine Nachricht der Orte-SMS-Text (höchstens 160 Zeichen, Ortsteile `O1`, `O2` … aufsteigend), in jeder Sprache gleich; ein übersetztes oder ausgeschriebenes Kürzel, der Normalstil-Text im Kurzstil und der Kurztext im Normalstil sind Verstöße (ADR-0104, #3047 AC-22).
  - Test: DE und EN bestanden; vier Kürzel übersetzt; Normalstil; Länge; Folge.

- **AC-9:** Given eine Mitschrift mit Einträgen zweier Nutzer, älteren Einträgen und Einträgen anderer Kanäle / When `--mitschrift --user-id --seit` läuft / Then prüft der Validator nur den jüngsten Telegram-Eintrag des gefragten Nutzers ab dem Zeitpunkt, nie den eines anderen; ohne Eintrag, ohne `--lang`, mit Trip-Konfiguration oder leerem Text endet er mit Exit 2; jeder Lauf schreibt `*_kanal_validation.yaml`.
  - Test: zwei Nutzer (der fremde ist fehlerhaft und jünger), alt/neu, Exit 2-Fälle, Hülle.

- **AC-10:** Given das Soll und die Register / When geprüft wird / Then kommt das Soll aus dem rohen Preset ohne Produkt-Resolver, das Handregister (Paar → Zeile, Zeilen mit zwei Formen, Standard Einfach, Beschriftung in beiden Sprachen) ist durch einen Drift-Wächter gegen das Produkt gesichert, Parser und Soll sind einzeln getestet, und die Orakel-Verlegung lässt die bestehenden Kettentests grün.
  - Test: `test_3574_telegram_orte_validator.py`, Kettentests und `test_kanal_parser_register_drift.py` grün.

- **AC-11:** Given das Werkzeug `staging_kanal_pruefen.py` / When es mit `--kanal telegram --kontext orte` (oder `--kanal alle`) läuft / Then prüft der bestehende Orte-Lauf je Orts-Vergleich auch Telegram: er verbindet Telegram, löst den Testversand `kind=vergleich&channel=telegram` aus, reicht die Nachricht des Nutzers ab Auslösezeit samt Preset, Ortsnamen und Konto-Sprache an den Validator (`--kontext orte`) und räumt im `finally` alles auf, auch bei Fehlschlag; SMS/Premium-SMS der Orte (#3572) und der Trip-Lauf bleiben unverändert; der Live-Lauf gegen Staging ist offen.
  - Test: Ersatz-Staging im Prozess (echte Klasse), DE und EN, Aufräumen auch bei Fehlschlag.

- **AC-12:** Given die Doku / When S4 geliefert ist / Then beschreibt `mail_validators.md` die Telegram-Prüfung des Orts-Vergleichs, und `e2e-verify.md` nennt Telegram (Orte) nicht mehr als „nicht abgedeckt“ und den Live-Lauf als offen.
  - Test: Doku-Konformität (`# doc-compliance-test`).

## Definition of Done

- AC-1 bis AC-12 durch Kern-Tests grün belegt, bestehende Orakel-, S1- und S3-Tests grün.
- Mutations-Selbstprüfung der Tests (jede Prüfung einzeln verfälscht, jeder Mutant gefangen) und Adversary-Prüfung.
- Live-Lauf gegen Staging für DE und EN, Exit 0 (offen, Server).

## Known Limitations

- Wetterwerte, `@h`-Marken, Warn-Text und Zeilen des Ausblicks werden nicht geprüft; die Form der Ausblick-Zeilen ist Sache des Trip-Telegram-Codes.
- Die Orte-SMS wird im Kurzstil nur auf Aufbau und Kürzel geprüft, nicht gegen die SMS-Liste (#3572).
- Mit mehr als 4096 Zeichen kürzt der Renderer ganze Ortsblöcke; geprüft wird dann der Hinweis „… +N weitere Orte“, nicht die Kürzungsstelle in Zeichen.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Erweiterung des Prüfwerkzeugs nach ADR-0087, ADR-0095, ADR-0104 und ADR-0127 (Handregister im Prüfer, Drift-Wächter, Soll aus rohem JSON).

## Changelog

- 2026-11-30: Initial spec created (S4 von Epic #3090)
- 2026-11-30: Übernahme durch Server-Sitzung: auf main mit #3572/#3573 abgeglichen (Kontextschema, Orte-Lauf statt eigenem Staging-Modul, AC-11)
