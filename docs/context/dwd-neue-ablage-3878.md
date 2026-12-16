# Kontext: Umstieg auf die neue DWD-Ablage (#3878)

## Request Summary
Der DWD hat `weather/nwp/icon-*/grib/` zum 30.11.2026 abgeschaltet. `de_direct` (ICON-D2: Gewittersignale + Grundvorhersage im Open-Meteo-Totalausfall) und `eu_direct` (ICON-EU: Gewittersignale) erhalten nur noch 404. Beide müssen aus `weather/nwp/v1/m/…` lesen.

Quelle: [DWD-Neuigkeiten 02.09.2026](https://www.dwd.de/DE/leistungen/opendata/neuigkeiten/opendata_september2026_1.html) (Abschaltung, nur noch Dreiecksgitter, GRIB-interne CCSDS-Kompression statt bzip2).

## Gemessen am 16.12.2026 (05:30–05:50 UTC, echter Dienst)

| Frage | Befund |
|---|---|
| Adresse | `<base>v1/m/icon-d2\|icon-eu/p/<PARAM>/r/<JJJJ-MM-TT>T<HH>%3A00/s/PT<HHH>H00M.grib2`, Stunden dreistellig, PARAM groß. Alle 13 D2- und 4 EU-Größen vorhanden (200) |
| Läufe | 8 (24 h), alle 3 h. D2 nach 43–66 min vollständig bis +48, EU nach 2:39–3:11 h. Bisherige Sicherheitsabstände (3 h / 6 h) passen |
| Zeitschritte | D2 0..48 stündlich (manche zusätzlich viertelstündlich), EU stündlich bis über +48 |
| Format | GRIB2, Gitter-Template 3.101 (unstrukturiert), Daten-Template 5.42 (CCSDS) |
| GDAL/rasterio | Datei so **nicht lesbar** („no raster dataset was successfully identified“). Ursache ist allein die Gitterbeschreibung: ersetzt man Abschnitt 3 im Speicher durch ein formales 1×N-Gitter (Template 3.0), liest das vorhandene GDAL 3.12 alle 28 Proben korrekt, CCSDS inklusive. **Keine neue Abhängigkeit** |
| Zellen | D2 542.040 (Gitter 47), EU 768.608 (Gitter 62) |
| Koordinaten | `CLAT`/`CLON` je Lauf am selben Ort, Schritt `PT000H00M`, 0,6–0,8 MB je Datei |
| Gitterkennung | Abschnitt 3 trägt Gitternummer + UUID; Daten und CLAT/CLON haben dieselbe |
| Punkt→Zelle | nächste Zellmitte über alle Zellen: 1 ms (D2), 3,5 ms (EU); größter Abstand im Gebiet 1,7 km bzw. 5,7 km |
| Auflösung EU | Zellabstand entspricht weiter ~6,5 km, LPI-Schwellen bleiben gültig |
| Fehlwert | D2: Bitmap, GDAL meldet nodata 9999 (16.968 Randzellen). EU: kein Fehlwert. `CIN_ML` in beiden weiter −999,9 |
| Kumulation | `GRAU_GSP`, `TOT_PREC` weiter seit Laufbeginn kumuliert; `LPI_CON_MAX` weiter 60-min-Maximum (GRIB-Kopf) |
| Zeit | D2 9×24 Dateien 1,8 s / 92 MB, EU 4×24 1,0 s / 58 MB; Lesen ~20 ms je Datei (früher ~59 ms) |
| Speicher | Koordinaten beider Gitter 10,5 MB (float32); Messprozess insgesamt 167 MB Spitze. Server: 3,7 GB verfügbar |

Plausibilität T_2M +12 h gegen Open-Meteo (gleiches Modell): Zugspitze D2 5,5/5,5 · Brocken 2,8/2,8 · Berlin 9,4/9,6 · Innsbruck 7,9/7,3 · München 6,5/8,1 (andere Zelle); EU Calvi 16,3/16,3 · Ajaccio 15,8/16,0 · Mallorca 16,2/16,2 · Moskau −7,8/−7,8.

## Betroffene Dateien
- `src/providers/dwd.py`: `BASE_URL`, `PRODUKTIV_BASE_URL`, `_build_url`, `_read_point_value`, `_RasterWindow`, `_decode_window`, `_fetch_series`, `_thunder_lade`
- `src/providers/dwd_eu.py`: `BASE_URL`, `_build_url`, `_read_point_value`, `_thunder_point`
- `src/services/trip_report_scheduler.py:2742` liest `BASE_URL`/`PRODUKTIV_BASE_URL` (Test-Naht, unverändert gültig, wenn die Namen bleiben)
- Tests: rund 15 Dateien mit lokalem Server oder MockTransport, die das alte Dateinamenschema auswerten; 22 echte Aufzeichnungen unter `tests/fixtures/dwd/` im alten Format; zwei Live-Tests
- Doku: `docs/reference/decision_matrix.md:85`, `docs/specs/modules/provider_dwd.md`, neues ADR

## Analyse
Reine Adressänderung reicht nicht: Gitterbeschreibung und Punktzuordnung ändern sich.

**Weg A (gewählt):** gemeinsamer Baustein `src/providers/dwd_icon_gitter.py` für beide Provider: Adresse bauen, Abschnitt 3 umschreiben, mit vorhandenem GDAL lesen, Koordinaten je Gitterkennung im Prozess halten, nächste Zelle mit Höchstabstand. Punkt-Fenster-Cache bleibt, hält aber Zellnummern statt Pixelrechtecken.

**Alternativen, verworfen:**
- B: `eccodes` als neue Abhängigkeit. Liest das Format nativ, bringt aber rund 40 MB Binärpaket und eine zweite GRIB-Bibliothek; würde die Linie „rasterio reicht“ (#1143/#1144) kippen.
- C: Blitzpotenzial über Open-Meteo. Nimmt dem Direktweg seinen Zweck (Unabhängigkeit von Open-Meteo, ADR-0047) und liefert SDI/UH/Graupel nicht vollständig.
- D: Koordinaten ins Repo legen. Veraltet still bei einer Gitteränderung des DWD (zuletzt für ICON-EU am 06.10.2026 angekündigt); über die Gitterkennung laden fängt das ab.

**Randbehandlung:** bisher klemmte `dwd.py` auf den Rand des Rechtecks, wo fast überall der Fehlwert stand. Künftig gilt bei beiden: nächste Zelle weiter als der Höchstabstand (D2 3 km, EU 9 km) → `None`.

**Risiken:** (1) Fällt CLAT/CLON aus, fehlen alle Werte dieses Anbieters; liegt am selben Ort wie die Daten, Fehler werden nicht gemerkt, sondern neu versucht. (2) Gleichzeitiges Erstladen aus mehreren Threads → eine Sperre je Gitter. (3) Totalausfall-Erkennung bleibt unverändert, gehört #3879.

**Teststrategie:** Die alten echten Aufzeichnungen (Gewitterlagen August 2026) bleiben wertvoll. Ein Test-Helfer gibt ihnen den neuen Rahmen (Abschnitt 3 → Template 3.101, Datenteil unverändert, CLAT/CLON aus den Pixelmitten) und beantwortet das neue Adressschema. Dazu kommen echte Aufzeichnungen der neuen Ablage (CLAT, CLON, je eine Größe pro Modell).

## Erprobter Lesecode (Machbarkeitsprobe, 28 echte Dateien gelesen)

```python
import struct,sys,time,numpy as np
from rasterio.io import MemoryFile
def sections(d):
    p=16
    while d[p:p+4]!=b'7777':
        l=struct.unpack('>I',d[p:p+4])[0]; yield d[p+4],d[p:p+l]; p+=l
def rewrite(d):
    out=b''
    for n,s in sections(d):
        if n==3:
            N=struct.unpack('>I',s[6:10])[0]
            body=struct.pack('>BBIBBH',3,0,N,0,0,0)
            body+=struct.pack('>BBIBIBI',6,0,0,0,0,0,0)
            body+=struct.pack('>IIII',N,1,0,0)
            # la1 lo1 resflag la2 lo2 di dj scan
            body+=struct.pack('>IIBIIIIB',0,0,0x30,0,(N-1)*100,100,100,0x40)
            s=struct.pack('>I',len(body)+4)+body
            assert len(s)==72,len(s)
        out+=s
    out+=b'7777'
    return d[:8]+struct.pack('>Q',len(out)+16)+out
def read(f):
    d=open(f,'rb').read(); t=time.time()
    with MemoryFile(rewrite(d),ext='grib2') as m, m.open() as ds:
        a=ds.read(1); return a,ds.nodata,ds.tags(1),time.time()-t
if __name__=='__main__':
    for f in sys.argv[2:]:
        try:
            a,nd,tags,t=read(sys.argv[1]+f+'.grib2'); v=a[a!=nd] if nd is not None else a
            print(f,a.shape,a.dtype,'nodata',nd,(a==nd).sum() if nd is not None else '', 'min/max',v.min() if v.size else None,v.max() if v.size else None,tags.get('GRIB_UNIT'),tags.get('GRIB_ELEMENT'),tags.get('GRIB_PDS_PDTN'),f'{t*1000:.0f}ms')
        except Exception as e: print(f,type(e).__name__,e)
```

## Analysis

- **Typ:** Fehler (fremder Dienst hat die Ablage abgeschaltet), Ursache belegt: beide `BASE_URL` zeigen auf gelöschte Verzeichnisse, dazu neues Gitter und Format.
- **Umfang:** neu `src/providers/dwd_icon_gitter.py` (~130 Zeilen), `dwd.py` (~±80), `dwd_eu.py` (~±40); Tests und Aufzeichnungen zusätzlich. Innerhalb der Grenze von 250 Zeilen App-Code.
- **Risiko:** mittel. Alle Werte hängen jetzt an der richtigen Zellzuordnung; abgesichert durch echte Aufzeichnungen und Vergleich gegen eine zweite Quelle.
- **Empfehlung:** Weg A. Alternativen B–D siehe oben.
- **Koordinatenfehler** zählen als fehlgeschlagener Abruf, nicht als „kein Gewitter“; Ergebnis wird nicht gemerkt.
- **Offene Produktfragen:** keine.

### Auftrag der Leitung (gilt bis zum Ende)
- Fertig erst, wenn auf Prod nachgewiesen. #3877 (läuft parallel) und #3879 (folgt, Totalausfall-Erkennung) nicht anfassen. Nur dieser Worktree, Server-Checkout nicht anfassen. Keine neue Abhängigkeit.
- Nach Abschluss Ergebnis per `herdr agent prompt` an die Leitung wAQ (Agent `gzleitung`) melden, dann eigenen Bereich zeitversetzt schließen.

### Aus dem Code gelesene Hinweise für die Spec
- Koordinaten in `_thunder_lade` erst nach dem Datenabruf laden (Gitterkennung steht in Abschnitt 3 der Daten), mit derselben Frist `deadline_at` und eigenem Ausnahmetyp: ein 404 auf CLAT/CLON darf nicht als „Lauf fehlt“ gelten.
- Nächste Zelle je (Gitter, Ort) merken, sonst kostet jede der ~415 URLs je Segment 1–3,5 ms.
- `_PointWindowCache`: Obergrenzen (URLs, Ausschnitte, Gesamtspeicher < 40 MB) bleiben; Duplikaterkennung hängt heute an `row0/col0` und braucht Ersatz.
- Alte Aufzeichnungen: GDAL dreht Zeilen bei Süd-Nord-Abtastung; Koordinaten im Test-Helfer in Rohreihenfolge der Datei bauen.
- Egress-Freigabe für `opendata.dwd.de` gilt weiter. Modul-Docstrings, `provider_dwd.md` und `decision_matrix.md` nennen das alte Schema.

## Stand Phase 5 (TDD RED, 16.12.2026)

Echte Aufzeichnungen der neuen Ablage, Lauf 2026-12-16T00Z: `tests/fixtures/dwd/neu_icon_{d2,eu}_{clat,clon}_2026121600.grib2`, `neu_icon_d2_t_2m_2026121600_012.grib2`, `neu_icon_eu_cape_ml_2026121600_012.grib2`.

Unabhängig bestimmte nächste Zellen (alle Nachbarn tragen andere Werte):

| Modell | Ort | Zelle | Abstand | Wert |
|---|---|---|---|---|
| D2 T_2M | Innsbruck 47,27/11,39 | 477378 | 1,02 km | 7,8988 |
| D2 T_2M | Zugspitze 47,421/10,985 | 405121 | 0,38 km | 5,4847 |
| D2 T_2M | Brocken 51,8/10,617 | 180327 | 0,77 km | 2,7611 |
| EU CAPE_ML | Mallorca 39,7/2,9 | 502983 | 2,81 km | 0,34375 |
| EU CAPE_ML | Neapel 40,6/13,9 | 542744 | 3,56 km | 0,1328 |
| EU CAPE_ML | Kreta 35,2/24,9 | 637069 | 1,02 km | 2,1484 |

Alte Aufzeichnungen: Gitter-Template 3.0, Abtastung 0x40 (Süd nach Nord), D2 Daten-Template 5.0 mit Bitmap, EU 5.42 ohne Bitmap.

Innere Namen, auf die sich Tests und Umsetzung stützen: `dwd_icon_gitter.baue_url(basis, lauf, offset, param)`, `KoordinatenFehler`, `lies_datei(roh)` → `.werte` (float64, 1-D), `.fehlwert`, `.kennung`; `naechste_zelle(gitter, lat, lon, max_km)`; in `dwd.py` bleiben `_build_url`, `_PointWindowCache`, `_RASTER_CACHE`, `_decode_window(roh, lat, lon, gitter_laden)`, `_read_point_value(roh, lat, lon, param, gitter_laden)` mit `gitter_laden(kennung, zellzahl) → Gitter`.

## Übergabe an Phase 6 (16.12.2026)

- RED steht: 185 rot, 233 grün (21 Testdateien, `-m "live or not live"`, weil vier lokale Dateien modulweit `live` markiert sind). Die roten Gründe sind gesichtet: alte Adresse, altes Format, fehlender Baustein.
- Wegwerf-Umsetzung des Teilagenten, mit der alle 418 Tests (in Teilläufen) und die Live-Tests grün waren: `/tmp/claude-1000/s/038694616440/scratchpad/wt/src/providers/` (`dwd_icon_gitter.py`, `dwd.py`, `dwd_eu.py`). Nur Ausgangspunkt: gegen Spec, Zeilengrenze (≤ 250 App-Code) und Docstrings prüfen, nicht blind übernehmen. `mut*`/`base` daneben sind verfälschte bzw. alte Stände.
- Schnittstellen aus den Tests: `lade_gitter(kennung, zellzahl, hole, <Frist optional>)` mit `hole("clat"|"clon")` → Bytes (wer auf die Gittersperre wartet, hält seine eigene Frist ein); Fenster ist eine dataclass mit `.array` (float64, 1-D) und `.zellen` (je Mittelzelle geteilt, dasselbe Objekt), `contains`, `value_at`; `_read_point_value(roh, lat, lon, param, gitter_laden)` in beiden Providern; Warnung bei Koordinatenfehler in `eu_direct` auf Logger `dwd_eu`.
- Nicht durch Tests bewacht: die Begrenzung des Merkers „nächste Zelle je Ort“ (Auftrag an die Gegenprüfung).
- Geprüft: Die neuen Dateien aller 13 D2-Größen enthalten genau eine GRIB-Nachricht (Schritte 0 und 12); die alten teils vier.
- Geänderte Testaussage: Dauerhafter Serverfehler in `de_direct` erwartet `ThunderSourceUnavailableError` (seit #1492 vereinbart; der alte Test war schon vorher rot).
- Hinweis der Leitung wAQ: bis 08:15 Uhr MEZ kein Volllauf und keine großen parallelen Testläufe auf dem Server (#3877 misst unter Last); einzelne Testdateien nacheinander sind in Ordnung.

## Übergabe an Phase 7 (16.12.2026, 11:10 MEZ)

- Umsetzung, zwei Adversary-Runden (VERIFIED) und Volllauf (30.955 grün, `qa_gate.py --run` rc=0) sind fertig, Commit e4c96c16b; origin/main samt #3880 ist enthalten. Nicht neu implementieren, keinen weiteren lokalen Volllauf starten: #3877 ist auf dem Server dran (Absprache der Leitung wAQ).
- Einziges Hindernis für Phase 7: Das PO-Briefing gilt als veraltet. Nach dem Briefing wurden in der Spec nur drei Markierungen geändert (status approved, Haken bei Approved, Label „AC-11 (nachgelagert)“), kein Kriterium. Weg: po-briefer-Agent, `workflow.py set-briefing docs/briefings/dwd-neue-ablage-3878.md`, dann `phase phase7_validate` und /60-validate.
- Offen: Pull Request, Deploy, AC-11 auf Staging und Prod, Nachweis im Issue.
- Bewusst offen: F-A2 (verdrängtes Gitter bleibt im Speicher, LOW). Hinweis für #3879 steht dort als Kommentar.
