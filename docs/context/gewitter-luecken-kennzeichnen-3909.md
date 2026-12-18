# Kontext #3909: Teilausfall der Gewitterquelle im Bericht kennzeichnen

Stand: main nach #3903 (a44ccda69). Quelle der Analyse: docs/context/feat-3903-gewitter-luecken-sichtbar.md, Spec docs/specs/modules/feat_3903_gewitter_ausfall_sichtbar.md.

## Ist
- Fehlt für einzelne Stunden der Gewitterwert (Abruf gescheitert, Zeitbudget leer, Reichweite), steht `–` ohne Hinweis. `thunder_enrichment._fetch_primaerquelle` (~482-546) bucht „ok“, `_wende_eintraege_an` (~500) überspringt `None`-Werte.
- Provider geben leere Werte für drei Ursachen gleich zurück: Abruffehler, Budget-Ende, Reichweitenende (`dwd.py` Budget `_BUDGET_ENDE`/`_thunder_budget_erschoepft` ~503-506, Abbruch 808-836, Totalausfall 897; `dwd_eu.py` 232-276, 373-401, 446, 855; `meteofrance.py` 305/314, 753/819, 855, 970/992).

## Schon vorhanden (#3903), wird wiederverwendet
- Merkmal `ForecastDataPoint.thunder_gap`, `SegmentWeatherSummary.thunder_gap` (`src/app/models.py:250,494`), gesetzt bisher nur bei Totalausfall über `markiere_ausfall`/`_melde_ausfall` (`thunder_enrichment.py:~474-490`).
- Geteilte `?`-Regel `mit_luecke()` (`src/app/thunder_scale.py:47`), in `metric_format.py`, `narrow.py`, `compare_html.py`, `thunder_branch.py`, `tokens/builder.py`, `trip_report.py` schon verdrahtet, Orte- und Trip-Pfad.
- Satz unter den Werten: `fallback_notice.gewitter_luecken_satz` (270) mit den Texten `mail.fallback.gewitter_fehlt` / `gewitter_luecke_folgetage`; Trip `trip_gewitter_satz`, Orte `ort_gewitter_satz`; `_gewitter_luecke` (289) wertet schon `dp.thunder_gap` aus.
- Spec #3903 sagt ausdrücklich: #3909 setzt dasselbe Merkmal je Stunde, Renderer sollen sich dafür kaum ändern.

## Lücken für #3909
1. Merkmal je Stunde setzen: nach dem Füllen der Reihe jede Stunde markieren, deren Leitsignal (ICON-D2 `lpi_max`, ICON-EU `lpi`, Météo-France Blitzdichte) `None` ist, ausgenommen Stunden hinter der Reichweite (auch nach Rückfall auf älteren Lauf, #3908), Orte außerhalb des Gitters, und Stunden, die die Vertretung gefüllt hat. Fehlender Hagel/Kumulations-Anker ist keine Lücke.
2. Provider müssen Abruffehler/Budget-Ende von Reichweite unterscheiden können (heute nicht).
3. Teilausfall im Journal nicht als „ok“ buchen (Betriebssicht).
4. Neuer Satz mit Stundenfenstern („heute 12–16 Uhr und Sa, So ohne Daten, Einschätzung dort nur aus der Grundvorhersage“): Katalogtexte DE/EN neu, Zeitfenster-Bildung aus Stunden (aufeinanderfolgende Stunden zusammenfassen), Tage als Kürzel. Heute kennt der Satz nur „ganz“ und „Folgetage“.
5. Randfall: verschmolzene Ankunftsstunde, Regel in Kommentar von #3909; Risiko-Punkt-Nebenbefund #3910.

## Tests (vorhanden)
tests/unit/test_gewitter_ausfall_sichtbar_3903.py, test_thunder_budget_and_failsoft.py, test_thunder_additive_enrichment_health.py, test_fallback_notice.py, test_dwd_thunder_*.py, test_dwd_eu_thunder_*.py, test_meteofrance_direct_fallback.py, tests/tdd/test_thunder_enrichment_health_journal.py.

## Risiken
- ADR-0140/0141 (Reichweite/Gitter keine Lücke), ADR-0095 Kanalparität, Zweisprachigkeit (nur Katalog), Premium-SMS/SMS tragen nur das `?` (kein Satz).
- Umfang wahrscheinlich über 250 Zeilen App-Code: Aufteilung in Analyse prüfen.

## Analysis

**Art:** Feature (Erweiterung von #3903). **Risiko:** Mittel: Kunden sehen es in allen vier Kanälen, aber Merkmal und Renderer-Verdrahtung stehen; Fehlalarm-Gefahr (falsches `?`) ist das Hauptrisiko.

### Kernentscheidung: wie wird eine Lücke von „keine Daten vorgesehen“ getrennt?
Die Anbieter liefern heute `{Offset: Wert|None}`, `None` bedeutet Abruffehler, Budget-Ende, Reichweitenende, Maske/NaN (außerhalb Gitter) gleichermaßen. Der Aufrufer kann sie nicht unterscheiden; nur der Anbieter weiß es (dwd.py: `_BUDGET_ENDE`, Fehlerzähler `zustand["fehlgeschlagen"]`; dwd_eu: vier None-Fälle; meteofrance: Budget in 753/819/858).

| Variante | Prinzip | Aufwand | Risiko |
|---|---|---|---|
| **A (empfohlen)** | Anbieter melden die Menge der Fehl-Offsets (Abruffehler + Budget-Ende, nie Maske/Reichweite) über einen kleinen Rückgabetyp (dict mit Attribut `luecken`); Anreicherung markiert genau diese Stunden mit `thunder_gap=True`, nur wo auch keine Vertretung/kein anderes Leitsignal gefüllt hat | je Anbieter ~15-25 Zeilen + Anreicherung ~40 | niedrig: Altaufrufer lesen das dict unverändert |
| B | Anreicherung leitet Lücken selbst ab: `None` zwischen gelieferten Werten = Lücke | ~40 Zeilen | hoch: Budget-Abbruch am Ende (Rest `None`/fehlend) bleibt unerkannt; Maske mitten im Gitter falsch positiv |
| C | Reichweite je Modell als Konstante, alles darin ohne Wert = Lücke | ~30 Zeilen | hoch: ist #3908, Vorwegnahme; Maske/Gitterrand falsch positiv |

Empfehlung A. Kippen würde ADR-0140/0141 nicht (Reichweite/Gitter bleiben ausdrücklich keine Lücke); eine Variante B wäre nur sinnvoll, wenn Anbieter-Änderungen am Provider-Vertrag ausgeschlossen werden.

### Weitere Bausteine
1. Leitsignal: ICON-D2 `lpi_max`, ICON-EU `lpi`, Météo-France Blitzdichte entscheiden; fehlender Hagel/Kumulations-Anker nie Lücke.
2. Vertretung (`_fetch_primaerquelle`): Stunde, die die Vertretung füllt, ist keine Lücke; Teilausfall nicht als „ok“, sondern eigener Journalausgang (Betriebssicht, ein Eintrag je Störung, kein neues Alarmieren).
3. Satz: `gewitter_luecken_satz` bekommt Stundenfenster („heute 12–16 Uhr“) und Folgetage („Sa, So“) aus den Punkten; neuer Katalogtext DE/EN (`mail.fallback.gewitter_luecke_stunden`), SMS und Premium-SMS tragen nur das `?`, kein Satz.
4. Stunden zusammenfassen: aufeinanderfolgende Stunden zu einem Fenster; Randfall verschmolzene Ankunftsstunde (Kommentar in #3909), Risiko-Punkt-Nebenbefund #3910.

### Umfang und Aufteilung (Grenzen je Änderung)
Schätzung App-Code: Anreicherung 50 + Rückgabetyp 20 + 3 Anbieter je ~20 + Satz/Katalog 60 = ca. 190-230 Zeilen, aber 6-8 Dateien (über dem Dateilimit von 5). Vorschlag: #3909 = Mechanismus (Rückgabetyp, Anreicherung, Journal, Satz, Katalog) plus ICON-D2 (`dwd.py`) = 5 Dateien; ICON-EU und Météo-France als eigene Folge-Issues im selben Epic. Alternative: alles in #3909 mit überschrittenem Dateilimit (nur mit PO-Ja).

### PO-Entscheidung 2026-12-18
Kein Teilen: alle drei Quellen (ICON-D2, ICON-EU, Météo-France) in #3909, Dateilimit bewusst überschritten (6-8 Dateien, ca. 200-230 Zeilen App-Code). Umsetzung bleibt Variante A.
