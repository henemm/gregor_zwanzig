# Context: feat-3714-warnung-telegram-bloecke

## Request Summary

Issue #3714 (Scheibe E aus #3710, PO-Entscheidung 4 vom 02.12.2026): Amtliche Warnung im
Telegram (Langform `rich`) künftig je Warnung ein Block — Ampelpunkt, fetter Name, Zeitraum,
📍 Orte/Umfang —, Quellen/Links/Maßgeblichkeits-Hinweise aufklappbar; Entwarnung analog.
Inhalt unverändert (ADR-0095), nur Form. Baut auf den Telegram-Bausteinen aus Scheibe A
(`src/output/renderers/telegram_blocks.py`) auf, Vorbild Scheibe D (#3713, Alarm-Telegram).

## Related Files

| File | Relevance |
|------|-----------|
| `src/output/renderers/alert/official_alerts.py:2171` | `render_official_alert_telegram` — EIN Renderer für Trip und Ortsvergleich (DTO `OfficialAlertNotice`, `show_scope`) |
| `src/output/renderers/alert/official_alerts.py:2869` | `render_official_allclear_telegram` — Entwarnungsabschnitt bzw. eigenständige Nachricht |
| `src/output/renderers/alert/official_alerts.py:2791` | `official_allclear_lines` — geteilt mit Mail (HTML/Klartext) → unangetastet |
| `src/output/renderers/alert/official_alerts.py:1074` | `_format_validity` (Zeitraum), `_display_label`, `_sort_notices`, `_uniform_scope`, `official_alert_authority_notes`, `_is_eaws` |
| `src/output/renderers/telegram_blocks.py` | `esc`, `warn_zeile`, `aufklappbar`, `EINZUG`, `AMPEL_PUNKT` |
| `src/services/notification_service.py:617` | `_official_telegram_rich` — kombiniert Warnung + Entwarnung (Trip `send_official_alert` Z. ~1517 und Orte über `alert_channel_texts.official_telegram_text`) |
| `src/services/notification_service.py:523` | `_embed_official_notices` — hängt an Änderungs-Alarm-Telegram den amtlichen Klartext-Block an (UNMASKIERT in HTML-Nachricht) |
| `src/services/alert_channel_texts.py:211` | `official_telegram_text` — Kurzform = SMS-Text (#3706/#3760, nicht Teil dieses Issues) |
| `src/services/validator_render_service.py:378`, `compare_alert_preview_service.py:234` | Vorschau-/Validator-Renderer laufen mit |
| `tests/helpers/amtliche_warnungen_fixture.py`, `tests/golden/amtliche_warnungen/*.txt` | Goldens: Telegram-Abschnitte [2]/[3] (Warnung, Entwarnung) |
| `tests/golden/FREIGABE.json`, `tests/golden/freigabe.py` | Neufreigabe „fachlich“ |
| ~15 Testdateien rufen die Telegram-Renderer direkt, ~49 nutzen Versand-/Textwege | Nachzug der Formerwartung |

## Existing Patterns

- Scheibe D (#3713, Spec `docs/specs/modules/feat_3713_alarm_telegram_zeilen.md`): fette Kopfzeile,
  je Ereignis Zeile 1 (Symbol, fett) + eingerückte Zeile 2 (`EINZUG`), Nebenangaben in EINEM
  `<blockquote expandable>`, Mail/SMS/Premium/Kurzform byte-gleich, Goldens nur Telegram-Abschnitt
  über `freigabe.py` „fachlich“.
- Scheibe A/C: `warn_zeile(punkt, ereignis, *zusaetze)` = `{Ampelpunkt} <b>{Ereignis}</b> · {Zeitraum}`
  im Orte-Steckbrief und Trip-Achtung-Block — gleiches Aussehen für die amtliche Warnzeile.

## Ist-Zustand (Golden `gemischte_stufen.de.txt` Abschnitt 2)

```
<b>GR20 Golden · höchste Stufe ROT (3/3)</b>
🔴 Zugang gesperrt — Monts Toulonnais · nur Toulon
🟠 Waldbrand-Gefahr · nur Bastia
🟡 Extreme Hitze · Do 29.10. · 01:00–23:59 · alle Orte
Météo-France (Waldbrand) · Präfektur (Zugangssperre) · Météo-France
```
Entwarnung: `<b>GR20 Golden · Entwarnung</b>` + `Gewitter · Innsbruck-Land · Segment 1: Stufe 3 → 1`.

## Dependencies

- Upstream: `OfficialAlertNotice`/`OfficialAllClearNotice` (Builder Trip und Orte), `i18n` Katalog `warnung.*`.
- Downstream: Telegram-Versand (`parse_mode="HTML"`), Staging-Kanalprüfung (Telegram-Parser in
  `.claude/hooks/_kanal_parser.py` — prüfen, ob amtliche Telegram-Texte dort geparst werden).

## Existing Specs

- `docs/specs/modules/telegram_orte_steckbrief.md` (Scheibe A), `feat_3712_trip_telegram_achtung.md` (C),
  `feat_3713_alarm_telegram_zeilen.md` (D), `i18n_p6_amtliche_warnungen_2668.md`, `feat_1441_s2_entwarnung.md`.

## Risks

- Golden-/Bestandstest-Nachzug (ähnlich #3713, kleiner): Formerwartungen in ~15–30 Dateien.
- Eingebetteter amtlicher Block im Änderungs-Alarm ist heute unmaskierter Klartext in einer
  HTML-Nachricht (`&`/`<` in Regionsnamen → HTTP 400 → Klartext-Rückfall). Gleicher Block-Baustein löst das.
- Lawinen-Lagebericht (EAWS) hat eigenen Kopf und Bulletin-URL → Sonderfall im Block.
- 4096-Zeichen-Grenze bei vielen Warnungen (Orte mit vielen Orten).
- Kurzform (#3760) und Mail/SMS müssen byte-gleich bleiben.

## Übergabe-Notizen (Sitzung 04.12.2026, vor Kontext-Übergabe)

- #3756 und #3706 sind bereits geschlossen (Auftrags-Notiz „zuerst #3756“ erledigt) → direkt #3714.
- Tech-Lead-Vorschlag: den eingebetteten amtlichen Block im Änderungs-Alarm-Telegram
  (`_embed_official_notices`, heute unmaskierter Klartext) auf denselben Block-Baustein umstellen
  (ein Code, behebt Maskierungslücke); Mail-Klartext bleibt byte-gleich.
- Der Hook-Parser `.claude/hooks/_kanal_parser.py` liest amtliche Warnzeilen nur im Orte-Briefing
  (Steckbrief, Z. ~456/554) und Warn-Token der SMS — der eigenständige Warn-Telegram wird dort
  nicht geparst (vor der Spec mit `grep -rn render_official_alert_telegram .claude/hooks` bestätigen).
- Konzept aus der Bibliothek (Artefakt Ege3HtKtEdzUi1wirP47zL) ist unten wörtlich gesichert —
  nicht erneut lesen.

## Konzept „Amtliche Warnung (Orte Alpen, eigene Nachricht) + Entwarnung“ (Bibliothek, PO-bestätigt 02.12.2026)

Spalte „Konzept A · eine Warnung je Block“. Einzug der Detailzeilen: 4 Leerzeichen (umsetzen mit `EINZUG`).
Telegram hat diese Nachricht im Staging-Test-Chat angenommen.

Ist, Nachricht 1:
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
Konzept, Nachricht 1:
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
Entwarnung (Nachricht 2) im Konzept IDENTISCH zum Ist (nicht umgestaltet):
```
<b>Tirol & Werdenfels · Entwarnung</b>
Lawinenstufe · Weißkugelgruppe · Sölden, Obergurgl: Stufe 3 → 2
Kälte · Kreis Garmisch-Partenkirchen · Zugspitze, Garmisch: Stufe 2 → beendet
```
→ Issue #3714 verlangt trotzdem „Entwarnung analog“ (je Entwarnung ein Block). Tech-Lead-Lesart:
Block = fetter Gefahrname + Übergang in Zeile 1, eingerückt Region und 📍 Umfang; ohne Ampelpunkt
(Entwarnung ist keine Gefahr). Das ist eine Abweichung vom Bibliotheks-Bild → in der Spec-Vorlage
an den PO als Vorher/Nachher zeigen.

Beobachtungen: Maßgeblichkeits-Hinweise (`official_alert_authority_notes`) und Quellsprachen-Hinweis
fehlen im Konzept-Beispiel → in den aufklappbaren Block (nichts fällt weg, ADR-0095). Quellenzeile
(„MeteoAlarm · …“) bleibt sichtbar, URLs aufklappbar. Ohne Zeitraum entfällt die Zeitzeile (#1249 F001).
Trip-Achtung-Block (#3712) und Orte-Steckbrief (#3710) zeigen Warnungen bereits einzeilig über
`warn_zeile` — nicht Teil dieses Issues. Englische Variante und Trip-Entwarnung gibt die Bibliothek nicht vor.

## Analysis

**Type:** Feature (reine Formänderung der Telegram-Langform, Inhalt unverändert nach ADR-0095)

### Affected Files

| Datei | Change | Inhalt |
|---|---|---|
| `src/output/renderers/alert/official_alerts.py` | MODIFY | `render_official_alert_telegram`: Block je Warnung; Hilfsfunktion Label-Teilung (`str.partition(" · ")`) |
| `src/output/renderers/telegram_blocks.py` | MODIFY (optional) | ggf. geteilter Baustein Detail-/Umfangszeile; `warn_zeile`, `aufklappbar`, `EINZUG`, `esc` wiederverwenden |
| `src/services/notification_service.py` | MODIFY | `_embed_official_notices`: Telegram-Teil escapen (`esc`), Mail-Klartext byte-gleich |
| `src/i18n` Katalog | MODIFY (falls fehlt) | Titelzeile „Quellen“/„Sources“ des aufklappbaren Blocks |
| `tests/golden/amtliche_warnungen/*.txt` + `tests/golden/FREIGABE.json` | MODIFY | Telegram-Abschnitt der 6 Szenarien mit Warnung (de/en) neu, Freigabe „fachlich“ (`freigabe.py`) |
| ~6–10 von 16 Testdateien mit Telegram-Renderer-Aufruf | MODIFY | Formerwartung nachziehen (genaue Liste im RED-Lauf) |
| `docs/specs/modules/feat_3714_warnung_telegram_bloecke.md` | CREATE | Spec (Vorbild `feat_3713_alarm_telegram_zeilen.md`) |
| `tests/tdd/test_3714_warnung_telegram_bloecke.py` | CREATE | RED-Tests |
| `docs/reference/telegram_format.md` | MODIFY | Abschnitt amtliche Warnung |

Vorschau/Validator (`validator_render_service.py:378`, `compare_alert_preview_service.py:234`) rufen den Renderer nur auf → keine Änderung.

### Technical Approach (Variante A, gewählt)

- Kopfzeile unverändert (prefix · ggf. einheitlicher Umfang · Stufe; EAWS-Kopf), Escaping über `telegram_blocks.esc`.
- Je Warnung: Zeile 1 `{_level_emoji(level)} <b>{Label-Kopf}</b>` über `warn_zeile` — **`_level_emoji`, nicht `AMPEL_PUNKT`**, weil Stufe 1 laut Konzept 🟢 trägt.
  Zeile 2 `EINZUG + " · ".join([Label-Rest, Zeitraum])`, leere Teile entfallen, Zeile ganz weg wenn leer (kein Platzhalter, #1249 F001).
  Zeile 3 `EINZUG + "📍 " + scope_label` nur bei `show_scope and not uniform_scope`.
- Label-Teilung am ERSTEN „ · “: trifft EAWS („… oberhalb Waldgrenze (vormittags) · Triebschnee, Altschnee“); Labels mit „—“ (z. B. „Zugang gesperrt — Monts Toulonnais“, „Orages — Chablais“) bleiben ganz in Zeile 1.
- Quellzeile (`source_label`) sichtbar; EAWS-URLs + `official_alert_authority_notes` (Maßgeblichkeit, Quellsprache) in EINEM `aufklappbar(...)` mit Titelzeile „Quellen“ wie im Konzept (nichts fällt weg).
- **Entwarnung: unverändert** (Entscheidung Tech Lead, revidiert die Lesart oben): Das PO-bestätigte Konzept zeigt sie unverändert; sie ist schon „ein Ereignis je Zeile“ (PO-Entscheidung 4); `official_allclear_lines` ist mit der Mail geteilt; sie hat weder Zeitraum noch Quelle, ein Block brächte nichts. „Entwarnung analog“ im Issue war Claudes Zusammenfassung, maßgeblich ist das Konzept. In der Spec mit einem Satz festhalten.
- Eingebetteter amtlicher Block im Änderungs-Alarm-Telegram: nur HTML-Escaping (Bugfix `&`/`<` → HTTP 400 → Klartext-Rückfall). Die Block-Form dort ändert Inhalt (Region-Zeile, Quelle) und das 200-Zeichen-Budget in `render.py` → Folge-Issue **#3797** (Sub-Issue von #3047).

### Varianten

| Variante | Prod-LoC | Tests/Goldens | Inhaltsänderung | Risiko |
|---|---|---|---|---|
| **A** Block, Entwarnung unverändert, Embed nur escapen | ~70 | ~8 Tests, 12 Golden-Abschnitte | keine | niedrig |
| B wie A + Entwarnung als Block | ~110 | + Entwarnungs-Goldens, Mail-Gefahr | keine, weicht vom Konzept ab | mittel |
| C wie A + Embed auf Block-Renderer | ~100 | + Alarm-Tests, Budget render.py | ja | hoch |

### Scope / Risk

- 3 Produktivdateien, ~70 LoC; Risiko **niedrig** (nur Telegram-Langform; Mail/SMS/Premium/Kurzform rufen den Renderer nicht auf).
- 4096 Zeichen: Telegram kappt tag-sicher (`_truncate_html`, `telegram.py`), kein Splitten; Mehrlänge je Warnung 1–2 Zeilen + Einzug, weit unter Grenze.
- Hook-Parser `.claude/hooks/_kanal_parser.py` liest den eigenständigen Warn-Telegram nicht (bestätigt) → kein Eingriff.
- Byte-Gleichheit Mail/SMS/Kurzform über Goldens (Abschnitte außer Telegram unverändert) und `tests/unit/test_official_alert_output_unchanged.py`.

### Reihenfolge

Spec → RED (Block, Label-Teilung, ohne Zeitraum, einheitlicher/uneinheitlicher Umfang, `show_scope=False`, EAWS, „—“-Label, Fremdsprache, `&` im Regionsnamen, 🟢, aufklappbar mit Hinweisen, Embed-Escaping) → Renderer → Bestandstests/Goldens + Freigabe → Doku.

### Open Questions

- Keine Produktfrage offen. Die Spec geht laut Auftrag zur Freigabe an den PO (mit Vorher/Nachher).
