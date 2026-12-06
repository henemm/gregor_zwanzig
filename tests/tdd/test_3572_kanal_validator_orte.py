"""#3572 (S2 von Epic #3090): Kanal-Validator SMS/Premium-SMS fuer den Orts-Vergleich.

SPEC: docs/specs/modules/feat_3572_kanal_pruefung_vergleich.md (AC-1 bis AC-13)

Pruefling: ``.claude/hooks/kanal_validator.py`` als Unterprozess (wie im
Betrieb) und die reinen Hook-Funktionen ``_kanal_parser.orte_teile`` und
``_soll_aus_konfiguration.orte_sms_soll`` im Prozess. Konfiguration = rohe
Preset-JSONs (wie die Go-API sie liefert), Ist = FIXIERTE Texte, die die
Regeln aus ``sms_format.md`` §5b/§6 und ``premium_sms_format.md`` §1 exakt
treffen. Das Soll wird nie aus Produkt-Resolver oder Renderer abgeleitet
(ADR-0127). Kein Mock()/patch().

Einzige Ausnahme: der Renderer-Waechter zu AC-4 ruft den ECHTEN Orte-Renderer
(``compare_kanaltexte_rendern``) mit echten Daten-Objekten auf -- er sichert die
PO-Entscheidung E2 (#3260, bestaetigt 2026-11-30): Wolken in der Orte-SMS
immer als Zahl, auch bei gespeichertem Format Einfach (heute schon gruen).

Angenommene Schnittstellen (vom Developer so umzusetzen)
--------------------------------------------------------
    _kanal_parser.orte_teile(text: str) -> dict
        {"teile":   [{"nummer": int, "text": "O1 D9/13 W-", "na": bool}, ...],
         "weitere": int | None,   # k aus " +k Orte" (None ohne Hinweis)
         "x":       bool}         # Text endet auf " X?"
      ``teile[i]["text"]`` ist der Ortsteil ohne ``+k Orte``/``X?``; ``sms_tokens``
      darauf liefert ``O{n}`` als Kopf. ``sms_tokens`` bleibt unveraendert.

    _soll_aus_konfiguration.orte_sms_soll(preset: dict) -> list[dict]
        Einheiten im Format von ``sms_soll``: ``symbole`` (Liste
        ``(kuerzel, optional)``), ``bereich`` (bool), ``einfach``
        (bei Wolken immer False = Zahl, E2 #3260; sonst None), ``zeilen``.

    kanal_validator.py ... [--kontext auto|trip|orte]   (Standard ``auto``)
        ``auto`` erkennt Orte an ``location_ids`` oder ``kind`` der
        Konfiguration, sonst Trip. Exit 0/1/2 und YAML-Log wie S1.

AC-4 (Spec-Korrektur 2026-11-30, E2 #3260): Orte-Wolke als Zahl ``CT84@16`` =
bestanden, jede Stufe ``CT:SCT@13`` (CLR/FEW/SCT/BKN/OVC) = Verstoss. Der
Trip-Pfad des Validators bleibt unveraendert (Trip-SMS zeigt noch Stufen,
Umstellung erst #3260 Schritt 5).
"""
from __future__ import annotations

import ast
import dataclasses
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
HOOKS = REPO_ROOT / ".claude" / "hooks"
VALIDATOR = HOOKS / "kanal_validator.py"
PARSER = HOOKS / "_kanal_parser.py"
SOLL = HOOKS / "_soll_aus_konfiguration.py"


def _hook_modul(datei: Path, name: str):
    if str(datei.parent) not in sys.path:
        sys.path.insert(0, str(datei.parent))
    spec = importlib.util.spec_from_file_location(name, datei)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _parser():
    return _hook_modul(PARSER, "_kanal_parser_3572")


def _soll_modul():
    return _hook_modul(SOLL, "_soll_3572")


# ---------------------------------------------------------------------------
# Rohe Preset-JSONs
# ---------------------------------------------------------------------------

_STELLEN = ("email", "telegram", "sms", "hourly", "outlook")


def _zeile(mid: str, **aus) -> dict:
    """Tabellenzeile wie gespeichert; ``aus`` setzt einzelne Stellen auf False."""
    return {"metric_id": mid, "places": {s: aus.get(s, True) for s in _STELLEN},
            "formats": {"email": "raw", "telegram": "raw", "hourly": "raw", "outlook": "raw"}}


def _preset(anzahl: int, active: list[str] | None, zeilen: list[dict] | None,
            pid: str = "p3572") -> dict:
    dc: dict = {}
    if active is not None:
        dc["active_metrics"] = list(active)
    if zeilen is not None:
        dc["placements"] = {"version": 1, "rows": list(zeilen)}
    return {"id": pid, "name": "Vergleich 3572", "schedule": "manual",
            "location_ids": [f"o{i}" for i in range(1, anzahl + 1)], "display_config": dc}


#: Drei Orte, SMS-Spalte D (Bereich Tief/Hoch) W R G CT.
P3 = _preset(3, ["temp_max_c", "temp_min_c", "wind_max_kmh", "precip_sum_mm", "gust_max_kmh",
                 "cloud_avg_pct"],
             [_zeile("temperature"), _zeile("wind"), _zeile("precipitation"), _zeile("gust"),
              _zeile("cloud_total")])
#: Fuenfzehn Orte, SMS-Spalte D (Bereich) W R -- fuer Orts-Ueberlauf (Stufe 2/3).
P15 = _preset(15, ["temp_max_c", "temp_min_c", "wind_max_kmh", "precip_sum_mm"],
              [_zeile("temperature"), _zeile("wind"), _zeile("precipitation")])
#: Drei Orte, Wintersport Schneehoehe gewaehlt (optionale Zeile).
P_SD = _preset(3, ["temp_max_c", "temp_min_c", "snow_depth_cm"],
               [_zeile("temperature"), _zeile("snow_depth")])
#: Wie P3, aber Wolken mit E-Mail-Schalter aus, SMS an (AC-5).
P_EMAIL_AUS = _preset(3, P3["display_config"]["active_metrics"],
                      [_zeile("temperature"), _zeile("wind"), _zeile("precipitation"),
                       _zeile("gust"), _zeile("cloud_total", email=False)])
#: Leere SMS-Liste (alle Zeilen SMS aus).
P_LEER = _preset(3, ["temp_max_c", "wind_max_kmh"],
                 [_zeile("temperature", sms=False), _zeile("wind", sms=False)])

#: Trip-Konfiguration (rohes Trip-JSON, S1-Pfad): D und CT.
TRIP = {"id": "t3572", "name": "Trip 3572", "stages": [],
        "display_config": {"placements": {"version": 1, "rows": [
            {"metric_id": "temperature_day_high", "places": {s: True for s in _STELLEN}},
            {"metric_id": "cloud_total", "places": {s: True for s in _STELLEN}}]}}}
TRIP_TEXT = "E3 D17 CT70@13"


# ---------------------------------------------------------------------------
# Fixierte Texte (Laengen als Vorbedingung geprueft)
# ---------------------------------------------------------------------------

def _j(*teile: str) -> str:
    return " ".join(teile)


#: P3, alle Orte, alle Zeilen, kurz (viel Platz).
VOLL = _j("O1 D-2/3 W12@11 R0.4@14 G30@12 CT84@16", "O2 D-1/4 W- R- G- CT-",
          "O3 D0/5 W- R- G- CT-")
#: P3 mit einem Ort ohne Daten.
VOLL_NA = _j("O1 D-2/3 W12@11 R0.4@14 G30@12 CT84@16", "O2 n/a", "O3 D0/5 W- R- G- CT-")
#: P3, Kuerzung Stufe 1: alle Orte D W R G, CT vom Listenende entfallen; 156 Zeichen
#: (auch die kuerzeste CT-Zeile je Ort, `` CT-`` x 3, passt nicht mehr).
STUFE1 = _j("O1 D-12/-3 W45@11(62@16) R12.4@14(15.3@16) G80@12(95@16)",
            "O2 D-11/-2 W44@11(61@16) R11.4@14(14.3@16) G79@12",
            "O3 D-10/-1 W43@11(60@16) R10.4@14(13.3@16) G78@12")
#: P3 ohne Kuerzung, Laenge genau 153 / 154 / 161.
_O1_LANG = "O1 D-12/-3 W45@11(62@16) R12.4@14 G80@12(95@16) CT84@13(97@16)"
LANG_153 = _j(_O1_LANG, "O2 D-11/-2 W44@11 R1.5@14 G79@12 CT84@13",
              "O3 D-10/-1 W43@11(60@16) R0.4@14 G8@12(93@16) CT-")
LANG_154 = _j(_O1_LANG, "O2 D-11/-2 W44@11 R1.5@14 G79@12 CT84@13",
              "O3 D-10/-1 W43@11(60@16) R0.4@14 G78@12(93@16) CT-")
LANG_161 = _j(_O1_LANG, "O2 D-11/-2 W44@11 R11.5@14 G79@12 CT84@13",
              "O3 D-10/-1 W43@11(60@16) R10.4@14 G78@12(103@16) CT84@13")


def _ort_d(n: int) -> str:
    return f"O{n} D-12/-3"


#: P15, Stufe 2: O1..O13 mit je der ersten Zeile, `` +2 Orte``; 154 Zeichen
#: (ein weiterer Ort ``O14 D-12/-3`` passt nicht mehr).
STUFE2 = _j(*[_ort_d(i) for i in range(1, 14)]) + " +2 Orte"
#: P15, Stufe 2 mit gewarntem Ort O14 (bleibt), O12/O13/O15 ohne Warnung entfallen; 151 Zeichen.
STUFE2_WARN = _j(*[_ort_d(i) for i in range(1, 12)], "O14 D-12/-3 !TS:H@14") + " +3 Orte"
#: P15, Stufe 3: nur gewarnte Orte, ohne Listenzeile; 150 Zeichen (je Ort `` D-`` mehr passt nicht).
STUFE3 = _j(*[f"O{n} !TS:H@14 WG:H@15 RA:H@16" for n in (2, 5, 9, 12, 15)]) + " +10 Orte"


def test_vorbedingung_laengen_der_fixierten_texte():
    """Die fixierten Texte treffen die Grenzen, auf denen die Faelle beruhen."""
    assert len(STUFE1) == 156
    assert (len(LANG_153), len(LANG_154), len(LANG_161)) == (153, 154, 161)
    assert len(STUFE2) == 154 and len(STUFE2) + len(" O14 D-12/-3") > 160
    assert len(STUFE2_WARN) == 151 and len(STUFE2_WARN) + len(" O12 D-12/-3") > 160
    assert len(STUFE3) == 150 and len(STUFE3) + 5 * len(" D-") > 160


# ---------------------------------------------------------------------------
# Aufruf
# ---------------------------------------------------------------------------

@dataclasses.dataclass
class Lauf:
    code: int
    ausgabe: str
    log_dir: Path
    text: str | None


_ZAEHLER = {"n": 0}


def _pruefe(tmp_path: Path, kanal: str, konfig, text: str | None, *, sms_text: str | None = None,
            kontext: str | None = "orte", lang: str | None = None,
            ohne: tuple[str, ...] = ()) -> Lauf:
    assert VALIDATOR.exists(), f"Validator fehlt: {VALIDATOR}"
    _ZAEHLER["n"] += 1
    ordner = tmp_path / f"lauf{_ZAEHLER['n']}"
    ordner.mkdir(parents=True)
    log_dir = ordner / "log"
    argv = [sys.executable, str(VALIDATOR)]
    if "kanal" not in ohne:
        argv += ["--kanal", kanal]
    if "konfig" not in ohne:
        kpfad = ordner / "konfig.json"
        kpfad.write_text(konfig if isinstance(konfig, str) else json.dumps(konfig), encoding="utf-8")
        argv += ["--konfig", str(kpfad)]
    if text is not None:
        (ordner / "text.txt").write_text(text, encoding="utf-8")
        argv += ["--text-datei", str(ordner / "text.txt")]
    if sms_text is not None:
        (ordner / "sms.txt").write_text(sms_text, encoding="utf-8")
        argv += ["--sms-text-datei", str(ordner / "sms.txt")]
    if kontext is not None:
        argv += ["--kontext", kontext]
    if lang:
        argv += ["--lang", lang]
    argv += ["--log-dir", str(log_dir)]
    env = {**os.environ, "OPENSPEC_ACTIVE_WORKFLOW": "tdd-3572"}
    p = subprocess.run(argv, capture_output=True, text=True, timeout=120, cwd=str(REPO_ROOT),
                       env=env)
    return Lauf(p.returncode, p.stdout + p.stderr, log_dir, text)


def _meldungen(lauf: Lauf) -> str:
    """Ausgabe ohne den wiedergegebenen Ist-Text (sonst 'nennt' jeder Lauf jedes Token)."""
    aus = lauf.ausgabe
    for t in (lauf.text, repr(lauf.text) if lauf.text else None):
        if t:
            aus = aus.replace(t, "")
    return aus


def _bestanden(lauf: Lauf) -> None:
    assert lauf.code == 0, f"Exit {lauf.code} statt 0 fuer {lauf.text!r}:\n{lauf.ausgabe}"


def _verstoss(lauf: Lauf, *, nennt: tuple[str, ...]) -> None:
    assert lauf.code == 1, f"Exit {lauf.code} statt 1 fuer {lauf.text!r}:\n{lauf.ausgabe}"
    meldung = _meldungen(lauf)
    assert any(n in meldung for n in nennt), (
        f"Meldung muss Ort/Zeile nennen ({nennt}):\n{lauf.ausgabe}")


# ═══════════════════ AC-1/2/3/5: Soll ``orte_sms_soll`` ════════════════════════


def _symbole(soll: list[dict]) -> list[str]:
    return [s for e in soll for s, _opt in e["symbole"]]


def _einheit(soll: list[dict], kuerzel: str) -> dict:
    treffer = [e for e in soll if any(s == kuerzel for s, _o in e["symbole"])]
    assert len(treffer) == 1, f"{kuerzel} nicht genau einmal im Soll: {soll}"
    return treffer[0]


def test_ac1_soll_aus_rows_auswahl_und_folge_der_tabelle():
    """AC-1/AC-5: Zeilen mit ``places.sms`` nicht falsch, deren Metrik in der
    Grundauswahl steht, in Tabellenfolge; SMS haengt nicht am E-Mail-Schalter."""
    preset = _preset(3, ["temp_max_c", "temp_min_c", "wind_max_kmh", "precip_sum_mm",
                         "cloud_avg_pct"],
                     [_zeile("wind"), _zeile("temperature"),
                      _zeile("precipitation", sms=False),   # abgewaehlt
                      _zeile("gust"),                       # nicht in active_metrics
                      _zeile("cloud_total", email=False)])  # E-Mail aus, SMS an
    soll = _soll_modul().orte_sms_soll(preset)
    assert _symbole(soll) == ["W", "D", "CT"], soll
    assert _einheit(soll, "D")["bereich"] is True, "temp_min_c + temp_max_c -> Bereich unter D"
    # Seit #3816 keine Einfach-Erwartung mehr (``einfach`` None); die Zahlform wird
    # ueber die Ablehnung der Stufe (``CT:SCT@13`` = Verstoss) erzwungen.
    assert _einheit(soll, "CT")["einfach"] is None, "Wolke in der Orte-SMS immer als Zahl (E2 #3260)"


def test_ac2_ohne_rows_gilt_die_grundauswahl_tabelle():
    preset = _preset(3, ["wind_max_kmh", "cloud_avg_pct", "temp_max_c", "gust_max_kmh"], None)
    soll = _soll_modul().orte_sms_soll(preset)
    assert _symbole(soll) == ["W", "CT", "D", "G"], soll
    assert _einheit(soll, "D")["bereich"] is False, "nur Hoechstwert gewaehlt -> kein Bereich"


@pytest.mark.parametrize("dc", [{}, None], ids=["leere_display_config", "ohne_display_config"])
def test_ac2_nie_eingestellt_registerfolge_mit_l_im_bereich_von_d(dc):
    preset = {"id": "p", "name": "V", "location_ids": ["o1", "o2"]}
    if dc is not None:
        preset["display_config"] = dc
    soll = _soll_modul().orte_sms_soll(preset)
    assert _symbole(soll) == ["D", "W", "R", "PR", "TH:", "SU", "CT", "UV", "VS", "SD", "NS24+",
                              "G", "FZ", "WD:", "FD", "CL", "CM", "CH", "HU", "DP", "HP", "PT:",
                              "SL"], _symbole(soll)
    assert _einheit(soll, "D")["bereich"] is True and _einheit(soll, "FD")["bereich"] is True
    optional = {s: o for e in soll for s, o in e["symbole"]}
    assert {s for s, o in optional.items() if o} == {"SD", "NS24+", "SL"}, optional


def test_ac3_soll_enthaelt_nie_n_fn_th_plus_tf_und_wolken_immer_als_zahl():
    preset = _preset(2, ["temp_max_c", "thunder_level_max", "wind_chill_min_c", "wind_chill_max_c",
                         "cloud_avg_pct", "cloud_low_avg_pct", "cloud_mid_avg_pct",
                         "cloud_high_avg_pct"],
                     [_zeile("temperature"), _zeile("thunder"), _zeile("wind_chill"),
                      _zeile("cloud_total"), _zeile("cloud_low"), _zeile("cloud_mid"),
                      _zeile("cloud_high")])
    soll = _soll_modul().orte_sms_soll(preset)
    symbole = _symbole(soll)
    assert symbole == ["D", "TH:", "FD", "CT", "CL", "CM", "CH"], symbole
    assert not {"N", "FN", "TH+:", "TF", "L", "FL"} & set(symbole)
    assert _einheit(soll, "FD")["bereich"] is True
    # Seit #3816 keine Einfach-Erwartung mehr (``einfach`` None); die Zahlform wird
    # ueber die Ablehnung der Stufe (``CT:SCT@13`` = Verstoss) erzwungen.
    assert [_einheit(soll, w)["einfach"] for w in ("CT", "CL", "CM", "CH")] == [None] * 4


def test_ac1_orte_soll_pfad_nutzt_keinen_produkt_resolver_oder_sms_renderer():
    """AC-1 (ADR-0127): ``orte_sms_soll`` und die direkt gerufenen Funktionen
    lesen nicht aus dem SMS-Produktpfad. # doc-compliance-test (Strukturwaechter)"""
    quelle = SOLL.read_text(encoding="utf-8")
    baum = ast.parse(quelle)
    funktionen = {k.name: k for k in baum.body if isinstance(k, ast.FunctionDef)}
    assert "orte_sms_soll" in funktionen, "_soll_aus_konfiguration.orte_sms_soll fehlt"
    pfad = [funktionen["orte_sms_soll"]]
    for k in ast.walk(funktionen["orte_sms_soll"]):
        if (isinstance(k, ast.Call) and isinstance(k.func, ast.Name)
                and k.func.id in funktionen and funktionen[k.func.id] not in pfad):
            pfad.append(funktionen[k.func.id])
    for fn in pfad:
        segment = ast.get_source_segment(quelle, fn) or ""
        for wort in ("channel_list_resolver", "report_config_resolver", "renderers.orte_sms",
                     "orte_metric_specs", "render_compare_sms", "_NIE_EINGESTELLT_IDS",
                     "output.tokens"):
            assert wort not in segment, f"{SOLL.name}:{fn.name} nutzt {wort}"


# ═══════════════════ AC-6: Zerlegung ``orte_teile`` ════════════════════════════


@pytest.mark.parametrize("text,nummern,texte,na,weitere,x", [
    ("O1 D9/13 W- O2 n/a O3 D7/10 W- +2 Orte X?", [1, 2, 3],
     ["O1 D9/13 W-", "O2 n/a", "O3 D7/10 W-"], [False, True, False], 2, True),
    ("O1 D8/11 W-", [1], ["O1 D8/11 W-"], [False], None, False),
    ("O1 O2", [1, 2], ["O1", "O2"], [False, False], None, False),
    ("O1 n/a O2 n/a", [1, 2], ["O1 n/a", "O2 n/a"], [True, True], None, False),
    ("O1 D15/19 O2 D16/20 O16 D18/22 !TS:H@14 +13 Orte", [1, 2, 16],
     ["O1 D15/19", "O2 D16/20", "O16 D18/22 !TS:H@14"], [False, False, False], 13, False),
    ("O9 D-1/2 O10 W- O11 D3/4 X?", [9, 10, 11], ["O9 D-1/2", "O10 W-", "O11 D3/4"],
     [False, False, False], None, True),
], ids=["na_weitere_x", "ein_ort", "leere_liste", "alle_na", "sms_format_6_beispiel", "zweistellig"])
def test_ac6_orte_teile_zerlegt(text, nummern, texte, na, weitere, x):
    ergebnis = _parser().orte_teile(text)
    assert [t["nummer"] for t in ergebnis["teile"]] == nummern, ergebnis
    assert [t["text"] for t in ergebnis["teile"]] == texte, ergebnis
    assert [t["na"] for t in ergebnis["teile"]] == na, ergebnis
    assert ergebnis["weitere"] == weitere and ergebnis["x"] is x, ergebnis


@pytest.mark.parametrize("text", [
    "O1 D15/19 W30@10(43@16) R1.0@15(1.3@16) PR70%@13 TH:L@14(M@15) SU5 CT84@16 UV3@9(7@13) "
    "VS- G41@9(62@16) FZ3300@9 WD:SW FD12/17 CL53@16 CM42@16 CH25@9",
    "O1 D15/19 W30@10(43@16) R1.0@15(1.3@16) PR70%@13 O2 D16/20 W31@10(44@16) R1.0@15(1.3@16) "
    "PR70%@13 O3 D17/21 W32@10(45@16) R1.0@15(1.3@16) PR70%@13",
    "O1 D9/13 W- O2 n/a O3 D7/10 W- !TS:H@14 WG:M +2 Orte X?",
], ids=["sms_format_5b_ein_ort", "sms_format_5b_drei_orte", "warnblock_na"])
def test_ac6_ortsteile_ohne_unbekannte_token(text):
    """AC-6: je Ortsteil laeuft ``sms_tokens``; ``O{n}`` ist Kopf, kein Token
    eines Ortsteils (auch nicht ``+k``/``Orte``/``X?``) ist ``unbekannt``."""
    p = _parser()
    teile = p.orte_teile(text)["teile"]
    assert teile, text
    for teil in teile:
        if teil["na"]:
            continue
        tokens = p.sms_tokens(teil["text"])
        assert tokens[0] == {"token": f"O{teil['nummer']}", "art": "kopf"}, tokens
        assert [t["token"] for t in tokens if t["art"] == "unbekannt"] == [], tokens


@pytest.mark.parametrize("text,koepfe,metriken", [
    ("E3 N12 D17 R0.2@6 W10@11 TH:M@16", ["E3"], ["N", "D", "R", "W", "TH:"]),
    ("GR221 km0-11 D17 W10@11 CT70@13", ["GR221", "km0-11"], ["D", "W", "CT"]),
], ids=["kopf_e3", "kopf_gr221_km"])
def test_ac6_trip_texte_zerlegen_wie_vor_s2(text, koepfe, metriken):
    """AC-6 (Regression, heute schon gruen): der Trip-Pfad bleibt bit-identisch."""
    tokens = _parser().sms_tokens(text)
    assert [t["token"] for t in tokens if t["art"] == "kopf"] == koepfe, tokens
    assert [t["symbol"] for t in tokens if t["art"] == "metrik"] == metriken, tokens


# ═══════════════════ Validator Orte: gueltige Fassungen (Exit 0) ═══════════════


@pytest.mark.parametrize("konfig,text", [
    (P3, VOLL),
    (P3, VOLL_NA),
    (P3, VOLL + " X?"),
    (P3, STUFE1),
    (P3, LANG_153),
    (P15, STUFE2),
    (P15, STUFE2 + " X?"),
    (P15, STUFE2_WARN),
    (P15, STUFE3),
    (P_SD, "O1 D-2/3 SD40 O2 D-1/4 O3 D0/5"),
    (P_LEER, "O1 O2 O3"),
], ids=["alle_orte", "ort_ohne_daten", "x_am_ende", "stufe1", "genau_153", "stufe2",
        "stufe2_x_hinter_k", "stufe2_gewarnter_ort_bleibt", "stufe3_nur_gewarnte",
        "wintersport_optional", "leere_sms_liste"])
def test_ac7_bis_ac9_gueltige_orte_sms_besteht(tmp_path, konfig, text):
    """AC-7/8/9/11: gueltige Orte-SMS je Stufe -> Exit 0."""
    assert len(text) <= 160, len(text)
    _bestanden(_pruefe(tmp_path, "sms", konfig, text))


# ═══════════════════ Validator Orte: Verstoesse (Exit 1) ═══════════════════════


_VERSTOESSE = [
    # (id, konfig, text, nennt)
    ("auswahl_zusaetzliche_zeile", P3,
     _j("O1 D-2/3 W12@11 R0.4@14 G30@12 CT84@16", "O2 D-1/4 W- R- PR10%@13 G- CT-",
        "O3 D0/5 W- R- G- CT-"), ("PR10%@13", "rain_probability", "PR")),
    ("folge_vertauscht", P3,
     _j("O1 W12@11 D-2/3 R0.4@14 G30@12 CT84@16", "O2 D-1/4 W- R- G- CT-",
        "O3 D0/5 W- R- G- CT-"), ("Reihenfolge", "W12@11", "D-2/3")),
    ("wolken_stufe_statt_zahl", P3,
     _j("O1 D-2/3 W12@11 R0.4@14 G30@12 CT:SCT@13", "O2 D-1/4 W- R- G- CT-",
        "O3 D0/5 W- R- G- CT-"), ("CT:SCT@13", "cloud_total")),
    ("ac3_nachtwert_n", P3,
     _j("O1 N12 D-2/3 W12@11 R0.4@14 G30@12 CT84@16", "O2 D-1/4 W- R- G- CT-",
        "O3 D0/5 W- R- G- CT-"), ("N12", "temperature_night")),
    ("ac3_folgetag_th_plus", P3,
     _j("O1 D-2/3 W12@11 R0.4@14 G30@12 CT84@16 TH+:-", "O2 D-1/4 W- R- G- CT-",
        "O3 D0/5 W- R- G- CT-"), ("TH+:", "thunder")),
    ("ac3_tf", P3,
     _j("O1 D-2/3 W12@11 R0.4@14 G30@12 CT84@16 TF-3@6", "O2 D-1/4 W- R- G- CT-",
        "O3 D0/5 W- R- G- CT-"), ("TF-3@6", "wind_chill")),
    ("ac3_wintersport_ohne_wert", P_SD, "O1 D-2/3 SD? O2 D-1/4 O3 D0/5", ("SD?", "snow_depth")),
    ("nummer_absteigend", P3,
     _j("O2 D-1/4 W- R- G- CT-", "O1 D-2/3 W12@11 R0.4@14 G30@12 CT84@16",
        "O3 D0/5 W- R- G- CT-"), ("aufsteigend", "Ortsnummer", "O1 ", "O2 ")),
    ("nummer_zu_hoch", P3,
     _j("O1 D-2/3 W12@11 R0.4@14 G30@12 CT84@16", "O2 D-1/4 W- R- G- CT-",
        "O4 D0/5 W- R- G- CT-"), ("O4", "Ortsnummer")),
    ("nummer_doppelt_umnummeriert", P3,
     _j("O1 D-2/3 W12@11 R0.4@14 G30@12 CT84@16", "O1 D-1/4 W- R- G- CT-",
        "O3 D0/5 W- R- G- CT-"), ("O1", "Ortsnummer", "doppelt")),
    ("luecke_ohne_k", P3,
     _j("O1 D-2/3 W12@11 R0.4@14 G30@12 CT84@16", "O3 D0/5 W- R- G- CT-"),
     ("O2", "Luecke", "Lücke")),
    ("falsches_k", P15, STUFE2.replace(" +2 Orte", " +3 Orte"), ("+3", "+2")),
    ("stufe1_ungleiche_zeilenzahl", P3,
     _j("O1 D-12/-3 W45@11(62@16) R12.4@14(15.3@16) G80@12(95@16)",
        "O2 D-11/-2 W44@11(61@16) R11.4@14(14.3@16)",
        "O3 D-10/-1 W43@11(60@16) R10.4@14(13.3@16) G78@12"), ("O2", "gleich viele", "gust")),
    ("kuerzung_von_der_mitte", P3,
     _j("O1 D-2/3 W12@11 G30@12 CT84@16", "O2 D-1/4 W- G- CT-", "O3 D0/5 W- G- CT-"),
     ("precipitation", "mitten")),
    ("kuerzung_trotz_platz", P3,
     _j("O1 D-2/3 W12@11 R0.4@14 G30@12", "O2 D-1/4 W- R- G-", "O3 D0/5 W- R- G-"),
     ("cloud_total", "CT", "Platz")),
    ("stufe2_zwei_zeilen_mit_k", P15, STUFE2.replace("O1 D-12/-3", "O1 D-12/-3 W-", 1),
     ("O1", "eine Zeile", "W-")),
    ("stufe2_null_zeilen_ohne_stufe3", P15, STUFE2.replace("O3 D-12/-3", "O3", 1),
     ("O3",)),
    ("ungewarnter_kleinerer_ort_gestrichen", P15,
     _j(*[_ort_d(i) for i in range(1, 15) if i != 5]) + " +2 Orte", ("O5",)),
    ("x_doppelt", P3, VOLL + " X? X?", ("X?",)),
    ("x_mitten", P3,
     _j("O1 D-2/3 W12@11 R0.4@14 G30@12 CT84@16 X?", "O2 D-1/4 W- R- G- CT-",
        "O3 D0/5 W- R- G- CT-"), ("X?",)),
    ("x_vor_k", P15, STUFE2.replace(" +2 Orte", " X? +2 Orte"), ("X?",)),
    ("k_uebersetzt", P15, STUFE2.replace(" +2 Orte", " +2 locations"), ("locations",)),
    ("laenge_161", P3, LANG_161, ("161",)),
    ("punkte_ende", P3,
     _j("O1 D-2/3 W12@11 R0.4@14 G30@12 CT84@16", "O2 D-1/4 W- R..."), ("...",)),
]


@pytest.mark.parametrize("konfig,text,nennt", [v[1:] for v in _VERSTOESSE],
                         ids=[v[0] for v in _VERSTOESSE])
def test_ac3_ac4_ac7_bis_ac11_verstoss_ist_exit_1_mit_meldung(tmp_path, konfig, text, nennt):
    _verstoss(_pruefe(tmp_path, "sms", konfig, text), nennt=nennt)


# ═══════════════════ AC-4: Wolken als Zahl (E2 #3260), Stufe ist Verstoss ════════


@pytest.mark.parametrize("stufe", ["CLR", "FEW", "SCT", "BKN", "OVC"])
def test_ac4_orte_wolken_stufe_ist_verstoss_zahl_besteht(tmp_path, stufe):
    """AC-4: Orte-Text mit ``CT84@16`` Exit 0, mit jeder Stufe ``CT:{stufe}@13``
    Exit 1 (Meldung nennt die Wolken-Zeile)."""
    _bestanden(_pruefe(tmp_path, "sms", P3, VOLL))
    text = VOLL.replace("CT84@16", f"CT:{stufe}@13")
    _verstoss(_pruefe(tmp_path, "sms", P3, text), nennt=(f"CT:{stufe}@13", "cloud_total"))


def test_ac4_trip_pfad_bleibt_unveraendert(tmp_path):
    """AC-4: der Trip-Pfad des Validators prueft weiter die Trip-Konfiguration;
    seit #3260 Schritt 5 (#3816) zeigt auch die Trip-SMS Wolken als Zahl."""
    _bestanden(_pruefe(tmp_path, "sms", TRIP, TRIP_TEXT, kontext="trip"))
    _bestanden(_pruefe(tmp_path, "sms", TRIP, TRIP_TEXT, kontext="auto"))


def _wolken_zeile_einfach() -> dict:
    zeile = _zeile("cloud_total")
    zeile["formats"] = {s: "simplified" for s in _STELLEN}
    return zeile


def test_ac4_renderer_waechter_orte_sms_zeigt_wolke_als_zahl():
    """AC-4 (Waechter, heute gruen): ein Orte-Abo mit Wolken in der SMS-Liste
    zeigt die Wolke als Zahl (``CT70@13``), ohne gespeichertes Format UND mit
    gespeichertem Format Einfach -- nie als Stufe (E2 #3260). Echter Versandweg
    ``compare_kanaltexte_rendern``."""
    from tests.helpers.tabelle_aus_wunsch import orte_wunsch_als_tabelle
    from tests.tdd.test_3172_orte_sms_token_zeile import (
        _ergebnis, _kontext, _ort, _punkte, _sms, _vergleich,
    )

    basis = {"t2m_c": 15.0, "wind10m_kmh": 9.0, "gust_kmh": 15.0, "cloud_total_pct": 30}
    orte = [_ergebnis(_ort("Kiel"), _punkte(basis, {"cloud_total_pct": {13: 70}}), cloud_avg=40)]
    active = ["wind_max_kmh", "cloud_avg_pct", "temp_max_c", "gust_max_kmh"]
    faelle = {
        "ohne_format": {"active_metrics": active},
        "tabelle_ohne_format": {"active_metrics": active, "placements": {
            "version": 1, "rows": [_zeile("gust"), _zeile("cloud_total"), _zeile("wind")]}},
        "tabelle_format_einfach": {"active_metrics": active, "placements": {
            "version": 1, "rows": [_zeile("gust"), _wolken_zeile_einfach(), _zeile("wind")]}},
        "wunsch_einfach": orte_wunsch_als_tabelle({"display_config": {
            "active_metrics": active, "channel_layouts": {"sms": [
                {"metric_id": "gust"}, {"metric_id": "cloud_total", "use_friendly_format": True},
                {"metric_id": "wind"}]}}})["display_config"],
    }
    for name, dc in faelle.items():
        sms = _sms(_kontext(_vergleich(orte), dc))
        ct = [t for t in sms.split(" ") if t.startswith("CT")]
        assert ct == ["CT70@13"], f"{name}: Wolke nicht als Zahl: {sms!r}"


# ═══════════════════ AC-5: SMS-Auswahl haengt nicht am E-Mail-Schalter ═════════


def test_ac5_email_aus_sms_an_verlangt_die_zeile(tmp_path):
    ohne_ct = _j("O1 D-2/3 W12@11 R0.4@14 G30@12", "O2 D-1/4 W- R- G-", "O3 D0/5 W- R- G-")
    _verstoss(_pruefe(tmp_path, "sms", P_EMAIL_AUS, ohne_ct), nennt=("cloud_total", "CT"))
    _bestanden(_pruefe(tmp_path, "sms", P_EMAIL_AUS, VOLL))


# ═══════════════════ AC-10: Kurzform sprachunabhaengig ═════════════════════════


@pytest.mark.parametrize("text", [VOLL, STUFE2], ids=["voll", "stufe2"])
def test_ac10_gleicher_text_fuer_de_und_en_besteht(tmp_path, text):
    konfig = P3 if text == VOLL else P15
    for lang in ("de", "en"):
        _bestanden(_pruefe(tmp_path, "sms", konfig, text, lang=lang))


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac10_uebersetztes_plus_k_orte_ist_verstoss(tmp_path, lang):
    text = STUFE2.replace(" +2 Orte", " +2 locations")
    _verstoss(_pruefe(tmp_path, "sms", P15, text, lang=lang), nennt=("locations",))


# ═══════════════════ AC-12: Premium-SMS Orte ═══════════════════════════════════


def test_ac12_premium_153_besteht(tmp_path):
    _bestanden(_pruefe(tmp_path, "premium_sms", P3, LANG_153, sms_text=LANG_153))


def test_ac12_premium_154_ist_verstoss(tmp_path):
    _verstoss(_pruefe(tmp_path, "premium_sms", P3, LANG_154, sms_text=LANG_154),
              nennt=("154", "153"))


def test_ac12_premium_teilmenge_der_sms_ortsnummern_besteht(tmp_path):
    """SMS > 153 (Stufe 2, 154 Zeichen); die Premium-SMS rechnet neu und zeigt
    eine Teilmenge der SMS-Orte -> Exit 0 (keine Neukuerzung aus dem SMS-Text)."""
    premium = _j(*[_ort_d(i) for i in range(1, 13)]) + " +3 Orte"
    assert len(premium) <= 153 and len(premium) + len(" O13 D-12/-3") > 153
    _bestanden(_pruefe(tmp_path, "premium_sms", P15, premium, sms_text=STUFE2))


def test_ac12_premium_fremde_nummer_gewarnter_ort_in_sms_entfallen_ist_verstoss(tmp_path):
    """Premium zeigt den gewarnten Ort O14, den die SMS weggelassen hat (dort
    entfiel ein gewarnter Ort, waehrend ungewarnte blieben) -> Exit 1."""
    assert len(STUFE2_WARN) <= 153
    _verstoss(_pruefe(tmp_path, "premium_sms", P15, STUFE2_WARN, sms_text=STUFE2),
              nennt=("O14",))


def test_ac12_strukturabweichung_bei_sms_bis_153_ist_verstoss(tmp_path):
    premium = _j("O1 D-2/3 W12@11 R0.4@14 G30@12", "O2 D-1/4 W- R- G-", "O3 D0/5 W- R- G-")
    _verstoss(_pruefe(tmp_path, "premium_sms", P3, premium, sms_text=VOLL),
              nennt=("CT", "cloud_total", "Struktur"))


def test_ac12_reine_wertabweichung_ist_nur_hinweis(tmp_path):
    premium = VOLL.replace("W12@11", "W14@11").replace("G30@12", "G33@12")
    lauf = _pruefe(tmp_path, "premium_sms", P3, premium, sms_text=VOLL)
    _bestanden(lauf)
    assert "hinweis" in lauf.ausgabe.lower(), lauf.ausgabe


def test_ac11_premium_ohne_x_obwohl_sms_x_traegt_ist_verstoss(tmp_path):
    """AC-11 ``X?`` fehlend: faellt nie weg -- fehlt es in der Premium-SMS
    derselben Sendung, ist das ein Verstoss."""
    _verstoss(_pruefe(tmp_path, "premium_sms", P3, VOLL, sms_text=VOLL + " X?"),
              nennt=("fehlt in der Premium-SMS",))


def test_ac12_premium_mit_x_obwohl_sms_bis_153_ohne_x_ist_strukturverstoss(tmp_path):
    """AC-12 ``X?`` gehoert zur Struktur: SMS <= 153 ohne ``X?``, Premium-SMS
    identisch plus `` X?`` (fuer sich gueltig) -> Exit 1 mit Meldung zur Struktur."""
    premium = VOLL + " X?"
    assert len(VOLL) <= 153 and len(premium) <= 153
    _bestanden(_pruefe(tmp_path, "sms", P3, premium))
    _verstoss(_pruefe(tmp_path, "premium_sms", P3, premium, sms_text=VOLL),
              nennt=("Struktur",))


# ═══════════════════ AC-13: --kontext, Exit 2, Log ═════════════════════════════


def _logs(lauf: Lauf) -> list[dict]:
    import yaml

    return [yaml.safe_load(p.read_text(encoding="utf-8"))
            for p in sorted(lauf.log_dir.glob("*_kanal_validation.yaml"))]


@pytest.mark.parametrize("kontext", [None, "auto"], ids=["ohne_angabe", "auto"])
def test_ac13_auto_erkennt_orte_an_location_ids(tmp_path, kontext):
    lauf = _pruefe(tmp_path, "sms", P3, VOLL, kontext=kontext)
    _bestanden(lauf)
    assert [log["exit_code"] for log in _logs(lauf)] == [0]
    stufe = VOLL.replace("CT84@16", "CT:SCT@13")
    _verstoss(_pruefe(tmp_path, "sms", P3, stufe, kontext=kontext),
              nennt=("CT:SCT@13", "cloud_total"))


@pytest.mark.parametrize("kontext", [None, "auto", "trip"], ids=["ohne_angabe", "auto", "trip"])
def test_ac13_trip_konfiguration_bleibt_trip(tmp_path, kontext):
    lauf = _pruefe(tmp_path, "sms", TRIP, TRIP_TEXT, kontext=kontext)
    _bestanden(lauf)
    assert [log["exit_code"] for log in _logs(lauf)] == [0]


def test_ac13_verstoss_exit_1_schreibt_log(tmp_path):
    lauf = _pruefe(tmp_path, "sms", P3, LANG_161)
    _verstoss(lauf, nennt=("161",))
    (log,) = _logs(lauf)
    assert log["exit_code"] == 1 and log["passed"] is False and log["errors"], log


@pytest.mark.parametrize("fall", ["kaputtes_json", "ohne_konfig", "unbekannter_kontext"])
def test_ac13_lade_und_argumentfehler_exit_2_mit_log(tmp_path, fall):
    """Positive Gegenprobe: derselbe Aufruf mit gueltigen Angaben besteht (Exit 0);
    erst der Fehler macht Exit 2, und auch dann steht ein Log."""
    _bestanden(_pruefe(tmp_path, "sms", P3, VOLL, kontext="orte"))
    if fall == "kaputtes_json":
        lauf = _pruefe(tmp_path, "sms", '{"location_ids": [', VOLL, kontext="orte")
    elif fall == "ohne_konfig":
        lauf = _pruefe(tmp_path, "sms", P3, VOLL, kontext="orte", ohne=("konfig",))
    else:
        lauf = _pruefe(tmp_path, "sms", P3, VOLL, kontext="quatsch")
    assert lauf.code == 2, f"Exit {lauf.code} statt 2:\n{lauf.ausgabe}"
    assert [log["exit_code"] for log in _logs(lauf)] == [2], lauf.ausgabe


# ═══════════════════ Fix-Loop 1 (Adversary F001-F005): Luecken gezielt schliessen ═══


def test_ac1_zeile_ohne_sms_schluessel_gehoert_ins_soll():
    """AC-1 (F003): ``places.sms`` NICHT FALSCH heisst auch: Schluessel fehlt.
    Eine gespeicherte Zeile ohne ``sms``-Eintrag bleibt in der SMS-Liste."""
    ohne_sms = _zeile("wind")
    del ohne_sms["places"]["sms"]
    preset = _preset(3, ["temp_max_c", "wind_max_kmh", "precip_sum_mm"],
                     [_zeile("temperature"), ohne_sms, _zeile("precipitation", sms=False)])
    assert _symbole(_soll_modul().orte_sms_soll(preset)) == ["D", "W"]


def test_ac1_zeile_ohne_sms_schluessel_verlangt_den_wert_im_text(tmp_path):
    """AC-1 (F003) dort, wo es wirkt: der Validator verlangt die Zeile im Text."""
    ohne_sms = _zeile("wind")
    del ohne_sms["places"]["sms"]
    preset = _preset(2, ["temp_max_c", "wind_max_kmh"], [_zeile("temperature"), ohne_sms])
    _bestanden(_pruefe(tmp_path, "sms", preset, "O1 D-2 W12@11 O2 D-1 W-"))
    _verstoss(_pruefe(tmp_path, "sms", preset, "O1 D-2 O2 D-1"), nennt=("wind", "W"))


def test_ac6_wort_vor_der_ersten_ortskennung_wird_sauber_zerlegt():
    """AC-6 (F004): Woerter vor der ersten Kennung bilden einen eigenen Teil
    ohne Nummer -- kein Absturz, kein Verschlucken in O1."""
    ergebnis = _parser().orte_teile("Vergleich O1 D9/13 O2 D7/10")
    assert [(t["nummer"], t["text"]) for t in ergebnis["teile"]] == [
        (None, "Vergleich"), (1, "O1 D9/13"), (2, "O2 D7/10")], ergebnis


def test_ac6_wort_vor_der_ersten_ortskennung_ist_verstoss_nicht_absturz(tmp_path):
    lauf = _pruefe(tmp_path, "sms", P3, "Vergleich " + VOLL)
    _verstoss(lauf, nennt=("beginnt nicht mit einer Ortskennung",))
    assert "Traceback" not in lauf.ausgabe, lauf.ausgabe


def test_ac11_punkte_ende_allein_ist_verstoss(tmp_path):
    """AC-11 (F002): abgeschnittener Warnblock -- das einzige, was hier
    verletzt ist, ist das ``...``-Ende; die Meldung nennt genau diese Regel."""
    ganz = VOLL + " !TS:H@14"
    _bestanden(_pruefe(tmp_path, "sms", P3, ganz))
    lauf = _pruefe(tmp_path, "sms", P3, ganz + "...")
    _verstoss(lauf, nennt=("abgeschnitten",))
    assert "Register-Kuerzel" not in lauf.ausgabe, lauf.ausgabe


def test_ac11_premium_ohne_x_bei_sms_ueber_153_ist_verstoss(tmp_path):
    """AC-11 (F002): SMS > 153 (kein Strukturvergleich) traegt ``X?``, die
    neu gerechnete Premium-SMS nicht -> Verstoss genau wegen ``X?``."""
    sms = STUFE2 + " X?"
    assert len(sms) > 153
    premium = _j(*[_ort_d(i) for i in range(1, 13)]) + " +3 Orte"
    _bestanden(_pruefe(tmp_path, "premium_sms", P15, premium + " X?", sms_text=sms))
    _verstoss(_pruefe(tmp_path, "premium_sms", P15, premium, sms_text=sms),
              nennt=("fehlt in der Premium-SMS",))


def test_ac12_premium_gueltig_aber_andere_struktur_als_sms_bis_153_ist_verstoss(tmp_path):
    """AC-12 (F001): die Premium-SMS ist fuer sich regelkonform (O3 entfaellt
    mit `` +1 Orte``, je Ort eine Zeile), die SMS (<= 153) zeigt aber alle Orte
    mit allen Zeilen -> gleiche Struktur verlangt, Verstoss."""
    premium = "O1 D-2/3 O2 D-1/4 +1 Orte"
    _bestanden(_pruefe(tmp_path, "sms", P3, premium))   # fuer sich gueltig
    assert len(VOLL) <= 153
    _verstoss(_pruefe(tmp_path, "premium_sms", P3, premium, sms_text=VOLL),
              nennt=("Struktur",))


def test_ac13_json_ohne_objekt_ist_exit_2_mit_log(tmp_path):
    """AC-13 (F005): Konfiguration ist gueltiges JSON, aber kein Objekt -> Exit 2."""
    for kontext in ("orte", "auto"):
        lauf = _pruefe(tmp_path, "sms", json.dumps([P3]), VOLL, kontext=kontext)
        assert lauf.code == 2, f"{kontext}: Exit {lauf.code} statt 2:\n{lauf.ausgabe}"
        assert [log["exit_code"] for log in _logs(lauf)] == [2], lauf.ausgabe


def test_ac13_auto_erkennt_orte_an_kind_vergleich_ohne_location_ids(tmp_path):
    """AC-13 (F005): ``kind=vergleich`` allein reicht fuer ``auto``."""
    konfig = {k: v for k, v in P3.items() if k != "location_ids"}
    konfig["kind"] = "vergleich"
    for kontext in (None, "auto"):
        _bestanden(_pruefe(tmp_path, "sms", konfig, VOLL, kontext=kontext))
        _verstoss(_pruefe(tmp_path, "sms", konfig, VOLL.replace("CT84@16", "CT:SCT@13"),
                          kontext=kontext), nennt=("CT:SCT@13", "cloud_total"))
