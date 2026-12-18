---
entity_id: ausblick_blitzpotenzial_icon_eu
type: bugfix
created: 2026-12-18
updated: 2026-12-18
status: implemented
workflow: ausblick-blitzpotenzial-icon-eu
supersedes: []
version: "1.0"
tags: [gewitter, blitzpotenzial, icon-eu, ausblick, orte, trip, "#3908", "#3903"]
---

# Blitzpotenzial der Ausblickstage 2 und 3 aus ICON-EU (#3908)

## Approval

- [ ] Approved

## Purpose

Das Blitzpotenzial (Gewitter-Stufe) endet heute je Abruf nach 24 Stunden (Orte-Reihe) bzw. an der Reichweite der Primärquelle von 48/48/51 Stunden (Trip-Etappen ab etwa +44 h); dahinter beruht `Gewitter` nur auf Wettercode und CAPE. Die Spec legt fest, dass der Gewitter-Anschluss hinter der letzten von der Primärquelle belegten Stunde das Blitzpotenzial still aus ICON-EU (`LPI_CON_MAX`, Hauptläufe bis +120 h) verlängert, damit alle drei Ausblickstage in Orte und Trip darauf beruhen (PO-Entscheidung 2026-12-17, #3903), ohne Hinweis im Bericht (Muster ADR-0141).

## Source

- **File:** `src/providers/thunder_enrichment.py` (Anschluss, Leiter je Stunde), `src/providers/dwd_eu.py` (Abruf), `src/providers/thunder_routing.py` (Quellenname), `src/app/models.py` (Meta)
- **Identifier:** `enrich_thunder`, `_fusioniere_reihe`, `_schwellen_fuer_reihe`, `DwdEuProvider` (neuer Abruf nur `lpi_con_max`), `thunder_verlaengerung_for` (neu), `ForecastMeta.extension_lpi_hours` (neu)

> **Schicht-Hinweis:** Python-Core (`src/providers/`, `src/app/`). Kein Frontend, keine Go-API.

> **Querschnitts-Prüfpunkte:**
> - **Trip/Ortsvergleich-Teilung:** Der Gewitter-Anschluss ist bereits der gemeinsame Baustein von Trip und Orte; es entsteht kein neuer Baustein und keine Komponente mit Pendant, daher keine Pendant-Frage.
> - **Mandantentrennung:** Es werden keine Nutzerdaten bewegt; der Abruf hängt nur an Koordinaten und Zeit. Dennoch AC-13: zwei Nutzer mit verschiedenen Orten bekommen je eigene Reihen ohne Vermischung.
> - **Kanäle:** Die Gewitterstufe gehört zum Briefing-Inhalt in allen vier Kanälen (E-Mail, Telegram, SMS, Premium-SMS) und zu den Gewitter-Alarmen, die dieselben Stufen lesen. Die Änderung sitzt vor allen Renderern; gleicher Inhalt, kein Kanal ausgenommen (ADR-0095).

## Scope

**Enthalten**
- Verlängerung des Blitzpotenzials hinter der letzten von der Primärquelle belegten Stunde aus ICON-EU `LPI_CON_MAX`, in Orte-Reihen (96 h) und Trip-Segmenten.
- Herkunft je Stunde in `ForecastMeta.extension_lpi_hours`, Leiter EU_REST für diese Stunden auch in DE- und FR-Reihen.
- Neues ADR „Blitzpotenzial hinter der Primärquelle still aus ICON-EU“ (ADR-0142) samt Index-Eintrag in `docs/adr/README.md` (Teil des Scopes; `tests/test_adr_index_drift.py`).
- Korrektur der falschen Kommentare in `dwd_eu.py` (`THUNDER_MAX_TIMESTEP`, Modul-Docstring).

**Nicht enthalten**
- CIN bleibt außerhalb (fehlende CIN deckelt CAPE weiterhin auf „leicht“).
- Öffnen der 24-Offset-Deckel und Reichweiten von ICON-D2 (`dwd.py`) und AROME (`meteofrance.py`): mögliches Folge-Issue (Variante C).
- Darstellung, Beschriftung, Ersatzquellen-Hinweis.

## Estimated Scope

- **LoC:** rund 200 App-Code (Grenze 250; bei Überschreitung wird geteilt), Testcode zusätzlich
- **Files:** 4 App-Dateien (`src/providers/dwd_eu.py`, `src/providers/thunder_routing.py`, `src/app/models.py`, `src/providers/thunder_enrichment.py`) plus ADR und Index
- **Effort:** medium

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `enrich_thunder`, `_fusioniere_reihe`, `_schwellen_fuer_reihe` (`thunder_enrichment.py`) | function | Gemeinsamer Anschluss; Leiter je Reihe, hier je Stunde |
| `ForecastMeta.extension_cape_hours` (`models.py`) | field | Vorbild für Herkunft je Stunde (#3901) |
| `thunder_routing` (`_VERTRETUNG`) | module | Gebiet → Quelle; neue Funktion für den Verlängerungsnamen |
| `LPI_THRESHOLDS_JKG`, `lpi_schluessel_fuer_quelle` (`model_registry.py`) | table/function | Leitern DE_ALPEN (1/30/50), EU_REST (7.14/23.81/86.16) |
| `dwd_icon_gitter` | module | ICON-EU-Gitter, Punkt-Zuordnung |
| opendata.dwd.de ICON-EU-Ablage (Struktur seit #3878) | extern | `LPI_CON_MAX`-Dateien, Hauptläufe 00/06/12/18 |
| `_LEITFELDER`, `thunder_gap`, `thunder_unavailable` | Konzept | Belegt/Lücke/Totalausfall (ADR-0140) |
| `comparison_engine.compare_fetch_window` | function | Orte-Fenster 96 h, Ausblickstage aus derselben Reihe |
| `segment_weather.py` | module | Trip-Segmentreihe |
| `weather_metrics.py` (~666) | function | Tageswert = Maximum der Stundenstufen |
| ADR-0141, ADR-0140, ADR-0065, ADR-0047, ADR-0095 | ADR | Modellende kein Ausfall; Lücke nur bei Fehler; Leiter folgt der Quelle; Vertretung nur bei Ausfall; Kanalparität |

## Implementation Details

### Schwanz-Bestimmung (`thunder_enrichment.py`)
- Der Schwanz sind alle Stunden hinter der letzten Stunde mit Leitfeld-Wert (`_LEITFELDER`) bzw. `thunder_gap`. 0,0 zählt als belegt; Maske/NaN mitten in der Reihe bleibt unberührt (ADR-0140/0141). Hat die Primärquelle nichts geliefert (Trip-Etappe ab +44 h), ist die ganze Reihe Schwanz.
- Bei `thunder_unavailable` keine Verlängerung (die Vertretung läuft schon). Die Verlängerung setzt **kein** `fallback_*` und erzeugt keinen Hinweis (ADR-0047 gilt nur für echte Ausfälle); Journal über `PATH_THUNDER_ADDITIVE`.
- Der Quellenname kommt über eine neue Funktion in `thunder_routing` (z. B. `thunder_verlaengerung_for`), weil der Anschluss keinen Providernamen tragen darf (Wächter #1457 S2b AC-8). Für `eu_direct`-Reihen ist die Primärquelle selbst ICON-EU: dort öffnet der Anschluss die eigene Reichweite über denselben Abrufweg.
- Orte außerhalb des ICON-EU-Gitters: der erste Abruf liefert Masken-`None`, es folgen keine weiteren Abrufe; Verhalten unverändert.

### Abruf (`dwd_eu.py`)
- Neuer Abruf nur `lpi_con_max` für gegebene Offsets, aufsteigend. Lauf = jüngster Hauptlauf (00/06/12/18) ≤ jetzt − 6 h, Rückfall auf den vorigen Hauptlauf bei 404 (Läufe 03/09/15/21 reichen nur bis +51).
- Dateiwahl je Ziel-ttt: ≤ 48 → Datei ttt; 49..78 → nächstes Vielfaches von 3; 79..120 → nächstes Vielfaches von 6; > 120 → Reichweite (`None`, keine Lücke).
- Der Fensterwert (Maximum) gilt für jede Stunde seines Fensters: Das Tagesmaximum bleibt korrekt, der Stundenwert ist höchstens zu früh, nie zu niedrig.
- Eigenes Budget der Verlängerung ca. 40 s (≈ 41 Dateien × 0,85 s plus Retry-Puffer); die Primärbudgets bleiben unberührt. Budget-Ende trifft nur die hintersten Stunden und wird `thunder_gap` (sichtbar als `?`, ADR-0140).
- Die Kommentare `THUNDER_MAX_TIMESTEP` („darüber nur noch dreistündig“) und Modul-Docstring („Maximum über 60 Minuten“, gilt nur bis +48) werden korrigiert.

### Herkunft und Leiter je Stunde (`models.py`, `thunder_enrichment.py`)
- `ForecastMeta.extension_lpi_hours` hält die Zeitpunkte der aus ICON-EU stammenden Stunden (Muster `extension_cape_hours`).
- `_fusioniere_reihe` bewertet diese Stunden mit der Leiter von `eu_direct` (EU_REST), alle übrigen mit der Leiter der Reihe (ADR-0065), auch in DE- und FR-Reihen. Der Snapshot-Pfad persistiert keine Meta; unkritisch, weil die Fusion im selben Aufruf läuft.

### Erwartete Laufzeit
Orte 96 h: ca. 37 Dateien (stündlich 25..48, je 3 h 51..78, je 6 h 84/90/96), ca. 3–3,5 s; Trip-Segment höchstens 24 Dateien. Ein Roh-Datei-Cache wird nur nach Live-Messung eingeführt.

## Expected Behavior

- **Input:** Reihe (Orte 96 h oder Trip-Segment) mit Blitzpotenzial der Primärquelle bis zu deren Reichweite.
- **Output:** Alle Stunden hinter der Primärreichweite bis +120 h tragen `thunder_level` aus ICON-EU, bewertet mit EU_REST; die drei Ausblickstage zeigen Blitzpotenzial in Orte- und Trip-Bericht, ohne Hinweis.
- **Side effects:** Zusätzliche Abrufe an opendata.dwd.de (ca. 37 je Ort, Orte 96 h). Neues Feld `extension_lpi_hours` in `ForecastMeta`. Einmaliger Stufensprung auf Tag 2/3 beim Ausrollen (gewollt). Keine Änderung am Datenschema auf Platte, keine neuen Berechtigungen.

## Acceptance Criteria

- **AC-1:** Given ein Orts-Vergleich mit einem Ort in Deutschland und einem Gewitterpotenzial am dritten Ausblickstag laut ICON-EU / When die Orte-Mail gebaut wird / Then zeigt die Ausblickszeile aller drei Ausblickstage eine Blitzpotenzial-Angabe, auch Tag 2 und 3
  - Test: Orte-Bericht aus echter Reihe (Primärquelle bis +24 h, ICON-EU-Werte dahinter aus aufgezeichneten Dateien) rendern und die Gewitterangabe in jeder der drei Ausblickszeilen prüfen.

- **AC-2:** Given ein Trip mit einer Etappe, die ab +60 h beginnt / When das Briefing für diese Etappe gebaut wird / Then trägt das Segment Blitzpotenzial für alle Stunden der Etappe und die Trip-Mail zeigt es im Ausblick des betreffenden Tages
  - Test: Segmentreihe ab +60 h (Primärquelle liefert nichts) über den Anschluss anreichern; alle Stunden belegt, Trip-Ausblickszeile rendern.

- **AC-3:** Given eine Verlängerung aus ICON-EU hat stattgefunden / When der Bericht in HTML-Mail, Klartext-Mail, Telegram, SMS und Premium-SMS gebaut wird / Then enthält keiner der Texte einen Ersatzquellen-Hinweis oder eine Quellennennung wegen der Verlängerung
  - Test: Bericht nach Verlängerung in allen Kanälen rendern; weder Hinweistext noch Hinweiszeile für ausgewichene Quellen noch Modellname im Text.

- **AC-4:** Given eine verlängerte Reihe / When ihre Meta geprüft wird / Then sind `fallback_model`, `fallback_reason`, `fallback_metrics` und `thunder_unavailable` gleich wie ohne Verlängerung, und `extension_lpi_hours` enthält genau die aus ICON-EU stammenden Stunden
  - Test: Reihe vor und nach der Anreicherung vergleichen; die fallback-Felder sind unverändert, `extension_lpi_hours` deckt exakt den Schwanz ab und keine Primärstunde.

- **AC-5:** Given die Primärquelle meldet `thunder_unavailable` (Totalausfall) / When der Anschluss läuft / Then findet keine Verlängerung statt, die bestehende Vertretung (ADR-0047) bleibt unverändert, `extension_lpi_hours` bleibt leer
  - Test: Reihe mit `thunder_unavailable` anreichern; keine Abrufe der Verlängerung, Ergebnis gleich dem Stand vor der Änderung.

- **AC-6:** Given eine Reihe mit 60 J/kg LPI in einer Stunde der Primärquelle DE_ALPEN und 60 J/kg in einer verlängerten Stunde (30 J/kg wäre in beiden Leitern „mittel“) / When die Stufen berechnet werden / Then ist die Primärstunde „hoch“ (DE_ALPEN) und die verlängerte Stunde „mittel“ (EU_REST), auch in einer DE- und einer FR-Reihe
  - Test: Zwei Stunden mit gleichem Wert in einer DE-Reihe (und in einer FR-Reihe) durch die Fusion; die Stufen unterscheiden sich gemäß den beiden Leitern.

- **AC-7:** Given Ziel-Offsets 24, 48, 49, 50, 78, 79, 84, 120 und 121 / When die ICON-EU-Datei gewählt wird / Then ist die Datei jeweils 24, 48, 51, 51, 78, 84, 84, 120 und „außerhalb der Reichweite ohne Lücke“
  - Test: Reine Funktion der Dateiwahl mit der Tabelle prüfen; Offset 121 liefert `None` und erzeugt keine Lücke.

- **AC-8:** Given der Zeitpunkt jetzt = 2026-12-18 17:30 UTC und eine verfügbare Läufe-Liste / When der Lauf gewählt wird / Then ist es der Hauptlauf 06Z, bei 404 für 06Z der Hauptlauf 00Z; Läufe 03/09/15/21 werden nie gewählt
  - Test: Reine Laufwahl mit festen Zeitpunkten und gesteuerter 404-Antwort über einen lokalen Transport, ohne Mock.

- **AC-9:** Given ein Wert im Fenster einer Dreier-/Sechser-Datei / When der Fensterwert verteilt wird / Then gilt er für jede Stunde seines Fensters und das Tagesmaximum eines Ausblickstags entspricht dem Maximum der Dateiwerte seiner Stunden
  - Test: Aufgezeichnete Dateiwerte 78/81/84 verteilen; jede Stunde in 79..84 trägt den Wert der Datei 84; Tagesmaximum gleich dem Dateimaximum.

- **AC-10:** Given das Verlängerungs-Budget (ca. 40 s) läuft ab, bevor alle Dateien geholt sind / When die Reihe fertig ist / Then sind nur die hintersten Stunden `thunder_gap` (sichtbar als `?`), die vorderen bleiben belegt, und die Primärquellen-Budgets sind unberührt
  - Test: Verlängerung mit gesteuerter Uhr und langsamem lokalen Transport; Lücke nur am Ende der Reihe, aufsteigende Reihenfolge, Primärwerte unverändert.

- **AC-11:** Given ein Ort außerhalb des ICON-EU-Gitters (z. B. Tokio) / When die Vorhersage angereichert wird / Then bleibt das Ergebnis unverändert zum Stand vor der Änderung, es gibt höchstens einen Abruf der Verlängerung und keine Lücke
  - Test: Anreicherung für Tokio; Reihe gleich dem Vorher-Stand, Abrufzähler ≤ 1.

- **AC-12:** Given eine Reihe der Quelle `eu_direct` / When der Anschluss läuft / Then wird die eigene Reichweite von ICON-EU über denselben Abrufweg geöffnet (über den 24-Offset-Deckel hinaus) und im Anschluss steht kein Providername
  - Test: `eu_direct`-Reihe 96 h anreichern, Stunden bis +96 belegt; der bestehende Wächter gegen Providernamen im Anschluss (#1457 S2b AC-8) bleibt grün.

- **AC-13:** Given zwei Nutzer mit verschiedenen Orten und Orts-Vergleichen / When beide Berichte gebaut werden / Then enthält jeder Bericht nur das Blitzpotenzial seiner eigenen Orte, ohne Vermischung
  - Test: Zwei Nutzer mit Orten in Berlin und Garmisch anreichern und rendern; jede Zeile gehört zum eigenen Ort (`user_id` aus dem Kontext, nie `"default"`).

- **AC-14:** Given Berlin, Paris und Garmisch als Live-Orte (Live-Schicht, `/e2e-verify`) / When die Reihe über 96 h angereichert wird / Then sind mindestens 90 % der Stunden mit Blitzpotenzial belegt und der Wert bei +84 entspricht dem Punktwert der Datei 84
  - Test: Live-Probe gegen opendata.dwd.de; Belegungsquote je Ort ≥ 90 %, Wert +84 gleich dem Punktwert der Datei 84; Tokio bleibt unverändert.

- **AC-15:** Given ein Trip-Segment, das ab +60 h beginnt / When es live angereichert wird / Then sind alle Stunden des Segments belegt
  - Test: Live-Probe eines Segments ab +60 h; keine Lücke, alle Stunden mit Wert.

- **AC-16 (nachgelagert):** Given Staging mit einem Orts-Vergleich und einem Trip mit Etappen in den nächsten drei Tagen / When Orte-Mail und Trip-Mail echt zugestellt werden / Then zeigen beide Mails an allen drei Ausblickstagen Blitzpotenzial und keinen Hinweis im Bericht
  - Test: Echt zugestellte Staging-Mails aus dem Testpostfach (`email_spec_validator.py`, `briefing_mail_validator.py`) prüfen: alle drei Tage mit Blitzpotenzial, kein Ersatzquellen-Hinweis.

## Test Plan

- **Kern-Schicht (ohne Netz, zuerst rot):** AC-1 bis AC-13 über den echten Weg Anschluss → Renderer mit festen, aufgezeichneten ICON-EU-Dateien über einen lokalen Transport; Dateiwahl, Laufwahl, Schwanz-Bestimmung und Leiter je Stunde als reine Funktionen. Kein `Mock()`/`patch()`, keine Dateiinhalt-Checks. Vorlage für Herkunft je Stunde: `tests/tdd/test_3901_modellende_ergaenzung.py`.
- **Regression:** `tests/tdd/test_dwd_eu_thunder_time_budget.py`, `tests/tdd/test_thunder_budget_and_failsoft.py`, Wächter #1457 S2b (kein Providername im Anschluss), Orte- und Trip-Ausblick-Tests.
- **Gegenprobe:** gezielte Verfälschungen (Schwanz beginnt vor der letzten belegten Stunde, falsche Leiter in DE-Reihe, `fallback_*` gesetzt, Dateiwahl ohne Aufrunden, Budget-Ende ohne `thunder_gap`) müssen je einen Test rot machen.
- **Live-Schicht (`/e2e-verify`):** AC-14, AC-15; **Staging:** AC-16.

## Definition of Done

- [ ] AC-1 bis AC-16 erfüllt und belegt, alle Tests zuerst rot, dann grün
- [ ] Unabhängige Prüfung mit Verfälschungs-Gegenprobe ohne offenen Befund
- [ ] ADR-0142 samt Index angelegt, Referenzdoku aktualisiert
- [ ] Staging-Nachweis Orte- und Trip-Mail, danach im Betrieb, Selbsttest fehlerfrei

## Known Limitations

- Ab +49 überschätzt der Stundenwert höchstens rückwärts (Gewitter früher im selben Fenster), nie unterschätzt; ab +78 zusätzlich bis 2 h vorwärts bei Wahl der nächsten Datei ≥ H. Das Tagesmaximum bleibt korrekt.
- Randstunden eines Max-Fensters können an der lokalen Tagesgrenze in den Vortag reichen (1–2 Stunden); gegen `orte_ausblick_tagesfenster_vollstaendig.md` geprüft werden.
- Zusätzliche Abrufe (ca. 37 je Ort); optionaler Roh-Datei-Cache nur nach Messung.
- Bewusst hingenommen: einmaliger Stufensprung auf Tag 2/3 beim Ausrollen (Änderungsalarme); Naht zwischen Primärquelle und ICON-EU wird durch die Leiter je Stunde abgefangen.
- Verworfene Alternativen: B (`eu_direct` als additive Zusatzquelle: überschreibt Primärwerte, keine Herkunft je Stunde); C (D2/AROME über 24 h öffnen: sprengt hergeleitete Budgets 150 s/45 s und das Limit; Folge-Issue möglich, A bleibt dahinter als Anschluss).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** ADR-0142 (neu, „Blitzpotenzial hinter der Primärquelle still aus ICON-EU“)
- **Rationale:** Reichweite der Primärquelle ist kein Ausfall; ICON-EU liefert das Blitzpotenzial dahinter still mit eigener Leiter je Stunde. Ergänzt ADR-0141 (Modellende), ADR-0065 (Leiter folgt der liefernden Quelle) und ADR-0140 (Lücke nur bei Fehler/Budget-Ende); ADR-0047 bleibt für echte Ausfälle. Kippt keine frühere Entscheidung.

## Changelog

- 2026-12-18: Initial spec created
