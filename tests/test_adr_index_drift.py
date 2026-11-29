# doc-compliance-test
"""Drift-Wächter: docs/adr/README.md-Index vs. ADR-Dateien (Issue #1343).

Der ADR-Index ist vor #1343 zweimal nachweislich gedriftet (issue_1165:
fehlende/doppelte Nummern; 2026-07: ADR-0002 in der Datei Superseded, im Index
„Akzeptiert"). Dieser Test erzwingt:

1. Jede Datei docs/adr/NNNN-*.md ist im README-Index verlinkt.
2. Der Index-Status stimmt mit der **Status:**-Zeile der Datei überein
   (Klassen-Abgleich: akzeptiert / abgelöst / vorgeschlagen / zurückgezogen).

Rot heißt IMMER: Index bzw. Datei nachziehen — nie diesen Test aufweichen.

Regel-Budget: Prüfdatum 2027-01-19 — kein nachweisbarer Fang bis dahin → Rückbau.
(verlängert 2026-10-21 (PO): Doku-Audit fand reale Drift; vorher 2026-10-20)
"""
from __future__ import annotations

import re

import pytest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ADR_DIR = REPO / "docs" / "adr"
README = ADR_DIR / "README.md"


def _status_class(status_text: str) -> str:
    # Nur der Status-Präfix zählt — Zusätze nach "—" oder "(" (z. B.
    # "Akzeptiert — präzisiert durch ADR-0015") dürfen nicht umklassifizieren.
    t = re.split(r"[—(]", status_text, maxsplit=1)[0].lower()
    if "abgelöst" in t or "superseded" in t or "abgeloest" in t:
        return "abgelöst"
    if "zurückgezogen" in t or "zurueckgezogen" in t:
        return "zurückgezogen"
    if "vorgeschlagen" in t:
        return "vorgeschlagen"
    if "akzeptiert" in t:
        return "akzeptiert"
    return f"unbekannt({status_text[:40]})"


def _adr_files() -> list[Path]:
    return sorted(p for p in ADR_DIR.glob("[0-9][0-9][0-9][0-9]-*.md"))


def test_every_adr_file_is_in_index():
    index = README.read_text(encoding="utf-8")
    missing = [p.name for p in _adr_files() if f"({p.name})" not in index]
    assert not missing, f"ADR-Dateien ohne Index-Zeile in docs/adr/README.md: {missing}"


def test_index_status_matches_file_status():
    index = README.read_text(encoding="utf-8")
    mismatches = []
    for p in _adr_files():
        m_file = re.search(r"\*\*Status:\*\*\s*(.+)", p.read_text(encoding="utf-8"))
        if not m_file:
            mismatches.append(f"{p.name}: keine **Status:**-Zeile in der Datei")
            continue
        m_index = re.search(
            r"\(" + re.escape(p.name) + r"\)[^|]*\|[^|]*\|\s*([^|\n]+)", index
        )
        if not m_index:
            continue  # von test_every_adr_file_is_in_index gemeldet
        file_cls = _status_class(m_file.group(1))
        index_cls = _status_class(m_index.group(1))
        if file_cls != index_cls:
            mismatches.append(f"{p.name}: Datei={file_cls!r} vs. Index={index_cls!r}")
    assert not mismatches, (
        "Status-Drift zwischen ADR-Dateien und docs/adr/README.md-Index:\n  "
        + "\n  ".join(mismatches)
    )


def test_adr_0092_supersede_note_index_and_file_consistent():
    # doc-compliance-test
    """#2521 S2 / AC-18: Die #198-Regel „Testmail nie über Resend" ist durch
    ADR-0092 abgelöst — der Vermerk in der fix_1412-Spec, die Indexzeile und
    die ADR-Datei müssen zusammenpassen."""
    name = "0092-nutzer-testmail-an-bestaetigte-profiladresse.md"
    spec = REPO / "docs" / "specs" / "modules" / "fix_1412_s4a_empfaengervertrag_telegram.md"
    assert "abgelöst durch #2521 S2 / ADR-0092" in spec.read_text(encoding="utf-8"), (
        "fix_1412-Spec: Vermerk „abgelöst durch #2521 S2 / ADR-0092“ fehlt"
    )

    index_lines = [
        ln for ln in README.read_text(encoding="utf-8").splitlines()
        if ln.startswith("| [0092]") and name in ln
    ]
    assert index_lines, f"docs/adr/README.md: keine Indexzeile „| [0092]…“ mit Verweis auf {name}"

    adr = ADR_DIR / name
    assert adr.is_file(), f"{name} fehlt"
    h1 = next((ln for ln in adr.read_text(encoding="utf-8").splitlines() if ln.startswith("# ")), "")
    assert h1.startswith("# ADR-0092"), f"H1 von {name} beginnt nicht mit „# ADR-0092“: {h1!r}"


# --- Folgepflicht-Wächter (#1579 Stufe 3) ------------------------------------
# Erweiterung dieses Tests statt neuem Gate (Regel-Budget wie oben). Jede
# Folgepflicht eines ADR nennt entweder ein Issue (#NNNN) oder trägt einen
# Stand-Vermerk: *Stand: Dauerregel …*, *Stand: erledigt …* oder
# *Stand: gegenstandslos …* (Regel: docs/adr/README.md → „Folgepflichten“).

_FOLGEPFLICHT_START = re.compile(
    r"^(\s*)(?:- \*\*Folgepflicht(?:en)?:?\*\*|(?P<kopf>#{2,6}\s+Folgepflicht|\*\*Folgepflicht(?:en)?:?\*\*\s*$))"
)
_STAND = re.compile(r"\*Stand:\s*(?:Dauerregel|erledigt|gegenstandslos|offen\b[^*]*#\d{2,})")


def _folgepflicht_bloecke(text: str) -> list[tuple[int, str]]:
    """(Zeilennummer, Blocktext) je Folgepflicht. Ein Block endet an der nächsten
    nicht eingerückten Zeile (Einrückung ≤ der des Bullets) oder an einer Überschrift."""
    lines = text.split("\n")
    out = []
    i = 0
    while i < len(lines):
        m = _FOLGEPFLICHT_START.match(lines[i])
        if not m:
            i += 1
            continue
        ind = len(m.group(1))
        is_heading = bool(m.group("kopf"))  # Überschrift/Fettzeile: Block bis zur nächsten Überschrift
        start = i
        i += 1
        while i < len(lines):
            line = lines[i]
            if line.startswith("#") or (is_heading and line.startswith("**") and i > start + 1):
                break
            if line.strip() and not is_heading and len(line) - len(line.lstrip()) <= ind:
                break
            i += 1
        out.append((start + 1, "\n".join(lines[start:i])))
    return out


def test_folgepflicht_bloecke_erkennt_bullet_und_ende():
    text = (
        "- **Folgepflichten:** Neue X müssen Y.\n"
        "  Fortsetzung #1234 nicht.\n"
        "- **Negativ:** #999 gehört nicht dazu\n"
        "Freier Absatz #77\n"
    )
    bloecke = _folgepflicht_bloecke(text)
    assert len(bloecke) == 1
    assert "#999" not in bloecke[0][1] and "#1234" in bloecke[0][1]


def test_folgepflicht_ohne_issue_und_ohne_stand_wird_erkannt():
    text = "- **Folgepflicht:** Neue Quellen tun Z.\n\n## Weiter\n"
    (_, block), = _folgepflicht_bloecke(text)
    assert not re.search(r"#\d{2,}", block) and not _STAND.search(block)
    ok = "- **Folgepflicht:** Neue Quellen tun Z.\n  *Stand: Dauerregel — kein Auftrag.*\n"
    (_, block), = _folgepflicht_bloecke(ok)
    assert _STAND.search(block)


def test_jede_folgepflicht_hat_issue_oder_stand_vermerk():
    fehlend = []
    for p in _adr_files():
        for zeile, block in _folgepflicht_bloecke(p.read_text(encoding="utf-8")):
            if re.search(r"#\d{2,}", block) or _STAND.search(block):
                continue
            fehlend.append(f"{p.name}:{zeile}")
    assert not fehlend, (
        "Folgepflichten ohne Issue-Nummer und ohne Stand-Vermerk:\n  "
        + "\n  ".join(fehlend)
        + "\n\nJe Folgepflicht: offenes Issue anlegen und #Nummer eintragen, oder "
        "„*Stand: Dauerregel|erledigt|gegenstandslos — Begründung*“ ergänzen "
        "(docs/adr/README.md → „Folgepflichten“)."
    )


@pytest.mark.parametrize(
    "text, erwartet_ok",
    [
        ("- **Folgepflicht:** A.\n  *Stand: offen — noch kein Issue.*\n", False),
        ("- **Folgepflicht:** A.\n  *Stand: offen — #3540.*\n", True),
        ("- **Folgepflicht:** A.\n  *Stand: vielleicht.*\n", False),
        ("- **Folgepflicht:** A siehe #1.\n", False),
        ("- **Folgepflicht:** A siehe #12.\n", True),
        ("### Folgepflichten\n\n- A.\n\n## Weiter\n\nB #1234\n", False),
        ("**Folgepflichten**\n\n- A.\n\n**Bewusst offen**\n\n- B #1234\n", False),
        ("**Folgepflichten**\n\n- A.\n- *Stand: Dauerregel — x.*\n\n**Bewusst offen**\n", True),
    ],
)
def test_folgepflicht_regeln_je_form(text, erwartet_ok):
    bloecke = _folgepflicht_bloecke(text)
    assert len(bloecke) == 1, bloecke
    block = bloecke[0][1]
    ok = bool(re.search(r"#\d{2,}", block) or _STAND.search(block))
    assert ok is erwartet_ok, block


def test_folgepflicht_scan_deckt_alle_adr_dateien_ab():
    # Schutz gegen einen verkürzten Scan: alle ADR-Dateien mit Folgepflicht-Block zählen.
    mit_block = [p for p in _adr_files() if _folgepflicht_bloecke(p.read_text(encoding="utf-8"))]
    assert len(mit_block) >= 98, len(mit_block)
