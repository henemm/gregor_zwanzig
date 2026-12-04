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

from services import compare_briefing_aufbau as aufbau
from services import placements_beispiel as pb
from tests.helpers.kurzform_zeilen import bloecke, pruefe_paritaet_mehrzeilig, zeilen
from tests.tdd.test_3172_orte_sms_token_zeile import (
    AC1_AUSWAHL, _beispiel_orte, _kontext, _ortsteile, _vergleich, _viele_orte,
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
