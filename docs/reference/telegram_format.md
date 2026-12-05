---
entity_id: telegram_format
type: reference
version: "1.28"
status: active
created: 2026-10-21
updated: 2026-12-05
tags: [telegram, channel, renderer, inbound, reference]
---

# Telegram-Format — Referenz (Ist-Stand)

> **Hinweis (PO 2026-10-31, ADR-0104):** Die Kurzform (Token-Zeile) von SMS, Premium-SMS und Telegram ist nie sprachabhängig: sie bleibt in jeder Sprache (Konto-Sprache de/en) unverändert und wird nicht übersetzt.

Beschreibt, wie der Kanal **Telegram** heute rendert, versendet und Befehle annimmt. Reiner
Ist-Stand aus dem Code (Stand 2026-10-21), keine Bewertung. Entscheidungen: ADR-0012
(`parse_mode="HTML"`), ADR-0014 (Multi-Bubble, für Kopf/Warnung/Kurzübersicht des Trips seit #3712 durch ADR-0136 abgelöst), ADR-0095 (Kanal-Parität). Kürzel-/Token-Vertrag der
Kurzform: `docs/reference/sms_format.md`.

## 1. Transport

| Eigenschaft | Wert |
|---|---|
| API | Telegram Bot API `sendMessage` / `editMessageText` / `answerCallbackQuery` / `setMyCommands` |
| Empfänger | `telegram_chat_id` aus `user.json` (einziger Schreiber `POST /api/internal/telegram-connect`, #2141) |
| Längenlimit | **4096 Zeichen je Nachricht** (`MAX_MESSAGE_LENGTH`). Länger → gekürzt; bei HTML tag-sicher (`_truncate_html` schließt offene Tags), sonst hart (letzte Sicherung). Kein generisches Aufteilen im Sender; einzig das Radar-Bündel eines Ortsvergleichs teilt der Renderer selbst auf mehrere Nachrichten auf (#3794, §2 „Länge (Radar-Bündel)“) |
| Formatierung | `parse_mode="HTML"` für formatierte Nachrichten (`<b>`, `<pre>`); Nutzdaten laufen durch dieselbe `_esc()`-Maskierung wie E-Mail-HTML (ADR-0012). Default bleibt `parse_mode=None` |
| HTML-Fehler | Antwortet Telegram mit HTTP 400 auf eine HTML-Nachricht, wird **einmal ohne `parse_mode`** nachgesendet (Tags gestrippt, Entities unescaped) |
| Drossel | Sende-Slot je Chat (`telegram_rate_limit_max_per_window`); Wartezeit hart gedeckelt auf 30 s (`SEND_SLOT_MAX_WAIT_SECONDS`); 429 → `retry_after` (Fallback 1 s) |
| Tabellenbudget | `CHANNEL_LIMITS["telegram"]` = max. 8 Tabellenspalten (inkl. Zeit/Ort), 4096 Zeichen |

## 2. Varianten

Der Stil wird je Trip/Vergleich über `report_config.telegram_style` gewählt: `rich` (Default) oder
`kurzform` (#1260).

| Variante | `rich` | `kurzform` |
|---|---|---|
| **Trip-Briefing** | **Multi-Bubble** (ADR-0014, erste Nachricht seit #3712 nach ADR-0136): Folge einzelner `sendMessage`-Aufrufe, `parse_mode="HTML"`. Reihenfolge: **erste Nachricht** (Kopf, ggf. „amtliche Warnungen nicht abrufbar“ und Starkregen-Kurzfristhinweis, Achtung-Block oder „✅ nichts Auffälliges“, „Auf einen Blick“ mit allen konfigurierten Metriken, aufklappbare Datenhinweise; Aufbau siehe Absatz „Erste Nachricht des Trip-Briefings“ unten) → je Segment/Ziel eine `<pre>`-Tabelle → optional Ausblick (Kopf + `<pre>`-Tabelle) → Aktionen-Bubble mit Inline-Keyboard (nur letzte Bubble trägt `reply_markup`). Scheitern Bubbles, folgt ein Hinweis „unvollständig“ | **eine** Nachricht mit dem SMS-Text, seit #3706 ein Token je Zeile (`report.telegram_kurzform_text`, Zeilenumbruch-Regel unten), `parse_mode=None`, keine Bubbles/Knöpfe |
| **Orte-Briefing** (ADR-0134, #3710) | **Kopf-Nachricht + je Ort eine Nachricht** aus `render_compare_telegram()` (`list[str]`), je Nachricht `parse_mode="HTML"`, in Abo-Reihenfolge; Tastatur nur an der letzten, Hinweis „unvollständig“ bei Teilfehler. Kopf: `<b>{Abo}</b> · {Briefing-Art} · {Datum}`, ggf. „⚠️ Amtliche Warnungen aktuell nicht abrufbar …“ (B-L2), Zeile „N Orte: a, b, c“ (`vergleich.telegram.orte_zeile`), Nachhol-Hinweis nur hier; kein Wort „Vergleich“. Ort (Steckbrief): `<b>📍 {Name}</b>`, je amtliche Warnung eine Zeile `{Ampelpunkt} <b>{Name}</b> · {Zeitraum}`, die ersten sieben Werte der Telegram-Liste je eine Zeile „Symbol Label Wert“ (Symbol: siehe Absatz „Symbol je Wertzeile“ unten; Ampelpunkt vorn und Fett um „Label Wert“ nur ab gelb, Ampel wie Mail-Übersicht; Stunde „· 14 Uhr“ / „· 14:00“ statt `@14`), danach die Zeile „Ggü. Vortag: …“ (#3342, nur wenn an und ein Vortag-Stand vorliegt); Rest in **einem** `<blockquote expandable>`: „Weitere Werte“, „ohne Wert: …“ (nur mit gespeicherter Auswahl, B-L4), 3-Tages-Ausblick (Kopf + `<pre>`-Tabelle; Schalter aus/leere Liste → entfällt), Quelle der Warnung, Ersatzquellen-Hinweis. Kein Kürzen über alle Orte; Bausteine `telegram_blocks.py` | SMS-Text der Orte (`render_compare_sms(..., telegram=True)`), eine Nachricht, `parse_mode=None`; seit #3758 je Ort ein Block (`O{n}` erste Zeile, ein Token je Zeile, eine Leerzeile zwischen Orten), `+k Orte` und `X?` je eine Zeile im Schlussblock |
| **Änderungs-/Radar-Alarm** | eine Nachricht aus `alert/render.py::render_telegram()`, `parse_mode="HTML"`; seit #3713 **ein Ereignis je Zeile**: fette Kopfzeile (unverändert), je Ereignis eine Wertzeile und eine eingerückte Ort-/Zeitzeile, Nebenangaben in **einem** `<blockquote expandable>`, Stand kursiv (Aufbau siehe Absatz „Änderungs- und Radar-Alarm, ein Ereignis je Zeile“ unten); Ortsvergleich ggf. je Ort aufgefächert | **eine** gemeinsame Nachricht mit dem SMS-Alarmtext, Vorrang vor dem Fan-out je Ort (#1467 K-6); seit #3759 ein Token je Zeile (`AlertChannelTexts.telegram_kurzform`): Kopf, `Erg` und `UP a>b` je eine Zeile, je Ort ein Block, `[TEST]` erste und `+ amtl. Warnung s. E-Mail/Telegram` letzte eigene Zeile, `+k` eigene Zeile (im Orte-Fall eigener Block), `parse_mode=None` |
| **Nacht-Gewitter-Warnung** (Etappe mit `night_watch`, #16, ADR-0133) | wie Änderungs-Alarm: Kopf wie bisher, Wertzeile `⚡ <b>Gewitter</b> <b>{Stufe}</b>` ohne Vorher-Wert, eingerückt `{Segment} · nachts ab HH:MM` (Katalog `alarm.abweichung.nachts_ab`), `parse_mode="HTML"`; Schwellen-Satz mit Vorher-Stufe im aufklappbaren Block (`Schwelle 1 Stufe · leicht ↑ hoch · Änderung über`), Stand kursiv ohne Vergleichshinweis | SMS-Alarmtext (Kurzform, mehrzeilig seit #3759), normalisiert derselbe Text wie SMS (`sms_format.md` §3.4j, §3.4k) |
| **Amtliche Warnung** | reiche Warnvorlage `render_official_alert_telegram` (+ Entwarnung), `parse_mode="HTML"`, ohne Betreffzeile; seit #3714 **eine Warnung je Block** (Aufbau siehe Absatz „Amtliche Warnung, eine Warnung je Block“ unten), Entwarnung unverändert | SMS-Text, `parse_mode=None` |
| **Befehlsantwort** | Klartext-Bestätigung, optional mit Inline-Keyboard (Zoom-Navigation per `callback_query` + `editMessageText`, #655) | — |

> **Soll ab #3122 ([ADR-0124](../adr/0124-was-steht-wo-eine-tabelle.md), PO 2026-11-17):** (1) Der Block heißt überall „3-Tages-Ausblick“: *gebaut mit B4 (#3155)*, Kopf `telegram.kopf.ausblick` = „3-Tages-Ausblick“ / EN „3-day outlook“ in Trip- und Orte-Telegram; der Ausblick steht nur in dem Briefing, das die eine steuernde Stelle nennt (ohne Tabelle: dieselbe Regel wie in der E-Mail, `show_outlook: false` wirkt auch im Telegram). (2) *Gebaut mit B5, siehe unten.* (3) Die Telegram-Liste wird die Spalte „Telegram“ der Tabelle „Was steht wo“ mit **einer** Reihenfolge für alle Stellen; beim Trip zeigt die Spalte ab der achten Metrik „nur Tageswert“ (Nr. 2, 3). (4) Der Ausblick bleibt **eine** Auswahl für E-Mail und Telegram und bekommt „Morgen-Briefing“/„Abend-Briefing“ auch bei Orten (Nr. 4, 6). (5) Der Kurzstil steht genau einmal unter der Tabelle; ist er an, ruht die Telegram-Spalte und es gilt die SMS-Spalte (Nr. 7). Offen für die Spec: Wirkung von „Einfach“ im Orte-Telegram. Bis zum Bau gilt das hier Beschriebene.

**Erste Nachricht des Trip-Briefings (`rich`, seit #3712, ADR-0136):** `<b>🥾 {Trip}</b>`, dann `{Briefing-Art} · {Datum}` (z. B. „Morgen-Briefing · 29.10.2026“, EN „Morning briefing · 29 Oct 2026“), bei Wetterlage ` · Wetterlage: {Label}` (EN `Air mass`, Label unübersetzt; die frühere Zeile `WL: …` entfällt), Leerzeile, ggf. „amtliche Warnungen nicht abrufbar“ und Starkregen-Kurzfristhinweis (mit Leerzeile danach). Dann `<b>Achtung</b>` (EN `Heads-up`) mit genau den Wertzeilen ab gelb, Zeichen für Zeichen wie unter „Auf einen Blick“, vom schärfsten Wert abwärts, je ergänzt um ` · {Segmente}` (Segmente bzw. Ziel, deren Stundenzeilen die Größe gelb oder schlechter erreichen; keine solche Stunde → kein Zusatz), danach je amtlicher Warnung (Trip-Telegram-Schwelle) `{Ampelpunkt} <b>{Ereignis}</b> · {Zeitraum} · {Umfang}`; ohne Wert ab gelb und ohne Warnung stattdessen `✅ nichts Auffälliges` (EN `✅ nothing notable`). Leerzeile, `<b>Auf einen Blick</b>` (EN `At a glance`) mit je Wert einer Zeile `{Symbol} {Label} {Wert}` (Symbol und Label aus dem Metrik-Katalog, Wert aus derselben Rechnung wie bisher, `@h` als „· 14 Uhr“ / „· 14:00“; Ampelpunkt vorn und Fett um „Label Wert“ nur ab gelb). Am Ende ein `<blockquote expandable>` „Hinweise zu den Daten“ (EN „Notes on the data“): Tages-Fußzeile (`⚡ …`, Sicht, 0°C-Grenze), Ersatzquellen, „Ggü. Vortag“, Kappungshinweis, Quelle(n) der amtlichen Warnung; ohne solche Hinweise entfällt der Block. Die früheren eigenen Nachrichten für Kopf, Hinweise, Warnung und Kurzübersicht entfallen. Die Beispiele `T -5.0@08` / `W 20 W` in den Absätzen unten beschreiben den Wert (Kürzel = Zeile, `@h` = Stunde); im Telegram steht dafür „🌡️ Temperatur -5.0 · 8 Uhr“ usw.

**Zeilenumbruch-Regel der Kurzform (#3706, ab 2026-12-03):** Die Kurzform enthält Zeichen für Zeichen den SMS-Text, steht aber nicht mehr in einer Zeile: ein Wertepaar (Token) je Zeile; der Kopf bleibt eine Zeile, auch mit Leerzeichen (Etappenname inkl. `km0-11`); Token mit innerem Leerzeichen bleiben eine Zeile; je Ort bzw. Etappe ein Block mit genau einer Leerzeile davor. Paritäts-Zusicherung: jede Umbruch-Folge zu einem Leerzeichen normalisiert (`re.sub(r"\s*\n+\s*", " ", tg)`) ergibt exakt den SMS-Text; Kürzung (160) wird an der SMS-Form entschieden, daher entfallen in beiden dieselben Token. Umgesetzt für Trip-Briefing (A1), Orte-Briefing (A2, #3758) sowie Änderungs- und Radar-Alarme (B, #3759; Trip und Orte, Versand und Vorschau, Kürzung `+k` positionsgleich zur SMS); amtliche Warnungen folgen (C, #3760) und sind bis dahin einzeilig. Die Staging-Prüfung (`.claude/tools/staging_kanal_pruefen.py`) normalisiert die Kurzform vor dem Validator. Spec: `docs/specs/modules/feat_3706_telegram_kurzform_zeilen.md`.

**Name „Orte“ (seit #3122 B5, ADR-0124 Nr. 10; Kopf seit #3710):** Das Wort „Vergleich“ und „ORTS-VERGLEICH“ kommen im Telegram nicht vor. Die Kopf-Nachricht des Orte-Briefings trägt seit #3710 `<b>{Abo-Name}</b> · {Briefing-Art} · {Datum}` plus die Zeile „N Orte: …“ (der frühere Titel `ORTE — {Abo-Name}` entfällt im Telegram; Katalog `vergleich.kopf.titel` bleibt für die Mail). Die Kurzform (SMS-Text) hat seit #3172 keinen Kopf und keine Ortsnamen (`sms_format.md` §5b).

**Kurzstil der Orte = Token-Zeile der Trip-SMS (seit #3172, ADR-0125):** Der Kurzstil eines Orte-Abos sendet die Orte-SMS, und die schreibt je Ort dieselbe Token-Zeile wie die Trip-SMS, die Orte nummeriert wie Etappen, ohne Kopf und ohne Namen, z. B. `O1 D15/19 W30@10(43@16) O2 D16/20 W31@10(44@16) O3 D17/21 W32@10(45@16)`. Die frühere Zellform (`Aabenraa D 19C W 43 km/h +21`) mit den Zählern `+N`/`?N` ist abgelöst; `-` heißt geprüft und unauffällig, `?` kein Wert. Regeln: `sms_format.md` §5b/§6.

**Hervorhebung im Trip-Briefing (Profil-Ampel, #2792 S1c-4b):** Die Hervorhebung folgt der Profil-Ampel des Abos, nicht mehr `sms_threshold`: Spitzenwert `@{h}` ab gelb oder schlechter (beidseitig), Gewitter ab „leicht“, Temperatur mit Stunde nur ab Gelb. Die Regeln stehen in `sms_format.md` §3.2 und §3.2a.
- **`kurzform`:** sendet den SMS-Text, daher gilt der Token-Vertrag der SMS unverändert.
- **`rich`:** behält sein eigenes Zeilenformat (Symbol, Leerzeichen, Wert, Temperatur mit Dezimalstelle, zweistellige Stunde), z. B. `T -5.0@08` und `G 30@04` (Fixture `tests/fixtures/befehl_antwortzeit/golden_berichte.json`). Dieselben Hervorhebungsregeln gelten, nur die Schreibweise ist eine andere.
- Die Alarm-Stundenzeilen (Änderungs-Alarm) nutzen dieselbe Ampel des Abos. Seit 2026-11-29 (#3556) steht über ihnen die Überschrift „Stunden (vorher → jetzt)“ (EN „Hours (before → now)“) und deutsche Zahlen haben ein Dezimalkomma; die Kurzform (SMS-Text) bleibt Punkt-Dezimal.
- **Seit #2799 S7a2** tragen auch Bewölkung (`CT`), tiefe Wolken (`CL`) und Taupunkt (`DP`) die Marke `@{h}` ab Gelb. **Sonnenstunden nur als Tageswert:** „Auf einen Blick“ zeigt die Tagessumme (Roh `SU 0.5 h`, Einfach das Tageswort, z. B. `SU trübe`); ist sie nach der Ampel gelb oder schlechter, trägt sie die Marke der sonnigsten Stunde (`SU 0.5 h@10`). Stündliche Sonnenwerte (Segment-Tabellen) tragen nie eine Marke (`AMPEL_BESTANDSAUSNAHMEN["telegram_stunde"]`).
- **Seit #2799 S7a3a** folgt die Schneehöhe (`SD`) der Ampel mit Grenze „unten“: die Marke `@{h}` steht nur bei Stufe gelb oder schlechter, an der Stunde des Minimums (z. B. `SD 25@10-60` unter Skitouren). Vorlagen ohne Schneehöhen-Grenze (allgemein, wandern usw.) zeigen die Zeile ohne Marke (`SD 5-45`, vorher `SD 5-45@13` mit der Stunde des Maximums).
- **Seit #2799 S7a3b** ist die Nacht-Tiefsttemperatur Ampel-Metrik (Mail-Pille „Nacht“). Die feste Nacht-Zeile (`N -4.0`, nur abends, nur ohne gewählte Temperatur) und die Nacht-Untergrenze der T-Zeile tragen **keine** Stufenmarke: der Nachtwert hat keine Stunde. Ausgabe unverändert.
- Vergleichs-Telegram (`render_compare_telegram`, #3047 Runde 7 B-L3): Eine Zeile auf **Einfach** trägt bei Ampel-Größen die Marke `@{h}` wie das Trip-Telegram, wenn der Tageswert nach der Ampel des Ortsvergleichs gelb oder schlechter ist; `h` ist die Spitzen- (obere Grenze) bzw. Tiefststunde (untere Grenze) der Stundenwerte in Ortszeit, z. B. `Böen mäßig@14`. Grün: keine Marke. Roh bleibt unverändert. **Seit 2026-11-28 (#3260 S1c, ADR-0127):** die Marke folgt dem Katalog `metric_catalog.STUNDEN_MARKE` (`stunden_marke_erlaubt()`): nur Wind, Böen, Regen und Regenwahrscheinlichkeit tragen sie. Windrichtung trägt keine Marke, auch nicht bei Ampel-Färbung (Vorlage Radtour).

**Bezugszeitraum der Kurzübersicht (`rich`, Trip, #3047 Runde 7 B-L1):** Alle Zeilen der Kurzübersicht werden über das eingestellte Tagesfenster bewertet (Standard 4–19 Uhr, sonst `day_window_start_hour`/`_end_hour`, ADR-0035), aus derselben Punktmenge wie SMS und Mail: Gehzeit der Etappen ab Fensterbeginn, nach der Ankunft das Ziel bis Fensterende. Spitzenwert und `@{h}` stimmen damit mit der SMS überein (Fenster 10–19: `G 60@16` ⇔ SMS `G45@10(60@16)`, nie eine Stunde vor 10; Standard: `R 2.0@04` ⇔ SMS `R2.0@4`). Seit #3091 (PO 2026-11-30) gilt das auch für Temperatur und gefühlte Temperatur (vorher Gehzeit-Spanne, #1417), abends mit dem Nachtwert als Untergrenze. Die frühere Regel „nur Gewitter wechselt aufs Fenster, alle anderen Größen bleiben bei der Gehzeit“ (#1498) ist damit abgelöst (ADR-0095). Die Segment-Tabellen zeigen seit #3091 die Stunden des Tagesfensters (erster Teil ab Fensterstart, letzter bis Ankunft bzw. Fensterende), dieselben Stunden wie die Etappentabelle der Mail; Stunden nach der Ankunft stehen im Nachtblock der Mail.

**Roh/Einfach je Zeile im Trip-Briefing (`rich`, #3063 Punkt 2, #3047 Runde 7 AC-22):** „Auf einen Blick“ und Segment-Tabellen formatieren jede Zeile der Telegram-Liste nach ihrer Roh/Einfach-Wahl, mit derselben Regel wie die Mail (`build_format_modes` der Telegram-Liste an `fmt_val`). Beispiel Windrichtung: Roh `WD 250°`, Einfach `WD W` (Einfach und mit Wind gewählt: in der Windzeile `W 20 W`). Bewölkung: Roh `CT 70`, Einfach Wolkensymbol. Regenwahrscheinlichkeit (seit #3156): Roh `PR 60`, Einfach die Wortstufe (Skala 25/50/75, z. B. `PR wahrscheinlich`).

**Ampel je Ort im Orte-Telegram (seit #2799 S7b1c, 2026-12-02):** Wertzeilen und Ausblick jeder Ort-Nachricht (#3710) folgen der Ampel dieses Orts mit seiner Ortshöhe als Bezug (`ampel_mit_bezug`). Die Übersicht der Mail bleibt bei der Preset-Ampel; ohne Preset entsteht die Nachricht ohne Stufenzeichen. Bis zur Aktivierung in S7b2 ist die Ausgabe byte-gleich.

**Symbol je Wertzeile im Orte-Telegram (seit #3710, ADR-0134):** Jede Wertzeile der Ort-Nachricht (sichtbar und im aufklappbaren Rest) beginnt mit dem Symbol der Metrik aus dem Metrik-Katalog (Feld `symbol` in `src/app/metric_catalog.py`), danach Label und Wert. Fehlt das Symbol im Katalog, beginnt die Zeile mit dem Label. Ab gelb steht der Ampelpunkt vor dem Symbol (`🟡 Symbol **Label Wert**`).

**Roh/Einfach im Orte-Telegram und Orte-Klartext (#3156, ADR-0124 Nr. 5):** Ein gespeichertes Einfach (`channel_layouts.telegram` bzw. `.email`) wirkt nur, wo `metric_catalog.STELLEN_ZWEI_FORMEN` für diese Metrik die Stelle nennt. Regenwahrscheinlichkeit zeigt damit auf Einfach die Wortstufe; Gewitter hat im Telegram nur eine Form und zeigt wie bisher das Stufenwort.

**Quelle der Telegram-Liste (Trip, #3098, ADR-0121 Nachtrag 3c):** Menge, Folge und Roh/Einfach je Zeile kommen aus dem Kanal-Listen-Resolver (`resolve_channel_lists(...).telegram`), nicht mehr aus der Kanal-Kaskade im Renderer. Der Adapter `telegram_metric_configs` (`src/output/renderers/email/helpers.py`) übersetzt die Zeilen in die Darstellungsform des Renderers; die Telegram-Kanal-Ebene wird danach nicht erneut kaskadiert. Die zugestellte Nachricht bleibt unverändert (Golden `tests/golden/telegram_briefing/`). Das Orte-Telegram liest seit #3057 aus demselben Resolver.

**Kappungshinweis (`rich`, Trip, #1741):** Bei mehr als 7 Zeilen zeigt die Tabelle die ersten 7 stündlich, alle Zeilen stehen in „Auf einen Blick“; der Hinweis „… +N weitere Wettergrößen nur als Tageswert (Telegram-Limit)" steht in der Kontosprache (`allgemein.telegram_limit.route.*`, en „… +N more weather values as daily value only (Telegram limit)", #3047 Runde 7).

**Änderungs- und Radar-Alarm, ein Ereignis je Zeile (`rich`, seit #3713, PO-Entscheidung 4 aus #3710):** Ein Baustein für Trip und Orte (`_telegram_event_zeilen`, #1170). Aufbau: fette Kopfzeile wie bisher (Vorschau der Push-Benachrichtigung), Leerzeile, je Ereignis zwei Zeilen, dann **ein** `<blockquote expandable>`, beim Änderungs-Alarm zuletzt die Stand-Zeile kursiv (`<i>Stand: heute 06:00 · verglichen mit …</i>`).
- **Wertzeile (Zeile 1):** `{Symbol} <b>{Name}</b> {alt} → <b>{neu}</b> {Pfeil}`; Symbol aus dem Metrik-Katalog (`telegram_blocks.symbol`, unbekannt → kein Symbol). Einzel-Alarm mit Einheit an beiden Werten (`45 km/h → <b>72 km/h</b> ↑`), Mehrfach-Alarm Einheit nur am neuen Wert (`45 → <b>72 km/h</b> ↑`). Ampel-Ereignis zusätzlich ` · gelb → <b>orange</b>`; Hagel-Aussage (` · Hagel: ja`) bleibt an Zeile 1.
- **Ort-/Zeitzeile (Zeile 2):** eingerückt mit vier geschützten Leerzeichen (`telegram_blocks.EINZUG`), `{Segment bzw. Ort} · {Zeitbezug}` wie `Wo & wann` der Mail; Namen maskiert.
- **Beginn-Verschiebung:** `⏱ <b>{Name}-Beginn</b> 14:00 → <b>11:30</b>`, eingerückt `2,5 h früher · Segment 3`.
- **Radar:** Zeile 1 `🌧️ <b>Regen</b> in 25 Min` bzw. `⚡ <b>Gewitter</b> …` (kein Vorher-Wert), Zeile 2 `{Ort/km} · {Beginn} · {Ende}`; läuft der Regen bereits, steht „läuft bereits“ nur in Zeile 1. Bezugszeile eines Nachtrags („Ergänzung zur amtlichen Warnung“) bzw. Verschärfungszeile bleibt sichtbar direkt unter dem Kopf. Radar trägt wie bisher keine Stand-Zeile.
- **Aufklappbarer Block:** Änderung: Schwellen-Satz `Schwelle 20 km/h · Änderung über` (nur Einzel-Alarm; beim Nacht-Gewitter mit der Vorher-Stufe, `Schwelle 1 Stufe · leicht ↑ hoch · Änderung über`), bei Ampel der volle Farbsatz wie in der Mail, „Bis jetzt/Ab jetzt“ (Einzel-Alarm mit Restmenge), je Ereignis mit Stunden (Mehrfach-Alarm mit Namen davor) „Stunden (vorher → jetzt)“ und eine `<pre>`-Tabelle mit den Stundenzeilen und „betroffen …“. Radar: Reichweite, Unschärfe, Nass-Zonen, Ausdehnung, „Gewitter ungeprüft“ in einer Zeile, dann `Intensität: …` und `Quelle: …`; Bündel je Ort `{Ort}: {Details · Intensität}` und die Quelle genau einmal. Ein leerer Block entfällt.
- **Länge (Änderungs-Alarm, `_render_telegram_aenderung`):** Der Renderer hält die Nachricht unter 4096 Zeichen abzüglich 200 Zeichen Reserve (amtlicher Block) und Test-Präfix (`_TELEGRAM_BUDGET`), damit `_truncate_html` nicht greift. Reicht das nicht, werden zuerst die Stundenzeilen des **letzten** Ereignisses gekappt (die stärksten bleiben), dann des vorletzten; je gekapptem Ereignis steht im Block „… +N weitere Stunden in der E-Mail“ (Katalog `alarm.telegram.stunden_gekuerzt`). Kopf, Ereigniszeilen, Schwellen-/Farbsatz und Stand-Zeile werden nie gekürzt; sind nach dem Kappen aller Stundenzeilen die Ereigniszeilen allein zu lang, greift die Kürzung von `_truncate_html` (tag-sicher).
- **Länge (Radar-Bündel, #3794):** Passt das Bündel ins `_TELEGRAM_BUDGET`, bleibt es eine Nachricht, Zeichen für Zeichen wie vorher. Sonst verteilt `render_telegram_parts` ganze Orte (Zweizeiler und Detailzeile im aufklappbaren Block desselben Teils) in Reihenfolge auf mehrere Nachrichten ≤ Budget; Kopf je Teil `Regen-Alarm: N Orte · Teil i/m` / `Rain alert: N locations · part i/m` (Katalog `alarm.regen.buendel_teil`, N = alle Orte), Bezugs-/Verschärfungszeile und Quelle in jedem Teil, `[TEST] ` vor jedem Teil. Versand als eigene Blasen über den Mehrblasen-Weg (`fan_out`); scheitert ein Teil, geht der Hinweis „unvollständig“ hinaus. Die Alarm-Vorschau zeigt dieselben Teile. Kurzform, E-Mail, SMS, Premium-SMS unverändert.
- E-Mail, SMS, Premium-SMS und Langform bleiben Zeichen für Zeichen unverändert. Die Kurzform ist seit #3759 mehrzeilig (Abschnitt „Alarm-Kurzform“ unten). Spec: `docs/specs/modules/feat_3713_alarm_telegram_zeilen.md`.

**Amtliche Warnung, eine Warnung je Block (`rich`, seit #3714, PO-Entscheidung 4 aus #3710):** Ein Renderer für Trip und Ortsvergleich (`render_official_alert_telegram`, DTO `OfficialAlertNotice`, #1170), DE und EN. Aufbau:
- **Kopfzeile** unverändert (`<b>{Präfix} · [{einheitlicher Umfang} · ]{Warnstufe|höchste Stufe} {WORT} (N/3)</b>`, Lagebericht `… · Lawinenstufe 3+`).
- **Je Warnung ein Block** (Reihenfolge wie bisher, höchste Stufe zuerst): Zeile 1 `{Ampelpunkt} <b>{Name}</b>` (Ampelpunkt der Stufe, Stufe 1 trägt 🟢); Zeile 2 eingerückt (`telegram_blocks.EINZUG`) `{Label-Rest} · {Zeitraum}`; Zeile 3 eingerückt `📍 {Umfang}`, nur wenn der Umfang nicht einheitlich ist (sonst steht er im Kopf) und nicht im Ortsvergleich je Ort (`show_scope=False`). Der Name ist der Anzeige-Titel bis zum **ersten** „ · “ (Lagebericht: `Lawinenstufe 3+ (erheblich) oberhalb Waldgrenze (vormittags)`, Rest `Triebschnee, Altschnee`); Titel mit „—“ (`Zugang gesperrt — Monts Toulonnais`) bleiben ganz. Fehlen Rest und Zeitraum, entfällt Zeile 2 (kein Platzhalter).
- **Quellenzeile** sichtbar unter den Blöcken.
- **Ein** `<blockquote expandable>` mit Titelzeile „Quellen“ / „Sources“ (Katalog `warnung.telegram.quellen`): Bulletin-Links (Lawinenlagebericht), Maßgeblichkeits-Hinweise und Quellsprach-Hinweis, vollständig. Ohne solche Angaben entfällt der Block.
- Alle Nutzertexte laufen durch `telegram_blocks.esc`. Im Änderungs-Alarm wird der angehängte amtliche Text im Telegram maskiert (`&`, `<`, `>`), der Mail-Klartext bleibt unverändert; die Block-Form dort folgt in #3797.
- **Entwarnung** (`render_official_allclear_telegram`) bleibt unverändert: `<b>{Präfix} · Entwarnung</b>`, je Ereignis eine Zeile `Gefahr · Region · Umfang: Stufe 3 → 1`. E-Mail, SMS, Premium-SMS und Kurzform bleiben Zeichen für Zeichen unverändert. Spec: `docs/specs/modules/feat_3714_warnung_telegram_bloecke.md`.

**Radar-Alarm im Ortsvergleich mit mehreren Orten (#1767, Layout seit #3713, Teilung seit #3794):** `rich` sendet das Bündel als **eine** Nachricht, solange sie ins Längenbudget passt. Kopf `<b>Regen-Alarm: N Orte</b>` (Katalog `alarm.regen.buendel`), danach je Ort ein Zweizeiler (`🌧️ <b>Regen</b> in 5 Min`, eingerückt `Zermatt · ab 14:05`), sortiert nach Beginn; im aufklappbaren Block je Ort `Zermatt: leichter Regen` und einmal `Quelle: …`; kein Namens-Join im Kopf, kein `km 0–0`. Passt es nicht, geht es als mehrere Nachrichten „Regen-Alarm: N Orte · Teil i/m“ (Katalog `alarm.regen.buendel_teil`) hinaus: ganze Orte in Reihenfolge, jeder Ort genau einmal, Bezugs-/Verschärfungszeile und Quelle in jedem Teil; scheitert ein Teil, folgt der Hinweis „unvollständig“. `kurzform` sendet den SMS-Alarmtext `1:R@14:05 3:R@14:40` (`sms_format.md` §3.4i), immer eine Nachricht mit allen Orten, je Ort ein Block mit einem Token je Zeile (#3759). Ein auslösender Ort unverändert.

**Alarm-Kurzform, Zeilenumbruch (`kurzform`, seit #3759, Scheibe B aus #3706):** Änderungs- und Radar-Alarm (Trip und Orte) stehen nicht mehr als eine lange Zeile. Der Kopf (z. B. `S3 Ziel:`) steht allein in der ersten Zeile, danach jedes Wertepaar (Token) in einer eigenen Zeile. Im Ortsvergleich beginnt jeder Ort nach dem ersten nach einer Leerzeile in einem eigenen Block. `[TEST]` steht allein in der ersten Zeile, der Hinweis `+ amtl. Warnung s. E-Mail/Telegram` als letzte Zeile, der Überlauf ` +k` in einer eigenen Zeile. Token mit innerem Leerzeichen (z. B. `G45->72@Do15 13-18`) bleiben in einer Zeile. Der Inhalt ist identisch zur Alarm-SMS (normalisiert, Zeilenumbrüche als Leerzeichen gelesen), ohne parse_mode, nie übersetzt (ADR-0104). Spec: `docs/specs/modules/feat_3759_alarm_kurzform_zeilen.md`.

**Kopfzeile im Ortsvergleich-Alarm (#2598):** der Ortsname steht genau einmal, ohne Kilometerangabe; Ereigniszeilen nennen den Ort statt `km 0–0`. Änderung 1 Ort: `<b>Ort Eins · ↑ Böen</b>`, eingerückte Zeile `Ort Eins · stärkste Stunde 14:00`; Bündel: `<b>Ort Eins, Ort Zwei · 2 über Schwelle</b>`; Beginn-Verschiebung (seit #3713 als Zweizeiler): `⏱ <b>Gewitter-Beginn</b> 12:00 → <b>10:00</b>`, eingerückt `2 h früher · Ort Eins`; Radar 1 Ort: `<b>Ort Eins · Regen in 30 Min</b>`. Trip unverändert (`<b>GR20 · Segment 3 · ↑ Böen</b>`).

**Stundenzeilen im Änderungs-Alarm (`rich`, #1737; seit #3713 im aufklappbaren Block als `<pre>`-Tabelle):** Je Ereignis steht je betroffener Stunde eine Zeile `HH:MM | alt → neu` (Ortszeit), dieselben Stunden wie in der E-Mail. Trip: Zellformat (ROH oder EINFACH) des Telegram-Briefings desselben Trips; Ortsvergleich: Werte roh, nur unter betroffenen Orten. Höchstens 6 stärkste Stunden in Zeitfolge plus Hinweiszeile „betroffen HH:MM–HH:MM"; Summen-Metriken tragen die Summe in der Kopfzeile. Ohne Anker nur der neue Wert, ohne Stundenreihe unverändert. Seit #3556 steht über den Zeilen die Überschrift „Stunden (vorher → jetzt)“ / „Hours (before → now)“ (Katalog `alarm.abweichung.stunden_kopf`, nur wenn eine Zeile einen Vorher-Wert hat), reine Zahlen tragen in Deutsch ein Dezimalkomma. Nur Daten, keine Empfehlung. Die Kurzform (`kurzform`) sendet den SMS-Alarmtext mit der Zeitspanne `HH-HH` (`sms_format.md` §3.4f).

**Farbsatz im Änderungs-Alarm (#2793 S2b):** Für Ampel-Metriken trägt `rich` dieselben Farbsätze wie die E-Mail (Katalog `alarm.ampel.*`, z. B. „Böen von gelb auf orange verschärft: 40 km/h → 55 km/h", Entwarnung „Entwarnung Böen: von orange auf gelb entspannt (…)"; Ampelwort seit #3631), statt der Schwellen-Zeile; die Stand-/Vergleichszeile bleibt. Seit #3713 steht der Farbsatz im aufklappbaren Block, die Wertzeile zeigt Zahlen und Farbwechsel (`40 km/h → <b>55 km/h</b> ↑ · gelb → <b>orange</b>`). `kurzform` sendet den SMS-Alarmtext mit dem Farbpaar `:{X}>{Y}` und seit #3556 mit der Anzeige-Rundung der Metrik in der Token-Zahl (Niederschlag `R4.6->5.4`, Punkt-Dezimal) (`sms_format.md` §3.4h). Nullgradgrenze und Beginn-Verschiebung (D4) unverändert.

## 3. Befehlseingang (Inbound)

Telegram **hat** einen Befehlseingang — push-basiert, kein Poll-Job (`inbound_telegram_poll`
entfernt, #637/#1369).

- **Weg:** Telegram → `POST /api/webhooks/telegram/inbound` (Go, öffentlich; einziger
  Auth-Träger ist der Header `X-Telegram-Bot-Api-Secret-Token`, kein Secret im Pfad, #1814;
  die frühere Route mit Secret im Pfad ist entfernt) →
  `POST /api/internal/telegram-webhook` (Python, Dedupe über `update_id`) →
  `InboundTelegramReader._process_update`.
- **Nutzerzuordnung:** über die Chat-ID (`lookup_user_by_telegram_chat_id`), nie Fallback auf
  `default`.
- **Eingabeformen:** Freitext-Befehle ohne Präfix und Slash-Befehle aus dem Bot-Menü
  (`BOT_COMMANDS`, deutsch + englisch, z. B. `/heute`, `/morgen`, `/jetzt`, `/gewitter`, `/strecke`,
  `/ruhetag`, `/status`, `/pause`, `/skip`, `/stop`, `/weiter`, `/kuerzel`, `/report`,
  `/startdatum`); Inline-Knöpfe liefern `callback_query`. Das Bot-Menü wird beim Start des
  Python-Core gesetzt (`_init_telegram_bot_menu`).
- **Verarbeitung/Antwort:** gemeinsamer `TripCommandProcessor` (`channel="telegram"`), Antwort über
  `send_command_reply_telegram` an denselben Chat. Telegram-Antworten tragen Emojis
  (`with_emoji = channel == "telegram"`), Ad-hoc-Verläufe ausgeschrieben (nicht Kurzform, s.
  `sms_format.md` §5a).

## Sprache

Telegram hat zwei Stile. Die Sprache folgt dem Stil und dem Befehlswort (ADR-0104 Nr. 5).

**Normalstil** (Trip- bzw. Ortsvergleich-Ziel ohne `telegram_style == "kurzform"`): Briefings, Hinweise
und Antworten stehen in der **Kontosprache** (`resolve_user_lang`). Ein englisches Befehlswort (z. B.
`TODAY`, `RESTDAY`) ergibt eine englische Antwort, auch bei deutschem Konto (`telegram_englisch`,
`src/services/trip_command_processor.py`).

**Kopfzeile des Trip-Briefings (#3052):** Die Briefing-Art steht in der Kontosprache, seit #3712 als „Abend-Briefing · 15.07.2026“ (de) bzw. „Evening briefing · 15 Jul 2026“ (en; Katalog `mail.kopf.briefing`, vorher „Abend 15.07.2026“). Sie kommt aus demselben Katalog wie die Mail (`mail.kopf.typ_morning|evening|alert`) über den gemeinsamen Helfer `briefing_typ()` in `src/output/renderers/briefing_typ.py`; Mail und Telegram zeigen damit dieselbe Art. Unbekannte Typen fallen auf die Großschreibung des Typnamens zurück. Das Datum steht seit #3591 in der Kontosprache (`fmt_date_numeric` aus `src/i18n/format.py`, en „29 Oct 2026“, de „29.10.2026“) und bleibt in Ortszeit (#397). Die Warnzeile behält ihr Format (`Thu 29 Oct` / `Do 29.10.`).

**Stufenwörter (#2784):** Gewitter-Stufe (z. B. „leicht" / „light"), Wind- und Regen-Adjektive folgen der Kontosprache in Fußzeile, Kurzübersicht, Segment-Tabellen des Briefings und in den Stundenzeilen des Änderungs-Alarms. Auch der Gewitterteil der Ausblick-Zeile (Stufenwort und Auslöser, z. B. „⚡medium@13 · CAPE, Lightning density“) folgt seit #3589 der Kontosprache; die frühere Ausnahme #2665 ist aufgehoben (ADR-0104 Nr. 5). Kürzel (`TH`, `VS`, `FZ`) bleiben in jeder Sprache unverändert. Der Kopf der Zeitspalte in der Segment-Tabelle ist dagegen kein Kürzel, sondern Nutzertext und folgt der Kontosprache über den Katalogschlüssel `telegram.tabelle.zeit` (Deutsch „Zt“, Englisch „Hr“; zweistellig wegen der 32-Zeichen-Tabellenbreite, #3014).

**Niederschlagsart (#3139, 2026-11-21):** Im Trip-Briefing steht die Niederschlagsart als Wort der Kontosprache (DE Regen / Schnee / Mischniederschlag / Eisregen, EN Rain / Snow / Mixed precipitation / Freezing rain), nie als Programmname. Gilt auch im Modus Roh, ohne Ampel; fehlender Wert `–`. Quelle: `precip_type_label()` in `src/output/metric_format.py`, Katalog `vergleich.niederschlagsart.*`. Das Protokollkürzel `PT:R/S/M/G` in SMS, Premium-SMS und Kurzform bleibt unübersetzt.

**Kurzstil** (`telegram_style == "kurzform"`): die Kurzform bleibt in jeder Sprache unverändert, Kürzel
und Befehlswörter eingeschlossen. Die Antwort ist englisch wie bisher; der Konto-Wert ändert nichts an
der Token-Zeile.

**Befehlswörter:** beide Sprachen werden erkannt (`wort` und `wort_en` aus `_COMMAND_SPECS`). Das
Bot-Menü (`BOT_COMMANDS` in `src/output/channels/telegram.py`) zeigt die Befehle deutsch und englisch;
das Menü ist botweit und bleibt deutsch (P7 #2669, Known Limitations); die Zeilen tragen
`# i18n-fest` (#2751, `docs/reference/gates_und_ratschen.md`, Abschnitt „i18n-Ratschen").

**Woher:** Katalogbereiche `telegram.*`, `inbound.*` und `allgemein.*` (`src/i18n/messages/{de,en}/`).

**Prüfung:** Golden-Tests `tests/golden/telegram_briefing/` und `tests/test_telegram_briefing_golden.py`
(deutsche Ausgabe byte-genau); Kurzform-Token über `tests/test_metric_tokens_eingefroren.py`.

## 4. Quelle im Code

| Was | Datei:Zeile |
|---|---|
| Längenlimit 4096 | `src/output/channels/telegram.py:25` |
| Tag-sichere Kürzung | `src/output/channels/telegram.py:53` (`_truncate_html`) |
| Bot-Menü-Befehle | `src/output/channels/telegram.py:132` (`BOT_COMMANDS`), `:691` (`set_my_commands`), `api/main.py:72` |
| Sende-Drossel | `src/output/channels/telegram.py:327` (`_reserve_send_slot`) |
| Versand + 400-Fallback ohne `parse_mode` | `src/output/channels/telegram.py:474`, `:534`, `:560` |
| Zoom-Navigation | `src/output/channels/telegram.py:637` (`edit_message_text`), `:668` (`answer_callback_query`) |
| Bubble-Datentyp / Briefing-Renderer | `src/output/renderers/narrow.py:380`, `:659` (`render_telegram_bubbles`) |
| Erste Nachricht Trip (ADR-0136): Aufbau / Achtung-Block / Datenhinweise | `src/output/renderers/narrow.py:1266` (`_erste_nachricht`), `:1232` (`_achtung_zeilen`), `:1249` (`_datenhinweise`), `:500` (`_amtliche_warnungen`); Bausteine `telegram_blocks.py` (`warn_zeile`, `wert_zeile`, `aufklappbar`, `pre_tabelle`) |
| Kopf Briefing-Art (Nutzersprache) | `src/output/renderers/narrow.py:781`, Helfer `src/output/renderers/briefing_typ.py:10` (`briefing_typ`, mit Mail geteilt) |
| Hinweis „unvollständig“ | `src/output/renderers/narrow.py:640` |
| Spalten-/Zeichenbudget | `src/output/renderers/channel_layout.py:48` |
| Trip-Telegram-Liste (Resolver) / Adapter | `src/output/renderers/trip_report.py:148` (`_telegram_rows`), `src/output/renderers/email/helpers.py:1283` (`telegram_metric_configs`) |
| Briefing-Versand (kurzform / Bubble-Schleife) | `src/services/notification_service.py:786`, `:804` |
| Orte-Renderer / -Versand (ADR-0134) | `src/output/renderers/comparison.py` (`render_compare_telegram`), `src/output/renderers/telegram_blocks.py`, `src/services/notification_service.py` (`_send_compare_telegram`) |
| Alarm-Renderer / -Versand | `src/services/alert_channel_texts.py` (`AlertChannelTexts.telegram_kurzform`, `plan_telegram(style="kurzform")`, #3759), `src/output/renderers/alert/render.py` (`render_telegram`, `render_telegram_parts` + `_tg_buendel_teile` für das Radar-Bündel (#3794), `_render_telegram_aenderung`, `_telegram_event_zeilen`, `_render_telegram_onset`, `_render_telegram_onset_multi`; Bausteine `telegram_blocks.py`: `symbol`, `EINZUG`, `aufklappbar`, `pre_tabelle`), `src/services/notification_service.py` (`send_deviation_alert`, `send_radar_alert`, `send_multi_location_radar_alert`) |
| Amtliche Warnung | `src/output/renderers/alert/official_alerts.py` (`render_official_alert_telegram`, `_label_teilen`, `render_official_allclear_telegram`), `src/services/notification_service.py` (`send_official_alert`, `_embed_official_notices`) |
| Webhook Go / Python | `internal/handler/telegram_webhook.go:39`, `internal/router/router.go:171`, `api/routers/webhook.py:53` |
| Inbound-Verarbeitung | `src/services/inbound_telegram_reader.py:159`, `:408`, `:582` |
| Befehlsantwort | `src/services/notification_service.py:2153` |

## 5. Änderungen

| Version | Datum | Änderung |
|---|---|---|
| 1.28 | 2026-12-05 | Kurzform-Zeilenumbruch Änderungs- und Radar-Alarm (#3759, Scheibe B aus #3706): Kopf, `Erg`, `UP a>b` und jedes Token je eine Zeile, je Ort ein Block, `[TEST]` und amtlicher Hinweis je eigene Zeile, `+k` eigene Zeile; normalisiert gleich der Alarm-SMS. SMS, Premium-SMS, Langform, E-Mail unverändert. |
| 1.27 | 2026-12-04 | Amtliche Warnung (#3714, Scheibe E von #3710): eine Warnung je Block (Ampelpunkt und fetter Name, eingerückt Label-Rest und Zeitraum, dann 📍 Umfang), Links und Hinweise in einem aufklappbaren Block „Quellen“/„Sources“, Quellenzeile sichtbar; angehängter amtlicher Text im Änderungs-Alarm maskiert. Kopfzeile, Entwarnung, E-Mail, SMS, Premium-SMS und Kurzform unverändert. |
| 1.27 | 2026-12-04 | Kurzform-Zeilenumbruch Orte-Briefing (#3758, Scheibe A2 aus #3706): je Ort ein Block, ein Token je Zeile, `+k Orte`/`X?` je eine Zeile; normalisiert gleich der Orte-SMS. SMS, Premium-SMS, Langform, E-Mail unverändert. |
| 1.26 | 2026-12-04 | Radar-Bündel (#3794): zu lange Bündel gehen als mehrere Nachrichten „Teil i/m“ mit ganzen Orten hinaus statt still gekürzt; Bündel, die in eine Nachricht passen, unverändert. Kurzform, E-Mail, SMS, Premium-SMS unverändert. |
| 1.25 | 2026-12-04 | Änderungs- und Radar-Alarm (#3713, Scheibe D von #3710): ein Ereignis je Zeile (Wertzeile mit Symbol und `alt → <b>neu</b>`, eingerückte Ort-/Zeitzeile), Schwellen, Farbsatz, Restmenge, Stunden (`<pre>`), Radar-Details, Intensität und Quelle in einem aufklappbaren Block, Stand kursiv; Kappungsregel für die 4096-Grenze (Änderungs-Alarm); Radar-Bündel ohne Kappung, Lücke bei >~29 Orten in #3794. Kopfzeilen, E-Mail, SMS, Premium-SMS und Kurzform unverändert. |
| 1.24 | 2026-12-04 | Trip-Briefing (#3712, ADR-0136): Kopf, Hinweise, amtliche Warnung und Kurzübersicht in einer ersten Nachricht mit Achtung-Block, „Auf einen Blick“ (Symbol Label Wert) und aufklappbaren Datenhinweisen; Ausblick als `<pre>`-Tabelle. Segment- und Aktionen-Nachricht, Kurzform, SMS, Mail, Orte unverändert. |
| 1.23 | 2026-12-04 | 3-Tages-Ausblick (#3762): Einzelwert-Zellen schreiben `°`, `°C` und `%` ohne Leerzeichen (`WDir: 250°`, `Dew: 8°C`, `Cloud: 70%`), wie die Orte-Übersicht derselben Nachricht; `km/h`, `mm`, `km` behalten ihr Leerzeichen. Eine Regel (`metric_format.mit_einheit`) für Trip- und Orte-Telegram sowie den Mail-Ausblick. |
| 1.22 | 2026-12-03 | 3-Tages-Ausblick (#3707 Nachtrag): Zellen des Ausblicks (Spanne „tief/hoch“ und Einzelwert) zeigen Werte zwischen -0.5 und 0 als „0“, nie „-0“ (gleiche Rundung wie alle übrigen Kanäle); gilt auch für den Mail-Ausblick. |
| 1.21 | 2026-12-03 | Kurzform-Zeilenumbruch (#3706): Trip-Briefing-Kurzform ein Token je Zeile (`telegram_kurzform_text`), normalisiert gleich dem SMS-Text; SMS, Langform, E-Mail, Premium-SMS unverändert. Orte/Alarme/Warnungen folgen. |
| 1.20 | 2026-12-03 | Orte-Briefing (#3710, ADR-0134): Wertzeilen je Ort mit Symbol aus dem Metrik-Katalog (`Symbol Label Wert`); Vortag-Zeile „Ggü. Vortag“ (#3342) steht je Ort-Nachricht unter den Wertzeilen. |
| 1.19 | 2026-12-03 | Orte-Briefing (#3710, ADR-0134): Kopf-Nachricht + je Ort eine HTML-Nachricht (Steckbrief, Rest aufklappbar, Ausblick als `<pre>`, „· 14 Uhr“ statt `@14`); keine Kürzung ganzer Orte mehr. Kurzform unverändert. |
| 1.18 | 2026-12-03 | Nacht-Gewitter-Warnung je Etappe (#16, ADR-0133): neue Zeile in der Alarm-Tabelle (Langform wie Änderungs-Alarm mit „nachts“-Texten, Kurzform = SMS-Text). Keine Änderung an den übrigen Formaten. |
| 1.17 | 2026-12-01 | Trip-Telegram (#3591): Kopfdatum in der Kontosprache (en `Morning 29 Oct 2026`, de unverändert `Morgen 29.10.2026`), weiter in Ortszeit; Warnzeile unverändert. |
| 1.16 | 2026-11-30 | Trip-Telegram (#2799 S7a3b): Vermerk, dass Nacht-Zeile und Nacht-Untergrenze der T-Zeile keine Ampel-Marke tragen (Nachtwert ohne Stunde). Ausgabe unverändert. |
| 1.15 | 2026-11-30 | Ausblick-Zeile (#3589): Gewitterteil (Stufenwort und Auslöser) folgt der Kontosprache, in Trip- und Orte-Telegram; Ausnahme #2665 aufgehoben. Deutsch unverändert. |
| 1.14 | 2026-11-30 | Telegram-Prüfung des Orts-Vergleichs (#3574): Kanal-Validator prüft die Orte-Nachricht gegen das gespeicherte Preset (`kanal_validator.py --kontext vergleich`); Hinweis-Regel „ohne Wert an diesem Ort“ in §2 ergänzt. Keine Formatänderung am Renderer. |
| 1.13 | 2026-11-29 | Änderungs-Alarm (#3556): Stundenzeilen mit Überschrift „Stunden (vorher → jetzt)“ und DE-Dezimalkomma; Kurzform-Token mit Anzeige-Rundung (Niederschlag `R4.6->5.4`). |
| 1.12 | 2026-11-28 | Trip-Telegram (#2799 S7a3a): Schneehöhe `SD` mit Ampel-Marke `@{h}` (Stunde des Minimums) nur ab Gelb; Vorlagen ohne Schneehöhen-Grenze ohne Marke (vorher Spitzenmarke). |
| 1.11 | 2026-11-28 | Trip-Telegram (#2799 S7a2): `CT`, `CL`, `DP` mit Ampel-Marke `@{h}`; Sonnenstunden in der Kurzübersicht als Tagessumme (Roh Zahl, Einfach Tageswort) statt Spanne der Stundenwerte, Marke nur bei gelbem/schlechterem Tageswert, nie an Stundenzeilen. |
| 1.10 | 2026-11-28 | Orte-Telegram (#3260 S1c, ADR-0127): Stunden-Marke `@{h}` auf Einfach nur noch über `STUNDEN_MARKE` (Wind, Böen, Regen, Regenwahrscheinlichkeit); Windrichtung ohne Marke. Temperatur, Sicht, UV, Neuschnee und gefühlte Temperatur tragen auf Einfach ebenfalls keine Marke mehr (bisher Ampel-Marke). |
| 1.9 | 2026-11-21 | Niederschlagsart (#3139): Trip-Telegram zeigt das Wort in der Kontosprache statt `PrecipType.RAIN`; Quelle `precip_type_label()` (geteilt mit Trip-Mail und Ortsvergleich). Kurzform und SMS unverändert. |
| 1.8 | 2026-11-20 | Roh/Einfach aus einer Quelle (#3156): Regenwahrscheinlichkeit hat Einfach (Wortstufe) in Trip- und Orte-Telegram; im Orte-Telegram entscheidet `STELLEN_ZWEI_FORMEN` je Stelle (Gewitter: nur eine Form, Ausgabe unverändert). |
| 1.7 | 2026-11-19 | 3-Tages-Ausblick (#3155, B4 von #3122): Kopf „3-Tages-Ausblick“ / „3-day outlook“ statt „Ausblick“/„Outlook“ in Trip und Orte; Trip ohne Tabelle mit `show_outlook: false` (nicht Kompakt) zeigt im Telegram keinen Ausblick mehr (bewusste Änderung, eine steuernde Stelle). |
| 1.6 | 2026-11-17 | Trip-Briefing (#3098, ADR-0121 Nachtrag 3c): Menge, Folge und Roh/Einfach der Telegram-Zeilen kommen aus dem Kanal-Listen-Resolver statt aus der Kanal-Kaskade im Renderer. Ausgabe unverändert. |
| 1.5 | 2026-11-16 | Ortsvergleich-Briefing (#3047 Runde 7): „nie eingestellt“ folgt der Mail-Tabelle (B-L4); Hinweis „Warnungen nicht abrufbar“ (B-L2); Einfach bei Ampel-Größen mit `@{h}` nach der Ampel des Ortsvergleichs (B-L3). |
| 1.4 | 2026-11-16 | Ortsvergleich-Briefing (#3047 Runde 7, AC-24): alle Zeilen der Telegram-Liste je Ort (Plätze 1–7 in Zeile 1, ab Platz 8 in Zeile 2, kein Kappungshinweis), danach je Ort der 3-Tages-Ausblick (Kopf „Ausblick“, Form wie Trip-Telegram; Schalter aus/leere Ausblick-Liste → entfällt). Amtliche Warnung im Ortsvergleich als Klartext, weil die Nachricht mit `parse_mode=None` hinausgeht (vorher erschienen `<b>…</b>` und `&amp;` wörtlich). |

- 2026-11-30 (#3342): Orte-Telegram (ausführlich) trägt je Ortsblock die Zeile `Ggü. Vortag: …` (wie Trip, #752), wenn `display_config.show_yesterday_comparison` an ist und ein Vortag-Stand vorliegt. Kurzstil/SMS unverändert. Morgens ohne Temp-min-Delta, abends mit (Slot wie Trip, Adversary-Befund F003, 2026-12-03).
