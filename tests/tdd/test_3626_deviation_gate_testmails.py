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
    ``--kontext trip|vergleich``, ``--subject-contains <token>``, ``--lang de|en``.
    Reihenfolge der Zeilen = Reihenfolge der Mails (trip, vergleich).
Fixtures (einzige Soll-Quelle für Sende- und Prüferseite): ``tests/fixtures/deviation_gate/trip.json``
    (Trip-JSON im Persistenzformat, mit ``stages``) und ``.../vergleich.json`` (Vergleichs-Preset mit
    ``location_ids``).
``--lang en`` außerhalb Staging-Herkunft: Exit 3 vor jedem Versand (Herkunftssperre #2813).
Standardlauf ohne ``--only`` sendet keinen Abweichungs-Alarm.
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
    assert len(mails) == 2, f"je ein Trip- und Vergleichs-Alarm erwartet, eingeliefert: {len(mails)}"
    for an, roh in mails:
        msg = email.message_from_string(roh)
        assert an == [empfaenger] and msg["To"] == empfaenger
        assert msg["X-GZ-Mail-Type"] == "deviation-alert"
        assert msg["X-GZ-Lang"] == lang
        betreff = str(email.header.make_header(email.header.decode_header(msg["Subject"])))
        assert token in betreff, betreff
    aufrufe = _pruefaufrufe(out)
    assert len(aufrufe) == 2, out
    for argv, kontext in zip(aufrufe, ("trip", "vergleich")):
        assert _wert(argv, "--kontext") == kontext
        assert _absolut(_wert(argv, "--konfig")) == FIX[kontext].resolve()
        assert _wert(argv, "--subject-contains") == token
        assert _wert(argv, "--lang") == lang
        assert "--mail-type" not in argv


# --------------------------------------------------------------------------- AC-7 Exit
def _ablehnender_draht(monkeypatch, draht, ablehnen):
    """Mail-Senke wie ``draht``, die Mails mit ``ablehnen(betreff)`` dauerhaft abweist (554)."""
    import smtplib

    from output.channels import email as email_module

    echt = email_module.smtplib.SMTP

    class _Smtp(echt):
        def sendmail(self, from_addr, to_addrs, msg):
            kopf = email.message_from_string(msg)["Subject"]
            if ablehnen(str(email.header.make_header(email.header.decode_header(kopf)))):
                raise smtplib.SMTPDataError(554, b"abgelehnt (Testsenke)")
            return super().sendmail(from_addr, to_addrs, msg)

    monkeypatch.setattr(email_module.smtplib, "SMTP", _Smtp)


@pytest.mark.parametrize("scheitert", ["trip", "vergleich"])
def test_ac7_gescheiterter_versand_ergibt_exit_1(monkeypatch, draht, capsys, scheitert):
    ist_vergleich = lambda betreff: "Ort 1" in betreff  # noqa: E731 - Vergleich nennt die Orte
    _ablehnender_draht(monkeypatch, draht, ist_vergleich if scheitert == "vergleich"
                       else (lambda betreff: not ist_vergleich(betreff)))
    code = _skript().main(["--only", "deviation", "--lang", "de"])
    out = capsys.readouterr().out
    assert len(draht) == 1, f"die andere Mail muss durchgehen: {out}"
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
    assert len(mails) == 2 and len(aufrufe) == 2, out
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
    assert len(mails) == 2 and len(aufrufe) == 2, out
    for (_an, roh), argv in zip(mails, aufrufe):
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
