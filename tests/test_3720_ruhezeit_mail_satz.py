"""TDD RED -- Ruhezeit-Satz der Radar-Alarm-Mail nennt die tatsaechlich geltende Dauer (#3720).

SPEC: docs/specs/modules/fix_3720_ruhezeit_mindestwert.md (AC-1 bis AC-4).

Kern-Schicht, kein Netz, kein Mock()/patch()/MagicMock: echte Trips/Vergleiche auf
Platte, echter ``TripAlertService`` bzw. ``CompareRadarAlertService``, Radar ueber
den ``frame_source``-Seam, Versand ueber den ``mail_sink``-Seam (Muster
``tests/test_alarm_bausteine_nutzersprache.py`` und
``tests/tdd/test_trip_radar_nowcast_gate_migration.py``). Erwartungen aus dem
i18n-Katalog (``alarm.regen.cooldown``, ``alarm.radar.cooldown_praefix``,
``alarm.dauer.*``), DE und EN.

Von diesen Tests festgelegte Schnittstelle (GREEN baut genau diese)
--------------------------------------------------------------------
``services.radar_alert_service.effective_cooldown_minutes(configured, *, default_minutes=120) -> int``
    Die EINE Aufloesung der „wirksamen Ruhezeit“ in Minuten: ``None`` => ``default_minutes``
    (Trip: ``throttle_hours * 60``, Vergleich: ``_DEFAULT_COOLDOWN_MINUTES``), sonst der
    Wert unveraendert (auch ``0`` = „keine Drossel“, #181). Drossel (``trip_alert.py``,
    ``compare_radar_alert.py``) und Anzeige (``_cooldown_display``,
    ``_format_cooldown_display``, Vorschau) rufen sie auf.
Anzeige: wirksamer Wert ``0`` => ``cooldown_display == ""`` (der Renderer laesst den Satz
    weg); ``_format_cooldown_display(None)`` => Standard 120 statt TypeError.

Kennzeichnung: Tests mit ``[Regressionsschutz]`` im Docstring sind heute schon gruen und
halten Bestandsverhalten fest (30/120, Trip-Leerwert, ``is_throttled`` mit 0).
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from freezegun import freeze_time

from i18n import t, tn
from tests.helpers import nowcast_gate_fixtures as ng

LANGS = ("de", "en")
JETZT = datetime(2026, 10, 29, 12, 0, tzinfo=timezone.utc)
LAT, LON = 47.07, 15.44  # Graz (Vergleich)


# --------------------------------------------------------------------------- Erwartungen
def _dauer(minuten: int, lang: str) -> str:
    if minuten % 60 == 0:
        return tn("alarm.dauer.stunden", minuten // 60, lang)
    return tn("alarm.dauer.minuten", minuten, lang)


def _satz(minuten: int, lang: str) -> str:
    return t("alarm.regen.cooldown", lang, praefix=t("alarm.radar.cooldown_praefix", lang),
             dauer=_dauer(minuten, lang))


def _praefix(lang: str) -> str:
    return t("alarm.radar.cooldown_praefix", lang)


def _kein_cooldown_satz(text: str, lang: str) -> None:
    """AC-4: weder „2 Stunden“ noch „0 Stunden“, ueberhaupt kein Cooldown-Satz."""
    assert _praefix(lang) not in text, (
        f"[{lang}] Ruhezeit 0 (keine Drossel): die Mail darf keinen Cooldown-Satz tragen, "
        f"gefunden: …{text[max(0, text.find(_praefix(lang)) - 40):text.find(_praefix(lang)) + 60]}…"
    )
    assert _dauer(0, lang) not in text
    assert _satz(120, lang) not in text


# --------------------------------------------------------------------------- Nutzer
def _nutzer(uid: str, lang: str) -> None:
    from app.loader import get_data_dir

    ng.clean_uid(uid)
    ng.write_user_tier(uid, "premium")
    pfad = get_data_dir(uid) / "user.json"
    profil = json.loads(pfad.read_text())
    profil["language"] = lang
    pfad.write_text(json.dumps(profil))


# --------------------------------------------------------------------------- Trip-Versand
_FEHLT = object()


def _trip_radar_lauf(uid: str, lang: str, cooldown, *, gesperrt_vor_min: int | None = None,
                     throttle_hours: int | None = None):
    """EIN echter Trip-Radar-Lauf (``TripAlertService`` mit Produktions-Standard
    ``throttle_hours=2``, sonst ``throttle_hours``). Liefert ``(gesendet, mail_rumpfe)``."""
    from services.trip_alert import TripAlertService

    with ng.frozen_active_window():

        _nutzer(uid, lang)
        trip_id = f"trip-{uid}"
        von, bis = ng.quiet_window_elsewhere(zone=ng.TRIP_ZONE)
        trip = ng.make_trip(trip_id, quiet_from=von, quiet_to=bis)
        trip.alert_cooldown_minutes = cooldown  # None = Feld leer
        ng.save_trip(trip, uid)
        if gesperrt_vor_min is not None:
            ng.record_throttle(uid, ng.SCOPE_TRIP_RADAR, trip_id,
                               datetime.now(timezone.utc) - timedelta(minutes=gesperrt_vor_min))
        post: list[str] = []
        extra = {} if throttle_hours is None else {"throttle_hours": throttle_hours}
        svc = TripAlertService(
            settings=ng.settings_email_only(), user_id=uid,
            radar_service=ng.radar_service(ng.CountingFrameSource(onset_minutes=8)),
            mail_sink=lambda subject, body: post.append(body),
            **extra,
        )
        return svc.check_radar_alerts(), post


def _trip_mail(lang: str, cooldown, marke: str) -> str:
    uid = ng.fresh_uid(f"3720-trip-{marke}-{lang}")
    try:
        with ng.frozen_active_window():
            ng.reset_radar_cache()
            gesendet, post = _trip_radar_lauf(uid, lang, cooldown)
        assert gesendet == 1 and len(post) == 1, (
            f"[{lang}] Trip-Radar-Alarm mit Ruhezeit {cooldown!r} muss genau eine Mail "
            f"zustellen, gesendet={gesendet}, Mails={len(post)}"
        )
        return post[0]
    finally:
        ng.clean_uid(uid)


# --------------------------------------------------------------------------- Vergleich-Versand
def _ort_und_preset(uid: str, cooldown) -> str:
    from app.loader import get_data_root, save_location
    from app.user import SavedLocation
    from tests.helpers.briefing_zeiten import briefing_zeiten_iso
    from tests.helpers.compare_briefings import write_compare_briefings
    from utils.timezone import first_resolvable_tz

    save_location(SavedLocation(id="loc-1", name="Testort", lat=LAT, lon=LON, elevation_m=353),
                  user_id=uid)
    zone = first_resolvable_tz([SavedLocation(id="p", name="p", lat=LAT, lon=LON, elevation_m=0)])
    morgen, abend = briefing_zeiten_iso(zone)
    preset_id = f"cp-{uid}"
    preset = {
        "id": preset_id, "name": "Graz", "location_ids": ["loc-1"], "schedule": "daily",
        "profil": "ALLGEMEIN", "created_at": "2026-10-01T00:00:00Z",
        "morning_time": morgen, "evening_time": abend, "radar_alert_enabled": True,
    }
    if cooldown is not _FEHLT:
        preset["alert_cooldown_minutes"] = cooldown  # None = explizit null im JSON
    write_compare_briefings(get_data_root() / "users" / uid, [preset])
    return preset_id


def _nasse_frames(lat: float, lon: float) -> list:
    from providers.brightsky import RadarFrame

    return [RadarFrame(timestamp=datetime.now(timezone.utc) + timedelta(minutes=8),
                       precip_mm_h=0.6, is_convective=False)]


def _vergleich_lauf(uid: str, lang: str, cooldown, *, gesperrt_vor_min: int | None = None):
    from services.compare_radar_alert import CompareRadarAlertService

    _nutzer(uid, lang)
    preset_id = _ort_und_preset(uid, cooldown)
    if gesperrt_vor_min is not None:
        ng.record_throttle(uid, ng.SCOPE_COMPARE_RADAR, preset_id,
                           datetime.now(timezone.utc) - timedelta(minutes=gesperrt_vor_min))
    post: list[str] = []
    gesendet = CompareRadarAlertService(
        settings=ng.settings_email_only(), user_id=uid,
        radar_service=ng.radar_service(_nasse_frames),
        mail_sink=lambda subject, body: post.append(body),
    ).check_all_compare_presets()
    return gesendet, post


def _vergleich_mail(lang: str, cooldown, marke: str) -> str:
    uid = ng.fresh_uid(f"3720-cmp-{marke}-{lang}")
    try:
        with freeze_time(JETZT):
            ng.reset_radar_cache()
            gesendet, post = _vergleich_lauf(uid, lang, cooldown)
        assert gesendet == 1 and len(post) == 1, (
            f"[{lang}] Vergleichs-Radar-Alarm mit Ruhezeit {cooldown!r} muss genau eine Mail "
            f"zustellen (Versand darf nicht abbrechen), gesendet={gesendet}, Mails={len(post)}"
        )
        return post[0]
    finally:
        ng.clean_uid(uid)


# =========================================================================== AC-1 Trip leer
@pytest.mark.parametrize("lang", LANGS)
def test_ac1_trip_ohne_ruhezeit_nennt_zwei_stunden(lang):
    """[Regressionsschutz] AC-1: Trip ohne Ruhezeit => „hoechstens einmal in 2 Stunden“."""
    text = _trip_mail(lang, None, "leer")
    assert _satz(120, lang) in text, text[-600:]


def test_ac1_trip_leer_drossel_arbeitet_mit_denselben_120_minuten():
    """[Regressionsschutz] AC-1: die Drossel des leeren Trips nutzt dieselben 120 Minuten
    wie die Anzeige -- Sperre vor 100 Min haelt zurueck, vor 130 Min nicht."""
    for vor_min, erwartet in ((100, 0), (130, 1)):
        uid = ng.fresh_uid(f"3720-trip-drossel-{vor_min}")
        try:
            with ng.frozen_active_window():
                ng.reset_radar_cache()
                gesendet, post = _trip_radar_lauf(uid, "de", None, gesperrt_vor_min=vor_min)
            assert gesendet == erwartet, (
                f"Trip ohne Ruhezeit, letzte Meldung vor {vor_min} Min: erwartet "
                f"{erwartet} Zustellung(en) (Drossel 120 Min), erhalten {gesendet}"
            )
            if erwartet:
                assert _satz(120, "de") in post[0]
        finally:
            ng.clean_uid(uid)


def test_ac1_trip_leer_standard_folgt_throttle_hours_in_anzeige_und_drossel():
    """AC-1 + Spec Implementation Details 1 (Adversary F003): der Trip-Standard kommt fuer
    Anzeige UND Drossel aus ``throttle_hours * 60``. Echter ``TripAlertService`` mit
    ``throttle_hours=3``, Trip ohne Ruhezeit: Mail nennt „3 Stunden“, Sperre vor 170 Min
    haelt zurueck, vor 190 Min nicht (Drossel 180 Min). Der Anzeige-Baustein
    ``_cooldown_display`` (auch Staging-Debug-Ausloeser) liest denselben Standard; sein
    Standard ohne Angabe ist der Standard des Dienstes."""
    import inspect

    from services.radar_alert_service import _cooldown_display
    from services.trip_alert import TripAlertService

    trip = ng.make_trip("t-3720-drei")
    trip.alert_cooldown_minutes = None
    for lang in LANGS:
        assert _satz(180, lang) in _gerendert(_cooldown_display(trip, throttle_hours=3, lang=lang), lang)
    dienst_standard = inspect.signature(TripAlertService.__init__).parameters["throttle_hours"].default
    assert _satz(dienst_standard * 60, "de") in _gerendert(_cooldown_display(trip, lang="de"), "de")

    for vor_min, erwartet in ((170, 0), (190, 1)):
        uid = ng.fresh_uid(f"3720-trip-drei-{vor_min}")
        try:
            with ng.frozen_active_window():
                ng.reset_radar_cache()
                gesendet, post = _trip_radar_lauf(uid, "de", None, gesperrt_vor_min=vor_min,
                                                  throttle_hours=3)
            assert gesendet == erwartet, (
                f"throttle_hours=3, Trip ohne Ruhezeit, letzte Meldung vor {vor_min} Min: "
                f"erwartet {erwartet} Zustellung(en) (Drossel 180 Min), erhalten {gesendet}"
            )
            if erwartet:
                assert _satz(180, "de") in post[0], post[0][-600:]
        finally:
            ng.clean_uid(uid)


# =========================================================================== AC-2 Vergleich leer
@pytest.mark.parametrize("lang", LANGS)
def test_ac2_vergleich_ruhezeit_null_bricht_nicht_ab_und_nennt_zwei_stunden(lang):
    """AC-2: Vergleich mit ``alert_cooldown_minutes: null`` => kein TypeError, Mail
    nennt „hoechstens einmal in 2 Stunden“. Heute rot: ``cooldown_text(None)``."""
    text = _vergleich_mail(lang, None, "null")
    assert _satz(120, lang) in text, text[-600:]


@pytest.mark.parametrize("lang", LANGS)
def test_ac2_vergleich_ruhezeit_fehlt_nennt_zwei_stunden(lang):
    """[Regressionsschutz] AC-2: Feld fehlt im Vorgabe-JSON => 2 Stunden."""
    text = _vergleich_mail(lang, _FEHLT, "fehlt")
    assert _satz(120, lang) in text, text[-600:]


def test_ac2_vergleich_null_drossel_arbeitet_mit_denselben_120_minuten():
    """AC-2 + „Anzeige = Drossel“: Ruhezeit ``null`` drosselt wie angezeigt 120 Min.
    Sperre vor 30 Min haelt zurueck, vor 130 Min geht die Mail mit „2 Stunden“ raus.
    Heute rot: ``null`` drosselt gar nicht und der Versand bricht mit TypeError ab."""
    ergebnisse = {}
    for vor_min in (30, 130):
        uid = ng.fresh_uid(f"3720-cmp-drossel-{vor_min}")
        try:
            with freeze_time(JETZT):
                ng.reset_radar_cache()
                ergebnisse[vor_min] = _vergleich_lauf(uid, "de", None, gesperrt_vor_min=vor_min)
        finally:
            ng.clean_uid(uid)
    gesendet_130, post_130 = ergebnisse[130]
    assert gesendet_130 == 1 and post_130, (
        f"Vergleich mit Ruhezeit null, letzte Meldung vor 130 Min: Alarm muss raus "
        f"(Drossel 120 Min), gesendet={gesendet_130}"
    )
    assert _satz(120, "de") in post_130[0]
    gesendet_30, post_30 = ergebnisse[30]
    assert gesendet_30 == 0 and post_30 == [], (
        f"Vergleich mit Ruhezeit null, letzte Meldung vor 30 Min: die angezeigten 2 Stunden "
        f"muessen auch drosseln, gesendet={gesendet_30}"
    )


# =========================================================================== AC-3 30 / 120
@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("minuten", [30, 120])
def test_ac3_trip_nennt_gespeicherte_ruhezeit(lang, minuten):
    """[Regressionsschutz] AC-3: Trip 30 => „30 Minuten“, 120 => „2 Stunden“."""
    text = _trip_mail(lang, minuten, f"m{minuten}")
    assert _satz(minuten, lang) in text, text[-600:]


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("minuten", [30, 120])
def test_ac3_vergleich_nennt_gespeicherte_ruhezeit(lang, minuten):
    """[Regressionsschutz] AC-3: Vergleich 30 => „30 Minuten“, 120 => „2 Stunden“."""
    text = _vergleich_mail(lang, minuten, f"m{minuten}")
    assert _satz(minuten, lang) in text, text[-600:]


# =========================================================================== AC-4 Altbestand 0
@pytest.mark.parametrize("lang", LANGS)
def test_ac4_trip_ruhezeit_0_ohne_cooldown_satz(lang):
    """AC-4: Trip-Altbestand 0 => kein Cooldown-Satz. Heute rot („0 Stunden“)."""
    _kein_cooldown_satz(_trip_mail(lang, 0, "null0"), lang)


@pytest.mark.parametrize("lang", LANGS)
def test_ac4_vergleich_ruhezeit_0_ohne_cooldown_satz(lang):
    """AC-4: Vergleichs-Altbestand 0 => kein Cooldown-Satz. Heute rot („0 Stunden“)."""
    _kein_cooldown_satz(_vergleich_mail(lang, 0, "null0"), lang)


def test_ac4_trip_ruhezeit_0_wird_nicht_gedrosselt():
    """[Regressionsschutz] AC-4: 0 bleibt „keine Drossel“ (#181) -- Meldung vor 5 Min
    haelt den naechsten Alarm nicht zurueck."""
    uid = ng.fresh_uid("3720-trip-0-drossel")
    try:
        with ng.frozen_active_window():
            ng.reset_radar_cache()
            gesendet, _post = _trip_radar_lauf(uid, "de", 0, gesperrt_vor_min=5)
        assert gesendet == 1, f"Ruhezeit 0 darf nicht drosseln, gesendet={gesendet}"
    finally:
        ng.clean_uid(uid)


def test_ac4_vergleich_ruhezeit_0_wird_nicht_gedrosselt():
    """[Regressionsschutz] AC-4: Vergleich 0 bleibt „keine Drossel“."""
    uid = ng.fresh_uid("3720-cmp-0-drossel")
    try:
        with freeze_time(JETZT):
            ng.reset_radar_cache()
            gesendet, _post = _vergleich_lauf(uid, "de", 0, gesperrt_vor_min=5)
        assert gesendet == 1, f"Ruhezeit 0 darf nicht drosseln, gesendet={gesendet}"
    finally:
        ng.clean_uid(uid)


def test_ac4_throttle_store_mit_0_nicht_gedrosselt(tmp_path):
    """[Regressionsschutz] ``ThrottleStore.is_throttled`` mit 0 bleibt „nicht gedrosselt“."""
    from services.throttle_store import ThrottleStore

    store = ThrottleStore("tdd-3720-store", data_dir=tmp_path)
    jetzt = datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc)
    store.record("radar", "t1", jetzt - timedelta(minutes=1))
    assert store.is_throttled("radar", "t1", 0, jetzt) is False
    assert store.is_throttled("radar", "t1", 120, jetzt) is True


# =========================================================================== Gemeinsame Aufloesung
def test_gemeinsame_aufloesung_effective_cooldown_minutes():
    """Die EINE Aufloesung (Spec, Implementation Details 1): None => Standard,
    sonst der Wert (auch 0). Heute rot: Funktion fehlt."""
    from services.radar_alert_service import effective_cooldown_minutes

    assert effective_cooldown_minutes(None) == 120
    assert effective_cooldown_minutes(None, default_minutes=180) == 180
    assert effective_cooldown_minutes(0) == 0
    assert effective_cooldown_minutes(30) == 30
    assert effective_cooldown_minutes(120, default_minutes=180) == 120


def test_trip_drossel_und_anzeige_lesen_dieselbe_aufloesung(tmp_path):
    """Leerer Trip: Drossel (``_is_throttled_with_cooldown``/``get_time_until_next_alert``)
    und Anzeige (``effective_cooldown_minutes`` + Mail-Satz) ergeben beide 120 Minuten.
    Heute rot: ``effective_cooldown_minutes`` fehlt."""
    from services.radar_alert_service import effective_cooldown_minutes
    from services.throttle_store import ThrottleStore
    from services.trip_alert import TripAlertService

    trip = ng.make_trip("t-3720-gleich")
    trip.alert_cooldown_minutes = None
    svc = TripAlertService.__new__(TripAlertService)
    svc._throttle_hours = 2
    svc._user_id = "tdd-3720-gleich"
    svc._throttle_store = ThrottleStore("tdd-3720-gleich", data_dir=tmp_path)
    svc._throttle_store.record("trip", trip.id, datetime.now(timezone.utc) - timedelta(minutes=100))

    wirksam = effective_cooldown_minutes(trip.alert_cooldown_minutes,
                                         default_minutes=svc._throttle_hours * 60)
    assert wirksam == 120
    assert svc._is_throttled_with_cooldown(trip) is True
    rest = svc.get_time_until_next_alert(trip)
    assert rest is not None and timedelta(minutes=19) <= rest <= timedelta(minutes=21), rest


# =========================================================================== Anzeige-Bausteine
def _gerendert(cooldown_display: str, lang: str) -> str:
    """Trip-Radar-Mail aus dem kanonischen Renderer (Muster #3628)."""
    from app.ampel import resolve_ampel
    from output.renderers.alert.model import AlertMessage
    from output.renderers.alert.project import onset_event_from_fields
    from output.renderers.alert.render import render_email

    onset = onset_event_from_fields(SimpleNamespace(
        onset_minutes=25, onset_time="14:30", km_from=0.0, km_to=8.0, is_convective=False,
        intensity_label="Leichter Regen", source_label="Radar (DWD)", briefing_context=None,
        segment_id="Ziel",
    ))
    msg = AlertMessage(trip_short="Probetrip", stand_at="13:05", events=(onset,),
                       source="Radar (DWD)", cooldown_display=cooldown_display,
                       ampel=resolve_ampel(ng.make_trip("t-3720-render")))
    html, plain = render_email(msg, lang=lang)
    return plain + "\n" + html


@pytest.mark.parametrize("lang", LANGS)
def test_debug_pfad_cooldown_display_trip_0_ohne_satz(lang):
    """AC-4 (Staging-Debug-Ausloeser ``_cooldown_display``): Trip 0 => kein Satz.
    Heute rot: ``or 120`` macht aus 0 „2 Stunden“."""
    from services.radar_alert_service import _cooldown_display

    trip = SimpleNamespace(alert_cooldown_minutes=0)
    assert _cooldown_display(trip, lang=lang) == ""
    _kein_cooldown_satz(_gerendert(_cooldown_display(trip, lang=lang), lang), lang)


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("minuten,erwartet", [(None, 120), (30, 30), (120, 120)])
def test_debug_pfad_cooldown_display_trip(lang, minuten, erwartet):
    """[Regressionsschutz] ``_cooldown_display``: leer => 2 Stunden, 30 => 30 Minuten."""
    from services.radar_alert_service import _cooldown_display

    trip = SimpleNamespace(alert_cooldown_minutes=minuten)
    assert _satz(erwartet, lang) in _gerendert(_cooldown_display(trip, lang=lang), lang)


@pytest.mark.parametrize("lang", LANGS)
def test_vergleich_format_cooldown_display_none_ist_standard(lang):
    """AC-2 (Baustein): ``_format_cooldown_display(None)`` => „2 Stunden“ statt TypeError."""
    from services.compare_radar_alert import _format_cooldown_display

    assert _satz(120, lang) in _gerendert(_format_cooldown_display(None, lang=lang), lang)


@pytest.mark.parametrize("lang", LANGS)
def test_vergleich_format_cooldown_display_0_ohne_satz(lang):
    """AC-4 (Baustein): ``_format_cooldown_display(0)`` => leer, kein Satz in der Mail."""
    from services.compare_radar_alert import _format_cooldown_display

    assert _format_cooldown_display(0, lang=lang) == ""
    _kein_cooldown_satz(_gerendert(_format_cooldown_display(0, lang=lang), lang), lang)
