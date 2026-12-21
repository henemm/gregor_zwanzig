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

**Type:** Feature (Aktivierung). Strategische Bewertung Plan-Agent (Sonnet) 2026-12-21, Vorschau `docs/artifacts/feat-2799-s7b2f2-schalter/vorschau.{html,png}`.

### Befunde
1. **Telegram-Ausblick:** Mit Schalter wird die Zelle zur Langform („+1800 m über Ortshöhe (2400 m)“), überschreitet `_AUSBLICK_ZELLE_MAX` und fällt aus der schmalen Tabelle (#3872) als eine Zeile je Tag darunter (6 Zeilen für zwei Grenzen). Varianten: **A** Tabellenzeile „0°-Gr. m rel.“ mit Zellen „+1800“ + eine Zeile „Bezug: Ortshöhe 600 m“ (Trip: Bezug je Tag), ~40–60 LoC in `narrow.py` (+ Katalog DE/EN), weicht von S7b2e AC-2 (Langform je Zelle) ab → Spec-Nachtrag; **B0** Langform unter der Tabelle, kein Produktivcode, nur Testerwartungen (3869 AC-8/AC-10/AC-11, 3872 AC-3/AC-4) umziehen. Tech-Lead-Empfehlung A (Lesbarkeit unterwegs, Prinzip „Zellen reine Zahlen“ aus #3869, Issue nennt „m rel.“); sichtbarer Formentscheid → PO.
2. **Kanal-Validator** `.claude/hooks/_kanal_parser.py`: `_ZAHL` (Z. ~164) `[+-]?…\*?`, dazu `_ist_numerisch` (Z. 91) und `_VALUE_GRAMMAR` (Z. 95/100); Telegram-Prüfer `_telegram_pruefung.py:48`, `_telegram_pruefung_orte.py:87` im Lauf prüfen.
3. **Absolutwert Orte-Kopf 2145 → 2060 m:** gewollt — schärfste Stunde statt Tagesmittel (`compare_html.py:780` `_bezug_zelle`, Spec `feat_2799_s7b2d1_orte.md:30/183`).
4. **Orte-Mail-Übersicht:** relative Zelle bricht zweizeilig; im Render wird die dritte Ortsspalte angeschnitten („+1726 m über (“) → in Phase 6 prüfen (Mailbreite/Umbruch), ggf. Fund.
5. Alarmseite kippt nicht mit (S7c1/#2867).

### Varianten Zuschnitt
| Var | Inhalt | Prod-Dateien | Prod-LoC |
|---|---|---|---|
| V1 | 4 Schalterstellen + Kanal-Parser + B0 + Tests + Goldens + FREIGABE | 5 (davon 3 Hooks) | ~20 |
| **V2 (empfohlen bei PO-Ja zu A)** | V1 + Telegram-Form A | 6–7 (+`narrow.py`, Katalog de/en) | ~70–110 |
| V3 | Schalter/Goldens in zwei PRs | – | main rot, verworfen |

App-Code (`src/`) bleibt in V2 bei 3–4 Dateien, Hooks sind Werkzeuge. Schalter, Tests und Goldens in einem PR. Golden-Freigabe (`tests/golden/FREIGABE.json`) nur nach PO-Ja auf die Vorschau.

### Produktivdateien (V2)
| Datei | Change | LoC |
|---|---|---|
| `src/app/ampel.py` `AMPEL_LESER` | +2 Metriken | +2 |
| `src/output/renderers/email/helpers.py` `_PILL_CATALOG_ORDER` | +`snowfall_limit` | +1 |
| `src/output/renderers/narrow.py` (+ ggf. `metric_format.ausblick_wert`) | Form A: Kurzzelle `±N`, Bezug-Zeile | ~+50 |
| `src/i18n/messages/{de,en}/*.json` | „m rel.“-Zeilennamen, „Bezug: …“ | ~+6 |
| `.claude/hooks/_soll_aus_konfiguration.py`, `briefing_mail_validator.py`, `_kanal_parser.py` | Kachel-Schlüssel, `_AMPEL_SPALTEN`, `±`/`*` | ~+10 |

Tests ~25 Dateien laut Messlauf, Goldens ~20–25. Open Question: PO-Formentscheid Telegram-Ausblick (A/B) + Golden-Vorschau insgesamt.
