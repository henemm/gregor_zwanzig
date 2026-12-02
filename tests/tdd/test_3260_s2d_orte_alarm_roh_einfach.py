"""TDD RED -- Issue #3260 Schritt 2, Scheibe D: Orts-Alarm folgt Roh/Einfach.

SPEC: docs/specs/modules/feat_3260_s2d_orte_alarm_roh_einfach.md (AC-1 bis AC-7)
Kontext: docs/context/feat-3260-s2d-orte-alarm-roh-einfach.md
Ueberholt: feat_1737 AC-5 (Orts-Alarm-Stundenwerte immer roh).

Ursache (am Code belegt): ``build_deviation_message`` ruft
``to_multi_point_alert_message`` ohne ``format_modes``; ``mode_for`` liefert bei
fehlendem Eintrag ``"raw"`` -> die Stundenzellen des Orts-Alarms sind immer roh,
auch wenn die Tabelle „Was steht wo" (``display_config.placements``) fuer Boeen
in der E-Mail- oder Telegram-Spalte „Einfach" traegt.

Beobachtbar am Wirkort:
  * HTML-Mail: Einfach = CSS-Ampelpunkt (``<span ...border-radius:50%...>``),
    Roh = Zahl (``10 → 70``).
  * Telegram (Blase je Ort): Einfach = Stufenwort (``mäßig → sehr stark``),
    Roh = Zahl.
Erwartete Zellen kommen aus dem Briefing-Formatierer (``format_cell``/``fmt_val``),
nie von Hand getippt.

Wege: echter Vergleichs-Einstieg ``CompareAlertService.check_all_compare_presets``
(``_compare_lauf``: echter Anker je Ort, Wetterquelle als DI-Naht, Transport-
Aufzeichner), ``NotificationService.send_multi_location_deviation_alert`` mit dem
rohen Preset (genau so ruft ``compare_alert.py`` ihn), die Alarm-Vorschau
(``render_compare_alert_preview``) und der Test-Alarm (``AlertTestService.senden``).
Kein ``Mock()``/``patch()``/``MagicMock``; ``monkeypatch`` nur fuer die
Transport-Naht, den Daten-Root und ``GZ_TEST_FIXTURE_DIR`` (produktive Offline-Naht).

AC-3 vergleicht gegen eine VOR der Aenderung festgehaltene Referenz
(``tests/fixtures/golden_3260_s2d/orte_alarm_ohne_tabelle.json``); die
Stand-Uhrzeit wird normalisiert.
"""
from __future__ import annotations

import json
import re
import uuid
from pathlib import Path

import pytest

from tests.helpers.vorschau_umgebung import env  # noqa: F401  (Fixture)
from tests.tdd.test_alert_hour_rows import (
    CMP_STURM,
    _cell,
    _cmp_anker_schreiben,
    _cmp_body,
    _cmp_orte,
    _compare_inputs,
    _compare_lauf,
    _html_rows,
    _load,
    _local,
    _ort_fuer_lauf,
    _plant,
    _rows,
    _settings,
    _user,
)

GOLDEN = Path(__file__).resolve().parents[1] / "fixtures" / "golden_3260_s2d" / "orte_alarm_ohne_tabelle.json"

# Ampelpunkt im HTML (``fmt_val(..., html_art="alarm_html")``): runder CSS-Punkt.
_PUNKT = re.compile(r'<span style="[^"]*border-radius:50%[^"]*"></span>')


@pytest.fixture(autouse=True)
def _wetter_cache_leeren():
    """Prozess-Singleton (600 s) -- geplante Reihen duerfen nicht lecken."""
    from services.weather_cache import reset_shared_weather_cache_for_tests

    reset_shared_weather_cache_for_tests()
    yield
    reset_shared_weather_cache_for_tests()


# ---------------------------------------------------------------------------
# Bausteine
# ---------------------------------------------------------------------------

def _tabelle(*, email: str | None = None, telegram: str | None = None,
             metriken: tuple[str, ...] = ("wind", "gust"), extra_rows: tuple = ()) -> dict:
    """``display_config`` mit gespeicherter Tabelle „Was steht wo" (Speicherform
    des Editors): Wind und Boeen je Stelle Roh/Einfach."""
    formats = {k: v for k, v in (("email", email), ("telegram", telegram)) if v}
    rows = [{"metric_id": m, "formats": dict(formats)} for m in metriken]
    return {"placements": {"version": 1, "rows": rows + list(extra_rows)}}


def _preset(display_config: dict | None) -> dict:
    """Rohes Vergleichs-Preset wie ``compare_alert.py`` es weiterreicht."""
    p = {"id": f"cp-3260-s2d-{uuid.uuid4().hex[:6]}", "name": "Vergleich S2d",
         "location_ids": ["joch-mitte"], "profil": "ALLGEMEIN"}
    if display_config is not None:
        p["display_config"] = display_config
    return p


def _joch_orte() -> list[dict]:
    """Joch Mitte (Boeen 13Z: 10 -> 70, Alarm) + Tal Sued (kein Alarm)."""
    fx = _load("ortsvergleich_drei_orte.json")
    return [_ort_fuer_lauf(fx["orte"][1], 10.0, 70.0), _ort_fuer_lauf(fx["orte"][2], 10.0, 10.0)]


def _lauf_mail(monkeypatch, uid: str, display_config: dict | None, preset_id: str | None = None) -> str:
    """Echter Alarm-Lauf eines Orts-Vergleichs; HTML-Koerper der einen Mail."""
    mit = _compare_lauf(monkeypatch, uid, _joch_orte(),
                        preset_id=preset_id or f"cp-3260-s2d-{uuid.uuid4().hex[:6]}",
                        display_config=display_config)
    return mit.sendungen("email")[0]["body"]


def _direkt(monkeypatch, preset: dict | None, channels: set[str], *,
            orte: tuple[str, ...] = ("Joch Mitte",), prefix: str = "s2d"):
    """``send_multi_location_deviation_alert`` mit dem rohen Preset (Produktionsweg)."""
    from services.notification_service import NotificationService
    from tests.helpers.sms_empfaenger import mit_profil_kanaele
    from tests.helpers.transport_mitschrift import aufzeichner_installieren

    fx = _load("ortsvergleich_drei_orte.json")
    anchors, fresh, changes = _compare_inputs(fx)
    mit = aufzeichner_installieren(monkeypatch)
    settings = _settings()
    uid = mit_profil_kanaele(_user(prefix), settings)
    NotificationService(settings, uid).send_multi_location_deviation_alert(
        entities=[(n, [fresh[n]], changes[n]) for n in orte],
        effective_channels=set(channels), anchor_points=anchors, preset=preset,
    )
    return mit


def _boeen_zeile(mode: str) -> str:
    """Erwartete Klartext/Telegram-Zelle ``alt → neu`` (Joch Mitte, 13Z)."""
    return f"{_cell('gust', 10.0, mode)} → {_cell('gust', 70.0, mode)}"


def _assert_mail_punkt(html: str, wo: str) -> None:
    hrows = _html_rows(html)
    assert [r["time"] for r in hrows] == [_local(13)], f"Vorbedingung ({wo}): eine Stundenzeile: {hrows!r}"
    assert len(_PUNKT.findall(hrows[0]["html"])) == 2, (
        f"{wo}: Stundenzeile ohne Ampelpunkt alt/neu (Einfach in der E-Mail-Spalte): {hrows[0]['html']}")
    assert _boeen_zeile("raw") not in hrows[0]["text"], f"{wo}: rohe Zahl statt Punkt: {hrows[0]['text']!r}"


def _assert_mail_zahl(html: str, wo: str) -> None:
    hrows = _html_rows(html)
    assert [r["time"] for r in hrows] == [_local(13)], f"Vorbedingung ({wo}): eine Stundenzeile: {hrows!r}"
    assert _boeen_zeile("raw") in hrows[0]["text"], f"{wo}: Zahl fehlt: {hrows[0]['text']!r}"
    assert not _PUNKT.search(hrows[0]["html"]), f"{wo}: Punkt statt Zahl: {hrows[0]['html']}"


# ═══════════ AC-1 — E-Mail-Spalte Einfach -> Punkt, Roh -> Zahl ══════════════

def test_ac1_einfach_in_der_email_spalte_zeigt_den_ampelpunkt(monkeypatch):
    """AC-1: GIVEN Wind und Boeen „Einfach" in der E-Mail-Spalte / WHEN ein
    Boeen-Alarm ueber den echten Vergleichs-Lauf als HTML-Mail zugestellt wird /
    THEN zeigt die Stundenzeile alt und neu als Ampelpunkt (wie das Briefing)."""
    html = _lauf_mail(monkeypatch, _user("ac1e"), _tabelle(email="simplified", telegram="raw"))
    _assert_mail_punkt(html, "AC-1 Einfach")


def test_ac1_roh_in_der_email_spalte_zeigt_die_zahl(monkeypatch):
    """AC-1 (Gegenstueck): Wind und Boeen „Roh" -> die Stundenzeile zeigt Zahlen."""
    html = _lauf_mail(monkeypatch, _user("ac1r"), _tabelle(email="raw", telegram="raw"))
    _assert_mail_zahl(html, "AC-1 Roh")


# ═══════════ AC-2 — E-Mail und Telegram folgen je ihrer Spalte ═══════════════

def test_ac2_email_einfach_telegram_roh(monkeypatch):
    """AC-2: GIVEN E-Mail „Einfach", Telegram „Roh" / WHEN der Alarm in beiden
    Kanaelen zugestellt wird / THEN Mail = Punkt, Telegram-Blase des Orts = Zahl."""
    mit = _direkt(monkeypatch, _preset(_tabelle(email="simplified", telegram="raw")),
                  {"email", "telegram"}, prefix="ac2a")
    mails, tgs = mit.sendungen("email"), mit.sendungen("telegram")
    assert len(mails) == 1 and len(tgs) == 1, f"Vorbedingung: je Kanal eine Sendung ({mit!r})"
    _assert_mail_punkt(mails[0]["body"], "AC-2 Mail")
    assert _rows(tgs[0]["body"]) == [(_local(13), _boeen_zeile("raw"))], tgs[0]["body"]


def test_ac2_email_roh_telegram_einfach(monkeypatch):
    """AC-2 (umgekehrt): E-Mail „Roh", Telegram „Einfach" -> Mail = Zahl,
    Telegram-Blase = Stufenwort wie im Telegram-Briefing."""
    assert _boeen_zeile("simplified") != _boeen_zeile("raw"), "Vorbedingung: Roh != Einfach"
    mit = _direkt(monkeypatch, _preset(_tabelle(email="raw", telegram="simplified")),
                  {"email", "telegram"}, prefix="ac2b")
    mails, tgs = mit.sendungen("email"), mit.sendungen("telegram")
    assert len(mails) == 1 and len(tgs) == 1, f"Vorbedingung: je Kanal eine Sendung ({mit!r})"
    _assert_mail_zahl(mails[0]["body"], "AC-2 Mail")
    assert _rows(tgs[0]["body"]) == [(_local(13), _boeen_zeile("simplified"))], (
        f"AC-2: Telegram-Blase folgt nicht der Telegram-Spalte (Einfach): {tgs[0]['body']!r}")


# ═══════════ AC-3 — ohne gespeicherte Tabelle byte-gleich (Referenz) ═════════

_STAND = re.compile(r"\b\d{2}:\d{2}\b")


def _ausgabe_ohne_tabelle(monkeypatch) -> dict:
    """Mail (HTML + Klartext) und Telegram-Blasen eines Alarms zweier Orte
    (Gewitter Alpe Nord, Boeen Joch Mitte) mit Preset OHNE ``placements``.
    Die einzige Wanduhr-Angabe (Stand) wird normalisiert: Stundenzeilen-Zeiten
    stammen aus der Fixture und bleiben ueber ``hours`` separat festgehalten."""
    preset = _preset({"active_metrics": [{"metric_id": "gust", "aggregation": "max"},
                                         {"metric_id": "thunder", "aggregation": "max"}]})
    preset["id"] = "cp-3260-s2d-golden"
    mit = _direkt(monkeypatch, preset, {"email", "telegram"},
                  orte=("Alpe Nord", "Joch Mitte"), prefix="ac3")
    mail = mit.sendungen("email")[0]
    tgs = sorted(s["body"] for s in mit.sendungen("telegram"))
    return {
        "hours_html": [[r["time"], r["html"]] for r in _html_rows(mail["body"])],
        "hours_plain": [list(r) for r in _rows(mail["plain_text_body"])],
        "hours_telegram": [[list(r) for r in _rows(b)] for b in tgs],
        "html": _normalisiert(mail["body"]),
        "plain": _normalisiert(mail["plain_text_body"]),
        "telegram": [_normalisiert(b) for b in tgs],
    }


def _normalisiert(text: str) -> str:
    """Stand-Uhrzeit (``now``) -> ``HH:MM``; nur in Zeilen mit „Stand"."""
    return "\n".join(_STAND.sub("HH:MM", ln) if "Stand" in ln else ln for ln in text.splitlines())


def test_ac3_ohne_tabelle_bytegleich_zur_referenz(monkeypatch):
    """AC-3: GIVEN ein Orts-Vergleich ohne gespeicherte Tabelle / WHEN ein Alarm
    mit Stundenzeilen erzeugt wird / THEN Mail und Telegram byte-gleich zur vor
    der Aenderung festgehaltenen Referenz; alle Stundenwerte roh."""
    assert GOLDEN.exists(), f"Referenz fehlt: {GOLDEN}"
    referenz = json.loads(GOLDEN.read_text(encoding="utf-8"))
    ist = _ausgabe_ohne_tabelle(monkeypatch)
    assert ist["hours_html"], "Vorbedingung: Stundenzeilen vorhanden"
    assert not any(_PUNKT.search(h) for _t, h in ist["hours_html"]), "ohne Tabelle: roh"
    for schluessel in ("hours_html", "hours_plain", "hours_telegram", "plain", "telegram", "html"):
        assert ist[schluessel] == referenz[schluessel], f"AC-3: {schluessel} weicht von der Referenz ab"


# ═══════════ AC-4 — zwei Nutzer, jeder sein eigenes Format ═══════════════════

def test_ac4_zwei_nutzer_je_eigenes_format(monkeypatch):
    """AC-4: GIVEN Nutzer A (Wind/Boeen Einfach) und B (Roh), gleiche Preset-
    Kennung / WHEN bei beiden ein Boeen-Alarm ausgeloest wird / THEN A nur
    Punkt, B nur Zahl (Formate nur aus dem eigenen Preset)."""
    pid = f"cp-3260-s2d-{uuid.uuid4().hex[:6]}"
    html_b = _lauf_mail(monkeypatch, _user("ac4b"), _tabelle(email="raw", telegram="raw"), pid)
    html_a = _lauf_mail(monkeypatch, _user("ac4a"), _tabelle(email="simplified", telegram="simplified"), pid)
    _assert_mail_zahl(html_b, "AC-4 Nutzer B")
    _assert_mail_punkt(html_a, "AC-4 Nutzer A")


# ═══════════ AC-5 — Vorschau, Test-Alarm, Versand: dieselben Zellen ══════════

def _ac5_welt(monkeypatch, tmp_path, uid: str) -> dict:
    """Preset des Nutzers (Innsbruck/Bozen) mit Boeen „Einfach" in der E-Mail-
    Spalte, Alarm-Kanal E-Mail; Anker je Ort im Speicher, frische Reihe ueber
    die Fixture-Naht (Sturm 10Z-12Z)."""
    from app.loader import get_data_dir
    from tests.helpers.compare_briefings import write_compare_briefings
    from tests.helpers.nutzer_tier import nutzer_mit_tier
    from tests.tdd.test_alert_preview_compare_paritaet import _seed

    nutzer_mit_tier(uid, "premium")
    preset = _seed(uid)
    preset["display_config"] = _tabelle(email="simplified", telegram="simplified")
    preset["alert_channels"] = {"email": True, "telegram": False, "sms": False, "premium_sms": False}
    write_compare_briefings(get_data_dir(uid), [preset])
    _cmp_anker_schreiben(monkeypatch, tmp_path, uid, {}, f"canker-{uid[-6:]}")
    _plant(tmp_path, monkeypatch, "csturm", CMP_STURM)
    return preset


def _gust_zellen(html: str) -> list[tuple[str, list[str]]]:
    """Stundenzeilen als (Zeit, Ampelpunkte) -- Vergleichsgroesse fuer AC-5."""
    return [(r["time"], _PUNKT.findall(r["html"])) for r in _html_rows(html)]


def test_ac5_vorschau_test_alarm_und_versand_zeigen_denselben_punkt(env, monkeypatch, tmp_path):  # noqa: F811
    """AC-5: GIVEN ein Orts-Vergleich mit Boeen „Einfach" / WHEN Alarm-Vorschau,
    Test-Alarm und echter Versand auf demselben Datenstand / THEN zeigen alle
    drei dieselben Stundenzellen -- mit Ampelpunkt."""
    from app.loader import load_all_locations
    from app.models import ChangeSeverity, WeatherChange
    from services.alert_test_service import AlertTestService
    from services.compare_alert_preview_service import render_compare_alert_preview
    from services.compare_location_weather_source import CompareLocationWeatherSource
    from services.compare_preview_service import ComparePreviewService
    from services.compare_weather_snapshot import CompareWeatherSnapshotService
    from services.notification_service import NotificationService
    from tests.helpers.sms_empfaenger import mit_profil_kanaele
    from tests.helpers.transport_mitschrift import aufzeichner_installieren
    from tests.tdd.test_alert_preview_compare_paritaet import PRESET_ID

    uid = env
    _ac5_welt(monkeypatch, tmp_path, uid)
    preset = ComparePreviewService()._load_preset(PRESET_ID, user_id=uid)
    assert (preset.get("display_config") or {}).get("placements"), "Vorbedingung: Tabelle gespeichert"

    # 1) Vorschau
    vorschau = render_compare_alert_preview(PRESET_ID, user_id=uid, body=_cmp_body())
    zellen_vorschau = _gust_zellen(vorschau["email_html"])

    # 2) Test-Alarm (echter Baustein, Transport-Aufzeichner)
    settings = _settings()
    mit_profil_kanaele(uid, settings)
    mit = aufzeichner_installieren(monkeypatch)
    AlertTestService(user_id=uid, settings=settings).senden(preset)
    test_mails = mit.sendungen("email")
    assert len(test_mails) == 1, f"Vorbedingung: Test-Alarm-Mail ({mit!r})"
    zellen_test = _gust_zellen(test_mails[0]["body"])

    # 3) echter Versand (Anker aus dem Speicher, frische Reihe wie compare_alert.py)
    snap = CompareWeatherSnapshotService(user_id=uid)
    orte = {loc.id: loc for loc in load_all_locations(user_id=uid)}
    entities, anchors = [], {}
    for loc in _cmp_orte():
        loc = orte[loc.id]
        frisch = CompareLocationWeatherSource().fetch(
            loc.id, loc.lat, loc.lon, 9, 16, elevation_m=loc.elevation_m, user_id=uid)
        entities.append((loc.name, [frisch], [WeatherChange(
            metric="gust_max_kmh", old_value=10.0, new_value=90.0, delta=80.0, threshold=20.0,
            severity=ChangeSeverity.MAJOR, direction="increase")]))
        anchors[loc.name] = snap.load(PRESET_ID, loc.id)[0]
    mit = aufzeichner_installieren(monkeypatch)
    NotificationService(settings, uid).send_multi_location_deviation_alert(
        entities=entities, effective_channels={"email"}, anchor_points=anchors, preset=preset,
    )
    versand = mit.sendungen("email")
    assert len(versand) == 1, f"Vorbedingung: Versand-Mail ({mit!r})"
    zellen_versand = _gust_zellen(versand[0]["body"])

    assert zellen_versand, "Vorbedingung: der Versand traegt Stundenzeilen"
    zeiten = [t for t, _p in zellen_versand]
    assert [t for t, _p in zellen_vorschau] == zeiten, f"Vorbedingung Vorschau: {zellen_vorschau!r}"
    assert [t for t, _p in zellen_test] == zeiten, f"Vorbedingung Test-Alarm: {zellen_test!r}"
    assert all(len(p) == 2 for _t, p in zellen_versand), (
        f"AC-5: Versand ohne Ampelpunkt alt/neu (Einfach): {zellen_versand!r}")
    assert zellen_vorschau == zellen_versand, "AC-5: Vorschau != Versand"
    assert zellen_test == zellen_versand, "AC-5: Test-Alarm != Versand"


# ═══════════ AC-6 — Trip unveraendert, Helfer verschoben ═════════════════════

def _trip_dc():
    from app.models import MetricConfig, UnifiedWeatherDisplayConfig
    from tests.tdd.test_alert_hour_rows import _formen_tabelle

    dc = UnifiedWeatherDisplayConfig(trip_id="trip-3260-s2d", metrics=[
        MetricConfig(metric_id="gust", enabled=True), MetricConfig(metric_id="wind", enabled=True),
        MetricConfig(metric_id="thunder", enabled=True)])
    dc.placements = _formen_tabelle(dc, {
        "gust": {"email": "simplified", "telegram": "raw"},
        "wind": {"email": "simplified", "telegram": "raw"},
        "thunder": {"email": "symbol", "telegram": "raw"}})
    return dc


def test_ac6_trip_modi_wie_bisher_ueber_notification_service():
    """AC-6 (Regression): ``_alert_format_modes(dc)`` am bisherigen Ort liefert
    fuer einen Trip mit E-Mail Einfach / Telegram Roh das festgehaltene Ergebnis."""
    from services.notification_service import _alert_format_modes

    modi = _alert_format_modes(_trip_dc())
    assert modi["email"]["gust"] == "simplified" and modi["telegram"]["gust"] == "raw", modi
    assert modi == _TRIP_ERWARTET, modi


#: Trip-Ergebnis von ``notification_service._alert_format_modes`` VOR der
#: Aenderung (mit dem Bestandscode festgehalten 2026-12-01).
_TRIP_ERWARTET = {
    "email": {"gust": "simplified", "wind": "simplified", "thunder": "symbol"},
    # Gewitter hat in Telegram nur eine Form (Katalog-Standard ``symbol``).
    "telegram": {"gust": "raw", "wind": "raw", "thunder": "symbol"},
}


def test_ac6_blattmodul_liefert_ohne_surface_das_trip_verhalten():
    """AC-6: Das neue Blattmodul ``services.alert_format_modes`` liefert ohne
    ``surface`` (Default ``"trip"``) exakt das bisherige Trip-Ergebnis, und
    ``notification_service`` nutzt denselben Helfer (ein Code, ADR-0127)."""
    import inspect

    from services import alert_format_modes as afm
    from services import notification_service as ns

    assert inspect.signature(afm._alert_format_modes).parameters["surface"].default == "trip"
    assert afm._alert_format_modes(_trip_dc()) == _TRIP_ERWARTET
    assert ns._alert_format_modes is afm._alert_format_modes, (
        "notification_service muss den Helfer aus dem Blattmodul re-importieren")


# ═══════════ AC-7 — SMS / Premium-SMS unveraendert ═══════════════════════════

def test_ac7_sms_und_premium_sms_bei_einfach_gleich_roh(monkeypatch):
    """AC-7: GIVEN Wind/Boeen „Einfach" bzw. „Roh" / WHEN der Alarm als SMS und
    Premium-SMS erzeugt wird / THEN Text gleich, kein Ampelpunkt, <= 140."""
    einfach = _direkt(monkeypatch, _preset(_tabelle(email="simplified", telegram="simplified")),
                      {"sms", "premium_sms"}, prefix="ac7e")
    roh = _direkt(monkeypatch, _preset(_tabelle(email="raw", telegram="raw")),
                  {"sms", "premium_sms"}, prefix="ac7r")
    for kanal in ("sms", "premium_sms"):
        e, r = einfach.sendungen(kanal), roh.sendungen(kanal)
        assert len(e) == 1 and len(r) == 1, f"Vorbedingung: {kanal} je einmal ({einfach!r} / {roh!r})"
        assert e[0]["body"] == r[0]["body"], f"{kanal}: Einfach != Roh: {e[0]['body']!r} / {r[0]['body']!r}"
        assert len(e[0]["body"]) <= 140, f"{kanal} ({len(e[0]['body'])}): {e[0]['body']!r}"
        assert "<span" not in e[0]["body"] and "→" not in e[0]["body"], e[0]["body"]


# ═══════════ Rand — unbekannte Metrik-ID -> roh, kein Absturz ════════════════

def test_rand_unbekannte_metrik_id_roh_ohne_absturz():
    """Spec (Test Plan): eine Zeile mit unbekannter Metrik-ID wird ignoriert
    (roh), die bekannte Zeile behaelt ihr Format, kein Absturz."""
    from services.alert_format_modes import _alert_format_modes

    dc = _tabelle(email="simplified", telegram="raw", metriken=("gust",), extra_rows=(
        {"metric_id": "gibt_es_nicht", "formats": {"email": "simplified"}},))
    modi = _alert_format_modes(dc, surface="compare")
    assert modi["email"].get("gust") == "simplified", modi
    assert modi["telegram"].get("gust", "raw") == "raw", modi
    assert "gibt_es_nicht" not in modi["email"], modi


def test_rand_unbekannte_metrik_id_im_versand_kein_absturz(monkeypatch):
    """Rand (Versandweg): dieselbe Tabelle im Preset -> Alarm geht hinaus, Boeen
    mit Punkt (bekannte Zeile), keine Ausnahme."""
    dc = _tabelle(email="simplified", telegram="raw", metriken=("gust",), extra_rows=(
        {"metric_id": "gibt_es_nicht", "formats": {"email": "simplified"}},))
    mit = _direkt(monkeypatch, _preset(dc), {"email"}, prefix="rand")
    assert len(mit.sendungen("email")) == 1, mit
    _assert_mail_punkt(mit.sendungen("email")[0]["body"], "Rand")
