"""TDD RED -- #3712 AC-16: Staging-Pruefung des Trip-Telegrams im neuen Format.

SPEC: docs/specs/modules/feat_3712_trip_telegram_achtung.md (AC-16)

Pruefling: ``.claude/hooks/kanal_validator.py --kanal telegram`` im Mitschrift-Modus
(wie in ``/e2e-verify`` gegen die echt zugestellte Staging-Mitschrift), als
Unterprozess. Die Mitschrift-Datei (JSONL, je Nachricht eine Zeile) entsteht aus dem
ECHTEN Renderer (``TripReportFormatter.format_email(...).telegram_bubbles``); die
verfaelschten Mitschriften entstehen durch gezielte Aenderung genau einer Zeile.
Konfiguration = das rohe Trip-JSON, das der Renderer bekam. Kein Mock()/patch().

Wetter (``_einstellung_auslieferung_fixtures.segment``): Boeen 45 (orange), Regen
2 mm (gelb), Regenwahrscheinlichkeit 60 % (orange), Gewitter mittel, Bewoelkung 70 %
(gelb) -- die erste Nachricht traegt also einen Achtung-Block.
"""
from __future__ import annotations

import re
from pathlib import Path

from tests.tdd.test_3571_kanal_validator import _bestanden, _mitschrift, _pruefe
from tests.tdd.test_3573_telegram_validator import TG_SIEBEN, _bubbles, _telegram_daten

AMPELPUNKTE = ("🟡", "🟠", "🔴")
SEIT = "2026-11-30T10:00:00+00:00"
NUTZER = "u-3712"


def _eintraege(bubbles: list[str]) -> list[dict]:
    return [{"zeit": f"2026-11-30T10:00:{n + 1:02d}+00:00", "kanal": "telegram",
             "user_id": NUTZER, "empfaenger": "*********123", "text": b}
            for n, b in enumerate(bubbles)]


def _lauf(tmp_path: Path, data: dict, bubbles: list[str]):
    m = _mitschrift(tmp_path / "mitschrift.jsonl", _eintraege(bubbles))
    return _pruefe(tmp_path, "telegram", data, None, lang="de",
                   extra=["--mitschrift", str(m), "--user-id", NUTZER, "--seit", SEIT])


def _gueltig() -> tuple[dict, list[str]]:
    data = _telegram_daten(TG_SIEBEN)
    bubbles = _bubbles(data, report_type="morning")
    erste = bubbles[0].split("\n")
    assert "<b>Auf einen Blick</b>" in erste, (
        f"Vorbedingung: neue erste Nachricht mit 'Auf einen Blick' (#3712):\n{bubbles[0]}")
    assert "<b>Achtung</b>" in erste, f"Vorbedingung: Achtung-Block:\n{bubbles[0]}"
    assert "<blockquote expandable><b>Hinweise zu den Daten</b>" in bubbles[0], (
        f"Vorbedingung: Datenhinweise aufklappbar:\n{bubbles[0]}")
    return data, bubbles


def _achtung_wertzeilen(erste: str) -> list[str]:
    zeilen = erste.split("\n")
    i = zeilen.index("<b>Achtung</b>")
    out = []
    for z in zeilen[i + 1:]:
        if not z.strip():
            break
        if any(z.startswith(p + " ") for p in AMPELPUNKTE) and not z.split(" ", 2)[1].startswith("<b>"):
            out.append(z)  # Wertzeile (Punkt Symbol ...), keine Warnzeile (Punkt <b>Ereignis</b>)
    assert out, f"Vorbedingung: Achtung-Wertzeilen:\n{erste}"
    return out


def _ersetze_erste(bubbles: list[str], alt: str, neu: str) -> list[str]:
    assert bubbles[0].count(alt) >= 1
    return [bubbles[0].replace(alt, neu, 1)] + bubbles[1:]


def test_ac16_gueltige_mitschrift_besteht(tmp_path):
    """AC-16: Given eine Mitschrift eines Trip-Briefings im neuen Format / When die
    Staging-Pruefung laeuft / Then Exit 0 (Uebersicht in der ersten Nachricht,
    Wertzeilen, Datenhinweise aufklappbar, Achtung genau die Zeilen ab gelb)."""
    data, bubbles = _gueltig()
    _bestanden(_lauf(tmp_path, data, bubbles), "\n---\n".join(bubbles))


def test_ac16_achtung_zeile_weicht_von_blick_zeile_ab_ist_verstoss(tmp_path):
    """AC-16: Given ein verfaelschter Wert NUR in der Achtung-Zeile (weicht von der
    Blick-Zeile ab) / Then endet die Pruefung mit Exit ungleich 0."""
    data, bubbles = _gueltig()
    zeile = _achtung_wertzeilen(bubbles[0])[0]
    m = re.search(r"\d+", zeile.split("</b>")[0])
    assert m, f"Vorbedingung: Zahl im fetten Wert: {zeile!r}"
    falsch = zeile[:m.start()] + str(int(m.group()) + 1) + zeile[m.end():]
    erste = bubbles[0].split("\n")
    i = erste.index(zeile)  # nur die Achtung-Zeile, die Blick-Zeile bleibt
    erste[i] = falsch
    lauf = _lauf(tmp_path, data, ["\n".join(erste)] + bubbles[1:])
    assert lauf.code != 0, f"verfaelschte Achtung-Zeile muss scheitern:\n{lauf.ausgabe}"


def test_ac16_fehlende_achtung_zeile_ist_verstoss(tmp_path):
    """AC-16: Given ein Wert ab gelb, dessen Achtung-Zeile fehlt / Then Exit ungleich 0
    (der Achtung-Block muss GENAU die Zeilen ab gelb enthalten)."""
    data, bubbles = _gueltig()
    zeile = _achtung_wertzeilen(bubbles[0])[-1]
    lauf = _lauf(tmp_path, data, _ersetze_erste(bubbles, zeile + "\n", ""))
    assert lauf.code != 0, f"fehlende Achtung-Zeile muss scheitern:\n{lauf.ausgabe}"


def test_ac16_fehlende_wertzeile_im_blick_ist_verstoss(tmp_path):
    """AC-16: Given eine gewaehlte Groesse ohne Wertzeile unter "Auf einen Blick" / Then
    Exit ungleich 0 (die Pruefung liest die Uebersicht in der ersten Nachricht)."""
    data, bubbles = _gueltig()
    erste = bubbles[0].split("\n")
    i = erste.index("<b>Auf einen Blick</b>")
    entfernt = erste[i + 1]
    assert entfernt.strip(), f"Vorbedingung: Wertzeile unter dem Blick-Kopf: {erste}"
    lauf = _lauf(tmp_path, data, ["\n".join(erste[:i + 1] + erste[i + 2:])] + bubbles[1:])
    assert lauf.code != 0, f"fehlende Blick-Zeile {entfernt!r} muss scheitern:\n{lauf.ausgabe}"
