"""TDD RED -- #3712 (Scheibe C aus #3710): Trip-Telegram, erste Nachricht mit
"Achtung"-Block, Wertzeilen "Auf einen Blick", aufklappbare Datenhinweise,
Ausblick als ``<pre>``-Tabelle.

SPEC: docs/specs/modules/feat_3712_trip_telegram_achtung.md (AC-1 bis AC-15;
AC-16 Staging-Pruefung in ``test_3712_telegram_pruefung_achtung.py``)

Nachweisform: echter Einstieg ``TripReportFormatter.format_email`` (einziger
Produktiv-Aufrufer, ``report.telegram_bubbles``) bzw. der Renderer selbst ueber
die bestehende Golden-Fixture; Versand (AC-13/AC-15) ueber den echten
``NotificationService.send_trip_report`` gegen einen lokalen Fake-Telegram-HTTP-
Server. Erwartungen kommen aus unabhaengigen Orakeln (Ampel-Funktionen, Katalog,
geteilte Hinweis-Bausteine), nicht aus dem Pruefling. Kein Mock()/patch().

Struktur der ersten Nachricht (Spec "Implementation Details"):

    <b>🥾 {Trip}</b>
    {Briefing-Art} · {Datum}[ · Wetterlage: {Label}]
    (leer)
    [amtliche Warnungen nicht abrufbar] [Starkregen-Hinweis]
    <b>Achtung</b> + Zeilen   ODER   ✅ nichts Auffälliges
    (leer)
    <b>Auf einen Blick</b> + Wertzeilen
    <blockquote expandable><b>Hinweise zu den Daten</b> ...</blockquote>
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

import pytest

from app.ampel import ampel_stufe, resolve_ampel, thunder_color
from app.metric_catalog import get_metric
from i18n import t
from tests.tdd._3710_steckbrief_helfer import AMPELPUNKTE, html_fehler, klartext
from tests.tdd._3712_trip_fixture import (
    METRIKEN_GEWITTER, METRIKEN_SIEBEN, TAG, TRIP_NAME, display_config, golden_bubbles,
    kanaele, nachrichten, orte_telegram, referenz, report, report_nachtgewitter, segmente,
)

TEXT = {
    "de": {"blick": "Auf einen Blick", "hinweise": "Hinweise zu den Daten",
           "wetterlage": "Wetterlage", "ruhig": "✅ nichts Auffälliges", "achtung": "Achtung",
           "stunde": " · 15 Uhr"},
    "en": {"blick": "At a glance", "hinweise": "Notes on the data",
           "wetterlage": "Air mass", "ruhig": "✅ nothing notable", "achtung": None,
           "stunde": " · 15:00"},
}
PUNKT = {"yellow": "🟡", "orange": "🟠", "red": "🔴"}
RANG = {"yellow": 1, "orange": 2, "red": 3}
_BQ = re.compile(r"<blockquote expandable>(.*?)</blockquote>", re.S)
_UEBERSCHRIFT = re.compile(r"<b>[^<]+</b>")
_STUNDE = re.compile(r" · \d{1,2}(?: Uhr|:00)")


# ---------------------------------------------------------------------------
# Leser der ersten Nachricht (Struktur laut Spec)
# ---------------------------------------------------------------------------


def _norm(text: str) -> str:
    return " ".join(text.split())


def _label(mid: str, lang: str) -> str:
    return get_metric(mid).label(lang)


def _ohne_punkt(k: str) -> str:
    for p in AMPELPUNKTE:
        if k.startswith(p + " "):
            return k[len(p) + 1:]
    return k


def _metrik_der_zeile(zeile: str, lang: str, kandidaten) -> str | None:
    """Kennung der Wertzeile "[Punkt ]Symbol Label Wert" (laengstes Label gewinnt,
    "Wind" trifft nicht "Wind gusts")."""
    k = _ohne_punkt(klartext(zeile))
    for mid in sorted(kandidaten, key=lambda m: -len(_label(m, lang))):
        kopf = f"{get_metric(mid).symbol} {_label(mid, lang)}"
        if k == kopf or k.startswith(kopf + " "):
            return mid
    return None


def _wert(zeile: str, mid: str, lang: str) -> str:
    k = _ohne_punkt(klartext(zeile))
    return k[len(f"{get_metric(mid).symbol} {_label(mid, lang)} "):]


class Erste:
    """Zerlegt die erste Nachricht; jede fehlende Pflichtstruktur ist ein klarer Fehler."""

    def __init__(self, msg: str, lang: str = "de") -> None:
        self.msg, self.lang = msg, lang
        self.bloecke = _BQ.findall(msg)
        sicht = _BQ.sub("", msg)
        self.zeilen = sicht.split("\n")
        blick_kopf = f"<b>{TEXT[lang]['blick']}</b>"
        assert blick_kopf in self.zeilen, (
            f"erste Nachricht ohne Block {blick_kopf!r} (#3712: Kurzuebersicht wandert in die "
            f"erste Nachricht):\n{msg}")
        i = self.zeilen.index(blick_kopf)
        self.blick = [z for z in self.zeilen[i + 1:] if z.strip()]
        oben = self.zeilen[:i]
        assert len(oben) >= 4 and oben[2] == "", f"Kopf (2 Zeilen) + Leerzeile erwartet:\n{msg}"
        self.kopf = oben[:2]
        rest = oben[3:]
        ruhig = TEXT[lang]["ruhig"]
        self.ruhig = ruhig in rest
        kopf_idx = next((n for n, z in enumerate(rest) if _UEBERSCHRIFT.fullmatch(z)), None)
        ende = kopf_idx if kopf_idx is not None else (rest.index(ruhig) if self.ruhig else len(rest))
        self.hinweise = [z for z in rest[:ende] if z.strip()]
        self.achtung_kopf = rest[kopf_idx] if kopf_idx is not None else None
        self.achtung: list[str] = []
        if kopf_idx is not None:
            for z in rest[kopf_idx + 1:]:
                if not z.strip():
                    break
                self.achtung.append(z)
        self.rest = rest

    def blick_je_metrik(self, kandidaten) -> dict[str, str]:
        out: dict[str, str] = {}
        for z in self.blick:
            mid = _metrik_der_zeile(z, self.lang, kandidaten)
            assert mid is not None, f"Wertzeile ohne 'Symbol Label Wert' ({kandidaten}): {z!r}"
            assert mid not in out, f"{mid} steht doppelt in 'Auf einen Blick': {self.blick}"
            out[mid] = z
        return out


def _erste(lage: str = "gewitter", lang: str = "de", **kw) -> Erste:
    return Erste(nachrichten(lage, lang=lang, **kw)[0], lang)


def _ampel():
    return resolve_ampel(display_config())


def _soll_stufen_gewitter() -> dict[str, str | None]:
    """Unabhaengiges Orakel: schlimmster Wert der Lage "gewitter" im Tagesfenster
    (Fixture-Wahrheit) durch die Abo-Ampel ("allgemein")."""
    from app.models import ThunderLevel

    a = _ampel()
    soll = {
        "temperature": ampel_stufe(a, "temperature", 14.0),
        "wind": ampel_stufe(a, "wind", 52.0),
        "gust": ampel_stufe(a, "gust", 88.0),
        "precipitation": ampel_stufe(a, "precipitation", 22.0),
        "rain_probability": ampel_stufe(a, "rain_probability", 95.0),
        "thunder": thunder_color(ThunderLevel.HIGH, a),
        "cloud_total": ampel_stufe(a, "cloud_total", 95.0),
        "visibility": ampel_stufe(a, "visibility", 1500.0),
        "freezing_level": ampel_stufe(a, "freezing_level", 3200.0),
    }
    # Vorbedingung der Fixture (sonst prueft der Test nichts):
    assert soll["gust"] == "red" and soll["wind"] == "orange" and soll["visibility"] == "yellow"
    assert soll["temperature"] in (None, "green") and soll["freezing_level"] in (None, "green")
    return {m: (s if s in PUNKT else None) for m, s in soll.items()}


# ═══════════════════════════ AC-1 ════════════════════════════════════════════


def test_ac1_kopf_fetter_tripname_briefingart_datum_wetterlage():
    """AC-1: Given ein deutsches Trip-Briefing mit Wetterlage / When das Telegram im Stil
    rich erzeugt wird / Then beginnt die erste Nachricht mit ``<b>🥾 Trip</b>``, der Zeile
    "Briefing-Art · Datum · Wetterlage: Label" und einer Leerzeile; "WL:" nirgends."""
    from output.renderers.briefing_typ import briefing_typ
    from i18n.format import fmt_date_numeric

    msgs = nachrichten("gewitter", stability=True)
    zeilen = msgs[0].split("\n")
    assert zeilen[0] == f"<b>🥾 {TRIP_NAME}</b>", f"erste Zeile: {zeilen[0]!r}\n{msgs[0]}"
    teile = zeilen[1].split(" · ")
    assert len(teile) == 3, f"'Art · Datum · Wetterlage: X' erwartet, war {zeilen[1]!r}"
    assert briefing_typ("morning", "de") in teile[0], f"Briefing-Art fehlt: {zeilen[1]!r}"
    assert teile[1] == fmt_date_numeric(TAG, "de"), f"Datum: {zeilen[1]!r}"
    assert teile[2] == "Wetterlage: FRAGIL", f"Wetterlage: {zeilen[1]!r}"
    assert zeilen[2] == "", f"Leerzeile nach dem Kopf fehlt: {zeilen[:4]}"
    for i, m in enumerate(msgs):
        assert "WL:" not in m, f"Nachricht {i} enthaelt noch 'WL:':\n{m}"


def test_ac1_tripname_escaped_html_gueltig():
    """AC-1 (Escaping, ADR-0012): Given ein Trip-Name mit "&" und "<>" / Then steht er
    escaped im fetten Kopf und die erste Nachricht ist gueltiges Telegram-HTML."""
    msgs = nachrichten("gewitter", trip_name="A & <B>")
    assert msgs[0].split("\n")[0] == "<b>🥾 A &amp; &lt;B&gt;</b>", msgs[0][:120]
    assert html_fehler(msgs[0]) == [], f"{html_fehler(msgs[0])}\n{msgs[0]}"


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac1_wetterlage_label_byte_genau_durchgereicht(lang):
    """AC-1/AC-2 (F004): Given ein Wetterlage-Label in gemischter Schreibweise
    ("Fragil-Test") / Then steht es Zeichen fuer Zeichen hinter "Wetterlage:"/"Air mass:"
    -- weder gross geschrieben noch uebersetzt (Protokoll-Token).

    Direkt ueber den Telegram-Renderer (``render_telegram_bubbles``): die Mail-Renderer
    im gemeinsamen Einstieg ``format_email`` kennen nur die drei Bestands-Labels
    (STABIL/WECHSELHAFT/FRAGIL) und wuerden an einem anderen Label scheitern."""
    from output.renderers.narrow import render_telegram_bubbles
    from tests.tdd._3712_trip_fixture import TZ, stabilitaet

    segs = segmente("ruhig")
    bubbles = render_telegram_bubbles(
        segments=segs, seg_tables=[[] for _ in segs], dc=display_config(METRIKEN_SIEBEN),
        report_type="morning", tz=TZ, trip_name=TRIP_NAME,
        stability_result=stabilitaet("Fragil-Test"), lang=lang)
    zeile = bubbles[0].text.split("\n")[1]
    assert zeile.split(" · ")[-1] == f"{TEXT[lang]['wetterlage']}: Fragil-Test", zeile


# ═══════════════════════════ AC-2 ════════════════════════════════════════════


def test_ac2_englisch_air_mass_at_a_glance_notes_on_the_data():
    """AC-2: Given ein englischsprachiger Nutzer / When das Telegram erzeugt wird / Then
    "Air mass: Label" (Label unuebersetzt), "At a glance", "Notes on the data" -- kein
    deutsches Wort der neuen Texte. (Katalog-Paritaet: tests/unit/test_i18n_katalog_paritaet.py)"""
    msgs = nachrichten("gewitter", lang="en", stability=True, warnungen=1)
    e = Erste(msgs[0], "en")
    assert e.kopf[1].split(" · ")[-1] == "Air mass: FRAGIL", e.kopf
    assert e.achtung_kopf is not None and e.achtung, f"englischer Achtung-Block fehlt:\n{msgs[0]}"
    assert len(e.bloecke) == 1 and e.bloecke[0].startswith("<b>Notes on the data</b>"), e.bloecke
    for deutsch in ("Auf einen Blick", "Hinweise zu den Daten", "Wetterlage", "Achtung",
                    "nichts Auffälliges", "Uhr"):
        assert deutsch not in klartext(msgs[0]), f"deutsches Wort {deutsch!r} im EN-Text:\n{msgs[0]}"


# ═══════════════════════════ AC-3 ════════════════════════════════════════════


def _segmente_soll(lang: str) -> dict[str, str]:
    """Segmente, deren Stundenzeilen (Fixture: Segment 1 04-11 ruhig, Segment 2 11-14,
    Ziel 14-15) die Groesse gelb oder schlechter erreichen."""
    ziel = t("telegram.segment.ziel", lang)
    beide = f"Segment 2, {ziel}"
    return {"wind": beide, "gust": beide, "precipitation": beide, "rain_probability": beide,
            "thunder": beide, "cloud_total": beide, "visibility": "Segment 2"}


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac3_achtung_zeilen_punkt_symbol_fett_stunde_segmente_sortiert(lang):
    """AC-3: Given Werte gelb oder schlechter (Konzept Szenario 1) / When die erste
    Nachricht erzeugt wird / Then steht unter der fetten Ueberschrift je solchem Wert eine
    Zeile mit Ampelpunkt, Symbol, ausgeschriebenem Namen, fettem Wert, Uhrzeit und den
    betroffenen Segmenten, vom schaerfsten Wert abwaerts."""
    soll_stufe = _soll_stufen_gewitter()
    e = _erste("gewitter", lang)
    if lang == "de":
        assert e.achtung_kopf == "<b>Achtung</b>", f"Ueberschrift: {e.achtung_kopf!r}\n{e.msg}"
    assert e.achtung_kopf is not None, f"Achtung-Ueberschrift fehlt:\n{e.msg}"
    assert not e.ruhig, "'nichts Auffaelliges' trotz Werten ab gelb"

    erwartet = {m for m, s in soll_stufe.items() if s}
    gefunden = {}
    for z in e.achtung:
        mid = _metrik_der_zeile(z, lang, METRIKEN_GEWITTER)
        assert mid is not None, f"Achtung-Zeile ohne 'Punkt Symbol Label': {z!r}"
        gefunden[mid] = z
    assert set(gefunden) == erwartet, (
        f"Achtung muss genau die Werte ab gelb tragen: {sorted(gefunden)} != {sorted(erwartet)}")

    segmente_soll = _segmente_soll(lang)
    raenge = []
    for mid, z in gefunden.items():
        punkt = PUNKT[soll_stufe[mid]]
        sym = get_metric(mid).symbol
        assert z.startswith(f"{punkt} {sym} "), f"{mid}: erwartet '{punkt} {sym} ...', war {z!r}"
        assert "<b>" in z and "</b>" in z, f"{mid}: Wert nicht fett: {z!r}"
        assert not re.search(r"@\d", klartext(z)), f"{mid}: '@Stunde' statt Uhrzeit: {z!r}"
        assert klartext(z).endswith(" · " + segmente_soll[mid]), (
            f"{mid}: Segmentzusatz ' · {segmente_soll[mid]}' erwartet: {z!r}")
        assert "Segment 1" not in klartext(z), f"{mid}: Segment 1 ist ruhig (erfunden): {z!r}"
        raenge.append(RANG[soll_stufe[mid]])
    boeen = gefunden["gust"]
    fett = "".join(re.findall(r"<b>(.*?)</b>", boeen))
    assert "88" in fett, f"Boeen-Spitze 88 muss fett sein: {boeen!r}"
    assert TEXT[lang]["stunde"] in klartext(boeen), f"Uhrzeit der Spitze fehlt: {boeen!r}"
    reihenfolge = [RANG[soll_stufe[_metrik_der_zeile(z, lang, METRIKEN_GEWITTER)]]
                   for z in e.achtung if _metrik_der_zeile(z, lang, METRIKEN_GEWITTER)]
    assert reihenfolge == sorted(reihenfolge, reverse=True), (
        f"nicht vom schaerfsten Wert abwaerts sortiert: {e.achtung}")


def test_ac3_kein_segment_erfinden_wert_nur_nach_ankunft():
    """AC-3 / Known Limitation: Given ein Gewitter erst nach der Ankunft (im
    Tagesfenster, in keiner Segment-Stundenzeile) / Then steht die Achtung-Zeile OHNE
    Segmentzusatz -- identisch zur Blick-Zeile, nie ein Segment erfunden."""
    msgs = list(report_nachtgewitter().telegram_bubbles)
    e = Erste(msgs[0])
    gewitter = [z for z in e.achtung if _metrik_der_zeile(z, "de", METRIKEN_SIEBEN) == "thunder"]
    assert len(gewitter) == 1, f"Gewitter (mittel) gehoert in den Achtung-Block:\n{msgs[0]}"
    blick = e.blick_je_metrik(METRIKEN_SIEBEN)["thunder"]
    assert gewitter[0] == blick, (
        f"ohne Segment-Treffer kein Zusatz: Achtung {gewitter[0]!r} != Blick {blick!r}")
    assert "Segment" not in klartext(gewitter[0]) and "Ziel" not in klartext(gewitter[0])


# ═══════════════════════════ AC-4 ════════════════════════════════════════════


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac4_ruhige_lage_nichts_auffaelliges_ohne_achtung(lang):
    """AC-4: Given kein Wert ab gelb und keine amtliche Warnung / When die erste Nachricht
    erzeugt wird / Then steht "✅ nichts Auffälliges" (EN "✅ nothing notable") statt des
    Achtung-Blocks, keine Ueberschrift "Achtung", kein Ampelpunkt."""
    msgs = nachrichten("ruhig", lang=lang)
    e = Erste(msgs[0], lang)
    assert TEXT[lang]["ruhig"] in e.zeilen, f"{TEXT[lang]['ruhig']!r} fehlt:\n{msgs[0]}"
    assert e.achtung_kopf is None and not e.achtung, f"Achtung-Block trotz ruhiger Lage:\n{msgs[0]}"
    assert "<b>Achtung</b>" not in msgs[0]
    assert not any(p in _BQ.sub("", msgs[0]) for p in AMPELPUNKTE), f"Ampelpunkt:\n{msgs[0]}"
    assert len(e.kopf[1].split(" · ")) == 2, f"ohne Wetterlage nur 'Art · Datum': {e.kopf[1]!r}"


# ═══════════════════════════ AC-5 ════════════════════════════════════════════


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac5_achtung_zeile_gleich_blick_zeile(lang):
    """AC-5: Given ein Wert ab gelb / Then ist der Text seiner Achtung-Zeile Zeichen fuer
    Zeichen seine Blick-Zeile (nur gefolgt vom Segmentzusatz) -- nie 91 oben, 90 unten."""
    e = _erste("gewitter", lang)
    blick = e.blick_je_metrik(METRIKEN_GEWITTER)
    werte = [z for z in e.achtung if _metrik_der_zeile(z, lang, METRIKEN_GEWITTER)]
    assert werte, f"keine Achtung-Wertzeilen:\n{e.msg}"
    for z in werte:
        mid = _metrik_der_zeile(z, lang, METRIKEN_GEWITTER)
        b = blick[mid]
        assert z == b or z.startswith(b + " · "), (
            f"{mid}: Achtung-Zeile weicht von der Blick-Zeile ab:\n  Achtung {z!r}\n  Blick   {b!r}")
        assert any(b.startswith(p + " ") for p in AMPELPUNKTE), (
            f"{mid}: Blick-Zeile eines Werts ab gelb ohne Ampelpunkt: {b!r}")


# ═══════════════════════════ AC-6 ════════════════════════════════════════════


def test_ac6_warnung_allein_genuegt_zeile_im_achtung_block_keine_warn_nachricht():
    """AC-6: Given eine amtliche Warnung (Trip-Telegram-Schwelle) ohne auffaelligen Wert /
    Then steht sie als "Ampelpunkt <b>Ereignis</b> · Zeitraum" im Achtung-Block, es gibt
    keine eigene Warn-Nachricht mehr (Kopf + 3 Segmente + Aktionen = 5 Nachrichten)."""
    from output.renderers.alert.official_alerts import _level_emoji

    msgs = nachrichten("ruhig", warnungen=1, metriken=METRIKEN_SIEBEN)
    e = Erste(msgs[0])
    assert e.achtung_kopf == "<b>Achtung</b>", f"Warnung allein muss Achtung ausloesen:\n{msgs[0]}"
    assert not e.ruhig, "'nichts Auffaelliges' trotz Warnung"
    assert len(e.achtung) == 1, f"genau die Warnzeile erwartet: {e.achtung}"
    zeile = e.achtung[-1]
    assert re.match(rf"^{re.escape(_level_emoji(3))} <b>Gewitter</b> · ", zeile), zeile
    assert re.search(r"12:00.*18:00", klartext(zeile)), f"Zeitraum 12-18 Uhr fehlt: {zeile!r}"
    praefix = t("telegram.warnung.praefix", "de")
    assert not any(praefix in m for m in msgs), f"eigene Warn-Nachricht ({praefix!r}) noch da"
    assert len(msgs) == 5, f"5 Nachrichten erwartet, waren {len(msgs)}: {[m[:30] for m in msgs]}"


def test_ac6_warnzeile_steht_am_ende_des_achtung_blocks():
    """AC-6: Given Werte ab gelb UND eine Warnung / Then folgt die Warnzeile nach allen
    Wertzeilen als letzte Zeile des Achtung-Blocks."""
    e = _erste("gewitter", warnungen=1)
    assert e.achtung, f"Achtung-Block fehlt:\n{e.msg}"
    assert re.match(r"^\S+ <b>Gewitter</b> · ", e.achtung[-1]), f"Warnzeile nicht am Ende: {e.achtung}"
    assert all(_metrik_der_zeile(z, "de", METRIKEN_GEWITTER) for z in e.achtung[:-1]), e.achtung


#: Ereignisname mit HTML-Sonderzeichen (Adversary F001): "Wind" steckt im Label,
#: also ersetzt das Label das Typ-Wort (``_display_label`` Fall a) und kommt roh an.
EREIGNIS_ROH = "Wind & <Sturm>"
EREIGNIS_ESC = "Wind &amp; &lt;Sturm&gt;"


def test_ac6_warnzeile_ereignisname_escaped_trip():
    """AC-6 (Escaping, ADR-0012, F001): Given eine amtliche Warnung mit Ereignis
    "Wind & <Sturm>" / Then steht im Achtung-Block des Trip-Telegrams
    ``<b>Wind &amp; &lt;Sturm&gt;</b>``, nirgends roh "<Sturm>", gueltiges HTML."""
    from tests.tdd._3712_trip_fixture import STAGE_NAME, TZ, warnung
    from output.renderers.trip_report import TripReportFormatter

    msgs = list(TripReportFormatter().format_email(
        segmente("ruhig", alerts=[warnung(label=EREIGNIS_ROH, hazard="wind")]),
        trip_name=TRIP_NAME, report_type="morning", display_config=display_config(METRIKEN_SIEBEN),
        tz=TZ, stage_name=STAGE_NAME, lang="de",
    ).telegram_bubbles)
    e = Erste(msgs[0])
    assert e.achtung_kopf == "<b>Achtung</b>" and e.achtung, f"Achtung-Block fehlt:\n{msgs[0]}"
    assert f"<b>{EREIGNIS_ESC}</b>" in e.achtung[-1], f"Warnzeile nicht escaped: {e.achtung}"
    for i, m in enumerate(msgs):
        assert "<Sturm>" not in m, f"Nachricht {i} enthaelt rohes '<Sturm>':\n{m}"
    assert html_fehler(msgs[0]) == [], f"{html_fehler(msgs[0])}\n{msgs[0]}"


def test_ac6_warnzeile_ereignisname_escaped_orte():
    """AC-6 (F001, geteilter Baustein ``warn_zeile``): Given dieselbe Warnung an einem
    Ort des Orte-Telegrams / Then steht ``<b>Wind &amp; &lt;Sturm&gt;</b>`` in dessen
    Ortsnachricht, nirgends roh "<Sturm>", gueltiges HTML."""
    import dataclasses
    from datetime import datetime, timezone

    from services.official_alerts.models import OfficialAlert
    from tests.tdd._3710_steckbrief_helfer import nachrichten as orte_nachrichten
    from tests.tdd._telegram_orte_fixtures import ZEHN, preset, voll_result

    alarm = OfficialAlert(
        source="geosphere", hazard="wind", level=3, label=EREIGNIS_ROH,
        valid_from=datetime(2026, 10, 29, 11, 0, tzinfo=timezone.utc),
        valid_to=datetime(2026, 10, 29, 19, 0, tzinfo=timezone.utc), region_label="Osttirol",
    )
    result = voll_result()
    orte = list(result.locations)
    orte[1] = dataclasses.replace(orte[1], official_alerts=[alarm])
    msgs = orte_nachrichten(preset(ZEHN), result=dataclasses.replace(result, locations=orte))
    treffer = [m for m in msgs[1:] if any(z.startswith(p + f" <b>{EREIGNIS_ESC}</b>")
                                          for z in m.split("\n") for p in AMPELPUNKTE)]
    assert len(treffer) == 1, f"genau eine Ortsnachricht mit escapter Warnzeile erwartet:\n{msgs}"
    for i, m in enumerate(msgs):
        assert "<Sturm>" not in m, f"Nachricht {i} enthaelt rohes '<Sturm>':\n{m}"
        assert html_fehler(m) == [], f"{html_fehler(m)}\n{m}"


# ═══════════════════════════ AC-7 ════════════════════════════════════════════


def test_ac7_nicht_abrufbar_und_starkregen_in_nachricht_1_ueber_achtung():
    """AC-7: Given nicht abrufbare Warnquelle und Starkregen-Kurzfristhinweis / Then stehen
    beide Zeilen in der ersten Nachricht ueber dem Achtung-Block, keine eigenen Nachrichten."""
    from output.renderers.email.unavailable_hint import render_official_alerts_unavailable_plain
    from output.renderers.email.starkregen_hint import render_starkregen_hint_plain
    from output.renderers.telegram_blocks import esc

    hinweis = "Starkregen ab 14:20 erwartet"
    msgs = nachrichten("gewitter", unabrufbar=True, starkregen=hinweis)
    nicht = esc(render_official_alerts_unavailable_plain(ascii_safe=False, lang="de"))
    stark = esc(render_starkregen_hint_plain(hinweis))
    e = Erste(msgs[0])
    assert e.hinweise == [nicht, stark] or e.hinweise == [stark, nicht] or set(e.hinweise) >= {
        nicht, stark}, f"beide Hinweise vor dem Achtung-Block erwartet: {e.hinweise}\n{msgs[0]}"
    assert e.achtung_kopf is not None, "Achtung-Block fehlt"
    for i, m in enumerate(msgs[1:], start=1):
        assert nicht not in m and stark not in m, f"Hinweis in eigener Nachricht {i}: {m!r}"
    assert len(msgs) == 5, f"5 Nachrichten erwartet, waren {len(msgs)}"


# ═══════════════════════════ AC-8 ════════════════════════════════════════════


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac8_wertzeilen_punkt_und_fett_nur_ab_gelb_stunde_in_worten(lang):
    """AC-8: Given Werte in allen Stufen (inkl. Gewitter, Bewoelkung, Groesse ohne
    Schwellen) / Then je Wert eine Zeile "Symbol Label Wert", Ampelpunkt und Fett genau
    ab gelb, Stunde "· 15 Uhr"/"· 15:00", nie "@15"."""
    soll = _soll_stufen_gewitter()
    e = _erste("gewitter", lang)
    blick = e.blick_je_metrik(METRIKEN_GEWITTER)
    assert list(blick) == METRIKEN_GEWITTER, (
        f"je gewaehlter Groesse eine Zeile in Listenfolge: {list(blick)} != {METRIKEN_GEWITTER}")
    for mid, z in blick.items():
        sym = get_metric(mid).symbol
        if soll[mid]:
            assert z.startswith(f"{PUNKT[soll[mid]]} {sym} "), f"{mid} ({soll[mid]}): {z!r}"
            assert "<b>" in z, f"{mid} ab gelb nicht fett: {z!r}"
        else:
            assert z.startswith(f"{sym} "), f"{mid} (gruen/ohne Schwelle) ohne Punkt: {z!r}"
            assert "<b>" not in z, f"{mid} (gruen/ohne Schwelle) darf nicht fett sein: {z!r}"
    assert TEXT[lang]["stunde"] in klartext(blick["gust"]), blick["gust"]
    assert not re.search(r"@\d", klartext(e.msg)), f"'@Stunde' in Nachricht 1:\n{e.msg}"


#: Tech-Lead-Vorgabe (Konzept Z. 80/81/392): Spanne mit " – ", Stunde GENAU EINMAL
#: am Ende -- die des massgeblichen Endes (Boeen: Maximum 88 um 15 Uhr; Sicht:
#: Minimum 1.5 km um 13 Uhr). Soll von Hand aus der Fixture-Wahrheit.
SPANNE = {
    "de": {"gust": "🔴 🌬️ <b>Böen 18 – 88 km/h</b> · 15 Uhr",
           "visibility": "🟡 👁️ <b>Sichtweite 1.5 – 30 km</b> · 13 Uhr",
           "temperature": "🌡️ Temperatur 9.6 – 14.0°C"},
    "en": {"gust": "🔴 🌬️ <b>Wind gusts 18 – 88 km/h</b> · 15:00",
           "visibility": "🟡 👁️ <b>Visibility 1.5 – 30 km</b> · 13:00",
           "temperature": "🌡️ Temperature 9.6 – 14.0°C"},
}
_STUNDE_IN_SPANNE = re.compile(r"(?: Uhr|:00)\s*[-–]")


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac8_spanne_mit_halbgeviertstrich_und_stunde_genau_einmal(lang):
    """AC-8 / AC-5 (Tech-Lead-Vorgabe): Given die Lage "gewitter" / Then steht jede
    Spanne als ``lo – hi`` mit der Stunde genau einmal am Ende (am massgeblichen Ende,
    bei Sicht das Minimum) -- nie ``32 · 4 Uhr-42 · 14 Uhr``; die Achtung-Zeile ist
    Zeichen fuer Zeichen die Blick-Zeile."""
    e = _erste("gewitter", lang)
    blick = e.blick_je_metrik(METRIKEN_GEWITTER)
    for mid, soll in SPANNE[lang].items():
        assert blick[mid] == soll, f"{mid}: {blick[mid]!r} != {soll!r}"
    for z in e.blick + e.achtung:
        k = klartext(z)
        assert len(_STUNDE.findall(k)) <= 1, f"Stunde mehrfach: {z!r}"
        assert not _STUNDE_IN_SPANNE.search(k), f"Stunde mitten in der Spanne: {z!r}"
        assert not re.search(r"\d-\d", k), f"Spanne ohne ' – ': {z!r}"
    achtung_kern = {z.split(" · Segment")[0].split(" · Ziel")[0].split(" · Destination")[0]
                    for z in e.achtung}
    for mid in ("gust", "visibility"):
        assert SPANNE[lang][mid] in achtung_kern, f"{mid}: Achtung != Blick: {e.achtung}"


#: Unabhaengiges Orakel (Katalog-Einheiten, Orte-Schreibweise): ``°C``/``%`` angeklebt,
#: sonst mit Leerzeichen; Sicht in km (Anzeige-Einheit).
EINHEIT_SOLL = {"temperature": "°C", "wind": " km/h", "gust": " km/h", "precipitation": " mm",
                "rain_probability": "%", "visibility": " km", "freezing_level": " m"}


def _einheit(wert: str) -> str:
    """Text hinter der letzten Zahl des Werts (vor `` · Stunde``/Zusatz)."""
    kern = wert.split(" · ")[0]
    m = re.search(r"\d(\D*)$", kern)
    return m.group(1) if m else ""


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac8_wertzeilen_tragen_die_einheit_wie_der_orte_steckbrief(lang):
    """AC-3/AC-8 (Tech-Lead-Entscheidung #3712, Trip/Orte-Teilung): Given die Lage
    "gewitter" / Then traegt jede Zahlen-Wertzeile unter "Auf einen Blick" ihre Einheit
    hinter dem Wert und vor der Stunde (``Böen 18 – 88 km/h · 15 Uhr``), genau wie der
    Orte-Steckbrief dieselbe Groesse schreibt (gleiches Symbol, gleiche Einheit und
    Schreibweise); Woerter/Symbole (Gewitter, Bewoelkung) bleiben ohne Einheit; die
    Achtung-Zeile bleibt die Blick-Zeile."""
    e = _erste("gewitter", lang)
    blick = e.blick_je_metrik(METRIKEN_GEWITTER)
    for mid, soll in EINHEIT_SOLL.items():
        wert = _wert(blick[mid], mid, lang)
        assert _einheit(wert) == soll, f"{mid} ({lang}): Einheit {soll!r} fehlt in {blick[mid]!r}"
        if _STUNDE.search(wert):
            assert re.search(rf"\d{re.escape(soll)}{_STUNDE.pattern}", wert), (
                f"{mid}: Einheit nicht direkt vor der Stunde: {blick[mid]!r}")
    for mid in ("thunder", "cloud_total"):
        assert not re.search(r"\d", _wert(blick[mid], mid, lang).split(" · ")[0]), blick[mid]
    # Gegenprobe gegen die Orte-Darstellung derselben Groesse (Symbol als Bindeglied).
    orte = [_ohne_punkt(klartext(z)) for n in orte_telegram(lang)
            for z in _BQ.sub("", n).split("\n")]
    verglichen = []
    for mid in EINHEIT_SOLL:
        sym = get_metric(mid).symbol
        orte_einheiten = {_einheit(z) for z in orte if z.startswith(sym + " ")
                          and re.search(r"\d", z.split(" · ")[0])}
        if orte_einheiten:
            assert orte_einheiten == {_einheit(_wert(blick[mid], mid, lang))}, (
                f"{mid} ({lang}): Trip {blick[mid]!r} vs Orte {orte_einheiten}")
            verglichen.append(mid)
    assert set(verglichen) >= {"temperature", "wind", "gust", "precipitation",
                               "rain_probability"}, verglichen
    for z in e.achtung:
        assert any(z == b or z.startswith(b + " · ") for b in e.blick), z


#: Fixture-Wahrheit mit eingeschmolzener Windrichtung (270 Grad = W in DE und EN):
#: Wind 10 km/h ruhig; bei "gewitter" 10 bis 52 km/h, Spitze 15 Uhr.
WIND_MIT_RICHTUNG = {
    "de": {"gewitter": "🟠 💨 Wind 10 – 52 km/h W · 15 Uhr", "ruhig": "💨 Wind 10 km/h W"},
    "en": {"gewitter": "🟠 💨 Wind 10 – 52 km/h W · 15:00", "ruhig": "💨 Wind 10 km/h W"},
}


@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("lage", ["gewitter", "ruhig"])
def test_ac8_einheit_steht_vor_der_eingeschmolzenen_windrichtung(lang, lage):
    """AC-8 (Tech-Lead-Entscheidung #3712): Given Wind mit zusammengefuehrter Richtung /
    Then steht die Einheit vor der Richtung (``Wind 10 – 52 km/h W · 15 Uhr``), nie
    ``10 W – 52 W`` oder ``20 W`` (liest sich wie Watt); die Stunde bleibt am Ende,
    die Achtung-Zeile ist Zeichen fuer Zeichen die Blick-Zeile."""
    mets = METRIKEN_GEWITTER + ["wind_direction"]
    e = _erste(lage, lang, metriken=mets)
    blick = e.blick_je_metrik([m for m in mets if m != "wind_direction"])
    assert klartext(blick["wind"]) == WIND_MIT_RICHTUNG[lang][lage], blick["wind"]
    wind_achtung = [z for z in e.achtung if _metrik_der_zeile(z, lang, ["wind", "gust"]) == "wind"]
    assert bool(wind_achtung) is (lage == "gewitter"), e.achtung
    for z in wind_achtung:
        assert z.startswith(blick["wind"] + " · "), (z, blick["wind"])


@pytest.mark.parametrize("wert, soll", [
    ("20 SO", "20 km/h SO"), ("20 SE@7", "20 km/h SE@7"),
    ("10 NO – 52 NO@15", "10 – 52 km/h NO@15"), ("10 NE – 52 NE@15", "10 – 52 km/h NE@15"),
    ("10 SW – 52 W@15", "10 km/h SW – 52 km/h W@15"), ("10 – 52@15", "10 – 52 km/h@15"),
])
def test_ac8_einheit_vor_richtung_jede_richtung_de_und_en(wert, soll):
    """Gleiche Regel fuer jede Groesse mit angehaengter Himmelsrichtung (DE ``NO/SO``,
    EN ``NE/SE``); verschiedene Richtungen an den Enden bleiben beide erhalten,
    die Zahlen unveraendert."""
    from output.renderers.narrow import _wert_mit_einheit

    assert _wert_mit_einheit(get_metric("wind"), wert) == soll


def test_ac8_sonnenstunden_und_gruene_werte_ohne_punkt():
    """AC-8: Given eine ruhige Lage mit Sonnenstunden und Groessen ohne Schwellen / Then
    traegt keine Wertzeile Punkt oder Fett, jede beginnt mit ihrem Katalog-Symbol."""
    mets = METRIKEN_SIEBEN + ["sunshine", "humidity"]
    e = _erste("ruhig", metriken=mets)
    blick = e.blick_je_metrik(mets)
    assert set(blick) == set(mets), f"fehlende Wertzeilen: {set(mets) - set(blick)}"
    for mid, z in blick.items():
        assert z.startswith(get_metric(mid).symbol + " ") and "<b>" not in z, f"{mid}: {z!r}"


# ═══════════════════════════ AC-9 ════════════════════════════════════════════


# Ersatzmodell fuer Temperatur UND Gewitterfeld (CAPE) -> zwei Ersatzquellen-Zeilen
# (Gewitter- und Wetterzeile, ``build_fallback_lines`` R1), Vorbedingung von AC-9.
FALLBACK = dict(fallback_model="icon_eu", fallback_metrics=["temperature_2m", "cape_ml_jkg"],
                fallback_reason="metric_gap")


def test_ac9_datenhinweise_im_aufklappbaren_block_am_ende():
    """AC-9: Given Tages-Fusszeile, Ersatzquelle, Vortag, Kappungshinweis und Quelle der
    amtlichen Warnung / Then stehen sie gemeinsam in EINEM aufklappbaren Block
    "Hinweise zu den Daten" am Ende der ersten Nachricht, nicht sichtbar darueber."""
    from output.renderers.channel_layout import telegram_metric_notice
    from output.renderers.fallback_notice import build_fallback_lines
    from output.renderers.narrow import _tg_vortag_line
    from tests.helpers.telegram_briefing_fixture import _day_comparison

    msgs = nachrichten("gewitter", warnungen=1, fallback=FALLBACK, day_comparison=_day_comparison())
    e = Erste(msgs[0])
    assert len(e.bloecke) == 1, f"genau ein <blockquote expandable> erwartet:\n{msgs[0]}"
    assert msgs[0].endswith("</blockquote>"), "der aufklappbare Block steht am Ende"
    block = e.bloecke[0]
    assert block.split("\n")[0] == "<b>Hinweise zu den Daten</b>", block
    sichtbar = _norm(klartext(_BQ.sub("", msgs[0])))
    meta = segmente("gewitter", fallback=FALLBACK)[0].timeseries.meta
    soll = {
        "Fusszeile": "⚡ hoch",
        "Vortag": _tg_vortag_line(_day_comparison(), "morning", lang="de"),
        "Kappung": telegram_metric_notice(2, context="route", lang="de"),
        "Quelle": "MeteoAlarm",
        **{f"Ersatzquelle {i}": z for i, z in enumerate(build_fallback_lines(meta, lang="de"))},
    }
    assert len(soll) >= 6, f"Vorbedingung: Ersatzquellen-Zeile fehlt im Orakel: {soll}"
    for was, text in soll.items():
        assert text, f"Vorbedingung: Orakel {was} leer"
        assert _norm(text) in _norm(klartext(block)), f"{was} ({text!r}) fehlt im Block:\n{block}"
        assert _norm(text) not in sichtbar.replace("⚡ Gewitter hoch", ""), (
            f"{was} ({text!r}) steht sichtbar statt aufklappbar:\n{msgs[0]}")


def test_ac9_ohne_hinweise_kein_block():
    """AC-9: Given keine Datenhinweise (kein Gewitter/Sicht/Nullgrad, keine Ersatzquelle,
    kein Vortag, keine Kappung, keine Warnung) / Then entfaellt der Block ganz."""
    msgs = nachrichten("ruhig", metriken=["temperature", "wind", "gust", "precipitation"])
    e = Erste(msgs[0])
    assert e.ruhig, f"Vorbedingung: ruhige Lage:\n{msgs[0]}"
    assert "<blockquote" not in msgs[0], f"leerer Hinweisblock darf nicht erscheinen:\n{msgs[0]}"


# ═══════════════════════════ AC-10 ═══════════════════════════════════════════


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac10_ausblick_als_pre_tabelle(lang):
    """AC-10: Given ein mehrtaegiger Ausblick / Then "3-Tages-Ausblick" als Ueberschrift
    und eine ``<pre>``-Tabelle aus demselben Zeilenbau wie bei Orten."""
    from output.renderers.comparison import _ausblick_tageszeilen
    from output.renderers.telegram_blocks import pre_tabelle
    from tests.helpers.telegram_briefing_fixture import _display_config, _trend

    from datetime import date

    texte = [b.text for b in golden_bubbles(lang)]
    kopf = t("telegram.kopf.ausblick", lang)
    ausblick = [m for m in texte if klartext(m).split("\n")[0] == kopf]
    assert len(ausblick) == 1, f"genau eine Ausblick-Nachricht erwartet: {texte}"
    tabelle = pre_tabelle(_ausblick_tageszeilen(_trend(date(2026, 10, 30)), None, lang,
                                                ampel=resolve_ampel(_display_config())), lang=lang)
    assert tabelle.startswith("<pre>"), f"Vorbedingung Orakel: {tabelle!r}"
    assert tabelle in ausblick[0], (
        f"Ausblick muss die <pre>-Tabelle des geteilten Zeilenbaus tragen:\n{ausblick[0]}\n"
        f"erwartet darin:\n{tabelle}")


def test_ac10_ohne_ausblick_zustandszeile_und_abschaltung_unveraendert():
    """AC-10: Given kein Ausblick (Zustand "keine weiteren Etappen") / Then bleibt die
    Zustandszeile; eine bewusst geleerte Auswahl laesst den Ausblick ganz entfallen."""
    from app.models import OutlookState
    from output.renderers.email.outlook_state_hint import render_outlook_state_plain
    from tests.helpers.telegram_briefing_fixture import build_bubbles

    from output.renderers.telegram_blocks import esc

    texte = [b.text for b in build_bubbles(multi_day_trend=None,
                                           outlook_state=OutlookState.NO_STAGES)]
    zustand = esc(render_outlook_state_plain(OutlookState.NO_STAGES, None, lang="de"))
    treffer = [m for m in texte if zustand in m]
    assert len(treffer) == 1, f"Zustandszeile genau einmal erwartet: {texte}"
    assert klartext(treffer[0]).split("\n")[0] == t("telegram.kopf.ausblick", "de"), treffer[0]
    aus = [b.text for b in build_bubbles(outlook_metrics=[])]
    assert not any(t("telegram.kopf.ausblick", "de") in klartext(m) for m in aus), aus
    # Neue Struktur (Vorbedingung, dass hier das NEUE Briefing geprueft wird):
    Erste(texte[0])


# ═══════════════════════════ AC-11 ═══════════════════════════════════════════


@pytest.mark.parametrize("fall", ["de", "en", "de_fehlersegment", "en_fehlersegment"])
def test_ac11_segment_und_aktionen_nachrichten_unveraendert(fall):
    """AC-11: Given ein Trip mit mehreren Segmenten (auch mit Abruffehler) / Then folgen
    auf die erste Nachricht die Stundentabellen-Nachrichten je Segment Zeichen fuer Zeichen
    wie vor dem Umbau, die Aktionen-Nachricht ist unveraendert und traegt als einzige die
    Tastatur."""
    lang = fall[:2]
    alt = referenz()["golden"][fall]
    # Alte Folge: Kopf, Warnung, Kurzuebersicht, Segmente..., Ausblick, Aktionen.
    erste_zeilen = [b["text"].split("\n")[0] for b in alt]
    von = erste_zeilen.index(t("telegram.kopf.zusammenfassung", lang)) + 1
    bis = erste_zeilen.index(t("telegram.kopf.ausblick", lang))
    alt_seg = [b["text"] for b in alt[von:bis]]
    assert len(alt_seg) == (3 if fall.endswith("fehlersegment") else 2), alt_seg
    neu =golden_bubbles(lang, error_segment=fall.endswith("fehlersegment"))
    texte = [b.text for b in neu]
    Erste(texte[0], lang)  # neue erste Nachricht
    assert texte[1:1 + len(alt_seg)] == alt_seg, (
        "Segment-Nachrichten muessen direkt nach der ersten Nachricht unveraendert folgen:\n"
        f"neu: {texte[1:1 + len(alt_seg)]}\nalt: {alt_seg}")
    assert (neu[-1].text, neu[-1].reply_markup) == (alt[-1]["text"], alt[-1]["reply_markup"])
    assert neu[-1].reply_markup, "Aktionen-Nachricht ohne Tastatur"
    assert all(b.reply_markup is None for b in neu[:-1]), "Tastatur nur an der letzten Nachricht"


# ═══════════════════════════ AC-12 ═══════════════════════════════════════════


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac12_sms_premium_mail_kurzform_byte_gleich(lang):
    """AC-12: Given dasselbe Trip-Briefing / Then sind SMS, Premium-SMS, Telegram-Kurzform,
    Klartext- und HTML-Mail Zeichen fuer Zeichen wie vor dem Umbau (Referenz-Datei)."""
    alt = referenz()["kanaele"][lang]
    neu = kanaele(lang)
    for kanal in ("sms", "premium_sms", "telegram_kurzform", "email_plain", "email_html"):
        assert neu[kanal] == alt[kanal], f"{kanal} ({lang}) hat sich veraendert"


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac12_orte_telegram_byte_gleich(lang):
    """AC-12: Given der Orte-Telegram (Scheibe A) / Then bleibt er Zeichen fuer Zeichen
    gleich (der verlegte Ausblick-Zeilenbau aendert nichts)."""
    assert orte_telegram(lang) == referenz()["orte_telegram"][lang]


def _zahlen(text: str) -> list[float]:
    return [float(x) for x in re.findall(r"\d+(?:\.\d+)?", text)]


def test_ac12_zahlen_der_wertzeilen_gleich_sms():
    """AC-12: Given dasselbe Briefing / Then sind die Zahlen der Wertzeilen gleich den
    Zahlen der SMS (der schlimmste Wert jeder Zeile steht im SMS-Token derselben Groesse)."""
    r = report("gewitter", warnungen=1, stability=True)
    e = Erste(r.telegram_bubbles[0])
    blick = e.blick_je_metrik(METRIKEN_GEWITTER)
    token = r.sms_text.split(" ")
    geprueft = []
    for mid in ("wind", "gust", "precipitation", "rain_probability", "visibility", "freezing_level"):
        code = get_metric(mid).sms_code
        sms = [x for x in token if re.match(rf"{re.escape(code)}[\d-]", x)]
        assert sms, f"Vorbedingung: SMS-Token {code} fehlt in {r.sms_text!r}"
        wert = _STUNDE.sub(" ", _wert(blick[mid], mid, "de"))
        zahlen = _zahlen(wert)
        assert zahlen, f"{mid}: Wertzeile ohne Zahl: {blick[mid]!r}"
        schlimm = min(zahlen) if get_metric(mid).cmp == "unter" else max(zahlen)
        assert schlimm in _zahlen(" ".join(sms)), (
            f"{mid}: schlimmster Wert {schlimm} der Wertzeile {blick[mid]!r} fehlt in SMS {sms}")
        geprueft.append(mid)
    assert len(geprueft) == 6


# ═══════════════════════════ AC-14 ═══════════════════════════════════════════


def test_ac14_maximalfall_unter_4096_und_vollstaendig():
    """AC-14: Given alle waehlbaren Groessen, drei amtliche Warnungen, Ersatzquellen,
    Vortag und Kappungshinweis / Then bleibt die erste Nachricht unter 4096 Zeichen, jede
    Wertzeile und jede Achtung-Zeile (inkl. drei Warnzeilen) ist vorhanden."""
    from app.metric_catalog import get_all_metrics
    from output.renderers.email.helpers import should_merge_wind_dir
    from output.renderers.channel_layout import VISIBILITY_GATE_IDS
    from tests.helpers.telegram_briefing_fixture import _day_comparison

    alle = [m.id for m in get_all_metrics() if m.selectable]
    msgs = nachrichten("gewitter", metriken=alle, warnungen=3, stability=True, unabrufbar=True,
                       starkregen="Starkregen ab 14:20 erwartet", fallback=FALLBACK,
                       day_comparison=_day_comparison())
    erste = msgs[0]
    assert len(erste) < 4096, f"erste Nachricht zu lang: {len(erste)}"
    e = Erste(erste)
    soll = [m for m in alle if m not in VISIBILITY_GATE_IDS
            and m not in ("temperature_night", "wind_chill_night")
            and not (m == "wind_direction" and should_merge_wind_dir(display_config(alle)))]
    blick = e.blick_je_metrik(alle)
    assert list(blick) == soll, f"Wertzeilen unvollstaendig: fehlen {set(soll) - set(blick)}"
    warn = [z for z in e.achtung if _metrik_der_zeile(z, "de", alle) is None]
    assert len(warn) == 3, f"drei Warnzeilen erwartet: {warn}"
    mit_punkt = [m for m, z in blick.items() if any(z.startswith(p + " ") for p in AMPELPUNKTE)]
    in_achtung = [_metrik_der_zeile(z, "de", alle) for z in e.achtung if _metrik_der_zeile(z, "de", alle)]
    assert sorted(in_achtung) == sorted(mit_punkt), (
        f"Achtung-Wertzeilen != Blick-Zeilen ab gelb: {in_achtung} vs {mit_punkt}")
    assert html_fehler(erste) == [], html_fehler(erste)


# ═══════════════════════════ AC-13 / AC-15 (Versand) ═════════════════════════


from tests.tdd.test_3710_telegram_orte_versand import _FakeTelegram  # noqa: E402

BOT_TOKEN = "bot-token-3712"
NUTZER_A = "trip-3712-a"
NUTZER_B = "trip-3712-b"


@pytest.fixture
def umgebung(tmp_path, monkeypatch):
    """Isolierte Datenwurzel, Herkunft "production" (sonst lenkt der Sender auf den
    Test-Chat um und die Zwei-Nutzer-Trennung waere unsichtbar), Fake-Telegram."""
    import output.channels.telegram as tg_module
    from app import loader as app_loader
    from app.config import Settings

    data_root = tmp_path / "data"
    data_root.mkdir(parents=True, exist_ok=True)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(app_loader, "_DATA_ROOT", str(data_root))
    try:
        from src.app import loader as src_loader

        monkeypatch.setattr(src_loader, "_DATA_ROOT", str(data_root))
    except ImportError:  # pragma: no cover
        pass
    monkeypatch.setattr(tg_module, "running_origin", lambda module_file: "production")
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    for key in ("GZ_IS_TEST_MODE", "GZ_ENV", "GZ_STAGING_MITSCHRIFT_PFAD",
                "GZ_TELEGRAM_BOT_TOKEN", "GZ_TELEGRAM_TEST_BOT_TOKEN",
                "GZ_TELEGRAM_TEST_CHAT_ID", "GZ_TELEGRAM_CHAT_ID"):
        monkeypatch.delenv(key, raising=False)
    fake = _FakeTelegram()
    monkeypatch.setattr(tg_module, "TELEGRAM_API_BASE", fake.base_url)
    try:
        yield {"fake": fake, "tmp": tmp_path}
    finally:
        fake.stop()


def _settings(tmp: Path):
    from app.config import Settings

    return Settings(
        _env_file=None, env="production", is_test_mode=False,
        smtp_host="dummy.invalid", smtp_user="dummy", smtp_pass="dummy",
        mail_to="dummy@example.invalid",
        telegram_bot_token=BOT_TOKEN, telegram_chat_id="123456",
        sms_gateway_url="https://sms.invalid", seven_api_key="k", sms_to="+491700000000",
        staging_mitschrift_pfad=str(tmp / "mitschrift" / "kanal_mitschrift.jsonl"),
    )


def _nutzer(uid: str) -> str:
    from app.loader import get_data_dir
    from tests.helpers.telegram_empfaenger import numerische_chat_id, profil_chat

    ordner = get_data_dir(uid)
    ordner.mkdir(parents=True, exist_ok=True)
    (ordner / "user.json").write_text(json.dumps({"id": uid, "tier": "premium"}))
    chat = numerische_chat_id(uid)
    profil_chat(uid, chat)
    return chat


def _versand(settings, uid: str, name: str, lage: str, **request_kw) -> None:
    from app.models import TripReportConfig
    from app.trip import Stage, Trip, Waypoint
    from services.notification_service import NotificationService, TripReportRequest
    from tests.tdd._3712_trip_fixture import STAGE_NAME, TZ

    trip_id = f"{uid}-trip"
    trip = Trip(
        id=trip_id, name=name,
        stages=[Stage(id="S1", name=STAGE_NAME, date=TAG, waypoints=[
            Waypoint(id="W1", name="Start", lat=42.0, lon=9.0, elevation_m=1200),
            Waypoint(id="W2", name="Ziel", lat=42.1, lon=9.1, elevation_m=1800)])],
        display_config=display_config(METRIKEN_SIEBEN),
        report_config=TripReportConfig(trip_id=trip_id, send_email=False, send_sms=False,
                                       send_telegram=True, telegram_style="rich"),
    )
    request = TripReportRequest(
        trip=trip, report_type="morning", segment_weather=segmente(lage), trip_tz=TZ,
        stage_name=STAGE_NAME, report_config=trip.report_config,
        display_config=trip.display_config, send_email=False, send_sms=False,
        send_telegram=True, **request_kw,
    )
    service = NotificationService(settings=settings, user_id=uid)
    assert service._user_id == uid != "default"
    ergebnis = service.send_trip_report(request)
    assert ergebnis.sent, f"Vorbedingung: Versand fuer {uid} fehlgeschlagen: {ergebnis}"


def test_ac13_nachholhinweis_steht_vor_der_ersten_nachricht(umgebung):
    """AC-13: Given eine Nachholung (Hinweis vor dem Briefing) / When versendet / Then
    steht der Hinweis vor der neuen ersten Nachricht (escaped, Leerzeile dazwischen)."""
    chat = _nutzer(NUTZER_A)
    hinweis = "Nachgeholt: Morgen-Briefing <E1> & mehr"
    _versand(_settings(umgebung["tmp"]), NUTZER_A, "Alpenpass", "gewitter",
             catchup_prefix=hinweis)
    sent = umgebung["fake"].an(chat)
    assert sent, "nichts gesendet"
    erste = sent[0]["text"]
    vor = html.escape(hinweis, quote=False) + "\n\n"
    assert erste.startswith(vor + "<b>🥾 Alpenpass</b>\n"), (
        f"Hinweis + neue erste Nachricht erwartet:\n{erste}")
    Erste(erste[len(vor):])


def test_ac13_format_beispiel_zeigt_auf_einen_blick(umgebung):
    """AC-13: Given ein Trip im Frontend-Dialog (Format-Beispiel) / When die Ansicht
    gebaut wird / Then zeigt die Telegram-Spalte je Groesse die Wertzeile aus "Auf einen
    Blick" ("Symbol Label Wert"), nicht mehr die alte Kuerzelzeile ("W 10")."""
    from services.placements_view_service import build_placements_preview

    _nutzer(NUTZER_A)
    grund = ["temperature", "wind", "gust", "precipitation"]
    entwurf = {
        "id": "t-3712-beispiel", "name": "Trip Beispiel", "kind": "route",
        "stages": [{"id": "T1", "name": "Tag 1", "date": "2026-07-14", "waypoints": [
            {"id": "W1", "name": "Start", "lat": 47.27, "lon": 11.40, "elevation_m": 600},
            {"id": "W2", "name": "Ziel", "lat": 47.29, "lon": 11.42, "elevation_m": 900}]}],
        "display_config": {"trip_id": "t-3712-beispiel", "metrics": [
            {"metric_id": m, "enabled": True, "bucket": "primary", "order": i}
            for i, m in enumerate(grund)]},
    }
    antwort = build_placements_preview("route", entwurf, NUTZER_A)
    geprueft = 0
    for mid in grund:
        zeile = next(z for z in antwort["rows"] if z["metric_id"] == mid)
        zelle = zeile["cells"]["telegram"]
        if zelle["state"] != "on":
            continue
        geprueft += 1
        beispiel = zelle["example"]
        assert beispiel, f"{mid}: kein Telegram-Beispiel (Block 'Auf einen Blick' nicht gefunden)"
        k = _ohne_punkt(klartext(beispiel))
        kopf = f"{get_metric(mid).symbol} {_label(mid, 'de')} "
        assert k.startswith(kopf), f"{mid}: Beispiel {beispiel!r} statt '{kopf}...'"
    assert geprueft >= 3, f"Vorbedingung: Telegram-Spalte fuer die Grundauswahl an ({geprueft})"


def test_ac15_zwei_nutzer_strikt_getrennt(umgebung):
    """AC-15: Given zwei Nutzer mit je eigenem Trip und Chat / When beide Briefings
    versendet werden / Then bekommt jeder nur die Nachrichten seines Trips an seinen
    Chat (neue erste Nachricht mit SEINEM Trip-Namen), nichts vom anderen."""
    fake = umgebung["fake"]
    settings = _settings(umgebung["tmp"])
    chat_a, chat_b = _nutzer(NUTZER_A), _nutzer(NUTZER_B)
    assert chat_a != chat_b
    _versand(settings, NUTZER_A, "Alpenpass A", "gewitter")
    _versand(settings, NUTZER_B, "Küstenweg B", "ruhig")

    an_a, an_b = fake.an(chat_a), fake.an(chat_b)
    assert an_a and an_b, f"beide muessen Nachrichten bekommen: {len(an_a)}/{len(an_b)}"
    assert len(an_a) + len(an_b) == len(fake.sent), (
        f"Nachricht an fremden Chat: {[p.get('chat_id') for p in fake.sent]}")
    assert all(p.get("parse_mode") == "HTML" for p in an_a + an_b)
    assert an_a[0]["text"].split("\n")[0] == "<b>🥾 Alpenpass A</b>", an_a[0]["text"][:80]
    assert an_b[0]["text"].split("\n")[0] == "<b>🥾 Küstenweg B</b>", an_b[0]["text"][:80]
    assert Erste(an_a[0]["text"]).achtung, "A (Gewitter) braucht den Achtung-Block"
    assert Erste(an_b[0]["text"]).ruhig, "B (ruhig) braucht 'nichts Auffaelliges'"
    for p in an_a:
        assert "Küstenweg" not in klartext(p["text"]), f"Trip von B bei A: {p['text'][:80]}"
    for p in an_b:
        assert "Alpenpass" not in klartext(p["text"]), f"Trip von A bei B: {p['text'][:80]}"
