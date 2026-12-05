# doc-compliance-test
"""Drift-Wächter: `supersedes` / `superseded_by` in Spec-Köpfen (#3817, Epic #3260 Schritt 6a).

Wird eine Vorgabe durch eine neuere ersetzt, muss das im Kopf BEIDER Specs
stehen: die neue nennt die alte in `supersedes`, die alte nennt die neue in
`superseded_by`. Dieser Test erzwingt über alle Spec-Köpfe unter docs/specs/**:

1. Jedes Ziel existiert: Spec-Stem (eindeutig im Bestand, sonst Pfad verlangt),
   Pfad `docs/...` oder `ADR-NNNN`. `#N` und Freitext werden nur gelesen.
2. Gegenseitigkeit Spec ↔ Spec: A.supersedes ∋ B  ⇔  B.superseded_by ∋ A.
3. Specs mit `created >= 2026-12-05` tragen den Key `supersedes:` (leer erlaubt).
4. Die fünf live gegangenen Specs (#3097, #3156, #2795, #2587, #1737) stehen
   nicht auf `draft`.

Format je Eintrag: `<ziel> (<Teil, optional>)` als Flow-Liste, Block-Liste oder
Skalar. Eigener Regex-Parser statt yaml (Kommas in Klammern, Freitext).

Rot heißt IMMER: Spec-Köpfe nachziehen, nie diesen Test aufweichen.

Regel-Budget: Prüfdatum 2027-03-05 — kein nachweisbarer Fang bis dahin → Rückbau.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
STICHTAG_SUPERSEDES_PFLICHT = "2026-12-05"

LIVE_SPECS = (
    "feat_3097_orte_stundenverlauf_darstellung",  # #3097
    "feat_3156_renderer_nachzug_roh_einfach",  # #3156
    "feat_2795_s3b_teil1_zustellung",  # #2795
    "feat_2587_compare_briefing_nachholen",  # #2587
    "feat_1737_alarm_stundenzeilen",  # #1737
)

# Von Hand abgeschrieben aus der Spec feat_3260_s6a_spec_supersedes (Tabelle
# „Rückwirkend gesetzte Paare“): neue Spec -> überholte Specs.
RUECKWIRKENDE_PAARE = {
    "feat_3260_s1b_form_je_stelle": (
        "feat_3097_orte_stundenverlauf_darstellung",
        "fix_2049_ausblick_darstellungsform",
    ),
    "feat_3260_s1c_zusammenfassung_telegram": ("feat_3260_s1b_form_je_stelle",),
    "feat_3260_s2b1_trip_mail_nachholen": ("fix_1662_versandfehler_nachliefern",),
    "feat_3260_s2b2_orte_mail_nachholen": (
        "feat_3260_s2a_orte_zustellbilanz",
        "feat_2587_compare_briefing_nachholen",
    ),
    "feat_3260_s2c_uv_alarm_orte": ("issue_1191_compare_alert_deactivated_metric",),
    "feat_3260_s2d_orte_alarm_roh_einfach": ("feat_1737_alarm_stundenzeilen",),
    "feat_3260_s3b1_etappen_pille_vier_stufen": ("fix_1223_cockpit_stage_risk_colors",),
    "feat_3260_s3b2_pille_abo_ampel": (
        "stage_weather_python_endpoint",
        "fix_1474b_gewitterschwelle_cockpit",
        "configurable_thresholds",
        "wind_exposition",
    ),
    "feat_3260_s3c_faerbung_eine_quelle": (
        "feat_2799_s7_ampel_weitere",
        "feat_2799_s7a1_ampel_ableitung",
        "feat_2799_s7a2_ampel_aktivierung",
    ),
    "feat_3122_was_steht_wo": (
        "feat_3097_orte_stundenverlauf_darstellung",
        "fix_2049_ausblick_darstellungsform",
        "feat_3039_vergleich_kanal_layouts",
    ),
    "feat_3260_s4a_oberflaeche_checkliste_kuerzel": (
        "feat_2417_kurzform_englisch",
        "feat_3297_trip_pfad_ohne_altfelder",
        "issue_568_home_redesign",
    ),
}

_KEY_RE = re.compile(r"^(supersedes|superseded_by|status|created)\s*:(.*)$")
_STEM_RE = re.compile(r"^[a-z0-9][a-z0-9_\-]*$")
_ADR_RE = re.compile(r"^ADR-(\d{4})$")


# --------------------------------------------------------------------------
# Parser
# --------------------------------------------------------------------------


@dataclass
class SpecKopf:
    pfad: Path  # relativ zur Wurzel
    hat_frontmatter: bool = False
    status: str | None = None
    created: str | None = None
    hat_supersedes_key: bool = False
    supersedes: list[str] = field(default_factory=list)
    superseded_by: list[str] = field(default_factory=list)

    @property
    def stem(self) -> str:
        return self.pfad.stem


def _frontmatter(text: str) -> list[str] | None:
    if not text.startswith("---"):
        return None
    zeilen = text.split("\n")
    for i in range(1, len(zeilen)):
        if zeilen[i].strip() == "---":
            return zeilen[1:i]
    return None


def _split_flow(inhalt: str) -> list[str]:
    """Teilt `a (x, y), b` an Kommas außerhalb von Klammern."""
    teile, tiefe, aktuell = [], 0, ""
    for ch in inhalt:
        if ch == "(":
            tiefe += 1
        elif ch == ")":
            tiefe = max(0, tiefe - 1)
        if ch == "," and tiefe == 0:
            teile.append(aktuell)
            aktuell = ""
        else:
            aktuell += ch
    teile.append(aktuell)
    return [t.strip() for t in teile if t.strip()]


def _roh_eintraege(wert: str, folgezeilen: list[str]) -> list[str]:
    wert = wert.strip()
    if wert.startswith("[") and wert.endswith("]"):
        return _split_flow(wert[1:-1])
    if wert:
        return [wert]
    eintraege = []
    for z in folgezeilen:
        m = re.match(r"^\s+-\s*(.*)$", z)
        if not m:
            break
        if m.group(1).strip():
            eintraege.append(m.group(1).strip())
    return eintraege


def ziel_aus_eintrag(eintrag: str) -> str:
    """`<ziel> (<Teil>)` -> normiertes Ziel (ohne Anführungszeichen, Klammer, `.md`)."""
    e = eintrag.strip().strip("\"'").strip()
    e = re.sub(r"\(.*?\)", "", e).strip()
    if not e:
        return ""
    erstes = e.split()[0]
    if erstes.startswith("docs/"):
        return erstes.split("#", 1)[0]
    if erstes.endswith(".md"):
        erstes = erstes[:-3]
    if erstes.startswith("#") or _ADR_RE.match(erstes) or _STEM_RE.match(erstes):
        return erstes
    return e  # Freitext


def lies_kopf(wurzel: Path, datei: Path) -> SpecKopf:
    kopf = SpecKopf(pfad=datei.relative_to(wurzel))
    fm = _frontmatter(datei.read_text(encoding="utf-8"))
    if fm is None:
        return kopf
    kopf.hat_frontmatter = True
    for i, zeile in enumerate(fm):
        m = _KEY_RE.match(zeile)
        if not m:
            continue
        key, wert = m.group(1), m.group(2)
        if key == "status":
            kopf.status = wert.strip().strip("\"'")
        elif key == "created":
            kopf.created = wert.strip().strip("\"'")
        else:
            eintraege = [ziel_aus_eintrag(e) for e in _roh_eintraege(wert, fm[i + 1 :])]
            eintraege = [e for e in eintraege if e]
            if key == "supersedes":
                kopf.hat_supersedes_key = True
                kopf.supersedes = eintraege
            else:
                kopf.superseded_by = eintraege
    return kopf


def lies_bestand(wurzel: Path) -> dict[Path, SpecKopf]:
    specs = wurzel / "docs" / "specs"
    return {
        k.pfad: k
        for k in (lies_kopf(wurzel, p) for p in sorted(specs.rglob("*.md")))
    }


# --------------------------------------------------------------------------
# Prüflogik (über ein beliebiges Wurzelverzeichnis, AC-6)
# --------------------------------------------------------------------------


def pruefe_bestand(wurzel: Path, live_specs: tuple[str, ...] = ()) -> list[str]:
    """Gibt eine Liste von Befunden zurück; leer heißt grün."""
    bestand = lies_bestand(wurzel)
    befunde: list[str] = []
    stem_index: dict[str, list[Path]] = {}
    for pfad in bestand:
        if pfad.name == "_template.md":
            continue
        stem_index.setdefault(pfad.stem, []).append(pfad)

    def loese_auf(quelle: Path, ziel: str, feld: str) -> Path | None:
        """Spec-Ziel -> Pfad; meldet fehlende/mehrdeutige Ziele. None = kein Spec-Ziel."""
        if ziel.startswith("#") or " " in ziel:
            return None  # Issue-Verweis / Freitext: nur syntaktisch
        m = _ADR_RE.match(ziel)
        if m:
            if not list((wurzel / "docs" / "adr").glob(f"{m.group(1)}-*.md")):
                befunde.append(f"{quelle}: {feld} → {ziel}: ADR-Datei fehlt")
            return None
        if ziel.startswith("docs/"):
            p = Path(ziel)
            if not (wurzel / p).is_file():
                befunde.append(f"{quelle}: {feld} → {ziel}: Datei fehlt")
                return None
            return p if p in bestand else None
        treffer = stem_index.get(ziel, [])
        if not treffer:
            befunde.append(f"{quelle}: {feld} → {ziel}: keine Spec mit diesem Namen")
            return None
        if len(treffer) > 1:
            befunde.append(
                f"{quelle}: {feld} → {ziel}: Name mehrdeutig "
                f"({', '.join(map(str, treffer))}), Pfad angeben"
            )
            return None
        return treffer[0]

    vorwaerts: set[tuple[Path, Path]] = set()  # (neu, alt) aus supersedes
    rueckwaerts: set[tuple[Path, Path]] = set()  # (neu, alt) aus superseded_by
    for pfad, kopf in bestand.items():
        for ziel in kopf.supersedes:
            alt = loese_auf(pfad, ziel, "supersedes")
            if alt is not None:
                vorwaerts.add((pfad, alt))
        for ziel in kopf.superseded_by:
            neu = loese_auf(pfad, ziel, "superseded_by")
            if neu is not None:
                rueckwaerts.add((neu, pfad))

    for neu, alt in sorted(vorwaerts - rueckwaerts):
        befunde.append(
            f"{alt}: superseded_by fehlt Rückverweis auf {neu.stem} "
            f"(dort in supersedes genannt)"
        )
    for neu, alt in sorted(rueckwaerts - vorwaerts):
        befunde.append(
            f"{neu}: supersedes fehlt {alt.stem} "
            f"(dort in superseded_by genannt)"
        )

    for pfad, kopf in bestand.items():
        if pfad.name == "_template.md" or not kopf.created:
            continue
        if kopf.created >= STICHTAG_SUPERSEDES_PFLICHT and not kopf.hat_supersedes_key:
            befunde.append(
                f"{pfad}: created {kopf.created} ≥ {STICHTAG_SUPERSEDES_PFLICHT}, "
                f"aber kein Key `supersedes:` (leere Liste erlaubt)"
            )

    for stem in live_specs:
        for pfad in stem_index.get(stem, []):
            if (bestand[pfad].status or "").lower() == "draft":
                befunde.append(f"{pfad}: live gegangen, steht aber auf status: draft")

    return befunde


# --------------------------------------------------------------------------
# Selbsttest mit synthetischen Specs (AC-1, AC-3, AC-4, AC-6)
# --------------------------------------------------------------------------


def _spec(wurzel: Path, rel: str, kopfzeilen: str) -> None:
    p = wurzel / "docs" / "specs" / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(f"---\n{kopfzeilen.strip()}\n---\n\n# Spec\n", encoding="utf-8")


def test_ac1_nur_eine_seite_rot_beide_seiten_gruen(tmp_path):
    _spec(tmp_path, "modules/neu_a.md", "status: approved\nsupersedes: [alt_b (AC-3, AC-4)]")
    _spec(tmp_path, "modules/alt_b.md", "status: implemented")
    befunde = pruefe_bestand(tmp_path)
    assert any("alt_b" in b and "Rückverweis" in b for b in befunde), befunde

    _spec(tmp_path, "modules/alt_b.md", "status: implemented\nsuperseded_by: [neu_a (AC-3, AC-4)]")
    assert pruefe_bestand(tmp_path) == []


def test_ac1_nur_rueckverweis_ohne_supersedes_ist_rot(tmp_path):
    _spec(tmp_path, "modules/neu_a.md", "status: approved")
    _spec(tmp_path, "modules/alt_b.md", "status: implemented\nsuperseded_by:\n  - neu_a (Teil 2)")
    befunde = pruefe_bestand(tmp_path)
    assert any("neu_a" in b and "supersedes fehlt alt_b" in b for b in befunde), befunde


def test_ac1_pfadziel_auf_spec_zaehlt_als_spec_paar(tmp_path):
    _spec(tmp_path, "modules/neu_a.md", "status: approved")
    _spec(tmp_path, "_archive/modules/alt_b.md", 'superseded_by: "docs/specs/modules/neu_a.md"')
    assert pruefe_bestand(tmp_path), "Pfad-Ziel auf eine Spec ohne Gegenseite muss rot sein"
    _spec(tmp_path, "modules/neu_a.md", "status: approved\nsupersedes: alt_b")
    assert pruefe_bestand(tmp_path) == []


def test_ac3_fehlendes_ziel_ist_rot(tmp_path):
    _spec(tmp_path, "modules/neu_a.md", "supersedes: [gibt_es_nicht]")
    befunde = pruefe_bestand(tmp_path)
    assert any("gibt_es_nicht" in b and "keine Spec" in b for b in befunde), befunde


def test_ac3_fehlende_pfad_und_adr_ziele_sind_rot(tmp_path):
    (tmp_path / "docs" / "adr").mkdir(parents=True)
    (tmp_path / "docs" / "adr" / "0125-vorhanden.md").write_text("x", encoding="utf-8")
    _spec(tmp_path, "modules/alt_a.md", "superseded_by: [ADR-0999 (Nr. 1)]")
    _spec(tmp_path, "modules/alt_b.md", 'superseded_by: "docs/reference/fehlt.md"')
    _spec(tmp_path, "modules/alt_c.md", "superseded_by: [ADR-0125 (Nr. 16, AC-35 bis AC-37)]")
    befunde = pruefe_bestand(tmp_path)
    assert any("ADR-0999" in b for b in befunde), befunde
    assert any("docs/reference/fehlt.md" in b for b in befunde), befunde
    assert not any("ADR-0125" in b for b in befunde), befunde


def test_ac3_mehrdeutiger_stem_ist_rot(tmp_path):
    _spec(tmp_path, "modules/neu_a.md", "supersedes: [doppelt]")
    _spec(tmp_path, "modules/doppelt.md", "superseded_by: [neu_a]")
    _spec(tmp_path, "_archive/modules/doppelt.md", "status: draft")
    befunde = pruefe_bestand(tmp_path)
    assert any("doppelt" in b and "mehrdeutig" in b for b in befunde), befunde


def test_issue_verweise_und_freitext_nur_syntaktisch(tmp_path):
    _spec(tmp_path, "modules/alt_a.md", 'superseded_by: "#1719 S3"')
    _spec(tmp_path, "modules/alt_b.md", "superseded_by: Epic #1319 (Scheibe A) — siehe Doku")
    _spec(tmp_path, "modules/ohne_kopf_daneben.md", "status: draft")
    (tmp_path / "docs" / "specs" / "modules" / "ohne_frontmatter.md").write_text("# x\n", encoding="utf-8")
    assert pruefe_bestand(tmp_path) == []


def test_ac4_neue_spec_ohne_supersedes_key_ist_rot(tmp_path):
    _spec(tmp_path, "modules/neu.md", "created: 2026-12-05\nstatus: draft")
    befunde = pruefe_bestand(tmp_path)
    assert any("neu.md" in b and "supersedes" in b for b in befunde), befunde

    _spec(tmp_path, "modules/neu.md", "created: 2026-12-05\nstatus: draft\nsupersedes: []")
    assert pruefe_bestand(tmp_path) == []

    _spec(tmp_path, "modules/alt.md", "created: 2026-12-04\nstatus: draft")
    assert pruefe_bestand(tmp_path) == []


def test_ac5_live_spec_auf_draft_ist_rot(tmp_path):
    _spec(tmp_path, "modules/live_x.md", "status: draft")
    befunde = pruefe_bestand(tmp_path, live_specs=("live_x",))
    assert any("live_x" in b and "draft" in b for b in befunde), befunde
    _spec(tmp_path, "modules/live_x.md", "status: implemented")
    assert pruefe_bestand(tmp_path, live_specs=("live_x",)) == []


# --------------------------------------------------------------------------
# Echter Bestand (AC-2, AC-4, AC-5, AC-6, AC-7, AC-8, AC-9)
# --------------------------------------------------------------------------


def test_ac6_echter_bestand_ist_konsistent():
    befunde = pruefe_bestand(REPO, live_specs=LIVE_SPECS)
    assert not befunde, (
        f"{len(befunde)} Befunde in den Spec-Köpfen (Spec-Köpfe nachziehen, "
        "nie den Wächter aufweichen):\n  " + "\n  ".join(befunde)
    )


def test_ac2_ac7_rueckwirkende_paare_beidseitig_im_kopf():
    bestand = lies_bestand(REPO)
    nach_stem = {k.stem: k for k in bestand.values() if k.pfad.name != "_template.md"}
    fehlend = []
    for neu, alte in RUECKWIRKENDE_PAARE.items():
        kopf_neu = nach_stem.get(neu)
        if kopf_neu is None:
            fehlend.append(f"{neu}: Spec fehlt")
            continue
        for alt in alte:
            kopf_alt = nach_stem.get(alt)
            if kopf_alt is None:
                fehlend.append(f"{alt}: Spec fehlt")
                continue
            if alt not in kopf_neu.supersedes:
                fehlend.append(f"{neu}: supersedes nennt {alt} nicht")
            if neu not in kopf_alt.superseded_by:
                fehlend.append(f"{alt}: superseded_by nennt {neu} nicht")
    assert not fehlend, "Rückwirkende Paare unvollständig:\n  " + "\n  ".join(fehlend)


def test_ac7_feat_3122_verweist_auf_adr_0125():
    bestand = lies_bestand(REPO)
    kopf = next(k for k in bestand.values() if k.stem == "feat_3122_was_steht_wo")
    assert "ADR-0125" in kopf.superseded_by, (
        f"feat_3122_was_steht_wo: superseded_by muss ADR-0125 (Nr. 16, AC-35 bis AC-37) "
        f"nennen, ist {kopf.superseded_by!r}"
    )


def test_ac5_fuenf_live_specs_nicht_draft():
    bestand = lies_bestand(REPO)
    drafts = [
        str(k.pfad)
        for k in bestand.values()
        if k.stem in LIVE_SPECS and (k.status or "").lower() == "draft"
    ]
    assert not drafts, f"Live gegangene Specs stehen noch auf draft: {drafts}"


def test_ac4_vorlage_traegt_supersedes_key():
    kopf = lies_kopf(REPO, REPO / "docs" / "specs" / "_template.md")
    assert kopf.hat_supersedes_key and kopf.supersedes == [], (
        "docs/specs/_template.md muss `supersedes: []` im Kopf tragen"
    )


def test_ac8_70_deploy_schritt_1_verlangt_status_implemented():
    # doc-compliance-test
    text = (REPO / ".claude" / "commands" / "70-deploy.md").read_text(encoding="utf-8")
    m = re.search(r"^## Schritt 1\b.*?(?=^## )", text, re.S | re.M)
    assert m, "70-deploy.md: Abschnitt „## Schritt 1“ fehlt"
    assert "status: implemented" in m.group(0), (
        "70-deploy.md Schritt 1 muss vor dem Push den Spec-Kopf `status: implemented` verlangen"
    )


def test_ac9_pruefdatum_im_docstring_und_in_gates_und_ratschen():
    # doc-compliance-test
    assert "Prüfdatum 2027-03-05" in (__doc__ or "")
    gates = (REPO / "docs" / "reference" / "gates_und_ratschen.md").read_text(encoding="utf-8")
    zeilen = [z for z in gates.splitlines() if "test_spec_supersedes_drift" in z]
    assert any("2027-03-05" in z for z in zeilen), (
        "docs/reference/gates_und_ratschen.md: Zeile mit test_spec_supersedes_drift "
        "und Prüfdatum 2027-03-05 fehlt"
    )
