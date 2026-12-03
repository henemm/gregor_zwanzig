# Context: feat-3706-kurzform-zeilen (Issue #3706)

## Request Summary

PO-Entscheidung 02.12.2026 (bei #3710, Entscheidung 3): Die Telegram-Kurzform (`telegram_style == "kurzform"`)
bleibt **inhaltlich identisch zum SMS-Text** (Trip-Briefing, Orte-Briefing, Änderungs-/Radar-Alarm,
amtliche Warnung/Entwarnung). Geändert wird nur die Darstellung:

- jedes Wertepaar (Token) steht in einer eigenen Zeile,
- jeder Ort bzw. jede Etappe beginnt einen neuen Block (Leerzeile davor),
- ein Kopf wie `S3 Seg 3:` / `S3-4 Seg 3-4, Ziel:` / `Alpe Nord, Joch Mitte:` bleibt EINE Zeile.

Pflicht-AC (PO-Begründung: Telegram-Kurzform ist Claudes kostenloser SMS-Prüfweg): Text mit Umbrüchen,
Umbrüche/Leerzeilen zu je einem Leerzeichen normalisiert == SMS-Text, Zeichen für Zeichen.
Kein neues ADR (Inhalt bleibt, #2422 S5), nur Zeilenumbruch-Regel in `docs/reference/telegram_format.md`
(+ Hinweis in `sms_format.md` §3.4e/§5b). Format-Detailfragen delegiert der PO (Memory „PO delegiert Formatfragen“).

Auftrag (autark): #3706, danach #3712, #3713, #3714 (Scheiben C/D/E aus #3710).

## Beispiele aus der Bibliothek (Artefakt Ege3HtKtEdzUi1wirP47zL, Spalte „Kurzform neu“)

```
S3 Seg 3:
G45->72@Do15 13-18            <- Zeitspanne "13-18" bleibt am Token (§3.4f)

S3-4 Seg 3-4, Ziel:
G45->72@Do15 13-18
TH:L->H+HL@17
R4->12.5@Mi16
Rest6@Fr20
FZ2400->1850@Sa09
T12->10@Mo12
R11:30 2,5 h früher           <- Beginn-Verschiebung (D4) bleibt eine Zeile

Alpe Nord, Joch Mitte:
G10->70@15
TH:H->M@14-16

O1
D-2@15
!SN:L@7
CD:L@17
                              <- Leerzeile vor O2
O2
...
```

Noch ohne „neu“-Beispiel (Regel selbst festlegen): Trip-Briefing `E1 W- G- R- PR- TH:- TH+:- CT- VS- FZ3000@4`
bzw. `Calenzana W53@13(55@15) ... !TS:M@12` (Kopf = Etappenname, ohne Doppelpunkt, max 10 Zeichen, evtl.
mit `km0-11`); amtlich `!AV3 Soelden+Obergurgl CD:L Di17-Mi10 Zugspitze+Garmisch AV2 Innsbruck+Hintertux+Mayrhofen SN:L 07:21-10 Zugspitze+Garmisch +1`
(Vorschlag: eine Zeile je Warnung = Token + Zeit + Orte); Radar Orte `1:R@14:05 3:R@14:40`, `TH@14:05 R2.5`,
`R now`; Ortsvergleich-Alarm `1:+G55:Y>O`; `VR:-VT:-` (ein Token); `X?`; `DBG[...]`;
Anhang `+ amtl. Warnung s. E-Mail/Telegram` (`_AMTL_HINWEIS_SMS_TOKEN`, notification_service.py:72, eine Zeile);
Test-Präfix `[TEST] ` (alert_channel_texts.py:35).

Achtung: Ein reines Split an Leerzeichen ist FALSCH (Kopf mit Leerzeichen, `13-18`, `2,5 h früher`,
Warnorte). Saubere Lösung vermutlich: Renderer liefern Struktur (Liste von Blöcken/Zeilen) und SMS = join mit
" ", Telegram = join mit "\n"/"\n\n" — oder ein Formatierer mit klaren Regeln + Paritäts-Assertion.
In /20-analyse entscheiden.

## Related Files — Telegram-Kurzform-Versandstellen (alle senden heute den SMS-Text unverändert)

| Pfad | Stelle |
|---|---|
| Trip-Briefing | `src/services/notification_service.py:951-967` (`report.sms_text`, parse_mode=None) |
| Trip amtliche Warnung | `src/services/notification_service.py:1556-1566` (`sms_body`) + Entwarn-Kanalwahl :1526 |
| Orte amtliche Warnung | `src/services/notification_service.py:1975-1984` über `official_telegram_text` `src/services/alert_channel_texts.py:211-226` |
| Orte Entwarn-Kanalwahl | `src/services/notification_service.py:633-643` |
| Änderungs-/Radar-Alarm (Trip + Orte) | `src/services/alert_channel_texts.py:150-168` (`TelegramPlan`, `texts.sms_body`); Doku `notification_service.py:2122ff` |
| Orte-Briefing | `src/services/compare_briefing_aufbau.py:243-256` (`compare_kanaltexte_rendern`: kurzform → `[sms]`) |
| Vorschau | `src/services/placements_view_service.py:348` (`kurzstil`) — prüfen, ob Vorschau den Telegram-Text zeigt |
| Ad-hoc-Antworten (Befehle) | `src/services/trip_command_processor.py:555, 891ff` — Kurzform-Kanal-Antworten; prüfen, ob betroffen (vermutlich nicht: eigenes Format §5a) |

SMS-Renderer: `src/output/tokens/builder.py` (`build_token_line`, `_sanitize_stage_name`),
`src/output/renderers/orte_sms.py`, `src/output/renderers/alert/render.py` (`render_sms`, Onset-Token :1307),
`src/output/renderers/alert/official_alerts.py` (`render_official_alert_sms_with_allclears`).

## Existing Patterns / Docs

- `docs/reference/telegram_format.md` (Zeilen 35-55, 75-81, 120ff: Kurzstil), Änderungshistorie Tabelle ~Z. 160.
- `docs/reference/sms_format.md` §3.4e (Telegram-Kurzform folgt SMS-Auswahl), §5b (Orte-SMS), §3.4f/h/i/j.
- Kurzform nie sprachabhängig (ADR-0104).
- Staging-Prüfwerkzeuge `.claude/hooks/_kanal_parser.py` / `kanal_validator.py` parsen Telegram-Kurzform
  evtl. als SMS-Text → Umbau dort braucht PO-`override` (Infrastruktur-Gate)! In /20-analyse prüfen und
  möglichst vermeiden (autarker Auftrag: keine override-Schritte einplanen, wenn vermeidbar), z. B. Parser
  normalisiert Whitespace ohnehin.

## Risks

- Bestandstests/Goldens, die Telegram-Kurzform == SMS-Text byte-gleich prüfen, werden rot → auf
  „normalisiert gleich“ umstellen, Inhaltsaussage in voller Stärke erhalten.
- Golden-Freigabe `fachlich` braucht PO-Vorschau vorher/nachher (gates_und_ratschen.md §Golden-Freigabe).
- Telegram parse_mode=None: Zeilenumbrüche unkritisch; 4096-Grenze irrelevant (SMS ≤160).
- Test-Präfix `[TEST] ` und `+ amtl. Warnung …` dürfen nicht zerrissen werden.

## Analysis

**Type:** Feature (Darstellungsänderung Telegram-Kurzform, Inhalt = SMS unverändert)

### Technical Approach (Tech-Lead-Entscheidung)

**V1 Struktur mit Trenner-Parameter** (Plan-Bewertung 2026-12-03). Die SMS-Renderer halten die Token
ohnehin als Liste und kürzen tokenweise, gemessen am gejointen String. Sie bekommen einen Trenner
(`" "` für SMS, `"\n"` für Telegram-Kurzform). Weil beide Trenner Länge 1 haben, sind alle
Kürzungsentscheidungen identisch → Parität per Konstruktion. Blockgrenzen (Ort/Etappe) werden mit
einem eigenen 1-Zeichen-Marker gebaut und erst am Ende zu `"\n\n"` (Telegram) bzw. `" "` (SMS).
Kopf (`head`/`stage`) bleibt eine Zeile, auch mit Leerzeichen; Token mit innerem Leerzeichen
(`G45->72@Do15 13-18`, `R11:30 2,5 h früher`, `TH:L 12-22 Soelden+Obergurgl`) bleiben eine Zeile.
SMS-Ausgabe muss byte-gleich bleiben (SMS-Goldens unverändert grün).

Verworfen: **V2** (Formatierer zerlegt fertigen SMS-String) — müsste Token-Grammatik duplizieren,
uneindeutig bei Etappennamen mit Leerzeichen (`_sanitize_stage_name` builder.py:52-61 →
`Col de Lar km0-11`), Onset-Text, amtlichen Warnorten; bricht still bei neuen Tokenformen.
V2-Normalisierung nur als Test-Helfer: `re.sub(r"\s*\n+\s*", " ", tg) == sms`.

| Variante | Dateien | LoC | Risiko |
|---|---|---|---|
| V1 Trenner-Parameter | 9-11 (3 Scheiben) | 350-450 | mittel |
| V2 Formatierer | ~6 | 150-220 | hoch (stille Fehlumbrüche) |
| V3 Rückgabe Zeilenliste | 9-11 | 400-500 | mittel-hoch (Schnittstellen str→list) |

### Scheiben (je ≤5 Dateien, ≤250 LoC)

- **A Trip- + Orte-Briefing:** `src/output/tokens/render.py` `_draw` (42-45) sep; `sms_trip.format_sms`;
  `trip_report.py:487-519` + `models.py` (~966) zweites Feld `telegram_kurzform_text` neben `sms_text`;
  `orte_sms.py:274` + `comparison.py:1094-1127` (`_sms_fit_locations`, Blockmarker je Ort);
  `compare_briefing_aufbau.py:253-254`; Versand `notification_service.py:951-961`.
- **B Änderungs-/Radar-Alarm (Trip + Orte):** `alert/render.py` `_fit_tokens_with_overflow` 2012-2034,
  Onset-Zweige 593-599, 1219-1285ff; `alert_channel_texts.py:159-160` (`plan_telegram`);
  Vorschau `compare_alert_preview_service.py:83/240`.
- **C Amtlich + Entwarnung:** `official_alerts.py` `_sms_pack` 2293-2317, Fallback-Leiter 2364-2400,
  Entwarnblock 2890-2924 (`+`-Präfix am ersten Token); `alert_channel_texts.py:211-226`;
  `notification_service.py:1557-1563`, `:1966-1982`.
- **Doku je Scheibe:** `docs/reference/telegram_format.md` (Variantentabelle + Zeilenumbruch-Regel),
  `sms_format.md` §3.4e/§5b Hinweis.

### Affected Files (Change Type)

MODIFY: die oben genannten Produktivdateien; Tests (Byte-Gleichheit Telegram==SMS → normalisiert gleich +
Zeilenstruktur-Assert): test_telegram_kurzstil_trip_briefing.py, test_telegram_kurzstil_trip_alert.py,
test_telegram_kurzstil_compare_official_alert.py, test_alarm_kurzform_unabhaengig_von_kanal_auswahl.py,
test_alert_etappen_praefix_kurzform.py, test_compare_briefing_aufbau.py, test_3172_orte_sms_token_zeile.py,
test_3710_telegram_orte_steckbrief.py, test_3710_telegram_orte_versand.py, test_fix_1767_nowcast_mehrort_kurzform.py,
test_eingangsauswahl_trip_und_vergleich.py, test_selection_conservation_rendered.py;
Goldens: vergleichs_mail/telegram_sms.{de,en}.txt, trip_briefing_aufbau/versand_*_kurzform.telegram.txt,
compare_briefing_aufbau/versand_kurzform.telegram.txt, scheduler_texte (vergleich_kurzform.telegram),
FREIGABE.json-Einträge (Golden-Freigabe `fachlich` braucht PO-Vorschau vorher/nachher).

### Staging-Prüfwerkzeuge (.claude/hooks)

`_kanal_parser.py` splittet an `" "` (114, 198, 253-269), `_telegram_pruefung_orte.py:672` lehnt `"\n"` im
Kurzstil ab, `kanal_validator.py:745-748` prüft Kurzform als SMS-Struktur. Mit Zeilen würde die
Staging-Prüfung der Telegram-Kurzform rot. Minimaler Fix: in `kanal_validator.py::_telegram_texte`
(713-723) Kurzform-Text vor dem Parsen normalisieren (eine Zeile) + Lockerung 672. Braucht
PO-Override (Infrastruktur-Gate) → in der Spec als eigene Scheibe D ausweisen und den Override
zusammen mit der Spec-Freigabe einholen (ein PO-Halt statt zwei).

### Dependencies / Specs

Bestehende Specs mit „Telegram-Kurzform == SMS byte-gleich“: feat_1260_telegram_kurzstil.md (AC byte-identisch),
telegram_kurzform_sms_auswahl_2455.md (AC-5), fast/fix-2455-nachpruefung.md (AC-1/2),
feat_3172_orte_sms_token_zeile.md (AC-7 zeichengleich). Neue Spec löst diese Byte-Gleichheit durch
„normalisiert gleich“ ab (Inhalt unverändert, kein neues ADR, #2422 S5).

### Risks

- SMS-Bytes dürfen sich nicht ändern (Trenner-Default `" "`).
- Onset-Zweige/Fallback-Leiter bauen per f-String → größter Aufwand in B/C.
- Normalisierung `\n\n` → ein Leerzeichen (nicht zwei).
- `[TEST] `-Präfix und `+ amtl. Warnung s. E-Mail/Telegram` je eine eigene Zeile, nicht zerrissen.

### Open Questions (vor Bau klären, technisch)

1. Trip-Briefing-SMS: wirklich genau ein Kopf (eine Etappe)? (format_sms bekommt einen stage_name)
2. Wer liest `report.sms_text` noch (Vorschau `preview_service.py:281`)?
3. Exakte Liste der Byte-Gleichheits-Tests per grep vor Scheibe A.

## Stand Übergabe 2026-12-03 (Phase 6, vor Adversary)

- Lieferschnitt: #3706 = A0 (Staging-Werkzeug-Normalisierung) + A1 (Trip-Briefing). A2/B/C → Folge-Issues
  #3758/#3759/#3760 (in Auftragsliste). Grund: Scope-Guard 250 LoC je uncommitteter Lieferung; Anheben per
  `loc_limit_override` wurde vom Auto-Modus-Klassifizierer abgelehnt — nicht erneut versuchen.
- Implementiert (UNCOMMITTET im Worktree, Commit von src/ braucht Adversary VERIFIED): render.py (Trenner),
  sms_trip.py, trip_report.py + models.py (`telegram_kurzform_text`), notification_service.py (Trip-Kurzform-Versand),
  `.claude/tools/staging_kanal_pruefen.py`, Doku telegram_format.md 1.21 + sms_format.md 2.56, umgestellte Bestandstests,
  RED-Tests A2/B/C als `xfail(strict=True)` mit Issue-Verweis, Spec-Lieferschnitt-Notiz (Spec geändert → PO-Briefing
  neu erzeugen + set-briefing vor Freigabe-/Phase-Gates).
- GREEN: 173 passed (`docs/artifacts/feat-3706-kurzform-zeilen/test-green-output.txt`), auto-green done.
- `qa_gate.py --run` scheitert: kein `qa_gate.test_command` in der Config (Framework-Config, nicht ohne override ändern) —
  Testlauf-Nachweis stattdessen über benannte pytest-Läufe.
- Golden-Freigabe `fachlich` offen (PO-Halt): `tests/golden/trip_briefing_aufbau/versand_{morning,evening}_kurzform.telegram.txt`
  geändert; `tests/test_golden_freigabe.py` rot bis Vermerk in `tests/golden/FREIGABE.json`. Vorschauseite vorher/nachher
  (git show HEAD:<datei> vs. Worktree) dem PO vorlegen, nach seinem Ja vermerken (Beleg #3706).
- Nächste Schritte: Phase 6b Adversary (nur A0/A1-ACs prüfen: AC-1, 6, 7, 8 Etappenkopf, 12, 13, 14, 15, 16;
  übrige laut Lieferschnitt in Folge-Issues), dann Golden-Vorschau an PO, dann /60-validate, /70-deploy.

## Stand Übergabe 2 (2026-12-03, Phase 6b, vor neuem Adversary-Dialog)

- PO hat `approved` getippt: Lieferschnitt A0+A1 freigegeben (Issue-Kommentar #3706); Spec auf A0+A1-ACs eingeengt
  (AC-1,6,7,8,9,12,13,14,15,16; Rest als Tabelle „Folge-Scheiben“ → #3758/#3759/#3760). Briefing neu, registriert.
- Golden-Freigabe `fachlich` vermerkt (FREIGABE.json, Beleg #3706); `tests/test_golden_freigabe.py` grün.
- GREEN auto-freigegeben; `test-run-output.txt` = 177 passed, 11 xfailed (strict, A2/B/C).
- Runde-1-Adversary (alter Spec-Stand) war VERIFIED inhaltlich, scheiterte aber am Gate (offene Nicht-Liefer-ACs);
  Protokoll-Kopie im Scratchpad. qa_gate hat dabei evtl. ein BROKEN persistiert (zählt für den 2×BROKEN-Breaker).
- F001 (AC-9 am Trip-Pfad): strukturell leer — auf dem Trip-Briefing-Pfad entsteht kein Token mit innerem
  Leerzeichen (nur Etappenkopf, AC-8-Test fängt Split-Mutation). `G45->72@Do15 13-18` ist ein Alarm-Token (#3759).
  Adversary soll AC-9 so bewerten (Code-Beleg render.py `_draw` join je Token + Probe), kein Produkt-Eingriff.
- `adversary-dialog.md` ist frisch gescaffoldet (13 offene Punkte) → implementation-validator neu starten, dann
  add-artifact + stamp + `qa_gate.py docs/artifacts/feat-3706-kurzform-zeilen/test-run-output.txt --checklist …
  --infra --no-visual "Backend-Renderer ohne UI"` (Datei-Modus; kein qa_gate.test_command im Projekt), dann
  phase7_validate, Commit, /60-validate, /70-deploy.
