# doc-compliance-test
"""Doku-Konformitaet SMS-Befehlseingang (Issue #3653, AC-10).

Spec: docs/specs/modules/feat_3653_sms_eingang_oeffentlich.md

Seit #3652 nimmt Gregor Befehle auch per normaler SMS an der Dienstnummer an.
Die Entwickler-Doku muss diesen Ist-Stand beschreiben: ``sms_format.md`` §1a
nennt SMS nicht mehr „reinen Ausgangskanal“ und fuehrt SMS in der
Eingangstabelle mit „ja“; ``inbound_command_channels.md`` §9 ist kein
„(Future)“ mehr; ``oeffentliche_doku_3319.md`` traegt die Altaussage „normale
SMS nur empfangen“ nicht mehr; ``api_contract.md`` nennt die Antwortfelder
``sms.reply_used``/``sms.reply_limit``; ADR-0132 existiert und steht im Index.

Reiner Dateiinhalt-Check (bewusste Ausnahme der Test-Politik: Doku ist das Produkt).

    uv run pytest tests/test_3653_doku_sms_eingang.py -v
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SMS_FORMAT = ROOT / "docs" / "reference" / "sms_format.md"
API_CONTRACT = ROOT / "docs" / "reference" / "api_contract.md"
INBOUND = ROOT / "docs" / "specs" / "modules" / "inbound_command_channels.md"
DOKU_3319 = ROOT / "docs" / "specs" / "modules" / "oeffentliche_doku_3319.md"
ADR_DIR = ROOT / "docs" / "adr"


def _abschnitt_1a() -> str:
    text = SMS_FORMAT.read_text(encoding="utf-8")
    m = re.search(r"^### 1a\..*?(?=^#{2,3} )", text, flags=re.M | re.S)
    assert m, "sms_format.md: Abschnitt '### 1a.' fehlt"
    return m.group(0)


def test_sms_format_1a_nennt_sms_nicht_mehr_reinen_ausgangskanal():
    assert "reiner Ausgangskanal" not in _abschnitt_1a(), (
        "sms_format.md §1a sagt noch 'reiner Ausgangskanal' (seit #3652 falsch)"
    )


def test_sms_format_1a_tabelle_sms_hat_befehlseingang_ja():
    zeile = next(
        (z for z in _abschnitt_1a().splitlines() if re.match(r"^\|\s*SMS\s*\|", z)), None,
    )
    assert zeile, "sms_format.md §1a: Tabellenzeile '| SMS |' fehlt"
    spalten = [s.strip() for s in zeile.strip("|").split("|")]
    assert spalten[1].strip("*").lower() == "ja", (
        f"sms_format.md §1a: SMS-Befehlseingang soll 'ja' sein, Zeile: {zeile}"
    )


def test_inbound_command_channels_abschnitt_9_nicht_mehr_future():
    text = INBOUND.read_text(encoding="utf-8")
    assert "SMS-Channel (Future)" not in text, (
        "inbound_command_channels.md §9 heisst noch 'SMS-Channel (Future)'"
    )


def test_oeffentliche_doku_3319_ohne_altaussage_nur_empfangen():
    text = DOKU_3319.read_text(encoding="utf-8")
    assert not re.search(r"normale SMS nur empfangen", text, flags=re.I), (
        "oeffentliche_doku_3319.md enthaelt noch 'normale SMS nur empfangen'"
    )


def test_api_contract_nennt_sms_antwortfelder():
    text = API_CONTRACT.read_text(encoding="utf-8")
    for feld in ("sms.reply_used", "sms.reply_limit"):
        # nicht nur als Teil von premium_sms.reply_*
        assert re.search(rf"(?<!premium_){re.escape(feld)}", text), (
            f"api_contract.md nennt das Antwortfeld `{feld}` nicht"
        )


def test_adr_0132_existiert_und_steht_im_index():
    treffer = sorted(ADR_DIR.glob("0132-*.md"))
    assert treffer, "docs/adr/0132-*.md fehlt"
    index = (ADR_DIR / "README.md").read_text(encoding="utf-8")
    assert f"]({treffer[0].name})" in index, f"ADR-Index verlinkt {treffer[0].name} nicht"
