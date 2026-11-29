"""TDD RED — Sprachgerechter Klartext-Fuß der Trip-Briefing-Mail (Issue #3074).

Spec: docs/specs/modules/mail_fusszeile_sprache.md (AC-1 .. AC-6).

Fehler aus Nutzersicht: ein deutscher Nutzer bekommt am Ende seiner
Klartext-Mail „Generated: … UTC" und „Data: …" — englische Wörter, obwohl
ADR-0104 alle Nutzertexte über den Katalog in Nutzersprache verlangt.

KEINE Mocks: echte Renderer mit echten Domänenobjekten, echter Validator,
echter Test-Helper. Geprüft wird die gerenderte Ausgabe.

RED-Erwartung gegen den unveränderten Code:
  AC-1/2/3  — DE-Fuß lautet noch „Generated:"/„Data:" → AssertionError.
  AC-5      — Validator verlangt wörtlich „Generated:" → DE-Mail mit
              „Erstellt:" wird als „Footer fehlt" abgelehnt.
  AC-6      — gemeinsamer Zeilenfilter ``ist_erstellt_zeile`` fehlt → ImportError.
  Katalog   — Keys ``mail.fusszeile.erstellt``/``.daten`` fehlen → KeyError.
AC-4 (EN byte-gleich) belegen die bestehenden EN-Golden-Tests ohne Änderung;
hier zusätzlich als direkte Zusicherung, dass EN den alten Wortlaut behält.
"""
from __future__ import annotations

import importlib.util
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
HOOKS_DIR = REPO_ROOT / ".claude" / "hooks"
for _p in (str(REPO_ROOT), str(REPO_ROOT / "src"), str(HOOKS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

_ZEIT = r"\d{4}-\d\d-\d\d \d\d:\d\d UTC"


# --------------------------------------------------------------------------- #
# Echte Fixtures (Muster aus test_mail_origin_footer.py)
# --------------------------------------------------------------------------- #
def _seg_data():
    from app.models import (
        ForecastDataPoint, ForecastMeta, GPXPoint, NormalizedTimeseries,
        Provider, SegmentWeatherData, SegmentWeatherSummary, ThunderLevel,
        TripSegment,
    )
    seg = TripSegment(
        segment_id=1,
        start_point=GPXPoint(lat=42.13, lon=9.13, elevation_m=900.0),
        end_point=GPXPoint(lat=42.10, lon=9.18, elevation_m=1450.0),
        start_time=datetime(2026, 7, 11, 8, 0, tzinfo=timezone.utc),
        end_time=datetime(2026, 7, 11, 12, 0, tzinfo=timezone.utc),
        duration_hours=4.0, distance_km=14.5, ascent_m=820.0, descent_m=440.0,
    )
    meta = ForecastMeta(
        provider=Provider.OPENMETEO, model="demo", grid_res_km=1.3,
        run=datetime(2026, 7, 11, 0, 0, tzinfo=timezone.utc),
    )
    data = [
        ForecastDataPoint(
            ts=datetime(2026, 7, 11, h, 0, tzinfo=timezone.utc),
            t2m_c=15.0 + h * 0.3, wind10m_kmh=15.0, precip_1h_mm=0.2,
            cloud_total_pct=50, thunder_level=ThunderLevel.NONE,
        )
        for h in range(8, 14)
    ]
    agg = SegmentWeatherSummary(
        temp_min_c=14.0, temp_max_c=22.0, temp_avg_c=18.0,
        wind_max_kmh=22.0, gust_max_kmh=35.0, precip_sum_mm=0.8,
        cloud_avg_pct=50, humidity_avg_pct=55,
        thunder_level_max=ThunderLevel.NONE,
    )
    return SegmentWeatherData(
        segment=seg, timeseries=NormalizedTimeseries(meta=meta, data=data),
        aggregated=agg, fetched_at=datetime.now(timezone.utc), provider="demo",
    )


def _plain(lang: str) -> str:
    from app.metric_catalog import build_default_display_config
    from output.renderers.email.plain import render_plain

    return render_plain(
        segments=[_seg_data()], seg_tables=[[]],
        trip_name="Graveltour im Münsterland", report_type="morning",
        dc=build_default_display_config(), night_rows=[],
        thunder_forecast=None, changes=None,
        stage_name="Etappe 2", stage_stats={"distance_km": 14.5, "ascent_m": 820},
        multi_day_trend=None, compact_summary="Guter Tag.",
        tz=ZoneInfo("Europe/Berlin"), friendly_keys=set(), lang=lang,
    )


def _compact(lang: str, segments=None) -> str:
    from app.metric_catalog import build_default_display_config
    from output.renderers.email.compact import render_compact

    return render_compact(
        segments=[_seg_data()] if segments is None else segments,
        dc=build_default_display_config(),
        multi_day_trend=None, stability_result=None,
        tz=ZoneInfo("Europe/Berlin"), report_type="morning",
        trip_name="Graveltour im Münsterland", stage_name="Etappe 2",
        stage_stats={"distance_km": 14.5, "ascent_m": 820}, lang=lang,
    )


def _fuss(text: str) -> list[str]:
    """Zeilen nach der letzten Trennlinie (40 bzw. 60 Striche)."""
    zeilen = text.splitlines()
    idx = max(i for i, z in enumerate(zeilen) if re.fullmatch(r"-{40,}", z))
    return zeilen[idx + 1:]


def _assert_deutscher_fuss(text: str, mit_daten: bool = True) -> None:
    fuss = _fuss(text)
    assert re.fullmatch(f"Erstellt: {_ZEIT}", fuss[0]), (
        f"Erste Fußzeile muss 'Erstellt: <ts> UTC' sein, ist {fuss[0]!r}")
    if mit_daten:
        assert fuss[1] == "Daten: demo (demo)", (
            f"Zweite Fußzeile muss 'Daten: demo (demo)' sein, ist {fuss[1]!r}")
    for zeile in fuss:
        assert not zeile.startswith(("Generated:", "Data:")), (
            f"Englisches Fußwort in deutscher Mail: {zeile!r}")


# --------------------------------------------------------------------------- #
# AC-1 / AC-2 / AC-3 — deutscher Fuß
# --------------------------------------------------------------------------- #
class TestDeutscherFuss:
    def test_ac1_vollformat_de_fuss_deutsch(self):
        _assert_deutscher_fuss(_plain("de"))

    def test_ac2_kurzformat_de_fuss_deutsch_und_ascii(self):
        body = _compact("de")
        _assert_deutscher_fuss(body)
        assert body.isascii(), "Kurzformat-Body muss ASCII bleiben"

    def test_ac3_guard_pfad_de_fuss_deutsch(self):
        body = _compact("de", segments=[])
        _assert_deutscher_fuss(body, mit_daten=False)
        assert body.isascii()


# --------------------------------------------------------------------------- #
# AC-4 — Englisch unverändert
# --------------------------------------------------------------------------- #
class TestEnglischUnveraendert:
    @pytest.mark.parametrize("render", [_plain, _compact])
    def test_ac4_en_fuss_wie_bisher(self, render):
        fuss = _fuss(render("en"))
        assert re.fullmatch(f"Generated: {_ZEIT}", fuss[0]), fuss[0]
        assert fuss[1] == "Data: demo (demo)", fuss[1]

    def test_ac4_en_guard_fuss_wie_bisher(self):
        fuss = _fuss(_compact("en", segments=[]))
        assert re.fullmatch(f"Generated: {_ZEIT}", fuss[0]), fuss[0]


# --------------------------------------------------------------------------- #
# Katalog — Keys in beiden Sprachen, gleiche Platzhalter
# --------------------------------------------------------------------------- #
class TestKatalog:
    def test_fusszeilen_keys_de_en(self):
        from i18n import t

        assert t("mail.fusszeile.erstellt", "de", zeit="X") == "Erstellt: X"
        assert t("mail.fusszeile.erstellt", "en", zeit="X") == "Generated: X"
        assert t("mail.fusszeile.daten", "de", provider="P", modell="M") == "Daten: P (M)"
        assert t("mail.fusszeile.daten", "en", provider="P", modell="M") == "Data: P (M)"


# --------------------------------------------------------------------------- #
# AC-5 — Briefing-Validator erwartet den Fuß in der Mailsprache
# --------------------------------------------------------------------------- #
def _validator():
    spec = importlib.util.spec_from_file_location(
        "bmv3074", str(HOOKS_DIR / "briefing_mail_validator.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _footer_fehler(errors: list[str]) -> list[str]:
    return [e for e in errors if "Footer" in e]


class TestValidator:
    @pytest.mark.parametrize("lang", ["de", "en"])
    def test_ac5_echt_gerenderte_kurzmail_hat_keinen_footer_fehler(self, lang):
        errors = _validator()._check_compact_blocks(_compact(lang), lang)
        assert _footer_fehler(errors) == [], errors

    @pytest.mark.parametrize("lang", ["de", "en"])
    def test_ac5_mail_ohne_fuss_wird_abgelehnt(self, lang):
        body = _compact(lang)
        ohne_fuss = body[: body.rindex("-" * 40)]
        errors = _validator()._check_compact_blocks(ohne_fuss, lang)
        assert _footer_fehler(errors), f"Fehlender Fuß nicht gemeldet ({lang}): {errors}"

    def test_ac5_deutsche_mail_mit_englischem_fuss_wird_abgelehnt(self):
        """Gegenprobe: in der DE-Mail genügt das alte englische Wort nicht mehr."""
        body = _compact("en")
        errors = _validator()._check_compact_blocks(body, "de")
        assert any("Erstellt:" in e for e in _footer_fehler(errors)), errors


# --------------------------------------------------------------------------- #
# AC-6 — Test-Helper erkennt beide Präfixe
# --------------------------------------------------------------------------- #
class TestZeitstempelHelper:
    @pytest.mark.parametrize("praefix", ["Erstellt", "Generated"])
    def test_ac6_maske_ersetzt_zeit_und_erhaelt_praefix(self, praefix):
        from tests.helpers.mail_zeitstempel import hat_minutenstempel, ohne_minutenstempel

        text = f"x\n{praefix}: 2026-11-29 10:07 UTC\nData: demo"
        assert hat_minutenstempel(text)
        maskiert = ohne_minutenstempel(text)
        assert maskiert != text, "Maske lief leer"
        assert f"{praefix}: <zeitstempel>" in maskiert, maskiert

    def test_ac6_zeilenfilter_erkennt_beide_praefixe(self):
        from tests.helpers.mail_zeitstempel import ist_erstellt_zeile

        assert ist_erstellt_zeile("Erstellt: 2026-11-29 10:07 UTC")
        assert ist_erstellt_zeile("Generated: 2026-11-29 10:07 UTC")
        assert not ist_erstellt_zeile("Erstellt für Sie: heute")
        assert not ist_erstellt_zeile("Daten: demo (demo)")

    def test_ac6_zeilenfilter_entfernt_fuss_aus_echter_de_mail(self):
        from tests.helpers.mail_zeitstempel import ist_erstellt_zeile

        zeilen = [z for z in _compact("de").splitlines() if ist_erstellt_zeile(z)]
        assert len(zeilen) == 1, zeilen


# --------------------------------------------------------------------------- #
# Adversary-Runde 2 (F001/F002/F003) — Grenzen der Fuß-Erkennung
# --------------------------------------------------------------------------- #
_FUSS_WORT = {"de": ("Hinweis", "Erstellt"), "en": ("Note", "Generated")}


def _ohne_zeitstempel_zeile(body: str) -> str:
    """Echte Mail ohne die Zeitstempel-Fußzeile (Trennlinie bleibt)."""
    from tests.helpers.mail_zeitstempel import ist_erstellt_zeile

    zeilen = body.splitlines()
    rest = [z for z in zeilen if not ist_erstellt_zeile(z)]
    assert len(rest) == len(zeilen) - 1, "Fixture: genau eine Fußzeile erwartet"
    return "\n".join(rest)


class TestValidatorFussGrenzen:
    @pytest.mark.parametrize("lang", ["de", "en"])
    def test_f001_praefix_mitten_in_zeile_zaehlt_nicht_als_fuss(self, lang):
        """Das Präfix zählt nur am Zeilenanfang: steht es mitten im Fließtext,
        fehlt der Fuß weiterhin."""
        hinweis, wort = _FUSS_WORT[lang]
        body = _ohne_zeitstempel_zeile(_compact(lang))
        body += f"\n{hinweis}: {wort}: 2026-11-29 10:00 UTC"
        assert f"{wort}: " in body
        errors = _validator()._check_compact_blocks(body, lang)
        assert _footer_fehler(errors), f"Präfix mitten in Zeile als Fuß akzeptiert ({lang}): {errors}"

    @pytest.mark.parametrize("lang", ["de", "en"])
    def test_f002_fuss_ohne_trennlinie_wird_abgelehnt(self, lang):
        body = "\n".join(z for z in _compact(lang).splitlines()
                         if not re.fullmatch(r"-{4,}", z))
        assert "----" not in body
        errors = _validator()._check_compact_blocks(body, lang)
        assert _footer_fehler(errors), f"Fuß ohne Trennlinie akzeptiert ({lang}): {errors}"


class TestZeilenfilterGrenzen:
    @pytest.mark.parametrize("zeile", [
        "Erstellt: kein Zeitstempel",
        "Generated: 2026-11-29 10:07 UTC extra",
    ])
    def test_f003_nur_vollstaendige_fusszeile(self, zeile):
        from tests.helpers.mail_zeitstempel import ist_erstellt_zeile

        assert not ist_erstellt_zeile(zeile)
