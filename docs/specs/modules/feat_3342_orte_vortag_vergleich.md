---
entity_id: feat_3342_orte_vortag_vergleich
type: feature
created: 2026-11-30
updated: 2026-11-30
status: approved
version: "1.0"
workflow: feat-3342-orte-vortag-vergleich
tags: [issue-3342, epic-3047, orte, vortag-vergleich, zusatzblock, adr-0124, adr-0095]
---

# Orte: Vergleich mit gestern (Vortag-Vergleich) als Zusatzblock

## Approval

- [x] Approved (PO-Freigabe 2026-11-30: nur E-Mail und Telegram, SMS/Premium-SMS ohne Vortag-Aussage; Schalter bei neuen Orte-Abos standardmäßig aus)

## Purpose

Ein Orte-Abo kann wie ein Trip einen Block „Vergleich zum Vortag“ in das Briefing aufnehmen: je Ort ein kurzer Satz, ob es gegenüber dem Vortag wärmer, windiger, nasser usw. wird. Der Block ist ein Schalter unter der Tabelle „Was steht wo“ (ADR-0124 Nr. 6), er ist bei Bestandsabos aus und ändert dort nichts.

## Source

- **File:** `src/services/day_comparison.py`
- **Identifier:** `DayComparisonService` (neuer Adapter für Orte-Aggregate), neuer Orte-Block in `render_compare_email` und `render_compare_telegram`

## Scope

### Ausgangslage (Analyse #3059 / #3342, im Code geprüft)

- Der Trip schreibt bei jedem planmäßigen Briefing einen **datierten** Schnappschuss (`WeatherSnapshotService.save_dated`, `{trip}_{YYYY-MM-DD}.json`, 7 Stück) und liest am Folgetag den Schnappschuss von `Zieltag - 1` (`trip_report_scheduler.py`, Schritt 7b). `DayComparisonService.compare` rechnet die Deltas je Segment; `summarize_day_comparison` macht daraus den Satz; Telegram hat die Zeile „Ggü. Vortag: …“ (`_tg_vortag_line`). Der Trip zeigt den Block **nur in der ausführlichen E-Mail und im ausführlichen Telegram**, nicht in der Kompakt-Mail (#3154), nicht in SMS/Premium-SMS.
- Die Orte haben heute nur einen **undatierten** Δ-Anker je Abo und Ort (`compare_weather_snapshot.py`, `{preset}__{ort}.json`, wird bei jedem Briefing überschrieben, Zweck Alarm). Er taugt nicht als Vortag.
- Die Orte-Mail zeigt je Ort die Tageswerte aus `LocationResult.hourly_data`; derselbe Stundensatz ergibt über `weather_metrics.summarize_points` dasselbe `SegmentWeatherSummary` wie im Trip (kanonische Regeln, AC-15 aus #1285). Damit lassen sich „heute“ und „gestern“ aus **derselben** Rechenregel und denselben Daten vergleichen, ohne zweiten Wetterabruf.

### Nicht im Scope

- Etappen-Kennzahlen und Nacht-Stundentabelle für Orte: nicht vorgesehen (PO 2026-11-24, #3059).
- Alarme: der Vortag-Vergleich ist ein reiner Briefing-Inhalt; Alarm-Mails/-Texte und der Δ-Anker (`{preset}__{ort}.json`, `__alarm_*`) bleiben unverändert (ADR-0124 Nr. 11).
- Kompakt-Mail der Orte (#3059): zeigt den Block nicht (wie beim Trip, #722/#3154); der Schalter ist dort gesperrt.
- Ein Vergleich über mehr als einen Tag (Wochenvergleich o. ä.).
- Kein Go-Strukturwechsel: `display_config` ist dort eine Map (Durchreichen wie `email_format`/`telegram_style`, #3059).

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/services/compare_weather_snapshot.py` | MODIFY | `save_vortag(preset_id, location_id, tag, summary, …)`, `load_vortag(preset_id, location_id, tag)`, Aufräumen älter als 7 Tage; Datei `{preset}__{ort}__vortag_{YYYY-MM-DD}.json` im selben Ordner, `aggregated`, seit #4194 zusätzlich `hourly` (Stundenwerte, `load_vortag_stunden`) |
| `src/services/day_comparison.py` | MODIFY | Entry-Bau je Aggregatpaar herausziehen (kein Verhalten für den Trip ändern); neue `compare_ort(heute, gestern)` und Orte-Satz `summarize_orte_vortag` (Schwellen und Richtungswörter wiederverwendet) |
| `src/services/compare_briefing_aufbau.py` | MODIFY | `compare_wetter_laden` liest bei eingeschaltetem Schalter die Vortag-Stände (nur lesend, Vorschau ohne Nebenwirkung) und legt `kontext["vortag"]` ab; Renderer bekommen es durchgereicht |
| `src/services/scheduler_dispatch_service.py` | MODIFY | im bestehenden `_anchor_and_reset` zusätzlich `save_vortag` je Ort aus `kontext["result"]` (gleiche Bedingungen wie der Δ-Anker: planmäßig ja, `on_demand` nein, auch im Fehlerpfad #1629); unabhängig vom Schalter |
| `src/services/report_config_resolver.py` | MODIFY | `CompareRenderOptions.show_yesterday_comparison` aus `display_config.show_yesterday_comparison` (fehlend/unbekannt = `False`) |
| `src/output/renderers/comparison.py` | MODIFY | Orte-Block in `render_compare_email` (Text-Teil) und Zeile je Ortsblock in `_telegram_location_block` |
| `src/output/renderers/email/compare_html.py` | MODIFY | HTML-Block „Vergleich zum Vortag“ unter der Übersicht, vor den Orts-Abschnitten |
| `src/services/placements_view_service.py` | MODIFY | `blocks` der Orte-Antwort kennt `show_yesterday_comparison` (Vorgabe `false`) |
| `src/i18n/messages/{de,en}/vergleich.json` | MODIFY | Katalog-Texte des Orte-Blocks (siehe Implementation Details) |
| `frontend/src/lib/components/organisms/wetter-tab/WasStehtWoKarte.svelte` | MODIFY | Schalter „Vergleich mit gestern“ auch im Kontext `vergleich` (neues Kontext-Flag statt `tripBloecke`; gleiche Zeile, gleicher Baustein wie beim Trip, #1170); bei Kompakt gesperrt |
| `frontend/src/lib/components/shared/wetter-tab/wasStehtWoSpeicherung.ts` | MODIFY | Vergleich-Nutzlast schreibt `display_config.show_yesterday_comparison` per Read-Modify-Write (nur geändertes Teilfeld); Start aus `blocks` ohne Trip-Vorgabe „an“ |
| `frontend/src/lib/i18n/messages/{de,en}/wetter.json` | MODIFY | Hinweistext des Schalters für Orte (kein „seit dem letzten Briefing“, kein Trip-Wort) |
| `.claude/hooks/email_spec_validator.py`, `.claude/hooks/_soll_aus_konfiguration.py` | MODIFY | Orte-Zweig prüft Vorhandensein bzw. Fehlen des Blocks nach Soll `show_yesterday_comparison` |
| `tests/fixtures/einstellung_gleich_mail/fallliste_orte.json`, `tests/tdd/test_einstellung_gleich_mail_fallliste.py` | MODIFY | Dimension „Vortag“ für Orte |
| `tests/tdd/test_orte_vortag_vergleich_3342.py` (u. a.) | CREATE | Adapter, Snapshot-Store, Renderer, Versandpfad, Zwei-Nutzer, Wächter „SMS unverändert“ |
| `docs/adr/0124-was-steht-wo-eine-tabelle.md` | MODIFY | Nachtrag zu Nr. 6 (Vortag-Vergleich auch für Orte; keine stille Umkehr der Zeile „nur Trip“) |
| `docs/specs/modules/feat_3122_was_steht_wo.md`, `docs/specs/modules/feat_3059_orte_kompakt_mail.md` | MODIFY | Verweise „#3342“ nachziehen |
| `docs/reference/renderer_email_spec.md`, `telegram_format.md`, `sms_format.md`, `api_contract.md`, `mail_validators.md`, `frontend_components.md` | MODIFY | Block, Feld `display_config.show_yesterday_comparison`, Datei `__vortag_`, Validator-Zweig; SMS-Hinweis „kein Vortag“ |

### Estimated Changes

- Files: ~18
- LoC: +650/-30 inklusive Tests und Doku (Code ca. 350)

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `DayComparisonService`, `summarize_day_comparison` (#748/#790) | module | Delta- und Satzlogik, Spürbarkeitsschwellen, Richtungswörter DE/EN |
| `weather_metrics.summarize_points` | function | Tagesaggregat aus `LocationResult.hourly_data`, gleiche Rechenregel wie Trip |
| `CompareWeatherSnapshotService` (#1169) | module | Ablageordner, Mandantentrennung, Aufräumen mit dem Abo |
| `_tg_vortag_line` (#752) | function | Telegram-Zeile „Ggü. Vortag“, je Ort angewandt |
| ADR-0124 Nr. 6, ADR-0095, ADR-0104, ADR-0121 | adr | Schalter-Platz, Kanalparität, DE/EN, Ausgabe-Naht |
| `report_config_resolver.CompareRenderOptions` | module | Auflösung der Orte-Einstellungen (Präzedenz `email_format`) |

## Implementation Details

- **Schalter:** `display_config.show_yesterday_comparison` (bool) am Orte-Abo, Präzedenz `telegram_style`/`email_format` (#3059). **Fehlend oder unbekannt = aus**, damit Bestandsabos byte-gleich bleiben. Speichern per Read-Modify-Write: nur dieses Feld wird überschrieben, alle übrigen Felder von `display_config` bleiben. Der Trip behält `report_config.show_yesterday_comparison` (Vorgabe an); kein Datenmodellwechsel beim Trip.
- **Speicher (Vortag-Stand):** je planmäßigem Briefing, Abo und Ort ein Tagesaggregat (`SegmentWeatherSummary` in `aggregated`; seit #4194 zusätzlich die Stundenwerte in `hourly`) für den **Zieltag** des Briefings, aus `summarize_points(loc.hourly_data)` — denselben Daten, die die Mail zeigt. Datei `compare_weather_snapshots/{preset_id}__{location_id}__vortag_{YYYY-MM-DD}.json`; das Präfix `{preset_id}__` hält die Löschung des Abos (Python `delete`, Go `removeComparePresetLeftovers`) ohne Änderung wirksam; es kollidiert nicht mit `__alarm_*`. Aufräumen beim Schreiben: alle `__vortag_`-Dateien dieses Abos mit Datum älter als 7 Tage vor dem Zieltag werden gelöscht (trifft auch Orte, die nicht mehr im Abo sind). Ort mit Abruffehler (`loc.error`) oder ohne Stundenwerte: keine Datei.
- **Geschrieben wird immer**, auch bei ausgeschaltetem Schalter, damit der Block nach dem Einschalten schon beim nächsten Briefing da ist (wie beim Trip). Nicht geschrieben wird bei Handversand/Testversand/Vorschau (`on_demand`), wie der Δ-Anker; im Fehlerpfad des Versands wird geschrieben (#1629, Gleichheit mit dem Δ-Anker).
- **Lesen:** gestern = Datei für `Zieltag - 1 Tag` desselben Abos und Orts. Fehlt sie oder ist sie unlesbar, hat dieser Ort keinen Vortag (kein Fehler, nur Log-Warnung bei unlesbar). Ein Abo, das zwei Orte-Abos mit demselben Ort enthält, vermischt nichts (Schlüssel enthält das Abo).
- **Rechnen:** Adapter bildet je Ort das Paar (heute, gestern) und nutzt dieselben Delta-/Schwellen-/Richtungswort-Regeln wie der Trip (`_float_delta`, `_get_threshold`, `_direction_word`). Eingeschlossen sind nur Metriken, die der Nutzer für die **E-Mail** gewählt hat (E-Mail-Spalte der Tabelle, wie `selected_metrics` beim Trip); `selected_metrics=[]` (bewusste Leerauswahl) = kein Block. Keine Abweichung über der Schwelle = „ähnliches Wetter“.
- **Ausgabe E-Mail (ausführlich):** ein Block unter der Übersicht, vor den Orts-Abschnitten, in HTML und Text-Teil: Titel „Vergleich zum Vortag“ (EN „Comparison with the day before“), je Ort eine Zeile `Ort: wärmer und windiger` bzw. `Ort: ähnliches Wetter`; bei genau einem Ort ohne Ortsnamen-Präfix (ADR-0124 Nr. 10: kein Text setzt mehrere Orte voraus). Orte ohne Vortag fehlen in der Liste; hat kein Ort einen Vortag, entfällt der Block ganz (kein Hinweistext, kein Leerblock). Die Wortwahl nennt kein „heute/gestern/morgen“, damit sie im Morgen- und im Abend-Briefing stimmt (der Abend-Slot beschreibt den Folgetag; der Vortag ist stets der Tag davor).
- **Ausgabe Telegram (ausführlich):** im jeweiligen Ortsblock eine Zeile `Ggü. Vortag: …` (bis zu drei Größen mit Vorzeichen, wie beim Trip); fehlt der Vortag oder keine Abweichung, keine Zeile. Telegram-Kurzstil „kurzform“ (= SMS-Text, #2422) ändert sich nicht.
- **SMS und Premium-SMS (ADR-0095):** unverändert, kein Vortag-Token. Begründung: der Trip kennt in SMS/Premium-SMS auch keinen Vortag; die Orte-SMS hat PO-gewollt „keinen Kopf, keine Namen, jedes Zeichen kostbar“ (ADR-0125, `sms_format.md` §5b). Kein anderer Kanal ersetzt sie: E-Mail und Telegram tragen die Aussage, die SMS-Kanäle behalten ihre Kernaussage. Offene Produktfrage Q1 (siehe unten). Ein Wächter-Test sichert, dass SMS/Premium-SMS mit und ohne Schalter byte-gleich bleiben.
- **Kompakt-Mail:** ignoriert den Block (Block-Schalter außer Ausblick werden ignoriert, #3059). In der Karte ist der Schalter bei „Kompakt“ gesperrt mit dem Grund „Wirkt nur in der ausführlichen E-Mail“ (Muster Stundenverlauf, #3059/#3154); der gespeicherte Wert bleibt stehen.
- **Editor:** dieselbe Zeile der geteilten Karte „Was steht wo“ (kein Orte-eigener Baustein, Teilungs-Gate #1170) mit Kontext-Flag; Orte-Hinweistext benennt ausführliche E-Mail und ausführliches Telegram. Reihenfolge der Blöcke unter der Tabelle: Stundenverlauf (nur Orte), Ausblick, Vergleich mit gestern.
- **Vorschau/Testversand:** gleicher Block wie planmäßig (Vorschau und Versand teilen `compare_wetter_laden` und `compare_email_rendern`, #2983); Vorschau schreibt nichts.
- **Sprache:** Texte nur über den Katalog nach `language` des Nutzers (ADR-0104); neue Schlüssel unter `vergleich.vortag.orte.*` (Titel, Zeile mit Ort, Zeile ohne Ort, „ähnliches Wetter“); Ortsnamen und Kürzel unübersetzt.
- **Mandantentrennung:** `user_id` aus dem Auth-Kontext bzw. dem Versandauftrag, nie `"default"`; Dateien unter `data/users/<user_id>/compare_weather_snapshots/`.
- **Fail-soft:** jede Ausnahme beim Lesen/Rechnen des Vortags lässt die Mail ohne Block zugestellt werden (Log-Warnung mit Issue-Bezug, Muster `trip_report_scheduler` 7b); der Block darf nie einen Versand verhindern.
- **Datenmigration:** keine. Neue Dateien additiv, neues optionales Feld. Bestandsdateien (`{preset}__{ort}.json`, `__alarm_*`) werden nicht berührt (Datenschema-Pflicht: Read-Modify-Write, kein Replace).
- **Reihenfolge der Umsetzung:** Store → Adapter → Resolver-Feld → Renderer (Mail, Telegram) → Versand-Schreibpfad → Validator/Soll-Hook/Fallliste → zuletzt Editor (Editor nie vor dem Backend ausliefern). Renderer-Mail-Gate (#811) gilt: Modus-Matrix-Test und Validatoren gegen echt zugestellte Staging-Mail.

## Expected Behavior

- **Input:** Orte-Abo mit `display_config.show_yesterday_comparison = true`, ausführliche E-Mail bzw. ausführliches Telegram, mit Vortag-Stand.
- **Output:** E-Mail mit Block „Vergleich zum Vortag“ (eine Zeile je Ort mit Vortag); Telegram mit Zeile „Ggü. Vortag: …“ je Ort. Ohne Schalter, ohne Vortag, bei Kompakt, SMS und Premium-SMS: nichts Neues.
- **Side effects:** je planmäßigem Briefing neue Datei `__vortag_<Datum>` je Ort (höchstens 7 Tage); sonst keine.

## Definition of Done

- AC-1 bis AC-18 durch benannte Tests grün; Adversary mit Mutations-Gegenprobe ohne offenen Befund; alle sechs CI-Checks grün.
- Renderer-Mail-Gate: Modus-Matrix-Test und Validatoren gegen echt zugestellte Staging-Mail grün (Orte mit und ohne Block, DE und EN).
- Zwei-Nutzer-Test; Bestand: Abos ohne Feld erhalten unverändert die bisherige Mail.
- Livegang und Staging-Abnahme durch die Mac-Sitzung (Cloud hat keinen Staging-Zugang).
- Mit dem Bau nachgezogen: Nachtrag ADR-0124 Nr. 6, Verweise in `feat_3122`/`feat_3059`, Referenz-Dokumente (siehe Affected Files).

## Test Plan

### Automated Tests (TDD RED)

- [ ] GIVEN Abo mit Schalter an und Vortag-Stand WHEN ausführliche Mail gerendert THEN Block mit einer Zeile je Ort, Text-Teil und HTML gleich.
- [ ] GIVEN Abo ohne Feld WHEN Mail gerendert THEN byte-gleich zum Stand vor #3342.
- [ ] GIVEN kein Vortag-Stand WHEN gerendert THEN kein Block, kein Fehler.
- [ ] GIVEN zwei Nutzer WHEN beide planmäßig senden THEN jeder liest/schreibt nur seine Dateien.
- [ ] GIVEN `on_demand` WHEN gesendet THEN keine Vortag-Datei geschrieben.
- [ ] GIVEN SMS/Premium-SMS WHEN Schalter an/aus THEN Text byte-gleich.
- [ ] Frontend: Schalter im Kontext `vergleich`, Teilfeld-PUT erhält `telegram_style`/`email_format`, gesperrt bei Kompakt.
- [ ] Validator-Lauf gegen echt zugestellte Staging-Mail (Mac-Sitzung).

## Acceptance Criteria

- **AC-1:** Given ein bestehendes Orte-Abo ohne Feld `show_yesterday_comparison` / When das Briefing zugestellt wird / Then kommen E-Mail, Telegram, SMS und Premium-SMS inhaltlich unverändert an, ohne Block „Vergleich zum Vortag“.
  - Test: Bestandsabo ohne Feld in allen Kanälen erzeugen, mit dem Stand vor #3342 vergleichen (Mail multipart, Telegram, SMS-Text).

- **AC-2:** Given ein Orte-Abo mit eingeschaltetem „Vergleich mit gestern“, ausführlicher E-Mail, drei Orten und gespeicherten Vortag-Ständen für alle drei / When die Mail zugestellt wird / Then steht unter der Übersicht ein Block „Vergleich zum Vortag“ mit genau einer Zeile je Ort (Ortsname, Doppelpunkt, die Veränderungen wie „wärmer und windiger“ bzw. „ähnliches Wetter“), im HTML- und im Text-Teil gleich.
  - Test: Vortag-Stände für drei Orte anlegen, Mail erzeugen, beide Teile auf Block, Zeilenzahl und Reihenfolge der Orte prüfen.

- **AC-3:** Given dasselbe Abo, bei dem der Nutzer in der Tabelle nur Temperatur und Wind für die E-Mail gewählt hat und der Niederschlag sich stark ändert / When die Mail erzeugt wird / Then erwähnt die Zeile den Niederschlag nicht, und eine bewusst leere E-Mail-Auswahl erzeugt keinen Block.
  - Test: Auswahl variieren (Temperatur+Wind, leer), Zeilen mit den gewählten Größen vergleichen.

- **AC-4:** Given ein eingeschaltetes Abo, aber kein gespeicherter Vortag (erster Tag, Lücke von mindestens einem Tag oder Abo neu) / When die Mail zugestellt wird / Then kommt sie ohne Block, ohne Fehlerzeile und ohne Hinweistext an.
  - Test: ohne Vortag-Dateien und mit nur älterer Datei (vorgestern) versenden, Mail auf Abwesenheit des Blocks prüfen.

- **AC-5:** Given drei Orte, von denen einer keinen Vortag-Stand hat (neu im Abo) / When die Mail erzeugt wird / Then stehen nur die zwei Orte mit Vortag im Block; hat kein Ort einen Vortag, entfällt der Block ganz.
  - Test: Vortag-Stände für zwei bzw. keinen der Orte anlegen, Block prüfen.

- **AC-6:** Given ein Abo mit genau einem Ort / When der Block erscheint / Then steht darin nur der Satz ohne Ortsnamen („wärmer und windiger“) und nirgends „Orte“ im Plural.
  - Test: Ein-Ort-Abo mit Vortag rendern, Blocktext prüfen.

- **AC-7:** Given ein planmäßiges Briefing eines Abos mit zwei Orten, bei dem der Schalter noch ausgeschaltet ist / When das Briefing zugestellt wird / Then liegt je Ort mit Wetterdaten eine Vortag-Datei für den Zieltag im Ordner des Nutzers (Tagesaggregate; seit #4194 zusätzlich die Stundenwerte); der Nutzer schaltet danach ein, und beim nächsten Briefing erscheint der Block schon.
  - Test: zwei Briefings an aufeinanderfolgenden Zieltagen mit Schalter erst nach dem ersten an; Dateien und zweiten Mailtext prüfen.

- **AC-8:** Given Handversand, Testversand oder Vorschau eines Abos / When sie ausgelöst werden / Then entsteht keine Vortag-Datei, und der Block erscheint, wenn der Schalter an ist und ein Vortag-Stand vorliegt (Vorschau = planmäßige Mail).
  - Test: `on_demand`-Versand und Vorschau-Aufruf, Dateien vorher/nachher gleich; Vorschautext gleich planmäßigem Text.

- **AC-9:** Given Vortag-Dateien eines Abos, die älter als sieben Tage sind, oder von Orten, die nicht mehr im Abo stehen / When das nächste planmäßige Briefing schreibt / Then sind diese Dateien gelöscht, die jüngsten bleiben; beim Löschen des Abos verschwinden alle Vortag-Dateien dieses Abos, die anderer Abos und Nutzer nicht.
  - Test: Dateien mit 10 Tage altem Datum und Fremdort anlegen, Briefing schreiben, Abo löschen (Python und Go-Aufräumer), Verbleib prüfen.

- **AC-10:** Given ein Abo mit eingeschaltetem Schalter und ausführlichem Telegram / When die Telegram-Nachricht erzeugt wird / Then steht in jedem Ortsblock mit Vortag und Abweichung eine Zeile „Ggü. Vortag: …“ mit bis zu drei Größen und Vorzeichen; ohne Schalter, ohne Vortag oder ohne Abweichung steht keine Zeile.
  - Test: Telegram-Text mit Schalter an/aus und mit/ohne Vortag erzeugen, Zeilen je Ortsblock prüfen.

- **AC-11:** Given dasselbe Abo mit SMS, Premium-SMS und Telegram-Kurzstil „kurzform“ / When Schalter an und aus / Then sind SMS, Premium-SMS und Telegram-Kurzform byte-gleich; kein Kanal wird als Ersatz für einen anderen benutzt (ADR-0095).
  - Test: Alle drei Texte mit Schalter an und aus erzeugen und vergleichen.

- **AC-12:** Given ein Abo mit Kompakt und eingeschaltetem Schalter / When die Mail zugestellt wird / Then enthält sie den Block nicht, und im Editor ist der Schalter bei Kompakt gesperrt mit dem Grund „Wirkt nur in der ausführlichen E-Mail“, sein gespeicherter Wert bleibt erhalten und gilt wieder bei Ausführlich.
  - Test: Kompakt-Mail erzeugen; Editor mit Kompakt öffnen, Schalterzustand und Wert vor/nach dem Wechsel auf Ausführlich prüfen.

- **AC-13:** Given die Karte „Was steht wo“ im Editor von Trips und Orten / When sie geöffnet wird / Then erscheint die Zeile „Vergleich mit gestern“ in beiden Kontexten aus demselben Baustein (Trip mit Vorgabe an, Orte mit Vorgabe aus), mit Hinweistexten ohne Trip-Wörter für Orte, auf Deutsch und Englisch.
  - Test: Karte in beiden Kontexten und beiden Sprachen öffnen, Zeile, Zustand und Beschriftung prüfen.

- **AC-14:** Given ein Orte-Abo mit gesetztem Telegram-Kurzstil und Kompakt-Format / When der Nutzer „Vergleich mit gestern“ umschaltet und speichert und das Abo neu lädt / Then steht der Schalter wie gesetzt, und Telegram-Kurzstil, E-Mail-Format und alle übrigen Felder sind unverändert.
  - Test: Abo laden, nur diesen Schalter ändern, PUT-Rumpf (nur Teilfeld) und geladene Daten prüfen.

- **AC-15:** Given ein Nutzer mit Sprache Englisch / When Mail und Telegram erzeugt werden / Then sind Titel, Sätze und Telegram-Zeile Englisch (Katalog), Ortsnamen und Kürzel bleiben unübersetzt.
  - Test: EN-Nutzer, Mail und Telegram erzeugen, Sprache über `X-GZ-Lang` und Texte prüfen.

- **AC-16:** Given zwei verschiedene Nutzer mit je einem Orte-Abo gleichen Ortes und Abo-Namens, der eine mit Schalter an, der andere aus / When beide planmäßig senden / Then liest und schreibt jeder nur Dateien unter seinem eigenen Ordner, und nur die Mail des ersten trägt den Block mit seinen Werten.
  - Test: Zwei Nutzer mit echter `user_id`, Dateien und beide Mails prüfen.

- **AC-17:** Given ein beschädigter Vortag-Stand eines Ortes / When die Mail erzeugt wird / Then wird sie trotzdem zugestellt, ohne den Block für diesen Ort, und der Fehler steht als Warnung im Log; Δ-Anker und Alarme sind in jedem Fall unverändert.
  - Test: korrupte Datei anlegen, Versand durchführen, Zustellung, Mail und Anker-Dateien prüfen.

- **AC-18:** Given eine echt zugestellte Staging-Mail eines Orte-Abos / When `email_spec_validator.py` mit Soll „Vergleich mit gestern an“ bzw. „aus“ läuft / Then endet er mit Exit 0 bei passender Mail und schlägt bei abweichender (Block vorhanden trotz Soll aus und umgekehrt) fehl; die Fallliste „Einstellung gleich Mail“ für Orte enthält die Dimension.
  - Test: Validator gegen Staging-Mail beider Zustände (Mac-Sitzung), Fallliste und Soll-Hook im Test prüfen.

## Produktentscheidungen (PO 2026-11-30)

- **Q1 – SMS und Premium-SMS (entschieden: nur E-Mail und Telegram):** Empfehlung: **ohne** Vortag-Aussage, wie beim Trip; die Orte-SMS hat PO-gewollt keinen Platz („jedes Zeichen ist kostbar“). Alternative: ein Ein-Zeichen-Zeichen je Ort in der SMS (z. B. wärmer/kälter), das bei Platzmangel als Erstes wegfällt; mehr Bau, kleiner Nutzen.
- **Q2 – Vorgabe für neue Orte-Abos (entschieden: aus):** Empfehlung: **aus** (bewusst einschalten, Bestand bleibt gleich). Beim Trip ist der Block von Anfang an an.

## Known Limitations

- Am ersten Briefing nach dem Anlegen eines Abos (und nach jeder Lücke von einem Tag) gibt es keinen Vortag, der Block fehlt dann ohne Hinweis.
- Ändert der Nutzer das Tagesfenster des Abos zwischen zwei Tagen, vergleichen zwei Fenster; die Aussage ist dann ungenauer (kein Fehler).
- Der Vortag-Stand ist die Vorhersage des letzten planmäßigen Briefings für den Tag davor, nicht die Beobachtung (gleiche Bedeutung wie beim Trip).
- Der Block erscheint bei Kompakt, SMS und Premium-SMS nicht (siehe oben).
- Der Hinweis im Trip-Editor („seit dem letzten Briefing“) beschreibt die Wirkung ungenau; er wird für Orte neu formuliert, der Trip-Text bleibt hier unberührt.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue; Nachtrag zu ADR-0124 Nr. 6
- **Rationale:** ADR-0124 Nr. 6 führt den Vortag-Vergleich nur für den Trip. Der Nachtrag ergänzt Orte (PO-Entscheidung 2026-11-24, #3059) und ändert nichts still. Kanalparität: ADR-0095 bleibt gewahrt, E-Mail und Telegram tragen den Block, SMS/Premium-SMS bleiben wie beim Trip ohne (Q1).

## Changelog

- 2026-11-30: Initial spec created (Phase 1, Analyse + Spec, #3342)
