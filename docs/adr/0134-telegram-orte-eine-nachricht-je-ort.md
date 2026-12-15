# ADR-0134: Telegram-Orte-Briefing als Kopf-Nachricht plus eine HTML-Nachricht je Ort

- **Status:** Akzeptiert (PO-Entscheidung 1, Issue #3710, 2026-12-02)
- **Datum:** 2026-12-02
- **Bezug:** Issue #3710 (Scheibe A, Spec `docs/specs/modules/telegram_orte_steckbrief.md`). **Löst ab (nur für das Orte-Briefing):** die Festlegung „eine Telegram-Einzelnachricht mit `parse_mode=None`“ (`telegram_format.md` §2, #1270/#3047). **Überträgt:** [ADR-0014](0014-telegram-multi-bubble-format.md) (Mehr-Nachrichten-Prinzip des Trips) auf Orte; ADR-0014 bleibt für den Trip unverändert gültig. **Hält ein:** [ADR-0095](0095-kanal-paritaet-jeder-kanal-jede-frage.md) (gleicher Inhalt auf jedem Kanal), [ADR-0012](0012-telegram-parse-mode-html.md) (HTML-Escaping), [ADR-0124](0124-was-steht-wo-eine-tabelle.md) Nr. 10 (Bereichsname „Orte“).

## Kontext

Das Telegram-Briefing eines Orte-Abos ging als **eine** lange Klartext-Nachricht hinaus. Bei vielen Orten und allen Werten schnitt die 4096-Zeichen-Grenze ganze Orte ab („… +N weitere Orte (Telegram-Limit)“), und die Wertzeilen (bis zu sieben Werte mit „·“ in einer Zeile) waren unterwegs schwer zu lesen. Der Trip nutzt seit ADR-0014 eine Folge mehrerer HTML-Nachrichten.

## Entscheidung

1. **Nachrichtenliste.** Der Renderer `render_compare_telegram()` liefert `list[str]`: zuerst eine Kopf-Nachricht, danach genau eine Nachricht je Ort in Abo-Reihenfolge. Versand in dieser Reihenfolge, je Nachricht `parse_mode="HTML"`; eine vorhandene Tastatur hängt nur an der letzten Nachricht; scheitert eine Nachricht, folgt der Hinweis „Briefing unvollständig“ wie beim Trip.
2. **Kopf-Nachricht.** `<b>{Abo}</b> · {Briefing-Art} · {Datum}`, ggf. „Amtliche Warnungen aktuell nicht abrufbar“, Zeile „N Orte: a, b, c“ (Katalog DE/EN, Einzahl bei einem Ort). Nachhol-Hinweise stehen nur hier. Kein Wort „Vergleich“.
3. **Ortsnachricht („Steckbrief“).** `<b>📍 {Name}</b>`; je amtliche Warnung eine Zeile mit Ampelpunkt, fettem Namen und Zeitraum; die ersten sieben Werte der Telegram-Liste je eine Zeile „Label Wert“, Ampelpunkt und Fett nur ab gelb (dieselbe Ampel wie die Übersicht der Mail), Stunde als „· 14 Uhr“ / „· 14:00“ statt `@14`. Alles Weitere (weitere Werte, „ohne Wert: …“, 3-Tages-Ausblick als `<pre>`-Tabelle, Quellen, Ersatzquellen-Hinweis) steht in **einem** `<blockquote expandable>`. Nichts fällt weg.
4. **Gemeinsame Bausteine.** `src/output/renderers/telegram_blocks.py` (`wert_zeile`, `aufklappbar`, `pre_tabelle`, `esc`, `stunde`) ist kontextneutral und wird von den Folge-Scheiben (Trip, Alarm, amtliche Warnung) mitgenutzt.
5. **Kurzform unverändert.** Der Telegram-Kurzstil der Orte bleibt eine Nachricht mit dem SMS-Text ohne `parse_mode` (bis Issue #3706).

## Verworfene Alternativen

- **Vergleichstabelle in einer Nachricht (Variante B):** bleibt an der 4096-Grenze und ist auf dem Handy zu breit (PO 2026-12-02).
- **Weiter eine Nachricht, nur kürzer:** löst den Wegfall ganzer Orte nicht.

## Konsequenzen

- Bei acht Orten gehen neun Nachrichten hinaus; die Sende-Drossel (je Chat) reicht, mehrere Abos gleichzeitig können den Sende-Slot bis 30 s warten lassen.
- Lehnt Telegram eine HTML-Nachricht ab (HTTP 400), sendet der Sender sie ohne `parse_mode` mit entfernten Tags; der aufklappbare Block wird dann zu Klartext, der Inhalt bleibt.
- Staging-Mitschrift und Kanal-Validator (`kanal_validator.py --kontext vergleich`) werten alle Telegram-Einträge einer Zustellung zusammen (Kopf + Orte).
- `telegram_format.md` §2 beschreibt den Ist-Stand.

## Nachtrag #3869 (2026-12-15, PO-Entscheidung Entwurf A)

Ändert Entscheidung 1 bis 3, der Rest gilt weiter. Spec `docs/specs/modules/telegram_orte_nachpruefung_3869.md`.

- **Ausblick sichtbar.** Der 3-Tages-Ausblick steht mit fetter Überschrift vor dem aufklappbaren Block. In diesem Block steht keine Tabelle mehr, weil Telegram ein `<pre>` im aufklappbaren Zitat in mehrere Blöcke zerlegt.
- **Werte ab gelb immer sichtbar.** Zusätzlich zu den ersten sieben Werten ist jeder spätere Wert mit Stufe gelb, orange oder rot sofort sichtbar, in der Reihenfolge der Auswahl.
- **Legende im Kopf.** Die Kopf-Nachricht erklärt aufklappbar die Kürzel des Stundenverlaufs, einmal je Briefing.
- **Fortsetzen statt kürzen.** Überschreitet eine Ort-Nachricht 4096 Zeichen, folgt der Rest als weitere Nachricht `📍 {Name} (Fortsetzung)`. Auch der Stundenverlauf verliert keine Spalte mehr: Er wird auf mehrere Tabellen geteilt (ADR-0095).

Verworfen: Alternative B (Stufenwort statt Ampelpunkt in den Tabellen, Wind und Böen unter dem Ausblick).
