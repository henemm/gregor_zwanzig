"""Ueberlauf-Ehrlichkeit der Compare-Kanal-Renderer (Issue #1270, Nachbesserung).

SPEC: docs/specs/modules/compare_channel_preview_dispatch.md (AC-3)

Fehlerklasse "luegende Ausgabe" (vgl. #1269): ein Vergleich, der Orte
stillschweigend weglaesst, behauptet Vollstaendigkeit, die er nicht hat.
Hauskonvention dagegen ist das SMS-Laengen-Budget mit ` +k`-Ueberlauf-Marker
(`src/output/renderers/alert/render.py:507-535`, ADR-0011:42): Kopf immer,
Inhalte solange, wie das Ergebnis INKL. des evtl. noetigen Markers ins Budget
passt, Rest sichtbar als ` +k`.

RED-Grund (vor dem Fix):
  * `render_compare_sms` bricht die Ortsschleife wortlos ab (comparison.py:350)
    -> kein ` +k`, Orte verschwinden unsichtbar.
  * `render_compare_telegram` schneidet hart auf 4096 (`text[:max_chars]`,
    comparison.py:317) -> Rest mitten im Wort, kein Hinweis auf den Verlust.

KEINE Mocks: echte, synthetische `ComparisonResult`-Objekte gehen direkt in die
echten Renderer (Muster: tests/tdd/test_compare_channel_render_neutrality.py).
"""
from __future__ import annotations

import re
from datetime import date, datetime

from app.models import ForecastDataPoint, ThunderLevel
from app.user import ComparisonResult, LocationResult, SavedLocation
from output.renderers.channel_layout import CHANNEL_LIMITS

TARGET_DATE = date(2026, 7, 8)
# #3172: die Orte-SMS hat 160 Zeichen wie die Trip-SMS.
from output.renderers.comparison import ORTE_SMS_MAX_ZEICHEN as SMS_LIMIT  # noqa: E402
TELEGRAM_LIMIT = CHANNEL_LIMITS["telegram"]["max_chars"]  # 4096

# ` +k Orte` am Textende, k = Anzahl weggelassener Orte. Der Wortzusatz
# "Orte" kam mit Issue #1362 Scheibe S5b (Adversary-Fund): seit die SMS auch
# einen METRIK-Ueberlauf je Ortsblock kennt (eigenes `+N` OHNE Wortzusatz,
# s. comparison.py:_sms_location_part), waeren zwei blanke `+k +N`-Zahlen ohne
# Wort nicht mehr unterscheidbar (welche Zahl zaehlt Orte, welche Groessen?).
_OVERFLOW_MARKER = re.compile(r" \+(\d+) Orte$")


def _loc(loc_id: str, name: str) -> SavedLocation:
    return SavedLocation(id=loc_id, name=name, lat=47.27, lon=11.39, elevation_m=1000)


def _dp(hour: int) -> ForecastDataPoint:
    return ForecastDataPoint(
        ts=datetime(TARGET_DATE.year, TARGET_DATE.month, TARGET_DATE.day, hour, 0),
        t2m_c=13.5,
        wind_chill_c=12.5,
        wind10m_kmh=8.0,
        gust_kmh=15.0,
        precip_1h_mm=0.0,
        cloud_total_pct=30,
        uv_index=4.0,
        thunder_level=ThunderLevel.NONE,
        pop_pct=10,
        visibility_m=9000,
    )


def _result(names: list[str], errors: set[str] | None = None) -> ComparisonResult:
    """`errors` = Namen der Orte, deren Abruf fehlgeschlagen ist (`error` gesetzt,
    keine Messwerte) — der reale Zustand nach einem Provider-Ausfall."""
    errors = errors or set()
    locations = [
        LocationResult(
            location=_loc(f"loc-{i}", name),
            score=50 + i,
            temp_max=None if name in errors else 12.5 + i,
            temp_min=None if name in errors else 5.5,
            wind_max=None if name in errors else 8.0,
            gust_max=None if name in errors else 15.0,
            cloud_avg=None if name in errors else 30,
            sunny_hours=None if name in errors else 5,
            # Issue #1362 Adversary-Korrektur: eine gewaehlte Groesse OHNE
            # Wert an diesem Ort erzeugt jetzt einen eigenen "ohne Wert"-
            # Hinweis (s. comparison.py `_telegram_no_data_notice`) -- diese
            # Datei testet Orts-/Zeichen-Ueberlauf, nicht Metrik-
            # Vollstaendigkeit, daher hier reale Werte statt der bisherigen
            # Default-Luecke (Schnee war nie gesetzt).
            snow_depth_cm=None if name in errors else 20.0,
            snow_new_cm=None if name in errors else 2.0,
            official_alerts=[],
            hourly_data=[] if name in errors else [_dp(9), _dp(12), _dp(15)],
            error="API-Fehler" if name in errors else None,
        )
        for i, name in enumerate(names)
    ]
    return ComparisonResult(
        locations=locations,
        time_window=(9, 16),
        target_date=TARGET_DATE,
        created_at=datetime(2026, 7, 8, 4, 0),
    )


# ---------------------------------------------------------------------------
# SMS
# ---------------------------------------------------------------------------


def _gezeigt(text: str) -> list[int]:
    """#3172 (PO 2026-11-19): die Orte-SMS nennt keine Namen -- gezeigt sind
    die Ortsnummern ``O{n}`` (Stelle in der Reihenfolge des Abos)."""
    from tests.helpers.orte_sms import orte_nummern

    return orte_nummern(text)


def test_sms_overflow_marks_omitted_locations_with_plus_k():
    """GIVEN so viele Orte, dass das SMS-Budget ueberlaeuft
    WHEN render_compare_sms rendert
    THEN endet der Text mit ' +k Orte', k == Anzahl NICHT dargestellter Orte,
    und len(text) <= Budget (#3172: 160 wie die Trip-SMS).

    RED: der Renderer bricht die Schleife wortlos ab (kein Marker)."""
    from output.renderers.comparison import render_compare_sms

    names = [f"Ortsname{i:02d}" for i in range(30)]
    text = render_compare_sms(_result(names))

    assert len(text) <= SMS_LIMIT, f"SMS-Budget verletzt: {len(text)} > {SMS_LIMIT}: {text!r}"
    match = _OVERFLOW_MARKER.search(text)
    assert match is not None, (
        "AC-3/#1269: Orte entfallen still — es fehlt der ' +k'-Ueberlauf-Marker "
        f"(Hauskonvention alert/render.py:507-535). Text: {text!r}"
    )
    shown = _gezeigt(text)
    assert int(match.group(1)) == len(names) - len(shown), (
        f"' +k' muss die weggelassenen Orte EXAKT zaehlen: k={match.group(1)}, "
        f"dargestellt={len(shown)}/{len(names)}. Text: {text!r}"
    )
    assert shown == list(range(1, len(shown) + 1)), "Orte entfallen vom Ende, Nummern bleiben"
    assert shown, "Mindestens ein Ort muss dargestellt sein"


def test_sms_without_overflow_has_no_marker():
    """GIVEN ein Ergebnis, bei dem alle Orte ins Budget passen
    WHEN render_compare_sms rendert
    THEN erscheint KEIN '+k'-Marker (kein Verlust => kein Hinweis)."""
    from output.renderers.comparison import render_compare_sms

    text = render_compare_sms(_result(["Ax", "Bx"]), enabled_metrics=["temp_max", "wind_max"])

    assert len(text) <= SMS_LIMIT
    assert _gezeigt(text) == [1, 2], text
    assert _OVERFLOW_MARKER.search(text) is None, (
        f"Kein Ort entfaellt — der '+k'-Marker darf nicht erscheinen: {text!r}"
    )


def test_sms_degenerate_single_long_name_still_shows_content():
    """#3172 (PO 2026-11-19): der Ortsname steht nicht mehr in der SMS -- auch
    ein extrem langer Name kostet kein Zeichen; der Ort erscheint als ``O1``
    mit Werten, nie als leere Nachricht."""
    from output.renderers.comparison import render_compare_sms

    long_name = "Sankt" + "Wolfgangimsalzkammergut" * 20
    text = render_compare_sms(_result([long_name]))

    assert len(text) <= SMS_LIMIT, f"SMS-Budget verletzt: {len(text)}"
    assert text.startswith("O1 D"), text
    assert "Wolfgang" not in text, text


def test_sms_degenerate_long_names_marks_remaining_locations():
    """#3172: lange Namen verdraengen keine Orte mehr -- alle drei Orte stehen
    als ``O1 O2 O3`` mit Werten, ohne ``+k Orte``."""
    from output.renderers.comparison import render_compare_sms

    names = ["A" + "berglandschaft" * 12, "Bozen", "Chur"]
    text = render_compare_sms(_result(names))

    assert len(text) <= SMS_LIMIT, f"SMS-Budget verletzt: {len(text)}"
    assert _gezeigt(text) == [1, 2, 3] and _OVERFLOW_MARKER.search(text) is None, text


def test_sms_error_locations_are_not_silently_dropped():
    """GIVEN 4 Orte, davon 2 mit `error` (alles passt ins Budget)
    WHEN render_compare_sms rendert
    THEN ist erkennbar, dass der Vergleich 4 Orte umfasst — die Fehler-Orte sind
    als ``O{n} n/a`` dargestellt ODER im ' +k'-Marker mitgezaehlt (#1269)."""
    from output.renderers.comparison import render_compare_sms

    names = [f"Ort{i:02d}" for i in range(4)]
    text = render_compare_sms(_result(names, errors={"Ort01", "Ort03"}))

    assert len(text) <= SMS_LIMIT, f"SMS-Budget verletzt: {len(text)}: {text!r}"
    match = _OVERFLOW_MARKER.search(text)
    omitted = int(match.group(1)) if match else 0
    shown = _gezeigt(text)
    assert len(shown) + omitted == len(names), (
        f"Die SMS behauptet einen Vergleich ueber {len(shown) + omitted} Orte, "
        f"tatsaechlich sind es {len(names)} (#1269). Text: {text!r}"
    )
    assert "O2 n/a" in text and "O4 n/a" in text, text


def test_sms_error_locations_count_toward_overflow_marker():
    """GIVEN 30 Orte (20 mit Werten, 10 mit `error`), Budget laeuft ueber
    WHEN render_compare_sms rendert
    THEN gilt: dargestellte Orte + k == 30 (nicht 20) — der Marker darf die
    Fehler-Orte nicht unterschlagen."""
    from output.renderers.comparison import render_compare_sms

    names = [f"Ort{i:02d}" for i in range(30)]
    errors = {f"Ort{i:02d}" for i in range(20, 30)}
    text = render_compare_sms(_result(names, errors=errors))

    assert len(text) <= SMS_LIMIT, f"SMS-Budget verletzt: {len(text)}: {text!r}"
    match = _OVERFLOW_MARKER.search(text)
    assert match is not None, f"Ueberlauf ohne ' +k'-Marker: {text!r}"
    shown = _gezeigt(text)
    assert len(shown) + int(match.group(1)) == len(names), (
        f"' +k' muss ALLE nicht dargestellten Orte zaehlen (auch Fehler-Orte): "
        f"dargestellt={len(shown)}, k={match.group(1)}, gesamt={len(names)}. "
        f"Text: {text!r}"
    )


def test_sms_all_locations_failed_is_honest():
    """GIVEN alle Orte haben `error`
    WHEN render_compare_sms rendert
    THEN steht jeder Ort als ``O{n} n/a`` -- kein Ort verschwindet still.

    #3172 (PO 2026-11-19, "jedes Zeichen ist kostbar"): der Sondertext
    "Orte: keine Daten" (#3122 B5) entfaellt; der Versand schickt bei lauter
    Orten ohne Daten ohnehin nichts (``no_weather``)."""
    from output.renderers.comparison import render_compare_sms

    names = [f"Ort{i:02d}" for i in range(3)]
    assert render_compare_sms(_result(names, errors=set(names))) == "O1 n/a O2 n/a O3 n/a"
    teil = render_compare_sms(_result(names, errors={names[1]}))
    assert len(teil) <= SMS_LIMIT, teil
    assert "O2 n/a" in teil and _gezeigt(teil) == [1, 2, 3], teil



# ---------------------------------------------------------------------------
# Telegram
# ---------------------------------------------------------------------------


def _telegram_over_limit_names() -> list[str]:
    """So viele Orte, dass der Telegram-Text sicher ueber 4096 Zeichen geht."""
    return [f"Telegramort{i:03d}" for i in range(150)]


def test_telegram_overflow_cuts_on_line_boundary_and_is_visible():
    """GIVEN Inhalt, der als EINE Nachricht ueber 4096 Zeichen laege (150 Orte)
    WHEN render_compare_telegram rendert
    THEN kommt jeder Ort an -- ADR-0133 (#3710) loest die Kuerzung ueber alle
    Orte ab: Kopf + je Ort eine Nachricht, jede im Telegram-Limit, kein
    Kuerzungs-Hinweis, kein Ort faellt still weg (#1269 bleibt erfuellt)."""
    from i18n import t
    from output.renderers.comparison import render_compare_telegram

    names = _telegram_over_limit_names()
    nachrichten = render_compare_telegram(_result(names))

    assert len(nachrichten) == 1 + len(names), "Kopf + je Ort eine Nachricht"
    assert [n.split("\n", 1)[0] for n in nachrichten[1:]] == [f"<b>📍 {x}</b>" for x in names]
    assert all(len(n) <= TELEGRAM_LIMIT for n in nachrichten[1:]), "Telegram-Budget je Ort"
    assert not any(t("vergleich.telegram.uebersprungen", "de", n=k) in n
                   for n in nachrichten for k in range(1, len(names))), "keine Kuerzung mehr"


def test_telegram_kept_lines_are_complete_lines():
    """GIVEN viele Orte
    WHEN render_compare_telegram rendert
    THEN ist jede Ort-Nachricht VOLLSTAENDIG -- zeichengleich mit dem Render
    ohne die uebrigen 140 Orte (die Menge der Orte schneidet nichts ab, keine
    halbe Datenzeile)."""
    from output.renderers.comparison import render_compare_telegram

    names = _telegram_over_limit_names()
    nachrichten = render_compare_telegram(_result(names))
    wenige = render_compare_telegram(_result(names[:10]))
    assert nachrichten[1:11] == wenige[1:], "Ort-Nachrichten haengen von der Ortszahl ab"


def test_telegram_without_overflow_has_no_truncation_notice():
    """GIVEN ein Ergebnis weit unter dem Budget
    WHEN render_compare_telegram rendert
    THEN erscheint kein Kuerzungs-Hinweis."""
    from output.renderers.comparison import render_compare_telegram

    text = "\n\n".join(render_compare_telegram(_result(["Innsbruck", "Bozen"])))  # ADR-0133

    assert "📍 Innsbruck" in text and "📍 Bozen" in text
    assert "gekürzt" not in text and "…" not in text, (
        f"Nichts entfaellt — kein Kuerzungs-Hinweis erlaubt: {text!r}"
    )
