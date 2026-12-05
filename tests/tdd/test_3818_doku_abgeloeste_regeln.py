# doc-compliance-test
"""Doku-Wächter (Issue #3818, Epic #3260 Schritt 6b): keine ADR und keine
Nachschlage-Doku beschreibt eine abgelöste Regel als gültig.

SPEC: docs/specs/modules/feat_3260_s6b_adr_dokus_nachziehen.md (AC-1 bis AC-12)
KONTEXT: docs/context/docs-3818-adr-dokus-nachziehen.md (Teil 1, Teil 2)

Bewusste Ausnahme der Test-Politik (CLAUDE.md, ``# doc-compliance-test``):
Gegenstand ist der Dokumenttext selbst, daher sind Dateiinhalt-Prüfungen hier
der Verhaltensnachweis. Kein Mock.

Prüfmuster je Doku:
  (a) der heute vorhandene abgelöste Kernsatz steht nicht mehr als gültige
      Regel da (kurze, eindeutige Teilstrings, Leerzeichen normalisiert;
      historische Erwähnungen mit „entfallen/abgelöst/früher/überholt“ bleiben
      erlaubt, wo ein Altbegriff legitim stehen darf);
  (b) ein ersetzender Beleg ist vorhanden (ADR-/Issue-Verweis oder Stichwort,
      tolerant formuliert).

Sammelwächter (Fix-Runde 1, Befund F005): die zehn seit #3277 entfernten
Altfelder stehen in den geänderten Nachschlage-Dokus nur noch in Absätzen
mit historischem Vermerk; Changelog-Abschnitte und datierte Einträge sind
Historie. Der Kaskaden-Satz in api_contract.md wird satzgenau geprüft.

AC-13 (die übrigen Doku-Wächter laufen grün) ist ein Lauf-Nachweis über
benannte Testdateien und wird nicht in dieser Datei nachgebaut (kein
pytest-in-pytest). AC-12-Teil „git diff berührt vier Dateien nicht“ ist ein
Lieferungs-Nachweis (Adversary), kein dauerhafter Dokument-Zustand; dauerhaft
geprüft wird hier der Verweis auf #3825 statt einer stillen Ausnahme.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ADR_DIR = ROOT / "docs" / "adr"
ADR_INDEX = ADR_DIR / "README.md"
REF = ROOT / "docs" / "reference"
FEAT = ROOT / "docs" / "features"

CLAUDE_MD = ROOT / "CLAUDE.md"
GATES = REF / "gates_und_ratschen.md"
API_CONTRACT = REF / "api_contract.md"
METRIC_MATRIX = REF / "metric_output_matrix.md"
RENDERER_SPEC = REF / "renderer_email_spec.md"
NAVIGATION = REF / "navigation.md"
SCOPE = FEAT / "scope.md"
GEWITTER = FEAT / "gewitter-gesamtkonzept.md"
MAIL_VALIDATORS = REF / "mail_validators.md"
I18N_GLOSSAR = REF / "i18n_glossar.md"
TELEGRAM_FORMAT = REF / "telegram_format.md"
EXTERNAL_VALIDATOR = ROOT / ".claude" / "agents" / "external-validator.md"

# Wörter, mit denen ein Altbegriff legitim als Vergangenheit stehen darf.
HISTORISCH = (
    "entfallen",
    "entfällt",
    "abgelöst",
    "früher",
    "überholt",
    "nicht mehr gelesen",
    "entfernt",
    "vormals",
    "ehemals",
)


# ---------------------------------------------------------------- Helfer


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _norm(text: str) -> str:
    """Whitespace normalisieren (harte Zeilenumbrüche in Fließtext)."""
    return " ".join(text.split())


def _adr(nummer: str) -> Path:
    treffer = sorted(ADR_DIR.glob(f"{nummer}-*.md"))
    assert len(treffer) == 1, f"ADR-{nummer}: genau eine Datei erwartet, gefunden {treffer}"
    return treffer[0]


def _status_datei(nummer: str) -> str:
    m = re.search(r"\*\*Status:\*\*\s*(.+)", _text(_adr(nummer)))
    assert m, f"ADR-{nummer}: keine **Status:**-Zeile"
    return m.group(1).strip()


def _status_index(nummer: str) -> str:
    for zeile in _text(ADR_INDEX).splitlines():
        if zeile.startswith(f"| [{nummer}]("):
            zellen = [z.strip() for z in zeile.strip().strip("|").split("|")]
            return zellen[-1]
    raise AssertionError(f"ADR-{nummer}: keine Index-Zeile in docs/adr/README.md")


def _abschnitt(text: str, start: str, ende_muster: str) -> str:
    """Text ab ``start`` bis zum ersten Treffer von ``ende_muster`` danach."""
    i = text.find(start)
    assert i >= 0, f"Abschnittsanfang nicht gefunden: {start!r}"
    rest = text[i + len(start):]
    m = re.search(ende_muster, rest, flags=re.MULTILINE)
    return start + (rest[: m.start()] if m else rest)


def _bloecke(text: str) -> list[str]:
    """Absätze, Aufzählungspunkte und Tabellenzeilen als je ein Block."""
    bloecke: list[str] = []
    aktuell: list[str] = []
    for zeile in text.splitlines():
        s = zeile.lstrip()
        neuer_block = (
            not s
            or s.startswith("- ")
            or s.startswith("|")
            or s.startswith("#")
            or re.match(r"\d+\. ", s) is not None
        )
        if neuer_block and aktuell:
            bloecke.append(" ".join(aktuell))
            aktuell = []
        if s:
            aktuell.append(s)
    if aktuell:
        bloecke.append(" ".join(aktuell))
    return bloecke


def _gueltige_erwaehnungen(text: str, begriff: str) -> list[str]:
    """Blöcke, die ``begriff`` ohne historischen Vermerk nennen."""
    return [
        b[:160]
        for b in _bloecke(text)
        if begriff in b and not any(h in b for h in HISTORISCH)
    ]


# ---------------------------------------------------------------- ADRs


def test_ac1_adr_0051_akzeptiert_mit_aktuellem_umsetzungsvermerk():
    """GIVEN ADR-0051 „Drei Zeitbegriffe“ steht heute auf „Vorgeschlagen“
    WHEN Statuszeile, Index-Zeile und Umsetzungsvermerk gelesen werden
    THEN steht in Datei und Index „Akzeptiert“, und der Vermerk nennt Trip
    (#1724/#1725), die eigene Ortszone der Orte (#1726), Fenster und Idempotenz
    (#1777) und die Bewachung durch test_output_timezone_guard.py, ohne
    „offene PO-Entscheidung“ und ohne „Compare prüft weiterhin Stundengleichheit“.
    """
    assert _status_datei("0051").startswith("Akzeptiert"), _status_datei("0051")
    assert _status_index("0051").startswith("Akzeptiert"), _status_index("0051")

    vermerk = _norm(_abschnitt(_text(_adr("0051")), "**Umsetzungsvermerk", r"^\s*$|^## "))
    assert not re.search(r"offenen? PO-Entscheidung", vermerk), vermerk[:300]
    assert "prüft weiterhin auf Stundengleichheit" not in vermerk
    for beleg in ("#1724", "#1725", "#1726", "#1777", "test_output_timezone_guard"):
        assert beleg in vermerk, f"Umsetzungsvermerk ADR-0051 nennt {beleg} nicht"


def test_ac2_adr_0107_akzeptiert_name_abgeloest_durch_0124():
    """GIVEN ADR-0107 „Orte 1..n“ steht heute auf „Vorgeschlagen — …“
    WHEN Statuszeile und Index-Zeile gelesen werden
    THEN beginnen beide mit „Akzeptiert“ und verweisen auf 0124 Nr. 10
    (Nr. 2, Name, abgelöst).
    """
    for status in (_status_datei("0107"), _status_index("0107")):
        assert status.startswith("Akzeptiert"), status
        assert re.search(r"0124\)?\]?\)?\s*Nr\.\s*10", status), status


def test_ac3_adr_0056_amendment_praemisse_durch_0095_korrigiert():
    """GIVEN ADR-0056 begründet Amendment #1987 S1 mit „auf der Hütte kommt
    nur Premium-SMS an“
    WHEN das Amendment und der Status gelesen werden
    THEN steht am Amendment ein Nachtrag mit ADR-0095 (Empfangslage
    unvorhersehbar), und Datei und Index tragen „Akzeptiert“ mit Zusatz, der
    ADR-0095 nennt.
    """
    amendment = _norm(
        _abschnitt(_text(_adr("0056")), "## Amendment 2026-08-19 (Issue #1987 S1)", r"^## ")
    )
    assert "0095" in amendment, "Amendment #1987 S1 nennt die Korrektur durch ADR-0095 nicht"

    for status in (_status_datei("0056"), _status_index("0056")):
        assert status.startswith("Akzeptiert"), status
        assert "0095" in status, f"Status-Zusatz mit ADR-0095 fehlt: {status!r}"


def test_ac4_adr_0014_nr4_trennt_kurzuebersicht_und_kurzstil():
    """GIVEN ADR-0014 Nr. 4 sagt „Kurzübersicht immer aktiv,
    `telegram_kurzform`-Schalter entfällt“
    WHEN Nr. 4 und der Status gelesen werden
    THEN trennt ein Nachtrag die immer aktive Kurzübersicht (Stil `rich`,
    ADR-0136) vom Kurzstil als Einstellung `telegram_style` (ADR-0124 Nr. 7),
    und Status in Datei und Index nennen ADR-0124.
    """
    nr4 = _norm(_abschnitt(_text(_adr("0014")), "4. **Kurzübersicht", r"^5\. "))
    for beleg in ("Kurzstil", "telegram_style", "0136"):
        assert beleg in nr4, f"ADR-0014 Nr. 4 nennt {beleg!r} nicht"
    assert re.search(r"0124\)?\]?\)?\s*Nr\.\s*7", nr4), "ADR-0014 Nr. 4 verweist nicht auf ADR-0124 Nr. 7"

    for status in (_status_datei("0014"), _status_index("0014")):
        assert status.startswith("Akzeptiert"), status
        assert "0124" in status, f"Status-Zusatz mit ADR-0124 fehlt: {status!r}"


def test_ac5_adr_0125_nr6_wolken_als_zahl_statt_sct():
    """GIVEN ADR-0125 Nr. 6 sagt „Roh/Einfach wirkt wie im Trip (`CT:SCT@13`)“
    WHEN Nr. 6 gelesen wird
    THEN steht die Stufen-Schreibweise `SCT@13` dort nicht mehr als gültige
    Regel (entfernt oder am Punkt selbst auf den Nachtrag #3816 verwiesen),
    und der Nachtrag nennt #3816 und „Zahl“.
    """
    text = _text(_adr("0125"))
    # Abschnitt Nr. 6 samt eingerücktem Nachtrag (endet an der Leerzeile).
    nr6 = _norm(_abschnitt(text, "6. Auswahl und Reihenfolge der Token", r"^\s*$|^## |^7\. "))
    if "SCT@13" in nr6:
        assert "3816" in nr6 or "Nachtrag" in nr6, (
            f"ADR-0125 Nr. 6 nennt `CT:SCT@13` weiter als gültig: {nr6!r}"
        )
    # Der Nachtrag muss am Punkt Nr. 6 selbst stehen, nicht nur irgendwo in der Datei.
    assert "#3816" in nr6, f"ADR-0125 Nr. 6 verweist nicht auf #3816: {nr6[:300]!r}"
    assert "als Zahl" in nr6, f"ADR-0125 Nr. 6 sagt nicht „als Zahl“: {nr6[:300]!r}"


def test_ac6_adr_index_status_folgt_den_dateien():
    """GIVEN der ADR-Index docs/adr/README.md
    WHEN die Zeilen 0014, 0051, 0056, 0107 und 0125 mit den Statuszeilen der
    Dateien verglichen werden
    THEN stimmen Status-Klasse und Ablösungs-Verweis überein.
    """
    erwartet = {
        "0014": ("Akzeptiert", "0124"),
        "0051": ("Akzeptiert", ""),
        "0056": ("Akzeptiert", "0095"),
        "0107": ("Akzeptiert", "0124"),
        "0125": ("Akzeptiert", ""),
    }
    fehler = []
    for nummer, (klasse, verweis) in erwartet.items():
        for ort, status in (("Datei", _status_datei(nummer)), ("Index", _status_index(nummer))):
            if not status.startswith(klasse) or (verweis and verweis not in status):
                fehler.append(f"ADR-{nummer} {ort}: {status[:120]!r}")
    assert not fehler, "\n".join(fehler)


# ---------------------------------------------------------------- AC-7


def test_ac7_claude_md_reiter_wetter_zustellung_und_orte_mail():
    """GIVEN CLAUDE.md nennt „Tabs Wertebereiche/Layout/Versand“ und
    „Orts-Vergleich (Vergleichstabelle)“
    WHEN die Code-Teilung und die Mail-Validatoren gelesen werden
    THEN stehen dort die Reiter Wetter und Zustellung und „Orte-Mail (Übersicht)“.
    """
    text = _norm(_text(CLAUDE_MD))
    assert "Tabs Wertebereiche/Layout/Versand" not in text
    assert "Orts-Vergleich (Vergleichstabelle)" not in text
    assert "Orte-Mail (Übersicht)" in text

    teilung = _norm(_abschnitt(_text(CLAUDE_MD), "## Trip/Ortsvergleich-Code-Teilung", r"^## "))
    assert "Wetter" in teilung and "Zustellung" in teilung, teilung[:300]


def test_ac7_gates_und_ratschen_reiter_wetter_zustellung():
    """GIVEN gates_und_ratschen.md nennt „Tab-Organismen Wertebereiche/Layout/Versand“
    WHEN die geteilten Bausteine gelesen werden
    THEN nennt der Punkt „Geteilt“ die Reiter Wetter und Zustellung.
    """
    text = _text(GATES)
    assert "Wertebereiche/Layout/Versand" not in _norm(text)
    geteilt = [b for b in _bloecke(text) if b.startswith("- **Geteilt (EIN Code")]
    assert geteilt, "Punkt „Geteilt (EIN Code …)“ fehlt"
    assert "Wetter" in geteilt[0] and "Zustellung" in geteilt[0], geteilt[0][:300]


# ---------------------------------------------------------------- AC-8


def test_ac8_api_contract_show_outlook_und_kaskade_entfallen():
    """GIVEN api_contract.md führt `show_outlook` als Feld, die Orte-Kaskade
    `channel_layouts` → `channel_active_metrics` und den Block „Soll ab #3122 …
    Bis zum Bau gilt …“
    WHEN der Vertrag gelesen wird
    THEN steht keines davon mehr als gültiger Vertrag, und `display_config.placements`
    ist beschrieben.
    """
    text = _text(API_CONTRACT)
    norm = _norm(text)
    assert not re.search(r"^\|\s*show_outlook\s*\|\s*bool", text, re.MULTILINE), (
        "show_outlook steht noch als Feld-Tabellenzeile"
    )
    assert "**`display_config.channel_layouts`** (#3039" not in norm
    assert "**`display_config.channel_active_metrics`** (#1703" not in norm
    assert "Kaskade je Kanal: `channel_layouts[kanal]`" not in norm
    assert not re.search(r"^> \*\*Soll ab #3122", text, re.MULTILINE), "„Soll ab #3122“-Block steht noch"
    assert "Bis zum Bau gilt das in diesem Dokument Beschriebene" not in norm
    assert "display_config.placements" in norm


def test_ac8_api_contract_compare_preset_altfelder_entfallen():
    """GIVEN api_contract.md definiert im ComparePreset `hourly_metrics` und
    `outlook_metric_formats` als gültige Felder
    WHEN die Feldliste gelesen wird
    THEN stehen diese Altfelder nicht mehr als Felddefinition.
    """
    text = _text(API_CONTRACT)
    assert not re.search(r"^- `hourly_metrics`: `string\[\]`", text, re.MULTILINE)
    assert not re.search(r"^- `outlook_metric_formats`: `Record", text, re.MULTILINE)
    assert not re.search(r"^- `hourly_metric_formats`: `Record", text, re.MULTILINE)


def test_ac8_api_contract_kein_winner_kein_ranking_section_18_verweist_auf_10_1():
    """GIVEN api_contract.md beschreibt `winner`, `empfaenger_count` und
    `top_ort_letzter_versand` als höchstbewerteten Ort
    WHEN der Vertrag gelesen wird
    THEN ist `top_ort_letzter_versand` der erste Ort (kein Ranking), Abschnitt 18
    antwortet nicht mehr mit `winner` und verweist auf Section 10.1.
    """
    text = _text(API_CONTRACT)
    assert "highest-ranked" not in text.lower()
    assert '"winner":"<top_location>"' not in text

    zeilen = [z for z in text.splitlines() if re.match(r"^\|\s*top_ort_letzter_versand\s*\|", z)]
    assert zeilen, "Feldzeile top_ort_letzter_versand fehlt"
    for z in zeilen:
        assert "Score" not in z, z
        assert re.search(r"erste[nr]? Ort", z), f"top_ort_letzter_versand nicht als erster Ort: {z}"

    s18 = _abschnitt(text, "## 18)", r"^## ")
    assert '"winner":' not in s18, "Abschnitt 18 antwortet noch mit winner"
    assert not re.search(r"^\|\s*winner\s*\|", s18, re.MULTILINE)
    assert "10.1" in s18, "Abschnitt 18 verweist nicht auf Section 10.1"


# ---------------------------------------------------------------- AC-9


def test_ac9_metric_output_matrix_premium_endgueltig_und_tabelle():
    """GIVEN metric_output_matrix.md nennt Premium-SMS „folgt vorerst der SMS“,
    die „Kanal-Kaskade (drei Ebenen)“ und „Soll, noch nicht gebaut“
    WHEN die Matrix gelesen wird
    THEN gilt Premium-SMS endgültig als SMS (ADR-0131), Orte-SMS als Token-Zeile
    (ADR-0125), Orte-Telegram nach ADR-0134, die Konfiguration als Tabelle in
    `placements`, und Gebautes ist nicht mehr „noch nicht gebaut“.
    """
    text = _text(METRIC_MATRIX)
    norm = _norm(text)
    assert "Folgt vorerst der SMS" not in norm
    assert "Soll, noch nicht gebaut" not in norm
    assert "Kanal-Kaskade (drei Ebenen)" not in norm
    assert "0131" in norm, "Premium-SMS ohne Verweis auf ADR-0131"

    orte = _abschnitt(text, "### 2.2", r"^### 2\.3")
    assert "_sms_metric_cell()` über" not in orte, "Orte-SMS noch als Zellbau _sms_metric_cell beschrieben"
    assert "0125" in orte or "orte_sms" in orte, "Orte-SMS nicht als Token-Zeile (ADR-0125)"
    assert "0134" in orte, "Orte-Telegram ohne Verweis auf ADR-0134"

    konfig = _abschnitt(text, "### 2.4", r"^## ")
    assert "placements" in konfig, "Konfigurationsseite nennt die Tabelle `placements` nicht"


def test_ac9_renderer_email_spec_ohne_winner_und_ohne_bis_zum_bau():
    """GIVEN renderer_email_spec.md beschreibt den Orte-Validator mit
    „Vergleichstabelle/Winner-Box“ und Blöcke „Soll ab #3122 … Bis zum Bau“
    WHEN die Spec gelesen wird
    THEN fehlen Winner-Box und „bis zum Bau“-Blöcke, und Ausblick/Stundenverlauf
    stammen aus `placements`.
    """
    text = _text(RENDERER_SPEC)
    norm = _norm(text)
    assert "Winner-Box" not in norm
    assert not re.search(r"^> \*\*Soll ab #3122", text, re.MULTILINE)
    assert "Bis zum Bau gilt das hier Beschriebene" not in norm
    assert not re.search(r"Soll ab #3122.{0,1500}bis zum Bau", norm), "Orte-Stundenverlauf-Block „bis zum Bau“ steht noch"
    assert "placements" in norm, "Ausblick/Stundenverlauf ohne Herkunft `placements`"


def test_ac9_navigation_tabelle_statt_listen_je_kanal():
    """GIVEN navigation.md nennt „Listen je Kanal“ im Reiter Wetter und
    „Zustellung ist bis S3b ein Übergangsreiter“
    WHEN die Reiter-Beschreibung gelesen wird
    THEN steht die Tabelle „Was steht wo“ statt Listen je Kanal, und der
    Übergangsreiter ist Vergangenheit.
    """
    text = _text(NAVIGATION)
    norm = _norm(text)
    assert "stehen Listen je Kanal" not in norm
    assert "ist bis S3b ein Übergangsreiter" not in norm

    # Reiter Wetter: die Tabellenzeile `wetter` nennt die Tabelle, keine Listen.
    wetter = [b for b in _bloecke(text) if b.startswith("| `wetter` |")]
    assert wetter, "Zeile des Reiters Wetter fehlt"
    assert "Was steht wo" in wetter[0], f"Reiter Wetter ohne „Was steht wo“: {wetter[0][:300]}"
    assert "Listen je Kanal" not in wetter[0], f"Reiter Wetter nennt Listen je Kanal: {wetter[0][:300]}"

    # „Listen je Kanal“ darf sonst nur noch historisch markiert vorkommen.
    gueltig = _gueltige_erwaehnungen(text, "Listen je Kanal")
    assert not gueltig, "„Listen je Kanal“ steht noch als gültig:\n" + "\n".join(gueltig)


# ---------------------------------------------------------------- AC-10


def test_ac10_mail_validators_soll_herkunft_ehrlich_mit_3825():
    """GIVEN mail_validators.md sagt, das Soll komme „nur aus der Datei und dem
    statischen Register“, und nennt Produkt-Funktionen als „bewusste Ausnahme“
    WHEN die Soll-Herkunft gelesen wird
    THEN steht die Regel (ADR-0127 Nr. 5) und der Altbestand der
    Validator-Produktimporte mit Verweis auf #3825.
    """
    norm = _norm(_text(MAIL_VALIDATORS))
    assert "nur aus der Datei und dem statischen Register" not in norm
    assert "bewusste Ausnahme vom" not in norm
    assert re.search(r"ADR-0127\)?\]?\)?\s*Nr\.\s*5", norm), "Regel ADR-0127 Nr. 5 nicht genannt"
    assert "#3825" in norm, "Altbestand ohne Verweis auf #3825"


def test_ac10_mail_validators_channel_layouts_email_ersetzt():
    """GIVEN mail_validators.md beschreibt Roh/Einfach der Vergleichstabelle
    über `channel_layouts.email`
    WHEN die Prüfregeln gelesen werden
    THEN nennt keine gültige Regel mehr `channel_layouts.email` (nur noch als
    entfallenes Altfeld), und `formats.email` der Tabelle ist die Quelle.
    """
    text = _text(MAIL_VALIDATORS)
    gueltig = _gueltige_erwaehnungen(text, "channel_layouts.email")
    assert not gueltig, "channel_layouts.email steht noch als gültige Regel:\n" + "\n".join(gueltig)
    assert "formats.email" in text


# ---------------------------------------------------------------- AC-11


def test_ac11_scope_orte_ohne_ranking_und_testversand():
    """GIVEN scope.md nennt „den besten Ort … wählen“, „Vergleichsmatrix über
    ≥2 Orte mit Idealbereichen, Winner-Logik“ und „Vorschau aller Kanäle“
    WHEN der Produktumfang gelesen wird
    THEN gelten Orte ab einem Ort ohne Ranking, und Testversand statt Vorschau.
    """
    norm = _norm(_text(SCOPE))
    assert "Winner-Logik" not in norm
    assert "über ≥2 Orte" not in norm
    assert "den besten Ort für den Tagesausflug wählen" not in norm
    assert "Vorschau aller Kanäle" not in norm
    assert "Testversand" in norm or "Test schicken" in norm
    assert re.search(r"ab einem Ort|1\s*(\.\.|…|bis)\s*n|ADR-0107", norm), "Orte 1..n nicht genannt"


def test_ac11_gewitter_gesamtkonzept_alarm_ab_statt_empfindlichkeit():
    """GIVEN gewitter-gesamtkonzept.md §7.1 beschreibt Empfindlichkeitsstufen
    (ADR-0043: entspannt/standard/sensibel) und verweist auf compare_alert.py:63-107
    WHEN §7.1 gelesen wird
    THEN beschreibt er die Ampel „Alarm ab“ (ADR-0106), ohne Stufentabelle und
    ohne den veralteten Code-Verweis.
    """
    text = _text(GEWITTER)
    kap = _abschnitt(text, "### 7.1", r"^### 7\.2")
    norm = _norm(kap)
    assert "eine **Empfindlichkeitsstufe** je Metrik (ADR-0043)" not in norm
    assert not re.search(r"^\|\s*(entspannt|sensibel)\s*\|", kap, re.MULTILINE), "Stufentabelle steht noch"
    assert "compare_alert.py:63-107" not in text
    assert "0106" in norm and "Alarm ab" in norm, "§7.1 nennt „Alarm ab“ (ADR-0106) nicht"


def test_ac11_gewitter_7_1_alarm_ab_stufen_und_delta_rest():
    """GIVEN §7.1 beschreibt den Gewitter-Alarm über die Ampel „Alarm ab“
    WHEN §7.1 gelesen wird
    THEN nennt er die Stufen Nie · Orange · Rot, dass „leicht“ allein nie einen
    Alarm auslöst, und dass auf der Δ-Logik nur `thunder_onset` als eine der
    vier Δ-Metriken bleibt.
    """
    norm = _norm(_abschnitt(_text(GEWITTER), "### 7.1", r"^### 7\.2"))
    assert re.search(r"\*{0,2}Nie\s*·\s*Orange\s*·\s*Rot\*{0,2}", norm), "§7.1: Stufen Nie · Orange · Rot fehlen"
    assert re.search(r"leicht\W{0,3}\s+allein\s+löst\s+nie\s+einen\s+Alarm\s+aus", norm), (
        "§7.1: „leicht“ allein löst nie einen Alarm aus fehlt"
    )
    assert re.search(r"`thunder_onset`, eine der vier Δ-Metriken", norm), (
        "§7.1: `thunder_onset` als eine der vier Δ-Metriken fehlt"
    )
    for metrik in ("freezing_level", "snow_line", "precipitation_heavy_onset"):
        assert f"`{metrik}`" in norm, f"§7.1: Δ-Metrik {metrik} fehlt"


def test_ac11_gewitter_7_3_nacht_schwelle_aus_empfindlichkeit():
    """GIVEN §7.3 beschreibt die Schwelle der Nacht-Gewitter-Warnung (ADR-0133 Nr. 2)
    WHEN §7.3 gelesen wird
    THEN steht die Schwelle code-wahr (`ORDINAL_LEVEL_BOUNDS`: entspannt/standard
    ab „hoch“, sensibel ab „mittel“), und dass die Ampel „Alarm ab“ dort nicht wirkt.
    """
    norm = _norm(_abschnitt(_text(GEWITTER), "### 7.3", r"^## 8"))
    assert "`ORDINAL_LEVEL_BOUNDS`" in norm, "§7.3: ORDINAL_LEVEL_BOUNDS fehlt"
    assert re.search(r"entspannt\W{1,3}\s*und\s*\W{0,2}standard\W{1,3}\s*ab\s+Stufe\s+\W{0,2}hoch", norm), (
        "§7.3: entspannt/standard ab hoch fehlt"
    )
    assert re.search(r"sensibel\W{1,3}\s*ab\s+\W{0,2}mittel", norm), "§7.3: sensibel ab mittel fehlt"
    assert re.search(r"Alarm ab\W{1,3}\s*\(7\.1\)\s*wirkt hier nicht", norm), "§7.3: „Alarm ab wirkt hier nicht“ fehlt"


def test_adr_0107_nachtrag_kein_ein_ort_zweig():
    """GIVEN ADR-0107 Nr. 2 sagte „ohne Vergleichstabelle, ab zwei Orten kommt sie dazu“
    WHEN der Nachtrag 2026-12-05 (#3818) gelesen wird
    THEN steht dort der gebaute Stand: Übersicht bei jeder Ortszahl, kein
    eigener Ein-Ort-Zweig ohne Tabelle.
    """
    text = _text(_adr("0107"))
    nachtrag = [b for b in _bloecke(text) if "Nachtrag 2026-12-05" in b]
    assert len(nachtrag) == 1, "ADR-0107: Nachtrag 2026-12-05 fehlt"
    n = _norm(nachtrag[0])
    assert re.search(r"es gibt keinen eigenen Ein-Ort-Zweig", n), f"Nachtrag ohne „kein Ein-Ort-Zweig“: {n[:300]}"
    assert re.search(r"bei \*{0,2}jeder\*{0,2} Ortszahl", n), f"Nachtrag ohne „Übersicht bei jeder Ortszahl“: {n[:300]}"
    assert "überholt" in n, "Nachtrag kennzeichnet den alten Halbsatz nicht als überholt"


def test_ac11_i18n_glossar_orte_sms_ohne_kopf_und_gebaut():
    """GIVEN i18n_glossar.md nennt „SMS-Kopf sprachfest „Orte TT.MM.:““, die
    Zeile „Orts-Briefing … Bis zum Bau im Bestand“ und „die Tabelle ist noch
    nicht gebaut“
    WHEN das Glossar gelesen wird
    THEN hat die Orte-SMS keinen Kopf (O1/O2, ADR-0125), und Gebautes ist nicht
    mehr „bis zum Bau“ / „noch nicht gebaut“.
    """
    text = _text(I18N_GLOSSAR)
    norm = _norm(text)
    assert "SMS-Kopf sprachfest „Orte TT.MM.:“" not in norm
    assert "die Tabelle ist noch nicht gebaut" not in norm
    for z in text.splitlines():
        if z.startswith("| Orts-Briefing |"):
            assert "Bis zum Bau" not in z, z
    assert "0125" in norm and "O1" in norm, "Orte-SMS ohne Kopf (O1/O2, ADR-0125) nicht genannt"


def test_ac11_telegram_format_gebaut_und_stilfeld_je_trip_und_orte():
    """GIVEN telegram_format.md führt den Block „Soll ab #3122 … Bis zum Bau“
    und das Stil-Feld nur als `report_config.telegram_style` „je Trip/Vergleich“
    WHEN das Format gelesen wird
    THEN ist der gebaute Stand beschrieben, und das Stil-Feld steht für Trip
    (`report_config.telegram_style`) und Orte (`display_config.telegram_style`).
    """
    text = _text(TELEGRAM_FORMAT)
    norm = _norm(text)
    assert not re.search(r"^> \*\*Soll ab #3122", text, re.MULTILINE)
    assert "Bis zum Bau gilt das hier Beschriebene" not in norm
    assert "je Trip/Vergleich über `report_config.telegram_style` gewählt" not in norm
    assert "report_config.telegram_style" in norm
    assert "display_config.telegram_style" in norm


def test_ac11_external_validator_detector_thresholds_nur_vier_delta_metriken():
    """GIVEN external-validator.md beschreibt `detector-thresholds` als den
    Alarm-Pfad eines Trips
    WHEN der Endpunkt-Punkt gelesen wird
    THEN steht dort, dass er nur noch die vier Δ-Metriken betrifft und der Rest
    über die Ampel (ADR-0106) läuft.

    Nur Ersatz-Prüfung: der bisherige Satz ist nicht falsch, sondern unvollständig.
    """
    text = _text(EXTERNAL_VALIDATOR)
    punkt = [b for b in _bloecke(text) if "detector-thresholds" in b]
    assert punkt, "Punkt detector-thresholds fehlt"
    block = " ".join(punkt)
    assert "0106" in block, f"detector-thresholds ohne Verweis auf ADR-0106: {block[:300]}"
    assert "Ampel" in block, f"detector-thresholds ohne Verweis auf die Ampel: {block[:300]}"
    assert re.search(r"\bvier\b", block), f"detector-thresholds nennt nicht „vier“ Δ-Metriken: {block[:300]}"
    for metrik in ("freezing_level", "snow_line", "thunder_onset", "precipitation_heavy_onset"):
        assert f"`{metrik}`" in block, f"detector-thresholds ohne Δ-Metrik {metrik}: {block[:300]}"


# ---------------------------------------------------------------- Altfelder (#3277)

# Die zehn seit #3277 entfernten Altfelder (``ALTFELDER`` in src/app/loader.py).
ALTFELDER = (
    "channel_layouts",
    "channel_layouts_per_report",
    "channel_active_metrics",
    "outlook_metrics",
    "outlook_metric_formats",
    "hourly_metrics",
    "hourly_metric_formats",
    "show_outlook",
    "multi_day_trend_reports",
    "outlook_enabled",
)
HISTORISCH_ALTFELD = HISTORISCH + ("Altfeld",)

# In dieser Scheibe geänderte Nachschlage-Dokus.
NACHSCHLAGE_DOKUS = (
    API_CONTRACT,
    METRIC_MATRIX,
    RENDERER_SPEC,
    NAVIGATION,
    TELEGRAM_FORMAT,
    MAIL_VALIDATORS,
    I18N_GLOSSAR,
    SCOPE,
    GEWITTER,
)

_CHANGELOG_KOPF = re.compile(r"^(#{1,6}) .*(Changelog|Änderungen)\s*$")
_DATUM_EINTRAG = re.compile(r"^(- |\|[^|]*\|\s*)?\*{0,2}\d{4}-\d{2}-\d{2}\b")


def _ohne_changelog(text: str) -> str:
    """Text ohne Changelog-/Änderungs-Abschnitte (dort ist alles Historie)."""
    aus: list[str] = []
    ebene = 0
    for zeile in text.splitlines():
        kopf = re.match(r"^(#{1,6}) ", zeile)
        if ebene and kopf and len(kopf.group(1)) <= ebene:
            ebene = 0
        m = _CHANGELOG_KOPF.match(zeile)
        if m:
            ebene = len(m.group(1))
        if not ebene:
            aus.append(zeile)
    return "\n".join(aus)


_SATZ_GRENZE = re.compile(r"(?<=[.!?;])\s+(?=[A-ZÄÖÜ*„(`🔴])")
# Kopfzeile „**Updated:** 2026-…; 2026-…“ ist eine Kette datierter Einträge = Historie.
_UPDATED_KOPF = re.compile(r"^\*\*(Updated|Aktualisiert)\b[^*]*:\*\*\s*\d{4}-\d{2}-\d{2}")


def _saetze(block: str) -> list[str]:
    """Sätze eines Blocks; Zitat-Marker (``>``) entfernt, Tabellenzeilen
    zerfallen zusätzlich in Zellen."""
    block = re.sub(r"(?:^|(?<=\s))>+(?=\s|$)", " ", block)
    teile = block.split("|") if block.lstrip().startswith("|") else [block]
    return [s.strip() for teil in teile for s in _SATZ_GRENZE.split(teil) if s.strip()]


def _historisch(satz: str) -> bool:
    """Satz trägt selbst einen historischen Vermerk (Groß-/Kleinschreibung egal)."""
    klein = satz.lower()
    return any(h.lower() in klein for h in HISTORISCH_ALTFELD)


def _gueltige_altfeld_erwaehnungen(text: str, feld: str) -> list[str]:
    """SÄTZE, die ``feld`` als eigenen Namen ohne eigenen historischen Vermerk nennen.

    Satz-Granularität (F011): ein Historisch-Wort im Nachbarsatz desselben
    Absatzes deckt den Satz nicht. Datierte Einträge (``- 2026-…``,
    Versionszeilen ``| 1.7 | 2026-…``) sind als ganzer Block Historie.
    """
    muster = re.compile(rf"(?<![\w]){re.escape(feld)}(?![\w])")
    return [
        s[:200]
        for b in _bloecke(_ohne_changelog(text))
        if not _DATUM_EINTRAG.match(b) and not _UPDATED_KOPF.match(b)
        for s in _saetze(b)
        if muster.search(s) and not _historisch(s)
    ]


def test_altfelder_nur_historisch_in_nachschlage_dokus():
    """GIVEN die zehn Altfelder sind seit #3277 entfernt (``ALTFELDER``)
    WHEN eine der in dieser Scheibe geänderten Nachschlage-Dokus sie nennt
    THEN steht im selben SATZ ein historischer Vermerk
    (entfallen/entfernt/abgelöst/früher/überholt/nicht mehr gelesen/Altfeld);
    Changelog-Abschnitte, datierte Einträge und die „**Updated:**“-Kette sind Historie.
    """
    fehler = []
    for doku in NACHSCHLAGE_DOKUS:
        text = _text(doku)
        for feld in ALTFELDER:
            for block in _gueltige_altfeld_erwaehnungen(text, feld):
                fehler.append(f"{doku.relative_to(ROOT)} `{feld}`: {block}")
    assert not fehler, "Altfelder stehen noch als gültig:\n" + "\n".join(fehler)


def test_api_contract_kaskade_satz_selbst_historisch():
    """GIVEN api_contract.md nennt die frühere Orte-Kaskade
    `channel_layouts` → `channel_active_metrics`
    WHEN der Satz gelesen wird, der beide Felder nennt
    THEN ist dieser Satz selbst historisch markiert (nicht nur irgendein Wort
    im selben Block).
    """
    text = _norm(_ohne_changelog(_text(API_CONTRACT)))
    saetze = re.split(r"(?<=[.!?])\s+(?=[A-ZÄÖÜ*„(])", text)
    treffer = [
        s for s in saetze
        if "channel_layouts" in s and "channel_active_metrics" in s
        and not _DATUM_EINTRAG.match(s)
    ]
    ungueltig = [s[:240] for s in treffer if not any(h in s for h in HISTORISCH_ALTFELD)]
    assert not ungueltig, "Kaskaden-Satz ohne eigenen historischen Vermerk:\n" + "\n".join(ungueltig)


# ---------------------------------------------------------------- Fix-Runde 3 (F013, F014)


def _gueltige_saetze(text: str, muster: str, extra_historisch: tuple[str, ...] = ()) -> list[str]:
    """SÄTZE (ohne Changelog/datierte Einträge), die ``muster`` (Regex) treffen
    und keinen eigenen historischen Vermerk tragen."""
    rx = re.compile(muster)
    return [
        s[:200]
        for b in _bloecke(_ohne_changelog(text))
        if not _DATUM_EINTRAG.match(b) and not _UPDATED_KOPF.match(b)
        for s in _saetze(b)
        if rx.search(s)
        and not (_historisch(s) or any(h.lower() in s.lower() for h in extra_historisch))
    ]


def test_f013_api_contract_gewitter_empfindlichkeit_abgeloest_durch_ampel():
    """GIVEN api_contract.md beschrieb, dass bei `thunder_level_max` die
    Empfindlichkeitsstufe über das erreichte Niveau wirkt
    WHEN der Absatz „Gefahrenstufen-Größe Gewitter“ gelesen wird
    THEN ist er als abgelöst durch die Profil-Ampel (ADR-0106) markiert, sagt
    „dieser Weg ist entfallen“ und nennt die drei Rest-Lesestellen
    (`_reach_min`, `_vergleich_regeln`, `has_metric_levels`); der alte Wortlaut
    steht nirgends als gültiger Satz.
    """
    text = _text(API_CONTRACT)
    absatz = [b for b in _bloecke(text) if b.startswith("**Gefahrenstufen-Größe Gewitter")]
    assert len(absatz) == 1, "Absatz „Gefahrenstufen-Größe Gewitter“ fehlt oder ist doppelt"
    a = _norm(absatz[0])
    for beleg in ("abgelöst", "ADR-0106", "dieser Weg ist entfallen",
                  "_reach_min", "_vergleich_regeln", "has_metric_levels"):
        assert beleg in a, f"Absatz Gewitter-Empfindlichkeit nennt {beleg!r} nicht: {a[:300]}"

    gueltig = _gueltige_saetze(text, r"Empfindlichkeitsstufe\s+hier\s+über\s+das\s+erreichte\s+Niveau")
    assert not gueltig, "Alter Wortlaut (Niveau-Logik) steht noch als gültig:\n" + "\n".join(gueltig)


def test_f013_vergleichstabelle_nur_als_frueherer_name():
    """GIVEN die Orte-Mail-Tabelle heißt seit ADR-0124 Nr. 10 „Übersicht“
    WHEN mail_validators.md und renderer_email_spec.md „Vergleichstabelle“ nennen
    THEN steht im selben Satz ein historischer Vermerk (früher/früheren Namen/
    Meldungstext), und „Übersicht“ kommt in beiden Dokus vor.
    """
    fehler = []
    for doku in (MAIL_VALIDATORS, RENDERER_SPEC):
        text = _text(doku)
        assert "Übersicht" in text, f"{doku.relative_to(ROOT)} nennt die „Übersicht“ nicht"
        for s in _gueltige_saetze(text, r"Vergleichstabelle", ("Meldungstext",)):
            fehler.append(f"{doku.relative_to(ROOT)}: {s}")
    assert not fehler, "„Vergleichstabelle“ steht noch als gültiger Name:\n" + "\n".join(fehler)
    assert "Orte-Übersicht" in _text(MAIL_VALIDATORS)
    assert "Orte-Übersicht" in _text(RENDERER_SPEC)


def test_f014_gewitter_7_1_empfindlichkeit_entfallen_drei_lesestellen():
    """GIVEN §7.1 ersetzt die Empfindlichkeitsstufen durch „Alarm ab“
    WHEN §7.1 gelesen wird
    THEN sagt er, dass die Empfindlichkeitsstufen als Einstellung für den
    Gewitter-Alarm entfallen sind, und dass der gespeicherte Wert noch an drei
    Stellen gelesen wird (`_reach_min`, `_vergleich_regeln`, Δ-Logik).
    """
    norm = _norm(_abschnitt(_text(GEWITTER), "### 7.1", r"^### 7\.2"))
    assert re.search(
        r"Empfindlichkeitsstufen.{0,80}sind als Einstellung für den Gewitter-Alarm entfallen", norm
    ), "§7.1: „Empfindlichkeitsstufen … sind als Einstellung für den Gewitter-Alarm entfallen“ fehlt"
    assert re.search(r"an drei Stellen gelesen", norm), "§7.1: „an drei Stellen gelesen“ fehlt"
    for stelle in ("_reach_min", "_vergleich_regeln", "has_metric_levels"):
        assert stelle in norm, f"§7.1: Lesestelle {stelle} fehlt"


# ---------------------------------------------------------------- AC-12


def test_ac12_nebenbefund_validator_importe_verweist_auf_issue_statt_ausnahme():
    """GIVEN die Validator-Produktimporte (#3825) bleiben in dieser Scheibe im Code
    WHEN mail_validators.md den Altbestand nennt
    THEN verweist sie auf #3825 und beschönigt ihn nicht als „bewusste Ausnahme“.
    """
    norm = _norm(_text(MAIL_VALIDATORS))
    assert "#3825" in norm
    assert "bewusste Ausnahme" not in norm
