"""#3592: DE-Katalog schreibt "prüfen"/"ausgeführt" mit Umlaut.

SPEC: docs/specs/modules/i18n_umlaut_pruefen_3592.md (AC-1 .. AC-6).

Echte Wege, keine Mocks:
- Orte-Briefing (Telegram, Mail, SMS, Premium-SMS) ueber die Kette aus
  ``test_3047_runde7_orte_luecken`` (Fixture ``mit``, Warndienst-Ausfall via
  ``STATE["unavailable"]``; Naehte nur Wetter und Transport).
- Mail-Hinweis als Plaintext/HTML ueber die echten Renderer-Bausteine.
- Inbound-Antworten ueber den echten Eingang (E-Mail-Reader,
  Telegram-Reader) bzw. ``TripCommandProcessor.process``; der Fehlerfall
  entsteht real ("RUHETAG 99999999999" sprengt die Datumsrechnung).
"""
from __future__ import annotations

import pytest
from freezegun import freeze_time

from tests.helpers.inbound_sprache_fixture import (
    FEST, antwort, email_texte, nutzer_anlegen, telegram_texte, trip_anlegen,
)
from tests.tdd._befehl_e2e_fixtures import basis_settings, install_transport_fakes
from tests.tdd.test_3047_runde7_orte_luecken import (  # noqa: F401  (Fixture)
    STATE, mit, preset, text, zwei_nutzer,
)

UMLAUTE = set("äöüÄÖÜß")

DE_TEXT = "Amtliche Warnungen aktuell nicht abrufbar — bitte selbst prüfen."
DE_DETAIL = ('Mindestens ein amtlicher Warndienst war nicht erreichbar — "keine Warnung" '
             'bedeutet hier nicht sicher "alles ruhig". Bitte selbst prüfen.')
EN_TEXT = "Official warnings are currently unavailable — please check yourself."

DE_FEHLER = ("Befehl konnte nicht sicher ausgeführt werden. "
             "Bitte mit STATUS prüfen, bevor du ihn erneut sendest.")
EN_FEHLER = "Command could not be run safely. Please check with STATUS before you send it again."

DE_NICHT_GEFUNDEN = "Bitte prüfen ob der Trip-Name korrekt ist."
EN_NICHT_GEFUNDEN = "Please check that the trip name is correct."

ABSTURZ = "RUHETAG 99999999999"


@pytest.fixture
def netz(monkeypatch):
    return install_transport_fakes(monkeypatch)


def _keine_ersatzschreibung(t: str) -> None:
    assert "pruefen" not in t, f"Ersatzschreibung 'pruefen' im Text: {t}"
    assert "ausgefuehrt" not in t, f"Ersatzschreibung 'ausgefuehrt' im Text: {t}"


# ------------------------------------------------------------------ AC-1


def test_ac1_telegram_orte_de_bitte_selbst_pruefen_mit_umlaut(mit):  # noqa: F811
    STATE["unavailable"] = True
    for _uid, snap in zwei_nutzer(mit, preset(), lang="de"):
        tg = text(snap, "telegram")
        assert "bitte selbst prüfen" in tg, f"AC-1 Telegram DE ohne Umlaut-Hinweis: {tg}"
        _keine_ersatzschreibung(tg)


def test_ac1_ac5_telegram_orte_en_unveraendert(mit):  # noqa: F811
    STATE["unavailable"] = True
    for _uid, snap in zwei_nutzer(mit, preset(), lang="en"):
        tg = text(snap, "telegram")
        assert "please check yourself" in tg, tg
        assert "prüfen" not in tg and "pruefen" not in tg, tg


# ------------------------------------------------------------------ AC-2


def test_ac2_orts_mail_html_de_text_und_detail_mit_umlaut(mit):  # noqa: F811
    STATE["unavailable"] = True
    for _uid, snap in zwei_nutzer(mit, preset(), lang="de"):
        mail = snap.sendungen("email")[-1]
        html, plain = mail["body"], mail["plain_text_body"]
        assert "Mindestens ein amtlicher Warndienst" in html, "Vorbedingung: HTML zeigt Detail"
        assert plain and "Amtliche Warnungen aktuell nicht abrufbar" in plain, \
            "Vorbedingung: Plaintext-Fassung zeigt den Hinweis"
        assert DE_DETAIL in html, "AC-2 HTML-Mail DE: Detail ohne 'prüfen'"
        assert f"⚠️ {DE_TEXT}" in plain, "AC-2 Plaintext-Mail DE: Hinweis ohne 'prüfen'"
        _keine_ersatzschreibung(html)
        _keine_ersatzschreibung(plain)


def test_ac2_hinweis_plaintext_und_html_de_mit_umlaut():
    from output.renderers.email.unavailable_hint import (
        render_official_alerts_unavailable_html as html,
        render_official_alerts_unavailable_plain as plain,
    )

    assert plain(lang="de") == f"⚠️ {DE_TEXT}"
    assert plain(ascii_safe=True, lang="de") == f"!! {DE_TEXT}"
    assert DE_DETAIL in html(lang="de")
    for t in (plain(lang="de"), plain(ascii_safe=True, lang="de"), html(lang="de")):
        _keine_ersatzschreibung(t)


def test_ac5_hinweis_plaintext_und_html_en_unveraendert():
    from output.renderers.email.unavailable_hint import (
        render_official_alerts_unavailable_html as html,
        render_official_alerts_unavailable_plain as plain,
    )

    assert plain(lang="en") == f"⚠️ {EN_TEXT}"
    assert not UMLAUTE & set(plain(lang="en") + html(lang="en"))


# ------------------------------------------------------------------ AC-3


@freeze_time(FEST)
def test_ac3_email_trip_nicht_gefunden_de_mit_umlaut(netz):
    uid = "u3592-notfound-de"
    nutzer_anlegen(uid, "de")
    trip_anlegen(uid)
    (mail,) = email_texte(netz, basis_settings(), uid, "STATUS", trip_name="Gibtsnicht")
    assert "Kein Trip mit Name 'Gibtsnicht' gefunden." in mail, mail
    assert DE_NICHT_GEFUNDEN in mail, f"AC-3 DE-Antwort ohne 'prüfen': {mail}"
    _keine_ersatzschreibung(mail)


@freeze_time(FEST)
def test_ac5_email_trip_nicht_gefunden_en_unveraendert(netz):
    uid = "u3592-notfound-en"
    nutzer_anlegen(uid, "en")
    trip_anlegen(uid)
    (mail,) = email_texte(netz, basis_settings(), uid, "STATUS", trip_name="Gibtsnicht")
    assert EN_NICHT_GEFUNDEN in mail and not UMLAUTE & set(mail), mail


# ------------------------------------------------------------------ AC-4


@freeze_time(FEST)
@pytest.mark.parametrize("kanal", ["email", "telegram"])
def test_ac4_fehlerantwort_de_mit_umlauten(netz, kanal):
    uid = f"u3592-fehler-de-{kanal}"
    nutzer_anlegen(uid, "de")
    trip_anlegen(uid)
    senden = email_texte if kanal == "email" else telegram_texte
    (fehler,) = senden(netz, basis_settings(), uid, ABSTURZ)
    assert fehler.startswith("[Befehl fehlgeschlagen]"), f"Vorbedingung Fehlerpfad: {fehler}"
    assert DE_FEHLER in fehler, f"AC-4 {kanal} DE ohne 'ausgeführt'/'prüfen': {fehler}"
    _keine_ersatzschreibung(fehler)


@freeze_time(FEST)
@pytest.mark.parametrize("kanal", ["email", "telegram"])
def test_ac5_fehlerantwort_en_unveraendert(netz, kanal):
    uid = f"u3592-fehler-en-{kanal}"
    nutzer_anlegen(uid, "en")
    trip_anlegen(uid)
    senden = email_texte if kanal == "email" else telegram_texte
    (fehler,) = senden(netz, basis_settings(), uid, ABSTURZ)
    assert fehler.startswith("[Command failed]") and EN_FEHLER in fehler, fehler


@freeze_time(FEST)
@pytest.mark.parametrize("kanal", ["sms", "premium_sms"])
def test_ac6_fehlerantwort_kurzform_kanal_de_konto_bleibt_en_ohne_umlaut(netz, kanal):
    uid = f"u3592-fehler-kurz-{kanal}"
    nutzer_anlegen(uid, "de")
    trip_anlegen(uid)
    fehler = antwort(uid, ABSTURZ, channel=kanal)
    assert fehler == f"[Command failed]\n\n{EN_FEHLER}", fehler
    assert not UMLAUTE & set(fehler)


# ------------------------------------------------------------------ AC-6


def test_ac6_sms_und_premium_sms_orte_bleiben_x_token_ohne_umlaut(mit):  # noqa: F811
    STATE["unavailable"] = True
    for _uid, snap in zwei_nutzer(mit, preset(), lang="de"):
        sms = text(snap, "sms")
        assert sms.endswith(" X?") or " X? " in sms, f"AC-6 SMS ohne X?: {sms}"
        assert sms.isascii() and not UMLAUTE & set(sms), sms
        assert "pruefen" not in sms and "prüfen" not in sms, sms
        assert text(snap, "premium_sms") == sms
