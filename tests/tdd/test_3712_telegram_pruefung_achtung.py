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

from output.renderers.trip_report import TripReportFormatter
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


# ---------------------------------------------------------------------------
# Fix-Loop 1 (Adversary F002/F003): Kopf des aufklappbaren Blocks, ruhige Lage
# ---------------------------------------------------------------------------

_BLOCK_KOPF_DE = "<blockquote expandable><b>Hinweise zu den Daten</b>"


def test_ac16_block_ueberschrift_in_fremder_sprache_ist_verstoss(tmp_path):
    """AC-16 (F002): Given Kontosprache de, die Ueberschrift des aufklappbaren Blocks
    steht aber englisch ("Notes on the data") / Then Exit ungleich 0."""
    data, bubbles = _gueltig()
    falsch = _ersetze_erste(bubbles, _BLOCK_KOPF_DE,
                            "<blockquote expandable><b>Notes on the data</b>")
    lauf = _lauf(tmp_path, data, falsch)
    assert lauf.code != 0, f"englische Block-Ueberschrift muss scheitern:\n{lauf.ausgabe}"


def test_ac16_fehlender_block_kopf_ist_verstoss(tmp_path):
    """AC-16 (F002): Given der aufklappbare Block ohne seine Ueberschrift
    "Hinweise zu den Daten" (Inhalt beginnt direkt) / Then Exit ungleich 0."""
    data, bubbles = _gueltig()
    i = bubbles[0].index(_BLOCK_KOPF_DE) + len(_BLOCK_KOPF_DE)
    assert bubbles[0][i] == "\n", f"Vorbedingung: Block-Kopf auf eigener Zeile:\n{bubbles[0]}"
    falsch = _ersetze_erste(bubbles, _BLOCK_KOPF_DE + "\n", "<blockquote expandable>")
    lauf = _lauf(tmp_path, data, falsch)
    assert lauf.code != 0, f"fehlender Block-Kopf muss scheitern:\n{lauf.ausgabe}"


def _ruhig() -> tuple[dict, list[str]]:
    """Mitschrift der ruhigen Lage (Fixture ``ruhig`` aus ``_3712_trip_fixture``):
    kein Wert ab gelb, keine Warnung -> "✅ nichts Auffälliges" statt Achtung."""
    from tests.tdd import _3712_trip_fixture as fx
    from tests.tdd.test_3099_sms_resolver import _trip

    data = _telegram_daten(TG_SIEBEN)
    trip = _trip({k: v for k, v in data.items() if k != "_lang"})
    bubbles = list(TripReportFormatter().format_email(
        fx.segmente("ruhig"), trip_name=fx.TRIP_NAME, report_type="morning",
        display_config=trip.display_config, stage_name=fx.STAGE_NAME, tz=fx.TZ, trip=trip,
        lang="de",
    ).telegram_bubbles)
    erste = bubbles[0].split("\n")
    assert RUHIG_DE in erste and "<b>Achtung</b>" not in erste, (
        f"Vorbedingung: ruhige Lage ohne Achtung-Block:\n{bubbles[0]}")
    assert not any(p in bubbles[0] for p in AMPELPUNKTE), f"Vorbedingung: kein Ampelpunkt:\n{bubbles[0]}"
    return data, bubbles


RUHIG_DE = "✅ nichts Auffälliges"


def test_ac16_ruhige_lage_gueltig_besteht(tmp_path):
    """AC-16 (F003): Given die Mitschrift einer ruhigen Lage ("✅ nichts Auffälliges",
    kein Achtung-Block) / Then Exit 0."""
    data, bubbles = _ruhig()
    _bestanden(_lauf(tmp_path, data, bubbles), "\n---\n".join(bubbles))


def test_ac16_ruhige_lage_ohne_nichts_auffaelliges_ist_verstoss(tmp_path):
    """AC-16 (F003): Given ruhige Lage, aber die Zeile "✅ nichts Auffälliges" fehlt
    (weder Achtung-Block noch Ruhe-Zeile) / Then Exit ungleich 0."""
    data, bubbles = _ruhig()
    lauf = _lauf(tmp_path, data, _ersetze_erste(bubbles, RUHIG_DE + "\n", ""))
    assert lauf.code != 0, f"fehlende Ruhe-Zeile muss scheitern:\n{lauf.ausgabe}"


# ---------------------------------------------------------------------------
# Fix-Loop 2 (Adversary F005/F006): Sprache der Achtung-Ueberschrift, erfundene Zeile
# ---------------------------------------------------------------------------


def test_ac16_achtung_ueberschrift_in_fremder_sprache_ist_verstoss(tmp_path):
    """AC-16 (F005): Given Kontosprache de, die Achtung-Ueberschrift steht aber
    englisch (Katalogwert ``telegram.kopf.achtung`` en, "Heads-up") / Then Exit
    ungleich 0."""
    from i18n import t

    data, bubbles = _gueltig()
    en = t("telegram.kopf.achtung", "en")
    assert en != "Achtung", f"Vorbedingung: EN-Katalogwert weicht ab: {en!r}"
    falsch = _ersetze_erste(bubbles, "<b>Achtung</b>\n", f"<b>{en}</b>\n")
    lauf = _lauf(tmp_path, data, falsch)
    assert lauf.code != 0, f"englische Achtung-Ueberschrift muss scheitern:\n{lauf.ausgabe}"


def test_ac16_erfundene_zusatzzeile_im_achtung_block_ist_verstoss(tmp_path):
    """AC-16 (F006): Given eine gueltige Mitschrift, in deren Achtung-Block ZUSAETZLICH
    eine erfundene Wertzeile (Ampelpunkt, anderer Wert) steht, die unter "Auf einen
    Blick" keine gleichlautende Zeile ab gelb hat / Then Exit ungleich 0. Alle echten
    Zeilen bleiben stehen -- nur die Pruefung "jede Achtung-Zeile hat ein Gegenstueck"
    kann das fangen."""
    data, bubbles = _gueltig()
    zeile = _achtung_wertzeilen(bubbles[0])[0]
    m = re.search(r"\d+", zeile.split("</b>")[0])
    assert m, f"Vorbedingung: Zahl im fetten Wert: {zeile!r}"
    erfunden = zeile[:m.start()] + str(int(m.group()) + 7) + zeile[m.end():]
    assert erfunden not in bubbles[0].split("\n")
    falsch = _ersetze_erste(bubbles, "<b>Achtung</b>\n", f"<b>Achtung</b>\n{erfunden}\n")
    lauf = _lauf(tmp_path, data, falsch)
    assert lauf.code != 0, f"erfundene Achtung-Zeile {erfunden!r} muss scheitern:\n{lauf.ausgabe}"


# ---------------------------------------------------------------------------
# Fix-Loop 3 (Adversary F009): amtliche Warnzeile im Achtung-Block
# ---------------------------------------------------------------------------


def _mit_warnung() -> tuple[dict, list[str]]:
    """Mitschrift des ECHTEN Renderers (Wetter wie ``_gueltig``) mit einer amtlichen
    Gewitterwarnung (Stufe 3, 12-18 Uhr) am Segment: der Achtung-Block traegt die
    Wertzeilen ab gelb UND dahinter die Warnzeile ``Punkt <b>Gewitter</b> · ...``."""
    import copy
    import dataclasses
    from datetime import datetime, timezone

    from services.official_alerts.models import OfficialAlert
    from tests.tdd._einstellung_auslieferung_fixtures import (
        DAY, MONTH, STAGE_NAME, TZ, YEAR, night_weather, segment,
    )
    from tests.tdd.test_3099_sms_resolver import _trip

    data = _telegram_daten(TG_SIEBEN)
    alarm = OfficialAlert(
        source="geosphere", hazard="thunderstorm", level=3, label="Gewitter",
        valid_from=datetime(YEAR, MONTH, DAY, 10, 0, tzinfo=timezone.utc),
        valid_to=datetime(YEAR, MONTH, DAY, 16, 0, tzinfo=timezone.utc),
        region_label="Osttirol",
    )
    seg = dataclasses.replace(segment(), official_alerts=[alarm])
    trip = _trip(copy.deepcopy({k: v for k, v in data.items() if k != "_lang"}))
    bubbles = list(TripReportFormatter().format_email(
        [seg], trip_name="Issue3573", report_type="morning", night_weather=night_weather(),
        display_config=trip.display_config, stage_name=STAGE_NAME, tz=TZ, trip=trip, lang="de",
    ).telegram_bubbles)
    erste = bubbles[0].split("\n")
    assert "<b>Achtung</b>" in erste, f"Vorbedingung: Achtung-Block:\n{bubbles[0]}"
    _achtung_wertzeilen(bubbles[0])  # Vorbedingung: Wertzeilen ab gelb im Block
    i = erste.index("<b>Achtung</b>")
    block = []
    for z in erste[i + 1:]:
        if not z.strip():
            break
        block.append(z)
    warn = [z for z in block if re.match(r"^(?:🟡|🟠|🔴) <b>Gewitter</b>", z)]
    assert warn, f"Vorbedingung: amtliche Warnzeile im Achtung-Block:\n{bubbles[0]}"
    return data, bubbles


def test_ac16_warnzeile_im_achtung_block_besteht(tmp_path):
    """AC-16 (F009): Given eine echt gerenderte Mitschrift, deren Achtung-Block die
    Wertzeilen ab gelb UND eine amtliche Warnzeile (``Punkt <b>Gewitter</b> · Zeitraum``)
    traegt / When die Staging-Pruefung laeuft / Then Exit 0 -- die Warnzeile ist keine
    Wertzeile und braucht kein Gegenstueck unter "Auf einen Blick"."""
    data, bubbles = _mit_warnung()
    _bestanden(_lauf(tmp_path, data, bubbles), "\n---\n".join(bubbles))
