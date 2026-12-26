"""TDD #2875: Alarm-Vorschau traegt den Ampel-Farbwechsel (art, stufe_von, stufe_bis).

SPEC: docs/specs/fast/alarm-vorschau-ampelfelder.md (AC-1 bis AC-6)

Echter FastAPI-Aufruf (TestClient auf ``api.main:app`` mit
``raise_server_exceptions=False``, ein Absturz waere als HTTP 500 sichtbar), echte
Router, echte Renderer, isolierter Daten-Root je Test, echte Nutzer mit eigener
Sprache in ``user.json`` (nie ``"default"``). Kein Mock, kein patch.

Orakel:
- Trip-Weg: Projektion (``to_alert_message``) + Renderer mit einem ``WeatherChange``,
  der die Ampel-Felder so traegt, wie ``services.ampel_alarm._ereignis`` ihn baut,
  auf den echten Segmenten des Bezugstags (wie die Vorschau ohne Stundenreihe).
- Vergleich-Weg: der ECHTE Versand ``send_multi_location_deviation_alert``
  (Draht-Mitschnitt ueber lokale Stubs, Haus-Muster
  ``test_alert_preview_compare_paritaet.py``) mit demselben Aenderungsobjekt.

RED-Grund heute: ``ChangePayload`` verwirft die Felder still, der Vergleich-Zweig
liest sie nicht; die Vorschau zeigt den Delta-Text ohne Farbpaar und nimmt
ungueltige Ampel-Angaben mit 200 an.
"""
from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app.loader import get_data_dir
from app.models import ChangeSeverity, WeatherChange
from app.user import SavedLocation

from tests.helpers.telegram_empfaenger import profil_chat
from tests.helpers.vorschau_umgebung import (
    env,  # noqa: F401  (pytest-Fixture, isolierter Daten-Root)
    seed_compare,
    seed_trip,
)
from tests.tdd.test_alert_preview_compare_paritaet import (  # noqa: F401  (wire = Fixture)
    _CHANNELS,
    PRESET_ID,
    _assert_channels_equal,
    _loc,
    _seed,
    _stable,
    wire,
)

TRIP_ID = "trip-2875"
VERGLEICH_ID = "cp-2875"
SEGMENT_TIMES = [{"segment_id": "1", "start": "08:00", "end": "12:00"}]
TRIP_KANAELE = ("subject", "email_html", "email_plain", "telegram", "sms")
FARBPAAR_RE = re.compile(r":[GYOR-]>[GYOR-]")

STEIGEND = {"metric": "gust_max_kmh", "old_value": 25.0, "new_value": 72.0, "delta": 47.0,
            "threshold": 60.0, "severity": "major", "direction": "increase"}
FALLEND = {"metric": "gust_max_kmh", "old_value": 72.0, "new_value": 40.0, "delta": -32.0,
           "threshold": 60.0, "severity": "moderate", "direction": "decrease"}

# art -> (Werte, Ampel-Felder, SMS-Farbpaar, {Sprache: Satzteile im Mailtext})
FAELLE = {
    "verschaerfung": (STEIGEND, {"art": "verschaerfung", "stufe_von": "yellow", "stufe_bis": "orange"},
                      ":Y>O", {"de": ("von gelb auf orange verschärft",),
                               "en": ("worsened from yellow to orange",)}),
    "sprung": (STEIGEND, {"art": "sprung", "stufe_von": "orange", "stufe_bis": "orange"},
               ":O>O", {"de": ("weiter orange, großer Sprung",),
                        "en": ("still orange, large jump",)}),
    "entwarnung": (FALLEND, {"art": "entwarnung", "stufe_von": "orange", "stufe_bis": "yellow"},
                   ":O>Y", {"de": ("Entwarnung", "von orange auf gelb entspannt"),
                            "en": ("All clear", "eased from orange to yellow")}),
}

UNGUELTIG = {
    "art_unbekannt": {"art": "boom", "stufe_von": "yellow", "stufe_bis": "orange"},
    "stufe_unbekannt": {"art": "verschaerfung", "stufe_von": "yellow", "stufe_bis": "purple"},
    "stufe_gross": {"art": "verschaerfung", "stufe_von": "Yellow", "stufe_bis": "orange"},
    "art_ohne_stufen": {"art": "verschaerfung"},
    "art_ohne_stufe_bis": {"art": "sprung", "stufe_von": "orange"},
    "stufen_ohne_art": {"stufe_von": "yellow", "stufe_bis": "orange"},
    "stufe_ohne_art": {"stufe_bis": "orange"},
    # Gegenprobe F001: eng benachbarte, plausibel klingende Werte (Mengen nicht aufweichen).
    "art_x": {"art": "x", "stufe_von": "yellow", "stufe_bis": "orange"},
    "art_warnung": {"art": "warnung", "stufe_von": "yellow", "stufe_bis": "orange"},
    "art_umlaut": {"art": "verschärfung", "stufe_von": "yellow", "stufe_bis": "orange"},
    "stufe_von_never": {"art": "verschaerfung", "stufe_von": "never", "stufe_bis": "orange"},
    "stufe_bis_never": {"art": "entwarnung", "stufe_von": "orange", "stufe_bis": "never"},
    "stufe_leer": {"art": "sprung", "stufe_von": "", "stufe_bis": "orange"},
}

# Gegenprobe F002: Werte, die keine Zeichenkette sind.
NICHT_TEXT = {
    "art_liste": {"art": [], "stufe_von": "yellow", "stufe_bis": "orange"},
    "art_objekt": {"art": {}, "stufe_von": "yellow", "stufe_bis": "orange"},
    "stufe_von_liste": {"art": "verschaerfung", "stufe_von": [], "stufe_bis": "orange"},
    "stufe_bis_objekt": {"art": "verschaerfung", "stufe_von": "yellow", "stufe_bis": {}},
    "stufe_zahl": {"art": "verschaerfung", "stufe_von": 1, "stufe_bis": "orange"},
    "stufe_ohne_art_liste": {"stufe_von": ["yellow"]},
}


@pytest.fixture
def client():
    from api.main import app

    return TestClient(app, raise_server_exceptions=False)


def _sprache(uid: str, lang: str) -> None:
    ordner = get_data_dir(uid)
    ordner.mkdir(parents=True, exist_ok=True)
    (ordner / "user.json").write_text(json.dumps({"id": uid, "language": lang}), encoding="utf-8")


@pytest.fixture
def nutzer(env):  # noqa: F811
    """Zwei echte Nutzer ``de``/``en``, je mit eigenem Trip und Orts-Vergleich."""
    suffix = uuid.uuid4().hex[:6]
    paar = {"de": f"tdd-2875-de-{suffix}", "en": f"tdd-2875-en-{suffix}"}
    for lang, uid in paar.items():
        _sprache(uid, lang)
        seed_trip(uid, TRIP_ID, f"Ampel-Trip {lang}")
        seed_compare(uid, VERGLEICH_ID, [SavedLocation(
            id="loc-a", name="Arzl", lat=47.28, lon=11.42, elevation_m=600)])
    return paar


@pytest.fixture
def konten(env):  # noqa: F811
    """Zwei echte Konten mit dem Paritaets-Vergleich (``PRESET_ID``), en und de."""
    out = {}
    for lang in ("de", "en"):
        uid = f"{env}-{lang}"
        preset = _seed(uid)
        profil_chat(uid, "99999", language=lang)
        out[lang] = (uid, preset)
    return out


# ─────────────────────────────── Hilfen ──────────────────────────────────────


def _change(fall: str, **extra) -> dict:
    werte, felder, _, _ = FAELLE[fall]
    return {**werte, **felder, **extra}


def _weather_change(werte: dict, felder: dict, segment_id: str = "") -> WeatherChange:
    """Aenderungsobjekt wie ``ampel_alarm._ereignis`` es baut (Ampel-Felder gesetzt)."""
    return WeatherChange(
        metric=werte["metric"], old_value=werte["old_value"], new_value=werte["new_value"],
        delta=werte["delta"], threshold=werte["threshold"],
        severity=ChangeSeverity(werte["severity"]), direction=werte["direction"],
        segment_id=segment_id, stufe_von=felder.get("stufe_von"),
        stufe_bis=felder.get("stufe_bis"), art=felder.get("art"),
    )


def _trip_orakel(uid: str, change: WeatherChange, lang: str = "de") -> dict:
    """Projektion + Renderer auf den echten Segmenten des Bezugstags (ohne Anker
    gibt es keine Stundenreihe), Ampel des Trips mit Bezug wie im Versand."""
    from api.routers.validator import SegmentTimePayload, _load_trip_for_validator
    from app.ampel import ampel_mit_bezug, bezug_fuer, resolve_ampel
    from output.renderers.alert.project import to_alert_message
    from output.renderers.alert.render import (
        render_email, render_sms, render_subject, render_telegram,
    )
    from services.trip_day import preview_reference_date
    from services.validator_render_service import (
        _alert_tz_for_trip, _bezugstag_segments, _reference_now,
    )
    from utils.timezone import local_fmt

    trip = _load_trip_for_validator(uid, TRIP_ID)
    jetzt = datetime.now(timezone.utc)
    tz = _alert_tz_for_trip(trip)
    tag = preview_reference_date(trip, jetzt)
    zeiten = [SegmentTimePayload(**z) for z in SEGMENT_TIMES]
    msg = to_alert_message(
        [change], _bezugstag_segments(trip, tag, [change], zeiten), trip.name,
        tz=tz, stand_at=local_fmt(jetzt, tz),
        ampel=ampel_mit_bezug(resolve_ampel(trip), bezug_fuer(trip.get_stage_for_date(tag))),
        now_utc=_reference_now(trip, tag, jetzt),
    )
    html, plain = render_email(msg, lang=lang)
    return {"subject": render_subject(msg, lang=lang), "email_html": html,
            "email_plain": plain, "telegram": render_telegram(msg, lang=lang),
            "sms": render_sms(msg)}


def _post(client, weg: str, uid: str, body: dict, entity_id: str = TRIP_ID):
    if weg == "trip":
        return client.post(f"/api/trips/{entity_id}/alert-preview",
                           params={"user_id": uid}, json=body)
    kind = "vergleich" if weg == "vergleich" else "route"
    return client.post(f"/api/briefings/{entity_id}/alert-preview",
                       params={"kind": kind, "user_id": uid}, json=body)


def _ok(resp) -> dict:
    assert resp.status_code == 200, f"erwartet 200, bekam {resp.status_code}: {resp.text[:400]}"
    return resp.json()


def _trip_body(change: dict) -> dict:
    return {"changes": [{**change, "segment_id": "1"}], "segment_times": SEGMENT_TIMES}


def _vergleich_referenz(preset: dict, body: dict, uid: str, wire) -> dict:  # noqa: F811
    """Der ECHTE Versand ``send_multi_location_deviation_alert`` (wie
    ``compare_alert.py``) mit Aenderungsobjekten samt Ampel-Feldern."""
    from services.compare_alert import CompareAlertService
    from services.compare_alert_channels import effective_compare_telegram_style
    from services.notification_service import NotificationService

    by_loc: dict[str, list] = {}
    for c in body["changes"]:
        by_loc.setdefault(c["location_id"], []).append(_weather_change(c, c))
    ordered = [lid for lid in preset["location_ids"] if lid in by_loc]
    entities = [(_loc(lid).name, [_loc(lid)], by_loc[lid]) for lid in ordered]
    positions = CompareAlertService._location_positions(
        preset["location_ids"], {lid: _loc(lid) for lid in preset["location_ids"]},
    )
    service = NotificationService(wire.settings(uid), uid)
    return wire.capture(lambda mail_sink: service.send_multi_location_deviation_alert(
        entities, _CHANNELS, mail_sink=mail_sink, location_positions=positions,
        telegram_style=effective_compare_telegram_style(preset), preset=preset,
    ))


# ─────────────────────────────── AC-1 / AC-2 / AC-3 (Trip) ───────────────────


@pytest.mark.parametrize("sprache", ["de", "en"])
@pytest.mark.parametrize("weg", ["trip", "route"])
@pytest.mark.parametrize("fall", list(FAELLE))
def test_trip_vorschau_zeigt_ampel_satz_wie_renderer(client, nutzer, weg, fall, sprache):
    """AC-1/AC-2/AC-3 GIVEN ein Trip des Nutzers (Kontosprache de bzw. en) und
    ein ``changes``-Eintrag mit Ampel-Feldern / WHEN Trip-Route bzw.
    ``kind=route`` / THEN Betreff, Mail (HTML+Text), Telegram und SMS =
    Renderer-Orakel in der Kontosprache; Ampel-Satz und Farbpaar."""
    werte, felder, farbpaar, saetze = FAELLE[fall]
    uid = nutzer[sprache]
    got, ref = _stable(
        lambda: _trip_orakel(uid, _weather_change(werte, felder, "1"), sprache),
        lambda: _ok(_post(client, weg, uid, _trip_body(_change(fall)))),
    )
    for kanal in TRIP_KANAELE:
        assert got[kanal] == ref[kanal], (
            f"{weg}/{fall}: Kanal {kanal} weicht vom Renderer-Orakel ab.\n"
            f"Vorschau: {got[kanal]!r}\nOrakel:   {ref[kanal]!r}")
    for satz in saetze[sprache]:
        assert satz in got["email_plain"], (
            f"[{sprache}] {weg}/{fall}: {satz!r} fehlt: {got['email_plain']!r}")
        assert satz in got["telegram"], (
            f"[{sprache}] {weg}/{fall}: {satz!r} fehlt: {got['telegram']!r}")
    assert farbpaar in got["sms"], f"{weg}/{fall}: Farbpaar {farbpaar} fehlt: {got['sms']!r}"


# ─────────────────────────────── AC-2 / AC-3 (Vergleich, DE/EN) ──────────────


@pytest.mark.parametrize("fall", list(FAELLE))
def test_vergleich_vorschau_zeigt_ampel_satz_je_kontosprache(client, konten, wire, fall):  # noqa: F811
    """AC-2/AC-3 GIVEN ein Orts-Vergleich und ein ``changes``-Eintrag mit
    ``location_id`` und Ampel-Feldern / WHEN ``kind=vergleich`` / THEN jeder Kanal =
    echter Versand desselben Kontos, Ampel-Satz in Kontosprache, Farbpaar in der SMS."""
    _, _, farbpaar, saetze = FAELLE[fall]
    body = {"changes": [{"location_id": "loc-bz", **_change(fall)}]}
    ergebnis = {}
    for sprache in ("de", "en"):
        uid, preset = konten[sprache]
        got, ref = _stable(
            lambda: _vergleich_referenz(preset, body, uid, wire),
            lambda: _ok(_post(client, "vergleich", uid, body, entity_id=PRESET_ID)),
        )
        _assert_channels_equal(got, ref, f"{fall}/{sprache}")
        for satz in saetze[sprache]:
            assert satz in got["email_plain"], f"{fall}/{sprache}: {satz!r} fehlt: {got['email_plain']!r}"
        assert farbpaar in got["sms"], f"{fall}/{sprache}: Farbpaar fehlt: {got['sms']!r}"
        ergebnis[sprache] = got
    assert ergebnis["de"]["email_plain"] != ergebnis["en"]["email_plain"]


# ─────────────────────────────── AC-4 ────────────────────────────────────────


@pytest.mark.parametrize("weg", ["trip", "route"])
def test_trip_ohne_ampel_felder_bleibt_delta_text(client, nutzer, weg):
    """AC-4 GIVEN ein Eintrag ohne die drei Felder / THEN Antwort = Orakel ohne
    Ampel-Felder (Delta-Text, kein Farbpaar); explizite ``null`` = fehlend."""
    uid = nutzer["de"]
    got, ref = _stable(
        lambda: _trip_orakel(uid, _weather_change(STEIGEND, {}, "1")),
        lambda: _ok(_post(client, weg, uid, _trip_body(STEIGEND))),
    )
    for kanal in TRIP_KANAELE:
        assert got[kanal] == ref[kanal], f"{weg}: Kanal {kanal} veraendert ohne Ampel-Felder"
    assert not FARBPAAR_RE.search(got["sms"]), got["sms"]
    assert "verschärft" not in got["email_plain"], got["email_plain"]
    nulls = {"art": None, "stufe_von": None, "stufe_bis": None}
    mit_null, ohne = _stable(
        lambda: _ok(_post(client, weg, uid, _trip_body(STEIGEND))),
        lambda: _ok(_post(client, weg, uid, _trip_body({**STEIGEND, **nulls}))),
    )
    assert mit_null == ohne


def test_vergleich_ohne_ampel_felder_bleibt_wie_versand(client, konten, wire):  # noqa: F811
    """AC-4 (Vergleich): ohne Felder = echter Versand ohne Ampel-Felder; ``null`` = fehlend."""
    uid, preset = konten["de"]
    body = {"changes": [{"location_id": "loc-bz", **STEIGEND}]}
    got, ref = _stable(
        lambda: _vergleich_referenz(preset, body, uid, wire),
        lambda: _ok(_post(client, "vergleich", uid, body, entity_id=PRESET_ID)),
    )
    _assert_channels_equal(got, ref, "ohne Ampel-Felder")
    assert not FARBPAAR_RE.search(got["sms"]), got["sms"]
    null_body = {"changes": [{**body["changes"][0], "art": None, "stufe_von": None,
                              "stufe_bis": None}]}
    mit_null, ohne = _stable(
        lambda: _ok(_post(client, "vergleich", uid, body, entity_id=PRESET_ID)),
        lambda: _ok(_post(client, "vergleich", uid, null_body, entity_id=PRESET_ID)),
    )
    assert mit_null == ohne


# ─────────────────────────────── AC-5 ────────────────────────────────────────


def _ungueltig_body(weg: str, felder: dict) -> dict:
    if weg == "vergleich":
        return {"changes": [{"location_id": "loc-a", **STEIGEND, **felder}]}
    return _trip_body({**STEIGEND, **felder})


@pytest.mark.parametrize("weg", ["trip", "route", "vergleich"])
@pytest.mark.parametrize("fall", list(UNGUELTIG))
def test_ungueltige_ampel_felder_liefern_422_in_kontosprache(client, nutzer, weg, fall):
    """AC-5 GIVEN unbekannte art/Stufe, art ohne beide Stufen oder Stufen ohne art
    / WHEN eine der drei Vorschau-Routen / THEN 422 ``ampel_feld_ungueltig``, Text in
    Kontosprache, nie 500, nie stiller Delta-Rueckfall."""
    entity = VERGLEICH_ID if weg == "vergleich" else TRIP_ID
    antworten = {lang: _post(client, weg, uid, _ungueltig_body(weg, UNGUELTIG[fall]), entity)
                 for lang, uid in nutzer.items()}
    for lang, resp in antworten.items():
        assert resp.status_code == 422, f"[{lang}] {weg}/{fall}: {resp.status_code} {resp.text[:300]}"
        data = resp.json()
        assert data.get("code") == "ampel_feld_ungueltig", f"[{lang}] {weg}/{fall}: {data!r}"
        detail = data.get("detail")
        assert isinstance(detail, str) and detail.strip(), data
        assert "ampel_feld_ungueltig" not in detail and "api.fehler" not in detail, detail
        for token in ("verschaerfung", "sprung", "entwarnung", "green", "yellow", "orange", "red"):
            assert token in detail, f"[{lang}] erlaubter Wert {token!r} fehlt im Text: {detail!r}"
    assert antworten["de"].json()["detail"] != antworten["en"].json()["detail"], (
        "DE- und EN-Konto muessen den Text in ihrer Sprache bekommen")


# ─────────────────────────────── AC-6 ────────────────────────────────────────


@pytest.mark.parametrize("felder", [FAELLE["verschaerfung"][1], UNGUELTIG["art_unbekannt"]],
                         ids=["gueltig", "ungueltig"])
@pytest.mark.parametrize("weg", ["trip", "route", "vergleich"])
def test_fremder_nutzer_bekommt_404_auch_mit_ampel_feldern(client, nutzer, weg, felder):
    """AC-6 GIVEN zwei Nutzer mit je eigenem Trip / WHEN Nutzer B die Vorschau mit
    Ampel-Feldern fuer den Trip (Vergleich) von Nutzer A anfordert / THEN 404."""
    a, b = nutzer["de"], nutzer["en"]
    seed_trip(a, "trip-2875-nur-a", "Geheim-Trip A")
    seed_compare(a, "cp-2875-nur-a", [SavedLocation(
        id="loc-geheim", name="Geheimort", lat=47.1, lon=11.1, elevation_m=900)])
    entity = "cp-2875-nur-a" if weg == "vergleich" else "trip-2875-nur-a"
    body = _ungueltig_body(weg, felder)
    if weg == "vergleich":
        body["changes"][0]["location_id"] = "loc-geheim"
    eigen = _post(client, weg, a, body, entity)
    assert eigen.status_code in (200, 422), f"Gegenprobe Eigentuemer: {eigen.text[:300]}"
    fremd = _post(client, weg, b, body, entity)
    assert fremd.status_code == 404, f"{weg}: {fremd.status_code} {fremd.text[:300]}"
    assert "Geheim" not in fremd.text, fremd.text


@pytest.mark.parametrize("weg", ["trip", "route", "vergleich"])
@pytest.mark.parametrize("fall", list(NICHT_TEXT))
def test_nicht_text_ampel_felder_liefern_422_nie_500(client, nutzer, weg, fall):
    """AC-5 (Gegenprobe F002) GIVEN eine Art oder Stufe, die keine Zeichenkette ist /
    WHEN eine der drei Vorschau-Routen / THEN 422, nie 500. Trip und ``kind=route``
    weist schon das Eingabemodell (``str | None``) mit seiner Standard-422 ab;
    ``kind=vergleich`` (freier Koerper) liefert ``ampel_feld_ungueltig`` statt
    ``alarm_body_ungueltig`` in Kontosprache."""
    entity = VERGLEICH_ID if weg == "vergleich" else TRIP_ID
    antworten = {lang: _post(client, weg, uid, _ungueltig_body(weg, NICHT_TEXT[fall]), entity)
                 for lang, uid in nutzer.items()}
    for lang, resp in antworten.items():
        assert resp.status_code == 422, f"[{lang}] {weg}/{fall}: {resp.status_code} {resp.text[:300]}"
        if weg != "vergleich":
            continue
        data = resp.json()
        assert data.get("code") == "ampel_feld_ungueltig", f"[{lang}] {weg}/{fall}: {data!r}"
        detail = data.get("detail")
        assert isinstance(detail, str) and detail.strip(), data
        for token in ("verschaerfung", "sprung", "entwarnung", "green", "yellow", "orange", "red"):
            assert token in detail, f"[{lang}] erlaubter Wert {token!r} fehlt im Text: {detail!r}"
    if weg == "vergleich":
        assert antworten["de"].json()["detail"] != antworten["en"].json()["detail"]
