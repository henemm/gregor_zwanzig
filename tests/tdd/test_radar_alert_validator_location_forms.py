"""Der Radar-Mail-Waechter muss ALLE drei Ortsformen kennen — und nur die.

Hintergrund (Issue #1744 A1): P-1 des `radar_alert_mail_validator` fragt, ob
die Alarm-Mail ueberhaupt sagt WO. Seine Formen-Aufzaehlung kannte "Etappe N",
"km X-Y" und "Segment", aber NICHT die Ziel-Form "🏁 Ziel" — die einzige
Ortsform, die `format_segment_reference` fuer die letzte Etappe erzeugt. Am
2026-08-12 an der echt zugestellten Mail gemessen: der Waechter beanstandete
eine korrekte, PO-freigegebene Ausgabe (Exit 1, P-1) und haette damit jede
Ziel-Segment-Warnung blockiert — ein faelschlich blockierendes Gate.

Die Erweiterung ist additiv. Damit stellt sich sofort die Gegenfrage, die
dieser Test dauerhaft beantwortet: **behaelt die Pruefung ihre Zaehne?** Eine
Formen-Aufzaehlung, die man bei jedem neuen Format nachzieht, verkommt sonst
zur Attrappe, die alles durchwinkt. Der vierte Fall unten ist deshalb der
wichtigste: eine Mail OHNE jeden Ortsbezug muss weiterhin beanstandet werden.

Die drei Positiv-Faelle laufen ueber den ECHTEN Renderer (`render_email` auf
einer echten `AlertMessage`) und die ECHTE Versand-Pipeline
(`build_mime_message`) — nicht ueber handgeschriebene Wunsch-Strings. Sonst
prueft der Test seine eigene Annahme darueber, wie die Mail aussieht, statt
der Mail. Nur der Negativ-Fall ist konstruiert: eine Ausgabe ohne Ortsbezug
kann der Renderer gar nicht erzeugen, genau deshalb ist sie die Gegenprobe.

Vorbild fuer Aufbau und Modul-Laden: tests/tdd/test_official_alert_mail_validator.py
"""
from __future__ import annotations
from app.ampel import resolve_ampel

import importlib.util
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
VALIDATOR_PATH = REPO_ROOT / ".claude" / "hooks" / "radar_alert_mail_validator.py"

SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


def _load_validator_module():
    if not VALIDATOR_PATH.exists():
        pytest.fail(f"Validator-Datei nicht gefunden: {VALIDATOR_PATH}")
    spec = importlib.util.spec_from_file_location(
        "radar_alert_mail_validator_probe", VALIDATOR_PATH,
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _rendered_radar_mail_plain(segment_id) -> str:
    """Der Plaintext einer echten Radar-Alarm-Mail — dieselbe Fixture-Bauform
    wie `scripts/send_gate_test_mails.py::build_radar_alert_message`, damit die
    Nachweis-Mail des Commit-Gates und dieser Test dasselbe Objekt pruefen."""
    from output.renderers.alert.model import AlertMessage, OnsetEvent
    from output.renderers.alert.render import render_email

    onset = OnsetEvent(
        onset_minutes=25, onset_time="14:30", km_from=0.0, km_to=8.0,
        is_convective=False, intensity_label="Leichter Regen",
        source_label="Radar (DWD)", briefing_context=None,
        segment_id=segment_id,
    )
    msg = AlertMessage(
        trip_short="GATE1241 probe", stand_at="13:05", events=(onset,),
        source="Radar (DWD)", cooldown_display="2 Stunden", ampel=resolve_ampel(None),
    )
    return render_email(msg)[1]


def _as_radar_mail(plain: str):
    """Verpackt den Text ueber die echte Versand-Pipeline zu der Mail, die der
    Waechter im Postfach vorfindet (Marker-Header `X-GZ-Mail-Type`)."""
    from output.channels.email import build_mime_message

    return build_mime_message(
        subject="[GATE1241 probe] Regen in 25 Min",
        body=plain,
        from_addr="gregor_zwanzig@henemm.com",
        to_header="gregor-test@henemm.com",
        reply_to=None,
        html=False,
        plain_text_body=None,
        mail_type="radar-alert",
    )


@pytest.mark.parametrize("segment_id,erwartete_ortsangabe", [
    ("Ziel", "🏁 Ziel"),   # letzte Etappe — die Form, die P-1 bis #1744 nicht kannte
    ("1", "Segment 1"),    # numerische Etappe
    (None, "km 0–8"),      # Altdaten ohne Kennung -> km-Rueckfall (#1744 AC-7)
])
def test_waechter_akzeptiert_jede_echte_ortsform(segment_id, erwartete_ortsangabe):
    """Alle drei Ortsformen, die der Renderer ueberhaupt erzeugen kann, muessen
    den Waechter passieren — sonst blockiert er korrekte Auslieferungen."""
    plain = _rendered_radar_mail_plain(segment_id)
    assert f"Wo & wann: {erwartete_ortsangabe} · ab 14:30" in plain, (
        f"Renderer erzeugt nicht die erwartete Ortsangabe: {plain[:200]!r}"
    )

    ok, errors = _load_validator_module().validate_message(_as_radar_mail(plain))

    assert ok is True, (
        f"Waechter beanstandet die korrekte Ortsform {erwartete_ortsangabe!r}: {errors}"
    )


def test_waechter_beanstandet_mail_ohne_jeden_ortsbezug():
    """Die Gegenprobe: dieselbe Mail, nur ohne Ortsangabe in der Zeile
    'Wo & wann'. Faellt sie NICHT durch, ist P-1 eine Attrappe und die
    Erweiterung um die Ziel-Form waere eine Aufweichung gewesen."""
    plain = _rendered_radar_mail_plain("Ziel").replace(
        "Wo & wann: 🏁 Ziel · ab 14:30", "Wo & wann: ab 14:30",
    )
    assert "Ziel" not in plain and "Segment" not in plain, (
        "Testaufbau kaputt: der Ortsbezug steckt noch irgendwo im Text"
    )

    ok, errors = _load_validator_module().validate_message(_as_radar_mail(plain))

    assert ok is False, "Mail ohne jeden Ortsbezug wurde durchgewunken — P-1 hat keine Zaehne mehr"
    assert any(e.startswith("P-1:") for e in errors), (
        f"Erwartet eine P-1-Beanstandung, bekommen: {errors}"
    )


# ---------------------------------------------------------------------------
# Issue #2902: Ortsvergleich-Radar-Mails nennen den Ort beim NAMEN.
#
# Die Ortsvergleich-Projektion `to_multi_location_onset_alert_message` setzt
# den Ortsnamen (bzw. die kommagetrennten Namen) in die Betreff-Klammer und
# nennt ihn im Body an der Ortsposition: "Wo & wann: <Name> · ab HH:MM"
# (ein Ort) bzw. "<Name> · Regen in N Min: …" (mehrere Orte). P-1 kannte nur
# die Trip-Formen und beanstandete diese korrekten Mails (Scheinbefund in
# /e2e-verify). Alle Positiv-Faelle laufen ueber die ECHTE Projektion, den
# echten Renderer und `build_mime_message` mit gesetztem `cooldown_display`
# (wie im echten Versand). Die Negativ-Faelle verfaelschen genau diese echten
# Mails an EINER Stelle.
# ---------------------------------------------------------------------------

_COOLDOWN = {"de": "2 Stunden", "en": "2 hours"}
_WO_WANN = {"de": "Wo & wann", "en": "Where & when"}


def _vergleich_nachricht(namen: list[str], lang: str = "de"):
    """Echte Ortsvergleich-Radar-Nachricht ueber die Versand-Projektion."""
    from zoneinfo import ZoneInfo

    from output.renderers.alert.project import to_multi_location_onset_alert_message
    from services.radar_service import NowcastResult

    groups = [
        (name, None, NowcastResult(
            onset_minutes=10 + 5 * i, intensity_label="Leichter Regen",
            source="Radar (DWD)",
        ))
        for i, name in enumerate(namen)
    ]
    return to_multi_location_onset_alert_message(
        groups, tz=ZoneInfo("Europe/Berlin"), stand_at="20:15",
        cooldown_display=_COOLDOWN[lang], ampel=resolve_ampel(None),
    )


def _vergleich_teile(namen: list[str], lang: str = "de") -> tuple[str, str, str]:
    """(Betreff, HTML, Plaintext) der echt gerenderten Vergleich-Radar-Mail."""
    from output.renderers.alert.render import render_email, render_subject

    msg = _vergleich_nachricht(namen, lang)
    html, plain = render_email(msg, lang=lang)
    return render_subject(msg, lang=lang), html, plain


def _als_mail(subject: str, html: str | None, plain: str, lang: str = "de"):
    """Echte MIME-Mail wie `send_radar_alert_email`/`EmailOutput` sie baut."""
    from output.channels.email import build_mime_message

    return build_mime_message(
        subject=subject,
        body=html if html is not None else plain,
        from_addr="gregor_zwanzig@henemm.com",
        to_header="gregor-test@henemm.com",
        reply_to=None,
        html=html is not None,
        plain_text_body=plain if html is not None else None,
        mail_type="radar-alert",
        lang=lang,
    )


def _pruefe(subject: str, plain: str, lang: str = "de"):
    """Waechter-Urteil ueber eine Plaintext-Mail (Klartext ist die Pruefflaeche)."""
    return _load_validator_module().validate_message(
        _als_mail(subject, None, plain, lang),
    )


@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("namen", [
    ["Ort Eins"],                  # AC-1 / AC-3: ein Ort
    ["Ort Eins", "Ort Zwei"],      # AC-2 / AC-3: zwei Orte
    ["Bozen, Südtirol"],           # AC-4: Komma im Ortsnamen
], ids=["ein-ort", "zwei-orte", "komma-name"])
def test_2902_vergleich_radar_mail_besteht_waechter(namen, lang):
    """AC-1..AC-4: GIVEN eine echt projizierte, gerenderte und als MIME
    gebaute Ortsvergleich-Radar-Mail (HTML + Klartext, wie im Versand)
    WHEN der Radar-Waechter sie prueft THEN besteht sie ohne jeden Befund,
    insbesondere P-1 (Ortsname aus der Betreff-Klammer an Ortsposition)."""
    subject, html, plain = _vergleich_teile(namen, lang)
    assert subject.startswith(f"[{', '.join(namen)}] "), subject
    for name in namen:
        assert name in plain, f"Renderer nennt {name!r} nicht: {plain[:200]!r}"

    ok, errors = _load_validator_module().validate_message(
        _als_mail(subject, html, plain, lang),
    )

    assert ok is True and errors == [], (
        f"Waechter beanstandet korrekte Vergleich-Radar-Mail {namen} ({lang}): {errors}"
    )


def test_2902_zusammenhaengende_elementfolge_der_klammer_besteht():
    """Spec Implementation 3 / AC-5 Gegenstueck: ein Kandidat, der eine
    zusammenhaengende Elementfolge der Klammer ist, besteht."""
    subject, _, plain = _vergleich_teile(["Ort Eins"])
    subject = subject.replace("[Ort Eins]", "[Ort Eins, Ort Zwei]")
    plain = plain.replace("Wo & wann: Ort Eins · ", "Wo & wann: Ort Eins, Ort Zwei · ")

    ok, errors = _pruefe(subject, plain)

    assert ok is True, errors


def _p1_fehler(errors: list[str]) -> list[str]:
    return [e for e in errors if e.startswith("P-1:")]


def test_2902_a_body_ohne_ortsbezug_bleibt_rot():
    """AC-5 (a): Ortsposition leer -> P-1 rot."""
    subject, _, plain = _vergleich_teile(["Ort Eins"])
    plain = plain.replace("Wo & wann: Ort Eins · ab", "Wo & wann: ab")
    assert "Ort Eins" not in plain, "Testaufbau kaputt: Ortsname steckt noch im Body"

    ok, errors = _pruefe(subject, plain)

    assert ok is False and _p1_fehler(errors), errors


@pytest.mark.parametrize("namen", [["Ort Eins"], ["Ort Eins", "Ort Zwei"]],
                         ids=["ein-ort", "zwei-orte"])
def test_2902_b_name_nicht_in_betreff_klammer_bleibt_rot(namen):
    """AC-5 (b): Body nennt Namen an Ortsposition, die Betreff-Klammer aber
    einen anderen Ort -> P-1 rot."""
    subject, _, plain = _vergleich_teile(namen)
    subject = subject.replace(f"[{', '.join(namen)}]", "[Anderer Ort]")

    ok, errors = _pruefe(subject, plain)

    assert ok is False and _p1_fehler(errors), errors


def test_2902_c_betreff_ohne_klammer_bleibt_rot():
    """AC-5 (c): Betreff ohne Klammer und ohne Segment-Form -> P-1 rot."""
    subject, _, plain = _vergleich_teile(["Ort Eins"])
    subject = subject.replace("[Ort Eins] ", "")
    assert "[" not in subject

    ok, errors = _pruefe(subject, plain)

    assert ok is False and _p1_fehler(errors), errors


@pytest.mark.parametrize("namen,teil", [
    (["Ort Eins"], "Ort"),                     # Anfang eines Elements
    (["Ort Eins"], "Eins"),                    # Ende eines Elements
    (["Ort Eins", "Ort Zwei"], "Eins, Ort"),   # ueber eine Elementgrenze
], ids=["anfang", "ende", "grenzuebergreifend"])
def test_2902_d_teilstueck_innerhalb_eines_elements_bleibt_rot(namen, teil):
    """AC-5 (d): ein Kandidat, der nur INNERHALB eines Klammer-Elements
    vorkommt (Anfang, Ende oder ueber eine Elementgrenze hinweg), zaehlt
    nicht -- sonst wuerde jedes Wortfragment des Betreffs zur Ortsangabe."""
    subject, _, plain = _vergleich_teile(namen)
    wo_wann_zeile = (f"Wo & wann: {namen[0]} · " if len(namen) == 1
                     else f"{namen[0]} · ")
    assert wo_wann_zeile in plain
    plain = plain.replace(wo_wann_zeile, wo_wann_zeile.replace(namen[0], teil))
    if len(namen) > 1:
        # Zweite Ortszeile ebenfalls entfernen, sonst bleibt ein gueltiger Treffer.
        plain = "\n".join(z for z in plain.splitlines()
                          if not z.startswith(f"{namen[1]} · "))

    ok, errors = _pruefe(subject, plain)

    assert ok is False and _p1_fehler(errors), (
        f"Teilstueck {teil!r} von {namen} wurde als Ortsangabe akzeptiert: {errors}"
    )


def test_2902_p1_meldung_nennt_auch_die_ortsnamen_form():
    """AC-7: GIVEN eine Radar-Mail ohne gueltige Ortsangabe WHEN P-1
    fehlschlaegt THEN nennt die Meldung neben den Segment-Formen auch die
    Ortsnamen-Form (Name aus der Betreff-Klammer) -- sonst sucht, wer den
    Befund liest, nur nach Etappe/km und versteht Vergleich-Mails nicht."""
    subject, _, plain = _vergleich_teile(["Ort Eins"])
    plain = plain.replace("Wo & wann: Ort Eins · ab", "Wo & wann: ab")

    ok, errors = _pruefe(subject, plain)

    p1 = _p1_fehler(errors)
    assert ok is False and p1, errors
    assert "ortsname" in p1[0].lower() and "betreff" in p1[0].lower(), (
        f"P-1-Meldung nennt die Ortsnamen-Form nicht: {p1[0]!r}"
    )


# ---------------------------------------------------------------------------
# AC-8 (Kern-Schicht): Nachweis-Sender `--only radar-compare`. Der Lauf geht
# durch das echte Skript bis an die SMTP-Grenze (aufzeichnende Gegenstelle
# aus test_gate_testmails_zweisprachig) -- die eingelieferten Roh-Mails
# pruefen wir mit dem Waechter als eigenem Prozess, wie /e2e-verify es gegen
# das Postfach tut. Die Live-Zustellung selbst laeuft in /e2e-verify.
# ---------------------------------------------------------------------------

from tests.tdd.test_gate_testmails_zweisprachig import _skript, draht  # noqa: E402,F401


def _radar_compare_pruefaufrufe(out: str) -> list[list[str]]:
    import shlex

    return [shlex.split(z.split("Pruefaufruf:", 1)[1]) for z in out.splitlines()
            if "radar_alert_mail_validator.py" in z]


def test_2902_nachweis_sender_radar_compare_liefert_ein_und_zwei_orte(draht, capsys, tmp_path):  # noqa: F811 (pytest-Fixture)
    import email as email_mod
    import json

    from tests.helpers.mail_lang_fixture import validator_lauf

    vorher = len(draht)
    assert _skript().main(["--only", "radar-compare"]) == 0
    mails = draht[vorher:]
    aufrufe = _radar_compare_pruefaufrufe(capsys.readouterr().out)
    # #2813 -> #3628: Ortsnamen exakt aus der Soll-Fixture statt Lauf-Token; die Mail wird
    # ueber die Betreff-Klammer gefunden, die Frische begrenzt --max-age-minutes.
    fixture = Path(__file__).resolve().parents[2] / "tests/fixtures/alarm_soll/vergleich.json"
    soll_orte = {o["name"] for o in json.loads(fixture.read_text())["locations"]}

    assert len(mails) == 2, f"Erwartet 1-Ort- und 2-Orte-Mail, eingeliefert: {len(mails)}"
    assert len(aufrufe) == 2, f"je Mail ein Pruefaufruf erwartet: {aufrufe}"
    betreffe = []
    for (empfaenger, roh), argv in zip(mails, aufrufe):
        msg = email_mod.message_from_string(roh)
        assert msg["X-GZ-Mail-Type"] == "radar-alert"
        assert empfaenger == ["gregor-test@henemm.com"]
        betreff = str(email_mod.header.make_header(email_mod.header.decode_header(msg["Subject"])))
        betreffe.append(betreff)
        fragment = argv[argv.index("--subject-contains") + 1]
        assert betreff.startswith(fragment), (fragment, betreff)
        assert set(fragment.strip("[]").split(", ")) <= soll_orte, fragment
        assert "--max-age-minutes" in argv, argv
        lauf, _ = validator_lauf(tmp_path, "radar_alert_mail_validator", roh.encode(),
                                 "--lang", "de")
        assert lauf.returncode == 0, lauf.stdout + lauf.stderr

    klammern = [b[1:b.index("] ")] for b in betreffe]
    assert sorted(k.count(", ") for k in klammern) == [0, 1], (
        f"Erwartet eine Ein-Ort- und eine Zwei-Orte-Mail: {betreffe}"
    )


# ---------------------------------------------------------------------------
# Fix-Loop 1 (#2902, Adversary F001-F004): Draht-Weg, fail-closed-Grenzen,
# Trip-Mails bleiben unaufgeweicht.
# ---------------------------------------------------------------------------

def _ueber_den_draht(msg):
    """Die Mail so, wie der Waechter sie aus dem Postfach liest: serialisiert
    und neu geparst -- der Betreff kommt dann RFC-2047-kodiert an."""
    import email as email_mod

    return email_mod.message_from_bytes(msg.as_bytes())


def _mit_rohem_betreff(msg, roh_betreff: bytes):
    """Ersetzt die Subject-Zeile der serialisierten Mail durch rohe Bytes."""
    import email as email_mod

    zeilen = msg.as_bytes().split(b"\n")
    idx = next(i for i, z in enumerate(zeilen) if z.startswith(b"Subject:"))
    # Fortsetzungszeilen des alten Betreffs entfernen
    ende = idx + 1
    while ende < len(zeilen) and zeilen[ende][:1] in (b" ", b"\t"):
        ende += 1
    zeilen[idx:ende] = [b"Subject: " + roh_betreff]
    return email_mod.message_from_bytes(b"\n".join(zeilen))


@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("namen", [
    ["München"],
    ["Bozen, Südtirol"],
    ["München", "Bozen, Südtirol"],
], ids=["umlaut", "umlaut-komma", "zwei-orte-umlaut"])
def test_2902_f001_umlaut_vergleich_mail_besteht_ueber_den_draht(namen, lang):
    """F001: GIVEN eine echt gebaute Vergleich-Radar-Mail mit Umlaut-Ortsnamen,
    die wie im Postfach ueber as_bytes()/message_from_bytes() laeuft (Betreff
    RFC-2047-kodiert) WHEN der Waechter sie prueft THEN besteht sie ohne
    Befund -- der Betreff wird vor dem Klammer-Abgleich dekodiert."""
    subject, html, plain = _vergleich_teile(namen, lang)
    draht_mail = _ueber_den_draht(_als_mail(subject, html, plain, lang))
    roh = draht_mail.get("Subject")
    assert str(roh).startswith("=?"), f"Testaufbau: Betreff nicht kodiert: {roh!r}"

    ok, errors = _load_validator_module().validate_message(draht_mail)

    assert ok is True and errors == [], (
        f"Waechter beanstandet Draht-Mail {namen} ({lang}): {errors}"
    )


def test_2902_f002_nicht_dekodierbarer_betreff_ist_fail_closed():
    """F002: GIVEN ein Betreff, dessen Kodierung nicht dekodierbar ist
    (unbekannter Zeichensatz), obwohl er roh mit der passenden Klammer
    beginnt WHEN der Waechter prueft THEN gibt es keinen Ortsname-Treffer,
    P-1 bleibt rot (kein still durchwinkender Pfad)."""
    subject, _, plain = _vergleich_teile(["Ort Eins"])
    mail = _mit_rohem_betreff(
        _als_mail(subject, None, plain),
        b"[Ort Eins] =?x-unbekannt?q?Regen_in_10_Min?=",
    )
    from email.header import decode_header, make_header
    with pytest.raises(LookupError):
        make_header(decode_header(mail.get("Subject")))
    assert "Wo & wann: Ort Eins · " in plain

    ok, errors = _load_validator_module().validate_message(mail)

    assert ok is False and _p1_fehler(errors), errors


@pytest.mark.parametrize("betreff_alt,betreff_neu,zeile_neu", [
    # Klammer nie geschlossen
    ("[Ort Eins] ", "[Ort Eins ", "Wo & wann: Ort Eins · "),
    # Klammer ohne Leerzeichen danach
    ("[Ort Eins] ", "[Ort Eins]", "Wo & wann: Ort Eins · "),
    # leere Klammer, Body nennt an Ortsposition ebenfalls nichts
    ("[Ort Eins] ", "[] ", "Wo & wann:  · "),
], ids=["ohne-schliessende-klammer", "ohne-leerzeichen", "leere-klammer"])
def test_2902_f003_kaputte_betreff_klammer_bleibt_rot(betreff_alt, betreff_neu, zeile_neu):
    """F003: GIVEN eine Betreff-Klammer ohne ``] `` bzw. eine leere Klammer
    WHEN der Waechter prueft THEN gibt es keinen Ortsname-Treffer, P-1 rot."""
    subject, _, plain = _vergleich_teile(["Ort Eins"])
    assert subject.startswith(betreff_alt)
    subject = betreff_neu + subject[len(betreff_alt):]
    plain = plain.replace("Wo & wann: Ort Eins · ", zeile_neu)

    ok, errors = _pruefe(subject, plain)

    assert ok is False and _p1_fehler(errors), errors


@pytest.mark.parametrize("segment_id,ortsangabe", [
    ("Ziel", "🏁 Ziel"), ("1", "Segment 1"), (None, "km 0–8"),
])
def test_2902_f004_trip_mail_ohne_ortsangabe_wird_nicht_ueber_trip_namen_gruen(
        segment_id, ortsangabe):
    """F004: GIVEN eine echt gerenderte Trip-Radar-Mail, deren Ortsangabe in
    'Wo & wann' entfernt ist und deren Betreff-Klammer den Trip-Namen traegt
    WHEN der Waechter prueft THEN bleibt P-1 rot: der Trip-Name steht im
    echten Trip-Body nie an Ortsposition, die Ortsnamen-Form weicht Trip-Mails
    nicht auf."""
    trip_name = "GATE1241 probe"
    plain = _rendered_radar_mail_plain(segment_id)
    plain = plain.replace(f"Wo & wann: {ortsangabe} · ab", "Wo & wann: ab")
    assert ortsangabe not in plain
    for zeile in plain.splitlines():
        kandidat = zeile.strip().removeprefix("Wo & wann: ")
        assert not kandidat.startswith(f"{trip_name} · "), (
            f"Testaufbau: echter Trip-Body nennt den Trip-Namen an Ortsposition: {zeile!r}"
        )

    ok, errors = _pruefe(f"[{trip_name}] Regen in 25 Min", plain)

    assert ok is False and _p1_fehler(errors), errors


def test_2902_f004_trip_name_an_ortsposition_waere_treffer():
    """F004 Gegenprobe: dieselbe Trip-Mail mit dem Trip-Namen an Ortsposition
    besteht -- belegt, dass der rote Fall oben an der Ortsposition haengt und
    nicht an einem kaputten Testaufbau."""
    plain = _rendered_radar_mail_plain("Ziel").replace(
        "Wo & wann: 🏁 Ziel · ab", "Wo & wann: GATE1241 probe · ab",
    )

    ok, errors = _pruefe("[GATE1241 probe] Regen in 25 Min", plain)

    assert ok is True, errors


@pytest.mark.parametrize("einfuegung", [
    "\nOrt Eins\n",                       # eigene Zeile ohne Trenner
    "\nHinweis: Ort Eins · ab 20:25\n",   # Trenner, aber anderes Zeilen-Praefix
], ids=["eigene-zeile", "fremdes-praefix"])
def test_2902_name_ausserhalb_der_ortsposition_bleibt_rot(einfuegung):
    """Spec Implementation 2: zaehlt nur an Ortsposition ('Wo & wann: <Name> · '
    bzw. Zeilenanfang '<Name> · '). Steht der Klammer-Name sonst irgendwo im
    Body, bleibt P-1 rot -- sonst genuegte jede beilaeufige Erwaehnung."""
    subject, _, plain = _vergleich_teile(["Ort Eins"])
    plain = plain.replace("Wo & wann: Ort Eins · ab", "Wo & wann: ab") + einfuegung
    assert plain.count("Ort Eins") == 1

    ok, errors = _pruefe(subject, plain)

    assert ok is False and _p1_fehler(errors), errors
