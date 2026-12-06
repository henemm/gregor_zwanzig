"""#3706 Scheibe B: Aenderungs-/Radar-Alarm in der Telegram-Kurzform mit Zeilen.

SPEC: docs/specs/modules/feat_3706_telegram_kurzform_zeilen.md
(AC-3, AC-4, AC-8, AC-9, AC-10, AC-11)

Echter geteilter Versand-Baustein ``alert_channel_texts``: SMS = ``render_channel_texts(..).sms_body``,
Telegram-Kurzform = die Blase aus ``plan_telegram(style="kurzform")`` (so senden
Versand und Alarm-Vorschau). Nachrichten aus der deterministischen Alarm-Fixture
(``tests/helpers/alarm_fixture.py``), keine Mocks. AC-6/AC-14 decken die
bestehenden Alarm-Goldens ab.

GREEN (#3759): ``plan_telegram`` liefert ``AlertChannelTexts.telegram_kurzform``.
"""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone
from types import SimpleNamespace

from app.ampel import resolve_ampel
from output.renderers.alert.model import AlertMessage
from output.renderers.alert.project import COMPARE_RADAR_SOURCE, _to_onset_shift_event
from services.alert_channel_texts import TEST_PREFIX, plan_telegram, render_channel_texts
from services.notification_service import _AMTL_HINWEIS_SMS_SUFFIX
from tests.helpers.alarm_fixture import JETZT, TZ, _gust, _onset, nachricht
from tests.helpers.kurzform_zeilen import bloecke, pruefe_paritaet_mehrzeilig, zeilen

HINWEIS = "+ amtl. Warnung s. E-Mail/Telegram"


def _texte(msg, *, lang="de", **kw) -> tuple[str, str]:
    texts = render_channel_texts(msg, lang=lang, **kw)
    plan = plan_telegram(msg, texts, style="kurzform", tz=TZ, lang=lang,
                         prefix=kw.get("prefix", ""))
    assert len(plan.bubbles) == 1 and plan.bubbles[0].parse_mode is None
    return plan.bubbles[0].render(), texts.sms_body


def test_ac3_ac8_ac9_ac11_trip_alarm_test_praefix_kopf_und_token_zeilen():
    tg, sms = _texte(nachricht("abweichung_mehrfach", "de"), prefix=TEST_PREFIX)
    pruefe_paritaet_mehrzeilig(tg, sms)
    assert tg.split("\n") == [
        "[TEST]", "S3-4 Seg 3-4, Ziel:", "G45->72@Do15 13-18", "TH:L->H+HL@17",
        "R4->12.5@Mi16", "Rest6@Fr20", "FZ2400->1850@Sa09", "T12->10@Mo12",
        "R11:30 2,5 h früher",
    ], tg


def test_ac11_amtlicher_hinweis_ist_eine_ganze_zeile():
    tg, sms = _texte(nachricht("abweichung_mehrfach", "de"), sms_suffix=_AMTL_HINWEIS_SMS_SUFFIX)
    assert sms.endswith(" " + HINWEIS), sms
    pruefe_paritaet_mehrzeilig(tg, sms)
    assert zeilen(tg)[0] == "S3-4 Seg 3-4, Ziel:" and zeilen(tg)[-1] == HINWEIS, tg


def test_ac8_buendelkopf_mehrerer_orte_bleibt_eine_zeile():
    evs = (_gust(location_label="Alpe Nord", segment_id=None, stage_number=None),
           _gust(location_label="Joch Mitte", segment_id=None, stage_number=None,
                 metric_id="precipitation", value_from=1.0, value_to=90.0))
    msg = AlertMessage(trip_short="Alpe Nord, Joch Mitte", stand_at="06:00", events=evs,
                       ampel=resolve_ampel(None))
    tg, sms = _texte(msg)
    pruefe_paritaet_mehrzeilig(tg, sms)
    assert zeilen(tg)[0] == "Alpe Nord, Joch Mitte:", tg


def test_ac4_ac10_orte_aenderungsalarm_je_ort_ein_block():
    evs = (_gust(location_label="Alpe Nord", segment_id=None, stage_number=None),
           _gust(location_label="Joch Mitte", segment_id=None, stage_number=None,
                 metric_id="precipitation", value_from=1.0, value_to=90.0))
    msg = AlertMessage(trip_short="Alpe Nord, Joch Mitte", stand_at="06:00", events=evs,
                       ampel=resolve_ampel(None))
    tg, sms = _texte(msg, location_positions={"Alpe Nord": 1, "Joch Mitte": 3})
    assert sms == "3:+R90@Do15 13-18 1:+G72@Do15 13-18", sms
    pruefe_paritaet_mehrzeilig(tg, sms)
    assert bloecke(tg) == [["3:+R90@Do15 13-18"], ["1:+G72@Do15 13-18"]], tg


def test_ac4_ac10_ac12_orte_radar_je_ort_ein_block_sprachfest():
    pos = {"Innsbruck": 1, "Lienz": 3}
    tg, sms = _texte(nachricht("regen_buendel", "de"), location_positions=pos)
    tg_en, _ = _texte(nachricht("regen_buendel", "en"), lang="en", location_positions=pos)
    pruefe_paritaet_mehrzeilig(tg, sms)
    assert bloecke(tg) == [["1:R2.5@6:25@7:40"], ["3:TH now >@8:10 R2.5"]], tg
    assert tg_en == tg, (tg, tg_en)


def test_ac2_trip_radar_einzelalarm_kopf_und_token_je_zeile():
    tg, sms = _texte(nachricht("regen_einzel", "de"))
    pruefe_paritaet_mehrzeilig(tg, sms)
    assert tg.split("\n") == ["S5 km 0-12:", "R#2.5@6:25 >@Fr0:40? km2-4,9-11>"], tg


def test_ac2_nachtrag_praefix_eigene_zeile():
    tg, sms = _texte(nachricht("nachtrag", "de"))
    pruefe_paritaet_mehrzeilig(tg, sms)
    assert tg.split("\n") == ["Erg", "Ziel:", "R2.5@6:25"], tg


def test_ac5_ueberlauf_gleiche_kuerzung_und_eigene_zeile():
    evs = tuple(_gust(value_to=50.0 + i) for i in range(12))
    msg = AlertMessage(trip_short="GR20", stand_at="06:00", events=evs,
                       ampel=resolve_ampel(None))
    tg, sms = _texte(msg)
    assert len(sms) <= 140 and sms.rsplit(" ", 1)[1].startswith("+"), sms
    pruefe_paritaet_mehrzeilig(tg, sms)
    assert zeilen(tg)[-1] == sms.rsplit(" ", 1)[1], tg
    # Regel 3: `G45->56@Do15 13-18` ist EIN Token (inneres Leerzeichen) = eine Zeile.
    assert zeilen(tg)[0] == "S3 Seg 3:" and all(
        z.startswith("G45->") and z.endswith("@Do15 13-18") for z in zeilen(tg)[1:-1]), tg


# --- Mutations-Gegenprobe #3759 (F001-F003): Stellen, die vorher kein Test bewachte.

def test_verschaerfung_up_token_eigene_zeile_trip_radar():
    """F001: das Verschaerfungs-Kennzeichen `UP a>b` ist ein eigenes Token = eigene Zeile."""
    msg = replace(nachricht("regen_einzel", "de"), verschaerfung=(3.1, 7.3))
    tg, sms = _texte(msg)
    assert sms == "S5 km 0-12: UP 3.1>7.3 R#2.5@6:25 >@Fr0:40? km2-4,9-11>", sms
    pruefe_paritaet_mehrzeilig(tg, sms)
    assert tg.split("\n") == [
        "S5 km 0-12:", "UP 3.1>7.3", "R#2.5@6:25 >@Fr0:40? km2-4,9-11>",
    ], tg


def test_verschaerfung_up_token_eigene_zeile_orte_radar():
    """F001 (Orte-Radar): `UP a>b` steht als eigene Zeile vor dem ersten Ort-Block."""
    pos = {"Innsbruck": 1, "Lienz": 3}
    msg = replace(nachricht("regen_buendel", "de"), verschaerfung=(3.1, 7.3))
    tg, sms = _texte(msg, location_positions=pos)
    pruefe_paritaet_mehrzeilig(tg, sms)
    assert bloecke(tg) == [["UP 3.1>7.3", "1:R2.5@6:25@7:40"], ["3:TH now >@8:10 R2.5"]], tg


def _verschiebung(alt_h: int, neu_h: int, neu_min: int):
    alt = datetime(2026, 10, 29, alt_h, 0, tzinfo=timezone.utc).timestamp()
    neu = datetime(2026, 10, 29, neu_h, neu_min, tzinfo=timezone.utc).timestamp()
    ch = SimpleNamespace(metric="precip_heavy_onset_utc", old_value=alt, new_value=neu,
                         delta=neu - alt)
    return _to_onset_shift_event(ch, tz=TZ, km_from=8.0, km_to=14.0, segment_id="3",
                                 now_utc=JETZT, stage_number=3)


def test_zwei_beginn_verschiebungen_je_token_eigene_zeile():
    """F002: reiner Verschiebungs-Alarm mit ZWEI Verschiebungen -> je Token eine Zeile."""
    msg = AlertMessage(trip_short="GR20", stand_at="06:00", events=(),
                       onset_shift_events=(_verschiebung(13, 10, 30), _verschiebung(9, 11, 30)),
                       ampel=resolve_ampel(None))
    tg, sms = _texte(msg)
    assert sms == "S3 Seg 3: R11:30 2,5 h früher R12:30 2,5 h später", sms
    pruefe_paritaet_mehrzeilig(tg, sms)
    assert tg.split("\n") == ["S3 Seg 3:", "R11:30 2,5 h früher", "R12:30 2,5 h später"], tg


_ORTE = tuple(f"Ort{i}" for i in range(1, 21))
_POS = {o: i for i, o in enumerate(_ORTE, start=1)}


def _pruefe_ueberlauf_schlussblock(tg: str, sms: str) -> None:
    k = sms.rsplit(" ", 1)[1]
    assert k.startswith("+") and k[1:].isdigit(), sms
    pruefe_paritaet_mehrzeilig(tg, sms)
    assert tg.endswith("\n\n" + k) and not tg.endswith("\n\n\n" + k), tg
    assert bloecke(tg)[-1] == [k], tg
    assert all(len(b) == 1 for b in bloecke(tg)), tg


def test_orte_aenderungsalarm_ueberlauf_eigener_schlussblock():
    """F003 (Aenderung): 20 Orte -> `+k` als eigener Schlussblock, gleiche Kuerzung wie SMS."""
    evs = tuple(_gust(location_label=o, segment_id=None, stage_number=None) for o in _ORTE)
    msg = AlertMessage(trip_short=", ".join(_ORTE), stand_at="06:00", events=evs,
                       ampel=resolve_ampel(None))
    tg, sms = _texte(msg, location_positions=_POS)
    assert sms.endswith("7:+G72@Do15 13-18 +13"), sms
    _pruefe_ueberlauf_schlussblock(tg, sms)
    assert bloecke(tg)[:-1] == [[f"{i}:+G72@Do15 13-18"] for i in range(1, 8)], tg


def test_orte_radar_ueberlauf_eigener_schlussblock():
    """F003 (Radar): 20 Orte -> `+k` als eigener Schlussblock, gleiche Kuerzung wie SMS."""
    evs = tuple(_onset(location_label=o, segment_id=None) for o in _ORTE)
    msg = AlertMessage(trip_short=", ".join(_ORTE), stand_at="06:00", events=evs,
                       source=COMPARE_RADAR_SOURCE, ampel=resolve_ampel(None))
    tg, sms = _texte(msg, location_positions=_POS)
    assert sms.endswith("11:R2.5@6:25 +9"), sms
    _pruefe_ueberlauf_schlussblock(tg, sms)
    assert bloecke(tg)[:-1] == [[f"{i}:R2.5@6:25"] for i in range(1, 12)], tg
