"""TDD RED — Issue #3652 (Epic #3584): normale SMS als Befehlseingang.

SPEC: docs/specs/modules/feat_3652_sms_befehlseingang.md
Abgedeckt hier: AC-2, AC-3, AC-4, AC-9, AC-10, AC-14, AC-15 (Kern-Schicht).
AC-6..AC-8, AC-11..AC-13 (Kontingent, Absender, Staging, Rueckbuchung) liegen
in ``tests/unit/test_3652_sms_antwort_kontingent.py``, AC-5 im Go-Test
``internal/handler/premium_sms_connect_verified_phone_test.go``, AC-1 in der
Live-Schicht ``tests/e2e/test_3652_sms_eingang_live.py`` (Prod, nach dem Deploy).

Messweg = der ECHTE Eingang: seven.io-Journal (Fixture-Datenquelle) ->
``InboundSmsReader.poll_and_process`` -> Zuordnung -> ``TripCommandProcessor``
-> ``NotificationService`` -> Kanal-Ausgang. Ersetzt sind nur die
Aussengrenzen, mit denselben Seams wie die bestehenden Premium-SMS-Tests
(``tests/tdd/test_premium_sms_kommandopfad.py``):

  1. ``httpx.get`` des Journals und ``httpx.post`` auf den Go-Lern-Endpunkt
     (``_Journal`` / ``_LernEndpunkt`` / ``_poll`` von dort, nur im
     Reader-Modul bzw. ``lib.go_internal`` ersetzt).
  2. Normale SMS: KEIN Python-Aufzeichner, sondern ein ECHTER lokaler
     HTTP-Server als seven.io-Gateway (Muster
     ``tests/unit/test_premium_sms_versand.py::_SevenIoStub``). Gemessen wird
     die tatsaechlich abgesendete Nutzlast (``to``, ``from``, ``text``) —
     damit sieht der Test auch Absender und Empfaengervertrag des echten
     ``SMSOutput``.
  3. E-Mail/Telegram als Modulsymbol in ``notification_service``,
     Premium-SMS an der KLASSE ``PremiumSmsOutput.send`` (Begruendung im
     Docstring von ``test_premium_sms_kommandopfad``).

Kein ``Mock()``/``patch()``: echte Konto-Dateien (``user.json``), echte Trips
im isolierten Datenbaum (autouse-Fixture, #1133), echter Loader.

Neue Schnittstellen, die diese Tests festlegen (Spec "Source"):

* ``app.loader.lookup_user_by_verified_sms_number(number, data_dir=None)
  -> tuple[str, str | None]`` mit genau drei Ergebnisformen:
    - ``("eindeutig", user_id)``  genau ein Konto traegt die Nummer als
      bestaetigte Handynummer (``sms_verified_number == sms_to``)
    - ``("mehrdeutig", None)``    mehr als ein Konto (Kollision, fail-closed)
    - ``("keiner", None)``        kein Konto
  Vergleich in der Normalform (nur Ziffern, fuehrendes ``00`` entfernt —
  dieselbe Regel wie Go ``model.NormalizePremiumSmsNumber``): das Journal
  liefert ``4917...``, gespeichert ist ``+4917...``. Nur bestaetigte Nummern
  zaehlen (``sms_verified_number`` gesetzt UND gleich ``sms_to``).
* ``NotificationService.send_command_reply_sms(result, settings) -> None``
  (Muster ``send_command_reply_premium_sms``: Gate ``sms``/``reply``,
  Kuerzung <= 153 Zeichen via ``premium_sms_pages.kuerzen``, Rueckgabe der
  Reservierung bei Transportfehler).
* ``premium_sms_aenderungshinweis.texte(result, befehl, zeitpunkt, lang,
  kanal="premium_sms")`` und ``melde_aenderung(..., kanal="premium_sms")``:
  ``kanal="sms"`` liefert den Mitteilungstext "per SMS" (DE/EN aus dem
  Katalog).
* ``InboundMessage(channel="sms")`` fuer jeden Befehl aus dem SMS-Pfad;
  HILFE/KUERZEL seitenweise wie Premium (Verweis ``more: HELP n``).

Alle Rufnummern sind erfunden (``491700036520x``); einzige echte Nummer ist
die oeffentliche Dienstnummer ``4916092172595`` als ``to``-Feld.

Heute GRUEN und bewusst so (Regressionswaechter): ``test_ac9_*`` und
``test_ac15_*`` — sie halten den Premium-Pfad fest, den die Umsetzung nicht
veraendern darf.
"""
from __future__ import annotations

import http.server
import itertools
import json
import logging
import re
import socket
import threading
import urllib.parse
import uuid
from datetime import datetime, timezone

import pytest

import services.inbound_sms_reader  # noqa: F401  -- zuerst laden: vermeidet den Ringimport ueber trip_command_processor
from app.loader import get_data_dir, load_all_trips
from output.channels.premium_sms import PremiumSmsOutput
from services.trip_command_processor import CommandResult
from tests.tdd.test_premium_sms_kommandopfad import (
    _TRANSPORT_ENV,
    _garmin,
    _Journal,
    _LernEndpunkt,
    _poll,
    _trip_anlegen,
)

SERVICE_NUMBER = "4916092172595"   # oeffentliche Dienstnummer (#1676)
HANDY_A = "4917000365201"          # so steht die Nummer im seven.io-Journal
HANDY_B = "4917000365202"
HANDY_UNBEKANNT = "4917000365209"
GARMIN_C = "4917000365231"
GRENZE = 153
MAX_SEITEN = 12

_MSG_ID = itertools.count(3652000)


def _e164(nummer: str) -> str:
    """So legt der Go-Store ``sms_to``/``sms_verified_number`` ab."""
    return f"+{nummer}"


# ---------------------------------------------------------------------------
# Aussengrenze "normale SMS": echter lokaler seven.io-Gateway-Server
# ---------------------------------------------------------------------------


class SevenIoStub:
    """Nimmt die echten POSTs von ``SMSOutput`` entgegen (Vorbild
    ``tests/unit/test_premium_sms_versand.py::_SevenIoStub``).

    ``fehler`` schaltet einen Transportfehler: ``"code"`` = HTTP 200 mit
    seven.io-Fehlercode ``900``, ``"http"`` = HTTP 500.
    """

    def __init__(self) -> None:
        self.received: list[dict] = []
        self.fehler: str | None = None
        stub = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):  # noqa: N802
                length = int(self.headers.get("Content-Length", 0))
                data = urllib.parse.parse_qs(self.rfile.read(length).decode())
                entry = {k: v[0] for k, v in data.items()}
                if stub.fehler == "http":
                    self.send_response(500)
                    self.end_headers()
                    self.wfile.write(b"gateway down")
                    return
                if stub.fehler == "code":
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(b"900")
                    return
                stub.received.append(entry)
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"100")

            def log_message(self, *args):
                pass

        probe = socket.socket()
        probe.bind(("", 0))
        self.port = probe.getsockname()[1]
        probe.close()
        self._server = http.server.HTTPServer(("127.0.0.1", self.port), Handler)
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/api/sms"

    def stop(self) -> None:
        self._server.shutdown()

    def an(self, nummer: str) -> list[dict]:
        return [e for e in self.received if e.get("to") == nummer]

    def leeren(self) -> None:
        self.received.clear()


STUB_KEY = "stub-key-3652"


def transport_env(monkeypatch, stub: SevenIoStub) -> None:
    """Jedes Transportfeld belegt (#1477), das SMS-Gateway zeigt auf den
    lokalen Stub. API- und Sandbox-Schluessel identisch, damit die
    Herkunftssperre (Testlauf-Verzeichnis) den Versand zulaesst und er am Stub
    ankommt. ``GZ_SMS_FROM`` ist bewusst NICHT gesetzt (Spec: der Absender
    kommt aus der Dienstnummer-Konstante)."""
    for name, wert in _TRANSPORT_ENV.items():
        monkeypatch.setenv(name, wert)
    monkeypatch.setenv("GZ_SMS_GATEWAY_URL", stub.url)
    monkeypatch.setenv("GZ_SEVEN_API_KEY", STUB_KEY)
    monkeypatch.setenv("GZ_SEVEN_SANDBOX_KEY", STUB_KEY)
    monkeypatch.delenv("GZ_SMS_FROM", raising=False)


class Ausgaenge:
    """Was auf E-Mail, Telegram und Premium-SMS hinausging (normale SMS misst
    der Stub)."""

    def __init__(self) -> None:
        self.je_kanal: dict[str, list[dict]] = {"email": [], "telegram": [], "premium_sms": []}

    def empfaenger(self, kanal: str) -> list:
        return [e["empfaenger"] for e in self.je_kanal[kanal]]

    def __repr__(self) -> str:
        return f"Ausgaenge({ {k: v for k, v in self.je_kanal.items() if v} })"


def ausgaenge_installieren(monkeypatch) -> Ausgaenge:
    """Echte Klassen mit den echten ``send()``-Signaturen ersetzen die Naht
    zum Netz (nicht die Entscheidung, wer bedient wird)."""
    from services import notification_service as ns

    aus = Ausgaenge()

    def _buchen(kanal, empfaenger, subject, body):
        aus.je_kanal[kanal].append({"empfaenger": empfaenger, "subject": subject, "body": body})

    class _Email:
        def __init__(self, settings) -> None:
            self._s = settings

        def send(self, subject, body, html=True, plain_text_body=None, to=None,
                 mail_type=None, mail_format=None, compare_hourly_enabled=None, lang="de"):
            ziel = to if to else self._s.mail_to
            _buchen("email", ziel if isinstance(ziel, str) else list(ziel)[0], subject, body)

    class _Telegram:
        def __init__(self, settings, recipient=None) -> None:
            self._ziel = recipient.chat_id if recipient else None

        def send(self, subject, body, reply_markup=None, *, parse_mode=None,
                 suppress_subject_line=False) -> int:
            _buchen("telegram", self._ziel, subject, body)
            return 1

    def _premium(self, subject, body) -> None:
        _buchen("premium_sms", self._settings.premium_sms_reply_to, subject, body)

    monkeypatch.setattr(ns, "EmailOutput", _Email)
    monkeypatch.setattr(ns, "TelegramOutput", _Telegram)
    monkeypatch.setattr(PremiumSmsOutput, "send", _premium)
    return aus


@pytest.fixture
def stub():
    s = SevenIoStub()
    yield s
    s.stop()


@pytest.fixture
def aus(monkeypatch, stub) -> Ausgaenge:
    transport_env(monkeypatch, stub)
    return ausgaenge_installieren(monkeypatch)


# ---------------------------------------------------------------------------
# Aufbau (echte Dateien im isolierten Datenbaum)
# ---------------------------------------------------------------------------


def kennung(praefix: str) -> str:
    """Ohne "tdd"/"test" — ``is_test_user_id`` erzwaenge sonst Testmodus."""
    return f"smsein-{praefix}-{uuid.uuid4().hex[:6]}"


def konto(user_id: str, *, tier: str = "standard", handy: str | None = None,
          bestaetigt: bool = True, lang: str = "de", email_bestaetigt: bool = True,
          telegram: bool = True, garmin: str | None = None) -> None:
    """Echtes ``user.json`` mit den Feldnamen des einzigen Schreibers (Go)."""
    ordner = get_data_dir(user_id)
    ordner.mkdir(parents=True, exist_ok=True)
    profil: dict = {
        "id": user_id, "tier": tier, "language": lang,
        "mail_to": f"{user_id}@example.invalid",
    }
    if email_bestaetigt:
        profil["email_verified_at"] = "2026-10-01T00:00:00Z"
    if telegram:
        profil["telegram_chat_id"] = f"chat-{user_id}"
    if handy:
        profil["sms_to"] = _e164(handy)
        if bestaetigt:
            profil["sms_verified_number"] = _e164(handy)
            profil["sms_verified_at"] = "2026-11-01T00:00:00Z"
    if garmin:
        profil["premium_sms_reply_to"] = _e164(garmin)
        profil["premium_sms_reply_at"] = datetime.now(timezone.utc).isoformat()
    (ordner / "user.json").write_text(json.dumps(profil))


def sms(sender: str, text: str, msg_id: int | None = None) -> dict:
    """Eine normale SMS vom Handy an die Dienstnummer, wie das Journal sie
    liefert (id als Zeichenkette, F004; ohne Garmin-Kennzeichen)."""
    return {
        "id": str(msg_id if msg_id is not None else next(_MSG_ID)),
        "from": sender, "to": SERVICE_NUMBER, "text": text,
        "timestamp": "2026-12-01 08:30:14", "reply_to_message_id": None, "price": 0.0,
    }


def eingang(monkeypatch, nachrichten: list[dict], *, lernen: _LernEndpunkt | None = None
            ) -> _LernEndpunkt:
    """Ein echter Journal-Poll. Standard-Lern-Endpunkt: lehnt alles ab (409),
    wie der echte Go-Endpunkt fuer Nummern ohne Premium-Zuordnung."""
    lernen = lernen if lernen is not None else _LernEndpunkt(status=409)
    _poll(monkeypatch, journal=_Journal([nachrichten]), lernen=lernen)
    return lernen


def zustand(user_id: str) -> dict[str, bytes]:
    """Byte-Abbild aller Konto-Dateien (Sperrdateien ausgenommen)."""
    wurzel = get_data_dir(user_id)
    return {
        str(p.relative_to(wurzel)): p.read_bytes()
        for p in sorted(wurzel.rglob("*"))
        if p.is_file() and not p.name.endswith(".lock")
    }


def trip_zustand(user_id: str) -> dict[str, bytes]:
    """Byte-Abbild nur von ``user.json`` und den Trip-Dateien — fuer Konten,
    die selbst lesend bedient werden (Zaehlerdatei darf sich dort aendern)."""
    return {k: v for k, v in zustand(user_id).items()
            if k == "user.json" or k.startswith("briefings/")}


def zaehler(user_id: str) -> dict:
    pfad = get_data_dir(user_id) / "sms_daily_count.json"
    return json.loads(pfad.read_text()) if pfad.exists() else {}


def pausiert(user_id: str) -> bool:
    return any(t.report_config and t.report_config.paused_until for t in load_all_trips(user_id))


# ═══════════════ Positivkontrolle fuer das Messinstrument ═══════════════════


def test_messinstrument_stub_sieht_einen_echten_sms_versand(aus, stub):
    """Positivkontrolle — heute GRUEN, prueft die Pruefung. Unter genau
    dieser Umgebung erreicht ein echter ``SMSOutput``-Versand an die
    bestaetigte Nummer den lokalen Stub genau einmal. Ohne diese Kontrolle
    hiesse eine leere ``stub.received`` in AC-3/AC-8/AC-9 vielleicht nur
    "gar nicht gemessen" (Herkunftssperre, fehlender Schluessel …)."""
    from app.config import Settings
    from services.notification_service import NotificationService

    anna = kennung("anna")
    konto(anna, handy=HANDY_A)
    einstellungen = Settings(_env_file=None).with_user_profile(anna)
    NotificationService(einstellungen, user_id=anna)._sms_output().send(subject="", body="Messpunkt")
    assert [(e["to"], e["text"]) for e in stub.received] == [(_e164(HANDY_A), "Messpunkt")], stub.received


# ═══════════════════════════ Zuordnung (Loader) ══════════════════════════════


def _lookup():
    from app.loader import lookup_user_by_verified_sms_number

    return lookup_user_by_verified_sms_number


def test_lookup_eindeutig_je_konto_eigene_nummer():
    """AC-2 (Zuordnung): zwei Konten mit je eigener bestaetigter Nummer —
    jede Journal-Nummer fuehrt genau zu ihrem Konto, nie zum anderen."""
    anna, bert = kennung("anna"), kennung("bert")
    konto(anna, handy=HANDY_A)
    konto(bert, handy=HANDY_B)
    lookup = _lookup()
    assert lookup(HANDY_A) == ("eindeutig", anna)
    assert lookup(HANDY_B) == ("eindeutig", bert)
    # Normalform: "+49…" und "0049…" sind derselbe Absender.
    assert lookup(_e164(HANDY_A)) == ("eindeutig", anna)
    assert lookup("00" + HANDY_A) == ("eindeutig", anna)


def test_lookup_kollision_ist_mehrdeutig():
    """AC-3 (Zuordnung): zwei Konten mit derselben bestaetigten Nummer ->
    "mehrdeutig", keines der beiden Konten (fail-closed)."""
    anna, bert = kennung("anna"), kennung("bert")
    konto(anna, handy=HANDY_A)
    konto(bert, handy=HANDY_A)
    assert _lookup()(HANDY_A) == ("mehrdeutig", None)


def test_lookup_unbestaetigte_oder_unbekannte_nummer_ist_keiner():
    """Nur eine BESTAETIGTE Nummer ordnet zu (``sms_verified_number ==
    sms_to``); eine eingetragene, aber unbestaetigte Nummer und eine
    unbekannte Nummer liefern "keiner". Eine gelernte Garmin-Adresse ist
    keine Handynummer."""
    anna, bert = kennung("anna"), kennung("bert")
    konto(anna, handy=HANDY_A, bestaetigt=False)
    konto(bert, tier="premium", garmin=HANDY_B)
    lookup = _lookup()
    assert lookup(HANDY_A) == ("keiner", None)
    assert lookup(HANDY_B) == ("keiner", None)
    assert lookup(HANDY_UNBEKANNT) == ("keiner", None)


# ═══════════════════════════ AC-2 ════════════════════════════════════════════


def test_ac2_zwei_nutzer_aenderung_und_antwort_nur_im_eigenen_konto(monkeypatch, aus, stub):
    """AC-2. GIVEN A und B haben je eine eigene bestaetigte Nummer und einen
    aktiven Trip / WHEN A "pause 2d" und B "status" per SMS schicken / THEN
    ist nur A pausiert, A's Antwort geht nur an A's Nummer, B bekommt nur
    seine Status-Antwort, B's Trip und Profil sind byte-gleich, und der
    Premium-Lernweg wird fuer bestaetigte Nummern nicht beruehrt.

    RED heute: beide Nachrichten laufen in den Premium-Lernweg (409) und
    werden verworfen — keine SMS, keine Pause."""
    anna, bert = kennung("anna"), kennung("bert")
    konto(anna, handy=HANDY_A)
    konto(bert, handy=HANDY_B)
    _trip_anlegen(anna, name="Hochtour Anna")
    _trip_anlegen(bert, name="Hochtour Bert")
    bert_vorher = trip_zustand(bert)

    lernen = eingang(monkeypatch, [sms(HANDY_A, "pause 2d"), sms(HANDY_B, "status")])

    assert pausiert(anna), "AC-2: A's Trip muss nach 'pause 2d' pausiert sein"
    assert not pausiert(bert), "AC-2: B darf durch A's Befehl nicht pausiert werden"
    assert trip_zustand(bert) == bert_vorher, "AC-2: B's Profil/Trip muss byte-gleich bleiben"
    an_a, an_b = stub.an(_e164(HANDY_A)), stub.an(_e164(HANDY_B))
    assert len(an_a) == 1 and len(an_b) == 1, f"je genau eine Antwort-SMS: {stub.received!r}"
    assert len(stub.received) == 2, f"keine weiteren SMS: {stub.received!r}"
    assert "Hochtour Bert" not in an_a[0]["text"], an_a[0]
    assert "Hochtour Anna" not in an_b[0]["text"], an_b[0]
    assert aus.je_kanal["premium_sms"] == [], aus
    assert lernen.aufrufe == [], (
        f"bestaetigte Handynummern laufen NICHT ueber den Premium-Lernweg: {lernen.aufrufe!r}")


def test_ac2_status_antwort_ist_die_unveraenderte_prozessor_antwort(monkeypatch, aus, stub):
    """AC-2/AC-1 (Kern): die Antwort-SMS ist die Antwort des
    Kommandoverarbeiters fuer ``InboundMessage(channel="sms")`` — gekuerzt
    wie Premium (``kuerzen``), nicht selbst erfunden, und geht an die
    bestaetigte Nummer."""
    from services.premium_sms_pages import kuerzen
    from services.trip_command_processor import InboundMessage, TripCommandProcessor

    anna = kennung("anna")
    konto(anna, handy=HANDY_A)
    trip = _trip_anlegen(anna, name="Hochtour Anna")

    eingang(monkeypatch, [sms(HANDY_A, "status")])

    erwartet = TripCommandProcessor().process(InboundMessage(
        trip_name=trip.name, body="status", sender=HANDY_A, channel="sms",
        received_at=datetime.now(timezone.utc), user_id=anna,
    ))
    assert erwartet.success, erwartet
    assert [e["text"] for e in stub.an(_e164(HANDY_A))] == [kuerzen(erwartet.confirmation_body)], (
        f"AC-1/AC-2: erwartet genau die Status-Antwort per SMS, gesendet: {stub.received!r}")


# ═══════════════════════════ AC-3 ════════════════════════════════════════════


def test_ac3_kollision_fail_closed_ohne_versand_mit_maskierter_warnung(
    monkeypatch, aus, stub, caplog,
):
    """AC-3. GIVEN zwei Konten tragen dieselbe bestaetigte Handynummer / WHEN
    von dieser Nummer "pause 2d" eintrifft / THEN wird nichts ausgefuehrt,
    nichts gesendet (weder SMS noch Premium-SMS noch Mitteilung), beide
    Konten sind byte-gleich, der Premium-Lernweg wird nicht betreten, und
    eine WARNING nennt die Nummer nur maskiert.

    RED heute: die Nachricht laeuft in den Premium-Lernweg (Aufruf an Go)."""
    anna, bert = kennung("anna"), kennung("bert")
    konto(anna, handy=HANDY_A)
    konto(bert, handy=HANDY_A)
    _trip_anlegen(anna, name="Hochtour Anna")
    _trip_anlegen(bert, name="Hochtour Bert")
    vorher = {anna: zustand(anna), bert: zustand(bert)}

    with caplog.at_level(logging.DEBUG):
        lernen = eingang(monkeypatch, [sms(HANDY_A, "pause 2d")])

    assert stub.received == [], f"AC-3: keine SMS bei Kollision: {stub.received!r}"
    assert all(not v for v in aus.je_kanal.values()), f"AC-3: nichts hinaus: {aus!r}"
    assert {anna: zustand(anna), bert: zustand(bert)} == vorher, "AC-3: beide Konten byte-gleich"
    assert lernen.aufrufe == [], (
        f"AC-3: Kollision wird VOR dem Premium-Pfad verworfen: {lernen.aufrufe!r}")
    for r in caplog.records:
        for form in (HANDY_A, _e164(HANDY_A)):
            assert form not in r.getMessage(), f"AC-3: Nummer unmaskiert im Log: {r.getMessage()!r}"
    assert any(r.levelno == logging.WARNING and HANDY_A[-3:] in r.getMessage()
               for r in caplog.records), f"AC-3: WARNING mit maskierter Nummer fehlt:\n{caplog.text}"


# ═══════════════════════════ AC-4 ════════════════════════════════════════════


def test_ac4_handy_schlaegt_garmin_adresse(monkeypatch, aus, stub):
    """AC-4. GIVEN Nummer N ist bei A die bestaetigte Handynummer und bei B
    (Premium) die gelernte Garmin-Rueckadresse; der Lern-Endpunkt wuerde N
    dem Konto B zuordnen / WHEN von N "status" eintrifft / THEN antwortet
    Konto A per normaler SMS, B wird nicht beruehrt (keine Premium-SMS,
    Dateien byte-gleich) und der Lern-Endpunkt wird nicht gerufen.

    RED heute: der Lern-Endpunkt ordnet N an B zu, B bekommt eine Premium-SMS."""
    anna, bert = kennung("anna"), kennung("bert")
    konto(anna, handy=HANDY_A)
    konto(bert, tier="premium", garmin=HANDY_A)
    _trip_anlegen(anna, name="Hochtour Anna")
    _trip_anlegen(bert, name="Hochtour Bert")
    bert_vorher = zustand(bert)

    lernen = eingang(monkeypatch, [sms(HANDY_A, "status")],
                     lernen=_LernEndpunkt(nummer_zu_user={HANDY_A: bert}))

    assert len(stub.an(_e164(HANDY_A))) == 1, f"AC-4: Antwort per SMS an A: {stub.received!r}"
    assert aus.je_kanal["premium_sms"] == [], f"AC-4: B bekommt keine Premium-SMS: {aus!r}"
    assert zustand(bert) == bert_vorher, "AC-4: B's Konto byte-gleich"
    assert lernen.aufrufe == [], f"AC-4: kein Premium-Lernen fuer A's Handy: {lernen.aufrufe!r}"


# ═══════════════════════════ AC-9 (Regression) ═══════════════════════════════


def test_ac9_regression_unbekannte_nummer_laeuft_unveraendert_durch_den_premium_pfad(
    monkeypatch, aus, stub,
):
    """AC-9 — Regressionswaechter, heute GRUEN. GIVEN eine SMS von einer
    Nummer, die bei keinem Konto bestaetigt ist (ein Konto mit ANDERER
    bestaetigter Nummer existiert) / WHEN sie verarbeitet wird / THEN geht
    sie wie bisher genau einmal an den Premium-Lernweg (Nutzlast nur
    ``from``), der 409 verwirft sie, und es geht nichts hinaus (wie
    ``test_inbound_sms_learn_rejection``)."""
    anna = kennung("anna")
    konto(anna, handy=HANDY_A)
    anna_vorher = zustand(anna)

    lernen = eingang(monkeypatch, [sms(HANDY_UNBEKANNT, "status")])

    assert [a["json"] for a in lernen.aufrufe] == [{"from": HANDY_UNBEKANNT}], lernen.aufrufe
    assert stub.received == [], stub.received
    assert all(not v for v in aus.je_kanal.values()), aus
    assert zustand(anna) == anna_vorher


# ═══════════════════════════ AC-15 (Regression) ══════════════════════════════


def test_ac15_regression_garmin_pfad_unveraendert(monkeypatch, aus, stub):
    """AC-15 — Regressionswaechter, heute GRUEN. GIVEN ein Premium-Konto mit
    gelernter Garmin-Rueckadresse (nicht als Handynummer bestaetigt) und ein
    SMS-Konto mit eigener Handynummer / WHEN das Garmin-Geraet "status"
    schickt / THEN laeuft es ueber den Lernweg, die Antwort geht per
    Premium-SMS an die Rueckadresse, der Zaehler ``premium_sms_reply`` steigt
    auf 1, ``sms_reply`` bleibt unberuehrt und keine normale SMS geht raus."""
    carl, anna = kennung("carl"), kennung("anna")
    konto(carl, tier="premium", garmin=GARMIN_C)
    konto(anna, handy=HANDY_A)
    _trip_anlegen(carl, name="Hochtour Carl")

    lernen = eingang(monkeypatch, [_garmin(next(_MSG_ID), GARMIN_C, "status")],
                     lernen=_LernEndpunkt(nummer_zu_user={GARMIN_C: carl}))

    assert len(lernen.aufrufe) == 1 and lernen.aufrufe[0]["json"]["from"] == GARMIN_C
    assert aus.empfaenger("premium_sms") == [_e164(GARMIN_C)], aus
    assert stub.received == [], stub.received
    stand = zaehler(carl)
    assert stand.get("premium_sms_reply") == 1, stand
    assert not stand.get("sms_reply"), stand


# ═══════════════════════════ AC-10 ═══════════════════════════════════════════

_VERWEIS = re.compile(r"(?:more|mehr): (\w+) (\d+)$")


def _seitenfolge(monkeypatch, stub, nummer: str, befehl: str) -> list[str]:
    """Seite 1 per ``befehl``, danach je Verweis ("more: HELP 2") die
    naechste Seite ueber den ECHTEN Eingang. Jede Anfrage = genau eine SMS."""
    seiten: list[str] = []
    text = befehl
    while len(seiten) < MAX_SEITEN:
        stub.leeren()
        eingang(monkeypatch, [sms(nummer, text)])
        gesendet = stub.an(_e164(nummer))
        assert len(gesendet) == 1 and len(stub.received) == 1, (
            f"AC-10: {text!r} muss genau EINE SMS ausloesen: {stub.received!r}")
        seiten.append(gesendet[0]["text"])
        treffer = _VERWEIS.search(seiten[-1])
        if not treffer:
            break
        text = f"{treffer.group(1)} {treffer.group(2)}"
    assert len(seiten) < MAX_SEITEN, f"Seitenkette endet nicht: {seiten!r}"
    return seiten


@pytest.mark.parametrize("befehl", ["hilfe", "kuerzel"])
def test_ac10_hilfe_und_kuerzel_seitenweise_je_sms_hoechstens_153(monkeypatch, aus, stub, befehl):
    """AC-10. GIVEN ein SMS-Konto / WHEN es "hilfe" bzw. "kuerzel" per SMS
    schickt und den Verweisen folgt / THEN ist jede Antwort-SMS <= 153
    Zeichen, es gibt mindestens zwei Seiten (seitenweise statt hart
    gekuerzt) und zusammen enthalten sie jeden Eintrag vollstaendig.

    RED heute: keine Antwort-SMS (Eingang fehlt); danach ohne den
    ``sms``-Zweig im Prozessor: eine einzige, hart gekuerzte Seite."""
    from tests.tdd.test_3133_premium_antwort_laenge import _codes_eintraege, _hilfe_zeilen

    anna = kennung("anna")
    konto(anna, handy=HANDY_A, tier="premium")  # 15 Antworten: genug fuer alle Seiten
    _trip_anlegen(anna, name="Hochtour Anna")

    seiten = _seitenfolge(monkeypatch, stub, HANDY_A, befehl)

    for i, s in enumerate(seiten, 1):
        assert len(s) <= GRENZE, f"AC-10: {befehl} Seite {i}: {len(s)} > {GRENZE}: {s!r}"
    assert len(seiten) >= 2, f"AC-10: {befehl} muss geseitet sein: {seiten!r}"
    eintraege = _hilfe_zeilen("route") if befehl == "hilfe" else _codes_eintraege()
    fehlend = [e for e in eintraege if not any(e in s for s in seiten)]
    assert not fehlend, f"AC-10: Eintraege fehlen/zerschnitten: {fehlend!r}\n{seiten!r}"


def test_ac10_ueberlange_antwort_wird_auf_153_gekuerzt(aus, stub):
    """AC-10 Sicherheitsnetz am Versand: ``send_command_reply_sms`` schickt
    nie mehr als 153 Zeichen (Kuerzung wie Premium, Kennzeichen ``~``).

    RED heute: ``send_command_reply_sms`` existiert nicht."""
    from app.config import Settings
    from services.notification_service import NotificationService

    anna = kennung("anna")
    konto(anna, handy=HANDY_A)
    einstellungen = Settings(_env_file=None).with_user_profile(anna)
    ergebnis = CommandResult(success=True, command="status", confirmation_subject="Status",
                             confirmation_body="Etappe " * 80)

    NotificationService(einstellungen, user_id=anna).send_command_reply_sms(ergebnis, einstellungen)

    assert len(stub.received) == 1, stub.received
    text = stub.received[0]["text"]
    assert len(text) <= GRENZE and text.endswith("~"), (len(text), text)


# ═══════════════════════════ AC-14 ═══════════════════════════════════════════


@pytest.mark.parametrize("lang, wort_befehl", [("de", "Befehl:"), ("en", "Command:")])
def test_ac14_pause_per_sms_meldet_auf_email_und_telegram_nur_dem_eigenen_konto(
    monkeypatch, aus, stub, lang, wort_befehl,
):
    """AC-14. GIVEN A und B mit bestaetigter E-Mail und Telegram / WHEN A per
    SMS "pause 2d" schickt / THEN bekommt A die SMS-Antwort und je eine
    Mitteilung per E-Mail und Telegram, deren Text den Kanal SMS nennt (nicht
    Premium-SMS/Garmin) in A's Sprache; B bekommt nichts.

    RED heute: keine Verarbeitung, keine Mitteilung."""
    anna, bert = kennung("anna"), kennung("bert")
    konto(anna, handy=HANDY_A, lang=lang)
    konto(bert, handy=HANDY_B, lang=lang)
    _trip_anlegen(anna, name="Hochtour Anna")
    _trip_anlegen(bert, name="Hochtour Bert")

    eingang(monkeypatch, [sms(HANDY_A, "pause 2d")])

    assert len(stub.an(_e164(HANDY_A))) == 1 and len(stub.received) == 1, stub.received
    assert aus.empfaenger("email") == [f"{anna}@example.invalid"], aus
    assert aus.empfaenger("telegram") == [f"chat-{anna}"], aus
    for kanal in ("email", "telegram"):
        m = aus.je_kanal[kanal][0]
        text = m["subject"] + "\n" + m["body"]
        assert "SMS" in text, (kanal, text)
        assert "Premium" not in text and "Garmin" not in text, (kanal, text)
        assert wort_befehl in text and "pause" in text, (kanal, text)
    assert bert not in json.dumps(aus.je_kanal) and bert not in json.dumps(stub.received)


def test_ac14_lesender_befehl_per_sms_loest_keine_mitteilung_aus(monkeypatch, aus, stub):
    """AC-14 (lesend). "status" per SMS -> nur die SMS-Antwort, keine
    E-Mail/Telegram-Mitteilung.

    RED heute: auch die SMS-Antwort fehlt."""
    anna = kennung("anna")
    konto(anna, handy=HANDY_A)
    _trip_anlegen(anna, name="Hochtour Anna")

    eingang(monkeypatch, [sms(HANDY_A, "status")])

    assert len(stub.an(_e164(HANDY_A))) == 1, stub.received
    assert aus.je_kanal["email"] == [] and aus.je_kanal["telegram"] == [], aus


@pytest.mark.parametrize("lang, ergebnis_label, befehl_label", [
    ("de", "Ergebnis:", "Befehl:"), ("en", "Result:", "Command:"),
])
def test_ac14_mitteilungstext_kanal_sms_aus_dem_katalog(lang, ergebnis_label, befehl_label):
    """AC-14 (Text): ``texte(..., kanal="sms")`` nennt den Kanal SMS, nicht
    Premium-SMS/Garmin, in der Nutzersprache; der Premium-Text bleibt
    unveraendert (AC-15).

    RED heute: ``texte`` kennt keinen Kanalparameter (TypeError)."""
    from services import premium_sms_aenderungshinweis as hinweis

    result = CommandResult(success=True, command="pause", confirmation_subject="x",
                           confirmation_body="pausiert bis 03.12.", trip_name="Hochtour")
    zeit = datetime(2026, 12, 1, 8, 30, tzinfo=timezone.utc)
    betreff, text = hinweis.texte(result, "pause 2d", zeit, lang, kanal="sms")
    gesamt = betreff + "\n" + text
    assert "SMS" in gesamt, gesamt
    assert "Premium" not in gesamt and "Garmin" not in gesamt, gesamt
    assert ergebnis_label in text and befehl_label in text, text
    assert "Hochtour" in text and "2026-12-01 08:30 UTC" in text, text

    p_betreff, p_text = hinweis.texte(result, "pause 2d", zeit, lang, kanal="premium_sms")
    assert (p_betreff, p_text) == hinweis.texte(result, "pause 2d", zeit, lang), (
        "AC-15: der Premium-Text (Standard) bleibt unveraendert")
    assert "Premium" in p_betreff + p_text


# ═══════════════ Nachbesserung Adversary (F001-F006, F008) ═══════════════════


def _poll_zahl(monkeypatch, nachrichten: list[dict], *, dry_run: bool = False,
               lernen: _LernEndpunkt | None = None) -> int:
    """Ein echter Poll; liefert den Rueckgabewert von ``poll_and_process``
    (Go macht daraus ``processed``: Ende der Push-Nachversuche und
    Verpasst-Erkennung, ``internal/scheduler/push_kick.go``)."""
    lernen = lernen if lernen is not None else _LernEndpunkt(status=409)
    _, zahl = _poll(monkeypatch, journal=_Journal([nachrichten]), lernen=lernen,
                    herkunft="development" if dry_run else "production",
                    dry_run_env=dry_run)
    return zahl


def test_f001_journal_zeiger_rueckt_vor_zweiter_poll_fuehrt_nicht_erneut_aus(
    monkeypatch, aus, stub,
):
    """F001 (Spec "Side effects: Journal-Zeiger rueckt vor"). GIVEN eine SMS
    von A's bestaetigter Nummer / WHEN der Poll zweimal ueber dasselbe
    Journal-Fenster laeuft / THEN wird sie genau einmal ausgefuehrt und genau
    einmal beantwortet (kein Kostenverlust bis Kontingent leer)."""
    anna = kennung("anna")
    konto(anna, handy=HANDY_A)
    _trip_anlegen(anna, name="Hochtour Anna")
    nachricht = sms(HANDY_A, "status")

    eingang(monkeypatch, [nachricht])
    eingang(monkeypatch, [nachricht])

    assert len(stub.an(_e164(HANDY_A))) == 1, (
        f"F001: dieselbe SMS darf nur EINMAL beantwortet werden: {stub.received!r}")
    assert zaehler(anna).get("sms_reply") == 1, zaehler(anna)


def test_f002_trockenlauf_fuehrt_keinen_befehl_aus_und_sendet_nichts(monkeypatch, aus, stub):
    """F002 (AC-12, Trockenlauf auf Nicht-Prod liest das Prod-Journal). GIVEN
    Herkunft nicht Produktion und ``GZ_PREMIUM_SMS_POLL_DRYRUN=1`` / WHEN eine
    SMS "pause 2d" von A's bestaetigter Nummer im Journal steht / THEN wird
    nichts ausgefuehrt (A nicht pausiert, Konto byte-gleich), nichts gesendet
    und nichts als verarbeitet gezaehlt."""
    anna = kennung("anna")
    konto(anna, handy=HANDY_A)
    _trip_anlegen(anna, name="Hochtour Anna")
    vorher = zustand(anna)

    zahl = _poll_zahl(monkeypatch, [sms(HANDY_A, "pause 2d")], dry_run=True)

    assert not pausiert(anna), "F002: im Trockenlauf darf kein Befehl wirken"
    assert zustand(anna) == vorher, "F002: Konto byte-gleich (KEIN user.json/Trip veraendert)"
    assert stub.received == [], f"F002: im Trockenlauf keine SMS: {stub.received!r}"
    assert all(not v for v in aus.je_kanal.values()), f"F002: keine Mitteilung: {aus!r}"
    assert zahl == 0, zahl


def test_f003_free_konto_fuehrt_keinen_befehl_aus(monkeypatch, aus, stub):
    """F003 (Tarif-Filter: nur SMS-Tarif ordnet zu). GIVEN ein Free-Konto mit
    bestaetigter Handynummer und Trip / WHEN es "pause 2d" per SMS schickt /
    THEN wird es NICHT zugeordnet: kein Pause-Effekt, Konto byte-gleich, keine
    SMS, keine Mitteilung; die Nachricht laeuft wie eine unbekannte Nummer in
    den Premium-Pfad (dort ohne Treffer verworfen)."""
    frei = kennung("frei")
    konto(frei, tier="free", handy=HANDY_A)
    _trip_anlegen(frei, name="Hochtour Frei")
    vorher = zustand(frei)

    lernen = eingang(monkeypatch, [sms(HANDY_A, "pause 2d")])

    assert not pausiert(frei), "F003: Free-Konto darf per SMS nichts aendern"
    assert zustand(frei) == vorher, "F003: Free-Konto byte-gleich"
    assert stub.received == [] and all(not v for v in aus.je_kanal.values()), (stub.received, aus)
    assert [a["json"] for a in lernen.aufrufe] == [{"from": HANDY_A}], lernen.aufrufe


def test_f004_gesperrtes_konto_wird_nicht_zugeordnet(monkeypatch, aus, stub):
    """F004. GIVEN ein gesperrtes (``disabled``) Standard-Konto mit
    bestaetigter Nummer / WHEN es "pause 2d" per SMS schickt / THEN wirkt
    nichts und nichts geht hinaus."""
    gesperrt = kennung("gesperrt")
    konto(gesperrt, handy=HANDY_A)
    pfad = get_data_dir(gesperrt) / "user.json"
    profil = json.loads(pfad.read_text())
    profil["disabled"] = True
    pfad.write_text(json.dumps(profil))
    _trip_anlegen(gesperrt, name="Hochtour Gesperrt")
    vorher = zustand(gesperrt)

    eingang(monkeypatch, [sms(HANDY_A, "pause 2d")])

    assert not pausiert(gesperrt), "F004: gesperrtes Konto darf per SMS nichts aendern"
    assert zustand(gesperrt) == vorher
    assert stub.received == [] and all(not v for v in aus.je_kanal.values()), (stub.received, aus)


def test_f005_alte_nummer_nach_nummernwechsel_loest_nichts_aus(monkeypatch, aus, stub):
    """F005 (``sms_verified_number == sms_to``). GIVEN A hat ihre Handynummer
    von N_alt (noch als bestaetigt gespeichert) auf N_neu (unbestaetigt)
    geaendert / WHEN von N_alt "pause 2d" kommt / THEN wirkt nichts und es
    geht keine SMS hinaus — weder an N_alt noch an N_neu."""
    anna = kennung("anna")
    konto(anna, handy=HANDY_B)  # sms_to = N_neu
    pfad = get_data_dir(anna) / "user.json"
    profil = json.loads(pfad.read_text())
    profil["sms_verified_number"] = _e164(HANDY_A)  # N_alt, nicht mehr gueltig
    pfad.write_text(json.dumps(profil))
    _trip_anlegen(anna, name="Hochtour Anna")
    vorher = zustand(anna)

    eingang(monkeypatch, [sms(HANDY_A, "pause 2d")])

    assert not pausiert(anna), "F005: die alte Nummer darf keinen Befehl mehr ausloesen"
    assert zustand(anna) == vorher
    assert stub.received == [], f"F005: keine SMS (auch nicht an die neue Nummer): {stub.received!r}"


def test_f006_unbekannter_befehl_per_sms_kurzer_unbekannt_text(monkeypatch, aus, stub):
    """F006 (Spec "Source": Unbekannt-Text fuer Kanal sms). GIVEN ein
    SMS-Konto / WHEN es einen unbekannten Befehl schickt / THEN kommt genau
    die kurze Kurzform-Fassung (wie Premium) als eine ungekuerzte SMS, nicht
    die lange, auf 153 abgeschnittene Befehlsuebersicht."""
    from i18n import t

    anna = kennung("anna")
    konto(anna, handy=HANDY_A)
    _trip_anlegen(anna, name="Hochtour Anna")

    eingang(monkeypatch, [sms(HANDY_A, "quatschwort")])

    texte = [e["text"] for e in stub.an(_e164(HANDY_A))]
    assert texte == [t("inbound.unbekannt.premium", "en")], (
        f"F006: erwartet den kurzen Unbekannt-Text: {texte!r}")
    assert len(texte[0]) <= GRENZE and not texte[0].endswith("~"), texte


def test_f008_verarbeiteter_sms_befehl_zaehlt_als_verarbeitet(monkeypatch, aus, stub):
    """F008. GIVEN je ein SMS-Befehl von A und B (beide bestaetigt) und eine
    SMS einer unbekannten Nummer / WHEN der Poll laeuft / THEN meldet er zwei
    verarbeitete Befehle — wie ein verarbeiteter Premium-Befehl. Go beendet
    damit die Push-Nachversuche und sieht verpasste Webhooks
    (``push_kick.go``: ``res.Processed > 0``)."""
    anna, bert = kennung("anna"), kennung("bert")
    konto(anna, handy=HANDY_A)
    konto(bert, handy=HANDY_B)
    _trip_anlegen(anna, name="Hochtour Anna")
    _trip_anlegen(bert, name="Hochtour Bert")

    zahl = _poll_zahl(monkeypatch, [sms(HANDY_A, "status"), sms(HANDY_B, "status"),
                                    sms(HANDY_UNBEKANNT, "status")])

    assert zahl == 2, f"F008: zwei verarbeitete SMS-Befehle erwartet, gemeldet {zahl}"


def test_f008_kollision_zaehlt_nicht_als_verarbeitet(monkeypatch, aus, stub):
    """F008 (Gegenprobe): eine verworfene Kollision ist kein verarbeiteter
    Befehl."""
    anna, bert = kennung("anna"), kennung("bert")
    konto(anna, handy=HANDY_A)
    konto(bert, handy=HANDY_A)

    assert _poll_zahl(monkeypatch, [sms(HANDY_A, "status")]) == 0


def test_f013_verarbeitungsfehler_haelt_den_poll_nicht_an(monkeypatch, aus, stub):
    """F013 (Spec "fail-soft"; Gegenstueck zu Premium-AC-6
    ``test_ac6_verarbeitungsfehler_laesst_zeiger_wandern_und_zaehler_bei_null``).

    GIVEN zwei SMS im Journal: die erste von einer bestaetigten Nummer, deren
          Konto auf der Platte unter einer unzulaessigen Kennung liegt (echte
          Fehlerquelle: ``Settings.with_user_profile`` wirft
          ``InvalidUserIdError`` in der Befehlsverarbeitung), die zweite ein
          gueltiger Befehl von B.
    WHEN  der Poll laeuft und danach ein zweiter Poll ueber dasselbe Fenster.
    THEN  laeuft der Poll ohne Ausnahme durch, B bekommt genau eine Antwort,
          der Journal-Zeiger steht hinter BEIDEN Nachrichten, kein
          voruebergehender Fehlschlag wird gebucht und der zweite Poll fuehrt
          nichts erneut aus (keine Giftnachricht).
    """
    from app.loader import get_data_root
    from services.inbound_sms_reader import InboundSmsReader

    # Konto mit unzulaessiger Kennung (Punkt), direkt auf der Platte: der
    # Lookup findet es, die Befehlsverarbeitung scheitert daran.
    kaputt = f"smsein.kaputt.{uuid.uuid4().hex[:6]}"
    ordner = get_data_root() / "users" / kaputt
    ordner.mkdir(parents=True)
    (ordner / "user.json").write_text(json.dumps({
        "id": kaputt, "tier": "standard", "language": "de",
        "sms_to": _e164(HANDY_A), "sms_verified_number": _e164(HANDY_A),
        "sms_verified_at": "2026-11-01T00:00:00Z",
    }))
    bert = kennung("bert")
    konto(bert, handy=HANDY_B)
    _trip_anlegen(bert, name="Hochtour Bert")

    erste, zweite = sms(HANDY_A, "status"), sms(HANDY_B, "status")
    journal = [erste, zweite]

    reader, zahl = _poll(monkeypatch, journal=_Journal([journal]),
                         lernen=_LernEndpunkt(status=409))

    assert len(stub.an(_e164(HANDY_B))) == 1, (
        f"F013: der gueltige Befehl HINTER der gescheiterten Nachricht muss "
        f"beantwortet werden: {stub.received!r}")
    assert stub.an(_e164(HANDY_A)) == [], stub.received
    assert reader.last_failed_count == 0, (
        f"F013: ein Verarbeitungsfehler ist kein voruebergehender Fehlschlag "
        f"(wie Premium AC-6), last_failed_count={reader.last_failed_count}")
    assert zahl == 2, zahl
    assert reader._load_last_seen_id(get_data_root()) == int(zweite["id"]), (
        "F013: der Journal-Zeiger muss ueber beide Nachrichten vorgerueckt sein")

    reader2, zahl2 = _poll(monkeypatch, journal=_Journal([journal]),
                           lernen=_LernEndpunkt(status=409), reader=InboundSmsReader())
    assert len(stub.an(_e164(HANDY_B))) == 1, (
        f"F013: der zweite Poll darf nichts erneut ausfuehren: {stub.received!r}")
    assert zahl2 == 0 and reader2.last_failed_count == 0, (zahl2, reader2.last_failed_count)
