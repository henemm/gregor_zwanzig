"""Roh/Einfach der Alarm-Stundenzeilen je Kanal (Issue #1737, #3122, #3260 S2d).

Blattmodul: von Trip-Alarm (``notification_service``) und Orts-Alarm
(``alert_channel_texts``) gemeinsam genutzt (ADR-0124 Nr. 11, ADR-0127).
Importiert weder ``notification_service`` noch ``alert_channel_texts``.
Das Format kommt aus der Stelle ``email`` bzw. ``telegram`` der Tabelle
„Was steht wo" DES jeweiligen Trips bzw. Vergleichs -- nie aus einem
anderen Nutzer.
"""
from __future__ import annotations

import logging
from typing import Optional, Sequence

logger = logging.getLogger(__name__)

_KANAELE = ("email", "telegram")


def _alert_kanal_metriken(display_config, channel: str, report_type: str) -> list:
    """Issue #3122 (ADR-0124 Nr. 11): Roh/Einfach des Alarms je Kanal aus dem
    View-Model des Briefings -- keine eigene Kaskade. Jede Zeile der Tabelle
    (ohne gespeicherte Tabelle: aus der Grundauswahl, #3237) mit dem Format
    ihrer Stelle, auch wenn sie dort abgewaehlt ist (ob eine Metrik im Alarm
    erscheint, haengt nicht an der Tabelle)."""
    from output.renderers.email.helpers import channel_metric_configs
    from services.channel_list_resolver import ChannelRow, resolve_channel_lists

    view = resolve_channel_lists(display_config, "trip", report_type)
    zeilen = getattr(view, channel)
    if view.rows:
        zeilen = tuple(ChannelRow(r.metric_id, True, r.cell(channel).format, i)
                       for i, r in enumerate(view.rows))
    return channel_metric_configs(zeilen, display_config)


def _orte_kanal_metriken(display_config, *, enabled_reports, hourly_enabled) -> dict:
    """#3260 S2d: Orte -- EIN View-Model (``report_type=None`` wie
    ``resolve_compare_render_options``); je Zeile der Stelle ``email`` bzw.
    ``telegram`` (auch abgewaehlt) eine ``MetricConfig`` mit Zeilenformat."""
    from app.models import MetricConfig
    from output.renderers.email.helpers import mit_zeilen_format
    from services.channel_list_resolver import resolve_channel_lists

    view = resolve_channel_lists(
        display_config, "compare", None,
        enabled_reports=enabled_reports, hourly_enabled=hourly_enabled,
    )
    out: dict[str, list] = {}
    for channel in _KANAELE:
        out[channel] = [mit_zeilen_format(MetricConfig(metric_id=r.metric_id),
                                          r.cell(channel).format)
                        for r in view.rows if channel in dict(r.cells)]
    return out


def _kanal_mcs(display_config, surface, enabled_reports, hourly_enabled) -> dict:
    """Kanal -> MetricConfigs in Vorrangfolge (erster Eintrag je Spalte gilt)."""
    if surface == "compare":
        return _orte_kanal_metriken(display_config, enabled_reports=enabled_reports,
                                    hourly_enabled=hourly_enabled)
    return {ch: [mc for rt in ("morning", "evening")
                 for mc in _alert_kanal_metriken(display_config, ch, rt)]
            for ch in _KANAELE}


def _alert_format_modes(
    display_config, surface: str = "trip", *,
    enabled_reports: Optional[Sequence[str]] = None,
    hourly_enabled: Optional[bool] = None,
) -> dict[str, dict[str, str]]:
    """Issue #1737: Kanal -> {col_key: Anzeigemodus} aus der Anzeige-
    Konfiguration DES jeweiligen Trips (``surface="trip"``) bzw. Vergleichs
    (``surface="compare"``, #3260 S2d) -- dieselbe Aufloesung wie das Briefing
    (View-Model, #3122). Ohne Konfiguration leer (= ROH). Unbekannte
    Metrik-IDs bleiben roh (Log-Warnung)."""
    if display_config is None:
        return {}
    from app.metric_catalog import get_metric
    from output.renderers.email.helpers import _effective_format_mode

    out: dict[str, dict[str, str]] = {}
    unknown: list[str] = []
    for channel, mcs in _kanal_mcs(display_config, surface, enabled_reports,
                                   hourly_enabled).items():
        modes: dict[str, str] = {}
        for mc in mcs:
            try:
                col = get_metric(mc.metric_id).col_key
            except KeyError:
                unknown.append(mc.metric_id)
                continue
            modes.setdefault(col, _effective_format_mode(mc))
        out[channel] = modes
    if unknown:
        logger.warning(
            "_alert_format_modes: Metriken %s ohne Katalog-Eintrag -- ihre "
            "Stundenzeilen erscheinen ROH statt im Anzeigemodus (vgl. #1737)",
            sorted(set(unknown)),
        )
    return out
