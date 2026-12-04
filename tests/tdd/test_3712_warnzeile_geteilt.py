"""#3712 Fix-Loop 2 (Adversary F007/F008): geteilte Warnzeile und Format-Beispiel.

SPEC: docs/specs/modules/feat_3712_trip_telegram_achtung.md (AC-12: Orte-Telegram
bleibt Zeichen fuer Zeichen wie bisher).

F007: Der Orte-Steckbrief baut seine Warnzeile seit #3712 ueber das geteilte
``telegram_blocks.warn_zeile``. Die erwarteten Zeilen sind aus dem Verhalten von
``origin/main`` hergeleitet (``comparison._telegram_warn_zeilen`` vor #3712:
``f"{emoji} <b>{esc(label)}</b>"`` plus `` · {esc(zeitraum)}`` nur bei
``valid_from`` UND ``valid_to``), einmalig gegen den alten Code ausgefuehrt und hier
woertlich festgeschrieben. Einstieg: der ECHTE Versand-Einstieg
``compare_kanaltexte_rendern``. Kein Mock()/patch().

F008: Das Format-Beispiel der Telegram-Spalte (``placements_view_service``) stammt
nur aus der ERSTEN Nachricht.
"""
from __future__ import annotations

import dataclasses
from datetime import datetime, timezone

import pytest

from output.renderers.telegram_blocks import warn_zeile
from tests.tdd._3710_steckbrief_helfer import nachrichten
from tests.tdd._telegram_orte_fixtures import ZEHN, preset, voll_result


def _zwei_warnungen():
    """Ort Lienz (Index 1): Gewitter orange MIT Zeitraum, Wind gelb OHNE Ende
    (``valid_to=None`` -> kein Zeitraum), Name mit ``&`` (Escaping)."""
    from services.official_alerts.models import OfficialAlert

    gewitter = OfficialAlert(
        source="geosphere", hazard="thunderstorm", level=3, label="Gewitter",
        valid_from=datetime(2026, 10, 29, 11, 0, tzinfo=timezone.utc),
        valid_to=datetime(2026, 10, 29, 19, 0, tzinfo=timezone.utc),
        region_label="Osttirol",
    )
    wind = OfficialAlert(
        source="geosphere", hazard="wind", level=2, label="Wind & Sturm",
        valid_from=datetime(2026, 10, 29, 11, 0, tzinfo=timezone.utc), valid_to=None,
        region_label="Osttirol",
    )
    result = voll_result()
    orte = list(result.locations)
    orte[1] = dataclasses.replace(orte[1], official_alerts=[wind, gewitter])
    return dataclasses.replace(result, locations=orte)


#: Warnzeilen der Lienz-Nachricht, wie ``origin/main`` (vor #3712) sie erzeugt.
ERWARTET = {
    "de": ["🟠 <b>Gewitter</b> · Do 29.10. · 12:00–20:00", "🟡 <b>Wind &amp; Sturm</b>"],
    "en": ["🟠 <b>Thunderstorm</b> · Thu 29 Oct · 12:00–20:00", "🟡 <b>Wind &amp; Sturm</b>"],
}


@pytest.mark.parametrize("lang", ["de", "en"])
def test_f007_orte_warnzeilen_zeichengleich_wie_bisher(lang):
    """AC-12 (F007): Given ein Orte-Vergleich, ein Ort mit zwei amtlichen Warnungen
    (eine mit valid_from/valid_to, eine ohne Ende) / When das Orte-Telegram erzeugt
    wird / Then stehen die Warnzeilen Zeichen fuer Zeichen wie bisher in der
    Ortsnachricht (Zeitraum nur bei vollstaendigem Zeitraum, kein haengendes " · ")."""
    msgs = nachrichten(preset(ZEHN), lang=lang, report_type="morning", result=_zwei_warnungen())
    lienz = msgs[2].split("\n")
    assert lienz[0] == "<b>📍 Lienz</b>", f"Vorbedingung: Lienz-Nachricht:\n{msgs[2]}"
    ist = [z for z in lienz if z.split(" ", 1)[-1].startswith("<b>") and z[:1] in "🟡🟠🔴"]
    assert ist == ERWARTET[lang], (
        f"Warnzeilen weichen vom bisherigen Stand ab:\nist  {ist!r}\nsoll {ERWARTET[lang]!r}")


def test_f007_warn_zeile_ohne_zusatz_ohne_haengenden_trenner():
    """F007: ``warn_zeile`` mit leerem Zusatz/Zeitraum endet mit dem fetten Ereignis,
    ohne " · "; mit Zeitraum genau ein Trenner; Nutzertext wird escaped."""
    assert warn_zeile("🟡", "Wind & Sturm", "") == "🟡 <b>Wind &amp; Sturm</b>"
    assert warn_zeile("🟡", "Wind") == "🟡 <b>Wind</b>"
    assert warn_zeile("🟠", "Gewitter", "", "Do 29.10.") == "🟠 <b>Gewitter</b> · Do 29.10."
    assert warn_zeile("🔴", "Sturm", "a<b") == "🔴 <b>Sturm</b> · a&lt;b"


def test_f008_format_beispiel_nur_aus_der_ersten_nachricht():
    """F008: Given zwei Nachrichten, jede mit "Auf einen Blick"-Block, die gewaehlte
    Groesse steht in Nachricht 1 und (mit anderem Wert) in Nachricht 2 bzw. nur in
    Nachricht 2 / Then stammt das Format-Beispiel nur aus Nachricht 1."""
    from app.metric_catalog import get_metric
    from services.placements_view_service import _telegram_kurzuebersicht

    metrik = get_metric("gust")
    vor = f"{metrik.symbol} {metrik.label('de')}"
    kopf = "<b>Auf einen Blick</b>"
    eins = f"<b>Trip</b>\n\n{kopf}\n🟠 {metrik.symbol} <b>{metrik.label('de')} 45 km/h</b>"
    zwei = f"{kopf}\n{vor} 99 km/h"
    out = _telegram_kurzuebersicht([eins, zwei], ["gust"], "de")
    assert out == {"gust": (f"🟠 {vor} 45 km/h", None)}, out

    leer = f"<b>Trip</b>\n\n{kopf}\n"
    assert _telegram_kurzuebersicht([leer, zwei], ["gust"], "de") == {}, (
        "Wert aus Nachricht 2 darf nicht als Format-Beispiel erscheinen")
