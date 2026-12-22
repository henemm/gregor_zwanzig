# ADR-0141: Modellende ist kein Ausfall, fehlende Stunden kommen still aus dem nächsten Modell

- **Status:** Akzeptiert (Spec freigegeben im Auto-Modus 2026-12-17, Issue #3901)
- **Datum:** 2026-12-17
- **Bezug:** GitHub-Issue #3901, Spec `docs/specs/modules/orte_ausblick_tagesfenster_vollstaendig.md`, Kontext `docs/context/feat-3900-ausblick-tagesfenster.md` (Messwerte). **Ergänzt** [ADR-0018](0018-provider-fallback-ohne-kaschieren.md) (Ausweichen wird nur bei Ausfall markiert) und [ADR-0048](0048-modellabhaengige-schwellen-statt-einer-zahl.md) (CAPE-Schwelle je lieferndem Modell). Kippt keine Entscheidung.

## Kontext

Jedes Open-Meteo-Modell reicht nur bis zu einem festen Vorhersageende. Dahinter liefert der Endpunkt Stunden ohne Werte. Gemessen am 17.12.2026, 11:15 MEZ: `/v1/meteofrance` (Handorf) endet am 21.12. um 06 UTC, `/v1/metno` (Finse) am 19.12. um 19 UTC, `/v1/dwd-icon` und `/v1/ecmwf` decken den ganzen Abruf ab. Alle Größen eines Modells enden zur selben Stunde wie die Temperatur.

Endete das Erstmodell mitten im dritten Ausblickstag, stand in der Zeile das Wetter eines Resttags: Regensumme und Höchstwerte aus ein paar Nachtstunden, als wäre es der ganze Tag.

## Entscheidung

1. **Modellende = letzte Stunde mit Temperaturwert.** Hat das Erstmodell im ganzen Abrufzeitraum keinen, deckt es ihn nicht ab und die ganze Reihe wird ergänzt.
2. **Ergänzt wird nur hinter dem Modellende und nur, was leer ist.** Auslöser ist das angefragte Ende: Reicht das Erstmodell so weit, gibt es keinen Zusatzabruf. Wird ergänzt, kommen auch die übrigen Stunden des letzten Abruftags aus derselben Antwort. Verbleibende Grenze: Endet das Modell zwischen dem angefragten Ende und dem Tagesende, bleiben die Stunden danach leer, etwa für den Nachtzusatz des Trip-Ausblicks. Werte und Lücken davor bleiben, wie das Erstmodell sie liefert.
3. **Quelle ist das nächste Modell der Rangfolge `REGIONAL_MODELS` mit einem noch nicht befragten Endpunkt.** An `/v1/dwd-icon` ist das immer `icon_eu`, nie `icon_d2` (48 Stunden Reichweite). Je Modell ein Versuch, alle unter der gemeinsamen Frist des Abrufs; scheitern alle, bleibt die Vorhersage, wie sie war.
4. **Kein Hinweis in der Nachricht.** Ein Modellende ist Normalbetrieb, kein Ausfall im Sinn von ADR-0018. Die Herkunft steht in eigenen Feldern (`ForecastMeta.extension_from`, `extension_model`, `extension_cape_hours`), nie in `fallback_model`, `fallback_reason` oder `fallback_metrics`.
5. **Die CAPE-Leiter folgt der Stunde:** Stunden mit ergänztem CAPE nutzen die Leiter des liefernden Modells, alle übrigen die des Erstmodells. Die Herkunft des CAPE-Höchstwerts einer Etappe (`cape_model_id`) folgt ebenso der Stunde des Höchstwerts, bei Gleichstand gilt das Erstmodell; rückt nur das Modellende weiter, entsteht so kein Änderungsalarm (#1601). Preis dafür: Ein echter, nur leichter CAPE-Sprung genau in dem Lauf, in dem das Modell wechselt, wird ebenfalls nicht gemeldet; hohe Gewitterstufen lösen weiter aus.
6. **Nicht ergänzbar heißt: der Tag entfällt.** Erreicht die Vorhersage die letzte Fensterstunde eines Ausblickstags nicht, zeigt der Orte-Bericht weniger Zeilen, mit Logmeldung.

## Verworfene Alternativen

- **Unvollständigen Tag kennzeichnen („Mo bis 7 Uhr“)** — die fehlenden Daten sind verfügbar, der Leser bekäme trotzdem keine Tagesaussage.
- **Ergänzung im Engine-Schritt des Orte-Berichts** — der Trip-Ausblick hätte denselben Fehler weiter, und Gewitterbewertung und Bewölkung laufen im Anbieter.
- **Die vorhandenen `fallback_*`-Felder nutzen** — jeden Abend stünde ein Ersatzquellen-Hinweis im Bericht, und die CAPE-Leiter der ganzen Reihe stellte sich um.

## Konsequenzen

- **Positiv:** Orte- und Trip-Ausblick rechnen mit ganzen Tagen. Ein echter Ausfall des Erstmodells bleibt davon unterscheidbar markiert.
- **Negativ / Preis:** Ein zusätzlicher Abruf je Reihe, die über das Modellende hinausreicht. An der Nahtstelle zweier Modelle ist ein kleiner Sprung möglich.
- **Folgepflichten:** Ein neues Modell in `REGIONAL_MODELS`, dessen Endpunkt hinter seiner Reichweite ein anderes Modell liefert, gehört in `_NIE_ERGAENZUNG` (`src/providers/modellende.py`). Eine Kennzeichnung der Ergänzung in der Nachricht braucht ein neues ADR.
  *Stand: Dauerregel — gilt bei jeder Änderung der Modell-Rangfolge.*

## Nachtrag 2026-12-18 (#3904) — Punkt 2 erledigt für den Trip-Ausblick

Die in Punkt 2 genannte verbleibende Grenze ist für den Trip-Ausblick erledigt durch #3904. Ausblick und Gewitter-Rückfall (beide über `_abrufe_fuer_etappen`) verschieben den **Auslöser** der Ergänzung auf die Ortsmitternacht der Ankunft (`ergaenzen_bis`, Zone am Ziel des letzten Segments); die übrigen Segmente einer Etappe bleiben beim Segmentende, es entsteht also höchstens ein Zusatzabruf je Etappe. Liegt die Ortsmitternacht in einem späteren UTC-Tag (Ortszeit westlich von UTC), reicht der Abruf bis dorthin; Stunden, die nur dadurch hinzukommen und hinter der Ortsmitternacht liegen, werden verworfen. Der Zwischenspeicher führt das Fenster bis `ergaenzen_bis`: Ein Eintrag ohne Ergänzung bedient den Ausblick nicht, ein Ausblick-Eintrag bedient kürzere Anfragen. Aggregiert wird weiter nur über das Segment. Alarmläufe, Hauptpfad, Nachtabruf, Ortsvergleich und Befehle tragen den Parameter nicht und verhalten sich wie zuvor. Keine Entscheidungsänderung, nur eine Ausweitung des Auslösers.
