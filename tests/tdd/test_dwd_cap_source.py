"""TDD RED -- Amtliche Warnungen Deutschland direkt vom DWD: die Quelle
``DwdCapSource`` (Issue #3842).

SPEC: docs/specs/modules/feat_3842_dwd_warnungen_direkt.md
      Test Plan Tests 1, 3, 4, 5, 6, 7, 8 -- AC-1, AC-3, AC-4, AC-6 (Journal)
FIXTURES: tests/fixtures/dwd_cap/README.md

Erwartete Schnittstelle (die Umsetzung muss sie treffen):

- Modul ``services.official_alerts.dwd_cap`` mit Klasse ``DwdCapSource()``
  (ohne Argumente), ``name == "dwd_cap"``, ``covers(lat, lon)`` und
  ``fetch(lat, lon)`` ueber ``dwd_zones.warncell_at``.
- Modul-Attribut ``DWD_CAP_URL`` = volle Abruf-URL
  (``https://opendata.dwd.de/weather/alerts/cap/DISTRICT_DWD_STAT/Z_CAP_C_EDZW_LATEST_PVW_STATUS_PREMIUMDWD_DISTRICT_MUL.zip``),
  bei JEDEM Abruf zur Aufrufzeit gelesen (Tests lenken es auf einen lokalen
  Server um, Muster ``meteoalarm_feed.FEED_BASE_URL``).
- Modul-Cache ``_cache: dict`` (Schluessel ``"DE"``), uebergeben an
  ``warn_egress.cached_fetch`` (Dienst ``dwd_cap:DE``, Host ``opendata.dwd.de``).
- Modul-Attribut ``TIMEOUT`` (Sekunden oder ``httpx.Timeout``), zur Aufrufzeit
  gelesen -- Test 4 skaliert es fuer den Fall "keine Antwort in der Frist".
- ``OfficialAlert.source == "dwd"`` (Anzeige "DWD").

Kein Mock-Theater, kein Netz: der Abruf laeuft echt ueber ``httpx`` gegen einen
lokalen ``ThreadingHTTPServer`` mit der eingefrorenen Fixture (Muster #3833).
Zustaende werden ueber die echten Signale geprueft
(``warn_egress.observe_fetch_failure`` -> ``failed``/``not_covered``) und ueber
das echte Journal ``warn_service_calls.jsonl``.

RED-Grund: ``services.official_alerts.dwd_cap`` existiert nicht
(``ModuleNotFoundError`` in jedem Test).
"""
from __future__ import annotations

import pytest

from tests.tdd._dwd_cap_fixtures import (
    BASEL, DUESSELDORF, FRIESLAND, GARMISCH, GARMISCH_REGION, INNSBRUCK, SCHNEE_GAP,
    STURM_GAP, STURM_GAP_BIS, STURM_GAP_VON, T_SNAPSHOT, caches_leeren, dwd_auf_server,
    dwd_eintraege, dwd_zip_bytes, eintrag, journal, journal_umlenken, ma_codes, ma_feed_de,
    ma_feed_vorbelegen, nur_quellen, variante, warn_server, zip_aus,
)


@pytest.fixture(autouse=True)
def _saubere_caches():
    caches_leeren()
    yield
    caches_leeren()


@pytest.fixture
def server():
    with warn_server() as s:
        yield s


@pytest.fixture
def jpfad(monkeypatch, tmp_path):
    return journal_umlenken(monkeypatch, tmp_path)


def _abruf(quelle, punkt):
    """``fetch`` im echten Beobachtungsrahmen: (Warnungen, failed, not_covered)."""
    from services.official_alerts import warn_egress

    with warn_egress.observe_fetch_failure() as status:
        alerts = quelle.fetch(*punkt)
    return alerts, status["failed"], status["not_covered"]


def _profil(a):
    return (a.hazard, a.level, a.label, a.valid_from, a.valid_to, a.region_label,
            a.label_by_lang, a.label_lang)


# ═══════════════════════════ Test 1 (AC-1, AC-6 Journal) ═════════════════════


def test_t1_garmisch_aktive_warnung_mit_stufe_gefahr_zeitraum_region_und_herkunft_dwd(
    monkeypatch, server, jpfad,
):
    """AC-1 (Test 1).
    GIVEN ein Punkt im Kreis Garmisch-Partenkirchen und das eingefrorene
          DWD-Paket traegt dort u. a. die orange STURMBOEEN-Warnung
          (II 52, Moderate, 13.12. 03:00 - 14.12. 02:00 MEZ)
    WHEN  die amtlichen Warnungen fuer den Punkt ueber die Registry ermittelt
          werden (nur ``DwdCapSource`` registriert, Zeitpunkt der Aufnahme)
    THEN  erscheint diese Warnung mit Stufe 3, Gefahr ``wind_gust``, Zeitraum,
          Region und ``source == "dwd"``; die GESAMTE Ergebnisliste stimmt in
          Stufe, Gefahr, Text, Zeitraum, Region und Sprachbloecken mit dem
          bisherigen Weg (MeteoAlarm-Feed, zeitgleiche Aufnahme) ueberein;
          das Journal fuehrt den Abruf als ``dwd_cap:DE`` an ``opendata.dwd.de``.
    """
    from services.official_alerts import get_official_alerts_with_status
    from services.official_alerts.meteoalarm_feed import MeteoAlarmFeedSource

    dwd_cap = dwd_auf_server(monkeypatch, server)
    server.dwd(dwd_zip_bytes())
    quelle = dwd_cap.DwdCapSource()
    assert quelle.name == "dwd_cap"
    assert quelle.covers(*GARMISCH) is True

    with nur_quellen(quelle):
        alerts, unavailable = get_official_alerts_with_status(*GARMISCH, now=T_SNAPSHOT)

    assert unavailable is False
    sturm = [a for a in alerts if a.valid_from == STURM_GAP_VON and a.valid_to == STURM_GAP_BIS]
    assert len(sturm) == 1, f"genau EINE Sturmboeen-Warnung 03:00-02:00 erwartet, erhalten {alerts}"
    s = sturm[0]
    assert (s.hazard, s.level, s.label, s.region_label, s.source) == (
        "wind_gust", 3, "STURMBÖEN", GARMISCH_REGION, "dwd"), s
    assert all(a.source == "dwd" for a in alerts), alerts

    # Gegenstueck: derselbe Punkt ueber den bisherigen Weg (zeitgleiche Aufnahme).
    ma_feed_vorbelegen("DE", ma_feed_de())
    with nur_quellen(MeteoAlarmFeedSource("DE")):
        ma_alerts, _ = get_official_alerts_with_status(*GARMISCH, now=T_SNAPSHOT)
    assert ma_alerts, "Vorbedingung: MeteoAlarm-Aufnahme traegt Garmisch-Warnungen"
    assert sorted(map(_profil, alerts), key=repr) == sorted(map(_profil, ma_alerts), key=repr), (
        "DWD-Weg weicht vom bisherigen MeteoAlarm-Weg ab (Stufe/Gefahr/Text/Zeitraum/Region/"
        f"Sprachbloecke):\nDWD {sorted(map(_profil, alerts), key=repr)}\n"
        f"MA  {sorted(map(_profil, ma_alerts), key=repr)}")

    zeilen = [z for z in journal(jpfad) if z.get("service") == "dwd_cap:DE" and "ok" in z]
    assert zeilen, f"Journal ohne Abrufzeile dwd_cap:DE: {journal(jpfad)}"
    assert zeilen[-1]["host"] == "opendata.dwd.de" and zeilen[-1]["ok"] is True, zeilen[-1]


# ═══════════════════════════ Test 3 (AC-3 "keine Warnung") ═══════════════════


@pytest.mark.parametrize("fall", ["zelle_ohne_warnung", "gueltiges_leeres_zip"])
def test_t3_deutscher_punkt_ohne_warnung_leere_liste_ohne_ausfall(monkeypatch, server, fall):
    """AC-3 (Test 3).
    GIVEN ein Punkt in Deutschland, dessen Zelle im gueltigen Paket keine Warnung
          traegt (Duesseldorf in der Aufnahme) bzw. ein gueltiges, leeres ZIP
          (Garmisch)
    WHEN  die Warnungen ermittelt werden
    THEN  leere Liste, KEIN Ausfall-Signal und KEIN "nicht zustaendig" -- die
          Quelle ist zustaendig und sagt erfolgreich "keine Warnung".
    """
    from services.official_alerts import get_official_alerts_with_status

    dwd_cap = dwd_auf_server(monkeypatch, server)
    if fall == "zelle_ohne_warnung":
        punkt, body = DUESSELDORF, dwd_zip_bytes()
    else:
        punkt, body = GARMISCH, zip_aus({})
    server.dwd(body)
    quelle = dwd_cap.DwdCapSource()
    assert quelle.covers(*punkt) is True, "Positivkontrolle: deutscher Punkt ist zustaendig"

    alerts, failed, not_covered = _abruf(quelle, punkt)
    assert alerts == []
    assert failed is False, "gueltiges Paket ohne Treffer ist kein Ausfall"
    assert not_covered is False, "deutscher Punkt ist nicht 'nicht zustaendig'"
    assert server.abrufe, "das Paket muss tatsaechlich abgerufen worden sein"

    with nur_quellen(quelle):
        _alerts, unavailable = get_official_alerts_with_status(*punkt, now=T_SNAPSHOT)
    assert unavailable is False


# ═══════════════════════════ Test 4 (AC-3 "nicht abrufbar") ══════════════════


@pytest.mark.parametrize("fall", ["http_500", "abgeschnittenes_zip", "keine_antwort_in_frist"])
def test_t4_abruf_scheitert_gilt_als_nicht_abrufbar_nicht_als_keine_warnung(
    monkeypatch, server, jpfad, fall,
):
    """AC-3 (Test 4).
    GIVEN der Server antwortet mit HTTP 500, mit einem abgeschnittenen ZIP oder
          gar nicht innerhalb der (skalierten) Frist
    WHEN  die Warnungen fuer Garmisch ermittelt werden
    THEN  ``fetch`` liefert ``[]`` mit ``failed`` -- "amtliche Warnungen aktuell
          nicht abrufbar", nicht "keine Warnung"; ueber die Registry ist
          ``unavailable`` wahr; das Journal fuehrt ``dwd_cap:DE`` mit ``ok=False``.
    """
    from services.official_alerts import get_official_alerts_with_status

    dwd_cap = dwd_auf_server(monkeypatch, server)
    if fall == "http_500":
        server.dwd(b"Internal Server Error", status=500)
    elif fall == "abgeschnittenes_zip":
        voll = dwd_zip_bytes()
        server.dwd(voll[: len(voll) // 2])
    else:
        monkeypatch.setattr(dwd_cap, "TIMEOUT", 1.0)
        server.dwd(dwd_zip_bytes(), delay=3.0)

    quelle = dwd_cap.DwdCapSource()
    alerts, failed, _nc = _abruf(quelle, GARMISCH)
    assert alerts == []
    assert failed is True, f"{fall}: Abruf-/Archivfehler muss als 'nicht abrufbar' gelten"

    zeilen = [z for z in journal(jpfad) if z.get("service") == "dwd_cap:DE" and "ok" in z]
    assert zeilen and zeilen[0]["ok"] is False, f"{fall}: Journal-Zeile fehlt/ok: {zeilen}"

    with nur_quellen(quelle):
        _alerts, unavailable = get_official_alerts_with_status(*GARMISCH, now=T_SNAPSHOT)
    assert unavailable is True, f"{fall}: Registry muss 'nicht abrufbar' melden"


def test_t4_einzelne_defekte_xml_faerbt_den_abruf_nicht_als_ausfall(monkeypatch, server):
    """AC-3 / Spec Impl. 2 (Muster F005).
    GIVEN ein gueltiges ZIP mit einer unlesbaren XML-Datei neben der echten
          Garmisch-Sturmwarnung
    WHEN  die Warnungen fuer Garmisch ermittelt werden
    THEN  erscheint die echte Warnung, und der Abruf gilt NICHT als Ausfall.
    """
    dwd_cap = dwd_auf_server(monkeypatch, server)
    name, xml = eintrag(STURM_GAP)
    server.dwd(zip_aus({"kaputt.xml": b"<alert><info>abgeschnitten", name: xml}))

    alerts, failed, _nc = _abruf(dwd_cap.DwdCapSource(), GARMISCH)
    assert any(a.valid_from == STURM_GAP_VON and a.level == 3 for a in alerts), alerts
    assert failed is False


# ═══════════════════════════ Test 5 (AC-3 "nicht zustaendig") ════════════════


@pytest.mark.parametrize("punkt", [INNSBRUCK, BASEL], ids=["innsbruck", "basel"])
def test_t5_punkt_ausserhalb_deutschlands_nicht_zustaendig_ohne_ausfall_ohne_abruf(
    monkeypatch, server, punkt,
):
    """AC-3 (Test 5).
    GIVEN ein Punkt ausserhalb Deutschlands (Innsbruck, Basel)
    WHEN  ``covers()`` und ``fetch()`` laufen
    THEN  ``covers`` False, ``fetch`` leer mit "nicht zustaendig" und OHNE
          Ausfall-Signal, und es gab KEINEN Netzabruf (der Server zaehlt).
    Positivkontrolle: Garmisch ist zustaendig.
    """
    dwd_cap = dwd_auf_server(monkeypatch, server)
    server.dwd(dwd_zip_bytes())
    quelle = dwd_cap.DwdCapSource()
    assert quelle.covers(*GARMISCH) is True

    assert quelle.covers(*punkt) is False
    alerts, failed, not_covered = _abruf(quelle, punkt)
    assert alerts == []
    assert failed is False
    assert not_covered is True, "ausserhalb Deutschlands: mark_not_covered() erwartet"
    assert sum(server.abrufe.values()) == 0, f"kein Netzabruf erwartet: {dict(server.abrufe)}"


# ═══════════════════════════ Test 6 (AC-4 unbekannter Code) ══════════════════


def test_t6_unbekannter_ii_code_ins_drift_journal_bekannte_warnung_bleibt(
    monkeypatch, server, jpfad,
):
    """AC-4 (Test 6).
    GIVEN ein ZIP mit der echten Garmisch-Sturmwarnung (II 52) und einer aus der
          echten Schneewarnung abgeleiteten Warnung mit unbekanntem II-Code 999
    WHEN  die Warnungen fuer Garmisch ermittelt werden
    THEN  keine Ausnahme, kein Ausfall, die Sturmwarnung erscheint, die Warnung
          mit unbekanntem Code nicht, und das Journal enthaelt
          ``unknown_event_code`` mit dem Code ``999`` fuer ``dwd_cap:DE``.
    """
    dwd_cap = dwd_auf_server(monkeypatch, server)
    sturm_name, sturm = eintrag(STURM_GAP)
    _schnee_name, schnee = eintrag(SCHNEE_GAP)
    unb_name, unbekannt = variante(schnee, kennung="UNBEKANNT", ii="999", event_de="UNBEKANNT")
    server.dwd(zip_aus({sturm_name: sturm, unb_name: unbekannt}))

    alerts, failed, _nc = _abruf(dwd_cap.DwdCapSource(), GARMISCH)

    assert failed is False
    assert [(a.hazard, a.level, a.valid_from) for a in alerts] == [
        ("wind_gust", 3, STURM_GAP_VON)], alerts
    drift = [z for z in journal(jpfad) if z.get("drift") == "unknown_event_code"]
    assert any(z["service"] == "dwd_cap:DE" and str(z["zone_code"]) == "999" for z in drift), (
        f"Drift-Journal ohne unknown_event_code 999: {journal(jpfad)}")


def test_t6_unbekannte_warnzelle_ins_drift_journal_kuesten_und_seezellen_nicht(
    monkeypatch, server, jpfad,
):
    """AC-4 / Spec Impl. 3 (unbekannte Zelle), korrigiert durch #3848.
    GIVEN die eingefrorene Aufnahme -- ein echter Eintrag traegt neben den
          Kreisen die Binnensee-Zellen ``203464000`` (Zwischenahner Meer) und
          ``203258000`` (Duemmer See), ein anderer nur die Seezelle
          ``501000006``; dazu eine Variante desselben Eintrags, in der die
          Seezelle durch eine wirklich unbekannte Kreis-Zelle ``199999000``
          ersetzt ist
    WHEN  die Warnungen fuer Friesland ermittelt werden
    THEN  Friesland bekommt seine Windwarnung, kein Ausfall; das Journal fuehrt
          ``unknown_warncell`` fuer ``199999000``, aber weder eine ``501``- noch
          eine Binnensee-Zelle (``2...``): deren Seeflaeche liegt in einem
          Kreis, ihr Fehlen ist kein Drift (Fehlalarm 13.12.2026, #3848).
    """
    dwd_cap = dwd_auf_server(monkeypatch, server)
    eintraege = dwd_eintraege()
    see_name, see_xml = next((n, x) for n, x in eintraege.items() if b"203464000" in x)
    eintraege["UNBEKANNT." + see_name] = see_xml.replace(b"203464000", b"199999000").replace(
        b"<identifier>", b"<identifier>UNBEKANNT.")
    server.dwd(zip_aus(eintraege))

    alerts, failed, _nc = _abruf(dwd_cap.DwdCapSource(), FRIESLAND)

    assert failed is False
    assert any(a.hazard == "wind_gust" for a in alerts), alerts
    drift = [z for z in journal(jpfad) if z.get("drift") == "unknown_warncell"
             and z.get("service") == "dwd_cap:DE"]
    zellen = {str(z["zone_code"]) for z in drift}
    assert "199999000" in zellen, f"unbekannte Zelle fehlt im Drift-Journal: {journal(jpfad)}"
    assert not {z for z in zellen if z.startswith("501")}, zellen
    assert not {z for z in zellen if z.startswith("2")}, (
        f"Binnensee-Zellen faelschlich als Drift gemeldet: {zellen}")


# ═══════════════════════════ Test 7 (AC-4 Status/Severity) ═══════════════════


def test_t7_testwarnung_erscheint_nicht_extreme_erscheint_als_stufe_4(monkeypatch, server):
    """AC-4 (Test 7).
    GIVEN ein ZIP mit der echten Garmisch-Schneewarnung als ``status=Test`` und
          der echten Garmisch-Sturmwarnung mit ``severity=Extreme``
    WHEN  die Warnungen fuer Garmisch ermittelt werden
    THEN  erscheint die Testwarnung nicht, die Sturmwarnung erscheint mit Stufe 4.
    Gegenprobe: dieselbe Schneewarnung mit ``status=Actual`` erscheint (Stufe 3).
    """
    dwd_cap = dwd_auf_server(monkeypatch, server)
    _sn, schnee = eintrag(SCHNEE_GAP)
    _st, sturm = eintrag(STURM_GAP)
    test_name, testwarnung = variante(schnee, kennung="TEST", status="Test")
    ext_name, extreme = variante(sturm, kennung="EXTREME", severity="Extreme")
    server.dwd(zip_aus({test_name: testwarnung, ext_name: extreme}))

    alerts, failed, _nc = _abruf(dwd_cap.DwdCapSource(), GARMISCH)
    assert failed is False
    assert not [a for a in alerts if a.hazard == "snow"], f"Testwarnung erscheint: {alerts}"
    assert [(a.hazard, a.level) for a in alerts] == [("wind_gust", 4)], alerts

    dwd_cap._cache.clear()
    echt_name, echt = variante(schnee, kennung="ACTUAL")
    server.dwd(zip_aus({echt_name: echt}))
    gegen, _f, _n = _abruf(dwd_cap.DwdCapSource(), GARMISCH)
    assert [(a.hazard, a.level) for a in gegen] == [("snow", 3)], gegen


# ═══════════════════════════ Test 8 (AC-1 Typ-Gruppen) ═══════════════════════

#: Typ-Gruppen (Spec Test 8) mit II-Code und MeteoAlarm-``event``/``GROUP`` aus
#: dem Snapshot (README, II-Code-Liste). Gewitter, Nebel und Dauerregen kamen im
#: DWD-Paket der Aufnahme nicht vor: die Eintraege werden aus der echten
#: Garmisch-Sturmwarnung abgeleitet (II/GROUP/event ersetzt), das Gegenstueck ist
#: der echte MeteoAlarm-Eintrag desselben II-Codes.
_GRUPPEN = [
    ("wind", "52", "WIND", "STURMBÖEN"),
    ("glaette", "84", "SLIPPERINESS", "GLÄTTE"),
    ("schnee", "71", "SNOWFALL", "SCHNEEFALL"),
    ("gewitter", "31", "WIND", "GEWITTER"),
    ("nebel", "59", "FOG", "NEBEL"),
    ("frost", "22", "FROST", "FROST"),
    ("kueste", "11", "WIND", "BÖEN"),
    ("dauerregen", "63", "RAIN", "DAUERREGEN"),
]


def _ma_gefahren_fuer_ii(ii: str) -> set:
    """Gefahren, die der bisherige Weg fuer einen echten MeteoAlarm-Eintrag
    dieses II-Codes liefert (geteilter Mapper, unveraendert)."""
    from services.official_alerts.meteoalarm import _group_and_map_info_entries
    from services.official_alerts.meteoalarm_feed import _info_entries_from_alert

    for w in ma_feed_de()["warnings"]:
        alert = w["alert"]
        if ma_codes(alert).get("II") == ii and "AllClear" not in (
                alert["info"][0].get("responseType") or []):
            return {a.hazard for a in _group_and_map_info_entries(_info_entries_from_alert(alert))}
    raise AssertionError(f"Fixture-Vorbedingung: kein MeteoAlarm-Gegenstueck fuer II {ii}")


@pytest.mark.parametrize("gruppe, ii, group, event", _GRUPPEN, ids=[g[0] for g in _GRUPPEN])
def test_t8_typgruppe_gleiche_gefahr_wie_meteoalarm(monkeypatch, server, gruppe, ii, group, event):
    """AC-1 (Test 8).
    GIVEN je ein DWD-Eintrag der Typ-Gruppen Wind, Glaette, Schnee, Gewitter,
          Nebel, Frost, Kueste, Dauerregen fuer Garmisch (Severity Minor)
    WHEN  die Warnungen fuer Garmisch ermittelt werden
    THEN  erscheint er mit derselben Gefahr wie das MeteoAlarm-Gegenstueck
          desselben II-Codes; Nebel und Kueste erscheinen wie bei MeteoAlarm nicht.
    """
    dwd_cap = dwd_auf_server(monkeypatch, server)
    erwartet = _ma_gefahren_fuer_ii(ii)
    if gruppe in ("nebel", "kueste"):
        assert erwartet == set(), f"Vorbedingung: MeteoAlarm verwirft {gruppe}: {erwartet}"
    else:
        assert len(erwartet) == 1, f"Vorbedingung: eindeutige Gefahr fuer II {ii}: {erwartet}"

    _n, sturm = eintrag(STURM_GAP)
    name, xml = variante(sturm, kennung=f"T8-{gruppe}", ii=ii, group=group,
                         event_de=event, severity="Minor")
    server.dwd(zip_aus({name: xml}))

    alerts, failed, _nc = _abruf(dwd_cap.DwdCapSource(), GARMISCH)
    assert failed is False
    assert {a.hazard for a in alerts} == erwartet, (
        f"{gruppe} (II {ii}): DWD {[(a.hazard, a.level) for a in alerts]} vs MeteoAlarm {erwartet}")
    assert all(a.level == 2 for a in alerts), alerts


# ═══════════════ Amtliche DWD-Codeliste (Tech-Lead-Entscheid #3842) ═════════
#
# Quelle: DWD, "Warnungen (WW/WU) -- Stand 01.02.2024", Version 6,
# https://www.dwd.de/DE/leistungen/opendata/help/warnungen/warning_codes_pdf.pdf
# Je II-Code der MeteoAlarm-``awareness_type`` (Regel, kein Modell). Die
# erwartete Gefahr kommt aus dem UNVERAENDERTEN geteilten Mapper
# (``meteoalarm._TYPE_HAZARD_MAP``), nicht aus der Implementierung.

_AMTLICH_TYP: dict[str, int] = {
    **{c: 1 for c in ("51", "52", "53", "54", "55", "56")},
    **{c: 2 for c in ("70", "71", "72", "73", "74", "75", "76", "84", "85", "86", "87")},
    **{c: 3 for c in ("31", "33", "34", "36", "38", "40", "41", "42", "44", "45", "46",
                      "48", "49", "90", "91", "92", "93", "95", "96")},
    "59": 4,
    "247": 5, "248": 5,
    "22": 6, "82": 6,
    **{c: 7 for c in ("11", "12", "13", "14", "15", "16")},
    **{c: 10 for c in ("61", "62", "63", "64", "65", "66", "88", "89")},
}
#: Bewusst nicht angezeigt, ohne Drift: 79 Leiterseilschwingungen (nicht im
#: Open-Data-CAP), 98/99 Test, 246 UV-Index (kein MeteoAlarm-Typ), 57/58
#: Binnensee Starkwind/Sturm (Seewarnung, analog Kueste).
_AMTLICH_IGNORIERT = ("79", "98", "99", "246", "57", "58")


def _garmisch_mit(monkeypatch, server, *, kennung, **felder):
    """Eine aus der echten Garmisch-Sturmwarnung abgeleitete Variante als
    einziges Paket; liefert (Warnungen, failed)."""
    dwd_cap = dwd_auf_server(monkeypatch, server)
    _n, sturm = eintrag(STURM_GAP)
    name, xml = variante(sturm, kennung=kennung, **felder)
    server.dwd(zip_aus({name: xml}))
    alerts, failed, _nc = _abruf(dwd_cap.DwdCapSource(), GARMISCH)
    return alerts, failed


def _drift_codes(jpfad) -> set:
    return {str(z["zone_code"]) for z in journal(jpfad)
            if z.get("drift") == "unknown_event_code" and z.get("service") == "dwd_cap:DE"}


@pytest.mark.parametrize("ii", sorted([*_AMTLICH_TYP, *_AMTLICH_IGNORIERT], key=int))
def test_amtliche_codeliste_jeder_code_abgebildet_oder_bewusst_ignoriert_nie_drift(
    monkeypatch, server, jpfad, ii,
):
    """Tech-Lead-Entscheid #3842 (a).
    GIVEN ein DWD-Eintrag (Garmisch, Severity Moderate) mit einem II-Code der
          amtlichen DWD-Liste
    WHEN  die Warnungen fuer Garmisch ermittelt werden
    THEN  erscheint er mit der Gefahr seines amtlichen Typs (Stufe 3) bzw. --
          Nebel, Kueste, Ignore-Menge -- gar nicht, und es entsteht NIE ein
          ``unknown_event_code``-Drift.
    """
    from services.official_alerts.meteoalarm import _TYPE_HAZARD_MAP

    alerts, failed = _garmisch_mit(monkeypatch, server, kennung=f"AMTL-{ii}", ii=ii,
                                   event_de=f"AMTLICHER CODE {ii}")
    assert failed is False
    erwartet = set() if ii in _AMTLICH_IGNORIERT else (
        {_TYPE_HAZARD_MAP[_AMTLICH_TYP[ii]]} if _AMTLICH_TYP[ii] in _TYPE_HAZARD_MAP else set())
    assert {a.hazard for a in alerts} == erwartet, (ii, alerts)
    assert all(a.level == 3 for a in alerts), alerts
    assert ii not in _drift_codes(jpfad), f"II {ii} steht in der amtlichen Liste, kein Drift"


@pytest.mark.parametrize("ii, event, severity, gefahr, stufe", [
    ("56", "EXTREME ORKANBÖEN", "Extreme", "wind_gust", 4),
    ("41", "SCHWERES GEWITTER mit ORKANBÖEN", "Severe", "thunderstorm", 4),
    ("73", "EXTREM STARKER SCHNEEFALL", "Extreme", "snow", 4),
    ("248", "EXTREME HITZE", "Extreme", "extreme_heat", 4),
], ids=["orkan_56", "gewitter_41", "schnee_73", "hitze_248"])
def test_unwetter_codes_werden_angezeigt(monkeypatch, server, jpfad, ii, event, severity,
                                         gefahr, stufe):
    """Tech-Lead-Entscheid #3842 (b).
    GIVEN ein Unwetter-Eintrag (II 56/41/73/248) mit Severity Severe/Extreme
    WHEN  die Warnungen fuer Garmisch ermittelt werden
    THEN  erscheint er mit der richtigen Gefahr und Stufe 4, ohne Drift.
    """
    alerts, failed = _garmisch_mit(monkeypatch, server, kennung=f"UNW-{ii}", ii=ii,
                                   event_de=event, severity=severity)
    assert failed is False
    assert [(a.hazard, a.level, a.label) for a in alerts] == [(gefahr, stufe, event)], alerts
    assert not _drift_codes(jpfad)


def test_vorabinformation_erscheint_wie_bei_meteoalarm_als_warnung(monkeypatch, server, jpfad):
    """Tech-Lead-Entscheid #3842 (c, korrigiert: gleiches Verhalten wie heute).
    GIVEN ein Eintrag II 85 mit ``event`` "VORABINFORMATION GLATTEIS"
          (Severity Severe) -- MeteoAlarm-DE fuehrt genau diesen Eintrag als
          ``awareness_type`` 2 (Fixture ``feed_germany_zeitgleich``)
    WHEN  die Warnungen fuer Garmisch ermittelt werden
    THEN  erscheint er als Glaette-Warnung (``snow``) mit Stufe aus der
          Severity (4), ohne Ausfall und ohne Drift.
    Gegenprobe: II 99 TEST-VORABINFORMATION erscheint nicht (Ignore-Menge),
    ebenfalls ohne Drift.
    """
    alerts, failed = _garmisch_mit(monkeypatch, server, kennung="VORAB85", ii="85",
                                   group="SLIPPERINESS", event_de="VORABINFORMATION GLATTEIS",
                                   severity="Severe")
    assert failed is False
    assert [(a.hazard, a.level, a.label) for a in alerts] == [
        ("snow", 4, "VORABINFORMATION GLATTEIS")], alerts
    assert not _drift_codes(jpfad)

    from services.official_alerts import dwd_cap  # bereits auf den lokalen Server gelenkt

    dwd_cap._cache.clear()
    _n, sturm = eintrag(STURM_GAP)
    name, xml = variante(sturm, kennung="VORAB99", ii="99",
                         event_de="TEST-VORABINFORMATION UNWETTER", severity="Severe")
    server.dwd(zip_aus({name: xml}))
    gegen, failed99, _nc = _abruf(dwd_cap.DwdCapSource(), GARMISCH)
    assert failed99 is False
    assert gegen == [], f"Test-Vorabinformation 99 angezeigt: {gegen}"
    assert not _drift_codes(jpfad)


def test_uv_index_246_erscheint_nicht_und_schreibt_keinen_drift(monkeypatch, server, jpfad):
    """Tech-Lead-Entscheid #3842 (d).
    GIVEN ein Eintrag II 246 (UV-INDEX) neben nichts sonst
    WHEN  die Warnungen fuer Garmisch ermittelt werden
    THEN  erscheint er nicht, kein Ausfall und KEIN ``unknown_event_code``.
    """
    alerts, failed = _garmisch_mit(monkeypatch, server, kennung="UV", ii="246",
                                   event_de="UV-INDEX", severity="Minor")
    assert failed is False
    assert alerts == []
    assert "246" not in _drift_codes(jpfad)


# ═══════════════ Adversary F001/F002: Rueckzug und Aufhebung ═════════════════


def _umgeschrieben(xml: bytes, *, msg_type=None, response_type=None) -> bytes:
    """Echter Eintrag mit ersetztem ``msgType`` bzw. ``responseType`` (in ALLEN
    Sprachbloecken) -- deterministisch aus der Fixture, nie frei erfunden."""
    import xml.etree.ElementTree as ET

    ns = "{urn:oasis:names:tc:emergency:cap:1.2}"
    ET.register_namespace("", "urn:oasis:names:tc:emergency:cap:1.2")
    root = ET.fromstring(xml)
    if msg_type is not None:
        root.find(ns + "msgType").text = msg_type
    if response_type is not None:
        for info in root.findall(ns + "info"):
            for rt in info.findall(ns + "responseType"):
                rt.text = response_type
    return b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n' + ET.tostring(
        root, encoding="utf-8")


@pytest.mark.parametrize("fall", ["cancel", "allclear"])
def test_rueckzug_cancel_und_aufhebung_allclear_erscheinen_nicht(monkeypatch, server, fall):
    """Adversary F001 (msgType Cancel) / F002 (responseType AllClear), Spec Impl. 3.
    GIVEN die echte Garmisch-Sturmwarnung, einmal als ``msgType=Cancel``,
          einmal mit ``responseType=AllClear`` in allen Sprachbloecken
    WHEN  die Warnungen fuer Garmisch ermittelt werden
    THEN  erscheint keine Warnung und kein Ausfall -- ein Rueckzug bzw. eine
          Aufhebung ist nie selbst eine Warnung.
    Positivkontrolle: derselbe unveraenderte Eintrag erscheint (wind_gust, 3).
    """
    dwd_cap = dwd_auf_server(monkeypatch, server)
    name, sturm = eintrag(STURM_GAP)
    server.dwd(zip_aus({name: sturm}))
    kontrolle, _f, _nc = _abruf(dwd_cap.DwdCapSource(), GARMISCH)
    assert [(a.hazard, a.level) for a in kontrolle] == [("wind_gust", 3)], kontrolle

    dwd_cap._cache.clear()
    if fall == "cancel":
        xml = _umgeschrieben(sturm, msg_type="Cancel")
    else:
        xml = _umgeschrieben(sturm, response_type="AllClear")
    server.dwd(zip_aus({name: xml}))
    alerts, failed, _nc = _abruf(dwd_cap.DwdCapSource(), GARMISCH)
    assert failed is False
    assert alerts == [], f"{fall}: Rueckzug/Aufhebung als Warnung angezeigt: {alerts}"
