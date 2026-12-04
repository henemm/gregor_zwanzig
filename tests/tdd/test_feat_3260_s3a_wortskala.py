"""#3260 Schritt 3, Scheibe A: eine Wortskala je Groesse (AC-3.5, E1/T2).

SPEC: docs/specs/modules/feat_3260_s3a_wortskala.md (AC-1..AC-9), ADR-0127.

Kern-Schicht ohne Netz und ohne ``Mock()``/``patch()``:

* Trip-Mail ueber den ECHTEN ``TripReportFormatter().format_email(...)``: die
  Kurz-Zusammenfassung (Zeile ``E1: ...`` im Nur-Text, gebaut vom echten
  ``CompactSummaryFormatter``) und die Nur-Text-Stundentabelle (Zellen ueber
  ``email/helpers.fmt_val``, Einfach-Modus) stammen aus EINEM Aufruf; dieselbe
  Rueckgabe traegt die Telegram-Bubbles (Sicht-Fusszeile ``_tg_day_footer``).
* Tabellenwoerter an den Grenzen (AC-5) ueber die EINE Darstellung
  ``output.metric_format.darstellung`` (Stelle E-Mail, Text, Einfach), die
  auch Ausblick und Stundentabelle speist.
* Ratsche (AC-8) ueber den echten Scanner ``tests.helpers.katalog_verarbeitung_scan``;
  die Mutations-Gegenprobe arbeitet auf einer KOPIE der Quelle in ``tmp_path``
  (String-Ersetzung, nie ``git checkout/stash/reset``).

Alle Soll-Werte (Woerter, Grenzen, heutige Ausnahmezahlen) stehen von Hand im
Test und werden nicht aus Katalog oder Renderer importiert.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Optional
from zoneinfo import ZoneInfo

import pytest

from app.models import (
    ForecastDataPoint, ForecastMeta, GPXPoint, MetricConfig, NormalizedTimeseries,
    Provider, SegmentWeatherData, SegmentWeatherSummary, ThunderLevel, TripSegment,
    UnifiedWeatherDisplayConfig,
)

TZ = ZoneInfo("UTC")
STAGE = "E1"
#: Stunde mit dem stärksten Wind (alle anderen Stunden 5 km/h).
SPITZE = 10
#: Metriken der Testabos, alle auf Einfach (Wortstufen in der Textmail).
IDS = ("temperature", "wind", "precipitation", "visibility")


# ---------------------------------------------------------------------------
# Bausteine
# ---------------------------------------------------------------------------

def _segment(wind: float, *, regen: Optional[dict[int, float]] = None,
             sicht: Optional[int] = None) -> SegmentWeatherData:
    """Etappe 08-12 UTC; Wind ``wind`` km/h um 10 Uhr, sonst 5 km/h;
    ``regen``: Stunde -> mm/h; ``sicht``: Tagesminimum der Sicht (m)."""
    regen = regen or {}
    seg = TripSegment(
        segment_id=1,
        start_point=GPXPoint(lat=47.0, lon=11.0, elevation_m=1500),
        end_point=GPXPoint(lat=47.1, lon=11.1, elevation_m=1800),
        start_time=datetime(2026, 8, 29, 8, 0, tzinfo=timezone.utc),
        end_time=datetime(2026, 8, 29, 12, 0, tzinfo=timezone.utc),
        duration_hours=4.0, distance_km=5.0, ascent_m=300, descent_m=0,
    )
    daten = []
    for h in range(24):
        w = wind if h == SPITZE else 5.0
        daten.append(ForecastDataPoint(
            ts=datetime(2026, 8, 29, h, 0, tzinfo=timezone.utc), t2m_c=12.0,
            wind10m_kmh=w, gust_kmh=w + 2.0, precip_1h_mm=regen.get(h, 0.0),
            cloud_total_pct=50, thunder_level=ThunderLevel.NONE, wind_chill_c=10.0,
            visibility_m=sicht,
        ))
    meta = ForecastMeta(provider=Provider.OPENMETEO, model="test",
                        run=datetime(2026, 8, 29, 0, 0, tzinfo=timezone.utc),
                        grid_res_km=2.5, interp="point_grid")
    return SegmentWeatherData(
        segment=seg, timeseries=NormalizedTimeseries(data=daten, meta=meta),
        aggregated=SegmentWeatherSummary(
            temp_min_c=12.0, temp_max_c=12.0, wind_max_kmh=wind, gust_max_kmh=wind + 2.0,
            precip_sum_mm=sum(regen.values()), visibility_min_m=sicht,
        ),
        fetched_at=datetime(2026, 8, 29, 6, 0, tzinfo=timezone.utc), provider="test",
    )


def _abo(preset_name: Optional[str] = None) -> UnifiedWeatherDisplayConfig:
    return UnifiedWeatherDisplayConfig(
        trip_id="s3a", preset_name=preset_name,
        metrics=[MetricConfig(metric_id=i, enabled=True, use_friendly_format=True) for i in IDS],
    )


def _bericht(seg: SegmentWeatherData, lang: str = "de", abo=None):
    from output.renderers.trip_report import TripReportFormatter

    return TripReportFormatter().format_email(
        [seg], "Wortskala", "morning", display_config=abo or _abo(),
        stage_name=STAGE, tz=TZ, lang=lang,
    )


def zusammenfassung(plain: str) -> str:
    """Die Kurz-Zusammenfassung der Nur-Text-Mail (``E1: ...``)."""
    zeilen = [z for z in plain.splitlines() if z.startswith(f"{STAGE}: ")]
    assert len(zeilen) == 1, f"Vorbedingung: genau eine Zusammenfassung:\n{plain}"
    return zeilen[0]


def phrase_in(satz: str, phrase: str) -> bool:
    """``phrase`` als eigener Teil der Zusammenfassung (nach ``:`` oder ``,``),
    damit „starker Wind“ nicht in „sehr starker Wind“ mitgezählt wird."""
    return re.search(rf"[:,] {re.escape(phrase)}", satz) is not None


def tabellenzelle(plain: str, stunde: int, spalte: str = "Wind") -> str:
    """Zelle der Nur-Text-Stundentabelle (Spalten durch >=2 Leerzeichen)."""
    kopf: Optional[list[str]] = None
    for zeile in plain.splitlines():
        teile = re.split(r"\s{2,}", zeile.strip())
        if teile and teile[0] in ("Zeit", "Time"):
            kopf = teile
            continue
        if kopf and teile and teile[0] == f"{stunde:02d}":
            assert spalte in kopf, f"Spalte {spalte!r} fehlt: {kopf}"
            return teile[kopf.index(spalte)]
    raise AssertionError(f"Stunde {stunde:02d} nicht in der Nur-Text-Tabelle:\n{plain}")


# ---------------------------------------------------------------------------
# AC-1: 28 km/h -> „starker Wind 28 km/h“ und Tabelle „stark“
# ---------------------------------------------------------------------------

def test_ac1_wind_28_zusammenfassung_starker_wind_und_tabelle_stark():
    """AC-1 (AC-3.5): GIVEN Wind 28 km/h in der stärksten Stunde
    WHEN die Trip-Mail erzeugt wird
    THEN steht in der Kurz-Zusammenfassung „starker Wind 28 km/h“ und die
    Nur-Text-Tabelle zeigt für diese Stunde „stark“."""
    plain = _bericht(_segment(28.0)).email_plain
    satz = zusammenfassung(plain)
    assert tabellenzelle(plain, SPITZE) == "stark", plain
    assert phrase_in(satz, "starker Wind 28 km/h"), f"Ist: {satz!r} -- Soll: „starker Wind 28 km/h“"
    assert "mäßiger Wind" not in satz, satz


# ---------------------------------------------------------------------------
# AC-2: Zusammenfassung und Tabelle nennen je Windwert dieselbe Stufe
# ---------------------------------------------------------------------------

#: Windwert -> (Phrase der Zusammenfassung, Tabellenwort), von Hand.
WIND_STUFEN_DE = {
    9.0: ("schwacher Wind", "schwach"),
    10.0: ("mäßiger Wind", "mäßig"),
    24.0: ("mäßiger Wind", "mäßig"),
    25.0: ("starker Wind", "stark"),
    39.0: ("starker Wind", "stark"),
    40.0: ("sehr starker Wind", "sehr stark"),
}


def test_ac2_wind_grenzen_zusammenfassung_gleich_tabelle():
    """AC-2: GIVEN Windwerte 9/10/24/25/39/40 km/h (unter, auf, über den
    Grenzen 10, 25, 40)
    WHEN je Wert das Briefing erzeugt wird
    THEN nennen Kurz-Zusammenfassung und Nur-Text-Tabelle dieselbe Stufe
    (schwach, mäßig, stark, sehr stark)."""
    abweichungen = []
    for wert, (phrase, wort) in WIND_STUFEN_DE.items():
        plain = _bericht(_segment(wert)).email_plain
        satz, zelle = zusammenfassung(plain), tabellenzelle(plain, SPITZE)
        soll = f"{phrase} {int(wert)} km/h"
        if zelle != wort or not phrase_in(satz, soll):
            abweichungen.append(f"{wert:g} km/h: Tabelle {zelle!r} (Soll {wort!r}), "
                                f"Zusammenfassung {satz!r} (Soll enthält {soll!r})")
    assert not abweichungen, "\n".join(abweichungen)


# ---------------------------------------------------------------------------
# AC-3: 45/70 km/h -> „sehr starker Wind“, kein „Sturm“
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("wert", [45.0, 70.0])
def test_ac3_sehr_starker_wind_und_nirgends_sturm_de(wert):
    """AC-3: GIVEN Wind 45 bzw. 70 km/h
    WHEN das Briefing als Mail (HTML und Nur-Text) und Telegram erzeugt wird
    THEN steht in der Zusammenfassung „sehr starker Wind <wert> km/h“ und das
    Wort „Sturm“ kommt in der gesamten Ausgabe nicht vor."""
    bericht = _bericht(_segment(wert))
    satz = zusammenfassung(bericht.email_plain)
    gesamt = "\n".join([bericht.email_plain, bericht.email_html,
                        *(bericht.telegram_bubbles or [])])
    assert phrase_in(satz, f"sehr starker Wind {int(wert)} km/h"), (
        f"Ist: {satz!r} -- Soll: „sehr starker Wind {int(wert)} km/h“")
    treffer = [z.strip() for z in gesamt.splitlines() if "sturm" in z.lower()]
    assert not treffer, f"„Sturm“ in der Ausgabe: {treffer}"


@pytest.mark.parametrize("wert", [45.0, 70.0])
def test_ac3_very_strong_wind_und_kein_storm_en(wert):
    """AC-3 (EN): GIVEN Wind 45 bzw. 70 km/h, Sprache Englisch
    WHEN das Briefing erzeugt wird
    THEN steht in der Zusammenfassung „very strong wind <wert> km/h“, kein
    „storm“ in Zusammenfassung und Telegram (die Antwort-Kommandos der Mail
    enthalten das Kommando STORMS und sind ausgenommen)."""
    bericht = _bericht(_segment(wert), lang="en")
    satz = zusammenfassung(bericht.email_plain)
    assert phrase_in(satz, f"very strong wind {int(wert)} km/h"), (
        f"Ist: {satz!r} -- Soll: „very strong wind {int(wert)} km/h“")
    assert "storm" not in satz.lower(), satz
    for bubble in bericht.telegram_bubbles or []:
        assert "storm" not in bubble.lower(), bubble


# ---------------------------------------------------------------------------
# AC-4: Regenwort aus der Spitzenstunde, nicht aus der Summe
# ---------------------------------------------------------------------------

#: 3 mm/h von 9 bis 12 Uhr: Spitze 3 mm/h, Summe im Etappenfenster 12 mm.
REGEN_3MM = {9: 3.0, 10: 3.0, 11: 3.0, 12: 3.0}


@pytest.mark.parametrize("lang,soll,alt,tabelle", [
    ("de", "mäßiger Regen", "starker Regen", "mäßig"),
    ("en", "moderate rain", "heavy rain", "moderate"),
])
def test_ac4_regenwort_aus_spitzenstunde(lang, soll, alt, tabelle):
    """AC-4: GIVEN Regen-Spitze 3 mm/h bei Summe 12 mm
    WHEN die Zusammenfassung erzeugt wird
    THEN heißt es „mäßiger Regen“ (EN „moderate rain“), und das ist das
    Tabellenwort der Spitzenstunde („mäßig“/„moderate“), nicht das
    Summenwort „starker Regen“."""
    plain = _bericht(_segment(5.0, regen=REGEN_3MM), lang=lang).email_plain
    satz = zusammenfassung(plain)
    spalte = "Rain"
    assert tabellenzelle(plain, SPITZE, spalte) == tabelle, plain
    assert soll in satz and alt not in satz, f"Ist: {satz!r} -- Soll: {soll!r}, nicht {alt!r}"


@pytest.mark.parametrize("lang,trocken", [("de", "trocken"), ("en", "dry")])
def test_ac4_trockener_tag_bleibt_trocken(lang, trocken):
    """AC-4 (Trocken-Zweig): GIVEN ein Tag ohne messbaren Regen
    WHEN die Zusammenfassung erzeugt wird
    THEN bleibt die bisherige Trocken-Aussage („trocken“/„dry“), kein Regenwort."""
    satz = zusammenfassung(_bericht(_segment(5.0), lang=lang).email_plain)
    teile = [t.strip() for t in satz.split(":", 1)[1].split(",")]
    assert trocken in teile, satz
    assert not re.search(r"Regen|rain", satz), satz


# ---------------------------------------------------------------------------
# AC-5: Tabellenwoerter an jeder Grenze unveraendert (Regression)
# ---------------------------------------------------------------------------

#: (Metrik, Wertart, Wert) -> (DE, EN), von Hand -- Stand vor der Änderung.
GRENZWOERTER = {
    # Wind je Stunde: <10 / <25 / <40 / sonst
    ("wind", "stunde", 9.9): ("schwach", "weak"),
    ("wind", "stunde", 10.0): ("mäßig", "moderate"),
    ("wind", "stunde", 24.9): ("mäßig", "moderate"),
    ("wind", "stunde", 25.0): ("stark", "strong"),
    ("wind", "stunde", 39.9): ("stark", "strong"),
    ("wind", "stunde", 40.0): ("sehr stark", "very strong"),
    # Niederschlag je Stunde: 0 trocken / <=2 / <=10 / sonst
    ("precipitation", "stunde", 0.0): ("trocken", "dry"),
    ("precipitation", "stunde", 0.1): ("leicht", "light"),
    ("precipitation", "stunde", 2.0): ("leicht", "light"),
    ("precipitation", "stunde", 2.1): ("mäßig", "moderate"),
    ("precipitation", "stunde", 10.0): ("mäßig", "moderate"),
    ("precipitation", "stunde", 10.1): ("stark", "heavy"),
    # Niederschlag Tagessumme: 0 trocken / <=5 / <=20 / sonst
    ("precipitation", "tag", 0.0): ("trocken", "dry"),
    ("precipitation", "tag", 4.9): ("leicht", "light"),
    ("precipitation", "tag", 5.0): ("leicht", "light"),
    ("precipitation", "tag", 5.1): ("mäßig", "moderate"),
    ("precipitation", "tag", 20.0): ("mäßig", "moderate"),
    ("precipitation", "tag", 20.1): ("stark", "heavy"),
    # Regenwahrscheinlichkeit: <25 / <50 / <75 / sonst
    ("rain_probability", "stunde", 24.0): ("unwahrscheinlich", "unlikely"),
    ("rain_probability", "stunde", 25.0): ("möglich", "possible"),
    ("rain_probability", "stunde", 49.0): ("möglich", "possible"),
    ("rain_probability", "stunde", 50.0): ("wahrscheinlich", "likely"),
    ("rain_probability", "stunde", 74.0): ("wahrscheinlich", "likely"),
    ("rain_probability", "stunde", 75.0): ("sehr wahrscheinlich", "very likely"),
}


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac5_tabellenwoerter_an_allen_grenzen_unveraendert(lang):
    """AC-5 (Regression): GIVEN Werte knapp unter, auf und über jeder Grenze
    der Skalen Wind, Niederschlag je Stunde, Tagessumme, Regenwahrscheinlichkeit
    WHEN die Tabellenzelle (E-Mail, Text, Einfach) gerendert wird
    THEN sind die Wörter in DE und EN wie vor der Änderung."""
    from output.metric_format import darstellung

    abweichungen = []
    for (mid, wertart, wert), (de, en) in GRENZWOERTER.items():
        soll = de if lang == "de" else en
        zelle = darstellung(mid, wert, stelle="email", ausgabeart="text", fmt="simplified",
                            ampel=None, wertart=wertart, lang=lang)
        if zelle.text != soll:
            abweichungen.append(f"{mid}/{wertart} {wert:g}: {zelle.text!r} statt {soll!r}")
    assert not abweichungen, "\n".join(abweichungen)


@pytest.mark.parametrize("lang,wert,soll", [
    ("de", 9.0, "schwach"), ("de", 25.0, "stark"), ("de", 40.0, "sehr stark"),
    ("en", 10.0, "moderate"), ("en", 39.0, "strong"),
])
def test_ac5_stundentabelle_der_textmail_unveraendert(lang, wert, soll):
    """AC-5 (Regression, Wirkort): GIVEN ein Windwert an einer Grenze
    WHEN die Nur-Text-Mail gerendert wird
    THEN zeigt die Stundentabelle das bisherige Wort."""
    assert tabellenzelle(_bericht(_segment(wert), lang=lang).email_plain, SPITZE) == soll


# ---------------------------------------------------------------------------
# AC-6: Telegram-Sicht-Fusszeile gut/mäßig/schlecht (Regression)
# ---------------------------------------------------------------------------

#: Sicht (m) -> (DE, EN), von Hand: >=10000 gut, >=4000 mäßig, sonst schlecht.
SICHT = {12000: ("gut", "good"), 10000: ("gut", "good"), 9999: ("mäßig", "fair"),
         5000: ("mäßig", "fair"), 4000: ("mäßig", "fair"), 3999: ("schlecht", "poor"),
         2000: ("schlecht", "poor")}


def _sicht_wort(bubbles: list[str], lang: str) -> str:
    kopf = "Sicht" if lang == "de" else "Visibility"
    # #3712: Fusszeile im aufklappbaren Datenhinweis-Block (Tags entfernt).
    treffer = [m.group(1) for b in bubbles for z in re.sub(r"<[^>]+>", "", b).splitlines()
               if (m := re.fullmatch(rf"{kopf} (.+)", z.strip()))]
    assert len(treffer) == 1, f"Vorbedingung: genau eine Sicht-Fusszeile: {bubbles}"
    return treffer[0]


@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("meter", list(SICHT))
def test_ac6_telegram_sicht_fusszeile_unveraendert(meter, lang):
    """AC-6 (Regression): GIVEN Sicht 12000/10000/9999/5000/4000/3999/2000 m
    WHEN das Telegram-Briefing erzeugt wird
    THEN zeigt die Fußzeile gut/mäßig/schlecht (EN good/fair/poor) wie bisher."""
    bericht = _bericht(_segment(5.0, sicht=meter), lang=lang)
    soll = SICHT[meter][0 if lang == "de" else 1]
    assert _sicht_wort(bericht.telegram_bubbles or [], lang) == soll


# ---------------------------------------------------------------------------
# AC-7: Englisch
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("wert,phrase,wort", [
    (28.0, "strong wind 28 km/h", "strong"),
    (45.0, "very strong wind 45 km/h", "very strong"),
])
def test_ac7_englisch_zusammenfassung_und_tabelle(wert, phrase, wort):
    """AC-7: GIVEN ein Nutzer mit Sprache Englisch, Wind 28 bzw. 45 km/h
    WHEN das Briefing erzeugt wird
    THEN lautet die Zusammenfassung „strong wind 28 km/h“ bzw. „very strong
    wind 45 km/h“ und die Tabelle „strong“ bzw. „very strong“."""
    plain = _bericht(_segment(wert), lang="en").email_plain
    satz = zusammenfassung(plain)
    assert tabellenzelle(plain, SPITZE) == wort, plain
    assert phrase_in(satz, phrase), f"Ist: {satz!r} -- Soll enthält {phrase!r}"


# ---------------------------------------------------------------------------
# AC-8: Ratsche gesenkt + Mutations-Gegenprobe
# ---------------------------------------------------------------------------

#: Heutiger Stand der Ausnahmeliste (vor S3a), von Hand.
VORHER = {
    ("src/output/renderers/compact_summary.py", "SCHWELLE"): 6,
    ("src/services/weather_metrics.py", "SCHWELLE"): 36,
}
HOECHSTSTAND_VORHER = 402


def test_ac8_ausnahmeliste_kleiner_als_vorher():
    """AC-8: GIVEN die Ratsche „Ein Katalog, eine Verarbeitung“
    WHEN Ausnahmeliste und Höchststand gelesen werden
    THEN sind die SCHWELLE-Einträge von compact_summary.py und
    weather_metrics.py sowie der Höchststand kleiner als vorher."""
    from tests.helpers.katalog_verarbeitung_scan import lade_ausnahmen

    ausnahmen = lade_ausnahmen()
    eintraege = ausnahmen["eintraege"]
    nicht_gesenkt = [
        f"{datei} [{art}]: {eintraege.get(datei, {}).get(art, 0)}, vorher {vorher}"
        for (datei, art), vorher in VORHER.items()
        if eintraege.get(datei, {}).get(art, 0) >= vorher
    ]
    if ausnahmen["hoechststand"] >= HOECHSTSTAND_VORHER:
        nicht_gesenkt.append(
            f"hoechststand {ausnahmen['hoechststand']}, vorher {HOECHSTSTAND_VORHER}")
    assert not nicht_gesenkt, "nicht gesenkt:\n" + "\n".join(nicht_gesenkt)


def test_ac8_eingefuegter_schwellenvergleich_macht_ratsche_rot(tmp_path):
    """AC-8 (AC-P4, Mutations-Gegenprobe): GIVEN eine KOPIE von
    compact_summary.py, in die per String-Ersetzung ``if speed > 35:``
    eingefügt wird
    WHEN der Scanner der Ratsche über die Kopie läuft
    THEN meldet er einen SCHWELLE-Fund mit Datei und Zeile, und der Vergleich
    gegen die Ausnahmeliste wird rot (die unveränderte Kopie bleibt grün)."""
    from tests.helpers.katalog_verarbeitung_scan import (
        REPO_ROOT, SCHWELLE, lade_ausnahmen, scanne_python, vergleiche,
    )

    rel = "src/output/renderers/compact_summary.py"
    quelle = (REPO_ROOT / rel).read_text(encoding="utf-8")
    anker = "class CompactSummaryFormatter:"
    assert anker in quelle, "Vorbedingung: Anker für die Mutation fehlt"
    ausnahmen = lade_ausnahmen()
    liste = {"eintraege": {rel: ausnahmen["eintraege"].get(rel, {})},
             "hoechststand": 10_000}

    def _lauf(text: str):
        ziel = tmp_path / rel
        ziel.parent.mkdir(parents=True, exist_ok=True)
        ziel.write_text(text, encoding="utf-8")
        funde = scanne_python([tmp_path / "src"], basis=tmp_path)
        neu = [b for b in vergleiche(funde, liste, 10_000) if b.startswith("(a) NEU")]
        return funde, neu

    _funde, neu_vorher = _lauf(quelle)
    assert not neu_vorher, f"Vorbedingung: unveränderte Kopie ist grün: {neu_vorher}"

    mutation = ("def _mutation_wortgrenze(speed):\n"
                "    if speed > 35:\n"
                "        return 'stark'\n"
                "    return 'schwach'\n\n\n")
    mutiert = quelle.replace(anker, mutation + anker, 1)
    zeile = mutiert[:mutiert.index("if speed > 35:")].count("\n") + 1

    funde, neu = _lauf(mutiert)
    treffer = [f for f in funde if f.datei == rel and f.art == SCHWELLE and f.zeile == zeile]
    assert treffer and "speed > 35" in treffer[0].auszug, (
        f"Scanner meldet den Schwellenvergleich nicht ({rel}:{zeile})")
    assert neu and rel in neu[0] and f"{rel}:{zeile}" in neu[0], (
        f"Ratsche bleibt grün trotz Schwellenvergleich: {neu}")


# ---------------------------------------------------------------------------
# AC-9: Wort haengt am Messwert, nicht an der Ampel
# ---------------------------------------------------------------------------

def test_ac9_zwei_vorlagen_mit_verschiedener_ampel_gleiches_wort():
    """AC-9 (E1): GIVEN zwei Abos mit verschiedenen Vorlagen und damit
    verschiedener Wind-Ampel (Radtour vs. Wandern)
    WHEN beide denselben Windwert 28 km/h im Briefing haben
    THEN zeigen beide in Zusammenfassung („starker Wind 28 km/h“) und
    Nur-Text-Tabelle („stark“) dasselbe Wort."""
    from app.ampel import resolve_ampel

    abo_a, abo_b = _abo("radtour"), _abo("wandern")
    wind_a = resolve_ampel(abo_a)["metrics"]["wind"]["upper"]
    wind_b = resolve_ampel(abo_b)["metrics"]["wind"]["upper"]
    assert wind_a != wind_b, "Vorbedingung: die beiden Vorlagen haben verschiedene Wind-Ampeln"

    ergebnisse = {}
    for name, abo in (("radtour", abo_a), ("wandern", abo_b)):
        plain = _bericht(_segment(28.0), abo=abo).email_plain
        ergebnisse[name] = (zusammenfassung(plain), tabellenzelle(plain, SPITZE))
    for name, (satz, zelle) in ergebnisse.items():
        assert zelle == "stark", f"{name}: Tabelle {zelle!r}"
        assert phrase_in(satz, "starker Wind 28 km/h"), (
            f"{name}: Ist {satz!r} -- Soll „starker Wind 28 km/h“")
