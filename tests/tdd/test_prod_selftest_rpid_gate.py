"""TDD RED — prod_selftest bewacht die Passkey-RP-ID aus /api/health.

Spec: docs/specs/modules/passkey_rp_konfiguration.md (AC-4)
Kontext: docs/context/feat-2130-passkey-anmeldung.md

Problem: Produktion sendet dem Browser `rpId: "localhost"`, weil
`GZ_WEBAUTHN_RP_ID` nirgends gesetzt ist und der Default in
internal/config/config.go:45 auf "localhost" steht. Der Ausfall blieb drei
Monate unbemerkt, weil kein Gate den effektiven Wert je gegen den echten
Produktions-Hostnamen gehalten hat.

Fix (noch NICHT implementiert, deshalb RED): `_check_health()` liest das neue
Feld `webauthn_rpid` aus der bereits geholten /api/health-Antwort und vergleicht
es gegen `urlparse(PROD_BASE).hostname`. Abweichung oder fehlendes Feld ->
`(False, msg)` -> Phase 2 des Selbsttests schlaegt fehl.

KEIN Netz: `_http_get` wird per monkeypatch durch einen Recorder ersetzt, der
stur die bei der Konstruktion gesetzte Antwort liefert. Er kennt weder das
Feld `webauthn_rpid` noch den erwarteten Hostnamen und spiegelt damit nicht die
zu testende Logik zurueck.

Der erwartete Hostname wird aus `mod.PROD_BASE` abgeleitet, nicht als Literal
gesetzt — sonst wuerden zwei Literale gegeneinander geprueft statt der
tatsaechlichen Zusicherung.

Das Modul wird bewusst aus der stabilen WORKTREE-Kopie geladen (Muster:
tests/tdd/test_prod_selftest_internal_url_skip.py), nicht aus dem Hauptrepo.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from urllib.parse import urlparse

import pytest

WORKTREE_DIR = Path(__file__).resolve().parents[2]
HOOKS_DIR = WORKTREE_DIR / ".claude" / "hooks"
PROD_SELFTEST = HOOKS_DIR / "prod_selftest.py"


def _load_prod_selftest_module():
    """Laedt prod_selftest.py als Modul aus der stabilen Worktree-Kopie."""
    if str(HOOKS_DIR) not in sys.path:
        sys.path.insert(0, str(HOOKS_DIR))
    spec = importlib.util.spec_from_file_location("prod_selftest_2130", PROD_SELFTEST)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


mod = _load_prod_selftest_module()

# Der erwartete Wert ist der Hostname der Produktions-Basis-URL, die der
# Selbsttest ohnehin schon kennt — kein zweites Literal im Test.
EXPECTED_RPID = urlparse(mod.PROD_BASE).hostname


class _HealthResponder:
    """Ehrlicher Netz-Grenze-Seam: liefert stur den bei der Konstruktion
    gesetzten Status und Rumpf. Kennt weder das Feld `webauthn_rpid` noch den
    erwarteten Hostnamen."""

    def __init__(self, payload: dict, status: int = 200):
        self.payload = payload
        self.status = status
        self.calls: list[str] = []

    def __call__(self, url: str, follow_redirects: bool = False, **_kwargs):
        # **_kwargs: seit #3854 darf _check_health zusaetzlich Header
        # (X-GZ-Status-Token) mitgeben; dieser Seam ignoriert sie bewusst.
        self.calls.append(url)
        return self.status, json.dumps(self.payload).encode("utf-8")


def test_expected_rpid_is_derived_from_prod_base():
    """Vorbedingung dieser Testdatei: PROD_BASE traegt einen echten Hostnamen."""
    assert EXPECTED_RPID, f"PROD_BASE ohne Hostname: {mod.PROD_BASE!r}"


class TestCheckHealthRpidGate:
    """AC-4: _check_health() haelt webauthn_rpid gegen den Prod-Hostnamen."""

    @pytest.fixture(autouse=True)
    def _status_token_gesetzt(self, monkeypatch):
        # Seit #3854 braucht der Health-Check GZ_STATUS_TOKEN; diese Klasse
        # prueft die RP-ID-Logik und setzt das Token deshalb immer.
        monkeypatch.setenv("GZ_STATUS_TOKEN", "rpid-gate-token-3854-0123456789abcdef")

    @pytest.mark.parametrize(
        "falsche_rpid",
        [
            "localhost",  # der real ausgelieferte Defekt (#2130)
            "staging.gregor20.henemm.com",  # Staging-Wert versehentlich in Prod
            "",  # leer statt abgeleitet
        ],
    )
    def test_abweichende_rpid_ergibt_false(self, monkeypatch, falsche_rpid):
        responder = _HealthResponder(
            {"status": "ok", "version": "0.1.0", "webauthn_rpid": falsche_rpid}
        )
        monkeypatch.setattr(mod, "_http_get", responder)

        ok, msg = mod._check_health()

        assert ok is False, (
            f"AC-4: webauthn_rpid={falsche_rpid!r} weicht von {EXPECTED_RPID!r} ab — "
            f"_check_health muss False liefern, bekommen {(ok, msg)!r}"
        )
        assert falsche_rpid in msg or "rpid" in msg.lower() or "rp-id" in msg.lower(), (
            f"AC-4: die Meldung muss die Abweichung benennen, bekommen {msg!r}"
        )

    def test_fehlendes_feld_ergibt_false(self, monkeypatch):
        # Vor dem Fix (und bei einem Rueckbau des Health-Felds) fehlt das Feld
        # ganz — das darf NICHT als "in Ordnung" durchgehen, sonst bewacht das
        # Gate genau den Zustand nicht, der drei Monate unbemerkt blieb.
        responder = _HealthResponder({"status": "ok", "version": "0.1.0"})
        monkeypatch.setattr(mod, "_http_get", responder)

        ok, msg = mod._check_health()

        assert ok is False, (
            f"AC-4: fehlendes webauthn_rpid muss False ergeben, bekommen {(ok, msg)!r}"
        )

    def test_korrekte_rpid_ergibt_true(self, monkeypatch):
        responder = _HealthResponder(
            {"status": "ok", "version": "0.1.0", "webauthn_rpid": EXPECTED_RPID}
        )
        monkeypatch.setattr(mod, "_http_get", responder)

        ok, msg = mod._check_health()

        assert ok is True, (
            f"AC-4: korrekte RP-ID {EXPECTED_RPID!r} muss True ergeben, "
            f"bekommen {(ok, msg)!r}"
        )
        assert len(responder.calls) == 1, (
            f"erwartet genau ein _http_get auf /api/health, bekommen {responder.calls}"
        )

    def test_bestehende_pruefungen_bleiben_wirksam(self, monkeypatch):
        # Nicht-Aufweichen: die vorhandene status-Pruefung darf durch die neue
        # RP-ID-Pruefung nicht ersetzt werden.
        responder = _HealthResponder(
            {"status": "degraded", "webauthn_rpid": EXPECTED_RPID}
        )
        monkeypatch.setattr(mod, "_http_get", responder)

        ok, _msg = mod._check_health()
        assert ok is False, "status != ok muss weiterhin False ergeben"


# ---------------------------------------------------------------------------
# Issue #3854 AC-7: /api/health gibt Details nur mit X-GZ-Status-Token.
# Spec: docs/specs/modules/health_status_token.md
#
# Echter lokaler HTTP-Server (kein _http_get-Ersatz): er verhaelt sich wie das
# neue Backend und liefert die volle Antwort NUR, wenn der Header dem Token
# entspricht, sonst die Kurzform {"status":"ok"}. Hermetisch: GZ_STATUS_TOKEN
# aus der Umgebung entfernt, Arbeitsverzeichnis und REPO_DIR auf tmp_path
# (dort liegt ggf. die .env), PROD_BASE/HEALTH_URL auf den Testserver.
# ---------------------------------------------------------------------------

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

AC7_TOKEN = "selftest-status-token-3854-0123456789abcdef"


@pytest.fixture
def health_server(monkeypatch, tmp_path):
    gesehen: list[str | None] = []

    class _Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            kopf = self.headers.get("X-GZ-Status-Token")
            gesehen.append(kopf)
            if self.path != "/api/health":
                self.send_response(404)
                self.end_headers()
                return
            host = self.server.server_address[0]
            if kopf == AC7_TOKEN:
                payload = {
                    "status": "ok",
                    "version": "0.1.0",
                    "python_core": "ok",
                    "commit": "abc1234",
                    "webauthn_rpid": host,
                }
            else:
                payload = {"status": "ok"}
            rumpf = json.dumps(payload).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(rumpf)))
            self.end_headers()
            self.wfile.write(rumpf)

        def log_message(self, *args):  # still
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_address[1]}"

    monkeypatch.setattr(mod, "PROD_BASE", base)
    monkeypatch.setattr(mod, "HEALTH_URL", f"{base}/api/health")
    monkeypatch.setattr(mod, "REPO_DIR", tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("GZ_STATUS_TOKEN", raising=False)
    try:
        yield gesehen
    finally:
        server.shutdown()
        server.server_close()


class TestCheckHealthStatusToken:
    """AC-7: Health-Pruefung sendet GZ_STATUS_TOKEN, fehlt es: lauter FAIL."""

    def test_token_aus_umgebung_ergibt_pass(self, health_server, monkeypatch):
        monkeypatch.setenv("GZ_STATUS_TOKEN", AC7_TOKEN)

        ok, msg = mod._check_health()

        assert health_server == [AC7_TOKEN], (
            f"AC-7: /api/health muss mit X-GZ-Status-Token aus GZ_STATUS_TOKEN abgefragt werden, "
            f"gesehene Header: {health_server!r}"
        )
        assert ok is True, f"AC-7: mit gueltigem Token muss die Pruefung gruen sein, bekommen {(ok, msg)!r}"

    def test_token_aus_env_datei_ergibt_pass(self, health_server, tmp_path):
        (tmp_path / ".env").write_text(f"GZ_STATUS_TOKEN={AC7_TOKEN}\n")

        ok, msg = mod._check_health()

        assert health_server == [AC7_TOKEN], (
            f"AC-7: Token muss auch aus der .env gelesen werden, gesehene Header: {health_server!r}"
        )
        assert ok is True, f"AC-7: Token aus .env muss gruen ergeben, bekommen {(ok, msg)!r}"

    def test_ohne_token_lauter_fail_mit_hinweis(self, health_server):
        ok, msg = mod._check_health()

        assert ok is False, f"AC-7: ohne Token darf die Pruefung nicht gruen sein, bekommen {(ok, msg)!r}"
        assert "GZ_STATUS_TOKEN" in msg, (
            f"AC-7: die Meldung muss klar auf das fehlende GZ_STATUS_TOKEN hinweisen, bekommen {msg!r}"
        )

    def test_falsches_token_ergibt_fail(self, health_server, monkeypatch):
        monkeypatch.setenv("GZ_STATUS_TOKEN", "falsch")

        ok, msg = mod._check_health()

        assert ok is False, f"AC-7: mit falschem Token kommt nur die Kurzform -> FAIL, bekommen {(ok, msg)!r}"


class TestRunSelftestOhneStatusToken:
    """AC-7, Wirkstelle run_selftest: fehlt GZ_STATUS_TOKEN, bricht der
    gesamte Selbsttest in Phase 2 mit Exit 1 ab und der Bericht nennt das
    Token (F001: die Verdrahtung `if not health_ok` war sonst ungeprueft).

    findings=[] haelt den Lauf vor Phase 5 (sudo-Wächter): ohne Abbruch in
    Phase 2 endete er mit Exit 0 („keine Findings zu prüfen“)."""

    def test_run_selftest_ohne_token_exit_1_mit_hinweis(self, health_server, tmp_path, monkeypatch):
        from tests.tdd.conftest import _init_evidence_free_repo, _make_e2e_verified

        root = tmp_path / "repo"
        head = _init_evidence_free_repo(root)
        monkeypatch.setattr(mod, "REPO_DIR", root)
        assert not (root / ".env").exists() and not (tmp_path / ".env").exists()

        e2e_path = _make_e2e_verified(tmp_path, verified_commit=head, findings=[])
        workflow_name = "fix-3854-ac7-ohne-token"
        report_path = root / "docs" / "artifacts" / workflow_name / "prod-selftest.md"

        rc = mod.run_selftest(e2e_path, workflow_name, scope="backend", explicit_path=True)

        assert rc == 1, f"AC-7: ohne GZ_STATUS_TOKEN muss der Selbsttest mit Exit 1 abbrechen, bekam {rc}"
        bericht = report_path.read_text()
        assert "**Verdict: FAIL**" in bericht, f"Bericht muss FAIL zeigen:\n{bericht}"
        assert "GZ_STATUS_TOKEN" in bericht, f"Bericht muss das fehlende Token nennen:\n{bericht}"
        assert health_server == [], (
            f"ohne Token darf /api/health gar nicht erst abgefragt werden, gesehen: {health_server!r}"
        )
