"""Helfer der Tests zu #3900/#3901 (Orte-Ausblick: Tagesfenster, Modellende).

SPEC: docs/specs/modules/orte_ausblick_tagesfenster_vollstaendig.md

Weg wie im Betrieb: rohes Preset -> ``compare_wetter_laden`` (Fenster, Engine,
geteilter Abrufweg) -> echte Darstellungen. Das Wetter liefert ein Anbieter aus der
echten Registry; er gibt wie Open-Meteo nur die angefragten UTC-Tage zurück.
Kein Mock()/patch().
"""
from __future__ import annotations

import copy
import uuid
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from freezegun import freeze_time

from tests.tdd._3869_orte_telegram_helfer import _zellen, abo, breite, tabellen

ZIELTAG = date(2026, 12, 15)  # Dienstag
JETZT = "2026-12-15T05:00:00+00:00"
WIEN = ZoneInfo("Europe/Vienna")
GROESSEN = ["temperature", "precipitation", "gust", "sunshine", "thunder"]
WOCHENTAGE = {"Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"}


def ort(oid="ort-a", name="Nordheim", lat=51.99, lon=7.7, tz="Europe/Vienna"):
    from app.user import SavedLocation

    return SavedLocation(id=oid, name=name, lat=lat, lon=lon, elevation_m=60, timezone=tz)


def punkt(lokal: datetime, **extra):
    """Mildes Wetter zur Ortszeit ``lokal``; Punktzeit naive UTC wie im Anbieter."""
    from app.models import ForecastDataPoint, ThunderLevel

    werte = dict(
        ts=lokal.astimezone(timezone.utc).replace(tzinfo=None),
        t2m_c=8.0 + lokal.hour % 5, wind10m_kmh=10.0, gust_kmh=20.0, precip_1h_mm=0.5,
        pop_pct=30, cloud_total_pct=40, dni_wm2=400.0 if 9 <= lokal.hour <= 15 else 0.0,
        thunder_level=ThunderLevel.NONE, wmo_code=1,
    )
    werte.update(extra)
    return ForecastDataPoint(**werte)


class Wetter:
    """Anbieter mit fester Stundenreihe. ``je(lokal)`` liefert Abweichungen je
    Ortsstunde; geliefert werden wie bei Open-Meteo genau die angefragten UTC-Tage."""

    name = "openmeteo"

    def __init__(self, je=None, tz=WIEN):
        self.je, self.tz, self.fenster = je, tz, []

    def fetch_forecast(self, location, start=None, end=None,
                       enrich_ensemble=True, enrich_snow=True):
        from app.models import ForecastMeta, NormalizedTimeseries, Provider

        self.fenster.append((start, end))
        t = datetime(start.year, start.month, start.day, tzinfo=timezone.utc)
        daten = []
        while t.date() <= end.date():
            lokal = t.astimezone(self.tz)
            daten.append(punkt(lokal, **((self.je(lokal) if self.je else None) or {})))
            t += timedelta(hours=1)
        meta = ForecastMeta(provider=Provider.OPENMETEO, model="icon_d2", grid_res_km=2.0,
                            run=datetime(2026, 12, 15, tzinfo=timezone.utc))
        return NormalizedTimeseries(meta=meta, data=daten)


def anbieter_einhaengen(monkeypatch, anbieter, name="openmeteo"):
    """Hängt ``anbieter`` unter ``name`` in die echte Registry; der nutzerübergreifende
    Wetter-Zwischenspeicher beginnt leer, sonst käme die Reihe des vorigen Laufs."""
    import providers.base as registry
    from services.weather_cache import reset_shared_weather_cache_for_tests

    reset_shared_weather_cache_for_tests()
    monkeypatch.delenv("GZ_TEST_FIXTURE_DIR", raising=False)
    registry._ensure_providers_loaded()
    monkeypatch.setitem(registry._PROVIDER_FACTORIES, name, lambda: anbieter)
    return anbieter


def vergleich(von=6, bis=23, **extra) -> dict:
    """Roh-Abo mit Tagesfenster ``von``..``bis`` und den Ausblick-Größen."""
    return abo(GROESSEN, day_window_start_hour=von, day_window_end_hour=bis,
               official_alerts_enabled=False, **extra)


def wetterlauf(roh: dict, *, orte=None, jetzt=JETZT, zieltag=ZIELTAG, nutzer=None) -> dict:
    """Render-Kontext eines Nutzers (ohne Angabe: frischer Nutzer)."""
    from services.compare_briefing_aufbau import compare_wetter_laden

    with freeze_time(jetzt):
        return compare_wetter_laden(copy.deepcopy(roh), orte or [ort()], zieltag,
                                    nutzer or f"u-{uuid.uuid4().hex[:8]}")


def darstellungen(kontext: dict, *, jetzt=JETZT) -> dict[str, str]:
    """Die vier Darstellungen mit Orte-Ausblick, je als ein Text."""
    from services.compare_briefing_aufbau import (
        compare_email_rendern, compare_kanaltexte_rendern,
    )
    from services.report_config_resolver import resolve_compare_render_options

    kompakt_roh = copy.deepcopy(kontext["preset"])
    kompakt_roh["display_config"]["email_format"] = "compact"
    kompakt_kontext = {**kontext, "preset": kompakt_roh,
                       "opts": resolve_compare_render_options(kompakt_roh)}
    with freeze_time(jetzt):
        html, text = compare_email_rendern(kontext)
        leer, kompakt = compare_email_rendern(kompakt_kontext)
        telegram = compare_kanaltexte_rendern(kontext)[1]
    assert html and not leer, "Vorbedingung: ausführliche und Kompakt-Mail"
    return {"html": html, "klartext": text, "kompakt": kompakt, "telegram": "\n".join(telegram)}


def ausblick_telegram(kontext: dict, *, jetzt=JETZT) -> tuple[list[str], dict[str, list[str]]]:
    """(Tage der Kopfzeile, {Zeilenname: Werte je Tag}) des Telegram-Ausblicks."""
    alle = tabellen(darstellungen(kontext, jetzt=jetzt)["telegram"])
    tab = [t for t in alle if set(t[0].split()) <= WOCHENTAGE]
    assert len(tab) == 1, f"genau eine Ausblicktabelle erwartet: {alle}"
    kopf, enden, pos = tab[0][0], [], 0
    for tag in kopf.split():
        pos = kopf.index(tag, pos) + len(tag)
        enden.append(breite(kopf[:pos]))
    werte = {}
    for z in tab[0][1:]:
        zellen = _zellen(z, enden)
        werte[z.split()[0]] = [zellen[0].split()[-1]] + zellen[1:]
    return kopf.split(), werte
