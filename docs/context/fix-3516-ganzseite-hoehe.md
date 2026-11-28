# Kontext: fix-3516-ganzseite-hoehe (Issue #3516)

## Request Summary

Der Abnahme-Lauf #3009 lieferte bei 1280 px mehrere Staging-Bilder mit exakt 900 px Höhe (= Viewport).
Das Issue vermutet einen inneren Scroll-Container, den `ganzseite()` nicht aufklappt. Soll: jeden
scrollenden Vorfahren aufklappen, Zusicherung „kein verborgener senkrechter Überlauf“, Selbsttest-Fall,
danach Abnahme #3009 neu.

## Befund der Sonde (28.11., Staging, Prüfkonto, 1280×900, Ablauf wie die Abnahme)

Sonde: Ablauf der Abnahme nachgestellt (goto `?tab=…`, Reiter sichtbar, beim Vergleich Klick), dann der
Aufklapp-Schritt von `ganzseite()`, dann Messung aller Elemente mit `scrollHeight > clientHeight` und
`overflow-y ≠ visible`, dann `fullPage`-Foto, danach `document.documentElement.scrollHeight` erneut.

| Reiter | Bildhöhe | Dokumenthöhe vor Foto | nach Foto | verborgener Überlauf |
|---|---|---|---|---|
| trip/übersicht (Runde 1 / 2) | 2115 / **1405** | 2115 / 1405 | 2115 / 2115 | keiner |
| trip/etappen | 900 | 900 | 900 | keiner |
| trip/wetter (Runde 1 / 2) | **900 / 900** | 900 | **4929 / 3188** | keiner |
| vergleich/orte | 900 | 900 | 900 | keiner |
| vergleich/wetter (Runde 1 / 2) | **900** / 2231 | 900 / 2231 | **2231 / 3206** | keiner |

Ergebnis:

1. **Es gibt keinen inneren Scroll-Container.** Nach dem Aufklappen hat kein Element verborgenen
   senkrechten Überlauf; einziger Scroller vorher ist `<main>`, und den klappt `ganzseite()` schon auf.
   Die Vermutung im Issue trifft nicht zu.
2. **Echte Ursache: Wettlauf mit nachladendem Inhalt.** Der Reiter-Inhalt (vor allem Wetter, auch
   Übersicht) wächst nach dem Sichtbarwerden der Reiterleiste weiter (Daten kommen asynchron). `ganzseite()`
   fotografiert sofort; ist der Inhalt in diesem Moment noch ≤ Viewport, misst `fullPage` 900 px, und das
   Bild zeigt nur, was bis dahin gerendert war. Danach wächst das Dokument auf 2231–4929 px.
   Das Ergebnis schwankt von Lauf zu Lauf (trip/wetter EN war im Abnahme-Lauf 3140 px, die Sonde misst bis 4929).
3. **Etappen, Orte, ort1/Übersicht bei 1280 px sind vollständig** — die Seiten sind schlicht kürzer als
   900 px (Bilder geprüft: Fußzeile „Impressum · Datenschutz“ steht drin). Die Mockup-Höhe ist dort
   größer, weil das Mockup mehr Inhalt zeigt; das ist Sache des Bildprüfers, nicht der Aufnahme.
4. Bei 390 px tritt es seltener auf, weil der Inhalt schon in den ersten Zeilen höher als 844 px ist —
   unvollständig kann das Bild dort trotzdem sein (gleicher Wettlauf, nur nicht an 844 erkennbar).

## Related Files

- `frontend/e2e/ganzseitenaufnahme.ts` — `ganzseite()` (Aufklappen, fixed ausblenden #3013, Breitenprüfung #2953, Wiederherstellung).
- `frontend/e2e/ganzseitenaufnahme-selbsttest.spec.ts` — Selbsttest auf `page.setContent`-Seiten (echter Browser, kein Mock).
- Aufrufer: `abnahme-3009-ganzseite.staging.spec.ts`, `fix2913-metrikliste-mockup.staging.spec.ts`,
  `hub-kopf-c2-bildabgleich.staging.spec.ts` (und weitere per `grep -l "from './ganzseitenaufnahme'"`).
- Specs: `docs/specs/fast/fix-2953-aufnahme-breite.md`, `docs/specs/modules/ganzseitenaufnahme_fixed_ausblenden.md`.

## Existing Patterns

- Fehlschlag statt verfälschtes Bild: Breitenprüfung wirft mit „breit“ (#2953) — gleiches Muster für Höhe.
- Exakte Wiederherstellung per Marker-Attribut im `finally` (#2953/#3013).
- Selbsttest baut den Fehler zuerst nach („Gegenprobe Aufbau“), dann prüft er den Helfer.

## Dependencies / Dependents

Nur E2E-Prüfwerkzeug, kein Produktcode. Alle Bildabgleich-Skripte nutzen `ganzseite()`; die Änderung
macht Aufnahmen langsamer (Warten auf stabile Höhe), aber nie falsch.

## Risks

- Ein Inhalt, der dauerhaft wächst/pulsiert (Animation, Endlos-Liste), darf nicht ewig warten → Zeitgrenze
  mit klarer Fehlermeldung.
- Ein echtes inneres Scroll-Element (z. B. künftige Tabelle mit eigener Scrollbox) würde weiterhin
  abgeschnitten — deshalb zusätzlich die generische Aufklapp- und Prüfregel aus dem Issue.
- Seiten-Skripte, die auf Viewport-Änderungen reagieren (fullPage vergrößert intern den Viewport), könnten
  das Layout während des Fotos ändern → Nachkontrolle Bildhöhe = Dokumenthöhe nach dem Foto.

## Analysis

**Type:** Bugfix (Prüfwerkzeug, kein Produktcode). Kombinierter Kontext+Analyse-Durchgang (Score 1);
Ursache per Sonde gegen Staging belegt (Tabelle oben), keine Explore-Agenten nötig.

**Ursache (belegt):** `ganzseite()` fotografiert, sobald es aufgerufen wird. Die Aufrufer warten nur auf die
sichtbare Reiterleiste; der Reiter-Inhalt (Wetter, Übersicht) lädt danach noch nach. `fullPage` misst die
Dokumenthöhe zum Fotozeitpunkt (z. B. 900 px), das Bild ist zu kurz/unvollständig; die Breitenprüfung
(#2953) sieht das nicht. Ein innerer Scroll-Container existiert derzeit nicht.

### Affected Files

| Datei | Change |
|---|---|
| `frontend/e2e/ganzseitenaufnahme.ts` | MODIFY — (a) generisches Aufklappen aller Elemente mit berechnetem `overflow-y: auto/scroll/hidden/clip` und `scrollHeight > clientHeight` (zusätzlich zu html/body/.h-screen/main), Marker `data-gz-aufnahme`; (b) vor dem Foto warten, bis die Dokumenthöhe über ein Ruhefenster stabil ist (Zeitgrenze, sonst Fehler „Höhe“); (c) nach dem Aufklappen prüfen: kein Element mit verborgenem senkrechtem Überlauf (sonst Fehler „Überlauf“); (d) nach dem Foto: Bildhöhe = aktuelle Dokumenthöhe, sonst Fehler „hoch“ (Inhalt wuchs während des Fotos). |
| `frontend/e2e/ganzseitenaufnahme-selbsttest.spec.ts` | MODIFY — neue Fälle: innerer Scroll-Container (Gegenprobe alter Ablauf schneidet ab, neuer zeigt alles, Stile exakt zurück); nachladender Inhalt (Gegenprobe: sofortiges Foto 844 px; `ganzseite()` wartet und liefert volle Höhe); dauerhaft wachsender Inhalt ⇒ Fehler mit klarer Meldung und Stile zurück. |
| `docs/specs/modules/fix_3516_ganzseite_hoehe.md` | CREATE — Spec mit ACs. |
| `docs/reference/workflow_und_agenten.md` | MODIFY — Absatz zum Helfer um Höhen-Stabilität/Überlauf ergänzen. |

**Aufrufer (unverändert, profitieren automatisch):** abnahme-3009, wsw-abnahme-3037, s3b2795-zustellung-bilder,
fix2913-metrikliste-mockup, hub-kopf-c2-bildabgleich.

### Scope / Risk

~60–80 LoC Helfer, ~120 LoC Selbsttest. Risiko niedrig: nur E2E-Werkzeug, nicht in Produktion; die
Änderung kann Aufnahmen nur verzögern oder (zu Recht) scheitern lassen. Mockup-Aufnahmen (statisch)
sind sofort stabil.

### Technical Approach

- Ruhefenster: Dokumenthöhe (`document.documentElement.scrollHeight`) alle 100 ms lesen; stabil, wenn
  sie 1000 ms unverändert bleibt UND keine laufenden Netzanfragen den Inhalt mehr ändern
  (`page.waitForLoadState('networkidle')` mit kurzer Zeitgrenze, Fehlschlag tolerieren). Zeitgrenze
  gesamt 15 s ⇒ Fehler „Seitenhöhe nicht stabil“.
- Aufklappen generisch per `getComputedStyle` über alle Elemente unter `body` (fixed-Elemente ausgenommen,
  die blendet #3013 aus). Wiederherstellung über denselben Marker wie bisher.
- Nachkontrolle Höhe: PNG-Höhe gegen Dokumenthöhe nach dem Foto (Toleranz 1 px wegen Subpixel).
- Bei 390 px ist `fullPage` ≥ Viewport; die Nachkontrolle gilt für alle Breiten.

### Dependencies

Playwright `page.screenshot({fullPage})`; keine neuen Pakete.

### Open Questions

Keine Produktfrage. Folgeschritt (außerhalb dieses Issues): Abnahme #3009 erneut laufen lassen.
