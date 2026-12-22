# ADR-0074: Auffrischraster für den MeteoAlarm-Feed Deutschland — 30 Minuten, Bandbreite bewusst getragen

- **Status:** Akzeptiert — **für Deutschland abgelöst durch [ADR-0137](0137-de-warnungen-direkt-vom-dwd.md)** (2026-12-13, #3842: DE-Warnungen kommen direkt vom DWD, der MeteoAlarm-Feed Deutschland wird nicht mehr abgerufen; das Raster gilt für DE nicht mehr, übrige Aussagen bleiben als Historie)
- **Datum:** 2026-09-19
- **Bezug:** GitHub-Issue #1681, Spec `docs/specs/modules/feat_1681_meteoalarm_de.md`; konkretisiert ADR-0039

## Kontext

ADR-0039 stellt amtliche Warnungen auf den kontingentfreien MeteoAlarm-Feed um und nennt als Preis,
dass jeder Abruf die vollständige Landesdatei ohne Kompression und ohne Änderungskennung liefert:
„Für weitere Länder ist deshalb ein eigenes Auffrischraster vorzusehen." Deutschland ist das dritte
Land. Gemessen am 2026-09-19: 5,5 MB je Abruf (254 Warnungen × 8 Sprachen), Server liefert trotz
`Accept-Encoding: gzip` unkomprimiert, kein ETag/Last-Modified, Abrufdauer 1,5–2,0 s.

## Entscheidung

Deutschland erhält einen eigenen Cache-Eintrag im Feed-Cache (Schlüssel = Ländercode `DE`) mit
demselben Raster wie Italien und Österreich: **1800 s nach Erfolg, 60 s nach Fehlschlag**. Der
Abruf-Timeout bleibt 15 s (für DE seit 2026-12-12 überholt, s. Nachtrag unten). Die daraus folgende Datenmenge von rund 240 MB pro Tag und Umgebung wird
bewusst getragen.

## Verworfene Alternativen

- **Gröberes Raster (45–60 min) nur für DE** — spart Bandbreite, die auf dem Server nichts Messbares
  kostet, und bezahlt dafür mit bis zu einer Stunde alten amtlichen Unwetterwarnungen, die auf allen
  vier Alarmkanälen ausgeliefert werden. Falsche Richtung für ein Sicherheitssignal.
- **Bedingter Abruf / Delta-Erkennung** — der Feed-Server bietet weder ETag noch Last-Modified;
  nicht umsetzbar.
- **MQTT-Push statt Voll-Abruf** — bleibt laut ADR-0039 eine spätere Ergänzung, braucht weiterhin
  den Feed als Bestandsquelle.

## Konsequenzen

- **Positiv:** Deutsche Warnungen sind so aktuell wie italienische und österreichische; kein
  länderspezifischer Sonderweg im Cache.
- **Negativ / Preis:** ca. 240 MB/Tag zusätzlicher eingehender Datenverkehr je Umgebung, ~0,06 s
  Parse-Zeit je Abruf.
- **Folgepflichten:** Wächst der DE-Feed (Unwetterlage, mehr Warnungen) so, dass ein Abruf die Hälfte
  des 15-s-Timeouts erreicht, ist das Raster neu abzuwägen — ein Timeout erzeugt „nicht abrufbar"
  und darf nicht zum Normalfall werden. Jedes weitere Land braucht dieselbe Abwägung mit eigener
  Messung.
  *Stand: Dauerregel — gilt bei jeder künftigen Änderung, kein offener Auftrag.*

## Lizenz-Prüfergebnis zur Feed-TTL (Nachtrag 2026-10-27, Issue #2266)

Offener Prüfpunkt: Verträgt sich die Feed-TTL von 30 Minuten mit der EUMETNET-Weitergabe-Auflage
für MeteoAlarm-Daten (kolportiert als „5–10 min Verzug“)?

- **Keine Primärquelle:** Im Repo liegt keine Primärquelle für die EUMETNET-Auflage vor; auch die
  Recherche lieferte nur die Aussage „Verzug gegenüber meteoalarm.eu möglich“, ohne Minutenangabe.
  Die Auflage gilt daher als nicht abschließend verifiziert.
- **Richtung der Auflage:** Soweit bekannt verlangt die Auflage einen Mindest-Verzug gegenüber der
  Originalveröffentlichung. Ein Cache von 30 Minuten erfüllt einen solchen Mindest-Verzug (er liefert
  mehr Verzug, nicht weniger); eine Obergrenze für den Verzug ist nicht belegt.
- **Ergebnis:** Die TTL von 1800 s (`WARN_SUCCESS_TTL`) bleibt unverändert, ebenso das
  Auffrischraster dieses ADR. Eine Änderung ohne Beleg würde ein neues ADR erfordern.
  Wiedervorlage nur, wenn eine Primärquelle mit konkreter Auflage auftaucht.

## Nachtrag Abruf-Frist DE (2026-12-12, Issue #3833)

- Der DE-Feed wiegt inzwischen ca. 12 MB ohne Kompression; die Antwort kommt auf dem Server nach
  8 bis 35 s. Die 15-s-Frist riss deshalb mit `ReadTimeout`, deutsche Warnungen fehlten, und der
  Wetterquellen-Wächter meldete falsch „DOWN“.
- **Abgelöst für DE:** Der Feed Deutschland bekommt eine eigene Frist (connect 5 s, read 50 s,
  write 10 s, pool 5 s). Alle anderen Länder bleiben bei 15 s.
- **Unverändert:** Raster 1800 s / 60 s, Cache-Schlüssel `DE`, die Bandbreiten-Entscheidung.
- **Folgepflicht berührt:** Mit 8 bis 35 s liegt der Abruf über der halben Frist (bei 50 s Lesefrist
  25 s). Die Neuabwägung des Rasters auf Basis einer Woche Betriebsmessung ist Issue #3836.
