"""TDD RED -- #3908: Blitzpotenzial hinter der Primaerquelle still aus ICON-EU (Anschluss).

Spec: docs/specs/modules/ausblick_blitzpotenzial_icon_eu.md (AC-2 Reihe, AC-4, AC-5, AC-6,
AC-10, AC-11, AC-12, Schwanz-Bestimmung)

Weg wie im Betrieb: `enrich_thunder` (der gemeinsame Anschluss) gegen ECHTE Anbieter
(`de_direct`, `eu_direct`, `fr_direct`) an lokalen HTTP-Diensten (`_3908_helfer.dienste`).
Heute endet das Blitzpotenzial nach 24 Offsets bzw. an der Laufreichweite: die Stunden
dahinter tragen keinen Wert, und es gibt `ForecastMeta.extension_lpi_hours` nicht.

=========================================================================================
Vertrag fuer Phase 6 (diese Datei legt ihn fest)
=========================================================================================
- `ForecastMeta.extension_lpi_hours: List[datetime]` (Default `[]`, Muster
  `extension_cape_hours`): die Zeitpunkte (`dp.ts`) der Stunden, deren Blitzpotenzial aus
  der Verlaengerung stammt (nur Stunden, die dabei einen Wert bekamen).
- `providers.thunder_routing.thunder_verlaengerung_for(quelle: str) -> Optional[str]`:
  `de_direct`/`fr_direct`/`eu_direct` -> `"eu_direct"`, unbekannte Quelle -> `None`.
- `enrich_thunder`: Schwanz = alle Stunden HINTER der letzten Stunde, die ein Leitfeld
  (`_LEITFELDER`, 0,0 zaehlt) oder `thunder_gap` traegt; ohne beides die ganze Reihe.
  Der Schwanz wird ueber `get_provider(thunder_verlaengerung_for(primaer))
  .fetch_lpi_verlaengerung(location, basis, offsets)` gefuellt (Vertrag dort, s.
  `test_3908_icon_eu_abruf.py`), Signal -> Feld `lightning_potential_lpi_jkg`, Luecken
  (`ThunderSignale.luecken`) -> `thunder_gap`. Keine Verlaengerung bei
  `thunder_unavailable`. Kein `fallback_*`, kein Hinweis. Fusion: Stunden in
  `extension_lpi_hours` mit der LPI-Leiter der Verlaengerungsquelle
  (`lpi_schluessel_fuer_quelle(thunder_verlaengerung_for(primaer))` = EU_REST), alle
  uebrigen wie bisher mit der Leiter der Reihe (ADR-0065).
=========================================================================================

Hinweis AC-6: Die Spec nennt 30 J/kg; nach den Leitern (DE_ALPEN 1/30/50, EU_REST
7,14/23,81/86,16) ergibt 30 J/kg in BEIDEN „mittel“. Der Test nimmt deshalb 60 J/kg, wo
die Leitern wie in der Spec gemeint auseinanderfallen: DE_ALPEN „hoch“, EU_REST „mittel“.
"""
from __future__ import annotations

import pytest
from freezegun import freeze_time

from app.models import ThunderLevel
from tests.tdd._3908_helfer import (
    ABRUZZEN, BERLIN, BLITZDICHTE, KORSIKA, LEITFELDER, TOKIO, anreichern,
    dienste, herkunft, lpi_abrufe, nur_lpi, reihe_ab_jetzt, stunden, ziel,
)

pytestmark = pytest.mark.timeout(90)

#: Primaerquelle liefert je Abruf hoechstens 24 Offsets (`FORECAST_HOURS`).
PRIMAER_H = 24


def _teile(reihe, primaer_h: int = PRIMAER_H):
    return reihe.data[:primaer_h], reihe.data[primaer_h:]


def _fallback(meta):
    return (meta.fallback_model, meta.fallback_reason, list(meta.fallback_metrics),
            meta.thunder_unavailable)


# ---------------------------------------------------------------------------
# Routing: Name der Verlaengerungsquelle (Anschluss nennt keinen Provider)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("quelle, erwartet", [
    ("de_direct", "eu_direct"), ("fr_direct", "eu_direct"), ("eu_direct", "eu_direct"),
    ("test_unbekannt", None),
])
def test_routing_verlaengerungsquelle_je_primaerquelle(quelle, erwartet):
    """AC-12/Implementation Details: GIVEN eine Primaerquelle / WHEN der Anschluss die
    Quelle der Verlaengerung nachschlaegt / THEN liefert `thunder_routing` ICON-EU fuer
    alle drei Direktquellen (fuer `eu_direct` sich selbst) und `None` fuer Unbekanntes."""
    from providers.thunder_routing import thunder_verlaengerung_for

    assert thunder_verlaengerung_for(quelle) == erwartet


# ---------------------------------------------------------------------------
# AC-4 und Schwanz-Bestimmung
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("primaerwert", [60.0, 0.0])
def test_ac4_schwanz_aus_icon_eu_ohne_fallback_markierung(monkeypatch, primaerwert):
    """AC-4: GIVEN eine 48-h-Reihe in Berlin, ICON-D2 liefert die ersten 24 Stunden
    (auch 0,0 = belegt), ICON-EU dahinter 40 J/kg / WHEN der Anschluss laeuft / THEN
    tragen genau die 24 Schwanzstunden den ICON-EU-Wert, `extension_lpi_hours` deckt
    exakt diese Stunden ab und keine Primaerstunde, die Primaerwerte bleiben, und
    `fallback_*`/`thunder_unavailable` sind gleich wie bei einer Reihe ohne Schwanz.
    RED heute: Schwanzstunden ohne Wert, `extension_lpi_hours` fehlt."""
    eu = nur_lpi(lambda _a: 40.0)
    with dienste(monkeypatch, de=primaerwert, eu=eu, de_orte=[BERLIN], eu_orte=[BERLIN]):
        ohne_schwanz = anreichern(reihe_ab_jetzt(3, PRIMAER_H), BERLIN)
    with dienste(monkeypatch, de=primaerwert, eu=eu, de_orte=[BERLIN], eu_orte=[BERLIN]):
        reihe = anreichern(reihe_ab_jetzt(3, 2 * PRIMAER_H), BERLIN)

    primaer, schwanz = _teile(reihe)
    assert [dp.lightning_potential_max_lpi_jkg for dp in primaer] == [primaerwert] * PRIMAER_H, (
        "Vorbedingung/Schutz: ICON-D2 belegt die ersten 24 Stunden unveraendert")
    assert [dp.lightning_potential_lpi_jkg for dp in primaer] == [primaerwert] * PRIMAER_H, (
        "Primaerstunden wurden von der Verlaengerung ueberschrieben")
    assert [dp.lightning_potential_lpi_jkg for dp in schwanz] == [40.0] * PRIMAER_H, (
        "Stunden hinter der Primaerreichweite tragen kein Blitzpotenzial aus ICON-EU")
    assert herkunft(reihe) == set(stunden(reihe)[PRIMAER_H:]), (
        "extension_lpi_hours deckt nicht genau den Schwanz ab")
    assert _fallback(reihe.meta) == _fallback(ohne_schwanz.meta) == (None, None, [], False)
    assert not any(dp.thunder_gap for dp in reihe.data)


def test_ac4_schwanz_beginnt_hinter_einer_luecke_am_ende_der_primaerquelle(monkeypatch):
    """Schwanz-Bestimmung (Spec Implementation Details, ADR-0140): GIVEN ICON-D2 liefert
    die letzten drei seiner 24 Stunden wegen Abruffehlern nicht (`thunder_gap`) / WHEN der
    Anschluss laeuft / THEN bleiben diese drei Stunden Luecke (`?`), werden NICHT aus
    ICON-EU gefuellt, und der Schwanz beginnt erst dahinter.
    RED heute: Schwanzstunden ohne Wert."""
    reihe = reihe_ab_jetzt(3, 2 * PRIMAER_H)
    fehl = set(stunden(reihe)[PRIMAER_H - 3:PRIMAER_H])
    eu = nur_lpi(lambda _a: 40.0)
    with dienste(monkeypatch, de=60.0, eu=eu, de_orte=[BERLIN], eu_orte=[BERLIN]) as d:
        liefert = d.de.daten
        d.de.daten = lambda abruf: None if ziel(abruf) in fehl else liefert(abruf)
        anreichern(reihe, BERLIN)

    luecken = [dp for dp in reihe.data if dp.thunder_gap]
    assert stunden(reihe)[PRIMAER_H - 3:PRIMAER_H] == [t for t in stunden(reihe) if t in fehl]
    assert {t for t, dp in zip(stunden(reihe), reihe.data) if dp.thunder_gap} == fehl, (
        f"Vorbedingung/Schutz: genau die drei Fehlstunden sind Luecke: {luecken}")
    assert all(getattr(dp, f) is None for dp in luecken for f in LEITFELDER), (
        "Die Luecke der Primaerquelle wurde aus ICON-EU aufgefuellt")
    assert [dp.lightning_potential_lpi_jkg for dp in reihe.data[PRIMAER_H:]] == [40.0] * PRIMAER_H
    assert herkunft(reihe) == set(stunden(reihe)[PRIMAER_H:])


# ---------------------------------------------------------------------------
# AC-2 (Reihe): Etappe jenseits der Laufreichweite der Primaerquelle
# ---------------------------------------------------------------------------

def test_ac2_segment_ab_plus_60h_ist_ganz_belegt(monkeypatch):
    """AC-2: GIVEN eine Trip-Etappe ab +60 h in Berlin (ICON-D2 reicht nur bis +48, liefert
    also nichts und meldet keine Luecke) / WHEN der Anschluss laeuft / THEN traegt jede
    Stunde der Etappe Blitzpotenzial aus ICON-EU und eine Gewitterstufe danach.
    RED heute: alle Stunden ohne Blitzpotenzial."""
    reihe = reihe_ab_jetzt(60, 8)
    with dienste(monkeypatch, de=60.0, eu=nur_lpi(lambda _a: 40.0),
                 de_orte=[BERLIN], eu_orte=[BERLIN]):
        anreichern(reihe, BERLIN)
        de_lpi = [dp.lightning_potential_max_lpi_jkg for dp in reihe.data]

    assert de_lpi == [None] * 8, "Vorbedingung: ICON-D2 reicht nicht bis +60 h"
    assert [dp.lightning_potential_lpi_jkg for dp in reihe.data] == [40.0] * 8
    assert {dp.thunder_level for dp in reihe.data} == {ThunderLevel.MED}, (
        "40 J/kg aus ICON-EU sind nach EU_REST „mittel“")
    assert herkunft(reihe) == set(stunden(reihe))
    assert not any(dp.thunder_gap for dp in reihe.data)


# ---------------------------------------------------------------------------
# AC-5: Totalausfall -> keine Verlaengerung
# ---------------------------------------------------------------------------

def test_ac5_totalausfall_keine_verlaengerung(monkeypatch):
    """AC-5: GIVEN ICON-D2 UND die Vertretung ICON-EU antworten nur mit 404
    (`thunder_unavailable`) / WHEN eine 48-h-Reihe angereichert wird / THEN gibt es keinen
    einzigen Abruf ueber den der 24-h-Reihe hinaus, die Vertretung (ADR-0047) arbeitet wie
    bisher, alle Stunden bleiben als Ausfall markiert und `extension_lpi_hours` bleibt leer.
    RED heute: `extension_lpi_hours` fehlt."""
    with dienste(monkeypatch, de=None, eu=None, de_orte=[BERLIN], eu_orte=[BERLIN]) as kurz:
        vorher = anreichern(reihe_ab_jetzt(3, PRIMAER_H), BERLIN)
        abrufe_kurz = len(kurz.eu.datenabrufe)
    with dienste(monkeypatch, de=None, eu=None, de_orte=[BERLIN], eu_orte=[BERLIN]) as lang:
        reihe = anreichern(reihe_ab_jetzt(3, 2 * PRIMAER_H), BERLIN)
        abrufe_lang = len(lang.eu.datenabrufe)

    assert vorher.meta.thunder_unavailable and reihe.meta.thunder_unavailable, "Vorbedingung"
    assert abrufe_kurz > 0, "Vorbedingung: die Vertretung wurde gefragt"
    assert abrufe_lang == abrufe_kurz, (
        f"Trotz Totalausfall {abrufe_lang - abrufe_kurz} zusaetzliche ICON-EU-Abrufe")
    assert all(dp.thunder_gap for dp in reihe.data)
    assert all(getattr(dp, f) is None for dp in reihe.data for f in LEITFELDER)
    assert reihe.meta.extension_lpi_hours == []
    assert _fallback(reihe.meta) == _fallback(vorher.meta)


# ---------------------------------------------------------------------------
# AC-6: Leiter je Stunde
# ---------------------------------------------------------------------------

def test_ac6_de_reihe_primaer_de_alpen_verlaengert_eu_rest(monkeypatch):
    """AC-6: GIVEN eine DE-Reihe (Berlin) mit 60 J/kg in den Stunden von ICON-D2 und 60
    J/kg in den verlaengerten Stunden / WHEN die Stufen berechnet werden / THEN sind die
    Primaerstunden „hoch“ (DE_ALPEN 1/30/50) und die verlaengerten „mittel“ (EU_REST).
    RED heute: verlaengerte Stunden ohne Blitzpotenzial (Stufe „kein“)."""
    with dienste(monkeypatch, de=60.0, eu=nur_lpi(lambda _a: 60.0),
                 de_orte=[BERLIN], eu_orte=[BERLIN]):
        reihe = anreichern(reihe_ab_jetzt(3, 2 * PRIMAER_H), BERLIN)

    primaer, schwanz = _teile(reihe)
    assert {dp.thunder_level for dp in primaer} == {ThunderLevel.HIGH}
    assert [dp.lightning_potential_lpi_jkg for dp in schwanz] == [60.0] * PRIMAER_H, (
        "verlaengerte Stunden tragen kein ICON-EU-Blitzpotenzial")
    assert {dp.thunder_level for dp in schwanz} == {ThunderLevel.MED}, (
        "verlaengerte Stunden nicht mit der EU_REST-Leiter bewertet")


def test_ac6_fr_reihe_verlaengert_eu_rest(monkeypatch):
    """AC-6: GIVEN eine FR-Reihe (Korsika, Météo-France liefert Blitzdichte 0 fuer 24
    Stunden, keine LPI-Leiter) und 60 J/kg aus ICON-EU dahinter / WHEN die Stufen
    berechnet werden / THEN sind die verlaengerten Stunden „mittel“ (EU_REST), die
    Primaerstunden bleiben „kein Gewitter“ aus der Blitzdichte.
    RED heute: verlaengerte Stunden ohne Blitzpotenzial."""
    from providers import meteofrance
    from providers.thunder_window_cache import ThunderWindowCache
    from tests.helpers.gewitterquellen import fr_datei, fr_server

    monkeypatch.setattr(meteofrance, "get_shared_thunder_window_cache", ThunderWindowCache)
    inhalt = fr_datei(0.0)
    with freeze_time("2026-12-16T13:20:00+00:00", tick=True):
        reihe = reihe_ab_jetzt(3, 2 * PRIMAER_H)
        with dienste(monkeypatch, eu=nur_lpi(lambda _a: 60.0), eu_orte=[KORSIKA]), \
                fr_server(monkeypatch, lambda _lauf, _zeit: inhalt):
            anreichern(reihe, KORSIKA)

    belegt = [dp for dp in reihe.data if dp.lightning_density_per_km2_3h is not None]
    assert belegt and all(dp.thunder_level == ThunderLevel.NONE for dp in belegt), (
        "Vorbedingung/Schutz: Météo-France belegt den Anfang mit Blitzdichte 0")
    letzte = max(i for i, dp in enumerate(reihe.data)
                 if dp.lightning_density_per_km2_3h is not None)
    schwanz = reihe.data[letzte + 1:]
    assert schwanz, "Vorbedingung: Reihe reicht ueber die Météo-France-Stunden hinaus"
    assert [dp.lightning_potential_lpi_jkg for dp in schwanz] == [60.0] * len(schwanz)
    assert {dp.thunder_level for dp in schwanz} == {ThunderLevel.MED}
    assert all(getattr(dp, BLITZDICHTE) is not None for dp in reihe.data[:letzte + 1])


# ---------------------------------------------------------------------------
# AC-10: Budget-Ende der Verlaengerung
# ---------------------------------------------------------------------------

def test_ac10_budget_ende_trifft_nur_die_hintersten_stunden(monkeypatch):
    """AC-10: GIVEN ein langsamer ICON-EU-Dienst (0,15 s je Datei) und ein klein gesetztes
    Verlaengerungs-Budget (0,8 s) / WHEN eine 48-h-Reihe in Berlin angereichert wird /
    THEN sind die vorderen Schwanzstunden belegt, nur die hintersten `thunder_gap`
    (zusammenhaengend bis zum Ende), die ICON-D2-Werte unveraendert und ohne Luecke.
    RED heute: `VERLAENGERUNG_DEADLINE_SECONDS` fehlt / Schwanz ohne Wert."""
    from providers import dwd_eu

    monkeypatch.setattr(dwd_eu, "VERLAENGERUNG_DEADLINE_SECONDS", 0.8)
    with dienste(monkeypatch, de=60.0, eu=nur_lpi(lambda _a: 40.0), de_orte=[BERLIN],
                 eu_orte=[BERLIN], eu_verzoegerung_s=0.15):
        reihe = anreichern(reihe_ab_jetzt(3, 2 * PRIMAER_H), BERLIN)

    primaer, schwanz = _teile(reihe)
    assert [dp.lightning_potential_max_lpi_jkg for dp in primaer] == [60.0] * PRIMAER_H
    assert not any(dp.thunder_gap for dp in primaer), "Primaerquelle vom Budget getroffen"
    belegt = [dp.lightning_potential_lpi_jkg == 40.0 for dp in schwanz]
    luecke = [bool(dp.thunder_gap) for dp in schwanz]
    assert belegt[0], "Die vorderste Schwanzstunde ist nicht belegt"
    assert any(luecke), "Budget-Ende hinterlaesst keine sichtbare Luecke (`?`)"
    erste = luecke.index(True)
    assert luecke == [False] * erste + [True] * (len(schwanz) - erste), (
        f"Luecken nicht nur am Ende: {luecke}")
    assert belegt == [True] * erste + [False] * (len(schwanz) - erste)
    assert herkunft(reihe) == set(stunden(reihe)[PRIMAER_H:PRIMAER_H + erste])


# ---------------------------------------------------------------------------
# AC-11: Ort ausserhalb des ICON-EU-Gitters
# ---------------------------------------------------------------------------

def test_ac11_tokio_unveraendert_hoechstens_ein_abruf(monkeypatch):
    """AC-11: GIVEN Tokio (ICON-EU ist zustaendig, das Gitter deckt den Ort aber nicht)
    / WHEN eine 48-h-Reihe angereichert wird / THEN bleibt sie wie vorher (kein
    Blitzpotenzial, keine Luecke, kein Ausfall), und die Verlaengerung kostet hoechstens
    EINEN `lpi_con_max`-Abruf mehr als die Primaerabrufe (dieselben Offsets fuer jede
    Groesse, also so viele wie `cape_ml`).
    RED heute: `extension_lpi_hours` fehlt."""
    with dienste(monkeypatch, eu=nur_lpi(lambda _a: 50.0), eu_orte=[BERLIN]) as d:
        reihe = anreichern(reihe_ab_jetzt(3, 2 * PRIMAER_H), TOKIO)
        lpi = len(lpi_abrufe(d.eu))
        cape = len([a for a in d.eu.datenabrufe if a.param == "cape_ml"])

    assert cape > 0, "Vorbedingung: die Primaerquelle wurde gefragt"
    assert all(getattr(dp, f) is None for dp in reihe.data for f in LEITFELDER)
    assert not any(dp.thunder_gap for dp in reihe.data)
    assert not reihe.meta.thunder_unavailable
    assert reihe.meta.extension_lpi_hours == []
    assert lpi <= cape + 1, f"Verlaengerung fuer Tokio: {lpi - cape} Abrufe (hoechstens 1)"


# ---------------------------------------------------------------------------
# AC-12: eu_direct oeffnet die eigene Reichweite
# ---------------------------------------------------------------------------

def test_ac12_eu_direct_reihe_96h_ganz_belegt(monkeypatch):
    """AC-12: GIVEN eine 96-h-Reihe in den Abruzzen (Primaerquelle selbst ICON-EU) /
    WHEN der Anschluss laeuft / THEN traegt jede der 96 Stunden ICON-EU-Blitzpotenzial,
    also weit ueber den 24-Offset-Deckel hinaus, ohne Luecke und ohne Ausfallmerkmal.
    RED heute: nur die ersten 24 Stunden belegt."""
    with dienste(monkeypatch, eu=nur_lpi(lambda _a: 50.0), eu_orte=[ABRUZZEN]):
        reihe = anreichern(reihe_ab_jetzt(3, 96), ABRUZZEN)

    werte = [dp.lightning_potential_lpi_jkg for dp in reihe.data]
    assert werte[:PRIMAER_H] == [50.0] * PRIMAER_H, "Vorbedingung: Primaerabruf liefert"
    fehlend = [i for i, w in enumerate(werte) if w is None]
    assert fehlend == [], f"Stunden ohne Blitzpotenzial (Index ab Reihenbeginn): {fehlend}"
    assert not any(dp.thunder_gap for dp in reihe.data)
    assert _fallback(reihe.meta) == (None, None, [], False)
    assert {dp.thunder_level for dp in reihe.data} == {ThunderLevel.MED}
