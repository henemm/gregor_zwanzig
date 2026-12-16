# ADR-0138: DWD-Direktabruf liest die neue DWD-Ablage im Dreiecksgitter

- **Status:** Akzeptiert (Tech-Lead-Entscheidung 2026-12-16 im Auftrag von Issue #3878)
- **Datum:** 2026-12-16
- **Bezug:** GitHub-Issue #3878, Spec `docs/specs/modules/fix_3878_dwd_neue_ablage.md`, Kontext `docs/context/dwd-neue-ablage-3878.md` (Messwerte, verworfene Alternativen B–D). **Bestätigt, nicht abgelöst:** [ADR-0047](0047-gewitter-vertretung-zwischen-direktquellen.md) (Direktweg als Unabhängigkeit von Open-Meteo). Berührt [ADR-0018](0018-provider-fallback-ohne-kaschieren.md) (Nicht-Kaschieren: ein Koordinatenfehler bleibt als gescheiterter Abruf sichtbar).

## Kontext

Der DWD hat die Ablage `weather/nwp/icon-*/grib/` zum 30.11.2026 abgeschaltet (DWD-Neuigkeiten vom 02.09.2026). Seitdem bekommen `de_direct` (ICON-D2) und `eu_direct` (ICON-EU) nur noch 404. Betroffen sind die Gewittersignale beider Provider und die Notfall-Grundvorhersage von `de_direct`, die bei einem Open-Meteo-Totalausfall greift.

Die neue Ablage `weather/nwp/v1/m/…` liefert nur das Dreiecksgitter: Gitter-Template 3.101 (unstrukturiert), Daten-Template 5.42 (GRIB-interne CCSDS-Kompression statt bzip2). Gemessen am 16.12.2026: GDAL/rasterio kann die Datei nicht öffnen, weil allein die Gitterbeschreibung fehlt. Die Zellen liegen als D2 542.040 (Gitternummer 47) und EU 768.608 (Gitternummer 62) vor. Die Zellkoordinaten kommen als eigene Dateien `CLAT` und `CLON` je Lauf. Eine neue Abhängigkeit war bisher ausgeschlossen (Linie „rasterio reicht“, #1143/#1144).

## Entscheidung

1. **GRIB-Lesen mit vorhandenem GDAL:** Abschnitt 3 der GRIB-Datei wird im Speicher durch ein formales 1×N-Gitter (Template 3.0) ersetzt. Danach liest GDAL 3.12 die Datei inklusive CCSDS. Kein bz2 mehr.
2. **Gemeinsamer Baustein `src/providers/dwd_icon_gitter.py`** für beide Provider: Adresse bauen, Zellkoordinaten laden, nächste Zelle bestimmen.
3. **Koordinaten je Gitterkennung:** `CLAT`/`CLON` desselben Laufs (Schritt `PT000H00M`). Schlüssel ist die Gitterkennung aus Gitternummer und UUID im ursprünglichen Abschnitt 3, nicht Lauf oder Modellname. Im Prozess liegen höchstens vier Gitter (LRU); geladen wird je Gitter unter einer Sperre.
4. **Nächste Zelle:** kleinster Abstand über alle Zellen, Längengrad mit cos(Breite) gewichtet, Längen-Umlauf beachtet. Höchstabstand D2 3 km, EU 9 km; darüber gibt es keinen Wert (`None`). Das ersetzt das bisherige Klemmen auf den Rand in `dwd.py`. Das Ergebnis je (Gitter, Ort) wird gemerkt, begrenzt.
5. **Koordinatenfehler** (404 auf CLAT/CLON, Störung, falsche Gitterkennung, falsche Zellzahl) lösen einen eigenen Ausnahmetyp aus, kein `httpx.HTTPStatusError`. Der Abruf gilt als gescheitert: kein Rückfall auf ältere Läufe, kein Wert, nichts gemerkt, der nächste Abruf versucht es neu. `de_direct` zählt das als `fehlgeschlagen`; `fetch_forecast` wirft `ProviderRequestError`; `eu_direct` gibt `None` mit Warnung zurück.

Die Vertretungstabelle nach ADR-0047 (`de_direct → eu_direct` bei Verbindungsfehlern) bleibt unverändert.

## Verworfene Alternativen

- **`eccodes` als neue Abhängigkeit** — liest das Format nativ, bringt aber rund 40 MB Binärpaket und eine zweite GRIB-Bibliothek. Das würde die Linie „rasterio reicht“ (#1143/#1144) kippen.
- **Blitzpotenzial über Open-Meteo** — nimmt dem Direktweg seinen Zweck (Unabhängigkeit von Open-Meteo, ADR-0047) und liefert SDI, UH und Graupel nicht vollständig.
- **Koordinaten fest ins Repo einchecken** — veralten still, sobald der DWD das Gitter ändert (für ICON-EU zuletzt am 06.10.2026 angekündigt). Das Laden über die Gitterkennung fängt das ab.

## Konsequenzen

- **Positiv:** Gewittersignale (`de_direct` 9 Größen, `eu_direct` 4 Größen) und die Notfall-Grundvorhersage kommen wieder aus der amtlichen DWD-Ablage. Keine neue Abhängigkeit. Eine Gitteränderung wird über die Gitterkennung erkannt. Ein Ort außerhalb des Gebiets liefert keinen Randwert mehr, sondern `None`. Lesen einer Datei dauert gemessen ~20 ms (früher ~59 ms).
- **Negativ / Preis:** Die Zellkoordinaten belegen rund 10,5 MB im Prozess (beide Gitter, float32), und je Gitter und Prozess kommt ein zusätzlicher Abruf dazu. Fallen `CLAT`/`CLON` aus, fehlen alle Werte dieses Anbieters bis zur Erholung, weil es keinen Rückfall gibt. Die Umschreibung von Abschnitt 3 ist eine gezielte Eingriffsstelle am GRIB-Format und hängt am Verhalten von GDAL für Template 3.0 mit CCSDS-Daten.
- **Folgepflichten:** Gitteränderungen des DWD werden über die Gitterkennung erkannt; ein unerwartetes Template oder Gitter ist ein Parsing-Fehler und nie ein Wert. Die Totalausfall-Erkennung für Gewitterwerte gehört zu #3879. Der Prod-Nachweis (keine 404 auf Modelldaten im Prod-Log) ist offen in #3878.
  *Stand: offen — #3878 (Prod-Nachweis), #3879 (Totalausfall-Erkennung).*
