# Kontext: #2799 S7b2f2 – Schalter `AMPEL_LESER` umlegen (Nullgrad-/Schneefallgrenze relativ)

Workflow `feat-2799-s7b2f2-schalter`, Stand 2026-12-21, Basis `origin/main` @ `5305c985e`. Teil von Epic #2791 (Scheibe S7), Gesamt-Spec `docs/specs/modules/feat_2799_s7_ampel_weitere.md` (Lieferplan-Zeile S7b2f, Z. 179; freigegeben, ACs unverändert).

## Request Summary

Letzter Schritt der Aktivierung: `freezing_level` und `snowfall_limit` in `AMPEL_LESER` aufnehmen. Danach färben alle vier Kanäle beide Grenzen relativ zur höchsten Stelle der Etappe bzw. zur Ortshöhe, ohne Höhe Hinweis/Stern statt Farbe. Gesamt-ACs: AC-1, AC-9 bis AC-12, AC-23. Vorarbeit S7b2a–e und S7b2f1 (PR #3780, 04.12.) ist live und byte-gleich. Danach S7b2f3 (Referenzdokumente).

Grundlage dieses Kontexts ist der Messlauf und die Analyse in `docs/context/feat-2799-s7b2f-aktivierung.md` (04.12., Basis `ff804b06c`). Der Inhalt wird hier nicht wiederholt, nur der Stand seither.

## Änderungen auf `main` seit dem Messlauf (04.12. → 21.12.)

Die Renderer wurden seither mehrfach angefasst, der Messlauf (72 rot) ist daher **veraltet** und muss in der Analyse neu laufen:
- Gewitter-Ausfallkennzeichnung #3879, #3888, #3903, #3909 (SMS, Premium-SMS, Telegram, Mail).
- Orte-Telegram neu: #3840, #3869 (Stundenverlauf, gedrehter Ausblick), #3872, #3873 (Ausblickzeilen).
- #3819 Stunden-Sperre aus dem Katalog, #3260 Färbung aus einer Quelle, #3776 Sommer-Trekking-Grundauswahl, #3908 Blitzpotenzial ICON-EU.
- Folge: Golden-Liste, Wächter-Liste und Telegram-Orte-Pfade (neu aus #3840/#3869) sind gegen heutigen Stand neu zu kartieren; neue Orte-Telegram-Ausgaben könnten den relativen Zweig noch nicht kennen.

## Schalterstellen (Ist heute)

- `src/app/ampel.py:339` `AMPEL_LESER`: ohne `freezing_level`, `snowfall_limit`.
- `src/output/renderers/email/helpers.py:1527` `_PILL_CATALOG_ORDER`: `freezing_level` vorhanden, `snowfall_limit` fehlt.
- `.claude/hooks/_soll_aus_konfiguration.py:977` `_KACHEL_SCHLUESSEL`: `snowfall_limit` fehlt.
- `.claude/hooks/briefing_mail_validator.py:1174` `_AMPEL_SPALTEN`: ohne beide (Ratsche `_AMPEL_SPALTEN == faerbt_an("stundentabelle")`).
- `test_3645` AUSNAHMEN-Einträge (Z. 92–93) für beide Metriken entfernen.

## Goldens / sichtbare Wirkung (fachliche Freigabe nötig)

Laut Messlauf kippen: Orts-Vergleich-Mail DE/EN (HTML, Text, Kompakt), Vergleich mit Warnungen, Scheduler-Texte (`SL2200`→`SL+1500`), Telegram-Briefing (Hinweis „keine Höhe bekannt“), SMS arlberg / Text-Bericht stubaier (`SL1800`→`SL1800*`, Hinweis-Golden bleibt bewusst ohne Bezug). Trip-Mail-Goldens unverändert. Freigabe über `tests/golden/FREIGABE.json` (`tests/golden/freigabe.py`) erst nach PO-Ja auf eine Vorher/Nachher-Vorschau (`docs/reference/gates_und_ratschen.md`, Golden-Abschnitt), inkl. Lesbarkeit Orte-Kompakt („FZ +1826 m ueber Ortshoehe (2400 m)“).

Nebenbefund 04.12. (arlberg): f1-AC-6 sprach vom „Hinweisstern behalten“, ohne Schalter gibt es aber noch keinen Stern; der Stern entsteht erst jetzt. In dieser Spec korrekt formulieren: arlberg ist das gewollte Hinweis-Golden (Etappe ohne Höhe → `SL1800*`).

## Existing Specs / Patterns

- Gesamt-Spec S7, Teil-Specs `feat_2799_s7b2{a,b,c,d1,d2,e}_*.md`, `feat_2799_s7b2f1_vorarbeit.md`.
- Vorbild einer Aktivierung mit Golden-Freigabe: `feat_2799_s7a2_ampel_aktivierung.md`.
- Bezug: `ampel_mit_bezug`, `bezug_fuer` (`src/app/ampel.py`), Marker `bezug_m`.

## Risks

1. **Umfang:** Produktiv 1–3 Dateien/~10 LoC, Validatoren 2/~5, aber ~25 Testdateien und ~20–25 Goldens. Testcode und Goldens zählen nicht zum Limit; Schalter, Tests und Goldens müssen in einen PR (sonst `main` rot).
2. **Veralteter Messlauf:** neue Renderer-Pfade seit 04.12. (Orte-Telegram) könnten beim Umlegen falsch oder absolut ausgeben → Analyse misst neu.
3. **PO-Engpass:** Golden-Freigabe ist fachlich, im Auto-Modus nicht technisch freigebbar → Vorschau früh (in der Analyse/Spec-Freigabe) vorlegen.
4. **Alarm-Engine:** Gesamt-Spec Punkt 2 (Stufenwechsel ersetzt Δ-Alarm für beide Grenzen) – prüfen, ob die Alarmseite mit dem Schalter mitkippt oder separat liegt (#2867 im Auftrag).
5. **Live-E2E:** beide Mail-Validatoren (Trip `briefing_mail_validator.py`, Orte `email_spec_validator.py`) gegen echte Staging-Mails DE/EN (AC-23).

## Folge

S7b2f3: `renderer_email_spec.md`, `mail_validators.md`, `telegram_format.md`, `sms_format.md`, `premium_sms_format.md` (Entwürfe in #2799-Kommentaren 03./04.12.). Danach Umfang #2799 gegen Live-Stand prüfen, erst dann schließen.

## Messlauf 2026-12-21 (Analyse, Basis `5305c985e`)

Schalter in Wegwerf-Kopie umgelegt (vier Stellen: `AMPEL_LESER` +2, `_PILL_CATALOG_ORDER` +`snowfall_limit`, `_KACHEL_SCHLUESSEL` +`"snowfall_limit": ("snowfall_limit_bezug",)`, `_AMPEL_SPALTEN` +2), 330 benannte Testdateien (alle mit `freezing_level|snowfall_limit|AMPEL_LESER|faerbt_an|bezug|FZ|SL` + alle Goldens), Netz aus: **91 rot**. Gegenprobe derselben 40 Dateien ohne Schalter: 0 rot → alle 91 kommen vom Schalter.

Rot je Datei (Anzahl): 3869 Orte-Telegram 9 · 3840 6 · 3872 5 · 3645 4 · s7b2e 4 · s7b2c 4 · s7a1 4 · 3571 Kanal-Validator 3 · s7b2b 3 · Goldens vergleichs_mail 3, telegram_briefing 3, amtliche_warnungen 3, scheduler_texte 2, orte_kompakt 2, sms 1, text_report 1 · je 2: compare_metric_parity, compare_mail_metric_format_from_register, compare_extra_daily_metrics, profil_ampel_durchreichen, compare_sms_kuerzel, channel_metric_matrix, 3712, 3172, 3014, s7b2d2 · je 1: trip_empty_metric_selection, sms_extended_metric_tokens, s1c4b, kuerzel_eindeutig, issue_912, compare_sms_gsm7_charset, 3373, 3260_s3c, 3047_r8py, s7b2f1, s7b2d1, s7b2a, s7a3b, s7a2.

### Neu seit 04.12. (nicht im alten Messlauf)
1. **Orte-/Trip-Telegram-Ausblick (#3840/#3869/#3872): Zielkonflikt.** S7b2e AC-2 legte für Telegram die relative Langform je Zelle fest; die neue schmale Telegram-Ausblicktabelle (Einheit am Zeilennamen, Zellen reine Zahlen, #3869 AC-8) schiebt die Langform jetzt unter die Tabelle als Umbruch-Liste („0°-Grenze: Mi +3900 m über Ortshöhe (4500 m) / Do … / Fr …“, ohne „m“ im Namen, ohne „·“), Tests 3872 AC-3/AC-4, 3869 AC-8/AC-11 rot. „Weitere Werte“-Block zeigt Langform, Reihenfolge-Test 3869 AC-10 rot (ggf. nur Erwartung). **Format-Entscheid nötig (Tech Lead, Formatdetail delegiert):** Empfehlung prüfen: Tabellenzeile „0°-Grenze m rel.“ mit Zellen „+3900“ (Issue-Text nennt „m rel.“) vs. Langform unter der Tabelle im 3872-Format „Name m: Mi … · Do … · Fr …“. Parität: Mail-Ausblick zeigt Langform mit Absolutwert.
2. **Kanal-Validator (3571, staging_kanal_pruefen):** lehnt Stern-Marker `FZ2500*@4` / `SL2200*` ab (Exit 1) → Validator muss `*` (ohne Bezug) und `±N` akzeptieren; Datei finden (`.claude/hooks` bzw. `scripts`), in Umfang.
3. Byte-gleich-Wächter neuer Tickets: 3712 AC-12, 3840 AC-7/AC-13, 3014 AC-2, 3260-s3c AC-8, 3869 AC-12 (Trip-Goldens) → kippen mit den Goldens, umschreiben.
4. Übrige wie Liste 04.12. (`feat-2799-s7b2f-aktivierung.md`).

Alarmseite: kippt nicht mit (Marker-Wächter `bezug_m`, Umstellung S7c1), Gesamt-Spec Z. 166.

### Nächster Schritt der Analyse
Format-Entscheid Telegram-Ausblick treffen (Code `narrow.py` Ausblick-Tabelle aus #3872 lesen), Kanal-Validator-Datei finden, Plan-Agent (Sonnet) für Zuschnitt (vermutlich f2a Schalter+Validatoren+Telegram-Ausblick-Form+Tests, f2b Goldens+PO-Vorschau), dann `## Analysis` schreiben und `phase phase3_spec`.

## Analysis

**Type:** Feature (Aktivierung, Anzeigeform geändert). Stand 21.12.2026 nach PO-Entscheid (issuecomment-7905083106, „Die Relation ist IMMER über Meereshöhe.“). Strategische Bewertung Plan-Agent (Sonnet). Die frühere Fassung dieses Abschnitts (Telegram-Varianten A/B0, V1–V3) und die Vorschau `docs/artifacts/feat-2799-s7b2f2-schalter/` sind **überholt**.

### Entscheide
- **Anzeige absolut in allen Kanälen** (`2400 m`, SMS `FZ2400@4`, `SL1800`), Färbung relativ zur Bezugshöhe (ADR-0106 Punkt 6, unverändert). Relative Anzeige stand in keinem ADR, nur als PO-Entscheid E2 (28.11.) in der Gesamt-Spec Z. 28–32 → **Spec-Nachtrag „E2 abgelöst 21.12.“, kein neues ADR**.
- **Ohne Bezugshöhe:** absoluter Wert ungefärbt, **kein Hinweistext, kein Stern** (Tech Lead: der Wert ist zeigbar; neutral ergibt sich von selbst, `ampel_mit_bezug` entfernt beide Metriken, `ampel.py:248-253`).
- **Wertwahl:** Mail-Pille bleibt Spanne min–max (Farbe aus schärfstem Wert, `_pille_ampelton`); SMS FZ Tiefstwert@Stunde, SL Tageswert (heutiger absoluter Pfad, byte-gleich); Orte-Kopf schärfste Stunde, Stufe aus demselben Treffer (wie in S7b2d1 freigegeben, nicht still zurückgedreht).
- **Neue Ausgaben** erst mit Schalter: Schneefallgrenze-Pille (Mail) und SL-Fußzeile (Telegram), absolut → Golden-Vorschau an PO im Schalter-Schritt.

### Befunde
1. Telegram-Ausblick-Platzproblem (#3869/#3872) **entfällt**: absolute Zelle ≈ 4 Zeichen < `_AUSBLICK_ZELLE_MAX` 7; der relative Override in `outlook.py:890-902` fällt ersatzlos weg, Farbe kommt schon aus `_metric_column_bg`.
2. Golden-Wirkung schrumpft stark: Telegram-, SMS-, Klartext-Texte bleiben byte-gleich, es kippen nur HTML-Farben und die neuen SL-Ausgaben (geschätzt 5–8 Goldens statt ~20–25).
3. Kanal-Parser `_ZAHL` braucht keine Änderung mehr (`+`/`*` entfallen).
4. Validatoren lasen den Bezug bisher aus dem Mailtext (`briefing_mail_validator._bezug_aus_pille/_soll_bezug`, `email_spec_validator.pruefe_bezug_orte`, `ORTE_RELATIV`) → Soll-Bezug muss aus der Konfiguration kommen (`bezug_etappen`, Ortshöhen); erst im Schalter-Schritt relevant.
5. Mail-Breite (angeschnittene dritte Ortsspalte) und Kompakt-Byte-Budget entspannen sich.
6. Alarmseite kippt nicht mit (S7c1/#2867).

### Varianten Zuschnitt
| Var | Inhalt | src-Dateien | App-LoC |
|---|---|---|---|
| E | alles in einem PR | 14 (8 py + 6 i18n) | ~320 |
| T | f2a Anzeige absolut (alle Kanäle) + f2b Schalter | f2a 14 / f2b 2 | ~280 / ~15 |
| **T3 (gewählt)** | je Kanalgruppe ein Schritt hinter dem Schalter, dann Schalter | je 3–4 | je 60–110 |

Nur T3 hält die Grenze (4–5 Dateien, ±250 LoC). Jeder Schritt ist live byte-gleich (Zweige hinter `faerbt_an`). Alternative T würde nur bei Aufhebung der Dateigrenze kippen.

### Schritte (eigene Issues, Sub-Issues von #2799)
1. **#3923 S7b2f2a (dieser Workflow):** Trip-Mail-Pille FZ (`helpers.py` `_pille_bezug`) + Ausblick-Override (`outlook.py`) absolut, Mail-i18n de/en. ~4 Dateien, ~110 LoC.
2. **#3924 S7b2f2b:** Telegram-Fuß (`narrow.py` `_tg_bezug_teil`), SMS-Token (`builder.py` `_bezug_wert`, `OHNE_BEZUG_MARKER`), Telegram-i18n.
3. **#3925 S7b2f2c:** Orte (`compare_html.py`, `comparison.py`, `compact_compare.py`).
4. **#3926 S7b2f2d:** Schalter (`AMPEL_LESER`, `_PILL_CATALOG_ORDER`), Reste entfernen (`fmt_bezug_*`, `bezug_rel_sms`, `geteilt.bezug.*`), Validatoren, Goldens + PO-Vorschau, Live-E2E (AC-23).
Danach S7b2f3 (Referenzdokumente, schrumpft auf `renderer_email_spec.md:518-521`, `mail_validators.md:963`).

### Spec-Nachtrag (in Schritt 1 mitliefern)
Gesamt-Spec `feat_2799_s7_ampel_weitere.md`: Z. 30–31 (E2), Z. 98, Z. 123/179, AC-1 (`FZ-100`→`FZ2300`), AC-9 (nur „ungefärbt“), AC-10 (absolut), AC-11 (`FZ2650`, `SL2280`); AC-12/AC-23 bleiben. Teil-Specs s7b2a–f1 erhalten je den Vermerk „Anzeige abgelöst 21.12.“ beim jeweiligen Schritt.

### Schritt 1 im Detail (#3923)
| Datei | Change | LoC |
|---|---|---|
| `src/output/renderers/email/helpers.py` | `_pille_bezug` → absolute Spanne wie heutige FZ-Pille, Ton aus `_pille_ampelton`; ohne Bezug neutral ohne Hinweis | ~−20/+10 |
| `src/output/renderers/email/outlook.py` | relativen Override-Block (Z. 890–902) entfernen | ~−15 |
| `src/i18n/messages/{de,en}/mail.json` | `mail.pille.freezing_level_bezug/_hinweis` entfernen (sofern ungenutzt) | ~−4 |
Tests: s7b2b, s7b2e (+ betroffene relative Erwartungen) auf absolut umschreiben; RED: mit simuliertem Schalter AN zeigt Pille/Ausblick absoluten Text und Farbe.
