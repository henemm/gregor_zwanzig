# ADR-0106: Die Profil-Ampel ist die einzige Bewertung einer Wettergröße — Briefing-Farbe, SMS-Hervorhebung und Alarm lesen dieselbe beidseitige Skala aus der Vorlage

- **Status:** Akzeptiert (PO-Annahme 2026-11-04 per Rückfrage, mit den drei Präzisierungen unten)
- **Datum:** 2026-11-03 (Entwurf), 2026-11-04 (angenommen)
- **Bezug:** Epic #2791, Scheiben S1 #2792, S2 #2793, S7 #2799, Kontext `docs/context/einstellungen_neu.md` §2, §4; **löst ADR-0043 ab** und **ADR-0013 teilweise ab**; ADR-0040 ist schon durch ADR-0043 abgelöst und bleibt es; **bestätigt** ADR-0009 (Abweichungs-Wächter), ADR-0056 (rollierender Anker), ADR-0010 (Vorboten ohne Alarm), ADR-0046 (Kanal-Schwelle regelt den Weg, nicht das Ob), ADR-0025 (eine Gewitter-Quelle)

## Kontext

Eine Wettergröße wird heute an bis zu **vier Stellen** bewertet, die einander nicht kennen:

1. **Display-Ampel** (`display_thresholds`, `src/app/metric_catalog.py:57`): global, für alle Nutzer gleich, nur 10 Metriken, Ticket für Ticket gewachsen (#759 ff.). Sie färbt das Briefing.
2. **Wertebereich** (`corridors`, `src/app/models.py:1282`): „grün markieren“. Seit ADR-0043 ohne Alarm-Wirkung.
3. **SMS-Schwellwert** (`MetricConfig.sms_threshold`, `models.py:689`, Stufen Sensibel/Standard/Robust, nur Trip).
4. **Δ-Empfindlichkeit** (`metric_alert_levels`, `models.py:848`, off/entspannt/standard/sensibel; ADR-0043).

Der PO nennt die Oberfläche dazu „eine Katastrophe“. Nutzer denken in „gefährlich / unangenehm / ideal“ und „wann“ (JTBD-Analyse), nicht in Δ-Werten. Eine globale Skala kann nicht abbilden, dass dieselbe Größe je Aktivität in **beide** Richtungen kritisch wird: Skitour bei −30 °C und bei +15 °C rot, Flaute beim Segeln schlecht (PO-Notiz 2026-11-03).

## Entscheidung

1. **Eine Bewertung je Metrik: die Ampel** mit vier Stufen grün · gelb · orange · rot. Sie ist **beidseitig**: unten rot < orange < gelb, oben gelb < orange < rot, grün dazwischen. Jede Seite kann offen sein. Gewitter (ordinal) bekommt eine Farbe je Stufe: „keins“ immer grün, „mittel“ gelb/orange/rot, „hoch“ orange/rot, „leicht“ immer gelb (siehe Präzisierung P2).
2. **Die Ampel kommt aus der Vorlage** (die 7 Vorlagen aus `WEATHER_TEMPLATES`, mit den vom PO angenommenen Grenzen, Kontext §4.4) und ist **je Trip/Ort änderbar**. Abweichungen werden gezählt. Eine eigene Vorlage speichert Auswahl, Ampel und Alarmstufen zusammen. **Kein globaler Toleranz-Regler.**
3. **Alle Leser nutzen dieselbe Ampel:** die Farbe im Briefing (alle vier Kanäle, ADR-0095), die Hervorhebung in SMS/Premium-SMS/Telegram („@14 ab 14 Uhr gelb oder schlechter“) und der Alarm.
4. **Der Alarm hängt an der Ampel** und bleibt ein **Abweichungs-Wächter** (ADR-0009, Anker nach ADR-0056). Je Metrik gilt **„Alarm ab: Nie · Gelb · Orange · Rot“** (Gewitter: Nie · Orange · Rot). Ein Alarm kommt,
   - wenn die Ampelstufe gegenüber dem Anker **auf oder über** die eingestellte Stufe **steigt** (Stufenwechsel), **oder**
   - bei einem **sehr großen Sprung innerhalb einer Stufe** (z.B. Böen 65 → 95 km/h, beides rot). Die Sprunggröße legt das System je Metrik fest, nicht der Nutzer.
   - **Entwarnung**, wenn die Stufe wieder unter die eingestellte Stufe fällt (symmetrisch wie ADR-0043).
   - Ein unveränderter Wert meldet nie.
5. **Vorboten** (ADR-0010) werden gefärbt, lösen aber nie einen Alarm aus. Reine Anzeigegrößen ohne Ampel: Luftdruck, Windrichtung, Niederschlagsart, mittlere und hohe Wolken. Luftfeuchte wird über den Taupunkt bewertet. CAPE geht in der Gewitter-Zeile auf und hat keine eigene Ampel (siehe Präzisierung P1).
6. **Relative Größen:** Nullgradgrenze und Schneefallgrenze werden relativ zur höchsten Stelle der Etappe bzw. zur Ortshöhe bewertet (Meter darüber, negativ darunter). Sonnenstunden sind umgekehrt skaliert, der Taupunkt nutzt eine Schwüle-Skala, die Schneehöhe hängt von der Vorlage ab.
7. **Entfallen** als eigene Einstellungen: Wertebereiche (`corridors`, `ideal_ranges`), Markieren, SMS-Schwellwerte, die Δ-Empfindlichkeitsstufen (`metric_alert_levels`, `alert_rules`). Bestandsdaten werden per **Read-Modify-Write mit Merge** (ADR-0101) in Ampel-Grenzen und „Alarm ab“ überführt. Nichts geht verloren, die Abbildung steht in der Spec von S1/S2.
8. **Unverändert:** Kanal-Schwelle „Alarm schon ab Dringlichkeit“ je Kanal (ADR-0046), Cooldown (unter Zustellung → Anpassen), Stille Stunden, amtliche Warnungen als eigener Typ (ADR-0016), Radar-Alarm mit absoluter Schwelle (ADR-0096).

### Präzisierungen bei der Annahme (PO, 2026-11-04)

- **P1 · CAPE geht wie heute in die Gewitterstufe ein.** CAPE bleibt eine der fusionierten Zutaten der Gewitterstufe, über die geeichte Leiter je Modell und Gebiet und mit Dämpfung durch CIN (`src/providers/thunder_enrichment.py` `_fuse_thunder_levels`, `src/output/metric_format.py` `thunder_level_from_signals`; ADR-0025, ADR-0057). Es entsteht keine neue Rechnung. Es **entfallen**: die eigene CAPE-Zeile, ihre globale Farbe (300/800/1500 J/kg in `display_thresholds`) und der eigene CAPE-Δ-Alarm (`alert_preset.py`, 1200/600/200). Eine gespeicherte CAPE-Auswahl wird auf „Gewitter an“ abgebildet. Verworfen: CAPE-Grenzen je Vorlage (hebelt die Eichung aus, widerspricht ADR-0025) und die CAPE-Zahl als Zusatz in der Gewitter-Zeile (A6: Erklärung weg).
- **P2 · Gewitterstufe „leicht“ ist immer gelb.** Die Skala hat vier Stufen (keins · leicht · mittel · hoch, `ThunderLevel`, Issue #1474). „Keins“ ist fest grün, „leicht“ fest gelb (wie heute, `metric_format.py`), je Vorlage einstellbar sind nur „mittel“ und „hoch“. „Alarm ab“ für Gewitter bleibt **Nie · Orange · Rot**; „leicht“ allein löst nie einen Alarm aus (wie heute: auch „sensibel“ meldet erst ab „mittel“).
- **P3 · Alte Empfindlichkeitsstufen werden relativ zur Vorlage abgebildet** (Umsetzung in S2 #2793, per Read-Modify-Write mit Merge). Reihenfolge der Empfindlichkeit: Nie < Rot < Orange < Gelb.
  - `off` → **Nie**
  - `standard` → **Vorgabe der Vorlage** für diese Metrik (meist Orange). Wer nie etwas geändert hat, bekommt dasselbe wie ein neuer Trip.
  - `sensibel` → **eine Stufe empfindlicher als die Vorgabe** (Orange → Gelb, Rot → Orange, Nie → Rot), höchstens bis zur empfindlichsten erlaubten Stufe (Gelb; bei Gewitter Orange).
  - `entspannt` → **Rot**.
  - Vorboten (ADR-0010) bekommen unabhängig vom Altwert keinen Alarm. Der Altwert wird protokolliert; die Abbildung ist eine Annäherung, weil die alten Stufen eine Δ-Größe, die neuen eine erreichte Farbe meinen.
  - Verworfen: feste Zuordnung ohne Vorlage (weicht bei Gewitter und bei Vorgabe „Nie“ von neuen Trips ab) und „alles auf Vorlage“ (bewusst gesetzte Wahl ginge verloren).
- **P4 · Parameter des Umschaltens** (PO, 2026-11-08, Spec `feat_2793_s2_alarm_stufenwechsel.md`, umgesetzt in S2b #2793):
  - **D1 Sprung-Schwelle** = heutige Spalte „standard“ der Δ-Tabelle (`alert_preset._PRESET_TABLE`): Temperatur oben 6 °C, unten 5 °C, Wind 25 km/h, Böen 20 km/h, Niederschlag 10 mm, Neuschnee 8 cm; Sicht, UV und Gewitter ohne Sprung-Zweig. Innerhalb einer Farbe ab „Alarm ab“ meldet eine Änderung zum Schlechteren ab dieser Größe („weiter rot, großer Sprung“).
  - **D2 Entwarnung** nur beim Fallen unter „Alarm ab“. Ein Rückgang innerhalb des Alarmbereichs (z. B. rot → orange bei „Alarm ab Orange“) bleibt stumm.
  - **D3 Dringlichkeit aus der Farbe:** gelb gering, orange mittel, rot hoch; bei der Entwarnung die verlassene Farbe. Mehrere Ereignisse: die höchste. Ersetzt „Δ/Schwelle“ und „Entwarnung immer hoch“ für die Ampel-Metriken.
  - **D4 Nullgradgrenze und Beginn-Verschiebung** (Gewitter, Starkregen) laufen bis S7 auf der heutigen Δ-Logik weiter (`metric_alert_levels`, heutige Dringlichkeit, heutiger Text; *beendet am 2026-12-24, siehe Nachtrag unten*). CAPE und die `*_change`-Delta-Metriken lösen nicht mehr eigenständig aus.
- **Nachtrag D5 · Puffer an der Schwelle (Hysterese)** (PO-Entscheidung E1, 2026-11-29, Issue #3556, Spec `fix_3556_alarm_schwellen_puffer.md`). Ergänzt D2, ohne sie abzulösen: D2 regelte das Pendeln an der Farbschwelle nicht (der Pendelschutz des früheren Grenzwert-Alarms, ADR-0040, war nicht übernommen worden). Anlass: Orts-Vergleich-Alarm Niederschlag 4,0 → 5,0 („gestiegen“) → 4,95 („Entwarnung“), angezeigt als „5,0 mm → 5,0 mm“.
  - **Fester Puffer je Metrik, vom System festgelegt** (wie die Sprung-Größe, nicht je Trip einstellbar, abgelegt im Kern `AmpelFeld.puffer`, nicht in `_PRESET_TABLE`): Niederschlag 0,5 mm · Wind 3 km/h · Böen 3 km/h · Temperatur (oben und unten) 1 °C · Neuschnee 1 cm · Sicht 100 m · UV 1 · Gewitter kein Puffer (diskrete Stufen).
  - **Wirkt in beide Richtungen, relativ zur zuletzt gemeldeten Farbe** (sonst dem Anker): eine höhere Farbe gilt erst ab Schwelle + Puffer, die bisherige bleibt, bis der Wert unter Schwelle − Puffer fällt; bei „niedriger = schlimmer“ (Tagestief, Sicht) gespiegelt. Beispiel Niederschlag, Orange ab 5 mm: Alarm erst ab 5,5 mm, Entwarnung erst unter 4,5 mm. Beim Rückgang über mehrere Stufen gilt der Puffer jeder Zwischenstufe: die neue Farbe ist die höchste Stufe zwischen der zuletzt gemeldeten und der Rohfarbe, deren Schwelle − Puffer (oben) bzw. Schwelle + Puffer (unten) der Wert noch erreicht; daher kann eine Entwarnung von orange auf gelb statt grün enden, solange der Wert im Gelb-Puffer liegt. Sprung-Zweig (D1) unverändert.
  - **Klammer:** der wirksame Puffer ist höchstens 50 % des Abstands zur Nachbarschwelle, damit sich die Puffer benachbarter Farben nie überlappen.
  - **Rundungsnetz:** sind Von- und Bis-Wert nach der Anzeige-Rundung der Metrik (`get_decimals`) gleich, entsteht kein Ereignis, einheitlich für alle vier Kanäle (ADR-0095).
  - Verworfen: 1 Anzeigeeinheit (pendelt weiter bei 5,1/4,9), 10 % der Schwelle (Tagestief bei 0 °C ohne Puffer), halbe Sprung-Schwelle (verschluckt echte Alarme wie 4 → 9,9 mm).

### Nachtrag 2026-12-03 · Die Etappen-Pille ist Leser der Ampel (Issue #3260, Scheibe S3b-2)

- Die Etappen-Pille (Stage-Weather, App) bewertet eine Etappe nicht mehr über die RiskEngine, feste Schwellen und Wind-Exposition, sondern über dieselbe Abo-Ampel wie das Briefing: Stufe je Stundenzeile über `zeilen_stufe` in `src/output/metric_format.py`, Pille = schlechteste Stufe des Stunden-Risikopunkts. Vier Stufen `green|yellow|orange|red`.
- Das Wort beschreibt, die Farbe bewertet: Die Pille benennt den Zustand, die Ampel des Abos bestimmt die Farbe. Keine zweite Metrikliste neben dem Katalog (ADR-0127).
- Abgewählte Metriken und fehlende Werte werden nicht bewertet (kein Rückfall auf 0.0). Ohne Wetterbasis bleibt die Pille ohne Stufe.
- Der SMS-Token `WE` bleibt auf `risk_thresholds` und Exposition gestützt; die Entfernung gehört zu Schritt 6 (#3260).
- Überholt in diesem Punkt: `docs/specs/modules/stage_weather_python_endpoint.md` (RiskEngine-Pille, g/y/r), `docs/specs/modules/fix_1474b_gewitterschwelle_cockpit.md` (`has_any_risk`).

### Nachtrag 2026-12-04 · Bestandsausnahmen für gefühlte Temperatur, UV und Neuschnee aufgehoben (Issue #3260, Scheibe S3c)

- Nr. 3 gilt ausnahmslos: Jede Zelle einer Größe mit Ampel-Grenzen erscheint in der Abo-Ampelfarbe, auch gefühlte Temperatur (`wind_chill`), UV (`uv_index`) und Neuschnee (`fresh_snow`) in Trip-Stundentabelle, Nachttabelle, Orte-Übersicht und Orte-Stundenverlauf; die Orte-Telegram-Markierungen folgen (Parität, ADR-0095).
- Einzige verbleibende Ausnahme: Sonnenstunden stündlich (Stundentabelle, Telegram-Stunde), weil dort stündlich DNI-Werte stehen.
- Ob eine Stelle färbt, entscheidet allein `faerbt_an(stelle, metrik)` in `src/app/ampel.py`; der Orte-Stundenverlauf ist dafür die eigene Stelle `orte_stunden`. Keine zweite Liste je Renderer (ADR-0127).
- Überholt in diesem Punkt: die Bestandsausnahmen in `docs/specs/modules/feat_2799_s7_ampel_weitere.md`, `feat_2799_s7a1_ampel_ableitung.md` (AC-5 „ungefärbt“) und `feat_2799_s7a2_ampel_aktivierung.md`. Spec: `docs/specs/modules/feat_3260_s3c_faerbung_eine_quelle.md`.

### Nachtrag 2026-12-24 · Übergangsregel D4 beendet (Issues #3960, #3961)

- Der Alarm „Beginn früher/später“ (Gewitter, Starkregen) folgt „Alarm ab“ der jeweiligen Größe: „Nie“ schaltet ihn ab, jede andere Wahl meldet ab 1 h früher und ab 3 h später (die frühere Stufe „standard“). Dringlichkeit und Text bleiben. Die Nullgradgrenze war schon seit #3944 aus D4 heraus.
- Die alten Empfindlichkeitsstufen (`metric_alert_levels`) wirken damit auf keinen Alarm mehr: nicht auf den Beginn, nicht als „aus“ der Nullgradgrenze, nicht als Alarmquelle, nicht im Test-Alarm und nicht in der Nacht-Gewitter-Warnung (ADR-0133, Nachtrag). Sie bleiben gespeichert (ADR-0101), eine Migration gibt es nicht.
- Eine leere Metrik-Auswahl löst weiter keinen Beginn-Alarm aus.
- Spec: `docs/specs/fast/feat-3960-alarme-folgen-alarm-ab.md`.

### Nachtrag 2026-12-26 · `sms_threshold` wird verworfen (Issue #4023)

- Der SMS-Schwellwert je Metrik (`display_config.metrics[].sms_threshold`, Punkt 3 oben) wirkt seit S1c-4b nicht mehr und bleibt nicht länger gespeichert: Er wird beim Speichern verworfen (Python `METRIK_ALTFELDER`, Frontend-Reiter Wetter) und per Datenlauf #4023 (`scripts/migrate_3277_altfelder.py`) aus dem Bestand entfernt; `MetricConfig.sms_threshold` entfällt. Alle übrigen Felder der Metrik-Einträge bleiben (ADR-0101).
- Spec: `docs/specs/fast/fix-4023-sms-threshold.md`.

## Verworfene Alternativen

- **Δ wie heute, nur einfacher benannt** (Karte `alarm_logik`, Variante „delta_einfach“): Die Ampel hätte nur das Briefing gefärbt und der Alarm einen zweiten Maßstab behalten. Damit blieben zwei Skalen je Metrik.
- **Nur Stufenwechsel ohne Sprung:** Ein Sprung von 65 auf 95 km/h Böen bliebe stumm, weil beides rot ist. Verworfen zugunsten von „beides“.
- **Wichtigkeit in eigenen Wörtern** („Egal · Normal · Wichtig · Sehr wichtig“ oder die heutigen „Aus · Entspannt · Standard · Sensibel“): Man sieht nicht, welche Farbe dahintersteckt, und „Sensibel“ meinte heute in zwei Reitern Verschiedenes.
- **Ampel nur für die heutigen 10 Metriken:** Nullgradgrenze, Schneefallgrenze und Schneehöhe hätten ihren Δ-Alarm behalten, und der Wertebereich wäre nicht vollständig ersetzbar gewesen.
- **Globaler Toleranz-Regler** (vorsichtig · normal · erfahren): ein Regler mehr, die Vorlage reicht.

## Konsequenzen

- **Positiv:** Ein Regler je Frage. „Was ist für mich kritisch?“ heißt Ampel, „ab wann will ich gestört werden?“ heißt „Alarm ab“. Die Farbe im Briefing erklärt den Alarm. Aktivitäten mit beidseitigen Grenzen werden abbildbar.
- **Negativ / Preis:** Die Grenzen sind nicht mehr global. Jeder Renderer braucht die Ampel des Abos statt des Katalogs, und Tests mit globalen Erwartungswerten müssen umgestellt werden. Die Migration der Bestandsdaten ist ein Daten-Schema-Rework. Die Abbildung der alten Empfindlichkeitsstufen ist nur angenähert.
- **Folgepflichten:**
  - Kein Renderer und kein Alarmpfad liest nach der Umstellung noch `display_thresholds` als Nutzer-Bewertung. Der Katalog liefert nur noch die Vorgaben der Vorlage „Allgemein“.
  - Jede neue Metrik wird mit Ampel-Art (beidseitig, nur oben, nur unten, ordinal, keine) und Grenzen je Vorlage eingeführt.
  - Erklärsätze und Begriffe gibt es in DE und EN (ADR-0104).
  - **Bei Annahme nachgezogen (2026-11-04):** ADR-0043 Status „Abgelöst durch ADR-0106“; ADR-0013 Status „Teilweise abgelöst durch ADR-0106 (Auslösung über Stufenwechsel; `threshold` bleibt als Sprung-Schwelle)“; ADR-0040 Kopfzeile „Ergänzt durch: ADR-0106“; ADR-0009 Kopfzeile „Ergänzt durch: ADR-0106 (Auslöser ist der Stufenwechsel der Ampel)“; Index `docs/adr/README.md`; `tests/test_adr_index_drift.py` grün.
  - *Stand: erledigt (Nachzug bei Annahme); Rest Dauerregel.*
