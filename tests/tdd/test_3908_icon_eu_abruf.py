"""TDD RED -- #3908: ICON-EU-Abruf nur `lpi_con_max` fuer den Schwanz hinter der Primaerquelle.

Spec: docs/specs/modules/ausblick_blitzpotenzial_icon_eu.md (AC-7, AC-8, AC-9, AC-10, AC-11)

Der echte `DwdEuDirectProvider` spricht mit einem lokalen HTTP-Dienst im Adressschema der
neuen Ablage (`tests/_dwd_neue_ablage.py`); ersetzt ist nur `dwd_eu.BASE_URL`. Datei-
und Laufwahl sind reine Funktionen. Kein Mock()/patch().

=========================================================================================
Vertrag fuer Phase 6 (diese Datei legt ihn fest; alles in `providers/dwd_eu.py`)
=========================================================================================
- `_verlaengerungs_datei(ttt: int) -> Optional[int]`: Zeitschritt der Datei, deren Wert
  fuer den Ziel-Zeitschritt `ttt` (Stunden ab Lauf) gilt. `ttt <= 48` -> `ttt`;
  49..78 -> naechstes Vielfaches von 3 (>= ttt); 79..120 -> naechstes Vielfaches von 6;
  `> 120` -> `None` (Reichweite, keine Luecke).
- `_hauptlauf_kandidaten(now: datetime) -> List[datetime]`: `[juengster Hauptlauf
  (00/06/12/18 UTC) <= now - THUNDER_RUN_SAFETY_HOURS, der Hauptlauf davor]`, UTC-bewusst.
- `VERLAENGERUNG_DEADLINE_SECONDS: float` (~40 s), eigenes Budget, zur Aufrufzeit aus dem
  Modul gelesen; `THUNDER_FETCH_DEADLINE_SECONDS` (Primaerabruf) bleibt 25,0.
- `DwdEuDirectProvider.fetch_lpi_verlaengerung(location, basis: datetime,
  offsets: Sequence[int], jetzt: Optional[datetime] = None) -> ThunderSignale`
  * holt NUR `lpi_con_max`; Zielzeit je Offset = `basis + offset h` (basis UTC-bewusst,
    wie `von` im Anschluss), Lauf aus `_hauptlauf_kandidaten(jetzt or now)`; 404 vor dem
    ersten Erfolg -> Rueckfall auf den zweiten Kandidaten; 03/09/15/21 nie.
  * Offsets aufsteigend; je Datei hoechstens EIN Abruf, ihr Wert gilt fuer jeden Offset,
    der auf sie faellt (Fensterwert).
  * Rueckgabe `{offset: Wert|None}`; `luecken` = Offsets ohne Wert wegen Abruffehler oder
    Budget-Ende (`VERLAENGERUNG_DEADLINE_SECONDS`, vor JEDEM Dateiabruf geprueft).
    Reichweite (`_verlaengerungs_datei` = None) und Maske sind nie Luecke.
  * Liefert der erste gelesene Wert Maske/`None` (Ort ausserhalb des Gitters): keine
    weiteren Abrufe, alle Offsets `None`, keine Luecke.
  * wirft nie.
=========================================================================================
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from tests.tdd._3908_helfer import BERLIN, TOKIO, dienste, lpi_abrufe, nur_lpi

pytestmark = pytest.mark.timeout(60)

UTC = timezone.utc
JETZT = datetime(2026, 12, 18, 17, 30, tzinfo=UTC)
LAUF_06Z = datetime(2026, 12, 18, 6, tzinfo=UTC)
LAUF_00Z = datetime(2026, 12, 18, 0, tzinfo=UTC)


def _modul():
    from providers import dwd_eu

    return dwd_eu


def _abrufen(ort, offsets, *, basis=LAUF_06Z, jetzt=JETZT):
    return _modul().DwdEuDirectProvider().fetch_lpi_verlaengerung(
        ort, basis, list(offsets), jetzt=jetzt)


# ---------------------------------------------------------------------------
# AC-7: Dateiwahl
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("ttt, datei", [
    (24, 24), (48, 48), (49, 51), (50, 51), (78, 78), (79, 84), (84, 84), (120, 120),
    (121, None),
])
def test_ac7_dateiwahl_tabelle(ttt, datei):
    """AC-7: GIVEN Ziel-Offsets 24, 48, 49, 50, 78, 79, 84, 120, 121 / WHEN die ICON-EU-
    Datei gewaehlt wird / THEN 24, 48, 51, 51, 78, 84, 84, 120 bzw. `None` (Reichweite).
    RED heute: `_verlaengerungs_datei` fehlt."""
    assert _modul()._verlaengerungs_datei(ttt) == datei


def test_ac7_dateiwahl_rundet_immer_auf_das_eigene_fenster_auf():
    """AC-7: GIVEN jeder Ziel-Offset 1..130 / WHEN die Datei gewaehlt wird / THEN ist sie
    nie frueher als das Ziel (Fensterwert = Maximum bis zur Datei), stuendlich bis 48,
    im Dreier-Raster bis 78, im Sechser-Raster bis 120, danach keine.
    RED heute: `_verlaengerungs_datei` fehlt."""
    wahl = _modul()._verlaengerungs_datei
    for ttt in range(1, 131):
        datei = wahl(ttt)
        if ttt > 120:
            assert datei is None, ttt
            continue
        raster = 1 if ttt <= 48 else 3 if ttt <= 78 else 6
        assert datei is not None and datei % raster == 0, (ttt, datei)
        assert ttt <= datei < ttt + raster, (ttt, datei)


def test_ac7_offset_jenseits_120_ist_reichweite_ohne_luecke_und_ohne_abruf(monkeypatch):
    """AC-7: GIVEN Ziel-Offsets 119..123 ab dem Lauf / WHEN abgerufen wird / THEN haben
    121..123 keinen Wert, sind KEINE Luecke, und keine Datei ueber 120 wird angefragt.
    RED heute: `fetch_lpi_verlaengerung` fehlt."""
    with dienste(monkeypatch, eu=nur_lpi(lambda _a: 30.0), eu_orte=[BERLIN]) as d:
        werte = _abrufen(BERLIN, range(119, 124))
    assert [werte.get(o) for o in range(119, 124)] == [30.0, 30.0, None, None, None]
    assert not werte.luecken
    assert max(a.stunde for a in lpi_abrufe(d.eu)) == 120


# ---------------------------------------------------------------------------
# AC-8: Hauptlaufwahl
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("jetzt, erwartet", [
    (JETZT, [LAUF_06Z, LAUF_00Z]),
    (datetime(2026, 12, 18, 18, 0, tzinfo=UTC),
     [datetime(2026, 12, 18, 12, tzinfo=UTC), LAUF_06Z]),
    (datetime(2026, 12, 18, 5, 59, tzinfo=UTC),
     [datetime(2026, 12, 17, 18, tzinfo=UTC), datetime(2026, 12, 17, 12, tzinfo=UTC)]),
])
def test_ac8_hauptlaufwahl_rein(jetzt, erwartet):
    """AC-8: GIVEN jetzt = 18.12.2026 17:30 UTC (und zwei Randzeitpunkte) / WHEN der Lauf
    gewaehlt wird / THEN zuerst der juengste Hauptlauf <= jetzt - 6 h (06Z), danach der
    vorige Hauptlauf (00Z).
    RED heute: `_hauptlauf_kandidaten` fehlt."""
    assert _modul()._hauptlauf_kandidaten(jetzt) == erwartet


def test_ac8_nie_ein_zwischenlauf():
    """AC-8: GIVEN jeder Zeitpunkt eines Tages im 10-Minuten-Raster / WHEN die Laeufe
    gewaehlt werden / THEN ist keiner ein Lauf 03/09/15/21 (die reichen nur bis +51) und
    jeder liegt mindestens 6 h vor jetzt.
    RED heute: `_hauptlauf_kandidaten` fehlt."""
    for minute in range(0, 24 * 60, 10):
        jetzt = datetime(2026, 12, 18, tzinfo=UTC) + timedelta(minutes=minute)
        laeufe = _modul()._hauptlauf_kandidaten(jetzt)
        assert len(laeufe) == 2 and laeufe[0] - laeufe[1] == timedelta(hours=6), laeufe
        for lauf in laeufe:
            assert lauf.hour % 6 == 0 and (lauf.minute, lauf.second) == (0, 0), (jetzt, lauf)
            assert jetzt - lauf >= timedelta(hours=6), (jetzt, lauf)


def test_ac8_404_fuer_06z_faellt_auf_00z_zurueck(monkeypatch):
    """AC-8: GIVEN jetzt = 17:30 UTC und der Lauf 06Z antwortet nur mit 404 / WHEN der
    Schwanz abgerufen wird / THEN kommen die Werte aus dem Lauf 00Z (Zeitschritt um 6 h
    groesser), ohne dass je ein Zwischenlauf (03/09/15/21) angefragt wird.
    RED heute: `fetch_lpi_verlaengerung` fehlt."""
    def lpi(abruf):
        return None if abruf.lauf == "2026121806" else float(abruf.stunde)

    with dienste(monkeypatch, eu=nur_lpi(lpi), eu_orte=[BERLIN]) as d:
        werte = _abrufen(BERLIN, [30, 31])
    laeufe = [a.lauf for a in lpi_abrufe(d.eu)]
    assert laeufe[0] == "2026121806" and set(laeufe[1:]) == {"2026121800"}, laeufe
    assert {int(lauf[-2:]) % 6 for lauf in laeufe} == {0}
    assert dict(werte) == {30: 36.0, 31: 37.0}, "Wert nicht aus dem Lauf 00Z (Zeitschritt +6)"
    assert not werte.luecken


# ---------------------------------------------------------------------------
# AC-9: Fensterwert gilt fuer jede Stunde seines Fensters
# ---------------------------------------------------------------------------

def test_ac9_fensterwert_verteilt_und_tagesmaximum_gleich_dateimaximum(monkeypatch):
    """AC-9: GIVEN Dateiwerte 75 -> 11, 78 -> 10, 81 -> 30, 84 -> 40 J/kg (Lauf 06Z) /
    WHEN die Stunden 73..84 abgerufen werden / THEN tragen 73..75 den Wert der Datei 75,
    76..78 den der Datei 78 und JEDE Stunde 79..84 den der Datei 84; jede Datei wird
    hoechstens einmal geholt (81 gar nicht), und das Maximum ueber die Stunden ist das
    Maximum der verwendeten Dateien.
    RED heute: `fetch_lpi_verlaengerung` fehlt."""
    dateiwert = {75: 11.0, 78: 10.0, 81: 30.0, 84: 40.0}
    with dienste(monkeypatch, eu=nur_lpi(lambda a: dateiwert.get(a.stunde, 99.0)),
                 eu_orte=[BERLIN]) as d:
        werte = _abrufen(BERLIN, range(73, 85))
    geholt = [a.stunde for a in lpi_abrufe(d.eu)]
    assert sorted(geholt) == [75, 78, 84], geholt
    assert dict(werte) == {**dict.fromkeys(range(73, 76), 11.0),
                           **dict.fromkeys(range(76, 79), 10.0),
                           **dict.fromkeys(range(79, 85), 40.0)}
    assert max(werte.values()) == max(dateiwert[s] for s in geholt)
    assert not werte.luecken


# ---------------------------------------------------------------------------
# AC-10: eigenes Budget, Budget-Ende nur am Ende
# ---------------------------------------------------------------------------

def test_ac10_eigenes_budget_hergeleitet_primaerbudget_unveraendert():
    """AC-10: GIVEN die Budgets von ICON-EU / WHEN die Verlaengerung ihr eigenes bekommt /
    THEN liegt es bei rund 40 s (~41 Dateien x 0,85 s plus Retry-Puffer), und das Budget
    des Primaerabrufs bleibt 25 s.
    RED heute: `VERLAENGERUNG_DEADLINE_SECONDS` fehlt."""
    modul = _modul()
    assert 35.0 <= modul.VERLAENGERUNG_DEADLINE_SECONDS <= 45.0
    assert modul.THUNDER_FETCH_DEADLINE_SECONDS == 25.0


def test_ac10_budget_ende_luecke_nur_am_ende_aufsteigend(monkeypatch):
    """AC-10: GIVEN ein langsamer Dienst (0,15 s je Datei) und ein Verlaengerungs-Budget
    von 0,6 s / WHEN 24 Stunden (25..48, je eine Datei) abgerufen werden / THEN wird
    aufsteigend geholt, die vorderen Offsets tragen Werte, und genau die hinteren ab dem
    Abbruch sind Luecke.
    RED heute: `VERLAENGERUNG_DEADLINE_SECONDS`/`fetch_lpi_verlaengerung` fehlen."""
    modul = _modul()
    monkeypatch.setattr(modul, "VERLAENGERUNG_DEADLINE_SECONDS", 0.6)
    offsets = list(range(25, 49))
    with dienste(monkeypatch, eu=nur_lpi(lambda _a: 30.0), eu_orte=[BERLIN],
                 eu_verzoegerung_s=0.15) as d:
        werte = _abrufen(BERLIN, offsets)
    geholt = [a.stunde for a in lpi_abrufe(d.eu)]
    assert geholt == sorted(geholt), f"nicht aufsteigend: {geholt}"
    belegt = [o for o in offsets if werte.get(o) is not None]
    assert belegt and belegt == offsets[:len(belegt)], belegt
    assert len(belegt) < len(offsets), "Budget greift nicht"
    assert set(werte.luecken) == set(offsets[len(belegt):])


# ---------------------------------------------------------------------------
# AC-11: ausserhalb des Gitters
# ---------------------------------------------------------------------------

def test_ac11_ausserhalb_des_gitters_hoechstens_ein_abruf(monkeypatch):
    """AC-11: GIVEN Tokio (ausserhalb des ICON-EU-Gitters) / WHEN 72 Stunden abgerufen
    werden / THEN gibt es hoechstens EINEN Datenabruf, keinen Wert und keine Luecke.
    RED heute: `fetch_lpi_verlaengerung` fehlt."""
    with dienste(monkeypatch, eu=nur_lpi(lambda _a: 50.0), eu_orte=[BERLIN]) as d:
        werte = _abrufen(TOKIO, range(25, 97))
    assert len(lpi_abrufe(d.eu)) <= 1
    assert all(w is None for w in werte.values())
    assert not werte.luecken
