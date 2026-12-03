#!/usr/bin/env python3
"""
E-Mail Spec v4.0 Compliance Validator

DIESER VALIDATOR IST ZWINGEND VOR JEDEM "E2E TEST BESTANDEN" AUSZUFÜHREN!

Prüft:
1. Struktur (2 Tabellen, 9 Zeilen)
2. Location-Anzahl (mind. 3 oder alle verfügbaren)
3. Daten-Plausibilität (Sonnenstunden vs Wolkenlage)
4. Format-Korrektheit (Wind/Böen, Sonnenstunden)
5. Vollständigkeit (Stunden-Tabelle)

Exit codes:
    0 = Alle Checks bestanden
    1 = Spec-Verletzung gefunden
    2 = Technischer Fehler
"""

import argparse
import json
import math
import os
import sys
import imaplib
import email
import re
import time
from email.header import decode_header
from html import unescape
from pathlib import Path
from typing import List, Tuple

# Issue #1282 AC-4: shared-repo _log-Aufloesung (git-common-dir) -- gleiches
# Muster wie renderer_mail_gate.py fuer hook_utils (sys.path-Erweiterung fuer
# standalone-Aufruf, kein relativer Import noetig).
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _e2e_paths  # noqa: E402
import _validator_log  # noqa: E402  (#1408 F005: kollisionsfreie Log-Ablage)
import _mail_trust  # noqa: E402  (#2961: Absender/DKIM-SPF des eigenen Servers)


def _write_validation_log(
    success: bool,
    errors: list,
    min_locations: int,
    log_dir: "Path | None" = None,
    workflow_id: "str | None" = None,
    max_age_minutes: "int | None" = None,
    ignore_mail_age_reason: "str | None" = None,
    warnings: "list | None" = None,
    quelle: "str | None" = None,
) -> None:
    """Issue #465 (B2): Strukturiertes Validator-Log YAML.

    Issue #3503: ``quelle`` haelt die Herkunft der geprueften Mail fest
    (``imap`` = echt zugestellt, ``eml`` = Datei/Fixture). Das Renderer-Gate
    akzeptiert nur ``quelle: imap`` als Compare-Nachweis.

    Issue #2663: ``warnings`` (z. B. fehlender Kopf X-GZ-Lang) steht immer im
    Log, auch leer -- eine Warnung kippt den Exit-Code nicht.

    Schreibt in ``.claude/workflows/_log/<ts>_<wf>_email_validation.yaml``.
    Fail-soft: jeder Fehler wird unterdrueckt, damit der Validator-Exit-Code
    erhalten bleibt.

    Issue #1408 (AC-5): ``max_age_minutes`` und ``ignore_mail_age_reason``
    werden IMMER geschrieben -- auch bei ``passed: true``. Eine bewusst
    abgeschaltete Altersschranke bleibt so weder unbemerkt noch unbegruendet:
    im Log steht der Grund im Klartext, nicht nur ein ``true``.

    Issue #1282 AC-4: ist ``log_dir`` NICHT explizit uebergeben, wird das
    shared-repo `_log` (git-common-dir via ``_e2e_paths.shared_repo_dir``)
    verwendet, Fail-soft-Fallback auf die alte __file__-relative Berechnung
    (z.B. ausserhalb eines Git-Repos). Ein explizit uebergebenes ``log_dir``
    behaelt weiterhin Vorrang (Tests/AC-10 in test_issue_465).
    """
    try:
        from datetime import datetime
        import yaml as _yaml

        if log_dir is None:
            hooks_dir = Path(__file__).resolve().parent
            fallback_log_dir = hooks_dir.parent.parent / ".claude" / "workflows" / "_log"
            try:
                shared = _e2e_paths.shared_repo_dir(cwd=hooks_dir)
            except Exception:
                shared = None
            log_dir = (shared / ".claude" / "workflows" / "_log") if shared else fallback_log_dir

        if workflow_id is None:
            workflow_id = os.environ.get("OPENSPEC_ACTIVE_WORKFLOW", "unknown")

        log_dir = Path(log_dir)
        log_dir.mkdir(parents=True, exist_ok=True)


        # None heisst hier wie im Fetch-Pfad "Standardgrenze war aktiv".
        effective_max_age = (
            int(max_age_minutes) if max_age_minutes is not None
            else _DEFAULT_MAX_AGE_MINUTES
        )

        data = {
            "validator": "email_spec_validator",
            "validated_at": datetime.utcnow().isoformat(),
            "workflow_id": workflow_id,
            "passed": bool(success),
            "error_count": len(errors),
            "errors": list(errors),
            "warnings": list(warnings or []),
            "min_locations_checked": int(min_locations),
            # Issue #1408 AC-5: Zustand der Altersschranke ist Teil jedes Laufs.
            # Adversary F001: NICHT nur das Abschalten wird sichtbar, sondern
            # jede Abweichung vom Standardwert -- sonst verschoebe sich die
            # stille Umgehung bloss von "unendlich" auf "knapp unter der
            # Obergrenze".
            "max_age_minutes": effective_max_age,
            "max_age_minutes_default": _DEFAULT_MAX_AGE_MINUTES,
            "max_age_minutes_overridden": effective_max_age != _DEFAULT_MAX_AGE_MINUTES,
            "ignore_mail_age_reason": ignore_mail_age_reason,
            "quelle": quelle,  # #3503: imap | eml
        }

        import tempfile
        fd, tmp = tempfile.mkstemp(dir=str(log_dir), suffix=".tmp")
        with os.fdopen(fd, "w") as f:
            _yaml.safe_dump(data, f, allow_unicode=True)
        # F005: nie ueberschreiben -- auch nicht bei parallelen Sitzungen.
        # Der Zaehler waechst im Praefix, die Endung '_email_validation.yaml'
        # bleibt unangetastet (danach sucht renderer_mail_gate.py).
        _validator_log.place_exclusively(tmp, log_dir, workflow_id, "email_validation")
    except Exception as exc:
        # fail-soft — darf den Validator-Exit-Code nie kippen, aber NICHT
        # lautlos: das Log ist der Nachweis, den das Renderer-Commit-Gate
        # (#811) liest. Ein fehlendes Log ohne Hinweis sieht aus wie ein
        # vergessener Lauf.
        print(
            f"WARNUNG: Validator-Log konnte nicht geschrieben werden ({exc}) -- "
            f"der Lauf zaehlt damit nicht als Nachweis.",
            file=sys.stderr,
        )


# Issue #1124 (Teil B): Marker-Header, der eine Compare-Mail auszeichnet. Teil A
# (live) sorgt dafuer, dass echte Ortsvergleichs-Mails diesen Header tragen.
_COMPARE_MAIL_TYPE = "compare"

# Issue #1408: Altersschranke fuer die gepruefte Mail, standardmaessig AKTIV.
# Das geteilte Test-Postfach nimmt auch Mails paralleler Sitzungen auf -- ohne
# Zeitgrenze kann eine beliebig alte Mail (z.B. aus einem abgebrochenen
# Vorlauf) als frischer Nachweis in das Renderer-Commit-Gate #811 und in die
# Staging-Attestation eingehen.
#
# PRUEFDATUM (Regel-Budget, CLAUDE.md): 2026-10-26. Bis dahin muss die
# Schranke einen echten Fang vorweisen (verhinderter Falsch-Nachweis) oder sie
# wird zurueckgebaut. Zu eng (legitime langsame Staging-Laeufe scheitern) oder
# zu weit (faengt die #1408-Ursache nicht mehr) => Wert anpassen.
_DEFAULT_MAX_AGE_MINUTES = 60

# Bewusstes Abschalten verlangt einen Grund im Klartext (Vorbild
# `qa_gate.py --no-visual "<Grund>"`). KEIN Sentinel-Zahlenwert: eine `0`, die
# "unbegrenzt" statt "nichts erlaubt" bedeutet, wird im entscheidenden Moment
# falsch gelesen.
_IGNORE_AGE_HINT = (
    'bewusstes Abschalten nur ueber --ignore-mail-age "<Grund>" '
    "(der Grund landet im Validator-Log)"
)



# Adversary F001: Obergrenze fuer --max-age-minutes. Ohne sie liesse sich die
# Schranke ueber einen absurd hohen Wert (999999999) faktisch abschalten --
# dieselbe stille Umkehr ueber einen Zahlenwert, die der begruendungspflichtige
# Schalter gerade verhindern soll, nur mit einer anderen Zahl. 24 Stunden ist
# die Grenze dessen, was noch als "aus diesem Lauf" durchgehen kann; wer weiter
# zurueckgreifen will, muss es begruenden.
_MAX_AGE_CEILING_MINUTES = 1440


def _check_selection_arguments(
    max_age_minutes: "int | None" = None,
    ignore_mail_age_reason: "str | None" = None,
    subject_contains: "str | None" = None,
) -> None:
    """Adversary F001/F002/F003: EINE Stelle fuer alle Werte, die still "aus"
    bedeuten koennten -- auf Funktionsebene, nicht nur in ``main()``.

    - Eine Altersgrenze oberhalb von 24 Stunden wird abgelehnt und auf den
      begruendungspflichtigen Schalter verwiesen.
    - Ein gesetzter, aber leerer/whitespace-only Grund zaehlt NICHT als
      Begruendung: sonst waere ``ignore_mail_age_reason=""`` ein
      begruendungsfreier Ausschalter, waehrend das Log ein leeres Feld zeigt.
    - Ein gesetztes, aber leeres Betreffs-Fragment steckt in JEDEM Betreff und
      schaltet den Filter damit still ab -- der Aufrufer glaubt, seine eigene
      Mail benannt zu haben, und prueft die fremde. Nicht filtern wollen heisst
      Argument weglassen, nicht Argument leer setzen.

    Gemeinsames Muster aller drei: ein Wert, der unauffaellig "keine Pruefung"
    bedeutet, ist gefaehrlicher als ein fehlender Wert -- weil er wie eine
    Pruefung aussieht.
    """
    if subject_contains is not None and not subject_contains.strip():
        raise ValueError(
            "Ein leeres Betreffs-Fragment (subject_contains / "
            "--subject-contains) passt auf JEDE Mail und schaltet den Filter "
            "damit still ab. Wer filtern will, muss ein Fragment nennen; wer "
            "nicht filtern will, laesst das Argument weg."
        )
    if ignore_mail_age_reason is not None and not ignore_mail_age_reason.strip():
        raise ValueError(
            "Die Altersschranke laesst sich nur mit einem nicht-leeren Grund "
            "abschalten (ignore_mail_age_reason / --ignore-mail-age \"<Grund>\"). "
            "Ein leerer Grund waere eine begruendungsfreie Abschaltung mit "
            "leerer Log-Spur -- die Schranke bleibt aktiv."
        )
    if max_age_minutes is not None and not math.isfinite(max_age_minutes):
        # Adversary F004: `nan` ist der schlechteste aller Werte -- jeder
        # Vergleich mit ihm ist falsch (`nan > 1440` UND `age > nan`), es
        # umgeht also Obergrenze und Altersvergleich in einem Zug, und
        # anschliessend laesst `int(nan)` auch noch das Validator-Log
        # entfallen: Schranke weg UND Nachweis weg. `inf` faellt hier
        # gleich mit ab (frueher ein Sonderfall beim Formatieren).
        raise ValueError(
            f"Die Altersgrenze muss eine endliche Zahl in Minuten sein "
            f"(bekommen: {max_age_minutes}). Nicht-endliche Werte vergleichen "
            f"sich mit nichts -- die Schranke waere lautlos ausgeschaltet und "
            f"das Validator-Log bliebe leer. {_IGNORE_AGE_HINT}."
        )
    if max_age_minutes is not None and max_age_minutes > _MAX_AGE_CEILING_MINUTES:
        raise ValueError(
            f"Altersgrenze {max_age_minutes} Minuten ueberschreitet das "
            f"Maximum von {_MAX_AGE_CEILING_MINUTES} Minuten (24 Stunden). Eine "
            f"beliebig grosse Grenze waere eine stille Abschaltung der Schranke "
            f"ohne Begruendung -- {_IGNORE_AGE_HINT}."
        )


def _decode_subject(raw: "str | None") -> str:
    """Dekodiert ein (ggf. RFC-2047-kodiertes) Subject zu lesbarem str.

    1:1 das Vorbild aus `briefing_mail_validator.py` (#780): Umlaut-/Em-Dash-
    Subjects kommen per IMAP als ``=?utf-8?b?...?=`` zurueck."""
    if not raw:
        return ""
    parts = []
    for chunk, enc in decode_header(raw):
        if isinstance(chunk, bytes):
            parts.append(chunk.decode(enc or "utf-8", errors="replace"))
        else:
            parts.append(chunk)
    return "".join(parts)


def _message_matches(headers, subject_contains: "str | None" = None,
                     lang: str = "de", to_contains: "str | None" = None) -> bool:
    """Issue #1408: EINE gemeinsame Trefferbedingung fuer die Mail-Auswahl.

    Vorher stand dieselbe Marker-Pruefung zweimal im Modul (in
    ``_select_compare_uid`` und inline in ``_fetch_latest_message``) und war
    bereits einmal auseinandergelaufen -- die getestete Auswahlfunktion wurde
    im echten Fetch-Pfad nie aufgerufen. Beide Stellen rufen jetzt dieses
    Praedikat auf; zwei Kopien sind strukturell nicht mehr moeglich.

    - Marker: ``X-GZ-Mail-Type`` muss ``compare`` sein (immer geprueft).
    - ``subject_contains`` gesetzt: das dekodierte Subject muss das Fragment
      enthalten. ``None`` => Verhalten exakt wie vor #1408 (nur Marker).
    - #2681: Sprache UND Empfaenger des Nutzers (``_e2e_paths.mail_waehlbar``).
    """
    if headers.get("X-GZ-Mail-Type") != _COMPARE_MAIL_TYPE:
        return False
    if not _e2e_paths.mail_waehlbar(headers, lang, to_contains):
        return False
    if subject_contains is not None:
        if subject_contains not in _decode_subject(headers.get("Subject")):
            return False
    return True


def _no_compare_mail_error(
    subject_contains: "str | None" = None,
    max_age_minutes: "int | None" = None,
) -> ValueError:
    """Einheitliche AC-3-Fehlermeldung, damit die reine Auswahl-Funktion und der
    IMAP-Fetch dieselbe Meldung erheben.

    Issue #1408: Die Meldung nennt jetzt auch, WONACH gesucht wurde (Betreffs-
    Fragment) und welche Altersgrenze aktiv war -- sonst tauscht man ein stilles
    Falsch-Gruen gegen ein raetselhaftes Rot."""
    msg = (
        f"Keine Compare-Mail (X-GZ-Mail-Type: {_COMPARE_MAIL_TYPE}) im Postfach "
        f"gefunden -- der Validator prueft nur echte Ortsvergleichs-Mails."
    )
    if subject_contains is not None:
        msg += (
            f" Gesucht wurde zusaetzlich nach dem Betreffs-Fragment "
            f"{subject_contains!r} (--subject-contains); keine Mail erfuellt "
            f"Marker UND Betreff gleichzeitig."
        )
    if max_age_minutes is not None:
        msg += f" Aktive Altersgrenze: {int(max_age_minutes)} Minuten."
    return ValueError(msg)


def _internaldate_line(fetch_data) -> bytes:
    """Issue #1408: Fuegt die NICHT-Nutzlast-Teile einer Fetch-Antwort zusammen.

    ``imaplib`` liefert einen kombinierten Fetch als Mischung aus Tupeln
    ``(praefix, nutzlast)`` und losen bytes. Wo der Server ``INTERNALDATE``
    ablegt, haengt davon ab, ob er es VOR oder NACH dem Literal ausgibt --
    beides ist protokollkonform. Deshalb werden alle Nicht-Nutzlast-Teile
    betrachtet; die Nutzlast (``item[1]``, der Header-Text selbst) bleibt
    ausdruecklich aussen vor, damit kein Mail-Inhalt als Zeitstempel
    fehlgedeutet werden kann."""
    parts = []
    for item in fetch_data or []:
        if isinstance(item, tuple) and item:
            parts.append(bytes(item[0]))
        elif isinstance(item, (bytes, bytearray)):
            parts.append(bytes(item))
    return b" ".join(parts)


def _age_minutes(fetch_response_line, subject: str = "") -> float:
    """Issue #1408 (AC-3/AC-6): Alter der Mail in Minuten aus der serverseitig
    vergebenen ``INTERNALDATE``.

    ``fetch_response_line`` ist die PRAEFIX-Zeile der Fetch-Antwort
    (``data[0][0]``, z.B. ``b'12 (INTERNALDATE "28-Jul-2026 09:00:00 +0000"
    BODY[HEADER] {842}'``) -- NICHT die Nutzlast. Geparst wird mit dem dafuer
    vorgesehenen Stdlib-Helfer ``imaplib.Internaldate2tuple()``.

    AC-6: Liefert die Antwort keinen auswertbaren Zeitstempel, gibt
    ``Internaldate2tuple`` schlicht ``None`` zurueck (keine Exception). Dieses
    ``None`` wird hier in einen ValueError uebersetzt -- es gibt bewusst KEINEN
    Rueckfall auf den ``Date``-Header der Mail: der ist absenderseitig gesetzt
    und damit manipulierbar, waehrend ``INTERNALDATE`` vom Server stammt. Ein
    stiller Rueckfall waere genau die Art Luecke, die #1408 schliesst.

    ``Internaldate2tuple`` liefert LOKALZEIT als struct_time -> ``time.mktime``
    (nicht ``calendar.timegm``, das verschoebe das Alter um den UTC-Versatz).
    """
    parsed = imaplib.Internaldate2tuple(fetch_response_line)
    if parsed is None:
        raise ValueError(
            f"Der IMAP-Server hat fuer die gewaehlte Mail{f' ({subject!r})' if subject else ''} "
            f"keinen auswertbaren Server-Zeitstempel (INTERNALDATE) geliefert. "
            f"Der Validator weicht bewusst NICHT auf den Date-Header der Mail aus "
            f"(absenderseitig gesetzt, manipulierbar) und verweigert stattdessen "
            f"die Arbeit -- {_IGNORE_AGE_HINT}."
        )
    return (time.time() - time.mktime(parsed)) / 60.0


def _too_old_error(subject: str, age: float, max_age_minutes: int) -> ValueError:
    """Issue #1408 (AC-3): Treffer gefunden, aber zu alt. Die Meldung nennt die
    Mail, ihr Alter, die Grenze und den bewussten Ausweg."""
    return ValueError(
        f"Die gefundene Compare-Mail ({subject!r}) ist {age:.0f} Minuten alt und "
        f"damit aelter als die zulaessigen {int(max_age_minutes)} Minuten "
        f"(--max-age-minutes). Sie stammt nicht aus diesem Lauf und taugt nicht "
        f"als Nachweis -- {_IGNORE_AGE_HINT}."
    )


def _select_compare_uid(candidates, subject_contains: "str | None" = None):
    """Issue #1124 (Teil B): Rein deterministische Auswahl der zu pruefenden
    Mail. `candidates` ist eine geordnete Liste von ``(uid: bytes, header_bytes:
    bytes)`` in IMAP-Suchreihenfolge (aeltest -> neuest, wie ``imap.search``
    liefert). Rueckgabe: die UID der NEUESTEN Mail, die ``_message_matches``
    erfuellt.

    Issue #1408: Mit ``subject_contains`` wird die eigene Mail NAMENTLICH
    gewaehlt -- eine juengere fremde compare-Mail aus einer parallelen Sitzung
    verdraengt sie dann nicht mehr.

    Faellt keine Mail unter die Bedingung, wird ``ValueError`` mit einer klaren
    Meldung erhoben (statt still die falsche Mail zu pruefen, AC-3)."""
    # Adversary F003: auch der direkte Einstieg (ohne IMAP) darf sich den
    # Filter nicht per leerem Fragment abschalten lassen.
    _check_selection_arguments(subject_contains=subject_contains)
    for uid, header_bytes in reversed(candidates):
        headers = email.message_from_bytes(header_bytes)
        if _message_matches(headers, subject_contains=subject_contains):
            return uid
    raise _no_compare_mail_error(subject_contains=subject_contains)


def _fetch_latest_message(
    imap=None,
    subject_contains: "str | None" = None,
    max_age_minutes: "int | None" = None,
    ignore_mail_age_reason: "str | None" = None,
    lang: str = "de",
    to_contains: "str | None" = None,
    vertrauen=None,
):
    """IMAP-Fetch der zu pruefenden Compare-Mail (Issue #1124 Teil B).

    Scannt die Mails newest-first NUR ueber ihren Header (``BODY.PEEK[HEADER]``,
    setzt kein ``\\Seen``) und stoppt beim ERSTEN Treffer mit
    ``X-GZ-Mail-Type: compare`` (lazy Frueh-Abbruch). Es gibt KEIN festes
    Scan-Fenster mehr (F001): auf dem geteilten Test-Postfach kann eine
    Compare-Mail tief unter frischeren Nicht-Compare-Mails liegen -- ein Cap
    haette sie verpasst und faelschlich AC-3 gemeldet. Erst wenn das GESAMTE
    Postfach keine Compare-Mail traegt, wird der AC-3-Fehler erhoben.

    Der Voll-Fetch der gefundenen Mail laeuft ebenfalls ueber ``BODY.PEEK[]`` --
    die gepruefte Mail bleibt im selben Gelesen-Zustand.

    Issue #1408: Der Scan nutzt ``_message_matches`` -- mit ``subject_contains``
    wird die eigene Mail namentlich gesucht. Der Treffer wird zusaetzlich auf
    sein Alter geprueft (serverseitige ``INTERNALDATE``, im selben Fetch
    mitgeholt, kein zusaetzlicher Roundtrip). Ist er aelter als
    ``max_age_minutes`` (``None`` => Standardgrenze
    ``_DEFAULT_MAX_AGE_MINUTES``), wird SOFORT abgebrochen: weiter zurueck
    liegende Mails sind per Definition noch aelter. Abschalten geht nur bewusst
    ueber ``ignore_mail_age_reason`` -- dann entfaellt die Zeitpruefung
    vollstaendig (inklusive der AC-6-Pruefung auf einen ueberhaupt vorhandenen
    Server-Zeitstempel; das ist Teil derselben bewussten Entscheidung).

    Ist ``imap`` (eine fertige, bereits angemeldete Verbindung) uebergeben, wird
    sie direkt genutzt -- ohne Settings/Credentials/IMAP4_SSL-Aufbau (Test-Seam).

    #2961: nur Mails des Dienst-Absenders (``_mail_trust``); mit eigener
    Verbindung kommt ``vertrauen`` aus der Konfiguration.
    """
    # None heisst "Standardgrenze anwenden", NICHT "keine Grenze": ein Aufruf
    # ohne neue Argumente (AC-4) laeuft weiter, bleibt aber geschuetzt.
    if max_age_minutes is None:
        max_age_minutes = _DEFAULT_MAX_AGE_MINUTES

    # Adversary F001/F002: Beide Schutzpruefungen sitzen HIER, an der Stelle,
    # an der die Entscheidung faellt -- nicht (nur) in main(). Ein Schutz, der
    # allein an der Kommandozeilen-Oberflaeche haengt, faellt weg, sobald ein
    # zweiter Aufrufer die Funktion direkt benutzt.
    _check_selection_arguments(
        max_age_minutes=max_age_minutes,
        ignore_mail_age_reason=ignore_mail_age_reason,
        subject_contains=subject_contains,
    )

    own_connection = imap is None
    if own_connection:
        sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))
        from app.config import Settings
        settings = Settings()

        imap_host = settings.imap_host or settings.smtp_host
        # #972: Test-Postfach-Credentials priorisieren (Referenz-Pattern aus
        # radar_alert_mail_validator.py:170-171) — sonst prueft der Validator
        # versehentlich gegen das Produktiv-Postfach.
        imap_user = settings.test_imap_user or settings.imap_user or settings.smtp_user
        imap_pass = settings.test_imap_pass or settings.imap_pass or settings.smtp_pass
        if not imap_user or not imap_pass:
            raise ValueError("IMAP nicht konfiguriert (GZ_TEST_IMAP_USER/GZ_IMAP_USER)")

        imap = imaplib.IMAP4_SSL(imap_host, settings.imap_port)
        imap.login(imap_user, imap_pass)
        if vertrauen is None:
            vertrauen = _mail_trust.aus_settings(settings)

    verworfen: list = []
    try:
        imap.select('INBOX')

        _, data = imap.search(None, 'ALL')
        all_ids = data[0].split()
        if not all_ids:
            raise ValueError("Keine E-Mails gefunden")

        # Newest-first, lazy: je UID nur den Header holen (BODY.PEEK[HEADER] =>
        # kein \Seen) und beim ERSTEN compare-Treffer stoppen. Kein Fenster-Cap
        # (F001) -- im Normalfall (Compare = juengste Mail) genau EIN Header-Fetch.
        selected_uid = None
        for uid in reversed(all_ids):
            # #1408: INTERNALDATE reist in DERSELBEN Fetch-Antwort mit (kein
            # zusaetzlicher Roundtrip) und steht in deren Praefix-Zeile.
            _, hdr_data = imap.fetch(uid, '(BODY.PEEK[HEADER] INTERNALDATE)')
            headers = email.message_from_bytes(hdr_data[0][1])
            if _message_matches(headers, subject_contains, lang, to_contains):
                grund = _mail_trust.fehler(headers, vertrauen) if vertrauen else None
                if grund:
                    verworfen.append(grund)
                    continue
                selected_uid = uid
                selected_subject = _decode_subject(headers.get("Subject"))
                selected_response_line = _internaldate_line(hdr_data)
                break
        if selected_uid is None:
            fehler = _no_compare_mail_error(
                subject_contains=subject_contains,
                max_age_minutes=None if ignore_mail_age_reason else max_age_minutes,
            )
            raise ValueError(str(fehler) + _mail_trust.hinweis(verworfen))

        # #1408 AC-3/AC-6: Zeitpruefung des Treffers. Bewusst abgeschaltet
        # (mit Begruendung) => komplett uebersprungen, sonst muss eine
        # belastbare Server-Zeit vorliegen UND im Fenster liegen.
        if ignore_mail_age_reason is None:
            age = _age_minutes(selected_response_line, subject=selected_subject)
            if age > max_age_minutes:
                raise _too_old_error(selected_subject, age, max_age_minutes)

        # Voll-Fetch der Treffer-Mail ebenfalls per BODY.PEEK[] (kein \Seen).
        _, msg_data = imap.fetch(selected_uid, '(BODY.PEEK[])')
        msg = email.message_from_bytes(msg_data[0][1])
    finally:
        if own_connection:
            try:
                imap.close()
                imap.logout()
            except Exception:
                pass

    return msg


def _extract_html_body(msg) -> str:
    for part in msg.walk():
        if part.get_content_type() == 'text/html':
            return part.get_payload(decode=True).decode('utf-8')
    return ''


def fetch_latest_email() -> str:
    """Fetch latest sent email HTML body. Unveraenderter oeffentlicher Vertrag."""
    return _extract_html_body(_fetch_latest_message())


# Issue #1108: v2-Vertrag (render_compare_html, Issue #1110) hat kein
# class="matrix-table" mehr -- die Uebersichtstabelle wird stattdessen ueber
# ihre erste Datenzeile "Amtliche Warnungen" identifiziert (CV2_METRICS[0],
# immer sichtbar, auch bei preset-gefilterten Metriken, #1104).
# Issue #2663: die Beschriftung kommt aus dem Katalog in der Sprache von
# X-GZ-Lang (_overview_warn_label(lang)); _OVERVIEW_WARN_LABEL (unten, nach
# dem src-Import) bleibt die deutsche Fassung fuer Bestandsaufrufer.
_TABLE_RE = re.compile(r'<table[^>]*>(.*?)</table>', re.DOTALL)

# v2-Stunden-Spaltenvertrag (compare_html.py:HOUR_METRICS), Issue #1106:
# Superset-Liste ("Zeit" + die konfigurierbaren Wert-Spalten). Seit #1406
# Scheibe B sind das 22 Wert-Spalten (zentraler Wetterkatalog abzueglich
# Merge-Signal Windrichtung und der ausgenommenen Sonnenstunden), vorher 9.
# Issue #1381: Diese Liste ist eine ALLOWLIST, KEINE Reihenfolge-Vorgabe --
# seit #1359 ist die Spaltenreihenfolge nutzerseitig frei einstellbar.
# Konfigurierbare Teilmengen in beliebiger Anordnung sind zulaessig,
# s. validate_structure().
#
# Issue #1404 fuehrte hier eine befristete UEBERGANGS-UNION: die 6
# handgetippten Beschriftungen VOR #1401 A2b ("Gef.", "Böen", "Regen", "Gew.",
# "Regen-W.", "Sicht") galten neben der Registerfassung, damit waehrend der
# Umbenennung keine inhaltlich korrekte Mail hart abgelehnt wird -- sonst haette
# das Renderer-Commit-Gate #811 A2b den eigenen Commit verwehrt.
#
# Issue #1453 (PO-Override 2026-08-02): die Uebergangszeit ist BEENDET. A2b ist
# geliefert, die Stundentabelle traegt genau EINE Namensform -- die aus dem
# Register abgeleitete englische Kurzform. Die 6 Alt-Literale und ihr
# Pruefdatum sind ersatzlos entfallen; eine Mail mit alter Spaltenbeschriftung
# wird ab jetzt benannt abgelehnt, genau wie eine erfundene Spalte
# (Nachweis: tests/unit/test_compare_validator_single_name_form.py).
#
# Issue #1406 Scheibe B (PO-Override 2026-08-01): der Stundenverlauf schoepft
# ab jetzt aus dem zentralen Wetterregister (22 Wert-Spalten statt 9). Die
# Registerfassung wird deshalb ABGELEITET (`metric_catalog.col_label`) statt
# abgeschrieben -- eine getippte Zweitliste waere genau der Vokabular-Ort, den
# diese Scheibe abschafft, und liesse den Pruefer bei der naechsten neuen
# Groesse wieder eine inhaltlich korrekte Mail hart ablehnen (Muster
# #1381/#1404/#1420). Ein kuenftiger Katalog-Zuwachs kostet hier keinen
# Eingriff mehr.
#
# BEWUSST OHNE AUFFANGZWEIG: ein stiller Rueckfall auf eine Ersatzliste
# erzeugte genau die harte Fehlablehnung, gegen die diese Ableitung antritt.
# Scheitert der Import, soll der Pruefer laut abbrechen statt leise falsch zu
# urteilen (Exit 2 "technischer Fehler" ist die ehrliche Antwort).
#
# WICHTIG -- die Allowlist wird dadurch NICHT stumpf: sie bleibt eine
# geschlossene Menge aus dem Register. Eine Spalte, die es im Register nicht
# gibt ("Mondphase"), wird weiterhin abgelehnt UND benannt (validate_structure
# unten, Nachweis in tests/unit/test_compare_validator_hour_columns_from_catalog
# .py::test_invented_column_is_still_rejected_and_named).
#
# Pfadregel #1409: relativ zur eigenen Datei aufgeloest, nie ueber einen festen
# Hauptrepo-Pfad -- sonst laese eine Worktree-Sitzung den Katalog des
# Hauptrepos.
_REPO_SRC = Path(__file__).resolve().parents[2] / "src"
if str(_REPO_SRC) not in sys.path:
    sys.path.insert(0, str(_REPO_SRC))
from app.metric_catalog import aggregation_label as _aggregation_label  # noqa: E402
from app.metric_catalog import get_metric as _get_metric  # noqa: E402
from i18n import t as _t  # noqa: E402
from i18n import tn as _tn  # noqa: E402
from output.renderers.compare_hourly_metric_ids import (  # noqa: E402
    HOURLY_MERGE_ONLY_METRIC_IDS as _HOURLY_MERGE_ONLY,
    hourly_selectable_metric_ids as _hourly_selectable_metric_ids,
)


def _overview_warn_label(lang: str = "de") -> str:
    """Erste Datenzeile der Uebersichtstabelle (Katalog, #2663)."""
    return _t("vergleich.zeile.amtliche_warnungen", lang)


def _hour_time_label(lang: str = "de") -> str:
    """Feste erste Spalte der Stundentabelle (Katalog, #2663)."""
    return _t("vergleich.stunden.zeit", lang)


_OVERVIEW_WARN_LABEL = _overview_warn_label("de")

# Genau die Groessen, die der Renderer als Stundenspalte ueberhaupt erzeugen
# kann -- dieselbe Rechnung wie `compare_html._build_hour_metrics()`: Register
# minus ausgenommene Groessen (Sonnenstunden, AC-11) minus Merge-Signal
# (Windrichtung, wandert in die Wind-Zelle). BEWUSST nicht der volle Katalog:
# "Sun" und "WDir" kann keine Stundentabelle zeigen, sie zuzulassen machte die
# Allowlist breiter als vorher -- die Ableitung soll den Pruefer aktuell
# halten, nicht nachgiebiger.
_HOUR_VALUE_COLUMN_LABELS = sorted({
    _get_metric(mid).col_label
    for mid in _hourly_selectable_metric_ids()
    if mid not in _HOURLY_MERGE_ONLY
})

_HOUR_COLUMNS_V2 = [
    # Feste erste Spalte der Stundentabelle (keine Wettergroesse); #2663: aus
    # dem Katalog, hier die deutsche Fassung (hour_columns(lang) fuer en).
    _hour_time_label("de"),
    # Registerfassung (#1406 B): die Kurzform jeder Groesse, die eine
    # Wert-Spalte bekommen kann. Deckt die 9 bisherigen Spalten (Temp/Feels/
    # Wind/Gust/Rain/UV/Thdr/Rain%/Visib) und die 13 neu waehlbaren (Humid,
    # Dew, CAPE, SnowL, PType, Cloud, CldLow, CldMid, CldHi, Press, 0°Line,
    # SnowH, NewSn) in einem Zug ab. #1453: "Cond°"->"Dew" und "hPa"->"Press"
    # ziehen ueber genau diese Ableitung nach, ohne Eingriff hier.
    #
    # #1453: KEINE Zweitfassung mehr. Diese Liste ist damit wieder das, was sie
    # sein soll -- eine geschlossene Menge aus dem Register.
    *_HOUR_VALUE_COLUMN_LABELS,
]


def hour_columns(lang: str = "de") -> list:
    """``_HOUR_COLUMNS_V2`` in ``lang``: nur die Zeit-Spalte ist sprachabhaengig,
    die Kuerzel (``col_label``) sind in beiden Sprachen gleich (ADR-0042)."""
    return [_hour_time_label(lang), *_HOUR_VALUE_COLUMN_LABELS]

# Negativ-Check: Score-/Winner-Sprache ist im v2-Vertrag ein Verstoss (kein
# Ranking mehr, s. compare_html.py-Docstring "Kein Score/Ranking/Winner-Card").
# Adversary F001: Wortgrenzen statt ungebundener Substring-Suche (sonst
# false positives bei Ortsnamen wie "Scoresbysund"/"Gewinnerort"); "score"
# zusaetzlich mit Zahlen-Kontext (Score-Werte sind immer "Score: N"/"Score N"),
# damit ein isoliertes Wort "Score" (z. B. in einem Ortsnamen-Fragment mit
# Wortgrenze) nicht faelschlich als Verstoss zaehlt.
_SCORE_WINNER_RE = re.compile(
    r"\bscore\b\s*[:=]?\s*\d+|\bwinner\b|\bempfehlung\b|\bbester\s+standort\b|🏆",
    re.IGNORECASE,
)

# v2-Uebersichtstabellen-Metrikzeilen (CV2_METRICS-Label -> Format-Regex +
# plausibler Wertebereich).
#
# Issue #1404: von 5 auf 24 Zeilen erweitert -- 19 numerisch pruefbare Zeilen
# liefen bis dahin durch den stillen `continue`-Pfad in
# validate_plausibility()/validate_format(), also voellig ungeprueft.
#
# WAS DIESE PRUEFUNG LEISTET -- und was nicht: Sie faengt Tippfehler,
# Einheitenverwechslungen und offensichtlichen Datenmuell (leere/kaputte
# Zellen, Faktor-1000-Fehler, Vorzeichendreher). Sie bewertet KEINE
# Meteorologie: die Grenzen sind bewusst weit gewaehlt und physikalisch
# geschaetzt, nicht gegen historische Wetterdaten belegt (s. Spec
# `fix_1404_validator_spaltennamen.md`, Known Limitations). Ein echter
# Extremwert darf hier nie anschlagen -- ein Fehlalarm bei genau der
# Wetterlage, fuer die dieses Produkt gebaut ist, waere schlimmer als eine
# durchgelassene Unplausibilitaet.
#
# Format und Einheiten-Abstand sind AM RENDERER gemessen, nicht geraten:
# `_fmt_metric()` (compare_html.py) haengt "°C", "°" und "%" OHNE Leerzeichen
# an (Issue #3707: "131°"), jede andere Einheit ("hPa", "m", "km/h", "J/kg",
# "cm", "mm", "h") MIT.
# Zeilen mit eigener `fmt`-Funktion (Sicht min) folgen deren Ausgabe.
#
# Issue #1420 fuehrte hier eine befristete UEBERGANGS-UNION (Muster
# _HOUR_COLUMNS_V2, #1404): alte deutsche UND kuenftige englische
# A2b-Kurzformen galten gleichzeitig, damit waehrend der Umbenennung keine
# inhaltlich korrekte Mail hart abgelehnt wird. 46 Schluessel fuer 24 Zeilen.
#
# Issue #1453 (PO-Override 2026-08-02): die Uebergangszeit ist BEENDET. Die
# Uebersichtstabelle hat praktisch unbegrenzt Platz und traegt deshalb genau
# EINE Namensform -- den ausgeschriebenen deutschen Registernamen
# (`metric_catalog.label_de`), bei zwei gleichzeitig sichtbaren Auswertungen
# derselben Groesse mit der deutschen Auswertungs-Ergaenzung ("Temperatur
# Maximum"). Die englischen A2b-Kurzformen UND die alten abgekuerzten deutschen
# Formen sind ersatzlos entfallen; Regex und Wertebereich sind unveraendert vom
# jeweils alten Eintrag uebernommen, es hat sich NUR der Schluessel geaendert.
#
# Merke (Befund 6 des Kontexts, in der RED-Phase widerlegt): die alten
# deutschen Schluessel waren dem Registernamen nur AEHNLICH, nicht gleich --
# 9 von 24 weichen ab ("Sonne"/"Sonnenstunden", "Regen"/"Niederschlag",
# "Sicht min"/"Sichtweite", "Taupunkt Ø"/"Taupunkt", "Luftdruck Ø"/
# "Luftdruck", "UV max"/"UV-Index", "Wolken"/"Bewölkung", "CAPE"/
# "Gewitterenergie (CAPE)", "Temp max"/"Temperatur Maximum").
#
# 26 Schluessel = 24 numerische Zeilen des Renderers + 2 kollisionsfreie Formen
# ("Temperatur"/"Gefühlte Temperatur", wenn nur EINE der beiden Auswertungen
# gewaehlt ist). Die exakte Mengengleichung gegen die tatsaechliche
# Renderer-Ausgabe haelt tests/unit/
# test_compare_mail_overview_plausibility_coverage.py::
# test_ac4_exemption_set_is_declared_and_complete fest -- sie faellt sowohl bei
# einem fehlenden als auch bei einem ueberzaehligen Schluessel.
# Issue #2663: die Schluessel entstehen aus dem Register in der Sprache der
# Mail (``label(lang)`` + ``aggregation_label(agg, lang)``) -- Regex und
# Wertebereich sind unveraendert je Zeile. ``None`` = kollisionsfreie Form
# (blanker Name, nur EINE der beiden Auswertungen gewaehlt).
_OVERVIEW_METRIC_SPEC = [
    ("temperature", "max", r'^-?\d+°C$', (-40, 55)),
    ("temperature", "min", r'^-?\d+°C$', (-40, 55)),
    # Kollisionsfreie Form: Bereich = Vereinigung beider (identisch).
    ("temperature", None, r'^-?\d+°C$', (-40, 55)),
    ("wind", None, r'^\d+ km/h$', (0, 250)),
    ("gust", None, r'^\d+ km/h$', (0, 300)),
    ("wind_direction", None, r'^\d+°$', (0, 360)),
    ("precipitation", None, r'^\d+\.\d mm$', (0, 300)),
    ("rain_probability", None, r'^\d+%$', (0, 100)),
    ("sunshine", None, r'^\d+\.\d h$', (0, 24)),
    ("cloud_total", None, r'^\d+%$', (0, 100)),
    ("cloud_low", None, r'^\d+%$', (0, 100)),
    ("cloud_mid", None, r'^\d+%$', (0, 100)),
    ("cloud_high", None, r'^\d+%$', (0, 100)),
    ("uv_index", None, r'^\d+$', (0, 16)),
    # Sicht: Modelle deckeln die Sichtweite meist weit darunter; 100 km ist
    # grosszuegig, aber nicht mehr sinnfrei (#1404 PO-Vorgabe).
    ("visibility", None, r'^\d+\.\d km$', (0, 100)),
    ("snow_depth", None, r'^\d+ cm$', (0, 1000)),
    ("fresh_snow", None, r'^\d+ cm$', (0, 300)),
    ("snowfall_limit", None, r'^\d+ m$', (0, 5000)),
    # Issue #1585: die CAPE-Zeile ist ersatzlos entfallen -- CAPE ist zentral
    # nicht mehr waehlbar und wird in der Uebersicht nicht mehr gerendert. Ein
    # Eintrag hier waere ab jetzt ein Pruefer fuer eine Zeile, die es nicht
    # gibt; genau das faengt test_ac4_exemption_set_is_declared_and_complete
    # (Mengengleichung gegen die tatsaechliche Renderer-Ausgabe).
    ("freezing_level", None, r'^\d+ m$', (0, 6000)),
    # Windchill unterschreitet die Lufttemperatur -> untere Grenze weiter als
    # bei der Lufttemperatur.
    ("wind_chill", "min", r'^-?\d+°C$', (-50, 50)),
    ("wind_chill", "max", r'^-?\d+°C$', (-50, 55)),
    # Kollisionsfreie Form: zur Pruefzeit ist nicht bekannt, welche der beiden
    # Auswertungen hinter der zusatzlosen Zeile steckt -> untere Grenze von
    # Minimum (-50), obere von Maximum (55).
    ("wind_chill", None, r'^-?\d+°C$', (-50, 55)),
    ("humidity", None, r'^\d+%$', (0, 100)),
    ("dewpoint", None, r'^-?\d+°C$', (-40, 35)),
    # Luftdruck: deckt Meereshoehe UND hochalpine Stationsdruecke ab, daher
    # breit -- entsprechend schwacher Waechter (Spec, Known Limitations).
    ("pressure", None, r'^\d+ hPa$', (500, 1085)),
]


def overview_metric_checks(lang: str = "de") -> dict:
    """Zeilenbeschriftung in ``lang`` -> (Format-Regex, Wertebereich)."""
    checks = {}
    for metric_id, aggregation, pattern, bereich in _OVERVIEW_METRIC_SPEC:
        label = _get_metric(metric_id).label(lang)
        if aggregation is not None:
            label = f"{label} {_aggregation_label(aggregation, lang)}"
        checks[label] = (re.compile(pattern), bereich)
    return checks


_OVERVIEW_METRIC_CHECKS = overview_metric_checks("de")

# Issue #1404 (AC-4): die AUSGESPROCHENE Ausnahme-Menge. Diese Zeilen tragen
# keinen Zahlenwert; "keine Pruefung" ist fuer sie richtig -- aber es muss
# ein Wert sein, keine Folge eines fehlenden Dict-Eintrags. Sonst rutscht
# eine kuenftig hinzugefuegte Zeile lautlos in denselben Zustand (Bug-Typ
# #1296/#1324). Vorbild im selben Modul: _OVERVIEW_WARN_LABEL.
#
#   "Amtliche Warnungen"  Warn-Zeile (CV2_METRICS[0], kind="warn"): die Zelle
#                         enthaelt gestapelte Warn-Chips bzw. "—", nie eine
#                         Zahl -- _render_overview_row umgeht _fmt_metric
#                         komplett.
#   "Gewitter"            ThunderLevel-Enum, ueber _fmt_thunder als Wort
#                         gerendert ("mittel"/"hoch"/...). Kein Zahlenformat
#                         moeglich; f"{value:.0f}" wuerde mit TypeError krachen.
#   "Niederschlagsart"    PrecipType-Enum, ueber _fmt_precip_type als Wort
#                         gerendert ("Regen"/"Schnee"/...). Gleiche Lage.
#
# Issue #1453: die zwei A2b-Gegenformen "Thdr"/"PType" sind mit der
# Uebergangs-Union entfallen. Die beiden Enum-Zeilen heissen im Register
# woertlich "Gewitter"/"Niederschlagsart" -- deshalb bleiben genau die
# stehen, ohne Zweitform.
#
# 26 geprueft + 3 ausgenommen = 29 = 27 Renderer-Zeilen + 2 kollisionsfreie
# Formen; ein Test haelt diese Rechnung EXAKT fest (nicht als Teilmenge), er
# faellt also auch bei einem ueberzaehligen Schluessel.
def overview_no_check_labels(lang: str = "de") -> set:
    """Die ausgesprochene Ausnahme-Menge in ``lang`` (#2663: aus Katalog/Register)."""
    return {
        _overview_warn_label(lang),
        _get_metric("thunder").label(lang),
        _get_metric("precip_type").label(lang),
    }


_OVERVIEW_NO_CHECK_LABELS = overview_no_check_labels("de")


def _extract_rows_from_table_html(table_inner: str) -> List[List[str]]:
    rows = []
    for row_match in re.finditer(r'<tr[^>]*>(.*?)</tr>', table_inner, re.DOTALL):
        row_html = row_match.group(1)
        cells = re.findall(r'<t[hd][^>]*>(.*?)</t[hd]>', row_html, re.DOTALL)
        clean_cells = [re.sub(r'<[^>]+>', '', cell).strip() for cell in cells]
        rows.append(clean_cells)
    return rows


def extract_table_rows(body: str, lang: str = "de") -> List[List[str]]:
    """Findet die v2-Uebersichtstabelle ueber ihre erste Datenzeile
    "Amtliche Warnungen" (Issue #1108) -- ersetzt die alte
    class="matrix-table"-Erkennung, die im v2-Renderer nicht mehr existiert.
    #2663: die Beschriftung der Zeile in der Sprache ``lang``."""
    inner = _uebersicht_html(body, lang)
    return _extract_rows_from_table_html(inner) if inner is not None else []


def _uebersicht_html(body: str, lang: str = "de") -> "str | None":
    """Inneres HTML der Uebersichtstabelle: erste Datenzeile "Amtliche
    Warnungen" (#1108); ohne Warnzeile (Schalter aus, #3047 AC-28) die Tabelle
    mit der Kopfzelle "Metrik" (``vergleich.uebersicht.spalte_metrik``)."""
    warn_label = _overview_warn_label(lang)
    kopf = _t("vergleich.uebersicht.spalte_metrik", lang)
    ohne_warnzeile = None
    for match in _TABLE_RE.finditer(body):
        rows = _extract_rows_from_table_html(match.group(1))
        if len(rows) >= 2 and rows[1] and rows[1][0].strip() == warn_label:
            return match.group(1)
        if ohne_warnzeile is None and rows and rows[0] and rows[0][0].strip() == kopf:
            ohne_warnzeile = match.group(1)
    return ohne_warnzeile


def extract_locations(body: str, lang: str = "de") -> List[str]:
    """Extract location names from comparison table header."""
    rows = extract_table_rows(body, lang)
    if not rows:
        return []

    header = rows[0]
    # First cell is "Metrik", rest are locations with #N prefix
    locations = []
    for cell in header[1:]:
        # Remove #N prefix
        name = re.sub(r'^#\d+\s*', '', cell).strip()
        if name:
            locations.append(name)

    return locations


#: Abschnittskopf ``<Etikett> <Name>`` (``compare_html._location_heading`` und
#: ``_render_section_head``): Etikett-Span mit ``letter-spacing:0.1em``.
_ABSCHNITT_KOPF_RE = re.compile(r'letter-spacing:0\.1em;">([^<]+)</span>\s*<span[^>]*>([^<]*)</span>')


def _ortskoepfe(body: str, lang: str = "de") -> list:
    """#3047 B-V7: Ortsabschnitts-Koepfe sprachunabhaengig -- jeder
    Abschnittskopf ausser den Abschnitts- (Uebersicht/Stunden) und
    Ausblick-Etiketten des Katalogs; das Orts-Etikett selbst ("ORT", mit #3074
    uebersetzt) wird nicht gelesen. Treffer: Gruppe 2 = Name (HTML-maskiert)."""
    fremd = {_t(k, lang) for k in ("vergleich.abschnitt.uebersicht", "vergleich.abschnitt.stunden",
                                   "vergleich.ausblick.eyebrow")}
    return [m for m in _ABSCHNITT_KOPF_RE.finditer(body) if m.group(1).strip() not in fremd]


def _ausblick_koepfe(body: str, lang: str = "de") -> list:
    """Ausblick-Koepfe je Ort (Etikett ``vergleich.ausblick.eyebrow``), auch mit
    Zustandshinweis statt Tabelle (#1505)."""
    eyebrow = _t("vergleich.ausblick.eyebrow", lang)
    return [m for m in _ABSCHNITT_KOPF_RE.finditer(body) if m.group(1).strip() == eyebrow]


def _find_location_hour_table(body: str, location_name: str, occurrence: int = 0,
                              lang: str = "de", roh: bool = False):
    """Findet die Stundentabelle eines Ortes ueber den vorausgehenden
    "ORT <Name>"-Kopf (_render_location_section, Issue #1108) -- ersetzt die
    alte CSS-Klassen-Erkennung. `occurrence` waehlt bei gleichnamigen Orten
    (Adversary F002) das N-te Vorkommen des Namens statt immer nur das erste.
    Rueckgabe: (Spaltenkoepfe, Datenzeilen) -- mit ``roh`` (#3228) das rohe
    Tabellen-HTML samt Zell-Attributen -- oder None, wenn kein Ort-Kopf
    dieses Vorkommens bzw. keine folgende Tabelle gefunden wird."""
    koepfe = _ortskoepfe(body, lang)
    matches = [m for m in koepfe if m.group(2) == location_name]
    if occurrence >= len(matches):
        return None
    match = matches[occurrence]
    # Issue #1150: Suche auf die aktuelle ORT-Sektion begrenzen. Die
    # Stundentabelle eines Ortes steht VOR dem naechsten "ORT <Name>"-Kopf.
    # Ohne diese Grenze wuerde eine fehlende Tabelle faelschlich die Tabelle
    # des naechsten Ortes einsammeln -- ein fehlendes Vorkommen bliebe unerkannt
    # (Erosion der Stundentabellen-Pflicht).
    next_ort = next((m for m in koepfe if m.start() >= match.end()), None)
    section_end = next_ort.start() if next_ort else len(body)
    # Issue #1150 (Fix-Runde 2, Adversary F001): Die Stundentabelle ueber ihr
    # STABILES Merkmal identifizieren -- erste Zelle der Kopfzeile == "Zeit"
    # (Renderer-Vertrag _render_hour_table, "Zeit" ist fest verdrahtete erste
    # Spalte). "Erste <table> nach dem ORT-Kopf" ist unsicher: beim LETZTEN Ort
    # fehlt der Vorwaerts-Bound (kein Folge-ORT-Kopf), section_end == len(body),
    # und bei FEHLENDER Stundentabelle wuerde faelschlich die naechstbeste
    # Tabelle (Legende/Abo-/App-Footer) eingesammelt -> falsche Fehlermeldung
    # statt "nicht gefunden". Legende/Footer haben nie "Zeit" als erste Spalte.
    section = body[match.end():section_end]
    time_label = _hour_time_label(lang)
    for table_match in re.finditer(r'<table[^>]*>(.*?)</table>', section, re.DOTALL):
        rows = _extract_rows_from_table_html(table_match.group(1))
        if rows and rows[0] and rows[0][0].strip() == time_label:
            return table_match.group(1) if roh else (rows[0], rows[1:])
    return None


def validate_structure(body: str, hourly_enabled: bool = True, *, lang: str = "de") -> List[str]:
    """Validate email structure against the v2-Vertrag (Issue #1108/#1110,
    Spalten-Konfigurierbarkeit #1106, freie Spaltenreihenfolge #1381):
    Uebersichtstabelle (Warn-Zeile + >=1 numerische Zeile), Stundentabellen fuer
    alle gelisteten Orte mit einer gueltigen Teilmenge von ``_HOUR_COLUMNS_V2``
    (Mindestens "Zeit" + 1 Wert-Spalte, keine Fremdspalten, keine Duplikate --
    Reihenfolge frei, aber mail-weit einheitlich), kein Score-/Winner-Vertrag
    mehr."""
    errors: List[str] = []
    allowed_cols = hour_columns(lang)
    time_label = _hour_time_label(lang)

    rows = extract_table_rows(body, lang)
    if not rows:
        errors.append(
            f"STRUKTUR: Uebersichtstabelle nicht gefunden (erste Datenzeile "
            f"'{_overview_warn_label(lang)}' fehlt)"
        )
    elif len(rows) < 2:
        errors.append(
            f"STRUKTUR: Uebersichtstabelle hat nur {len(rows)} Zeile(n), "
            f"erwartet: Warn-Zeile + mindestens 1 numerische Metrik-Zeile"
        )

    locations = extract_locations(body, lang)
    if rows and not locations:
        errors.append("STRUKTUR: Keine Orte in der Uebersichtstabelle-Kopfzeile gefunden")

    # Issue #1107/#1150: bei abgeschalteter Stundenverlauf-Sektion entfaellt
    # die gesamte Pflicht-Pruefung -- eine bewusst abgeschaltete Sektion darf
    # weder Tabellen enthalten noch ist ihr Fehlen ein Fehler. Bei fehlendem
    # Header (Default True) bleibt die Pruefung exakt so streng wie bisher.
    if hourly_enabled:
        # Adversary F002: gleichnamige Orte einzeln pruefen (N-tes Vorkommen statt
        # immer nur das erste) -- sonst wird eine defekte Stundentabelle des
        # zweiten (oder n-ten) gleichnamigen Ortes nie erkannt.
        occurrence_counts: dict = {}
        # Adversary F001 (Fix-Runde 2, Issue #1106): eine Config gilt mail-weit
        # fuer ALLE Orte (render_compare_html hat genau EIN hourly_metrics-Set
        # fuer den gesamten Aufruf). Eine einzelne Stundentabelle, die fuer sich
        # genommen eine gueltige Teilmenge-mit-Reihenfolge ist, aber von den
        # Spalten der uebrigen Orte abweicht, ist trotzdem ein Fehler --
        # Referenz-Spalten = die erste Stundentabelle ohne eigene Struktur-
        # Verletzung.
        reference_cols: list | None = None
        reference_name: str | None = None
        for name in locations:
            occurrence = occurrence_counts.get(name, 0)
            occurrence_counts[name] = occurrence + 1
            table = _find_location_hour_table(body, name, occurrence, lang)
            if table is None:
                errors.append(
                    f"STRUKTUR: Stundentabelle fuer Ort '{name}' (Vorkommen {occurrence + 1}) nicht gefunden"
                )
                continue
            header_cols, _rows = table
            # Issue #1106: Teilmengen-Pruefung statt Exakt-Vergleich.
            # Mindestspalten-Regel: "Zeit" muss erste Spalte sein UND es muss
            # mindestens eine Wert-Spalte daneben existieren (sonst sinnlose Config).
            if not header_cols or header_cols[0] != time_label or len(header_cols) < 2:
                errors.append(
                    f"STRUKTUR: Stundentabelle fuer Ort '{name}' (Vorkommen {occurrence + 1}) "
                    f"verletzt die Mindestspalten-Regel ({time_label} + mind. 1 Wert-Spalte), "
                    f"Spalten {header_cols}"
                )
                continue
            # Issue #1381: KEINE Reihenfolge-Pruefung gegen _HOUR_COLUMNS_V2 mehr
            # (die Spaltenreihenfolge ist seit #1359 nutzerseitig frei einstellbar;
            # die alte Projektion auf die Kanon-Reihenfolge lehnte korrekte Mails ab
            # und blockierte damit das Renderer-Commit-Gate #811). An ihre Stelle
            # treten zwei ausdrueckliche Pruefungen, die benennen, WELCHE Spalte
            # stoert -- sie halten das, was die Projektion bisher nur als
            # Nebeneffekt leistete. NICHT wieder eine Reihenfolge einbauen.
            # Issue #3047 (AC-20): Reihenfolge nur gegen die gespeicherte
            # Konfiguration, nie gegen eine feste Folge -- das Soll kommt mit
            # --konfig aus dem JSON genau dieses Nutzers (pruefe_soll unten);
            # eine Mail mit der vom Nutzer gewaehlten Folge besteht damit immer.
            unknown_cols = [c for c in header_cols if c not in allowed_cols]
            if unknown_cols:
                errors.append(
                    f"STRUKTUR: Stundentabelle fuer Ort '{name}' (Vorkommen {occurrence + 1}) "
                    f"enthaelt unbekannte Spalte(n) {unknown_cols} -- zulaessig sind nur "
                    f"{allowed_cols}"
                )
            duplicate_cols = sorted(
                {c for c in header_cols if header_cols.count(c) > 1},
                key=header_cols.index,
            )
            if duplicate_cols:
                errors.append(
                    f"STRUKTUR: Stundentabelle fuer Ort '{name}' (Vorkommen {occurrence + 1}) "
                    f"enthaelt doppelte Spalte(n) {duplicate_cols} -- jede Spalte darf nur "
                    f"einmal vorkommen, Spalten {header_cols}"
                )
            if unknown_cols or duplicate_cols:
                continue
            # Cross-Location-Konsistenz: erst hier pruefen, da nur individuell
            # gueltige Spaltenlisten als Referenz bzw. Vergleichswert taugen.
            if reference_cols is None:
                reference_cols = header_cols
                reference_name = name
            elif header_cols != reference_cols:
                errors.append(
                    f"STRUKTUR: Stundentabelle fuer Ort '{name}' (Vorkommen {occurrence + 1}) hat "
                    f"Spalten {header_cols}, weicht von der mail-weiten Spalten-Konfiguration "
                    f"{reference_cols} (Referenz-Ort '{reference_name}') ab"
                )

    score_match = _SCORE_WINNER_RE.search(body)
    if score_match:
        errors.append(
            f"STRUKTUR: Score-/Winner-Sprache im Mail-Body gefunden "
            f"('{score_match.group(0)}') -- im v2-Vertrag unzulaessig"
        )

    return errors


# #3588: Standard-Untergrenze der Ortszahl (ohne --konfig / --min-locations).
_MIN_ORTE_STANDARD = 1


def validate_location_count(body: str, min_expected: int = _MIN_ORTE_STANDARD, *, lang: str = "de") -> List[str]:
    """Validate number of locations."""
    errors = []

    locations = extract_locations(body, lang)

    if len(locations) < min_expected:
        errors.append(
            f"LOCATIONS: {len(locations)} Locations gefunden, "
            f"erwartet: mindestens {min_expected}"
        )

    return errors


def _relativ_labels(lang: str) -> dict:
    """#2799 S7b2d2: Beschriftung -> Metrik der Zeilen relativ zur Ortshoehe."""
    return {_get_metric(mid).label(lang): mid for mid in _soll_modul().ORTE_RELATIV}


def _relativ_werte(label: str, val: str, lang: str) -> "tuple | None":
    """(relativ, absolut) einer relativen Zelle dieser Zeile, sonst ``None``."""
    return _soll_modul().bezug_aus_zelle(val, lang) if label in _relativ_labels(lang) else None


def _relativ_zelle(label: str, val: str, lang: str) -> bool:
    """Relative Form oder Hinweis „keine Höhe bekannt" in einer relativen Zeile."""
    return label in _relativ_labels(lang) and (
        unescape(val).strip() == _t("geteilt.bezug.keine_hoehe", lang)
        or _relativ_werte(label, val, lang) is not None)


def _bezug_zellbefund(grenzen: dict, mid: str, hoehe, attrs: str, inhalt: str, lang: str) -> "str | None":
    """#2799 S7b2d2 (AC-6/AC-7): Bezug = absolut - relativ gegen die Ortshoehe der
    Konfiguration (±1 m), Farbe gegen Offset + Ortshoehe; Hinweis nie getoent.
    Die absolute Altform (inaktiv, Bestand) traegt keinen Bezug."""
    m = _soll_modul()
    text, ist = m.zelltext(inhalt, True), m.ampel_farbe(attrs, inhalt)
    if text == _t("geteilt.bezug.keine_hoehe", lang):
        if ist != "green":
            return f"Hinweis '{text}' getoent ({ist}) -- ohne Ortshöhe keine Tönung"
        return None if hoehe is None else f"Hinweis '{text}', aber Ortshöhe {hoehe:g} m bekannt"
    werte = m.bezug_aus_zelle(text, lang)
    if werte is None:
        return None
    if hoehe is None:
        return f"'{text}' relativ, aber keine Ortshöhe in der Konfiguration"
    rel, absolut = werte
    if abs(absolut - rel - hoehe) > 1:
        return (f"Bezug {absolut - rel} m (absolut {absolut} minus relativ {rel}) statt "
                f"Ortshöhe {hoehe:g} m (±1 m)")
    ort = m.grenzen_mit_hoehe(grenzen, mid, hoehe)
    erlaubt = m.ampel_erlaubt(ort, mid, str(absolut))
    if erlaubt and ist not in erlaubt:
        return f"Ampelfarbe {ist} statt {m.ampel_stufe(ort, mid, absolut)}"
    return None


def pruefe_bezug_orte(body: str, lang: str, soll: "dict | None") -> Tuple[List[str], List[str]]:
    """#2799 S7b2d2: (Befunde, Hinweise) der Zeilen Nullgrad-/Schneefallgrenze
    relativ zur Ortshoehe, je Spalte gegen die Hoehe des Ortes aus der
    Konfiguration (``soll["ortshoehen"]``, nie aus der Mail). Ohne Hoehen:
    kein Befund, aber Hinweis "nicht prüfbar" (nie still)."""
    rel, zeilen = _relativ_labels(lang), extract_table_rows(body, lang)
    orte = [unescape(re.sub(r"^#\d+\s*", "", c)).strip() for c in (zeilen[0][1:] if zeilen else [])]
    hoehen = (soll or {}).get("ortshoehen")
    fehler, hinweise = [], []
    for r in _TR_RE.findall(_uebersicht_html(body, lang) or "")[1:]:
        zellen = re.findall(r"<t[hd]([^>]*)>(.*?)</t[hd]>", r, re.DOTALL)
        label = _soll_modul().zelltext(zellen[0][1], True) if zellen else ""
        if label not in rel or not any(_relativ_zelle(label, re.sub(r"<[^>]+>", "", i), lang)
                                       for _a, i in zellen[1:]):
            continue
        if hoehen is None or not (soll or {}).get("ampel"):
            hinweise.append(f"HINWEIS: '{label}' relativ zur Ortshöhe -- Bezug und Farbe nicht prüfbar "
                            "(keine Ortshöhen: --orte mit elevation_m angeben)")
            continue
        for i, (attrs, inhalt) in enumerate(zellen[1:]):
            name = orte[i] if i < len(orte) else ""
            diff = _bezug_zellbefund(soll["ampel"], rel[label], hoehen.get(name), attrs, inhalt, lang)
            if diff:
                fehler.append(f"SOLL: Bezug Vergleichstabelle (HTML) '{label}' Ort {i + 1} ('{name}'): {diff}")
    return fehler, hinweise


def validate_plausibility(body: str, *, lang: str = "de") -> List[str]:
    """v2 (Issue #1108): Wertebereichs-Pruefung der Uebersichtstabellen-
    Metrikzeilen (_OVERVIEW_METRIC_CHECKS -- seit #1404 24, seit #1420 46
    numerische Zeilen als Alt+Neu-Uebergangs-Union, s.
    `fix_1420_validator_uebersichtslabels.md`) statt String-Presence-Check
    der alten englischen Zeilen-Labels (Cloud Cover/Sunny Hours). "–" (NO_VALUE, #1670) bleibt
    als Fehlwert-Fallback zulaessig; die 5 nicht-numerischen Zeilen
    (_OVERVIEW_NO_CHECK_LABELS) bleiben ausdruecklich unbewertet."""
    errors = []
    rows = extract_table_rows(body, lang)
    checks = overview_metric_checks(lang)

    for row in rows[1:]:
        if not row:
            continue
        label = row[0].strip()
        check = checks.get(label)
        if check is None:
            continue
        _, (lo, hi) = check
        for i, val in enumerate(row[1:]):
            val = val.strip()
            if val == "–":
                continue
            num_match = re.search(r'-?\d+(\.\d+)?', val)
            if not num_match:
                continue
            werte = _relativ_werte(label, val, lang)  # #2799 S7b2d2: absoluter Wert zaehlt
            num = float(werte[1]) if werte else float(num_match.group(0))
            if not (lo <= num <= hi):
                errors.append(
                    f"PLAUSIBILITÄT: '{label}' Ort {i+1} Wert '{val}' liegt "
                    f"ausserhalb des plausiblen Wertebereichs [{lo}, {hi}]"
                )

    return errors


def validate_format(body: str, *, lang: str = "de", einfach: "list | None" = None) -> List[str]:
    """v2 (Issue #1108): Format-Check der Uebersichtstabellen-Metrikzeilen
    (z. B. 'N°C', 'N km/h') statt der alten englischen Zeilen-Labels
    (Wind/Gusts, Sunny Hours). "–" (NO_VALUE, #1670) bleibt als Fehlwert-Fallback zulaessig.
    Issue #1404: deckte 24 numerische Zeilen ab (vorher 5); Issue #1420:
    deckt 46 ab (Alt+Neu-Uebergangs-Union, s.
    `fix_1420_validator_uebersichtslabels.md`); die 5 nicht-numerischen
    bleiben ausdruecklich unbewertet.

    Issue #3047 N4: ``einfach`` (nur mit ``--konfig``) nennt die Zeilen, die
    laut ``channel_layouts.email`` Einfach zeigen (Ampelpunkt/Wort statt
    Zahl) -- dort ist ein fehlendes Zahlformat kein FORMAT-Fehler."""
    errors = []
    rows = extract_table_rows(body, lang)
    checks = overview_metric_checks(lang)

    for row in rows[1:]:
        if not row:
            continue
        label = row[0].strip()
        check = checks.get(label)
        if check is None or label in (einfach or ()):
            continue
        pattern, _ = check
        for i, val in enumerate(row[1:]):
            val = val.strip()
            if val == "–":
                continue
            if not pattern.match(val) and not _relativ_zelle(label, val, lang):
                errors.append(
                    f"FORMAT: '{label}' Ort {i+1} ist '{val}', erwartet Format "
                    f"gemaess '{label}'-Spalte (Muster: {pattern.pattern})"
                )

    return errors


def validate_hourly_table(body: str, time_start: int = 9, time_end: int = 16, *,
                          lang: str = "de", fenster: "tuple | None" = None) -> List[str]:
    """v2 (Issue #1108): Vollstaendigkeits-Check pro Ort (ueber die zugehoerige
    Stundentabelle, _find_location_hour_table) statt globaler String-Presence
    im gesamten Body -- ein fehlender Ort/eine fehlende Stunde ist damit
    eindeutig benennbar."""
    errors = []
    # Issue #1242: Die Zeit-Zelle der Ortsvergleichs-Stundentabelle traegt seit
    # #1237 (PO-Freigabe) nur noch die STUNDE ("09"), nicht mehr "09:00" -- die
    # Spalte wird dadurch schmaler, die Uhrzeit ist aus dem Kontext eindeutig.
    # Der Pruefer muss dasselbe Format erwarten, das der Renderer erzeugt, sonst
    # weist er eine korrekte Mail zurueck. Die Vollstaendigkeits-Semantik bleibt
    # unveraendert: geprueft wird weiterhin PRO ORT, ob jede erwartete Stunde
    # vorkommt (Issue #1108).
    # #3047 B-V5: mit --konfig gilt das gespeicherte Tagesfenster -- erwartet
    # sind die Kernstunden innerhalb des Fensters, eine Stunde ausserhalb ist
    # ein Fehler (ein gesetztes Fenster wird nie abgelehnt).
    im = (lambda h: True) if fenster is None else (lambda h: _soll_modul().im_fenster(h, fenster))
    expected_hours = [f"{h:02d}" for h in range(time_start, time_end + 1) if im(h)]

    # Adversary F002: Vorkommens-Index statt immer nur das erste Vorkommen.
    occurrence_counts: dict = {}
    for name in extract_locations(body, lang):
        occurrence = occurrence_counts.get(name, 0)
        occurrence_counts[name] = occurrence + 1
        table = _find_location_hour_table(body, name, occurrence, lang)
        if table is None:
            continue  # bereits von validate_structure() gemeldet
        _header, data_rows = table
        present_hours = {row[0].strip() for row in data_rows if row}
        missing = [h for h in expected_hours if h not in present_hours]
        if missing:
            errors.append(
                f"STUNDEN-TABELLE: Ort '{name}' (Vorkommen {occurrence + 1}) fehlende "
                f"Stunden: {', '.join(missing)}"
            )
        draussen = sorted(h for h in present_hours if h.isdigit() and not im(int(h)))
        if draussen:
            errors.append(
                f"STUNDEN-TABELLE: Ort '{name}' (Vorkommen {occurrence + 1}) Stunden "
                f"{', '.join(draussen)} ausserhalb des Tagesfensters {fenster[0]}–{fenster[1]}"
            )

    return errors


# --------------------------------------------------------------------------- #
# Issue #3047 (Spec §6, AC-19/AC-20): Soll aus der gespeicherten Konfiguration
# --------------------------------------------------------------------------- #
_STUNDE_RE = re.compile(r"^\s+\d{2}:\d{2}\s")


def _soll_modul():
    import _soll_aus_konfiguration  # lazy: nur mit --konfig gebraucht

    return _soll_aus_konfiguration


def _kuerzel_in_zeile(zeile: str) -> List[str]:
    """Spaltenkuerzel ``<Kuerzel> <Wert>`` einer Klartextzeile in Textfolge."""
    treffer = [(m.start(), k) for k in _soll_modul().ALLE_KUERZEL
               for m in re.finditer(r"(?<!\S)" + re.escape(k) + r" (?=\S)", zeile)]
    return [k for _pos, k in sorted(treffer)]


def _html_tabellenkoepfe(body: str, erste: str) -> List[List[str]]:
    """Kopfzeilen (ohne erste Zelle) aller Tabellen, deren erste Kopfzelle
    ``erste`` ist -- als Text (HTML-Entitaeten aufgeloest, #3047 F1)."""
    koepfe = []
    for match in _TABLE_RE.finditer(body):
        rows = _extract_rows_from_table_html(match.group(1))
        if rows and rows[0] and rows[0][0].strip() == erste:
            koepfe.append([unescape(k) for k in rows[0][1:]])
    return koepfe


def _klartext_uebersicht(text: str, lang: str, bekannte=(), werte: bool = False) -> List[Tuple[str, List]]:
    """(Ort, Zeilenbeschriftungen) der Klartext-Uebersicht in Textfolge.

    Issue #3047 N6: bei bewusst leerer Grundauswahl hat die Uebersicht keine
    Zeilen -- ein Ort steht dann allein vor einer Leerzeile. Als Ort zaehlt
    eine solche Zeile nur, wenn ``bekannte`` (die Orte der HTML-Tabelle) sie
    nennt; Ortsfehler-Bloecke tragen ``None`` statt einer Zeilenliste.
    ``werte``: Eintraege ``(Beschriftung, Wert)`` statt nur der Beschriftung
    (Darstellung Roh/Einfach, #3047 B-V3)."""
    zeilen = text.splitlines()
    start = next((i + 1 for i, z in enumerate(zeilen) if z.startswith("-" * 50)), len(zeilen))
    ende_titel = {_t("vergleich.stunden.klartext_titel", lang), _t("vergleich.ausblick.titel", lang)}
    fehler = _t("vergleich.ort.fehler", lang, fehler="").rstrip(" :")
    bloecke: List[Tuple[str, List[str]]] = []
    for i in range(start, len(zeilen)):
        zeile, folge = zeilen[i], zeilen[i + 1] if i + 1 < len(zeilen) else ""
        if zeile.strip() in ende_titel or (zeile and not zeile.startswith(" ") and (
                _STUNDE_RE.match(folge) or folge.strip() in ende_titel)):
            break
        if zeile and not zeile.startswith(" ") and (
                folge.startswith("   ") or (not folge.strip() and zeile.strip() in bekannte)):
            bloecke.append((zeile.strip(), []))
        elif zeile.startswith("   ") and bloecke and ": " in zeile and "⚠️" not in zeile:
            label = zeile.strip().split(": ", 1)[0]
            if label == fehler:
                bloecke[-1] = (bloecke[-1][0], None)
            elif bloecke[-1][1] is not None:
                bloecke[-1][1].append((label, zeile.strip().split(": ", 1)[1]) if werte else label)
    return bloecke


def _klartext_abschnitte(text: str, lang: str) -> Tuple[List[List[List[str]]], List[List[str]]]:
    """(Stundenspalten je Ort und Stundenzeile, Ausblick-Zeilen je Ort) aus dem
    Klartext-Teil. #3047 B-V4: jede Stundenzeile, nicht nur die erste;
    B-V1: Ausblick-Zeilen je Ort (ein Zustandshinweis traegt keine Zeile)."""
    zeilen = text.splitlines()
    ausblick_titel = _t("vergleich.ausblick.titel", lang)
    stunden, ausblick, im_ausblick = [], [], False
    for i, zeile in enumerate(zeilen):
        if zeile.strip() == ausblick_titel:
            im_ausblick = True
            ausblick.append([])
        elif im_ausblick and zeile and not zeile.startswith(" "):
            ausblick[-1].append(zeile)
        else:
            im_ausblick = im_ausblick and zeile.startswith(" ")
            if _STUNDE_RE.match(zeile):
                if not _STUNDE_RE.match(zeilen[i - 1]):
                    stunden.append([])
                stunden[-1].append(_kuerzel_in_zeile(zeile))
    return stunden, ausblick


_TR_RE = re.compile(r"<tr[^>]*>(.*?)</tr>", re.DOTALL)
_TD_ROH_RE = re.compile(r"<td[^>]*>(.*?)</td>", re.DOTALL)


def _html_ausblick_zellen(body: str, tag: str) -> List[list]:
    """Je Ausblick-Tabelle (erste Kopfzelle ``tag``) die Zeilen als
    [(Spalte, rohe Zelle), ...] -- roh, damit der Ampelpunkt erkennbar bleibt."""
    tabellen = []
    for match in _TABLE_RE.finditer(body):
        rows = _extract_rows_from_table_html(match.group(1))
        if not (rows and rows[0] and rows[0][0].strip() == tag):
            continue
        koepfe = [unescape(k) for k in rows[0][1:]]
        tabellen.append([list(zip(koepfe, _TD_ROH_RE.findall(r)[1:]))
                         for r in _TR_RE.findall(match.group(1)) if _TD_ROH_RE.search(r)])
    return tabellen


def _soll_darstellung_ausblick(body: str, plain_zeilen: List[str], tag: str, soll: dict) -> List[str]:
    """#3047 A3c: Roh/Einfach je Ausblick-Spalte (``outlook_metric_formats``)
    im HTML- und im Klartext-Teil -- dieselbe Mechanik wie der Trip-Validator
    (``_soll_aus_konfiguration.darstellung_meldungen``), dieselben Ausnahmen
    (Visibility/Temperatur ohne Einfach-Form, Gewitter ungeprueft, Spec AC-8)."""
    formen = (soll.get("ausblick") or {}).get("formen") or {}
    if not soll.get("ausblick_an") or not formen:
        return []
    m = _soll_modul()
    return (m.darstellung_meldungen("Ausblick", _html_ausblick_zellen(body, tag), formen, "HTML", True)
            + m.darstellung_meldungen("Ausblick", [m.ausblick_zellen(plain_zeilen)], formen,
                                      "Klartext", False))


def _klartext_ortsabschnitte(text: str, lang: str, namen) -> List[Tuple[str, bool, bool]]:
    """#3047 F006: (Ort, hat Stundenzeilen, hat Ausblick-Ueberschrift) je
    Ortsabschnitt des Klartexts in Textfolge. Ein Abschnitt beginnt mit dem
    Ortsnamen (ggf. mit Zeitzone, ``Innsbruck (CET)``), dem direkt Stunden-
    zeilen oder die Ausblick-Ueberschrift folgen, und endet an der Leerzeile."""
    zeilen = text.splitlines()
    titel = _t("vergleich.ausblick.titel", lang)
    abschnitte = []
    for i, zeile in enumerate(zeilen[:-1]):
        name = next((n for n in namen if zeile == n or (
            zeile.startswith(f"{n} (") and zeile.endswith(")"))), None)
        if name is None or not (_STUNDE_RE.match(zeilen[i + 1]) or zeilen[i + 1] == titel):
            continue
        block = []
        for folge in zeilen[i + 1:]:
            if not folge.strip():
                break
            block.append(folge)
        abschnitte.append((name, any(_STUNDE_RE.match(z) for z in block), titel in block))
    return abschnitte


def _soll_ortsabschnitte(plain: str, lang: str, soll: dict, html_orte, fehlerorte) -> List[str]:
    """#3047 F006: Anzahl und Ortszuordnung der Klartext-Ortsabschnitte gegen
    die Ortsfolge der Konfiguration; je Ort Stundenverlauf bzw. Ausblick, wenn
    laut Konfiguration an (ein einzelner fehlender Block faellt auf)."""
    if not (soll["stunden_an"] or soll["ausblick_an"]):
        return []
    abschnitte = _klartext_ortsabschnitte(plain, lang, soll["orte"] or html_orte)
    fehler = []
    if soll["orte"] is not None:
        erwartet = [n for n in soll["orte"] if n not in fehlerorte]
        diff = _soll_modul().abweichung([a[0] for a in abschnitte], erwartet)
        if diff:
            fehler.append(f"SOLL: Ortsabschnitte (Klartext): {diff}".replace("Spalte", "Ort"))
    for name, stunden, ausblick in abschnitte:
        if soll["stunden_an"] and not stunden:
            fehler.append(f"SOLL: Stundenverlauf (Klartext) fehlt bei Ort '{name}'")
        if soll["ausblick_an"] and not ausblick:
            fehler.append(f"SOLL: Ausblick (Klartext) fehlt bei Ort '{name}'")
    return fehler


def _soll_listen(was: str, koepfe: list, soll) -> List[str]:
    if soll is None:
        return []
    fehler = []
    for i, ist in enumerate(koepfe):
        diff = _soll_modul().abweichung(ist, soll)
        if diff:
            fehler.append(f"SOLL: {was} {i + 1}: {diff}")
    return fehler


def _soll_orte_folge(teil: str, ist: List[str], soll) -> List[str]:
    if soll is None:
        return []
    diff = _soll_modul().abweichung(ist, soll)
    return [f"SOLL: Ortsfolge ({teil}): {diff}".replace("Spalte", "Ort")] if diff else []


def _soll_teil(teil: str, uebersicht, orte, stunden, ausblick, soll: dict) -> List[str]:
    zeilen_soll = soll["uebersicht"]
    if zeilen_soll is not None and teil != "HTML" and soll.get("warnzeile", True):
        zeilen_soll = zeilen_soll[1:]  # Warn-Zeile ist reine HTML-Zeile (#1356)
    fehler = _soll_listen(f"Vergleichstabelle Zeilen ({teil}) Block", uebersicht, zeilen_soll)
    fehler += _soll_orte_folge(teil, orte, soll["orte"])
    if stunden and not soll["stunden_an"]:
        fehler.append(f"SOLL: Stundenverlauf ({teil}) erscheint, obwohl er laut Konfiguration aus ist")
    fehler += _soll_listen(f"Stundenverlauf ({teil}) Ort", stunden, soll["stunden"])
    if ausblick and not soll["ausblick_an"]:
        fehler.append(_ausblick_aus_meldung(teil, soll))
    elif soll["ausblick"] is not None:
        fehler += _soll_listen(f"Ausblick ({teil}) Zeile", ausblick, soll["ausblick"][
            "html" if teil == "HTML" else "klartext"])
    return fehler


_BRIEFING_WORT = {"morning": "Morgen", "evening": "Abend"}
_BRIEFINGS = ("morning", "evening")


def _briefings_text(reports) -> str:
    return " und ".join(f"{_BRIEFING_WORT.get(r, r)}-Briefing" for r in reports)


def _ausblick_aus_meldung(teil: str, soll: dict) -> str:
    """#3155 AC-12: Ausblick in einem Briefing, in dem er laut Konfiguration
    nicht steht -- nennt das Briefing der Mail und das eingestellte."""
    report, eingestellt = soll.get("report"), soll.get("ausblick_briefings")
    if report and eingestellt and report not in eingestellt:
        return (f"SOLL: Ausblick ({teil}) erscheint im {_briefings_text([report])}, laut "
                f"Konfiguration steht er nur im {_briefings_text(eingestellt)}")
    return f"SOLL: Ausblick ({teil}) erscheint, obwohl er laut Konfiguration aus ist"


def _briefing_der_mail(plain: str, lang: str, soll: dict) -> "str | None":
    """#3155: Briefing (morning/evening) einer Orte-Mail. Die Mail traegt keinen
    Briefing-Kopf; ablesbar ist es am Slot (nur ein Briefing eingeschaltet)
    bzw. am Zieltag (Morgen = Erstellungstag, Abend = Folgetag,
    ``compare_slot_scheduler``). ``None`` = nicht ablesbar (``--briefing``)."""
    from datetime import date

    versatz = soll.get("zieltag_versatz") or set()
    if len(versatz) == 1:  # nur ein Slot eingeschaltet (Werte 0/1)
        return _BRIEFINGS[min(versatz)]
    ziel = _kopfdatum(plain, _t("vergleich.kopf.datum", lang, datum="").strip())
    erstellt = _kopfdatum(plain, _t("vergleich.kopf.erstellt_zeile", lang, zeit="").strip())
    if not ziel or not erstellt:
        return None
    ist = (date.fromisoformat(ziel) - date.fromisoformat(erstellt)).days
    return _BRIEFINGS[ist] if ist in (0, 1) else None


def _soll_briefing(plain: str, lang: str, soll: dict, briefing: "str | None") -> Tuple[dict, List[str]]:
    """#3155 AC-12: Soll fuer das Briefing der Mail -- ``ausblick_an`` gilt nur,
    wenn der Ausblick in diesem Briefing eingestellt ist (eine Regel,
    ``_soll_aus_konfiguration.ausblick_briefings``)."""
    b = briefing or _briefing_der_mail(plain, lang, soll)
    eingestellt = tuple(soll.get("ausblick_briefings") or ())
    fehler = []
    if b is None and eingestellt not in ((), _BRIEFINGS):
        fehler.append("SOLL: Briefing (Morgen/Abend) nicht aus der Mail ablesbar -- der Ausblick "
                      f"steht laut Konfiguration nur im {_briefings_text(eingestellt)}; "
                      "--briefing morning|evening angeben")
    return {**soll, "report": b,
            "ausblick_an": _soll_modul().ausblick_im_briefing(soll, b)}, fehler


def _soll_ausblick_name_orte(body: str, plain: str, lang: str, soll: dict) -> List[str]:
    """#3155 AC-12 (ADR-0124 Nr. 15): der Block heisst in der Sprache der Mail
    "3-Tages-Ausblick"/"3-day outlook" (HTML-Etikett ``vergleich.ausblick.eyebrow``,
    Klartext ``vergleich.ausblick.titel``); ein frueherer Name als Blocktitel
    ist ein Fehler, ein laut Konfiguration erwarteter Ausblick braucht seinen
    Titel in beiden Teilen."""
    m = _soll_modul()
    fehler = []
    for teil, text, html, name in (
            ("HTML", body, True, _t("vergleich.ausblick.eyebrow", lang)),
            ("Klartext", plain, False, _t("vergleich.ausblick.titel", lang))):
        for alt in m.alte_ausblick_namen(text, lang, html):
            fehler.append(f"SOLL: Ausblick-Block ({teil}) heisst '{alt}' statt '{name}'")
        if soll["ausblick_an"] and not m.name_im_text(text, name, html):
            fehler.append(f"SOLL: Ausblick-Block ({teil}) fehlt (kein Titel '{name}'), laut "
                          f"Konfiguration steht er im {_briefings_text(soll.get('ausblick_briefings') or ())}")
    return fehler


def pruefe_soll(msg, soll: dict, lang: str = "de", briefing: "str | None" = None,
                ampel_werte: "dict | None" = None) -> List[str]:
    """Issue #3047 AC-19/AC-20: Zeilenfolge der Vergleichstabelle, Ortsfolge,
    Spalten des Stundenverlaufs je Ort und Ausblick-Kopf, im HTML- UND im
    Klartext-Teil, gegen das Soll aus dem gespeicherten Preset. Reihenfolge nur
    gegen die gespeicherte Konfiguration, nie gegen eine feste Folge.
    #3155 AC-12: Ausblick nur im eingestellten Briefing (``briefing`` bzw. aus
    der Mail abgelesen), Blockname "3-Tages-Ausblick"."""
    if soll.get("kontext") != "orte":
        return ["SOLL: --konfig ist keine Orts-Vergleich-Konfiguration (Trip: briefing_mail_validator.py)"]
    body = _extract_html_body(msg)
    plain = next((p.get_payload(decode=True).decode(p.get_content_charset() or "utf-8")
                  for p in msg.walk() if p.get_content_type() == "text/plain"), "")
    soll, briefing_fehler = _soll_briefing(plain, lang, soll, briefing)
    tag = _t("mail.ausblick.spalte_tag", lang)
    zeilen = extract_table_rows(body, lang)
    # #3047 F1: Namen und Beschriftungen aus dem HTML als Text vergleichen --
    # der Renderer maskiert "Col d'Izoard" zu "d&#x27;Izoard", "&" zu "&amp;";
    # das Soll (Konfiguration, Klartext) traegt die Zeichen selbst.
    html = ([[unescape(r[0]) for r in zeilen[1:] if r]] if zeilen else [],
            [unescape(n) for n in extract_locations(body, lang)],
            _html_tabellenkoepfe(body, _hour_time_label(lang)), _html_tabellenkoepfe(body, tag))
    bloecke = _klartext_uebersicht(plain, lang, set(html[1]))
    stunden_alle, ausblick_je_ort = _klartext_abschnitte(plain, lang)
    stunden = [b[0] for b in stunden_alle]
    ausblick_zeilen = [z for b in ausblick_je_ort for z in b]
    # #3047 F001: Wochentag ("Sun") vor den Werten ist keine Spalte.
    ausblick = [[k for _p, k in _soll_modul().ausblick_kuerzel(z)] for z in ausblick_zeilen]
    fehlerorte = {b[0] for b in bloecke if b[1] is None}
    fehler = briefing_fehler + _soll_ausblick_name_orte(body, plain, lang, soll)
    for name, h, p in (("Stundenverlauf", html[2], stunden), ("Ausblick", html[3], ausblick)):
        if bool(h) != bool(p):
            fehler.append(f"SOLL: {name} fehlt im {'Klartext' if h else 'HTML'}-Teil")
    if soll.get("orte_unpruefbar"):  # #3047 Punkt 4: nie still ueberspringen
        fehler.append(f"SOLL: Ortsfolge nicht prüfbar: {soll['orte_unpruefbar']}")
    if soll["orte"] is not None and soll["stunden_an"]:
        # #3047 B-V7: Ortsabschnitte sprachunabhaengig; ein fehlender Abschnitt
        # eines erwarteten Orts (ohne Ortsfehler) ist ein Fehler.
        sektionen = [unescape(m.group(2)) for m in _ortskoepfe(body, lang)]
        fehler += _soll_orte_folge("HTML-Abschnitte", sektionen,
                                   [n for n in soll["orte"] if n not in fehlerorte])
    fehler += _soll_teil("HTML", *html, soll)
    fehler += _soll_darstellung_ausblick(body, ausblick_zeilen, tag, soll)
    fehler += _soll_ausblick_zeilen(body, lang, ausblick_je_ort, len(html[1]), soll)
    fehler += _soll_darstellung_uebersicht(body, plain, lang, soll, set(html[1]))
    fehler += _soll_stundenzeilen(stunden_alle, soll)
    fehler += _soll_darstellung_stunden(body, plain, lang, soll)
    fehler += _soll_hinweis_warnungen(body, plain, lang, soll)
    fehler += _soll_zieltag(plain, lang, soll) + _soll_ampel_orte(body, lang, soll, ampel_werte)
    fehler += _soll_ampel_stunden(body, lang, soll, ampel_werte) if soll["stunden_an"] else []
    fehler += _soll_ortsabschnitte(plain, lang, soll, html[1], fehlerorte)
    nutzernamen = {*html[1], *(soll.get("orte") or []), soll.get("abo_name") or ""}
    fehler += _soll_vortag(body, plain, lang, soll)
    fehler += _soll_bereichsname(body, plain, lang, len(html[1]), nutzernamen)
    return fehler + _soll_teil("Klartext", [b[1] for b in bloecke if b[1] is not None],
                               [b[0] for b in bloecke], stunden, ausblick, soll)


#: #3122 B5 (ADR-0124 Nr. 10): alte Bereichsnamen, in keiner Sprache mehr
#: ausgeliefert ("Ortsvergleich"/"Orts-Vergleich" sind darin enthalten).
_ALTE_BEREICHSNAMEN = {"de": re.compile(r"vergleich|orts-briefing", re.IGNORECASE),
                       "en": re.compile(r"vergleich|orts-briefing|comparison", re.IGNORECASE)}
#: #3122 B5 (AC-36): Texte, die bei genau einem Ort mehrere Orte voraussetzen.
_MEHRZAHL_BEI_EINEM_ORT = {"de": re.compile(r"alle Orte|\b1 Orte\b", re.IGNORECASE),
                           "en": re.compile(r"all locations|\b1 locations\b", re.IGNORECASE)}


def _sichtbarer_text(body: str) -> str:
    """Lesbarer Text des HTML-Teils: ohne Stil-Block, Kommentare und Tags."""
    ohne = re.sub(r"<style.*?</style>|<!--.*?-->", " ", body, flags=re.S | re.I)
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", ohne)))


def _ohne_nutzernamen(text: str, namen) -> str:
    """Orts- und Abo-Namen (Nutzerdaten, z. B. "Vergleichsberg") vor dem
    Namens-Check ausblenden -- laengste zuerst (#3122 B5, F-V1)."""
    for name in sorted((n for n in namen if n), key=len, reverse=True):
        text = re.sub(rf"(?<!\w){re.escape(name)}(?!\w)", " ", text)
    return text


def _soll_vortag(body: str, plain: str, lang: str, soll: dict) -> List[str]:
    """#3342 (AC-18): Block "Vergleich zum Vortag" im HTML- UND Klartext-Teil
    genau dann, wenn ``show_yesterday_comparison`` im Soll an ist (Vorbedingung
    der Pruefung: ein Vortag-Stand liegt vor); aus = nirgends."""
    titel = _t("vergleich.vortag.orte.titel", lang).upper()
    im_html = titel in _sichtbarer_text(body).upper()
    im_text = titel in plain.upper()
    if soll.get("vortag_an"):
        return [f"VORTAG: Block '{titel}' fehlt ({teil})"
                for teil, da in (("HTML", im_html), ("Klartext", im_text)) if not da]
    return [f"VORTAG: Block '{titel}' steht in der Mail ({teil}), obwohl der Schalter aus ist"
            for teil, da in (("HTML", im_html), ("Klartext", im_text)) if da]


def _ohne_vortag_titel(text: str, lang: str) -> str:
    """Der Titel des Vortag-Blocks enthaelt "Vergleich"/"Comparison" und ist kein alter Bereichsname."""
    return re.sub(re.escape(_t("vergleich.vortag.orte.titel", lang)), " ", text, flags=re.I)


def _soll_bereichsname(body: str, plain: str, lang: str, orte: int, namen=()) -> List[str]:
    """#3122 B5 (AC-35, AC-36): Kopf "ORTE"/"LOCATIONS" in HTML und Klartext,
    kein alter Bereichsname; bei genau einem Ort Fuss "1 Ort" und kein Text, der
    mehrere Orte voraussetzt. Orts- und Abo-Namen (``namen``) zaehlen nicht.
    Die Untergrenze der Ortszahl bleibt bei #2798."""
    kopf = _t("vergleich.kopf.titel", lang)
    sichtbar = _sichtbarer_text(body)
    # Feste Texte (Kopf, Fuss) am vollen Text, Verbote ohne Nutzernamen.
    teile = (("HTML", _ohne_vortag_titel(_ohne_nutzernamen(sichtbar, namen), lang)),
             ("Klartext", _ohne_vortag_titel(_ohne_nutzernamen(plain, namen), lang)))
    erste = next((z.strip() for z in plain.splitlines() if z.strip()), "")
    fehler = [] if f"{kopf} · " in sichtbar else [f"NAME: Kopf '{kopf}' fehlt (HTML)"]
    if erste != kopf:
        fehler.append(f"NAME: Kopf '{kopf}' fehlt (Klartext), erste Zeile {erste!r}")
    muster = _ALTE_BEREICHSNAMEN["en" if lang == "en" else "de"]
    for teil, text in teile:
        treffer = sorted({m.group(0) for m in muster.finditer(text)})
        if treffer:
            fehler.append(f"NAME: alter Bereichsname ({teil}): {treffer}")
    if orte != 1:
        return fehler
    mehrzahl = _MEHRZAHL_BEI_EINEM_ORT["en" if lang == "en" else "de"]
    for teil, text in teile:
        treffer = sorted({m.group(0) for m in mehrzahl.finditer(text)})
        if treffer:
            fehler.append(f"NAME: Text setzt mehrere Orte voraus ({teil}): {treffer}")
    fuss = _tn("vergleich.fuss.abo_zeile", 1, lang, vorlage="").strip()
    if fuss not in sichtbar:
        fehler.append(f"NAME: Fuss '{fuss}' fehlt bei einem Ort (HTML)")
    return fehler


def _soll_ausblick_zeilen(body: str, lang: str, je_ort: list, orte: int, soll: dict) -> List[str]:
    """#3047 B-V1: jeder Ort traegt im HTML einen Ausblick-Abschnitt (Tabelle
    oder Zustandshinweis), jede Ausblick-Tabelle bzw. jeder Klartext-Block mit
    Zeilen drei Tageszeilen (Fenster ueber Mitternacht: zwei oder drei)."""
    if not soll.get("ausblick_an"):
        return []
    erlaubt = soll.get("ausblick_zeilen") or (3,)
    erwartet = " oder ".join(str(n) for n in erlaubt)
    fehler = []
    abschnitte = len(_ausblick_koepfe(body, lang))
    if orte and abschnitte != orte:
        fehler.append(f"SOLL: Ausblick (HTML): {abschnitte} Orts-Abschnitte statt {orte}")
    tabellen = _html_ausblick_zellen(body, _t("mail.ausblick.spalte_tag", lang))
    for teil, bloecke, was in (("HTML", tabellen, "Tabelle"), ("Klartext", je_ort, "Ort")):
        for i, zeilen in enumerate(bloecke):
            if zeilen and len(zeilen) not in erlaubt:
                fehler.append(f"SOLL: Ausblick ({teil}) {was} {i + 1}: {len(zeilen)} Tageszeilen, "
                              f"erwartet {erwartet}")
    return fehler


def _soll_hinweis_warnungen(body: str, plain: str, lang: str, soll: "dict | None" = None) -> List[str]:
    """#3047 AC-28: der Hinweis "Amtliche Warnungen aktuell nicht abrufbar"
    steht im HTML-Teil genau dann, wenn er im Klartext-Teil steht. B-L5:
    beide Schalter aus (E4) -> kein Abruf, also gar kein Hinweis."""
    html = f">{_t('mail.hinweis.warnungen_nicht_abrufbar.titel', lang)}<" in body
    text = _t("mail.hinweis.warnungen_nicht_abrufbar.text", lang) in plain
    if soll is not None and soll.get("warnungen") is False and (html or text):
        return [f"SOLL: Hinweis 'Amtliche Warnungen nicht abrufbar' ({teil}) erscheint, obwohl die "
                "amtlichen Warnungen laut Konfiguration aus sind"
                for teil, da in (("HTML", html), ("Klartext", text)) if da]
    if html == text:
        return []
    return [f"SOLL: Hinweis 'Amtliche Warnungen nicht abrufbar' fehlt im {'Klartext' if html else 'HTML'}-Teil"]


_MONATE_EN = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def _kopfdatum(plain: str, zeile: str) -> "str | None":
    """ISO-Datum der Klartext-Kopfzeile ``zeile`` (``29.10.2026`` bzw. ``29 Oct 2026``)."""
    for z in plain.splitlines()[:8]:
        if z.startswith(zeile):
            de = re.search(r"(\d{2})\.(\d{2})\.(\d{4})", z)
            en = re.search(r"(\d{1,2}) (" + "|".join(_MONATE_EN) + r") (\d{4})", z)
            if de:
                return f"{de.group(3)}-{de.group(2)}-{de.group(1)}"
            if en:
                return f"{en.group(3)}-{_MONATE_EN.index(en.group(2)) + 1:02d}-{int(en.group(1)):02d}"
    return None


def _soll_zieltag(plain: str, lang: str, soll: dict) -> List[str]:
    """#3047 B-L5: Zieltag (Klartext ``Datum:``) gegen ``Erstellt:`` -- Morgen-
    Slot derselbe Tag, Abend-Slot der Folgetag; beide an -> beides erlaubt."""
    from datetime import date, timedelta

    versatz = soll.get("zieltag_versatz") or set()
    ziel = _kopfdatum(plain, _t("vergleich.kopf.datum", lang, datum="").strip())
    erstellt = _kopfdatum(plain, _t("vergleich.kopf.erstellt_zeile", lang, zeit="").strip())
    if not versatz or not ziel or not erstellt:
        return []
    ist = (date.fromisoformat(ziel) - date.fromisoformat(erstellt)).days
    if ist in versatz:
        return []
    erwartet = " oder ".join("der Erstellungstag" if v == 0 else "der Folgetag" for v in sorted(versatz))
    return [f"SOLL: Zieltag {ziel} bei Erstellung {erstellt}, erwartet {erwartet} "
            f"(Slots laut Konfiguration; Morgen = Erstellungstag, Abend = Folgetag)"]


def _roh_wert(roh: dict, mid: str, schluessel: str, i: int):
    """Rohwert ``roh[mid][schluessel][i]`` aus ``--ampel-werte`` (``None`` = fehlt)."""
    liste = (roh.get(mid) or {}).get(schluessel) or []
    return liste[i] if 0 <= i < len(liste) else None


def _soll_ampel_orte(body: str, lang: str, soll: dict, roh: "dict | None" = None) -> List[str]:
    """#3047 B-L5, #3260 S1d2: Farbe jeder Ampel-Zelle der Vergleichstabelle
    (Zahl-Zelle wie Ampelpunkt) gegen die Ampel-Grenzen (ADR-0106); Vergleichswert
    Zahl der Zelle, sonst ``roh[mid]["uebersicht"][Ort-1]``; erste Abweichung je Zeile."""
    zeilen_soll, m, roh = soll.get("ampel_zeilen") or {}, _soll_modul(), roh or {}
    inner, fehler = _uebersicht_html(body, lang) or "", []
    for r in _TR_RE.findall(inner)[1:]:
        zellen = re.findall(r"<t[hd]([^>]*)>(.*?)</t[hd]>", r, re.DOTALL)
        label = unescape(re.sub(r"<[^>]+>", "", zellen[0][1]).strip()) if zellen else ""
        mid = zeilen_soll.get(label)
        for i, (attrs, inhalt) in enumerate(zellen[1:] if mid else [], start=1):
            diff = m.ampel_zellbefund(soll["ampel"], mid, attrs, inhalt, _roh_wert(roh, mid, "uebersicht", i - 1),
                                      stelle="orte_uebersicht")
            if diff:
                fehler.append(f"SOLL: Ampelfarbe Vergleichstabelle (HTML) '{label}' Ort {i}: {diff}")
                break
    return fehler


def pruefe_windrichtung_orte(body: str, soll_w: dict, lang: str = "de") -> List[str]:
    """Issue #3228 (AC-5): Toenung je Ort gegen die ausdruecklich erwartete
    Stufe des Solls (``send_gate_test_mails.compare_windrichtung_soll``:
    ``orte`` = Name -> [Windrichtungs-Zeile der Vergleichstabelle, Wind-Zelle
    jeder Stunde]); die Stufe wird hier nicht nachgerechnet."""
    m, fehler = _soll_modul(), []
    zeilen = [re.findall(r"<t[hd]([^>]*)>(.*?)</t[hd]>", r, re.DOTALL)
              for r in _TR_RE.findall(_uebersicht_html(body, lang) or "")]
    text = lambda z: unescape(re.sub(r"<[^>]+>", "", z).strip())  # noqa: E731
    orte = [text(i) for _a, i in zeilen[0][1:]] if zeilen else []
    wdir = next((z[1:] for z in zeilen if z and text(z[0][1]) == m._REG["wind_direction"].label(lang)), [])
    wind = m._REG["wind"].col_label
    for name, (richtung, stunden) in (soll_w.get("orte") or {}).items():
        ist = m.zellstufe(dict(zip(orte, wdir)).get(name))
        if ist != richtung:
            fehler.append(f"SOLL: Windrichtung Vergleichstabelle Ort '{name}': {ist} statt {richtung}")
        tabelle = _find_location_hour_table(body, name, lang=lang, roh=True)
        if tabelle is None:
            fehler.append(f"SOLL: Windrichtung Stundenverlauf Ort '{name}': Stundentabelle fehlt")
            continue
        kopf = [text(k) for k in re.findall(r"<th[^>]*>(.*?)</th>", tabelle, re.DOTALL)]
        reihen = [z for z in (re.findall(r"<td([^>]*)>(.*?)</td>", r, re.DOTALL)
                              for r in _TR_RE.findall(tabelle)) if z]
        # #3232: Stundenverlauf als Liste, damit die Meldung die Stunde nennt.
        ist_h = [m.zellstufe(dict(zip(kopf, z)).get(wind)) for z in reihen]
        soll_h = list(stunden) if isinstance(stunden, list) else [stunden] * len(ist_h)
        if not ist_h or ist_h != soll_h:
            abw = [f"{text(z[0][1])}: {i} statt {e}" for z, i, e in zip(reihen, ist_h, soll_h) if i != e]
            if len(ist_h) != len(soll_h) or not ist_h:
                abw.append(f"{len(ist_h)} Stunden statt {len(soll_h) or 'mind. 1'}")
            fehler.append(f"SOLL: Windrichtung Stundenverlauf Ort '{name}': Wind-Zelle "
                          + "; ".join(abw))
    return fehler


def _uebersicht_html_zellen(body: str, lang: str) -> List[list]:
    """Zeilen der Uebersichtstabelle als [(Beschriftung, rohe Zelle), ...]."""
    inner = _uebersicht_html(body, lang)
    if inner is None:
        return []
    zeilen = []
    for r in _TR_RE.findall(inner)[1:]:
        zellen = re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", r, re.DOTALL)
        if zellen:
            label = unescape(re.sub(r"<[^>]+>", "", zellen[0]).strip())
            zeilen.append([(label, z) for z in zellen[1:]])
    return zeilen


def _soll_darstellung_uebersicht(body: str, plain: str, lang: str, soll: dict, bekannte) -> List[str]:
    """#3047 B-V3: Roh/Einfach je Zeile der Vergleichstabelle (Konzept W11),
    im HTML (Ampelpunkt/Wort bzw. Zahl) und im Klartext (``Label: Wert``)."""
    formen = soll.get("uebersicht_formen") or {}
    if not formen:
        return []
    m = _soll_modul()
    klartext = [[[paar] for paar in b[1]] for b in _klartext_uebersicht(plain, lang, bekannte, werte=True)
                if b[1] is not None]
    # #2799 S7b2d2: der Hinweis „keine Höhe bekannt" einer relativen Zeile ist deren Zahl-Form
    rel, hinweis = _relativ_labels(lang), _t("geteilt.bezug.keine_hoehe", lang)
    def ohne(zeile: list, html: bool) -> list:  # noqa: E306
        return [p for p in zeile if not (p[0] in rel and m.zelltext(p[1], html) == hinweis)]
    return (m.darstellung_meldungen("Vergleichstabelle", [[ohne(z, True) for z in _uebersicht_html_zellen(body, lang)]],
                                    formen, "HTML", True)
            + m.darstellung_meldungen("Vergleichstabelle", [[ohne(z, False) for b in klartext for z in b]],
                                      formen, "Klartext", False))


def _ohne_richtung(spalte: str, zelle: str, m) -> str:
    """Wind-Zelle ohne angehaengte Himmelsrichtung: die Richtung zaehlt nicht
    gegen die Wind-Form (#3260 S1d, AC-1)."""
    if spalte != m._REG["wind"].col_label:
        return zelle
    return re.sub(r"\s+(?:" + "|".join(m.KOMPASS_RICHTUNGEN) + r")\s*$", "", zelle)


def _html_stunden_zellen(body: str, lang: str, m) -> List[list]:
    """Je Ort die Stundenzeilen als [(Spalte, rohe Zelle), ...] (ohne Zeit)."""
    tabellen, vorkommen = [], {}
    for name in extract_locations(body, lang):
        nr = vorkommen.get(name, 0)
        vorkommen[name] = nr + 1
        roh = _find_location_hour_table(body, name, nr, lang, roh=True)
        if roh is None:
            continue
        kopf = [unescape(re.sub(r"<[^>]+>", "", k)).strip()
                for k in re.findall(r"<th[^>]*>(.*?)</th>", roh, re.DOTALL)][1:]
        tabellen.append([[(k, _ohne_richtung(k, z, m)) for k, z in zip(kopf, _TD_ROH_RE.findall(r)[1:])]
                         for r in _TR_RE.findall(roh) if _TD_ROH_RE.search(r)])
    return tabellen


def _klartext_stunden_zellen(plain: str, m) -> List[list]:
    """Je Ort die Klartext-Stundenzeilen als [(Kuerzel, Wert), ...]; der Wert
    reicht bis zum naechsten Kuerzel ("Gust sehr stark", "Rain" != "Rain%")."""
    tabellen, vorher = [], False
    for zeile in plain.splitlines():
        stunde = bool(_STUNDE_RE.match(zeile))
        if stunde:
            if not vorher:
                tabellen.append([])
            tabellen[-1].append([(k, _ohne_richtung(k, w, m)) for k, w in m.ausblick_zellen([zeile])[0]])
        vorher = stunde
    return tabellen


def _soll_darstellung_stunden(body: str, plain: str, lang: str, soll: dict) -> List[str]:
    """#3260 S1d (AC-1/AC-2): genau eine Zellform je Spalte des Orte-
    Stundenverlaufs, im HTML und im Klartext (``stunden_formen``)."""
    formen = soll.get("stunden_formen") or {}
    if not soll.get("stunden_an") or not formen:
        return []
    m = _soll_modul()
    return (m.darstellung_meldungen("Stundenverlauf", _html_stunden_zellen(body, lang, m), formen,
                                    "HTML", True)
            + m.darstellung_meldungen("Stundenverlauf", _klartext_stunden_zellen(plain, m), formen,
                                      "Klartext", False))


def _html_stunden_attrs(body: str, lang: str) -> List[tuple]:
    """Je Ort (Nr ab 1 in Mail-Folge, Name) die Stundentabelle als
    (Spaltenkoepfe ohne Zeit, Zeilen aus ``(attrs, inhalt)`` je Zelle)."""
    tabellen, vorkommen = [], {}
    for nr, name in enumerate(extract_locations(body, lang), start=1):
        vorkommen[name] = vorkommen.get(name, -1) + 1
        roh = _find_location_hour_table(body, name, vorkommen[name], lang, roh=True)
        if roh is None:
            continue
        kopf = [unescape(re.sub(r"<[^>]+>", "", k)).strip()
                for k in re.findall(r"<th[^>]*>(.*?)</th>", roh, re.DOTALL)][1:]
        zeilen = [z for z in (re.findall(r"<td([^>]*)>(.*?)</td>", r, re.DOTALL)
                              for r in _TR_RE.findall(roh)) if z]
        tabellen.append((nr, unescape(name), kopf, zeilen))
    return tabellen


def _soll_ampel_stunden(body: str, lang: str, soll: dict, roh: "dict | None" = None) -> List[str]:
    """#3260 S1d2 (AC-2/AC-6): Farbe jeder Ampel-Zelle des Orte-Stundenverlaufs
    (HTML); Vergleichswert Zahl der Zelle, sonst ``roh[mid]["<Ort-Nr>"][j]``.
    Wind mit Kompass im Sektor-Modus (``wind_hebt``): Windstufe ist Untergrenze
    (Renderer hebt an, ``_sev_mit_richtung``; die genaue Stufe prueft ``--windrichtung``).
    Erste Abweichung je Ort und Spalte."""
    spalten, m, roh, fehler = soll.get("stunden_ampel") or {}, _soll_modul(), roh or {}, []
    if not spalten:
        return []
    for nr, name, kopf, zeilen in _html_stunden_attrs(body, lang):
        gemeldet = set()
        for j, zellen in enumerate(zeilen):
            stunde = re.sub(r"<[^>]+>", "", zellen[0][1]).strip()
            for spalte, (attrs, inhalt) in zip(kopf, zellen[1:]):
                if spalte not in spalten or spalte in gemeldet:
                    continue
                ohne = _ohne_richtung(spalte, inhalt, m)
                diff = m.ampel_zellbefund(soll["ampel"], spalten[spalte], attrs, ohne,
                                          _roh_wert(roh, spalten[spalte], str(nr), j),
                                          stelle="orte_stunden",
                                          untergrenze=ohne != inhalt and bool(soll.get("wind_hebt")))
                if diff:
                    gemeldet.add(spalte)
                    fehler.append(f"SOLL: Ampelfarbe Stundenverlauf (HTML) Ort {nr} '{name}' "
                                  f"{stunde}:00 '{spalte}': {diff}")
    return fehler


def _soll_stundenzeilen(stunden_alle: list, soll: dict) -> List[str]:
    """#3047 B-V4: jede Klartext-Stundenzeile (ab der zweiten; die erste prueft
    ``_soll_teil``) traegt die Spalten des Solls; erste Abweichung je Ort."""
    if not soll["stunden_an"] or soll["stunden"] is None:
        return []
    fehler = []
    for i, zeilen in enumerate(stunden_alle):
        for j, ist in enumerate(zeilen[1:], start=2):
            diff = _soll_modul().abweichung(ist, soll["stunden"])
            if diff:
                fehler.append(f"SOLL: Stundenverlauf (Klartext) Ort {i + 1} Zeile {j}: {diff}")
                break
    return fehler


def run_validation(
    min_locations: int = _MIN_ORTE_STANDARD,
    subject_contains: "str | None" = None,
    max_age_minutes: "int | None" = None,
    ignore_mail_age_reason: "str | None" = None,
    warnungen: "list | None" = None,
    lang: str = "de",
    to_contains: "str | None" = None,
    konfig: "dict | None" = None,
    briefing: "str | None" = None,
    windrichtung: "dict | None" = None,
    ampel_werte: "dict | None" = None,
) -> Tuple[bool, List[str]]:
    """Run all validations and return (success, errors).

    Issue #1408: reicht Betreffs-Filter und Altersschranke an die Mail-Auswahl
    durch. Ohne die neuen Argumente unveraendertes Verhalten (AC-4), lediglich
    mit aktiver Standard-Altersgrenze. Issue #2663: das Urteil faellt
    ``validate_message``; Warnungen landen in ``warnungen``."""
    try:
        msg = _fetch_latest_message(
            subject_contains=subject_contains,
            max_age_minutes=max_age_minutes,
            ignore_mail_age_reason=ignore_mail_age_reason,
            lang=lang,
            to_contains=to_contains,
        )
    except Exception as e:
        return False, [f"FEHLER: E-Mail konnte nicht geladen werden: {e}"]

    return validate_message(msg, min_locations=min_locations, warnungen=warnungen, konfig=konfig,
                            briefing=briefing, windrichtung=windrichtung, ampel_werte=ampel_werte)


# Issue #2663: Schluessel, an denen die Sprache des Inhalts erkennbar ist.
_LANG_MARKER_KEYS = ["vergleich.zeile.amtliche_warnungen", "vergleich.stunden.zeit"]


def validate_message(
    msg, min_locations: int = _MIN_ORTE_STANDARD, warnungen: "list | None" = None,
    konfig: "dict | None" = None, briefing: "str | None" = None,
    windrichtung: "dict | None" = None, ampel_werte: "dict | None" = None,
) -> Tuple[bool, List[str]]:
    """Alle Pruefungen einer geparsten Compare-Mail in der Sprache ihres Kopfes
    ``X-GZ-Lang`` (Issue #2663). Fehlt der Kopf: Fehler (Pflicht seit A2 #2681).
    ``briefing`` (#3155, ``--briefing``): Morgen/Abend der Mail, sonst aus
    Slot bzw. Zieltag abgelesen; wirkt nur mit ``konfig``. ``windrichtung``
    (#3228, ``--windrichtung``): Soll der Windrichtungs-Toenung je Ort.
    ``ampel_werte`` (#3260 S1d2, ``--ampel-werte``): Rohwerte fuer Ampelpunkte ohne Zahl."""
    import _mail_lang  # lazy: Validator bleibt ohne Hilfsmodul ladbar (Log-Tests)

    try:
        lang, hinweise = _mail_lang.mail_lang(msg)
    except ValueError as exc:
        return False, [f"SPRACHE: {exc}"]
    if warnungen is not None:
        warnungen.extend(hinweise)

    soll = None if konfig is None else _soll_modul().soll_aus_daten(konfig, lang)
    # Issue #3059: Format gegen Soll (``display_config.email_format``); eine
    # Kompakt-Mail laeuft durch den Kompakt-Zweig statt der HTML-Pruefungen.
    format_fehler = _soll_format(msg, soll)
    if _ist_format(msg) == "compact":
        fehler = format_fehler + validate_compact(msg, soll)
        return len(fehler) == 0, fehler

    body = _extract_html_body(msg)
    # Fehlender Header (Alt-Mails vor diesem Feature) oder Wert != "false"
    # => True (bisheriges strenges Verhalten bleibt der sichere Default).
    hourly_enabled = msg.get("X-GZ-Compare-Hourly-Enabled") != "false"

    all_errors = []
    widerspruch = _mail_lang.widerspruch(body, lang, _LANG_MARKER_KEYS)
    if widerspruch:
        all_errors.append(widerspruch)

    # Run all validators
    all_errors.extend(validate_structure(body, hourly_enabled=hourly_enabled, lang=lang))
    all_errors.extend(validate_location_count(body, min_locations, lang=lang))
    all_errors.extend(validate_plausibility(body, lang=lang))
    all_errors.extend(validate_format(body, lang=lang, einfach=(soll or {}).get("uebersicht_einfach")))
    fenster = (soll or {}).get("tagesfenster") if (soll or {}).get("kontext") == "orte" else None
    all_errors.extend(validate_hourly_table(body, lang=lang, fenster=fenster))
    if windrichtung is not None:  # Issue #3228: nur mit --windrichtung
        all_errors.extend(pruefe_windrichtung_orte(body, windrichtung, lang))
    if soll is not None:  # Issue #3047: nur mit --konfig, sonst unveraendert
        all_errors.extend(pruefe_soll(msg, soll, lang, briefing, ampel_werte))
    bezug_fehler, bezug_hinweise = pruefe_bezug_orte(body, lang, soll)  # #2799 S7b2d2
    all_errors.extend(bezug_fehler)
    if warnungen is not None:
        warnungen.extend(bezug_hinweise)
    all_errors = format_fehler + all_errors

    return len(all_errors) == 0, all_errors


# --------------------------------------------------------------------------- #
# Issue #3059: Kompakt-Mail der Orte (ein text/plain-Teil, ASCII, < 2 KB)
# Vorlage: briefing_mail_validator.py ``_validate_compact``.
# --------------------------------------------------------------------------- #
_COMPACT_MAX_BYTES = 2048
_COMPACT_STUNDE_RE = re.compile(r"^\s*\d{1,2}:\d{2}\b")
_COMPACT_HINWEIS_RE = re.compile(r"^\+(\d+)\s")


def _ist_format(msg) -> str:
    """Ist-Format der Mail: Kopf ``X-GZ-Format``; fehlt er (Bestand der
    ausfuehrlichen Orte-Mail), gilt ``"full"``."""
    return (msg.get("X-GZ-Format") or "full").strip()


def _soll_format(msg, soll: "dict | None") -> List[str]:
    """Format gegen das Soll aus ``--konfig`` (Wortlaut wie Trip)."""
    if soll is None or soll.get("kontext") != "orte":
        return []
    ist, erwartet = _ist_format(msg), soll.get("email_format", "full")
    if ist != erwartet:
        return [f"SOLL: Format '{ist}' statt '{erwartet}' (email_format)"]
    return []


def _compact_text(msg) -> str:
    roh = msg.get_payload(decode=True) or b""
    try:
        return roh.decode(msg.get_content_charset() or "us-ascii")
    except (LookupError, UnicodeDecodeError):
        return roh.decode("utf-8", errors="replace")


def validate_compact(msg, soll: "dict | None" = None) -> List[str]:
    """Kompakt-Zweig: genau ein Teil ``text/plain``, reines ASCII (7bit oder
    quoted-printable), unter 2 KB, keine Stundentabelle; mit ``--konfig`` je
    Ort genau eine Ortszeile (beginnt mit dem ASCII-gefalteten Namen) in der
    Ortsfolge der Konfiguration. Ein Kuerzungs-Hinweis ``+N ...`` erlaubt das
    Fehlen der letzten N Orte. Kopf- und Fusszeilen-Wortlaut prueft der Zweig
    nicht (Renderer-Sache)."""
    if msg.is_multipart() or msg.get_content_type() != "text/plain":
        return [f"COMPACT: erwartet genau einen Teil text/plain (kein multipart), ist "
                f"'{msg.get_content_type()}' multipart={msg.is_multipart()}"]
    fehler: List[str] = []
    text = _compact_text(msg)
    cte = (msg.get("Content-Transfer-Encoding") or "").strip().lower()
    if not text.isascii():
        fehler.append("COMPACT: Text ist nicht reines ASCII (7bit-Verletzung)")
    elif cte and cte not in ("7bit", "quoted-printable"):
        fehler.append(f"COMPACT: Content-Transfer-Encoding '{cte}', erwartet 7bit")
    groesse = len(text.encode("utf-8"))
    if groesse >= _COMPACT_MAX_BYTES:
        fehler.append(f"COMPACT: Text {groesse} Byte >= Grenze {_COMPACT_MAX_BYTES} Byte (zu gross)")
    if len([z for z in text.splitlines() if _COMPACT_STUNDE_RE.match(z)]) >= 2:
        fehler.append("COMPACT: enthaelt eine Stundentabelle (>= 2 Zeilen mit HH:MM) -- verboten")
    if soll is not None and soll.get("kontext") == "orte":
        if soll.get("orte_unpruefbar"):
            fehler.append(f"COMPACT: Ortsfolge nicht pruefbar: {soll['orte_unpruefbar']}")
        elif soll.get("orte") is not None:
            fehler += _compact_ortszeilen(text, list(soll["orte"]))
    return fehler


def _compact_ortszeilen(text: str, orte: List[str]) -> List[str]:
    """Je erwartetem Ort genau eine Ortszeile, Folge wie ``location_ids``."""
    zeilen = text.splitlines()
    hinweise = [int(m.group(1)) for z in zeilen if (m := _COMPACT_HINWEIS_RE.match(z.strip()))]
    weggelassen = hinweise[-1] if hinweise else 0
    if weggelassen > len(orte):
        return [f"COMPACT: Hinweis nennt {weggelassen} nicht gezeigte Orte, konfiguriert sind {len(orte)}"]
    erwartet = orte[:len(orte) - weggelassen]
    fehler: List[str] = []
    stellen: List[Tuple[int, str]] = []
    for name in dict.fromkeys(erwartet):
        gefaltet = _soll_modul()._falten(name)
        treffer = [i for i, z in enumerate(zeilen)
                   if z.startswith(gefaltet) and not z[len(gefaltet):len(gefaltet) + 1].isalnum()]
        if not treffer:
            fehler.append(f"COMPACT: Ortszeile fuer '{name}' fehlt")
        elif len(treffer) > len([n for n in erwartet if n == name]):
            fehler.append(f"COMPACT: Ort '{name}' steht {len(treffer)}-mal (erwartet genau eine Ortszeile)")
        else:
            stellen.append((treffer[0], name))
    for name in orte[len(erwartet):]:
        gefaltet = _soll_modul()._falten(name)
        if any(z.startswith(gefaltet) and not z[len(gefaltet):len(gefaltet) + 1].isalnum() for z in zeilen):
            fehler.append(f"COMPACT: Ort '{name}' steht trotz Kuerzungs-Hinweis in der Mail")
    folge = [n for _i, n in sorted(stellen)]
    if not fehler and folge != [n for n in dict.fromkeys(erwartet)]:
        fehler.append(f"COMPACT: Ortsfolge {folge} statt {list(dict.fromkeys(erwartet))}")
    return fehler


def _min_orte(gesetzt: "int | None", konfig: "dict | None") -> int:
    """#3047 F008a: Mindest-Ortszahl. Ausdruecklich gesetztes ``--min-locations``
    hat Vorrang; mit ``--konfig`` die Orte der Konfiguration -- eine Kennung
    ohne Ortsdatei (geloeschter Ort) faellt wie im Versand heraus
    (``order_locations_by_ids``); ohne aufloesbare Namen hoechstens die Zahl der
    Kennungen. Sonst der Standard 1 (#3588)."""
    if gesetzt is not None:
        return gesetzt
    if konfig is None:
        return _MIN_ORTE_STANDARD
    soll = _soll_modul().soll_aus_daten(konfig)
    if soll.get("kontext") != "orte":
        return _MIN_ORTE_STANDARD
    if soll["orte"] is not None:
        return len(soll["orte"])
    preset = konfig["preset"] if isinstance(konfig.get("preset"), dict) else konfig
    return min(3, len([i for i in preset.get("location_ids") or [] if isinstance(i, str)]))


def _ampel_werte_aus_cli(text: "str | None", konfig: "dict | None") -> "dict | None":
    """#3260 S1d2 (AC-4): ``--ampel-werte`` frueh pruefen -- Exit 2 bei
    ungueltiger Angabe oder ohne ``--konfig`` (ohne Soll wirkungslos, nie still)."""
    if text is None:
        return None
    if konfig is None:
        print("FEHLER: --ampel-werte nur zusammen mit --konfig")
        sys.exit(2)
    m = _soll_modul()
    preset = konfig["preset"] if isinstance(konfig.get("preset"), dict) else konfig
    orte = len([i for i in preset.get("location_ids") or [] if isinstance(i, str)])
    try:
        return m.ampel_werte_parsen(text, tuple(sorted(m._ORTE_AMPEL)), zusatz=("uebersicht",),
                                    name="Ort", bereich=range(1, orte + 1))
    except ValueError as exc:
        print(f"FEHLER: --ampel-werte ungueltig: {exc}")
        sys.exit(2)


def main():
    parser = argparse.ArgumentParser(description="E-Mail Spec v4.0 Validator")
    parser.add_argument(
        "--min-locations",
        type=int,
        default=None,
        help="Mindestanzahl erwarteter Locations (default: 1; mit --konfig die "
             "Ortszahl der Konfiguration, #3047 F008a)"
    )
    # Issue #1242: Die Projekt-Konvention (CLAUDE.md, "Mail-Validatoren &
    # Renderer-Gate") verlangt den Aufruf JEDES Mail-Validators mit
    # --mail-type. Die beiden anderen Validatoren kennen das Flag; dieser
    # brach bislang mit Exit 2 ab. Ein falscher Typ wird laut abgelehnt statt
    # still durchgewunken -- ein Validator, der den falschen Mail-Pfad prueft,
    # ist strukturell nie bestehbar und erodiert das Gate.
    parser.add_argument(
        "--mail-type",
        default="compare",
        help="Erwarteter Mail-Typ (nur 'compare' -- dies ist der "
             "Ortsvergleichs-Validator)",
    )
    # Issue #1408: Betreffs-Filter (Vorbild briefing_mail_validator.py, #780)
    # und Altersschranke. Beide optional -- die dokumentierten Aufrufe ohne
    # Argumente bleiben unveraendert lauffaehig (AC-4).
    parser.add_argument(
        "--subject-contains",
        default=None,
        help="Nur eine Mail pruefen, deren Betreff dieses Fragment enthaelt "
             "(waehlt die EIGENE Mail auch dann, wenn eine juengere fremde "
             "Compare-Mail daneben liegt)",
    )
    parser.add_argument(
        "--max-age-minutes",
        type=int,
        default=_DEFAULT_MAX_AGE_MINUTES,
        help=f"Hoechstalter der geprueften Mail in Minuten "
             f"(default: {_DEFAULT_MAX_AGE_MINUTES})",
    )
    parser.add_argument(
        "--ignore-mail-age",
        metavar="GRUND",
        default=None,
        help="Altersschranke bewusst abschalten -- verlangt eine nicht-leere "
             "Begruendung, die im Validator-Log landet",
    )
    parser.add_argument(
        "--eml",
        metavar="PFAD",
        default=None,
        help="Mail aus dieser .eml-Datei pruefen statt per IMAP (#2663)",
    )
    parser.add_argument(
        "--konfig",
        metavar="PFAD",
        default=None,
        help="Gespeichertes Preset-JSON des Nutzers (oder Huelle {preset, orte}): "
             "Zeilen-, Spalten- und Ortsfolge muessen ihm entsprechen (#3047)",
    )
    parser.add_argument(
        "--orte",
        metavar="PFAD",
        default=None,
        help="Ortsnamen zur --konfig: Orts-Verzeichnis des Nutzers "
             "(data/users/<id>/locations), JSON von /api/locations oder "
             "{\"<id>\": \"<Name>\"}. Ohne Namen ist die Ortsfolge nicht pruefbar "
             "und der Lauf scheitert (#3047)",
    )
    parser.add_argument(
        "--briefing",
        choices=("morning", "evening"),
        default=None,
        help="Briefing der Mail zur --konfig (#3155): der Ausblick muss genau dann "
             "stehen, wenn er in diesem Briefing eingestellt ist. Ohne Angabe aus "
             "Slot bzw. Zieltag abgelesen (Morgen = Erstellungstag, Abend = Folgetag)",
    )
    parser.add_argument(
        "--windrichtung",
        metavar="JSON",
        default=None,
        help="Soll der Windrichtungs-Toenung je Ort (Ausgabe 'Soll Windrichtung' "
             "von scripts/send_gate_test_mails.py, #3228)",
    )
    parser.add_argument(
        "--ampel-werte",
        metavar="JSON",
        default=None,
        help="Rohwerte zur --konfig fuer Ampelpunkte ohne Zahl (#3260 S1d2): "
             "{\"<Groesse>\": {\"uebersicht\": [Wert je Ort], \"<Ort-Nr>\": [Wert je Stundenzeile]}}",
    )
    _e2e_paths.sprach_argumente(parser)
    args = parser.parse_args()

    # Fail-fast, analog `qa_gate.py --no-visual "<Grund>"`: der Schutz laesst
    # sich nicht versehentlich (und nicht wortlos) abschalten.
    if args.ignore_mail_age is not None and not args.ignore_mail_age.strip():
        print(
            "FEHLER: --ignore-mail-age verlangt eine nicht-leere Begruendung "
            '(z.B. --ignore-mail-age "Altfall, Mail bewusst manuell geprueft"). '
            "Ohne Grund bleibt die Altersschranke aktiv."
        )
        sys.exit(2)

    # Adversary F001: dieselbe Grenze wie in _check_selection_arguments, hier
    # nur fuer eine freundliche Meldung statt eines Traceback-Umwegs. Die
    # verbindliche Pruefung sitzt in der Funktion.
    if args.max_age_minutes > _MAX_AGE_CEILING_MINUTES:
        print(
            f"FEHLER: --max-age-minutes={args.max_age_minutes} ueberschreitet das "
            f"Maximum von {_MAX_AGE_CEILING_MINUTES} Minuten (24 Stunden). Eine "
            f"beliebig grosse Grenze waere eine stille Abschaltung der "
            f"Altersschranke ohne Begruendung -- {_IGNORE_AGE_HINT}."
        )
        sys.exit(2)

    if args.mail_type != "compare":
        print(
            f"FEHLER: --mail-type={args.mail_type!r} -- dies ist der "
            "Ortsvergleichs-Validator (X-GZ-Mail-Type: compare). Fuer "
            "Trip-Briefings: briefing_mail_validator.py, fuer amtliche "
            "Warnungen: official_alert_mail_validator.py."
        )
        sys.exit(2)

    print("=" * 70)
    print("E-MAIL SPEC v4.0 COMPLIANCE VALIDATOR")
    print("=" * 70)
    print()

    warnungen: list = []
    konfig = None
    if args.konfig:  # Issue #3047: Soll aus der gespeicherten Konfiguration
        try:
            konfig = json.loads(Path(args.konfig).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            print(f"FEHLER: --konfig {args.konfig!r} nicht lesbar: {exc}")
            sys.exit(2)
    if args.briefing and konfig is None:  # #3155: ohne Soll wirkungslos, nie still
        print("FEHLER: --briefing nur zusammen mit --konfig")
        sys.exit(2)
    if args.orte:  # #3047 Punkt 4: Ortsnamen zum rohen Preset
        if konfig is None:
            print("FEHLER: --orte nur zusammen mit --konfig")
            sys.exit(2)
        try:
            namen = _soll_modul().lade_ortsnamen(args.orte)
            hoehen = _soll_modul().lade_ortshoehen(args.orte)  # #2799 S7b2d2
        except (OSError, ValueError) as exc:
            print(f"FEHLER: --orte {args.orte!r} nicht lesbar: {exc}")
            sys.exit(2)
    try:  # #3218 AC-11: Huelle ``orte`` als Liste -> Exit 2 statt Traceback
        if konfig is not None:  # Huellen-Pruefung immer, auch mit --min-locations/--orte
            _soll_modul().soll_aus_daten(konfig)
        if args.orte:  # Zusammenfuehren mit --orte erst nach der Huellen-Pruefung
            preset = konfig["preset"] if isinstance(konfig.get("preset"), dict) else konfig
            konfig_hoehen = konfig.get("ortshoehen") if preset is not konfig else None
            konfig = {"preset": preset, "orte": {**(konfig.get("orte") or {}), **namen}}
            if hoehen or konfig_hoehen:  # ohne jede Hoehe: Bezug "nicht prüfbar"
                konfig["ortshoehen"] = {**(konfig_hoehen or {}), **hoehen}
        args.min_locations = _min_orte(args.min_locations, konfig)
    except ValueError as exc:
        print(f"FEHLER: --konfig {args.konfig!r}: {exc}")
        sys.exit(2)
    windrichtung = None
    if args.windrichtung is not None:  # #3232 AC-5: frueh pruefen, Exit 2 statt Exit 1
        try:
            windrichtung = _soll_modul().windrichtung_soll_parsen(args.windrichtung, "orte")
        except ValueError as exc:
            print(f"FEHLER: --windrichtung ungueltig: {exc}")
            sys.exit(2)
    ampel_werte = _ampel_werte_aus_cli(args.ampel_werte, konfig)
    try:  # #2816: leeres Fragment auch im --eml-Zweig Exit 2 statt Traceback
        _e2e_paths.betreff_fragment_pruefen(args.subject_contains)
    except ValueError as exc:
        print(f"FEHLER: --subject-contains: {exc}")
        sys.exit(2)
    if args.eml:
        # Issue #2663: Mail aus Datei statt IMAP (Fixtures ohne Netz pruefbar).
        try:
            msg = email.message_from_bytes(Path(args.eml).read_bytes())
        except OSError as exc:
            print(f"FEHLER: --eml {args.eml!r} nicht lesbar: {exc}")
            sys.exit(2)
        success, errors = validate_message(msg, args.min_locations, warnungen=warnungen,
                                           konfig=konfig, briefing=args.briefing,
                                           windrichtung=windrichtung, ampel_werte=ampel_werte)
        # #2681/#2816: --lang/--to-contains/--subject-contains gelten auch fuer die Datei.
        auswahl = _e2e_paths.eml_auswahl_fehler(msg, args.lang, args.to_contains,
                                                   args.subject_contains)
        success, errors = success and not auswahl, auswahl + errors
    else:
        success, errors = run_validation(
            args.min_locations,
            subject_contains=args.subject_contains,
            max_age_minutes=args.max_age_minutes,
            ignore_mail_age_reason=args.ignore_mail_age,
            warnungen=warnungen,
            lang=args.lang or "de",
            to_contains=args.to_contains,
            konfig=konfig,
            briefing=args.briefing,
            windrichtung=windrichtung,
            ampel_werte=ampel_werte,
        )
    for hinweis in warnungen:
        print(f"WARNUNG: {hinweis}", file=sys.stderr)

    # Issue #465 (B2): Strukturiertes Log VOR sys.exit() schreiben (fail-soft).
    # Issue #1408 (AC-5): Zustand der Altersschranke immer mitschreiben.
    _write_validation_log(
        success=success,
        errors=errors,
        min_locations=args.min_locations,
        max_age_minutes=args.max_age_minutes,
        ignore_mail_age_reason=args.ignore_mail_age,
        warnings=warnungen,
        quelle="eml" if args.eml else "imap",  # #3503: Herkunft fuer das Gate
    )

    if success:
        print("✅ ALLE SPEC-ANFORDERUNGEN ERFÜLLT!")
        print()
        print("Du darfst jetzt 'E2E Test bestanden' sagen.")
        sys.exit(0)
    else:
        print("❌ SPEC-VERLETZUNGEN GEFUNDEN:")
        print()
        for error in errors:
            print(f"  • {error}")
        print()
        print("=" * 70)
        print("⛔ DU DARFST NICHT 'E2E TEST BESTANDEN' SAGEN!")
        print("   Behebe zuerst alle Fehler und führe den Validator erneut aus.")
        print("=" * 70)
        sys.exit(1)


if __name__ == "__main__":
    main()
