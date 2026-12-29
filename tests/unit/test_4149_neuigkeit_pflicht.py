"""#4149 (Epic #4120, S2): Pflichtpruefung „Was ist neu“ im Pull Request.

Reine Logik mit erfundenen Datei-Listen und PR-Texten (AC-12, AC-13) sowie
Katalogtest der ersten Eintraege (AC-15) und Lueckenlos-Test (AC-14).
"""
import json
from datetime import date
from pathlib import Path

from scripts.neuigkeit_pflicht import (
    HART_AB,
    ist_nutzersichtbar,
    neue_nummern,
    pruefe,
)

CAT = "frontend/src/lib/i18n/messages/de/neuigkeiten.json"
ROOT = Path(__file__).resolve().parents[2]


def test_sichtbarer_code_ohne_eintrag_meldet():
    m = pruefe(["frontend/src/routes/konto/+page.svelte"], [], "Text ohne Vermerk")
    assert len(m) == 1 and "neuigkeiten" in m[0] and "Neuigkeit: keine" in m[0]


def test_renderer_ohne_eintrag_meldet():
    assert pruefe(["src/output/renderers/email/body.py"], [], "") != []


def test_nur_tests_und_doku_keine_meldung():
    dateien = [
        "frontend/src/lib/foo/__tests__/foo.test.ts",
        "frontend/src/lib/foo.spec.ts",
        "frontend/e2e/x.spec.ts",
        "docs/reference/operations_playbook.md",
        "tests/unit/test_x.py",
        CAT,
    ]
    assert pruefe(dateien, [], "") == []


def test_neuer_eintrag_genuegt():
    assert pruefe(["frontend/src/routes/a/+page.svelte", CAT], [4], "") == []


def test_vermerk_mit_grund_genuegt():
    assert pruefe(["frontend/src/a.svelte"], [], "x\nNeuigkeit: keine – nur Umbau\n") == []


def test_vermerk_ohne_grund_genuegt_nicht():
    assert pruefe(["frontend/src/a.svelte"], [], "Neuigkeit: keine –  ") != []
    assert pruefe(["frontend/src/a.svelte"], [], "Neuigkeit: keine") != []


def test_pfadregel():
    assert ist_nutzersichtbar("frontend/src/lib/i18n/messages/de/nav.json")
    assert ist_nutzersichtbar("src/i18n/messages/en/telegram.json")
    assert not ist_nutzersichtbar("frontend/src/lib/i18n/messages/de/neuigkeiten.json")
    assert not ist_nutzersichtbar("src/providers/openmeteo.py")


def test_neue_nummern_nur_neu_hinzugekommene():
    alt = {"neuigkeiten.1.satz": "a"}
    neu = {"neuigkeiten.1.satz": "a", "neuigkeiten.2.satz": "b", "neuigkeiten.3.satz": "c"}
    assert neue_nummern(alt, neu) == [2, 3]
    assert neue_nummern(alt, alt) == []


def test_hart_ab_wochenfrist():
    assert HART_AB == date(2027, 1, 4)


def test_erste_eintraege_katalog_de_en():
    """AC-15: Eintrag 1 = Was ist neu, DE und EN gleich, lueckenlos. (Die Obergrenze von vier galt nur fuer die erste Auslieferung; jede weitere Neuerung fuegt einen Eintrag hinzu, #4151.)"""
    karten = {}
    for lang in ("de", "en"):
        karten[lang] = json.loads((ROOT / f"frontend/src/lib/i18n/messages/{lang}/neuigkeiten.json").read_text())
    nummern = {
        lang: sorted(int(k.split(".")[1]) for k in k_ if k.endswith(".satz") and k.split(".")[1].isdigit())
        for lang, k_ in karten.items()
    }
    assert nummern["de"] == nummern["en"] == list(range(1, len(nummern["de"]) + 1))
    assert len(nummern["de"]) >= 1
    assert "Was ist neu" in karten["de"]["neuigkeiten.1.satz"]
    assert "What’s new" in karten["en"]["neuigkeiten.1.satz"] or "What's new" in karten["en"]["neuigkeiten.1.satz"]
