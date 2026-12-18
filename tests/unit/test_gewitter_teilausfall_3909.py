"""Issue #3909: lueckenhafte Gewitterdaten (Teilausfall der Quelle) im Bericht kennzeichnen.

Spec: docs/specs/modules/feat_3909_gewitter_teilausfall_kennzeichnen.md (AC-1 bis AC-13;
AC-14 ist der Live-Nachweis auf Staging und steht nicht hier)

Fehlt der Gewitterwert nur fuer einzelne Stunden (Abruffehler, Zeitbudget leer), traegt
genau diese Stunde `?`, und unter den Werten steht EIN Satz mit den betroffenen
Zeitfenstern. Die Anbieter laufen echt gegen lokale HTTP-Dienste
(`tests/helpers/gewitterquellen.py`), die Berichte entstehen durch die echten Renderer.
Wo das Merkmal schon vorliegen muss (Renderer-Faelle), setzt `teilausfall(...)` es an
genau den Punkten dieser UTC-Stunden (Ortszeit Trip/Orte: UTC+1 am 29.10.2026).

Schutz-Tests (AC-7, AC-8, AC-12) duerfen schon heute gruen sein; alle anderen scheitern
heute an einer Zusicherung, weil das Merkmal je Stunde, der Satz mit Fenstern, der
Rueckgabetyp `ThunderSignale` oder der Journalausgang `partial` fehlen.

Neue Namen werden IN den Tests importiert, damit jeder Test einzeln mit eigener Meldung
scheitert statt die ganze Datei per ImportError.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone

import pytest
from freezegun import freeze_time

from _dwd_neue_ablage import Haenger, lauf_text, werte_datei
from app.models import ThunderLevel
from providers import dwd, dwd_eu, meteofrance
from tests.helpers.gewitterquellen import (
    ABRUZZEN, AUSFALL, BERLIN, FEHLT, KEIN_AUSFALL, KORSIKA, NEW_YORK, ascii_form, ausgaenge,
    ausblick_zeilen, fr_datei, gewitterdienste, journal, merkmal_von, orte_formate,
    teilausfall, trip_etappe, trip_formate, trip_reihe, vorhersage,
)
from tests.unit.test_gewitter_ausfall_sichtbar_3903 import (
    _ALLE_BEREICHE, _abdruck, _blick, _fall, _ganz, _ort_teil, _referenz, _saetze, _satz,
    _zeile_nach_den_werten, orte_stellen, trip_stellen,
)

pytestmark = pytest.mark.timeout(60)

MED = ThunderLevel.MED
TRIP = ("html", "text", "kompakt", "telegram")
ORTE = ("html", "text", "kompakt", "telegram")
ALLE_TAGE = ("Fr", "Sa", "So")
LUECKENHAFT = {
    "de": "Gewitterdaten lückenhaft: {} ohne Daten, "
          "Einschätzung dort nur aus der Grundvorhersage",
    "en": "Thunderstorm data incomplete: {} without data, "
          "assessment there based on the general forecast only",
}
#: Ortszeit 12 bis 16 Uhr am 29.10.2026 (UTC+1), die betroffenen Stunden aus AC-1.
MITTAG_UTC = (11, 12, 13, 14, 15)
MITTAG_ORTSZEIT = ("12", "13", "14", "15", "16")
BERICHTSTAG = date(2026, 10, 29)
#: Ankunft 17 Uhr Ortszeit: die Etappe reicht ueber 12 bis 16 Uhr.
ANKUNFT_17_UHR = 16
#: Ankunft 19 Uhr Ortszeit (#3903): dort verschmelzen Etappe und Nacht zu einem Punkt.
ANKUNFT_19_UHR = 18


def _stunde(schluessel: str) -> str:
    """Stundenschluessel einer Tabelle (`12`, `12:00`) auf die Stunde gekuerzt."""
    return schluessel[:2]


def _nur_mittag(tabellen: list[dict]) -> list[dict]:
    """Stundentabellen, die den Mittag des Berichtstags zeigen (ohne die Nacht)."""
    return [t for t in tabellen if any(_stunde(s) == "12" for s in t)]


def _pruefe_stunden(mit: list[dict], ohne: list[dict], betroffen: tuple[str, ...]) -> None:
    """`?` genau an den betroffenen Stunden, alle anderen Zellen wie ohne Luecke."""
    assert mit and len(mit) == len(ohne), (len(mit), len(ohne))
    for tabelle, bestand in zip(mit, ohne, strict=True):
        assert tabelle.keys() == bestand.keys()
        soll = {s: ("?" if _stunde(s) in betroffen else bestand[s]) for s in bestand}
        assert tabelle == soll, (
            f"`?` nicht genau an {betroffen}: ist {tabelle}, soll {soll}")


# ---------------------------------------------------------------------------
# Echte Anreicherung mit Teilausfall
# ---------------------------------------------------------------------------

def _naiv(ts: datetime) -> datetime:
    return ts.astimezone(timezone.utc).replace(tzinfo=None) if ts.tzinfo else ts


def _dwd_ziel(abruf) -> datetime:
    """Absoluter Zeitpunkt (naiv UTC) einer DWD-Datei aus Lauf und Zeitschritt."""
    return datetime.strptime(abruf.lauf, "%Y%m%d%H") + timedelta(hours=abruf.stunde)


def _fr_ziel(zeit: str) -> datetime:
    return datetime.strptime(zeit, "%Y-%m-%dT%H:%M:%SZ")


_ORT = {"de": BERLIN, "eu": ABRUZZEN, "fr": KORSIKA}
_MODUL = {"de": dwd, "eu": dwd_eu, "fr": meteofrance}
#: Leitsignal je Quelle als Feld am Punkt (Spec: ICON-D2 `lpi_max`, ICON-EU `lpi`,
#: Météo-France Blitzdichte).
_LEITFELD = {"de": "lightning_potential_max_lpi_jkg", "eu": "lightning_potential_lpi_jkg",
             "fr": "lightning_density_per_km2_3h"}
_WERT = {"de": 7.0, "eu": 7.0, "fr": 0.25}


def _dienste_mit_luecken(monkeypatch, quelle: str, fehl: set[datetime], *, budget: bool,
                         wert: float | None = None):
    """Gewitterdienste, in denen die Quelle an den Zeitpunkten `fehl` scheitert:
    Abruffehler (DWD 404 nach bestaetigtem Lauf, Météo-France 500) oder, bei `budget`,
    ein Haenger, an dem das (klein gesetzte) Zeitbudget zu Ende geht."""
    from providers.thunder_window_cache import ThunderWindowCache

    wert = _WERT[quelle] if wert is None else wert
    if budget:
        monkeypatch.setattr(_MODUL[quelle], "THUNDER_FETCH_DEADLINE_SECONDS", 1.5)
    if quelle == "fr":
        monkeypatch.setattr(meteofrance, "get_shared_thunder_window_cache", ThunderWindowCache)
        inhalt = fr_datei(wert)

        def fr_antwort(_lauf, zeit):
            if _fr_ziel(zeit) in fehl:
                return Haenger(20.0) if budget else 500
            return inhalt
        return gewitterdienste(monkeypatch, fr=fr_antwort)

    class _Dienste:
        def __enter__(self):
            self._cm = gewitterdienste(monkeypatch, **{quelle: wert})
            dienste = self._cm.__enter__()
            srv = getattr(dienste, quelle)
            liefert = srv.daten

            def antwort(abruf):
                if _dwd_ziel(abruf) in fehl:
                    return Haenger(20.0) if budget else None
                return liefert(abruf)
            srv.daten = antwort
            return dienste

        def __exit__(self, *exc):
            return self._cm.__exit__(*exc)

    return _Dienste()


def _feste_uhr(quelle: str):
    """Météo-France: Lauf-Raster (3 h) haengt an der Uhr; DWD wie im Bestand ohne."""
    if quelle == "fr":
        return freeze_time("2026-12-16T13:20:00+00:00", tick=True)
    from contextlib import nullcontext
    return nullcontext()


def _angereichert(monkeypatch, quelle: str, fehl_index: set[int], *, budget: bool = False):
    """(Reihe, betroffene Zeitpunkte) nach der echten Anreicherung; die Reihe hat sechs
    Stunden ab drei Stunden nach jetzt."""
    from providers.thunder_enrichment import enrich_thunder

    with _feste_uhr(quelle):
        reihe = vorhersage(ab_h=3, stunden=6)
        ziele = [_naiv(dp.ts) for dp in reihe.data]
        fehl = {ziele[i] for i in fehl_index}
        with _dienste_mit_luecken(monkeypatch, quelle, fehl, budget=budget):
            enrich_thunder(reihe, _ORT[quelle])
    return reihe, fehl


def _luecken_an(reihe) -> list[bool]:
    return [bool(getattr(dp, "thunder_gap", False)) for dp in reihe.data]


def _trip_mittag_angereichert(monkeypatch, fehl_utc: tuple[int, ...]):
    """Etappe 29.10.2026 6 bis 16 Uhr UTC, angereichert durch das echte ICON-D2 gegen den
    lokalen Dienst (Uhr am Morgen der Etappe), Ausfall der Dateien zu `fehl_utc`."""
    from providers.thunder_enrichment import enrich_thunder

    reihe = trip_reihe({}, KEIN_AUSFALL, bis=ANKUNFT_17_UHR)
    fehl = {datetime(2026, 10, 29, h) for h in fehl_utc}
    with freeze_time("2026-10-29T03:20:00+00:00", tick=True), \
            _dienste_mit_luecken(monkeypatch, "de", fehl, budget=False, wert=0.0):
        enrich_thunder(reihe, BERLIN)
    leit = {dp.ts.hour: dp.lightning_potential_max_lpi_jkg for dp in reihe.data}
    assert {h for h, w in leit.items() if w is None} == set(fehl_utc), (
        f"Aufbau: Leitsignal fehlt nicht genau an {fehl_utc}: {leit}")
    return reihe


# ---------------------------------------------------------------------------
# AC-1: HTML-Mail ueber die echte Anreicherung
# ---------------------------------------------------------------------------

def test_ac1_trip_html_teilausfall_aus_echter_anreicherung(monkeypatch):
    """AC-1: GIVEN ICON-D2 liefert fuer 12 bis 16 Uhr Ortszeit keinen Gewitterwert
    (Abruffehler), alle anderen Stunden schon / WHEN die HTML-Mail entsteht / THEN tragen
    genau diese Stunden `?`, alle anderen sind wie ohne Ausfall, und der Satz
    „heute 12–16 Uhr“ steht genau einmal direkt unter den Werten."""
    mit = trip_formate(reihe=_trip_mittag_angereichert(monkeypatch, MITTAG_UTC),
                       ankunft_utc=ANKUNFT_17_UHR)
    ohne = trip_formate(reihe=_trip_mittag_angereichert(monkeypatch, ()),
                        ankunft_utc=ANKUNFT_17_UHR)
    stunden = _nur_mittag(trip_stellen("html", mit)["stunden"])
    bestand = _nur_mittag(trip_stellen("html", ohne)["stunden"])
    assert len(stunden) == 2, "Aufbau: HTML fuehrt die Etappe fuer Desktop und Handy"
    _pruefe_stunden(stunden, bestand, MITTAG_ORTSZEIT)
    satz = _satz("html", LUECKENHAFT["de"].format("heute 12–16 Uhr"))
    assert _saetze(mit["html"]) == [satz]
    assert _zeile_nach_den_werten("html", mit["html"]) == satz


# ---------------------------------------------------------------------------
# AC-2, AC-3: Trip in den uebrigen Kanaelen
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def trip_mittag() -> dict:
    """Berichtete Etappe mit Luecke 12 bis 16 Uhr Ortszeit, sonst gesund."""
    return trip_formate(teilausfall(*MITTAG_UTC), ankunft_utc=ANKUNFT_17_UHR)


@pytest.fixture(scope="module")
def trip_gesund() -> dict:
    return trip_formate(ankunft_utc=ANKUNFT_17_UHR)


@pytest.mark.parametrize("name", ["text", "kompakt", "telegram"])
def test_ac2_trip_satz_mit_fenster_direkt_unter_den_werten(trip_mittag, name):
    """AC-2: GIVEN der Trip aus AC-1 / WHEN Klartext-, Kompakt-Mail und Telegram-Langform
    entstehen / THEN steht derselbe Satz genau einmal direkt unter den Werten (Kompakt mit
    `!! ` und ASCII, Telegram ausserhalb des aufklappbaren Blocks)."""
    satz = _satz(name, LUECKENHAFT["de"].format("heute 12–16 Uhr"))
    assert _saetze(trip_mittag[name]) == [satz]
    assert _zeile_nach_den_werten(name, trip_mittag[name]) == satz
    if name == "telegram":
        assert satz in _blick(trip_mittag["telegram"])


@pytest.mark.parametrize("name", ["text", "telegram"])
def test_ac2_trip_fragezeichen_genau_an_den_betroffenen_stunden(trip_mittag, trip_gesund, name):
    """AC-2: GIVEN der Trip aus AC-1 / WHEN Klartext-Mail und Telegram entstehen / THEN
    `?` genau an 12 bis 16 Uhr, alle anderen Stunden wie ohne Luecke, und es steht nur
    der Teilausfall-Satz (nicht „Gewitterdaten fehlen“)."""
    _pruefe_stunden(_nur_mittag(trip_stellen(name, trip_mittag)["stunden"]),
                    _nur_mittag(trip_stellen(name, trip_gesund)["stunden"]), MITTAG_ORTSZEIT)
    assert FEHLT["de"] not in _ganz(trip_mittag[name])
    assert _saetze(trip_mittag[name]) == [
        _satz(name, LUECKENHAFT["de"].format("heute 12–16 Uhr"))]


def test_ac2_trip_kompakt_bleibt_ascii_und_unter_2048_byte(trip_mittag):
    """AC-2: GIVEN der Trip aus AC-1 / WHEN die Kompakt-Mail entsteht / THEN ist sie
    reines ASCII („Einschaetzung“, `12-16`), unter 2048 Byte und traegt den Satz."""
    text = trip_mittag["kompakt"]
    assert text.isascii() and len(text.encode()) < 2048
    assert ascii_form(LUECKENHAFT["de"].format("heute 12–16 Uhr")) in text
    assert "Einschaetzung dort" in text


@pytest.mark.parametrize("form", ["sms", "premium_sms", "telegram_kurz"])
def test_ac3_kurzformen_tragen_nur_das_fragezeichen(trip_mittag, form):
    """AC-3: GIVEN der Trip aus AC-1 / WHEN SMS, Premium-SMS und Telegram-Kurzform
    entstehen / THEN traegt der Gewitterwert `?` wie in #3903 und es steht kein Satz."""
    text = trip_mittag[form]
    assert [w for w in text.split() if w.startswith("TH:")] == ["TH:?"], text
    assert not re.search(r"(?i)lückenhaft|lueckenhaft|Gewitterdaten", text)


# ---------------------------------------------------------------------------
# AC-4: Orte
# ---------------------------------------------------------------------------

ORTE_TEIL = {"Innsbruck": KEIN_AUSFALL,
             "Seefeld": teilausfall(*MITTAG_UTC, tag=BERICHTSTAG)}
ORTE_GESUND = {"Innsbruck": KEIN_AUSFALL, "Seefeld": KEIN_AUSFALL}


@pytest.fixture(scope="module")
def orte_teil() -> dict:
    return orte_formate(ORTE_TEIL)


@pytest.fixture(scope="module")
def orte_gesund() -> dict:
    return orte_formate(ORTE_GESUND)


@pytest.mark.parametrize("name", ORTE)
def test_ac4_orte_satz_mit_fenster_nur_beim_betroffenen_ort(orte_teil, name):
    """AC-4: GIVEN Seefeld fehlen 12 bis 16 Uhr, Innsbruck ist gesund / WHEN Orte-Mail
    (HTML, Text, Kompakt) und Telegram entstehen / THEN steht genau ein Satz mit den
    Fenstern, mit Ortsnamen davor (Telegram und Kompakt im Abschnitt des Orts ohne)."""
    satz = _satz(name, LUECKENHAFT["de"].format("heute 12–16 Uhr"), "Seefeld")
    assert _saetze(orte_teil[name]) == [satz]
    if name in ("telegram", "kompakt"):
        assert satz in _ganz([_ort_teil(name, orte_teil[name], "Seefeld")])


@pytest.mark.parametrize("name", ["html", "text", "telegram"])
def test_ac4_orte_fragezeichen_nur_an_den_betroffenen_stunden(orte_teil, orte_gesund, name):
    """AC-4: GIVEN wie oben / WHEN die Ausgaben mit Stundenverlauf entstehen / THEN `?`
    nur an Seefelds Stunden 12 bis 16, Ausblick ohne `?` (Schutz fuer die schon
    vorhandene Renderer-Verdrahtung, darf schon gruen sein)."""
    mit = orte_stellen(name, orte_teil, "Seefeld")
    ohne = orte_stellen(name, orte_gesund, "Seefeld")
    _pruefe_stunden(mit["stunden"], ohne["stunden"], MITTAG_ORTSZEIT)
    assert mit["ausblick"] == ohne["ausblick"]


@pytest.mark.parametrize("name", ORTE)
@pytest.mark.parametrize("folge", [("Innsbruck", "Seefeld"), ("Seefeld", "Innsbruck")],
                         ids=["gesund_zuerst", "teilausfall_zuerst"])
def test_ac4_gesunder_ort_bleibt_zeichengleich(name, folge):
    """AC-4 (Schutz, darf schon gruen sein): GIVEN Seefeld mit Teilausfall / WHEN der
    Bericht entsteht / THEN ist Innsbrucks Teil zeichengleich zum Normalbetrieb."""
    mit = orte_formate({ort: ORTE_TEIL[ort] for ort in folge})[name]
    ohne = orte_formate({ort: KEIN_AUSFALL for ort in folge})[name]
    assert _ort_teil(name, mit, "Innsbruck") == _ort_teil(name, ohne, "Innsbruck")


# ---------------------------------------------------------------------------
# AC-5: Zeitfenster und Folgetage
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name", TRIP)
def test_ac5_fenster_und_folgetage_im_wortlaut(name):
    """AC-5: GIVEN Luecken 12 bis 16 Uhr heute und an den Folge-Etappen Sa und So / WHEN
    der Satz entsteht / THEN „heute 12–16 Uhr und Sa, So ohne Daten …“, genau einmal."""
    ausgaben = trip_formate(teilausfall(*MITTAG_UTC), folge=("Sa", "So"),
                            ankunft_utc=ANKUNFT_17_UHR)
    satz = _satz(name, LUECKENHAFT["de"].format("heute 12–16 Uhr und Sa, So"))
    assert _saetze(ausgaben[name]) == [satz]


@pytest.mark.parametrize("name", TRIP)
def test_ac5_einzelstunde(name):
    """AC-5: GIVEN nur 14 Uhr fehlt / WHEN der Satz entsteht / THEN „heute 14 Uhr“."""
    ausgaben = trip_formate(teilausfall(13), ankunft_utc=ANKUNFT_17_UHR)
    assert _saetze(ausgaben[name]) == [_satz(name, LUECKENHAFT["de"].format("heute 14 Uhr"))]


@pytest.mark.parametrize("name", TRIP)
def test_ac5_getrennte_fenster(name):
    """AC-5: GIVEN 12 bis 14 Uhr und 16 Uhr fehlen (15 Uhr hat Daten), dazu Sa und So /
    WHEN der Satz entsteht / THEN zwei getrennte Fenster `12–14 Uhr` und `16 Uhr` (kein
    `12–16`), danach „und Sa, So ohne Daten …“. Das Trennzeichen zwischen zwei Fenstern
    desselben Tages legt die Spec nicht fest und wird hier nicht geprueft."""
    ausgaben = trip_formate(teilausfall(11, 12, 13, 15), folge=("Sa", "So"),
                            ankunft_utc=ANKUNFT_17_UHR)
    saetze = _saetze(ausgaben[name])
    assert len(saetze) == 1, saetze
    satz = saetze[0]
    kopf = _satz(name, "Gewitterdaten lückenhaft: heute 12–14 Uhr")
    fuss = " und Sa, So ohne Daten, Einschätzung dort nur aus der Grundvorhersage"
    fuss = ascii_form(fuss) if name == "kompakt" else fuss  # nur Kompakt ist ASCII
    assert satz.startswith(kopf) and satz.endswith(fuss), satz
    mitte = satz[len(kopf):-len(fuss)]
    assert re.fullmatch(r"(?:,| und| and)? 16 Uhr", mitte), satz
    assert "12–16" not in satz and "12-16" not in satz


# ---------------------------------------------------------------------------
# AC-6: Englisch
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("schluessel, lang, werte, soll", [
    ("mail.fallback.gewitter_luecke_fenster", "de", {"von": 12, "bis": 16}, "12–16 Uhr"),
    ("mail.fallback.gewitter_luecke_fenster", "en", {"von": 12, "bis": 16}, "12–16h"),
    ("mail.fallback.gewitter_luecke_stunde", "de", {"stunde": 14}, "14 Uhr"),
    ("mail.fallback.gewitter_luecke_stunde", "en", {"stunde": 14}, "14h"),
    ("mail.fallback.gewitter_luecke_heute", "de", {}, "heute"),
    ("mail.fallback.gewitter_luecke_heute", "en", {}, "today"),
    ("mail.fallback.gewitter_luecke_und", "de", {}, " und "),
    ("mail.fallback.gewitter_luecke_und", "en", {}, " and "),
])
def test_ac6_neue_katalogschluessel_in_beiden_sprachen(schluessel, lang, werte, soll):
    """AC-6: GIVEN der Katalog / WHEN ein neuer Schluessel in `de` und `en` aufgeloest wird
    / THEN kommt der Wortlaut aus der Spec (kein Rueckfall auf Deutsch oder den Schluessel)."""
    from i18n import t

    assert t(schluessel, lang, **werte) == soll


@pytest.mark.parametrize("name", TRIP)
def test_ac6_trip_englisch(name):
    """AC-6: GIVEN Kontosprache Englisch, Luecke 12 bis 16 Uhr sowie Sa und So / WHEN der
    Bericht entsteht / THEN steht der englische Satz, `?` an den Stunden, keine deutschen
    Reste."""
    ausgaben = trip_formate(teilausfall(*MITTAG_UTC), folge=("Sa", "So"), lang="en",
                            ankunft_utc=ANKUNFT_17_UHR)
    satz = _satz(name, LUECKENHAFT["en"].format("today 12–16h and Sat, Sun"))
    assert _saetze(ausgaben[name]) == [satz]
    text = _ganz(ausgaben[name])
    assert not re.search(r"Gewitterdaten|lückenhaft|heute|\bUhr\b", text)
    if name != "kompakt":
        bestand = trip_formate(lang="en", ankunft_utc=ANKUNFT_17_UHR)
        _pruefe_stunden(_nur_mittag(trip_stellen(name, ausgaben)["stunden"]),
                        _nur_mittag(trip_stellen(name, bestand)["stunden"]), MITTAG_ORTSZEIT)


@pytest.mark.parametrize("name", ORTE)
def test_ac6_orte_englisch(name):
    """AC-6: dasselbe im Orte-Bericht (Seefeld, 12 bis 16 Uhr)."""
    ausgaben = orte_formate(ORTE_TEIL, lang="en")
    satz = _satz(name, LUECKENHAFT["en"].format("today 12–16h"), "Seefeld")
    assert _saetze(ausgaben[name]) == [satz]
    assert not re.search(r"Gewitterdaten|lückenhaft|heute|\bUhr\b", _ganz(ausgaben[name]))


# ---------------------------------------------------------------------------
# AC-7: Gitter und Reichweite sind keine Luecke (Schutz)
# ---------------------------------------------------------------------------

def _nach_abruf(monkeypatch, ort, *, ab_h: int = 3, stunden: int = 3, **dienste):
    from providers.thunder_enrichment import enrich_thunder

    reihe = vorhersage(ab_h=ab_h, stunden=stunden)
    with gewitterdienste(monkeypatch, **dienste) as d:
        enrich_thunder(reihe, ort)
        abrufe = (d.de.datenabrufe, d.eu.datenabrufe)
    return reihe, abrufe


def _ohne_jedes_merkmal(reihe) -> None:
    assert not reihe.meta.thunder_unavailable
    assert _luecken_an(reihe) == [False] * len(reihe.data)
    for fall in ("trip_ruhig", "orte_ruhig"):
        assert _abdruck(_fall(fall, "de", merkmal_von(reihe))) == _referenz(fall, "de")


# #3908: Verlaengerung bis +120 h -- "hinter der Reichweite" liegt erst jenseits davon.
@pytest.mark.parametrize("ort, ab_h", [(NEW_YORK, 3), (BERLIN, 130)],
                         ids=["ausserhalb_des_gitters", "hinter_der_reichweite"])
def test_ac7_gitter_und_reichweite_sind_keine_luecke(monkeypatch, ort, ab_h):
    """AC-7 (Schutz, darf schon gruen sein): GIVEN ein Ort ausserhalb des Gitters bzw.
    Stunden hinter der Modellreichweite / WHEN angereichert und berichtet wird / THEN
    kein `thunder_gap`, Ausgaben zeichengleich zur Referenz (ADR-0140/0141)."""
    reihe, _ = _nach_abruf(monkeypatch, ort, ab_h=ab_h, eu=7.0)
    assert {dp.lightning_potential_lpi_jkg for dp in reihe.data} == {None}, "Aufbau"
    _ohne_jedes_merkmal(reihe)


def test_ac7_kuerzere_reichweite_nach_rueckfall_ist_keine_luecke(monkeypatch):
    """AC-7 (Schutz, darf schon gruen sein): GIVEN der juengste ICON-D2-Lauf fehlt noch,
    der aeltere reicht nicht bis ans Ende des Fensters / WHEN angereichert wird / THEN
    tragen die Stunden hinter seiner Reichweite kein Merkmal."""
    from providers.thunder_enrichment import enrich_thunder

    juengster = lauf_text(dwd._latest_run(datetime.now(timezone.utc)))
    reihe = vorhersage(ab_h=40, stunden=8)
    # #3908: Verlaengerung bis +120 h -- ICON-EU wird bedient, sonst waeren die Stunden
    # hinter der ICON-D2-Reichweite ein Abruffehler der Verlaengerung (= Luecke).
    with gewitterdienste(monkeypatch, de=7.0, eu=7.0) as d:
        liefert = d.de.daten
        d.de.daten = lambda a: None if a.lauf == juengster else liefert(a)
        enrich_thunder(reihe, BERLIN)
    werte = [dp.lightning_potential_max_lpi_jkg for dp in reihe.data]
    assert 7.0 in werte and None in werte, f"Aufbau: Rueckfall mit kuerzerer Reichweite {werte}"
    # #3908: die Stunden hinter der ICON-D2-Reichweite tragen den ICON-EU-Wert.
    hinten = [dp for dp, w in zip(reihe.data, werte) if w is None]
    assert [dp.lightning_potential_lpi_jkg for dp in hinten] == [7.0] * len(hinten)
    _ohne_jedes_merkmal(reihe)


def test_ac7_maske_mitten_im_fenster_ist_keine_luecke(monkeypatch):
    """AC-7 (Schutz, darf schon gruen sein): GIVEN ICON-D2 liefert fuer eine Stunde mitten
    im Fenster eine Datei, in der die Zelle des Orts als Fehlwert markiert ist (Maske) /
    WHEN angereichert wird / THEN ist diese Stunde ohne Wert, aber keine Luecke."""
    import numpy as np

    from providers.thunder_enrichment import enrich_thunder

    reihe = vorhersage(ab_h=3, stunden=5)
    maskiert = _naiv(reihe.data[2].ts)
    with gewitterdienste(monkeypatch, de=7.0) as d:
        liefert, n = d.de.daten, len(d.de.gitter)
        maske = werte_datei(d.de.gitter, np.zeros(n), fehlt=np.ones(n, dtype=bool))
        d.de.daten = lambda a: maske if _dwd_ziel(a) == maskiert else liefert(a)
        enrich_thunder(reihe, BERLIN)
    werte = [dp.lightning_potential_max_lpi_jkg for dp in reihe.data]
    assert werte == [7.0, 7.0, None, 7.0, 7.0], f"Aufbau: {werte}"
    _ohne_jedes_merkmal(reihe)


# ---------------------------------------------------------------------------
# AC-8: Vertretung und Nebensignale (Schutz)
# ---------------------------------------------------------------------------

def test_ac8_von_der_vertretung_gefuellt_ist_keine_luecke(monkeypatch):
    """AC-8 (Schutz, darf schon gruen sein): GIVEN ICON-D2 faellt ganz aus, ICON-EU
    vertritt und fuellt jede Stunde / WHEN berichtet wird / THEN kein `?`, kein Satz."""
    reihe, _ = _nach_abruf(monkeypatch, BERLIN, eu=42.0)
    assert {dp.lightning_potential_lpi_jkg for dp in reihe.data} == {42.0}, "Aufbau"
    assert _luecken_an(reihe) == [False] * len(reihe.data)
    ausgaben = trip_formate(merkmal_von(reihe))
    for name in TRIP:
        assert _saetze(ausgaben[name]) == [], name


def test_ac8_fehlender_hagel_und_kumulations_anker_ist_keine_luecke(monkeypatch):
    """AC-8 (Schutz, darf schon gruen sein): GIVEN ICON-D2 liefert das Leitsignal, aber
    `grau_gsp` (Hagel, kumuliert samt Anker) scheitert durchgehend / WHEN angereichert
    wird / THEN traegt keine Stunde das Merkmal."""
    from providers.thunder_enrichment import enrich_thunder

    reihe = vorhersage(ab_h=3, stunden=4)
    with gewitterdienste(monkeypatch, de=7.0) as d:
        liefert = d.de.daten
        d.de.daten = lambda a: None if a.param == "grau_gsp" else liefert(a)
        enrich_thunder(reihe, BERLIN)
    assert {dp.hail_potential_grau_gsp for dp in reihe.data} == {None}, "Aufbau: Hagel da"
    assert {dp.lightning_potential_max_lpi_jkg for dp in reihe.data} == {7.0}, "Aufbau"
    _ohne_jedes_merkmal(reihe)


# ---------------------------------------------------------------------------
# AC-9: alle drei Quellen, Abruffehler und Budget-Ende
# ---------------------------------------------------------------------------

def _leitsignal_vom_anbieter(quelle: str, start: datetime, stunden: int):
    """Das Leitsignal, wie der Anbieter es der Anreicherung zurueckgibt."""
    ende = start + timedelta(hours=stunden)
    if quelle == "de":
        return dwd.DwdDirectProvider().fetch_thunder_signals_named(BERLIN, start, ende)["lpi_max"]
    if quelle == "eu":
        return dwd_eu.DwdEuDirectProvider().fetch_thunder_signals_named(
            ABRUZZEN, start, ende)["lpi"]
    return meteofrance.MeteoFranceDirectProvider().fetch_thunder_signals_multi(
        [KORSIKA], start, ende)[KORSIKA.name]


#: (Quelle, Art) -> (Fehl-Offsets beim Dienst, erwartete Luecken, Werte wie bisher)
_ANBIETERFAELLE = {
    ("de", "abruffehler"): ({3, 4}, {3, 4}, {1: 7.0, 2: 7.0, 3: None, 4: None, 5: 7.0, 6: 7.0}),
    ("de", "budget"): ({4, 5, 6}, {4, 5, 6}, {1: 7.0, 2: 7.0, 3: 7.0}),
    ("eu", "abruffehler"): ({3, 4}, {3, 4}, {1: 7.0, 2: 7.0, 3: None, 4: None, 5: 7.0, 6: 7.0}),
    ("eu", "budget"): ({4, 5, 6}, {4, 5, 6}, {1: 7.0, 2: 7.0, 3: 7.0, 4: None}),
    ("fr", "abruffehler"): ({3, 4}, {3, 4},
                            {1: 0.25, 2: 0.25, 3: None, 4: None, 5: 0.25, 6: 0.25}),
    ("fr", "budget"): ({4, 5, 6}, {4, 5, 6}, {1: 0.25, 2: 0.25, 3: 0.25, 4: None}),
}


@pytest.mark.parametrize("quelle, art", list(_ANBIETERFAELLE),
                         ids=[f"{q}_{a}" for q, a in _ANBIETERFAELLE])
def test_ac9_anbieter_meldet_genau_die_fehl_offsets(monkeypatch, quelle, art):
    """AC-9: GIVEN der echte Anbieter (ICON-D2, ICON-EU, Météo-France) scheitert an
    einzelnen Stunden (Abruffehler) bzw. das Zeitbudget endet vor dem Fensterende / WHEN
    er abgerufen wird / THEN sind die Werte als dict unveraendert (Altaufrufer) und
    `luecken` enthaelt genau die Fehl-Offsets, nie gelieferte Stunden."""
    fehl_offsets, soll_luecken, soll_werte = _ANBIETERFAELLE[(quelle, art)]
    with _feste_uhr(quelle):
        start = (datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
                 + timedelta(hours=2))
        fehl = {_naiv(start) + timedelta(hours=o) for o in fehl_offsets}
        with _dienste_mit_luecken(monkeypatch, quelle, fehl, budget=art == "budget"):
            signale = _leitsignal_vom_anbieter(quelle, start, 6)
    assert dict(signale) == soll_werte, "Altaufrufer: die Werte haben sich veraendert"
    luecken = getattr(signale, "luecken", None)
    assert luecken == soll_luecken, (
        f"{quelle}_direct meldet als Luecken {luecken!r}, erwartet {sorted(soll_luecken)} "
        f"(Rueckgabe {type(signale).__name__})")
    from providers.base import ThunderSignale

    assert isinstance(signale, ThunderSignale) and isinstance(signale, dict)
    assert isinstance(signale.luecken, frozenset)


def test_ac9_thundersignale_ohne_luecken_ist_ein_gewoehnliches_dict():
    """AC-9: GIVEN ein `ThunderSignale` ohne Angabe von Luecken / WHEN ein Altaufrufer es
    liest / THEN verhaelt es sich wie das dict und `luecken` ist leer."""
    from providers.base import ThunderSignale

    signale = ThunderSignale({1: 0.5, 2: None})
    assert signale == {1: 0.5, 2: None} and signale.get(2) is None
    assert signale.luecken == frozenset()
    assert ThunderSignale({1: None}, luecken={1}).luecken == frozenset({1})


@pytest.mark.parametrize("quelle, art, fehl_index", [
    ("de", "abruffehler", {2, 3}), ("de", "budget", {3, 4, 5}),
    ("eu", "abruffehler", {2, 3}), ("eu", "budget", {3, 4, 5}),
    ("fr", "abruffehler", {2, 3}), ("fr", "budget", {3, 4, 5}),
], ids=lambda x: x if isinstance(x, str) else None)
def test_ac9_anreicherung_markiert_genau_die_betroffenen_stunden(
        monkeypatch, quelle, art, fehl_index):
    """AC-9: GIVEN eine Quelle mit Teilausfall (Abruffehler bzw. Budget-Ende am Ende des
    Fensters) / WHEN die echte Anreicherung laeuft / THEN tragen genau die betroffenen
    Stunden `thunder_gap`, die Reihe selbst nicht `thunder_unavailable`, die uebrigen
    Werte stehen unveraendert."""
    reihe, fehl = _angereichert(monkeypatch, quelle, fehl_index, budget=art == "budget")
    leit = [getattr(dp, _LEITFELD[quelle]) for dp in reihe.data]
    assert [w is None for w in leit] == [i in fehl_index for i in range(6)], f"Aufbau: {leit}"
    assert {w for w in leit if w is not None} == {_WERT[quelle]}
    assert reihe.meta.thunder_unavailable is False
    assert _luecken_an(reihe) == [i in fehl_index for i in range(6)], (
        f"`thunder_gap` je Stunde: {_luecken_an(reihe)}, erwartet an Index {sorted(fehl_index)}")


# ---------------------------------------------------------------------------
# AC-10: Journal
# ---------------------------------------------------------------------------

def _thunder_journal() -> dict[str, list[str]]:
    return {z["path"]: ausgaenge(z["path"]) for z in journal()
            if z["path"].startswith("thunder") and z["path"] != "thunder_budget"}


def test_ac10_teilausfall_bucht_partial(monkeypatch):
    """AC-10: GIVEN ICON-D2 mit zwei fehlenden Stunden / WHEN angereichert wird / THEN
    bucht das Journal je Pfad genau eine Zeile `partial` (Detail: Anzahl fehlender
    Stunden) statt `ok`, und nirgends `unavailable`."""
    from providers.enrichment_health import OUTCOME_PARTIAL

    assert OUTCOME_PARTIAL == "partial"
    _angereichert(monkeypatch, "de", {2, 3})
    assert _thunder_journal() == {"thunder_de_direct": ["partial"], "thunder": ["partial"]}
    details = [z["detail"] for z in journal() if z["outcome"] == "partial"]
    assert details and all(re.search(r"\b2\b", str(d)) for d in details), details


def test_ac10_ohne_luecke_bleibt_ok(monkeypatch):
    """AC-10 (Schutz, darf schon gruen sein): GIVEN ICON-D2 liefert jede Stunde / WHEN
    angereichert wird / THEN bucht das Journal weiter `ok`."""
    _angereichert(monkeypatch, "de", set())
    assert _thunder_journal() == {"thunder_de_direct": ["ok"], "thunder": ["ok"]}


def test_ac10_totalausfall_bleibt_unavailable(monkeypatch):
    """AC-10 (Schutz, darf schon gruen sein): GIVEN ICON-D2 und die Vertretung liefern
    nichts / WHEN angereichert wird / THEN `unavailable` wie bisher, kein `partial`."""
    reihe, _ = _nach_abruf(monkeypatch, BERLIN)
    assert reihe.meta.thunder_unavailable is True
    journal_ = _thunder_journal()
    assert journal_["thunder"] == ["unavailable"]
    assert "partial" not in {a for liste in journal_.values() for a in liste}


# ---------------------------------------------------------------------------
# AC-11: verschmolzene Ankunftsstunde
# ---------------------------------------------------------------------------

def _ankunftspunkte(etappe_luecke: bool, nacht_luecke: bool, *, etappe_traegt: bool):
    """Zwei Punkte derselben Stunde; `etappe_traegt`: der Etappenpunkt ist der tragende
    Punkt von `_merge_hour` (mehr Niederschlag bei gleicher Stufe)."""
    from tests.helpers.briefing_html_sprache_fixture import _dp

    etappe, nacht = _dp(29, ANKUNFT_19_UHR), _dp(29, ANKUNFT_19_UHR)
    (etappe if etappe_traegt else nacht).precip_1h_mm = 2.0
    etappe.thunder_gap, nacht.thunder_gap = etappe_luecke, nacht_luecke
    return [etappe, nacht], (etappe if etappe_traegt else nacht)


@pytest.mark.parametrize("etappe_luecke, nacht_luecke, etappe_traegt, soll", [
    (True, True, True, True),
    (True, False, True, False),
    (False, True, True, False),
    (True, False, False, False),
    (False, True, False, False),
    (False, False, True, False),
], ids=["beide", "nur_tragender_punkt", "nur_anderer_punkt",
        "nur_anderer_punkt_2", "nur_tragender_punkt_2", "keiner"])
def test_ac11_merge_hour_luecke_nur_wenn_alle_punkte_luecke(
        etappe_luecke, nacht_luecke, etappe_traegt, soll):
    """AC-11: GIVEN Segment- und Nachtpunkt derselben Ankunftsstunde / WHEN `_merge_hour`
    sie zusammenfuehrt / THEN ist die Stunde Luecke genau dann, wenn ALLE Punkte
    `thunder_gap` tragen, unabhaengig davon, welcher Punkt der tragende ist."""
    from output.renderers.day_window import _merge_hour

    punkte, tragend = _ankunftspunkte(etappe_luecke, nacht_luecke, etappe_traegt=etappe_traegt)
    zusammen = _merge_hour(punkte)
    assert zusammen.precip_1h_mm == tragend.precip_1h_mm, "Aufbau: falscher tragender Punkt"
    assert bool(getattr(zusammen, "thunder_gap", False)) is soll


def _ankunftszelle(name: str, ausgaben: dict) -> list[str]:
    """Gewitterzelle der Ankunftsstunde (19 Uhr Ortszeit) je Tagestabelle."""
    return [t[s] for t in trip_stellen(name, ausgaben)["stunden"] if "02" not in t
            for s in t if _stunde(s) == "19"]


@pytest.mark.parametrize("name", ["html", "text", "telegram"])
@pytest.mark.parametrize("nacht_luecke", [False, True], ids=["nur_etappe", "beide"])
def test_ac11_ankunftsstunde_im_bericht(name, nacht_luecke):
    """AC-11: GIVEN um 19 Uhr Ortszeit (Ankunft) Gewitter „mittel“ in der Etappe, deren
    Punkt `thunder_gap` traegt / WHEN der Bericht entsteht / THEN steht dort der Wert
    ohne `?`, solange der Nachtpunkt derselben Stunde einen Wert hat, und mit `?`
    dahinter nur, wenn beide Punkte Luecke sind."""
    kw = dict(gewitter={ANKUNFT_19_UHR: MED}, ankunft_utc=ANKUNFT_19_UHR)
    nacht = teilausfall(ANKUNFT_19_UHR) if nacht_luecke else KEIN_AUSFALL
    mit = _ankunftszelle(name, trip_formate(teilausfall(ANKUNFT_19_UHR), nacht=nacht, **kw))
    ohne = _ankunftszelle(name, trip_formate(**kw))
    assert ohne and all("?" not in z and z not in ("-", "–") for z in ohne), (
        f"Aufbau: kein Wert an der Ankunftsstunde {ohne}")
    soll = [z + "?" for z in ohne] if nacht_luecke else ohne
    assert mit == soll


# ---------------------------------------------------------------------------
# AC-12: Totalausfall-Saetze und Normalbetrieb unveraendert (Schutz)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name", TRIP)
def test_ac12_totalausfall_satz_bleibt_bei_zusaetzlichem_teilausfall(name):
    """AC-12 (Schutz, darf schon gruen sein): GIVEN die berichtete Etappe faellt ganz aus,
    die Nacht am Ziel hat nur einzelne Luecken / WHEN der Satz entsteht / THEN steht nur
    der Totalausfall-Satz aus #3903 im Wortlaut."""
    ausgaben = trip_formate(AUSFALL, nacht=teilausfall(20, 21))
    assert _saetze(ausgaben[name]) == [_satz(name, FEHLT["de"])]


@pytest.mark.parametrize("fall", ["trip_ruhig", "orte_ruhig", "trip_gewitter", "orte_gewitter"])
def test_ac12_ohne_luecke_zeichengleich(fall):
    """AC-12 (Schutz, darf schon gruen sein): ohne Luecke zeichengleich zur Referenz."""
    assert _abdruck(_fall(fall, "de")) == _referenz(fall, "de")


def test_ac12_abgewaehltes_gewitter_mit_teilausfall_zeichengleich():
    """AC-12 (Schutz, darf schon gruen sein): GIVEN Gewitter abgewaehlt und ein
    Teilausfall / WHEN berichtet wird / THEN zeichengleich zum Bericht ohne Luecke."""
    trip = trip_formate(teilausfall(*MITTAG_UTC), abgewaehlt=True)
    assert _abdruck(trip) == _referenz("trip_abgewaehlt", "de")
    orte = orte_formate(ORTE_TEIL, ohne_gewitter_in=_ALLE_BEREICHE)
    assert _abdruck(orte) == _referenz("orte_abgewaehlt", "de")


@pytest.mark.parametrize("alt, neu", [(KEIN_AUSFALL, teilausfall(11, 12)),
                                      (teilausfall(11, 12), KEIN_AUSFALL)])
def test_ac12_alarmentscheidung_bleibt(alt, neu):
    """AC-12 (Schutz, darf schon gruen sein): die Aenderungserkennung entscheidet mit und
    ohne Teilausfall gleich; ein Wechsel des Merkmals allein ist keine Aenderung."""
    from services.weather_change_detection import WeatherChangeDetectionService

    def aenderungen(a, b):
        return [(x.metric, x.old_value, x.new_value) for x in
                WeatherChangeDetectionService().detect_changes(
                    trip_etappe(a, {11: MED}), trip_etappe(b, {11: MED}))
                if not x.metric.endswith("_onset_utc")]

    assert aenderungen(alt, neu) == aenderungen(KEIN_AUSFALL, KEIN_AUSFALL) == []


# ---------------------------------------------------------------------------
# AC-13: Luecke nur an der Folge-Etappe Sa
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name", TRIP)
def test_ac13_punkt_luecke_nur_an_der_folge_etappe(name):
    """AC-13: GIVEN nur die Folge-Etappe am Sa hat Punkte mit `thunder_gap` (kein
    Totalausfall) / WHEN der Zeitplaner die Ausblickzeilen baut und der Bericht entsteht
    / THEN traegt nur die Ausblickszelle Sa `?`, die berichtete Etappe bleibt unveraendert,
    und der Satz nennt „Sa ohne Daten“ ohne Uhrzeit."""
    from services.trip_report_scheduler import _gewitter_ausgefallen

    folge_etappen = {"Fr": trip_etappe(), "Sa": trip_etappe(teilausfall(12, 13)),
                     "So": trip_etappe()}
    zeilen = {tag: _gewitter_ausgefallen(seg) for tag, seg in folge_etappen.items()}
    assert zeilen == {"Fr": False, "Sa": True, "So": False}, (
        f"Ausblickzeilen-Merkmal je Tag {zeilen}: die Punkt-Luecke der Folge-Etappe zaehlt nicht")
    folge = tuple(tag for tag, aus in zeilen.items() if aus)
    mit, ohne = trip_formate(folge=folge), trip_formate()
    stellen, bestand = trip_stellen(name, mit), trip_stellen(name, ohne)
    assert stellen["ausblick"] == {**bestand["ausblick"], "Sa": "?"}
    assert (stellen["wert"], stellen["stunden"]) == (bestand["wert"], bestand["stunden"])
    satz = _satz(name, LUECKENHAFT["de"].format("Sa"))
    assert _saetze(mit[name]) == [satz]
    assert not re.search(r"\d+\s*Uhr", satz)


def test_ac13_trendzeile_ohne_luecke_und_bei_totalausfall():
    """AC-13 (Schutz, darf schon gruen sein): gesunde Folge-Etappe `False`, Totalausfall
    weiter `True`; der Schluesselname der Trendzeile bleibt `thunder_unavailable`."""
    from services.trip_report_scheduler import _gewitter_ausgefallen

    assert _gewitter_ausgefallen(trip_etappe()) is False
    assert _gewitter_ausgefallen(trip_etappe(AUSFALL)) is True
    assert all("thunder_unavailable" in z for z in ausblick_zeilen())


# ---------------------------------------------------------------------------
# Fix-Runde 1 (Adversary F001-F003)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name", TRIP)
@pytest.mark.parametrize("nacht_luecke", [False, True], ids=["nacht_belegt", "beide"])
def test_f001_ankunftsstunde_im_satz_nur_wenn_alle_punkte_luecke(name, nacht_luecke):
    """AC-11 im Satz: GIVEN die Etappe traegt an der Ankunftsstunde (19 Uhr) eine Luecke
    / WHEN die Nacht dieselbe Stunde mit Wert belegt / THEN steht kein Satz (sonst keine
    Luecke); tragen beide Punkte die Luecke, nennt der Satz „heute 19 Uhr“."""
    nacht = teilausfall(ANKUNFT_19_UHR) if nacht_luecke else KEIN_AUSFALL
    ausgaben = trip_formate(teilausfall(ANKUNFT_19_UHR), nacht=nacht,
                            ankunft_utc=ANKUNFT_19_UHR)
    soll = [_satz(name, LUECKENHAFT["de"].format("heute 19 Uhr"))] if nacht_luecke else []
    assert _saetze(ausgaben[name]) == soll


#: Samstag im Orte-Ausblick (Ausblick ab 30.10.2026); 11 und 12 Uhr Ortszeit ohne Daten.
SAMSTAG = date(2026, 10, 31)
ORTE_FOLGETAG = {"Innsbruck": KEIN_AUSFALL, "Seefeld": teilausfall(10, 11, tag=SAMSTAG)}


@pytest.mark.parametrize("name", ORTE)
def test_f002_orte_folgetag_zelle_und_satz(name):
    """Wie AC-13 im Trip: GIVEN Seefeld hat nur am Ausblickstag Sa Luecken / WHEN der
    Orte-Bericht entsteht / THEN traegt die Ausblickszelle Sa `?`, Werte und Stunden
    bleiben, und der Satz nennt „Sa“ ohne Uhrzeit, mit Ortsnamen."""
    mit, ohne = orte_formate(ORTE_FOLGETAG), orte_formate(ORTE_GESUND)
    stellen = orte_stellen(name, mit, "Seefeld")
    bestand = orte_stellen(name, ohne, "Seefeld")
    assert stellen["ausblick"] == {**bestand["ausblick"], "Sa": "?"}
    assert (stellen["wert"], stellen["stunden"]) == (bestand["wert"], bestand["stunden"])
    assert _saetze(mit[name]) == [_satz(name, LUECKENHAFT["de"].format("Sa"), "Seefeld")]


@pytest.mark.parametrize("name", ORTE)
def test_f002_orte_folgetag_ohne_gewitter_im_ausblick_kein_kuerzel(name):
    """GIVEN Luecke nur am Ausblickstag Sa, der Ausblick zeigt aber kein Gewitter / WHEN
    der Orte-Bericht entsteht / THEN steht kein Satz: nie ein Satz ohne sichtbares `?`."""
    ausgaben = orte_formate(ORTE_FOLGETAG, ohne_gewitter_in=("ausblick",))
    assert _saetze(ausgaben[name]) == []


@pytest.mark.parametrize("max_chars", [160, None], ids=["sms", "premium_sms"])
@pytest.mark.parametrize("telegram", [False, True], ids=["text", "telegram_kurzform"])
def test_f003_orte_sms_fragezeichen_bei_punkt_luecke(telegram, max_chars):
    """GIVEN nur einzelne Stunden von Seefeld tragen `thunder_gap` (kein Totalausfall) /
    WHEN Orte-SMS, Premium-SMS bzw. Telegram-Kurzform entstehen / THEN traegt nur
    Seefelds Gewitterwert `TH:?`, Innsbruck bleibt unveraendert."""
    import dataclasses as dc

    from output.renderers.channel_layout import CHANNEL_LIMITS
    from output.renderers.comparison import render_compare_sms
    from tests.helpers.gewitterquellen import orte_ergebnis

    grenze = max_chars or CHANNEL_LIMITS["premium_sms"]["max_chars"]

    def orte(luecke: bool) -> list[str]:
        ergebnis = orte_ergebnis(None)
        for ort in ergebnis.locations:
            ort.hourly_data = [dc.replace(p, thunder_level=ThunderLevel.NONE,
                                          thunder_gap=luecke and ort.location.name == "Seefeld"
                                          and p.ts.hour == 11)
                               for p in ort.hourly_data]
        text = render_compare_sms(ergebnis, telegram=telegram, max_chars=grenze)
        return re.split(r"(?=\bO\d\b)", text)[1:]

    ohne, mit = orte(False), orte(True)
    th = [[w for w in teil.split() if w.startswith("TH:")] for teil in ohne]
    assert th == [["TH:-"], ["TH:-"]], ohne
    assert mit == [ohne[0], ohne[1].replace("TH:-", "TH:?")]


# ---------------------------------------------------------------------------
# Fix-Runde 2 (Adversary F007, F008)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name", ORTE)
def test_f007_orte_heute_fenster_nur_wenn_werte_oder_stunden_gewitter_zeigen(name):
    """GIVEN Seefeld fehlen heute 12 bis 16 Uhr, Werte und Stundenverlauf zeigen kein
    Gewitter, der Ausblick schon / WHEN der Orte-Bericht entsteht / THEN steht kein Satz:
    das heute-Fenster waere nirgends als `?` sichtbar."""
    ausgaben = orte_formate(ORTE_TEIL, ohne_gewitter_in=("werte", "stunden"))
    assert _saetze(ausgaben[name]) == []


@pytest.mark.parametrize("name", ORTE)
def test_f007_orte_nur_folgetage_wenn_nur_der_ausblick_gewitter_zeigt(name):
    """GIVEN Seefeld fehlen 12 und 13 Uhr an JEDEM Tag (heute und Ausblick), nur der
    Ausblick zeigt Gewitter / WHEN der Orte-Bericht entsteht / THEN nennt der Satz nur
    die Folgetage „Fr, Sa, So“, kein heute-Fenster."""
    ausgaben = orte_formate({"Innsbruck": KEIN_AUSFALL, "Seefeld": teilausfall(11, 12)},
                            ohne_gewitter_in=("werte", "stunden"))
    assert _saetze(ausgaben[name]) == [
        _satz(name, LUECKENHAFT["de"].format("Fr, Sa, So"), "Seefeld")]


@pytest.mark.parametrize("hinweis", [True, False], ids=["hinweis_an", "hinweis_aus"])
def test_f008_orte_telegram_ohne_vertretungshinweis_kein_satz(hinweis):
    """GIVEN Seefelds Gewitterquelle ist ausgefallen / WHEN die Orte-Telegram-Nachrichten
    mit bzw. ohne Vertretungshinweis (`show_fallback_notice`) entstehen / THEN steht der
    Satz nur mit eingeschaltetem Hinweis (wie Mail, #3903 AC-10)."""
    from app.models import ForecastMeta, Provider
    from output.renderers.comparison import render_compare_telegram
    from tests.helpers.gewitterquellen import orte_ergebnis

    meta = ForecastMeta(provider=Provider.OPENMETEO, model="icon_seamless", grid_res_km=2.2)
    meta.thunder_unavailable = True
    nachrichten = render_compare_telegram(orte_ergebnis(meta), show_fallback_notice=hinweis)
    assert _saetze(nachrichten) == ([_satz("telegram", FEHLT["de"])] if hinweis else [])
