"""Issue #3656: Kern-Testlauf sperrt den echten Mailserver.

Spec: docs/specs/modules/egress_guard_kern_mail.md

Befund: ein Kern-Test (Testnutzer-Profil -> ``with_user_profile`` ->
``for_testing()`` ohne ``GZ_TEST_SMTP_*``) baute mit dem Dummy-Zugang ``u``
eine echte SMTP-Verbindung zu ``mail.henemm.com:587`` auf, weil der
Kern-Egress-Waechter (``tests/conftest.py::_egress_guard``) diesen Host als
TEST_ACCESS durchlaesst -> ``auth.failed`` im Stalwart-Log.

Diese Tests laufen OHNE Marker live/email/staging, d. h. unter dem aktiven
Kern-Waechter -- genau dort, wo die Sperre wirken muss. Kein Mock: es wird
der echte ``smtplib``/``imaplib``-Weg bzw. der echte Versandpfad genommen;
die Sperre muss VOR dem Oeffnen eines Sockets greifen.
"""
from __future__ import annotations

import imaplib
import json
import os
import shutil
import smtplib
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest
from pytest_socket import SocketConnectBlockedError

from app.egress_guard import EgressBlockedError

REPO_ROOT = Path(__file__).resolve().parents[2]
_SUBPROC_TIMEOUT_SEC = 180


def _kette_enthaelt_egress_block(exc: BaseException | None) -> bool:
    """Durchlaeuft __cause__/__context__ -- der Versandpfad darf den
    Sperrfehler in einen eigenen Fehlertyp verpacken."""
    gesehen = set()
    while exc is not None and id(exc) not in gesehen:
        if isinstance(exc, EgressBlockedError):
            return True
        gesehen.add(id(exc))
        exc = exc.__cause__ or exc.__context__
    return False


# ─────────────── AC-1: SMTP zu mail.henemm.com gesperrt ───────────────

@pytest.mark.parametrize("host", ["mail.henemm.com", "MAIL.HENEMM.COM", "Mail.Henemm.Com"])
def test_ac1_smtp_zum_echten_mailserver_ist_im_kernlauf_gesperrt(host):
    """GIVEN Kern-Test ohne Marker / WHEN SMTP-Verbindung zu mail.henemm.com
    (beliebige Schreibweise) / THEN EgressBlockedError vor dem Socket."""
    with pytest.raises(EgressBlockedError):
        smtplib.SMTP(host, 587, timeout=5)


def test_ac1_smtp_ssl_zum_echten_mailserver_ist_im_kernlauf_gesperrt():
    """SMTP_SSL nutzt dieselbe ``connect``-Methode -- ebenfalls gesperrt."""
    with pytest.raises(EgressBlockedError):
        smtplib.SMTP_SSL("mail.henemm.com", 465, timeout=5)


# ─────────────── AC-2: IMAP zu mail.henemm.com gesperrt ───────────────

def test_ac2_imap_zum_echten_mailserver_ist_im_kernlauf_gesperrt():
    with pytest.raises(EgressBlockedError):
        imaplib.IMAP4("mail.henemm.com", 143, timeout=5)


def test_ac2_imap_ssl_zum_echten_mailserver_ist_im_kernlauf_gesperrt():
    with pytest.raises(EgressBlockedError):
        imaplib.IMAP4_SSL("MAIL.henemm.com", 993, timeout=5)


# ─────────────── AC-3: abweichende Test-Mailhosts gesperrt ───────────────

def _innerer_lauf(sonde_code: str, env_overrides: dict[str, str]) -> subprocess.CompletedProcess:
    """Startet einen inneren pytest-Lauf mit einer Sondendatei UNTER tests/
    (damit ``tests/conftest.py`` samt Kern-Waechter greift). Die
    Umgebungsvariablen gelten fuer die Settings, aus denen der Waechter seine
    Sperrmenge bildet (einmal je Session)."""
    sonde_dir = Path(tempfile.mkdtemp(dir=REPO_ROOT / "tests" / "tdd", prefix="_gz_3656_sonde_"))
    try:
        sonde_datei = sonde_dir / "test_sonde_3656.py"
        sonde_datei.write_text(sonde_code, encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST_")}
        env.update(env_overrides)
        return subprocess.run(
            [sys.executable, "-m", "pytest", str(sonde_datei), "--no-header",
             "-p", "no:cacheprovider", "-m", "live or not live",
             "--disable-socket", "--allow-unix-socket",
             "--allow-hosts=127.0.0.1,::1,localhost"],
            cwd=str(REPO_ROOT), capture_output=True, text=True,
            timeout=_SUBPROC_TIMEOUT_SEC, env=env,
        )
    finally:
        shutil.rmtree(sonde_dir, ignore_errors=True)


_SONDE_ABWEICHENDE_HOSTS = '''
import imaplib
import smtplib

import pytest

from app.egress_guard import EgressBlockedError


def test_smtp_abweichender_test_smtp_host_gesperrt():
    with pytest.raises(EgressBlockedError):
        smtplib.SMTP("smtp-alt-3656.invalid", 587, timeout=5)


def test_imap_abweichender_imap_host_gesperrt():
    with pytest.raises(EgressBlockedError):
        imaplib.IMAP4("IMAP-alt-3656.invalid", 143, timeout=5)
'''


def test_ac3_abweichende_test_mailhosts_aus_der_umgebung_sind_gesperrt():
    """GIVEN ``GZ_TEST_SMTP_HOST``/``GZ_IMAP_HOST`` zeigen auf andere Hosts
    / WHEN ein Kern-Test dorthin verbindet / THEN EgressBlockedError.

    Ohne Riegel nimmt der Waechter genau diese Hosts in seine dynamische
    Freiliste auf (``install_egress_guard``) und laesst sie durch."""
    proc = _innerer_lauf(
        _SONDE_ABWEICHENDE_HOSTS,
        {"GZ_TEST_SMTP_HOST": "smtp-alt-3656.invalid", "GZ_IMAP_HOST": "imap-alt-3656.invalid"},
    )
    assert proc.returncode == 0, (
        "Abweichende Test-Mailhosts muessen im Kernlauf gesperrt sein.\n"
        f"stdout:\n{proc.stdout[-3000:]}\nstderr:\n{proc.stderr[-2000:]}"
    )
    assert "2 passed" in proc.stdout, proc.stdout[-3000:]


# ─────────────── AC-4: Testnutzer-Pfad mit Dummy-Zugang ───────────────

def test_ac4_testnutzer_versand_mit_dummy_zugang_erreicht_den_mailserver_nicht(monkeypatch):
    """GIVEN Testnutzer-Profil (is_test_user) ohne GZ_TEST_SMTP-Zugangsdaten,
    globaler Dummy-Zugang ``u``/``p`` / WHEN Versand ueber with_user_profile
    -> for_testing -> E-Mail-Kanal / THEN EgressBlockedError statt Anmeldung."""
    from app.config import Settings
    from app.loader import get_data_dir
    from output.channels.email import EmailOutput

    for var in ("GZ_TEST_SMTP_USER", "GZ_TEST_SMTP_PASS", "GZ_TEST_SMTP_HOST"):
        monkeypatch.delenv(var, raising=False)

    user_id = "tdd3656-testnutzer"
    profil_dir = get_data_dir(user_id)
    profil_dir.mkdir(parents=True, exist_ok=True)
    (profil_dir / "user.json").write_text(
        json.dumps({"mail_to": "gregor-test@henemm.com", "is_test_user": True}),
        encoding="utf-8",
    )

    basis = Settings(
        smtp_host="test.invalid", smtp_user="u", smtp_pass="p",
        test_smtp_user=None, test_smtp_pass=None,
        mail_to="gregor-test@henemm.com",
    )
    settings = basis.with_user_profile(user_id)
    # Vorbedingung = der reale Befund: Host umgelenkt, Dummy-Zugang behalten.
    assert settings.smtp_host == "mail.henemm.com"
    assert settings.smtp_user == "u"

    with pytest.raises(Exception) as excinfo:
        EmailOutput(settings).send("Sonde #3656", "<p>Sonde</p>", to="gregor-test@henemm.com")
    assert _kette_enthaelt_egress_block(excinfo.value), (
        "Versand muss am Mail-Riegel scheitern (EgressBlockedError), nicht an "
        f"Netz/Anmeldung: {type(excinfo.value).__name__}: {excinfo.value}"
    )


# ─────────────── AC-6: andere Hosts unberuehrt, kein Leck ───────────────

def test_ac6_localhost_wird_vom_mail_riegel_nicht_abgewiesen():
    """GIVEN aktiver Waechter / WHEN SMTP an localhost (Port ohne Dienst)
    / THEN kein EgressBlockedError (ein abgelehnter Verbindungsaufbau ist ok)."""
    try:
        smtplib.SMTP("127.0.0.1", 1, timeout=2)
    except EgressBlockedError as exc:  # pragma: no cover - das waere der Fehler
        pytest.fail(f"localhost darf nicht vom Mail-Riegel gesperrt sein: {exc}")
    except (OSError, SocketConnectBlockedError):
        # Abgelehnter Verbindungsaufbau (OSError) oder der Loopback-Port-
        # Waechter des Offline-Laufs (--loopback-own-ports) ist ok (#3856).
        pass


_SONDE_KEIN_LECK = '''
import imaplib
import smtplib

from app import egress_guard


def test_a_riegel_aktiv():
    assert smtplib.SMTP.connect is not egress_guard._TRUE_ORIG_SMTP_CONNECT
    assert imaplib.IMAP4.open is not egress_guard._TRUE_ORIG_IMAP_OPEN


@__import__("pytest").mark.live
def test_b_live_test_ohne_waechter_und_riegel():
    assert smtplib.SMTP.connect is egress_guard._TRUE_ORIG_SMTP_CONNECT
    assert imaplib.IMAP4.open is egress_guard._TRUE_ORIG_IMAP_OPEN
'''


def test_ac5_ac6_riegel_nur_im_kernlauf_und_ohne_leck_in_folgetests():
    """GIVEN Kern-Test (Riegel aktiv), danach ein live-markierter Test
    / THEN im live-Test sind SMTP-``connect`` und IMAP-``open`` wieder die
    echten Originale (Ausnahme greift, kein Leck aus dem Vortest)."""
    proc = _innerer_lauf(_SONDE_KEIN_LECK, {})
    assert proc.returncode == 0, (
        f"stdout:\n{proc.stdout[-3000:]}\nstderr:\n{proc.stderr[-2000:]}"
    )
    assert "2 passed" in proc.stdout, proc.stdout[-3000:]
