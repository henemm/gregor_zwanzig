# ADR-0056: Rollierender Alarm-Anker statt ausschließlich briefing-gebundenem Snapshot

- **Status:** Akzeptiert — Begründung des Amendments #1987 S1 (Empfangslage) korrigiert durch ADR-0095; Entscheidung „Anker je Kanal“ unverändert (Nachtrag 2026-12-05, #3818)
- **Datum:** 2026-08-16
- **Bezug:** Issue #1916 (Alarm-Vergleichsbasis rollierend + Referenz-Zeitpunkt sichtbar),
  löst ADR-0009 (Teil "Snapshot wird beim Briefing-Versand persistiert") ab, Bezug #1897
  (gescheiterter Briefing-Versand), #823 (Tagesgrenze, bleibt unverändert), #818/#1667
  (Radar-Alert-Unterdrückung, bleibt unverändert)

## Kontext

ADR-0009 legt fest: "Beim Briefing-Versand wird ein Snapshot der prognostizierten Werte
persistiert" und "ohne gesendetes Briefing gibt es keinen Vergleichsanker." Das war bewusst so
konstruiert — der Referenzpunkt sollte die tatsächliche Entscheidungsgrundlage des Nutzers sein
(das zuletzt gelesene Briefing), nicht ein beliebiger technischer Zeitpunkt.

In der Praxis erwies sich diese enge Kopplung als Schwachstelle: Scheitert ein Briefing-Versand
(Prozessabbruch, siehe #1897), bleibt der Anker auf dem Stand des letzten *erfolgreichen*
Briefings stehen — im dokumentierten Fall vom 2026-08-16 verglich ein Alarm einen ~24h alten
Wert (Vorabend-Briefing) statt eines aktuellen. Der Nutzer erhält damit einen Alarm gegen eine
Vergleichsbasis, die er selbst nicht mehr als "sein letztes Briefing" wiedererkennt — der
eigentliche Zweck von ADR-0009 (Alarm = "was hat sich seit deiner Planungsgrundlage geändert")
wird unterlaufen, sobald ein einzelner Versand scheitert.

## Entscheidung

Der Δ-Vergleichsanker ist nicht mehr ausschließlich an einen erfolgreichen Briefing-Versand
gebunden. Er wird zusätzlich **rollierend** über einen separaten, dritten Snapshot-Typ
nachgezogen:

- **(a)** bei jedem tatsächlich versendeten Alarm (verallgemeinert "Referenz-Reset bei
  Briefing" auf "Referenz-Reset bei jedem erfolgreichen Δ-Ereignis"),
- **(b)** opportunistisch, wenn der wirksame Anker (Briefing- oder rollierender Anker, jeweils
  der jüngere) eine Alterungs-Ceiling (Richtwert 4h, siehe `docs/specs/modules/trip_alert.md`)
  überschreitet, auch ohne ausgelösten Alarm.

Der rollierende Anker ist ein **eigener Speicherort**, getrennt vom Briefing-Anker
(`{trip_id}_{date}.json`) — dieser bleibt unverändert als eingefrorene Briefing-Prognose für
die Radar-Alert-Unterdrückung (#818/#1667) erhalten. Die #823-Tagesgrenze (kein "heute gegen
morgen") gilt identisch auch für den rollierenden Anker.

**Explizit NICHT verworfen aus ADR-0009:** das Grundprinzip "Abweichungs-Wächter, nicht
absolute Schwelle, nicht Vortagsvergleich" bleibt unangetastet. Ebenso bleibt die
Signifikanz-Prüfung gegen den jeweils gültigen Anker (nicht gegen den letzten Messwert)
erhalten — ein naives "Anker bei jedem Check-Lauf ohne Alarm überschreiben" würde die
Trend-Erkennung brechen (ein langsamer, kumulativer Anstieg über mehrere Check-Zyklen, der pro
Schritt unter der Schwelle bleibt, würde nie mehr auslösen) und ist deshalb bewusst NICHT die
gewählte Umsetzung.

## Verworfene Alternativen

- **Anker bei jedem Check-Lauf neu schreiben** (unabhängig von Alarm/Ceiling) — verworfen:
  verkleinert das Δ-Vergleichsfenster auf ein einzelnes Check-Intervall (15 Min) und bricht
  damit die Erkennung langsamer, kumulativer Trends (Regressionsrisiko, s. `trip_alert.md`
  AC-9).
- **`save_dated`/`load_dated` (Briefing-Anker-Datei) für den rollierenden Anker wiederverwenden**
  — verworfen: würde die Radar-Alert-Unterdrückung (#818/#1667) aushebeln, die genau diese
  Datei als eingefrorene Briefing-Prognose liest.
- **Nur Sichtbarkeit ändern, Snapshot-Mechanik unangetastet lassen** — verworfen: löst das
  ursprüngliche #1916-Symptom (bis zu 24h alte Basis nach gescheitertem Briefing) nicht, macht
  es nur sichtbar statt es zu beheben.

## Konsequenzen

- **Positiv:** Ein einzelner gescheiterter Briefing-Versand friert die Alarm-Erkennung nicht
  mehr für Stunden auf einem veralteten Stand ein; die Vergleichsbasis erneuert sich spätestens
  nach der Alterungs-Ceiling automatisch.
- **Negativ / Preis:** Ein dritter Snapshot-Typ und ein zweiter Schreibpfad (zusätzlich zum
  Briefing-Anker) erhöhen die Komplexität von `_get_cached_weather()` (Anker-Prioritätskette:
  Briefing-Anker vs. rollierender Anker vs. undatierter Fallback). Der neue Schreibpfad darf
  das Alert-Melde-Gedächtnis nicht mit zurücksetzen (sonst Doppelmeldungen) — braucht einen
  eigenen, schlankeren Pfad als `write_anchor_and_reset_memory()`.
- **Folgepflichten:** Neue Alert-Funktionen, die den Δ-Vergleichsanker berühren, müssen die
  Drei-Wege-Unterscheidung (Briefing-Anker / rollierender Anker / Fallback) respektieren, nicht
  nur den Briefing-Anker annehmen. Die Trend-Erkennungs-Invariante (AC-9 in
  `docs/specs/modules/trip_alert.md`) ist bei jeder künftigen Änderung an der Schreiblogik als
  Regressionstest zu erhalten.
  *Stand: Dauerregel — gilt bei jeder künftigen Änderung, kein offener Auftrag.*

## Amendment 2026-08-19 (Issue #1987 S1): Kanal-Dimension, Trigger (b) entfällt

Der rollierende Anker aus der Entscheidung oben war **kanalagnostisch** — genau EIN Stand für
alle vier Kanäle. Damit trug er einen stillen Ausfall in sich: rückte er nach einem Alarm vor,
der nur auf einem Teil der Kanäle zustellbar war, verlor der nicht bediente Kanal die Änderung
dauerhaft. Er wurde gegen einen Stand verglichen, den sein Empfänger nie erhalten hat. Auf dem
Karnischen Höhenweg trifft das den Regelfall, nicht den Ausnahmefall: auf der Hütte kommt nur
Premium-SMS an, auf dem Pass nur E-Mail und Telegram.

> **Nachtrag 2026-12-05 (Issue #3818):** Die Prämisse „auf der Hütte kommt nur Premium-SMS an,
> auf dem Pass nur E-Mail und Telegram“ ist durch [ADR-0095](0095-kanal-paritaet-jeder-kanal-jede-frage.md)
> korrigiert (PO-Korrektur 2026-09-05): Die Empfangslage unterwegs ist unvorhersehbar, auf der
> Hütte eher WLAN als Satellit, auf dem Pass normaler Handyempfang. Die Entscheidung „Anker je
> Kanal“ gilt unverändert; sie trägt bei unvorhersehbarer Empfangslage sogar stärker, weil jeder
> Kanal einzeln ausfallen kann.

**Ergänzung:** Der rollierende Anker (Tier 2) wird ab #1987 S1 **je Kanal** geführt —
eine Datei `{trip_id}_alarm_anchor_{channel}.json` je Kanal. Fortgeschrieben wird ein
Kanal-Merker ausschließlich, wenn dieser Kanal im selben Lauf tatsächlich **zugestellt** hat
(`NotificationResult.delivered_channels`).

**Ablösung von Trigger (b):** Der opportunistische Auffrisch-Schreibvorgang aus der
Entscheidung oben entfällt für den kanalscharfen Tier-2-Merker **ersatzlos**. Er lief im Zweig
„kein Alarm gefeuert" — dort wurde nichts versendet, es gibt also keine Zustellinformation, und
ein dort geschriebener Merker wäre genau das, was S1 verbietet: ein Stand, den kein Empfänger je
bekam. Die Schutzwirkung gegen eine veraltete Vergleichsbasis bleibt vollständig erhalten, sie
wandert vom Schreib- in den **Lesepfad**: ein Kanal-Merker jenseits der Alterungs-Ceiling (4h)
wird als Kandidat nicht mehr herangezogen, und die Kette fällt für diesen Kanal auf den
taggleichen Tier-1-Briefing-Anker zurück — ausdrücklich **nicht** auf den Merker eines anderen
Kanals (Kontaminationsverbot).

**Unverändert:** Trigger (a) (Fortschreibung bei tatsächlichem Versand), der Tier-1-Briefing-
Anker (`save()`/`save_dated()`, weiterhin unbedingt und kanalagnostisch — die #1629-Garantie),
die #823-Tagesgrenze (gilt jetzt je Kanal), die Radar-Unterdrückung über die datierte
Briefing-Datei, und die Auslöse-Entscheidung selbst: `DeviationAlertEngine.evaluate()` bleibt
EIN gemeinsamer Lauf (ADR-0021). Er bekommt weiterhin genau eine Vergleichsbasis — den
**ältesten** gültigen Kandidaten unter den effektiven Kanälen, damit keinem Kanal eine Änderung
verlorengeht; gegen Wiederholungen schützt weiterhin das Melde-Gedächtnis (`alert_state`).

Details und Akzeptanzkriterien: `docs/specs/modules/fix_1987_kanal_anker.md`.
Der Ortsvergleichs-Δ-Anker ist seit Scheibe S2 ebenfalls kanalscharf (Amendment unten).

## Amendment 2026-11-27 (Issue #1987 S2): Ortsvergleich kanalscharf und rollierend

Bis S2 schob den Ortsvergleichs-Δ-Anker nur das Briefing, kanallos; ein zugestellter Alarm
ließ ihn stehen. Ab S2 führt der Ortsvergleich zusätzlich je Ort und Kanal einen
**Alarm-Merker** `{preset}__{loc}__alarm_{channel}.json` (gleiches Format wie der
Briefing-Anker, Präfix `{preset}__` für `delete()` und Go-Cleanup). Geschrieben wird er nach
dem Versand je Versandgruppe, nur für die Orte dieser Gruppe und nur für die Kanäle, die in
dieser Gruppe tatsächlich **zugestellt** haben (`delivered_channels`); fail-soft, ohne
Eingriff in Melde-Gedächtnis, Backoff, Protokoll, Throttle oder Tageslimit.

**Basis-Regel (Variante B'):** je Kanal der rohen `config.channels` gilt der **neueste
gültige** Stand aus {Briefing-Anker, Merker dieses Kanals}. Gültig heißt: höchstens 26 h alt
(die **eine** Grenze `_MAX_ANCHOR_AGE` für beide Quellen) und — für den Merker — gleicher
Tagesbezug (`target_date`) wie der Briefing-Anker (beide leer = gleich, #1661). Merker anderer
Kanäle fließen nie ein. Der gemeinsame Lauf (ADR-0021) vergleicht gegen die **älteste**
Kanal-Basis; die Alarm-Vorschau nutzt dieselbe Auflösung. Ohne gültigen Stand bleibt es beim
bisherigen `too_old`/`missing`-Verhalten. Der Briefing-Anker bleibt unbedingt und
kanalagnostisch (#1629).

**Bewusste Abweichung vom Trip-Modell (S1):** S1 lässt den datierten Briefing-Anker immer
gewinnen und verwirft Merker jenseits von 4 h. Das ignoriert an Briefing-Tagen eine spätere
Zustellung und würde einen jüngeren, zugestellten Stand zugunsten eines älteren Briefing-Stands
verwerfen. Der Ortsvergleich spiegelt das nicht; die Korrektur des Trip-Modells folgt in
**#3481**. ADR-0021 bleibt unangetastet.

Details und Akzeptanzkriterien: `docs/specs/modules/fix_1987_s2_compare_kanal_anker.md`.

## Amendment 2026-11-29 (Issue #3481): Trip-Basis an Briefing-Tagen kanalscharf

Die Korrektur, die der S2-Amendment oben angekündigt hat, betrifft den Trip-Alarm an Tagen
mit datiertem Briefing-Anker. Dort gab `_get_cached_weather()` den Briefing-Anker sofort
zurück und las den kanalscharfen Merker nie. Ein zwischenzeitlich zugestellter Alarm wurde
dadurch ignoriert, und derselbe Unterschied konnte erneut gemeldet werden.

**Regel (Variante B2, Trip-Modell):** je Kanal der rohen Kanalliste gilt der **neueste
gültige** Stand aus {Briefing-Anker, Merker dieses Kanals}. Der Merker gewinnt nur, wenn er
strikt jünger ist als das Briefing; bei Gleichstand gilt das Briefing. Gültig heißt wie in
S1: `target_date` heute und höchstens 4 h alt (`_ALARM_ANCHOR_CEILING`). Der gemeinsame
Auswertungslauf (ADR-0021) vergleicht gegen den **ältesten** Kanal-Stand. Merker anderer
Kanäle fließen nie ein. Die Auswertung bleibt rein lesend.

**Unverändert:** amtliche Warnungen (`tagesgleicher_anker_noetig=False`), die Kette ohne
datierten Briefing-Anker, Schreibpfade, Radar-Unterdrückung über die datierte Briefing-Datei
und die 4-h-Grenze. Der Ortsvergleich (S2) bleibt eigenständig; eine gemeinsame Funktion ist
bewusst nicht vorgesehen, weil die Altersgrenze für das Briefing im Trip anders wirkt.

Details und Akzeptanzkriterien: `docs/specs/modules/fix_3481_trip_kanal_basis_briefing_tag.md`
(Vorgänger: `docs/specs/modules/fix_1987_kanal_anker.md`).

## Amendment 2026-12-24 (Issue #3953): Trip-Anker wird vollständig fortgeschrieben

Scheiterte in einem alarmierenden Lauf der Abruf eines Abschnitts, fehlte dieser im neu
geschriebenen Merker und wurde bis zum nächsten Briefing weder abgerufen noch geprüft.

**Regel:** Beim Schreiben des Trip-Merkers behalten Abschnitte der bisherigen Vergleichsbasis,
die frisch fehlen (Abruf gescheitert, `has_error` oder schon beendet), ihren bisherigen Stand.
Nur sie tragen im Merker zusätzlich `stand_at`; `load_alarm_anchor` liefert diesen Wert als
`fetched_at`, sonst wie bisher `snapshot_at`. Die 4-h-Grenze und der Vergleich mit dem Briefing
messen am **jüngsten** Abschnitt des Merkers. Alarm und Protokoll nennen als Vergleichszeit den
**ältesten** Stand der gemeldeten Abschnitte.

**Unverändert:** Merker je Kanal, Fortschreibung nur nach Zustellung, Bestandsdateien ohne
`stand_at`. Der Ortsvergleich schreibt je Ort eine eigene Datei und war nicht betroffen.

Details und Akzeptanzkriterien: `docs/specs/fast/fix-3953-ausgefallener-abschnitt.md`.
