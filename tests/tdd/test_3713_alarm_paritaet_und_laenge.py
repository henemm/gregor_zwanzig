"""TDD -- #3713 (Scheibe D aus #3710): Kanal-Paritaet, 4096-Grenze mit
Kappungsregel und Mandantentrennung des Alarm-Telegrams.

SPEC: docs/specs/modules/feat_3713_alarm_telegram_zeilen.md (AC-9, AC-12, AC-13)

* AC-9 (bewusst JETZT gruen, Waechter fuer den Umbau): E-Mail (HTML + Klartext),
  Betreff, SMS, Premium-SMS und Telegram-Kurzform bleiben Zeichen fuer Zeichen
  wie VOR dem Umbau. Referenz: ``tests/fixtures/alarm_3713_paritaet/referenz.json``,
  erzeugt mit dem Code vor dem Umbau (``uv run python -m tests.tdd._3713_alarm_fixture``).
* AC-12: Maximalfall bleibt mit Reserve (Praefix + amtlicher Block, 200 Zeichen)
  unter 4096; bei erzwungenem Ueberlauf werden zuerst die Stundenzeilen des
  LETZTEN Ereignisses gekappt, mit sichtbarem Hinweis; Kopf, Ereigniszeilen,
  Schwellen-Saetze und Stand-Zeile fehlen nie.
* AC-13: zwei Nutzer -- Trip-Aenderung ueber den echten Versandweg
  (``TripAlertService`` -> ``NotificationService``) gegen den lokalen Fake-
  Telegram-Server (``tests/helpers/kanal_fake_transporte.KanalRig``), Orte-
  Fan-out und Orte-Buendel ueber ``render_channel_texts``/``plan_telegram``.

Kein Mock()/patch(); Versand nur ueber echte Loopback-HTTP-Server.
"""
from __future__ import annotations

import re
import uuid

import pytest

from i18n import t
from tests.tdd._3713_alarm_fixture import (
    ALLE_FAELLE, EINZUG, RESERVE, SPRACHEN, TELEGRAM_MAX, TEST_PREFIX, block,
    buendel_orte, ereignis_paare, kanaele, klartext, maximal_events, nachricht,
    pre_bloecke, referenz, sichtbare_zeilen,
)

GRENZE = TELEGRAM_MAX - RESERVE


# ═══ AC-9: Byte-Gleichheit der anderen Kanaele ════════════════════════════════

@pytest.mark.parametrize("lang", SPRACHEN)
@pytest.mark.parametrize("fall", ALLE_FAELLE)
def test_ac9_andere_kanaele_byte_gleich_zum_vorher_stand(fall, lang):
    soll = referenz()[f"{fall}.{lang}"]["kanaele"]
    ist = kanaele(fall, lang)
    assert sorted(ist) == sorted(soll), "Kanalliste der Referenz weicht ab"
    for kanal in sorted(soll):
        assert ist[kanal].encode("utf-8") == soll[kanal].encode("utf-8"), (
            f"{fall}/{lang}: Kanal {kanal!r} hat sich geändert (nur die Telegram-"
            f"Langform darf ein neues Layout bekommen)")


# ═══ AC-12: Laenge und Kappungsregel ══════════════════════════════════════════

def _render(msg, lang="de") -> str:
    from output.renderers.alert.render import render_telegram

    return render_telegram(msg, lang=lang)


def _msg(**kw):
    from app.ampel import resolve_ampel
    from output.renderers.alert.model import AlertMessage

    kw.setdefault("stand_at", "06:00")
    return AlertMessage(ampel=resolve_ampel(None), **kw)


def _hinweis_muster(lang: str) -> re.Pattern:
    """Orakel: Katalogtext ``alarm.telegram.stunden_gekuerzt`` mit Platzhalter n."""
    vorlage = t("alarm.telegram.stunden_gekuerzt", lang, n=987654)
    assert "987654" in vorlage, (
        f"Katalogschlüssel alarm.telegram.stunden_gekuerzt fehlt ({lang}): {vorlage!r}")
    return re.compile(re.escape(vorlage).replace("987654", r"(\d+)"))


def _assert_unter_grenze(text: str) -> None:
    gesamt = len(TEST_PREFIX + text)
    assert gesamt <= GRENZE, (
        f"Nachricht {gesamt} Zeichen (mit Präfix) > {GRENZE} "
        f"(4096 minus Reserve {RESERVE} für amtlichen Block)")


@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac12_maximalfall_unter_4096_mit_allen_ereigniszeilen(lang):
    msg = nachricht("maximal", lang)
    text = _render(msg, lang)
    _assert_unter_grenze(text)
    paare = ereignis_paare(text)
    assert len(paare) == len(msg.events) + len(msg.onset_shift_events), (
        f"jede Größe und die Verschiebung als eigener Zweizeiler erwartet, "
        f"{len(paare)} gefunden")
    assert sichtbare_zeilen(text)[-1].startswith("<i>"), "Stand-Zeile fehlt"
    assert len(pre_bloecke(block(text))) >= 1


def _ueberlauf_nachricht(lang: str, n_stunden: int = 24):
    from app.metric_catalog import get_cmp

    # Neun Groessen x 24 Stunden: deutlich ueber der Grenze (alte Form schon
    # bei sieben Groessen ~3850 Zeichen), ohne Stundenzeilen deutlich darunter.
    metriken = ("gust", "wind", "precipitation", "rain_probability", "uv_index",
                "snow_depth", "fresh_snow", "humidity", "temperature")
    assert all(get_cmp(m) for m in metriken)
    evs = maximal_events(n_stunden, metriken)
    return _msg(trip_short="Überlauf-Trip", events=evs), evs


@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac12_erzwungener_ueberlauf_kappt_zuerst_das_letzte_ereignis(lang):
    msg, evs = _ueberlauf_nachricht(lang)
    text = _render(msg, lang)
    _assert_unter_grenze(text)

    # Kopf, alle Ereigniszeilen und die Stand-Zeile sind vollständig da.
    paare = ereignis_paare(text)
    assert len(paare) == len(evs)
    letzte = sichtbare_zeilen(text)[-1]
    assert letzte.startswith("<i>") and letzte.endswith("</i>"), "Stand-Zeile fehlt"

    b = block(text)
    pres = pre_bloecke(b)
    assert 1 <= len(pres) <= len(evs), f"je Ereignis höchstens eine Stundentabelle: {len(pres)}"
    # Ein ganz gekapptes Ereignis darf seine Tabelle verlieren -- nur am Ende.
    pres = pres + [""] * (len(evs) - len(pres))
    zeilen_je = [len(re.findall(r"^\d\d:\d\d \| ", klartext(p), re.M)) for p in pres]
    gekappt = [n < 24 for n in zeilen_je]
    assert any(gekappt), f"Überlauf ohne Kappung? Stunden je Ereignis: {zeilen_je}"
    erst = gekappt.index(True)
    assert all(gekappt[erst:]), (
        f"Kappung muss beim LETZTEN Ereignis beginnen und nach vorn laufen: {zeilen_je}")

    # Sichtbarer Hinweis je gekapptem Ereignis, Zahl = weggelassene Stunden.
    treffer = [int(n) for n in _hinweis_muster(lang).findall(klartext(b))]
    assert sorted(treffer) == sorted(24 - n for n in zeilen_je if n < 24), (
        f"Kappungshinweise {treffer} passen nicht zu den gekappten Stunden {zeilen_je}")

    # Je Ereignis bleiben die stärksten Stunden (größter Abstand alt -> neu).
    for e, p, n in zip(evs, pres, zeilen_je):
        zeiten = re.findall(r"^(\d\d:\d\d) \| ", klartext(p), re.M)
        staerke = sorted(e.hours, key=lambda r: abs(r.value_to - (r.value_from or 0.0)))
        soll = sorted(r.time for r in staerke[-n:]) if n else []
        assert sorted(zeiten) == soll, f"{e.metric_id}: nicht die stärksten Stunden behalten"


@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac12_buendel_vieler_orte_unter_grenze_jeder_ort_da(lang):
    text = _render(nachricht("buendel_viele", lang), lang)
    _assert_unter_grenze(text)
    paare = ereignis_paare(text)
    orte = buendel_orte(20)
    assert len(paare) == len(orte)
    for (_, z2), ort in zip(paare, orte):
        assert z2.startswith(EINZUG + ort + " · "), f"Ort {ort!r} fehlt in Zeile 2: {z2!r}"


def test_ac12_ohne_ueberlauf_kein_kappungshinweis():
    text = _render(nachricht("abweichung_wind", "de"), "de")
    assert not _hinweis_muster("de").search(klartext(text))
    assert len(pre_bloecke(block(text))) == 1


# ═══ AC-13: zwei Nutzer ═══════════════════════════════════════════════════════

@pytest.fixture
def rig(monkeypatch):
    from tests.helpers.kanal_fake_transporte import KanalRig

    r = KanalRig(monkeypatch)
    yield r
    r.stoppen()


def _trip_alarm_senden(rig, uid: str, trip_name: str, chat_id: str) -> None:
    from services.trip_alert import TripAlertService
    from tests.helpers.alert_log_fixtures import gust_alert_trip, weather
    from tests.helpers.kanal_fake_transporte import kanal_auswahl
    from tests.helpers.telegram_empfaenger import profil_chat

    profil_chat(uid, chat_id, tier="premium", language="de")
    trip = gust_alert_trip(f"trip-{uid}", alert_channels=kanal_auswahl("telegram"))
    trip.name = trip_name
    TripAlertService(settings=rig.settings(), user_id=uid, throttle_hours=0).check_and_send_alerts(
        trip, [weather(1, gust_max_kmh=20.0)], fresh_weather=[weather(1, gust_max_kmh=70.0)],
    )


def test_ac13_trip_aenderung_zwei_nutzer_eigener_inhalt(rig):
    """Echter Versandweg je Nutzer gegen den lokalen Fake-Telegram-Server.

    Die Herkunftssperre lenkt im Testlauf JEDEN Telegram-Versand auf den Test-
    Chat der Rig um (``telegram_test_chat_id``); eine Trennung nach Chat-ID ist
    hier deshalb nicht beobachtbar. Getrennt wird stattdessen je Lauf: der
    Zaehler der Rig wird zwischen den Nutzern geleert, jeder Lauf muss genau
    seine eigene Nachricht liefern und darf nichts vom anderen Nutzer tragen."""
    from tests.helpers.telegram_empfaenger import numerische_chat_id

    nutzer = []
    for tag, name in (("a", "Alpha-Trip Nordroute"), ("b", "Beta-Trip Südroute")):
        uid = f"tdd-3713-{tag}-{uuid.uuid4().hex[:6]}"
        nutzer.append((uid, name, numerische_chat_id(uid)))
    namen = {name for _, name, _ in nutzer}

    for uid, name, chat in nutzer:
        rig.zaehler_leeren()
        _trip_alarm_senden(rig, uid, name, chat)
        gesendet = rig.angenommen["telegram"]
        assert len(gesendet) == 1, f"{name}: genau eine Alarm-Nachricht erwartet: {rig!r}"
        text = gesendet[0]["text"]
        assert gesendet[0].get("parse_mode") == "HTML"
        assert name in klartext(text)
        for fremd in namen - {name}:
            assert fremd not in klartext(text), f"{name}: fremder Trip {fremd!r} im Text"
        ereignis_paare(text)  # neues Layout auf dem echten Versandweg
        block(text)


def _orte_gruppen(orte_namen, *, gust_neu: float):
    from app.models import ChangeSeverity, GPXPoint, WeatherChange

    return [
        (name, [WeatherChange(metric="gust_max_kmh", old_value=30.0, new_value=gust_neu + i,
                              delta=gust_neu + i - 30.0, threshold=20.0,
                              severity=ChangeSeverity.MODERATE, direction="increase",
                              segment_id="1")],
         GPXPoint(lat=47.26 + i / 10, lon=11.39, elevation_m=600.0))
        for i, name in enumerate(orte_namen)
    ]


def _orte_bubbles(gruppen, lang="de") -> list[str]:
    from services.alert_channel_texts import (
        build_deviation_message, plan_telegram, render_channel_texts,
    )

    msg, tz = build_deviation_message(gruppen, preset=None, reference_at="gestern 17:03 Uhr")
    texts = render_channel_texts(msg, lang=lang)
    plan = plan_telegram(msg, texts, style="rich", groups=gruppen, tz=tz, lang=lang)
    return [b.render() for b in plan.bubbles]


def test_ac13_orte_fan_out_zwei_nutzer_strikt_getrennt():
    a = _orte_bubbles(_orte_gruppen(["Innsbruck", "Hall in Tirol"], gust_neu=71.0))
    b = _orte_bubbles(_orte_gruppen(["Lienz"], gust_neu=93.0))
    assert len(a) == 2 and len(b) == 1, "je Ort eine Nachricht (Fan-out)"
    for text, eigen, fremd in ((a[0], "Innsbruck", ("Lienz", "Hall in Tirol")),
                               (a[1], "Hall in Tirol", ("Lienz", "Innsbruck")),
                               (b[0], "Lienz", ("Innsbruck", "Hall in Tirol"))):
        kt = klartext(text)
        assert eigen in kt and not any(f in kt for f in fremd), f"Vermischung: {kt!r}"
        paare = ereignis_paare(text)
        assert len(paare) == 1 and klartext(paare[0][1]).strip().startswith(eigen), (
            f"Ortsname des eigenen Orts in Zeile 2 erwartet: {paare!r}")
    assert "93" not in klartext("".join(a)) and "71" not in klartext(b[0]), "fremde Werte"


def test_ac13_orte_buendel_zwei_nutzer_strikt_getrennt():
    from output.renderers.alert.project import COMPARE_RADAR_SOURCE
    from tests.helpers import alarm_fixture as af

    def buendel(namen):
        evs = tuple(af._onset(location_label=n, segment_id=None, source_label="INCA",
                              event_end_time="07:40") for n in namen)
        return _render(_msg(trip_short=", ".join(namen), events=evs,
                            source=COMPARE_RADAR_SOURCE))

    a, b = buendel(["Innsbruck", "Hall in Tirol"]), buendel(["Lienz", "Matrei"])
    for text, eigen, fremd in ((a, ("Innsbruck", "Hall in Tirol"), ("Lienz", "Matrei")),
                               (b, ("Lienz", "Matrei"), ("Innsbruck", "Hall in Tirol"))):
        paare = ereignis_paare(text)
        assert [klartext(z2).strip().split(" · ")[0] for _, z2 in paare] == list(eigen)
        assert not any(f in klartext(text) for f in fremd)
