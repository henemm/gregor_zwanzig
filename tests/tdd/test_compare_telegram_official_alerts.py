"""Compare-Telegram: amtliche Warnungen gefiltert ab Kanal-Schwelle,
ausgeschrieben wie das Trip-Telegram, OHNE SMS-Kuerzel (#1332).

SPEC: docs/specs/modules/compare_official_alert_channels.md — AC-2
Ursprungs-Bug: `render_compare_telegram()` renderte `LocationResult.
official_alerts` UNGEFILTERT (auch gelb/gruen) ueber
`render_official_alerts_plain()` -- kein Sicherheits-Filter.

Issue #1461 S3b-2b (AC-17): der Vorgabewert ist seither die Startschwelle
"gering" statt des vormals festen `MIN_SMS_LEVEL` (orange) -- eine gelbe
Warnung (Stufe 2) zeigt jetzt ebenfalls einen ausgeschriebenen Warn-Block.
Der Stufenfilter wird wie in `test_telegram_official_alert_bubble.py:217`
AUS DEM GETEILTEN KATALOG abgeleitet (`min_official_level_for_threshold`),
nicht als Zahl wiederholt.

PO-Entscheidung (2026-07-23, final): Compare-Telegram sieht GENAU wie das
Trip-Telegram aus (ausgeschrieben, `render_official_alert_telegram()`),
KEIN SMS-Kuerzel (`!TH:H`) -- das bleibt exklusiv im SMS-Pfad.

Verhaltenstests -- KEINE Mocks. Echte `SavedLocation`/`LocationResult`/
`OfficialAlert`-Objekte, echter Renderer-Aufruf (`render_compare_telegram`).
"""
from __future__ import annotations

from datetime import date, datetime, timezone

from app.user import ComparisonResult, LocationResult, SavedLocation
from output.renderers.comparison import render_compare_telegram
from services.alert_urgency import min_official_level_for_threshold
from services.official_alerts.models import OfficialAlert

UTC = timezone.utc
_TARGET_DATE = date(2026, 7, 23)
WARN_FROM = datetime(2026, 7, 23, 14, 0, tzinfo=UTC)
WARN_TO = datetime(2026, 7, 23, 18, 0, tzinfo=UTC)


def _alert(hazard: str, level: int, *, label: str) -> OfficialAlert:
    return OfficialAlert(
        source="meteoalarm", hazard=hazard, level=level, label=label,
        valid_from=WARN_FROM, valid_to=WARN_TO, region_label="Region-Test",
    )


def _location(name: str) -> SavedLocation:
    return SavedLocation(
        id=name.lower(), name=name, lat=45.9, lon=6.87, elevation_m=1035,
    )


def _loc_result(
    name: str, *, alerts: list[OfficialAlert] | None = None,
) -> LocationResult:
    return LocationResult(
        location=_location(name),
        temp_max=18.0, wind_max=8.0,
        official_alerts=list(alerts or []),
    )


def _result(locations: list[LocationResult]) -> ComparisonResult:
    return ComparisonResult(
        locations=locations, time_window=(0, 23), target_date=_TARGET_DATE,
        created_at=datetime(2026, 7, 23, 6, 0),
    )


_LOCATION_NAMES = ("Aachen", "Berg", "Chur", "Dorf")


def _location_block(nachrichten: list[str], name: str) -> str:
    """Die Ort-Nachricht ``name`` des Orte-Telegrams (ADR-0134, #3710: Kopf +
    je Ort eine HTML-Nachricht, erste Zeile ``<b>📍 Name</b>``)."""
    treffer = [n for n in nachrichten[1:] if n.split("\n", 1)[0] == f"<b>📍 {name}</b>"]
    assert len(treffer) == 1, nachrichten
    return treffer[0]


#: Warnzeile der Ort-Nachricht: ``{Ampelpunkt} <b>{Name}</b> · {Zeitraum}``
#: (ohne Preset tragen Wertzeilen keinen Ampelpunkt).
_WARNZEILE = ("🟡 <b>", "🟠 <b>", "🔴 <b>")


def _warnzeilen(block: str) -> list[str]:
    return [z for z in block.split("\n") if z.startswith(_WARNZEILE)]


# ---------------------------------------------------------------------------
# AC-2 (bis #1461 S3b-2b: AC-17) — nur der Ort mit Stufe >= Startschwelle
# ("gering") zeigt einen ausgeschriebenen Warn-Block (wie das Trip-Telegram),
# NIE das SMS-Kuerzel; darunter bleibt der Ort stumm.
# ---------------------------------------------------------------------------
def test_only_location_at_or_above_threshold_shows_narrative_warn_block_no_sms_shortcode():
    threshold = min_official_level_for_threshold("LOW")
    ort_a = _loc_result(
        "Aachen", alerts=[_alert("thunderstorm", 4, label="Unwetter Gewitter")],
    )  # rot, weit ueber der Schwelle
    ort_b = _loc_result(
        "Berg", alerts=[_alert("rain", threshold, label="Starkregen")],
    )  # genau an der Startschwelle
    ort_c = _loc_result("Chur")  # keine Warnung
    ort_d = _loc_result(
        "Dorf", alerts=[_alert("fog", threshold - 1, label="Nebel")],
    )  # unter der Startschwelle

    text = render_compare_telegram(_result([ort_a, ort_b, ort_c, ort_d]))

    block_a = _location_block(text, "Aachen")
    block_b = _location_block(text, "Berg")
    block_c = _location_block(text, "Chur")
    block_d = _location_block(text, "Dorf")

    # ADR-0134 (#3710): Warnzeile mit Ampelpunkt der Stufe und fettem Namen
    # (statt "Warnstufe ROT" im Klartext-Block); Trip-Bausteine, Startschwelle.
    assert any(z.startswith("🔴 <b>Unwetter Gewitter</b>") for z in _warnzeilen(block_a)), (
        f"Roter Ort zeigt keine Warnzeile (roter Punkt, fetter Name): {text!r} "
        f"(Block: {block_a!r})"
    )
    assert "!TH" not in block_a and not any("!TH:H" in n for n in text), (
        f"Compare-Telegram darf KEIN SMS-Kuerzel zeigen (PO-Entscheidung "
        f"2026-07-23, Konsistenz mit Trip-Telegram): {text!r}"
    )
    assert "unbekannt" not in block_a, (
        f"Warn-Header darf kein irrefuehrendes 'unbekannt'-Scope-Segment "
        f"zeigen (#1332 F001, Ortsname steht bereits als Block-Ueberschrift): "
        f"{text!r} (Block: {block_a!r})"
    )
    assert any("<b>Starkregen</b>" in z for z in _warnzeilen(block_b)), (
        f"AC-17: eine Warnung GENAU an der Startschwelle ('gering', Stufe "
        f"{threshold}) muss seit #1461 S3b-2b eine Warnzeile zeigen -- vorher "
        f"war sie gefiltert: {text!r} (Block: {block_b!r})"
    )
    assert not _warnzeilen(block_c) and "⚠️" not in block_c, (
        f"Ort ohne Warnung darf keine Warnzeile zeigen: {text!r} (Block: {block_c!r})"
    )
    assert not _warnzeilen(block_d) and "Nebel" not in block_d and "⚠️" not in block_d, (
        f"Eine Warnung UNTER der Startschwelle (Stufe {threshold - 1}) darf "
        f"weiterhin keine Warnzeile zeigen: {text!r} (Block: {block_d!r})"
    )


# ---------------------------------------------------------------------------
# #3047 Konzept WV6 / ADR-0095 Kanal-Paritaet: bei E-Mail UND Telegram steht
# die amtliche Warnung ZUERST (vor den Metrik-Werten), bei SMS/Premium-SMS
# am Ende. Die Vergleichs-Mail hat das (F5); das Telegram desselben
# Vergleichs muss dieselbe Reihenfolge zeigen.
# ---------------------------------------------------------------------------
def test_wv6_warnung_steht_im_ortsblock_vor_den_werten():
    ort_a = _loc_result(
        "Aachen", alerts=[_alert("thunderstorm", 4, label="Unwetter Gewitter")],
    )
    ort_c = _loc_result("Chur")

    text = render_compare_telegram(_result([ort_a, ort_c]))

    zeilen = _location_block(text, "Aachen").split("\n")
    warn = next(i for i, z in enumerate(zeilen) if z in _warnzeilen("\n".join(zeilen)))
    werte = next(i for i, z in enumerate(zeilen) if "18" in z and z not in _warnzeilen(z))
    assert warn == 1 and warn < werte, (
        f"WV6: im Telegram-Ortsblock muss die Warnung direkt unter dem Ortsnamen "
        f"und vor den Werten stehen (wie in der Vergleichs-Mail): {zeilen!r}"
    )
    # Ort ohne Warnung: Werte stehen unveraendert direkt unter dem Namen.
    chur = _location_block(text, "Chur").split("\n")
    assert "18" in chur[1] and not _warnzeilen("\n".join(chur)), chur
