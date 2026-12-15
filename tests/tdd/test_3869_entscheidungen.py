"""#3869: Tests zu den Umsetzungs-Entscheidungen 2, 3, 4 und 7.

Quelle: docs/context/orte-telegram-nachpruefung-3869.md (Abschnitt Entscheidungen),
SPEC: docs/specs/modules/telegram_orte_nachpruefung_3869.md. Echter Einstieg wie in
``test_3869_telegram_orte_nachpruefung``, kein Mock; Erwartungen von Hand.
"""
from __future__ import annotations

import pytest

from tests.tdd import _3869_orte_telegram_helfer as H

#: Ampel-Eintrag ohne eine einzige gesetzte Grenze (alle Grenzen geleert).
OHNE_GRENZEN = H.grenzen(None, None, None)


def _ausblick(msg: str, namen: list[str], lang: str = "de") -> dict[str, list[str]]:
    tabellen = H.ausblicktabellen(msg, lang)
    assert len(tabellen) == 1, f"Vorbedingung: ein Ausblick:\n{msg}"
    return dict(H.lies_ausblick(tabellen[0], namen))


# ═══════════ Entscheidung 2: "Regen %" und "Regen mm" bleiben unterscheidbar ══


@pytest.mark.parametrize("lang,namen", [("de", ["Regen %", "Regen mm"]), ("en", ["Rain %", "Rain mm"])])
def test_e2_zwei_regenzeilen_als_ampelpunkt_behalten_die_einheit(lang, namen):
    """Beide Regen-Größen in Einfach (nur Punkte): ohne Einheit hießen beide Zeilen gleich."""
    roh = H.abo([H.zeile("rain_probability", einfach=H.STELLEN),
                 H.zeile("precipitation", einfach=H.STELLEN)])
    msg = H.telegram(roh, lang=lang)[1]
    ist = _ausblick(msg, namen, lang)
    assert list(ist) == namen, msg
    for name, werte in ist.items():
        assert len(werte) == 3 and all(w in H.PUNKTE for w in werte), f"{name}: {werte}\n{msg}"


@pytest.mark.parametrize("mid", ["rain_probability", "precipitation"])
def test_e2_eine_regenzeile_als_ampelpunkt_ohne_einheit(mid):
    """Gegenprobe: steht nur eine der beiden da, heißt sie schlicht "Regen"."""
    msg = H.telegram(H.abo([H.zeile(mid, einfach=H.STELLEN), H.zeile("wind")]))[1]
    ist = _ausblick(msg, ["Regen", "Wind km/h"])
    assert list(ist) == ["Regen", "Wind km/h"] and all(w in H.PUNKTE for w in ist["Regen"]), msg


# ═══════════ Entscheidung 3: ohne Ampelgrenzen bleibt das Stufenwort ══════════


def test_e3_ohne_ampelgrenzen_steht_das_stufenwort_statt_strich_oder_punkt():
    """Böen in Einfach, alle Grenzen der Böen-Ampel geleert: der Wert geht weder im
    Stundenverlauf noch im Ausblick verloren; Wind daneben behält seine Punkte."""
    result = H.ergebnis(H.ort(hourly=H.stunden(gust_kmh=35.0, wind10m_kmh=25.0),
                              outlook=H.ausblick(gust_kmh=35.0, wind10m_kmh=25.0)))
    zeilen = [H.zeile("gust", einfach=H.STELLEN), H.zeile("wind", einfach=H.STELLEN)]
    ampel = {"metrics": {"gust": OHNE_GRENZEN, "wind": H.grenzen(20, 30, 40)}}
    msg = H.telegram(H.abo(zeilen, ampel=ampel), result=result)[1]

    _zeiten, spalten = H.lies_stunden(H.stundentabellen(msg)[0])
    assert set(spalten["W"]) == {"🟡"}, f"Vorbedingung: Wind als Ampelpunkt:\n{msg}"
    assert "Böen stark" in H.klartext(msg), "Vorbedingung: Wortstufe der Wertzeile (35 km/h)"
    assert set(spalten["G"]) == {"stark"}, f"Stundenverlauf: {spalten['G']}\n{msg}"
    ausblick = _ausblick(msg, ["Böen", "Wind"])
    assert ausblick == {"Böen": ["stark"] * 3, "Wind": ["🟡"] * 3}, msg


# ═══════════ Entscheidung 4: Legende nennt nur gezeigte Spalten ═══════════════


def _kuerzel_der_legende(kopf: str) -> list[str]:
    """Kürzel aus den Zeilen zwischen Titel und Ampelzeile."""
    return [e.split(" ", 1)[0] for z in H.legende(kopf)[1:-1] for e in z.split(" · ")]


def test_e4_legende_laesst_spalten_weg_die_kein_ort_zeigt():
    """Sichtweite fehlt an beiden Orten: keine Spalte, also auch kein Eintrag."""
    auswahl = ["temperature", "visibility", "gust"]
    orte = [H.ort(n, i, hourly=H.ohne(H.stunden(), "visibility"))
            for i, n in enumerate(("Nordheim", "Suedheim"))]
    msgs = H.telegram(H.abo(auswahl), result=H.ergebnis(*orte))
    assert _kuerzel_der_legende(msgs[0]) == ["T", "G"], msgs[0]


def test_e4_legende_nennt_spalten_die_nur_ein_ort_zeigt():
    """Gegenprobe: zeigt der zweite Ort die Sichtweite, steht sie an ihrem Platz der
    Auswahl in der Legende."""
    orte = [H.ort("Nordheim", 0, hourly=H.ohne(H.stunden(), "visibility")), H.ort("Suedheim", 1)]
    msgs = H.telegram(H.abo(["temperature", "visibility", "gust"]), result=H.ergebnis(*orte))
    assert _kuerzel_der_legende(msgs[0]) == ["T", "VS", "G"], msgs[0]
    gezeigt = [[k for tab in H.stundentabellen(m) for k in tab[0].split()[1:]] for m in msgs[1:]]
    assert gezeigt == [["T", "G"], ["T", "VS", "G"]], msgs


# ═══════════ Entscheidung 7: nur im Ausblick gewählt und dort ohne Wert ═══════


@pytest.mark.parametrize("lang,soll", [("de", "ohne Wert: Sichtweite (Ausblick)"),
                                       ("en", "no value: Visibility (outlook)")])
def test_e7_nur_im_ausblick_gewaehlt_und_ohne_wert(lang, soll):
    roh = H.abo([H.zeile("wind"), H.zeile("visibility", telegram=False, hourly=False)])
    result = H.ergebnis(H.ort(outlook=H.ohne(H.ausblick(), "visibility")))
    msg = H.telegram(roh, result=result, lang=lang)[1]
    kopf = soll.split(":")[0] + ":"
    assert [z for z in H.klartext(msg).split("\n") if z.startswith(kopf)] == [soll], msg


@pytest.mark.parametrize("lang,titel,text,ohne", [
    ("de", "3-Tages-Ausblick", "keine Werte", "ohne Wert: Luftdruck, Sichtweite (Ausblick)"),
    ("en", "3-day outlook", "no values", "no value: Air pressure, Visibility (outlook)")])
def test_r1_ausblick_ganz_ohne_werte_nennt_das_unter_der_ueberschrift(lang, titel, text, ohne):
    """Alle Ausblick-Größen ohne Wert (andere Vorhersagedaten sind da): unter der Überschrift
    steht "keine Werte" statt einer Leerzeile, die Namen einmal im aufklappbaren Block.
    Gegenprobe: hat eine Größe Werte, steht die Tabelle ohne diesen Text."""
    zeilen = [H.zeile("wind", outlook=False), H.zeile("visibility"), H.zeile("pressure")]
    orte = [H.ort("Nordheim", 0, hourly=H.ohne(H.stunden(), "pressure"),
                  outlook=H.ohne(H.ausblick(), "visibility", "pressure")),
            H.ort("Waldhof", 1, outlook=H.ohne(H.ausblick(), "pressure"))]
    leer, voll = H.telegram(H.abo(zeilen), result=H.ergebnis(*orte), lang=lang)[1:]
    sichtbar = H.sichtbare_zeilen(leer)
    assert sichtbar[-2:] == [titel, text] and "\n\n" not in leer, leer
    assert H.block_zeilen(leer) == [ohne] and not H.ausblicktabellen(leer, lang), leer
    assert len(H.ausblicktabellen(voll, lang)) == 1 and text not in H.klartext(voll), voll


# ═══════════ Entscheidung 6: Reihenfolge im aufklappbaren Block ═══════════════


@pytest.mark.parametrize("lang,soll", [
    ("de", ["Weitere Werte", "💧 Luftfeuchte Ø 68%", "📈 Luftdruck Ø 1010 hPa", "ohne Wert: Sichtweite",
            "… +1 gewählte Wettergrößen ohne Wert an diesem Ort",
            "Einzelne Wetterwerte von Ersatzmodell: DWD Europa (Temperatur)",
            "Warnquelle: GeoSphere Austria"]),
    ("en", ["More values", "💧 Humidity Ø 68%", "📈 Pressure Ø 1010 hPa", "no value: Visibility",
            "… +1 selected weather value without data at this location",
            "Some weather values from backup model: DWD Europa (Temperature)",
            "Warning source: GeoSphere Austria"])], ids=["de", "en"])
def test_e6_reihenfolge_im_block_werte_ohne_wert_hinweise_quellen(lang, soll):
    """Weitere Werte, "ohne Wert", Hinweise, zuletzt die Quellen."""
    from tests.tdd.test_3869_telegram_orte_nachpruefung import _warnung
    from tests.tdd.test_compare_briefing_aufbau import _vertretungs_meta

    roh = H.abo(["temperature", "wind", "gust", "rain_probability", "precipitation", "cloud_total",
                 "humidity", "pressure", "visibility"])
    roh["display_config"]["active_metrics"].append({"metric_id": "gibt_es_nicht", "aggregation": "max"})
    loc = H.ort(hourly=H.ohne(H.stunden(8, 9), "visibility"), outlook=H.ohne(H.ausblick(), "visibility"),
                official_alerts=[_warnung((15, 10, 0), (15, 18, 0))], forecast_meta=_vertretungs_meta())
    msg = H.telegram(roh, result=H.ergebnis(loc), lang=lang)[1]
    assert H.block_zeilen(msg) == soll, msg


# ═══════════ Ausblick: Zellbreite 7, "ohne Wert" im Trip ══════════════════════


def _winterausblick() -> list:
    """Spanne "-12/-10" (7 Zeichen) und "Eisregen" (8 Zeichen) an allen Tagen."""
    from app.models import PrecipType

    return H.ausblick(precip_type=PrecipType.FREEZING_RAIN,
                      je=lambda d, h: {"t2m_c": -12.0 if h < 12 else -10.0})


def test_zellbreite_sieben_zeichen_in_der_tabelle_acht_darunter():
    msg = H.telegram(H.abo(["wind", "temperature", "precip_type"]),
                     result=H.ergebnis(H.ort(outlook=_winterausblick())))[1]
    ist = _ausblick(msg, ["Wind km/h", "Temperatur °", "Art"])
    assert ist == {"Wind km/h": ["33"] * 3, "Temperatur °": ["-12/-10"] * 3}, msg
    assert H.sichtbare_zeilen(msg)[-1] == "Art: Mi Eisregen · Do Eisregen · Fr Eisregen", msg


@pytest.mark.parametrize("lang,soll", [("de", "ohne Wert: Sicht, Taupkt"), ("en", "no value: Visib, Dew")])
def test_trip_ohne_wert_steht_unter_der_ausblicktabelle(lang, soll):
    """Im Trip bleibt die Zeile sichtbar unter der Tabelle, vor den Gewittervermerken."""
    from tests.tdd.test_3869_telegram_orte_nachpruefung import _gewitter, _trip_ausblick

    punkte = H.ohne(H.ausblick(je=lambda d, h: _gewitter()), "visibility", "dewpoint")
    trip = _trip_ausblick(punkte, ["wind", "visibility", "thunder", "dewpoint"], lang)[0]
    tabelle, danach = H.teile(trip)[-2:]
    assert tabelle.art == "pre" and danach.art == "text" and not danach.im_block, trip
    zeilen = [H.klartext(z) for z in danach.zeilen]
    assert len(zeilen) == 2 and zeilen[0] == soll and "↳" in zeilen[1], trip


@pytest.mark.parametrize("lang,soll", [
    ("de", "Mi–Fr ↳ ⚡ leicht · 13 Uhr (mittel · 16 Uhr) · CAPE"),
    ("en", "Wed–Fri ↳ ⚡ light · 13:00 (medium · 16:00) · CAPE")], ids=["de", "en"])
def test_gewittervermerk_mit_leerzeichen_vor_der_klammer_orte_und_trip(lang, soll):
    """Steigt die Stufe im Tagesverlauf, steht die spätere in Klammern, mit Leerzeichen davor."""
    from app.models import ThunderLevel
    from tests.tdd.test_3869_telegram_orte_nachpruefung import _gewitter, _trip_ausblick

    punkte = H.ausblick(je=lambda d, h: {} if h < 13 else {
        **_gewitter(), "thunder_level": ThunderLevel.LOW if h < 16 else ThunderLevel.MED})
    orte = H.telegram(H.abo(["wind", "thunder"]), result=H.ergebnis(H.ort(outlook=punkte)), lang=lang)[1]
    for text in (orte, _trip_ausblick(punkte, ["wind", "thunder"], lang)[0]):
        assert [z for z in H.sichtbare_zeilen(text) if "↳" in z] == [soll], text


# ═══════════ Folgestelle: Beispielwert im Editor ══════════════════════════════


def test_editor_beispiel_liest_den_tageswert_nicht_die_ausblickzeile():
    """Der Ausblick steht vor "Weitere Werte": das Telegram-Beispiel der Einstellungen
    darf für eine aufklappbare Größe nicht seine Tabellenzeile ("Sonne h 5.0 ...") zeigen."""
    from services.placements_view_service import _orte_telegram_werte

    auswahl = ["temperature", "wind", "gust", "humidity", "dewpoint", "pressure", "cloud_low",
               "cloud_mid", "sunshine"]
    ampel = {"metrics": {"sunshine": OHNE_GRENZEN}}
    msgs = H.telegram(H.abo(auswahl, ampel=ampel))
    assert any("Sonne" in z for z in H.block_zeilen(msgs[1])), f"Vorbedingung: {msgs[1]}"
    assert any(z.startswith("Sonne h ") for z in H.ausblicktabellen(msgs[1])[0]), msgs[1]
    assert _orte_telegram_werte(msgs, ["sunshine", "wind"], "de") == {
        "sunshine": ("Sonne 5.0 h", None), "wind": ("Wind 22 km/h", None)}
