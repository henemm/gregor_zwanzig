"""TDD -- Issue #3342: Orte "Vergleich zum Vortag" als Zusatzblock.

SPEC: docs/specs/modules/feat_3342_orte_vortag_vergleich.md (AC-1 bis AC-17;
AC-13/14 Editor in ``frontend/.../orte_vortag_3342.test.ts``, AC-18 Validator
in ``test_orte_vortag_validator_3342.py``).

Kette wie in ``test_orte_kompakt_mail.py``: rohes Preset im Nutzerverzeichnis
-> echter Loader -> ``send_one_compare_preset`` bis an ``EmailOutput.send``
(echte Klasse, nur die Netz-Naht ersetzt). Wetter offline ueber eine echte
Engine-Subklasse. Der Vortag-Stand wird ueber den echten Store geschrieben.
"""
from __future__ import annotations

import dataclasses
import json
from datetime import datetime, timedelta

import pytest

from tests.helpers.einstellung_gleich_mail_orte import (
    JETZT_UTC,
    ORTE,
    ZIELTAG,
    _ergebnis_je_ort,
    orte_anlegen,
    preset_dict,
    profil_anlegen,
    transport_umgebung,
)
from tests.helpers.orte_telegram_text import ort_nachricht, orte_telegram_text
from tests.helpers.transport_mitschrift import aufzeichner_installieren
from tests.tdd.test_orte_kompakt_mail import _Engine, _ablegen

AGG = {"temperature": "max", "wind": "max", "precipitation": "sum"}
NAMEN = [v[0] for v in ORTE.values()]
GESTERN = ZIELTAG - timedelta(days=1)


def _preset(*, schalter=True, preset_id="orte-vortag", metriken=("temperature", "wind", "precipitation"),
            email_format=None, telegram=False, kurzform=False, location_ids=None):
    roh = preset_dict("basis")
    roh["id"] = preset_id
    roh["send_telegram"] = telegram
    roh["send_sms"] = False
    roh["outlook_enabled"] = False
    roh["hourly_enabled"] = False
    if location_ids is not None:
        roh["location_ids"] = list(location_ids)
    dc = roh.setdefault("display_config", {})
    dc["channel_active_metrics"] = {
        "email": [{"metric_id": m, "aggregation": AGG[m]} for m in metriken]}
    if schalter is not None:
        dc["show_yesterday_comparison"] = schalter
    if email_format:
        dc["email_format"] = email_format
    if kurzform:
        dc["telegram_style"] = "kurzform"
    return roh


def _heute(loc_id):
    from services.weather_metrics import summarize_points

    return summarize_points(_ergebnis_je_ort()[loc_id].hourly_data)


def _vortag_schreiben(uid, preset_id, loc_ids=None, *, temp=-6.0, wind=-25.0, tag=GESTERN):
    """Gestern = heute minus Delta (waermer UND windiger heute)."""
    from services.compare_weather_snapshot import CompareWeatherSnapshotService

    store = CompareWeatherSnapshotService(user_id=uid)
    for loc_id in loc_ids or list(ORTE):
        s = dataclasses.replace(
            _heute(loc_id), temp_max_c=_heute(loc_id).temp_max_c + temp,
            wind_max_kmh=_heute(loc_id).wind_max_kmh + wind)
        store.save_vortag(preset_id, loc_id, tag, s)


def _senden(monkeypatch, roh, *, uid=None, language=None, vorher=None, on_demand=False, report_type=None):
    from freezegun import freeze_time

    from app.config import Settings
    from app.loader import get_data_root, load_all_locations
    from services.scheduler_dispatch_service import send_one_compare_preset
    from tests.tdd._compare_kette_fixtures import preset_laden

    mit = aufzeichner_installieren(monkeypatch)
    uid = profil_anlegen(uid, language=language)
    orte_anlegen(uid)
    _ablegen(uid, roh)
    if vorher:
        vorher(uid)
    telegram, sms = [], []
    with transport_umgebung(), _Engine(), freeze_time(JETZT_UTC):
        settings = Settings().with_user_profile(uid)
        preset = preset_laden(uid, roh["id"])
        send_one_compare_preset(
            preset, settings, uid, str(get_data_root()),
            all_locations_cache=load_all_locations(user_id=uid),
            target_date=ZIELTAG, tage_ab_ortstag=0, on_demand=on_demand,
            telegram_sink=telegram.append, sms_sink=lambda t, *a, **k: sms.append(t),
            report_type=report_type,
        )
    mail = mit.sendungen("email")[0]
    return uid, mail, telegram, sms


def _dateien(uid, preset_id):
    from app.loader import get_data_dir

    ordner = get_data_dir(uid) / "compare_weather_snapshots"
    return sorted(p.name for p in ordner.glob(f"{preset_id}__*__vortag_*.json")) if ordner.is_dir() else []


TITEL_DE = "VERGLEICH ZUM VORTAG"


# ---------------------------------------------------------------------------
# Resolver + Store + Adapter (Einheiten ueber echte Klassen)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("wert, soll", [(True, True), (False, False), (None, False), ("ja", False), ("true", False)])
def test_resolver_schalter_nur_true_schaltet_ein(wert, soll):
    from services.report_config_resolver import resolve_compare_render_options

    roh = _preset(schalter=wert)
    assert resolve_compare_render_options(roh).show_yesterday_comparison is soll


def test_ac9_store_prune_und_trennung(tmp_path, monkeypatch):
    """AC-9: Dateien aelter als 7 Tage vor dem Zieltag (auch fremder Orte) weg;
    andere Abos und Nutzer bleiben; Abo-Loeschung raeumt nur das eigene Abo."""
    from services.compare_weather_snapshot import CompareWeatherSnapshotService
    from tests.tdd._einstellung_auslieferung_fixtures import frisches_profil

    uid, uid2 = frisches_profil(), frisches_profil()
    summ = _heute("loc-kronplatz")
    a = CompareWeatherSnapshotService(user_id=uid)
    b = CompareWeatherSnapshotService(user_id=uid2)
    alt = ZIELTAG - timedelta(days=10)
    a.save_vortag("abo1", "ort-weg", alt, summ)       # Fremdort, zu alt
    a.save_vortag("abo1", "loc-kronplatz", GESTERN, summ)
    a.save_vortag("abo2", "loc-kronplatz", alt, summ)  # anderes Abo: nicht angefasst
    b.save_vortag("abo1", "loc-kronplatz", alt, summ)  # anderer Nutzer
    a.save_vortag("abo1", "loc-kronplatz", ZIELTAG, summ)  # schreibt + raeumt
    assert _dateien(uid, "abo1") == [
        f"abo1__loc-kronplatz__vortag_{GESTERN}.json", f"abo1__loc-kronplatz__vortag_{ZIELTAG}.json"]
    assert len(_dateien(uid, "abo2")) == 1 and len(_dateien(uid2, "abo1")) == 1
    assert a.load_vortag("abo1", "loc-kronplatz", GESTERN) is not None
    assert a.load_vortag("abo1", "loc-kronplatz", ZIELTAG - timedelta(days=5)) is None
    a.delete("abo1")
    assert _dateien(uid, "abo1") == [] and len(_dateien(uid, "abo2")) == 1


def test_adapter_saetze_de_en():
    from services.day_comparison import DayComparisonService, summarize_orte_vortag

    heute = _heute("loc-kronplatz")
    gestern = dataclasses.replace(heute, temp_max_c=heute.temp_max_c - 6, wind_max_kmh=heute.wind_max_kmh - 25)
    comp = DayComparisonService().compare_ort(heute, gestern)
    de = summarize_orte_vortag(comp, ["temperature", "wind"], lang="de", ort="Kronplatz")
    assert de.startswith("Kronplatz: ") and "wärmer" in de and "windiger" in de
    en = summarize_orte_vortag(comp, ["temperature", "wind"], lang="en", ort="Kronplatz")
    assert en.startswith("Kronplatz: ") and "warmer" in en and "windier" in en
    gleich = DayComparisonService().compare_ort(heute, heute)
    assert summarize_orte_vortag(gleich, ["temperature"], lang="de", ort="K") == "K: ähnliches Wetter"
    assert summarize_orte_vortag(gleich, ["temperature"], lang="de") == "ähnliches Wetter"
    assert summarize_orte_vortag(comp, [], lang="de", ort="K") == ""
    assert summarize_orte_vortag(None, ["temperature"], lang="de") == ""


# ---------------------------------------------------------------------------
# Mail (AC-1 bis AC-6)
# ---------------------------------------------------------------------------


def _bloecke(mail):
    html, text = mail["body"], mail["plain_text_body"]
    return html, text


def test_ac1_bestand_ohne_feld_unveraendert_auch_mit_vortag_dateien(monkeypatch):
    """AC-1: ohne Feld (bzw. Schalter aus) ist die Mail byte-gleich, auch wenn Vortag-Dateien da sind."""
    uid = "u-3342-bestand"
    _, ohne_feld, _, _ = _senden(monkeypatch, _preset(schalter=None), uid=uid)
    _, aus, _, _ = _senden(monkeypatch, _preset(schalter=False), uid=uid,
                           vorher=lambda u: _vortag_schreiben(u, "orte-vortag"))
    for m in (ohne_feld, aus):
        assert TITEL_DE not in m["body"].upper() and TITEL_DE not in m["plain_text_body"].upper()
    assert ohne_feld["body"] == aus["body"] and ohne_feld["plain_text_body"] == aus["plain_text_body"]


def test_ac2_block_zeile_je_ort_html_und_text(monkeypatch):
    """AC-2: Block unter der Uebersicht, eine Zeile je Ort, HTML und Text gleich."""
    _, mail, _, _ = _senden(monkeypatch, _preset(), vorher=lambda u: _vortag_schreiben(u, "orte-vortag"))
    html, text = _bloecke(mail)
    assert TITEL_DE in text.upper() and TITEL_DE in html.upper()
    zeilen = [z for z in text.splitlines() if z.split(":")[0] in NAMEN and "wärmer" in z]
    assert len(zeilen) == len(NAMEN), text
    assert all("windiger" in z for z in zeilen)
    assert [z.split(":")[0] for z in zeilen] == NAMEN  # Abo-Reihenfolge
    for n in NAMEN:
        assert f"{n}: " in html
    # unter der Uebersicht, vor den Orts-Abschnitten
    assert html.upper().index(TITEL_DE) > html.index("<table")


def test_ac3_nur_gewaehlte_metriken(monkeypatch):
    """AC-3: Niederschlag aendert sich stark, ist aber nicht gewaehlt -> nicht in der Zeile;
    leere Auswahl -> kein Block."""
    def vorher(u):
        from services.compare_weather_snapshot import CompareWeatherSnapshotService
        store = CompareWeatherSnapshotService(user_id=u)
        for lid in ORTE:
            h = _heute(lid)
            store.save_vortag("orte-vortag", lid, GESTERN, dataclasses.replace(
                h, temp_max_c=h.temp_max_c - 6, precip_sum_mm=(h.precip_sum_mm or 0) + 30))
    _, mail, _, _ = _senden(monkeypatch, _preset(metriken=("temperature", "wind")), vorher=vorher)
    zeilen = [z for z in mail["plain_text_body"].splitlines() if z.split(":")[0] in NAMEN and "wärmer" in z]
    assert zeilen and not any("trockener" in z or "nasser" in z for z in zeilen)


def test_ac4_ohne_vortag_kein_block_kein_fehler(monkeypatch):
    """AC-4: kein Vortag (auch nur ein Vorgestern-Stand) -> Mail ohne Block und ohne Hinweis."""
    _, ohne, _, _ = _senden(monkeypatch, _preset())
    assert TITEL_DE not in ohne["plain_text_body"].upper()
    _, luecke, _, _ = _senden(monkeypatch, _preset(), uid="u-3342-luecke",
                              vorher=lambda u: _vortag_schreiben(u, "orte-vortag", tag=GESTERN - timedelta(days=1)))
    assert TITEL_DE not in luecke["plain_text_body"].upper() and TITEL_DE not in luecke["body"].upper()


def test_ac5_nur_orte_mit_vortag(monkeypatch):
    """AC-5: zwei von drei Orten mit Vortag -> nur diese zwei im Block."""
    _, mail, _, _ = _senden(monkeypatch, _preset(),
                            vorher=lambda u: _vortag_schreiben(u, "orte-vortag", ["loc-kronplatz", "loc-ahrntal"]))
    text = mail["plain_text_body"]
    block = _block(text)
    assert "Kronplatz" in block and "Ahrntal" in block and "Sulden" not in block


def test_ac6_ein_ort_ohne_ortsnamen(monkeypatch):
    """AC-6: genau ein Ort -> nur der Satz, kein Ortsname, kein Plural."""
    roh = _preset(location_ids=["loc-kronplatz"])
    _, mail, _, _ = _senden(monkeypatch, roh,
                            vorher=lambda u: _vortag_schreiben(u, "orte-vortag", ["loc-kronplatz"]))
    text = mail["plain_text_body"]
    block = _block(text).splitlines()
    zeilen = [z for z in block if z.strip()]
    assert zeilen and "Kronplatz" not in zeilen[0] and "wärmer" in zeilen[0]


# ---------------------------------------------------------------------------
# Schreibpfad (AC-7, AC-8)
# ---------------------------------------------------------------------------


def test_ac7_schreibt_auch_bei_schalter_aus_und_block_erscheint_danach(monkeypatch):
    uid, m1, _, _ = _senden(monkeypatch, _preset(schalter=False), uid="u-3342-schreiben")
    assert _dateien(uid, "orte-vortag") == sorted(f"orte-vortag__{lid}__vortag_{ZIELTAG}.json" for lid in ORTE)
    p = next(iter((__import__("app.loader", fromlist=["x"]).get_data_dir(uid) / "compare_weather_snapshots").glob("*__vortag_*")))
    assert json.loads(p.read_text())["hourly"], "Stundenwerte liegen dabei (#4194)"
    assert TITEL_DE not in m1["plain_text_body"].upper()


def test_ac8_on_demand_schreibt_nicht_zeigt_aber_block(monkeypatch):
    uid, mail, _, _ = _senden(monkeypatch, _preset(), on_demand=True,
                              vorher=lambda u: _vortag_schreiben(u, "orte-vortag"))
    assert _dateien(uid, "orte-vortag") == sorted(f"orte-vortag__{lid}__vortag_{GESTERN}.json" for lid in ORTE)
    assert TITEL_DE in mail["plain_text_body"].upper()


# ---------------------------------------------------------------------------
# Telegram, SMS, Kompakt (AC-10 bis AC-12)
# ---------------------------------------------------------------------------


def test_ac10_telegram_zeile_je_ort(monkeypatch):
    vor = lambda u: _vortag_schreiben(u, "orte-vortag")  # noqa: E731
    _, _, tg_an, _ = _senden(monkeypatch, _preset(telegram=True), vorher=vor)
    _, _, tg_aus, _ = _senden(monkeypatch, _preset(telegram=True, schalter=False), vorher=vor)
    # #3710 (ADR-0134): Orte-Telegram = [Kopf, Ort_1, ...]; die Zeile steht je
    # Ort-Nachricht genau einmal, nie im Kopf.
    assert tg_an and orte_telegram_text(tg_an[0]).count("Ggü. Vortag:") == len(NAMEN), tg_an[0]
    assert "Ggü. Vortag" not in orte_telegram_text(tg_an[0][0])
    for name in NAMEN:
        assert ort_nachricht(tg_an[0], name).count("Ggü. Vortag:") == 1, name
    assert "Ggü. Vortag" not in orte_telegram_text(tg_aus[0])


def test_ac11_sms_premium_und_kurzform_byte_gleich(monkeypatch):
    vor = lambda u: _vortag_schreiben(u, "orte-vortag")  # noqa: E731
    roh_an = _preset(telegram=True, kurzform=True)
    roh_aus = _preset(telegram=True, kurzform=True, schalter=False)
    for r in (roh_an, roh_aus):
        r["send_sms"] = True
    _, _, tg_an, sms_an = _senden(monkeypatch, roh_an, vorher=vor)
    _, _, tg_aus, sms_aus = _senden(monkeypatch, roh_aus, vorher=vor)
    assert sms_an == sms_aus and sms_an
    assert tg_an == tg_aus


def test_ac12_kompakt_ignoriert_block(monkeypatch):
    _, mail, _, _ = _senden(monkeypatch, _preset(email_format="compact"),
                            vorher=lambda u: _vortag_schreiben(u, "orte-vortag"))
    assert mail["mail_format"] == "compact"
    assert "VORTAG" not in mail["body"].upper()


# ---------------------------------------------------------------------------
# Sprache, Nutzertrennung, Fail-soft (AC-15 bis AC-17)
# ---------------------------------------------------------------------------


def test_ac15_englisch(monkeypatch):
    _, mail, _, _ = _senden(monkeypatch, _preset(telegram=True), language="en",
                            vorher=lambda u: _vortag_schreiben(u, "orte-vortag"))
    text = mail["plain_text_body"]
    assert "COMPARISON WITH THE DAY BEFORE" in text.upper()
    assert "warmer" in text and "windier" in text and "wärmer" not in text


def test_ac16_zwei_nutzer_getrennt(monkeypatch):
    uid_a, mail_a, _, _ = _senden(monkeypatch, _preset(schalter=True), uid="u-3342-a",
                                  vorher=lambda u: _vortag_schreiben(u, "orte-vortag"))
    uid_b, mail_b, _, _ = _senden(monkeypatch, _preset(schalter=False), uid="u-3342-b",
                                  vorher=lambda u: _vortag_schreiben(u, "orte-vortag"))
    assert uid_a != uid_b
    assert TITEL_DE in mail_a["plain_text_body"].upper()
    assert TITEL_DE not in mail_b["plain_text_body"].upper()
    from app.loader import get_data_dir
    assert get_data_dir(uid_a) != get_data_dir(uid_b)
    assert len(_dateien(uid_a, "orte-vortag")) == len(_dateien(uid_b, "orte-vortag")) == 6


def test_ac17_beschaedigte_datei_stoert_nicht(monkeypatch):
    def vorher(u):
        from app.loader import get_data_dir
        _vortag_schreiben(u, "orte-vortag", ["loc-kronplatz", "loc-ahrntal"])
        d = get_data_dir(u) / "compare_weather_snapshots"
        (d / f"orte-vortag__loc-sulden__vortag_{GESTERN}.json").write_text("{kaputt")
    _, mail, _, _ = _senden(monkeypatch, _preset(), vorher=vorher)
    block = _block(mail["plain_text_body"])
    assert "Sulden" not in block and "Kronplatz" in block


def _block(text: str) -> str:
    """Text des Vortag-Blocks (Original-Schreibweise) bis zur Leerzeile."""
    i = text.upper().index(TITEL_DE) + len(TITEL_DE)
    return text[i:].split("\n\n", 1)[0]


def test_vortag_zeilen_schalter_aus_ignoriert_vorhandenen_vortag():
    """Doppelte Absicherung am Renderer-Eingang: Schalter aus => nie Zeilen, auch wenn Vortag-Daten im Kontext liegen."""
    from app.user import ComparisonResult
    from services.compare_briefing_aufbau import vortag_zeilen
    from services.day_comparison import DayComparisonService
    from services.report_config_resolver import resolve_compare_render_options

    je_ort = _ergebnis_je_ort()
    lr = je_ort["loc-kronplatz"]
    h = _heute("loc-kronplatz")
    comp = DayComparisonService().compare_ort(h, dataclasses.replace(h, temp_max_c=h.temp_max_c - 6))
    result = ComparisonResult(locations=[lr], time_window=(9, 16), target_date=ZIELTAG, created_at=datetime(2026, 10, 29, 4, 0))
    for schalter, soll in ((True, 1), (False, 0)):
        opts = resolve_compare_render_options(_preset(schalter=schalter))
        kontext = {"opts": opts, "result": result, "vortag": {lr.location.id: comp}}
        assert len(vortag_zeilen(kontext)) == soll


# ---------------------------------------------------------------------------
# Einzeltests der Fail-soft-Schichten (Nachholen im regulaeren Workflow)
# ---------------------------------------------------------------------------


def test_load_vortag_fehlend_unlesbar_und_ok(caplog):
    """`load_vortag`: fehlende Datei = None ohne Warnung; unlesbar oder falsche
    Struktur = None MIT Warnung; intakte Datei = Aggregat."""
    import logging

    from app.loader import get_data_dir
    from services.compare_weather_snapshot import CompareWeatherSnapshotService
    from tests.tdd._einstellung_auslieferung_fixtures import frisches_profil

    uid = frisches_profil()
    store = CompareWeatherSnapshotService(user_id=uid)
    summ = _heute("loc-kronplatz")
    caplog.set_level(logging.WARNING)
    assert store.load_vortag("abo", "loc-kronplatz", GESTERN) is None
    assert not caplog.records
    store.save_vortag("abo", "loc-kronplatz", GESTERN, summ)
    assert store.load_vortag("abo", "loc-kronplatz", GESTERN) == summ
    ordner = get_data_dir(uid) / "compare_weather_snapshots"
    for inhalt in ("{kaputt", "{}", '{"aggregated": 5}'):
        (ordner / f"abo__loc-kronplatz__vortag_{GESTERN}.json").write_text(inhalt)
        caplog.clear()
        assert store.load_vortag("abo", "loc-kronplatz", GESTERN) is None, inhalt
        assert any("unlesbar" in r.getMessage() for r in caplog.records), inhalt


def test_zustellung_laeuft_weiter_wenn_speichern_fuer_einen_ort_scheitert(monkeypatch, caplog):
    """F001: Schreibfehler (echt: an der Zieldatei eines Ortes steht ein Verzeichnis)
    verhindert weder Zustellung noch Speichern der uebrigen Orte noch den Δ-Anker."""
    import logging

    def vorher(u):
        from app.loader import get_data_dir
        d = get_data_dir(u) / "compare_weather_snapshots"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"orte-vortag__loc-sulden__vortag_{ZIELTAG}.json").mkdir()
    caplog.set_level(logging.WARNING)
    uid, mail, _, _ = _senden(monkeypatch, _preset(), vorher=vorher)
    assert mail["body"]
    namen = _dateien(uid, "orte-vortag")
    assert f"orte-vortag__loc-kronplatz__vortag_{ZIELTAG}.json" in namen
    assert f"orte-vortag__loc-ahrntal__vortag_{ZIELTAG}.json" in namen
    assert any("Failed to save vortag" in r.getMessage() for r in caplog.records)


def test_vortag_speichern_fail_soft_und_error_ort(caplog):
    """F001/F002: `compare_vortag_speichern` schluckt jede Ausnahme je Ort (auch
    Nicht-OSError), Ort mit `error` bekommt keine Datei, uebrige Orte werden gespeichert;
    `_prune_vortag` mit unlesbarem Datum wirft nicht."""
    import logging
    from types import SimpleNamespace

    from services.compare_briefing_aufbau import compare_vortag_speichern
    from tests.tdd._einstellung_auslieferung_fixtures import frisches_profil

    uid = frisches_profil()
    je_ort = _ergebnis_je_ort()
    gut = je_ort["loc-kronplatz"]
    fehler = dataclasses.replace(je_ort["loc-sulden"], error="Abruf kaputt")
    kaputt = SimpleNamespace(error=None, hourly_data=[object()], location=SimpleNamespace(id="loc-kaputt"))
    caplog.set_level(logging.WARNING)
    compare_vortag_speichern({"id": "abo"}, SimpleNamespace(locations=[fehler, kaputt, gut]), ZIELTAG, uid)
    assert _dateien(uid, "abo") == [f"abo__{gut.location.id}__vortag_{ZIELTAG}.json"]
    assert any("loc-kaputt" in r.getMessage() for r in caplog.records)
    # F002: Aufraeumen mit unmoeglichem Datum im Dateinamen
    from app.loader import get_data_dir
    from services.compare_weather_snapshot import CompareWeatherSnapshotService
    (get_data_dir(uid) / "compare_weather_snapshots" / "abo__x__vortag_9999-99-99.json").write_text("{}")
    caplog.clear()
    CompareWeatherSnapshotService(user_id=uid).save_vortag("abo", gut.location.id, ZIELTAG, _heute("loc-kronplatz"))
    assert any("Aufraeumen" in r.getMessage() for r in caplog.records)


def test_compare_vortag_laden_fail_soft_je_ort(caplog):
    """`compare_vortag_laden`: Ort mit Fehler, ohne Stundenwerte, ohne Vortag-Stand
    oder mit Ausnahme faellt einzeln weg; die uebrigen Orte behalten ihren Vergleich."""
    import logging
    from types import SimpleNamespace

    from services.compare_briefing_aufbau import compare_vortag_laden
    from services.compare_weather_snapshot import CompareWeatherSnapshotService
    from services.weather_metrics import summarize_points
    from tests.tdd._einstellung_auslieferung_fixtures import frisches_profil

    uid = frisches_profil()
    je_ort = _ergebnis_je_ort()
    gut, gut2 = je_ort["loc-kronplatz"], je_ort["loc-ahrntal"]
    store = CompareWeatherSnapshotService(user_id=uid)
    for lr in (gut, gut2):  # Orts-Kennungen des Ergebnisses (Fixture: golden-N)
        h = summarize_points(lr.hourly_data)
        store.save_vortag("abo", lr.location.id, GESTERN, dataclasses.replace(h, temp_max_c=h.temp_max_c - 6))
    fehler = dataclasses.replace(je_ort["loc-sulden"], error="Abruf kaputt")
    leer = dataclasses.replace(je_ort["loc-sulden"], hourly_data=[])
    ohne_stand = je_ort["loc-sulden"]
    kaputt = SimpleNamespace(error=None, hourly_data=[object()], location=SimpleNamespace(id="loc-kaputt"))
    result = SimpleNamespace(locations=[fehler, leer, ohne_stand, kaputt, gut, gut2])
    caplog.set_level(logging.WARNING)
    out = compare_vortag_laden({"id": "abo"}, result, ZIELTAG, uid)
    assert sorted(out) == sorted([gut.location.id, gut2.location.id])
    assert any("loc-kaputt" in r.getMessage() for r in caplog.records)
    assert compare_vortag_laden({"id": "abo"}, SimpleNamespace(locations=[]), ZIELTAG, uid) == {}
    assert compare_vortag_laden({"id": "abo"}, SimpleNamespace(), ZIELTAG, uid) == {}


# ---------------------------------------------------------------------------
# Adversary-Befunde F002-F004 (Gegenproben der Mutationen)
# ---------------------------------------------------------------------------


def test_ac9_aufraeumgrenze_sieben_tage_bleibt_acht_weg():
    """F002 (AC-9 "aelter als sieben Tage"): Stand von Zieltag-7 bleibt,
    Zieltag-8 wird beim naechsten Schreiben geloescht."""
    from services.compare_weather_snapshot import CompareWeatherSnapshotService
    from tests.tdd._einstellung_auslieferung_fixtures import frisches_profil

    uid = frisches_profil()
    summ = _heute("loc-kronplatz")
    store = CompareWeatherSnapshotService(user_id=uid)
    sieben, acht = ZIELTAG - timedelta(days=7), ZIELTAG - timedelta(days=8)
    store.save_vortag("abo", "loc-kronplatz", acht, summ)
    store.save_vortag("abo", "loc-kronplatz", sieben, summ)
    store.save_vortag("abo", "loc-kronplatz", ZIELTAG, summ)  # schreibt + raeumt
    assert _dateien(uid, "abo") == [
        f"abo__loc-kronplatz__vortag_{sieben}.json", f"abo__loc-kronplatz__vortag_{ZIELTAG}.json"]


def _vortag_temp_min(u):
    """Gestern nur bei Temp min deutlich anders (heute nachts 8 Grad kaelter)."""
    from services.compare_weather_snapshot import CompareWeatherSnapshotService

    store = CompareWeatherSnapshotService(user_id=u)
    for lid in ORTE:
        h = _heute(lid)
        store.save_vortag("orte-vortag", lid, GESTERN, dataclasses.replace(h, temp_min_c=h.temp_min_c + 8))


@pytest.mark.parametrize("slot, temp_min_sichtbar", [("morning", False), ("evening", True)])
def test_f003_telegram_vortag_zeile_folgt_slot(monkeypatch, slot, temp_min_sichtbar):
    """F003: wie beim Trip (#1319) entfaellt morgens das "Temp min"-Delta in der
    Telegram-Vortag-Zeile; abends erscheint es."""
    _, _, tg, _ = _senden(monkeypatch, _preset(telegram=True), vorher=_vortag_temp_min,
                          report_type=slot)
    assert tg, "Telegram muss zugestellt sein"
    assert ("Temp min" in orte_telegram_text(tg[0])) is temp_min_sichtbar, tg[0]


@pytest.mark.parametrize("wert, soll", [
    (True, True), ("true", False), (1, False), (None, False), ("fehlt", False), (False, False)])
def test_f004_editor_adapter_schalter_nur_true(wert, soll):
    """F004 (AC-13): die Editor-Ansicht meldet den Vortag-Schalter nur bei echtem
    ``true`` als an -- "true", 1, None und fehlendes Feld sind aus."""
    from services.placements_view_service import build_placements_preview
    from tests.tdd._einstellung_auslieferung_fixtures import frisches_profil

    dc = {} if wert == "fehlt" else {"show_yesterday_comparison": wert}
    antwort = build_placements_preview(
        "vergleich", {"name": "x", "location_ids": [], "display_config": dc}, frisches_profil())
    assert antwort["blocks"]["show_yesterday_comparison"] is soll


def test_f004_abgeschaltete_tabellenzeile_nicht_im_vortag_satz(monkeypatch):
    """F004 (AC-3): eine Zeile der Tabelle "Was steht wo", deren E-Mail-Stelle
    aus ist, gehoert nicht zu den Vortag-Metriken -- weder in der Auswahl noch
    im Satz der zugestellten Mail."""
    from services.report_config_resolver import resolve_compare_render_options

    roh = _preset()
    roh["display_config"]["placements"] = {"version": 1, "rows": [
        {"metric_id": "temperature", "places": {"email": True}},
        {"metric_id": "wind", "places": {"email": False, "telegram": True}},
    ]}
    opts = resolve_compare_render_options(roh)
    assert "temperature" in opts.email_metric_ids and "wind" not in opts.email_metric_ids
    _, mail, _, _ = _senden(monkeypatch, roh, uid="u-3342-f004",
                            vorher=lambda u: _vortag_schreiben(u, "orte-vortag"))
    zeilen = [z for z in _block(mail["plain_text_body"]).splitlines() if "wärmer" in z]
    assert zeilen and not any("windiger" in z for z in zeilen), zeilen
