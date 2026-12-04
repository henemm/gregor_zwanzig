# ADR-0136: Trip-Telegram — erste Nachricht mit Achtung-Block statt Kopf-, Warn- und Kurzübersicht-Nachricht

- **Status:** Akzeptiert (PO-Entscheidung 2, Issue #3710, 2026-12-02; umgesetzt in Issue #3712)
- **Datum:** 2026-12-04
- **Bezug:** Issue #3712 (Scheibe C von #3710, Spec `docs/specs/modules/feat_3712_trip_telegram_achtung.md`). **Löst ab (nur für Kopf, amtliche Warnung und Kurzübersicht des Trip-Telegrams, Stil `rich`):** [ADR-0014](0014-telegram-multi-bubble-format.md) (je eine eigene Nachricht für Kopf, Warnung und Kurzübersicht); Segment-Tabellen, Ausblick als eigene Nachricht und Aktionen-Nachricht bleiben nach ADR-0014. **Hält ein:** [ADR-0095](0095-kanal-paritaet-jeder-kanal-jede-frage.md) (gleicher Inhalt auf jedem Kanal), [ADR-0104](0104-zweisprachigkeit-de-en.md) (neue Texte nur über den Katalog), [ADR-0012](0012-telegram-parse-mode-html.md) (HTML-Escaping), [ADR-0134](0134-telegram-orte-eine-nachricht-je-ort.md) (gemeinsame Bausteine `telegram_blocks.py`).

## Kontext

Das Trip-Telegram schickte Kopf, „amtliche Warnungen nicht abrufbar“, Starkregen-Hinweis, amtliche Warnung und Kurzübersicht als bis zu fünf getrennte Nachrichten mit Kürzelzeilen ohne Hervorhebung („W 10-52@15“). Ob etwas los ist, musste der Wanderer selbst herauslesen. Das Konzept „Telegram ohne Textwüste“ (PO-Entscheidung 2 vom 02.12.2026) stellt die Antwort an den Anfang.

## Entscheidung

1. **Eine erste Nachricht.** `<b>🥾 {Trip}</b>`, `{Briefing-Art} · {Datum}[ · Wetterlage: {Label}]` (EN „Air mass“, Label unübersetzt, ersetzt die Zeile `WL: …`), Leerzeile, ggf. „amtliche Warnungen nicht abrufbar“ und Starkregen-Kurzfristhinweis, dann der Achtung-Block oder „✅ nichts Auffälliges“, Leerzeile, `<b>Auf einen Blick</b>` mit je Wert einer Zeile, am Ende ein `<blockquote expandable>` „Hinweise zu den Daten“ (Tages-Fußzeile, Ersatzquellen, Vortag, Kappungshinweis, Quelle der amtlichen Warnung; leer entfällt er). Die eigenen Nachrichten für Kopf, Hinweise, Warnung und Kurzübersicht entfallen.
2. **Wertzeilen aus einer Rechenquelle.** `_overview_line` liefert intern (Kürzel, Wert, Stufe, Schärfe); dargestellt wird `{Symbol} {Label} {Wert}` (Katalog-Symbol und -Label, `@h` als „· 14 Uhr“ / „· 14:00“), Ampelpunkt und Fett nur ab gelb. Die Werte bleiben gleich SMS und Mail.
3. **Achtung-Block.** Genau die Wertzeilen ab gelb, Zeichen für Zeichen wie unter „Auf einen Blick“, vom schärfsten Wert abwärts, ergänzt um „· {Segmente}“ aus den Stundenzeilen der Segmente (nie ein Segment erfinden); danach je amtlicher Warnung (Trip-Telegram-Schwelle) eine Zeile `{Ampelpunkt} <b>{Ereignis}</b> · {Zeitraum} · {Umfang}`. Eine Warnung allein genügt.
4. **Ausblick** als Überschrift plus `<pre>`-Tabelle aus demselben Zeilenbau wie bei Orten (`_ausblick_tageszeilen` liegt jetzt in `narrow.py`); Zustandszeile und Abschalt-Regeln unverändert.
5. **Unverändert:** Segment-Nachrichten, Aktionen-Nachricht mit Tastatur (nur an der letzten Nachricht), Telegram-Kurzform, Mail, SMS, Premium-SMS, Orte-Telegram. Nachhol-Hinweise stehen weiter vor der ersten Nachricht.
6. **Staging-Prüfung** (`.claude/hooks/_telegram_pruefung.py`) liest die Übersicht in der ersten Nachricht, die Wertzeilen „Symbol Label Wert“, den Hinweis im aufklappbaren Block und verlangt im Achtung-Block genau die Zeilen ab gelb.

## Verworfene Alternativen

- **Achtung-Werte aus den Segment-Stunden (Prototyp):** zweiter Rechenweg, Widerspruch zur Übersicht (Böen 91 oben, 90 unten).
- **Nur Kopf und Achtung, Übersicht bleibt eigene Nachricht:** verfehlt die Konzeptregeln 2 und 3.

## Konsequenzen

- Weniger Nachrichten je Briefing (bis zu fünf entfallen).
- Lehnt Telegram die HTML-Nachricht ab (HTTP 400), degradiert der aufklappbare Block zu Klartext; der Inhalt bleibt.
- Die erste Nachricht bleibt auch im Maximalfall (alle Größen, drei Warnungen, alle Hinweise) unter 4096 Zeichen.
- `telegram_format.md` §2 beschreibt den Ist-Stand.
