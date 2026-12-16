# ADR-0139: Niederschlagsart und Wettercode folgen der Temperatur — eine Regel am Abruf-Ausgang

- **Status:** Akzeptiert
- **Datum:** 2026-12-15
- **Bezug:** GitHub-Issue #3877, Spec `docs/specs/modules/fix_3877_niederschlagsart_temperatur.md`. Ergänzt ADR-0122 (gleiches Muster: Normalisierung am Abruf-Ausgang); ADR-0095 (Kanal-Parität) und ADR-0106 (Anzeigegröße ohne Ampel) bleiben unverändert. Löst AC-3 aus `docs/specs/modules/fix_3245_niederschlagsart.md` („Gewitter ergibt immer Regen“) für Frost ab.

## Kontext

Briefings zeigten bei strengem Frost „Regen“ und seltener bei Wärme „Schnee“, als Wort, Kürzel und Symbol. Art und Symbol folgten allein dem Wettercode der Quelle. Die Messung (25 Orte, 38 Tage) ergab zwei Ursachen:

1. Open-Meteo rechnet die Temperatur auf die Ortshöhe um, der Wettercode bleibt auf der Gitterhöhe. Ohne Umrechnung verschwinden diese Widersprüche (Kilimanjaro 734 → 0 Regenstunden unter -2 °C, Geiranger 27 → 0 Schneestunden ab 5 °C).
2. ECMWF liefert Spurenmengen von 0,03 bis 0,07 mm auch ohne Umrechnung mit Regen-Code (Jakutsk bis -48 °C).

## Entscheidung

1. Unter -2,0 °C wird ein Regen-Code zum Schnee-Code gleicher Stärke und eine vorhandene Art Regen zu Schnee; ab 5,0 °C umgekehrt. Dazwischen gilt die Quelle. Die Code-Tabelle steht in `docs/reference/decision_matrix.md`.
2. Gefrierender Regen und gefrierender Niesel (56, 57, 66, 67) sowie `MIXED` bleiben bei jeder Temperatur, denn die Warnung davor darf nie verschwinden. Gewitter-Codes (95, 96, 99) bleiben, nur die Art wird bei Frost Schnee.
3. Es wird nie eine Art neu angelegt. Ohne Temperatur oder ohne Wettercode bleibt die Stunde ganz unverändert; Mengen, Gewitterstufe und Hagelkennzeichen ändern sich nie.
4. Die Regel existiert genau einmal in der Domänenschicht (`src/app/precip_consistency.py`) und wird am Ausgang des Abrufs angewendet (`OpenMeteoProvider._abschliessen` nach dem Lückenfüllen und der Gewitter-Ableitung, Offline-Spiegel `FixtureProvider`). `wmo_code` ist danach nicht mehr der Rohcode der Quelle.

Die Schwellen liegen mit Abstand außerhalb des Bereichs, in dem Regen in Schnee übergeht (an 95 % der Stationen zwischen -0,4 und 2,4 °C; Jennings et al. 2018, Nature Communications). Die Regel greift also nur bei eindeutigem Widerspruch.

## Verworfene Alternativen

- **Nur die Art in `_parse_precip_type` mit der Temperatur ableiten:** das Symbol zeigte weiter Regen bei Frost, und im Ersatzmodell-Weg fehlt dort die Temperatur.
- **Abruf mit `elevation=nan`:** die Temperatur am Ort wäre falsch (kippt #1991, ADR-0058), und Ursache 2 bliebe.
- **`rain`/`snowfall` zusätzlich abrufen:** Eingriff in Parameter, Cache und Fixtures; in Ursache 2 liefert die Quelle selbst `snowfall` 0,0.

## Konsequenzen

- **Positiv:** Wort, Kürzel, Symbol, MCP- und Vergleichsausgabe passen in allen vier Kanälen zur Temperatur, für Trip und Orte aus einer Stelle.
- **Negativ / Preis:** der Rohcode der Quelle ist nach dem Abruf nicht mehr verfügbar. Zwischen -2 und 5 °C können Quelle und Temperatur leicht auseinanderliegen; gefrierender Regen bei extremer Temperatur bleibt bewusst stehen. Schnappschüsse, die vor der Einführung gespeichert wurden, behalten den Rohcode; sie veralten von selbst, eine Migration gibt es nicht.
- **Folgepflichten:** Jeder neue Anbieter-Ausgang, der einen Wettercode liefert, ruft `gleiche_niederschlagsart_an` nach dem Lückenfüllen; kein Leser gleicht Art oder Wettercode selbst an die Temperatur an.
  *Stand: Dauerregel — gilt bei jeder künftigen Änderung, kein offener Auftrag.*
