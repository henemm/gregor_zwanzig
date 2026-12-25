"""#3884: Gregor-Volläufe melden sich an der rechnerweiten Sperre des Plugins an.

Echte pytest-Prozesse in einem verkleinerten Projektbaum: die ECHTE
``tests/conftest.py`` samt Helfern und ``pyproject.toml``, aber nur je eine
winzige Testdatei pro Ordner. So startet ein „Volllauf“ in Sekunden, ohne den
echten Datenbaum zu berühren. Die Sperre liegt in einem eigenen Ordner
(``OPENSPEC_VOLLLAUF_DIR``), das Plugin-Register unter einem eigenen HOME.

Spec: docs/specs/modules/volllauf_sperre_3884.md
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
PROJEKT = "gregor_zwanzig"
FRIST = 90  # Sekunden je Prozess-Schritt, großzügig wegen Serverlast
# Zwei Versuchsabstände der Sperre: so lange darf ein Wartender nichts beginnen.
RUHE = 5

pytestmark = pytest.mark.timeout(300)

_KLEINER_TEST = '''
import os
import subprocess
import sys
from pathlib import Path


def test_klein():
    with open(os.environ["GZ3884_MARKE"], "a") as datei:
        datei.write("{name} " + os.environ.get("OPENSPEC_VOLLLAUF_PID", "-") + "\\n")
    if "GZ3984_OOM" in os.environ:
        eigener = Path("/proc/self/oom_score_adj").read_text().strip()
        kind = subprocess.run(["cat", "/proc/self/oom_score_adj"],
                              capture_output=True, text=True, check=True).stdout.strip()
        arbeiter = os.environ.get("PYTEST_XDIST_WORKER", "-")
        Path(os.environ["GZ3984_OOM"]).write_text(f"{arbeiter} {eigener} {kind}")
    innen =os.environ.pop("GZ3884_INNEN", "")
    if innen:
        halter = Path(os.environ["OPENSPEC_VOLLLAUF_DIR"], "halter.json").read_text()
        Path(os.environ["GZ3884_MARKE"] + ".halter").write_text(halter)
        subprocess.run([sys.executable, "-m", "pytest", innen], check=True, timeout=60)
'''

# Stellvertreter-Plugin: schreibt auf, dass und wofür es gerufen wurde.
_PROTOKOLL_PLUGIN = '''
import os
import sys


def pytest_anmelden(config, projekt):
    assert not any("core/hooks" in p for p in sys.path), "sys.path verändert"
    with open(os.environ["GZ3884_ANMELDUNG"], "a") as datei:
        datei.write("{kennung}:" + projekt + "\\n")
'''


def _echtes_plugin() -> Path:
    """Plugin-Ordner mit der Sperre; ohne ihn (CI) wird begründet übersprungen."""
    register = Path.home() / ".claude" / "plugins" / "installed_plugins.json"
    try:
        eintraege = [
            eintrag
            for name, liste in json.loads(register.read_text())["plugins"].items()
            if name.startswith("agent-os-openspec@")
            for eintrag in liste
        ]
    except (OSError, ValueError, KeyError):
        eintraege = []
    for eintrag in sorted(eintraege, key=lambda e: e.get("scope") != "user"):
        ordner = Path(eintrag["installPath"])
        if (ordner / "core" / "hooks" / "volllauf_sperre.py").is_file():
            return ordner
    pytest.skip("Plugin agent-os-openspec mit Volllauf-Sperre nicht installiert")


def _register(home: Path, inhalt) -> None:
    ordner = home / ".claude" / "plugins"
    ordner.mkdir(parents=True, exist_ok=True)
    text = inhalt if isinstance(inhalt, str) else json.dumps(inhalt)
    (ordner / "installed_plugins.json").write_text(text)


def _eintraege(*paare) -> dict:
    return {"plugins": {"agent-os-openspec@henemm-private": [
        {"scope": scope, "installPath": str(pfad)} for scope, pfad in paare
    ]}}


def _falsches_plugin(ordner: Path, quelltext: "str | None") -> Path:
    hooks = ordner / "core" / "hooks"
    hooks.mkdir(parents=True)
    if quelltext is not None:
        (hooks / "volllauf_sperre.py").write_text(quelltext)
    return ordner


@pytest.fixture(scope="module")
def baum(tmp_path_factory) -> Path:
    wurzel = tmp_path_factory.mktemp("volllauf") / "projekt"
    tests = wurzel / "tests"
    tests.mkdir(parents=True)
    shutil.copy2(ROOT / "pyproject.toml", wurzel)
    for datei in [ROOT / "tests" / "conftest.py", *(ROOT / "tests").glob("_*.py")]:
        shutil.copy2(datei, tests)
    shutil.copytree(ROOT / "tests" / "helpers", tests / "helpers",
                    ignore=shutil.ignore_patterns("__pycache__"))
    for name in ("src", "api"):
        (wurzel / name).symlink_to(ROOT / name)
    for ordner, name in (("tdd", "tdd"), ("unit", "unit"), ("golden/email", "golden")):
        (tests / ordner).mkdir(parents=True)
        (tests / ordner / f"test_klein_{name}.py").write_text(
            _KLEINER_TEST.replace("{name}", name))
    return wurzel


class Lauf:
    """Ein pytest-Prozess im kleinen Baum; Ausgabe geht in eine Datei."""

    def __init__(self, baum: Path, tmp_path: Path, args, *, home: Path, cwd=".",
                 oom: "int | None" = None, **extra):
        self.marke = tmp_path / "marke.txt"
        self.anmeldung = tmp_path / "anmeldung.txt"
        self.log = tmp_path / "ausgabe.txt"
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("OPENSPEC_VOLLLAUF", "PYTEST_", "GZ3884_"))}
        env.update(HOME=str(home), OPENSPEC_VOLLLAUF_DIR=str(tmp_path / "sperre"),
                   GZ3884_MARKE=str(self.marke), GZ3884_ANMELDUNG=str(self.anmeldung),
                   PYTHONDONTWRITEBYTECODE="1", **extra)
        befehl = [sys.executable, "-m", "pytest", *args]
        if oom is not None:  # Startwert selbst setzen: der geerbte hängt vom Aufrufer ab
            befehl = ["sh", "-c", 'echo "$0" > /proc/self/oom_score_adj && exec "$@"',
                      str(oom), *befehl]
        with self.log.open("w") as ziel:
            self.prozess = subprocess.Popen(
                befehl, cwd=baum / cwd, env=env,
                stdout=ziel, stderr=subprocess.STDOUT)

    @property
    def ausgabe(self) -> str:
        return self.log.read_text()

    def warte_auf(self, text: str) -> None:
        ende = time.monotonic() + FRIST
        while text not in self.ausgabe:
            assert self.prozess.poll() is None and time.monotonic() < ende, (
                f"{text!r} nicht gemeldet (Exit {self.prozess.poll()}):\n{self.ausgabe}")
            time.sleep(0.1)

    def ende(self) -> int:
        try:
            return self.prozess.wait(FRIST)
        except subprocess.TimeoutExpired:
            pytest.fail(f"Lauf endet nicht:\n{self.ausgabe}")

    def zeilen(self, pfad: Path) -> "list[str]":
        return pfad.read_text().splitlines() if pfad.exists() else []


@pytest.fixture
def starte(baum, tmp_path):
    laeufe = []

    def _starte(args, **kw):
        laeufe.append(Lauf(baum, tmp_path, args, **kw))
        return laeufe[-1]

    yield _starte
    for lauf in laeufe:
        if lauf.prozess.poll() is None:
            lauf.prozess.kill()
            lauf.prozess.wait()


@pytest.fixture
def plugin_home(tmp_path) -> Path:
    """HOME, dessen Register auf das echte Plugin zeigt."""
    home = tmp_path / "home"
    _register(home, _eintraege(("user", _echtes_plugin())))
    return home


@pytest.fixture
def halter(tmp_path):
    """Fremder Prozess, der die echte Sperre hält, bis ``stdin`` schließt."""
    hooks = _echtes_plugin() / "core" / "hooks"
    code = (f"import sys; sys.path.insert(0, {str(hooks)!r}); import volllauf_sperre as v; "
            "s = v.belegen('fremdprojekt'); print('HAELT', flush=True); "
            "sys.stdin.read(); s.freigeben()")
    env = {k: v for k, v in os.environ.items() if not k.startswith("OPENSPEC_VOLLLAUF")}
    env["OPENSPEC_VOLLLAUF_DIR"] = str(tmp_path / "sperre")
    prozess = subprocess.Popen([sys.executable, "-c", code], env=env, text=True,
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    assert prozess.stdout.readline().strip() == "HAELT"
    yield prozess
    if not prozess.stdin.closed:
        prozess.stdin.close()
    prozess.wait(30)
    prozess.stdout.close()


#: Das Plugin belegt die Sperre bewusst nur unter Linux (``volllauf_sperre.belegen``);
#: Faelle, die eine wirksame Sperre voraussetzen, laufen nur dort (#3913).
NUR_LINUX = pytest.mark.skipif(
    not sys.platform.startswith("linux"),
    reason="Volllauf-Sperre gibt es nur unter Linux (Plugin-Design), #3913")


# --- AC-1 -------------------------------------------------------------------

@pytest.mark.parametrize("args, cwd", [
    (["-n", "2", "--dist", "loadgroup", "--ignore=tests/red/"], "."),
    (["tests/tdd"], "."),
    (["tdd"], "tests"),
], ids=["ohne-ziel-parallel", "tests-tdd", "relativ-aus-tests"])
@NUR_LINUX
def test_ac1_volllauf_wartet_sichtbar_und_startet_von_selbst(
        starte, plugin_home, halter, args, cwd):
    lauf = starte(args, home=plugin_home, cwd=cwd)
    lauf.warte_auf("Volllauf wartet")
    assert "fremdprojekt" in lauf.ausgabe
    assert f"PID {halter.pid}" in lauf.ausgabe
    time.sleep(RUHE)
    assert lauf.prozess.poll() is None
    assert lauf.zeilen(lauf.marke) == [], "Test lief trotz belegter Sperre"

    halter.stdin.close()
    assert lauf.ende() == 0, lauf.ausgabe
    assert any(z.startswith("tdd ") for z in lauf.zeilen(lauf.marke))


# --- AC-2 -------------------------------------------------------------------

@pytest.mark.parametrize("args, erwartet", [
    (["tests/tdd/test_klein_tdd.py"], ["tdd"]),
    (["tests/tdd/test_klein_tdd.py::test_klein"], ["tdd"]),
    (["tests", "-k", "test_klein_tdd"], ["tdd"]),
    (["tests", "--collect-only"], []),
    (["tests/golden/email/", "-q", "--no-header", "--tb=no"], ["golden"]),
    (["tests/unit"], ["unit"]),
], ids=["datei", "node-id", "k", "collect-only", "golden-email", "unit"])
def test_ac2_kleine_laeufe_starten_trotz_belegter_sperre(
        starte, plugin_home, halter, args, erwartet):
    lauf = starte(args, home=plugin_home)
    assert lauf.ende() == 0, lauf.ausgabe
    assert halter.poll() is None, "Halter lief nicht mehr, Test ohne Aussage"
    assert "Volllauf wartet" not in lauf.ausgabe
    assert [z.split()[0] for z in lauf.zeilen(lauf.marke)] == erwartet


@pytest.mark.parametrize("args, cwd, meldet_an", [
    ([], ".", True),
    (["."], ".", True),
    (["tests"], ".", True),
    (["tests/tdd/"], ".", True),
    (["."], "tests/tdd", True),
    (["tests/unit", "tests/tdd"], ".", True),
    (["tests/golden/email"], ".", False),
    (["tests/unit", "tests/golden"], ".", False),
    (["tests/tdd/test_klein_tdd.py", "tests/unit"], ".", False),
], ids=["ohne-ziel", "wurzel", "tests", "tests-tdd", "aus-tests-tdd", "unit-und-tdd",
        "golden-email", "unit-und-golden", "datei-und-unit"])
def test_ac2_nur_ziele_mit_tests_tdd_werden_angemeldet(
        starte, tmp_path, args, cwd, meldet_an):
    """Ohne echtes Plugin, läuft damit auch in der CI."""
    home = tmp_path / "home"
    plugin = _falsches_plugin(tmp_path / "p", _PROTOKOLL_PLUGIN.replace("{kennung}", "user"))
    _register(home, _eintraege(("user", plugin)))
    lauf = starte(args, home=home, cwd=cwd)
    assert lauf.ende() == 0, lauf.ausgabe
    assert lauf.zeilen(lauf.anmeldung) == ([f"user:{PROJEKT}"] if meldet_an else [])


def test_ac2_mail_gate_blockiert_golden_abweichung_trotz_belegter_sperre(
        monkeypatch, tmp_path, halter):
    """Würde der Golden-Lauf des Gates warten, liefe er in dessen 60-s-Grenze
    und das Gate ließe den verfälschten Stand durch."""
    from tests.tdd import test_issue_930_golden_gate as gate

    monkeypatch.setenv("OPENSPEC_VOLLLAUF_DIR", str(tmp_path / "sperre"))
    monkeypatch.delenv("OPENSPEC_VOLLLAUF_PID", raising=False)
    monkeypatch.delenv("PYTEST_XDIST_WORKER", raising=False)
    name = "volllauf-sperre-3884-test"
    repo = gate._make_temp_golden_gate_repo(name)
    try:
        mail = gate._stage_mail_file_change(repo)
        gate._write_matrix_and_validator_nachweis(repo, name, mail)
        gate._corrupt_golden_snapshot(repo)
        ergebnis = gate._run_golden_gate(repo, name)
    finally:
        shutil.rmtree(repo, ignore_errors=True)
    assert halter.poll() is None, "Halter lief nicht mehr, Test ohne Aussage"
    assert ergebnis.returncode == 2, ergebnis.stdout + ergebnis.stderr
    assert "regenerate.py" in ergebnis.stdout + ergebnis.stderr


# --- AC-3 -------------------------------------------------------------------

@NUR_LINUX
def test_ac3_innerer_volllauf_wartet_nicht_auf_den_eigenen(starte, plugin_home):
    lauf = starte(["tests/tdd"], home=plugin_home, GZ3884_INNEN="tests/tdd")
    assert lauf.ende() == 0, lauf.ausgabe
    assert "Volllauf wartet" not in lauf.ausgabe
    gehalten = json.loads(Path(f"{lauf.marke}.halter").read_text())
    assert gehalten["projekt"] == PROJEKT
    assert gehalten["pid"] == lauf.prozess.pid
    # Äußerer und innerer Test liefen, beide unter derselben Sperre.
    assert lauf.zeilen(lauf.marke) == [f"tdd {lauf.prozess.pid}"] * 2


# --- AC-4 -------------------------------------------------------------------

@pytest.mark.parametrize("fall", [
    "kein-register", "kaputtes-json", "falsche-struktur", "eintrag-ohne-pfad",
    "plugin-ohne-sperrdatei", "ohne-funktion", "syntaxfehler",
])
def test_ac4_ohne_nutzbares_plugin_startet_der_lauf_normal(starte, tmp_path, fall):
    home = tmp_path / "home"
    home.mkdir()
    quelltexte = {"plugin-ohne-sperrdatei": None, "ohne-funktion": "X = 1\n",
                  "syntaxfehler": "def (:\n"}
    if fall in quelltexte:
        _register(home, _eintraege(("user", _falsches_plugin(tmp_path / "p", quelltexte[fall]))))
    elif fall != "kein-register":
        _register(home, {
            "kaputtes-json": "{kaputt",
            "falsche-struktur": ["kein", "objekt"],
            "eintrag-ohne-pfad": {"plugins": {"agent-os-openspec@x": [{"scope": "user"}]}},
        }[fall])
    lauf = starte(["tests/tdd"], home=home)
    assert lauf.ende() == 0, lauf.ausgabe
    assert lauf.zeilen(lauf.marke) == ["tdd -"]


# --- AC-5 -------------------------------------------------------------------

@pytest.mark.parametrize("scopes, gewinner", [
    (("project", "user"), "user"),
    (("user", "project"), "user"),
    (("project", "local"), "project"),
], ids=["user-zuletzt", "user-zuerst", "kein-user-dann-erster"])
def test_ac5_registereintrag_mit_scope_user_gewinnt(starte, tmp_path, scopes, gewinner):
    home = tmp_path / "home"
    _register(home, _eintraege(*[
        (s, _falsches_plugin(tmp_path / s, _PROTOKOLL_PLUGIN.replace("{kennung}", s)))
        for s in scopes]))
    lauf = starte(["tests/tdd"], home=home)
    assert lauf.ende() == 0, lauf.ausgabe
    assert lauf.zeilen(lauf.anmeldung) == [f"{gewinner}:{PROJEKT}"]


# --- #3984: bei Speichermangel zuerst den Volllauf beenden ---------------------

@pytest.mark.parametrize("args, vorher, nachher, arbeiter", [
    (["tests", "-n", "2"], 600, 800, "gw"),
    (["tests/tdd"], 600, 800, "-"),
    (["tests/tdd"], 900, 900, "-"),
    (["tests/tdd/test_klein_tdd.py"], 600, 600, "-"),
], ids=["volllauf-parallel", "tests-tdd", "hoeherer-wert-bleibt", "einzelne-datei"])
@pytest.mark.skipif(not sys.platform.startswith("linux"),
                    reason="oom_score_adj gibt es nur unter Linux")
def test_3984_volllauf_wird_bei_speichermangel_zuerst_beendet(
        starte, tmp_path, args, vorher, nachher, arbeiter):
    """Ohne Plugin im HOME: der Wert hängt nicht an der Sperre, gilt auch in der CI."""
    home = tmp_path / "home"
    home.mkdir()
    werte = tmp_path / "oom.txt"
    lauf = starte(args, home=home, oom=vorher, GZ3984_OOM=str(werte))
    assert lauf.ende() == 0, lauf.ausgabe
    name, eigener, kind = werte.read_text().split()
    assert name.startswith(arbeiter)
    assert (eigener, kind) == (str(nachher), str(nachher))


@pytest.mark.parametrize("inhalt", [None, "", "keine Zahl"],
                         ids=["fehlt-wie-auf-macos", "leer", "keine-zahl"])
def test_3984_ohne_nutzbaren_wert_laeuft_der_test_weiter(tmp_path, inhalt):
    from tests.helpers.volllauf_anmeldung import bei_speichermangel_zuerst_beenden

    datei = tmp_path / "oom_score_adj"
    if inhalt is not None:
        datei.write_text(inhalt)
    bei_speichermangel_zuerst_beenden(datei)
    assert (datei.read_text() if datei.exists() else None) == inhalt


def test_3984_ohne_schreibrecht_laeuft_der_test_weiter(tmp_path):
    from tests.helpers.volllauf_anmeldung import bei_speichermangel_zuerst_beenden

    datei = tmp_path / "oom_score_adj"
    datei.write_text("0\n")
    datei.chmod(0o444)
    if os.access(datei, os.W_OK):
        pytest.skip("läuft als root, Schreibrecht nicht entziehbar")
    bei_speichermangel_zuerst_beenden(datei)
    assert datei.read_text() == "0\n"


# --- AC-5 (Konfiguration) -----------------------------------------------------

def test_ac5_openspec_yaml_schaltet_serial_run_ein():
    abschnitt = yaml.safe_load((ROOT / "openspec.yaml").read_text())["qa_gate"]
    assert abschnitt.get("serial_run") is True


@NUR_LINUX
def test_ac5_qa_gate_belegt_die_sperre_mit_unserer_konfiguration(tmp_path):
    hooks = _echtes_plugin() / "core" / "hooks"
    # Kopie außerhalb von Git: im Worktree läse der Loader sonst den Haupt-Checkout.
    projekt = tmp_path / "projekt"
    projekt.mkdir()
    shutil.copy2(ROOT / "openspec.yaml", projekt)
    sperre = tmp_path / "sperre"
    code = (f"import sys; sys.path.insert(0, {str(hooks)!r}); import qa_gate; "
            "from pathlib import Path; s = qa_gate._serial_belegen(Path.cwd()); "
            f"print((Path({str(sperre)!r}) / 'halter.json').exists())")
    env = {k: v for k, v in os.environ.items() if not k.startswith("OPENSPEC_VOLLLAUF")}
    env.update(CLAUDE_PROJECT_DIR=str(projekt), OPENSPEC_VOLLLAUF_DIR=str(sperre))
    out = subprocess.run([sys.executable, "-c", code], cwd=projekt, env=env,
                         capture_output=True, text=True, timeout=60)
    assert out.stdout.strip().splitlines()[-1:] == ["True"], out.stdout + out.stderr
