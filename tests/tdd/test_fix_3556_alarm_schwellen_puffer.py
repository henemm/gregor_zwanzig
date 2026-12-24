"""TDD RED -- Alarm-Puffer an der Ampel-Schwelle (Hysterese), Rundungsnetz,
SMS-Token mit Dezimalstelle und beschriftete Stundenzeilen (Issue #3556).

SPEC: docs/specs/modules/fix_3556_alarm_schwellen_puffer.md (AC-1 bis AC-13;
AC-14 ist Live-E2E und laeuft in ``/e2e-verify``).

Bug aus Nutzersicht (Prod 29.11.2026, Orts-Vergleich Handorf): Niederschlag
4,0 (Anker) -> 5,0 („auf orange verschärft") -> 4,95 („Entwarnung"), angezeigt
als „5,0 mm -> 5,0 mm". Die Tests messen an den echten Einstiegen:

* Kern: ``services.ampel_alarm.ampel_changes`` mit echter aufgeloester Ampel
  (``resolve_ampel``) und dem Melde-Gedaechtnis ``last_reported_value`` --
  genau so, wie ``DeviationAlertEngine`` ihn ruft.
* Engine: ``DeviationAlertEngine.evaluate`` (Trip und Orts-Vergleich teilen sie,
  ADR-0021); aus ihrem Ergebnis speisen sich alle vier Kanaele.
* Dienst: ``TripAlertService``/``CompareAlertService`` ueber die bestehende
  ``mail_sink``-DI-Naht (Helfer aus ``test_alarm_folgt_ampel_stufenwechsel``).
* Renderer: ``render_sms`` (SMS 140, Premium-SMS 153), Telegram-Kurzform ueber
  ``alert_channel_texts.plan_telegram``, ``render_email``/``render_telegram``.

Kein ``Mock()``/``patch()``/``MagicMock``. Fehlende Attribute (``AmpelFeld.puffer``)
und Katalogschluessel werden IM Test abgefragt, nie beim Modul-Import.

ABSICHTLICH GRUEN (Regressionsschutz): AC-4 (Gewitter ohne Puffer), AC-5
Rangsprung/grosser Anstieg/Sprung-Alarm, AC-10 (0-Dezimalen-Token byte-gleich),
AC-13 (Briefing-Zahlformat unveraendert).
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

import pytest

from app.models import SegmentWeatherSummary, ThunderLevel

# ─────────────────────────────── Bausteine ──────────────────────────────────

PUNKT = "1"


def _ampel(**metrics: dict) -> dict:
    """Echte aufgeloeste Abo-Ampel (Vorlage „allgemein") mit Abo-Abweichungen.
    Ohne Angabe gilt die Vorlage: Niederschlag 1/5/10, Boeen 30/45/60,
    Wind 30/50/70, Tmax 28/31/34, Tmin 0/-5/-15, Neuschnee 10/20/30,
    Sicht 2000/1000/500 (unten), UV 3/6/8; „Alarm ab" orange (UV: nie)."""
    from app.ampel import resolve_ampel

    return resolve_ampel({"ampel": {"template": "allgemein", "metrics": metrics}})


def _allg() -> dict:
    """Vorlage „allgemein", alle Metriken „Alarm ab orange" (auch UV)."""
    return _ampel(uv_index={"alarm_ab": "orange"})


def _punkt(**summary):
    from services.point_weather import PointWeatherData

    return PointWeatherData(
        id=PUNKT, name="Handorf", lat=51.99, lon=7.70, timeseries=None,
        aggregated=SegmentWeatherSummary(**summary),
        fetched_at=datetime.now(timezone.utc), provider="tdd-3556",
    )


def _config(ampel: dict):
    from services.point_weather import AlertEvaluationConfig

    # display_config None + Ergaenzung: jedes Ampel-Feld mit „Alarm ab" != nie
    # ist aktiv (wie der Orts-Vergleich ohne Wetter-Reiter, #1971).
    return AlertEvaluationConfig(
        channels={"email", "telegram", "sms"}, display_config=None,
        supplement_missing_levels=True, ampel=ampel,
    )


def _changes(field: str, anker, neu, ampel: dict, state: dict | None = None):
    """Ein Kern-Lauf ``ampel_changes`` fuer genau ein Feld/einen Punkt."""
    from services.ampel_alarm import ampel_changes

    return ampel_changes(
        [_punkt(**{field: anker})], [_punkt(**{field: neu})], _config(ampel),
        state or {}, ampel,
    )


def _folge(field: str, anker, werte, ampel: dict) -> list:
    """Laufkette mit Bezugsfortschreibung wie im Versand: nach jedem
    Ereignis wird ``last_reported_value`` = neuer Wert gemerkt (trip_alert/
    compare_alert). Liefert je Lauf die Ereignisliste."""
    state: dict = {}
    out = []
    for w in werte:
        chs = _changes(field, anker, w, ampel, state)
        out.append(chs)
        for ch in chs:
            state[f"{ch.metric}:{ch.segment_id}"] = {"last_reported_value": ch.new_value}
    return out


def _engine(field: str, anker, neu, ampel: dict, state: dict | None = None):
    from services.deviation_alert_engine import DeviationAlertEngine

    return DeviationAlertEngine().evaluate(
        cached=[_punkt(**{field: anker})], fresh=[_punkt(**{field: neu})],
        config=_config(ampel), alert_state=state or {},
    )


def _arten(laeufe: list) -> list:
    return [[ch.art for ch in chs] for chs in laeufe]


# ════════════ AC-1 — Handorf-Folge pendelt nicht mehr ════════════════════════

def test_ac1_handorf_folge_erzeugt_kein_ereignis_im_kern():
    """AC-1 GIVEN Vorlage allgemein, „Alarm ab orange", Niederschlag 1/5/10 mm,
    Anker 4,0 mm / WHEN die Tagessumme 5,0 -> 4,95 -> 5,0 -> 4,95 mm betraegt /
    THEN entsteht bei keinem dieser Werte ein Ereignis.

    RED heute: verschaerfung, entwarnung, verschaerfung, entwarnung."""
    laeufe = _folge("precip_sum_mm", 4.0, [5.0, 4.95, 5.0, 4.95], _allg())
    assert _arten(laeufe) == [[], [], [], []], _arten(laeufe)


def test_ac1_handorf_trip_versand_sendet_keine_mail():
    """AC-1 aus Nutzersicht (Trip-Einstieg ``TripAlertService``): dieselbe
    Folge ueber vier echte Alarm-Laeufe mit persistiertem Melde-Gedaechtnis
    stellt keine einzige Mail zu."""
    from tests.tdd.test_alarm_folgt_ampel_stufenwechsel import _trip, _trip_lauf, _uid

    uid = _uid("3556-ac1")
    trip = _trip("trip-3556-ac1", alarm_ab={"precipitation": "orange"},
                 metrics=("precipitation",))
    mails = [
        _trip_lauf(uid, trip, {"precip_sum_mm": 4.0}, {"precip_sum_mm": w})
        for w in (5.0, 4.95, 5.0, 4.95)
    ]
    assert mails == [[], [], [], []], [m[0][0] if m else None for m in mails]


def test_ac1_handorf_ortsvergleich_versand_sendet_keine_mail():
    """AC-1 im Orts-Vergleich (``CompareAlertService``, der Prod-Fall Handorf):
    Anker 4,0 mm, frisch 5,0 mm -> keine Mail."""
    from tests.helpers.alert_log_fixtures import clean_compare_user
    from tests.tdd.test_alarm_folgt_ampel_stufenwechsel import _uid, _vergleich_lauf

    uid = _uid("3556-ac1c")
    try:
        mails = _vergleich_lauf(
            uid, template="allgemein", alarm_ab={"precipitation": "orange"},
            active=["precip_sum_mm"], alt={"precip_sum_mm": 4.0}, neu={"precip_sum_mm": 5.0},
        )
        assert mails == [], [s for s, _ in mails]
    finally:
        clean_compare_user(uid)


# ════════════ AC-2 — Verschaerfung ab Schwelle+Puffer, Entwarnung unter −Puffer ═

def test_ac2_verschaerfung_erst_ab_5_5_entwarnung_erst_unter_4_5():
    """AC-2 GIVEN Bezug 4,0 mm / WHEN 5,4 (knapp unter 5,5) -> 5,5 -> 4,6 -> 4,4 /
    THEN 5,4 nichts; 5,5 genau eine Verschaerfung gelb -> orange mit rohen
    Werten 4,0/5,5; danach 4,6 keine Entwarnung; 4,4 die Entwarnung orange ->
    gelb mit rohen Werten 5,5/4,4.

    RED heute: 5,4 alarmiert schon, 4,6 entwarnt schon."""
    laeufe = _folge("precip_sum_mm", 4.0, [5.4, 5.5, 4.6, 4.4], _allg())
    assert _arten(laeufe) == [[], ["verschaerfung"], [], ["entwarnung"]], _arten(laeufe)
    hoch, runter = laeufe[1][0], laeufe[3][0]
    assert (hoch.stufe_von, hoch.stufe_bis) == ("yellow", "orange")
    assert (hoch.old_value, hoch.new_value) == (4.0, 5.5)
    assert (runter.stufe_von, runter.stufe_bis) == ("orange", "yellow")
    assert (runter.old_value, runter.new_value) == (5.5, 4.4)


# ════════════ AC-3 — Tmin gespiegelt (niedriger = schlimmer) ══════════════════

def test_ac3_tmin_gespiegelte_hysterese():
    """AC-3 GIVEN Tmin 0/-5/-15 °C (unten), „Alarm ab orange", Bezug -4,0 °C /
    WHEN -5,5 -> -6,0 -> -4,5 -> -4,0 -> -3,9 / THEN -5,5 nichts, -6,0
    Verschaerfung gelb -> orange, -4,5 und -4,0 keine Entwarnung, erst -3,9
    (waermer als -4,0) die Entwarnung.

    RED heute: -5,5 alarmiert schon (< -5), -4,5 entwarnt schon (> -5)."""
    laeufe = _folge("temp_min_c", -4.0, [-5.5, -6.0, -4.5, -4.0, -3.9], _allg())
    assert _arten(laeufe) == [[], ["verschaerfung"], [], [], ["entwarnung"]], _arten(laeufe)
    assert (laeufe[1][0].stufe_von, laeufe[1][0].stufe_bis) == ("yellow", "orange")
    assert (laeufe[4][0].stufe_von, laeufe[4][0].stufe_bis) == ("orange", "yellow")


def test_ac3_tmin_minus_5_bleibt_ohne_alarm():
    """AC-3 Teilaussage: Bezug -4,0, Wert -5,0 -> kein Alarm (heute schon so,
    weil die untere Schwelle strikt ist; bleibt mit Puffer erhalten)."""
    assert _changes("temp_min_c", -4.0, -5.0, _allg()) == []


# ════════════ AC-4 — Gewitter: diskrete Stufen, kein Puffer ═══════════════════

@pytest.mark.parametrize("alt,neu,erwartet", [
    (ThunderLevel.NONE, ThunderLevel.MED, ["verschaerfung"]),   # gruen -> orange
    (ThunderLevel.MED, ThunderLevel.MED, []),                   # unveraendert
    (ThunderLevel.MED, ThunderLevel.NONE, ["entwarnung"]),      # orange -> gruen
    (ThunderLevel.MED, ThunderLevel.HIGH, ["verschaerfung"]),   # orange -> rot
])
def test_ac4_gewitter_stufenwechsel_sofort_ohne_puffer(alt, neu, erwartet):
    """AC-4 GIVEN Gewitter „Alarm ab orange" (Vorlage allgemein: mittel orange,
    hoch rot) / WHEN die Stufe wechselt bzw. gleich bleibt / THEN Alarm wie
    bisher sofort bzw. keiner. (Regression, heute schon gruen.)"""
    chs = _changes("thunder_level_max", alt, neu, _allg())
    assert [c.art for c in chs] == erwartet


# ════════════ AC-5 — Puffer-Tabelle, Sprung und grosser Anstieg ══════════════

_PUFFER = {
    "precip_sum_mm": 0.5, "wind_max_kmh": 3.0, "gust_max_kmh": 3.0,
    "temp_max_c": 1.0, "temp_min_c": 1.0, "snow_new_sum_cm": 1.0,
    "visibility_min_m": 100.0, "uv_index_max": 1.0, "thunder_level_max": 0.0,
    "freezing_level_m": 50.0, "snowfall_limit_m": 50.0,  # #3944
    "snow_depth_cm": 2.0, "temp_night_min_c": 1.0,  # #3945
}


def test_ac5_puffer_tabelle_je_ampel_feld():
    """AC-5 / Spec §1 (PO-Entscheidung E1): ``AmpelFeld.puffer`` traegt den festen
    Puffer je Metrik (Niederschlag 0,5 · Wind/Boeen 3 · Tmax/Tmin 1 · Neuschnee 1 ·
    Sicht 100 · UV 1 · Gewitter 0), im Kern, nicht in ``_PRESET_TABLE``.

    RED heute: ``AmpelFeld`` hat kein Feld ``puffer``."""
    from services.ampel_alarm import AMPEL_FELDER

    ist = {f.field: getattr(f, "puffer", None) for f in AMPEL_FELDER}
    assert ist == _PUFFER, ist


# (Feld, Anker, knapp ueber Schwelle (< +Puffer), genau Schwelle+Puffer, weit drueber)
_ANSTIEG = [
    ("precip_sum_mm", 4.0, 5.4, 5.5, 9.9),
    ("wind_max_kmh", 45.0, 52.0, 53.0, 69.0),
    ("gust_max_kmh", 40.0, 47.0, 48.0, 59.0),
    ("temp_max_c", 29.0, 31.5, 32.0, 33.9),
    ("temp_min_c", -4.0, -5.5, -6.0, -14.0),
    ("snow_new_sum_cm", 15.0, 20.5, 21.0, 29.0),
    ("visibility_min_m", 1500.0, 950.0, 900.0, 501.0),
    ("uv_index_max", 4.0, 6.5, 7.0, 7.9),
]


@pytest.mark.parametrize("field,anker,knapp,_ab,_weit", _ANSTIEG, ids=[a[0] for a in _ANSTIEG])
def test_ac5_knapp_ueber_der_schwelle_alarmiert_nicht(field, anker, knapp, _ab, _weit):
    """AC-5 / Spec §2 GIVEN ein numerisches Ampel-Feld, Bezug gelb / WHEN der
    Wert die Orange-Schwelle erreicht, aber Schwelle + Puffer nicht / THEN kein
    Ereignis.

    RED heute: jede Ueberschreitung der Schwelle alarmiert sofort."""
    assert _changes(field, anker, knapp, _allg()) == []


@pytest.mark.parametrize("field,anker,_knapp,ab,weit", _ANSTIEG, ids=[a[0] for a in _ANSTIEG])
def test_ac5_ab_schwelle_plus_puffer_und_weit_drueber_alarmiert(field, anker, _knapp, ab, weit):
    """AC-5 GIVEN Bezug gelb / WHEN der Wert Schwelle + Puffer erreicht bzw.
    weit darueber liegt (Niederschlag 4,0 -> 9,9) / THEN genau eine
    Verschaerfung gelb -> orange; ein grosser Anstieg wird nie verschluckt.
    (Regression, heute schon gruen.)"""
    for wert in (ab, weit):
        chs = _changes(field, anker, wert, _allg())
        assert [(c.art, c.stufe_von, c.stufe_bis) for c in chs] == [
            ("verschaerfung", "yellow", "orange")], (field, wert, chs)


# (Feld, Bezug orange, bleibt (innerhalb −Puffer), faellt (jenseits −Puffer))
_RUECKGANG = [
    ("precip_sum_mm", 5.5, 4.6, 4.4),
    ("wind_max_kmh", 53.0, 48.5, 46.9),
    ("gust_max_kmh", 48.0, 43.5, 41.9),
    ("temp_max_c", 32.0, 30.5, 29.9),
    ("temp_min_c", -6.0, -4.5, -3.9),
    ("snow_new_sum_cm", 21.0, 19.5, 18.9),
    ("visibility_min_m", 900.0, 1050.0, 1101.0),
    ("uv_index_max", 7.0, 5.5, 4.9),
]


@pytest.mark.parametrize("field,bezug,bleibt,faellt", _RUECKGANG, ids=[r[0] for r in _RUECKGANG])
def test_ac5_entwarnung_erst_jenseits_schwelle_minus_puffer(field, bezug, bleibt, faellt):
    """AC-5 / Spec §2 (symmetrisch) GIVEN zuletzt gemeldet orange
    (``last_reported_value``) / WHEN der Wert knapp unter die Schwelle faellt,
    aber nicht unter Schwelle − Puffer / THEN keine Entwarnung; jenseits davon
    die Entwarnung orange -> gelb.

    RED heute: jedes Unterschreiten der Schwelle entwarnt sofort."""
    gemerkt = {f"{field}:{PUNKT}": {"last_reported_value": bezug}}
    anker = _ANSTIEG[[a[0] for a in _ANSTIEG].index(field)][1]
    assert _changes(field, anker, bleibt, _allg(), gemerkt) == [], (field, bleibt)
    chs = _changes(field, anker, faellt, _allg(), gemerkt)
    assert [(c.art, c.stufe_von, c.stufe_bis) for c in chs] == [
        ("entwarnung", "orange", "yellow")], (field, faellt, chs)


@pytest.mark.parametrize("field,anker,neu,erwartet", [
    ("precip_sum_mm", 4.0, 15.0, ("verschaerfung", "yellow", "red")),   # Rangsprung
    ("precip_sum_mm", 12.0, 22.0, ("sprung", "red", "red")),            # Sprung >= 10
    ("gust_max_kmh", 65.0, 95.0, ("sprung", "red", "red")),             # Sprung >= 20
    ("wind_max_kmh", 72.0, 98.0, ("sprung", "red", "red")),             # Sprung >= 25
])
def test_ac5_sprung_logik_bleibt_unveraendert(field, anker, neu, erwartet):
    """AC-5 GIVEN Metriken mit Sprung-Schwelle / WHEN der Sprung sie erreicht
    (gleicher Rang im Alarmbereich) oder ein Rangsprung erfolgt / THEN weiterhin
    Sprung-Alarm bzw. Verschaerfung; ``_art`` bleibt. (Regression, heute gruen.)"""
    chs = _changes(field, anker, neu, _allg())
    assert [(c.art, c.stufe_von, c.stufe_bis) for c in chs] == [erwartet], chs


# ════════════ AC-6 — Klammer: Puffer <= 50 % Abstand zur Nachbarschwelle ══════

def _enge_ampel() -> dict:
    """Niederschlag gelb 1, orange 1,6, rot 10: Abstand orange<->gelb 0,6 ->
    wirksamer Puffer 0,3 statt 0,5."""
    return _ampel(precipitation={
        "alarm_ab": "orange", "upper": {"yellow": 1.0, "orange": 1.6, "red": 10.0},
    })


def test_ac6_puffer_wird_auf_halben_schwellenabstand_geklammert():
    """AC-6 GIVEN eng benachbarte Schwellen (1 / 1,6 / 10 mm), fester Puffer 0,5
    > 50 % von 0,6 / WHEN Bezug 1,2 (gelb) -> 1,6 -> 1,95 -> 1,35 -> 1,25 /
    THEN 1,6 nichts (unter 1,6+0,3), 1,95 Verschaerfung (ueber 1,9 -- ungeklammert
    waere 2,1 noetig), 1,35 keine Entwarnung (ueber 1,3), 1,25 Entwarnung.
    Der Rang ist dabei jederzeit eindeutig.

    RED heute: 1,6 alarmiert schon, 1,35 entwarnt schon."""
    laeufe = _folge("precip_sum_mm", 1.2, [1.6, 1.95, 1.35, 1.25], _enge_ampel())
    assert _arten(laeufe) == [[], ["verschaerfung"], [], ["entwarnung"]], _arten(laeufe)


# ════════════ AC-2/AC-5 — mehrstufiger Anstieg: Rang bleibt gepuffert ════════
# Fixloop 1 (Adversary F001/F002): der Puffer wirkt je Zwischenstufe, und der
# gepufferte Rang bestimmt Farbe UND Schwere des Ereignisses.

def _gelb_ampel() -> dict:
    """Vorlage allgemein, Niederschlag 1/5/10 mm, „Alarm ab gelb"."""
    return _ampel(precipitation={"alarm_ab": "yellow"})


def test_fix1_mehrstufiger_anstieg_faellt_auf_zwischenstufe_zurueck():
    """F001 GIVEN Niederschlag 1/5/10 mm, „Alarm ab gelb", Bezug 0,5 mm (gruen) /
    WHEN der Wert auf 5,3 mm steigt (roh orange, aber unter 5 + 0,5) / THEN
    Verschaerfung gruen -> gelb: der Puffer der Orange-Schwelle stuft auf die
    Zwischenstufe zurueck, statt den Anstieg zu verschlucken oder orange zu
    melden."""
    chs = _changes("precip_sum_mm", 0.5, 5.3, _gelb_ampel())
    assert [(c.art, c.stufe_von, c.stufe_bis) for c in chs] == [
        ("verschaerfung", "green", "yellow")], chs


def test_fix1_gepufferter_rang_bestimmt_farbe_und_schwere_des_ereignisses():
    """F002 GIVEN Niederschlag 1/5/10 mm, „Alarm ab gelb", Bezug 0,5 mm / WHEN der
    Wert 10,2 mm betraegt (roh rot, aber unter 10 + 0,5) / THEN traegt das
    Ereignis stufe_bis orange und die Schwere MODERATE (nicht rot/MAJOR)."""
    from app.models import ChangeSeverity

    chs = _changes("precip_sum_mm", 0.5, 10.2, _gelb_ampel())
    assert [(c.art, c.stufe_von, c.stufe_bis, c.severity) for c in chs] == [
        ("verschaerfung", "green", "orange", ChangeSeverity.MODERATE)], chs


def test_fix1_gepufferter_rang_steht_in_der_zugestellten_mail():
    """F002 dort, wo es wirkt: der echte Orts-Vergleichs-Versand
    (``CompareAlertService``) mit 0,5 -> 10,2 mm stellt genau eine Mail zu, die
    „von gruen auf orange verschärft" nennt, nie „rot"."""
    from tests.helpers.alert_log_fixtures import clean_compare_user
    from tests.tdd.test_alarm_folgt_ampel_stufenwechsel import _uid, _vergleich_lauf

    uid = _uid("3556-fix1")
    try:
        mails = _vergleich_lauf(
            uid, template="allgemein", alarm_ab={"precipitation": "yellow"},
            active=["precip_sum_mm"], alt={"precip_sum_mm": 0.5},
            neu={"precip_sum_mm": 10.2},
        )
        assert len(mails) == 1, [s for s, _ in mails]
        body = str(mails[0][1])
        assert "von grün auf orange verschärft" in body, body
        assert "rot" not in body, body
    finally:
        clean_compare_user(uid)


# ════════════ AC-2/AC-3/AC-5 — mehrstufiger Rueckgang: Zwischenstufe gepuffert ═
# Fixloop 2 (/60-validate Befund 1): beim Rueckgang ueber mehrere Stufen gilt
# der Puffer jeder Zwischenstufe, nicht nur der des Bezugsrangs (Spec D5).

def _rot_gemerkt(field: str, bezug: float) -> dict:
    return {f"{field}:{PUNKT}": {"last_reported_value": bezug}}


def test_fix2_rueckgang_von_rot_bleibt_im_puffer_der_orange_stufe():
    """Befund 1 GIVEN Niederschlag 1/5/10 mm, Puffer 0,5, „Alarm ab orange",
    zuletzt gemeldet rot (12 mm) / WHEN der Wert auf 4,8 mm faellt (roh gelb,
    aber nicht unter 5 − 0,5) / THEN kein Ereignis: der Rang bleibt orange,
    rot -> orange ist bei „ab orange" keine Entwarnung.

    RED vor Fix: Entwarnung rot -> gelb."""
    chs = _changes("precip_sum_mm", 4.0, 4.8, _allg(), _rot_gemerkt("precip_sum_mm", 12.0))
    assert chs == [], [(c.art, c.stufe_von, c.stufe_bis) for c in chs]


def test_fix2_rueckgang_von_rot_unter_den_puffer_entwarnt_auf_gelb():
    """Befund 1 GIVEN wie oben, zuletzt gemeldet rot (12 mm) / WHEN 4,4 mm
    (unter 5 − 0,5) / THEN genau eine Entwarnung rot -> gelb mit 12,0/4,4."""
    chs = _changes("precip_sum_mm", 4.0, 4.4, _allg(), _rot_gemerkt("precip_sum_mm", 12.0))
    assert [(c.art, c.stufe_von, c.stufe_bis, c.old_value, c.new_value) for c in chs] == [
        ("entwarnung", "red", "yellow", 12.0, 4.4)], chs


@pytest.mark.parametrize("neu,erwartet", [
    (4.5, []),                                         # genau 5 − 0,5 -> bleibt orange
    (4.49, [("entwarnung", "red", "yellow", 12.0, 4.49)]),  # knapp darunter -> Entwarnung
])
def test_fix2_rueckgang_von_rot_genau_auf_der_puffergrenze(neu, erwartet):
    """F004 Grenzwert GIVEN Niederschlag 1/5/10 mm, Puffer 0,5, „Alarm ab
    orange", zuletzt gemeldet rot (12 mm) / WHEN der Wert genau auf 4,5 mm
    (= 5 − 0,5) bzw. auf 4,49 mm faellt / THEN 4,5 kein Ereignis (die
    Orange-Stufe gilt einschliesslich ``Schwelle − Puffer``), 4,49 genau eine
    Entwarnung rot -> gelb."""
    chs = _changes("precip_sum_mm", 4.0, neu, _allg(), _rot_gemerkt("precip_sum_mm", 12.0))
    assert [(c.art, c.stufe_von, c.stufe_bis, c.old_value, c.new_value) for c in chs] == (
        erwartet), chs


@pytest.mark.parametrize("neu,erwartet", [
    (-4.1, []),                                  # innerhalb −5 + 1 -> bleibt orange
    (-3.9, [("entwarnung", "red", "yellow")]),    # jenseits -> Entwarnung auf gelb
])
def test_fix2_tmin_rueckgang_von_rot_gespiegelt(neu, erwartet):
    """Befund 1 gespiegelt (unten) GIVEN Tmin 0/−5/−15 °C, Puffer 1, „Alarm ab
    orange", zuletzt gemeldet rot (−20 °C) / WHEN −4,1 (waermer als −5, aber
    nicht waermer als −4) bzw. −3,9 / THEN −4,1 kein Ereignis (bleibt orange),
    −3,9 Entwarnung rot -> gelb.

    RED vor Fix: −4,1 entwarnt schon rot -> gelb."""
    chs = _changes("temp_min_c", -4.0, neu, _allg(), _rot_gemerkt("temp_min_c", -20.0))
    assert [(c.art, c.stufe_von, c.stufe_bis) for c in chs] == erwartet, chs


def test_fix2_engine_rueckgang_von_rot_im_orange_puffer_kein_alarm():
    """Befund 1 im Engine-Pfad GIVEN ``DeviationAlertEngine``, Anker 4,0, zuletzt
    gemeldet 12,0 (rot) / WHEN 4,8 / THEN kein Alarm, Grund
    ``no_significant_changes``.

    RED vor Fix: Entwarnung rot -> gelb wird ausgeloest."""
    res = _engine("precip_sum_mm", 4.0, 4.8, _allg(), _rot_gemerkt("precip_sum_mm", 12.0))
    assert (res.triggered, res.suppressed_reason) == (False, "no_significant_changes"), (
        res.triggered, res.suppressed_reason, res.changes)


@pytest.mark.parametrize("neu,mails_erwartet", [(4.8, 0), (4.4, 1)])
def test_fix2_trip_versand_rueckgang_von_rot_mailt_erst_unter_dem_puffer(neu, mails_erwartet):
    """Befund 1 dort, wo es wirkt (Trip-Versand ``TripAlertService``) GIVEN
    Anker 4,0 mm, „Alarm ab orange", persistiertes Melde-Gedaechtnis „zuletzt
    gemeldet 12,0 mm" (rot; Ereignisfenster der Verschaerfung abgelaufen) /
    WHEN die Prognose 4,8 bzw. 4,4 mm bringt / THEN 4,8 stellt keine Mail zu,
    4,4 genau eine Entwarnung „von rot auf gelb".

    RED vor Fix: 4,8 stellt bereits die Entwarnung zu."""
    from services.alert_state import AlertStateService
    from tests.tdd.test_alarm_folgt_ampel_stufenwechsel import _trip, _trip_lauf, _uid

    tag = int(neu * 10)
    uid = _uid(f"3556-fix2-{tag}")
    trip = _trip(f"trip-3556-fix2-{tag}", alarm_ab={"precipitation": "orange"},
                 metrics=("precipitation",))
    AlertStateService(user_id=uid).save(trip.id, _rot_gemerkt("precip_sum_mm", 12.0))
    mails = _trip_lauf(uid, trip, {"precip_sum_mm": 4.0}, {"precip_sum_mm": neu})
    assert len(mails) == mails_erwartet, [s for s, _ in mails]
    if mails:
        assert "von rot auf gelb entspannt" in str(mails[0][1]), mails[0][1]


# ════════════ AC-7 — Unterdrueckungsgrund-Lauf erbt den Puffer ════════════════

@pytest.mark.parametrize("neu", [5.0, 4.95])
def test_ac7_engine_handorf_kein_alarm_und_kein_falscher_grund(neu):
    """AC-7 GIVEN Engine, Anker 4,0 mm, leeres Melde-Gedaechtnis / WHEN 5,0 bzw.
    4,95 kommt / THEN kein Alarm, und der zweite Lauf mit ``{}`` meldet nicht
    ``alert_state_dedup`` (es wurde nichts gemeldet), sondern
    ``no_significant_changes``.

    RED heute: 5,0 loest aus (triggered)."""
    res = _engine("precip_sum_mm", 4.0, neu, _allg())
    assert (res.triggered, res.suppressed_reason) == (False, "no_significant_changes"), (
        res.triggered, res.suppressed_reason, res.changes)


def test_ac7_engine_nach_gemeldetem_orange_keine_entwarnung_im_puffer():
    """AC-7 GIVEN Engine, Anker 4,0, zuletzt gemeldet 5,5 (orange) / WHEN 4,6 /
    THEN kein Alarm (keine Entwarnung im Puffer), und auch der ``{}``-Lauf
    (4,0 -> 4,6) findet nichts: ``no_significant_changes``.

    RED heute: Entwarnung orange -> gelb wird ausgeloest."""
    gemerkt = {f"precip_sum_mm:{PUNKT}": {"last_reported_value": 5.5}}
    res = _engine("precip_sum_mm", 4.0, 4.6, _allg(), gemerkt)
    assert (res.triggered, res.suppressed_reason) == (False, "no_significant_changes"), (
        res.triggered, res.suppressed_reason, res.changes)


# ════════════ AC-8 — Rundungsnetz: gleich gerundet => kein Ereignis ══════════

def _rund_ampel() -> dict:
    """Boeen gelb 44, orange 44,8, rot 60 (0 Dezimalen): Puffer 3 geklammert
    auf 0,4 -> orange ab 45,2. 44,6 (gelb) -> 45,3 (orange) erfuellt den Puffer,
    beide runden aber auf „45"."""
    return _ampel(gust={
        "alarm_ab": "orange", "upper": {"yellow": 44.0, "orange": 44.8, "red": 60.0},
    })


def test_ac8_gleich_gerundete_werte_ergeben_kein_ereignis_im_kern():
    """AC-8 GIVEN eine Verschaerfung, deren Von-/Bis-Wert nach ``get_decimals``
    gleich gerundet sind (44,6 -> 45,3 km/h, beide „45") / WHEN der Kern das
    Ereignis bildet / THEN entsteht kein Ereignis.

    RED heute: Verschaerfung gelb -> orange „45 -> 45"."""
    from app.metric_catalog import get_decimals

    assert round(44.6, get_decimals("gust")) == round(45.3, get_decimals("gust"))
    assert _changes("gust_max_kmh", 44.6, 45.3, _rund_ampel()) == []


def test_ac8_kein_kanal_bekommt_eine_meldung_mit_gleichen_werten():
    """AC-8 Kanal-Sicht GIVEN dieselbe Lage / WHEN die Engine (Quelle aller vier
    Kanaele: E-Mail, Telegram, SMS, Premium-SMS) und der echte Trip-Versand
    laufen / THEN loest die Engine nicht aus und es wird keine Mail zugestellt.

    RED heute: Engine triggered, Mail „45 km/h -> 45 km/h"."""
    from tests.tdd.test_alarm_folgt_ampel_stufenwechsel import _trip, _trip_lauf, _uid

    res = _engine("gust_max_kmh", 44.6, 45.3, _rund_ampel())
    assert res.triggered is False, res.changes

    uid = _uid("3556-ac8")
    trip = _trip("trip-3556-ac8", alarm_ab={"gust": "orange"}, metrics=("gust",))
    trip.display_config.ampel["metrics"]["gust"]["upper"] = {
        "yellow": 44.0, "orange": 44.8, "red": 60.0}
    assert _trip_lauf(uid, trip, {"gust_max_kmh": 44.6}, {"gust_max_kmh": 45.3}) == []


# ════════════ AC-9 — SMS-Token nach get_decimals (Niederschlag 4.6->5.4) ══════

def _event(metric_id: str, von: float, bis: float, **kw):
    from output.renderers.alert.model import AlertEvent

    d = dict(
        metric_id=metric_id, value_from=von, value_to=bis, threshold=0.0, cmp="über",
        occurred_at="15:00", km_from=0.0, km_to=0.0, art="verschaerfung",
        stufe_von="yellow", stufe_bis="orange",
    )
    d.update(kw)
    return AlertEvent(**d)


def _msg(*events, location_label: str | None = None, ampel: dict | None = None):
    from app.ampel import resolve_ampel
    from output.renderers.alert.model import AlertMessage

    return AlertMessage(
        trip_short=location_label or "Trip", stand_at="09:30", events=tuple(events),
        location_label=location_label, ampel=ampel or resolve_ampel(None),
    )


def test_ac9_sms_und_premium_sms_token_mit_einer_dezimalstelle():
    """AC-9 GIVEN Niederschlag, Verschaerfung 4,6 -> 5,4 mm / WHEN SMS (140) und
    Premium-SMS (153) gerendert werden / THEN steht der Token „R4.6->5.4"
    (Punkt-Dezimal, Protokoll-Token).

    RED heute: „R5->5" (``int(round())``)."""
    from output.renderers.alert.render import render_sms

    msg = _msg(_event("precipitation", 4.6, 5.4))
    for limit in (140, 153):
        sms = render_sms(msg, limit=limit)
        assert "R4.6->5.4" in sms, (limit, sms)


def test_fix2_englische_sms_und_premium_sms_token_mit_dezimalpunkt():
    """Befund 3 / AC-9 auf Englisch GIVEN Niederschlag 4,6 -> 5,4 mm, Nutzer
    ``language=en`` / WHEN die Kanaltexte gerendert werden (SMS-Text, den der
    Alarmversand auch als Premium-SMS sendet) und die SMS mit Premium-Grenze
    153 / THEN steht der Token „R4.6->5.4" (Punkt), nie „4,6"."""
    from output.renderers.alert.render import render_sms
    from services.alert_channel_texts import render_channel_texts

    msg = _msg(_event("precipitation", 4.6, 5.4))
    sms_en = render_channel_texts(msg, lang="en").sms_body
    for text in (sms_en, render_sms(msg, limit=153)):
        assert "R4.6->5.4" in text, text
        assert "4,6" not in text and "5,4" not in text, text


def test_ac9_ortsvergleich_token_mit_einer_dezimalstelle():
    """AC-9 Orts-Vergleich-Pfad (``location_positions``): der Bis-Wert traegt die
    Dezimalstelle, „1:+R5.4".

    RED heute: „1:+R5"."""
    from output.renderers.alert.render import render_sms

    msg = _msg(_event("precipitation", 4.6, 5.4, location_label="Handorf"),
               location_label="Handorf")
    for limit in (140, 153):
        sms = render_sms(msg, limit=limit, location_positions={"Handorf": 1})
        assert sms.startswith("1:+R5.4"), (limit, sms)


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac9_telegram_kurzform_token_mit_einer_dezimalstelle(lang):
    """AC-9 Telegram-Kurzform (``plan_telegram`` style=kurzform sendet den
    SMS-Text) in Deutsch und Englisch: „R4.6->5.4", nie ein Komma im Token.

    RED heute: „R5->5"."""
    from zoneinfo import ZoneInfo

    from services.alert_channel_texts import plan_telegram, render_channel_texts

    msg = _msg(_event("precipitation", 4.6, 5.4))
    texts = render_channel_texts(msg, lang=lang)
    plan = plan_telegram(msg, texts, style="kurzform", tz=ZoneInfo("Europe/Berlin"), lang=lang)
    text = plan.bubbles[0].render()
    assert "R4.6->5.4" in text, text
    assert "4,6->" not in text and "5,4" not in text, text


# ════════════ AC-10 — 0-Dezimalen-Token byte-gleich ══════════════════════════

@pytest.mark.parametrize("metric_id,von,bis,trip_sms,vergleich_sms", [
    ("wind", 45.4, 55.6, "km 0-0: W45->56:Y>O@15", "2:+W56:Y>O@15"),
    ("gust", 40.0, 55.0, "km 0-0: G40->55:Y>O@15", "2:+G55:Y>O@15"),
    ("temperature", 29.4, 32.0, "km 0-0: T29->32:Y>O@15", "2:+T32:Y>O@15"),
    ("fresh_snow", 15.0, 21.0, "km 0-0: NS15->21:Y>O@15", "2:+NS21:Y>O@15"),
])
def test_ac10_null_dezimalen_token_byte_gleich(metric_id, von, bis, trip_sms, vergleich_sms):
    """AC-10 GIVEN Wind, Boeen, Temperatur, Neuschnee (0 Dezimalen) / WHEN ihr
    SMS-Token gerendert wird (Trip- und Vergleichs-Pfad) / THEN byte-gleich zum
    Stand vor der Aenderung. (Regression, heute gruen.)"""
    from output.renderers.alert.render import render_sms

    assert render_sms(_msg(_event(metric_id, von, bis))) == trip_sms
    msg = _msg(_event(metric_id, von, bis, location_label="Ort"), location_label="Ort")
    assert render_sms(msg, location_positions={"Ort": 2}) == vergleich_sms


# ════════════ AC-11 — Zeichenbudget mit laengstem Mehr-Orte-Token ════════════

def test_ac11_mehr_orte_mit_dezimalstelle_bleibt_im_budget():
    """AC-11 GIVEN Orts-Vergleich-Alarm mit acht Orten, Niederschlag mit
    Dezimalstelle und laengster Token-Form (Ortsnummer, Farbpaar, Stundenspanne)
    / WHEN SMS (140) und Premium-SMS (153) gebaut werden / THEN ueberschreitet
    keine Nachricht ihr Budget, und der erste Token traegt die Dezimalstelle.

    RED heute: Token ohne Dezimalstelle („1:+R12")."""
    from output.renderers.alert.render import render_sms

    orte = [f"Ort{i}" for i in range(1, 9)]
    evs = [
        _event("precipitation", 4.6, 12.4 + i / 10, location_label=o, stufe_bis="red",
               hours_range=("14:00", "17:00"))
        for i, o in enumerate(orte)
    ]
    msg = _msg(*evs, location_label="Ort1, Ort2, Ort3")
    pos = {o: i for i, o in enumerate(orte, start=1)}
    for limit in (140, 153):
        sms = render_sms(msg, limit=limit, location_positions=pos)
        assert len(sms) <= limit, (limit, len(sms), sms)
        assert re.search(r"(^| )\d:\+R1\d\.\d:Y>R@14-17", sms), (limit, sms)


# ════════════ AC-12 — Stundenzeilen: Ueberschrift + DE-Komma ═════════════════

_KOPF = {"de": "Stunden (vorher → jetzt)", "en": "Hours (before → now)"}
_ZELLE = {"de": ("1,6 → 0,4", "0,8"), "en": ("1.6 → 0.4", "0.8")}


def _stunden_msg():
    from output.renderers.alert.model import AlertHourRow

    return _msg(
        _event("precipitation", 4.6, 5.4, hours=(
            AlertHourRow("19:00", 1.6, 0.4), AlertHourRow("20:00", None, 0.8),
        )),
        location_label="Handorf",
    )


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac12_katalogschluessel_stunden_kopf(lang):
    """AC-12 GIVEN der Katalog / THEN ``alarm.abweichung.stunden_kopf`` liefert
    de „Stunden (vorher → jetzt)", en „Hours (before → now)".

    RED heute: Schluessel fehlt (``t`` liefert den Schluessel selbst)."""
    from i18n import t

    assert t("alarm.abweichung.stunden_kopf", lang) == _KOPF[lang]


def _block(text: str) -> list[str]:
    """Alle Zeilen eines Klartext-/Telegram-Textes ohne HTML-Tags, getrimmt."""
    return [ln.strip() for ln in re.sub(r"<[^>]+>", "", text).splitlines()]


@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("kanal", ["klartext", "telegram"])
def test_ac12_ueberschrift_und_zahlenformat_text_und_telegram(lang, kanal):
    """AC-12 GIVEN Alarm mit Stundenzeilen / WHEN als Klartext-Mail bzw.
    Telegram gerendert / THEN steht die Ueberschrift als Zeile direkt ueber der
    ersten Stundenzeile, und die Zahlen haben in de ein Komma („19:00 | 1,6 → 0,4",
    „20:00 | 0,8"), in en einen Punkt.

    RED heute: keine Ueberschrift, Dezimalpunkt auch in de."""
    from output.renderers.alert.render import render_email, render_telegram

    msg = _stunden_msg()
    text = render_email(msg, lang=lang)[1] if kanal == "klartext" else render_telegram(msg, lang=lang)
    zeilen = _block(text)
    erste = next(i for i, ln in enumerate(zeilen) if ln.startswith("19:00"))
    assert zeilen[erste - 1] == _KOPF[lang], zeilen[max(0, erste - 3):erste + 2]
    assert zeilen[erste] == f"19:00 | {_ZELLE[lang][0]}", zeilen[erste]
    assert zeilen[erste + 1] == f"20:00 | {_ZELLE[lang][1]}", zeilen[erste + 1]


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac12_ueberschrift_und_zahlenformat_html(lang):
    """AC-12 HTML GIVEN derselbe Alarm / WHEN als HTML-Mail gerendert / THEN
    steht die Ueberschrift als ``<tr><td colspan="2">`` ueber den Stundenzeilen
    derselben Tabelle, Zellen in de mit Komma, in en mit Punkt.

    RED heute: keine Ueberschriftzeile, Dezimalpunkt auch in de."""
    from bs4 import BeautifulSoup

    from output.renderers.alert.render import render_email

    html = render_email(_stunden_msg(), lang=lang)[0]
    soup = BeautifulSoup(html, "html.parser")
    erste = next(td for td in soup.find_all("td") if td.get_text(strip=True) == "19:00")
    tabelle = erste.find_parent("table")
    zeilen = tabelle.find_all("tr", recursive=False)
    kopf = zeilen[0].find_all("td", recursive=False)
    assert len(kopf) == 1 and kopf[0].get("colspan") == "2", str(zeilen[0])
    assert kopf[0].get_text(strip=True) == _KOPF[lang], str(zeilen[0])
    zellen = [tr.find_all("td", recursive=False)[-1].get_text(strip=True) for tr in zeilen[1:3]]
    assert zellen == list(_ZELLE[lang]), zellen


_ZELLE_NEG = {"de": ("-1,5 → -0,4", "-2,3"), "en": ("-1.5 → -0.4", "-2.3")}


@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("kanal", ["klartext", "telegram"])
def test_fix1_negative_dezimalwerte_in_stundenzeilen(lang, kanal):
    """AC-12 / Adversary F003 GIVEN Alarm mit negativen Stundenwerten (Temperatur
    -1,5 -> -0,4 und -2,3) / WHEN als Klartext-Mail bzw. Telegram gerendert /
    THEN tragen auch negative Zahlen in de ein Komma („19:00 | -1,5 → -0,4"),
    in en bleibt der Punkt."""
    from output.renderers.alert.model import AlertHourRow
    from output.renderers.alert.render import render_email, render_telegram

    msg = _msg(
        _event("temperature", -1.0, -6.0, cmp="unter", hours=(
            AlertHourRow("19:00", -1.5, -0.4), AlertHourRow("20:00", None, -2.3),
        )),
        location_label="Handorf",
    )
    text = render_email(msg, lang=lang)[1] if kanal == "klartext" else render_telegram(msg, lang=lang)
    zeilen = _block(text)
    erste = next(i for i, ln in enumerate(zeilen) if ln.startswith("19:00"))
    assert zeilen[erste] == f"19:00 | {_ZELLE_NEG[lang][0]}", zeilen[erste]
    assert zeilen[erste + 1] == f"20:00 | {_ZELLE_NEG[lang][1]}", zeilen[erste + 1]


# ════════════ AC-13 — Briefing-Zahlformat bleibt unveraendert ════════════════

@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac13_briefing_zelle_behaelt_den_dezimalpunkt(lang):
    """AC-13 GIVEN der Briefing-Formatierer ``fmt_val`` (Trip- und
    Vergleichs-Briefing) / WHEN Stundenwerte mit Dezimalstelle formatiert werden
    / THEN bleibt die Ausgabe byte-gleich zum Stand vor der Aenderung
    (Dezimalpunkt, auch in de). Die byte-gleiche Gesamt-Mail sichern die
    Golden-Suiten ``tests/golden/email/`` und ``test_vergleichs_mail_golden.py``,
    die im RED-/GREEN-Lauf mitlaufen. (Regression, heute gruen.)"""
    from app.ampel import resolve_ampel
    from output.renderers.email.helpers import fmt_val

    a = resolve_ampel(None)
    assert fmt_val("precip", 1.6, format_modes={"precip": "raw"}, lang=lang, ampel=a) == "1.6"
    assert fmt_val("temp", -3.4, format_modes={"temp": "raw"}, lang=lang, ampel=a) == "-3.4"
