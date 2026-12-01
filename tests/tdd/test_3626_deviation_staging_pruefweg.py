"""TDD RED -- Abweichungs-Alarm auf Staging auslösen und prüfen (#3626, Epic #3585, Scheibe S2).

Spec: docs/specs/modules/feat_3626_s2_deviation_staging_pruefweg.md (AC-1..AC-6)

Prüfling: ``.claude/tools/staging_mail_pruefen.py`` (geladen über ``_werkzeug`` des
Bestandstests ``tests/tdd/test_staging_mail_pruefweg.py``). Netzrand injiziert: ein
kleines Ersatz-Staging auf Loopback (Go-API mit Cookie-Sitzung, Kern unter dem Präfix
``/kern-weg``, damit jeder Kern-Aufruf sichtbar wird), ein aufzeichnender Prüfer-Runner
und eine imaplib-artige Postfach-Attrappe (``_Postfach`` des Bestandstests). Kein Mock,
kein patch, kein Netz.

Von diesen Tests festgelegte Schnittstelle (GREEN baut genau diese)
--------------------------------------------------------------------
CLI ``main(argv, *, transport=None, helfer_transport=None, validator_runner=None)``:
    ``--typ deviation``          -> Pfade ``["deviation-trip", "deviation-compare"]`` (in dieser Reihenfolge)
    ``--typ deviation-trip``     -> nur ``["deviation-trip"]``
    ``--typ deviation-compare``  -> nur ``["deviation-compare"]``
    ``trip|compare|beide`` unverändert (Kern-Einzelversand, alte Prüfer).
``fuehre_lauf(pfade, *, api, validator_runner, tag, ..., lang="de", en_zugang=None)``
    nimmt die Pfadnamen ``"deviation-trip"`` und ``"deviation-compare"`` an.
``_VALIDATOREN["deviation-trip"] == _VALIDATOREN["deviation-compare"]
    == ("deviation_alert_mail_validator.py", "deviation-alert")``.
``MailApi.sende_testalarm(kind, objekt_id) -> dict``
    ``kind`` in ``{"route", "vergleich"}``; ``POST {basis}/api/briefings/{id}/test-alert?kind=<kind>``
    über den GO-API-Transport mit der Sitzung (Cookie) des angemeldeten Nutzers -- nie am Kern
    (kein ``X-GZ-Core-Auth``, kein ``/api/scheduler``), nie eine ``user_id`` im Query, die nicht
    der Sitzungsnutzer ist. Ohne angemeldeten Nutzer bzw. Nutzer ``default``: ``StagingFehler``
    ohne Anfrage. HTTP-Fehler -> ``StagingFehler``. Antwort ist das JSON des Endpunkts
    (``{"status","kind","id","sent_channels":[...],"skipped_channels","failed_channels"}``).
Ablauf je Abweichungs-Pfad: Objekt anlegen (Trip ``baue_trip_fuer_mail`` bzw. Orte + Preset),
    ``sende_testalarm("route"|"vergleich", id)``; fehlt ``"email"`` in ``sent_channels`` oder
    scheitert der Aufruf -> Ausgang ``("versand_abgelehnt", None)`` (Exit 1, Meldung
    „Versand abgelehnt“ auf stderr), KEIN Prüferlauf. Sonst Prüferlauf.
Prüfer-Runner: ``validator_runner(argv, mail_type="deviation-alert")`` -- der Mailtyp kommt als
    Schlüsselwort-Parameter aus dem Tabelleneintrag, NICHT aus ``--mail-type`` im argv (der
    S1-Prüfer lehnt ``--mail-type`` ab). Die alten Pfade rufen den Runner weiter nur mit argv.
    ``echter_validator_runner(...)`` liefert einen Runner ``runner(argv, mail_type=None)``:
    ``mail_type`` vor ``--mail-type`` im argv.
``baue_validator_aufruf(pfad, betreff, lang="de", konfig_pfad=None, orte_pfad=None,
    to_contains=None, kontext=None)`` -- neues Schlüsselwort ``kontext`` hängt ``--kontext`` an;
    für ``deviation-*`` entfällt ``--mail-type``, alte Pfade bleiben byte-gleich.
Prüfer-argv im Abweichungs-Pfad: Skript endet auf
    ``deviation_alert_mail_validator.py``; ``--subject-contains "GZM <tag>"`` (auch beim Vergleich,
    nie der Preset-Name); ``--konfig <Datei>`` IMMER (auch ohne Werkzeug-Option ``--konfig``),
    Datei in privatem Ordner (0700, Datei 0600) mit dem per GET frisch gelesenen Objekt;
    ``--kontext trip|vergleich``; de: ``--to-contains +<tag>@``; en: ``--lang en --to-contains +en@``;
    niemals ``--mail-type``, niemals ``--orte`` (und keine ``orte.json`` im Ordner).
Aufräumen und Exit unverändert (``bestimme_exit``; en: Nutzer bleibt, nur eigene Objekte weg).
"""
from __future__ import annotations

import json
import os
import re
import secrets
import stat
import sys
import threading
import time
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from tests.tdd.test_staging_mail_pruefweg import (  # noqa: F401
    CORE_SECRET, EN_PASS, EN_UID, HELFER_PASS, HELFER_USER, _Postfach, _env, _werkzeug,
)

PRUEFER = "deviation_alert_mail_validator.py"
KERN_PRAEFIX = "/kern-weg"
_SAMMLUNG = {"route": "trips", "vergleich": "presets"}


# ---------------------------------------------------------------------------
# Ersatz-Staging: Go-API (Cookie-Sitzung) und Kern unter /kern-weg
# ---------------------------------------------------------------------------

class _DevStaging:
    def __init__(self):
        self.users: dict[str, dict] = {}
        self.log: list[tuple] = []          # (sid, methode, pfad)
        self.testalarme: list[dict] = []    # {"sid","oid","query","headers"}
        self.kern: list[dict] = []          # jeder Aufruf unter /kern-weg
        self.testalarm_antwort = None       # (status, body) erzwingt eine Antwort
        self.testalarm_verzoegerung = 0.0   # Sekunden bis zur Test-Alarm-Antwort (F001)
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _antwort(self, status, body, cookie=None):
                roh = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(roh)))
                if cookie:
                    self.send_header("Set-Cookie", f"sid={cookie}; Path=/")
                self.end_headers()
                self.wfile.write(roh)

            def _handle(self, methode):
                teile = urlsplit(self.path)
                pfad, query = teile.path, parse_qs(teile.query)
                laenge = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(laenge) or b"{}") if laenge else {}
                sid = ""
                for c in (self.headers.get("Cookie") or "").split(";"):
                    if c.strip().startswith("sid="):
                        sid = c.strip()[4:]
                outer.log.append((sid, methode, pfad))
                u = outer.users
                if pfad.startswith(KERN_PRAEFIX):
                    return self._kern(pfad[len(KERN_PRAEFIX):], query)
                if pfad == "/api/auth/login":
                    if body.get("username") == HELFER_USER:
                        return self._antwort(200, {}, cookie="helfer") \
                            if body.get("password") == HELFER_PASS else self._antwort(401, {"error": "bad"})
                    n = u.get(body.get("username"))
                    if not n or n["pw"] != body.get("password"):
                        return self._antwort(401, {"error": "bad"})
                    if not n["verified"]:
                        return self._antwort(403, {"error": "email_not_verified"})
                    return self._antwort(200, {"id": body["username"]}, cookie=body["username"])
                if pfad == "/api/auth/register":
                    uid = "u-" + secrets.token_hex(4)
                    u[uid] = {"pw": body["password"], "email": body["email"], "verified": False,
                              "trips": {}, "locations": {}, "presets": {}, "token": secrets.token_hex(4)}
                    return self._antwort(201, {"id": uid})
                if pfad == "/api/auth/verify-email/staging-token":
                    if sid != "helfer":
                        return self._antwort(403, {"error": "forbidden"})
                    return self._antwort(200, {"token": u[body["username"]]["token"]})
                if pfad == "/api/auth/verify-email":
                    n = u.get(body.get("user"))
                    if not n or n["token"] != body.get("token"):
                        return self._antwort(400, {"error": "bad_token"})
                    n["verified"] = True
                    return self._antwort(200, {})
                n = u.get(sid)
                if n is None:
                    return self._antwort(401, {"error": "unauthorized"})
                if pfad == "/api/auth/account/delete":
                    del u[sid]
                    return self._antwort(200, {})
                m = re.fullmatch(r"/api/briefings/([^/]+)/test-alert", pfad)
                if methode == "POST" and m:
                    oid = m.group(1)
                    outer.testalarme.append({"sid": sid, "oid": oid, "query": query,
                                             "core_auth": self.headers.get("X-GZ-Core-Auth")})
                    if outer.testalarm_verzoegerung:
                        time.sleep(outer.testalarm_verzoegerung)
                    if outer.testalarm_antwort is not None:
                        return self._antwort(*outer.testalarm_antwort)
                    kind = (query.get("kind") or [""])[0]
                    art = _SAMMLUNG.get(kind)
                    if art is None:
                        return self._antwort(400, {"code": "kind_required"})
                    if oid not in n[art]:  # wie der user-scoped Loader: fremd/unbekannt -> 404
                        return self._antwort(404, {"code": "not_found"})
                    return self._antwort(200, {"status": "ok", "kind": kind, "id": oid,
                                               "sent_channels": ["email"], "skipped_channels": [],
                                               "failed_channels": []})
                if methode == "PUT" and re.fullmatch(r"/api/briefings/[^/]+/placements", pfad):
                    oid = pfad.split("/")[3]
                    art = _SAMMLUNG.get((query.get("kind") or [""])[0])
                    if art is None or oid not in n[art]:
                        return self._antwort(404, {"error": "not_found"})
                    alt = n[art][oid]
                    n[art][oid] = {**alt, "display_config": {
                        **(alt.get("display_config") or {}), "placements": body}}
                    return self._antwort(200, {"placements": body})
                for sammlung, praefix in (("trips", "/api/trips"), ("locations", "/api/locations"),
                                          ("presets", "/api/compare/presets")):
                    if methode == "POST" and pfad == praefix:
                        oid = body.get("id") or "p-" + secrets.token_hex(3)
                        n[sammlung][oid] = body
                        return self._antwort(201, {**body, "id": oid})
                    if methode == "GET" and pfad.startswith(praefix + "/"):
                        oid = pfad.rsplit("/", 1)[1]
                        if oid in n[sammlung]:
                            return self._antwort(200, {**n[sammlung][oid], "id": oid})
                        return self._antwort(404, {"error": "not_found"})
                    if methode == "DELETE" and pfad.startswith(praefix + "/"):
                        n[sammlung].pop(pfad.rsplit("/", 1)[1], None)
                        return self._antwort(200, {})
                return self._antwort(404, {"error": "not_found"})

            def _kern(self, pfad, query):
                """Kern-Einzelversand der ALTEN Pfade (trip/compare) bleibt bedienbar."""
                uid = (query.get("user_id") or [""])[0]
                outer.kern.append({"pfad": pfad, "user_id": uid})
                if self.headers.get("X-GZ-Core-Auth") != CORE_SECRET:
                    return self._antwort(401, {"error": "unauthorized"})
                m = re.fullmatch(r"/api/scheduler/(trips|compare-presets)/([^/]+)/send", pfad)
                n = outer.users.get(uid)
                if not m or n is None or (m.group(2) not in n["trips"] and m.group(2) not in n["presets"]):
                    return self._antwort(404, {"error": "not_found"})
                return self._antwort(200, {"status": "ok", "sent": True, "id": m.group(2)})

            do_GET = lambda s: s._handle("GET")        # noqa: E731
            do_POST = lambda s: s._handle("POST")      # noqa: E731
            do_DELETE = lambda s: s._handle("DELETE")  # noqa: E731
            do_PUT = lambda s: s._handle("PUT")        # noqa: E731

        self._srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self._srv.server_address[1]}"
        self.kern_url = self.url + KERN_PRAEFIX
        threading.Thread(target=self._srv.serve_forever, daemon=True).start()

    def schliessen(self):
        self._srv.shutdown()
        self._srv.server_close()

    def api(self, w, transport=None):
        return w.MailApi(self.url, self.kern_url, CORE_SECRET, transport or w.SitzungsTransport(),
                         helfer_transport=w.pw.http_transport(),
                         helfer_zugang=(HELFER_USER, HELFER_PASS))

    def en_api(self, w, transport=None):
        return w.EnMailApi(self.url, self.kern_url, CORE_SECRET, transport or w.SitzungsTransport())

    def seed_en(self) -> str:
        self.users[EN_UID] = {"pw": EN_PASS, "email": "gregor-test+en@henemm.com", "verified": True,
                              "trips": {}, "locations": {}, "presets": {}, "token": "x"}
        return EN_UID

    def gespeichert(self, oid: str) -> dict | None:
        """Objekt so, wie GET es jetzt liefern würde (egal bei welchem Nutzer)."""
        for n in self.users.values():
            for sammlung in ("trips", "presets"):
                if oid in n[sammlung]:
                    return {**n[sammlung][oid], "id": oid}
        return None

    def konto_loeschungen(self) -> list[tuple]:
        return [e for e in self.log if e[2].endswith("/account/delete")]


@pytest.fixture
def staging():
    s = _DevStaging()
    yield s
    s.schliessen()


class _DevRunner:
    """Prüfer-Ersatz: zeichnet argv und Mailtyp auf, hält --konfig-Datei und Rechte fest."""

    def __init__(self, staging=None, exit_code=0, fehler: Exception | None = None):
        self.staging = staging
        self.exit_code = exit_code
        self.fehler = fehler
        self.aufrufe: list[list[str]] = []
        self.mail_types: list = []
        self.konfig: list[dict] = []
        self.soll: list = []                # gespeichertes Objekt zum Aufrufzeitpunkt
        self.modi: list[tuple] = []         # (Ordnermodus, Dateimodus)
        self.ordner_inhalt: list[set] = []
        self.ordner: list[Path] = []

    def __call__(self, argv, mail_type=None):
        self.aufrufe.append(list(argv))
        self.mail_types.append(mail_type)
        if "--konfig" in argv:
            kp = Path(argv[argv.index("--konfig") + 1])
            daten = json.loads(kp.read_text(encoding="utf-8"))
            self.konfig.append(daten)
            if self.staging is not None:
                self.soll.append(self.staging.gespeichert(daten.get("id")))
            self.modi.append((stat.S_IMODE(os.stat(kp.parent).st_mode), stat.S_IMODE(os.stat(kp).st_mode)))
            self.ordner_inhalt.append({p.name for p in kp.parent.iterdir()})
            self.ordner.append(kp.parent)
        if self.fehler is not None:
            raise self.fehler
        return self.exit_code


def _wert(argv, flag):
    assert flag in argv, f"{flag} fehlt im Prüfer-Aufruf: {argv}"
    return argv[argv.index(flag) + 1]


def _kinds(staging) -> list[str]:
    return [(t["query"].get("kind") or [""])[0] for t in staging.testalarme]


def _main_env(monkeypatch, tmp_path, w, staging):
    _env(monkeypatch, tmp_path, w)
    monkeypatch.setenv("GZ_STAGING_BASE_URL", staging.url)
    monkeypatch.setenv("GZ_STAGING_CORE_URL", staging.kern_url)


# ---------------------------------------------------------------------------
# AC-1: --typ deviation | deviation-trip | deviation-compare; Alt-Werte unverändert
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("typ,kinds,kontexte", [
    ("deviation", ["route", "vergleich"], ["trip", "vergleich"]),
    ("deviation-trip", ["route"], ["trip"]),
    ("deviation-compare", ["vergleich"], ["vergleich"]),
])
def test_ac1_neue_typ_werte_fahren_die_richtigen_pfade(monkeypatch, tmp_path, staging, typ, kinds, kontexte):
    w = _werkzeug()
    _main_env(monkeypatch, tmp_path, w, staging)
    r = _DevRunner(staging)
    rc = w.main(["--typ", typ], validator_runner=r)
    assert rc == 0, f"--typ {typ} muss angenommen werden und bestehen (heute lehnt argparse ab: Exit {rc})"
    assert _kinds(staging) == kinds
    assert [_wert(a, "--kontext") for a in r.aufrufe] == kontexte
    assert all(any(x.endswith(PRUEFER) for x in a) for a in r.aufrufe)
    assert staging.kern == [], "Abweichungs-Pfade lösen nie am Kern aus"
    assert staging.users == {}


@pytest.mark.parametrize("typ,kern_pfade,pruefer", [
    ("trip", ["trips"], ["briefing_mail_validator.py"]),
    ("compare", ["compare-presets"], ["email_spec_validator.py"]),
    ("beide", ["trips", "compare-presets"], ["briefing_mail_validator.py", "email_spec_validator.py"]),
])
def test_ac1_alte_typ_werte_bleiben_unveraendert(monkeypatch, tmp_path, staging, typ, kern_pfade, pruefer):
    w = _werkzeug()
    _main_env(monkeypatch, tmp_path, w, staging)
    r = _DevRunner(staging)
    assert w.main(["--typ", typ], validator_runner=r) == 0
    assert [k["pfad"].split("/")[3] for k in staging.kern] == kern_pfade
    assert staging.testalarme == []
    for argv, skript in zip(r.aufrufe, pruefer):
        assert any(a.endswith(skript) for a in argv)
        assert "--mail-type" in argv
    assert r.mail_types == [None] * len(pruefer), "alte Pfade rufen den Runner nur mit argv"


def test_ac1_validator_tabelle_kennt_die_abweichungs_pfade():
    w = _werkzeug()
    for pfad in ("deviation-trip", "deviation-compare"):
        assert w.waehle_validator(pfad) == (PRUEFER, "deviation-alert")
    assert w.waehle_validator("trip") == ("briefing_mail_validator.py", "trip-briefing")
    assert w.waehle_validator("compare") == ("email_spec_validator.py", "compare")


# ---------------------------------------------------------------------------
# AC-2: Auslösen über die Go-API mit der Sitzung des Nutzers, kind=route|vergleich
# ---------------------------------------------------------------------------

def test_ac2_sende_testalarm_geht_ueber_go_api_mit_sitzung(staging):
    w = _werkzeug()
    api = staging.api(w)
    uid = api.registriere(w.baue_plus_adresse("ac2-aaaa"))
    api.lege_trip_an({"id": "ac2-trip", "name": "GZM ac2-aaaa", "stages": []})
    api.lege_ort_an({"id": "ac2-ort", "name": "GZM ac2-aaaa Ort 1", "lat": 47.0, "lon": 11.0})
    pid = api.lege_preset_an({"name": "GZM ac2-aaaa Vergleich", "location_ids": ["ac2-ort"]})
    a1 = api.sende_testalarm("route", "ac2-trip")
    a2 = api.sende_testalarm("vergleich", pid)
    assert "email" in a1["sent_channels"] and "email" in a2["sent_channels"]
    route, vergleich = staging.testalarme
    assert (route["oid"], route["query"]["kind"]) == ("ac2-trip", ["route"])
    assert (vergleich["oid"], vergleich["query"]["kind"]) == (pid, ["vergleich"])
    for t in staging.testalarme:
        assert t["sid"] == uid, "Sitzung (Cookie) des angemeldeten Nutzers"
        assert t["core_auth"] is None, "nie mit Kern-Geheimnis"
        assert t["query"].get("user_id") in (None, [uid])
    assert staging.kern == []


def test_ac2_sende_testalarm_ohne_angemeldeten_nutzer_wird_verweigert(staging):
    w = _werkzeug()
    api = staging.api(w)
    with pytest.raises(w.StagingFehler):
        api.sende_testalarm("route", "irgendein-trip")
    assert staging.log == [] and staging.testalarme == []


def test_ac2_zwei_nutzer_loesen_nur_mit_eigener_sitzung_aus(staging):
    w = _werkzeug()
    fremd = staging.api(w)
    fremd_id = fremd.registriere(w.baue_plus_adresse("fremd-3626"))
    fremd.lege_trip_an({"id": "fremd-trip", "name": "Fremder Trip", "stages": []})
    for tag in ("z1-aaaa", "z2-bbbb"):
        assert w.fuehre_lauf(["deviation-trip", "deviation-compare"], api=staging.api(w),
                             validator_runner=_DevRunner(staging), tag=tag) == 0
    sids = [t["sid"] for t in staging.testalarme]
    assert len(sids) == 4 and len(set(sids)) == 2, "je Lauf ein eigener Wegwerf-Nutzer"
    assert sids[0] == sids[1] and sids[2] == sids[3] and sids[0] != sids[2]
    for t in staging.testalarme:
        assert t["sid"] not in (fremd_id, "default", "")
        assert t["query"].get("user_id") in (None, [t["sid"]])
        assert t["oid"] != "fremd-trip"
    assert list(staging.users) == [fremd_id] and "fremd-trip" in staging.users[fremd_id]["trips"]
    assert staging.kern == []


# ---------------------------------------------------------------------------
# AC-3: Antwort ohne "email" in sent_channels bzw. Ablehnung -> Exit 1, kein Prüfer
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("pfad", ["deviation-trip", "deviation-compare"])
@pytest.mark.parametrize("antwort", [
    (200, {"status": "ok", "sent_channels": ["telegram"], "skipped_channels": [], "failed_channels": []}),
    (200, {"status": "ok", "sent_channels": [], "skipped_channels": [], "failed_channels": []}),
    (200, {"status": "ok"}),
    (422, {"code": "keine_alarm_kanaele", "detail": "Keine Alarm-Kanäle"}),
    (429, {"error": "rate_limited"}),
])
def test_ac3_ohne_email_versand_exit_1_ohne_pruefer(staging, capsys, pfad, antwort):
    w = _werkzeug()
    staging.testalarm_antwort = antwort
    r = _DevRunner(staging)
    rc = w.fuehre_lauf([pfad], api=staging.api(w), validator_runner=r, tag="v3-aaaa")
    assert len(staging.testalarme) == 1, "der Test-Alarm muss über die Go-API ausgelöst worden sein"
    assert rc == 1
    assert r.aufrufe == [], "abgelehnter Versand darf keinen Prüfer auf eine ältere Mail loslassen"
    assert "Versand abgelehnt" in capsys.readouterr().err
    assert staging.users == {}, "Aufräumen lief trotzdem"


# ---------------------------------------------------------------------------
# F001 (Adversary): Test-Alarm mit Zeitlimit >= 300 s; Zeitüberschreitung ist keine Ablehnung
# ---------------------------------------------------------------------------

class _ZeitlimitSpur:
    """Echter Sitzungs-Transport des Werkzeugs, der festhält, mit welchem Zeitlimit welche
    Anfrage lief. ``echt``: tatsächlich benutztes Zeitlimit (nur für den Timeout-Test kurz)."""

    def __init__(self, w, echt=None):
        self._basis = w.SitzungsTransport()
        self._echt = echt
        self.angefordert: list = []          # Zeitlimits, die das Werkzeug verlangt
        self.anfragen: list[tuple] = []      # (verlangtes Zeitlimit, Methode, URL)

    def __call__(self, methode, url, headers, body):
        self.anfragen.append((self._basis.zeitlimit, methode, url))
        return self._basis(methode, url, headers, body)

    def mit_zeitlimit(self, zeitlimit):
        self.angefordert.append(zeitlimit)
        basis = self._basis.mit_zeitlimit(self._echt if self._echt is not None else zeitlimit)

        def transport(methode, url, headers, body):
            self.anfragen.append((zeitlimit, methode, url))
            return basis(methode, url, headers, body)
        return transport


def test_f001_testalarm_laeuft_mit_zeitlimit_mindestens_300_s(staging):
    w = _werkzeug()
    spur = _ZeitlimitSpur(w)
    assert w.fuehre_lauf(["deviation-trip", "deviation-compare"], api=staging.api(w, spur),
                         validator_runner=_DevRunner(staging), tag="f1-aaaa") == 0
    alarme = [(t, u) for t, m, u in spur.anfragen if "/test-alert" in u]
    assert len(alarme) == 2 == len(staging.testalarme)
    assert all(t >= 300 for t, _u in alarme), f"Test-Alarm mit zu kurzem Zeitlimit: {alarme}"
    assert w.SitzungsTransport().mit_zeitlimit(w.TESTALARM_TIMEOUT_S).zeitlimit >= 300
    assert w.SitzungsTransport().zeitlimit < 300, "nur der Test-Alarm bekommt das lange Limit"


@pytest.mark.parametrize("pfad", ["deviation-trip", "deviation-compare"])
def test_f001_zeitueberschreitung_ist_keine_ablehnung(staging, capsys, pfad):
    w = _werkzeug()
    staging.testalarm_verzoegerung = 1.5
    r = _DevRunner(staging)
    rc = w.fuehre_lauf([pfad], api=staging.api(w, _ZeitlimitSpur(w, echt=0.3)),
                       validator_runner=r, tag="f1-bbbb")
    err = capsys.readouterr().err
    assert len(staging.testalarme) == 1
    assert rc == 1
    assert r.aufrufe == [], "ohne Antwort kein Prüferlauf"
    assert "Versand abgelehnt" not in err, err
    assert "Zeitueberschreitung beim Ausloesen" in err, err
    assert staging.users == {} and len(staging.konto_loeschungen()) == 1, "Aufräumen lief"


class _VerbindungsZeitlimitOpener:
    """Opener-Rand, der wie urllib bei Zeitüberschreitung im Verbindungsaufbau antwortet:
    ``urllib.error.URLError`` mit ``TimeoutError`` als Grund (statt rohem ``TimeoutError``)."""

    def __init__(self):
        self.urls: list[str] = []

    def open(self, req, timeout=None):
        self.urls.append(req.full_url)
        raise urllib.error.URLError(TimeoutError("timed out"))


class _UrlErrorZeitlimitTransport:
    """Echter Sitzungs-Transport; nur der lange Test-Alarm-Rand läuft über den Opener oben."""

    def __init__(self, w):
        self._basis = w.SitzungsTransport()
        self._w = w
        self.opener = _VerbindungsZeitlimitOpener()

    def __call__(self, methode, url, headers, body):
        return self._basis(methode, url, headers, body)

    def mit_zeitlimit(self, zeitlimit):
        return self._w.SitzungsTransport(zeitlimit, opener=self.opener)


@pytest.mark.parametrize("pfad", ["deviation-trip", "deviation-compare"])
def test_f003_urlerror_mit_timeout_grund_ist_zeitueberschreitung(staging, capsys, pfad):
    """F003: urllib meldet einen Verbindungs-Timeout als URLError(reason=TimeoutError);
    auch das ist eine Zeitüberschreitung, kein abgelehnter Versand."""
    w = _werkzeug()
    assert w._ist_zeitueberschreitung(urllib.error.URLError(TimeoutError("timed out")))
    assert not w._ist_zeitueberschreitung(urllib.error.URLError(ConnectionRefusedError("refused")))
    transport = _UrlErrorZeitlimitTransport(w)
    r = _DevRunner(staging)
    rc = w.fuehre_lauf([pfad], api=staging.api(w, transport), validator_runner=r, tag="f3-aaaa")
    err = capsys.readouterr().err
    assert [u for u in transport.opener.urls if "/test-alert" in u], "Test-Alarm wurde versucht"
    assert rc == 1
    assert r.aufrufe == [], "ohne Antwort kein Prüferlauf"
    assert "Versand abgelehnt" not in err, err
    assert "Zeitueberschreitung beim Ausloesen" in err, err
    assert staging.users == {} and len(staging.konto_loeschungen()) == 1, "Aufräumen lief"


def test_f004_sitzungs_zeitlimit_standard_60_s_und_unveraendert():
    w = _werkzeug()
    original = w.SitzungsTransport()
    assert original.zeitlimit == 60
    lang = original.mit_zeitlimit(300)
    assert lang.zeitlimit == 300
    assert original.zeitlimit == 60, "mit_zeitlimit darf das Original nicht verändern"


def test_f005_testalarm_ohne_mit_zeitlimit_wird_ohne_anfrage_verweigert(staging):
    """F005: ein einfacher Funktions-Transport (ohne ``mit_zeitlimit``) würde den Test-Alarm
    mit dem kurzen Standard-Zeitlimit auslösen; das wird vor jeder Anfrage verweigert."""
    w = _werkzeug()
    transport = w.pw.http_transport()
    assert not hasattr(transport, "mit_zeitlimit")
    api = staging.api(w, transport)
    api.registriere(w.baue_plus_adresse("f5-aaaa"))
    api.lege_trip_an({"id": "f5-trip", "name": "GZM f5-aaaa", "stages": []})
    vorher = list(staging.log)
    with pytest.raises(w.StagingFehler) as info:
        api.sende_testalarm("route", "f5-trip")
    assert not isinstance(info.value, w.ZeitueberschreitungFehler)
    assert staging.testalarme == []
    assert staging.log == vorher, "keine Anfrage ohne langen Sitzungs-Transport"


# ---------------------------------------------------------------------------
# AC-4: Marker GZM <tag> + X-GZ-Mail-Type deviation-alert; ohne Mail Exit 1
# ---------------------------------------------------------------------------

def _attrappe(spur: Path, marker: str) -> list[str]:
    """Echter Unterprozess statt Prüfer, OHNE --mail-type: Spur schreiben, Exit 3."""
    code = "import pathlib, sys; pathlib.Path(sys.argv[1]).write_text('lief'); sys.exit(3)"
    return [sys.executable, "-c", code, str(spur), "--subject-contains", marker]


def test_ac4_runner_nimmt_nur_mail_mit_tag_und_deviation_alert(tmp_path):
    w = _werkzeug()
    box = _Postfach()
    box.lege_ab("[TEST] [GZM t-anders] Etappe 1: 2 Änderungen", "deviation-alert")   # fremder Tag
    box.lege_ab("[TEST] Abweichung ohne Marker", "deviation-alert")                  # ohne Tag
    box.lege_ab("[GZM t-dev] Morgen-Briefing", "trip-briefing")                     # falscher Typ
    schlaefe = []

    def schlaf(s):
        assert not (tmp_path / "spur").exists(), "Prüfer lief, bevor die passende Mail da war"
        schlaefe.append(s)
        if len(schlaefe) == 1:
            box.lege_ab("[TEST] [GZM t-dev Ort 1, GZM t-dev Ort 2] 2 Änderungen", "deviation-alert")

    runner = w.echter_validator_runner({}, timeout=600, schlaf=schlaf, imap_factory=box.fabrik)
    rc = runner(_attrappe(tmp_path / "spur", "GZM t-dev"), mail_type="deviation-alert")
    assert rc == 3, "Exit des Prüfers wird unverändert durchgereicht"
    assert (tmp_path / "spur").read_text() == "lief"
    assert len(schlaefe) == 1


def test_ac4_ohne_passende_mail_bis_timeout_exit_1(tmp_path, capsys):
    w = _werkzeug()
    box = _Postfach()
    box.lege_ab("[TEST] [GZM t-anders] 1 Änderung", "deviation-alert")
    box.lege_ab("[GZM t-dev] Morgen-Briefing", "trip-briefing")
    schlaefe = []
    runner = w.echter_validator_runner({}, timeout=30, schlaf=schlaefe.append, imap_factory=box.fabrik)
    rc = runner(_attrappe(tmp_path / "spur", "GZM t-dev"), mail_type="deviation-alert")
    assert rc == 1
    assert not (tmp_path / "spur").exists()
    assert sum(schlaefe) == 30
    assert "GZM t-dev" in capsys.readouterr().err


@pytest.mark.parametrize("pfad", ["deviation-trip", "deviation-compare"])
def test_ac4_marker_ist_gzm_tag_nie_preset_name_und_mailtyp_als_parameter(staging, pfad):
    w = _werkzeug()
    tag = "m4-aaaa"
    r = _DevRunner(staging)
    assert w.fuehre_lauf([pfad], api=staging.api(w), validator_runner=r, tag=tag) == 0
    (argv,) = r.aufrufe
    assert _wert(argv, "--subject-contains") == f"GZM {tag}"
    assert _wert(argv, "--subject-contains") != w.baue_preset(tag, [])["name"]
    assert r.mail_types == ["deviation-alert"]


# ---------------------------------------------------------------------------
# AC-5: Prüfer-Aufruf mit --konfig (frisch gelesen, privat), --kontext, To-Filter
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("pfad,kontext", [("deviation-trip", "trip"), ("deviation-compare", "vergleich")])
def test_ac5_pruefer_aufruf_de(staging, pfad, kontext):
    w = _werkzeug()
    tag = "a5-aaaa"
    r = _DevRunner(staging)
    assert w.fuehre_lauf([pfad], api=staging.api(w), validator_runner=r, tag=tag) == 0
    (argv,) = r.aufrufe
    assert any(a.endswith(PRUEFER) for a in argv)
    assert "--mail-type" not in argv and "--orte" not in argv
    assert _wert(argv, "--kontext") == kontext
    assert _wert(argv, "--to-contains") == f"+{tag}@"
    assert "--lang" not in argv or _wert(argv, "--lang") == "de"
    assert _wert(argv, "--subject-contains") == f"GZM {tag}"
    (konfig,) = r.konfig
    (soll,) = r.soll
    assert soll is not None and konfig == soll, "--konfig ist das gespeicherte Objekt (GET)"
    assert r.modi == [(0o700, 0o600)]
    assert "orte.json" not in r.ordner_inhalt[0], "im Abweichungs-Pfad keine orte.json"
    assert not r.ordner[0].exists(), "privater Ordner nach dem Lauf entfernt"


@pytest.mark.parametrize("pfad,kontext", [("deviation-trip", "trip"), ("deviation-compare", "vergleich")])
def test_ac5_pruefer_aufruf_en(staging, pfad, kontext):
    w = _werkzeug()
    staging.seed_en()
    tag = "a5-eeee"
    r = _DevRunner(staging)
    assert w.fuehre_lauf([pfad], api=staging.en_api(w), validator_runner=r, tag=tag,
                         lang="en", en_zugang=(EN_UID, EN_PASS)) == 0
    (argv,) = r.aufrufe
    assert "--mail-type" not in argv and "--orte" not in argv
    assert _wert(argv, "--lang") == "en" and _wert(argv, "--to-contains") == "+en@"
    assert _wert(argv, "--kontext") == kontext
    assert _wert(argv, "--subject-contains") == f"GZM {tag}"
    (konfig,) = r.konfig
    assert konfig == r.soll[0]
    assert r.modi == [(0o700, 0o600)]
    assert [t["sid"] for t in staging.testalarme] == [EN_UID]


def test_ac5_baue_validator_aufruf_abweichung_ohne_mail_type():
    w = _werkzeug()
    argv = w.baue_validator_aufruf("deviation-trip", "GZM x1", konfig_pfad="/k.json",
                                   to_contains="+x1@", kontext="trip")
    assert any(a.endswith(PRUEFER) for a in argv)
    assert "--mail-type" not in argv
    assert _wert(argv, "--konfig") == "/k.json" and _wert(argv, "--kontext") == "trip"
    alt = w.baue_validator_aufruf("trip", "GZM x1")
    assert _wert(alt, "--mail-type") == "trip-briefing", "alter Pfad unverändert"


# ---------------------------------------------------------------------------
# AC-6: Aufräumen und Exit-Codes (grün, Prüfer rot, Ausnahme)
# ---------------------------------------------------------------------------

def _lauf_mit(w, staging, runner, tag, exit_soll, **kw):
    """Fehler des Prüfers werden NICHT verschluckt: sie müssen bis zum Aufrufer durchschlagen."""
    def lauf():
        return w.fuehre_lauf(["deviation-trip", "deviation-compare"], validator_runner=runner,
                             tag=tag, **kw)
    if exit_soll is None:
        with pytest.raises(RuntimeError, match="Prüfer abgestürzt"):
            lauf()
        return None
    rc = lauf()
    assert rc == exit_soll
    return rc


@pytest.mark.parametrize("runner_art,exit_soll", [("gruen", 0), ("rot", 1), ("ausnahme", None)])
def test_ac6_wegwerf_nutzer_samt_objekten_weg(staging, runner_art, exit_soll):
    w = _werkzeug()
    runner = {"gruen": _DevRunner(staging), "rot": _DevRunner(staging, exit_code=1),
              "ausnahme": _DevRunner(staging, fehler=RuntimeError("Prüfer abgestürzt"))}[runner_art]
    _lauf_mit(w, staging, runner, "c6-aaaa", exit_soll, api=staging.api(w))
    assert len(staging.testalarme) >= 1, "der Abweichungs-Pfad muss gelaufen sein"
    assert staging.users == {}
    assert len(staging.konto_loeschungen()) == 1


@pytest.mark.parametrize("runner_art,exit_soll", [("gruen", 0), ("rot", 1), ("ausnahme", None)])
def test_ac6_nutzer_en_bleibt_nur_eigene_objekte_weg(staging, runner_art, exit_soll):
    w = _werkzeug()
    staging.seed_en()
    staging.users[EN_UID]["trips"]["en-eigen-alt"] = {"id": "en-eigen-alt", "name": "Bestand"}
    runner = {"gruen": _DevRunner(staging), "rot": _DevRunner(staging, exit_code=1),
              "ausnahme": _DevRunner(staging, fehler=RuntimeError("Prüfer abgestürzt"))}[runner_art]
    _lauf_mit(w, staging, runner, "c6-eeee", exit_soll, api=staging.en_api(w), lang="en",
              en_zugang=(EN_UID, EN_PASS))
    assert len(staging.testalarme) >= 1, "der Abweichungs-Pfad muss gelaufen sein"
    assert EN_UID in staging.users, "Nutzer en wird nie gelöscht"
    assert staging.konto_loeschungen() == []
    n = staging.users[EN_UID]
    assert set(n["trips"]) == {"en-eigen-alt"}, "nur selbst angelegte Objekte weg"
    assert n["presets"] == {} and n["locations"] == {}
    # Aufräum-Zweig selbst: jedes selbst angelegte Objekt wurde per DELETE entfernt
    angelegt = {p for _s, m, p in staging.log if m == "POST" and p in
                ("/api/trips", "/api/locations", "/api/compare/presets")}
    geloescht = {p.rsplit("/", 1)[0] for _s, m, p in staging.log if m == "DELETE"}
    assert angelegt and angelegt == geloescht, (angelegt, geloescht)
    if runner_art != "ausnahme":
        assert angelegt == {"/api/trips", "/api/locations", "/api/compare/presets"}
    assert not any(p.endswith("/en-eigen-alt") for _s, m, p in staging.log if m == "DELETE")
