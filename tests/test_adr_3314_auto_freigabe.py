"""Wächter #3314: Auto-Modus löst die Pflicht-Freigabe jeder Spec ab (ADR-0135).

KEIN Verhaltensnachweis im Produktsinn (CLAUDE.md-Ausnahme ``# doc-compliance-test``):
geprüft wird, dass die Regelstellen dieselbe Freigaberegel nennen. Vorher verlangten
ADR-0099 Punkt 1, CLAUDE.md, ``docs/reference/workflow_und_agenten.md`` und
``.claude/commands/README.md`` die PO-Freigabe jeder Spec ohne Ausnahme, obwohl der
PO am 2026-11-24 den Auto-Modus (grüne Briefing-Ampel gibt frei) eingeschaltet hat.

Regel-Budget: Prüfdatum 2027-03-03 — kein nachweisbarer Fang → Rückbau.
"""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ADR_DIR = REPO / "docs" / "adr"
CLAUDE_MD = REPO / "CLAUDE.md"
WORKFLOW_REF = REPO / "docs" / "reference" / "workflow_und_agenten.md"
COMMANDS_README = REPO / ".claude" / "commands" / "README.md"
ADR_0099 = ADR_DIR / "0099-autonomer-deploy-ohne-freigabe-halt.md"

REGELSTELLEN = [CLAUDE_MD, WORKFLOW_REF, COMMANDS_README]


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _adr_0135() -> Path:
    treffer = sorted(ADR_DIR.glob("0135-*.md"))
    assert treffer, "ADR-0135 (Auto-Modus-Freigabe) fehlt in docs/adr/"
    return treffer[0]


def _flach(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def _entscheidungspunkte(path: Path) -> dict[int, str]:
    """Nummerierte Punkte im Abschnitt ``## Entscheidung`` (Whitespace geglättet)."""
    abschnitt = re.search(
        r"^## Entscheidung\n(.*?)(?=^## |\Z)", _text(path), re.M | re.S
    )
    assert abschnitt, f"{path.name}: Abschnitt '## Entscheidung' fehlt"
    teile = re.split(r"^(\d+)\. ", abschnitt.group(1), flags=re.M)[1:]
    return {int(nr): _flach(rumpf) for nr, rumpf in zip(teile[::2], teile[1::2])}


def _punkt_mit(punkte: dict[int, str], kennwort: str) -> str:
    treffer = [p for p in punkte.values() if kennwort in p]
    assert len(treffer) == 1, (
        f"Entscheidungspunkt mit {kennwort!r} nicht eindeutig: {treffer}"
    )
    return treffer[0]


def _absatz(path: Path, anfang: str) -> str:
    """Absatz/Listenpunkt, der mit ``anfang`` beginnt (bis Leerzeile)."""
    m = re.search(rf"^{re.escape(anfang)}.*?(?=\n\s*\n|\Z)", _text(path), re.M | re.S)
    assert m, f"{path.relative_to(REPO)}: Absatz {anfang!r} fehlt"
    return _flach(m.group(0))


def test_ac4_adr_0135_existiert_und_steht_im_index():  # doc-compliance-test
    datei = _adr_0135()
    index = _text(ADR_DIR / "README.md")
    assert f"]({datei.name})" in index, (
        "ADR-0135 steht nicht im Index docs/adr/README.md"
    )


def test_ac4_adr_0099_ist_teilweise_durch_0135_abgeloest():  # doc-compliance-test
    status = next(
        z for z in _text(ADR_0099).splitlines() if z.startswith("- **Status:**")
    )
    assert "Teilweise abgelöst durch" in status and "0135" in status, status


def test_ac1_adr_0135_gruene_ampel_gibt_per_auto_approve_frei():  # doc-compliance-test
    punkt = _punkt_mit(_entscheidungspunkte(_adr_0135()), "auto-approve")
    bedingung = r"Ampel`\) grün, gibt `workflow\.py auto-approve`"
    assert re.search(bedingung, punkt), (
        f"grün als Bedingung für auto-approve fehlt: {punkt}"
    )
    assert "AUTO_APPROVE=done" in punkt, punkt


def test_ac2_adr_0135_rote_ampel_oder_manual_po_tippt_freigabe():  # doc-compliance-test
    punkt = _punkt_mit(_entscheidungspunkte(_adr_0135()), "AUTO_APPROVE=human")
    assert "manual" in punkt and "getippte Zeile `approved`/`freigabe`" in punkt, punkt
    assert "AskUserQuestion" not in punkt, (
        f"Freigabe läuft getippt, nicht per Dialog: {punkt}"
    )


def test_ac5_adr_0135_punkte_2_bis_4_von_0099_bleiben():  # doc-compliance-test
    punkt = _punkt_mit(_entscheidungspunkte(_adr_0135()), "ADR-0099")
    assert re.search(r"Punkte 2[–-]4 von ADR-0099 bleiben", punkt), punkt


def test_ac6_adr_0135_geltungsbereich_cloud_bleibt_manual():  # doc-compliance-test
    punkt = _punkt_mit(_entscheidungspunkte(_adr_0135()), "Geltungsbereich")
    for wort in ("Cloud", "manual", "#3761", "OPENSPEC_AUTONOMY"):
        assert wort in punkt, f"Geltungsbereich nennt {wort!r} nicht: {punkt}"
    rueckfall = re.findall(r"fail-closed (?:auf )?(\w+)", punkt)
    assert "ohne PyYAML" in punkt and rueckfall, punkt
    assert re.search(
        r"ohne PyYAML fällt `autonomy_mode\(\)` fail-closed auf manual", punkt
    ), f"Rückfall ohne PyYAML auf manual fehlt: {punkt}"
    assert set(rueckfall) == {"manual"}, f"ohne PyYAML muss manual gelten: {punkt}"
    modus = re.search(r"Cloud-Sitzungen laufen im Modus `?(\w+)", punkt)
    assert modus and modus.group(1) == "manual", f"Cloud muss manual laufen: {punkt}"


def test_ac3_claude_md_freigabezeile_nennt_ampel_und_verbot():  # doc-compliance-test
    zeile = _absatz(CLAUDE_MD, "- **Freigabepflichtig")
    for wort in ("getippt `approved`/`freigabe`", "Ampel", "ADR-0135", "Hard Gate"):
        assert wort in zeile, f"CLAUDE.md-Freigabezeile ohne {wort!r}: {zeile}"
    assert re.search(r"'go' ist verboten", zeile), zeile
    assert "Halt nur, wenn ein Hard Gate scheitert" in zeile, zeile
    assert "gibt grüne Briefing-Ampel frei" in zeile, zeile
    assert not re.search(r"\brot", zeile), f"Freigabezeile nennt rot: {zeile}"


def test_ac2_claude_md_po_frage_nennt_spec_freigabe_nicht_als_dialog():  # doc-compliance-test
    zeile = _absatz(CLAUDE_MD, "- **Den PO fragen nur")
    assert "Spec-Freigabe" not in zeile, (
        f"Spec-Freigabe läuft getippt, nicht per Dialog: {zeile}"
    )


def test_ac3_workflow_ref_freigabeabsatz_nennt_beide_wege():  # doc-compliance-test
    absatz = _absatz(WORKFLOW_REF, "**Freigabepflichtig")
    assert re.search(r"grün[^;]{0,40}auto-approve", absatz), (
        f"grün + auto-approve fehlt: {absatz}"
    )
    assert re.search(
        r"Modus manual[^;]{0,80}PO[^;]{0,40}`approved`/`freigabe`", absatz
    ), absatz
    assert "ADR-0135" in absatz and "Einzige erlaubte Unterbrechung" in absatz, absatz


def test_ac4_adr_0099_punkt_1_verweist_auf_0135():  # doc-compliance-test
    punkte = _entscheidungspunkte(ADR_0099)
    assert "ADR-0135" in punkte[1] and "Ampel" in punkte[1], punkte[1]


def test_ac3_commands_readme_nennt_die_auto_ausnahme():  # doc-compliance-test
    text = _flach(_text(COMMANDS_README))
    assert re.search(
        r"`approved`/`freigabe`; im Auto-Modus bei grüner Briefing-Ampel"
        r" automatisch, ADR-0135",
        text,
    ), ".claude/commands/README.md nennt die Auto-Modus-Ausnahme nicht"
    assert not re.search(r"\broter? Briefing-Ampel", text), (
        ".claude/commands/README.md: rote Ampel darf nicht freigeben"
    )


def test_ac2_workflow_ref_rueckfrage_absatz_nimmt_freigabe_aus():  # doc-compliance-test
    absatz = _absatz(WORKFLOW_REF, "**Rückfragen an den PO IMMER")
    assert "Gilt auch für Spec-Freigaben" not in absatz, absatz
    assert re.search(
        r"Ausnahme: die Spec-Freigabe kommt als getippte Zeile `approved`/`freigabe`,"
        r" weil das Plugin nur getippte Nachrichten",
        absatz,
    ), f"getippt-Ausnahme fehlt: {absatz}"


def test_ac3_workflow_ref_tabelle_und_kopf_nennen_auto_ausnahme():  # doc-compliance-test
    zeilen = _text(WORKFLOW_REF).splitlines()
    tabelle = [z for z in zeilen if z.startswith("| `/30-write-spec`")]
    assert len(tabelle) == 1, tabelle
    assert "ADR-0135" in tabelle[0] and "grüner Briefing-Ampel" in tabelle[0], tabelle
    start = next(i for i, z in enumerate(zeilen) if z.startswith("> Ausgelagert"))
    kopf = []
    for z in zeilen[start:]:
        if not z.startswith(">"):
            break
        kopf.append(z)
    kopf_text = _flach(" ".join(kopf))
    assert re.search(r"bei grüner Ampel automatisch, ADR-0135", kopf_text), kopf_text


def _ablosung_0099(zeile: str) -> str:
    m = re.search(r"Teilweise abgelöst durch \S*ADR-0135\S* (\(Punkt 1:[^)]*\))", zeile)
    assert m, f"Ablösungs-Klammer fehlt: {zeile}"
    return m.group(1)


def test_ac4_adr_0099_status_und_index_gleichlautend():  # doc-compliance-test
    status = next(
        z for z in _text(ADR_0099).splitlines() if z.startswith("- **Status:**")
    )
    index = next(
        z for z in _text(ADR_DIR / "README.md").splitlines() if z.startswith("| [0099]")
    )
    klammer = _ablosung_0099(status)
    assert "Issue #3314" in klammer and "grüne Briefing-Ampel" in klammer, klammer
    assert _ablosung_0099(index) == klammer, (status, index)


def test_ac6_adr_0135_folgepflicht_nennt_3761():  # doc-compliance-test
    m = re.search(
        r"^- \*\*Folgepflichten:\*\*\n(.*?)(?=^- \*\*|^## |\Z)",
        _text(_adr_0135()),
        re.M | re.S,
    )
    assert m and "#3761" in m.group(1), "Folgepflicht #3761 fehlt in ADR-0135"
