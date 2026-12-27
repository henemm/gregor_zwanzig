"""Config endpoint — exposes non-sensitive settings."""
from collections.abc import Mapping

from fastapi import APIRouter

router = APIRouter()

# Fields safe to expose (no secrets)
SAFE_FIELDS = {
    "latitude", "longitude", "location_name", "elevation_m",
    "provider", "report_type", "channel", "debug_level",
    "dry_run", "forecast_hours", "include_snow",
}


@router.get("/config")
def get_config():
    from app.config import Settings

    settings = Settings()
    full = settings.model_dump()
    return {k: v for k, v in full.items() if k in SAFE_FIELDS}


@router.get("/templates")
def get_templates() -> list[dict]:
    """Return all weather activity templates.

    Issue #2792 S1a: zusaetzlich ``ampel`` je Vorlage (Grenzen, Gewitter,
    ``alarm_ab``); die bisherigen Felder bleiben unveraendert.
    """
    import copy

    from app.ampel_templates import AMPEL_TEMPLATES
    from app.metric_catalog import get_all_templates
    return [{**t, "ampel": copy.deepcopy(AMPEL_TEMPLATES[t["id"]])} for t in get_all_templates()]


def sms_symbols_for(
    metric_id: str,
    mehrfach_symbole: Mapping[str, tuple[str, ...]],
    einzel_symbole: Mapping[str, str],
) -> list[str]:
    """Rangfolge der Editor-Marke: Mehrfach-Token vor Einzel-Symbol (Fix #1613 —
    `SMS_MULTI_SYMBOLS_BY_METRIC` deckt z.B. "thunder" bereits vollstaendig ab,
    ein zusaetzlicher Eintrag aus `SMS_SYMBOL_BY_METRIC` waere ein Duplikat).
    `":"` trennt nur eine Stufenangabe ab und gehoert nicht zum Kuerzel.

    Die beiden Tabellen kommen als Parameter statt aus dem Modulnamensraum,
    damit die RANGFOLGE an einem divergierenden Datenpunkt pruefbar ist: im
    echten Register faellt keine Groesse auseinander, eine Vertauschung der
    Zweige waere dort unbeobachtbar (Adversary-Fund F001 zu #2232). Zweiter
    Leser derselben Rangfolge -- mit eigener Tabelle, deshalb eigene Funktion --
    ist `metric_catalog.kurzform_kuerzel()`.
    """
    if metric_id in mehrfach_symbole:
        return [s.rstrip(":") for s in mehrfach_symbole[metric_id]]
    return [einzel_symbole[metric_id].rstrip(":")]


@router.get("/sms-symbols")
def get_sms_symbols():
    """Read-only Serialisierung der SMS-Kuerzel-Kataloge (Issue #1318 AC-9).

    Eigener Endpoint statt Erweiterung von `/metrics`: dessen Antwort ist ein
    `Record<Kategorie, Metrik[]>`, in das die 9 Gefahrenarten nur als
    Pseudo-Kategorie passten — sie wuerden dann von jedem Katalog-Konsumenten
    (autoAssign, allCatalogIds) als waehlbare Metriken missverstanden. Ein
    schreibgeschuetzter Endpoint schafft weniger Flaeche als dieser Umbau.
    Quelle bleibt allein das Backend: `hazard_symbols.py` (Gefahren) und
    `sms_trip.py` (Metriken) — das Frontend fuehrt keine zweite Liste.
    """
    from output.renderers.alert.official_alerts import _HAZARD_LABELS
    from output.renderers.sms_trip import (
        SMS_MULTI_SYMBOLS_BY_METRIC, SMS_SYMBOL_BY_METRIC,
    )
    from output.tokens.hazard_symbols import HAZARD_SMS_SYMBOLS

    def _symbols_for(metric_id: str) -> list[str]:
        return sms_symbols_for(
            metric_id, SMS_MULTI_SYMBOLS_BY_METRIC, SMS_SYMBOL_BY_METRIC,
        )

    all_metric_ids = list(SMS_SYMBOL_BY_METRIC.keys()) + [
        mid for mid in SMS_MULTI_SYMBOLS_BY_METRIC if mid not in SMS_SYMBOL_BY_METRIC
    ]

    return {
        "metrics": [
            {"metric_id": mid, "sms_symbols": _symbols_for(mid)}
            for mid in all_metric_ids
        ],
        "hazards": [
            {"hazard": h, "sms_symbol": sym, "label": _HAZARD_LABELS.get(h, h)}
            for h, sym in HAZARD_SMS_SYMBOLS.items()
        ],
    }


@router.get("/alert-metric-channel-keys")
def get_alert_metric_channel_keys():
    """Issue #1895 S3a (AC-30): Alarm-Zeile → Speicherschluessel von
    `alert_metric_channels`. Eigener Endpunkt, `/metrics` bleibt unveraendert
    (AC-34); einzige Quelle ist `alert_metric_channel_keys()`, nutzerunabhaengig."""
    from services.weather_change_detection import alert_metric_channel_keys

    return alert_metric_channel_keys()


@router.get("/metrics")
def get_metrics():
    from app.ampel import AMPEL_RELATIV
    from app.metric_catalog import (
        ABGELEITETE_GROESSEN, aggregation_label, aggregation_label_de,
        available_aggregations, get_all_metrics, reiter_wetter_eigenschaften,
    )
    metrics = get_all_metrics()
    # #4020 B2: Kind->Elter-Paare der Ableitung je Kind-Eintrag (Position = Ableitungsfolge).
    ableitung = {kind: (elter, rang) for rang, (kind, elter) in enumerate(ABGELEITETE_GROESSEN)}
    result = {}
    for m in metrics:
        cat = m.category
        if cat not in result:
            result[cat] = []
        result[cat].append({
            "id": m.id,
            "label": m.label_de,
            # Issue #2662: Anzeigenamen je Sprache; `label` bleibt deutsch
            # fuer bestehende Verbraucher.
            "label_de": m.label_de,
            "label_en": m.label_en,
            "alert_label": m.alert_label,
            "alert_label_en": m.alert_label_en,
            "unit": m.display_unit if m.display_unit else m.unit,
            # Issue #2946: Einheit der Ampel-Grenzwerte (Speicher-Einheit),
            # z. B. Sichtweite "m", waehrend `unit` die Anzeige-Einheit "km" ist.
            "threshold_unit": m.unit,
            # Issue #3947: Grenzen gelten relativ zur Hoehe (Trip: hoechste
            # Stelle, Orte: Ortshoehe), nicht ueber dem Meer.
            "threshold_relative": m.id in AMPEL_RELATIV,
            "category": m.category,
            "default_enabled": m.default_enabled,
            # Issue #1552: eigene Trip-Anlege-Vorbelegung, unabhaengig von
            # default_enabled (das Orte/Abonnements weiter versorgt).
            "trip_default_enabled": m.trip_default_rank is not None,
            # Issue #3047 N2: der Rang selbst (1 = zuerst, `null` = nicht im
            # Standard) -- der Editor ordnet einen Trip ohne `metrics` danach,
            # dieselbe Folge wie `DEFAULT_TRIP_METRIC_IDS` der Mail.
            "trip_default_rank": m.trip_default_rank,
            "has_friendly_format": m.has_friendly_format,
            # Issue #435: Format-Modi pro Metrik (raw/scale/simplified/symbol)
            "format_modes": list(m.format_modes),
            "default_format_mode": m.default_format_mode,
            "col_label": m.col_label,
            # Issue #914 Slice 1: Alert-Render-Stammdaten
            "sms_code": m.sms_code,
            "decimals": m.decimals,
            "cmp": m.cmp,
            # #1435 E1a: Aenderungsraten-Alarm der Groesse (keine Auswertung),
            # `null` wenn die Groesse keinen kennt.
            "change_alert_metric": m.change_alert_metric,
            # Issue #1357: tatsaechlich berechenbare Tagesauswertungen dieser
            # Groesse. Nur wo es mehr als eine gibt, zeigt der Editor eine
            # Auswahl — der Katalog bleibt die einzige Quelle dafuer.
            # #1435 E1a: `alert_metric` = absolute Alarm-Identitaet DIESER
            # Auswertung (`null` wenn keine). Bewusst ohne den
            # change_alert_metric-Rueckfall aus `alert_metric_for()` -- der gehoert
            # zur Groesse, nicht zu einer einzelnen Auswertung, und steht als
            # eigenes Feld daneben.
            "aggregations": [
                {
                    "id": a,
                    "label": aggregation_label_de(a),
                    "label_en": aggregation_label(a, "en"),
                    "alert_metric": m.alert_metrics.get(a),
                }
                for a in available_aggregations(m.id)
            ],
            # Issue #2794 S3a (AC-27): group, alertable, is_precursor,
            # allowed_sides, display_only fuer den Reiter Wetter; #2955: rang.
            **reiter_wetter_eigenschaften(m),
            # Issue #4020 B2: Elter-ID und Position in ABGELEITETE_GROESSEN,
            # `null` bei allen Metriken, die nicht abgeleitet werden.
            "abgeleitet_von": ableitung.get(m.id, (None, None))[0],
            "ableitung_rang": ableitung.get(m.id, (None, None))[1],
        })
    return result
