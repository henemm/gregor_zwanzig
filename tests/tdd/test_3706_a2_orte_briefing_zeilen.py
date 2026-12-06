"""#3706 Scheibe A2: Orte-Briefing in der Telegram-Kurzform, je Ort ein Block.

SPEC: docs/specs/modules/feat_3706_telegram_kurzform_zeilen.md
(AC-2, AC-8 Ortskoepfe, AC-10, AC-12, AC-13 ``+k Orte``/``X?``)

Echter Versand-Baustein ``compare_kanaltexte_rendern`` (Kontext und Fixtures aus
``test_3172_orte_sms_token_zeile.py``), keine Mocks. AC-6/AC-14 (SMS- und
Langform-Goldens unveraendert) decken die bestehenden Tests ab.

RED: die Kurzform ist heute ``[sms]`` -- eine Zeile ohne Bloecke.
Spec der Scheibe: docs/specs/modules/feat_3758_orte_kurzform_zeilen.md (#3758).
"""
from __future__ import annotations

import re

from app.user import LocationResult
from output.renderers.comparison import render_compare_sms
from services import compare_briefing_aufbau as aufbau
from services import placements_beispiel as pb
from services.official_alerts.models import OfficialAlert
from tests.helpers.kurzform_zeilen import bloecke, pruefe_paritaet_mehrzeilig, zeilen
from tests.tdd.test_3172_orte_sms_token_zeile import (
    AC1_AUSWAHL, _beispiel_orte, _kontext, _ortsteile, _ts, _vergleich, _viele_orte,
)

KURZ = {"telegram_style": "kurzform"}


def _texte(kontext: dict, lang: str = "de") -> tuple[str, str]:
    sms, telegram = aufbau.compare_kanaltexte_rendern(kontext, lang=lang)
    assert len(telegram) == 1, "Kurzform bleibt EINE Telegram-Nachricht"
    return sms, telegram[0]


def test_ac2_ac10_je_ort_ein_block_und_normalisiert_gleich_sms():
    sms, tg = _texte(_kontext(pb.orte_ergebnis(_beispiel_orte(3)), KURZ))
    pruefe_paritaet_mehrzeilig(tg, sms)
    soll = [teil.split(" ") for teil in _ortsteile(sms)]
    assert len(soll) == 3, sms
    assert bloecke(tg) == soll, tg
    # AC-8: Ortskopf O{n} steht allein in der ersten Zeile seines Blocks.
    assert [b[0] for b in bloecke(tg)] == ["O1", "O2", "O3"], tg


def test_ac13_ueberlauf_plus_k_orte_und_x_je_eine_zeile():
    orte = _viele_orte(16, warnung_bei=15, ausfall_bei=2)
    sms, tg = _texte(_kontext(_vergleich(orte), {"active_metrics": AC1_AUSWAHL, **KURZ}))
    assert re.search(r" \+\d+ Orte X\?$", sms), f"Vorbedingung Ueberlauf: {sms}"
    pruefe_paritaet_mehrzeilig(tg, sms)
    assert zeilen(tg)[-1] == "X?", tg
    assert re.fullmatch(r"\+\d+ Orte", zeilen(tg)[-2]), tg


def test_ac12_deutsch_und_englisch_gleiche_bloecke():
    kontext = _kontext(pb.orte_ergebnis(_beispiel_orte(3)), KURZ)
    _, tg_de = _texte(kontext, "de")
    _, tg_en = _texte(kontext, "en")
    assert len(bloecke(tg_de)) == 3, tg_de
    assert tg_de == tg_en, (tg_de, tg_en)


def test_ac4_warnblock_je_token_eine_zeile():
    """#3758 AC-4: Ort mit amtlicher Warnung -- der ``!``-Warnblock steht als
    eigene Zeile(n) im Block seines Ortes, nie mit Nachbar-Token in einer Zeile."""
    orte = _viele_orte(3, warnung_bei=1)
    sms, tg = _texte(_kontext(_vergleich(orte), {"active_metrics": AC1_AUSWAHL, **KURZ}))
    assert "!" in sms, f"Vorbedingung Warnblock: {sms}"
    pruefe_paritaet_mehrzeilig(tg, sms)
    b = bloecke(tg)
    assert [blk[0] for blk in b] == ["O1", "O2", "O3"], tg
    warn = [z for z in b[1] if z.startswith("!")]
    assert len(warn) == 1, b[1]
    assert warn[0] in sms.split(" "), (warn[0], sms)


# ---------------------------------------------------------------------------
# Adversary-Findings F001-F004 (#3758): exakte Schlussblock-, n/a- und
# Degenerations-Struktur, Marker-Budget. Echte Renderer, keine Mocks.
# ---------------------------------------------------------------------------

def test_f001_ueberlauf_schlussblock_plus_k_orte_dann_x_in_einem_block():
    """Spec Z.76f: ``...\\n\\n+3 Orte\\nX?`` -- ``+k Orte`` und ``X?`` bilden
    gemeinsam den Schlussblock (keine Leerzeile zwischen beiden)."""
    orte = _viele_orte(16, warnung_bei=15, ausfall_bei=2)
    sms, tg = _texte(_kontext(_vergleich(orte), {"active_metrics": AC1_AUSWAHL, **KURZ}))
    k = re.search(r" \+(\d+) Orte X\?$", sms)
    assert k, f"Vorbedingung Ueberlauf: {sms}"
    pruefe_paritaet_mehrzeilig(tg, sms)
    assert tg.endswith(f"\n\n+{k.group(1)} Orte\nX?"), repr(tg)
    assert bloecke(tg)[-1] == [f"+{k.group(1)} Orte", "X?"], repr(tg)


def test_f001_ohne_ueberlauf_x_als_eigener_schlussblock():
    """Ohne Ueberlauf: ``...\\n\\nX?`` -- ``X?`` nicht an den letzten Ort geklebt."""
    orte = _viele_orte(3, ausfall_bei=1)
    sms, tg = _texte(_kontext(_vergleich(orte), {"active_metrics": AC1_AUSWAHL, **KURZ}))
    assert sms.endswith(" X?") and "Orte" not in sms, f"Vorbedingung: {sms}"
    pruefe_paritaet_mehrzeilig(tg, sms)
    assert tg.endswith("\n\nX?"), repr(tg)
    b = bloecke(tg)
    assert b[-1] == ["X?"], repr(tg)
    assert [blk[0] for blk in b[:-1]] == ["O1", "O2", "O3"], repr(tg)
    assert "X?" not in b[-2], repr(tg)


def test_f002_ort_ohne_daten_block_o_n_und_n_a():
    orte = _viele_orte(3)
    orte[1] = LocationResult(location=orte[1].location, error="Abruf gescheitert")
    sms, tg = _texte(_kontext(_vergleich(orte), {"active_metrics": AC1_AUSWAHL, **KURZ}))
    assert " O2 n/a " in sms, f"Vorbedingung: {sms}"
    pruefe_paritaet_mehrzeilig(tg, sms)
    assert bloecke(tg)[1] == ["O2", "n/a"], repr(tg)


def _warnort_vorne() -> list:
    """Drei Orte, O1 mit drei amtlichen Warnungen (langer Warnblock)."""
    orte = _viele_orte(3)
    orte[0].official_alerts = [
        OfficialAlert(source="meteoalarm", hazard=h, level=lv, label=lb,
                      valid_from=_ts(ab), valid_to=_ts(18), region_label="Nordfriesland")
        for h, lv, lb, ab in (("thunderstorm", 4, "Gewitter", 14), ("wind", 3, "Sturm", 10),
                              ("rain", 3, "Regen", 11))]
    return orte


def test_f003_degeneration_telegram_mehrzeilig_und_paritaet():
    """Schon der erste Ort (nur Warnblock) sprengt das Budget -> ``_sichtbar_gekuerzt``;
    Telegram positionsgleich abgeleitet: Ortskopf allein, Token je Zeile."""
    result = _vergleich(_warnort_vorne())
    sms = render_compare_sms(result, max_chars=31)
    tg = render_compare_sms(result, max_chars=31, telegram=True)
    assert sms == "O1 !TS:H@14 RA:M@11... +2 Orte", f"Vorbedingung Degeneration: {sms!r}"
    pruefe_paritaet_mehrzeilig(tg, sms)
    assert bloecke(tg) == [["O1", "!TS:H@14", "RA:M@11..."], ["+2 Orte"]], repr(tg)


def test_f004_x_marker_im_budget_sms_hoechstens_160():
    """Ohne Abzug von `` X?`` vom Budget wuerde diese SMS 161 Zeichen lang."""
    result = _vergleich(_viele_orte(3, ausfall_bei=0))
    sms = render_compare_sms(result)
    tg = render_compare_sms(result, telegram=True)
    assert sms.endswith(" X?"), sms
    assert len(sms) <= 160, (len(sms), sms)
    pruefe_paritaet_mehrzeilig(tg, sms)
