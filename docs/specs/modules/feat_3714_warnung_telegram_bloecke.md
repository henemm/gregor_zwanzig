---
entity_id: feat_3714_warnung_telegram_bloecke
type: feature
created: 2026-12-04
updated: 2026-12-04
status: draft
version: "1.0"
workflow: feat-3714-warnung-telegram-bloecke
tags: [telegram, amtliche-warnung, renderer, scheibe-e, adr-0095, adr-0104]
---

# Amtliche Warnung im Telegram: eine Warnung je Block (Scheibe E von #3710)

## Approval

- [ ] Approved

## Purpose

Die amtliche Warnung kommt im Telegram heute als eine lange Zeile je Warnung an (Ampelpunkt, Gefahrname, Zeitraum und Orte durch „ · “ aneinandergehängt), darunter nackte Links; wer unterwegs liest, muss Name, Zeit und Ort selbst auseinandersortieren. Neu steht je Warnung ein Block: Zeile 1 mit Ampelpunkt und fettem Gefahrnamen, eingerückt darunter Zusatz und Zeitraum, dann der Umfang mit 📍. Links und Hinweise zur Maßgeblichkeit stehen in einem aufklappbaren Block „Quellen“, die Quellenzeile bleibt sichtbar (PO-Entscheidung 4 vom 02.12.2026 aus Issue #3710, Konzept „eine Warnung je Block“ PO-bestätigt, umgesetzt in Issue #3714). Der Inhalt bleibt gleich (ADR-0095): nichts fällt weg, nur die Form ändert sich. Nebenbei wird im Änderungs-Alarm der eingebettete amtliche Text maskiert, damit `&` oder `<` in Regionsnamen den Versand nicht mehr scheitern lassen.

## Source

- **File:** `src/output/renderers/alert/official_alerts.py`
- **Identifier:** `render_official_alert_telegram` (Umbau); neu: kleine Hilfsfunktion zur Label-Teilung am ersten „ · “; `src/services/notification_service.py::_embed_official_notices` (nur Telegram-Teil maskieren). Bausteine aus `src/output/renderers/telegram_blocks.py` (`esc`, `warn_zeile`, `aufklappbar`, `EINZUG`) werden nur verwendet, nicht geändert.

> **Schicht-Hinweis:** Python-Core (`src/output/`, `src/services/`, `src/i18n/`). Keine Go-, keine Frontend-Änderung. Kein Eingriff in `.claude/hooks` oder Gate-Konfiguration: der Hook-Parser `.claude/hooks/_kanal_parser.py` liest den eigenständigen Warn-Telegram nicht (geprüft am 04.12.2026), es ist kein `override` nötig.

> **Querschnitts-Prüfpunkte:**
> - **Trip/Ortsvergleich-Teilung (#1170):** Es gibt EINEN Renderer für Trip und Ortsvergleich (DTO `OfficialAlertNotice`, Schalter `show_scope`). Kein Pendant, kein zweiter Zeilenbau. Der Ortsvergleich meldet je Ort (`show_scope=False`) ohne 📍-Zeile.
> - **Mandantentrennung:** Es werden keine Nutzerdaten bewegt, die Empfänger-Auflösung bleibt unverändert (`user_id` aus dem Aufrufkontext, nie `"default"`). Zwei-Nutzer-Test in AC-11 gegen lokalen Fake-Telegram-Server.
> - **Kanal-Parität (ADR-0095):** E-Mail, SMS, Premium-SMS und Telegram-Kurzform bleiben byte-gleich (AC-8). Nur die Telegram-Langform (`rich`) ändert sich.
> - **i18n (ADR-0104):** neuer Nutzertext (Titel „Quellen“/„Sources“) nur über den Katalog; Protokoll-Token und Kürzel werden nie übersetzt.

## Estimated Scope

- **LoC:** Produkt ca. 70 netto; dazu Testnachzug (ca. 6–10 Bestandstestdateien) und Golden-Neufreigabe
- **Files:** 4 Produktdateien (`official_alerts.py`, `notification_service.py`, 2 Katalogdateien) plus Doku; Rest sind Test- und Golden-Dateien
- **Effort:** medium

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `src/output/renderers/alert/official_alerts.py` | module | Renderer, wird umgebaut (nur `render_official_alert_telegram`); `_level_emoji`, `_format_validity`, `_display_label`, `_sort_notices`, `_uniform_scope`, `official_alert_authority_notes`, `_is_eaws` werden lesend genutzt |
| `src/output/renderers/telegram_blocks.py` | module | `esc`, `warn_zeile`, `aufklappbar`, `EINZUG`; unverändert |
| `src/services/notification_service.py` | module | `_embed_official_notices` (Maskierung des Telegram-Teils); `_official_telegram_rich` kombiniert Warnung und Entwarnung, unverändert |
| `src/services/alert_channel_texts.py` | module | `official_telegram_text` (Kurzform = SMS-Text, #3706/#3760), unverändert |
| `src/services/validator_render_service.py`, `src/services/compare_alert_preview_service.py` | module | rufen den Renderer nur auf, keine Änderung |
| `src/i18n/messages/{de,en}/warnung.json` | katalog | ein neuer Schlüssel für den Titel des aufklappbaren Blocks (siehe Implementation Details) |
| `tests/helpers/amtliche_warnungen_fixture.py`, `tests/golden/amtliche_warnungen/*.txt`, `tests/golden/freigabe.py`, `tests/golden/FREIGABE.json` | test | Fixtures, Goldens und Freigabeweg |
| `tests/unit/test_official_alert_output_unchanged.py` | test | Byte-Gleichheit der anderen Kanäle |
| `docs/adr/0012`, `0095`, `0104` | doku | Telegram-HTML, Kanal-Parität, Zweisprachigkeit |
| `docs/specs/modules/telegram_orte_steckbrief.md`, `feat_3712_trip_telegram_achtung.md`, `feat_3713_alarm_telegram_zeilen.md` | spec | Scheiben A, C, D derselben Reihe (Vorbild) |

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/output/renderers/alert/official_alerts.py` | MODIFY | `render_official_alert_telegram`: Block je Warnung, Label-Teilung, ein aufklappbarer Block „Quellen“, Escaping über `telegram_blocks.esc` |
| `src/services/notification_service.py` | MODIFY | `_embed_official_notices`: Telegram-Teil des amtlichen Texts maskieren; Mail-Klartext byte-gleich |
| `src/i18n/messages/de/warnung.json`, `src/i18n/messages/en/warnung.json` | MODIFY | 1 neuer Schlüssel `warnung.telegram.quellen` („Quellen“ / „Sources“), DE und EN gleichzeitig |
| `docs/reference/telegram_format.md` | MODIFY | Abschnitt amtliche Warnung auf das Blocklayout, Entwarnung als unverändert vermerkt, Changelog |
| `tests/tdd/test_3714_warnung_telegram_bloecke.py` | CREATE | RED-Tests (Kern-Schicht, ohne Netz, ohne Mocks) |
| `tests/e2e/test_3714_warnung_telegram_staging.py` | CREATE | Live-Schicht (nur in `/e2e-verify`): echter Warn-Versand an das Staging-Prüfkonto |
| `tests/golden/amtliche_warnungen/{einzelne_warnung,gemischte_stufen,lawinen_lagebericht,quelltext_franzoesisch,ortsvergleich_nur,vergleich_mit_warnungen}.{de,en}.txt` (nur der Telegram-Abschnitt) | MODIFY | nur über `tests/golden/freigabe.py`, Art „fachlich“, mit der Vorher/Nachher-Vorschau unten |
| `tests/golden/FREIGABE.json` | MODIFY | Vermerke der geänderten Goldens (nur durch `freigabe.py`, nie von Hand) |
| ca. 6–10 Bestandstestdateien mit direktem Aufruf der Telegram-Renderer (genaue Liste im RED-Lauf) | MODIFY | Erwartung der alten Einzeilen-Form auf das Blocklayout; Inhalts- und Paritätsaussagen bleiben in voller Stärke |

**Unangetastet:** `render_official_allclear_telegram` und `official_allclear_lines` (geteilt mit der Mail), `_official_telegram_rich`, `official_telegram_text` (Kurzform), alle Mail-, SMS- und Premium-SMS-Wege.

## Implementation Details

**Entscheidungen (Tech Lead, aus der Analyse vom 04.12.2026):**

1. **Variante A:** Block je Warnung, Entwarnung unverändert, eingebetteter Block im Änderungs-Alarm nur maskiert. Verworfen: B (Entwarnung ebenfalls als Block: weicht vom PO-bestätigten Konzept ab, Mail-Gefahr durch geteiltes `official_allclear_lines`) und C (eingebetteten Block auf die Block-Form umstellen: ändert Inhalt und das 200-Zeichen-Budget in `render.py`, hoher Aufwand; als Folge-Issue #3797 festgehalten).
2. **EIN Renderer** für Trip und Ortsvergleich, DE und EN.
3. **Kopfzeile unverändert** (Präfix · ggf. einheitlicher Umfang · Stufe, EAWS-Kopf), nur über `esc` maskiert.
4. **Ampelpunkt über `_level_emoji(level)`, nicht `AMPEL_PUNKT`:** Stufe 1 trägt laut Konzept 🟢 (der gemeinsame Ampelpunkt kennt es nicht).
5. **Label-Teilung am ERSTEN „ · “** (`str.partition`): Der Teil davor ist der fette Kopf in Zeile 1, der Rest wandert in Zeile 2. Das trifft die Lawinenlagebericht-Labels (EAWS). Labels mit „—“ (z. B. „Zugang gesperrt — Monts Toulonnais“) enthalten kein „ · “ und bleiben ungeteilt in Zeile 1.
6. **Entwarnung bleibt unverändert** (Revision der Lesart „Entwarnung analog“ aus dem Issue-Text): Das PO-bestätigte Konzept zeigt die Entwarnung unverändert; sie ist bereits ein Ereignis je Zeile (PO-Entscheidung 4); sie hat weder Zeitraum noch Quelle, ein Block brächte keinen Gewinn; der Zeilenbau ist mit der Mail geteilt. „Entwarnung analog“ im Issue war eine Zusammenfassung, maßgeblich ist das bestätigte Konzept.
7. **Eingebetteter amtlicher Text im Änderungs-Alarm:** `_embed_official_notices` hängt heute unmaskierten Klartext an die HTML-Nachricht; ein `&` oder `<` in einem Regionsnamen führt zu HTTP 400 und zum Notweg „Versand ohne Formatierung“. Der Telegram-Teil wird nur mit `esc` maskiert; der Mail-Klartext bleibt Zeichen für Zeichen gleich.

**Zeilenform je Warnung (HTML, `parse_mode="HTML"`):**

- Zeile 1: `{_level_emoji} <b>{Label-Kopf}</b>` (über `warn_zeile`).
- Zeile 2: `EINZUG` + `Label-Rest · Zeitraum` (Zeitraum aus `_format_validity`); leere Teile entfallen, ist beides leer, entfällt die ganze Zeile (kein Platzhalter, #1249 F001).
- Zeile 3: `EINZUG` + `📍 {scope_label}`, nur wenn `show_scope` gesetzt ist und der Umfang nicht einheitlich ist (`_uniform_scope`, dann steht er schon in der Kopfzeile).
- Reihenfolge der Warnungen unverändert (`_sort_notices`).
- Quellenzeile (`source_label`) bleibt sichtbar unter den Blöcken.
- Aufklappbarer Block (EIN `aufklappbar(...)` je Nachricht, Titelzeile aus `warnung.telegram.quellen`): EAWS-/Bulletin-URLs, Maßgeblichkeits-Hinweise (`official_alert_authority_notes`) und Quellsprach-Hinweis, jeweils vollständig. Gibt es nichts Aufklappbares, entfällt der Block.
- `EINZUG` ist die vorhandene Konstante aus geschützten Leerzeichen (U+00A0); die Beispiele unten zeigen sie als normale Leerzeichen.
- Alle Nutzertexte (Label, Region, Zeitraum, Quelle, Umfang, Orts- und Regionsnamen) laufen durch `telegram_blocks.esc`.

**Neuer Katalogschlüssel (DE und EN gleichzeitig, Paritätstest):** `warnung.telegram.quellen` („Quellen“ / „Sources“). Ein bestehender Schlüssel dafür existiert nicht (geprüft in `src/i18n/messages/{de,en}`). Regeln: `docs/reference/i18n_konventionen.md`.

**Länge (4096):** Die Mehrlänge je Warnung beträgt ein bis zwei Zeilen plus Einzug, weit unter der Grenze; `_truncate_html` in `telegram.py` kappt tag-sicher und bleibt unverändert. Ein Maximalfall-Test (viele Warnungen, viele Orte) belegt, dass die Nachricht unter 4096 Zeichen bleibt.

**Zielbild: Vorher/Nachher (fachliche Vorschau für die Golden-Neufreigabe)**

> **Kennzeichnung:** Dieser Abschnitt ist zugleich die Vorher/Nachher-Vorschau der Golden-Neufreigabe (Freigabeart „fachlich“, `tests/golden/freigabe.py`, Regel `docs/reference/gates_und_ratschen.md` §Golden-Freigabe). „Vorher“ stammt wörtlich aus den Goldens `tests/golden/amtliche_warnungen/*.de.txt` bzw. dem PO-bestätigten Konzept. „Nachher“ ist die Soll-Ausgabe (echtes Telegram-HTML, DE).

*1. Konzept Orte Alpen, eigene Nachricht (PO-bestätigt 02.12.2026, im Staging-Test-Chat von Telegram angenommen)*

Vorher:
```
<b>Tirol & Werdenfels · Lawinenstufe 3</b>
🟠 Lawinenstufe 3 (erheblich) oberhalb 2600 m · Altschnee · Di 01.12. · 17:00 – Mi 02.12. 17:00 · Sölden, Obergurgl
🟡 Kälte · Di 01.12. · 17:00 – Mi 02.12. 10:00 · Zugspitze, Garmisch
🟡 Lawinenstufe 2 (mäßig) oberhalb 2400 m · Altschnee · Di 01.12. · 17:00 – Mi 02.12. 17:00 · Innsbruck, Hintertux, Mayrhofen
🟡 Schneefall · Mi 02.12. · 07:21–10:00 · Zugspitze, Garmisch
🟢 Lawinenstufe 1 (gering) · Di 01.12. · 17:00 – Mi 02.12. 17:00 · nur Kitzbühel
MeteoAlarm · Lawinenwarndienst Tirol, avalanche.report
https://avalanche.report/bulletin/2026-12-02?region=AT-07-20
https://avalanche.report/bulletin/2026-12-02?region=AT-07-14-04
https://avalanche.report/bulletin/2026-12-02?region=AT-07-17-02
```

Nachher:
```
<b>Tirol & Werdenfels · Lawinenstufe 3</b>
🟠 <b>Lawinenstufe 3 (erheblich) oberhalb 2600 m</b>
    Altschnee · Di 01.12. · 17:00 – Mi 02.12. 17:00
    📍 Sölden, Obergurgl
🟡 <b>Kälte</b>
    Di 01.12. · 17:00 – Mi 02.12. 10:00
    📍 Zugspitze, Garmisch
🟡 <b>Lawinenstufe 2 (mäßig) oberhalb 2400 m</b>
    Altschnee · Di 01.12. · 17:00 – Mi 02.12. 17:00
    📍 Innsbruck, Hintertux, Mayrhofen
🟡 <b>Schneefall</b>
    Mi 02.12. · 07:21–10:00
    📍 Zugspitze, Garmisch
🟢 <b>Lawinenstufe 1 (gering)</b>
    Di 01.12. · 17:00 – Mi 02.12. 17:00
    📍 nur Kitzbühel
MeteoAlarm · Lawinenwarndienst Tirol, avalanche.report
<blockquote expandable>Quellen
https://avalanche.report/bulletin/2026-12-02?region=AT-07-20
https://avalanche.report/bulletin/2026-12-02?region=AT-07-14-04
https://avalanche.report/bulletin/2026-12-02?region=AT-07-17-02</blockquote>
```
(In der Kopfzeile steht `&` im echten Text als `&amp;`; das Beispiel zeigt es lesbar. Ein vorhandener Maßgeblichkeits- oder Quellsprach-Hinweis steht zusätzlich im aufklappbaren Block, im Konzept-Beispiel gibt es keinen.)

*2. Lawinen-Lagebericht (EAWS, Golden `lawinen_lagebericht.de.txt`)*

Vorher:
```
<b>GR20 Golden · Segment 2 · Lawinenstufe 3+</b>
🟠 Lawinenstufe 3+ (erheblich) oberhalb Waldgrenze (vormittags) · Triebschnee, Altschnee · Do 29.10. · 16:00 – Fr 30.10. 16:00
WSL-Institut für Schnee- und Lawinenforschung SLF
https://www.slf.ch/de/lawinenbulletin
Maßgeblich ist der Originalbericht des SLF.
```

Nachher:
```
<b>GR20 Golden · Segment 2 · Lawinenstufe 3+</b>
🟠 <b>Lawinenstufe 3+ (erheblich) oberhalb Waldgrenze (vormittags)</b>
    Triebschnee, Altschnee · Do 29.10. · 16:00 – Fr 30.10. 16:00
WSL-Institut für Schnee- und Lawinenforschung SLF
<blockquote expandable>Quellen
https://www.slf.ch/de/lawinenbulletin
Maßgeblich ist der Originalbericht des SLF.</blockquote>
```
(Der Umfang „Segment 2“ ist einheitlich und steht bereits in der Kopfzeile, deshalb keine 📍-Zeile.)

*3. Gemischte Stufen (Golden `gemischte_stufen.de.txt`, Labels mit „—“, fehlender Zeitraum, nicht einheitlicher Umfang)*

Vorher:
```
<b>GR20 Golden · höchste Stufe ROT (3/3)</b>
🔴 Zugang gesperrt — Monts Toulonnais · nur Toulon
🟠 Waldbrand-Gefahr · nur Bastia
🟡 Extreme Hitze · Do 29.10. · 01:00–23:59 · alle Orte
Météo-France (Waldbrand) · Präfektur (Zugangssperre) · Météo-France
```

Nachher:
```
<b>GR20 Golden · höchste Stufe ROT (3/3)</b>
🔴 <b>Zugang gesperrt — Monts Toulonnais</b>
    📍 nur Toulon
🟠 <b>Waldbrand-Gefahr</b>
    📍 nur Bastia
🟡 <b>Extreme Hitze</b>
    Do 29.10. · 01:00–23:59
    📍 alle Orte
Météo-France (Waldbrand) · Präfektur (Zugangssperre) · Météo-France
```
(Das Label mit „—“ bleibt ungeteilt; ohne Zeitraum und ohne Label-Rest entfällt Zeile 2 ganz. Falls das Golden für diese Szenarien Hinweis-Zeilen enthält, stehen sie im aufklappbaren Block „Quellen“; die genaue Ausgabe ersetzt dieses Beispiel bei der Neufreigabe.)

*4. Entwarnung (unverändert, Nicht-Ziel)*

Vorher und Nachher identisch:
```
<b>GR20 Golden · Entwarnung</b>
Gewitter · Innsbruck-Land · Segment 1: Stufe 3 → 1
```

**Englisch:** Dieselbe Form mit Katalogtexten in EN (Titel „Sources“, englische Labels, Zeitraum und Hinweise wie bisher); Protokoll-Token und Kürzel bleiben unübersetzt.

**Abgrenzung (nicht Teil dieser Scheibe):** Entwarnung (siehe Entscheidung 6); Block-Form des eingebetteten amtlichen Texts im Änderungs-Alarm (#3797); Telegram-Kurzform der Warnung (#3706/#3760); Trip-Achtung-Block (#3712) und Orte-Steckbrief (#3710), die Warnungen bereits einzeilig zeigen; E-Mail, SMS, Premium-SMS.

## Expected Behavior

- **Input:** Amtliche Warnung (eine oder mehrere, Trip oder Ortsvergleich), Telegram im Stil `rich`, Sprache DE oder EN, Empfänger des Nutzers.
- **Output:** Eine Nachricht: Kopfzeile unverändert, je Warnung ein Block mit zwei bis drei Zeilen, sichtbare Quellenzeile, ein aufklappbarer Block „Quellen“ mit Links und Hinweisen.
- **Side effects:** keine zusätzlichen Sendungen. Im Änderungs-Alarm trägt der angehängte amtliche Text im Telegram maskierte Sonderzeichen; im Mail-Text ändert sich nichts.

## Acceptance Criteria

- **AC-1:** Given eine amtliche Warnung für einen Trip (Lawinenstufe 3+, Label mit Zusatz „· Triebschnee, Altschnee“, Zeitraum Do 29.10. 16:00 – Fr 30.10. 16:00, einheitlicher Umfang „Segment 2“) / When die Warnung als Telegram im Stil rich erzeugt wird / Then folgt auf die unveränderte Kopfzeile eine Zeile mit 🟠 und fettem Namen „Lawinenstufe 3+ (erheblich) oberhalb Waldgrenze (vormittags)“, darunter eine eingerückte Zeile „Triebschnee, Altschnee · Do 29.10. · 16:00 – Fr 30.10. 16:00“, und es gibt keine 📍-Zeile, weil der Umfang schon in der Kopfzeile steht.
  - Test: Echter Renderer-Aufruf mit Fixture `lawinen_lagebericht` (DE); Zeilenstruktur, Fettdruck, Einzug, Label-Teilung am ersten „ · “, kein 📍.
- **AC-2:** Given mehrere Warnungen mit gemischten Stufen, darunter ein Label mit „—“ („Zugang gesperrt — Monts Toulonnais“), eine Warnung ohne Zeitraum und eine mit Zeitraum / When das Telegram erzeugt wird / Then steht das „—“-Label ungeteilt und fett in Zeile 1, bei fehlendem Zeitraum und fehlendem Label-Rest entfällt die zweite Zeile ganz (kein Platzhalter), jede Warnung mit nicht einheitlichem Umfang trägt eine eingerückte Zeile „📍 …“, und die Reihenfolge der Warnungen ist wie bisher.
  - Test: Renderer-Aufruf mit Fixture `gemischte_stufen`; je Warnung Zeilenzahl und Inhalt, Reihenfolge, keine leere Zeile, kein „None“.
- **AC-3:** Given Warnungen mit Stufe 1 (gering) und höheren Stufen / When das Telegram erzeugt wird / Then trägt die Stufe-1-Warnung weiterhin den grünen Punkt 🟢 und jede andere Warnung den Punkt ihrer Stufe, jeweils vor dem fetten Namen.
  - Test: Renderer-Aufruf mit Stufen 1 bis 4; Punkt je Zeile 1.
- **AC-4:** Given eine Warnung mit EAWS-Links, Maßgeblichkeits-Hinweis („Maßgeblich ist der Originalbericht des SLF.“) und Quellsprach-Hinweis (Fixture `quelltext_franzoesisch`) / When das Telegram erzeugt wird / Then steht die Quellenzeile sichtbar unter den Blöcken, und alle Links sowie beide Hinweise stehen vollständig in genau einem aufklappbaren Block mit der Titelzeile „Quellen“ (EN: „Sources“); es steht keiner dieser Texte außerhalb des Blocks, und ohne solche Angaben gibt es keinen Block.
  - Test: Renderer-Aufruf in DE und EN mit Fixtures `lawinen_lagebericht`, `quelltext_franzoesisch` und `einzelne_warnung`; Block-Inhalt gegen die Links und Hinweise der bisherigen Nachricht (Inhaltsgleichheit, nicht Formgleichheit); Katalog-Paritätstest für `warnung.telegram.quellen`.
- **AC-5:** Given ein Ortsvergleich, der je Ort eine Warnung meldet (`show_scope=False`, Fixtures `ortsvergleich_nur`, `vergleich_mit_warnungen`) / When das Telegram erzeugt wird / Then entsteht dieselbe Blockform wie beim Trip (derselbe Renderer), aber ohne 📍-Zeile, und der Ortsname erscheint weiterhin dort, wo er heute steht.
  - Test: Renderer-Aufruf mit `show_scope=False`; kein „📍“ im Text; Blockform gleich der des Trips.
- **AC-6:** Given englischsprachige Nutzer / When Warnungen erzeugt werden / Then stehen alle Texte der neuen Form auf Englisch (Titel „Sources“, englische Labels, Zeitraum und Hinweise), Protokoll-Token und Kürzel bleiben unübersetzt, und die deutsche Ausgabe der übrigen Kanäle ist unberührt.
  - Test: Renderer-Aufruf in EN für alle Fixtures; Katalog-Paritätstest DE/EN.
- **AC-7:** Given Orts-, Regions- und Trip-Namen mit Sonderzeichen („Tirol & Werdenfels“, `Müller & Söhne <Hütte>`) in der Warnung und in einem Änderungs-Alarm, an den ein amtlicher Block angehängt wird / When das Telegram erzeugt und versendet wird / Then erscheinen die Namen ausgeschrieben und korrekt maskiert in Kopf, Blockzeilen und aufklappbarem Block sowie im angehängten amtlichen Text des Änderungs-Alarms, Telegram nimmt die Nachricht an, ohne dass der Notweg „Versand ohne Formatierung“ greift, und der Mail-Klartext enthält das `&` und `<` unverändert, ohne Maskierung.
  - Test: Renderer und `_embed_official_notices` mit echten Aufrufen, Namen mit `&`, `<`, `>`; Versand gegen lokalen Fake-Telegram-Server, der ungültiges HTML mit HTTP 400 ablehnt (kein Fallback-Aufruf); Mail-Text byte-gleich zum Vorher-Stand.
- **AC-8:** Given dieselbe amtliche Warnung / When sie über E-Mail (HTML und Klartext), SMS, Premium-SMS und Telegram-Kurzform erzeugt wird / Then sind diese Ausgaben Zeichen für Zeichen unverändert gegenüber dem Stand vor dem Umbau, und nur die Telegram-Langform hat ein neues Layout.
  - Test: Byte-Gleichheitstest über `tests/helpers/amtliche_warnungen_fixture.py` für alle Szenarien in DE und EN (Vorher-Stand vor dem Umbau erzeugt, zuerst grün angelegt); Golden-Abschnitte außer Telegram und `tests/unit/test_official_alert_output_unchanged.py` bleiben unverändert.
- **AC-9:** Given eine Entwarnung für Warnungen (Fixture `entwarnung`, als eigener Abschnitt oder eigene Nachricht) / When das Telegram erzeugt wird / Then ist die Entwarnung Zeichen für Zeichen unverändert („<b>… · Entwarnung</b>“ gefolgt von je einer Zeile „Gefahr · Region · Umfang: Stufe 3 → 1“), und eine Nachricht mit Warnung und Entwarnung zeigt die Warnung im neuen Blocklayout und die Entwarnung im alten.
  - Test: Renderer-Aufruf `render_official_allclear_telegram` mit Fixture `entwarnung` gegen den Vorher-Stand; kombinierte Nachricht über `_official_telegram_rich`.
- **AC-10:** Given der Maximalfall (viele Warnungen, jeweils mit Label-Rest, Zeitraum und langem Orte-Umfang, EAWS-Links) / When das Telegram erzeugt wird / Then bleibt die Nachricht unter 4096 Zeichen, ohne dass Telegram still kürzen muss, und alle Warnungen und alle Links sind vollständig enthalten.
  - Test: Renderer mit Maximal-Fixture; Länge < 4096, alle Warnungen und Links vorhanden, keine `_truncate_html`-Warnung beim Versand an den Fake-Telegram-Server.
- **AC-11:** Given zwei Nutzer mit je eigenem Trip bzw. Ortsvergleich und eigenem Telegram-Chat / When beide eine amtliche Warnung auslösen / Then bekommt jeder Nutzer nur die Nachricht seiner Daten an seinen Chat, und kein Orts-, Regions- oder Trip-Name des anderen Nutzers taucht auf.
  - Test: Zwei-Nutzer-Test mit getrennten Chat-IDs gegen lokalen Fake-Telegram-Server; Zuordnung der Sendungen und Textinhalte (Trip und Ortsvergleich).
- **AC-12:** Given Staging mit dem Prüfkonto / When eine echte amtliche Warnung über den Warn-Testversand im Staging-Test-Chat zugestellt wird / Then liegt die zugestellte Mitschrift im neuen Blocklayout vor (fette Namen, eingerückte Zeilen, aufklappbarer Block „Quellen“), Telegram hat das HTML ohne Rückfall auf Klartext angenommen, und der Selftest endet mit Exit 0.
  - Test: Live-E2E in `/e2e-verify` gegen `https://staging.gregor20.henemm.com` (Kern-Schicht bleibt netzfrei); Mitschrift auf Struktur und Fehlen des Fallback-Hinweises prüfen.
- **AC-13:** Given die bisherigen Goldens `tests/golden/amtliche_warnungen/*.txt` mit der alten Einzeilen-Form / When die Golden-Neufreigabe läuft / Then wird ausschließlich der Telegram-Abschnitt der sechs Szenarien mit Warnung (DE und EN) über `tests/golden/freigabe.py` mit Art „fachlich“ und der Vorher/Nachher-Vorschau dieser Spec neu freigegeben, alle anderen Abschnitte und die Goldens ohne Warnung (`entwarnung`) bleiben unverändert, und der Freigabe-Wächter ist grün.
  - Test: `tests/test_golden_freigabe.py` und die Golden-Tests der amtlichen Warnungen; Diff der Goldens enthält nur Telegram-Abschnitte.

## Test Plan

### Automated Tests (TDD RED)

RED-Testdatei: `tests/tdd/test_3714_warnung_telegram_bloecke.py` (Kern-Schicht); Live-Schicht: `tests/e2e/test_3714_warnung_telegram_staging.py`.

- [ ] Test 1: GIVEN Fixture `lawinen_lagebericht` WHEN Renderer DE THEN fetter Kopf, eingerückter Rest und Zeitraum, kein 📍 bei einheitlichem Umfang (AC-1)
- [ ] Test 2: GIVEN Fixture `gemischte_stufen` WHEN Renderer DE THEN „—“-Label ungeteilt, Zeile 2 entfällt ohne Inhalt, 📍 nur bei uneinheitlichem Umfang, Reihenfolge wie bisher (AC-2)
- [ ] Test 3: GIVEN Stufen 1 bis 4 WHEN Renderer THEN 🟢 für Stufe 1, Punkt je Stufe (AC-3)
- [ ] Test 4: GIVEN Links und Hinweise WHEN Renderer DE und EN THEN alles in EINEM aufklappbaren Block „Quellen“/„Sources“, Quellenzeile sichtbar, kein Block ohne Inhalt (AC-4)
- [ ] Test 5: GIVEN Ortsvergleich je Ort (`show_scope=False`) WHEN Renderer THEN gleiche Blockform, kein 📍 (AC-5)
- [ ] Test 6: GIVEN EN-Nutzer WHEN Renderer THEN englische Texte, Katalog-Parität (AC-6)
- [ ] Test 7: GIVEN `&`, `<`, `>` in Namen WHEN Renderer und `_embed_official_notices` THEN maskiert, Fake-Telegram-Server nimmt an, Mail-Klartext unverändert (AC-7)
- [ ] Test 8: GIVEN alle Szenarien DE und EN WHEN E-Mail, SMS, Premium-SMS, Kurzform erzeugt THEN byte-gleich zum Vorher-Stand (AC-8)
- [ ] Test 9: GIVEN Fixture `entwarnung` WHEN Renderer THEN unverändert, in der Kombination alt neben neu (AC-9)
- [ ] Test 10: GIVEN Maximalfall WHEN Renderer THEN < 4096, nichts fehlt (AC-10)
- [ ] Test 11: GIVEN zwei Nutzer WHEN Warn-Versand THEN strikte Trennung gegen Fake-Telegram-Server (AC-11)
- [ ] Test 12: GIVEN Staging-Prüfkonto WHEN echte Warnung zugestellt THEN neues Layout ohne HTML-Fallback (AC-12, nur `/e2e-verify`)
- [ ] Test 13: GIVEN Goldens WHEN Neufreigabe THEN nur Telegram-Abschnitte geändert, Freigabe-Wächter grün (AC-13)

Testpolitik: keine `Mock()`/`patch()`/`MagicMock`, keine Dateiinhalt-Checks als Verhaltensnachweis; echte Renderer-Aufrufe über `tests/helpers/amtliche_warnungen_fixture.py`, Versand gegen lokalen Fake-Telegram-Server. Der Vorher-Stand der anderen Kanäle wird VOR dem Umbau als Referenz festgehalten. Goldens nur über `tests/golden/freigabe.py`, Art „fachlich“. Live-E2E nur in `/e2e-verify`. Tests werden mit benannten Dateien aufgerufen (kein `uv run pytest` ohne Dateinamen). Mutations-Gegenprobe (Pflicht): Label-Teilung am letzten statt ersten „ · “, `AMPEL_PUNKT` statt `_level_emoji` (Stufe 1 ohne 🟢), fehlendes Escaping in Kopf, Blockzeile oder `_embed_official_notices`, Escaping auch im Mail-Klartext, Links außerhalb des aufklappbaren Blocks, 📍 trotz `show_scope=False`, Platzhalter statt entfallener Zeile 2, Entwarnung im Blocklayout, verändertes Mail-/SMS-Byte.

## Definition of Done

- [ ] AC-1 bis AC-13 durch benannte Tests abgedeckt und grün (Kern-Schicht ohne Netz, keine Mocks; AC-12 in `/e2e-verify`).
- [ ] Byte-Gleichheit E-Mail, SMS, Premium-SMS, Telegram-Kurzform und Entwarnung nachgewiesen (AC-8, AC-9).
- [ ] Goldens nur im Telegram-Abschnitt über `tests/golden/freigabe.py` (Art „fachlich“) neu freigegeben.
- [ ] `docs/reference/telegram_format.md` nachgezogen (Blocklayout, Entwarnung unverändert, Changelog).
- [ ] Staging: echte Warnung zugestellt, Selftest Exit 0.
- [ ] Keine Änderung in `.claude/hooks` oder Gate-Konfiguration nötig (kein `override`).

## Out of Scope

- Entwarnung als Block (`render_official_allclear_telegram`, `official_allclear_lines`): bleibt unverändert, Begründung in Entscheidung 6.
- Block-Form des eingebetteten amtlichen Texts im Änderungs-Alarm: Folge-Issue #3797 (Sub-Issue von #3047). Hier nur Maskierung.
- Telegram-Kurzform der Warnung (#3706/#3760), Trip-Achtung-Block (#3712), Orte-Steckbrief (#3710).
- E-Mail, SMS, Premium-SMS.

## Known Limitations

- `<blockquote expandable>` degradiert beim HTTP-400-Notweg des Senders zu Klartext (Inhalt bleibt erhalten; AC-12 prüft, dass der Notweg nicht eintritt).
- Der Einzug hängt an geschützten Leerzeichen; sollte ein Telegram-Client sie kürzen, bleibt die Zeile lesbar, nur ohne Einzug (Staging-Beleg in AC-12).
- Der eingebettete amtliche Text im Änderungs-Alarm bleibt bis #3797 eine Textzeile ohne Blockform, nun aber maskiert.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** kein neues ADR. Die Scheibe setzt die PO-Entscheidung 4 aus #3710 im Rahmen von ADR-0134/0136 fort und ändert nichts an ADR-0012 (Telegram HTML) oder ADR-0095 (Kanal-Parität, Inhalt bleibt gleich).
- **Rationale:** Ein Renderer für Trip und Ortsvergleich (#1170), vorhandene Telegram-Bausteine aus Scheibe A wiederverwendet, neue Texte nur über den Katalog (ADR-0104), Entwarnung bewusst unverändert (PO-bestätigtes Konzept), kein stilles Kürzen (ADR-0095: nichts fällt weg).

## Changelog

- 2026-12-04: Initial spec created (Scheibe E von Issue #3710, Issue #3714)
