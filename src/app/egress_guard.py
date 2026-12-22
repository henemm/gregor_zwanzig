"""Zentraler Egress-Waechter (Issue #1337, Scheibe A).

Spec: docs/specs/modules/egress_guard.md

Patcht in Test/Staging die drei Transport-Primitive (`httpx.HTTPTransport.
handle_request`, `smtplib.SMTP.connect`, `imaplib.IMAP4.open`), damit jeder
ausgehende Ruf an einen Host laeuft, der explizit als `TEST_ACCESS` oder
`BLOCKED` deklariert ist. Undeklarierte Hosts sind ein Tripwire
(`EgressBlockedError`). In Prod ist der Guard ein reiner No-Op.
"""
from __future__ import annotations

import imaplib
import smtplib
from enum import Enum
from typing import Any

import httpx


class IsolationKind(Enum):
    """Deklarierte Isolationsart je Host."""

    TEST_ACCESS = "test_access"
    BLOCKED = "blocked"


class EgressBlockedError(Exception):
    """Wird geworfen, wenn ein Host nicht als TEST_ACCESS deklariert ist."""


INVENTORY: dict[str, IsolationKind] = {
    "api.open-meteo.com": IsolationKind.TEST_ACCESS,
    "air-quality-api.open-meteo.com": IsolationKind.TEST_ACCESS,
    # Issue #3348: Open-Meteo-Ensemble (Verlaesslichkeit, Grosswetterlage, Gewitter-Mehrheit) -- Staging braucht den Host.
    # Issue #3834: NICHT kontingentfrei -- Tageskontingent je IP (geteilt mit Prod);
    # Schutz ueber providers.ensemble_cache und den Test-Riegel in tests/conftest.py.
    "ensemble-api.open-meteo.com": IsolationKind.TEST_ACCESS,
    "dataset.api.hub.geosphere.at": IsolationKind.TEST_ACCESS,
    # Scheibe 2b #1348: Test/Staging erreichen echte Warn-APIs nicht mehr
    "warnungen.zamg.at": IsolationKind.BLOCKED,
    "api.brightsky.dev": IsolationKind.TEST_ACCESS,
    # Issue #1457 S2b: DWD-Gewitterabruf (LPI/GSP) und DWD-Basis-Vorhersage-
    # Fallback (Epic #1127) rufen diesen Host regulaer auf -- kein Warn-Feed.
    "opendata.dwd.de": IsolationKind.TEST_ACCESS,
    # Issue #1445 S1: kontingentfreier MeteoAlarm-Feed -- Test/Staging duerfen
    # diesen Warn-Host nicht real erreichen. (Der fruehere kontingentierte
    # EDR-Host desselben Anbieters ist mit #2266 zurueckgebaut.)
    "feeds.meteoalarm.org": IsolationKind.BLOCKED,
    # Scheibe 2b #1348: Test/Staging erreichen echte Warn-APIs nicht mehr
    "public-api.meteofrance.fr": IsolationKind.BLOCKED,
    # Scheibe 2b #1348: Test/Staging erreichen echte Warn-APIs nicht mehr
    "www.risque-prevention-incendie.fr": IsolationKind.BLOCKED,
    # Issue #1441 S1: Lawinen-Lagebericht (avalanche.report, CAAML v6) -- Warn-Host
    # wie alle uebrigen: Test/Staging erreichen ihn nicht real. ``static.`` leitet
    # per 301 auf ``avalanche.report`` weiter (beide deklariert).
    "static.avalanche.report": IsolationKind.BLOCKED,
    "avalanche.report": IsolationKind.BLOCKED,
    # Issue #1441 S3: SLF-Lawinen-Lagebericht (CAAML6, ganze Schweiz) -- Warn-Host.
    "aws.slf.ch": IsolationKind.BLOCKED,
    "gateway.seven.io": IsolationKind.TEST_ACCESS,
    "api.telegram.org": IsolationKind.TEST_ACCESS,
    "mail.henemm.com": IsolationKind.TEST_ACCESS,
    # Go-Dienst (#1337, Scheibe Go-Prozess): Ortsaufloesung, Hoehen,
    # Tour-Import -- kostenlos und nebenwirkungsfrei, muss auf Staging gehen.
    "nominatim.openstreetmap.org": IsolationKind.TEST_ACCESS,
    "api.open-elevation.com": IsolationKind.TEST_ACCESS,
    "www.komoot.com": IsolationKind.TEST_ACCESS,
    # Aufloesung geteilter Google-Maps-Links (followGoogleMapsRedirect).
    "maps.app.goo.gl": IsolationKind.TEST_ACCESS,
    "goo.gl": IsolationKind.TEST_ACCESS,
    "www.google.com": IsolationKind.TEST_ACCESS,
    "maps.google.com": IsolationKind.TEST_ACCESS,
    # Google-Login auf Staging.
    "www.googleapis.com": IsolationKind.TEST_ACCESS,
    "oauth2.googleapis.com": IsolationKind.TEST_ACCESS,
    "accounts.google.com": IsolationKind.TEST_ACCESS,
    # Issue #3281: Client-Dokument der Claude-App (MCP-Konnektor, nur Go).
    "claude.ai": IsolationKind.TEST_ACCESS,
    # Staging darf keine Produktions-Heartbeats gruen pingen.
    "uptime.betterstack.com": IsolationKind.BLOCKED,
}

_LOCALHOST_HOSTS = {"localhost", "127.0.0.1"}

# Wahre Original-Referenzen, einmalig beim Modul-Import eingefangen. Dient als
# Restore-Ziel fuer uninstall() -- unabhaengig davon, was zwischenzeitlich
# (z.B. durch Test-Sentinels) auf den Klassenattributen sitzt.
_TRUE_ORIG_HTTPX_HANDLE_REQUEST: Any = httpx.HTTPTransport.handle_request
_TRUE_ORIG_HTTPX_ASYNC_HANDLE_REQUEST: Any = httpx.AsyncHTTPTransport.handle_async_request
_TRUE_ORIG_SMTP_CONNECT: Any = smtplib.SMTP.connect
_TRUE_ORIG_IMAP_OPEN: Any = imaplib.IMAP4.open

_installed = False
_dynamic_test_hosts: set[str] = set()

# Call-through-Ziele: die Funktion, die direkt UNTER dem Guard-Patch sass, im
# Moment des install()-Aufrufs (kann ein Test-Sentinel sein).
_orig_httpx_handle_request: Any = None
_orig_httpx_async_handle_request: Any = None
_orig_smtp_connect: Any = None
_orig_imap_open: Any = None


def _is_allowed(host: str | None) -> bool:
    if not host:
        return False
    # F001: Host case-insensitiv normalisieren — smtplib/imaplib bekommen den
    # Host als rohes Argument, httpx-Redirects fremder Server liefern beliebiges
    # Casing im Location-Header. Inventar-Keys sind durchweg lowercase.
    host = host.lower()
    if host in _LOCALHOST_HOSTS:
        return True
    if host in _dynamic_test_hosts:
        return True
    return INVENTORY.get(host) is IsolationKind.TEST_ACCESS


def _guarded_httpx_handle_request(self, request):  # noqa: ANN001
    host = request.url.host
    if _is_allowed(host):
        return _orig_httpx_handle_request(self, request)
    raise EgressBlockedError(f"httpx egress blocked for host: {host}")


async def _guarded_httpx_async_handle_request(self, request):  # noqa: ANN001
    host = request.url.host
    if _is_allowed(host):
        return await _orig_httpx_async_handle_request(self, request)
    raise EgressBlockedError(f"httpx async egress blocked for host: {host}")


def _guarded_smtp_connect(self, host="localhost", port=0, source_address=None):
    if _is_allowed(host):
        return _orig_smtp_connect(self, host, port, source_address)
    raise EgressBlockedError(f"smtplib egress blocked for host: {host}")


def _guarded_imap_open(self, host="", port=143, timeout=None):
    if _is_allowed(host):
        return _orig_imap_open(self, host, port, timeout)
    raise EgressBlockedError(f"imaplib egress blocked for host: {host}")


def install_egress_guard(settings) -> None:
    """Patcht die drei Transport-Primitive, wenn Test/Staging aktiv ist.

    No-Op in Prod (kein `is_test_mode` und `env != "staging"`) sowie bei
    wiederholtem Aufruf (Idempotenz).
    """
    global _installed, _orig_httpx_handle_request, _orig_smtp_connect
    global _orig_imap_open, _orig_httpx_async_handle_request

    if not (settings.is_test_mode or settings.env == "staging"):
        return
    if _installed:
        return

    for host in (getattr(settings, "test_smtp_host", None), getattr(settings, "imap_host", None)):
        if host:
            # F001: lowercase gespeichert, damit der (ebenfalls normalisierte)
            # _is_allowed-Vergleich unabhaengig vom ENV-Casing greift.
            _dynamic_test_hosts.add(host.lower())

    _orig_httpx_handle_request = httpx.HTTPTransport.handle_request
    _orig_httpx_async_handle_request = httpx.AsyncHTTPTransport.handle_async_request
    _orig_smtp_connect = smtplib.SMTP.connect
    _orig_imap_open = imaplib.IMAP4.open

    httpx.HTTPTransport.handle_request = _guarded_httpx_handle_request
    httpx.AsyncHTTPTransport.handle_async_request = _guarded_httpx_async_handle_request
    smtplib.SMTP.connect = _guarded_smtp_connect
    imaplib.IMAP4.open = _guarded_imap_open

    _installed = True


def uninstall_egress_guard() -> None:
    """Stellt die wahren Original-Referenzen wieder her (Restore-Kette)."""
    global _installed

    httpx.HTTPTransport.handle_request = _TRUE_ORIG_HTTPX_HANDLE_REQUEST
    httpx.AsyncHTTPTransport.handle_async_request = _TRUE_ORIG_HTTPX_ASYNC_HANDLE_REQUEST
    smtplib.SMTP.connect = _TRUE_ORIG_SMTP_CONNECT
    imaplib.IMAP4.open = _TRUE_ORIG_IMAP_OPEN

    _installed = False
    _dynamic_test_hosts.clear()
