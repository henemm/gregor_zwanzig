"""TDD RED -- Gate-Weg für den Abweichungs-Alarm: ``send_gate_test_mails.py --only deviation`` (#3626).

Spec: docs/specs/modules/feat_3626_s2_deviation_staging_pruefweg.md (AC-7..AC-10)

Kern-Schicht, kein Netz: das Skript läuft ECHT bis zum Draht (``NotificationService``,
Renderer, ``EmailOutput`` samt Guards); ersetzt ist nur ``smtplib.SMTP`` durch die
aufzeichnende Gegenstelle ``draht`` aus ``tests/tdd/test_gate_testmails_zweisprachig.py``.
Die eingelieferten Mails prüft der ECHTE S1-Prüfer
``.claude/hooks/deviation_alert_mail_validator.py`` als Unterprozess mit ``--eml``
(``validator_lauf``: Hook-Kopie, Log in ``tmp_path``), mit genau den Argumenten, die das
Skript als fertigen Prüfaufruf ausgibt (nur ``--konfig`` absolut aufgelöst).

Von diesen Tests festgelegte Schnittstelle (GREEN baut genau diese)
--------------------------------------------------------------------
``main(["--only", "deviation", "--lang", de|en], herkunft=...) -> 0``
    sendet GENAU zwei Mails ``X-GZ-Mail-Type: deviation-alert``, zuerst den Trip-Alarm
    (``NotificationService.send_deviation_alert``), dann den Orts-Vergleichs-Alarm
    (``send_multi_location_deviation_alert``), beide mit ``Settings.for_testing()``,
    an ``gregor-test@henemm.com`` (de) bzw. ``gregor-test+en@henemm.com`` (en);
    der Lauf-Token steht im Betreff beider Mails.
Ausgabe (stdout): ``Token fuer diesen Lauf: <token>`` und je Fall EINE Zeile mit dem fertigen
    Prüfaufruf, die ``deviation_alert_mail_validator.py`` enthält und per ``shlex`` zerlegbar
    ist; Argumente danach: ``--konfig <fixture>`` (Pfad absolut oder relativ zur Repo-Wurzel),
    ``--kontext trip|vergleich``, ``--subject-contains <fallgenauer Filter mit Token>`` (#3708),
    ``--lang de|en``.
    Reihenfolge der Zeilen = Reihenfolge der Mails (trip, vergleich).
Fixtures (einzige Soll-Quelle für Sende- und Prüferseite): ``tests/fixtures/deviation_gate/trip.json``
    (Trip-JSON im Persistenzformat, mit ``stages``) und ``.../vergleich.json`` (Vergleichs-Preset mit
    ``location_ids``).
``--lang en`` außerhalb Staging-Herkunft: Exit 3 vor jedem Versand (Herkunftssperre #2813).
Standardlauf ohne ``--only`` sendet keinen Abweichungs-Alarm.
#3692 (Paket #3691, AC-11): danach je eine Schwellen-Mail Trip und Vergleich (Soll-Quelle
    ``trip_schwelle.json``/``vergleich_schwelle.json``); die Ampel-Mails bleiben die ersten zwei.
Doku: ``/e2e-verify`` mit Abschnitt „Abweichungs-Alarm“, ``mail_validators.md`` §6 nennt beide Sendewege.
"""
# ruff: noqa: F811
from __future__ import annotations

import email
import email.header
import json
import re
import shlex
from pathlib import Path

import pytest

from tests.helpers.mail_lang_fixture import validator_lauf
from tests.tdd.test_gate_testmails_zweisprachig import (  # noqa: F401
    BASIS, SUB_EN, _skript, draht,
)

ROOT = Path(__file__).resolve().parents[2]
NAME = "deviation_alert_mail_validator"
FIX_DIR = ROOT / "tests" / "fixtures" / "deviation_gate"
FIX = {"trip": FIX_DIR / "trip.json", "vergleich": FIX_DIR / "vergleich.json"}
FIX_SCHWELLE = {"trip": FIX_DIR / "trip_schwelle.json", "vergleich": FIX_DIR / "vergleich_schwelle.json"}
E2E_VERIFY = ROOT / ".claude" / "commands" / "e2e-verify.md"
MAIL_VALIDATORS = ROOT / "docs" / "reference" / "mail_validators.md"


def _lauf_deviation(draht, capsys, lang: str):
    """``--only deviation`` echt bis zum Draht; argparse-Ablehnung wird ein klarer RED."""
    vorher = len(draht)
    kw = {"herkunft": lambda _root: "staging"} if lang == "en" else {}
    try:
        code = _skript().main(["--only", "deviation", "--lang", lang], **kw)
    except SystemExit as exc:
        pytest.fail(f"send_gate_test_mails.py kennt --only deviation nicht (argparse Exit {exc.code})")
    out = capsys.readouterr().out
    assert code == 0, out
    m = re.search(r"Token fuer diesen Lauf: (\w+)", out)
    assert m, out
    return draht[vorher:], m.group(1), out


def _pruefaufrufe(out: str) -> list[list[str]]:
    """Argumente nach dem Prüfer-Skript je ausgegebener Prüfaufruf-Zeile."""
    aufrufe = []
    for zeile in out.splitlines():
        if f"{NAME}.py" not in zeile:
            continue
        teile = shlex.split(zeile)
        i = next(i for i, t in enumerate(teile) if t.endswith(f"{NAME}.py"))
        aufrufe.append(teile[i + 1:])
    return aufrufe


def _wert(argv, flag):
    assert flag in argv, f"{flag} fehlt im Prüfaufruf: {argv}"
    return argv[argv.index(flag) + 1]


def _absolut(pfad: str) -> Path:
    p = Path(pfad)
    return (p if p.is_absolute() else ROOT / p).resolve()


def _mit_konfig(argv: list[str], konfig: Path) -> list[str]:
    neu = list(argv)
    neu[neu.index("--konfig") + 1] = str(konfig)
    return neu


# --------------------------------------------------------------------------- Fixtures
@pytest.mark.parametrize("kontext", ["trip", "vergleich"])
def test_fixtures_existieren_als_soll_quelle(kontext):
    assert FIX[kontext].exists(), f"Fixture fehlt: {FIX[kontext].relative_to(ROOT)}"
    daten = json.loads(FIX[kontext].read_text(encoding="utf-8"))
    assert isinstance(daten, dict) and daten.get("id")
    if kontext == "trip":
        assert isinstance(daten.get("stages"), list) and daten["stages"]
    else:
        assert isinstance(daten.get("location_ids"), list) and daten["location_ids"]


# --------------------------------------------------------------------------- AC-7
@pytest.mark.parametrize("lang,empfaenger", [("de", BASIS), ("en", SUB_EN)])
def test_ac7_only_deviation_sendet_trip_und_vergleich_mit_token(draht, capsys, lang, empfaenger):
    mails, token, out = _lauf_deviation(draht, capsys, lang)
    # Ampel-Paar (trip, vergleich) zuerst; die genaue Gesamtzahl inkl. Schwellen-Mails prüft AC-11 (#3692).
    assert len(mails) >= 2, f"je ein Trip- und Vergleichs-Alarm erwartet, eingeliefert: {len(mails)}"
    for an, roh in mails:
        msg = email.message_from_string(roh)
        assert an == [empfaenger] and msg["To"] == empfaenger
        assert msg["X-GZ-Mail-Type"] == "deviation-alert"
        assert msg["X-GZ-Lang"] == lang
        betreff = str(email.header.make_header(email.header.decode_header(msg["Subject"])))
        assert token in betreff, betreff
    aufrufe = _pruefaufrufe(out)
    assert len(aufrufe) == len(mails), out
    for argv, kontext in zip(aufrufe[:2], ("trip", "vergleich")):
        assert _wert(argv, "--kontext") == kontext
        assert _absolut(_wert(argv, "--konfig")) == FIX[kontext].resolve()
        # #3708: fallgenauer Filter mit Token (Eindeutigkeit je Mail: test_3708_…)
        assert token in _wert(argv, "--subject-contains")
        assert _wert(argv, "--subject-contains") != token
        assert _wert(argv, "--lang") == lang
        assert "--mail-type" not in argv


# --------------------------------------------------------------------------- AC-7 Exit
def _ablehnender_draht(monkeypatch, draht, ablehnen) -> list:
    """Mail-Senke wie ``draht``, die Mails mit ``ablehnen(betreff)`` dauerhaft abweist (554).
    Rückgabe: Liste der abgewiesenen Betreffe (füllt sich beim Lauf)."""
    import smtplib

    from output.channels import email as email_module

    echt = email_module.smtplib.SMTP
    abgewiesen: list[str] = []

    class _Smtp(echt):
        def sendmail(self, from_addr, to_addrs, msg):
            kopf = email.message_from_string(msg)["Subject"]
            betreff = str(email.header.make_header(email.header.decode_header(kopf)))
            if ablehnen(betreff):
                abgewiesen.append(betreff)
                raise smtplib.SMTPDataError(554, b"abgelehnt (Testsenke)")
            return super().sendmail(from_addr, to_addrs, msg)

    monkeypatch.setattr(email_module.smtplib, "SMTP", _Smtp)
    return abgewiesen


@pytest.mark.parametrize("scheitert", ["trip", "vergleich"])
def test_ac7_gescheiterter_versand_ergibt_exit_1(monkeypatch, draht, capsys, scheitert):
    ist_vergleich = lambda betreff: "Ort 1" in betreff  # noqa: E731 - Vergleich nennt die Orte
    abgewiesen = _ablehnender_draht(monkeypatch, draht, ist_vergleich if scheitert == "vergleich"
                                    else (lambda betreff: not ist_vergleich(betreff)))
    code = _skript().main(["--only", "deviation", "--lang", "de"])
    out = capsys.readouterr().out
    versuche = len(re.findall(r"Abweichungs-Alarm \S+ gesendet: ", out))
    assert abgewiesen and draht, f"eine Mail scheitert, die andere(n) gehen durch: {out}"
    assert len(draht) + len(abgewiesen) == versuche, f"die anderen Mails müssen durchgehen: {out}"
    assert re.search(rf"Abweichungs-Alarm {scheitert} gesendet: False", out), out
    assert code == 1, "gescheiterter Versand darf das Gate nicht grün melden"


# --------------------------------------------------------------------------- AC-8
def test_ac8_lang_en_im_worktree_bleibt_gesperrt(draht, capsys):
    try:
        code = _skript().main(["--lang", "en", "--only", "deviation"])
    except SystemExit as exc:
        pytest.fail(f"--only deviation unbekannt (argparse Exit {exc.code}) statt Herkunftssperre")
    aus = capsys.readouterr()
    assert code == 3
    assert draht == []
    assert "gregor_zwanzig_staging" in aus.err
    assert "Token fuer diesen Lauf" not in aus.out


def test_ac8_standardlauf_sendet_keinen_abweichungs_alarm(draht, capsys):
    assert _skript().main([]) == 0
    typen = [email.message_from_string(roh)["X-GZ-Mail-Type"] for _an, roh in draht]
    assert typen and "deviation-alert" not in typen


# --------------------------------------------------------------------------- AC-9
@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac9_gate_mail_besteht_den_echten_pruefer(draht, capsys, tmp_path, lang):
    mails, _token, out = _lauf_deviation(draht, capsys, lang)
    aufrufe = _pruefaufrufe(out)
    assert len(mails) >= 2 and len(aufrufe) == len(mails), out
    for (_an, roh), argv in zip(mails, aufrufe):
        konfig = _absolut(_wert(argv, "--konfig"))
        lauf, _ = validator_lauf(tmp_path, NAME, roh.encode(), *_mit_konfig(argv, konfig))
        assert lauf.returncode == 0, f"{_wert(argv, '--kontext')}: {lauf.stdout}{lauf.stderr}"
        assert "E2E bestanden" in lauf.stdout


_ALLE_METRIKEN = ("temperature", "wind", "gust", "precipitation", "visibility", "uv_index",
                  "fresh_snow", "thunder", "rain_probability", "freezing_level")


def _verfaelschte_kopie(tmp_path: Path, quelle: Path) -> Path:
    """Gegenprobe: an der Fixture-KOPIE 'Alarm ab' jeder Metrik auf nie (Merge, nichts ersetzt).
    Jedes Ereignis der Mail gehört dann zu einer nicht alarmfähigen Metrik -> Exit 1."""
    text = quelle.read_text(encoding="utf-8")
    daten = json.loads(text)
    dc = daten.setdefault("display_config", {}) or {}
    daten["display_config"] = dc
    ampel = dc.setdefault("ampel", {}) or {}
    dc["ampel"] = ampel
    metriken = ampel.setdefault("metrics", {}) or {}
    ampel["metrics"] = metriken
    for mid in _ALLE_METRIKEN:
        metriken[mid] = {**(metriken.get(mid) or {}), "alarm_ab": "never"}
    neu = json.dumps(daten, ensure_ascii=False)
    assert neu != json.dumps(json.loads(text), ensure_ascii=False), "Vorbedingung: Verfälschung greift"
    ziel = tmp_path / f"verfaelscht_{quelle.name}"
    ziel.write_text(neu, encoding="utf-8")
    return ziel


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac9_gegenprobe_verfaelschte_einstellung_exit_1(draht, capsys, tmp_path, lang):
    mails, _token, out = _lauf_deviation(draht, capsys, lang)
    aufrufe = _pruefaufrufe(out)
    assert len(mails) >= 2 and len(aufrufe) == len(mails), out
    # 'Alarm ab' wirkt nur auf Ampel-Ereignisse: Gegenprobe an den Ampel-Mails (Soll FIX);
    # die Schwellen-Mails haben ihre eigene Gegenprobe in AC-11.
    ampel = [(m, a) for m, a in zip(mails, aufrufe) if _absolut(_wert(a, "--konfig")) in
             {FIX["trip"].resolve(), FIX["vergleich"].resolve()}]
    assert len(ampel) == 2, out
    for (_an, roh), argv in ampel:
        falsch = _verfaelschte_kopie(tmp_path, _absolut(_wert(argv, "--konfig")))
        lauf, _ = validator_lauf(tmp_path, NAME, roh.encode(), *_mit_konfig(argv, falsch))
        assert lauf.returncode == 1, f"{_wert(argv, '--kontext')}: {lauf.stdout}{lauf.stderr}"


# --------------------------------------------------------------------------- AC-10
def _abschnitt(text: str, kopf_muster: str) -> str:
    """Text ab der Überschrift (Muster) bis zur nächsten Überschrift gleicher/höherer Ebene."""
    m = re.search(rf"^(#+)[^\n]*{kopf_muster}[^\n]*$", text, re.M)
    assert m, f"Überschrift mit {kopf_muster!r} fehlt"
    ebene = len(m.group(1))
    rest = text[m.end():]
    ende = re.search(rf"^#{{1,{ebene}}} ", rest, re.M)
    return rest[: ende.start()] if ende else rest


def test_ac10_e2e_verify_beschreibt_abweichungs_alarm():
    # doc-compliance-test: Verhaltensnachweis ist der Live-Lauf in /e2e-verify
    teil = _abschnitt(E2E_VERIFY.read_text(encoding="utf-8"), "Abweichungs-Alarm")
    assert "staging_mail_pruefen.py --typ deviation" in teil
    assert "send_gate_test_mails.py --only deviation" in teil
    assert "deviation_alert_mail_validator.py" in teil
    exit_zeilen = " ".join(z for z in teil.splitlines() if "Exit" in z)
    for code in ("0", "1", "2"):
        assert code in exit_zeilen, f"Exit-Code {code} im Abschnitt nicht erklärt"


def test_ac10_mail_validators_ordnet_deviation_alert_beiden_sendewegen_zu():
    # doc-compliance-test
    teil = _abschnitt(MAIL_VALIDATORS.read_text(encoding="utf-8"), r"deviation_alert_mail_validator\.py")
    assert "deviation-alert" in teil
    assert "--typ deviation" in teil, "Staging-Werkzeug als Sendeweg fehlt"
    assert "--only deviation" in teil, "Gate-Skript als Sendeweg fehlt"


# --------------------------------------------------------------------------- AC-11 (#3691/#3692)
# Spec: docs/specs/modules/fix_3691_deviation_pruefer_schwellen_aufbau.md (AC-11).
# Schnittstelle (GREEN baut genau diese): ``--only deviation`` sendet GENAU vier Mails in dieser
# Reihenfolge -- Trip-Ampel, Vergleich-Ampel, Trip-Schwelle, Vergleich-Schwelle -- und gibt je
# Mail einen Prüfaufruf aus; die Schwellen-Aufrufe nennen ``trip_schwelle.json`` bzw.
# ``vergleich_schwelle.json`` als ``--konfig``. Die Schwellen-Ereignisse tragen keine Ampel-Art;
# |neu - alt| = 1,2 x Schwelle wie der Test-Alarm (#3441, Böen-Regel 50 -> Änderung 60 km/h).
# Eingefrorene Kopie des S1-Prüfers vor #3691 (nur Ampel-Aufbau); Herkunft: Commit 42836e571,
# ``.claude/hooks/deviation_alert_mail_validator.py``. Als Datei abgelegt statt per ``git show``:
# CI checkt flach aus (der Commit fehlt dort), und eine umgeschriebene Historie bräche sonst.
PRUEFER_AMPEL_ONLY = FIX_DIR / "deviation_alert_mail_validator_ampel_only.py.txt"
_FARBPAAR = re.compile(r"\b(grün|gelb|orange|rot|green|yellow|red) → (grün|gelb|orange|rot|green|"
                       r"yellow|orange|red)\b")
_KARTE = {"de": ("Wo & wann", "Änderung 60 km/h", "Alarm-Schwelle 50 km/h"),
          "en": ("Where & when", "Change 60 km/h", "alert threshold 50 km/h")}
_MEHRFACH = {"de": ("Änderung", "Schwelle"), "en": ("Change", "Threshold")}


def _text(roh: str) -> str:
    msg = email.message_from_string(roh)
    return next(p.get_payload(decode=True).decode(p.get_content_charset() or "utf-8")
                for p in msg.walk() if p.get_content_type() == "text/plain")


def _schwellen_lauf(draht, capsys, lang):
    mails, token, out = _lauf_deviation(draht, capsys, lang)
    aufrufe = _pruefaufrufe(out)
    assert len(mails) == 4, f"Ampel- UND Schwellen-Mail je Trip und Vergleich erwartet, eingeliefert: {len(mails)}"
    assert len(aufrufe) == 4, out
    soll = [("trip", FIX["trip"]), ("vergleich", FIX["vergleich"]),
            ("trip", FIX_SCHWELLE["trip"]), ("vergleich", FIX_SCHWELLE["vergleich"])]
    for argv, (kontext, fixture) in zip(aufrufe, soll):
        assert _wert(argv, "--kontext") == kontext, argv
        assert _absolut(_wert(argv, "--konfig")) == fixture.resolve(), argv
        assert token in _wert(argv, "--subject-contains") and _wert(argv, "--lang") == lang
    return mails, aufrufe


@pytest.mark.parametrize("kontext", ["trip", "vergleich"])
def test_ac11_schwellen_fixture_existiert_als_soll_quelle(kontext):
    daten = json.loads(FIX_SCHWELLE[kontext].read_text(encoding="utf-8"))
    if kontext == "trip":
        assert isinstance(daten.get("stages"), list) and daten["stages"]
        assert [r["metric"] for r in daten["alert_rules"] if r["enabled"]] == ["wind_gust"]
    else:
        # Die Auswahl macht Böen und Gewitter alarmfähig, nicht die alten Stufen (#3964).
        assert daten["location_ids"]
        assert daten["display_config"]["active_metrics"] == ["gust_max_kmh", "thunder_level_max"]


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac11_schwellen_mails_bestehen_den_erweiterten_pruefer(draht, capsys, tmp_path, lang):
    mails, aufrufe = _schwellen_lauf(draht, capsys, lang)
    for i, ((_an, roh), argv) in enumerate(zip(mails, aufrufe)):
        if i >= 2:  # Schwellen-Mails: Aufbau Schwelle, kein Ampel-Farbpaar
            text = _text(roh)
            assert not _FARBPAAR.search(text), f"Schwellen-Mail trägt ein Ampel-Farbpaar:\n{text}"
            muss = _KARTE[lang] if _wert(argv, "--kontext") == "trip" else _MEHRFACH[lang]
            for teil in muss:
                assert teil in text, f"{teil!r} fehlt in der Schwellen-Mail ({lang}):\n{text}"
        konfig = _absolut(_wert(argv, "--konfig"))
        lauf, _ = validator_lauf(tmp_path, NAME, roh.encode(), *_mit_konfig(argv, konfig))
        assert lauf.returncode == 0, f"Mail {i + 1}: {lauf.stdout}{lauf.stderr}"
        assert "E2E bestanden" in lauf.stdout


def _schwellen_aus(quelle: Path, tmp_path: Path) -> Path:
    """Gegenprobe an der Fixture-KOPIE: keine Schwellen-Metrik der Mail ist alarmfähig
    (Trip: Böen-Regel aus und eine aktive Regel für eine andere Metrik, damit der Böen-Rückfall
    nicht greift; Vergleich: Auswahl ``active_metrics`` ohne Böen und Gewitter)."""
    daten = json.loads(quelle.read_text(encoding="utf-8"))
    if "alert_rules" in daten:
        for r in daten["alert_rules"]:
            r["enabled"] = False
        daten["alert_rules"].append({"id": "r-precip", "kind": "absolute",
                                     "metric": "precipitation_sum", "threshold": 5, "unit": "mm",
                                     "severity": "warning", "enabled": True, "channels": ["email"]})
    else:
        daten["display_config"]["active_metrics"] = ["temp_min_c", "temp_max_c", "precip_sum_mm",
                                                     "wind_max_kmh"]
    ziel = tmp_path / f"aus_{quelle.name}"
    ziel.write_text(json.dumps(daten, ensure_ascii=False), encoding="utf-8")
    return ziel


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac11_gegenprobe_schwellen_metrik_nicht_alarmfaehig_exit_1(draht, capsys, tmp_path, lang):
    mails, aufrufe = _schwellen_lauf(draht, capsys, lang)
    for (_an, roh), argv in list(zip(mails, aufrufe))[2:]:
        falsch = _schwellen_aus(_absolut(_wert(argv, "--konfig")), tmp_path)
        lauf, _ = validator_lauf(tmp_path, NAME, roh.encode(), *_mit_konfig(argv, falsch))
        assert lauf.returncode == 1, f"{_wert(argv, '--kontext')}: {lauf.stdout}{lauf.stderr}"


def _ampel_only_pruefer(tmp_path: Path) -> Path:
    """Hook-Kopie wie ``validator_lauf``, der Prüfer darin auf den Ampel-only-Stand vor #3691
    zurückverfälscht (Schwellen-Weiche aus). Quelle: eingefrorene Fixture."""
    import shutil
    import subprocess

    basis = tmp_path / "ampel_only"
    kopie = basis / "repo"
    (kopie / ".claude").mkdir(parents=True)
    shutil.copytree(ROOT / ".claude" / "hooks", kopie / ".claude" / "hooks",
                    ignore=shutil.ignore_patterns("__pycache__"))
    (kopie / "src").symlink_to(ROOT / "src")
    subprocess.run(["git", "init", "-q", str(kopie)], check=True)
    alt = PRUEFER_AMPEL_ONLY.read_text(encoding="utf-8")
    ziel = kopie / ".claude" / "hooks" / f"{NAME}.py"
    assert "_deviation_schwelle" not in alt, "Vorbedingung: Stand vor der Schwellen-Weiche"
    ziel.write_text(alt, encoding="utf-8")
    return basis


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac11_gegenprobe_schwellen_weiche_aus_macht_kern_test_rot(draht, capsys, tmp_path, lang):
    """Mit dem Ampel-only-Prüfer bestehen die Ampel-Mails weiter, jede Schwellen-Mail scheitert:
    der Kern-Test bleibt also nicht grün, während die Staging-Mail den Schwellen-Zweig zeigt."""
    mails, aufrufe = _schwellen_lauf(draht, capsys, lang)
    basis = _ampel_only_pruefer(tmp_path)
    for i, ((_an, roh), argv) in enumerate(zip(mails, aufrufe)):
        konfig = _absolut(_wert(argv, "--konfig"))
        lauf, _ = validator_lauf(basis, NAME, roh.encode(), *_mit_konfig(argv, konfig))
        erwartet = 0 if i < 2 else 1
        assert lauf.returncode == erwartet, f"Mail {i + 1} mit Ampel-only-Prüfer: {lauf.stdout}{lauf.stderr}"
