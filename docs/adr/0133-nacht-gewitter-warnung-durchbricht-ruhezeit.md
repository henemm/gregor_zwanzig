# ADR-0133: Nacht-Gewitter-Warnung je Etappe durchbricht die Ruhezeit (enge Ausnahme)

- **Status:** Akzeptiert (PO-Freigabe 2026-11-30, Issue #16)
- **Datum:** 2026-11-30
- **Bezug:** Issue #16 „Nacht überwachen“, Spec `docs/specs/modules/feat_16_nacht_ueberwachen.md`, Analyse `docs/context/feat-16-nacht-ueberwachen.md`; Folge-Ticket #3607 (Radar nachts). **Ergänzt:** [ADR-0021](0021-shared-deviation-alert-engine.md) und #1955 (Ruhezeit ohne Akut-Ausnahme), [ADR-0095](0095-kanal-paritaet-jeder-kanal-jede-frage.md) (Alarme erreichen alle Kanäle). **Bewahrt:** [ADR-0101](0101-read-modify-write-mit-merge.md), ADR-0104 (Texte DE/EN über den Katalog).

## Kontext

Ob eine Warnung vor nächtlichen Gewittern gebraucht wird, hängt vom Schlafplatz ab: in der Hütte eher nicht, im Zelt oder Biwak unbedingt. Heute überwacht kein Alarm die Nacht: alle Pfade hängen an Wander-Segmenten, das letzte endet am Tagesfenster-Ende. Zugleich gilt die Ruhezeit (`alert_quiet_from/to`) bisher ohne Ausnahme (Begründung: wer in der Hütte schläft, will nicht geweckt werden). Wer die Nacht ausdrücklich überwachen lässt, will genau dort geweckt werden, wo es gefährlich wird.

## Entscheidung

1. **Je Etappe ein Häkchen** `Stage.night_watch` („Nacht nach dieser Etappe überwachen“), Standard aus, nur `true` wird gespeichert. Kein Trip-weiter Schalter.
2. **Nur Gewitter.** Das Häkchen schaltet genau eine Gefahr zu. Auslöser absolut: höchste vorhergesagte Gewitterstufe im Nachtfenster (Ende des Ziel-Segments bis 06:00 Ortszeit des Folgetags am Etappenziel) erreicht die Schwelle der vorhandenen Gewitter-Empfindlichkeit des Trips (ohne Einstellung: standard).
3. **Ruhezeit-Ausnahme, eng.** Genau diese Nacht-Gewitter-Warnung ignoriert die Ruhezeit. Alle anderen Alarme (Änderung, Radar, amtlich) bleiben in der Ruhezeit zurückgehalten wie bisher; die Ruhezeit-Stufe (`_is_quiet_hours`) bleibt unverändert und wird vom Nacht-Pfad nie aufgerufen.
4. **Kein eigener Versandweg.** Kanäle, Kanal-Schwellen, Sperrzeit (eigener Topf `nacht`, Verschärfung geht durch), Tages-Obergrenze, Ereignis-Identität (einmal je Gewitter, neu bei Verschärfung oder neuem Beginn) und Alarm-Protokoll sind die bestehenden; alle vier Kanäle tragen dieselbe Aussage („nachts ab HH“, Katalog de/en).

### Nachtrag 2026-12-24 · Schwelle fest ab „hoch“ (Issue #3961)

- Ersetzt in Nr. 2 die „Schwelle der vorhandenen Gewitter-Empfindlichkeit“: Die Nacht-Gewitter-Warnung meldet immer ab Stufe „hoch“ (der bisherige Wert von „standard“). Die alte Empfindlichkeitsstufe hat keine Oberfläche mehr und wirkt auf keinen Alarm (ADR-0106, Nachtrag 2026-12-24); „sensibel“ meldete zuvor schon ab „mittel“.
- „Alarm ab“ der Gewitter-Ampel ändert die Nacht-Warnung nicht, auch nicht „Nie“: Ein- und ausgeschaltet wird sie allein mit dem Häkchen der Etappe.
- Folge für Nr. 4: „Neu bei Verschärfung“ kann innerhalb der Nacht-Warnung nicht mehr eintreten, weil „hoch“ die höchste Stufe ist. Neu gemeldet wird bei neuem Beginn; die Verschärfung zählt noch gegenüber einer geringeren Vormeldung einer anderen Alarmart.

## Verworfene Alternativen

- **Ruhezeit-Ausnahme für alle Alarmarten:** widerspricht #1955 und geht über den Bedarf hinaus.
- **Nachtwarnung wie alles andere in der Ruhezeit zurückhalten:** die Warnung käme erst um 07:00, wenn das Gewitter vorbei ist; das Häkchen wäre wertlos.
- **Nachtfenster als zusätzliches Segment in `convert_trip_to_segments`:** würde Briefing-Tabellen und alle Renderer verändern.
- **Δ-Auslöser mit Nacht-Anker:** bräuchte einen zweiten Snapshot-Mechanismus für denselben Nutzen.

## Konsequenzen

- **Positiv:** Zelt- und Biwak-Nutzer werden bei Nacht-Gewitter gewarnt, Hütten-Nutzer bleiben ungestört (Häkchen aus).
- **Negativ / Preis:** Eine Warnung kann den Schlaf unterbrechen; das ist mit dem Häkchen bewusst gewählt. Eine zweite Ruhezeit-Regel muss mitgedacht werden.
- **Folgepflichten:** Jede weitere Nacht-Gefahr (Radar nachts #3607, Frost, Wind) braucht eine eigene Entscheidung; die Ausnahme gilt nicht stillschweigend für sie. *Stand: Dauerregel — Ausnahme nur für die Nacht-Gewitter-Warnung bei gesetztem Etappen-Häkchen.*
