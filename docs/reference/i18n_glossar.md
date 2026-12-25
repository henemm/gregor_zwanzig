# i18n-Glossar Deutsch → Englisch (bindend, ADR-0104, Epic #2644)

> **Hinweis (PO 2026-10-31, ADR-0104):** Die Kurzform (Token-Zeile) von SMS, Premium-SMS und Telegram ist nie sprachabhängig: sie bleibt in jeder Sprache (Konto-Sprache de/en) unverändert und wird nicht übersetzt.

> Stand: 2026-11-02 (Abschluss Epic #2644, Paket A1 #2680; Erstfassung 2026-10-30 mit #2645). Regel: **ein** Begriff je Zeile,
> neue Fachwörter zuerst hier, dann in den Katalog. Einfaches Englisch, Fachbegriffe wo sie
> der Klarheit dienen. **Verboten:** „Tour"/*tour* (Produktbegriff ist Trip); im deutschen UI
> außerdem „Drafts", „Alert-Trigger" und „Alerts justieren" (ADR-0111, #2881: „Entwürfe",
> „Alarm-Auslöser", „Alarme einstellen").
>
> **Bereichsname „Orte“ (ADR-0124 Nr. 10, PO 2026-11-17, Issue #3122):** Für **neue** Texte heißt der
> Bereich einheitlich „Orte“ / *Locations*, auch bei einem einzelnen Ort. „Vergleich“, „Ortsvergleich“,
> „Orts-Vergleich“ und „Orts-Briefing“ sind kein Name mehr für neue Texte. Seit #3122 B5 nennen
> Mail, Telegram und SMS der Orte den Bereich „Orte“ (Kopf „ORTE“/*LOCATIONS*, Betreff „Orte: …“/
> *Locations: …*; die Orte-SMS hat keinen Kopf und zählt die Orte als `O1`, `O2` …, ADR-0125), ebenso Befehlsantworten und Fehlermeldungen
> der Python-API. Ein einzelnes Abo des Bereichs heißt in Sätzen „Orte-Abo“ / *locations subscription*
> (Wortlaut der Spec zu #3122, z. B. AC-1, AC-15, AC-35). Seit #3639 nennen auch Anlege-Assistent,
> Hauptmenü, Handy-Leiste, Orte-Liste und der Anlege-Knopf der Startseite den Bereich „Orte“ / *Locations*
> (Anlegen: „Neues Orte-Abo“). Nur Hilfe- und Erklärtexte tragen den alten Namen noch („bis zum Bau im
> Bestand“, #2798).

## Produktbegriffe

| Deutsch | Englisch | Hinweis |
|---|---|---|
| Trip | trip | Eigenname des Produkts, bleibt |
| Etappe | stage | nie *leg*, nie *tour* |
| Ortsvergleich | location comparison | Kurz in Reitern: *comparison*. **Bis zum Bau im Bestand** (Anlegen, Menü, Handy-Leiste, Liste, Archiv und Onboarding-Knopf seit #3639 umgestellt, Hilfe (Briefing) und Willkommen-Text seit #3657 als „Orte-Abo“; Startseiten-Planungskarte, Cockpit-Zeile, Hub-Fehlertext und Leerzustand seit #3734 umgestellt; Reste: übrige Erklärtexte): als Name für neue Texte abgelöst durch „Orte“ (ADR-0124 Nr. 10); dasselbe gilt für „Orts-Vergleich“ und „Vergleich“. In Mail, Telegram, SMS, Befehlsantworten und API-Fehlertexten seit #3122 B5 umgestellt |
| Orte (Bereichsname) | locations | Seit #3122 B5 in Mail, Telegram und SMS, auch bei einem Ort; Kopf „ORTE“/*LOCATIONS*; Mehrzahl über `.one`/`.other` („1 Ort“/*1 location*); Kennzeichnung in Rückfragen „(Orte)“/*(locations)* |
| Orte-Abo | locations subscription | Ein einzelnes Abo des Bereichs in Sätzen („Orte-Abo 'Münsterland' pausiert“, *Locations subscription 'Münsterland' paused*); kurz im Folgesatz „Abo“/*subscription*. Nie „Ortsvergleich“, „Orts-Briefing“, „Ortswetter“, „Ortsbeobachtung“ |
| Briefing | briefing | bleibt |
| Alarm | alert | Abweichungs-Alarm = *deviation alert*, Regen-/Radar-Alarm = *rain alert (radar)* |
| Alarm-Auslöser | alert trigger | Zeile der Übersicht; nie „Alert-Trigger" im deutschen UI (#2881) |
| Alarme einstellen | adjust alerts | nie „Alerts justieren" (#2881) |
| Entwürfe | drafts | Listen-Zähler; nie „Drafts" im deutschen UI (#2881) |
| amtliche Warnung | official warning | Quelle unverändert (DWD, MeteoAlarm, Météo-France, GeoSphere, SLF) |
| Wertebereiche | target ranges | Fachbegriff in Erklärtexten (Begriffs-Erklärung, Infobox); kein Reiter mehr, seit #2794 S3a liegen die Grenzen im Reiter Wetter |
| Versand | delivery | Abschnitt des Reiters Zustellung (Anker `#versand`), kein Reiter mehr seit #2794 S3a; „Versandkanal" = *delivery channel* |
| Layout | layout | bleibt |
| Korridor | corridor | bleibt |
| Fortbewegung | mode of travel | Karte im Reiter Etappen (#3196); Werte „zu Fuß“/*On foot*, „Rad“/*Bike*, MTB, Ski. Protokoll-Token `fuss`/`rad`/`mtb`/`ski` nie übersetzen |
| Grundtempo | base pace | km/h je Trip (#3196); Auf-/Abstieg folgen dem Grundtempo und werden nicht angezeigt |
| Orte | locations | Name des Bereichs für neue Texte (ADR-0124 Nr. 10, PO 2026-11-17), auch bei einem einzelnen Ort; als Titel *Locations*. Kein Text setzt mehrere Orte voraus: bei einem Ort nicht „alle Orte“ und nicht „1 Orte“ |
| Standardwerte | defaults | „Standardwerte speichern" = *Save as defaults* |
| Verlässlichkeit | confidence | Nur Meta-Hinweis, keine Metrik (#710) |
| Kürzel | code | SMS-Kürzel = *SMS code*; Protokoll-Token nie übersetzen |
| Kurzform / Kurzstil | compact style | Platzform, keine Sprache (ADR-0042) |
| Ruhetag | rest day | Inbound-Befehl `RUHETAG`/`RESTDAY` |
| Pausentag | rest day | Pause-Etappe in der Etappenkarte (#2660) |
| Cockpit | dashboard | Startfläche nach Login |
| Archiv | archive | |
| Konto | account | |
| Empfänger | recipient | |
| Vorschau | preview | |
| Handversand / Test-Versand | send now / test send | |
| Test schicken | Send test | Kopf-Knopf „Test schicken ▾“ / *Send test ▾* mit Menü (#3440) |
| Alle eingerichteten Kanäle | All set-up channels | Letzte Zeile im Menü „Test schicken“ (#3440) |
| Test-Alarm | test alert | Eintrag nach „Alle eingerichteten Kanäle“; Beispiel-Alarm mit echten Werten an alle Alarm-Kanäle, Kennung `[TEST]` in Betreff, Telegram und SMS (#3441) |
| gesperrt (Menüzeile) | locked | „gesperrt: {Grund}“ / *locked: {reason}* in Menü und Zustellung (#3440, #2795). In der Alarm-Zelle der Kanalliste nur nacktes „gesperrt“ / *locked*, wenn der Grund schon in der Hinweiszeile darüber steht (#3437, Stand 2026-11-28) |
| übersprungen | skipped | Rückmeldung „Telegram übersprungen (nicht verbunden)“ / *Telegram skipped (not connected)* (#3440) |
| übersprungen (im Briefing aus) | skipped (off in this briefing) | „Alle“-Rückmeldung für einen bedienbaren Kanal, der im Abo ausgeschaltet ist; nie „fehlgeschlagen“ (#3440 F001) |
| Ziel (eines Kanals) | target | Adresse, „verbunden“ oder Gerät je Kanalzeile; nie Chat-ID oder Telegram-Name (#3202) |
| Pausieren / Fortsetzen | pause / resume | |
| Archivieren | archive | Verb |
| Löschen | delete | |
| Speichern | save | „✓ Gespeichert HH:MM" = *✓ Saved HH:MM* |
| Stand | as of | „Stand 12:30" = *as of 12:30* |
| Zeitfenster | time window | |
| Tagesfenster | day window | |
| Ausblick (3 Tage) | outlook (3-day) | **Veraltet seit #3155:** Ausgabe und Oberfläche nennen den Block nur noch „3-Tages-Ausblick“ (Zeile oben); „Ausblick“ allein nicht mehr für Texte |
| Legende | legend | |
| Hinweis | note | |
| Wetterlage | weather pattern | Stabilitäts-Satz „Wetterlage: STABIL" = *Weather pattern: STABLE* (#2665) |
| Ersatzquelle / Ersatzmodell | backup source / backup model | Herkunfts-Vertretung; Quellennamen bleiben (#2665) |
| Antwort-Kommandos | reply commands | Kopf des Befehlsblocks; Befehlswörter selbst siehe P10 (#2665) |
| nicht zugestellt: FEHLGESCHLAGEN / ZURÜCKGEHALTEN | FAILED / HELD BACK | Blöcke im Briefing (#2665) |
| Totalausfall | complete outage | Provider-Ausfall-Meldung |
| Kontingent | quota | SMS-Kontingent = *SMS quota* |
| Premium-SMS | Premium SMS | Kanalname, bleibt; Zusatz *(inReach)* |
| Kopplung (inReach) | linking | „Kopplungscode" = *link code* |
| Magic-Link | magic link | |
| Passkey | passkey | |
| Stufe (Alarm/Warnung) | level | Warnstufe = *warning level* |
| Level (Tarifstufe) | level | Kontostufe; Tarif-Begriffe ergänzt G3 (#2677) |
| Tarif | plan | „in deinem Tarif“ = *on your plan* (Kontingent-Meldung, #2677) |
| Schwelle | threshold | |
| Aktivitätsprofil | activity profile | Werte: *general*, *hiking*, *mountaineering*, … (Register prüfen) |
| Stundenverlauf | hourly view | Abschnitt im Ortsvergleich; Abschnittskopf „STUNDEN" = *HOURLY* (#2666). Ab #3122 auch Spalte der Tabelle „Was steht wo“ (nur Orte, nur E-Mail; ADR-0124 Nr. 2) |
| Ort (Etikett im Stundenverlauf) | location | Kopf vor jedem Ortsnamen im Stundenverlauf der Orte-Mail, Katalog `vergleich.stunden.ort_eyebrow` (DE „ORT“, EN „LOCATION“; #2923). Nie fest auf Deutsch im Code |
| Gehzeit | walking hours | nur echte Etappen-Gehzeit; die Tageswerte (Tages-Tiefst-/Höchsttemperatur) tragen seit #3642 keinen Zusatz „(Gehzeit)" / *(walking hours)* mehr (#2751, #3642) |
| Nachtfenster | night window | Nacht-Einzelwert = *single value for the night window* (#2751) |
| Abo | subscription | „Dieses Abo" = *This subscription*, „Abo bearbeiten" = *Edit subscription* (#2666) |
| Übersicht | overview | Abschnittskopf „ÜBERSICHT" = *OVERVIEW* (#2666). Ab #3122 der Name der E-Mail-Tabelle der Orte (Tageswerte je Ort) und der E-Mail-Spalte bei Orten in „Was steht wo“ (ADR-0124 Nr. 2, 10). Die Meta-Zeile im Orte-Hub nennt seit #3438 keine „Vergleichstabelle“ (*Comparison table*) mehr: „3 Orte · Morgen-Briefing 07:00“ = *3 locations · Morning briefing 07:00*, Schlüssel `aktionen.kopf.vergleichstabelle` entfallen |

## Wettergrößen (volle Form, ADR-0042 Klasse 2 „voll")

Quelle ist das Metrik-Register (`src/app/metric_catalog.py`, Paket #2662 füllt `label_en`).
Hier nur Beispiele der Konvention; **Kurzform (`col_label`) und Kürzel bleiben**:

| Deutsch (`label_de`) | Englisch (`label_en`) | Kurzform (unverändert) |
|---|---|---|
| Temperatur | Temperature | Temp |
| Gefühlte Temperatur | Feels-like temperature | Feels |
| Böen | Wind gusts | Gust |
| Niederschlag | Precipitation | Rain |
| Regenwahrscheinlichkeit | Rain probability | Rain% |
| Luftfeuchte | Humidity | Humid |
| Taupunkt | Dew point | Dew |
| Sichtweite | Visibility | Visib |
| Bewölkung | Cloud cover | Cloud |
| Gewitter | Thunderstorm | Thdr |
| Schneefallgrenze | Snow line | SnowL |
| Schneehöhe | Snow depth | SnowH |
| Sonnenstunden | Sunshine hours | Sun |
| UV-Index | UV index | UV |

### Wortstufe Bewölkung (`api.skala.wolken.*`, #3260)

Kompakt-Mail (ASCII) bei Bewölkung auf Einfach, dieselben Grenzen wie das Wolken-Symbol (≤10/≤30/≤70/≤90/darüber %).

| Deutsch | Englisch |
|---|---|
| klar | clear |
| heiter | mostly clear |
| wolkig | partly cloudy |
| stark bewölkt | mostly cloudy |
| bedeckt | overcast |

„overcast" ist das Bewölkungswort für „bedeckt". Bekannte Überschneidung: die Sonnenstunden-Stufe „trübe" (`api.skala.sonne.truebe`) heißt englisch ebenfalls „overcast"; der Sonnenstunden-Text bleibt in #3260 Scheibe B unverändert.

## Konto und Anmeldung

| Deutsch | Englisch |
|---|---|
| Anmelden | Sign in |
| Registrieren | Sign up |
| Abmelden | Sign out |
| Passwort | Password |
| Passwort vergessen | Forgot password |
| Passwort zurücksetzen | Reset password |
| E-Mail bestätigen | Verify email |
| Bestätigungscode | Verification code |
| Anzeigename | Display name |
| Sprache | Language |
| Benutzername | Username |
| E-Mail | Email |
| Hilfe | Help |
| Testmail | Test email |
| Konto erstellen | Create account |
| Anmeldelink | sign-in link |
| E-Mail-Code | email code |
| Bestätigungslink | confirmation link |
| Bestätigungsmail | confirmation email |
| Einladung | invitation |
| Reset-Link | reset link |
| Datenschutz | Privacy policy |

## Zeit und Format (ADR-0104 Nr. 6)

| Deutsch | Englisch |
|---|---|
| `Fr 30.10.` | `Fri 30 Oct` |
| 14:30 | 14:30 (24 h) |
| heute / morgen / übermorgen | today / tomorrow / day after tomorrow |
| vor 3 Min | 3 min ago |
| Mo Di Mi Do Fr Sa So | Mon Tue Wed Thu Fri Sat Sun |
| 12.5 (Punkt) | 12.5 (point) |

## Inbound-Befehle (beide Sprachen werden verstanden, #2673)

| Deutsch | Englisch | Bemerkung |
|---|---|---|
| HILFE | HELP | |
| STATUS | STATUS | |
| RUHETAG | RESTDAY | |
| STARTDATUM | STARTDATE | |
| ABBRUCH | CANCEL | |
| WEITER | RESUME | |
| PAUSE | PAUSE | |
| STRECKE | ROUTE | |
| KUERZEL | CODES | heute schon so (#2417) |
| HEUTE | TODAY | Tagesbericht der Etappe |
| MORGEN | TOMORROW | Vorschau auf den nächsten Tag |
| JETZT | NOW | Regen und Gewitter in den nächsten zwei Stunden |
| GEWITTER | STORMS | Gewitterlage heute |
| SKIP | SKIP | nächstes Briefing überspringen |
| STOP | STOP | Briefings beenden |
| REPORT | REPORT | Bericht sofort senden (Trip-Briefing oder Ortsvergleich) |

## Amtliche Warnungen (#2668)

| Deutsch | Englisch | Hinweis |
|---|---|---|
| GELB / ORANGE / ROT (GRÜN) | YELLOW / ORANGE / RED (GREEN) | Stufenwörter; SMS-Stufenbuchstaben bleiben |
| Warnstufe / höchste Stufe | warning level / highest level | |
| Gültig | Valid | Datenzeile „Valid: Thu 29 Oct · 11:00–20:00“ |
| ganztägig | all day | |
| Gefahr | hazard | Datenzeile |
| Entwarnung | all clear | „Stufe 3 → beendet“ = *Level 3 → ended* |
| Lawinenstufe | avalanche level | EAWS-Wörter: low, moderate, considerable, high, very high |
| Waldgrenze | treeline | |
| Quelltext: Französisch | Source text in French | Behördentext wird nie übersetzt |
| gesamte Route / alle Orte | entire route / all locations | SMS-Umfang (`ges.Route`, `alleOrte`) bleibt |
| Zugang gesperrt | Access closed | Massiv-Namen bleiben |
| Waldbrand-Gefahr | Wildfire risk | |

## Abweichungs- und Regen-Alarme (#2667)

| Deutsch | Englisch | Hinweis |
|---|---|---|
| Ziel (Etappenziel im Alarm) | destination | `🏁 Destination`; derselbe Schlüssel `alarm.segment.ziel` wie im Radar-Validator |
| stärkste Stunde | peak hour | Zeitpunkt des stärksten Werts |
| Luftmasse | air mass | Gewitter-Zeile bis „leicht“ (#2176) |
| Radar-Nowcast | radar nowcast | Badge der Regen-Alarm-Mail |
| Beginn (Regen-/Gewitter-Beginn) | onset | „Niedersch-Beginn“ = *Precip onset* |
| Cooldown | cooldown | „höchstens einmal in“ = *at most once in* |
| grün / gelb / orange / rot (Ampelfarbe im Abweichungs-Alarm) | green / yellow / orange / red | Kleingeschrieben im Satz (`alarm.ampel.farbe.*`, #2793); Kurzform-Buchstaben `G/Y/O/R` nie übersetzt |
| verschärft (von … auf …) | worsened (from … to …) | Verschärfung der Ampelfarbe; Ampelwort statt Richtungswort, gilt für jede Metrik gleich (#3631) |
| großer Sprung | large jump | „weiter rot, großer Sprung“ = *still red, large jump* |
| Entwarnung (Abweichungs-Alarm) | all clear | „von orange auf gelb entspannt“ = *eased from orange to yellow* (#3631) |
| Tageshöchst / Tagestief | daily high / daily low | Seite der Temperatur im Ampel-Satz |
| Niederschlag (Größe im Ampel-Satz, Mail und Telegram) | precipitation | `alarm.ampel.label.precip` (#2868); Betreff bleibt bei der Kurzform „Niedersch“ / „Precip“, SMS nur Token „R“ |
| Alarm ab | alert from | Schwelle der Ampel je Metrik (`alarm_ab`) |

## Reiter Wetter (#2794 S3a)

| Deutsch | Englisch | Hinweis |
|---|---|---|
| Wetter (Reiter) | weather | Reiter-Name bei Trip und Orten (Katalog `wetter.*`); löst Wertebereiche/Alarme als Wetter-Reiter ab (Bereinigung Teil-PR 4) |
| Vorlage | template | Systemvorlage oder eigene Vorlage; „Eigene" = *Your own*, „Als eigene Vorlage speichern" = *Save as your own template* |
| Ampel | traffic light | Bewertung einer Metrik grün/gelb/orange/rot (ADR-0106); „Ampel-Grenzen" = *traffic-light limits* |
| Grenzen ändern | change limits | Knopf je Metrik-Zeile; „Fertig" = *Done* |
| Nullgradgrenze | freezing level | Anzeige immer in m über Meer, Farbe relativ zur Bezugshöhe (ADR-0106 Punkt 6) |
| über höchster Stelle | above highest point | Bezug der relativen Grenzen beim Trip; bei Orten „über Ortshöhe“ = *above location elevation* |
| m rel. | m rel. | Einheit der relativen Grenzzahlen im Reiter Wetter, nie am Messwert |
| Nicht im Briefing | not in the briefing | Liste der abgewählten Metriken mit „+ {Metrik}" |
| Abweichung (von der Vorlage) | change (from the template) | „{n} Abweichungen" = *{n} changes*; „unverändert" = *unchanged* |
| Orts-Briefing | location briefing | Früherer Name für den Kontext `vergleich` im Reiter Wetter; abgelöst durch „Orte“ (ADR-0124 Nr. 10, umgestellt mit #3122 B5). Nicht für neue Texte |

## Reiter Wetter: Tabelle „Was steht wo“ (ADR-0124, #3122)

Gebaut (#3122); die Begriffe gelten für alle Texte der Tabelle.

| Deutsch | Englisch | Hinweis |
|---|---|---|
| Was steht wo | What goes where | Titel der Tabelle im Reiter Wetter; ersetzt die Karte „Inhalt je Kanal und Fläche“ (ADR-0124 Nr. 2). Zeile = Metrik der Grundauswahl, Spalte = Stelle, an der sie erscheinen kann |
| 3-Tages-Ausblick | 3-day outlook | Ein Name für Block und Spalte, in Oberfläche, Mail und Telegram (ADR-0109 Nr. 4, ADR-0124 Nr. 2, 6); „Mehrtages-Trend“, „3-Tages-Vorschau“ und „Ausblick“ allein nicht für neue Texte |

## Reiter Zustellung (#2795 S3b)

| Deutsch | Englisch | Hinweis |
|---|---|---|
| Zustellung | delivery | Reiter-Name bei Trip und Orten (Katalog `zustellung.*`): wann die Briefings kommen und über welche Kanäle Briefings und Alarme ankommen |
| Stille Stunden | quiet hours | Zeitfenster ohne Alarme (`alert_quiet_from`/`alert_quiet_to`); gestaute Alarme kommen mit dem nächsten Morgen-Briefing |
| Dringlichkeit | urgency | Stufe je Kanal „gering/mittel/hoch“ = *low/moderate/high*; Datenwerte `LOW`/`MODERATE`/`HIGH` nie übersetzen |
