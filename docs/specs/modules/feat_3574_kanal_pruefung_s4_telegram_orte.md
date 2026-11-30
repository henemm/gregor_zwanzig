---
entity_id: feat_3574_kanal_pruefung_s4_telegram_orte
type: feature
created: 2026-11-30
updated: 2026-11-30
status: approved
version: "1.0"
issue: 3574
epic: 3090
parent: 3047
workflow: feat-3090-kanal-soll-validator
tags: [validator, telegram, staging, mitschrift, orte, vergleich]
---

# Kanal-Prüfung S4: Telegram-Prüfung für den Orts-Vergleich

## Approval

- [x] Approved (Freigabe: Auftrag des PO-Vorhabens #3047 / Epic #3090, Scheibe S4; Muster S3 #3573)

## Abhängigkeit

Diese Scheibe baut auf dem Branch von **S3 (#3573, `claude/3573-telegram-pruefung-trip`, noch nicht gemergt)** auf: `kanal_validator.py --kanal telegram --kontext route|vergleich` ist dort kontextneutral vorbereitet und lehnt `vergleich` mit Exit 2 („folgt mit S4“) ab. S4 schaltet `vergleich` frei. Parallel arbeitet #3572 (SMS und Premium-SMS der Orte); gemeinsame Dateien (`kanal_validator.py`, `staging_kanal_pruefen.py`) werden minimal angefasst, der Orte-Telegram-Code liegt in eigenen Modulen.

**Hook-Gate:** Der Entwickler-Agent durfte `.claude/hooks/` nicht schreiben (Infrastruktur-Gate, braucht die ausdrückliche Freigabe `override`). Die fertigen, getesteten Hook-Dateien (`_telegram_pruefung_orte.py` neu, `_kanal_parser.py`, `kanal_validator.py`) und die Orakel-Verlegung liegen deshalb bis zur Freigabe unter `tools/hook_patches/3574/`; `bash tools/hook_patches/3574/apply.sh` spielt sie ein (danach das Verzeichnis löschen). Bis dahin sind die Tests, die die Hook-Dateien brauchen, rot.

## Purpose

S3 prüft das Trip-Briefing auf Telegram. S4 prüft das echt ausgegangene Telegram-Briefing des **Orts-Vergleichs** (`render_compare_telegram`, `docs/reference/telegram_format.md` §2 „Ortsvergleich-Briefing“): EINE Nachricht, je Ort ein Block. Geprüft wird gegen die gespeicherte Konfiguration (rohes `display_config.placements.rows`, Spalte `telegram`, `formats.telegram`) und ein statisches Register, nie über einen Produkt-Resolver: Plätze 1 bis 7 in Zeile 1 je Ort, ab Platz 8 in Zeile 2 (kein Wegfall, kein Kappungshinweis), Auswahl, Folge und Roh/Einfach je Zeile, der 3-Tages-Ausblick samt Kopf („3-Tages-Ausblick“ / „3-day outlook“, nur wenn der Ausblick des Briefings an ist), der Kopf `ORTE — {Name}` / `LOCATIONS — {Name}` und der Kurzstil (Text = Orte-SMS, unübersetzt).

## Source

- **File:** `.claude/hooks/_telegram_pruefung_orte.py` (neu), `.claude/hooks/kanal_validator.py`, `.claude/hooks/_kanal_parser.py`, `.claude/tools/staging_kanal_pruefen.py`, `.claude/tools/_staging_telegram_orte.py` (neu), `tests/helpers/einstellung_auslieferung_orakel.py`, `docs/reference/mail_validators.md`, `.claude/commands/e2e-verify.md`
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

**Validator.** `kanal_validator.py --kanal telegram --kontext vergleich --konfig PFAD (--text-datei PFAD | --mitschrift PFAD [--user-id U] [--seit ISO]) --lang de|en [--orte PFAD] [--briefing morning|evening] [--log-dir DIR]`. Mitschrift-Modus: jüngster Telegram-Eintrag des Nutzers ab `--seit` (die Nachricht ist eine). Exit 0 bestanden, 1 Verstoß, 2 Lade-/Argumentfehler (auch: Konfiguration ist kein Orts-Vergleich, `--lang` fehlt, kein Eintrag, leerer Text).

**Orchestrierung.** `staging_kanal_pruefen.py --kanal telegram --kontext vergleich` (Code in `_staging_telegram_orte.py`) legt einen Wegwerf-Nutzer mit drei Orten und einem Wegwerf-Vergleich-Abo an (Ausblick für beide Briefings), verbindet ihn mit einer erfundenen Chat-ID, löst `POST /api/briefings/{id}/send?kind=vergleich&channel=telegram` aus, liest die Mitschrift und ruft den Validator mit gespeichertem Preset und Ortsnamen; im `finally` räumt es Orte, Abo und Nutzer weg. Live-Lauf gegen Staging offen (Server).

**Verlegung.** `compare_parse_telegram` und `compare_telegram_erwartung` aus dem Test-Orakel wandern als `parse_compare_telegram`/`compare_telegram_erwartung` nach `_kanal_parser.py`; das Orakel ruft sie von dort (nur sein Beschriftungs-Register bleibt im Orakel). Kein Hook importiert `tests/`.

## Expected Behavior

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

- **AC-11:** Given das Werkzeug `staging_kanal_pruefen.py` / When es mit `--kanal telegram --kontext vergleich` läuft / Then legt es Wegwerf-Nutzer, drei Orte und Vergleich-Abo an, verbindet Telegram, löst den Testversand `kind=vergleich&channel=telegram` aus, reicht die Nachricht des Nutzers ab Auslösezeit samt Preset, Ortsnamen und Konto-Sprache an den Validator und räumt im `finally` alles auf; der Live-Lauf gegen Staging ist offen.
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
