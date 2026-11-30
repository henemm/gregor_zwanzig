"""Kind-neutraler Handversand ``POST /api/briefings/{entity_id}/send`` (#2280).

Spec: docs/specs/modules/feat_2280_handversand_endpoint.md (AC-1..3, AC-9,
AC-10, AC-13)

Router ohne Prefix (wie ``preview.py``): der Go-Dispatcher reicht
``/api/briefings/{id}/send?kind=...&user_id=...`` durch. ``send_briefing`` ist
der EINE Helfer, den auch die Alt-Routen in ``scheduler.py`` rufen — die
Fehlerabbildung gibt es nur hier, ausschliesslich ueber ``send_outcomes``.
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

from app.loader import InvalidUserIdError
from i18n import resolve_user_lang, t
from services.scheduler_dispatch_service import send_compare_preset
from services.send_outcomes import SEND_OUTCOMES, InvalidPresetError, error_body

router = APIRouter(tags=["briefings"])
logger = logging.getLogger("briefings_send")

_KINDS = ("route", "vergleich")


def _error(code: str, user_id: str, **values: str) -> JSONResponse:
    """Fehlerantwort in der Sprache des angemeldeten Nutzers (#2671)."""
    status, body = error_body(code, lang=resolve_user_lang(user_id), **values)
    kopf = None
    if code == KONTINGENT:
        from services.forecast_budget import sekunden_bis_utc_mitternacht
        kopf = {"Retry-After": str(sekunden_bis_utc_mitternacht())}
    return JSONResponse(status_code=status, content=body, headers=kopf)


#: Issue #2961 (ADR-0117 Nachtrag): Handversand am erschoepften user_manual.
KONTINGENT = "kontingent_erschoepft"


def _vergleich_schaetzung(entity_id: str, user_id: str) -> int:
    """Obergrenze der Einheiten eines Ortsvergleich-Versands (Orte des Presets)."""
    from app.loader import load_compare_presets
    from services.manuelles_kontingent import schaetzung_vergleich

    try:
        presets = load_compare_presets(user_id=user_id)
    except Exception:  # noqa: BLE001 -- der Versand meldet den Fehler selbst
        presets = []
    preset = next((p for p in presets if p.id == entity_id), None)
    return schaetzung_vergleich(len(getattr(preset, "location_ids", None) or []))


def _send_trip(entity_id: str, user_id: str, report_type: str, channel: str | None = None):
    from app.config import Settings
    from app.loader import load_all_trips
    from services.trip_report_scheduler import TripReportSchedulerService

    trip = next((t for t in load_all_trips(user_id=user_id) if t.id == entity_id), None)
    if trip is None:
        return _error("not_found", user_id, entity_id=entity_id)
    if not trip.stages:
        return _error("no_stage", user_id, report_type=report_type)
    # Issue #3440 (AC-9): das E-Mail-Gate gilt nur, wenn E-Mail im Spiel ist.
    if channel in (None, "email") and not Settings().with_user_profile(user_id).can_send_email():
        return _error("smtp_not_configured", user_id)
    from services.forecast_budget import manueller_abruf
    from services.manuelles_kontingent import schaetzung_trip

    gesendet: list[str] = []
    try:
        # Issue #2961 (ADR-0117 Nachtrag): Handversand bucht user_manual.
        with manueller_abruf(user_id, schaetzung_trip(trip)) as kontingent:
            outcome = TripReportSchedulerService(user_id=user_id).send_test_report_outcome(
                trip, report_type, restrict_to_channel=channel, sent_channels_sink=gesendet,
            )
    except ValueError:
        return _error("invalid_report_type", user_id, report_type=report_type)
    if kontingent.abgelehnt:
        outcome = KONTINGENT
    if outcome in SEND_OUTCOMES:
        return _error(outcome, user_id, report_type=report_type)
    return {
        "status": "ok" if outcome == "sent" else outcome,
        "kind": "route", "id": entity_id, "sent": outcome == "sent",
        "report_type": report_type, "sent_channels": gesendet,
    }


def _send_vergleich(entity_id: str, user_id: str, channel: str | None = None):
    from services.forecast_budget import manueller_abruf

    try:
        # Issue #2961 (ADR-0117 Nachtrag): Handversand bucht user_manual.
        with manueller_abruf(user_id, _vergleich_schaetzung(entity_id, user_id)):
            result = send_compare_preset(user_id, entity_id, restrict_to_channel=channel)
    except InvalidUserIdError:
        # #2163 S2: VOR InvalidPresetError/ValueError (beide erben von
        # ValueError) -- sonst "invalid_preset" mit gespiegelter Kennung.
        return _error("not_found", user_id, entity_id=entity_id)
    except KeyError:
        return _error("not_found", user_id, entity_id=entity_id)
    except InvalidPresetError as e:
        # Issue #2672: der Grund in der Sprache des Nutzers (Katalogschluessel).
        return _error("invalid_preset", user_id, reason=e.reason_text(resolve_user_lang(user_id)))
    except ValueError as e:
        # #2961: Ausnahmetext nur ins Log, nach aussen Katalogtext.
        logger.warning("Handversand Vergleich %s: %s", entity_id, e)  # i18n-log
        return _error("invalid_preset", user_id,
                      reason=t("api.fehler.unbekannt", resolve_user_lang(user_id)))
    outcome = result.get("status")
    if outcome in SEND_OUTCOMES:
        return _error(outcome, user_id)
    fehlende = result.get("fehlende_orte")
    return {
        "status": outcome, "kind": "vergleich", "id": entity_id, "sent": outcome == "ok",
        "sent_channels": result.get("sent_channels", []),
        # Issue #3260: Teilerfolg -- gescheiterte Kanaele (z. B. Mail) melden.
        **({"failed_channels": result["failed_channels"]} if result.get("failed_channels") else {}),
        **({"fehlende_orte": fehlende} if fehlende else {}),
    }


def _email_unbestaetigt(user_id: str) -> bool:
    """ADR-0092: Testmail nur an eine bestaetigte Profiladresse (#3440 AC-5)."""
    from app.config import Settings

    return not Settings().with_user_profile(user_id).email_verified_at


def send_briefing(kind: str, entity_id: str, user_id: str, report_type: str,
                  channel: str | None = None):
    """Handversand je ``kind``; Fehler als ``{"detail", "code"}`` (4xx/5xx).
    Jede unerwartete Ausnahme wird mit Traceback geloggt und als 500
    ``send_failed`` aus dem Vokabular gemeldet (AC-9) — auch fuer die Alt-Routen.

    Issue #3440: ``channel`` waehlt genau einen Kanal (nie einen Empfaenger);
    ``None`` = alle eingerichteten Kanaele wie bisher."""
    if kind not in _KINDS:
        return _error("kind_required", user_id)
    from services.trip_report_scheduler import _BEKANNTE_KANAELE

    if channel is not None and channel not in _BEKANNTE_KANAELE:
        return _error("invalid_channel", user_id, channel=channel)
    try:
        if channel == "email" and _email_unbestaetigt(user_id):
            return _error("email_unverified", user_id)
        if kind == "route":
            return _send_trip(entity_id, user_id, report_type, channel)
        return _send_vergleich(entity_id, user_id, channel)
    except InvalidUserIdError:
        # #2163 S2 (Trip-Zweig): ungueltige Kennung ist "not_found", kein 500.
        logger.warning("Handversand %s/%s: ungueltige Nutzerkennung", kind, entity_id)
        return _error("not_found", user_id, entity_id=entity_id)
    except Exception:
        logger.exception("Handversand %s/%s (user %s) fehlgeschlagen", kind, entity_id, user_id)  # i18n-log
        return _error("send_failed", user_id)


@router.post("/api/briefings/{entity_id}/send")
def send_briefing_endpoint(
    entity_id: str,
    user_id: str = Query(...),
    kind: str | None = Query(None),
    report_type: str = "morning",
    channel: str | None = Query(None),
):
    """Handversand fuer Trip (``kind=route``) und Ortsvergleich (``kind=vergleich``).
    ``user_id`` setzt der Go-Proxy aus der Anmeldung; ein Koerper wird ignoriert.
    Fehlendes ``kind`` ist 400 ``kind_required`` aus dem Vokabular (AC-2), nicht
    FastAPIs 422-Validierungsfehler. ``channel`` (#3440) ist optional."""
    return send_briefing(kind, entity_id, user_id, report_type, channel)
