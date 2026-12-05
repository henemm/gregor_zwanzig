"""#3706 Scheibe B: Aenderungs-/Radar-Alarm in der Telegram-Kurzform mit Zeilen.

SPEC: docs/specs/modules/feat_3706_telegram_kurzform_zeilen.md
(AC-3, AC-4, AC-8, AC-9, AC-10, AC-11)

Echter geteilter Versand-Baustein ``alert_channel_texts``: SMS = ``render_channel_texts(..).sms_body``,
Telegram-Kurzform = die Blase aus ``plan_telegram(style="kurzform")`` (so senden
Versand und Alarm-Vorschau). Nachrichten aus der deterministischen Alarm-Fixture
(``tests/helpers/alarm_fixture.py``), keine Mocks. AC-6/AC-14 decken die
bestehenden Alarm-Goldens ab.

RED: ``plan_telegram`` liefert in der Kurzform heute den einzeiligen SMS-Text.
"""
from __future__ import annotations

import pytest

from app.ampel import resolve_ampel
from output.renderers.alert.model import AlertMessage
from services.alert_channel_texts import TEST_PREFIX, plan_telegram, render_channel_texts
from services.notification_service import _AMTL_HINWEIS_SMS_SUFFIX
from tests.helpers.alarm_fixture import TZ, _gust, nachricht
from tests.helpers.kurzform_zeilen import bloecke, pruefe_paritaet_mehrzeilig, zeilen

pytestmark = pytest.mark.xfail(
    strict=True,
    reason="#3759: Scheibe B (Aenderungs-/Radar-Alarm) noch nicht geliefert (Spec feat_3706, Lieferschnitt)",
)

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
    assert zeilen(tg)[0] == "S3 Seg 3:" and all(" " not in z for z in zeilen(tg)[1:]), tg
