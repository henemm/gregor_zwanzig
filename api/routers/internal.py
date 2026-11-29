"""Interne Endpunkte für Tooling/Validator und für den Go-Prozess (Issue #115).

Spec: docs/specs/modules/validator_internal_loaded_endpoint.md
Spec: docs/specs/modules/forecast_go_pfad_kontingent.md (#2391)

Macht den Python-Loader-Output für den External Validator (Issue #110)
direkt beobachtbar. Nicht versionsstabil, nicht für Frontend/Endbenutzer.

Seit #2391 nicht mehr ausschliesslich read-only: die
Kontingent-Reservierung (``POST /api/_internal/forecast-budget/reserve``)
bucht im Erfolgsfall in den Tageszaehler (ADR-0076). Alle Routen dieses
Moduls liegen hinter ``X-GZ-Core-Auth`` (ADR-0062, Middleware in
``api/main.py``).
"""
import logging
import os
from datetime import datetime, timezone

from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from api.fehler import api_fehler, kontingent_erschoepft
from app.config import Settings
from i18n import resolve_user_lang, t
from output.channels.base import ChannelBlockedError, OutputConfigError, OutputError
from output.channels.recipient import SmsRecipient
from output.channels.sms import SMSOutput

# Issue #1308: Frueher gab es hier ein echtes Modul-Duplikat -- der
# /loaded-Endpoint importierte ``src.app.loader`` (eigenes Modul-Objekt,
# eigenes ungepatchtes ``_DATA_ROOT``), waehrend der Stage-Weather-Endpoint
# ueber den bare ``app.loader``-Pfad isoliert lief. Beide Namen sind jetzt
# bare-Importe desselben Modulobjekts -- kein Dual-Modul-Duplikat mehr, nur
# noch ein Namens-Alias fuer Lesbarkeit. Der /loaded-Endpoint liest bewusst
# den echten ``data/``-Bestand (Issue #115); die Isolation fuer diesen Test
# wird jetzt explizit ueber ``pytest.mark.real_data_root`` gesteuert
# (tests/tdd/test_internal_loaded_endpoint.py), nicht mehr zufaellig ueber
# den Import-Stil.
from app.loader import load_all_trips as _legacy_load_all_trips, _trip_to_dict
from app.loader import load_all_trips
from providers.base import get_provider
# Bare-Import wie oben (#1308): der Monkeypatch auf die Klassenkonstante
# DAILY_BUDGET trifft nur dann dieselbe Klasse, die dieser Endpunkt benutzt.
from services.forecast_budget import (
    ForecastBudgetGate, interaktiver_abruf, sekunden_bis_utc_mitternacht,
)
from services.stage_weather import compute_stage_weather_mit_status
from services import sms_daily_limit

router = APIRouter()


@router.get("/api/_internal/trip/{trip_id}/loaded")
def loaded_trip(trip_id: str, user_id: str = Query(...)):
    """Liefert den hydrierten Trip als JSON, inklusive der vom Loader
    auto-injizierten ``display_config``. Kanonische Serialisierung via
    ``_trip_to_dict`` — Datetimes als ISO-Strings, Enums als ``.value``.
    """
    trip = next((t for t in _legacy_load_all_trips(user_id) if t.id == trip_id), None)
    if trip is None:
        raise HTTPException(
            status_code=404,
            detail=f"Trip {trip_id} nicht gefunden fuer User {user_id}",  # i18n-log
        )
    return _trip_to_dict(trip)


def get_stage_weather_provider():
    """Default-Provider fuer den Stage-Weather-Endpoint (Issue #1212, Slice R1).

    ``get_provider("openmeteo")`` entspricht dem im Briefing-Pfad genutzten
    Standard-Provider (trip_report_scheduler.py) und respektiert
    GZ_TEST_FIXTURE_DIR (Offline-Test-Modus, FixtureProvider) -- Aufloesung
    erst zur Request-Zeit, nicht beim Modul-Import.
    """
    return get_provider("openmeteo")


@router.get("/api/_internal/trips/{trip_id}/stages-weather")
def stages_weather(
    trip_id: str,
    user_id: str = Query(...),
    provider=Depends(get_stage_weather_provider),
):
    """Etappen-Wetter + Risiko fuer einen Trip (Issue #1212, Slice R1).

    Spiegelt den Go-Handler `StagesWeatherHandler` 1:1 im Response-Vertrag,
    nutzt aber die Python-RiskEngine als Single Source of Truth (ADR-0015).
    Read-only, keine Seiteneffekte.
    """
    try:
        trips = load_all_trips(user_id)
    except Exception:
        return JSONResponse(status_code=500, content={"error": "store_error"})

    trip = next((t for t in trips if t.id == trip_id), None)
    if trip is None:
        return JSONResponse(status_code=404, content={"error": "not_found"})

    try:
        # Issue #2961 (ADR-0117): Etappenwetter ist ein interaktiver Ausloeser.
        with interaktiver_abruf(user_id):
            results, gedrosselt = compute_stage_weather_mit_status(
                trip, provider, user_id=user_id,
            )
    except Exception:
        # F001 (Adversary, Issue #1212): Last-Resort-Guard -- falls trotz der
        # Pro-Stage-Guards in compute_stage_weather doch etwas Unerwartetes
        # ausserhalb der Stage-Schleife bricht, darf der Request nicht mit
        # einem ungefangenen 500 crashen (AC-5).
        return JSONResponse(status_code=500, content={"error": "store_error"})
    if not gedrosselt:
        return {"results": results}
    # Kontingent erschoepft: was aus dem Cache kam, bleibt; die uebrigen
    # Etappen werden benannt statt still leer gelassen (ADR-0018).
    if all(v is None for v in results.values()):
        raise kontingent_erschoepft(user_id)
    return {
        "results": results,
        "hinweis": t("api.fehler.etappenwetter_teilweise", resolve_user_lang(user_id)),  # i18n-fest: JSON-Feldname des API-Vertrags
        "gedrosselt": gedrosselt,
    }


# --- Kontingent-Reservierung fuer den Go-Forecast-Pfad (Issue #2391) --------

# Ein Forecast-Abruf ueber den Go-Pfad kostet mindestens zwei Upstream-Calls
# (doRequest fuer die Vorhersage + fetchUVData, beide laufen unbedingt). Die
# Zahl ist bewusst eine Konstante HIER und keine Groesse auf der Leitung: ein
# Query-Parameter "units" liesse Handler und Gate auseinanderdriften, weil der
# Core dann jede vom Aufrufer geschickte Zahl annaehme, statt selbst zu wissen,
# was ein Forecast-Abruf kostet (Spec, "Implementation Details").
EINHEITEN_JE_FORECAST_ABRUF = 2


def _sekunden_bis_utc_mitternacht(jetzt: datetime | None = None) -> int:
    """Wartezeit bis zum Zaehler-Reset an der UTC-Tagesgrenze.

    Der Tageszaehler wird an der UTC-Mitternacht zurueckgesetzt
    (``ForecastBudgetGate._load_for_today``) — jeder kuerzere Wert waere eine
    Luege gegenueber dem Aufrufer, jeder laengere unnoetig. Aufgerundet und auf
    mindestens 1 geklemmt, damit ein Aufruf knapp vor der Grenze nie 0 nennt.
    """
    return sekunden_bis_utc_mitternacht(jetzt)


@router.post("/api/_internal/forecast-budget/reserve")
def reserve_forecast_budget(user_id: str = Query(...), priority: str = Query(...)):
    """Prueft und bucht das Tageskontingent eines Forecast-Abrufs in EINEM
    Aufruf — der Weg, ueber den der Go-Handler ``/api/forecast`` an dasselbe
    Gate andockt, ohne es in Go nachzubauen (ADR-0076, Issue #2391).

    ``user_id`` ist Pflicht-Parameter OHNE Default (ADR-0003/ADR-0075 Punkt 4):
    ein Ersatzwert wie ``"default"`` buchte auf ein fremdes Konto. ``priority``
    ist bewusst ein freier String und kein ``Literal`` — das Gate kennt die
    zulaessigen Werte, und eine Typeinschraenkung hier verdoppelte diese
    Kenntnis.

    Erlaubter und abgelehnter Weg sind zwei DISJUNKTE Zweige: eine Ablehnung
    bucht nichts.
    """
    gate = ForecastBudgetGate(user_id)
    # Issue #1539 S1b: Pruefen + Buchen atomar in EINEM reserve() -- parallele
    # Anfragen (Go-Scheduler) koennen das Restbudget so nicht ueberbuchen.
    # Die Einheiten gehen in einem Zug in den globalen und den Nutzer-Topf;
    # reserve() traegt die user_id wie record_call() in "active_users" ein.
    if not gate.reserve(priority, units=EINHEITEN_JE_FORECAST_ABRUF):
        return {
            "allowed": False,
            "retry_after_s": _sekunden_bis_utc_mitternacht(),
        }

    # Auf dem Go-Pfad gibt es keinen Antwort-Cache — jeder durchgelassene
    # Abruf ist faktisch ein Miss. Ohne diese Buchung luege die Cache-Hit-Quote
    # in /api/scheduler/status nach oben.
    gate.record_cache_miss()
    return {"allowed": True}


class SmsVerificationCodeRequest(BaseModel):
    """Nutzlast des Go-Prozesses fuer den SMS-Bestaetigungscode (#2406, §8)."""

    user_id: str
    to: str
    code: str


@router.post("/api/_internal/sms/verification-code")
def send_sms_verification_code(req: SmsVerificationCodeRequest):
    """Verschickt EINE Bestaetigungs-SMS — Issue #2406, Spec §8.

    Go erzeugt und prueft den Code, Python bleibt der einzige seven.io-Transport
    (ADR-0062/ADR-0076); ein zweiter Client in Go waere die Abweichung.

    Issue #1412 S4b: ``req.to`` ist keine freie Eingabe mehr. Der Empfaenger
    ``SmsRecipient.verification`` bindet ihn an die zu beweisende Nummer aus
    der frischen ``user.json`` (``pending_sms_to`` sonst ``sms_to``, Go schreibt
    sie vor diesem Aufruf), der Kanal verlangt strikt E.164. Die
    ``is_test_user``/``env == "staging"``-Sandbox-Weiche aus
    ``with_user_profile`` bleibt erhalten.
    """
    settings = Settings().with_user_profile(req.user_id)
    if not (settings.sms_gateway_url and settings.seven_api_key):
        return JSONResponse(status_code=422, content={"error": "sms_not_configured"})
    try:
        recipient = SmsRecipient.verification(req.user_id, req.to)
        SMSOutput(settings, recipient=recipient).send(
            "", f"Dein Gregor20-Bestaetigungscode: {req.code}",
        )
    except ChannelBlockedError as e:
        return JSONResponse(
            status_code=403,
            content={"error": "sms_recipient_blocked", "reason_code": e.reason_code},
        )
    except (OutputConfigError, OutputError):
        # Der Code bleibt in Go gueltig — der Nutzer kann "erneut senden".
        return JSONResponse(status_code=502, content={"error": "sms_send_failed"})
    return {"status": "sent"}


@router.get("/api/_internal/sms/daily-usage")
def sms_daily_usage(user_id: str = Query(...)):
    """Tageskontingent-Anzeige fuer /account (S4b, Issue #2412). `user_id` ohne
    Default -- ein Ersatzwert wie "default" zeigte ein fremdes Konto."""
    return sms_daily_limit.get_daily_usage(user_id, datetime.now(timezone.utc))


@router.get("/api/_internal/next-briefings")
def next_briefings(
    user_id: str = Query(..., min_length=1),
    trip_id: str | None = Query(None),
    preset_id: str | None = Query(None),
):
    """Naechstes Briefing je Trip und Ortsvergleich DIESES Nutzers (#1969).

    Rein lesend, nichts wird persistiert (ADR-0051 Regel 1). Geladen wird
    ausschliesslich aus dem Verzeichnis von ``user_id`` (kein ``"default"``) —
    eine fremde ``trip_id``/``preset_id`` findet dort nichts und fehlt
    deshalb in der Antwort. Bewusst keine geschlossene Schluesselmenge oben
    (#2346 ergaenzt ``last_briefing``).
    """
    from app.loader import compare_preset_to_dict, load_all_locations, load_compare_presets
    from services.briefing_slots import BriefingSlotStore, compare_slot_store
    from services.next_briefing import next_compare_briefing, next_trip_briefing

    jetzt = datetime.now(timezone.utc)
    nur_trip, nur_preset = trip_id is not None, preset_id is not None
    trips: dict = {}
    compare: dict = {}
    if not nur_preset:
        store = BriefingSlotStore(user_id)
        for trip in load_all_trips(user_id):
            if nur_trip and trip.id != trip_id:
                continue
            _je_objekt(trips, trip.id, lambda: next_trip_briefing(trip, jetzt, store))
    if not nur_trip:
        orte = {loc.id: loc for loc in load_all_locations(user_id)}
        vermerk = compare_slot_store(user_id)  # Issue #1777: nur gelesen
        for preset in load_compare_presets(user_id=user_id, strict=False):
            if nur_preset and preset.id != preset_id:
                continue
            _je_objekt(compare, preset.id, lambda: next_compare_briefing(
                compare_preset_to_dict(preset), orte, jetzt, slot_store=vermerk,
            ))
    _letzte_einfuegen(user_id, trips, compare)
    return {"trips": trips, "compare": compare}


def _letzte_einfuegen(user_id: str, trips: dict, compare: dict) -> None:
    """#2346 S4: ``last_briefing`` (ISO oder ``None``) je Objekt aus dem Briefing-Log
    DIESES Nutzers — einmal je Anfrage gelesen, fail-soft (dann ``None``)."""
    try:
        from services.briefing_log import letzte_briefings
        letzte = letzte_briefings(user_id)
    except Exception:
        logging.getLogger(__name__).exception("next-briefings: Briefing-Log nicht lesbar")  # i18n-log
        letzte = {}
    for art, ziel in (("trip", trips), ("compare", compare)):
        for objekt_id, nb in ziel.items():
            if isinstance(nb, dict):
                nb["last_briefing"] = letzte.get((art, objekt_id))


def _je_objekt(ziel: dict, objekt_id: str, ableitung) -> None:
    """Ein Objekt, dessen Ableitung scheitert, fehlt in der Antwort (Frontend
    zeigt „—", AC-19) — es reisst die Antwort fuer die uebrigen nicht mit."""
    try:
        ziel[objekt_id] = ableitung()
    except Exception:
        logging.getLogger(__name__).exception("next-briefings: Ableitung fuer %s gescheitert", objekt_id)


class _SeedDailyUsage(BaseModel):
    user_id: str
    sms: int | None = Field(default=None, ge=0, le=1000)
    premium_sms: int | None = Field(default=None, ge=0, le=1000)


@router.post("/api/_internal/sms/seed-daily-usage")
def sms_seed_daily_usage(body: _SeedDailyUsage):
    """Staging-Testwerkzeug (Issue #2423): Tageszaehler setzen. Ausserhalb
    `GZ_ENV=staging` 404 -- zur Anfragezeit ausgewertet, nicht beim Import."""
    if os.environ.get("GZ_ENV") != "staging":
        raise HTTPException(status_code=404, detail="Not Found")
    return sms_daily_limit.seed_daily_usage(
        body.user_id, body.sms, body.premium_sms, datetime.now(timezone.utc)
    )


@router.post("/api/_internal/staging/weather-anchor")
def staging_weather_anchor(user_id: str = Query(...), body: Any = Body(default=None)):
    """Staging-Testwerkzeug (Issue #2244): Wetter-Anker = frisch - Delta fuer
    einen Trip bzw. einen Vergleichsort setzen. ``user_id`` kommt vom Go-Proxy
    aus der Sitzung; Nutzerfelder im Rumpf werden ignoriert. Ausserhalb von
    exakt ``GZ_ENV == "staging"`` 404 -- zur Anfragezeit ausgewertet. Der Rumpf
    wird bewusst roh angenommen, damit Validierungsfehler als 400 mit
    Fehlerkennung statt als 422 antworten."""
    if os.environ.get("GZ_ENV") != "staging":
        raise HTTPException(status_code=404, detail="Not Found")
    from services.staging_weather_anchor import AnkerFehler, set_weather_anchor

    rumpf = body if isinstance(body, dict) else {}
    try:
        return set_weather_anchor(
            user_id, rumpf.get("surface"), rumpf.get("entity_id"),
            rumpf.get("location_id"), rumpf.get("deltas"), rumpf.get("reset", True),
        )
    except AnkerFehler as fehler:
        raise api_fehler(fehler.status, fehler.code, user_id, **fehler.params) from None
