"""TDD RED -- #3710 Scheibe A, AC-14: Staging-Validator ``kanal_validator.py --kontext
vergleich`` prueft das Orte-Telegram als Kopf-Nachricht + je Ort eine Nachricht.

SPEC: docs/specs/modules/telegram_orte_steckbrief.md (AC-14, Kern-Schicht-Teil; der
Live-Teil gegen die echt zugestellte Staging-Mitschrift laeuft in ``/e2e-verify``).

Pruefling als Unterprozess wie im Betrieb (Helfer aus ``test_3571``/``test_3574``).
Mitschrift-Dateien: eine JSONL-Zeile je zugestellter Nachricht (Format
``staging_mitschrift.py``), gueltig = die Nachrichtenliste des ECHTEN Versand-Einstiegs
(``compare_kanaltexte_rendern``), ungueltig = gezielte Verfaelschung (Ort fehlt, Kopf
fehlt, Wort "Vergleich") bzw. die statische Fixture des BISHERIGEN Einzelnachricht-Formats
(``tests/fixtures/telegram_orte_steckbrief/``, mit dem Code vor #3710 erzeugt). Kein
Mock()/patch().

CLI-Vertrag (unveraendert aus #3574, Semantik im Mitschrift-Modus neu)
---------------------------------------------------------------------
    kanal_validator.py --kanal telegram --kontext vergleich --konfig PFAD
                       --mitschrift PFAD --user-id U --seit ISO --lang de|en --orte PFAD

* Mitschrift-Modus: ALLE Telegram-Eintraege des Nutzers ab ``--seit`` bilden eine
  Zustellung (Kopf + Ortsnachrichten, in Reihenfolge); die Ort-Menge muss der
  Abo-Konfiguration (``location_ids`` + ``--orte``) entsprechen.
* Exit 0 bestanden; Exit != 0 bei fehlendem Ort, fehlendem Kopf, Wort "Vergleich"
  oder dem alten Einzelnachricht-Format.
"""
from __future__ import annotations

import json
from pathlib import Path

from tests.tdd._3710_steckbrief_helfer import nachrichten
from tests.tdd._telegram_orte_fixtures import ZEHN, preset
from tests.tdd.test_3571_kanal_validator import _mitschrift
from tests.tdd.test_3574_telegram_orte_validator import _pruefe_orte

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "telegram_orte_steckbrief"
NUTZER = "u-3710"
SEIT = "2026-12-02T08:00:00+00:00"


def _eintraege(texte: list[str], *, user_id: str = NUTZER) -> list[dict]:
    return [{"zeit": f"2026-12-02T08:00:{i + 1:02d}+00:00", "kanal": "telegram",
             "user_id": user_id, "empfaenger": "************123", "text": t}
            for i, t in enumerate(texte)]


def _lauf(tmp_path: Path, roh: dict, texte: list[str], *, extra_eintraege=()):
    m = _mitschrift(tmp_path / "m.jsonl", _eintraege(texte) + list(extra_eintraege))
    return _pruefe_orte(tmp_path / "lauf", roh, None,
                        extra=["--mitschrift", str(m), "--user-id", NUTZER, "--seit", SEIT])


def test_ac14_gueltige_mitschrift_kopf_und_je_ort_besteht(tmp_path):
    """AC-14: Given eine Mitschrift mit Kopf + je Ort einer Nachricht (echter Renderer)
    und einem fremden Nutzer dazwischen / Then Exit 0."""
    roh = preset(ZEHN)
    msgs = nachrichten(roh)
    assert len(msgs) == 4, "Vorbedingung: Kopf + 3 Orte"
    fremd = _eintraege(["<b>📍 Chamonix</b>\nWind 10 km/h"], user_id="u-fremd")
    lauf = _lauf(tmp_path, roh, msgs, extra_eintraege=fremd)
    assert lauf.code == 0, f"Exit {lauf.code}:\n{lauf.ausgabe}"


def test_ac14_fehlender_ort_faellt_durch(tmp_path):
    """AC-14: Given eine Ortsnachricht fehlt in der Mitschrift / Then Exit != 0."""
    roh = preset(ZEHN)
    msgs = nachrichten(roh)
    lauf = _lauf(tmp_path, roh, msgs[:2] + msgs[3:])
    assert lauf.code != 0, f"fehlender Ort muss durchfallen:\n{lauf.ausgabe}"


def test_ac14_fehlender_kopf_faellt_durch(tmp_path):
    """AC-14: Given die Kopf-Nachricht fehlt / Then Exit != 0."""
    roh = preset(ZEHN)
    msgs = nachrichten(roh)
    lauf = _lauf(tmp_path, roh, msgs[1:])
    assert lauf.code != 0, f"fehlender Kopf muss durchfallen:\n{lauf.ausgabe}"


def test_ac14_wort_vergleich_faellt_durch(tmp_path):
    """AC-14: Given die Kopf-Nachricht nennt "Ortsvergleich" / Then Exit != 0."""
    roh = preset(ZEHN)
    msgs = nachrichten(roh)
    kopf = msgs[0].replace("\n", " · Ortsvergleich\n", 1)
    assert kopf != msgs[0]
    lauf = _lauf(tmp_path, roh, [kopf] + msgs[1:])
    assert lauf.code != 0, f"'Vergleich' muss durchfallen:\n{lauf.ausgabe}"


def test_ac14_altes_einzelnachricht_format_faellt_durch(tmp_path):
    """AC-14: Given die Mitschrift traegt das BISHERIGE Format (eine einzige
    Klartext-Nachricht fuer alle Orte, statische Fixture) / Then Exit != 0 -- es
    fehlen Kopf-Nachricht und die Nachricht je Ort.

    RED heute: der Validator prueft die Einzelnachricht und besteht sie (Exit 0)."""
    roh = json.loads((FIXTURES / "konfig.json").read_text(encoding="utf-8"))
    orte = json.loads((FIXTURES / "orte.json").read_text(encoding="utf-8"))
    lauf = _pruefe_orte(tmp_path, roh, None, orte=orte, extra=[
        "--mitschrift", str(FIXTURES / "mitschrift_altformat.jsonl"),
        "--user-id", NUTZER, "--seit", SEIT])
    assert lauf.code != 0, f"altes Einzelnachricht-Format muss durchfallen:\n{lauf.ausgabe}"


def test_ac14_falsches_symbol_faellt_durch(tmp_path):
    """AC-3/AC-14 (#3710, "Symbol Label Wert"): Given eine Mitschrift, in der eine
    sichtbare Wertzeile das Symbol einer ANDEREN Groesse traegt / Then Exit != 0
    und die Meldung nennt die Zeile."""
    roh = preset(ZEHN)
    msgs = nachrichten(roh)
    falsch = msgs[1].replace("🌡️ Temp max", "☔ Temp max", 1)
    assert falsch != msgs[1], "Vorbedingung: Temperatur-Zeile mit Symbol"
    lauf = _lauf(tmp_path, roh, [msgs[0], falsch] + msgs[2:])
    assert lauf.code != 0, f"falsches Symbol muss durchfallen:\n{lauf.ausgabe}"
    assert "Symbol" in lauf.ausgabe and "Temp max" in lauf.ausgabe, lauf.ausgabe


def test_ac14_fehlendes_symbol_im_aufklappbaren_block_faellt_durch(tmp_path):
    """AC-3/AC-14 (#3710): Given eine aufklappbare Wertzeile OHNE Symbol / Then Exit != 0."""
    roh = preset(ZEHN)
    msgs = nachrichten(roh)
    block = msgs[1][msgs[1].index("<blockquote expandable>"):]
    assert "💧 Luftfeuchte" in block, "Vorbedingung: Luftfeuchte steht aufklappbar mit Symbol"
    ohne = msgs[1].replace("💧 Luftfeuchte", "Luftfeuchte", 1)
    lauf = _lauf(tmp_path, roh, [msgs[0], ohne] + msgs[2:])
    assert lauf.code != 0, f"fehlendes Symbol muss durchfallen:\n{lauf.ausgabe}"
    assert "Luftfeuchte" in lauf.ausgabe, lauf.ausgabe
