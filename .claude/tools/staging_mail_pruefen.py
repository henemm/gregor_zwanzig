#!/usr/bin/env python3
"""Staging-Mailweg: Trip- und Compare-Mail auf Staging zustellen und pruefen (#2774).

Spec: docs/specs/modules/fix_2774_staging_mailweg.md

Legt einen Wegwerf-Nutzer mit Plus-Adresse ``gregor-test+<tag>@henemm.com`` an
(Bestaetigung ueber das Helfer-Konto), loest je Pfad einen Einzelversand am Kern
(Port 8001, Header ``X-GZ-Core-Auth``) aus und laesst den pfadrichtigen,
unveraenderten Validator mit ``--subject-contains <Tag-Betreff>`` gegen genau
diese Mail laufen. Aufraeumen (Preset, Orte, Trip, Nutzer) im ``finally``.
Aendert keinen Produktcode und beruehrt keine Daten bestehender Nutzer.

``--lang en`` (#2830): statt des Wegwerf-Nutzers wird der feste Staging-Nutzer ``en``
(GZ_E2E_EN_USER/GZ_E2E_EN_PASS) angemeldet, der Validator laeuft mit
``--lang en --to-contains +en@``; geloescht werden nur die eigenen Objekte, nie der Nutzer.

``--typ deviation|deviation-trip|deviation-compare`` (#3626): Abweichungs-Alarm per Test-Alarm
ueber die Go-API (Sitzung des Nutzers), Pruefer ``deviation_alert_mail_validator.py``.

Aufruf:  python3 .claude/tools/staging_mail_pruefen.py --typ trip|compare|beide|deviation[-trip|-compare] [--lang de|en]
             [--report-type morning|evening] [--format full|compact] [--timeout 300] [--ohne-cleanup]
             [--orte-anzahl 1|3] [--konfig] [--ort alpen|west]
Exit:    0 = alle gewaehlten Pfade bestanden (Validator Exit 0),
         1 = Mail nicht zugestellt, Versand abgelehnt, Zeitueberschreitung beim Ausloesen
             oder Validator-Befund,
         2 = Aufruf-/Umgebungsfehler (Zugangsdaten, Core 401, Registrierung, Aufraeumen)
"""
from __future__ import annotations

import argparse
import http.cookiejar
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import date, datetime
from email import message_from_bytes
from pathlib import Path
from urllib.parse import quote, urlencode

_HIER = Path(__file__).resolve().parent
REPO_ROOT = _HIER.parents[1]
HOOKS = REPO_ROOT / ".claude" / "hooks"


def _lade_modul(name: str, datei: str):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, _HIER / datei)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod  # vor exec_module: @dataclass braucht das registrierte Modul
    try:
        spec.loader.exec_module(mod)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return mod


pw = _lade_modul("_gz_staging_befehl_pruefen", "staging_befehl_pruefen.py")

StagingFehler = pw.StagingFehler
baue_plus_adresse = pw.baue_plus_adresse

EINZELVERSAND_TIMEOUT_S = 300
# #3626 F001: die Go-Route test-alert proxyt bis 300 s (internal/handler/proxy.go)
TESTALARM_TIMEOUT_S = 300
SITZUNG_TIMEOUT_S = 60
STANDARD_BASIS = "https://staging.gregor20.henemm.com"
STANDARD_KERN = "http://127.0.0.1:8001"
PFLICHT = ("GZ_CORE_SHARED_SECRET", "GZ_AUTH_USER", "GZ_AUTH_PASS")
PFLICHT_EN = ("GZ_CORE_SHARED_SECRET", "GZ_E2E_EN_USER", "GZ_E2E_EN_PASS")
PFLICHT_IMAP = ("GZ_TEST_IMAP_USER", "GZ_TEST_IMAP_PASS")
EN_SUBADRESSE = "+en@"
# Groessen mit Ampelpunkt in der Trip-Stundentabelle (= metric_catalog.AMPEL_METRIC_IDS)
AMPEL_GROESSEN = ("wind", "gust", "precipitation", "rain_probability")
_VALIDATOREN = {"trip": ("briefing_mail_validator.py", "trip-briefing"),
                "compare": ("email_spec_validator.py", "compare"),
                # #3626: S1-Pruefer kennt kein --mail-type; der Mailtyp geht als Runner-Parameter
                "deviation-trip": ("deviation_alert_mail_validator.py", "deviation-alert"),
                "deviation-compare": ("deviation_alert_mail_validator.py", "deviation-alert")}
_ABWEICHUNG = {"deviation-trip": ("trip", "route", "trip"),       # Objekt, kind, --kontext
               "deviation-compare": ("compare", "vergleich", "vergleich")}
_TYP_PFADE = {"beide": ["trip", "compare"], "deviation": ["deviation-trip", "deviation-compare"]}
_EXIT_2 = {"core_401", "zugangsdaten_fehlen", "registrierung_abgelehnt", "login_abgelehnt",
           "umgebung", "aufraeumen_fehlgeschlagen"}


class KernAuthFehler(StagingFehler):
    """Kern lehnt den Core-Auth-Header ab (HTTP 401) - Umgebungsfehler."""


class ZeitueberschreitungFehler(StagingFehler):
    """Test-Alarm ohne Antwort im Zeitlimit: nicht abgelehnt, die Mail kann noch eintreffen."""


# ---------------------------------------------------------------------------
# Reine Funktionen
# ---------------------------------------------------------------------------

def baue_mail_tag() -> str:
    return pw.baue_tag()


def baue_trip_name(tag: str) -> str:
    """Kurz halten: der Betreff kuerzt den Trip-Praefix zuletzt, aber er kuerzt ihn."""
    return f"GZM {tag}"


def baue_orte(tag: str, anzahl: int = 3) -> list[dict]:
    basis = ((47.27, 11.39), (47.42, 10.98), (47.07, 12.69))  # Innsbruck, Zugspitze, Grossglockner
    return [{"id": f"gzm-{tag}-ort{i + 1}", "name": f"GZM {tag} Ort {i + 1}", "lat": lat, "lon": lon}
            for i, (lat, lon) in enumerate(basis[:anzahl])]


def baue_preset(tag: str, location_ids: list[str], email_format: str = "full") -> dict:
    """Mindestfelder nach validateComparePreset (internal/handler/compare_preset.go).

    #3354: ``compact`` traegt ``display_config.email_format`` (wo der Orts-Vergleich es liest)."""
    preset = {"name": f"GZM {tag} Vergleich", "schedule": "manual", "profil": "ALLGEMEIN",
              "forecast_hours": 48, "hour_from": 6, "hour_to": 20,
              "location_ids": list(location_ids)}
    if email_format != "full":
        preset["display_config"] = {"email_format": email_format}
    return preset


# Startpunkt der ersten Etappe je --ort; "west" = Denver (UTC-7/-6), fuer den Westzonen-Nachweis (#4008)
_TRIP_ORTE = {"alpen": None, "west": (39.74, -104.99)}


def baue_trip_fuer_mail(tag: str, heute: date, email_format: str = "full", ort: str = "alpen") -> dict:
    """Szenario B des Vorbilds: Etappen ab heute mit kurzen Namen (Betreff-Laenge)."""
    trip = pw.baue_trip("B", tag, heute, ort=_TRIP_ORTE[ort])
    trip["id"], trip["name"] = f"gzm-{tag}-trip", baue_trip_name(tag)
    if email_format != "full":
        trip["report_config"] = {"email_format": email_format}
    return trip


def waehle_validator(pfad: str) -> tuple[str, str]:
    if pfad not in _VALIDATOREN:
        raise ValueError(f"Unbekannter Pfad: {pfad!r}")
    return _VALIDATOREN[pfad]


def baue_validator_aufruf(pfad: str, betreff: str, lang: str = "de", konfig_pfad=None,
                          orte_pfad=None, to_contains=None, kontext=None) -> list[str]:
    skript, mail_type = waehle_validator(pfad)
    typ = [] if pfad in _ABWEICHUNG else ["--mail-type", mail_type]
    aufruf = ["uv", "run", "python3", str(HOOKS / skript), *typ, "--subject-contains", betreff]
    if lang == "en":
        aufruf += ["--lang", "en", "--to-contains", EN_SUBADRESSE]
    elif to_contains:
        aufruf += ["--to-contains", to_contains]
    if konfig_pfad:  # --orte nie ohne --konfig (#3037 Teil 2)
        aufruf += ["--konfig", str(konfig_pfad)]
        if orte_pfad:
            aufruf += ["--orte", str(orte_pfad)]
    if kontext:
        aufruf += ["--kontext", kontext]
    return aufruf


def bestimme_exit(ausgaenge) -> int:
    """0 nur bei lauter Validator-Exit 0; Umgebungsfehler 2; sonst 1; der hoechste Code gewinnt."""
    if not ausgaenge:
        return 2
    rc = 0
    for art, wert in ausgaenge:
        if art == "validator":
            code = 0 if wert == 0 else (2 if wert == 2 else 1)
        else:
            code = 2 if art in _EXIT_2 else 1
        rc = max(rc, code)
    return rc


# ---------------------------------------------------------------------------
# Netzrand
# ---------------------------------------------------------------------------

def kern_transport(timeout: int = EINZELVERSAND_TIMEOUT_S):
    """HTTP-Rand fuer den Kern ohne Cookies, mit langem Zeitlimit (Versand dauert Minuten)."""
    def transport(methode, url, headers, body):
        daten = json.dumps(body).encode() if body is not None else (b"{}" if methode == "POST" else None)
        req = urllib.request.Request(url, data=daten, method=methode,
                                     headers={"Content-Type": "application/json", **headers})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                status, roh = r.status, r.read()
        except urllib.error.HTTPError as exc:
            status, roh = exc.code, exc.read()
        try:
            return status, json.loads(roh or b"{}")
        except ValueError:
            return status, {}
    return transport


def _ist_zeitueberschreitung(exc) -> bool:
    return isinstance(exc, TimeoutError) or isinstance(getattr(exc, "reason", None), TimeoutError)


class SitzungsTransport:
    """HTTP-Rand mit Cookie-Sitzung (Go-API); ``mit_zeitlimit`` teilt die Sitzung (#3626 F001)."""

    def __init__(self, zeitlimit: float = SITZUNG_TIMEOUT_S, opener=None):
        self.zeitlimit = zeitlimit
        self._opener = opener or urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def mit_zeitlimit(self, zeitlimit: float) -> "SitzungsTransport":
        return SitzungsTransport(zeitlimit, self._opener)

    def __call__(self, methode, url, headers, body):
        daten = json.dumps(body).encode() if body is not None else (b"{}" if methode == "POST" else None)
        req = urllib.request.Request(url, data=daten, method=methode,
                                     headers={"Content-Type": "application/json", **headers})
        try:
            with self._opener.open(req, timeout=self.zeitlimit) as r:
                status, roh = r.status, r.read()
        except urllib.error.HTTPError as exc:
            status, roh = exc.code, exc.read()
        try:
            return status, json.loads(roh or b"{}")
        except ValueError:
            return status, {}


def _kennung(antwort) -> str:
    if not isinstance(antwort, dict):
        return ""
    k = antwort.get("code") or antwort.get("error") or antwort.get("status")
    return k if isinstance(k, str) and k.replace("_", "").replace("-", "").isalnum() and len(k) <= 60 else ""


class MailApi(pw.StagingApi):
    """StagingApi plus Orte, Compare-Presets und Einzelversand am Kern."""

    def __init__(self, basis_url, kern_url, kern_secret, transport, *, helfer_transport=None,
                 helfer_zugang=None, kern_timeout=EINZELVERSAND_TIMEOUT_S):
        super().__init__(basis_url, kern_url, kern_secret, transport,
                         helfer_transport=helfer_transport, helfer_zugang=helfer_zugang)
        self._kern_transport = kern_transport(max(kern_timeout, EINZELVERSAND_TIMEOUT_S))

    def __repr__(self) -> str:
        return f"MailApi(basis={self._basis!r}, nutzer={self._username!r})"

    def lege_ort_an(self, ort: dict) -> str:
        self._rufe("POST", f"{self._basis}/api/locations", ort)
        return ort["id"]

    def lege_preset_an(self, preset: dict) -> str:
        antwort = self._rufe("POST", f"{self._basis}/api/compare/presets", preset)
        preset_id = antwort.get("id") if isinstance(antwort, dict) else None
        if not isinstance(preset_id, str) or not preset_id:
            raise StagingFehler("Preset-Antwort ohne id")
        return preset_id

    def lies_objekt(self, pfad: str, objekt_id: str) -> dict:
        """Gespeichertes Objekt so, wie die Go-API es liefert (Trip bzw. Compare-Preset)."""
        sammlung = "trips" if pfad == "trip" else "compare/presets"
        antwort = self._rufe("GET", f"{self._basis}/api/{sammlung}/{quote(objekt_id, safe='')}")
        if not isinstance(antwort, dict) or not antwort:
            raise StagingFehler(f"GET /api/{sammlung}/... ohne Objekt")
        return antwort

    def setze_placements(self, trip_id: str, placements: dict, kind: str = "route") -> None:
        """Ganze Tabelle "Was steht wo" speichern (PUT, Rumpf = Tabelle); ``kind``
        ``route`` (Trip) bzw. ``vergleich`` (Compare-Preset, #3260 S1d2)."""
        self._rufe("PUT", f"{self._basis}/api/briefings/{quote(trip_id, safe='')}/placements"
                          f"?kind={quote(kind, safe='')}", placements)

    def loesche_ort(self, ort_id: str) -> None:
        self._rufe("DELETE", f"{self._basis}/api/locations/{quote(ort_id, safe='')}")

    def loesche_preset(self, preset_id: str) -> None:
        self._rufe("DELETE", f"{self._basis}/api/compare/presets/{quote(preset_id, safe='')}")

    def sende_testalarm(self, kind: str, objekt_id: str) -> dict:
        """Test-Alarm (#3441) ueber die Go-API mit der Sitzung des angemeldeten Nutzers (#3626):
        ``user_id`` kommt aus der Anmeldung, nie Kern-Geheimnis, nie ``default``."""
        if not self._username or self._username == "default":
            raise StagingFehler("Test-Alarm ohne angemeldeten Nutzer verweigert")
        if kind not in ("route", "vergleich"):
            raise StagingFehler(f"Test-Alarm: unbekanntes kind {kind!r}")
        lang = getattr(self._transport, "mit_zeitlimit", None)
        if lang is None:  # F001: nie mit dem 60-s-Standard ausloesen
            raise StagingFehler("Test-Alarm braucht einen Sitzungs-Transport mit langem Zeitlimit")
        try:
            antwort = self._rufe("POST", f"{self._basis}/api/briefings/{quote(objekt_id, safe='')}"
                                         f"/test-alert?kind={kind}",
                                 transport=lang(TESTALARM_TIMEOUT_S))
        except OSError as exc:
            if _ist_zeitueberschreitung(exc):
                raise ZeitueberschreitungFehler(f"keine Antwort nach {TESTALARM_TIMEOUT_S} s") from exc
            raise
        return antwort if isinstance(antwort, dict) else {}

    def sende_einzelversand(self, pfad: str, objekt_id: str, report_type: str = "morning") -> dict:
        if not self._username or self._username == "default":
            raise StagingFehler("Einzelversand ohne Wegwerf-Nutzer verweigert")
        query = {"user_id": self._username}
        if pfad == "trip":
            pfad_url = f"/api/scheduler/trips/{quote(objekt_id, safe='')}/send"
            query["report_type"] = report_type
        else:
            pfad_url = f"/api/scheduler/compare-presets/{quote(objekt_id, safe='')}/send"
        url = f"{self._kern}{pfad_url}?{urlencode(query)}"
        status, antwort = self._kern_transport("POST", url, {"X-GZ-Core-Auth": self._secret}, None)
        if status == 401:
            raise KernAuthFehler(f"POST {pfad_url} -> HTTP 401 (X-GZ-Core-Auth abgelehnt)")
        if not 200 <= status < 300:
            zusatz = _kennung(antwort)
            raise StagingFehler(f"POST {pfad_url} -> HTTP {status}{f' ({zusatz})' if zusatz else ''}")
        return antwort if isinstance(antwort, dict) else {}


class EnMailApi(MailApi):
    """Fester Staging-Nutzer ``en`` (#2830): Login statt Registrierung, Nutzer wird nie geloescht."""

    def __repr__(self) -> str:
        return f"EnMailApi(basis={self._basis!r}, nutzer={self._username!r})"

    def melde_an(self, nutzer: str, passwort: str) -> str:
        antwort = self._rufe("POST", f"{self._basis}/api/auth/login",
                             {"username": nutzer, "password": passwort})
        # AC-21: die Kontokennung kommt aus der Login-Antwort (Go-API: {"id": uid}), nicht
        # ungeprueft aus GZ_E2E_EN_USER. Fehlt sie, ist sie "default" oder weicht sie von der
        # konfigurierten Kennung ab, gilt der Login als abgelehnt (keine Werte in der Meldung).
        uid = antwort.get("id") if isinstance(antwort, dict) else None
        if not isinstance(uid, str) or not uid.strip():
            raise StagingFehler("Login-Antwort ohne Kontokennung - Nutzer en nicht bestaetigt")
        if uid == "default" or uid != nutzer:
            raise StagingFehler("Login-Kennung weicht von GZ_E2E_EN_USER ab - Nutzer en nicht bestaetigt")
        self._username, self._passwort = uid, passwort
        return self._username

    def loesche_nutzer(self) -> None:
        """Strukturell No-op: der feste Nutzer ``en`` bleibt immer bestehen."""
        return None


# ---------------------------------------------------------------------------
# Lauf
# ---------------------------------------------------------------------------

def mit_form_roh(placements, stellen=("email",)) -> dict:
    """Tabelle mit Form Roh an ``stellen`` fuer die Ampel-Groessen; alles andere bleibt (Merge).
    Ampelpunkt ohne Zahl ist im Staging-Nachweis nicht pruefbar (#3037 AC-1, Regel #3237)."""
    tabelle = json.loads(json.dumps(placements)) if isinstance(placements, dict) else {"version": 1}
    zeilen = tabelle.get("rows") if isinstance(tabelle.get("rows"), list) else []
    for mid in AMPEL_GROESSEN:
        zeile = next((z for z in zeilen if isinstance(z, dict) and z.get("metric_id") == mid), None)
        if zeile is None:
            zeile = {"metric_id": mid}
            zeilen.append(zeile)
        formen = zeile.get("formats") if isinstance(zeile.get("formats"), dict) else {}
        zeile["formats"] = {**formen, **{stelle: "raw" for stelle in stellen}}
    tabelle["rows"] = zeilen
    return tabelle


def _bereite_trip(api, tag, heute, angelegt, email_format, konfig=False, ort="alpen") -> tuple[str, str]:
    trip = baue_trip_fuer_mail(tag, heute, email_format, ort)
    api.lege_trip_an(trip)
    angelegt["trip"].append(trip["id"])
    if konfig:  # Read-Modify-Write auf die bei der Anlage erzeugte Tabelle
        dc = api.lies_objekt("trip", trip["id"]).get("display_config") or {}
        api.setze_placements(trip["id"], mit_form_roh(dc.get("placements")))
    return trip["id"], trip["name"]


def _bereite_compare(api, tag, angelegt, orte_anzahl=3, konfig=False,
                     email_format="full") -> tuple[str, str]:
    ids = []
    for ort in baue_orte(tag, orte_anzahl):
        ids.append(api.lege_ort_an(ort))
        angelegt["orte"].append(ort["id"])
    preset = baue_preset(tag, ids, email_format)
    preset_id = api.lege_preset_an(preset)
    angelegt["preset"].append(preset_id)
    if konfig:  # #3260 S1d2: Read-Modify-Write, Roh-Form fuer Vergleichstabelle und Stundenverlauf
        dc = api.lies_objekt("compare", preset_id).get("display_config") or {}
        api.setze_placements(preset_id, mit_form_roh(dc.get("placements"), stellen=("email", "hourly")),
                             kind="vergleich")
    return preset_id, preset["name"]


def _schreibe_privat(datei: Path, inhalt) -> str:
    fd = os.open(datei, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(inhalt, f, ensure_ascii=False)
    return str(datei)


def _lege_konfig_ab(api, pfad, oid, ordner, tag, orte_anzahl) -> dict:
    """Gespeichertes Objekt (+ Compare-Ortsnamen) in den privaten Sitzungsordner legen."""
    extra = {"konfig_pfad": _schreibe_privat(Path(ordner) / "konfig.json", api.lies_objekt(pfad, oid))}
    if pfad == "compare":
        orte = {o["id"]: o["name"] for o in baue_orte(tag, orte_anzahl)}
        extra["orte_pfad"] = _schreibe_privat(Path(ordner) / "orte.json", orte)
    return extra


def _pruefe_mail(pfad, oid, betreff, *, api, runner, tag, lang, konfig, orte_anzahl) -> tuple:
    """Validator-Lauf; mit --konfig vorher Objekt lesen, Ordner (0700) im finally loeschen."""
    ordner = tempfile.mkdtemp(prefix="gzm-konfig-") if konfig else None
    try:
        extra = {}
        if konfig:
            try:
                extra = _lege_konfig_ab(api, pfad, oid, ordner, tag, orte_anzahl)
            except (StagingFehler, OSError) as exc:
                print(f"FAIL {pfad}: gespeichertes Objekt nicht lesbar - {exc}", file=sys.stderr)
                return ("umgebung", None)
            if lang != "en":  # Mail gehoert nachweislich dem Wegwerf-Nutzer dieses Laufs
                extra["to_contains"] = f"+{tag}@"
        code = runner(baue_validator_aufruf(pfad, betreff, lang, **extra))
    finally:
        if ordner:
            shutil.rmtree(ordner, ignore_errors=True)
    print(f"{'PASS' if code == 0 else 'FAIL'} {pfad}: Betreff-Marker '{betreff}', Validator Exit {code}")
    return ("validator", code)


def _pruefe_abweichung(pfad, oid, *, api, runner, tag, lang) -> tuple:
    """#3626: S1-Pruefer immer mit frisch gelesenem Objekt (--konfig, Ordner 0700) und --kontext;
    Marker ``GZM <tag>`` (Vergleich: Ortsnamen, nie Preset-Name); Mailtyp als Runner-Parameter."""
    objekt, _kind, kontext = _ABWEICHUNG[pfad]
    ordner = tempfile.mkdtemp(prefix="gzm-konfig-")
    try:
        try:
            konfig_pfad = _schreibe_privat(Path(ordner) / "konfig.json", api.lies_objekt(objekt, oid))
        except (StagingFehler, OSError) as exc:
            print(f"FAIL {pfad}: gespeichertes Objekt nicht lesbar - {exc}", file=sys.stderr)
            return ("umgebung", None)
        argv = baue_validator_aufruf(pfad, baue_trip_name(tag), lang, konfig_pfad=konfig_pfad,
                                     to_contains=None if lang == "en" else f"+{tag}@",
                                     kontext=kontext)
        code = runner(argv, mail_type=_VALIDATOREN[pfad][1])
    finally:
        shutil.rmtree(ordner, ignore_errors=True)
    print(f"{'PASS' if code == 0 else 'FAIL'} {pfad}: Betreff-Marker '{baue_trip_name(tag)}', "
          f"Validator Exit {code}")
    return ("validator", code)


def _fahre_abweichung(pfad, *, api, runner, tag, heute, angelegt, lang) -> tuple:
    """#3626: Objekt anlegen, Test-Alarm ueber die Go-API, nur mit ``email`` gesendet pruefen."""
    objekt, kind, _kontext = _ABWEICHUNG[pfad]
    try:
        if objekt == "trip":
            oid, _ = _bereite_trip(api, tag, heute, angelegt, "full")
        else:
            oid, _ = _bereite_compare(api, tag, angelegt)
    except (StagingFehler, OSError) as exc:
        print(f"FAIL {pfad}: Anlegen gescheitert - {exc}", file=sys.stderr)
        return ("umgebung", None)
    try:
        antwort = api.sende_testalarm(kind, oid)
    except ZeitueberschreitungFehler as exc:
        print(f"FAIL {pfad}: Zeitueberschreitung beim Ausloesen ({exc}) - nicht abgelehnt, "
              f"die Mail kann noch eintreffen", file=sys.stderr)
        return ("zeitueberschreitung", None)
    except (StagingFehler, OSError) as exc:
        print(f"FAIL {pfad}: Versand abgelehnt - {exc}", file=sys.stderr)
        return ("versand_abgelehnt", None)
    kanaele = antwort.get("sent_channels")
    if not isinstance(kanaele, list) or "email" not in kanaele:
        print(f"FAIL {pfad}: Versand abgelehnt - kein email in sent_channels "
              f"(status={_kennung(antwort) or '?'})", file=sys.stderr)
        return ("versand_abgelehnt", None)
    return _pruefe_abweichung(pfad, oid, api=api, runner=runner, tag=tag, lang=lang)


def _fahre_pfad(pfad, *, api, runner, tag, report_type, heute, angelegt, email_format,
                lang="de", orte_anzahl=3, konfig=False, ort="alpen") -> tuple:
    if pfad in _ABWEICHUNG:
        return _fahre_abweichung(pfad, api=api, runner=runner, tag=tag, heute=heute,
                                 angelegt=angelegt, lang=lang)
    if pfad == "compare" and email_format != "full":
        konfig = True  # #3354: das Format wird nur gegen das Soll aus --konfig geprueft
    try:
        if pfad == "trip":
            oid, betreff = _bereite_trip(api, tag, heute, angelegt, email_format, konfig, ort)
        else:
            oid, betreff = _bereite_compare(api, tag, angelegt, orte_anzahl, konfig, email_format)
    except (StagingFehler, OSError) as exc:
        print(f"FAIL {pfad}: Anlegen gescheitert - {exc}", file=sys.stderr)
        return ("umgebung", None)
    try:
        antwort = api.sende_einzelversand(pfad, oid, report_type)
    except KernAuthFehler as exc:
        print(f"FAIL {pfad}: {exc}", file=sys.stderr)
        return ("core_401", None)
    except (StagingFehler, OSError) as exc:
        print(f"FAIL {pfad}: Versand abgelehnt - {exc}", file=sys.stderr)
        return ("versand_abgelehnt", None)
    if antwort.get("sent") is not True:
        print(f"FAIL {pfad}: Versand nicht erfolgt (status={_kennung(antwort) or '?'})", file=sys.stderr)
        return ("versand_abgelehnt", None)
    return _pruefe_mail(pfad, oid, betreff, api=api, runner=runner, tag=tag, lang=lang,
                        konfig=konfig, orte_anzahl=orte_anzahl)


def _loesche(funktion, art, oid) -> bool:
    try:
        funktion(oid)
        return True
    except Exception as exc:  # Aufraeumen darf nicht abbrechen
        print(f"WARNUNG: {art} {oid} nicht geloescht ({type(exc).__name__})", file=sys.stderr)
        return False


def _raeume_auf_en(api, angelegt) -> bool:
    """en-Pfad (#2830): nur die selbst angelegten Objekte weg, der Nutzer ``en`` bleibt bestehen."""
    uebrig = {art: [oid for oid in angelegt[art] if not _loesche(funktion, name, oid)]
              for art, name, funktion in (("preset", "Preset", api.loesche_preset),
                                          ("orte", "Ort", api.loesche_ort),
                                          ("trip", "Trip", api.loesche_trip))}
    print(f"Nutzer en ({api.nutzer_id or 'nicht angemeldet'}) bleibt bestehen, er wird nie geloescht")
    if any(uebrig.values()):
        print(f"WARNUNG: eigene Objekte beim Nutzer en uebrig geblieben, von Hand entfernen - "
              f"Trip: {uebrig['trip']}, Orte: {uebrig['orte']}, Preset: {uebrig['preset']}",
              file=sys.stderr)
        return False
    return True


def _raeume_auf(api, angelegt, aufraeumen=True, lang="de") -> bool:
    kennung = getattr(api, "nutzer_id", None)
    if not aufraeumen:
        print(f"--ohne-cleanup: nichts geloescht. Nutzer-Kennung: {kennung}, Objekte: {angelegt}")
        return True
    if lang == "en":
        return _raeume_auf_en(api, angelegt)
    ok = all([_loesche(api.loesche_preset, "Preset", p) for p in angelegt["preset"]]
             + [_loesche(api.loesche_ort, "Ort", o) for o in angelegt["orte"]]
             + [_loesche(api.loesche_trip, "Trip", t) for t in angelegt["trip"]])
    try:
        api.loesche_nutzer()
    except Exception as exc:
        print(f"WARNUNG: Wegwerf-Nutzer nicht geloescht ({type(exc).__name__}) - "
              f"uebrig geblieben: {kennung or 'unbekannt'}", file=sys.stderr)
        return False
    if kennung is not None:
        print(f"Wegwerf-Nutzer geloescht: {kennung}")
    if not ok:
        print(f"WARNUNG: Reste beim Nutzer {kennung} (Nutzer selbst geloescht)", file=sys.stderr)
    return ok


def _melde_nutzer_an(api, tag, lang, en_zugang):
    """de: Wegwerf-Nutzer registrieren; en: festen Nutzer anmelden. None = ok, sonst Abbruch-Ausgang."""
    try:
        if lang == "en":
            nutzer = api.melde_an(*en_zugang)
            print(f"Nutzer en {nutzer} angemeldet (keine Registrierung)")
        else:
            nutzer = api.registriere(baue_plus_adresse(tag))
            print(f"Wegwerf-Nutzer {nutzer} ({baue_plus_adresse(tag)}) angelegt und bestaetigt")
    except (StagingFehler, OSError) as exc:
        if lang == "en":
            print(f"Abbruch: Login des Nutzers en abgelehnt - {exc}", file=sys.stderr)
            return ("login_abgelehnt", None)
        print(f"Abbruch: Registrierung abgelehnt - {exc}", file=sys.stderr)
        return ("registrierung_abgelehnt", None)
    return None


def fuehre_lauf(pfade, *, api, validator_runner, tag, report_type="morning", heute=None,
                email_format="full", aufraeumen=True, lang="de", en_zugang=None,
                orte_anzahl=3, konfig=False, ort="alpen") -> int:
    heute = heute or date.today()
    angelegt = {"preset": [], "orte": [], "trip": []}
    ausgaenge = []
    try:
        abbruch = _melde_nutzer_an(api, tag, lang, en_zugang)
        if abbruch is not None:
            ausgaenge.append(abbruch)
        else:
            for pfad in pfade:
                ausgaenge.append(_fahre_pfad(pfad, api=api, runner=validator_runner, tag=tag,
                                             report_type=report_type, heute=heute,
                                             angelegt=angelegt, email_format=email_format,
                                             lang=lang, orte_anzahl=orte_anzahl,
                                             konfig=konfig, ort=ort))
    finally:
        if not _raeume_auf(api, angelegt, aufraeumen, lang):
            ausgaenge.append(("aufraeumen_fehlgeschlagen", None))
    return bestimme_exit(ausgaenge)


# ---------------------------------------------------------------------------
# Echter Validator-Rand: auf die Mail warten, dann Validator-Unterprozess
# ---------------------------------------------------------------------------

def _mail_da(imap, marker: str, mail_type: str, letzte: int = 40) -> bool:
    for uid in reversed(pw._alle_uids(imap)[-letzte:]):
        _, d = imap.uid("FETCH", str(uid), "(BODY.PEEK[HEADER.FIELDS (SUBJECT X-GZ-MAIL-TYPE)])")
        kopf = message_from_bytes(next((t[1] for t in d if isinstance(t, tuple)), b""))
        typ = (kopf.get("X-GZ-Mail-Type") or "").strip().lower()
        if marker in pw._betreff(kopf) and typ == mail_type:
            return True
    return False


def echter_validator_runner(env: dict, timeout: int, schlaf=time.sleep, imap_factory=None):
    """Pollt das Test-Postfach bis die Mail mit dem Betreff-Marker da ist, dann EIN Validator-Lauf."""
    imap_factory = imap_factory or pw._imap_factory(env)
    kind_env = {**os.environ, **{k: v for k, v in env.items()
                                 if k.startswith(("GZ_TEST_IMAP_", "GZ_IMAP_HOST", "GZ_IMAP_PORT"))}}

    def runner(argv, mail_type=None) -> int:
        """``mail_type`` (#3626) vor ``--mail-type`` im argv: der S1-Pruefer kennt die Option nicht."""
        marker = argv[argv.index("--subject-contains") + 1]
        mail_type = mail_type or argv[argv.index("--mail-type") + 1]
        gewartet = 0
        while not pw._mit_imap(imap_factory, lambda im: _mail_da(im, marker, mail_type)):
            if gewartet >= timeout:
                print(f"Mail mit Betreff-Marker '{marker}' nach {timeout} s nicht im Postfach",
                      file=sys.stderr)
                return 1
            schlaf(pw.INTERVALL_S)
            gewartet += pw.INTERVALL_S
        sys.stdout.flush()
        return subprocess.run(argv, cwd=REPO_ROOT, env=kind_env).returncode
    return runner


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def _argumente(argv):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--typ", choices=("trip", "compare", "beide", "deviation", "deviation-trip",
                                     "deviation-compare"), required=True)
    p.add_argument("--report-type", choices=("morning", "evening"), default="morning")
    p.add_argument("--format", choices=("full", "compact"), default="full", dest="email_format")
    p.add_argument("--timeout", type=int, default=EINZELVERSAND_TIMEOUT_S)
    p.add_argument("--ohne-cleanup", action="store_true", help="nur Fehlersuche: nichts loeschen")
    p.add_argument("--lang", choices=("de", "en"), default="de",
                   help="eine Sprache je Aufruf; en = fester Staging-Nutzer en (#2830)")
    p.add_argument("--orte-anzahl", type=int, choices=(1, 3), default=3,
                   help="Orte des Wegwerf-Vergleichs (#3037)")
    p.add_argument("--ort", choices=tuple(_TRIP_ORTE), default="alpen",
                   help="Ort des Wegwerf-Trips; west = westlich von UTC (#4008)")
    p.add_argument("--konfig", action="store_true",
                   help="gespeichertes Objekt per API lesen und dem Validator als --konfig reichen")
    return p.parse_args(argv)


def main(argv=None, *, transport=None, helfer_transport=None, validator_runner=None) -> int:
    """Netzrand injizierbar (Tests); ohne Angaben gelten echtes HTTP, IMAP und Validator."""
    try:
        args = _argumente(argv)
    except SystemExit as exc:
        return 2 if exc.code else 0
    env = pw._lade_env()
    en = args.lang == "en"
    pflicht = (PFLICHT_EN if en else PFLICHT) + (PFLICHT_IMAP if validator_runner is None else ())
    fehlend = [k for k in pflicht if not env.get(k)]
    if fehlend:
        print(f"Zugangsdaten fehlen: {', '.join(fehlend)}", file=sys.stderr)
        return 2
    basis = (env.get("GZ_STAGING_BASE_URL", STANDARD_BASIS), env.get("GZ_STAGING_CORE_URL", STANDARD_KERN),
             env["GZ_CORE_SHARED_SECRET"], transport or SitzungsTransport())
    if en:
        api = EnMailApi(*basis, kern_timeout=args.timeout)
    else:
        api = MailApi(*basis, helfer_transport=helfer_transport or pw.http_transport(),
                      helfer_zugang=(env["GZ_AUTH_USER"], env["GZ_AUTH_PASS"]),
                      kern_timeout=args.timeout)
    en_zugang = (env["GZ_E2E_EN_USER"], env["GZ_E2E_EN_PASS"]) if en else None
    runner = validator_runner or echter_validator_runner(env, max(args.timeout, EINZELVERSAND_TIMEOUT_S))
    pfade = _TYP_PFADE.get(args.typ, [args.typ])
    from zoneinfo import ZoneInfo
    return fuehre_lauf(pfade, api=api, validator_runner=runner, tag=baue_mail_tag(),
                       report_type=args.report_type, heute=datetime.now(ZoneInfo("Europe/Vienna")).date(),
                       email_format=args.email_format, aufraeumen=not args.ohne_cleanup,
                       lang=args.lang, en_zugang=en_zugang, orte_anzahl=args.orte_anzahl,
                       konfig=args.konfig, ort=args.ort)


if __name__ == "__main__":
    sys.exit(main())
