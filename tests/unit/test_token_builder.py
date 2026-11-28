"""
Unit tests for src/output/tokens.py — TDD RED Phase β1.

Tests must FAIL with ModuleNotFoundError because src/output/tokens.py
does not yet exist. This file is the contract the implementation must satisfy.

SPEC: docs/specs/modules/output_token_builder.md v1.1
AUTHORITY: docs/reference/sms_format.md v2.0

Critical rules from spec:
- Token order is POSITIONAL §2: N D R PR W G TH: TH+: HR:TH: …
- NEVER 'T' as standalone token — only N (Nacht-Min) and D (Tag-Max).
- Risk-Priority gilt NUR fuer Truncation §6, NICHT fuer Render-Order.
- HR/TH-Fusion: paarweise, kein Space, nur FR-only.
- @hour-Pflicht fuer R, PR, W, G, TH, TH+, HR; Stunde 0-23 ohne fuehrende Null.
"""
from __future__ import annotations
from tests.helpers.ampel_allgemein import AMPEL_ALLGEMEIN

import pytest

# GREEN: src/output/tokens is now implemented.
from src.output.tokens import (
    DailyForecast,
    HourlyValue,
    MetricSpec,
    NormalizedForecast,
    TokenLine,
    build_token_line,
)

# Module-level toggle: when True, _build_default_line builds an EMPTY forecast
# and propagates the ValueError raised by build_token_line(). The
# `test_empty_forecast_raises` test enables this for one call.
_EMPTY_FORECAST = False


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _build_default_line(
    *,
    report_type: str = "evening",
    stage_name: str = "Stage1",
    profile: str = "standard",
):
    """
    Build a TokenLine using a synthetic forecast + config that is rich enough
    to exercise all unit tests in this file:

    - rain at 06h (0.2mm, threshold) and 16h (1.4mm, peak)
    - PR (probability of rain) at 11h (40%) and 17h (90%)
    - wind/gusts to satisfy ordering tests
    - thunder today at 16h MED, tomorrow at 14h HIGH
    - one metric with use_friendly_format=True + friendly_label='Niesel'
    - vigilance HR/TH paired (FR-only) so HR/TH-fusion is exercised
    - profile='wintersport' adds SN token + many wintersport tokens, ensuring
      the 80-char truncation budget triggers §6 priority order.
    """
    if _EMPTY_FORECAST:
        forecast = NormalizedForecast(days=())
        return build_token_line(
            forecast, [], report_type=report_type, stage_name=stage_name, ampel=AMPEL_ALLGEMEIN,
        )

    today = DailyForecast(
        temp_min_c=12.0,
        temp_max_c=24.0,
        rain_hourly=(HourlyValue(6, 0.2), HourlyValue(16, 1.4)),
        pop_hourly=(HourlyValue(11, 40.0), HourlyValue(17, 90.0)),
        wind_hourly=(HourlyValue(11, 18.0), HourlyValue(15, 28.0)),
        gust_hourly=(HourlyValue(11, 25.0), HourlyValue(15, 40.0)),
        thunder_hourly=(HourlyValue(16, 2),),
        snow_depth_cm=180.0,
        snow_new_24h_cm=25.0,
        snowfall_limit_m=1800.0,
        avalanche_level=3,
        wind_chill_c=-22.0,
    )
    tomorrow = DailyForecast(
        thunder_hourly=(HourlyValue(14, 3),),
    )
    # Wintersport profile drops fire/debug to keep render <=160 (so the
    # SN tokens survive). Standard profile keeps fire+debug to trigger §6
    # truncation and exercise the truncated=True flag.
    if profile == "wintersport":
        forecast = NormalizedForecast(
            days=(today, tomorrow),
            provider="meteofrance",
            country="",  # disable fire block
            vigilance_hr_level="M", vigilance_hr_hour=14,
            vigilance_th_level="H", vigilance_th_hour=17,
        )
    else:
        forecast = NormalizedForecast(
            days=(today, tomorrow),
            provider="meteofrance",
            country="FR",
            vigilance_hr_level="M", vigilance_hr_hour=14,
            vigilance_th_level="H", vigilance_th_hour=17,
            fire_zones_high=("208", "217", "226"),
            fire_zones_max=("209", "210"),
            fire_massifs=("3", "5", "9", "12", "24"),
            debug_provider="MET", debug_confidence="MED",
        )
    # Specs:
    # - PR is morning_enabled=False, so morning report drops PR.
    # - PR uses use_friendly_format=True with friendly_label='Niesel' so
    #   the friendly-label test passes (in evening report) and PR is dropped
    #   in morning.
    config = [
        MetricSpec(symbol="N", enabled=True),
        MetricSpec(symbol="D", enabled=True),
        MetricSpec(symbol="R", enabled=True, threshold=0.2),
        MetricSpec(symbol="PR", enabled=True, threshold=20.0,
                   morning_enabled=False, evening_enabled=True),
        MetricSpec(symbol="W", enabled=True, threshold=10.0),
        MetricSpec(symbol="G", enabled=True, threshold=20.0),
        MetricSpec(symbol="TH:", enabled=True, threshold=1.0),
        MetricSpec(symbol="TH+:", enabled=True, threshold=1.0),
        # Custom companion metric DRZ (drizzle) is rendered as the friendly
        # label 'Niesel' regardless of the underlying symbol. This exercises
        # the use_friendly_format path without colliding with positional
        # tokens.
        MetricSpec(symbol="DRZ", enabled=True,
                   use_friendly_format=True, friendly_label="Niesel"),
        # Wintersport metrics for the wintersport profile path.
        # #1435 E3b: Register-Kuerzel (SD/NS24+/SL) statt SN/SN24+/SFL.
        MetricSpec(symbol="SD", enabled=True),
        MetricSpec(symbol="NS24+", enabled=True),
        MetricSpec(symbol="SL", enabled=True),
        MetricSpec(symbol="AV", enabled=True),
        # Fix #1887 E6 Scheibe A (PO-Entscheid): 'WC' entfaellt ERSATZLOS
        # (verdoppelte nachweislich 'FK') -- kein MetricSpec mehr hier.
    ]
    return build_token_line(
        forecast, config, report_type=report_type, stage_name=stage_name, ampel=AMPEL_ALLGEMEIN,
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_build_token_line_returns_tokenline():
    """build_token_line() returns an instance of TokenLine."""
    line = _build_default_line()
    assert isinstance(line, TokenLine)


def test_token_order_positional_per_sms_format_v2():
    """
    sms_format.md §2 POSITIONAL: N D R PR W G TH: TH+: HR:TH: ...

    Risk-Priority (Thunder > Wind > Rain > Temp) gilt NUR fuer Truncation §6,
    NICHT fuer die Render-Reihenfolge.

    Even when TH=high and R=2mm (TH would dominate by risk), positional
    order keeps N before D, D before R, R before PR, PR before W, W before G,
    G before TH:, TH: before TH+:.
    """
    line = _build_default_line()
    rendered = line.render(160)

    # Find positions of single-letter / multi-letter tokens. Strip leading
    # "{stage_name}: " prefix to look at the token sequence only.
    body = rendered.split(" ", 1)[1]  # #3174: Praefix ohne ':' (Kuerzel tragen selbst ':')

    # Tokens we care about (each will appear as "N12", "D24", "R0.2@..", etc.
    # or as the null form "N-", "R-", ...). Find by symbol-prefix anchored
    # at a word boundary.
    import re
    expected_order = ["N", "D", "R", "PR", "W", "G", "TH:", "TH+:"]
    positions = []
    for sym in expected_order:
        # match symbol at word boundary, followed by digit, '-', or no space-char
        m = re.search(rf"(?:(?<=\s)|^)\s*{re.escape(sym)}(?=[\d\-LMHR])", body)
        assert m is not None, f"token {sym!r} not found in render: {rendered!r}"
        positions.append((sym, m.start()))

    # Positions must be strictly increasing (POSITIONAL).
    for i in range(1, len(positions)):
        assert positions[i][1] > positions[i - 1][1], (
            f"Token {positions[i][0]!r} appears before {positions[i - 1][0]!r} "
            f"— violates §2 POSITIONAL order. Render: {rendered!r}"
        )


def test_friendly_format_uses_friendly_label():
    """
    With use_friendly_format=True and a metric exposing friendly_label='Niesel',
    the rendered token must contain the friendly label.
    """
    line = _build_default_line()
    rendered = line.render(160)
    assert "Niesel" in rendered, (
        "Friendly label 'Niesel' missing — use_friendly_format not honoured."
    )


def test_threshold_peak_format():
    """
    sms_format.md §5: R-token with threshold 0.2mm hit at 06h, peak 1.4mm
    at 16h must render as 'R0.2@6(1.4@16)'. Hour without leading zero.
    Threshold == Max optimisation does NOT apply (different values + hours).
    """
    # Issue #2792 S1c-4b (E1, AC-19 e): Schwelle = Gelb der Ampel („allgemein":
    # Regen ab 1 mm) statt DEFAULTS 0,2 -- 0,2 @6 bleibt unerwaehnt, erste
    # Stunde ab Gelb = Spitze 1.4 @16 (Optimierung „Einsatz == Spitze").
    # Die Form „Einsatz(Spitze)" bei hoeherer Stufe bewacht
    # tests/tdd/test_profil_ampel_kette.py::test_spitzenwert_rot_schlaegt_orange_*.
    line = _build_default_line()
    rendered = line.render(160)
    assert " R1.4@16 " in rendered, (
        f"Threshold+Peak format wrong; expected 'R1.4@16' in {rendered!r}"
    )


def test_morning_filter_excludes_evening_only():
    """
    A token whose MetricConfig has morning_enabled=False must not appear
    in the rendered line for report_type='morning'.
    """
    line = _build_default_line(report_type="morning")
    rendered = line.render(160)
    # The token in question is configured by the helper; here we assert
    # its symbol prefix 'PR' (probability of rain) is absent in this build.
    import re
    assert not re.search(r"(?:(?<=\s)|^)PR[\d\-]", rendered), (
        f"Evening-only token leaked into morning render: {rendered!r}"
    )


def test_wintersport_profile_adds_snow_depth_token():
    """
    profile='wintersport' must inject the snow-depth token. Per §2 POSITIONAL,
    it appears in the wintersport block AFTER the forecast/risk blocks.

    #1435 E3b: das Kuerzel ist 'SD' (Register-Wert), nicht mehr 'SN' — 'SN'
    ist ausschliesslich die amtliche Schneewarnung.
    """
    line = _build_default_line(profile="wintersport")
    rendered = line.render(160)
    import re
    assert re.search(r"(?:(?<=\s)|^)SD\d", rendered), (
        f"Wintersport profile did not inject SD token: {rendered!r}"
    )
    assert not re.search(r"(?:(?<=\s)|^)SN\d", rendered), (
        f"#1435 E3b: Alt-Kuerzel 'SN' fuer Schneehoehe noch vorhanden: {rendered!r}"
    )


_WINTERSPORT_CONFIG = [
    MetricSpec(symbol="SD", enabled=True),
    MetricSpec(symbol="NS24+", enabled=True),
    MetricSpec(symbol="SL", enabled=True),
    MetricSpec(symbol="AV", enabled=True),
    # Fix #1887 E6 Scheibe A (PO-Entscheid): 'WC' entfaellt ERSATZLOS
    # (verdoppelte nachweislich 'FK') -- kein MetricSpec mehr hier.
]


def test_wintersport_never_shows_unknown_marker_on_gap():
    """Issue #1483 AC-4 (Isolation, PFLICHT): der Fix fuer die Temperatur-
    Kuerzel (N/K/D/FN/FK/FD) darf die Wintersport-Kuerzel NICHT beruehren.
    Ein fehlender Rohwert laesst das Wintersport-Kuerzel komplett
    verschwinden (kein Token, keine `-`-Nullform), ein vorhandener zeigt die
    Zahl. Seit #2799 S7a3a hat nur ``SD`` eine Null-Form ``SD-`` (Regel C:
    Wert vorhanden, Vorlage mit Schneehoehen-Grenze, Stufe gruen); unter
    „allgemein" (ohne Grenze) bleibt die Zahl. In BEIDEN Faellen darf trotz
    ``has_data_gap=True`` niemals `?` erscheinen.

    Direkter Aufruf von ``build_token_line()`` statt der SMS-Pipeline: die
    bestehenden Segment-Fixtures in ``test_sms_unknown_on_missing_data.py``
    populieren die Wintersport-Felder von ``DailyForecast`` gar nicht
    (empirisch verifiziert), waehrend dieser Test die betroffenen Felder
    direkt und praezise kontrolliert."""
    today_missing = DailyForecast(has_data_gap=True)
    line_missing = build_token_line(
        NormalizedForecast(days=(today_missing,)),
        _WINTERSPORT_CONFIG, report_type="evening", stage_name="E1", ampel=AMPEL_ALLGEMEIN,
    )
    rendered_missing = line_missing.render(300)
    for sym in ("SD", "NS24+", "SL", "AV"):
        assert f"{sym}?" not in rendered_missing, (
            f"Wintersport-Kuerzel `{sym}` darf bei fehlendem Rohwert nie "
            f"`?` zeigen (auch nicht bei Datenluecke).\n{rendered_missing!r}"
        )
        assert sym not in rendered_missing, (
            f"Wintersport-Kuerzel `{sym}` ohne Rohwert muss komplett "
            f"fehlen (bei fehlendem Wert keine `-`-Nullform; `SD-` nur bei "
            f"vorhandenem Wert unter Vorlage mit Grenze, #2799 S7a3a).\n"
            f"{rendered_missing!r}"
        )

    today_present = DailyForecast(
        has_data_gap=True, snow_depth_cm=180.0, snow_new_24h_cm=25.0,
        snowfall_limit_m=1800.0, avalanche_level=3, wind_chill_c=-22.0,
    )
    line_present = build_token_line(
        NormalizedForecast(days=(today_present,)),
        _WINTERSPORT_CONFIG, report_type="evening", stage_name="E1", ampel=AMPEL_ALLGEMEIN,
    )
    rendered_present = line_present.render(300)
    for sym in ("SD", "NS24+", "SL", "AV"):
        assert f"{sym}?" not in rendered_present, (
            f"Wintersport-Kuerzel `{sym}` darf bei vorhandenem Rohwert "
            f"nie `?` zeigen, auch nicht bei Datenluecke.\n"
            f"{rendered_present!r}"
        )
    assert "SD180" in rendered_present, f"Erwartet echten Wert SD180.\n{rendered_present!r}"


def test_render_max_length_truncates():
    """
    A TokenLine whose unbounded render is >160 chars must be cut to <=160
    and TokenLine.truncated must be True.
    """
    line = _build_default_line()
    rendered = line.render(160)
    assert len(rendered) <= 160
    assert line.truncated is True, (
        "TokenLine.truncated must be True after §6-Kuerzung."
    )


def test_render_truncation_priority():
    """
    sms_format.md §6 Kuerzung -- abgeloest durch #3047 Runde 7 (Spec-Nachtrag
    Runde 7, AC-23, PO-Entscheidung 2026-11-16): bei Ueberlaenge faellt die
    Liste von HINTEN weg; amtliche Bausteine (Vigilance VR/VT, Brandzonen)
    fallen zuletzt. Ohne Nutzerliste gilt die Standardfolge (POSITIONAL).
    Frueher: feste Prioritaet DBG -> Wintersport -> Fire -> Peaks -> PR -> D, N.
    """
    line = _build_default_line()
    rendered = line.render(80)  # very tight budget forces truncation
    assert len(rendered) <= 80
    # Amtliche Vigilance (VR:/VT:) bleibt stehen.
    assert "VR:M@14VT:H@17" in rendered, rendered
    # Listenanfang bleibt, Listenende (Gewitter morgen, Schnee) faellt.
    assert rendered.startswith("Stage1 N- D12/24 "), rendered
    import re
    assert "TH+:" not in rendered, rendered
    assert not re.search(r"(?:(?<=\s)|^)SD\d", rendered), (
        "Wintersport SD token (Listenende) survived tight truncation."
    )


def test_empty_forecast_raises():
    """build_token_line() with an empty NormalizedForecast must raise ValueError."""
    with pytest.raises(ValueError):
        build_token_line(
            NormalizedForecast(days=()),
            [],
            report_type="evening",
            stage_name="X", ampel=AMPEL_ALLGEMEIN,
        )


def test_determinism():
    """
    build_token_line() is deterministic: two calls with identical inputs
    yield bit-identical render() output.
    """
    line_a = _build_default_line()
    line_b = _build_default_line()
    assert line_a.render(160) == line_b.render(160)


def test_stage_name_umlauts_replaced():
    """
    sms_format.md §1/§3.1 SSOT: max 10 Chars hart.
    'Übergangsjoch' -> translate (Ü→Ue) -> 'Uebergangsjoch' (14)
                    -> truncate[:10] -> 'Uebergangs' (10).
    Reihenfolge translate->truncate stellt sicher, dass Resultat <=10 ist.
    """
    line = _build_default_line(stage_name="Übergangsjoch")
    rendered = line.render(160)
    assert rendered.startswith("Uebergangs "), (
        f"Stage-Name nicht korrekt sanitized; expected 'Uebergangs ' prefix in {rendered!r}"
    )


def test_stage_name_truncated_to_ten_chars():
    """
    sms_format.md §1/§3.1: Stage-Name max 10 Zeichen.
    'VeryLongStageName' (17 Zeichen, ASCII) -> 'VeryLongSt'.
    """
    line = _build_default_line(stage_name="VeryLongStageName")
    rendered = line.render(160)
    assert rendered.startswith("VeryLongSt "), (
        f"Stage-Name nicht auf 10 Zeichen gekuerzt; expected 'VeryLongSt ' prefix in {rendered!r}"
    )


# ---------------------------------------------------------------------------
# Issue #945: _sanitize_stage_name() edge cases (via _build_default_line).
# _sanitize_stage_name is not exported, so we exercise it through the public
# build path and inspect the rendered stage-name prefix (renderer adds " ", #3174).
# ---------------------------------------------------------------------------


def test_stage_name_without_km():
    """
    Name ohne 'km' → alter 10-Zeichen-Truncate-Pfad bleibt aktiv.
    'Alpenpass' (9 Zeichen) bleibt unverändert.
    """
    line = _build_default_line(stage_name="Alpenpass")
    rendered = line.render(160)
    assert rendered.startswith("Alpenpass "), (
        f"Name ohne km falsch behandelt; expected 'Alpenpass ' prefix in {rendered!r}"
    )


def test_stage_name_km_at_start():
    """
    Name der mit 'km' beginnt ('km0-11 Teilstueck') → kein Prefix,
    nur das km-Token wird bewahrt.
    """
    line = _build_default_line(stage_name="km0-11 Teilstueck")
    rendered = line.render(160)
    assert rendered.startswith("km0-11 "), (
        f"km-am-Anfang falsch behandelt; expected 'km0-11 ' prefix in {rendered!r}"
    )


def test_stage_name_multiple_km():
    """
    Mehrere 'km'-Vorkommen ('Weg km0-11 km15-20') → nur das erste km-Token
    (split()[0] nach dem ersten 'km') wird bewahrt, Prefix 'Weg' bleibt.
    """
    line = _build_default_line(stage_name="Weg km0-11 km15-20")
    rendered = line.render(160)
    assert rendered.startswith("Weg km0-11 "), (
        f"Mehrfach-km falsch behandelt; expected 'Weg km0-11 ' prefix in {rendered!r}"
    )


def test_stage_name_km_with_colon():
    """
    'Etappe km0-11:' → rstrip(':') entfernt den Doppelpunkt am km-Token-Ende,
    der Renderer setzt danach nur ein Leerzeichen (#3174: kein Doppelpunkt).
    """
    line = _build_default_line(stage_name="Etappe km0-11:")
    rendered = line.render(160)
    assert rendered.startswith("Etappe km0-11 "), (
        f"km-mit-Doppelpunkt falsch behandelt; expected 'Etappe km0-11 ' prefix in {rendered!r}"
    )
    # #3174: nach 'km0-11' folgt kein Doppelpunkt mehr, nur das Leerzeichen.
    assert "km0-11:" not in rendered, (
        f"Doppelter Doppelpunkt nach km-Token: {rendered!r}"
    )


def test_stage_name_km_space():
    """
    'Abschnitt km 5-10' — Leerzeichen nach 'km'. split()[0] nach dem
    gefundenen 'km' liefert nur 'km', der Bereich '5-10' geht verloren.
    Dokumentiert das aktuelle Verhalten: kein Crash, Prefix bleibt erhalten.
    """
    line = _build_default_line(stage_name="Abschnitt km 5-10")
    rendered = line.render(160)
    assert rendered.startswith("Abschnitt"), (
        f"km-mit-Leerzeichen crasht/verändert Prefix falsch: {rendered!r}"
    )
    assert rendered.startswith("Abschnitt km "), (
        f"km-Leerzeichen-Format: erwartet 'Abschnitt km ' prefix in {rendered!r}"
    )
