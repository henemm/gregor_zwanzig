---
entity_id: sms_format
type: reference
version: "2.63"
status: active
created: 2025-12-27
updated: 2026-12-25
tags: [sms, compact, tokens, single-source-of-truth]
---

## Approval

- [x] Approved (v2.0 am 2026-04-25)
- [x] Implementiert in SMS-Adapter via `src/output/renderers/sms/` (β3, 2026-04-28)

# SMS / Kompakt-Format Specification (v2.30)

> **Hinweis (PO 2026-10-31, ADR-0104):** Die Kurzform (Token-Zeile) von SMS, Premium-SMS und Telegram ist nie sprachabhängig: sie bleibt in jeder Sprache (Konto-Sprache de/en) unverändert und wird nicht übersetzt.

**Single Source of Truth** für die kompakte Token-Zeile, die in allen Channels (SMS, Satellit, E-Mail-Header, Push) identisch verwendet wird. Alle anderen Repräsentationen (E-Mail-Body, Tabellen, Push-Titel) leiten sich aus dieser Token-Zeile ab.

> **Korrektur 2026-08-16 (Fix #1887 Scheibe A, v2.28):** Das Wintersport-Kürzel
> `WC` (gefühlte Tages-Einzeltemperatur) **entfällt ersatzlos** — es
> verdoppelte nachweislich den Wert von `FK` (s. §3.6/§9-Korrekturen unten,
> die diese Redundanz erstmals am 2026-08-11 nachwiesen). Alle Stellen
> unten, die `WC` noch als aktuelles Token zeigen, sind mit dieser Version
> bereinigt; die historische Korrespondenz zur früheren PO-Entscheidung
> „WC soll bleiben" (#1728 E3) bleibt als Nachweis stehen, gilt aber nicht
> mehr. Details: `docs/specs/modules/fix_1887_e6a_sms_kuerzel_register.md`.

> **Korrektur 2026-08-17 (Fix #1926, v2.29):** Drei Register-Kürzel wurden wegen
> PO-Konsistenzentscheid geändert — **`K` → `L`** (Tages-Tiefsttemperatur, Gehzeit),
> **`FK` → `FL`** (gefühlte Tages-Tiefsttemperatur, Gehzeit) sowie **`NL` → `FZ`**
> (Nullgradgrenze, Kollisionsvermeidung mit dem Schnee-/`SL`-Bereich). Alle Stellen
> unten, die diese drei Kürzel als **aktuellen** Ist-Zustand zeigen, sind mit dieser
> Version nachgezogen. Historische, datierte Korrektur-Absätze (z. B. §3.6, die
> WC/FK-Dublette vom 2026-08-11) bleiben mit dem damaligen Kürzel-Namen stehen — sie
> berichten über den Stand zum jeweiligen Zeitpunkt, nicht über den heutigen. Details:
> `docs/specs/modules/fix_1926_metrik_kuerzel_englisch.md`.

Diese Spec ersetzt v1.0 und integriert das Format aus dem Vorgänger-Projekt (`weather_email_autobot/requests/morning-evening-refactor.md`).

---

## 1. Prinzipien

- **Maximale Länge:** ≤160 Zeichen (GSM-7 normalisiert).
- **Zeichensatz:** ASCII / GSM-7. Umlaute werden ersetzt (ä→ae, ö→oe, ü→ue, ß→ss);
  darüber hinaus wird **jede** andere Schrift (Griechisch, Kyrillisch, Arabisch, …)
  auf ASCII transliteriert. Umsetzung einzig über `fold_ascii()` in
  `src/utils/ascii_fold.py` (ADR-0022) — Umlaut-Digraph-Map zuerst, danach
  `anyascii` zeichenweise. Buchstaben, die auch `anyascii` nicht falten kann,
  erscheinen als sichtbarer Platzhalter `?` statt lautlos zu verschwinden.
- **Zeitformat:** Lokale Zeit (CEST), nur Stunde (0–23, **ohne** führende Null). Beispiel: `@7`, nicht `@07`.
- **Tokens:** Kurze, möglichst englische/internationale Identifier.
- **Trennzeichen:** Einzelnes Leerzeichen zwischen Tokens. Ausnahmen siehe Risks-Block (3.3).
- **Werte-Rundung:** Temperaturen ganzzahlig gerundet; Niederschlag mit einer Nachkommastelle; Wind/Böen ganzzahlig.
- **Threshold = Max:** Wenn Threshold-Wert UND Threshold-Stunde exakt dem Tagesmaximum entsprechen, wird der Peak-Block `(max@h)` weggelassen (Details §5).
- **Kürzung:** die SMS-Liste fällt von hinten weg, amtliche Warnungen zuletzt (siehe §6, seit v2.40).

### 1a. Befehlseingang je Kanal (Ist-Stand 2026-12-01, #3652/#3653)

Die normale SMS (`sms`) ist **Eingangs- und Ausgangskanal** (seit #3652, ADR-0132). Wer seine
Handynummer bestätigt hat (`sms_verified_number == sms_to`, SMS-Tarif), schickt einen Befehl als
SMS an Gregors **Dienstnummer**. Der seven.io-Journal-Poll (`src/services/inbound_sms_reader.py`)
ordnet die Nachricht über die bestätigte Nummer genau einem Konto zu
(`lookup_user_by_verified_sms_number`), baut `InboundMessage(channel="sms")` und gibt sie an den
`TripCommandProcessor`. Mehrere Konten mit derselben Nummer ⇒ verworfen (fail-closed); keine
Zuordnung ⇒ unveränderter Premium-SMS-Lernpfad. Die bestätigte Handynummer hat Vorrang vor einer
gelernten Garmin-Adresse.

Die Antwort geht per `send_command_reply_sms` als normale SMS (≤153 Zeichen, Hilfe/Kürzel
seitenweise) von der Dienstnummer; **alle** normalen SMS (Briefing, Alarm, Antwort) haben die
Dienstnummer als Absender, man kann sie im Telefonbuch als „Gregor Zwanzig" speichern. Antworten
zählen im eigenen Tageszähler `sms_reply` (Free 0 · Standard 10 · Premium 15,
`user_tier.daily_sms_reply_limit`), getrennt vom Briefing- und Alarm-Kontingent. Ist das
Kontingent erschöpft, wird der Befehl trotzdem ausgeführt, nur die Antwort-SMS entfällt. Die
Konto-Seite zeigt den Stand als „SMS-Antworten auf Befehle X von Y" (Felder `sms.reply_used`/
`sms.reply_limit`, `api_contract.md`).

| Kanal | Befehlseingang | Weg | Antwort |
|---|---|---|---|
| E-Mail | ja | IMAP-Poll `inbound_command_poll` (`*/5` + Push `/api/webhooks/mail/{secret}`), Absender → Nutzer, Trip aus Betreff | E-Mail |
| Telegram | ja | Webhook `/api/webhooks/telegram/inbound` (Header-Auth, kein Secret im Pfad, #1814), Chat-ID → Nutzer (`telegram_format.md` §3) | Telegram |
| Premium-SMS | ja | seven.io-Journal-Poll `premium_sms_poll` (`*/5` + Push `/api/webhooks/sms/{secret}`) (`premium_sms_format.md` §4) | Premium-SMS |
| SMS | ja | derselbe seven.io-Journal-Poll an die Dienstnummer, bestätigte Handynummer → Nutzer (#3652, ADR-0132) | SMS von der Dienstnummer (Zähler `sms_reply`) |

---

## 2. Token-Reihenfolge (Standard)

> **#3099 (2026-11-17, v2.44):** Die unten gezeigte Folge ist die **Standardreihenfolge**. Wirksam ist die SMS-Liste des Kanal-Listen-Resolvers (`resolve_channel_lists(...).sms`, ADR-0121): Auswahl, Folge und Roh/Einfach der wählbaren Metriken kommen aus ihr, im Trip wie im Ortsvergleich. **Fix am Ende** stehen nur die System-Blöcke amtlicher Warn-Block, `X?` und `DBG` (sowie Vigilance/Fire wie in der Fix-#1677-Notiz unten); sie sind keine Zeile der Liste, nicht abwählbar und wandern durch Umsortieren nicht.

```
{Name} N L D FN FL FD R PR W G TH: TH+: HU DP WD: CP PT: CT CL CM CH VS SU UV HP FZ C VR:VT: !{Warn-Block} Z: M: [SD NS24+ SL] X? DBG
```

**Hinweis zu `L D` / `FL FD` (Issue #1824, 2026-08-14; Kürzel `K`→`L`/`FK`→`FL` seit Fix #1926, 2026-08-17):** Sind bei einer Temperatur-Metrik **beide** Auswertungen („Tiefstwert" UND „Höchstwert") gewählt, erscheinen die beiden Kürzel nicht getrennt, sondern als **ein Bereichs-Token** unter dem Höchstwert-Kürzel: `D{min}/{max}` statt `L{min} D{max}` (gefühlt: `FD{min}/{max}`). Ist nur eine der beiden Auswertungen gewählt, bleibt die bisherige Einzelform (`L13` bzw. `D27`) unverändert — `L`/`FL` bedeuten also weiterhin immer den Tiefstwert. `N`/`FN` (Nacht) sind davon nicht betroffen.

| Block | Tokens | Pflicht? |
|-------|--------|---------|
| Header | `{Name}` (ohne Doppelpunkt, seit #3174) | immer |
| Forecast (Nacht) | `N` | **nur Abendbriefing** (Issue #1319 Scheibe D) — im Morgenbriefing entfällt der Token komplett, nicht als `N-` — UND nur bei aktivierter Metrik „Nacht-Tiefsttemperatur“ (`temperature_night`, Issue #1484; bis dahin an „Temperatur“ gekoppelt, Issue #1415) |
| Forecast (Tiefst unterwegs) | `L` (bis 2026-08-17 `K`, Fix #1926) | Morgen + Abend (Issue #1410) — kälteste Gehzeit-Stunde, von `N` unterschieden — **seit 2026-08-15 nur bei aktivierter Metrik „Tages-Tiefsttemperatur“** (`temperature_day_low`, Issue #1728; bis dahin an die Auswertungswahl der Metrik „Temperatur“ gekoppelt, Issue #1415/#1824); ist zusätzlich „Tages-Höchsttemperatur“ (`temperature_day_high`) aktiviert, tragen die beiden Werte gemeinsam den Bereichs-Token `D{min}/{max}` (Issue #1824) |
| Forecast (gefühlt, Nacht) | `FN` | **nur Abendbriefing** UND nur bei aktivierter Metrik „Gefühlte Nacht-Tiefsttemperatur“ (`wind_chill_night`, Issue #1660; bis dahin an „Gefühlte Temperatur“ gekoppelt, Issue #1410) |
| Forecast (gefühlt) | `FL FD` (bis 2026-08-17 `FK FD`, Fix #1926) | Morgen + Abend — **seit 2026-08-15** hängt `FL` an der eigenen Metrik „Gefühlte Tages-Tiefsttemperatur“ (`wind_chill_day_low`), `FD` an „Gefühlte Tages-Höchsttemperatur“ (beide Issue #1728; bis dahin hingen beide gemeinsam an „Gefühlte Temperatur“ + deren Auswertungswahl, Issue #1660 A/#1824) — sind beide aktiviert, ein Bereichs-Token `FD{min}/{max}` (Issue #1824) |
| Forecast (Höchst) | `D` | Morgen + Abend, **seit 2026-08-15** nur bei aktivierter Metrik „Tages-Höchsttemperatur“ (`temperature_day_high`, Issue #1728; bis dahin an „Temperatur“ + deren Auswertungswahl gekoppelt, Issue #1415) — trägt bei zusätzlich aktiviertem `temperature_day_low` den Bereich `D{min}/{max}` (Issue #1824) |
| Forecast | `R PR W G TH:` | nur bei aktivierter Metrik (bei `-` als Null-Wert) |
| Forecast (Gewitter Folge-Etappe) | `TH+:` | nur bei aktivierter Metrik „Gewitter“ — seit Fix #1482 (2026-08-04) synchron mit `TH:` über dieselbe Metrik-Bindung (vorher Ist-Abweichung, s. Hinweis unter §2) |
| Forecast (14 erweiterte Metriken, Issue #1660 Scheibe B) | `HU DP WD: CP PT: CT CL CM CH VS SU UV HP FZ` (bis 2026-08-17 `NL`, Fix #1926) | Morgen + Abend, jeweils nur bei aktivierter Metrik — Details §3.2a. `WD:`/`PT:` tragen seit Issue #1824 den Grammatik-Doppelpunkt (Buchstaben-Wert, s. §3.2a) |
| Risks (Vigilance) | `VR:VT:` (zusammenhängend, kein Leerzeichen zwischen den beiden) | nur bei FR-Provider |
| Amtliche Warnungen | `!{Kürzel}:{Stufe}[@{h}]` … (Warn-Block, Marker `!` genau einmal) | nur bei aktiver amtlicher Warnung ab der wirksamen Kanal-Schwelle — Ortsvergleich weiterhin fest ab ORANGE, Trips seit Issue #1461 S3b-2a je Kanal einstellbar, ohne gesetzten Wert Vorbelegung SMS „mittel“ = ab ORANGE (ADR-0131, #2801; vorher Startwert GELB) (§3.4c) |
| Fire-Zonen | `Z: M:` | nur Korsika, weglassen wenn leer |
| Wintersport | `SD NS24+ SL` | optional (Kürzel seit #1435 E3b aus dem Wetter-Register, vorher `SN SN24+ SFL`; `WC` mit Fix #1887 entfallen, verdoppelte `FK`; `AV` seit #1441 im Warn-Block, §3.4c) |
| Nicht abrufbar | `X?` | nur wenn ≥1 abdeckende amtliche Warn-Quelle beim Fetch ausgefallen ist (§3.4d, Issue #1349; Kürzel seit Epic #1703 Scheibe 6 `X?`, vormals `W?` — Kollision mit dem Wind-Datenausfall-Marker) |
| Debug | `DBG[...]` | nur Dry-Run / Debug-Modus |

**Hinweis zu `VR:VT:`** (bis #2417 `HR:TH:`) — Das sind zwei separate Tokens, die ohne Leerzeichen aneinandergeschrieben werden (z.B. `VR:M@17VT:H@17` oder `VR:-VT:-`). Siehe §3.3 und §3.4.

**Hinweis zu `N` (Issue #1319 Scheibe D, 2026-07-23):** Im Abendbriefing ist `N` das erste Forecast-Token wie oben dargestellt. Im Morgenbriefing entfällt `N` vollständig aus der Zeile (nicht `N-`) — die Reihenfolge rutscht entsprechend nach: `{Name} L D FL FD R PR W G TH: TH+: ...`.

**Hinweis zu `L`/`FL`/`FD`/`FN` (Issue #1410, 2026-07-28; Kürzel-Bindung nachgezogen durch Issue #1660, 2026-08-09; erneut geändert durch Issue #1728, 2026-08-15; Kürzel `K`→`L`/`FK`→`FL` seit Fix #1926, 2026-08-17):** `L` ist die Tiefsttemperatur **unterwegs** (kälteste Gehzeit-Stunde) und steht unabhängig neben `N` (Nacht am Schlafplatz) — beide erscheinen abends gemeinsam (`N` seit Issue #1484 nur bei gewählter eigener Metrik „Nacht-Tiefsttemperatur“), morgens nur `L`. Das `F`-Präfix bezeichnet die **gefühlte** Temperatur (`FN`/`FL`/`FD` als Parität zu `N`/`L`/`D`). `FN` folgt seit Issue #1660 — wie `N` seit #1484 — der eigenen wählbaren Metrik „Gefühlte Nacht-Tiefsttemperatur“ (`wind_chill_night`), statt wie zuvor an „Gefühlte Temperatur“ zu hängen.

> **Korrektur 2026-08-15 (Issue #1728 Scheibe 1):** Bis hierhin stand: „`FK`/`FD` bleiben an ‚Gefühlte Temperatur' (`wind_chill`) gekoppelt und folgen seit #1660 zusätzlich der dortigen Auswertungswahl (#1357): nur bei gewähltem ‚Tiefstwert' erscheint `FK`, nur bei gewähltem ‚Höchstwert' `FD`. Für `K`/`D` bei der Metrik ‚Temperatur' gilt seither dieselbe Regel (min→`K`, max→`D`)." Das ist überholt. `K`, `D`, `FK`, `FD` hängen jetzt an je einer **eigenen, unabhängig wählbaren** Katalog-Größe (`temperature_day_low`/`temperature_day_high`/`wind_chill_day_low`/`wind_chill_day_high`) — exakt nach dem Muster von `temperature_night`/`wind_chill_night` — statt an der Auswertungswahl (`MetricConfig.aggregations`) der Elterngröße. `temperature`/`wind_chill` bleiben als Katalogeinträge bestehen, liefern aber nur noch den **Stundenwert** für Stundentabelle und Telegram-Zelle (`COMPACT_LABEL_EXCEPTIONS`). **Korrektur 2026-08-16 (Fix #1887):** `WC` ist entfallen — s. §3.6/§9.

**Grundregel „gewählt / nicht gewählt” (PO-Entscheidung 2026-08-03, Issue #1415):** Für **jedes** Vorhersage-Kürzel gilt: geprüft, aber nichts über der Schwelle bzw. kein Wert ⇒ Null-Form (`R-`, `K-`); Metrik im Trip **abgewählt** ⇒ das Kürzel entfällt vollständig, auch die Null-Form. Eine dritte Stufe „Wert nicht abrufbar / Datenlücke im Fenster ⇒ `R?`” (#1328) gibt es bei den Schwellwert-Kürzeln `R`/`PR`/`W`/`G`/`TH:`/`TH+:` (`TH+:` seit Fix #1482, 2026-08-04) **und** seit Fix #1483 (2026-08-05, s. „Bekannte Ist-Abweichungen”) auch bei den Temperatur-Kürzeln `N`/`K`/`D`/`FN`/`FK`/`FD` (s. §4). Es gibt damit **keine unbedingten Vorhersage-Token** mehr: `N`/`K`/`D` verhalten sich seit #1415 exakt wie `FN`/`FK`/`FD`, und `TH+:` verhält sich seit #1482 exakt wie `TH:`. Die Bindung Kürzel→Metrik liegt an genau einer Stelle: `SMS_MULTI_SYMBOLS_BY_METRIC` (mehrere Kürzel je Metrik) bzw. `SMS_SYMBOL_BY_METRIC` (1:1). **Korrektur 2026-08-15 (Issue #1728):** Die Klammer-Zuordnung „`N`/`K`/`D` (Metrik „Temperatur")" bzw. „`FN`/`FK`/`FD` (Metrik „Gefühlte Temperatur")" ist entfallen — jedes der sechs Kürzel hängt seither an einer eigenen Metrik (s. Korrektur-Absatz oben). **Ungeprüfte, vorbestehende Datei-Angabe:** ob `SMS_MULTI_SYMBOLS_BY_METRIC`/`SMS_SYMBOL_BY_METRIC` noch in `src/output/renderers/sms_trip.py` *definiert* sind oder dort nur re-exportiert werden (Katalog-Kommentar in `metric_catalog.py:656` deutet seit #1719 S4 auf Letzteres hin), wurde für diese Korrektur nicht nachgemessen, ausgewertet in `trip_report.py` (`disabled_specs` → `output/tokens/builder.py::_visible()`).

**Bekannte Ist-Abweichungen (Stand 2026-08-05):** aktuell keine — die letzte offene Abweichung (Temperatur-Kürzel ohne `?`-Form) wurde mit Fix #1483 behoben, s. Blockquote unten.

> **Fix #1482 (2026-08-04):** Bis hierhin galten zwei zusätzliche Ist-Abweichungen bei `TH+:` — beide behoben. (a) `TH+:` hing an keinem Eintrag der Metrik-Bindung und erschien deshalb auch bei abgewählter Metrik „Gewitter”; es folgt jetzt derselben Bindung wie `TH:` über `SMS_MULTI_SYMBOLS_BY_METRIC[“thunder”]` (s. Zeile „Forecast (Gewitter Folge-Etappe)” oben). (b) `TH+:` konnte bei einer echten Datenlücke der Folge-Etappe nie `?` werden und zeigte stattdessen fälschlich die Entwarnung `TH+:-`; es zeigt jetzt `TH+:?`, wenn die Folge-Etappe existiert, ihre Gewitterdaten aber nicht beschaffbar waren. Unverändert bleibt `TH+:-`, wenn schlicht kein Folgetag existiert (letzte Etappe des Trips) — diese beiden Fälle dürfen nicht verwechselt werden (s. §3.2 und §4). `TH+:` nutzt außerdem denselben konfigurierten Gewitter-Schwellwert wie `TH:` (vorher hartkodierter Default). Details: `docs/specs/modules/fix_1482_th_plus_metrik_luecke.md`.

> **Fix #1483 (2026-08-05):** Bis hierhin gab es die `?`-Form nur für die Schwellwert-Kürzel `R`/`PR`/`W`/`G`/`TH:`/`TH+:`. Die Temperatur-Kürzel `N`/`K`/`D`/`FN`/`FK`/`FD` durchliefen stattdessen `render_temperature()`, das ausschliesslich Zahl oder `-` lieferte — eine Datenlücke erschien dort folglich als `K-` und war von „geprüft, kein Wert” nicht unterscheidbar. Jetzt nutzen beide Pfade denselben gemeinsamen Helfer `_gap_or()` (`builder.py:120-130`): `_mk_metric()` (Zeile 150, Schwellwert-Kürzel) UND die Temperatur-Schleife in `build_token_line()` (Zeile 299). `_wintersport()` (Schneehöhe/Neuschnee/Schneefallgrenze/Lawinenstufe/Windchill) bleibt bewusst unverändert und zeigt weiterhin nie `?` — es ruft `render_int()` über einen eigenen Pfad auf, der mit `_gap_or()` nichts zu tun hat. Details: `docs/specs/modules/fix_1483_temp_gap_marker.md`.

> **Gültige Quelle der SMS-Auswahl und ihrer Reihenfolge (#3237/#3277, ADR-0124):** die Tabelle „Was steht wo“ (`display_config.placements`), Spalte SMS, für Trip und Orte. Gelesen wird sie nur über `resolve_channel_lists(...).sms` (`src/services/channel_list_resolver.py`); die Zeilenfolge der Tabelle ist die Reihenfolge der Vorhersage- und Wintersport-Token und wirkt immer. Fehlt die Tabelle, wird sie aus der Grundauswahl im Reiter Wetter abgeleitet (`placements_aus_grundauswahl`). Die Premium-SMS folgt der SMS ohne eigene Spalte.
>
> **Historisch:** Die Felder `per_report_layouts`/`per_channel_layouts` samt `cascade_source_for_channel` und der „SMS-Kanal-Tab des Trip-Editors“ im folgenden Absatz sind entfernt und werden nicht mehr gelesen. Weiter gültig sind dort der eine Anker je Metrik, die festen System-Blöcke am Ende und die Kürzung bei Überlänge nach Anzeige-Position (§6).

> **Fix #1677 (2026-08-10, v2.23):** Die in §2 gezeigte Token-Reihenfolge ist ab jetzt der **Default** — sie gilt unverändert, solange für den Kanal `sms` keine kanal-eigene Kaskadenebene aktiv ist (weder `per_report_layouts[report_type].sms` noch `per_channel_layouts.sms`, geprüft über `UnifiedWeatherDisplayConfig.cascade_source_for_channel("sms", report_type)`). Ist eine dieser beiden Ebenen gesetzt, bestimmt die dort im SMS-Kanal-Tab des Trip-Editors per Drag&Drop gezogene Reihenfolge die Anzeigefolge der **Vorhersage-** (`R PR W G TH: TH+: HU DP WD CP PT CT CL CM CH VS SU UV HP NL K D FK FD N FN`) und **Wintersport-Token** (`SD NS24+ SL`) — jede Metrik ist dabei EIN Anker: bei Mehrfach-Symbol-Metriken (`temperature`→`K D`, `temperature_night`→`N`, `wind_chill`→`FK FD`, `wind_chill_night`→`FN`, `thunder`→`TH: TH+:`) erben alle zugehörigen Symbole dieselbe Nutzer-Position, ihre interne Reihenfolge (z.B. `K` vor `D`) bleibt fix. **Unverändert fix, unabhängig von jeder Nutzer-Reihenfolge:** die Vigilance-Adjazenz `HR:TH:` (§3.3, ohne Leerzeichen), der amtliche Warn-Block, Fire (`Z: M:`), `X?` und `DBG` — diese System-Blöcke stehen immer hinter dem sortierbaren Block, in ihrer bisherigen relativen Reihenfolge (sie sind nicht Teil der wählbaren Metrik-Kaskade). Die Kürzung bei Überlänge (§6) folgt seit v2.40 (#3047 Runde 7) dieser Anzeige-Position: die hinterste Listenzeile fällt zuerst (vorher prioritätsbasiert). Details: `docs/specs/modules/fix_1677_sms_reihenfolge.md`.

---

## 3. Token-Definitionen

### 3.1 Header

| Token | Bedeutung | Beispiel |
|-------|-----------|----------|
| `{Name}` | Etappen-/Location-Name (max 10 Zeichen, ASCII) oder mit km-Bereich, `Etappe N` als `EN`; danach ein Leerzeichen, **kein Doppelpunkt** (Issue #3174, PO 2026-11-19: „Jedes Zeichen ist kostbar!!!“; wie `O1` der Orte-SMS) | `E3`, `Ballone` oder `GR221 Mall km0-11` |

**Name-Truncation & km-Bereichs-Bewahrung (Issue #936):**
1. Falten **zuerst** — Umlaute ersetzen (ä→ae, ö→oe, ü→ue, ß→ss) und alle sonstigen
   Nicht-ASCII-Buchstaben transliterieren, siehe §1 und ADR-0022
   (`docs/adr/0022-ascii-faltung-via-anyascii.md`). Nicht faltbare Buchstaben werden
   zu `?`, nicht gelöscht. Erst danach kürzen (Issue #1253: „erst falten, dann
   kürzen" gilt durchgängig für alle Kanäle, nicht nur den Header).
2. Auf einen km-Bereich prüfen: nur das eigene Wort `km` direkt vor einer Zahl (`km0-11`, `km 5-9`; nicht `Okmulgee`, `10km5` oder `km Rundweg`), Zahlenteil höchstens 10 Zeichen (Issue #3184). Wenn gefunden:
   - Prefix vor "km" auf **max. 10 Zeichen** kürzen.
   - **Kompletten km-Bereich** (z.B. `km0-11`) bewahren und anhängen.
   - Beispiel: `GR221 Mallorca km0-11` → `GR221 Mall km0-11` (Namensteil auf 10 Zeichen gekürzt, km-Teil vollständig; Issue #3184).
3. Wenn kein "km": Standard-Truncation auf 10 Zeichen.
4. Trailingde Leerzeichen und `:` entfernen (ein Name wie `Ballone:` ergibt `Ballone`, nie einen Doppelpunkt im Kopf).

**Implementierung:** `_sanitize_stage_name()` in `src/output/tokens/builder.py`.

### 3.2 Forecast-Tokens

| Token | Bedeutung | Quelle (DTO-Feld) | Beispiel |
|-------|-----------|-------------------|----------|
| `N{temp}` / `N-` (**nur Abendbriefing**, nur bei aktivierter Metrik „Nacht-Tiefsttemperatur“, Issue #1484) | Nacht-Tiefsttemperatur °C am Schlafplatz, ganzzahlig — Fenster Ankunft→06:00 Folgetag am Etappenziel, NICHT das Tagessegment-Minimum. Im Morgenbriefing entfällt der Token komplett (kein `N-`). Seit v2.54 (#2799 S7a3b) steht `N` bei jeder Ampel-Stufe mit Zahl; `N-` nur bei Datenlücke (§4). | `night_temp_min_c()` aus `night_weather` (Fallback: Tagessegment-`temp_min_c`, wenn `night_weather` fehlt/leer) | `N9` |
| `L{temp}` / `L-` (bis 2026-08-17 `K`/`K-`, Fix #1926; nur bei aktivierter Metrik „Tages-Tiefsttemperatur“, `temperature_day_low`, Issue #1728, 2026-08-15; bis dahin an aktivierter Metrik „Temperatur“ + Auswertungswahl „nur Tiefstwert“ gekoppelt) | Tiefsttemperatur **unterwegs** °C, ganzzahlig — kälteste Stunde der Gehzeit. Erscheint in BEIDEN Report-Typen und ist von `N` (Nacht am Schlafplatz) zu unterscheiden. Ist zusätzlich `temperature_day_high` aktiviert, entsteht statt `L`+`D` der Bereichs-Token (Zeile darunter, Issue #1824). | `day_window.collect_hiking_window_points()` → `hiking_field_min_max("t2m_c")`, MIN (Issue #1417) | `L3` |
| `D{temp}` / `D-` (nur bei aktivierter Metrik „Tages-Höchsttemperatur“, `temperature_day_high`, Issue #1728, 2026-08-15; bis dahin an „Temperatur“ gekoppelt) | Tag-Max °C, ganzzahlig — genauer: Höchstwert **während der Gehzeit**, nicht der Kalendertag (s. Hinweis unter der Tabelle) | dieselbe Quelle wie `L`, MAX | `D24` |
| `D{min}/{max}` (Issue #1824, **nur** wenn `temperature_day_low` UND `temperature_day_high` aktiviert sind) | Temperatur-**Spanne** der Gehzeit in einem Token. Trennzeichen ist `/`, nicht `-`: bei Minusgraden wäre der Bindestrich zugleich Trenner und Vorzeichen (`D-12--4` ist nicht eindeutig parsbar). `/` ist GSM-7-sicher. Jede Hälfte kann unabhängig Wert, Null-Form (`-`) oder Lückenform (`?`) sein (§4). | dieselbe Quelle wie `L`/`D` — MIN und MAX desselben Fensters | `D13/27`, `D-12/-4`, `D13/-` |
| `FD{min}/{max}` (Issue #1824, **nur** wenn `wind_chill_day_low` UND `wind_chill_day_high` aktiviert sind) | Gefühltes Pendant zum Bereichs-Token, gleiche Regel. | dieselbe Quelle wie `FL`/`FD` | `FD10/20` |
| `FN{temp}` / `FN-` (**nur Abendbriefing**, nur bei aktivierter Metrik „Gefühlte Nacht-Tiefsttemperatur“, `wind_chill_night`, Issue #1660) | **Gefühlte** Nacht-Tiefsttemperatur °C am Schlafplatz — Parität zu `N`, gleiches Fenster Ankunft→06:00 Folgetag. | `night_wind_chill_min_c()` aus `night_weather` (Fallback: Gehzeit-`wind_chill_min_c`) | `FN6` |
| `FL{temp}` / `FL-` (bis 2026-08-17 `FK`/`FK-`, Fix #1926; nur bei aktivierter Metrik „Gefühlte Tages-Tiefsttemperatur“, `wind_chill_day_low`, Issue #1728, 2026-08-15; bis dahin an „Gefühlte Temperatur“ + Auswertungswahl gekoppelt, Issue #1660 A) | **Gefühlte** Tiefsttemperatur unterwegs °C — Parität zu `L`, identisches Gehzeit-Fenster. | dieselbe Quelle wie `L`, aber `hiking_field_min_max("wind_chill_c")`, MIN | `FL1` |
| `FD{temp}` / `FD-` (nur bei aktivierter Metrik „Gefühlte Tages-Höchsttemperatur“, `wind_chill_day_high`, Issue #1728, 2026-08-15; bis dahin an „Gefühlte Temperatur“ gekoppelt) | **Gefühlte** Höchsttemperatur während der Gehzeit °C — Parität zu `D`. | dieselbe Quelle wie `FL`, MAX | `FD18` |
| `R{mm}@{h}({max}@{h})` / `R-` | Regen Threshold@Stunde + Peak | Hourly `precip_1h_mm`, Hervorhebung nach Profil-Ampel (gelb oder schlechter, #2792 S1c-4b) | `R0.2@6(1.4@16)` |
| `PR{p}%@{h}({max}%@{h})` / `PR-` | Regenwahrscheinlichkeit Threshold + Peak (Issue #887: auch SMS via `pop_hourly` aus `agg.pop_max_pct` synthetisiert) | Hourly `pop_pct`, Hervorhebung nach Profil-Ampel (gelb oder schlechter, #2792 S1c-4b) | `PR20%@11(100%@17)` |
| `W{v}@{h}({max}@{h})` / `W-` | Wind km/h Threshold + Peak | Hourly `wind10m_kmh`, Hervorhebung nach Profil-Ampel (gelb oder schlechter, #2792 S1c-4b) | `W10@11(15@17)` |
| `G{v}@{h}({max}@{h})` / `G-` | Böen km/h Threshold + Peak | Hourly `gust_kmh`, Hervorhebung nach Profil-Ampel (gelb oder schlechter, #2792 S1c-4b) | `G20@11(30@17)` |
| `TH:{level}@{h}({max}@{h})` / `TH:-` | Gewitter der **berichteten** Etappe (L/M/H — seit Issue #1474 vierstufig, `L`="leicht" besetzt den vorher unerreichbaren Token-Platz, s. `docs/reference/decision_matrix.md`) | Hourly `dp.thunder_level` aus `seg.timeseries`, auf die Wanderzeit gefenstert | `TH:M@16(H@18)` (bzw. `TH:L@16` bei reinem „leicht") |
| `TH:…+HL` (Suffix am `TH:`- bzw. `TH+:`-Token) | **Hagel-Kennzeichen** der berichteten Etappe (Issue #1475 S5a, 2026-08-04; Kürzel seit der Nachbesserung 2026-08-05 `+HL` statt vormals `+H`+`G`). Rein deskriptiv, kein eigenes Kürzel und keine eigene Truncation-Priorität — der Suffix hängt am Gewitter-Token, das er beschreibt, und fällt mit ihm. Gilt gleichermaßen für den Folgetag (`TH+:`). Erscheint **ausschließlich** bei bestätigtem Hagel (`hail_flag is True`, WMO-Code 96/99); „unbekannt“ (jeder andere Code, auch 95) und „nein“ lassen die Zeile **zeichengleich** — es gibt bewusst KEINE Null-Form `TH:…-HL`, weil der WMO-Code Hagel nur bejahen, nie verneinen kann | `dp.hail_flag` aus derselben Tagesfensterung wie `TH:`, aggregiert über `metric_format.hail_priority()` (ja > unbekannt > nein) | `TH:M@16(H@18)+HL` |
| `TH+:{level}@{h}({max}@{h})` / `TH+:-` / `TH+:?` | Gewitter der Etappe **danach**. `?` seit Fix #1482 (2026-08-04) bei einer echten Datenlücke (Folge-Etappe existiert, ihre Daten sind nicht beschaffbar) — `-` bleibt unverändert reserviert für „kein Folgetag“ (letzte Etappe des Trips), diese beiden Fälle dürfen nicht verwechselt werden | Folge-Etappe via `thunder_forecast["+1"]` (Level **und** Stunde) | `TH+:M@14(H@17)` bzw. `TH+:?` |
| `TH:?` / `TH:…?` bzw. `TH+:?` / `TH+:…?` | **Gewitterdaten ausgefallen** (Issue #3888): für mindestens ein Segment der Etappe hat keine Gewitterquelle geliefert. Ohne gefundenen Wert steht `?` statt `-` (mit Hagel `?+HL`), ein gefundener Wert bleibt und `?` steht ganz am Ende, hinter dem Hagel-Suffix. Nie `-?` oder `??`. Gilt nur für `TH:`/`TH+:`, in jeder Sprache gleich | `ForecastMeta.thunder_unavailable` (#3879): `TH:` über `select_fallback_meta()` wie der Hinweis in der Mail, `TH+:` über `thunder_forecast["+1"]["thunder_unavailable"]` | `TH:?`, `TH:M@14(H@16)?`, `TH:H@14+HL?` |

**Temperatur mit Stunde (#2792 S1c-4b, Profil-Ampel):** Bei `L`, `D`, `FL`, `FD` steht die Stunde des Werts hinter dem Wert (`@{h}`), **nur wenn der Wert laut Ampel gelb oder schlechter ist**; sonst bleibt es bei der bisherigen Form.
- Einzelform: `D9@14`, `L-17@6`. Unter Gelb: `D9`.
- Bereichs-Token (`D`/`FD`, Issue #1824): **jede Hälfte** trägt ihr `@h` unabhängig, nur wenn sie gelb oder schlechter ist. Beispiel `D-2/9@14` bei Vorlage Skitouren: -2 °C ist grün, 9 °C ist orange. Beide gelb: `D-17@6/9@14`.
- Haben mehrere Stunden denselben Minimalwert, gilt die **früheste** Stunde.
- `N`/`FN` bleiben ohne Stunde (unverändert).

**`N` ist report-type-abhängig (Issue #1319 Scheibe D, 2026-07-23):** anders als `D R PR W G TH: TH+:`
hat `N` keine feste Sichtbarkeit — es erscheint ausschließlich im Abendbriefing. Wert-Quelle ist die
echte kommende Nacht am Schlafplatz (`night_weather`, Ankunft→06:00 Folgetag), dieselbe Quelle wie
die große E-Mail-Tabelle „🌙 Nacht am Ziel" (die unverändert bleibt). Fällt `night_weather` aus, greift
fail-soft der alte Tagessegment-Minimum-Wert. Spec: `docs/specs/modules/night_temp_evening_only.md`.

> **ABGELÖST durch #3091 (PO-Entscheidung 2026-11-30, ADR-0035-Nachtrag):** `L`, `D`, `FL`, `FD` (und alle
> übrigen Überblickswerte) rechnen NICHT mehr über die Gehzeit, sondern über das **Tagesfenster**
> (`day_window.build_day_window_points`: Etappe ab Fensterstart bis Ankunft, danach das Ziel bis Fensterende;
> Standard 04–19). Der folgende Absatz und die Nachträge beschreiben den abgelösten Stand von #1417/#1848;
> `collect_hiking_window_points()` existiert nicht mehr. `N`/`FN` bleiben Nachtfenster.

**EINE Gehzeit-Berechnung fuer alle Kanaele (Issue #1417, 2026-07-29, abgelöst durch #3091; Kürzel `K`→`L`/`FK`→`FL` seit Fix #1926, 2026-08-17):** `L`, `D`,
`FL` und `FD` stammen aus derselben Quelle wie die Mail-Kachelzeile, die
E-Mail-Kurzzusammenfassung und die Telegram-Kurzuebersicht:
`day_window.collect_hiking_window_points()` (seit #3091 `build_day_window_points()`). Vorher existierten mehrere
Implementierungen desselben Fensters — die Mail zaehlte die Ankunftsstunde des
letzten Etappenteils mit (#1146), SMS und Telegram nicht (#806/#807) —, wodurch
dieselbe Etappe je nach Kanal verschiedene Werte zeigte (`13–17°C` in der Mail
gegen `L13 D16` in der Kurznachricht). Die geltende Regel: **Ankunftsstunde des
letzten verwertbaren Teils inklusiv, innere Segmentgrenzen genau einmal.**
Ausgefallene Etappenteile werden bei der Bestimmung des „letzten" Teils
uebersprungen.

> **Nachtrag 2026-08-20 (#1848 Scheibe A1):** Die Aussage „eine Berechnung fuer alle
> Kanaele" galt bis dahin **nicht vollstaendig** — #1417 hat SMS, Telegram-Kurzuebersicht
> und E-Mail-Kurzzusammenfassung umgestellt, den **3-Tages-Ausblick** aber uebersehen. Der
> las weiter das Etappenaggregat (`SegmentWeatherSummary.temp_min_c`/`temp_max_c`,
> Endstunde exklusiv) und zeigte dadurch ein **systematisch zu kuehles Hoch**: gemessen
> ueber 60 Konstellationen wichen 24 ab, Median 1,23 °C, Maximum 1,66 °C, und die Richtung
> war immer dieselbe (die Etappen-Fensterung kann der Gehzeit-Fensterung nur einen
> Datenpunkt vorenthalten, nie einen hinzugewinnen). Unbemerkt blieb das, weil der Ausblick
> **nie den heutigen Tag** zeigt (`get_future_stages()` filtert `s.date > from_date`) —
> der Widerspruch war innerhalb einer Mail strukturell unsichtbar.
>
> Seit #1848 A1 (seit #3091: `build_day_window_points()`) liest auch der Ausblick
> `hiking_field_min_max()`, fuer Temperatur **und** gefuehlte Temperatur. Bewacht wird die
> Verdrahtung jetzt am **Wirkort** (`tests/tdd/test_outlook_scheduler_wires_hiking_window.py`,
> echter `_build_stage_trend()`-Pfad) — vorher blieben 625 Tests gruen, wenn man die
> Datenquelle im Scheduler abschaltete.
>
> **Wind und Boeen (`W`/`G`) sind davon nicht betroffen** — sie stammen aus dem geteilten
> Tagesfenster 04–19 (Epic #1319/#1317), nicht aus der Gehzeit.

**`D` ist seit #3091 das Maximum im Tagesfenster** (nicht mehr der Gehzeit; der folgende Absatz beschreibt den
abgelösten Stand). Trotz des Namens „Tag-Max" bezog sich `D`
— wie `L`/`FL`/`FD` — bis dahin ausschliesslich auf die **Gehzeit**. Die tatsaechliche
Tageshoechsttemperatur am Ziel kann deutlich hoeher liegen (belegtes Beispiel:
`D16` bei realen 18,8 °C um 15:00). Das ist so gewollt (ADR-0025: die Temperatur
zaehlt, was der Wanderer unterwegs erlebt); nur die Benennung ist historisch
irrefuehrend. Regen/Gewitter/Wind zaehlen dagegen zusaetzlich die Stunden nach
der Ankunft (Tagesfenster 04–19, s. `sms_daywindow_aggregation.md`).

**Report-relativ, nicht kalender-relativ (Issue #1275):** `TH:` und `TH+:` beziehen sich auf die
Etappe, über die der Report spricht — nicht auf „heute"/„morgen" im Kalendersinn. Im
**Morgen-Report** ist das heute (`TH:`) und morgen (`TH+:`), im **Abend-Report** morgen (`TH:`)
und übermorgen (`TH+:`). Die frühere absolute Lesart war falsch.

Levels für `TH`/`TH+`:
- `L` = leicht (fest gelb in der Profil-Ampel, P2; seit #1474)
- `M` = med (Averses orageuses)
- `H` = high (Orages)
- `-` = none

> `LEVELS` (`src/output/tokens/metrics.py:14`) kennt zusätzlich `L`. Dieser Wert ist
> **unerreichbar**: `ThunderLevel` (`src/app/models.py:33-37`) hat kein LOW, und
> `openmeteo.py:524-538` liefert ausschließlich HIGH oder NONE (WMO 95/96/99). `L` bleibt nur
> aus Golden-Snapshot-Kompatibilität im Code stehen und ist kein Teil des Format-Vertrags.
>
> **Korrektur 2026-11-06 (#2792 S1c-4b, Stand #1474):** Die Aussage oben ist überholt. `L` („leicht“) ist seit #1474 als vierte Gewitterstufe erreichbar (`NONE<LOW<MED<HIGH`, s. Changelog 2.16) und gilt in der Profil-Ampel als fest gelb (P2). Die Darstellung oben (M/H/-) bleibt als historischer Stand stehen.

**Threshold-Logik:** `R`, `PR`, `W`, `G`, `TH`, `TH+` zeigen den **ersten Zeitpunkt** im Tagesfenster, an dem die Metrik laut **Profil-Ampel** des Abos (gelb oder schlechter) liegt, gefolgt vom **schlimmsten Wert** in Klammern (obere Grenze: Maximum, untere Grenze: Minimum). Wenn keine Stunde gelb oder schlechter ist: Token ist `R-` / `W-` / etc. Details zur Ampel: „Hervorhebung nach der Profil-Ampel“ unten.

**Hervorhebung nach der Profil-Ampel (#2792 S1c-4b, ADR-0106):** Die Profil-Ampel des Abos (Trip bzw. Ortsvergleich, Vorlage „allgemein“ wenn keine gespeichert ist) ist die **einzige** Bewertung für SMS, Premium-SMS und Telegram.
- Eine Stunde ist hervorgehoben (`@{h}`), wenn die Metrik dort **gelb oder schlechter** ist. Das gilt **beidseitig**, also auch beim Unterschreiten der unteren Grenze (z. B. Wassersport-Wind unter 8 km/h).
- Gewitter (`TH:`/`TH+:`) ist ab „leicht“ hervorgehoben (leicht ist fest gelb, P2).
- `@h` vorn ist die erste Stunde gelb oder schlechter. Die Klammer nennt den **schlimmsten Wert** unter den hervorgehobenen Stunden mit seiner Stunde: höchste Ampelstufe, bei gleicher Stufe der weiter vom grünen Bereich entfernte, dann die früheste Stunde. Sie steht nur, wenn dieser Wert vom ersten verschieden ist.
  - Obere Grenze: das Maximum, z. B. `G70@8(110@13)`; ist der erste Wert schon der schlimmste, entfällt die Klammer (`W45@10`).
  - Untere Grenze: das Minimum, z. B. Wassersport-Wind `W7@9(3@12)`.
  - „Verschieden“ heißt: der **angezeigte** (gerundete) Wert unterscheidet sich. Sind erster und schlimmster Wert nach dem Runden gleich, entfällt die Klammer bewusst, z. B. Böen 35.1 um 8 und 35.4 um 10 Uhr ⇒ `G35@8` statt `G35@8(35@10)` (Issue #2792 S1c-4b).
  - Dieselbe Regel gilt für Premium-SMS, den 3-Tages-Ausblick und die Mail-Kachel (`app.ampel.schlimmster_index`).
- Ist keine Stunde gelb oder schlechter, bleibt es bei der Null-Form (`R-`, `TH:-`, …).
- Die Ampel-Hervorhebung gilt für `R`, `PR`, `W`, `G`, `UV`, `TH:`/`TH+:` sowie `L`/`D`/`FL`/`FD` (Temperatur, s. unten), seit #2799 S7a2 auch für `CT`, `CL`, `DP` und `SU` (§3.2a), seit #2799 S7a3a auch für `SD` (§3.6, Regel C). `N` (Nacht-Tiefsttemperatur) hat seit #2799 S7a3b eine Ampel (Mail-Pille), steht aber **immer mit Zahl** (`N4`, `N-3`), bei jeder Stufe: keine Null-Form `N-` bei Grün, keine Stundenmarke `@h` (der Nachtwert hat keine Stunde; PO-Entscheid 2026-11-29). Für `HU` gilt die feste Grenze 90 % (§3.2a). `CP`, `CM`, `CH` haben keinen Ampel-Leser (§3.2a).
- `render_compare_sms` (Orte) schreibt seit v2.47 (#3172, ADR-0125) dieselbe Token-Zeile und liest dafür die Abo-Ampel des Orte-Abos; die Hervorhebung gilt dort genauso (§5b). Bis v2.46 hatte die Orte-SMS keinen Hervorhebungsleser. Seit #2799 S7b1c (2026-12-02) rechnet `render_compare_sms` die Ampel je Ort mit der Ortshöhe als Bezug (`ampel_mit_bezug`). Seit #2799 S7b2f1 (2026-12-04) nutzt die Orte-SMS-Vorschau in der Platzierungsansicht (`_orte_sms_reihen` in `src/services/placements_view_service.py`) denselben Bezug, sodass Vorschau und Versand dasselbe Token zeigen.
- `sms_threshold` und die früheren Standardwerte (`DEFAULTS`) wirken **nicht mehr**. Die Werte werden nicht ausgewertet (E1); seit #4023 wird `sms_threshold` beim Speichern verworfen und per Datenlauf #4023 aus dem Bestand entfernt.
- Die Mail-Erwähnungen nutzen dasselbe Prädikat „gelb oder schlechter“, damit Mail und Kurzkanal bei jedem Wert gleich entscheiden.

**Threshold-Konfiguration (Issue #624, ab #2792 S1c-4b ohne Wirkung):** Das frühere Feld `MetricConfig.sms_threshold` (Trip-Editor) wirkt nicht mehr und ist seit #4023 entfernt (wird beim Speichern verworfen, per Datenlauf #4023 aus dem Bestand entfernt); die Grenzen kommen aus der Profil-Ampel (s. oben). E-Mail-Tabelle nutzt das Ampel-Farbkonzept (nicht mehr `display_thresholds`).

### 3.2a Erweiterte Metrik-Tokens (Issue #1660 Scheibe B)

14 vorher wählbare, aber wirkungslose Metriken tragen jetzt ein SMS-Kürzel — Position im Format: eigener Block direkt nach `TH+:`, vor Vigilance (§2). Alle 14 folgen der Grundregel „gewählt/nicht gewählt" (§2): abgewählt entfällt das Kürzel vollständig, gewählt aber ohne Wert zeigt die Null-Form, Datenlücke macht daraus `?` (`_gap_or()`, s. §4).

Drei Wertegrammatik-Klassen:

- **(a) Threshold-Peak** (ganzzahlig): `HU` (Luftfeuchtigkeit %), `DP` (Taupunkt °C), `CP` (CAPE J/kg), `UV` (UV-Index), `CT`/`CL`/`CM`/`CH` (Bewölkung gesamt/tief/mittel/hoch %). Beispiel: `HU88@14(92@17)`. **Stand #2792 S1c-4b:** `UV` ist Ampel-gesteuert (gelb oder schlechter, Form wie bei `W`). `HU` erwähnt ab **fest 90 %** (benannte Konstante, keine Ampel-Grenze). `CP`, `CM`, `CH` haben keinen Ampel-Leser: sie zeigen immer den **Spitzenwert mit Stunde** (`{max}@{h}`, z. B. `CM60@4`), ohne Hervorhebung; nur bei fehlenden bzw. nicht positiven Werten die Null-Form. **Seit #2799 S7a2** folgen `DP`, `CT` und `CL` der Profil-Ampel wie `W`: Wert erst ab Gelb, `@hh` der ersten gelben Stunde, schlimmster Wert in Klammern, sonst Null-Form. **Seit #3816 (#3260 S5, PO-Entscheidung E2)** steht die Bewölkung (`CT`/`CL`/`CM`/`CH`) in jeder SMS, Premium-SMS und Telegram-Kurzform **immer als Zahl in Prozent**, es gibt keine Wahl und keine Stufenform: `CT70@13`, bei Verschlechterung `CT70@13(95@16)`. Ein gespeichertes Format wirkt in der SMS nicht. Beispiele: `DP17@4(19@10)`, `CM60@4`, unter Gelb `DP-`, `CT-`, `CL-`.
- **(b) Invers-Min** (wie `SL`, aber MIT Stunde und Null-Form statt Weglassen): `VS` (Sichtweite, angezeigt in km mit einer Dezimale, DTO-Feld ist Meter), `FZ` (Nullgradgrenze, m ganzzahlig; bis 2026-08-17 `NL`, wegen Kollisionsvermeidung mit dem Schnee-/`SL`-Bereich auf `FZ` umgestellt, Fix #1926). Zeigt den Tages-**Tiefst**wert mit Stunde. Die frühere schwellenabhängige Anzeige über `sms_threshold` entfällt mit #2792 S1c-4b. Beispiel: `VS0.6@11`. Die Sicht-Erwähnung in der Mail folgt der Ampel (untere Seite, gelb oder schlechter).
- **(c) Tageswert ohne Stunde:** `WD:` (dominante 8-Sektor-Windrichtung N/NO/O/SO/S/SW/W/NW, Beispiel `WD:NW`), `PT:` (dominante Niederschlagsart, Rang `FREEZING_RAIN`>`SNOW`>`MIXED`>`RAIN`, Codes `G`/`S`/`M`/`R`, Beispiel `PT:S`), `SU` (Sonnenstunden, gerundet), `HP` (Luftdruck-Tagesmittel hPa, gerundet). **Seit #2799 S7a2** folgt `SU` der Profil-Ampel (untere Grenze, Tageswert): Wert nur, wenn der Tageswert gelb oder schlechter ist (z. B. `SU0` bei 0,5 h), sonst `SU-` (z. B. 8 h in „Wandern“).

**Doppelpunkt bei Buchstaben-Werten (Issue #1824, 2026-08-14):** `WD` und `PT` sind die einzigen beiden Kürzel, deren Wert mit einem **Buchstaben** beginnt — ohne Trenner verschmolzen Kürzel und Wert zu einem Wort (`WDNW`, `PTS`) und waren nicht mehr auseinanderzulesen. Sie tragen jetzt denselben Doppelpunkt wie `TH:`/`HR:`: der Trenner gehört zum **Symbol**, nicht zum Wert, wodurch Null- und Lückenform ihn automatisch mitziehen (`WD:-`, `WD:?`, `PT:-`, `PT:?`). Für den Trip-Editor ändert sich nichts — `/api/sms-symbols` schneidet den Doppelpunkt ab, die Badge bleibt `WD`/`PT`. Unberührt bleiben `DBG[...]` (Wert beginnt mit `[`) und `CL` (amtliches `access_ban`-Flag ohne Wert, §3.4c).

Alle 14 erscheinen unverändert in Morgen- **und** Abendbriefing (kein Nacht-Sonderfall wie `N`/`FN`). Quelle je Metrik: `docs/specs/modules/fix_1660b_sms_token_wiring.md` §3/§6, Kürzel-Register unverändert `metric_catalog.sms_code`.

### 3.3 Risk-Tokens (Vigilance-Warnungen, nur Frankreich)

Die zwei Tokens bilden einen **zusammenhängenden Block** ohne Leerzeichen dazwischen:

| Token | Bedeutung | Quelle | Beispiel |
|-------|-----------|--------|----------|
| `VR:{level}@{h}` / `VR:-` | Heavy Rain Vigilance (Pluie-inondation) | Météo France `get_warning_full()` | `VR:M@17` |
| `VT:{level}@{h}` / `VT:-` | Thunderstorm Vigilance (Orages) | Météo France `get_warning_full()` | `VT:H@17` |

Levels:
- `L` = 1 (Gelb)
- `M` = 2 (Orange)
- `H` = 3 (Rot)
- `R` = 4 (Violett)
- `-` = keine Warnung

**Beispiel zusammen:** `VR:M@17VT:H@17` (kein Trennzeichen zwischen `VR:` und `VT:`) bzw. `VR:-VT:-` wenn keine Warnungen.

**Seit #2417 (AC-27):** vormals `HR:`/`TH:` — umbenannt, weil `TH:` zugleich das Gewitter-Kürzel der Vorhersage und `HR` die amtliche Starkregen-Warnung war (ein Kürzel = eine Bedeutung).

**Geographische Geltung:** Météo France Vigilance API funktioniert nur für Frankreich. Außerhalb FR werden beide Tokens **komplett weggelassen** (nicht als `-` ausgegeben).

### 3.4 Disambiguierung geteilter Kürzel

Dasselbe Kürzel kann in mehreren Blöcken vorkommen — ein Phänomen trägt überall dasselbe Kürzel, unterschieden wird der **Block**. Zwei Mechanismen, in dieser Reihenfolge:

1. **Marker** (ab v2.9): alles ab dem `!` gehört zum amtlichen Warn-Block (§3.4c). Vorhersage-Tokens tragen nie ein `!`.
2. **Eigenes Kürzel** (seit #2417): die Vigilance-Gewitterwarnung heißt `VT:`, das Vorhersage-Gewitter `TH:` — eine Positions-Unterscheidung ist nicht mehr nötig:

| Position | Bedeutung | Quelle |
|----------|-----------|--------|
| Zwischen `G` und `TH+:` | Forecast-Gewitter heute (Wettervorhersage) | Hourly Wetterdaten |
| `VT:` direkt nach `VR:` (kein Space) | Vigilance-Gewitterwarnung (offizielle Warnung) | Météo France Vigilance API |

Parser erkennen den Unterschied durch:
- Forecast-`TH:` ist von Leerzeichen umgeben
- Vigilance-`VT:` folgt **direkt** auf `VR:` ohne Leerzeichen
- Amtliches Gewitter `TS:` steht im `!`-Block (§3.4c)

### 3.4c Amtliche Warn-Token (`!`-Block, v2.9, Issue #1318)

Amtliche Unwetterwarnungen (`official_alerts`-Dienst, alle Provider) erscheinen als eigener Block am Ende der Vorhersage-Tokens, eingeleitet durch **genau ein** `!` vor dem ersten Warn-Token (1 Zeichen, GSM-7-sicher, kein Emoji). Die weiteren Warn-Tokens folgen mit normalem Leerzeichen, **ohne** zweites `!`.

| hazard | Kürzel | Bedeutung |
|--------|--------|-----------|
| `thunderstorm` | `TS` | Gewitter |
| `flood` | `FO` | Hochwasser/Erdrutsch |
| `rain` | `RA` | Starkregen |
| `wind_gust` | `WG` | Sturm |
| `snow` | `SN` | Schneefall |
| `avalanche` | `AW` | Lawine |
| `avalanche_bulletin` | `AV` | Lawinenstufe (amtlicher Lagebericht, EAWS 1-5, Ziffer statt L/M/H — `!AV4`) |
| `black_ice` | `IC` | Glatteis |
| `extreme_heat` | `HT` | Hitze |
| `extreme_cold` | `CD` | Kälte |
| `wildfire_risk` | `FR` | Waldbrand-Gefahr |
| `access_ban` | `AB` | Zugang gesperrt |

**Abgrenzung `AW` / `AV` (Issue #1430, seit #1441):** `AW` (`avalanche`) ist die amtliche Lawinen-**Warnung** (MeteoAlarm awareness_type 9, Awareness-Skala 1-4, z.B. `!AW:M`); `AV` (`avalanche_bulletin`) ist die Lawinenstufe 1-5 des amtlichen **Lageberichts** (avalanche.report, EAWS). Zwei verschiedene Aussagen auf zwei Skalen, zwei Kürzel — beide dürfen nebeneinander stehen (`!AV4 AW:M`), verglichen wird nie über die Skalen hinweg (ADR-0089).

**Sonderfall `avalanche_bulletin` (`AV`, Issue #1441):** das Token trägt die **Originalziffer** der EAWS-Stufe direkt am Kürzel — `AV4`, `AV5` —, ohne Doppelpunkt, ohne `L/M/H` und ohne Stunde (die Ausgabezeit 17:00 ist keine Warnstunde). Es steht ausschließlich im `!`-Block (nie mehr im Wintersport-Block, §3.6) und damit genau einmal, unabhängig von der Metrik-Einstellung; Kürzungspriorität wie alle amtlichen Warnungen. Der Stufenfilter wirkt wie bei allen amtlichen Warnungen auf das abgeleitete Farblevel (1, 2, 3, 4, 4). Alarm- und Premium-SMS (`render_official_alert_sms`) zeigen dasselbe Token (`!AV5`).

**Seit #2417 (AC-27):** `TS`/`FO`/`RA`/`WG`/`AB` statt `TH`/`FL`/`HR`/`W`/`CL` — die alten Kürzel glichen Wetter-Kürzeln. Die Bedeutung jedes Kürzels (en/de) steht an genau einer Stelle: Wettermetriken im Metrik-Katalog (`MetricDefinition.kuerzel_bedeutung_en/_de`), Warn-Kürzel in `hazard_symbols.py` (`HAZARD_BEDEUTUNG_*`), Bausteine und Formatzeichen in `tokens/builder.py`; der Befehl `CODES`/`KUERZEL` liefert sie per Nachricht.

**Single Source of Truth der Kürzel:** `src/output/tokens/hazard_symbols.py` — derselbe Katalog speist die Trip-Briefing-SMS, die eigenständige amtliche-Warnung-SMS (`render_official_alert_sms`) **und** die Compare-SMS (`render_compare_sms` in `src/output/renderers/comparison.py`, Issue #1332). Zwei getrennte Listen sind ein Fehler.

**Stufe:** dieselbe `L/M/H`-Skala wie die Vorhersage-Tokens, abgebildet gelb(2)→`L`, orange(3)→`M`, rot(4)→`H`.

**Filter (sicherheitsrelevant), seit Issue #1461 S3b-2a (Trips) / S3b-2b (Ortsvergleiche) auf die Startschwelle „gering" umgestellt:** Ursprünglich (bis 2026-08-05) fest — nur Stufe **orange (3) und rot (4)** erschienen, Gelb (2) und Grün (1) wurden vor dem Rendern verworfen. Für **Trips** ist die Schwelle Teil der Kanal-Einstellung `Trip.alert_channel_thresholds` (Startwert **gering**). Für den **Ortsvergleich** gibt es (Stand S3b-2b) keinen eigenen Kanal-Parameter am Bericht — `comparison.py` ruft den geteilten Kern seither mit der Startschwelle „gering" statt des vormals festen `MIN_SMS_LEVEL` auf; beim Startwert erscheint bereits **Gelb (2)**, unabhängig von der Alarm-Kanal-Schwelle desselben Ortsvergleichs (die regelt nur den Alarm-**Versand**, nicht diesen Bericht). Die alte feste Grenze (nur orange/rot) gilt beim Trip nur noch, wenn der Nutzer die Schwelle für einen Kanal auf „mittel" oder höher stellt. `L` bleibt im Mapping strukturell vorhanden, ist unterhalb der jeweils wirksamen Schwelle aber weiterhin nie sichtbar (analog zur `L`-Fußnote in §3.2). Quelle: `official_alerts_to_sms_entries(min_level=…)` (`official_alerts.py`) — `sms_trip.py`/`narrow.py` (Trip) übergeben die Nutzereinstellung, `comparison.py` (Compare) übergibt seit S3b-2b `min_official_level_for_threshold("LOW")`. Details: ADR-0046, Spec `docs/specs/modules/feat_1461_s3b2b_compare_kanal_schwelle.md`.

**Stunde `@h`:** erscheint, wenn die Warnung zu einer bestimmten Stunde beginnt (Beginn-Stunde in Ortszeit). Bei ganztägiger Gültigkeit entfällt sie ersatzlos — `WG:M`, nicht `WG:M@0`.

**Sonderfall `access_ban` (`AB`):** eine Zugangssperre ist ein binärer Zustand ohne Schweregrad (analog zu den `Z:`/`M:`-Fire-Tokens) — sie erscheint als blankes `AB` ohne Doppelpunkt und ohne Stufe, nie als `AB:H`, und trägt nie eine Stunde.

**Sortierung:** Stufe absteigend (rot vor orange), bei Gleichstand die Katalog-Reihenfolge der Tabelle oben — deterministisch, unabhängig vom Gültigkeitsbeginn.

**Truncation:** der Warn-Block fällt beim Kürzen als **letztes** — nach der gesamten SMS-Liste (§6) und nach Fire/Vigilance (höchste Priorität 11).

**Unbekannte Gefahrenart (Rückfall-Kürzel):** Steht ein `hazard`-Wert **nicht** in der Tabelle oben (neu hinzukommender Provider-Typ), wird die Warnung **niemals verworfen** — `sms_symbol_for()` (`hazard_symbols.py`) bildet ein Kürzel aus den ersten zwei ASCII-Großbuchstaben des `hazard`-Strings, ersatzweise `XX`. Der Stufenfilter (siehe „Filter" oben — seit #1461 S3b-2b bei beiden Entitäten die Startschwelle „gering", Trips zusätzlich je Kanal einstellbar) bleibt davon unberührt wirksam; gefiltert wird ausschließlich nach Schwere, nie nach „Typ unbekannt".

Würde dieses Rückfall-Kürzel mit einem der neun vergebenen Katalog-Kürzel kollidieren (z. B. `thunder_squall` → `TH` wie eine echte Gewitterwarnung), wird deterministisch auf **drei** Buchstaben verlängert (`THU`, `SNO`); notfalls wird `X` angehängt. Da alle Katalog-Kürzel ein bis zwei Zeichen lang sind, kann ein dreistelliges Kürzel strukturell nicht kollidieren.

Beides ist sicherheitsrelevant, nicht kosmetisch: eine amtliche Warnung, die still verschwindet, ist der Schaden, den dieser Block verhindern soll (Präzedenz: fehlendes `wildfire_risk`-Mapping, Issue #1239); eine Warnung, die sich als **andere** Gefahr ausgibt, ist Fehlinformation in einer Sicherheitsmeldung. Dass die Provider-Adapter unbekannte Quell-Codes heute bereits beim Einlesen wegfiltern, macht den Rückfall nicht überflüssig — er ist das Netz für den Tag, an dem ein neuer Typ dazukommt. Vertraglich abgesichert durch AC-16/AC-17 in `docs/specs/modules/sms_official_alert_tokens.md`.

**Beispiele:**

```
Nur Vorhersage:   GR20 E5 N9 D24 R0.2@6 W10@11 TH:M@16
Mit Warnung:      GR20 E5 N9 D24 R0.2@6 W10@11 TH:M@16 !TS:H@14 WG:M
Brand + Sperrung: GR20 E5 N9 D28 R- W12@11 TH:- !FR:H AB
Lagebericht:      KHW E5 N-6 D2 R- W20@11 !AV4
Nicht abrufbar:   GR20 E5 N9 D24 R0.2@6 W10@11 TH:M@16 X?
```

### 3.4d Nicht-abrufbar-Marker `X?` (Issue #1349, Folge von #1348; Kürzel seit Epic #1703 Scheibe 6)

Ein **eigenständiger** Marker `X?` (2 Zeichen, GSM-7-sicher) signalisiert: für mindestens ein Segment ist **mindestens eine abdeckende amtliche Warn-Quelle beim Fetch ausgefallen** — „keine Warnung" bedeutet dann **nicht** sicher „alles ruhig". Semantisch das Kurzform-Pendant zum E-Mail-/Telegram-Hinweis „amtliche Warnungen aktuell nicht abrufbar".

**Kürzel-Historie:** Ursprünglich `W?` — kollidierte bytegleich mit dem Wind-Datenausfall-Marker (Wind-Symbol `W` + Gap-Wert `?`, `_gap_or()`), der unabhängig von einem Warn-Ausfall auftreten kann. Epic #1703 Scheibe 6 (AC-S6-6) hat das auf `X?` geändert — `X` ist im gesamten Wetter-Kürzel-Alphabet unbenutzt und dafür reserviert.

- **Bedingung:** `any(SegmentWeatherData.official_alerts_unavailable)` — gesetzt am echten Fail-soft-Pfad (`get_official_alerts_with_status`, #1348). Strenge Regel: **eine** ausgefallene abdeckende Quelle genügt.
- **Kein Warn-Block-Token:** `X?` gehört zur eigenen Kategorie `unavailable`, trägt **nie** den `!`-Marker (§3.4c) und darf nicht als amtliche Warnung („`!X?`") gelesen werden. Es ist „nicht abrufbar", nicht „es liegt eine Warnung vor".
- **Position:** am Ende der Zeile (nach Wintersport-Block, vor `DBG`).
- **Truncation:** weder Listenzeile noch amtlicher Baustein (§6) — der sicherheitsrelevante Marker fällt unter 160-Zeichen-Druck **strukturell nie** weg.
- **Kanäle:** In Telegram-Kurzform (die `sms_text` sendet) erscheint `X?` automatisch mit; das Telegram-„rich"-Briefing und die Compare-/Trip-Mail zeigen stattdessen die ausgeschriebene Hinweiszeile bzw. den Banner.

Quelle des Flags: `src/output/tokens/dto.py` (`NormalizedForecast.official_alerts_unavailable`), Emission in `src/output/tokens/builder.py`. Vertraglich abgesichert durch `docs/specs/modules/feat_1349_sms_unavailable.md`.

### 3.4e Telegram-Kurzform folgt der SMS-Auswahl (Issue #2455)

Die Telegram-Kurzform (`telegram_style="kurzform"`, Schalter „Telegram im SMS-Kurzstil") sendet den `sms_text` und übernimmt damit die SMS-Auswahl (Metriken und Reihenfolge) 1:1; Quelle ist in beiden Kontexten `resolve_channel_lists(...).sms`, also die Spalte SMS der Tabelle „Was steht wo“ (`display_config.placements`, ADR-0124; ohne Tabelle die Grundauswahl). Die früheren Felder `channel_layouts.sms` und `channel_active_metrics.sms` werden seit #3237/#3277 nicht mehr gelesen. Das ist **gewolltes Verhalten** (PO-Entscheidung 2026-10-09), kein Defekt: eine abweichende Telegram-Auswahl bleibt bei Kurzform wirkungslos und gilt nur für das ausführliche Telegram (`rich`). Abgesichert durch `tests/tdd/test_telegram_kurzform_ignoriert_telegram_auswahl.py`; in der Oberfläche erklärt der Hinweis am Schalter die Regel. Spec: `docs/specs/modules/telegram_kurzform_sms_auswahl_2455.md`.

**Zeilenumbruch (#3706):** Seit 2026-12-03 steht die Telegram-Kurzform des Trip-Briefings mit einem Token je Zeile (Kopf eine Zeile); seit #3759 (2026-12-05) ebenso die Kurzform der Änderungs- und Radar-Alarme (`render_sms(..., telegram=True)`: Trenner `\n` statt Leerzeichen, Ortswechsel als Leerzeile, Kürzung und `+k` identisch zur SMS). Inhalt und Kürzung sind die der SMS: Umbrüche zu je einem Leerzeichen normalisiert ergeben den SMS-Text Zeichen für Zeichen; die SMS selbst bleibt byte-gleich. Regel: `telegram_format.md` §2.

### 3.4f Zeitspanne am Abweichungs-Alarm-Token (Issue #1737)

Der Abweichungs-Alarm (Trip und Ortsvergleich; `alert/render.py::render_sms`) trägt am bestehenden Ereignis-Token die Zeitspanne der betroffenen Stunden als `HH-HH` (Ortszeit, z. B. `14-16`). Die Stufen-Tokens (z. B. `TH:M->H`) bleiben unverändert; die Spanne ist **additiv**.

- **Bindestrich:** ASCII-Bindestrich `-`, nie Gedankenstrich — ein `–` kippt die SMS auf UCS-2 (70 Zeichen, #1796). Der Gedankenstrich in „betroffen HH:MM–HH:MM" gilt nur für E-Mail und Telegram.
- **Keine Stundenzeilen:** SMS und Premium-SMS (gleicher Text, `premium_sms_format.md`) tragen nur die Spanne, keine Einzelwerte. Länge: SMS ≤ 160 Zeichen, Premium-SMS ≤ 153 (#3100, `premium_sms_format.md` §1).
- **Ohne Stundenreihe** (kein Anker, keine frische Reihe) entfällt die Spanne, der Text ist byte-gleich zu vorher.
- Auswahl der betroffenen Stunden (`src/output/renderers/alert/hours.py`): Metrik mit Stufe = Stufenwechsel, Metrik ohne Stufe = Stundendifferenz ≥ Alarmschwelle; Spanne = erste bis letzte betroffene Stunde. Nur Daten, keine Empfehlung.

Spec: `docs/specs/modules/feat_1737_alarm_stundenzeilen.md`.

### 3.4g Verschärfungs-Token `UP <Y>><X>` am Radar-Alarm (Issue #2848)

Bricht ein Trip-Radar-Alarm per Mengen-Durchbruch (#2065) gegen einen bereits zugestellten Radar-Alarm **desselben Ereignisses** durch, trägt die Kurzform (SMS, Premium-SMS, Telegram-Kurzform: ein Text aus `alert/render.py::render_sms`) direkt nach dem Ortskopf und vor dem Radar-Token das Token `UP <Y>><X> ` — `Y` die zuletzt gemeldete Menge, `X` die jetzt gemessene (mm im 60-Min-Vergleichsfenster, eine Nachkommastelle, Punkt), z. B. `S3 Ziel: UP 3.1>7.3 R2.5@6:25`.

- **Nie übersetzt** (ADR-0104), ASCII/GSM-7. E-Mail und Telegram-Langform tragen stattdessen den Satz „Dasselbe Ereignis, jetzt stärker: 7,3 statt 3,1 mm" (Katalog `alarm.verschaerfung`).
- **Länge:** das Token steht vor der Zonenauswahl und ist damit vom Budget reserviert; bei Platzmangel weichen zuerst Zonen-Kürzel und Lücken-Marker, nie Kopf, Token oder Radar-Token. ≤ Limit (Alarm 140, Premium-SMS 153, absolut 160).
- **Nur echte Verschärfung:** kein Token beim Erstalarm, ohne Radar-Vorgänger im Ereignis-Register, bei Nachträgen (`Erg `) und im Ortsvergleich (dort wirkt #2065 nicht). Ohne Kennzeichen ist der Text byte-gleich zu vorher.
- `X`/`Y` können vom `R<mm>`-Wert (Stunde ab Beginn) abweichen — gewollt, nur diese beiden Zahlen erklären den Durchbruch.

Spec: `docs/specs/modules/fix_2848_radar_verschaerfung_kennzeichnen.md`.

### 3.4h Farbpaar am Abweichungs-Alarm-Token (Issue #2793 S2b)

Seit S2b folgt der Abweichungs-Alarm der Profil-Ampel (ADR-0106 P4). Am bestehenden Ereignis-Token hängt das Farbpaar „von > nach" als `:{X}>{Y}` mit den Buchstaben `G` (grün), `Y` (gelb), `O` (orange), `R` (rot). Gilt für SMS, Premium-SMS und Telegram-Kurzform (ein Text aus `alert/render.py::render_sms`).

| Art | Beispiel |
|---|---|
| Verschärfung (Farbe steigt auf/über „Alarm ab") | `G40->55:Y>O` |
| Sprung (gleiche Farbe, Änderung ≥ Sprung-Schwelle) | `G65->95:R>R` |
| Entwarnung (Farbe fällt unter „Alarm ab") | `G55->35:O>Y` |

- **Position:** direkt am Token, vor dem Hagel-Zusatz und vor der Zeitspanne `@HH-HH` (§3.4f), z. B. `G40->55:Y>O@14-16`. Das Suffix gehört zum Token und fällt nie vor dem Token weg.
- **Ortsvergleich-Pfad** (`{sign}{code}{bis}`): dasselbe Suffix, z. B. `1:+G55:Y>O`.
- **Gewitter** behält sein Stufen-Token `TH:M->H` ohne Farbpaar.
- **Beginn-Verschiebung** (D4, Δ-Logik) trägt kein Farbpaar; ihr Token ist byte-gleich zu vorher. **Nullgrad- und Schneefallgrenze** tragen seit #3944 das Farbpaar wie die übrigen Farb-Alarme (`FZ2500->2300:Y>O`, `SL2500->2300:Y>O`, Höhen in m über Meer). Seit #3945 gilt das auch für die Schneehöhe (`SD`, cm) und die Nacht-Tiefsttemperatur (`N`, °C, nur Trip); beide tragen keine Zeitspanne `@HH-HH` (§3.4f).
- **Nie übersetzt** (ADR-0104), ASCII/GSM-7. Länge ≤ Limit (Alarm 140, Premium-SMS 153, absolut 160).
- **Zahl im Token nach der Anzeige-Rundung der Metrik** (`get_decimals`, Issue #3556): Niederschlag mit einer Dezimalstelle, `R4.6->5.4:Y>O` bzw. im Ortsvergleich `1:+R5.4:Y>O`; glatte Werte ohne `.0` (`R4->12.5`). Immer **Punkt-Dezimal** (Protokoll-Token, auch in deutscher Sprache). Metriken mit 0 Dezimalen (Wind, Böen, Temperatur, Neuschnee) unverändert ganzzahlig. Vorher rundete der Token auf ganze Zahlen und zeigte z. B. „R5->5“ bei 4,6 → 5,4 mm.
- **Puffer an der Schwelle** (ADR-0106 Nachtrag D5, #3556): Verschärfung und Entwarnung entstehen erst jenseits Schwelle ± Puffer der Metrik und nie mit gleich gerundeten Von-/Bis-Werten; ein Token wie `R5->5` kann daher nicht mehr vorkommen.

Spec: `docs/specs/modules/feat_2793_s2_alarm_stufenwechsel.md` §4, `docs/specs/modules/fix_3556_alarm_schwellen_puffer.md` §5.

### 3.4i Radar-Alarm im Ortsvergleich mit mehreren Orten (Issue #1767)

Lösen im Ortsvergleich mehrere Orte gleichzeitig einen Regen-/Gewitter-Anmarsch aus, nennt die Kurzform (SMS, Premium-SMS, Telegram-Kurzform: ein Text aus `alert/render.py::render_sms`) **jeden** Ort mit eigenem Token, davor die Ortsnummer (1-basierte Position im Ortsvergleich, Regel wie beim Änderungsalarm), ohne Namenskopf und ohne `km0-0`: `1:R@14:05 3:R@14:40`.

- **Token je Ort** wie im Einzelfall: `R@14:05`, `R2.5@14:05`, `TH@14:05 R2.5`, `R now`, inklusive Ende-, Güte- und Prüfmarker (`1:R@14:05@14:15`).
- **Reihenfolge:** früherer Beginn zuerst (laufend vor kommend), Gleichstand nach Ortsnummer — dieselbe Reihenfolge wie E-Mail und Telegram.
- **Überlauf:** ganze Tokens oder keins; passen nicht alle, steht am Ende ` +k` (k = nicht genannte Orte). Der erste Ort bleibt immer. ≤ Limit (Alarm 140).
- Fehlt dem Aufrufer die Ortsnummer, steht der ASCII-Ortsname (höchstens 12 Zeichen) davor: `Zermatt:R@14:05`.
- **Ein auslösender Ort und Trip unverändert:** `Zermatt: R@14:05` bzw. `km 5-18: R@14:35`.
- Löst Entscheid 3b aus #1948 S4 ab (PO 2026-11-09, ADR-0095 Nachtrag).

Spec: `docs/specs/modules/fix_1767_nowcast_mehrort_kurzform.md`.

### 3.4j Nacht-Gewitter-Warnung je Etappe (Issue #16, ADR-0133)

Die Nacht-Warnung einer Etappe mit gesetztem Häkchen `night_watch` ist ein gewöhnlicher Gewitter-Alarm des Ziel-Segments. Die Kurzform bekommt **kein eigenes Nacht-Wort und kein neues Token**: das Gewitter steht als Stufen-Token (`TH:…`, ohne Farbpaar, §3.4h) mit der Zeitangabe, die auch jeder andere Gewitter-Alarm trägt. Beispiel (Etappe 2, Gewitter HIGH ab 02 Uhr am Folgetag): `S2 Ziel: TH:-->H@Fr02 02`.

- **Länge:** SMS ≤ 160 Zeichen, Premium-SMS ≤ 153, Telegram-Kurzform normalisiert identisch zur SMS (Zeilenumbrüche, §3.4k). Nie übersetzt (ADR-0104).
- **Ruhezeit:** Die Warnung wird auch in der Ruhezeit gesendet (ADR-0133). Am Text ändert das nichts.
- **Kanäle:** alle vier Alarm-Kanäle mit demselben Text (ADR-0095, #1701).

Spec: `docs/specs/modules/feat_16_nacht_ueberwachen.md`.

### 3.4k Telegram-Kurzform der Alarme: Zeilenumbruch (Issue #3759)

Die SMS und Premium-SMS bleiben bei Alarmen eine Zeile mit Leerzeichen als Trenner. Die Telegram-Kurzform (`AlertChannelTexts.telegram_kurzform`, `plan_telegram(style="kurzform")`) nutzt denselben Text mit Zeilenumbrüchen als Trenner:

- Kopf (z. B. `S3 Ziel:`, Bündelkopf `Alpe Nord, Joch Mitte:`) allein in der ersten Zeile; `Erg`, `UP a>b`, jedes Token je eigene Zeile.
- Orte (Ortsnummer oder Ortsname je Ort): je Ort ein Block, Blöcke durch eine Leerzeile getrennt.
- `[TEST]` allein in der ersten Zeile; ` + amtl. Warnung s. E-Mail/Telegram` als letzte Zeile.
- Überlauf ` +k` in einer eigenen Zeile (im Blockfall im eigenen Schlussblock).
- Token mit innerem Leerzeichen (`G45->72@Do15 13-18`, `R11:30 2,5 h früher`, Zonen-Suffix ` km8-12`) bleiben in einer Zeile.

Kürzung (welche Token entfallen), Länge (Alarm ≤ 140 Zeichen) und Wortlaut sind für SMS und Telegram gleich; normalisiert (Zeilenumbrüche als Leerzeichen gelesen) ist die Telegram-Kurzform identisch zur Alarm-SMS. Premium-SMS und E-Mail bleiben unverändert. Spec: `docs/specs/modules/feat_3759_alarm_kurzform_zeilen.md`.

**Amtliche Warnung und Entwarnung (seit #3760, Scheibe C aus #3706):** Die Telegram-Kurzform der amtlichen Warnung (Trip und Orte, Versand und Vorschau) nutzt den amtlichen SMS-Text (§3.4c) mit Zeilenumbruch als Trenner (`render_official_alert_sms_with_allclears(..., sep="\n")`): Ortskopf (`nur Hyeres:`, mit Etappen-Präfix `S5 Seg 1:`) allein in der ersten Zeile, jede Warnung samt Zeit und Ort (`HT:L Do01-23:59 alleOrte`) in einer eigenen Zeile, jede Entwarnung in einer eigenen Zeile mit dem `+` am ersten Entwarn-Token (`+TS:M>- Seg 1`), Überlauf `+k` als eigene letzte Zeile. Beide Trenner sind ein Zeichen lang, daher entfallen in SMS und Telegram dieselben Token, und die Entwarnung steht in der Kurzform genau dann, wenn sie in der SMS steht. Die amtliche SMS und Premium-SMS bleiben byte-gleich. Spec: `docs/specs/modules/feat_3760_amtlich_kurzform_zeilen.md`.

### 3.4b Confidence-Symbol `C` — entfallen (v2.34, Issue #2233)

Das in v2.1 (Issue #121) spezifizierte Token `C+`/`C~`/`C?` wurde nie im Builder erzeugt und ist per PO-Entscheid 2026-09-08 aus dem Vertrag gestrichen: `confidence_pct` ist keine wählbare Metrik (#710), und das SMS-Zeichenbudget ist knapp. Die Vorhersage-Verlässlichkeit erscheint nur im E-Mail-Textblock.

### 3.5 Fire-Risk-Tokens (Korsika-spezifisch)

Optional, nur für Trips in Korsika ausgegeben. Quelle: `risque-prevention-incendie.fr` (täglicher JSON-Feed).

| Token | Bedeutung | Beispiel |
|-------|-----------|----------|
| `Z:HIGH{ids}` | Fire-Zone Risk Level 2 (HIGH) | `Z:HIGH208,217` |
| `MAX{ids}` | Fire-Zone Risk Level 3 (MAX) | `MAX209` |
| `M:{ids}` | Restricted Massifs (Zugangsbeschränkungen) | `M:3,5,9` |

Der vollständige Block wird als zusammenhängender Abschnitt nach den Vigilance-Tokens platziert:

```
Z:HIGH208,217 MAX209 M:3,5,9
```

Wenn keine relevanten Zonen/Massifs aktiv sind: **Block komplett weglassen** (kein `Z:-`).

**Geographische Geltung:** Nur ausgeben wenn `trip.country == "FR"` und mindestens eine GR20-Zone betroffen ist.

### 3.6 Wintersport-Tokens (optional)

| Token | Bedeutung | Quelle |
|-------|-----------|--------|
| `SD{cm}` | Schneehöhe gesamt | `snow_depth_cm` |
| `NS24+{cm}` | Neuschnee 24h | `snow_new_24h_cm` |
| `SL{m}` | Schneefallgrenze | `snowfall_limit_m` |

> **Seit #2799 S7a3a (v2.52): `SD` folgt der Profil-Ampel (Regel C).** Der Tageswert (Tagesmaximum
> der Schneehöhe) steht als Wert, wenn die Vorlage für die Schneehöhe **keine Grenze** hat **oder**
> die Stufe **gelb oder schlechter** ist; sonst steht die Null-Form `SD-`. Kein `@h`. Grenzen „unten“
> (`Wert < Grenze`): Skitouren rot < 15, orange < 30, gelb < 50 cm; Wintersport rot < 10, orange < 20,
> gelb < 40 cm; die übrigen Vorlagen haben keine Grenze. Beispiele: Skitouren 25 cm → `SD25`,
> Skitouren 60 cm → `SD-`, Allgemein 80 cm → `SD80`. Fehlt die Schneehöhe, entfällt das Token wie
> bisher (nie `SD?`). Ein gesetzter Mindestwert der Metrik (`threshold`) blendet weiterhin aus.
> Gilt identisch für Premium-SMS und Orte-SMS.

> **`FZ` und `SL` nennen dieselbe Zahl wie Mail und Telegram (Regel #3934, wirksam seit #3926).** Stundenwerte des Tagesfensters auf ganze Meter gerundet: der schärfste, wenn er nach
> der Ampel gelb oder schlechter ist, sonst der kleinste (Gleichstand: früheste Stunde); ohne Bezugshöhe der
> kleinste. `FZ` trägt die Stunde dieses Werts, ohne Stundenwerte bleibt `FZ-` bzw. `FZ?`. `SL` steht ohne
> Stunde, ohne Stundenwerte mit dem kleinsten Tageswert; Werte `<= 0` sind kein Wert, dann entfällt das Token.
> Beispiel Skitouren, höchste Stelle 2400 m, 3300 m um 9 Uhr und 2500 m um 12 Uhr: `FZ3300@9`.
> Bei Vorlagen, in denen tief schlecht ist, bleibt es beim Tiefstwert. Regel: `tagesgrenze_m` (`src/output/metric_format.py`).

> **Seit Issue #1441:** `AV{1-5}` (Lawinenstufe) ist kein Wintersport-Token mehr. Die Stufe kommt
> aus dem amtlichen Lagebericht und steht im `!`-Warnblock (§3.4c, `avalanche_bulletin`), genau
> einmal und unabhängig von der Metrik-Einstellung.

> **Kürzel-Umstellung 2026-08-01 (#1435 E3b).** Schneehöhe hieß bis dahin `SN`,
> Neuschnee `SN24+`, Schneefallgrenze `SFL`. Die drei Kürzel stammen jetzt aus
> dem zentralen Wetter-Register (`metric_catalog.sms_code`: `SD`/`NS`/`SL`);
> das `24+`-Suffix beim Neuschnee bleibt Grammatik (24-Stunden-Fenster). Grund:
> `SN` bezeichnet in derselben Zeile die **amtliche Schneewarnung** (§3.4c,
> `hazard_symbols.py`) — diese bleibt unverändert `SN`, und kein Vorhersage-Token
> beginnt mehr so. Spec: `docs/specs/modules/fix_1435_e3b_sms_kuerzel.md`.

Nur ausgeben wenn der Trip als Wintersport markiert ist (`trip.profile == "wintersport"`). Details siehe `docs/specs/wintersport_extension.md`.

> 🔴 **KORREKTUR 2026-08-11: `WC` IST im Produktivpfad erreichbar — und ist eine
> Wert-Dublette von `FK`.** Hier stand bis dahin das Gegenteil („im Produktivpfad
> nicht erreichbar … seit Einführung faktisch tot", Klarstellung v2.12, Issue
> #1410 §4). Das war zum Zeitpunkt der Formulierung richtig und ist seit
> **#1660 B** (2026-08-10) überholt: `SMS_MULTI_SYMBOLS_BY_METRIC["wind_chill"]
> = ("FK", "FD", "WC")` (`sms_trip.py:183`) erzeugt alle drei Symbole, sobald
> die Metrik `wind_chill` gewählt ist — unabhängig von `profile`.
>
> **Zweimal am laufenden Code gemessen** (2026-08-11): die reale Briefing-SMS
> des Trips KHW enthielt `FK10 … WC10`, eine Gegenprobe über
> `TripReportFormatter().format_email(...).sms_text` lieferte `FK1 … WC1`.
> **Beide Male trägt `WC` denselben Wert wie `FK`** (Quelle `day.wind_chill_c`,
> `builder.py:259`) — in einer auf 160 Zeichen gekürzten Nachricht verbraucht
> derselbe Messwert also zweimal Platz.
>
> **Korrektur 2026-08-15 (Issue #1728 Scheibe 1):** Die hier angekündigte
> Entscheidung „`WC` fällt mit #1728 ersatzlos weg" ist **nicht** eingetreten.
> PO-Entscheidung E3 (`docs/specs/modules/feat_1728_s1_temp_aufloesung.md`
> DEC-3): „WC soll bleiben" — `SMS_MULTI_SYMBOLS_BY_METRIC["wind_chill"] =
> ("WC",)` bleibt unverändert bestehen, zur Vermeidung von Regression #1450.
> Die Wert-Dublette zu `FK` bleibt damit ebenfalls unverändert bestehen. Eine
> als Entscheidung formulierte Ankündigung ist keine Zusicherung über
> künftigen Code — verwandt mit, aber nicht dieselbe Fehlerklasse wie im
> Absatz unten: dort überholte eine spätere Änderung eine zuvor wahre
> Aussage, hier erwies sich eine bereits zum Zeitpunkt des Schreibens
> geplante Änderung beim Umsetzen als nicht vollzogen.
>
> Unverändert richtig bleibt: `WC` ist **nicht** die gefühlte Temperatur des
> Trip-Briefings im Sinne der Auswahl — dafür stehen `FN`/`FK`/`FD` (§3.2).
>
> **Fehlerklasse, zur Warnung:** eine Aussage über den eigenen Code, die stimmte,
> dann durch eine Änderung überholt wurde und die niemand prüft. Dieselbe Klasse
> traf am selben Tag den Editor-Hinweis „SMS kennt keine Spalten-Reihenfolge"
> (seit #1677 falsch). Kein Test hält Dokumentationstexte gegen das tatsächliche
> Verhalten.
>
> **Korrektur 2026-08-16 (Fix #1887 Scheibe A):** `WC` entfällt jetzt
> ersatzlos — die oben zweimal am laufenden Code nachgewiesene Wert-Dublette
> zu `FK` war der Auslöser. Die PO-Freigabe zu #1887 legt die frühere Regel
> „verschieden von `FD` ⇒ bleibt" dem Sinn nach aus: die gemessene
> Redundanz betrifft `FK` (identisches Feld, Fenster und Aggregation), nicht
> `FD`. Damit ist auch die zuvor unter #1728 E3 getroffene Entscheidung „WC
> soll bleiben" abgelöst. Spec: `fix_1887_e6a_sms_kuerzel_register.md`.

### 3.7 Debug-Token

| Token | Bedeutung | Beispiel |
|-------|-----------|----------|
| `DBG[{provider} {confidence}]` | Provider-Auswahl + Konfidenz | `DBG[MET MED]` |

Nur in Dry-Run / Debug-Modus angehängt, ansonsten weggelassen.

---

## 4. Null-Repräsentation

| Token | Null-Form | Anmerkung |
|-------|-----------|-----------|
| `N` (nur Abend) | `N-` | Nur bei fehlender Nacht-Temperatur (Datenlücke); bei jeder Ampel-Stufe steht die Zahl, nie `N-` bei Grün (seit v2.54, #2799 S7a3b) — **nur im Abendbriefing**; im Morgenbriefing fehlt der Token komplett (kein `N-`). **Nur** bei aktivierter Metrik „Nacht-Tiefsttemperatur“ (Issue #1484, vorher „Temperatur“ per #1415) — zur zusätzlichen `?`-Form bei Datenlücke s. Hinweis unten |
| `L` (bis 2026-08-17 `K`, Fix #1926) | `L-` | Bei fehlender Gehzeit-Tiefsttemperatur — **nur** bei aktivierter Metrik „Tages-Tiefsttemperatur“ (`temperature_day_low`, Issue #1728, 2026-08-15; bis dahin an aktivierter Metrik „Temperatur“ (Issue #1415) + Auswertungswahl „nur Tiefstwert“ gekoppelt) — zur zusätzlichen `?`-Form bei Datenlücke s. Hinweis unten |
| `D` | `D-` | Bei fehlender Tag-Temperatur — **nur** bei aktivierter Metrik „Tages-Höchsttemperatur“ (`temperature_day_high`, Issue #1728, 2026-08-15; bis dahin an „Temperatur“, Issue #1415, gekoppelt) — zur zusätzlichen `?`-Form bei Datenlücke s. Hinweis unten |
| `D{min}/{max}` bzw. `FD{min}/{max}` (Bereich, Issue #1824) | je Hälfte einzeln: `D13/-`, `D-/27`, `D-/-`, `D13/?`, `D?/?` | Jede Hälfte trägt unabhängig Wert, Null-Form oder Lückenform. Weil die `-`/`?`-Wahl heute an EINEM tagesweiten Lücken-Flag hängt, sind die gemischten Formen `D-/?` und `D?/-` praktisch nicht erreichbar — syntaktisch erlaubt sind sie dennoch |
| `FN` | `FN-` | **Nur** bei aktivierter Metrik „Gefühlte Nacht-Tiefsttemperatur“ (`wind_chill_night`, Issue #1660; vorher „Gefühlte Temperatur“, Issue #1410), wenn lediglich die Daten fehlen. Ist die Metrik nicht gewählt, erscheint gar nichts — auch keine Null-Form — zur zusätzlichen `?`-Form bei Datenlücke s. Hinweis unten |
| `FL` / `FD` (bis 2026-08-17 `FK`, Fix #1926) | `FL-` / `FD-` | **Nur** bei aktivierter Metrik „Gefühlte Tages-Tiefsttemperatur“ bzw. „Gefühlte Tages-Höchsttemperatur“ (`wind_chill_day_low`/`wind_chill_day_high`, Issue #1728, 2026-08-15; bis dahin gemeinsam an „Gefühlte Temperatur“ + Auswertungswahl gekoppelt, Issue #1660), wenn lediglich die Daten fehlen. Ist die jeweilige Metrik nicht gewählt, erscheint gar nichts — auch keine Null-Form (Issue #1410) — zur zusätzlichen `?`-Form bei Datenlücke s. Hinweis unten |
| `R` / `PR` | `R-` / `PR-` | Bei fehlendem Niederschlag oder keiner Stunde gelb oder schlechter (Ampel) |
| `W` / `G` | `W-` / `G-` | Bei fehlendem Wind oder keiner Stunde gelb oder schlechter (Ampel) |
| `TH` / `TH+` | `TH:-` / `TH+:-` | Bei fehlendem Gewitter oder keiner Stunde ab „leicht“ — zur zusätzlichen `?`-Form bei Datenlücke und bei ausgefallenen Gewitterdaten (#3888) s. Hinweise unten |
| `UV` | `UV-` | Bei fehlendem Wert oder keiner Stunde gelb oder schlechter (Ampel) |
| `HU` | `HU-` | Bei fehlendem Wert oder keiner Stunde ab 90 % (fest) — zusätzliche `?`-Form bei Datenlücke s. Hinweis unten |
| `DP`/`CP`/`CT`/`CL`/`CM`/`CH` | `DP-` usw. | Bei fehlendem Wert bzw. nicht positivem Spitzenwert; `DP`/`CT`/`CL` zusätzlich unter Gelb (Profil-Ampel seit #2799 S7a2, s. §3.2a). `CP`/`CM`/`CH` ohne Ampel-Gate — zusätzliche `?`-Form bei Datenlücke s. Hinweis unten |
| `VS` / `FZ` (bis 2026-08-17 `NL`, Fix #1926) | `VS-` / `FZ-` | Klasse (b), bei fehlenden Stundenwerten (das frühere Invers-Gate über `sms_threshold` entfällt mit #2792 S1c-4b) |
| `WD:` / `PT:` / `SU` / `HP` | `WD:-` / `PT:-` / `SU-` / `HP-` | Klasse (c), bei fehlendem Tageswert (`SU` zusätzlich bei Tageswert unter Gelb, seit #2799 S7a2) — anders als bei den Wintersport-Token (unten) gibt es hier eine Null-Form, kein komplettes Weglassen (DEC-3, `fix_1660b_sms_token_wiring.md`). Der Doppelpunkt bei `WD:`/`PT:` gehört zum Symbol und steht deshalb auch in Null- und Lückenform (Issue #1824, Muster `TH:-`) |
| `VR` / `VT` (Vigilance) | `VR:-VT:-` | Bei keiner Vigilance-Warnung; immer paarweise |
| `Z` / `M` (Fire) | komplett weglassen | Kein `Z:-`, einfach Block entfernen |
| `SD`/`NS24+`/`SL` | komplett weglassen | Wintersport-Tokens nicht zwingend; bei fehlendem Wert. `SD` hat seit #2799 S7a3a zusätzlich die Null-Form `SD-` (Wert vorhanden, Vorlage mit Grenze, Stufe grün; §3.6) |
| `DBG` | komplett weglassen | Nur Debug-Modus |

**Zur `?`-Form (Issue #1328, erweitert um `TH+:` durch Fix #1482, um die Temperatur-Kürzel durch Fix #1483 (2026-08-04/05) und um die 14 erweiterten Metrik-Kürzel durch Issue #1660 Scheibe B, 2026-08-10; Kürzel `K`→`L`/`FK`→`FL`/`NL`→`FZ` seit Fix #1926, 2026-08-17):** Bei einer Datenlücke im ausgewerteten Fenster wird die Null-Form `-` zu `?` („unbekannt”) — das gilt für die Schwellwert-Kürzel `R`/`PR`/`W`/`G`/`TH:` des berichteten Tages sowie für `TH+:` der Folge-Etappe, wenn diese existiert, ihre Daten aber weder über den Trend-Pfad noch den Fallback-Fetch beschaffbar waren. Dieselbe Regel gilt für alle 14 Kürzel aus §3.2a (`HU`/`DP`/`WD`/`CP`/`PT`/`CT`/`CL`/`CM`/`CH`/`VS`/`SU`/`UV`/`HP`/`FZ`) — auch die vier Tageswert-Kürzel ohne Stunde (`WD`/`PT`/`SU`/`HP`) zeigen bei Datenlücke `?` statt `-`. Existiert schlicht kein Folgetag (letzte Etappe des Trips), bleibt es unverändert bei `TH+:-`, nie `TH+:?`. Seit Fix #1483 gilt dieselbe Regel auch für die Temperatur-Kürzel `N`/`L`/`D`/`FN`/`FL`/`FD` — eine Datenlücke im Fenster zeigt jetzt `N?`/`L?`/… statt `N-`/`L-`/…; fehlt lediglich der Wert ohne Datenlücke, bleibt es bei `-`. Beide Kürzel-Gruppen laufen über denselben gemeinsamen Helfer `_gap_or()` (`builder.py:120-130`), aufgerufen aus `_mk_metric()` (Zeile 150) bzw. der Temperatur-Schleife in `build_token_line()` (Zeile 299).

**Fix #1794 (2026-09-19) — `PR` zusätzlich metrik-lokal:** Bis hierhin löste ausschließlich das segmentweite `has_data_gap` (Datenpunkt fehlt komplett) die `?`-Form aus. Für `PR` allein gibt es jetzt einen zweiten, unabhängigen Auslöser: Die Fensterpunkte liegen vollständig vor (`has_data_gap=False` bleibt korrekt), tragen aber durchgängig `pop_pct=None` (Fallback-Kette WEATHER-05a/05b für dieses Feld erschöpft). Ohne diese Ergänzung zeigte `PR` in diesem Fall fälschlich die Null-Form `PR-` — identisch zu „geprüft, kein Regen" statt „keine Daten". Ein echtes `pop_pct=0` bleibt davon unberührt und zeigt weiterhin `PR-`. Umsetzung: neues DTO-Feld `pop_all_missing` (`DailyForecast`, `dto.py`), berechnet in `_segments_to_normalized_forecast()` (`sms_trip.py`), eingespeist in `build_token_line()` (`builder.py`) als `gap = today.has_data_gap or (sym == "PR" and today.pop_all_missing)` — nur für `PR`, alle anderen Kürzel bleiben allein am segmentweiten Flag. Betrifft SMS, Telegram-Kurzform (`telegram_style="kurzform"`) und Premium-SMS, da alle drei denselben `sms_text`-Pfad teilen; Telegram-Rich war bereits None-sicher. Spec: `docs/specs/modules/fix_1794_arome_precip_prob_null.md`.

**#3888 (2026-12-17) — `TH:`/`TH+:` bei ausgefallenen Gewitterdaten:** Fehlt die Gewitterquelle ohne Vertretung (`thunder_unavailable`, #3879), wird `-` zu `?`. Anders als bei der Datenlücke trägt auch ein **gefundener** Wert das Zeichen, angehängt am Ende (`TH:M@14(H@16)?`): die Grundvorhersage zeigt Gewitter, die Gewitterquelle konnte es nicht bestätigen. Jede Etappe trägt ihr eigenes Merkmal; andere Kürzel ändern sich nicht. Ist Gewitter abgewählt, steht kein Hinweis. Längster Wert hinter dem Kürzel: `M@14(H@16)+HL?` (14 Zeichen). Spec: `docs/specs/modules/feat_3888_gewitter_kurzform.md`.

---

## 5. Werte-Formate

### Temperaturen
- Ganzzahlig gerundet (z.B. 9.1 → `9`, 9.7 → `10`).
- Negative Vorzeichen erlaubt: `N-12`, `D-5`.

### Niederschlag (mm)
- **Eine Nachkommastelle**, auch wenn die zweite `0` ist (z.B. `0.2`, `1.4`).
- Bei `0` Niederschlag: Token ist `R-` (nicht `R0.0`).

### Wind / Böen (km/h)
- Ganzzahlig.

### Wahrscheinlichkeit (%)
- Ganzzahlig (kein Dezimalzeichen).

### Gewitter bei Datenausfall (#3888)
- `?` (kein Wert), `?+HL` (nur Hagel), `M@14?`, `M@14(H@16)?`, `M@14(H@16)+HL?`: das `?` schließt den Wert immer ab, außer vor einem Hagel-Suffix ohne Gewitterwert.
- **Teilausfall einzelner Stunden (#3909):** Das `?` steht am Gewitterwert der Etappe bzw. Folge-Etappe, sobald Stunden ohne Gewitterwert darin liegen (Merkmal `thunder_gap`, nicht nur bei Totalausfall). Ein Satz entsteht in SMS, Premium-SMS und Kurzform nie; die Zeitfenster stehen nur in Mail und Telegram-Langform (`renderer_email_spec.md`).

### Stunden
- 0–23, ohne führende Null.

### Threshold == Max-Optimierung
- Wenn der Threshold-Wert exakt dem Tagesmaximum entspricht und beide am gleichen Zeitpunkt liegen, wird **nur der Threshold ausgegeben**, der `(max@h)`-Block entfällt. Beispiel: `W15@14` statt `W15@14(15@14)`.

---

## 5a. Ad-hoc-Verlauf in Kurzform (Issue #2207, Epic #2133 S5)

Der **Ad-hoc-Verlauf einer Einzelgröße** (getipptes Metrik-Wort, z. B. `wind`
oder `visib`) ist keine Token-Zeile im Sinne von §2 — er beantwortet eine
Frage nach dem *Stundenverlauf* einer einzigen Größe. Auf E-Mail und Telegram
antwortet er ausgeschrieben (`Sichtweite — Verlauf`, Zeilen mit `HH:MM`), auf
**Premium-SMS und `sms`** in der hier beschriebenen Kurzform. Erzeugt in
`TripCommandProcessor._format_drilldown_kurzform()`; die Wechselpunkt-Gruppen
kommen aus demselben Helfer wie die Langform (`_gruppiere_wechselpunkte()`,
Issue #2185), damit die Gruppengrenzen beider Fassungen nicht auseinander
laufen können.

**Aufbau:** `{Kürzel} {wert}@{h1}-{h2} {wert}@{h} …`

```
VS 0.3@14-16 5.0@17 42.5@18-21
```

| Element | Regel |
|---|---|
| Kürzel | `metric.sms_code`; ist er leer (im Katalog genau `temperature_night` und `temperature_day_high`), tritt `col_label` an seine Stelle (`Night`, `DayMax`) — **keine** zweite Abkürzungsliste |
| Folgetag | `+` direkt am Kürzel (`VS+`), Konvention wie `TH+` — ohne das wären die Stundenzahlen zwischen heute und morgen mehrdeutig |
| Bereich | Aufeinanderfolgende Stunden mit **identischem Anzeigetext** verschmelzen zu `{wert}@{h1}-{h2}`; eine Einzelstunde bleibt `{wert}@{h}` |
| Lücke | Fehlt ein Zeitpunkt ganz, **bricht der Bereich** — ein Bereich behauptet nie Gültigkeit für eine ungemessene Stunde (#2167) |
| Werte-Format | Ohne Einheit, gerundet nach `metric.decimals` (Konventionen §5); Stunden 0–23 **ohne** führende Null |
| Nicht-numerische Größen | Tragen dieselben Kürzel wie im Briefing, nicht den ausgeschriebenen Wert: Windrichtung als Himmelsrichtungs-Kürzel (`W`, `NW` … wie §3.2a, aus `metric_format.himmelsrichtung()`), Gewitter als Stufenbuchstabe (`-`/`L`/`M`/`H` wie §3.2/§4, aus `thunder_label_value()` + `tokens/metrics.LEVELS`) — die Kurzform ist nie länger als die Langform |
| `?` | Ein Zeitpunkt, der **vorliegt, aber keinen Wert trägt**, erscheint als `?@{h}` — die Bedeutung „unbekannt" aus §4. Der Unterschied zur fehlenden Stunde ist der zwischen „nichts gemessen" und „gar nicht abgefragt" |
| Keine Daten | Ist die Größe für Ort und Zeitraum insgesamt nicht befüllt, lautet die ganze Antwort `{Kürzel} no data` — englisch wie der übrige Kurztext, kein Schweigen und keine leere Zeile („geführt ≠ gefüllt") |
| Zeichensatz | Der fertige Text läuft durch `fold_ascii()` (§1) — ein einziges GSM-7-fremdes Zeichen (Gedankenstrich, `·`, `°`, Umlaut aus einem `col_label`) würde die Nachricht auf UCS-2 umschalten und das Budget faktisch halbieren |

**Kürzung (eigene Regel, NICHT die Rangfolge aus §6):** Gemessen wird **nach**
der Faltung („erst falten, dann kürzen"). Passt die Zeile nicht in 160
Zeichen, fallen **hintere ganze** Gruppen weg — nie ein Teil einer Gruppe,
nie eine Gruppe aus der Mitte. Wurde gekürzt, benennt ein englischer Anhang
die Zahl der nicht mehr gezeigten Stunden; ohne Kürzung erscheint **kein**
Anhang. Der Anhang zählt zur 160er-Grenze mit.

```
VS 0.3@10 5.0@11 12.5@12 8.2@13 3.1@14 +2h not shown
```

Ein Verlauf ergibt immer **genau eine** Nachricht — keine Aufteilung auf
mehrere Premium-SMS.

**Grenze je Kanal (seit v2.49, Issue #3133):** Die 160 oben gelten für `sms`.
Für `premium_sms` liest die Kürzung die Grenze aus
`CHANNEL_LIMITS["premium_sms"]` = **153** (dieselbe Regel, nur früher gekürzt).
Alle übrigen Premium-SMS-Befehlsantworten folgen ebenfalls „genau eine
Nachricht ≤ 153": HILFE/KUERZEL seitenweise, sonstige Antworten zentral mit
`~` gekürzt — Einzelheiten `premium_sms_format.md` §4 „Antwortlänge".

---

## 5b. Orte-SMS: Token-Zeile je Ort (seit v2.47, Issue #3172, ADR-0125)

Die Orte-SMS (`render_compare_sms`, auch Premium-SMS und Telegram-Kurzstil der Orte —
derselbe Text) schreibt je Ort **die Token-Zeile der Trip-SMS** (§2–§6): dieselben Kürzel,
dieselbe Wert-Syntax, dieselbe Hervorhebung `@h` nach der Abo-Ampel, gebaut über denselben
Token-Baukasten (`output/tokens/builder.py::build_token_line`, Eingaben aus
`output/renderers/orte_sms.py`). Eine eigene Formatierung für Orte gibt es nicht mehr (ADR-0125).

**Form (PO-Entscheidungen 2026-11-19, „jedes Zeichen ist kostbar“):** Die Orte-SMS hat **keinen
Kopf und kein Datum** und nennt **keine Ortsnamen**. Die Orte heißen `O1`, `O2`, … wie die Etappen der
Trip-SMS (`E3`); die Nummer ist die Stelle in der Reihenfolge des Abos, gezählt über **alle** Orte
(auch Orte ohne Daten), und ändert sich beim Kürzen nie. Ortsteil = `O{n} {Token}` **ohne
Doppelpunkt**, zwischen Orten steht **ein Leerzeichen** (kein `; `). Die Karte „Was steht wo“ erklärt
`O1` in der Legende („Ort 1 in der Reihenfolge des Abos“). Die Trip-SMS schreibt seit #3174 ebenso ohne Doppelpunkt (`E3 N12 D17 …`).

| Fall | SMS |
|---|---|
| mehrere Orte | `O1 D9/13 W- O2 D8/11 W-` |
| genau ein Ort | `O1 D8/11 W-` |
| ein Ort ohne Daten unter anderen | `O1 D9/13 W- O2 n/a O3 D7/10 W-` |
| alle Orte ohne Daten | `O1 n/a O2 n/a` (kein Sondertext; der Versand schickt dann nichts, `no_weather`) |
| leere SMS-Liste | `O1 O2` |

**Telegram-Kurzstil (#3758, Scheibe A2 aus #3706):** derselbe Text, aber je Ort ein Block mit
einem Token je Zeile (`+k Orte`/`X?` je eine Zeile am Ende); Umbrüche zu je einem Leerzeichen
normalisiert ergeben die SMS Zeichen für Zeichen, die SMS selbst bleibt byte-gleich
(`telegram_format.md` §2).

**Zeichengrenze:** 160 wie die Trip-SMS (`SMSTripFormatter.format_sms(max_length=160)`). Die
Premium-SMS ist derselbe Text, solange er ≤ 153 Zeichen hat; sonst kürzt derselbe Renderer mit 153
(Regel wie beim Trip, #3100; `compare_briefing_aufbau.compare_premium_sms_rendern`).

**Beispiele** (fester Beispiel-Datensatz der Karte „Was steht wo“, `placements_beispiel`, SMS-Liste
nie eingestellt, Werte aus dem echten Renderer):

| Orte | SMS |
|---|---|
| 1 | `O1 D15/19 W30@10(43@16) R1.0@15(1.3@16) PR70%@13 TH:L@14(M@15) SU5 CT84@16 UV3@9(7@13) VS- SD0 NS24+0 G41@9(62@16) FZ3300@9 WD:SW FD12/17 CL53@16 CM42@16 CH25@9` (160 Zeichen; Premium-SMS ohne die letzte Zeile) |
| 3 | `O1 D15/19 W30@10(43@16) R1.0@15(1.3@16) PR70%@13 O2 D16/20 W31@10(44@16) R1.0@15(1.3@16) PR70%@13 O3 D17/21 W32@10(45@16) R1.0@15(1.3@16) PR70%@13` |
| 5 | `O1 D15/19 W30@10(43@16) O2 D16/20 W31@10(44@16) O3 D17/21 W32@10(45@16) O4 D18/22 W31@9(46@16) O5 D19/23 W32@9(47@16)` |

Regeln je Ort:

- **Auswahl, Folge, Roh/Einfach** aus der SMS-Spalte der Tabelle „Was steht wo“ (ADR-0124);
  „nie eingestellt“ folgt der Vergleichstabelle der Mail (Registerfolge `D W R PR TH SU CT UV VS SD
  NS L G …`, #3047 Runde 7, B-L4). Tiefst- und Höchstwert stehen wie im Trip als Bereich unter dem
  Höchstwert-Kürzel (`D-5/0`, `FD12/17`). **Wolken (`CT`, `CL`, `CM`, `CH`) stehen in der Orte-SMS
  immer als Zahl** (`CT84@16`), nie als Stufe: PO-Entscheidung E2 vom 2026-11-21
  (#3260, „Bewölkung in SMS und Premium-SMS: beide als Zahl, keine Wahl in der SMS“), bestätigt
  2026-11-30. Ein gespeichertes Format (auch Einfach) wirkt in der SMS nicht; `sms` ist keine
  Format-Stelle. Der Kanal-Validator (#3572) meldet eine Stufe in der Orte-SMS als Verstoß. Seit
  #3816 (#3260 Schritt 5) gilt dasselbe für die Trip-SMS.
- **Werte:** Stundengrößen (`R`, `PR`, `W`, `G`, `TH:`, `HU`, `DP`, `UV`, `CT`/`CL`/`CM`/`CH`, `VS`,
  `FZ`, `WD:`, `PT:`) aus den Stundenwerten des Tagesfensters am Ort (Ortszeit); Tageswerte
  (`L`, `D`, `FL`, `FD`, `SU`, `HP`, `SD`, `NS24+`, `SL`) aus derselben Quelle wie die Orte-Mail.
  Temperaturen ganzzahlig gerundet (keine negative Null), Windrichtung als Himmelsrichtung (`WD:NW`).
- **Leer- und Fehlwerte wie im Trip (§4):** `-` = geprüft und unauffällig (unter Gelb, kein Regen,
  kein Gewitter), `?` = an diesem Ort kein Wert vorhanden (`W?`, `D?`). Wintersport (`SD`, `NS24+`,
  `SL`) ohne Wert entfällt wie im Trip (`builder._wintersport`, nie `SD?`), auch bei „nie eingestellt“.
- **Ausgefallene Gewitterdaten (#3888):** nur der betroffene Ort trägt `TH:?` bzw. den Wert mit `?` am Ende
  (§3.2, §4); die anderen Orte bleiben unverändert.
- **Nacht `N`/`FN` und Folgetag `TH+:` entfallen bei Orten** (ADR-0125 Nr. 5); die Gewitter-Zeile
  ist `TH:` allein.
- **Amtliche Warnungen** als `!`-Block am Ende des Ortsteils (§3.4c, Startschwelle „gering“).
- **Warndienst nicht erreichbar (#3047 Runde 7, B-L2):** Ist an mindestens einem Ort eine amtliche
  Warnquelle ausgefallen, endet die SMS einmal mit ` X?` (§3.4d); der Marker fällt nie weg.

**Abgelöst (ADR-0125):** die Zellform `Kürzel Leerzeichen Wert mit Einheit` (`W 13 km/h`, `FL -5C`,
`WD 33`; `compare_kanal_metriken.md` §3), der Zähler `?N` für fehlende bzw. nicht darstellbare
Größen (v2.37, #1405 S3) und der Platzmangel-Zähler `+N` im Ortsteil (#1362 S5b). Fehlende Werte
tragen `?` am eigenen Token, unmappbare Auswahl-Einträge erzeugen kein Zeichen mehr (die Mail weist
sie aus), was nicht passt, fällt still vom Listenende (§6). Ebenfalls abgelöst (PO 2026-11-19): der Kopf
`Orte TT.MM.:` bzw. `{Ort} TT.MM.:` (#3122 B5, v2.45/v2.46), die Ortsnamen, der Trenner `; ` und die
Sondertexte `Orte: keine Daten`/`{Ort}: keine Daten`; die Grenze 153 gilt nur noch für die Premium-SMS.

---

## 6. Truncation-Strategie

Wenn die zusammengesetzte Token-Zeile >160 Zeichen ist, wird so gekürzt (seit v2.40, #3047 Runde 7, PO-Entscheidung 2026-11-16; Spec `docs/specs/modules/feat_3047_einstellung_gleich_mail_pruefkatalog.md`, Nachtrag Runde 7, AC-23):

1. `DBG[...]`
2. **Die SMS-Liste von hinten:** es fällt immer die hinterste Listenzeile, und zwar als Ganzes — alle Token derselben Zeile (z.B. `N D` der Temperatur, `TH: TH+:` des Gewitters, `FN FD TF` der gefühlten Temperatur) fallen gemeinsam. „Liste" ist die SMS-Liste des Nutzers (Folge aus dem Editor, §2 Fix-#1677-Absatz); ohne Nutzerliste gilt die Standardfolge aus §2. Token, die nicht in der Liste stehen (stehen hinter ihr), fallen zuerst. Sicherheitsrelevante Größen bleiben dadurch erhalten, dass die Vorbelegung sie vorn führt. Trip und Ortsvergleich kürzen nach derselben Regel.
3. Amtliche Bausteine zuletzt, nach aufsteigender Priorität: Fire (`Z:`, `MAX`, `M:`), dann Vigilance (`HR:TH:`/`VR:VT:`), dann der amtliche Warn-Block `!` (§3.4c) — einer bleibt immer stehen.
4. `X?` (Warndaten nicht abrufbar) fällt nie.

> **#3122 (ADR-0124):** Name und SMS-Anfang bei Orten siehe §5b (seit v2.45). Die Kürzung vom Listenende bestätigt ADR-0124 Nr. 3; dieser Abschnitt gilt unverändert.

**Orts-Überlauf in der Orte-SMS (`render_compare_sms`, seit v2.43, #3047 Runde 7, AC-23, ADR-0095 — ein Vergleich braucht mehrere Orte; seit v2.47 in der Token-Zeile, ADR-0125 Nr. 4):** Ist die SMS zu lang, wird in dieser Folge gekürzt:
1. die Listenzeilen **aller** gezeigten Orte vom Listenende — alle Orte tragen gleich viele Listenzeilen (die größte Zahl, bei der alle passen), ohne Zähler, bis je Ort nur noch die erste Listenzeile steht;
2. erst dann entfallen ganze Orte vom Ende und werden als ` +k Orte` ausgewiesen (ADR-0011) — Orte **ohne** amtliche Warnung zuerst; ein Ort mit Warnung bleibt mit `!`-Block sichtbar; die gezeigten Orte behalten ihre Nummer `O{n}` (z. B. `O1 D15/19 O2 D16/20 O16 D18/22 !TS:H@14 +13 Orte`);
3. sind nur noch Orte mit Warnung (oder ein einziger Ort) übrig, darf auch die erste Listenzeile fallen (der `!`-Block bleibt).
Bis v2.42 füllte der erste Ort die SMS und alle weiteren Orte ohne Warnung fielen als ` +k Orte` weg; bis v2.46 kürzte jeder Ort auf dasselbe Zeichen-Budget und wies verdrängte Zellen als `+N` aus.

Abgelöst: die feste Rangfolge bis v2.39 (`DROP_ORDER`: erweiterte Token → Wintersport → Fire → Peak-Werte → gefühlte Temperatur → `PR` → `L D N` → Last Resort, #1677 AC-6). Die Peak-Werte `(max@h)` werden nicht mehr gesondert gestrichen; sie gehören zu ihrer Zeile.

`{Name}` plus mindestens **ein** Risk- oder Wert-Token ist Pflicht. Wenn nach allen Truncation-Schritten immer noch >160 Zeichen: ValueError.

> **Premium-SMS-Trip (#3100, ADR-0124 Nr. 8):** Die Premium-SMS nutzt denselben Text. Ist der SMS-Text ≤ 153 Zeichen, ist er identisch; sonst kürzt derselbe Formatter nach denselben Regeln 1–4 mit Grenze 153 (`premium_sms_format.md` §1). Die Premium-SMS hat keine eigene Auswahl.

---

## 7. Pflicht-Tokens

- `{Name}` ist immer im Output (ohne Token steht nur das Präfix, z. B. `E3`).
- Mindestens **ein** Wert-/Risk-Token ist Pflicht (z.B. `TH:M@14`, `W22@14`, `R0.2@6` oder `VR:M@17`).
- Reine Null-Zeilen sind erlaubt und zeigen "alles ruhig" — Abendbriefing (alle
  gezeigten Metriken gewählt): `Ballone N- D- R- PR- W- G- TH:- TH+:-`;
  Morgenbriefing (ohne `N`, Issue #1319): `Ballone D- R- PR- W- G- TH:- TH+:-`.
- **Kein Vorhersage-Kürzel ist unbedingt** (Issue #1415): Jedes Kürzel setzt die
  zugehörige Metrik im Trip voraus; abgewählt entfällt es samt Null-Form. Wählt
  ein Nutzer gar keine Metrik, bleibt nur der Header — dann ist die
  „mindestens ein Token"-Regel oben nicht erfüllbar und auch nicht gemeint.

---

## 8. Beispiele

Alle Beispiele sind ≤160 Zeichen. Seit Issue #1319 Scheibe D (2026-07-23) fehlt `N` in
Morning-Report-Beispielen komplett (nicht `N-`); Beispiele ohne explizite Report-Typ-Kennzeichnung,
die `N` zeigen, sind als Abendbriefing zu lesen.

### 8.1 Morning Report (Forecast, kein Risiko)
```
Ballone D16 R- PR10%@14(20%@17) W- G- TH:- TH+:-
```
**Länge:** 48 Zeichen. (Kein `N`-Token — Morgenbriefing.)

### 8.2 Morning Report (mit Schwellenwerten)
```
Paliri D24 R0.2@6(1.4@16) PR20%@11(100%@17) W10@11(15@17) G20@11(30@17) TH:M@16(H@18) TH+:M@14(H@17)
```
**Länge:** 100 Zeichen. (Kein `N`-Token — Morgenbriefing.)

### 8.3 Evening Report mit Vigilance + Fire-Block (Korsika)
```
Paliri N8 D24 R0.2@6(1.4@16) PR20%@11(100%@17) W10@11(15@17) G20@11(30@17) TH:M@16(H@18) TH+:M@14(H@17) VR:M@17VT:H@17 Z:HIGH208 M:24
```
**Länge:** 133 Zeichen.

### 8.4 Update Report (nur kritische Werte)
```
Paliri D24 G35@14(58@17) TH:H@15 VR:-VT:H@15
```
**Länge:** 44 Zeichen.

### 8.5 Wintersport
```
Arlberg N-12 D-5 SD180 NS24+25 SL1800 W45@12 G78@14(85@16)
```
**Länge:** 58 Zeichen. (Bis #1441 stand hier zusätzlich `AV3` — die Lawinenstufe steht seither
als amtlicher Lagebericht im `!`-Block, §3.4c.) (Bis Fix #1887 stand hier zusätzlich `WC-22` am Ende —
entfallen, verdoppelte den Wert von `FK`, s. §3.6/§9.)

### 8.6 Mit Debug
```
Monte N15 D25 R- PR20%@14 W22@14(28@16) G35@14(48@17) TH:M@14 TH+:- DBG[MET MED]
```
**Länge:** 80 Zeichen.

### 8.7 Alles ruhig (alle Null)
```
Ballone N9 D16 R- PR- W- G- TH:- TH+:-
```
**Länge:** 38 Zeichen.

---

## 9. Datenquellen-Mapping

| Token | Quelle | Aggregation | Status (gregor_zwanzig) |
|-------|--------|-------------|--------------------------|
| `N` (nur Abend, Issue #1319) | `night_weather` (Ankunft→06:00 Folgetag am Etappenziel) via `night_temp_min_c()`; Fallback `SegmentWeatherSummary.temp_min_c` wenn `night_weather` fehlt | MIN über `t2m_c` im Nachtfenster; im Morgenbriefing entfällt der Token komplett | ✅ vorhanden |
| `D` | `SegmentWeatherSummary.temp_max_c` (Tag-Segment) | MAX über alle Geo-Punkte | ✅ vorhanden |
| `R` | `precip_1h_mm` hourly | Ampel-Hervorhebung + MAX | ✅ vorhanden |
| `PR` | `pop_pct` hourly | Ampel-Hervorhebung + MAX | ✅ vorhanden |
| `W` | `wind10m_kmh` hourly | Ampel-Hervorhebung + MAX | ✅ vorhanden |
| `G` | `gust_kmh` hourly | Ampel-Hervorhebung + MAX | ✅ vorhanden |
| `TH` | `thunder_level` hourly | Threshold + MAX (NONE<LOW<MED<HIGH, seit Issue #1474 vierstufig) | ✅ vorhanden |
| `TH+` | Folgetag `thunder_level` | wie TH, aber +1 Tag | ✅ vorhanden |
| `HR` (Vigilance) | Météo France `get_warning_full()` | offizielle Warnung | ⚠️ Provider TODO |
| `TH` (Vigilance) | Météo France `get_warning_full()` | offizielle Warnung | ⚠️ Provider TODO |
| `!`-Warn-Block (§3.4c) | `SegmentWeatherData.official_alerts` (`official_alerts`-Dienst, alle Provider, 9 hazards) | Dedup (`dedupe_official_alerts`) + Filter Stufe ≥ Startschwelle je Kanal (SMS ohne gesetzten Wert „mittel“, ADR-0131; seit #1461 S3b-2a/S3b-2b, s. §2), Kürzel aus `hazard_symbols.py` | ✅ vorhanden (Issue #1318) — **andere Quelle** als die beiden Vigilance-Zeilen darüber, die weiterhin am alten `get_warning_full()`-Pfad hängen |
| `Z`/`M` | `risque-prevention-incendie.fr` | tagesaktueller JSON | ⚠️ Provider TODO |
| `SD`/`NS24+`/`SL` | GeoSphere/SLF | siehe Wintersport-Spec | ⚠️ teilweise vorhanden |
| `AV` | amtlicher Lagebericht `avalanche.report` (`avalanche_bulletin`, Warn-Block) | CAAML v6, EAWS 1-5 | ✅ seit #1441 (Tirol, Südtirol, Trentino, Kärnten) |
| `FN` / `FL` / `FD` (bis 2026-08-17 `FK`, Fix #1926) | `night_wind_chill_min_c` / `wind_chill_min_c` / `wind_chill_max_c` | Open-Meteo `apparent_temperature`, GeoSphere | ✅ vorhanden (Issue #1410) — `FL`/`FD` seit #1728 (2026-08-15) über die eigenen Metriken `wind_chill_day_low`/`wind_chill_day_high` gegated (s. §2) |
| `L` (bis 2026-08-17 `K`, Fix #1926) | `temp_min_c` (Gehzeit-Fenster) | Provider | ✅ vorhanden (Issue #1410) — seit #1728 (2026-08-15) nur bei aktivierter Metrik „Tages-Tiefsttemperatur“ (`temperature_day_low`); bis dahin hing das Kürzel an der Auswertungswahl „nur Tiefstwert“ von „Temperatur“. Ist zusätzlich `temperature_day_high` aktiv, trägt `D{min}/{max}` denselben Wert in der ersten Hälfte (Issue #1824) |
| `HU` | `humidity_pct` hourly | Spitze + MAX (Klasse a; Erwähnung fest ab 90 %, #2792 S1c-4b) | ✅ vorhanden (Issue #1660 Scheibe B) |
| `DP` | `dewpoint_c` hourly | Ampel-Hervorhebung + MAX (Klasse a, seit #2799 S7a2, s. §3.2a) | ✅ vorhanden (Issue #1660 Scheibe B) |
| `CP` | `cape_jkg` hourly | Spitze + MAX (Klasse a, kein Ampel-Leser, s. §3.2a) | ✅ vorhanden (Issue #1660 Scheibe B) |
| `UV` | `uv_index` hourly | Ampel-Hervorhebung + MAX (Klasse a) | ✅ vorhanden (Issue #1660 Scheibe B) |
| `CT`/`CL` | `cloud_total_pct`/`cloud_low_pct` hourly | Ampel-Hervorhebung + MAX (Klasse a, seit #2799 S7a2, immer als Zahl seit #3816, s. §3.2a) |
| `CM`/`CH` | `cloud_mid_pct`/`cloud_high_pct` hourly | Spitze + MAX (Klasse a, kein Ampel-Leser, s. §3.2a) | ✅ vorhanden (Issue #1660 Scheibe B) |
| `VS` | `visibility_m` hourly | Tages-MIN + Stunde, Anzeige in km (Klasse b, Invers-Gate) | ✅ vorhanden (Issue #1660 Scheibe B) |
| `FZ` (bis 2026-08-17 `NL`, Fix #1926) | `freezing_level_m` hourly | Tages-MIN + Stunde (Klasse b, Invers-Gate) | ✅ vorhanden (Issue #1660 Scheibe B) |
| `WD:` | `wind_direction_deg` hourly | dominanter 8-Sektor, Gleichstand → Sektor des Wind-Peaks (Klasse c) | ✅ vorhanden (Issue #1660 Scheibe B; Doppelpunkt seit #1824) |
| `PT:` | `precip_type` hourly | dominanter Typ, Gleichstand → Rang `FREEZING_RAIN`>`SNOW`>`MIXED`>`RAIN` (Klasse c) | ✅ vorhanden (Issue #1660 Scheibe B; Doppelpunkt seit #1824) |
| `SU` | Fensterpunkte via `WeatherMetricsService.calculate_sunny_hours()` | DNI-Interpolation, Fallback proportional bewölkt (Klasse c) | ✅ vorhanden (Issue #1660 Scheibe B) |
| `HP` | `pressure_msl_hpa` hourly | arithmetisches Tagesmittel (Klasse c) | ✅ vorhanden (Issue #1660 Scheibe B) |
| `DBG` | `source.chosen`, `source.confidence` | aus DebugBuffer | ✅ vorhanden |

Markierte TODOs sind separate Issues, nicht Teil dieser Spec.

---

## 10. Geographische Einschränkungen

| Token-Block | Geltung | Verhalten außerhalb |
|-------------|---------|--------------------|
| Forecast (N…TH+) | global | immer ausgeben, **soweit die Metrik gewählt ist** (§2, Issue #1415) |
| Vigilance (`HR`/`TH`) | nur Frankreich | komplett weglassen (kein `-`) |
| Fire (`Z`/`M`) | nur Korsika (FR) | komplett weglassen |
| Wintersport (SD…SL) | AT/CH/Tirol/Südtirol/Trentino | komplett weglassen, wenn Provider fehlt |

---

## 11. Single Source of Truth

Diese Token-Zeile ist die **einzige verbindliche Repräsentation** der Wetterzusammenfassung. Alle anderen Formate leiten sich daraus ab:

| Channel | Verwendung |
|---------|-----------|
| SMS / Satellit | 1:1 die Token-Zeile (≤160 Zeichen; Premium-SMS ≤153, `premium_sms_format.md`) |
| E-Mail Subject | Auszug: `{Etappe} – {ReportType} – {MainRisk} – D{val} W{val} G{val} TH:{level}` |
| E-Mail Body | Token-Zeile als erstes, danach human-readable Summary + Tabellen |
| Push-Notification | Auszug der Token-Zeile (Titel) + Long-Form (Body) |
| Debug-Log | Token-Zeile + DebugBuffer-Inhalt |

Implementationen, die SMS-Text und E-Mail-Subject getrennt erzeugen, sind als **Bug** zu betrachten.

---

## 12. Versionierung & Quellen

| Version | Datum | Änderung |
|---------|-------|----------|
| 1.0 | 2025-12-27 | Initiale Spec mit N, D, R, PR, W, G, TH, TH+, DBG |
| 2.0 | 2026-04-25 | Vigilance-Block (HR/TH), Fire-Block (Z/M), Wintersport-Sektion, Disambiguierungs-Regel, vollständiges Datenquellen-Mapping |
| 2.1 | 2026-05-15 | Confidence-Symbol `C` (Issue #121) — GSM-7-konformes `+`/`~`/`?` nach `TH+:` |
| 2.2 | 2026-05-31 | WL-Token für Großwetterlage (Issue #122) — `+`/`~`/`-` nach `C`, vor `HR:`; Truncation NACH `C` aber VOR `PR` |
| 2.3 | 2026-05-31 | WL-Token aus SMS entfernt (Issue #479) — `C+/C~/C?` deckt den Stabilitäts-Use-Case ab; WL-Block bleibt nur in der E-Mail erhalten, jetzt aus `min(confidence_pct_min)` der Folge-Etappen abgeleitet statt aus Z500-Ensemble-API |
| 2.4 | 2026-06-06 | Konfigurierbare Threshold pro Metrik (Issue #624) — `MetricConfig.sms_threshold` optional per Metrik in `display_config` (Trip-Editor), Fallback auf `DEFAULTS`; E-Mail-Tabelle bleibt separate Logik |
| 2.5 | 2026-06-26 | SMS PR-Token-Befüllung (Issue #887) — `_segments_to_normalized_forecast()` in `sms_trip.py` erzeugt synthetisches `pop_hourly` aus `agg.pop_max_pct`, damit SMS-Token `PR{p}%` nicht mehr leer bleibt |
| 2.6 | 2026-07-01 | km-Bereichs-Bewahrung in Header (Issue #936) — `_sanitize_stage_name()` erkennt `km`-Marker und bewahrt vollständigen km-Bereich (z.B. `km0-11`) statt ihn nach 10 Zeichen abzuschneiden; Prefix gekürzt, km-Teil vollständig |
| 2.7 | 2026-07-13 | Faltungs-Konvention auf alle Schriften erweitert (Issue #1253) — bisher nur Umlaute; einzige Quelle jetzt `fold_ascii()` in `src/utils/ascii_fold.py` (ADR-0022: `anyascii` + deutsche Digraph-Map + zeichenweiser `?`-Guard gegen stille Buchstaben-Löschung), gilt jetzt durchgängig „erst falten, dann kürzen" auch im SMS-Titelzeilen-Pfad (`_sms_stage_prefix`) |
| 2.8 | 2026-07-16 | `TH+`-Datenquelle korrigiert (Issue #1275) — aggregiert jetzt über ALLE Segmente der tatsächlichen Folge-Etappe (statt nur das letzte Segment der heutigen Etappe zu prüfen) und nutzt dieselbe Fetch-/Aggregations-Kette wie die E-Mail-Outlook-Tabelle (`_build_stage_trend()`); stimmt dadurch garantiert mit deren Wert überein |

| 2.9 | 2026-07-20 | Amtlicher Warn-Block `!` in der Trip-Briefing-SMS (Issue #1318) — 9 internationale Gefahren-Kürzel aus dem einzigen Katalog `src/output/tokens/hazard_symbols.py` (§3.4c), Filter ab Stufe ORANGE, `@h` nur bei nicht-ganztägigem Beginn, `CL` ohne Stufe, höchste Truncation-Priorität; §3.4 von positions- auf marker-basierte Disambiguierung verallgemeinert; die eigenständige amtliche-Warnung-SMS nutzt denselben Katalog (alte deutsch abgeleitete Kürzel `HZ`/`ST`/`RR`/`GL`/`ZG`/`WB`/`KL` entfallen ersatzlos) |
| 2.10 | 2026-07-23 | Compare-SMS zeigt jetzt denselben `!`-Warn-Block (Issue #1332, Bugfix) — `render_compare_sms` (`src/output/renderers/comparison.py`) nutzt `official_alerts_to_sms_entries`/`sms_symbol_for` aus demselben Katalog wie die Trip-Briefing-SMS; vorher zeigte die Compare-SMS gar keine amtlichen Warnungen |
| 2.11 | 2026-07-23 | `N` (Nacht-Tiefsttemperatur) nur noch im Abendbriefing (Issue #1319 Scheibe D) — Morgenbriefing lässt den Token komplett weg (kein `N-`); Wert-Quelle wechselt abends von `SegmentWeatherSummary.temp_min_c` (Tagessegment) auf `night_weather` (Ankunft→06:00 Folgetag am Ziel), Fallback aufs alte Verhalten wenn `night_weather` fehlt; große E-Mail-Tabelle „🌙 Nacht am Ziel" bleibt unverändert. Spec: `docs/specs/modules/night_temp_evening_only.md` |
| 2.12 | 2026-07-28 | Tiefsttemperatur unterwegs + gefühlte Temperatur in der SMS (Issue #1410, Epic #1372) — neue Token `K` (kälteste Gehzeit-Stunde, immer, neben `N`) sowie `FN`/`FK`/`FD` (gefühlte Parität zu `N`/`K`/`D`, nur bei aktivierter Metrik `wind_chill`); `N` liest jetzt das eigene DTO-Feld `night_temp_min_c` statt `temp_min_c` in-place zu überschreiben (`K` bleibt dadurch abends erhalten); Kürzungsreihenfolge um den Felt-Schritt VOR `PR` erweitert und der im Code seit jeher vorhandene Last-Resort-Schritt nachgetragen (Doku-Drift §6); `WC` als Legacy-CLI-only gekennzeichnet (§3.6/§9). Löst DEC-2 aus `night_temp_evening_only.md` ab (morgens jetzt Spanne statt Einzelwert). Spec: `docs/specs/modules/trip_min_temp_and_felt_shortforms.md` |
| 2.13 | 2026-07-29 | EINE Gehzeit-Berechnung fuer alle Kanaele (Issue #1417) — `K`/`D`/`FK`/`FD` stammen jetzt aus `day_window.collect_hiking_window_points()`, derselben Quelle wie Mail-Kachelzeile, E-Mail-Kurzzusammenfassung und Telegram-Kurzuebersicht. Vorher unterschiedliche Fenster je Kanal (Ankunftsstunde in der Mail inklusiv, in SMS/Telegram nicht) — dieselbe Etappe zeigte je nach Kanal verschiedene Werte. Geltende Regel: Ankunftsstunde des letzten VERWERTBAREN Teils inklusiv, innere Grenzen genau einmal; ausgefallene Teile werden uebersprungen. Quellenspalten in §3.2 entsprechend praezisiert; Klarstellung ergaenzt, dass `D` trotz des Namens „Tag-Max" die Gehzeit meint und nicht den Kalendertag. Spec: `docs/specs/modules/hiking_window_single_source.md` |

| 2.14 | 2026-08-01 | Schnee-Kürzel folgen dem Wetter-Register (Issue #1435 Etappe E3b) — Schneehöhe `SN`→`SD`, Neuschnee `SN24+`→`NS24+`, Schneefallgrenze `SFL`→`SL` (`metric_catalog.sms_code`). Grund: `SN` bezeichnete in derselben Zeile zugleich die **amtliche Schneewarnung** (§3.4c, `hazard_symbols.py`) — diese bleibt unverändert `SN`, kein Vorhersage-Token beginnt mehr so. Position im Format, Kürzungs-Rangfolge (§6) und die inverse Schwellwertlogik der Schneefallgrenze (#873) unverändert; gespeicherte Nutzereinstellungen liegen als `metric_id` vor und bleiben wirksam. `TH:` (Grammatik) und `WC`/`FN`/`FK`/`FD` bleiben bewusste Ausnahmen. Spec: `docs/specs/modules/fix_1435_e3b_sms_kuerzel.md` |

| 2.15 | 2026-08-03 | Gemessene Temperatur folgt der Metrik-Auswahl (Issue #1415, PO-Entscheidung) — `N`/`K`/`D` waren die letzten unbedingten Vorhersage-Token und erschienen auch bei abgewählter Metrik „Temperatur“ (Beleg aus einer echt zugestellten SMS: `E3: K13 D16 FK13 FD16 R12.2@20 …` mit ausgeschalteter Temperatur). Jetzt gilt für **jedes** Kürzel dieselbe Zweiteilung: geprüft, aber kein Wert ⇒ Null-Form (`K-`), abgewählt ⇒ Kürzel entfällt vollständig. Die dritte Stufe „nicht abrufbar ⇒ `R?`“ (#1328) gibt es unverändert nur bei den Schwellwert-Kürzeln; für die Temperatur-Kürzel existiert sie nicht (`render_temperature()` kennt nur Zahl oder `-`) — als bekannte Ist-Abweichung in §2 vermerkt, Entscheidung offen. Umsetzung über denselben Weg wie `FN`/`FK`/`FD` (#1410): die Mehrfach-Tabelle in `sms_trip.py`, umbenannt von `SMS_FELT_SYMBOLS_BY_METRIC` zu `SMS_MULTI_SYMBOLS_BY_METRIC` und um `"temperature": ("N", "K", "D")` ergänzt — kein zweiter Bindungsweg. §2 (Pflicht-Spalte), §3.2, §4 (Null-Formen), §7 (Pflicht-Token) und §10 entsprechend nachgezogen; die verbliebene Ist-Abweichung `TH+:` ist unter §2 ausdrücklich vermerkt. |
| 2.16 | 2026-08-04 | Doku-Nachtrag (Issue #1474, ohne Codeänderung an dieser Datei) — `TH:`/`TH+:` sind seit der bereits gemergten Vorgänger-Scheibe (`860a3baf`, 2026-08-03) vierstufig: `L`("leicht") besetzt den vorher unerreichbaren Token-Platz neben `M`/`H` (`NONE<LOW<MED<HIGH`). §3.2 und §9 zeigten bis hierhin noch die alte Dreistufigkeit — nachgetragen im Zuge der Folge-Scheibe `fix-1474-gewitterschwelle-cockpit`, die dieselbe Ordinalskala für die Erwähnungsschwelle nutzt. Details: `docs/reference/decision_matrix.md` Abschnitt „Gewitter-Stufen“. |
| 2.17 | 2026-08-04 | `TH+:` folgt jetzt exakt derselben Grundregel wie `TH:` (Fix #1482) — löst die beiden in v2.15 unter §2 vermerkten Ist-Abweichungen auf: (1) `TH+:` hängt jetzt an der Metrik-Bindung „Gewitter“ (`SMS_MULTI_SYMBOLS_BY_METRIC["thunder"]`) und verschwindet bei abgewählter Metrik, statt wie bisher immer zu erscheinen; (2) `TH+:` kann jetzt `TH+:?` zeigen, wenn die Folge-Etappe existiert, ihre Gewitterdaten aber nicht beschaffbar waren — vorher zeigte dieser Fall fälschlich die Entwarnung `TH+:-`. Unverändert: `TH+:-` bleibt reserviert für „kein Folgetag“ (letzte Etappe des Trips). Zusätzlich (PO-bestätigt bei Spec-Freigabe): `TH+:` nutzt jetzt denselben im Trip-Editor konfigurierten Gewitter-Schwellwert wie `TH:` statt eines hartkodierten Defaults. Betrifft §2 (Token-Tabelle, Grundregel-Absatz, Bekannte Ist-Abweichungen), §3.2 (`TH+:`-Zeile), §4 (Null-Repräsentation, `?`-Form-Hinweis). Spec: `docs/specs/modules/fix_1482_th_plus_metrik_luecke.md`. |
| 2.18 | 2026-08-05 | Temperatur-Kürzel zeigen jetzt `?` bei Datenlücke (Fix #1483) — löst die in v2.15 unter §2 vermerkte Ist-Abweichung auf: `N`/`K`/`D`/`FN`/`FK`/`FD` zeigten bei einer Datenlücke im ausgewerteten Fenster bislang fälschlich `-` statt `?`, obwohl die Schwellwert-Kürzel `R`/`PR`/`W`/`G`/`TH:`/`TH+:` diesen Fall längst über dieselbe Regel signalisierten. Umsetzung: neuer gemeinsamer Helfer `_gap_or()` (`builder.py:120-130`), extrahiert aus der bisherigen Inline-Zeile in `_mk_metric()` (Zeile 150) und zusätzlich von der Temperatur-Schleife in `build_token_line()` (Zeile 299) genutzt — reines Verhaltens-Angleichen, keine neue Bedingung. `_wintersport()` bleibt bewusst unverändert und zeigt weiterhin nie `?` (kein gemeinsamer Aufrufpfad mit `_gap_or()`). Betrifft §2 (Grundregel-Absatz, Bekannte Ist-Abweichungen), §4 (Null-Repräsentation, `?`-Form-Hinweis). Spec: `docs/specs/modules/fix_1483_temp_gap_marker.md`. |
| 2.19 | 2026-08-05 | Der `!`-Warn-Block-Filter (§3.4c) ist für **Trips** keine feste Grenze mehr — Issue #1461 S3b-2a lässt die bisher fest verdrahtete `MIN_SMS_LEVEL`-Schwelle (orange) in der neuen, je Alarm-Kanal einstellbaren Kanal-Schwelle (`Trip.alert_channel_thresholds`) aufgehen. Startwert **gering** je Kanal ⇒ der Trip-Briefing-SMS-/Telegram-Text zeigt künftig auch **gelbe** (Stufe 2) amtliche Warnungen, die vorher nie erschienen; die alte feste Grenze bleibt nur erhalten, wenn der Nutzer die Schwelle bewusst auf „mittel“ oder höher setzt. Der Alarm-**Versand** (`render_official_alert_sms`) war schon vorher ungefiltert und bleibt unverändert. Der **Ortsvergleich** (`comparison.py`) behält den festen Vorgabewert, bis Folgescheibe S3b-2b ihn nachzieht. §2 (Token-Tabelle) und §3.4c entsprechend präzisiert. ADR-0046, Spec: `docs/specs/modules/feat_1461_s3b2a_kanal_schwelle.md`. |
| 2.20 | 2026-08-06 | Folgescheibe S3b-2b: der `!`-Warn-Block-Filter des **Ortsvergleichs** (`comparison.py`) geht ebenfalls auf die Startschwelle „gering" über — `render_compare_sms`/`render_compare_telegram` rufen den geteilten Kern jetzt mit `min_official_level_for_threshold("LOW")` statt des vormals festen `MIN_SMS_LEVEL` (orange). Der Compare-SMS-/Telegram-Bericht zeigt künftig auch **gelbe** (Stufe 2) amtliche Warnungen, die vorher nie erschienen. Anders als beim Trip gibt es dafür keinen eigenen, je Kanal einstellbaren Bericht-Parameter — die neue Alarm-Kanal-Schwelle des Ortsvergleichs (`ComparePreset.alert_channel_thresholds`) regelt ausschließlich den Alarm-**Versand**, nicht diesen Bericht (derselbe Zielkonflikt wie beim Trip, gleiche Auflösung). §2 (Token-Tabelle) und §3.4c entsprechend präzisiert. ADR-0046, Spec: `docs/specs/modules/feat_1461_s3b2b_compare_kanal_schwelle.md`. |
| 2.21 | 2026-08-09 | Temperatur-Trennung Scheibe A (Issue #1660): (1) `FN` hängt nicht mehr an „Gefühlte Temperatur" (`wind_chill`), sondern an der neuen eigenen wählbaren Metrik „Gefühlte Nacht-Tiefsttemperatur" (`wind_chill_night`) — exakt analog zu `N`/`temperature_night` seit #1484; `FK`/`FD`/`WC` bleiben bei `wind_chill`. (2) Die seit #1357 vorhandene Auswertungswahl (Spanne/Tiefstwert/Höchstwert/Mittelwert je Metrik) wirkt jetzt auch in der SMS: `K` nur bei gewähltem „Tiefstwert", `D` nur bei „Höchstwert" (Metrik „Temperatur"); `FK`/`FD` analog bei „Gefühlte Temperatur"; „Nur Mittelwert" entfernt beide Token der jeweiligen Größe ersatzlos, kein Rückfall auf die Spanne. `N`/`FN` sind von der Auswertungswahl unberührt (eigene Metriken ohne Auswertungswahl). Betrifft §2 (Token-Reihenfolge-Tabelle, Hinweis zu `K`/`FK`/`FD`/`FN`), §3.2 (`FN`-Zeile), §4 (Null-Repräsentation). Spec: `docs/specs/modules/fix_1660a_temp_trennung.md`. |
| 2.22 | 2026-08-10 | SMS-Token-Verdrahtung Scheibe B (Issue #1660): 14 bisher wählbare, aber wirkungslose Metriken bekommen ein Kürzel — `HU`/`DP`/`WD`/`CP`/`PT`/`CT`/`CL`/`CM`/`CH`/`VS`/`SU`/`UV`/`HP`/`NL` (Kürzel unverändert `metric_catalog.sms_code`, kein neuer Katalogeintrag). Drei Wertegrammatik-Klassen: Threshold-Peak (HU/DP/CP/UV/CT/CL/CM/CH, wie `R`/`W`/`G`), Invers-Min mit Stunde (VS/NL, wie `SL` aber mit `{min}@{h}` statt reinem Tageswert und Null-Form statt Weglassen), Tageswert ohne Stunde (WD/PT/SU/HP). Position: eigener Block nach `TH+:`, vor `C`/Vigilance (§2); Kürzungsrang direkt nach `DBG`, vor den Wintersport-Token (§6, DROP_ORDER). Erscheinen in Morgen- und Abendbriefing gleich (kein Nacht-Sonderfall). Betrifft §2, neuer §3.2a, §4, §6, §9. Spec: `docs/specs/modules/fix_1660b_sms_token_wiring.md`. |

| 2.24 | 2026-08-11 | 🔴 **Korrektur einer Falschaussage, keine Formatänderung.** §3.6 und §9 behaupteten, `WC` sei „im Produktivpfad nie erreichbar" und „seit Einführung faktisch tot" (v2.12, #1410 §4). Das stimmte damals und ist seit **#1660 B** (2026-08-10) überholt: `SMS_MULTI_SYMBOLS_BY_METRIC["wind_chill"] = ("FK","FD","WC")` erzeugt alle drei Symbole, sobald `wind_chill` gewählt ist — unabhängig von `profile`. Zweimal am laufenden Code gemessen (reale KHW-Briefing-SMS `FK10 … WC10`; Gegenprobe über `format_email(...).sms_text` → `FK1 … WC1`): **`WC` trägt denselben Wert wie `FK`**, verbraucht in der 160-Zeichen-Grenze also doppelt Platz. `WC` fällt mit **#1728** ersatzlos weg. Fehlerklasse: eine Aussage über den eigenen Code, die durch eine spätere Änderung überholt wurde und die kein Test gegen das Verhalten hält — dieselbe Klasse traf am selben Tag den Editor-Hinweis „SMS kennt keine Spalten-Reihenfolge" (seit #1677 falsch, →#1719 S3). **[Korrektur 2026-08-15, s. v2.27: die angekündigte Entfernung von `WC` ist NICHT eingetreten — PO-Entscheid #1728 E3 „WC soll bleiben", s. §3.6/§9.]** |
| 2.25 | 2026-08-13 | Präzisierung zu §1 (Zeichensatz), keine Formatänderung. `fold_ascii()` bleibt die einzige Quelle für **Buchstaben**-Transliteration, deckt aber die GSM-7-**Extension-Tabelle** (Form-Feed, `^{}\[~]\|€`) nicht ab — diese Zeichen sind bereits ASCII/kein Buchstabe und liefen bei amtlichen Alarm-SMS (§ „Amtliche Warnungen") unverändert durch, was die SMS-Kodierung still auf UCS-2 umschaltet (67 statt 153 Zeichen je Teil). Fix in `alert/render.py::_ascii()`: feste Ersetzungstabelle `_ASCII_EXTENSION_REPLACEMENTS`, angewendet vor `fold_ascii()`. Betrifft nur den amtlichen-Alarm-SMS-/Premium-SMS-Pfad (`render_official_alert_sms`), nicht das Trip-Briefing (`sms_trip.py`, dort bislang kein Fund). Issue #1796, Spec: `docs/specs/modules/fix_1796_official_alert_gsm7_extension.md`. |

| 2.26 | 2026-08-14 | **Zwei Formatänderungen aus der Lektüre eines echten KHW-Briefings (Issue #1824).** (A) **Bereichs-Token:** Sind bei „Temperatur“ bzw. „Gefühlte Temperatur“ BEIDE Auswertungen gewählt, stehen Tiefst- und Höchstwert nicht mehr als zwei Token (`K13 D27`), sondern als einer: `D13/27` (gefühlt `FD10/20`). Trennzeichen ist `/`, nicht `-` — bei Minusgraden wäre der Bindestrich zugleich Trenner und Vorzeichen (`D-12--4`), `/` ist GSM-7-sicher und im Format sonst unbenutzt. `K`/`FK` bleiben eigenständige Kürzel und bedeuten weiterhin **immer** den Tiefstwert (PO-Entscheid 2026-08-13: ein `D13` mit tatsächlichem Tiefstwert wäre auf einem tourenentscheidungs-relevanten Kanal Falschinformation); bei „nur Tiefstwert“ bzw. „nur Höchstwert“ ändert sich nichts. `N`/`FN`/`WC` unberührt. Der Bereich fällt beim Kürzen als eine Einheit (§6). (B) **Trenner bei Buchstaben-Werten:** `WD`→`WD:`, `PT`→`PT:` — die einzigen zwei Kürzel mit buchstabenbeginnendem Wert bekommen denselben Doppelpunkt wie `TH:`/`HR:`; der Trenner gehört zum Symbol, weshalb Null- und Lückenform ihn mitziehen (`WD:-`, `WD:?`). `/api/sms-symbols` schneidet ihn wieder ab — die Editor-Badge bleibt `WD`/`PT`. Netto-Zeichenwirkung an einer echten Briefing-Zeile: −3 (A) +2 (B) = **−1**. Betrifft §2, §3.2, §3.2a, §4, §6, §9; löst AC-6/AC-7 aus `fix_1660b_sms_token_wiring.md` ab. Spec: `docs/specs/modules/feat_1824_sms_range_und_trenner.md`. |
| 2.27 | 2026-08-15 | **Temperatur-Auflösung Scheibe 1 (Issue #1728) — die Auswertungswahl steuert `K`/`D`/`FK`/`FD` nicht mehr.** Vier neue, eigenständig wählbare Katalog-Größen (`temperature_day_low`/`temperature_day_high`/`wind_chill_day_low`/`wind_chill_day_high`) übernehmen die Sichtbarkeits-Gates dieser vier Kürzel von der bisherigen Auswertungswahl (`MetricConfig.aggregations`) der Elterngrößen „Temperatur"/„Gefühlte Temperatur" — exakt nach dem Muster von `temperature_night`/`wind_chill_night` (#1484/#1660 A). `temperature`/`wind_chill` bleiben als Katalogeinträge bestehen und liefern weiterhin den Stundenwert für Stundentabelle und Telegram-Zelle; `WC` bleibt unverändert an `wind_chill` gebunden (PO E3, „WC soll bleiben" — **löst die in v2.24 angekündigte, nie umgesetzte Entfernung ab**, s. §3.6/§9-Korrekturen). Das Bereichs-Token-Verhalten aus v2.26 ist unverändert, greift jetzt aber, wenn **beide** neuen Tagesrichtungs-Größen aktiviert sind, statt bei „beide Auswertungen gewählt". Betrifft §2, den Hinweis zu `K`/`FK`/`FD`/`FN`, §3.2, §3.6, §4, §9. Reine Backend-Scheibe — der Trip-Editor zeigt bis Scheibe 2 weiterhin die (jetzt wirkungslose) alte Auswertungswahl für „Temperatur"/„Gefühlte Temperatur" an. Spec: `docs/specs/modules/feat_1728_s1_temp_aufloesung.md`. |
| 2.28 | 2026-08-16 | **`WC` entfällt ersatzlos (Fix #1887 Scheibe A).** Löst die in v2.27 (PO E3, #1728) getroffene Entscheidung „WC soll bleiben" ab — die PO-Freigabe zu #1887 legt die Regel „verschieden von `FD` ⇒ bleibt" dem Sinn nach aus: die nachgewiesene Wert-Dublette betrifft `FK`, nicht `FD`. Die sechs Trip-SMS-Mehrfach-Kürzel `K`/`D`/`N`/`FK`/`FD`/`FN` kommen jetzt aus dem neuen Register-Feld `MetricDefinition.sms_multi_symbols` statt aus einer handgetippten Nebentabelle (`SMS_MULTI_SYMBOLS_BY_METRIC` wird zur reinen Ableitung). Die zwei toten `sms_code`-Werte `TD` (`temperature_day_high`) und `TN` (`temperature_night`) sind auf `""` gesetzt — kein Leser erreichte sie je; `temperature`/`temperature_cold`/`wind_chill` behalten unverändert `D`/`N`/`TF`. Betrifft §2 (Format-Zeile, Token-Tabelle, `K D`/`FK FD`-Hinweis, Fix-#1677-Absatz), §3.6 (Token-Tabelle, Korrektur-Block), §4 (Null-Repräsentation), §5 (Beispielwerte), §6 (Truncation-Reihenfolge), §8.5 (Beispiel), §9 (Datenquellen-Mapping), §10 (Geltungsbereich). Spec: `docs/specs/modules/fix_1887_e6a_sms_kuerzel_register.md`. |
| 2.29 | 2026-08-17 | **Drei Register-Kürzel geändert (Fix #1926, PO-Konsistenzentscheid).** `K`→`L` (Tages-Tiefsttemperatur, Gehzeit) und `FK`→`FL` (gefühlte Tages-Tiefsttemperatur, Gehzeit) — reine Konsistenz-Fixes ohne Sprachbezug (ADR-0042 Klasse 1 bleibt von Sprachfragen ausgenommen). `NL`→`FZ` (Nullgradgrenze) zur Kollisionsvermeidung mit dem Schnee-/`SL`-Bereich. Alle drei neuen Werte kollisionsfrei gegen alle 32 Katalog-Einträge geprüft. Betrifft §2 (Format-Zeile, Token-Tabelle, `L D`/`FL FD`-Hinweis), §3.2 (Token-Tabelle, Gehzeit-Berechnung-Absatz), §3.2a (Invers-Min-Klasse), §4 (Null-Repräsentation), §6 (Truncation-Reihenfolge), §9 (Datenquellen-Mapping). Historische, datierte Korrektur-Absätze (§3.6, die WC/FK-Dublette vom 2026-08-11 ff.) bleiben mit dem damaligen Kürzel-Namen stehen. Spec: `docs/specs/modules/fix_1926_metrik_kuerzel_englisch.md`. |
| 2.30 | 2026-09-08 | **Neuer §5a: Ad-hoc-Verlauf in Kurzform (Issue #2207, Epic #2133 Scheibe S5).** Der Ad-hoc-Verlauf einer Einzelgröße erreichte Premium-SMS bisher wortwörtlich als derselbe ausgeschriebene Text wie E-Mail und Telegram (Wortlabel, `HH:MM`-Uhrzeiten, kein Längenbudget) — auf dem Satellitengerät teuer und teils gar nicht darstellbar. Neu für die Kanäle `premium_sms`/`sms`: Bereichsnotation `{Kürzel} {wert}@{h1}-{h2}` bzw. `{wert}@{h}` (Kürzel aus `sms_code`, ersatzweise `col_label`; `+` am Kürzel für den Folgetag wie `TH+`), `?@{h}` für einen vorliegenden Zeitpunkt ohne Wert (§4-Bedeutung „unbekannt"), `{Kürzel} no data` für eine insgesamt unbefüllte Größe. Nicht-numerische Größen tragen dabei dieselben Kürzel wie im Briefing (Windrichtung als Himmelsrichtung `W`/`NW` nach §3.2a, Gewitter als Stufenbuchstabe `-`/`L`/`M`/`H` nach §3.2/§4) — beides aus den vorhandenen Quellen des Briefing-Pfads (`degrees_to_compass()` bzw. `thunder_label_value()` + `tokens/metrics.LEVELS`), keine zweite Umrechnung. Eigene Kürzungsregel (bewusst NICHT die Token-Rangfolge aus §6, die einen anderen Nachrichtentyp betrifft): nach `fold_ascii()` gemessen, hintere **ganze** Gruppen fallen weg, Anhang `+{N}h not shown` nur bei tatsächlicher Kürzung. Genau eine Nachricht je Verlauf. **Keine** Änderung an der Token-Zeile (§2–§6) und **keine** Änderung an der E-Mail-/Telegram-Langform. Grouping-Kern mit der Langform geteilt (`_gruppiere_wechselpunkte()`, aus #2185 herausgelöst). Spec: `docs/specs/modules/feat_2207_kurzform_verlauf.md`. |
| 2.31 | 2026-09-19 | **`PR` bekommt einen zweiten, metrik-lokalen `?`-Auslöser (Fix #1794).** Bisher löste für `PR` ausschließlich das segmentweite `has_data_gap` die `?`-Form aus. Fällt `pop_pct` trotz vollständiger Fensterpunkte durchgängig `None` (WEATHER-05a/05b-Fallback für dieses Feld erschöpft), zeigte `PR` bislang fälschlich die Null-Form `PR-` statt eines Fehlend-Hinweises. Neues DTO-Feld `pop_all_missing` (`DailyForecast`, `dto.py`), berechnet in `_segments_to_normalized_forecast()` (`sms_trip.py`), in `build_token_line()` (`builder.py`) nur für `sym == "PR"` mit `has_data_gap` ODER-verknüpft. Ein echtes `pop_pct=0` bleibt unverändert `PR-`. Betrifft §4 (`?`-Form-Hinweis). Spec: `docs/specs/modules/fix_1794_arome_precip_prob_null.md`. |
| 2.32 | 2026-09-27 | **Kurzform ist englisch — Kürzel bereinigt (Issue #2417).** Eingabe-Kürzel `temperature` (Stundenverlauf) wechselt von `D` auf `T`, weil `D` in der SMS bereits der Tageshöchstwert ist (kein Formatwechsel — nur betroffen ist die per Nachricht abfragbare Bedeutung, siehe §3.4c). Amtliche Warn-Kürzel `TS`/`FO`/`RA`/`WG`/`AB` ersetzen `TH`/`FL`/`HR`/`W`/`CL` (§3.4c), Météo-France-Vigilance `VR:`/`VT:` ersetzt `HR:`/`TH:` (§3.3/§3.4). Neuer Befehl `CODES`/`KUERZEL` liefert die vollständige Kürzel-Legende auf Anfrage. Spec: `docs/specs/modules/feat_2417_kurzform_englisch.md`. |
| 2.33 | 2026-10-01 | **Register leeren (Issue #2422 S6).** (B1) `TF` ist jetzt auch im **Trip** ein Token (Eltern-Metrik `wind_chill`): `TF<Tiefstwert °C>@<Stunde>` über das Tagesfenster, `TF-` ohne Stundenwerte, `TF?` bei Datenlücke; fällt beim Kürzen als allererstes Komfort-Token (`TF`, `FN`, `FL`, `FD`); `KÜRZEL`/`CODES` im Trip-Kontext nennen `TF` wieder (löst #2454 AC-6/AC-7 ab). (B2) Roh/Einfach je Metrik wirkt jetzt in SMS, Premium-SMS und Telegram-Kurzform für Wolken (`cloud_total`/`low`/`mid`/`high`): Einfach-Stufen identisch zu den E-Mail-Bändern (Stufenwort statt Zahl); Bestandsnutzer behalten den Default. **Überholt durch v2.60 (#3816): Bewölkung in der SMS immer als Zahl.** (B3) Telegram rich nutzt seine eigene Roh/Einfach-Einstellung statt der E-Mail-Einstellung. (B5) Keine Windrichtungs-Geisterspalte in Telegram, wenn `wind_direction` mit Wind zusammengeführt ist. Spec: `docs/specs/modules/fix_2422_s6_register_leeren.md`. |
| 2.34 | 2026-10-08 | **Confidence-Symbol `C+`/`C~`/`C?` gestrichen (Issue #2233, PO-Entscheid 2026-09-08).** Das Token war seit v2.1 spezifiziert, wurde aber nie erzeugt (`"C"` fehlt in `POSITIONAL`/`PRIORITY` von `src/output/tokens/builder.py`). §2-Zeile und §3.4b entfernt; keine Codeänderung. |
| 2.35 | 2026-10-21 | Neuer §1a: Befehlseingang je Kanal (Ist-Stand) — normale SMS hat keinen Befehlseingang; Verweise auf `telegram_format.md` und `premium_sms_format.md`. Keine Formatänderung. |
| 2.36 | 2026-10-21 | Neuer §3.4f: Abweichungs-Alarm-Token trägt die Zeitspanne `HH-HH` der betroffenen Stunden (ASCII-Bindestrich, GSM-7), Stufen-Tokens unverändert (Issue #1737). |
| 2.37 | 2026-10-27 | Neuer §5b: Ortsvergleich-SMS trägt im Ortsteil den Zähler `?N` für gewählte, aber fehlende bzw. nicht darstellbare Größen (nach den Wertzellen, vor `!`); Normalfall unverändert (Issue #1405 S3, Spec `feat_1405_s3_mengenerhalt.md`). |
| 2.38 | 2026-11-06 | **Profil-Ampel als einzige Bewertung (Issue #2792 S1c-4b, ADR-0106).** Die Hervorhebung `@{h}` (Spitzenwert bei `R`/`PR`/`W`/`G`/`TH:`/`TH+:`) folgt der Ampel des Abos: erste Stunde gelb oder schlechter, beidseitig; Gewitter ab „leicht“. `sms_threshold` und `DEFAULTS` wirken nicht mehr (Werte bleiben gespeichert). Temperatur-Token `L`/`D`/`FL`/`FD` tragen `@{h}` nur ab gelb, Bereichs-Token je Hälfte einzeln (`D-2/9@14`). `HU` erwähnt ab fest 90 %; `VS` ohne Schwellen-Gate über `sms_threshold`. Betrifft §3.2, §3.2a, §4. Gilt identisch für Premium-SMS (gleicher Text) und Telegram-Kurzform. Spec: `docs/specs/modules/feat_2792_s1_profil_ampel.md` §5 (v1.5). |
| 2.39 | 2026-11-09 | Neuer §3.4i: Radar-Alarm im Ortsvergleich mit mehreren Orten nennt jeden Ort mit Ortsnummer (`1:R@14:05 3:R@14:40`), sortiert nach Beginn, Überlauf ` +k`; Ein-Ort und Trip unverändert (Issue #1767, löst #1948-S4-Entscheid 3b ab). |
| 2.40 | 2026-11-16 | **Kürzung vom Listenende (#3047 Runde 7, AC-23, PO-Entscheidung 2026-11-16).** Bei Überlänge fällt die SMS-Liste von hinten, ganze Zeilen; amtliche Bausteine (Fire, Vigilance, Warn-Block) zuletzt, `X?` nie. Löst die feste Rangfolge (`DROP_ORDER`, #1677 AC-6) ab. Gilt für Trip-SMS, Premium-SMS (gleicher Text) und Telegram-Kurzform; Alarm-SMS haben eigene Regeln (unverändert). Betrifft §1, §2, §3.4c, §3.4d, §6. |
| 2.42 | 2026-11-16 | §5b: Ortsvergleich „nie eingestellt“ folgt der Mail-Tabelle (Registerfolge statt fester Sechserliste, ohne `?N` für fehlende Werte); Warndienst-Ausfall hängt ` X?` an die Ortsvergleich-SMS (#3047 Runde 7, B-L4, B-L2). |
| 2.44 | 2026-11-17 | §2/§3.4e: Die Trip-SMS liest Auswahl, Folge und Roh/Einfach aus `resolve_channel_lists(...).sms` (Adapter `sms_rows_to_maps`) statt aus `get_metrics_for_channel("sms", ...)`; §2 heißt jetzt Standardreihenfolge, fix am Ende bleiben nur Warn-Block/`X?`/DBG. Zugestellte SMS unverändert (Golden byte-gleich). Spec: `docs/specs/modules/feat_3099_sms_resolver.md` (#3099). |
| 2.43 | 2026-11-16 | §5b/§6: Ortsvergleich-SMS kürzt zuerst die Zellen aller Orte (gleiches Budget je Ort, bis zur ersten Listenzeile), erst danach entfallen Orte als ` +k Orte`, ohne Warnung zuerst — auch ohne amtliche Warnung (#3047 Runde 7, AC-23, ADR-0095). |
| 2.45 | 2026-11-17 | §6: Premium-SMS-Trip (#3100) — `premium_sms_text` ist der SMS-Text, solange er ≤ 153 Zeichen hat, sonst derselbe Formatter mit Grenze 153 (Kürzung vom Listenende, amtliche Warnung bleibt). Keine Änderung am SMS-Format selbst. |
| 2.46 | 2026-11-17 | §5b: Kopf der Orte-SMS `Orte TT.MM.:` statt `Vergleich TT.MM.:`, bei genau einem Ort `{Ort} TT.MM.:` ohne Wiederholung des Namens; „keine Daten“ als `Orte: keine Daten` bzw. `{Ort}: keine Daten` (#3122 B5, ADR-0124 Nr. 10, Nachtrag Nr. 1). Sprachfest wie zuvor. |
| 2.47 | 2026-11-19 | **§5b neu: Orte-SMS in der Token-Zeile der Trip-SMS (Issue #3172, ADR-0125, PO-Entscheidungen 2026-11-19).** Je Ort `O{n} {Token}` aus `build_token_line` (dieselben Kürzel, Wert-Syntax und Abo-Ampel wie der Trip), kein Kopf, kein Datum, keine Ortsnamen, Orte durch ein Leerzeichen getrennt; `-` = unauffällig, `?` = kein Wert; `N`/`FN`/`TH+:` entfallen bei Orten. Grenze 160 wie die Trip-SMS, Premium-SMS über 153 Zeichen neu gekürzt. Die Zellform (`W 13 km/h`), die Zähler `?N`/`+N`, der Kopf `Orte TT.MM.:` und „keine Daten“ sind abgelöst. §6: alle gezeigten Orte tragen gleich viele Listenzeilen, erst dann ` +k Orte`. Gilt für SMS, Premium-SMS und Telegram-Kurzstil der Orte. Spec: `docs/specs/modules/feat_3172_orte_sms_token_zeile.md`. |
| 2.48 | 2026-11-19 | **Trip-SMS ohne Doppelpunkt nach dem Präfix (Issue #3174, PO-Auswahl „Beide ohne“ 2026-11-19, ADR-0125 Nr. 2).** Kopf `{Name}` statt `{Name}:` — `E3 N12 D17 …`, `GR221 km0-11 …`, `Ballone …`; ohne Token steht nur das Präfix. Ein Zeichen mehr Platz für Werte (§6 misst denselben Text). Kürzel-Doppelpunkte (`TH:`, `WD:`, `PT:`, `VR:`/`VT:` …) bleiben. Gilt für SMS, Premium-SMS und Telegram-Kurzstil des Trips; damit schreiben Trip und Orte (`O1 …`, v2.47) wieder eine Form. Betrifft §2, §3.1, §5, §5b, §6, §7, §8. Spec: `docs/specs/modules/feat_3174_trip_sms_ohne_doppelpunkt.md`. |
| 2.49 | 2026-11-20 | **§5a: Premium-SMS-Grenze 153 statt 160 (Issue #3133).** Die Kürzung des Ad-hoc-Verlaufs liest die Grenze kanalabhängig aus `CHANNEL_LIMITS` (`premium_sms` 153, `sms` unverändert 160). Premium-Befehlsantworten sind je genau eine Nachricht ≤ 153 (HILFE/KUERZEL seitenweise, Rest mit `~` gekürzt), s. `premium_sms_format.md` §4. Spec: `docs/specs/modules/fix_3133_premium_antwort_laenge.md`. |
| 2.50 | 2026-11-28 | **Vorbelegung der Alarm-Schwelle je Kanal (Issue #2801, [ADR-0131](../adr/0131-alarm-schwelle-vorbelegung-je-kanal.md)).** Ohne gesetzten Wert gilt für die SMS die Schwelle „mittel“ (`MODERATE`), für die Premium-SMS „hoch“ (`HIGH`), für E-Mail und Telegram weiter „gering“. Folge für das Trip-Briefing: die niedrigste amtliche Warnstufe im SMS-Text folgt der SMS-Schwelle (ADR-0046), ohne gesetzten Wert fehlen Warnungen der Stufe gering in SMS und Premium-SMS. Ein gesetzter Wert (auch „gering“) gilt unverändert. Die Premium-SMS bekommt endgültig den SMS-Inhalt (153 Zeichen). |
| 2.51 | 2026-11-28 | **§3.2/§3.2a: `CT`, `CL`, `DP`, `SU` folgen der Profil-Ampel (Issue #2799 S7a2).** Wert erst ab Gelb, sonst Null-Form (`DP-`, `SU-`, `CT-`, `CL-`); `CT`/`CL` damals in Einfach-Form mit der ersten gelben Stunde (seit v2.60 als Zahl, `CT70@10(95@14)`), `DP` mit Spitze (`DP17@4(19@10)`), `SU` als Tageswert ohne Stunde (`SU0`). Bewusste Änderung gegenüber `SU8`/`DP19@14` (Kanal-Parität, ADR-0095). Gilt für SMS, Premium-SMS und Orte-SMS. Spec: `docs/specs/modules/feat_2799_s7a2_ampel_aktivierung.md`. |
| 2.52 | 2026-11-28 | **§3.6: `SD` folgt der Profil-Ampel, Regel C (Issue #2799 S7a3a).** Wert, wenn die Vorlage für die Schneehöhe keine Grenze hat oder die Stufe gelb oder schlechter ist, sonst Null-Form `SD-`; kein `@h`. Beispiele `SD25` (Skitouren 25 cm), `SD-` (Skitouren 60 cm), `SD80` (Allgemein 80 cm). Bewusste Änderung unter Skitouren/Wintersport (vorher immer der Wert, Kanal-Parität ADR-0095); übrige Vorlagen unverändert. Gilt für SMS, Premium-SMS und Orte-SMS. Spec: `docs/specs/modules/feat_2799_s7a3a_schneehoehe.md`. |
| 2.54 | 2026-11-29 | **`N` bleibt immer mit Zahl (Issue #2799 S7a3b).** Die Nacht-Tiefsttemperatur ist jetzt Ampel-Metrik (Pille „Nacht“ in der Abendmail); in SMS und Premium-SMS steht `N` weiter bei jeder Stufe mit Zahl (`N5`, `N-1`, `N-4`, `N-20`), ohne Null-Form `N-` bei Grün und ohne `@h`. Datenlücke unverändert. Text der SMS unverändert. Spec: `docs/specs/modules/feat_2799_s7a3b_nacht.md`. |
| 2.41 | 2026-11-16 | §6: Orts-Überlauf im Ortsvergleich — ein Ort mit amtlicher Warnung fällt nie in ` +k Orte`, er bleibt mit Marker sichtbar; zuerst werden die Zellen aller gezeigten Orte vom Listenende gekürzt (gleiches Budget je Ort), dann entfallen Orte ohne Warnung (#3047 Runde 7, AC-23). |
| 2.53 | 2026-11-29 | **§3.4h: Anzeige-Rundung im Alarm-Token und Puffer an der Schwelle (Issue #3556, ADR-0106 Nachtrag D5).** Die Zahl im Farbpaar-Token folgt der Anzeige-Rundung der Metrik (`get_decimals`): Niederschlag `R4.6->5.4:Y>O` statt `R5->5`, Punkt-Dezimal auch in DE. Verschärfung und Entwarnung entstehen erst jenseits Schwelle ± Puffer; gleich gerundete Von-/Bis-Werte erzeugen keinen Alarm mehr. Die Stundenzeilen-Überschrift und das DE-Komma gelten nur im Alarm-Pfad (E-Mail, Telegram), nicht im SMS-Token. Keine Änderung am Zeichenbudget (Alarm 140, Premium-SMS 153). Spec: `docs/specs/modules/fix_3556_alarm_schwellen_puffer.md`. |
| 2.54 | 2026-11-30 | **Tagesfenster gilt für alles (Issue #3091, PO-Entscheidung 2026-11-30, ADR-0035-Nachtrag).** `L`/`D`/`FL`/`FD` lesen das Tagesfenster (`build_day_window_points`; Standard 04–19, Konfiguration `day_window_*`) statt der Gehzeit; dieselbe Punktmenge speist Mail-Pillen (auch Temperatur, Wolken, Feuchte), Kurzzusammenfassung, Telegram-Kurzübersicht, Ausblick und die Stundentabellen (Mail-Etappentabelle, Telegram-Segment-Bubbles: erste Zeile = Fensterstart, letzte = Ankunft bzw. Fensterende). Premium-SMS trägt denselben Text. `N`/`FN` bleiben Nachtfenster. Die Aufteilung aus #1317/#1417 ist abgelöst. |
| 2.55 | 2026-12-03 | **§3.1: km-Bereich im Etappennamen bleibt in der Trip-SMS erhalten (Issue #3184).** `_sms_stage_prefix` kürzte vor `_sanitize_stage_name` auf 10 Zeichen und verlor `km0-11`; jetzt `GR221 Mallorca km0-11` → `GR221 Mall km0-11`. Spec: `docs/specs/modules/feat_3184_sms_km_bereich.md`. |
| 2.56 | 2026-12-03 | **§3.4e: Hinweis Telegram-Kurzform mehrzeilig (Issue #3706).** Die Trip-Kurzform zeigt ein Token je Zeile; normalisiert gleich dem SMS-Text. SMS-Text unverändert. Spec: `docs/specs/modules/feat_3706_telegram_kurzform_zeilen.md`. |
| 2.57 | 2026-12-04 | **§5b: Hinweis Orte-Telegram-Kurzform mehrzeilig (Issue #3758).** Je Ort ein Block, ein Token je Zeile; normalisiert gleich der Orte-SMS. Orte-SMS und Premium-SMS unverändert. Spec: `docs/specs/modules/feat_3758_orte_kurzform_zeilen.md`. |
| 2.58 | 2026-12-05 | **Neuer §3.4k: Telegram-Kurzform der Änderungs- und Radar-Alarme mehrzeilig (Issue #3759, Scheibe B aus #3706).** Kopf, Token und Hinweise je eigene Zeile, Orte je Block; normalisiert gleich der Alarm-SMS. SMS, Premium-SMS, E-Mail und Telegram-Langform unverändert. Spec: `docs/specs/modules/feat_3759_alarm_kurzform_zeilen.md`. Header-Version (stand auf 2.55, obwohl Changelog bis 2.57 reichte) ebenfalls auf 2.58 gezogen. |
| 2.59 | 2026-12-05 | **§3.4k: Hinweis Telegram-Kurzform der amtlichen Warnung und Entwarnung mehrzeilig (Issue #3760, Scheibe C aus #3706).** Kopf, je Warnung und je Entwarnung eine Zeile, `+k` eigene Zeile; normalisiert gleich der amtlichen SMS. Amtliche SMS und Premium-SMS byte-gleich. Spec: `docs/specs/modules/feat_3760_amtlich_kurzform_zeilen.md`. |
| 2.60 | 2026-12-05 | **§3.2a/§5b: Bewölkung in jeder SMS immer als Zahl (Issue #3816, Epic #3260 Schritt 5, PO-Entscheidung E2).** `CT`/`CL`/`CM`/`CH` stehen in Trip-SMS, Orte-SMS, Premium-SMS und Telegram-Kurzform immer als Zahl in Prozent (`CT70@13`, `CT70@13(95@16)`); die Stufenform und die Wahl Roh/Einfach für Wolken in der SMS entfallen. Ein gespeichertes Format bleibt als Datum stehen, wirkt aber nicht. Ampel-Logik unverändert (Wert erst ab Gelb, schlimmster Wert in Klammern). Spec: `docs/specs/modules/feat_3260_s5_wolken_als_zahl.md`. |
| 2.61 | 2026-12-17 | **§3.2/§4/§5/§5b: Ausgefallene Gewitterdaten stehen am Gewitterwert (Issue #3888, PO-Entscheidung 2026-12-17).** `TH:?` statt `TH:-`, ein gefundener Wert behält sich und bekommt `?` ans Ende (`TH:M@14(H@16)?`, `TH:H@14+HL?`); ebenso `TH+:` der Folge-Etappe und je Ort in der Orte-SMS. Gilt für SMS, Premium-SMS und Telegram-Kurzform; ohne Ausfall byte-gleich. Spec: `docs/specs/modules/feat_3888_gewitter_kurzform.md`. |
| 2.62 | 2026-12-18 | **§3.2/§4/§5b: Teilausfall einzelner Stunden bei Gewitter (Issue #3909).** Das `?` am Gewitterwert steht auch dann, wenn nur einzelne Stunden der Etappe, Folge-Etappe bzw. des Orts ohne Wert sind (`thunder_gap`). Kein Satz in SMS, Premium-SMS und Kurzform; ohne Lücke byte-gleich. Spec: `docs/specs/modules/feat_3909_gewitter_teilausfall_kennzeichnen.md`. |
| 2.63 | 2026-12-25 | **§2/§3.4e: Herkunft der SMS-Auswahl nachgezogen (Issue #3977, nur Doku).** Gültige Quelle von Auswahl und Reihenfolge ist die Tabelle „Was steht wo“ (`display_config.placements`, ADR-0124), ohne Tabelle die Grundauswahl; die entfernten Kanal-Layout-Felder sind als historisch gekennzeichnet. |

**Quellen für v2.0:**
- Vorgänger-Repo `henemm/weather_email_autobot`:
  - `requests/morning-evening-refactor.md` (HR + Vigilance-TH)
  - `src/utils/risk_block_formatter.py` (Z + M)
  - `src/fire/risk_block_formatter.py` (HIGH/MAX-Logik)
- Bestehende gregor-Specs:
  - `docs/specs/wintersport_extension.md` §5 (Wintersport-Tokens)
  - `docs/reference/renderer_email_spec.md` §2 (Token line is single source of truth)

## Sprache

Die Kurzform (Token-Zeile) ist in **jeder** Konto-Sprache identisch (ADR-0104, Präzisierung 2026-10-31).
Eine SMS hat keine sprachabhängigen Anteile.

**Was bleibt:** die Token-Zeile mit allen Kürzeln, `sms_code`, `compact_label`, `col_label`, die
Stufen- und Warnbuchstaben, die Platzgrenze von 160 Zeichen in GSM-7 (ADR-0042). Die Kürzel werden nie
übersetzt.

**Was sich ändert:** nur die Eingabe wird um die englischen Befehlswörter erweitert. Jedes Befehlswort
ist in `src/services/trip_command_processor.py` (`_COMMAND_SPECS`) als `wort` (deutsch) und `wort_en`
(englisch) hinterlegt; beide werden erkannt. Die Antworten auf SMS-Befehle sind Kurzform und stehen wie
bisher in Englisch (`_KURZFORM_KANAELE = ("premium_sms", "sms")`), unabhängig vom Konto.

**Woher:** die Bedeutungen der Kürzel stehen im Katalog `sms.baustein.*`, `sms.format.*`,
`sms.warnart.*`, `sms.stufe.*` (`src/i18n/messages/{de,en}/sms.json`), die Token selbst in
`src/output/tokens/`.

**Prüfung:** Golden-Tests `tests/golden/sms/` und `tests/test_sms_golden.py` vergleichen die Kurzform
byte-genau; `tests/test_metric_tokens_eingefroren.py` friert die Token-Werte der Metriken ein.

- 2026-11-30 (#3342): Orte-SMS und Premium-SMS tragen keine Vortag-Aussage (wie Trip; PO-Entscheidung, ADR-0095 gewahrt über E-Mail und Telegram).
