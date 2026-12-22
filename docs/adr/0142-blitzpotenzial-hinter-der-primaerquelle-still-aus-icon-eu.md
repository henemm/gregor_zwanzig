# ADR-0142: Blitzpotenzial hinter der Primärquelle still aus ICON-EU

- **Status:** Akzeptiert (Spec freigegeben im Auto-Modus 2026-12-18, Issue #3908)
- **Datum:** 2026-12-18
- **Bezug:** GitHub-Issue #3908 (PO-Entscheidung 2026-12-17 in #3903), Spec `docs/specs/modules/ausblick_blitzpotenzial_icon_eu.md`. **Ergänzt** [ADR-0141](0141-modellende-ist-kein-ausfall.md) (Modellende ist kein Ausfall), [ADR-0065](0065-lpi-leiter-folgt-liefernder-quelle.md) (Leiter folgt der liefernden Quelle) und [ADR-0140](0140-gewitterquelle-totalausfall-erkennen.md) (Lücke nur bei Fehler oder Budget-Ende). [ADR-0047](0047-gewitter-vertretung-zwischen-direktquellen.md) bleibt für echte Ausfälle. Kippt keine Entscheidung.

## Kontext

Das Blitzpotenzial der Gewitterquellen endete je Abruf nach 24 Stunden (Orte-Reihe über 96 h) bzw. an der Laufreichweite der Primärquelle (ICON-D2 und AROME bis +48/+51, Trip-Etappen ab etwa +44 h). Dahinter beruhte die Gewitterstufe der Ausblickstage 2 und 3 nur noch auf Wettercode und CAPE. ICON-EU veröffentlicht `LPI_CON_MAX` in den Hauptläufen 00/06/12/18 bis +120 h: stündlich bis +48, danach als Fenstermaximum im 3-h-Raster bis +78 und im 6-h-Raster bis +120.

## Entscheidung

1. **Reichweite der Primärquelle ist kein Ausfall.** Der gemeinsame Gewitter-Anschluss verlängert das Blitzpotenzial hinter der letzten Stunde mit Leitfeld-Wert (0,0 zählt) oder `thunder_gap` still aus ICON-EU. Lücken mitten in der Reihe bleiben unberührt. Hat die Primärquelle nichts geliefert, ist die ganze Reihe Schwanz.
2. **Kein Hinweis, keine Ausweich-Markierung.** Die Herkunft steht je Stunde in `ForecastMeta.extension_lpi_hours`, nie in `fallback_*`. Bei `thunder_unavailable` (Totalausfall) wird nicht verlängert; dort arbeitet die Vertretung nach ADR-0047.
3. **Die LPI-Leiter folgt der Stunde:** verlängerte Stunden nutzen die Leiter der Verlängerungsquelle (EU_REST), alle übrigen die der Reihe, auch in DE- und FR-Reihen.
4. **Abruf:** nur `lpi_con_max`, jüngster Hauptlauf ≤ jetzt − 6 h, bei 404 vor dem ersten Erfolg der vorige Hauptlauf; Zwischenläufe nie. Die Datei je Ziel-Zeitschritt ist das nächste Vielfache des Rasters (≤ 48 stündlich, bis 78 je 3 h, bis 120 je 6 h); ihr Fensterwert gilt für jede Stunde ihres Fensters. Jenseits +120 ist Reichweite, keine Lücke.
5. **Eigenes Budget** von 40 s, getrennt von den Primärbudgets. Budget-Ende und Abruffehler treffen nur die betroffenen hinteren Stunden und werden `thunder_gap` (ADR-0140).
6. **Quellenname über die Zuständigkeitstabelle** (`thunder_verlaengerung_for`), nie im Anschluss. Für `eu_direct`-Reihen öffnet die Verlängerung die eigene Reichweite über denselben Abrufweg.

## Verworfene Alternativen

- **`eu_direct` als additive Zusatzquelle** — überschreibt Primärwerte und kennt keine Herkunft je Stunde.
- **ICON-D2 und AROME über 24 h öffnen** — sprengt die hergeleiteten Budgets und die Laufreichweite bleibt bei +48/+51; als Folge-Issue möglich, die Verlängerung bliebe dahinter als Anschluss.

## Konsequenzen

- **Positiv:** Alle drei Ausblickstage in Orte und Trip beruhen auf Blitzpotenzial, in allen vier Kanälen gleich.
- **Negativ / Preis:** Rund 37 zusätzliche Dateiabrufe je Ort (Orte 96 h). Ab +49 kann der Stundenwert ein Gewitter bis zu einem Fenster zu früh zeigen, nie zu niedrig; das Tagesmaximum bleibt korrekt. Einmaliger Stufensprung auf Tag 2/3 beim Ausrollen.
- **Folgepflichten:** Eine neue Direktquelle bekommt ihren Eintrag in `_VERLAENGERUNG` (`src/providers/thunder_routing.py`). Eine Kennzeichnung der Verlängerung in der Nachricht braucht ein neues ADR.
  *Stand: Dauerregel — gilt bei jeder Änderung der Gewitter-Zuständigkeit.*
