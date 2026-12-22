"""TDD RED -- Aequivalenz DWD-Paket gegen zeitgleiche MeteoAlarm-DE-Aufnahme
(Issue #3842, Test 2, AC-2).

SPEC: docs/specs/modules/feat_3842_dwd_warnungen_direkt.md (Test 2, AC-2;
      Muster ``test_meteoalarm_feed_aequivalenz_snapshots.py``, #2266)
FIXTURES: tests/fixtures/dwd_cap/README.md -- DWD-ZIP und MeteoAlarm-Feed
      Deutschland, im Abstand von Sekunden am 2026-12-13 07:04 UTC abgerufen.

Fuer JEDE Warnzelle der Stichprobe (je ein verifizierter Punkt) liefern beide
Wege ihre Warnungen ueber den echten ``fetch()`` der jeweiligen Quelle:

- neuer Weg: ``DwdCapSource`` gegen den lokalen Server mit dem eingefrorenen ZIP;
- bisheriger Weg: ``MeteoAlarmFeedSource("DE")`` ueber den echten
  Cache-Treffer-Zweig von ``warn_egress.cached_fetch`` mit der Aufnahme.

Verglichen wird die Warnungs-Identitaet ``official_alert_state_key`` (dazu
Stufe, Text und Sprachbloecke bei gleichem Schluessel). Abweichungen sind nur
in namentlich ausgewiesenen, erklaerten Klassen erlaubt; die Klassifikation
liest dafuer die ROHDATEN der Fixtures (``sent``, Zeitraum), nicht die
Implementierung:

- ``zeitversatz``: der DWD-Eintrag wurde NACH der neuesten MeteoAlarm-Meldung
  der Aufnahme (``MA_NEWEST_SENT``) ausgegeben -- bzw. ein aktiver
  MeteoAlarm-Eintrag ist im DWD-Paket durch eine juengere Meldung derselben
  Gruppe ersetzt.
- ``meteoalarm_abgelaufen``: MeteoAlarm fuehrt abgelaufene Warnungen weiter
  (``valid_to`` <= Abrufzeitpunkt).
- ``meteoalarm_allclear``: Aufhebungen verwirft der geteilte Mapper auf beiden
  Wegen; sie werden nur gezaehlt und ausgewiesen.

Jede andere Abweichung laesst den Test scheitern.

RED-Grund: ``services.official_alerts.dwd_cap`` existiert nicht.
"""
from __future__ import annotations

import pytest

from tests.tdd._dwd_cap_fixtures import (
    MA_NEWEST_SENT, T_SNAPSHOT, ZELLEN_PUNKTE, caches_leeren, dwd_auf_server,
    dwd_zip_bytes, ma_codes, ma_de_info, ma_feed_de, ma_feed_vorbelegen, ma_zellen,
    roh_dwd_je_zelle, warn_server,
)

#: Mindestzahl gleicher Schluessel ueber alle Zellen (Befund der Aufnahme,
#: README) -- schuetzt gegen einen leeren, trivial "gleichen" Vergleich.
_MIN_GLEICHE = 25


@pytest.fixture(autouse=True)
def _saubere_caches():
    caches_leeren()
    yield
    caches_leeren()


def _ma_roh_je_zelle(feed: dict) -> dict[str, list[dict]]:
    from datetime import datetime

    out: dict[str, list[dict]] = {}
    for w in feed["warnings"]:
        alert = w["alert"]
        info = ma_de_info(alert)
        for zelle in ma_zellen(alert):
            out.setdefault(zelle, []).append({
                "group": ma_codes(alert).get("GROUP"),
                "onset": datetime.fromisoformat(info["onset"]),
                "expires": datetime.fromisoformat(info["expires"]) if info.get("expires") else None,
                "sent": datetime.fromisoformat(alert["sent"]),
                "allclear": "AllClear" in (info.get("responseType") or []),
            })
    return out


def _klasse_dwd_only(alert, roh: list[dict]):
    treffer = [r for r in roh if r["onset"] == alert.valid_from and r["expires"] == alert.valid_to]
    if treffer and min(r["sent"] for r in treffer) > MA_NEWEST_SENT:
        return "zeitversatz"
    return None


def _klasse_ma_only(alert, ma_roh: list[dict], dwd_roh: list[dict]):
    if alert.valid_to is not None and alert.valid_to <= T_SNAPSHOT:
        return "meteoalarm_abgelaufen"
    quellen = [r for r in ma_roh if r["onset"] == alert.valid_from and r["expires"] == alert.valid_to]
    for q in quellen:
        if any(d["group"] == q["group"] and d["sent"] > q["sent"] for d in dwd_roh):
            return "zeitversatz"
    return None


def test_t2_identitaet_je_warnzelle_gleich_abweichungen_nur_erklaerte_klassen(monkeypatch):
    """AC-2 (Test 2).
    GIVEN die zeitgleich aufgezeichneten Quellen (DWD-ZIP und MeteoAlarm-DE)
    WHEN  fuer jede Warnzelle der Stichprobe die Identitaetsschluessel
          ``official_alert_state_key`` beider Wege gebildet werden
    THEN  sind sie je Warnzelle gleich (bei gleichem Schluessel auch Stufe, Text
          und Sprachbloecke); jede Abweichung gehoert zu einer namentlich
          ausgewiesenen erklaerten Klasse, eine unerklaerte laesst den Test
          scheitern.
    """
    from output.renderers.alert.official_alerts import official_alert_state_key
    from services.official_alerts import dwd_zones, warn_egress
    from services.official_alerts.meteoalarm_feed import MeteoAlarmFeedSource

    ma_feed = ma_feed_de()
    ma_roh = _ma_roh_je_zelle(ma_feed)
    dwd_roh = roh_dwd_je_zelle()
    ma_feed_vorbelegen("DE", ma_feed)
    ma_quelle = MeteoAlarmFeedSource("DE")

    with warn_server() as server:
        dwd_cap = dwd_auf_server(monkeypatch, server)
        server.dwd(dwd_zip_bytes())
        dwd_quelle = dwd_cap.DwdCapSource()

        gleich = 0
        erklaert: dict[str, list[str]] = {
            "zeitversatz": [], "meteoalarm_abgelaufen": [], "meteoalarm_allclear": []}
        unerklaert: list[str] = []
        werte_abweichung: list[str] = []
        for zelle, punkt in ZELLEN_PUNKTE.items():
            assert dwd_zones.warncell_at(*punkt) == zelle, f"Pruefpunkt {punkt} liegt nicht in {zelle}"
            with warn_egress.observe_fetch_failure() as status:
                dwd = {official_alert_state_key(a): a for a in dwd_quelle.fetch(*punkt)}
            assert status["failed"] is False, f"{zelle}: DWD-Abruf gescheitert"
            ma = {official_alert_state_key(a): a for a in ma_quelle.fetch(*punkt)}

            for key in dwd.keys() & ma.keys():
                gleich += 1
                d, m = dwd[key], ma[key]
                if (d.level, d.label, d.label_by_lang) != (m.level, m.label, m.label_by_lang):
                    werte_abweichung.append(
                        f"{zelle} {key}: DWD {(d.level, d.label, d.label_by_lang)} "
                        f"!= MA {(m.level, m.label, m.label_by_lang)}")
            for key in sorted(dwd.keys() - ma.keys()):
                klasse = _klasse_dwd_only(dwd[key], dwd_roh.get(zelle, []))
                (erklaert[klasse] if klasse else unerklaert).append(f"{zelle} nur DWD {key}")
            for key in sorted(ma.keys() - dwd.keys()):
                klasse = _klasse_ma_only(ma[key], ma_roh.get(zelle, []), dwd_roh.get(zelle, []))
                (erklaert[klasse] if klasse else unerklaert).append(f"{zelle} nur MeteoAlarm {key}")
            erklaert["meteoalarm_allclear"].extend(
                f"{zelle} MeteoAlarm-Aufhebung {r['onset'].isoformat()}"
                for r in ma_roh.get(zelle, []) if r["allclear"])

    bericht = "\n".join(f"  {k}: {len(v)}" for k, v in erklaert.items())
    print(f"Aequivalenz DWD/MeteoAlarm: {gleich} gleiche Schluessel\n{bericht}")
    for k, v in erklaert.items():
        for zeile in v:
            print(f"  [{k}] {zeile}")

    assert not unerklaert, "Unerklaerte Abweichung(en):\n" + "\n".join(unerklaert)
    assert not werte_abweichung, "Gleiche Identitaet, abweichende Werte:\n" + "\n".join(werte_abweichung)
    assert gleich >= _MIN_GLEICHE, f"nur {gleich} gleiche Schluessel -- Vergleich zu duenn"
    assert len(erklaert["zeitversatz"]) == 2, (
        "Befund der Aufnahme: genau die zwei DWD-Meldungen von 08:03 (Weissenburg-Gunzenhausen, "
        f"Fulda) fehlen bei MeteoAlarm: {erklaert['zeitversatz']}")
