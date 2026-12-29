# Mail-Validatoren & Renderer-Gate — Detail-Referenz

Kompakte Übersicht + Dispatch-Tabelle stehen in `CLAUDE.md` → Abschnitt
„Mail-Validatoren & Renderer-Gate". Dieses Dokument hält die vollständigen
Plausibilitäts-Schwellen, das Dispatch-Verhalten, die Anti-Stale-Mechanik und
die Historie.

Es gibt **drei verschiedene Mail-Pfade** mit **drei verschiedenen Gates**. Den
falschen Validator auf einen Pfad anzuwenden ist ein Fehler — er kann strukturell
nie bestehen (Dauer-Exit-1) und führt zu falschem „Feature kaputt" oder
Gate-Erosion.

## Frische der geprüften Mail — `--max-age-minutes` / `--ignore-mail-age` (#2035)

`radar_alert_mail_validator.py`, `official_alert_mail_validator.py` und
`briefing_mail_validator.py` prüfen wie `email_spec_validator.py` (#1408), dass die
gewählte Mail frisch ist. Gemessen wird die **serverseitige INTERNALDATE**
(`_mail_trust.alter_erzwingen`), nie der absenderseitige `Date`-Kopf; liefert der
Server keine, gibt es Exit 2 statt Rückfall. Standardgrenze **60 Minuten**,
Obergrenze 1440; Abschalten nur mit `--ignore-mail-age "<Grund>"`. Eine ältere
Treffer-Mail (z. B. tagealte Fremd-Mail aus einem anderen Test) endet mit Exit 2
und der Meldung „bitte frische Mail auslösen". Test: `tests/tdd/test_mail_frische_2035.py`.
Empfehlung weiter: `--subject-contains` auf den eigenen Betreff (Herkunftsbindung).
*Regel-Budget: Prüfdatum 2027-02-25 (Gate-Audit #1197): bis dahin ein echter Fang oder Rückbau.*

## Zustellweg auf Staging und Subject-Filter (#2774)

Die Validatoren prüfen eine **echt zugestellte** Staging-Mail. Zustellen und prüfen in einem
Schritt: `python3 .claude/tools/staging_mail_pruefen.py --typ trip|compare|beide` (Rezept in
`.claude/commands/e2e-verify.md` Schritt 3b und `docs/reference/operations_playbook.md`).
Der Abweichungs-Alarm (`deviation-alert`) hat einen eigenen Weg mit `--typ deviation|deviation-trip|deviation-compare`
(Abschnitt 6, Sendewege; #3626).

- **Empfänger:** ein Wegwerf-Nutzer mit Plus-Adresse `gregor-test+<tag>@henemm.com`.
  `gregor-test@henemm.com` selbst taugt nicht als Trip-Empfänger (Go: `email_taken`).
- **Englisch (#2830):** `python3 .claude/tools/staging_mail_pruefen.py --typ trip|compare|beide --lang en`
  meldet den festen Nutzer `en` an (Empfänger `gregor-test+en@henemm.com`), der Validator läuft mit
  `--lang en --to-contains "+en@"`; der Nutzer `en` wird nie gelöscht, nur die eigenen Objekte.
  `staging_gate.py --write-verdict` verlangt `--langs de,en`, daher je Sprache ein eigener Aufruf.
- **Versand:** Einzelversand am Kern (Port 8001) mit Header `X-GZ-Core-Auth`.
- **Subject-Filter:** Beide Validatoren lesen das **ganze** Postfach und filtern nur nach
  `X-GZ-Mail-Type` und `--subject-contains`, nicht nach Empfängeradresse. Eindeutig wird die
  Mail allein über den Lauf-Tag im Betreff (Trip-Name bzw. Preset-Name), deshalb immer mit
  `--subject-contains <Tag-Betreff>` aufrufen; ohne Filter kann eine fremde Mail geprüft werden.

- **Nur Mails des Dienst-Absenders (#2961):** Beim Lesen aus dem Postfach (nicht im
  Datei-Modus `--eml`) prüfen alle fünf Validatoren jede sonst passende Mail mit
  `.claude/hooks/_mail_trust.py`:
  - **Absender:** genau ein `From`-Kopf mit genau einer Adresse. Erwartet sind die
    Dienst-Absender aus der Konfiguration: Test-Routing `GZ_TEST_MAIL_FROM` bzw.
    `<GZ_TEST_SMTP_USER>@henemm.com`, die Adresse des Test-Postfachs
    `<GZ_TEST_IMAP_USER>@henemm.com`, dazu `GZ_MAIL_FROM`, `GZ_INBOUND_ADDRESS`,
    `GZ_SMTP_USER`; Überschreiben kommagetrennt per `GZ_VALIDATOR_MAIL_FROM`. Auf Staging laufen
    alle Nutzer über `for_testing()`, From ist dort `gregor-test@henemm.com`, also genau das
    Konto des Test-Postfachs (`docs/context/fix-2542-staging-befehl-pruefweg.md`); der Validator
    trifft es ohne zusätzliche Konfiguration. Gelistete Adresse: in Ordnung. Adresse in der
    Domain eines erwarteten Absenders, aber nicht gelistet (z. B. `gregor_zwanzig@henemm.com`):
    `WARNUNG:`-Zeile auf stderr, keine Ablehnung. Fremde Domain: verworfen. Kein Absender
    ermittelbar: `WARNUNG:`-Zeile statt Ablehnung (fail-soft, der Deploy-Nachweis darf an
    dieser Härtung nicht fälschlich scheitern).
  - **Authentisierung:** dieselbe Auswertung wie der Produktions-Eingang
    (RFC-8601-Parser im neutralen Modul `utils.authentication_results`, seit #4016 gemeinsam von
    `services.inbound_email_reader` und `_mail_trust.py` genutzt; Quote-Sperre, nur der **erste**
    `Authentication-Results`-Kopf, authserv-id = `GZ_MAIL_SERVER_HOSTNAME`, Annahmeregel mit
    Ausrichtung zur From-Domain über DMARC, SPF **nur im Scope `smtp.mailfrom`** oder DKIM
    `header.d`). HELO-Ergebnisse wie `spf=permerror … smtp.helo=[127.0.1.1]` zählen nicht;
    Resend-Zustellungen (`dkim=pass header.d=henemm.com header.s=resend`) bestehen. Kein Kopf
    (Einlieferung über Port 587) oder ein Kopf eines fremden Servers: Teilprüfung entfällt.
    Unlesbarer Kopf des eigenen Servers oder keine ausgerichtete Bestätigung: verworfen.
  - Verworfene Mails werden übersprungen (eine fremde jüngere Mail verdrängt die echte nicht);
    findet sich keine passende Mail, nennt die Fehlermeldung die Zahl der verworfenen und den
    Grund der neuesten. Marker-Köpfe, Schwellen und Frische-Fenster bleiben unverändert.
- **Render ohne Skript und Netz (#2961):** `briefing_mail_validator.py` rendert das Mail-HTML in
  Headless-Chromium mit abgeschaltetem JavaScript; jede Anfrage außer `file:`/`data:` wird
  abgebrochen, gewartet wird auf `load` statt `networkidle`.
- **Ein Browser je Prozess (#4167):** Validatoren starten Chromium nie selbst, sondern über
  `.claude/hooks/_browser_geteilt.py` (eigener Thread, je Prüfung ein frischer Kontext); die
  Ratsche `tests/test_browser_start_ratsche.py` zählt auch die Dateien unter `.claude/hooks/`.

| Pfad | `X-GZ-Mail-Type` | Validator | Pflicht-Argumente |
|---|---|---|---|
| Trip (`full`/`compact`) | `trip-briefing` | `briefing_mail_validator.py` | `--mail-type trip-briefing --subject-contains <Tag-Betreff>` |
| Orts-Vergleich | `compare` | `email_spec_validator.py` | `--mail-type compare --subject-contains <Tag-Betreff>` |

**Grenze „Ausblick ohne Winddaten":** #1670 AC-5 (Wind-Zelle „–" statt „0" bei fehlenden
Winddaten) ist auf Staging nicht herstellbar (echte Provider liefern Wind, der Seed-Endpoint setzt
keine Wetterdaten). Belegt per **lokalem** Render-Test (abgedeckt in #1670); kein Eingriff in
Wetterdaten.

## Sprache — Kopf `X-GZ-Lang` (seit #2663, ADR-0104)

`build_mime_message()` setzt in **jeder** Mail (HTML- und Klartext-Zweig, alle
Mail-Arten inkl. Service-Mails) neben `X-GZ-Mail-Type`/`X-GZ-Format` den Kopf
`X-GZ-Lang: de|en` — die Sprache des **Inhalts** (`en` nur bei `lang="en"`,
sonst `de`). Solange ein Renderer noch Deutsch spricht, steht dort `de`.

| Marker-Header | Werte | Gesetzt von | Gelesen von |
|---|---|---|---|
| `X-GZ-Mail-Type` | `trip-briefing` · `compare` · `deviation-alert` · `official-alert` · `radar-alert` | `build_mime_message(mail_type=…)` | Dispatch aller fünf Validatoren (`deviation-alert` seit #3625) |
| `X-GZ-Format` | `full` · `compact` | `build_mime_message(mail_format=…)` (nur Trip) | `briefing_mail_validator.py` |
| `X-GZ-Compare-Hourly-Enabled` | `true` · `false` | `build_mime_message(compare_hourly_enabled=…)` | `email_spec_validator.py` |
| `X-GZ-Lang` | `de` · `en` | `build_mime_message(lang=…)`, immer | alle fünf Validatoren (`.claude/hooks/_mail_lang.py`) |

Die Validatoren lesen den Kopf über `_mail_lang.mail_lang(msg)` und bilden
ihre Erwartungen (Überschriften, Hinweise, Warn-Wörter, Marker) aus dem
Python-Katalog `src/i18n` (`mail.*`, `vergleich.*`, `warnung.*`, `alarm.*`) bzw.
dem Metrik-Register (`label(lang)`, `aggregation_label`) in dieser Sprache —
nie aus Literalen. Spaltenkürzel (`col_label`) bleiben in beiden Sprachen gleich.
Ändert ein Renderer einen dieser Texte, ändert er den Katalogeintrag und damit
zugleich die Validator-Erwartung (gewollte Kopplung).

- **Widerspruch Kopf ↔ Inhalt:** Findet ein Validator keinen Text der
  Kopfsprache, aber Texte der anderen Sprache, meldet er `SPRACHE: Kopf
  X-GZ-Lang: <x> widerspricht dem Inhalt …` (Exit 1).
- **Unbekannter Wert** (z. B. `fr`): `SPRACHE: X-GZ-Lang unbekannt oder fehlt …`, Exit 1.
- **Pflicht (seit A2 #2681):** Kopf fehlt ⇒ `SPRACHE: Marker-Header X-GZ-Lang
  fehlt — Mail nicht vom sprachfähigen Renderer`, Exit 1 (`HEADER_PFLICHT = True`
  in `_mail_lang.py`). Die Übergangsregel aus PV #2663 (`de` + Warnung) ist beendet.
- **Auswahl nach Sprache und Empfänger (A2 #2681):** alle fünf Validatoren haben
  `--lang de|en` (IMAP-Default `de`) und `--to-contains TEXT`. Gewählt werden nur
  Mails mit `X-GZ-Lang == --lang` **und** passendem Empfänger (`en`: `To` enthält
  `+en@`, `de`: nicht) — `_e2e_paths.mail_passt_zu_sprache`. Eine Mail **ohne**
  Kopf an die Adresse des Nutzers bleibt wählbar und scheitert dann an der Pflicht
  (kein stilles Ausweichen auf eine ältere Mail). Mit `--eml` gelten `--lang`/
  `--to-contains` und `--subject-contains` als Prüfung der Datei (passt sie nicht:
  Exit 1; leeres Betreff-Fragment: Exit 2), zentral in `_e2e_paths.eml_auswahl_fehler` (#2816).
  Zwei Staging-Nutzer: `de` = `gregor-test@henemm.com`, `en` =
  `gregor-test+en@henemm.com` (`scripts/staging_e2e_user_en.py`).
- **Folgearbeit P2–P6 (Pflicht vor der ersten englischen Mail des Pakets):**
  Folgende Erwartungen sind noch **feste deutsche Texte** in den Validatoren,
  weil sie nicht zum PV-Schlüsselsatz gehören. Das Renderer-Paket, das den
  jeweiligen Text zuerst englisch ausgibt, legt ihn im Katalog an und stellt
  den Validator an derselben Stelle auf `erwartet(key, lang)` um — sonst lehnt
  der Validator die korrekte englische Mail ab:
  - `Stand: heute` (Footer P-5) und die Handlungsempfehlungs-Wörter (E-4,
    `_RECOMMENDATION_WORDS`) in `official_alert_mail_validator.py`;
  - der Ortskopf `ORT` im Ortsvergleich (`email_spec_validator.py`,
    `_find_location_hour_table`);
  - die Compact-Blöcke `== Metriken-Ueberblick ==`, `Report`
    (`briefing_mail_validator.py`, `_check_compact_blocks`); der Fuß-Präfix
    `Generated:` ist seit 2026-11-29 (#3074) nicht mehr fest, sondern kommt aus
    `mail.fusszeile.erstellt` in der Mailsprache;
  - die Pille `Sonne Xh` (`briefing_mail_validator.py`, `_check_metric_plausibility`).
- **Datei-Modus `--eml PFAD`** (alle fünf Validatoren): prüft eine gespeicherte
  Mail statt der IMAP-Mail, Exit-Codes unverändert (0/1/2). Damit laufen die
  Golden-Fixtures `tests/fixtures/mail/*_de.eml` ohne Netz
  (`tests/unit/test_*_sprache.py`). Der Nachweis für „E2E bestanden" bleibt die
  echt zugestellte Staging-Mail.

**Was wechselt und was bleibt:** Überschriften, Hinweise, Warn-Wörter und Betreffmuster wechseln mit
der Kopfsprache. Kürzel und Token bleiben gleich: Spaltenkürzel `col_label`, Kürzel der Token-Zeile und
`sms_code` werden nie übersetzt.

**Prüfung:** Die Golden-Fixtures `tests/fixtures/mail/*_de.eml` prüfen den Datei-Modus ohne Netz; der
Nachweis „E2E bestanden" bleibt die echt zugestellte Staging-Mail in der Kopfsprache. Die deutsche
Renderer-Ausgabe ist byte-genau über `tests/golden/` abgesichert (`docs/reference/renderer_email_spec.md`,
Abschnitt „Sprache").

## Soll aus der gespeicherten Konfiguration — `--konfig PFAD` (seit #3047)

> **Stand seit #3122 ([ADR-0124](../adr/0124-was-steht-wo-eine-tabelle.md), gebaut):** Im Reiter Wetter ersetzt **eine** Tabelle „Was steht wo“ die Listen je Kanal und Fläche; gespeichert als `display_config.placements`. Das Validator-Soll liest diese Tabelle (`placements.rows`, Regeln „Quelle der Darstellung“ und „Auswahl und Reihenfolge mit Tabelle“ unten); die Altfelder (`channel_layouts`, `channel_active_metrics`, `outlook_metrics`, `hourly_metrics` …) wirken seit #3237 nicht mehr. Die Abnahme „Einstellung = Ausgabe“ gegen den Katalog #3047 läuft in #3037.

`briefing_mail_validator.py` und `email_spec_validator.py` nehmen optional
`--konfig PFAD`: das **rohe gespeicherte JSON des Test-Nutzers**, wie die Go-API
es liefert (Trip: das ganze Trip-Objekt mit `display_config`/`report_config`;
Orte: das Preset, für die Ortsfolge mit `--orte PFAD` oder als Hülle
`{"preset": {...}, "orte": {"<id>": "<Name>"}}`). `.claude/hooks/_soll_aus_konfiguration.py` leitet daraus
das Soll ab.

**Regel (ADR-0127 Nr. 5, #3260 T6):** Ein Validator leitet sein Soll nicht aus Produktcode ab. Er führt
die Erwartung von Hand aus der freigegebenen Tabelle bzw. Spec abgeschrieben und importiert keine
Produktliste und kein `resolve_*` des Produkts (Spiegel-Test-Verbot); das Produkt liest dieses Soll nie.

**Handregister der Metrik-Fakten (#4015, Teil von #3825):** Spaltenkürzel, Ampelgrenzen, Folge der
Vergleichszeilen, Ampelfarben und de/en-Bezeichnungen stehen als Literale in `.claude/hooks/_soll_register.py`.
`_soll_aus_konfiguration.py` und `email_spec_validator.py` lesen Metrik-Fakten nur von dort. Bei einer
bewussten Produktänderung am Metrik-Katalog (`app.metric_catalog`, Übersetzungen, Ampel-Vorlagen) wird das
Register im selben Zug mitgezogen. Der Drift-Wächter `tests/test_soll_register_drift.py` vergleicht Register
und Produkt und wird rot, wenn beide auseinanderlaufen; dann ist entweder das Register nachzuziehen oder das
Produkt als falsch zu markieren.

**Altbestand (noch nicht regelkonform, Abbau in #3825):** Seit #4016 importiert `_soll_aus_konfiguration.py`
keine Produktfunktionen mehr für den Ausblick je Briefing (#3155, unten) und für die Grundauswahl-Tabelle
ohne `rows`; beides ist dort Handregel, der Gleichlauf mit dem Produkt bewacht `tests/test_soll_ausblick_gleichlauf.py`.
Ein Produktimport bleibt: `from app.loader import _DERIVED_METRIC_RULES` (Zeile 89). Die Ratsche
`tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` erfasst ihn nicht (sie prüft nur Modulnamen mit
`metric`/`compare`), die Ausnahmeliste (`tests/unit/ein_katalog_ausnahmen.json`) führt dafür keinen Eintrag.
Wo der Validator ein Produkt-Soll übernimmt, prüft er insoweit nur die Übereinstimmung mit sich selbst.

`pruefe_soll(msg, soll, lang)` vergleicht im **HTML- und im Klartext-Teil**:

- **Trip:** Spaltenfolge jeder Etappen-Stundentabelle und der Nachttabelle
  (E-Mail-Liste der Kaskade, nach `bucket`/`order`), Kopf des 3-Tages-Ausblicks;
  im Kompaktformat die Folge der Ausblick-Tokens; `show_night_block`,
  `email_format`, Ausblick an/aus. Dazu die **Darstellung Roh/Einfach je
  Spalte** (Stunden-, Nacht-, Ausblick-Tabelle, HTML und Klartext): Roh = Zahl,
  Einfach = Symbol/Wort oder Ampelpunkt. Gewollte Ausnahmen (Spec §2 Punkt 3):
  Wind/Böen/Regen/Regen-W. zeigen Einfach im HTML als Ampelpunkt (#814), im
  Klartext als Wortstufe (Regen-W. Skala 25/50/75, #435/#3156); Gewitter: HTML Ampelpunkt, Klartext Stufenwort, in Roh und Einfach
  gleich, nur in Trip-Etappen und Orte-Übersicht geprüft (Ausblick ungeprüft; Roh-HTML-Abweichung
  des Renderers: Abschnitt „Eine Form je Stelle“); Visibility/Temperatur haben im Ausblick keine
  Einfach-Form (immer Zahl); die verschmolzene Windrichtung hat keine eigene
  Spalte (#435). Die Meldung nennt Tabelle und Spalte („Darstellung
  Etappen-Stundentabelle (Klartext) 1: Spalte 'Cloud' soll Symbol/Wort
  (Einfach) zeigen, zeigt Zahl (Roh)").
- **Orte:** Zeilenfolge der Übersicht, Ortsfolge (`location_ids`), Spalten des Stundenverlaufs je Ort
  (`hourly_enabled`) und Ausblick-Kopf, alles aus der Tabelle `placements.rows` (Regel „Auswahl und
  Reihenfolge mit Tabelle (#3242)“); ein Abo ohne Tabelle wird aus seiner Grundauswahl umgerechnet. Die
  früheren Altfeld-Regeln (Kaskade über `channel_active_metrics`, `hourly_metrics`, `outlook_metrics`,
  `outlook_enabled`) sind seit #3237 überholt, die Felder seit #3277 entfallen.

Soll-Regel Orte-Stundenverlauf (Konzept §5.8 „Jede Liste nimmt nur aus den
Metriken oben"): gespeichert = Schnitt mit der Grundauswahl (`active_metrics`)
in gespeicherter Folge; bleibt von einer nicht leeren Liste nichts übrig, die
Vorgabespalten (`HOURLY_DEFAULT_METRIC_IDS`) geschnitten mit der Grundauswahl,
sonst deren stündlich wählbare Größen; nie eingestellt = Grundauswahl, soweit
stündlich verfügbar, in deren Folge; ohne Grundauswahl die Vorgabespalten.

**Ortsfolge braucht Namen:** das rohe Preset trägt nur `location_ids`. Die
Namen kommen aus `--orte PFAD` (Orts-Verzeichnis `data/users/<id>/locations/`,
die JSON-Antwort von `GET /api/locations` oder `{"<id>": "<Name>"}`) oder aus
der Hülle. Fehlen sie, scheitert der Lauf mit „SOLL: Ortsfolge nicht prüfbar"
(Exit 1), statt die Ortsfolge still zu überspringen.

**Hülle (Orte):** `{"preset": {...}, "orte": {"<Kennung>": "<Name>"}}` — `orte`
ist ein Objekt Kennung → Name, keine Liste. Die Hüllen-Prüfung läuft beim Start
des Validators **immer**, sobald `--konfig` gesetzt ist, also auch mit `--orte`
und `--min-locations`. Eine falsche Hülle (Liste oder anderer Typ) endet mit
Exit 2 und der Meldung „FEHLER: --konfig … Huelle: 'orte' muss ein Objekt
{\"<Kennung>\": \"<Name>\"} sein" statt mit einem Traceback (#3218).

**Quelle der Darstellung Roh/Einfach (#3218):** Trägt das Abo die Tabelle
`display_config.placements` (Zeilenliste `rows`), gilt für die Darstellung
allein `rows[].formats` — wie im Renderer: Trip-Stundentabelle (`formats.email`,
HTML inklusive Ampel-Ausnahme, Klartext), Orte-Übersicht
(`formats.email`) und Ausblick Trip und Orte (`formats.outlook`). Es zählt die
erste Zeile je `metric_id`; ein Wert gilt nur an einer Stelle mit zwei Formen
(`zwei_formen_stellen`) und nur als `raw`/`simplified`; fehlt er oder ist er
ungültig, gilt der Katalog-Standard (`standard_form`), Trip und Orte gleich.
Eine abgeleitete Größe ohne eigene Zeile (z. B. Nachttief) liest die
Eltern-Zeile (`_DERIVED_METRIC_RULES`). Die Altfelder (`use_friendly_format`,
`format_mode`, `channel_layouts.email`, `outlook_metric_formats`) werden seit #3237 nicht mehr gelesen; ohne Tabelle gilt die Grundauswahl-Umrechnung.

**Auswahl und Reihenfolge mit Tabelle (#3242):** Mit `placements` folgen auch
Auswahl und Folge der Tabelle (`_tabellen_folge`, statische Zweitregel ohne
`resolve_*`): Zeilen der Grundauswahl in gespeicherter Folge, abgeleitete Größe
ohne Zeile direkt hinter der Eltern-Zeile mit deren Haken, übrige Grundauswahl
hinten (überall an), `rows: []` = ganze Grundauswahl; `places[stelle] is False`
= aus; Sperre laut `stellen_sperre` entfällt, außer `keine_eigene_spalte`
(Trip-Fenstergrößen bleiben in der E-Mail-Liste); Ausblick und Orte-Stundenverlauf
nur bei E-Mail an. Gilt für Trip-Stundentabelle und -Ausblick sowie Orte-
Übersicht (Katalog-ID aufgeweitet auf ihre Auswertungen der
Grundauswahl), -Stundenverlauf und -Ausblick; Orte ohne `active_metrics` nehmen
die Standardzeilen. Die früheren Felder `channel_layouts`, `outlook_metrics`, `hourly_metrics` und
die `metrics`-Folge wirken nicht mehr (seit #3237 auch nicht ohne Tabelle; dort gilt die Grundauswahl).
Trips ohne `display_config` bzw. nur mit `placements` (#3273) nehmen wie der Loader
die Grundauswahl aus `weather_config` (Altnamen), sonst aus der Profil-Vorlage
(Rückfall `allgemein`), von Hand im Soll abgeschrieben (ADR-0127 Nr. 5); den
Gleichlauf mit dem Loader bewacht `tests/tdd/test_3273_trip_grundauswahl_ohne_metrics.py`.

**Bekannte Einschränkung (#3242):** Abgeleitete Größen mit Fenstercharakter (z. B. Nachttief) bleiben in der Trip-E-Mail auch bei ausgeschalteter Eltern-Zeile, wie im Produkt (`keine_eigene_spalte`); das Haken-Erbe von der Eltern-Zeile wirkt nur bei künftigen abgeleiteten Größen, die keine Fenstergrößen sind.

Soll-Regel Ausblick (beide Kontexte): `[]` = Block aus; nie eingestellt = ganze
Grundauswahl in der eingestellten Reihenfolge; sonst Schnitt mit der
Grundauswahl, leerer Schnitt = volle Grundauswahl; ohne Grundauswahl die sieben
festen Spalten — im Klartext dieselben wie im HTML. Jede Abweichung ist Exit 1
mit einer `SOLL:`-Meldung, die die Spalte nennt („Spalte fehlt: 'Rain'",
„Spalte zu viel: 'UV'", „an Position 1 steht 'Temp' statt 'Gust'"), ebenso ein
Block, der nur in einem der beiden Teile steht. Nie eingestellte Listen ohne
dokumentierte Folge (Trip-Altbestand ohne `metrics`, Orte-Übersicht
ohne `active_metrics`) prüft der Validator nicht; ihre Vorgabe
sichert der Editor-Standard-Abgleich (AC-13). Ohne `--konfig` ist das Verhalten
unverändert.

**3-Tages-Ausblick: ein Name, ein Briefing (#3155, Scheibe B4, AC-12)**, nur mit `--konfig`:

- **Soll aus einer Regel:** ob der Ausblick im Morgen- bzw. Abend-Briefing steht,
  liefert `ausblick_briefings` in `_soll_aus_konfiguration.py` als Handregel (seit #4016, ohne
  Produktfunktionen; ohne `rows` gilt die Grundauswahl-Tabelle). Gleichlauf mit dem Produkt bewacht
  `tests/test_soll_ausblick_gleichlauf.py`. Die Altfelder
  `show_outlook`/`multi_day_trend_reports` sind seit #3277 entfallen.
- **Nur im eingestellten Briefing:** ein Ausblick im falschen Briefing scheitert
  mit „SOLL: Ausblick (HTML) erscheint im Abend-Briefing, laut Konfiguration steht
  er nur im Morgen-Briefing“; fehlt er im eingestellten Briefing, „Ausblick-Block
  (…) fehlt (kein Titel '3-Tages-Ausblick')“ (Trip: außer an der letzten Etappe).
  Briefing der Mail: Trip aus Kopf/Betreff („Evening Report“/„Abend-Briefing“);
  Orte (kein Briefing-Kopf) aus `--briefing morning|evening`, sonst aus dem Slot
  (nur ein Briefing an) bzw. dem Zieltag (Morgen = Erstellungstag, Abend =
  Folgetag). Hängt der Ausblick am Briefing und ist es nicht ablesbar: Exit 1 mit
  Hinweis auf `--briefing`. `--briefing` ohne `--konfig` ist Exit 2.
- **Blockname** in der Sprache von `X-GZ-Lang`: „3-Tages-Ausblick“/„3-day outlook“
  (Trip: HTML-Eyebrow `mail.ausblick.eyebrow`, Klartext `mail.ausblick.name`,
  Kompakt dessen ASCII-Form; Orte: `vergleich.ausblick.eyebrow`/`.titel`). Ein
  früherer Name als eigener Blocktitel („Nächste Etappen“, „Ausblick“,
  „Ausblick · nächste 3 Tage“, „Mehrtages-Trend“, „3-Tages-Vorschau“, EN „Next
  stages“, „Outlook“ …) scheitert mit „Ausblick-Block (Klartext) heisst 'Nächste
  Etappen' statt '3-Tages-Ausblick'“. Tests: `tests/tdd/test_validatoren_ausblick_3155.py`.

Randfälle (dritte Nachprüfung #3047, N1–N7), alle nur mit `--konfig`:

- **Totalschnitt ≠ bewusst leer (AC-10):** liegt eine nicht leere gespeicherte
  Liste (Trip-E-Mail-Liste, Orte-Kanal-Liste, Ausblick, Stundenverlauf) ganz
  außerhalb der Grundauswahl, ist das Soll die volle Grundauswahl. Eine bewusst
  leere Liste (`[]` bzw. alle Einträge aus) bleibt leer.
- **Bewusst leere Grundauswahl:** Trip alle `enabled: false` bzw. Orte
  `active_metrics: []` → keine Metrikspalten/-zeilen, Stundenverlauf und
  Ausblick entfallen; im Trip-Kompaktformat entfällt auch der
  „Metriken-Ueberblick" (erscheint er doch: Exit 1). Die Orte-Klartext-Übersicht
  nennt die Orte dann ohne Zeilen — kein falsches „Ort fehlt".
- **Verwaiste Überschriften (Trip, Vollformat):** eine Etappen-, Ziel- oder
  Nacht-Überschrift ohne folgende Stundentabelle ist Exit 1
  („verwaiste Ueberschrift (HTML) 'SEG 1'"); Fehler-Etappen mit Hinweistext
  ausgenommen.
- **Roh/Einfach:** der Trip-Kompakt-Ausblick wird je Spalte wie der Klartext
  geprüft (`placements.rows[].formats.outlook`; „Darstellung Ausblick (Kompakt)"). Orte:
  Zeilen der Übersicht, die `placements.rows[].formats.email` auf Einfach stellt
  (Ampelpunkt/Wort ohne Zahl), sind kein FORMAT-Fehler.

Randfälle (vierte Prüfung #3047, F001–F008a), alle nur mit `--konfig`:

- **Zeilenpräfix im Ausblick (F001):** Wochentag (EN „Sun") und im
  Trip-Klartext das 26 Zeichen breite Etappennamen-Feld („Wind Pass",
  „Sun Valley") stehen vor den Werten und sind keine Spaltenkürzel; sie werden
  vor der Kürzelsuche abgetrennt (`ausblick_kuerzel`).
- **Leere E-Mail-Liste mit Ausblick (F002):** die Sichtbarkeitsprüfung bei
  390px/1000px hängt nur an den Stundentabellen; erwartet das Soll einen
  Ausblick, muss dessen Tabelle (Kopfzelle „Tag"/„Day") bei beiden Breiten
  sichtbar sein.
- **Ortsabschnitte im Orte-Klartext (F006):** Anzahl und Folge der
  Ortsabschnitte gegen `location_ids` (Fehler-Orte ausgenommen); je Ort muss
  der Stundenverlauf bzw. der Ausblick stehen, wenn er laut Konfiguration an
  ist („Stundenverlauf (Klartext) fehlt bei Ort 'Kufstein'").
- **Ortszahl aus der Konfiguration (F008a):** ohne ausdrückliches
  `--min-locations` gilt die Ortszahl der Konfiguration; eine Kennung ohne
  Ortsdatei (gelöschter Ort) fällt wie im Versand heraus
  (`order_locations_by_ids` aus `src/services/compare_briefing_aufbau.py`, seit #2983). Ein gesetztes `--min-locations` hat Vorrang.
- **Verschmolzene Windrichtung (F004):** Windrichtung Einfach neben Wind (keine
  eigene WDir-Spalte) → jede Wind-Zelle der Etappen- und Nachttabelle trägt eine
  Kompassrichtung, im HTML auch neben dem Ampelpunkt, im Klartext („20 W");
  die Richtung je Stunde ist im HTML dieselbe wie im Klartext.
- **Färbung der Windrichtung (seit #3228):** Wind- bzw. WDir-Zellen können nach Gegenwind oder
  Sektor getönt sein (Details: `renderer_email_spec.md`, Abschnitt „Windrichtung: Färbung“). Die
  Validatoren prüfen diese Tönung seit #3232 mit `--windrichtung` (Abschnitt „Windrichtungs-Färbung“
  unten; Nachweis gegen zugestellte Gate-Mail).
- **Metriken-Überblick nur mit Kachel (F008b):** der Überblick (Voll: HTML und
  Klartext, Kompakt) steht genau dann in der Mail, wenn eine Größe der
  E-Mail-Liste dieses Berichts eine Kachel trägt (weiße Liste `_PILL_CATALOG_ORDER`);
  nur z. B. `temperature_night` gewählt → kein Überblick. Kacheln, die mangels
  Werten entfallen, sind aus der Konfiguration nicht ableitbar.

Randfälle (fünfte Prüfung #3047, F1, F2, A3c), alle nur mit `--konfig`:

- **Maskierte Namen im HTML (F1):** der Renderer maskiert Ortsnamen und
  Beschriftungen („Col d'Izoard" → `d&#x27;Izoard`, „&" → `&amp;`). Beide
  Validatoren vergleichen Namen, Zeilen- und Spaltenbeschriftungen aus dem HTML
  als Text (`html.unescape`) gegen das Soll; die korrekte Mail besteht.
- **Lange Etappennamen im Trip-Klartext-Ausblick (F2):** der Renderer kürzt
  den Namen nicht (`f"{name:<26} "`); ein längerer Name schiebt die Werte nach
  rechts und kann Kürzel enthalten („… Lake Of Sun"). Bekannte Namen
  (`stages[].name` der Konfiguration) werden exakt abgetrennt; sonst gilt die
  Zeilenstruktur: die erste Spalte ist das letzte Kürzel vor dem ersten
  Doppel-Leerzeichen hinter dem 26-Zeichen-Feld. Hinweiszeilen („↳") gehören
  nicht zu den Spalten.
- **Roh/Einfach im Orte-Ausblick (A3c):** der Orte-Validator prüft die
  Ausblick-Zellen in HTML und Klartext je Spalte gegen `placements.rows[].formats.outlook`
  — dieselbe Mechanik wie der Trip (`darstellung_meldungen` in
  `_soll_aus_konfiguration.py`), dieselben Ausnahmen (Visibility, Temperatur
  ohne Einfach-Form, Gewitter ungeprüft); Meldung „Darstellung Ausblick
  (Klartext) 1: Spalte 'Rain' soll Symbol/Wort (Einfach) zeigen, zeigt Zahl (Roh)".

Ergänzungen Runde 7 (#3047 AC-27/AC-28), alle nur mit `--konfig`:

- **Ausblick-Tageszeilen (B-V1):** Trip: HTML und Klartext tragen gleich viele
  Zeilen; ist das Mail-Datum (Klartext-Kopf `TT.MM.JJJJ`) ein Etappendatum der
  Konfiguration, sind es die folgenden Etappen, höchstens drei
  (`ausblick_zeilen_trip`), auch im Kompaktformat. Eine still ausgefallene
  Etappe (Teilausfall ohne Zustandshinweis) fällt damit auf. Orte: jeder Ort hat
  im HTML einen Ausblick-Abschnitt (Tabelle oder Hinweis „nicht abrufbar"),
  jede Ausblick-Tabelle bzw. jeder Klartext-Block mit Zeilen drei Tageszeilen
  (Tagesfenster über Mitternacht: zwei oder drei).
- **Zusatzblöcke (B-V2), nur Vollformat:** `show_stage_stats: false` →
  keine Kennzahl-Kacheln (HTML) bzw. Zeile `12.3 km | ↑800m` (Klartext);
  `show_yesterday_comparison: false` → kein Vortag-Vergleich. „An" wird nicht
  verlangt (datenabhängig). Das Kompaktformat ignoriert die Baustein-Schalter
  (PO-Entscheidung #722): Kennzahlen und Ausblick trotz Aus sind dort kein Fehler.
- **Roh/Einfach der Übersicht (B-V3):** je Zeile laut
  `placements.rows[].formats.email` (früher `channel_layouts.email`, entfallen seit #3277) — Einfach: HTML Ampelpunkt (Wind, Böen,
  Niederschlag, Regenwahrscheinlichkeit) bzw. Wort, Klartext Wort; sonst Zahl.
  Gewitter, Niederschlagsart, Windrichtung ungeprüft. Meldung „Darstellung
  Vergleichstabelle (Klartext) 1: Spalte 'Wind' …" (der Meldungstext trägt noch den früheren
  Namen der Übersicht).
- **Klartext-Stundenverlauf (B-V4):** jede Stundenzeile je Ort, nicht nur die erste.
- **Tagesfenster (B-V5):** Orte: `day_window_start_hour`/`_end_hour` nach der
  Regel aus ADR-0035 (beide 0–23, verschieden, sonst 4–19; Start > Ende = über
  Mitternacht). Erwartet sind die Kernstunden 09–16 innerhalb des Fensters, eine
  Stunde außerhalb ist ein Fehler — ein gesetztes Fenster wird nicht abgelehnt.
  Trip: die Stunden der Etappentabellen sind Etappenzeiten; mit `--konfig` gilt
  statt der festen Heuristik das Band aus dem Tagesfenster
  (siehe unten „Stundenband", B-L5).
- **Ortsabschnitte sprachunabhängig (B-V7):** Abschnittsköpfe werden am Aufbau
  erkannt (Etikett-Span + Name), nicht am Wort „ORT" (#3074); ausgenommen sind
  nur die Katalog-Etiketten Übersicht/Stunden/Ausblick. Bei Stundenverlauf an
  muss jeder erwartete Ort (ohne Ortsfehler) einen Abschnitt haben.
- **Amtliche Warnungen (AC-28, E4):** die Warnzeile der HTML-Übersicht
  gehört zum Soll, wenn der Briefing-Schalter (`official_alerts_enabled`) oder
  der Alarm-Schalter (`official_warnings.enabled`, sonst
  `official_alert_triggers_enabled`) an ist („beides an"); nur beide aus = keine
  Zeile. Ohne Warnzeile wird die Übersichtstabelle über die Kopfzelle
  „Metrik"/„Metric" gefunden. Der Hinweis „Amtliche Warnungen aktuell nicht
  abrufbar" steht im HTML genau dann, wenn er im Klartext steht.
- **Trip-Altformat ohne `order` (B-L6):** Einträge ohne `bucket` und `order`
  (Zeichenkette bzw. Objekt ohne beides) folgen der Register-Priorität wie im
  Loader (`auto_distribute`, `METRIC_PRIORITY`), nicht der Array-Folge
  (Tech-Lead-Entscheidung Runde 7).

Lückenschluss Runde 7 (#3047 B-L5, Paket p4b), alle nur mit `--konfig`:

- **Trip, amtliche Warnungen:** Schalter nach der E4-Regel („Briefing ODER
  Alarm an → beides an", `warnungen_an`). Beide aus → weder Warnblock (HTML
  `.wb`, Klartext `━━ Amtliche Warnungen ━━`, Kompakt `== Warnungen ==`) noch
  Hinweis „nicht abrufbar" (kein Abruf). An → stehen sie, wenn vorhanden, an
  erster Stelle (WV6/AC-25): Klartext/Kompakt erste Inhaltszeile nach dem Kopf
  (davor höchstens der Hinweis „nicht abrufbar"), HTML vor Tageslage,
  Metriken-Überblick und erster Etappentabelle. Meldungen
  „Amtliche Warnungen (Klartext) erscheinen, obwohl …" bzw. „… stehen nicht an
  erster Stelle".
- **Trip, Kachelfolge des Metriken-Überblicks:** die Kacheln folgen der Folge
  der E-Mail-Liste (#1703 S7) in HTML, Klartext und Kompakt; die Metrik einer
  Kachel wird am Katalogtext (`mail.pille.*`, Register-Label) erkannt, eine
  unbekannte Form bleibt ungeprüft, eine fehlende Kachel (keine Werte) ist
  erlaubt, eine Kachel einer nicht gewählten Größe ist ein Fehler.
- **Ampelfarbe (Trip und Orte):** Grenzen nach der Rückfallkette ADR-0106
  (`ampel.template` > `preset_name` > Profil > „allgemein", Abo-Grenzen je
  Metrik überschreiben; gelesen wird nur die statische Vorlagentabelle). Trip:
  je Stunde für die Ampel-Spalten `_AMPEL_SPALTEN` (seit #2799 S7a2: Temperatur,
  Wind, Böen, Regen, Regen-W., Sicht, Bewölkung, tiefe Wolken, Taupunkt, seit #2799 S7a3a Schneehöhe, seit #3260 S3c gefühlte Temperatur, UV, Neuschnee; Sicht
  Zelle in km gegen Grenzen in m, `_ANZEIGE_FAKTOR`; Sonnenstunden-Stundenspalte
  bewusst nicht, nur Tageswert). Die Liste ist von Hand gepflegt und per pytest-
  Ratsche an `faerbt_an("stundentabelle", …)` gebunden
  (`test_ac10_validator_prueft_genau_die_stundentabellen_menge`). Wolken-Symbol
  (Einfach) ist kein Vergleichswert. Zahl-Zelle (Roh) gegen ihre Tönung
  (ungetönt = grün); Ampelpunkt (Einfach) gegen die Klartext-Zahl derselben
  Stunde, sonst gegen den Rohwert aus `--ampel-werte JSON` (Prüfdaten, nur mit
  `--konfig`: `{"gust": {"1": [45, …]}}`, Größe → Segment N = N-te
  Etappen-Stundentabelle → Wert je Stunde; ungültig = Exit 2). Die Wortstufe
  des Klartexts (seit Spec #3122 Nr. 4) ist kein Vergleichswert: ihre Skala ist
  fest, die Ampel folgt den Grenzen des Abos (#3237). Ampelpunkt ohne Zahl und
  ohne Rohwert = Befund „kein Vergleichswert“, nie stilles Bestehen. Erste
  Abweichung je Tabelle und Spalte. Orte: Tönung der Zahl-Zellen der Übersicht
  (Temperatur, gefühlte Temperatur, Wind, Böen, Niederschlag, Regen-W., UV, Neuschnee; Sicht ungeprüft; seit #3260 S3c). Eine
  gerundete Zahl darf eine halbe letzte Stelle abweichen.
- **Orte, Ampelpunkt (Einfach, seit #3260 S1d2):** jeder Punkt in der Übersicht
  (erste Abweichung je Zeile) und Stundenverlauf (HTML, je Ort und Spalte)
  wird gegen die Abo-Stufe geprüft. Vergleichswert: Zahl der Zelle, sonst Rohwert aus
  `--ampel-werte JSON` (Form: `{"gust": {"uebersicht": [45, …], "1": [45, …]}}`;
  `uebersicht` je Ort, Ort-Nr je Stunde), sonst Befund „Farbe nicht pruefbar“. Wind mit
  Kompass (Sektoren): Windstufe ist Untergrenze, höhere Stufe besteht; die Richtungsstufe
  prüft `--windrichtung`. Benannte Ausnahmen: `AMPEL_AUSNAHMEN` in
  `_soll_aus_konfiguration.py` (derzeit leer; Zahl darf nur sinken).
- **Trip, Stundenband (seit #3091):** erlaubt sind Stunden ab Tagesfensterbeginn
  (Regel `tagesfenster` = ADR-0035; der erste Etappenteil beginnt am Fensterstart,
  ein früherer Etappenstart weitet das Band nicht) bis zum späteren aus
  Fensterende und 22; Fenster über Mitternacht → keine Stundengrenze. Ohne
  `--konfig` gilt das Vorgabe-Fenster, Band 04–22.
- **Sonne-Pille (seit #3091):** die Pille liest das ganze Tagesfenster, die
  Etappentabellen nur den Etappenteil; Pille ≥ Tabellensumme, und höchstens um
  die Fensterstunden ohne Tabellenzeile größer (Rest steht in „Nacht am Ziel"). Nur mit `--konfig` (Fenster bekannt); ohne `--konfig` gilt strenge Gleichheit.
- **Orte, Grundauswahl nie eingestellt** (`active_metrics` fehlt, keine
  Kanal-Liste): Soll = alle Zeilen der Übersicht in Standardfolge
  (`CV2_ZEILEN`), wie die Mail; vorher blieb die Zeilenliste ungeprüft.
- **Orte, Zieltag:** Klartext `Datum:` gegen `Erstellt:` — Morgen-Slot
  (`morning_enabled`, Vorgabe an) = derselbe Tag, Abend-Slot
  (`evening_enabled`) = der Folgetag; sind beide an, ist beides erlaubt.
- **Orte, Hinweis „nicht abrufbar" bei Schalter aus:** beide Schalter aus →
  kein Abruf, also auch kein Hinweis (HTML und Klartext).

Nachweis: `test_r7b_*` in `tests/tdd/test_einstellung_gleich_mail_validatoren.py`
(echte Mail besteht, gezielt verfälschte scheitert).

Bereichsname „Orte“ (#3122 B5, ADR-0124 Nr. 10, AC-35/AC-36), nur mit `--konfig`:

- **Kopf:** HTML-Kennzeile `ORTE · {Vorlage}` (EN `LOCATIONS · …`), erste
  Klartext-Zeile `ORTE`/`LOCATIONS`; sonst `NAME: Kopf 'ORTE' fehlt (HTML|Klartext)`.
- **Alter Bereichsname:** „Vergleich“ (deckt „Orts-Vergleich“, „Ortsvergleich“)
  und „Orts-Briefing“, in englischen Mails zusätzlich „comparison“, im
  lesbaren HTML-Text und im Klartext → `NAME: alter Bereichsname (…)`.
- **Nutzerdaten zählen nicht:** Orts- und Abo-Namen aus Konfiguration und Mail
  (z. B. „Vergleichsberg“, „Comparison Peak“, bei einem Ort „Alle Orte Bar“)
  werden vor der Prüfung ausgeblendet; geprüft werden nur die festen Texte.
- **Genau ein Ort** (eine Ortsspalte in der Übersicht): kein „alle Orte“/„1 Orte“
  (EN „all locations“/„1 locations“) → `NAME: Text setzt mehrere Orte voraus (…)`;
  der Fuß trägt „1 Ort · Vorlage“ (EN „1 location · Template“), sonst
  `NAME: Fuss '1 Ort · Vorlage' fehlt bei einem Ort (HTML)`. Die Untergrenze
  der Ortszahl: Standard mindestens 1 Ort (#3588); mit `--konfig` die Ortszahl des Abos;
  ein gesetztes `--min-locations` hat Vorrang.

Nachweis: `test_b5_*` in `tests/tdd/test_einstellung_gleich_mail_validatoren.py`.

**Auflösung des Verbots aus #1381:** Eine feste Spaltenfolge (`_HOUR_COLUMNS_V2`)
wird weiterhin **nie** vorausgesetzt — die Folge ist seit #1359 frei
einstellbar, die alte Kanon-Projektion lehnte korrekte Mails ab und blockierte
das Renderer-Commit-Gate #811. Neu ist nur, dass das Soll nicht mehr fest ist,
sondern aus der gespeicherten Konfiguration genau dieses Nutzers stammt: eine
Mail mit der vom Nutzer gewählten Folge besteht immer, eine abweichende nicht.
Reihenfolge nur gegen die gespeicherte Konfiguration, nie gegen eine feste
Folge. Nachweis ohne Netz: `tests/tdd/test_einstellung_gleich_mail_validatoren.py`
(per `--eml`, Fallliste `tests/fixtures/einstellung_gleich_mail/fallliste_validatoren.json`).

```bash
uv run python3 .claude/hooks/briefing_mail_validator.py --mail-type trip-briefing \
    --subject-contains "<Marker>" --to-contains "<Nutzer>" --konfig trip.json
uv run python3 .claude/hooks/email_spec_validator.py \
    --subject-contains "<Marker>" --to-contains "<Nutzer>" --konfig preset.json --orte orte.json
```

Das Postfach ist geteilt: `--konfig` setzt voraus, dass die geprüfte Mail dem
Nutzer des JSON gehört (Auswahl über `--to-contains`).

Bequemer Weg gegen echt zugestellte Staging-Mail (#3037): der Mail-Prüfweg legt
Wegwerf-Nutzer und Objekt an, liest es per API (`GET /api/trips/{id}` bzw.
`/api/compare/presets/{id}`), legt `konfig.json` (+ `orte.json`) privat (0700/0600)
ab, ruft den Validator mit `--konfig`/`--orte`/`--to-contains +<tag>@` und löscht alles danach:
`python3 .claude/tools/staging_mail_pruefen.py --typ trip|compare --konfig [--orte-anzahl 1|3]`
(GET-Fehler ⇒ Exit 2, kein Validator-Lauf). Mit `--konfig` setzt der Lauf beim Orts-Vergleich
die Roh-Form für E-Mail und Stundenverlauf per Read-Modify-Write (`kind=vergleich`, #3260 S1d2),
damit die Mail prüfbare Zahlen statt reiner Ampelpunkte trägt; Orte-Einfach-Mails ohne Rohwert
sind mit `--konfig` rot (gewollt).

## Windrichtungs-Färbung — `--windrichtung JSON` (seit #3232, Nachzug #3228)

Beide Validatoren prüfen mit `--windrichtung` die Windrichtungs-Färbung aus #3228
gegen ein **ausdrückliches Soll**. Das Soll druckt `scripts/send_gate_test_mails.py`
je Gate-Mail als Zeile `Soll Windrichtung: {…}`. Der Validator rechnet die Stufe
nicht nach (Schutz gegen Selbstbestätigung). Ohne den Schalter bleibt jedes
Verhalten unverändert.

- **Briefing** (`briefing_mail_validator.py`, Schlüssel `wind_zellen`):
  Segment-ID (Zahl-Text) → erwartete Stufe der Wind-Zelle je Stunde. Geprüft werden
  Tönung und Ampelpunkt. **Positionsregel:** Segment N = N-te Etappen-Stundentabelle
  der Mail (ohne Nacht). IDs außerhalb 1..Tabellenzahl werden gemeldet, nie still
  übersprungen. Nur Format `full`. Bei anderem `X-GZ-Format` meldet der Validator
  `SOLL: Windrichtung nur im Format full pruefbar (X-GZ-Format=…)`. Im Ampel-Modus
  setzt der Renderer zu jeder Tönung einen Punkt derselben Stufe. Fehlt er bei einer
  Tönung ungleich green, lautet die Meldung `Toenung X/Punkt fehlt`.
- **Vergleich** (`email_spec_validator.py`, Schlüssel `orte`): Ortsname →
  `[Stufe Windrichtungs-Zeile der Übersicht, Stufe Wind-Zelle je Stunde]`.
  Der Stundenverlauf wird als Liste verglichen, die Meldung nennt die Stunde.
- Gemeinsame Hilfsfunktion `zellstufe()` und Eingabeprüfung
  `windrichtung_soll_parsen()` in `_soll_aus_konfiguration.py`. Ungültige Eingabe
  (kein JSON, kein Objekt, Schlüssel fehlt, nicht numerische Segment-ID) endet mit
  `FEHLER: --windrichtung ungueltig: <Grund>` und **Exit 2**. Exit 1 bleibt „Spec verletzt“.

```bash
uv run python3 .claude/hooks/briefing_mail_validator.py --mail-type trip-briefing \
    --subject-contains <token> --windrichtung '<Soll Windrichtung Briefing>'
uv run python3 .claude/hooks/email_spec_validator.py --mail-type compare \
    --subject-contains <token> --windrichtung '<Soll Windrichtung Vergleich>'
```

`<token>` und das Soll stammen aus der Ausgabe von `send_gate_test_mails.py` (`--only briefing`
bzw. `--only compare`, Zeilen `Token fuer diesen Lauf: …` und `Soll Windrichtung: …`). Mails mit
Tag-Betreff aus `staging_mail_pruefen.py` haben kein festes Soll; dort kein `--windrichtung`.

Nachweis ohne Netz: `tests/tdd/test_feat_3228_windrichtung_validatoren.py`.

## Eine Form je Stelle — Soll je Zelle (#3260 Scheibe D1, ADR-0127)

Nur mit `--konfig`. Je Stelle und Zelle
erwarten die Validatoren **genau eine** Darstellungsform, abhängig von Einstellung
Einfach (nicht roh) bzw. Roh. Die Soll-Tabelle ist im Prüfcode **von Hand** geschrieben
(`soll_form()` in `_soll_aus_konfiguration.py`, aus `feat_3122` Teil A Nr. 4), kein Import aus
dem Produkt. Klassen der Zellform (`zellform()`): `ampel` (Punkt, `border-radius:50%`),
`zahl` (Ziffern), `kompass` (Himmelsrichtung DE/EN), `symbol` (nur Bildzeichen), sonst `wort`;
leer oder Platzhalter (`–`, `-`, `—`, `·`) = keine Form, ungeprüft.

| Metrik | Stelle | Einfach HTML | Einfach Klartext | Roh (HTML + Klartext) |
|---|---|---|---|---|
| Wind, Böen, Niederschlag, Regenwahrscheinlichkeit | Trip-Etappe, Nacht, Orte-Stunden, Orte-Übersicht, Ausblick | Ampelpunkt | Wort | Zahl |
| Gewitter | Trip-Etappe, Orte-Übersicht | Ampelpunkt | Wort | wie Einfach (HTML-Ausnahme, siehe unten) |
| Gewitter | Ausblick, Kompakt | ungeprüft | ungeprüft | ungeprüft |
| Bewölkung | Trip-Etappe, Nacht, Orte-Stunden, Orte-Übersicht, Ausblick (Vollformat) | Symbol | Symbol | Zahl |
| Bewölkung | Ausblick Kompakt (ASCII) | Wort | Wort | Zahl |
| Sonnenstunden | Trip-Etappe, Nacht | Symbol | Symbol | Zahl |
| Sonnenstunden | Orte-Stunden, Orte-Übersicht, Ausblick | Wort | Wort | Zahl |
| Windrichtung | eigene Spalte bzw. Übersicht | Kompass | Kompass | Zahl |
| übrige Metriken (z. B. Temperatur, Sicht, UV) | alle | Zahl | Zahl | Zahl |
| Niederschlagsart | alle | ungeprüft | ungeprüft | ungeprüft |

- **Genau eine Form:** `darstellung_meldungen()` meldet je Tabelle und Spalte die erste Zelle in
  falscher Form. Die Meldung nennt genau eine Soll-Form ohne „oder“, z. B.
  „SOLL: Darstellung Etappen-Stundentabelle (HTML) 1: Spalte 'Wind' soll Ampelpunkt zeigen, zeigt Zahl ('12')“.
- **Windrichtung in der Wind-Zelle:** eine angehängte Himmelsrichtung (z. B. „12 W“) zählt nicht
  gegen die Wind-Form (`_ohne_richtung()`).
- **Orte-Stundenverlauf (neu in D1):** HTML-Zellen je Spalte (`_find_location_hour_table`,
  Roh-Tabelle) und Klartext-Zellen über die Kürzel der Spalte (Wert reicht bis zum nächsten
  Kürzel) werden gegen `stunden_formen` geprüft. Prüfer in `email_spec_validator.py`:
  `_soll_darstellung_stunden()`. Ohne Stundenverlauf (`stunden_an` aus) keine Prüfung.
- **Stellen, die geprüft werden:** Trip-Etappen-Stundentabelle, Nachttabelle, Ausblick (Vollformat
  und Kompakt), Orte-Übersicht (HTML + Klartext), Orte-Stundenverlauf (HTML + Klartext).
- **Benannte Renderer-Ausnahmen (AC-10):** `RENDERER_AUSNAHMEN` in `_soll_aus_konfiguration.py`.
  Das Soll bleibt; die Ist-Form der Ausnahme wird zusätzlich toleriert. Seit #3515 leer: Gewitter
  zeigt in der HTML-Mail auch bei Roh den Ampelpunkt (Trip-Etappen, Nachttabelle, Orte-Übersicht);
  die Alarm-Mail behält bei Roh das Stufenwort (Ausgabeart `alarm_html` im Katalog, ADR-0124 Nr. 11).
  Der Zähltest `tests/tdd/test_validator_genau_eine_form.py` (`HOECHSTSTAND_AUSNAHMEN = 0`)
  schlägt bei mehr Ausnahmen an; jede Ausnahme braucht eine Issue-Nummer (`#<Nummer>`).
- **Ratsche (ADR-0127 Nr. 4/5):** `AMPEL_METRIC_IDS` und `OUTLOOK_FRIENDLY_CAPABLE` werden nicht
  mehr importiert; `tests/unit/ein_katalog_ausnahmen.json` ist um diese Importe kleiner (Gate:
  `docs/reference/gates_und_ratschen.md`, Abschnitt „Ratsche Ein Katalog“).
- **Nachweis:** `tests/tdd/test_validator_genau_eine_form.py` (in-process, echte Renderer, keine Mocks).
  Der Nachweis „E2E bestanden" bleibt die echt zugestellte Staging-Mail (DE und EN).
- **Prüfkatalog „Einstellung = Mail“ (#3260 Scheibe S1e, 2026-11-29; Spec
  `docs/specs/modules/feat_3260_s1e_pruefkatalog_erwartete_form.md`):** Die Darstellungs-Fälle
  der Falllisten Trip und Orte (`tests/fixtures/einstellung_gleich_mail/`) prüfen je Metrik die
  genaue Form (`zahl`, `wort`, `symbol`, `ampelpunkt`, `kompass`) gegen die handgeschriebene
  Tabelle `SOLL` in `tests/tdd/test_feat_3260_tabelle_form_je_stelle.py`; die Test-Helfer
  `tests/helpers/einstellung_gleich_mail_{trip,orte}.py` importieren dafür keine Form aus dem Produkt.
  Der Fallisten-Wächter (`tests/tdd/test_einstellung_gleich_mail_fallliste.py`) verlangt, dass jeder
  Darstellungs-Fall auf einen `SOLL`-Schlüssel auflösbar oder ausdrücklich nicht tabellengebunden
  ist (SMS, Premium-SMS, Telegram-Resolver, Validator-Fälle, mit Verweis auf den eigenen Test).
  Benannte Ausnahmen brauchen eine Issue-Nummer; ihre Zahl darf nur sinken.
  Bekannte Einschränkung: Ausblick und Stundenverlauf der Orte sind nur für deutsche Mails
  formgenau geprüft; englische Mails bleiben binär (nur „Zahl oder nicht Zahl“).

## Kurzkanäle — `kanal_validator.py` (SMS und Premium-SMS, Trip, seit #3571)

Für SMS und Premium-SMS gibt es keine zugestellte Mail: der Sandbox-Versand auf Staging erscheint
weder beim Empfänger noch im seven.io-Journal. Deshalb schreibt der Transport auf Staging mit
(`src/output/channels/staging_mitschrift.py`): nach jedem **erfolgreichen** Gateway-Aufruf von SMS,
Premium-SMS und Telegram eine JSON-Zeile (Zeit UTC, Kanal, `user_id`, Empfänger maskiert auf die
letzten drei Ziffern, exakt gesendeter Text). Bedingung ist allein `GZ_ENV=staging`, nie
`force_test` (der gilt auch für Testnutzer auf Produktion). Datei 0600, Verzeichnis 0700, Größe
begrenzt (älteste Zeilen fallen zuerst), Ort `GZ_STAGING_MITSCHRIFT_PFAD` bzw.
`<Datenwurzel>/staging_mitschrift/kanal_mitschrift.jsonl`. Ein Schreibfehler ist nur eine Warnung,
der Versand bleibt unberührt.

```bash
python3 .claude/hooks/kanal_validator.py --kanal sms|premium_sms --konfig TRIP.json \
    (--text-datei TEXT | --mitschrift DATEI [--user-id U] [--seit ISO]) \
    [--sms-text-datei SMS] [--lang de|en] [--log-dir DIR]
```

- **Soll** allein aus dem rohen `display_config.placements.rows` (Spalte `sms`, Tabellenfolge) und
  dem statischen Kürzel-Register (`_soll_aus_konfiguration.sms_soll`), nie aus einem
  Produkt-Resolver. Premium-SMS hat keine eigene Auswahl, ihr Soll ist das der SMS.
- **Kürzel-Register** ist ein statisches Handregister in `_kanal_parser.py` (Quelle
  `docs/reference/sms_format.md`). Prüfer importieren keine Produktmodule (ADR-0127, „Ein Katalog“).
  Abweichungen vom Produkt-Katalog meldet `tests/test_kanal_parser_register_drift.py`. Bei einem neuen
  SMS-Kürzel sind `sms_format.md`, der Produkt-Katalog und das Handregister gemeinsam anzupassen.
- **Ist** aus dem Text (`.claude/hooks/_kanal_parser.py`, dort liegen seit #3571 auch die
  Textparser des Test-Orakels).
- **Geprüft:** Auswahl (gewählte Zeile fehlt, nicht gewählte steht da), Reihenfolge, Roh/Einfach je
  Zeile (SMS ohne Wahl: Standardform des Registers, #3237), Länge (SMS ≤ 160, Premium ≤ 153),
  Kürzung nur vom Listenende und nur bei Platznot, amtlicher Warnblock, `X?` und `DBG` am Ende,
  Kurzform sprachunabhängig (ein übersetztes Kürzel ist ein Verstoß). Premium-SMS muss der
  SMS-Text derselben Sendung oder dessen Neukürzung auf 153 nach `sms_format.md` §6 sein
  (DBG, hinterste Listenzeile als Ganzes, amtliche Bausteine zuletzt, einer bleibt, `X?` nie);
  Bezug ist `--sms-text-datei` bzw. im Mitschrift-Modus der jüngste `sms`-Eintrag desselben Nutzers.
- **Nicht prüfbar ohne Berichtstyp:** Nachtwerte (`N`, `FN`) stehen nur abends, `TH+:` nur mit
  Folgetag, Wintersport-Kürzel nur mit Wert; ihr Fehlen ist kein Verstoß. Wetterwerte werden nicht
  geprüft, nur die Struktur.
- **`X?` entfernt** ist nur im Premium-Modus erkennbar, nämlich gegen den SMS-Bezug derselben
  Sendung. Im SMS-Modus weiß der Validator nicht, ob `X?` fällig war, denn das steht in Laufzeitdaten
  und nicht in der Konfiguration. Dort ist ein fehlendes `X?` kein Verstoß.
- **Exit:** 0 bestanden, 1 Verstoß (Meldung nennt die Zeile), 2 Lade-/Argumentfehler (kaputte
  Konfiguration, fehlende Mitschrift, kein passender Eintrag, Premium ohne SMS-Bezug).
- **Log:** jeder Lauf schreibt `*_kanal_validation.yaml` über `_validator_log`
  (Standard `.claude/workflows/_log/` des geteilten Repos).
- **Staging-Lauf:** `python3 .claude/tools/staging_kanal_pruefen.py --kanal beide --lang de|en`
  prüft je Aufruf genau eine Sprache. Deutsch und Englisch sind zwei Aufrufe. Der Lauf
  legt einen Wegwerf-Nutzer mit Trip an, richtet ihn wie der Prüfkonto-Seed ein (Tarif premium,
  Konto-Sprache `language` = `--lang`, bestätigte erfundene SMS-Nummer über den Staging-Code,
  Premium-Rückadresse über die interne Lernroute am Loopback mit Core-Auth; Abbruch, wenn die
  Staging-`.env` einen aktiven `GZ_SEVEN_API_KEY` führt), löst „Test schicken“ je Kanal aus
  (`POST /api/briefings/{id}/send?kind=route&channel=…`), liest nur die Mitschrift-Einträge dieses
  Nutzers ab Auslösezeit und räumt im `finally` Nutzer und private Dateien weg. Die Mitschrift
  liest es per `sudo -n -u gregor-staging cat` (nur der Eigentümer kann die 0600-Datei lesen;
  überschreibbar mit `GZ_STAGING_MITSCHRIFT_LESER`), den Validator startet es über `uv run`. Orte (#3572)
  und Telegram (Trip #3573, Orte #3574) stehen in den nächsten Abschnitten.

### Orts-Vergleich (seit #3572, S2 von Epic #3090)

`--kontext auto|trip|orte` (Standard `auto`: Orte an `location_ids` oder `kind` der Konfiguration,
sonst Trip). Konfiguration ist das gespeicherte Compare-Preset.

- **Soll** (`_soll_aus_konfiguration.orte_sms_soll`) aus dem rohen `placements.rows`, Spalte `sms`:
  Zeile gewählt, wenn `places.sms` nicht `false` ist und ihre Metrik in `active_metrics` steht, in
  Tabellenfolge; die SMS hängt nicht am E-Mail-Schalter. Ohne `rows` gilt die Grundauswahl, nie
  eingestellt die Übersicht der Mail (`D W R PR TH SU CT UV VS SD NS L G …`, `L` im Bereich
  von `D`). `N`, `FN`, `TH+:`, `TF` entfallen immer; Wolken stehen immer als Zahl (`CT84@16`, E2
  #3260; seit #3816 ohne Wahl), eine Stufe ist ein Verstoß.
- **Zerlegung** (`_kanal_parser.orte_teile`): Ortsteile `O{n} …`, `O{n} n/a`, ` +k Orte`, `X?` am
  Ende; je Ortsteil dieselbe Token-Prüfung wie beim Trip.
- **Geprüft:** Ortsnummern aufsteigend, nie größer als die Zahl der Orte, ohne ` +k Orte`
  lückenlos; Kürzung Stufe 1 gleich viele Listenzeilen je Ort (Wintersport ausgenommen), vom
  Listenende, nur bei Platznot; Stufe 2 `k` = Zahl der nicht gezeigten Orte, genau eine Zeile je
  Ort, entfallene Nummern größer als jede gezeigte Nummer eines Orts ohne Warnung; Stufe 3 null
  Zeilen nur bei einem Ort oder nur gewarnten Orten; Wintersport ohne Wert (`SD?`) ist ein
  Verstoß; ` +k Orte` unübersetzt; `X?` genau einmal am Ende; Länge 160 bzw. 153; `...` am Ende ist
  ein Verstoß.
- **Premium-SMS (Orte):** keine Neukürzung aus dem SMS-Text (der Renderer rechnet bei 153 aus den
  vollen Daten neu). Orte-Regeln mit Grenze 153, Ortsnummern Teilmenge der SMS-Ortsnummern, `X?`
  der SMS fehlt nie; hat die SMS höchstens 153 Zeichen, gleiche Struktur (Orte, Kürzel, Form),
  abweichende Werte sind nur ein Hinweis.
- **Staging-Lauf:** `staging_kanal_pruefen.py --kontext trip|orte|beide` (Standard `beide`), ein
  Wegwerf-Nutzer für Trip und Orte, Vergleiche mit 3 Orten (Stufe 1) und 8 Orten (Stufe 2),
  Testversand `kind=vergleich`. Amtliche Warnungen und `X?` kommen auf Staging selten vor; fehlen
  sie im Live-Text, steht die Regel als „nicht vorgekommen“ in der Ausgabe (belegt nur in der
  Kern-Schicht). Telegram der Orts-Vergleiche prüft derselbe Orte-Lauf (#3574, Abschnitt
  „Telegram, Orts-Vergleich“).

### Telegram, Trip (`--kanal telegram`, seit #3573)

```bash
python3 .claude/hooks/kanal_validator.py --kanal telegram --konfig TRIP.json \
    (--text-datei BUBBLES | --mitschrift DATEI [--user-id U] [--seit ISO]) \
    --lang de|en [--kontext route] [--log-dir DIR]
```

- **Stil folgt der gespeicherten Konfiguration** (`report_config.telegram_style`):
  - *ausführlich* (`rich`): die Bubbles werden von `_telegram_pruefung.py` geprüft (erste Nachricht mit Achtung-Block, ADR-0136). `--text-datei`
    trägt die Bubbles getrennt durch eine Zeile `---`, der Mitschrift-Modus alle Telegram-Einträge
    des Nutzers ab `--seit` in Zeitfolge. `--lang` ist Pflicht (Exit 2 ohne).
  - *Kurzstil* (`kurzform`): die eine Nachricht ist der SMS-Text zur SMS-Liste und wird mit den
    SMS-Regeln geprüft (≤ 160 Zeichen, Kürzel unübersetzt, #3047 AC-22).
- **Soll** (`_soll_aus_konfiguration.telegram_soll`) allein aus dem rohen `placements.rows` (Spalte
  `telegram`, `formats.telegram`) und dem Handregister `_kanal_parser.TELEGRAM_*` (Kürzel, Größen mit
  zwei Telegram-Formen, Standard); Drift-Wächter `tests/test_kanal_parser_register_drift.py`.
  Nie über `resolve_channel_lists`. Die Tagesfenster-Größen und Nachtgrößen sind nie Zeile oder Spalte.
- **Geprüft:** „Auf einen Blick“ (erste Nachricht) = genau alle Zeilen der Telegram-Liste in gespeicherter Folge, je Zeile „Symbol Label Wert“;
  Achtung-Block = genau die Wertzeilen ab gelb, Zeichen für Zeichen wie unter „Auf einen Blick“ (dahinter nur ` · Segmente`), Warnzeilen am Ende, sonst „✅ nichts Auffälliges“; Datenhinweise im aufklappbaren Block „Hinweise zu den Daten“;
  Segment-Tabelle(n) = genau die ersten 7 Zeilen als Spalten (Windrichtung mit Einfach steckt in der
  Windzeile und belegt weder Zeile noch Spalte); Hinweis „… +N weitere Wettergrößen nur als Tageswert
  (Telegram-Limit)“ mit N = Zeilen − 7 im Katalogwortlaut `allgemein.telegram_limit.route.*` der
  Kontosprache, bei höchstens 7 Zeilen kein Hinweis; Roh/Einfach je Zeile in „Auf einen Blick“ und Tabelle
  (nur Größen mit zwei Telegram-Formen); Sprache von Überschrift, Zeitspalte und Hinweis.
- **Kontextneutral:** `--kontext route` (gleichbedeutend `trip`; Standard `auto` erkennt den Trip
  an der Konfiguration) prüft den Trip; `vergleich` bzw. `orte` (auch `auto` mit Orts-Konfiguration)
  prüft das Orte-Briefing (nächster Abschnitt, #3574); eine Trip-Konfiguration mit `--kontext
  orte|vergleich` endet mit Exit 2.
- **Einschränkung:** bricht der Renderer eine zu breite Tabelle auf 32 Zeichen um, ist die Kopfzeile
  unvollständig; der Prüfer meldet dann einen `HINWEIS` und prüft die Spalten dieser Tabelle nicht.
  Wetterwerte, `@h`-Marken, Ausblick und Aktionen-Bubble werden nicht geprüft.
- **Staging-Lauf:** `python3 .claude/tools/staging_kanal_pruefen.py --kanal telegram --lang de|en
  [--stil rich|kurzform]` (`--kanal alle` = SMS, Premium-SMS und Telegram). Der Wegwerf-Nutzer wird vorher
  über den Verbindungs-Token und die interne Route `telegram-connect` mit einer erfundenen, je Lauf
  eindeutigen Chat-ID verbunden (Staging leitet jeden Versand auf den Test-Chat um); der Validator
  bekommt alle Telegram-Einträge des Nutzers ab Auslösezeit. **Live-Lauf offen (Server):** die Kern-Tests
  laufen ohne Netz, der Lauf gegen Staging steht für DE und EN noch aus (#3573).

### Telegram, Orts-Vergleich (`--kanal telegram --kontext vergleich`, seit #3574)

```bash
python3 .claude/hooks/kanal_validator.py --kanal telegram --kontext vergleich --konfig PRESET.json \
    (--text-datei NACHRICHTEN | --mitschrift DATEI [--user-id U] [--seit ISO]) \
    --lang de|en [--orte ORTE.json] [--briefing morning|evening] [--log-dir DIR]
```

- **Kontext:** `--kontext vergleich` ist gleichwertig mit `orte` und mit `auto` bei einer
  Orts-Konfiguration (`location_ids`/`kind`, #3572). Eine Trip-Konfiguration im Orte-Kontext endet
  mit Exit 2. **Grenze:** `auto` erkennt die Hülle `{"preset": …, "orte": …}` nicht als Orte
  (das Kontextschema von #3572 schaut nur auf `location_ids`/`kind` der obersten Ebene); eine Hülle
  bitte mit `--kontext orte` (oder `vergleich`) prüfen.
- **Zustellung = mehrere Nachrichten** (Normalstil, ADR-0134, `render_compare_telegram`, `parse_mode="HTML"`):
  eine Kopf-Nachricht plus je Ort eine Nachricht in Abo-Folge. `--text-datei` trägt sie getrennt durch eine
  Zeile `---`; der Mitschrift-Modus nimmt alle Telegram-Einträge des Nutzers ab `--seit` in Zeitfolge.
  Kurzstil: eine Nachricht (Orte-SMS, `parse_mode=None`), der jüngste Eintrag bzw. der Text.
  `--konfig` ist das rohe Orte-Preset (oder die Hülle `{"preset": …, "orte": {"<id>": "<Name>"}}`), `--orte`
  die Ortsnamen (Verzeichnis, `/api/locations`-Liste oder Zuordnung) für die Ortsfolge. `--lang` ist Pflicht
  (Exit 2 ohne), `--briefing` wählt den Briefing-Typ des Versands für den Ausblick (ohne Angabe: irgendein Briefing).
- **Soll** (`_telegram_pruefung_orte.py`, `telegram_orte_soll`) allein aus dem rohen `display_config.placements.rows`
  (Spalte `telegram`, `formats.telegram`), der Grundauswahl `active_metrics` und dem Handregister
  `PAAR_ZU_KEY`/`ZWEI_FORMEN`/`STANDARD_EINFACH` (Drift-Wächter in `tests/tdd/test_3574_telegram_orte_validator.py`).
  Nie über `resolve_compare_render_options`/`resolve_channel_lists`. `places.telegram = false` nimmt die Zeile
  heraus, eine Zeile der Grundauswahl ohne Tabellenzeile steht hinten, die erste Zeile je Metrik zählt.
  Zerlegung der Nachricht: `_kanal_parser.telegram_ortsbloecke`/`telegram_zellen`; der Orakel-Parser
  `parse_compare_telegram`/`compare_telegram_erwartung` lebt ebenfalls in `_kanal_parser.py`.
- **Geprüft** (`telegram_format.md` §2 „Orte-Briefing“, Modul `_telegram_pruefung_orte.py`): Kopf-Nachricht =
  erste Nachricht mit Titel `{Abo} · {Briefing-Art} · {Datum}` und Zeile „N Orte: …“ in Kontosprache (Abo-Folge), sonst
  nur der Hinweis „Warnungen nicht abrufbar“, der Nachhol-Absatz und die Kürzel-Legende (#3869, unten); je Ort genau
  eine Nachricht, die mit `📍 Name` beginnt (fehlend, doppelt, zusätzlich oder in falscher Folge = Verstoß; eine alte
  Einzelnachricht ohne `📍` fällt durch), nur bei Überlänge gefolgt von `📍 Name (Fortsetzung)` / `(continued)`;
  höchstens 4096 Zeichen je Nachricht; Auswahl und Folge der Wertzeilen wie in der Tabelle; **jede Wertzeile mit dem Symbol ihrer Metrik**
  (`Symbol Label Wert`, #3710); sichtbar die Plätze 1–7 und jeder spätere Wert mit Ampelpunkt, der
  Rest unter „Weitere Werte“ im aufklappbaren Block (höchstens ein Block, am Ende, ohne Tabelle; #3869); eine Zeile ohne Wert nur im Hinweis „ohne Wert: …“ (nur bei gespeicherter Auswahl);
  Roh/Einfach je Zeile (nur Größen mit zwei Telegram-Formen: Wind, Böen, Regen, Regenwahrscheinlichkeit, Wolken,
  Sonne, Windrichtung); kein grünes 🟢, keine Stundenmarke `@14`, Stunde „· 14 Uhr“ / „· 14:00“; das Wort
  „Vergleich“ kommt nie vor; der 3-Tages-Ausblick je Ort nur wenn der Ausblick des Briefings an ist; Ortsfolge gegen
  `location_ids`; ein Ort mit Abruffehler trägt keinen Werteblock.
  Seit #3840, Stand #3869 zusätzlich (Modul `_telegram_pruefung_orte_tabellen.py`, Fälschungen je Regel in
  `tests/tdd/test_3869_telegram_orte_validator.py`):
  - **Stundenverlauf** sichtbar, Überschrift „Stundenverlauf (Ortszeit)“ bzw. EN „Hourly view (local time)“ in
    Kontosprache; eine oder mehrere Tabellen, jede mit eigener Zeitspalte und denselben Stunden, jede Spalte nur
    einmal, jede Zeile höchstens 32 Zeichen, keine Einheit (`°`, `%`) in den Zellen. Kein Hinweis auf gekappte Spalten.
  - **3-Tages-Ausblick** sichtbar vor dem aufklappbaren Block: fette Überschrift, höchstens eine Tabelle, jede Zeile
    höchstens 32 Zeichen, nie ohne Inhalt. Seit #3872 ist jede Größe genau eine Zeile. Verstoß: eine Zeile „ohne
    Namen“, „ohne Wert unter Mi, Do, Fr“ (`–` zählt als Wert) oder „Wert '41' steht nicht unter Do“ (er endet nicht
    mit dem Tageskopf). Kurznamen bei Platzmangel („Temp °“, „Gef. °“ / „Feels °“) bestehen.
  - **Vermerke** (`09–11, 14 Uhr ↳ …`, `Mi–Fr ↳ …`): gleicher Text nur einmal, in Kontosprache.
  - **Legende** im Kopf: genau ein aufklappbarer Block, wenn ein Ort einen Stundenverlauf zeigt, sonst keiner; erklärt
    genau die gezeigten Kürzel in deren Folge und Kontosprache, zuletzt die Ampelpunkte; höchstens 44 Zeichen je Zeile.
  - **„ohne Wert: …“**: höchstens eine Zeile je Ort, volle Namen, jeder einmal, nur gewählte Größen; Zusatz „(heute)“
    bzw. „(Ausblick)“ passend zum Inhalt der Nachricht, „(Ausblick)“ nur für Größen, die für den Ausblick gewählt sind.
  - **Vollständigkeit** gegen `places.hourly`/`places.outlook` (Soll wie bei der Orte-Mail). Verstoß: eine gewählte
    Ausblickzeile fehlt, ohne in „ohne Wert“ zu stehen; der Stundenverlauf fehlt ganz; eine nicht gewählte
    Stundenspalte; Stundenspalten in falscher Folge. Nur `HINWEIS` (Exit 0): „gewaehlt, aber nicht im
    Stundenverlauf: …“ für einzelne Stundenspalten.
- **Kurzstil** (`display_config.telegram_style = kurzform`): der Text ist die Orte-SMS (`O1 … O2 … +k Orte X?`),
  höchstens 160 Zeichen, Ortsteile aufsteigend, jedes Token ein Register-Kürzel (ein übersetztes oder
  ausgeschriebenes Kürzel ist ein Verstoß, ADR-0104). Der Inhalt der Orte-SMS gegen die SMS-Liste gehört der
  Orte-SMS-Prüfung (#3572).
- **Einschränkung:** die Vortag-Zeile „Ggü. Vortag: …“ (#3342, nur Sprache), der Warntext, die Zeile „Warnquelle: …“
  und die Werte in Stundenverlauf und Ausblick werden nicht inhaltlich geprüft: eine falsche Zahl in einer Zelle oder
  ein fehlender Vermerk fällt nicht auf. Eine **einzeln** fehlende Stundenspalte (in Tabelle und Legende) ist kein
  Verstoß, nur ein `HINWEIS`: der Renderer nennt eine reine Datenlücke bei den Stunden nicht, sie ist von einem Wegfall
  nicht zu unterscheiden. Steht ein `HINWEIS` da, Spalten gegen die Stundentabelle der Mail desselben Versands halten
  (automatisch: `tests/tdd/test_3869_telegram_orte_nachpruefung.py`). Umgekehrt meldet der Validator zwei seltene
  Datenlücken als Verstoß, obwohl die Nachricht richtig ist: ein Tageswert fehlt, obwohl die Größe anderswo einen Wert
  hat, und alle gewählten Stundenspalten fehlen bei vorhandenen Tageswerten.
- **Staging-Lauf:** `python3 .claude/tools/staging_kanal_pruefen.py --kanal telegram --kontext orte --lang de|en`
  (oder `--kanal alle`; nur Stil `rich`): derselbe Orte-Lauf wie #3572 (ein Wegwerf-Nutzer, Orts-Vergleiche mit
  3 und 8 Orten) verbindet Telegram mit einer erfundenen Chat-ID, löst je Orts-Vergleich
  `POST /api/briefings/{id}/send?kind=vergleich&channel=telegram` aus, gibt alle Telegram-Nachrichten dieses
  Nutzers ab Auslösezeit (Kopf plus je Ort eine) in Zeitfolge mit gespeichertem Preset, Ortsnamen (`--orte`, privat 0600), Konto-Sprache und
  `--briefing morning` (der Einzelversand des Orts-Vergleichs ist im Produkt das Morgen-Briefing) an den
  Validator (`--kontext orte`) und räumt im `finally` Presets, Orte, Nutzer und private Dateien weg.
  **Live-Lauf offen (Server):** die Kern-Tests laufen ohne Netz, der Lauf gegen Staging steht für DE und EN
  noch aus (#3574).

## 1. `email_spec_validator.py` — Orts-Vergleich-Mail (ZWINGEND)

**Geltungsbereich:** prüft **ausschließlich** den **Orts-Vergleich-Mail**-Pfad, seit
Issue #1108 auf den **v2-Vertrag** (`render_compare_html()`, Issue #1110) umgestellt.
Fest auf dessen Struktur verdrahtet: eine **Übersichtstabelle** (Metriken × Orte)
mit der Warn-Zeile „Amtliche Warnungen" als **erster Datenzeile** (identifiziert
die Tabelle, ersetzt die alte `class="matrix-table"`-Erkennung) sowie eine
**Stundentabelle je gelistetem Ort**. Seit Issue #1106 sind die Stundenverlauf-
Spalten konfigurierbar (9 wählbare Wert-Spalten: Temp/Gef./Wind/Böen/Regen/UV/
Gew./Regen-W./Sicht, Wolken entfernt), seit Issue #1359 auch ihre Reihenfolge.
Der Validator prüft dafür **keinen Exakt-Vertrag**: `_HOUR_COLUMNS_V2` ("Zeit"
+ die 9 Metriken) ist eine **Allowlist, keine Reihenfolge-Vorgabe** (#1381).
Gültig ist eine **Teilmenge in beliebiger Reihenfolge**: "Zeit" muss erste
Spalte sein und mindestens eine Wert-Spalte muss vorhanden sein
(Mindestspalten-Regel), jede weitere Spalte muss in `_HOUR_COLUMNS_V2` stehen
(keine Fremdspalten) und darf nur einmal vorkommen (keine Duplikate) — beides
mit eigener Fehlermeldung, die die betroffene Spalte benennt. Zusätzlich gilt
eine **Cross-Location-Konsistenz-Regel** (Adversary-Fix #1106): die
Spaltenauswahl **und ihre Reihenfolge** gelten mail-weit für alle Orte in einem
Versand — weicht die Stundentabelle eines Ortes von der des ersten
(strukturell gültigen) Ortes ab, ist das ein Fehler, auch wenn beide Tabellen
isoliert betrachtet je eine gültige Teilmenge wären. Es gibt **keine feste Metrik-Zeilenanzahl** mehr in der
Übersichtstabelle — sie darf preset-bedingt auf Warn-Zeile + einzelne
Metriken gefiltert sein (#1104); Mindestanforderung ist Warn-Zeile +
≥1 numerische Zeile. **Score-/Winner-Sprache ist ein Fehler, keine Pflicht** —
es gibt keine Winner-Box/„Empfehlung"-Sektion mehr; ein Treffer auf „Score"
(mit Zahlen-Kontext), „Winner", „Empfehlung", „Bester Standort" oder „🏆" im
Mail-Body wird als Vertragsverletzung gemeldet (Wortgrenzen-Regex, keine
ungebundene Substring-Suche — Ortsnamen wie „Scoresbysund" lösen keinen
False-Positive aus).
Eine **Trip-Briefing-Mail** (anderer Versandpfad, n Stundentabellen pro Etappe,
kein Übersichtstabellen-Vertrag) kann diesen Validator **strukturell nie**
bestehen → Dauer-Exit-1.

**Kompakt-Zweig (seit #3059):** trägt die Mail `X-GZ-Format: compact`, entfallen
die HTML-Prüfungen; geprüft wird (Fehler mit Präfix `COMPACT:`): genau ein Teil
`text/plain`, reines ASCII (7bit oder quoted-printable), unter 2048 Byte, keine
Stundentabelle (zwei oder mehr Zeilen mit `HH:MM` am Anfang); mit `--konfig` je
Ort der Konfiguration genau eine Ortszeile (beginnt mit dem ASCII-gefalteten
Namen) in der Folge von `location_ids`, ein Kürzungs-Hinweis `+N …` erlaubt das
Fehlen der letzten N Orte. Mit `--konfig` wird außerdem das Format gegen
`display_config.email_format` des Presets geprüft (fehlend = `full`, Ist ohne
Kopf = `full`): Abweichung → `SOLL: Format '<ist>' statt '<soll>'`, Exit 1 —
in beiden Richtungen. Kein neues CLI-Flag.

```bash
uv run python3 .claude/hooks/email_spec_validator.py
```

Prüft: Struktur, Location-Anzahl, Plausibilität, Format, Vollständigkeit der
Orts-Vergleich-Mail. Läuft in der Acceptance-Stage gegen die Staging-Mail:
Wegwerf-Nutzer mit Plus-Adresse `gregor-test+<tag>@henemm.com`, die Zustellung
landet im Postfach `gregor-test@henemm.com`; IMAP-Quelle ist dieses Stalwart-
Test-Postfach (`mail.henemm.com`). `fetch_latest_email()` priorisiert seit #972
`GZ_TEST_IMAP_USER`/`GZ_TEST_IMAP_PASS` vor `GZ_IMAP_*`/`GZ_SMTP_*`, sodass
verlässlich gegen das Test-Postfach geprüft wird. Credentials aus den Settings —
niemals im Klartext. Kein Gmail.

**Herkunft im Log (seit #3503):** das `*_email_validation.yaml` trägt `quelle: imap`
(IMAP-Abruf) bzw. `quelle: eml` (`--eml`). Das Renderer-Mail-Gate zählt nur
`quelle: imap`; ohne Test-Postfach (z. B. iMac) gilt alternativ der lokale
Render-Nachweis `renderer_mail_gate.py record-compare-lokal` (Details:
`docs/reference/gates_und_ratschen.md`).

**Übergangs-Union der Übersichts-Beschriftungen (#1420, Prüfdatum 2026-10-27):**
`_OVERVIEW_METRIC_CHECKS` kennt 46 statt 24 Beschriftungen — die heutigen
deutschen **und** die englischen Kurzformen, auf die #1401 A2b umstellt (samt
den auswahlabhängigen Formen „Temp"/„Temp max"/„Temp min", analog „Feels").
Strikt additiv, damit A2b die Mail umstellen kann, ohne dass die 24
Plausibilitätsprüfungen still in den `continue`-Pfad zurückfallen. Dasselbe
Muster wie `_HOUR_COLUMNS_V2` (#1404). Das Prüfdatum ist ein reiner
Erinnerungsmarker **ohne** Verhaltenszweig — eine Selbstverengung am Stichtag
würde die dann korrekte Mail ablehnen. Rückbau nach A2b.

**Nur bei Exit 0** darfst du „E2E Test bestanden" sagen. Einfache String-Checks
beweisen NICHTS — sie prüfen nicht, ob Daten SINNVOLL sind.

**Bekannte Grenze:** Der Validator prüft nur den statischen
v2-Struktur-Vertrag (Warn-Zeile + ≥1 numerische Zeile genügt). Ob die im Preset
tatsächlich aktivierten Metriken korrekt angezeigt werden, prüft er nur mit
`--konfig` (Abschnitt „Soll aus der gespeicherten Konfiguration", #3047).

**Bekannte Grenze (Folge-Issue #1150):** Seit Issue #1107 kann die komplette
Stundenverlauf-Sektion je Compare-Preset abgeschaltet werden
(`ComparePreset.hourly_enabled=false`, Marker-Header
`X-GZ-Compare-Hourly-Enabled: false`). Der Validator liest diesen Header
noch nicht und fordert weiterhin für jeden gelisteten Ort eine Stundentabelle
— eine bewusst so konfigurierte Mail wird daher fälschlich als strukturell
unvollständig gemeldet (Dauer-Exit-1 für diesen Fall). Grund: Validator-Dateien
(`.claude/hooks/*`) dürfen nicht im selben Workflow geändert werden, dessen
Ergebnis sie prüfen sollen (`feedback_validator_changes_own_workflow`). Die
Erweiterung (`validate_structure(hourly_enabled=...)`, Header-Auswertung in
`run_validation()`) ist als eigener Workflow unter Issue #1150 ausgelagert.

## 2. `briefing_mail_validator.py` — Trip-Briefing-Mail (seit #733)

**Geltungsbereich:** kanonisches Acceptance-Gate für **Trip-Briefing-Mails**
(beide Formate: `full` HTML / `compact` Nur-Text seit #722). Dispatcht
deterministisch über zwei Marker-Header, die `build_mime_message()` setzt:
`X-GZ-Mail-Type: trip-briefing|compare` und `X-GZ-Format: full|compact`; die Sprache der Erwartungen (Marker „Nacht am Ziel"/„Night at destination", Ausblick-Spalte „Tag"/„Day", Pille „kein Regen"/„no rain") folgt `X-GZ-Lang` (Abschnitt 0).

```bash
uv run python3 .claude/hooks/briefing_mail_validator.py
```

Prüft format-spezifisch auf **Plausibilität** (nicht bloß String-Presence) gegen
die echt zugestellte Mail aus dem Stalwart-Test-Postfach. `fetch_latest_message()`
priorisiert seit #972 `GZ_TEST_IMAP_USER`/`GZ_TEST_IMAP_PASS` vor
`GZ_IMAP_*`/`GZ_SMTP_*` (Pattern wie `radar_alert_mail_validator.py`), damit der
Validator verlässlich gegen `gregor-test@henemm.com` prüft. Kein Mock, kein Gmail.

- **full:** `multipart/alternative`, je ein `text/html`- und `text/plain`-Part,
  ≥1 sequenzielle Stundentabelle (≥2 `HH:00`-Zeilen), Werte selbst-konsistent
  (`temp_lo <= temp_hi`, Wind/Regen ≥ 0, nicht alle None/0), Stunden im
  Tagesfenster (Vorgabe-Band 04–22, #3091) — dieser Check läuft seit #974 nur noch auf dem HTML-Teil
  **vor** dem ersten „🌙 Nacht am Ziel"-Marker; die Nacht-Sektion (kann in beiden
  morning und evening Full-Mails (#1313) erscheinen, gesteuert durch `show_night_block`,
  Ankunft→06:00 Folgetag, legitime Stunden wie 00/02/04) ist davon
  ausgenommen und löst keinen False-Positive mehr aus. Temperatur-Range- und alle
  übrigen Checks laufen weiter auf dem vollen HTML. Subject nicht leer.
- **compact:** single `text/plain`, 7bit (oder QP bei reinem ASCII), `isascii`,
  < 2 KB, HART: Kopf + `== Metriken-Ueberblick ==` + Footer; Ausblick ist
  **optional** (der Renderer lässt ihn legitim weg, wenn keine Stabilität/Trend-
  Daten vorliegen); **keine** Stundentabelle. Der Footer ist sprachabhängig
  (seit 2026-11-29, #3074): DE `Erstellt: <ts> UTC` / `Daten: <Provider> (<Modell>)`,
  EN `Generated: <ts> UTC` / `Data: <Provider> (<Modell>)`. Der Validator bildet den
  Präfix aus dem Katalog in der Mailsprache.

**Dispatch-Verhalten:** `compare`- und `deviation-alert`-getaggte Mail → Exit 1
(falscher Validator, „uebersprungen“, Log `passed: false` und `skipped: true`, #1282;
No-Op ist kein Bestehen). Zuständig sind `email_spec_validator.py` bzw.
`deviation_alert_mail_validator.py` (#3625). Fehlender Marker-Header → Exit 1 (Mail nicht vom getaggten Renderer).
Plausibilitäts-Schwellen sind bewusst weit kalibriert (gegen False-Positives, die
Deploys fälschlich blockieren). **Nur bei Exit 0** darfst du „E2E Test bestanden"
sagen.

Der ergänzende `IMAP-MIME-Verhaltenstest` (seit #722, #721, #636) bleibt als
Unit-/Integrationsbeweis gültig; der Validator kodifiziert genau dieses Muster als
Gate. Der `email_spec_validator.py` ist für Trip-Briefing-Mails **nicht** zuständig.

**Nullgrad- und Schneefallgrenze (Stand #3926, 2026-12-22):** Beide Validatoren prüfen die Farbe gegen
Abstand + Höhe aus der **Konfiguration**, nie gegen eine Höhe aus der Mail (nicht zirkulär).

- **Trip (`briefing_mail_validator.py`):** Soll-Höhen sind die Etappen-Maximalhöhen `bezug_etappen`
  (`trip_soll`). Die Höhe der Mail (Kachel „Max Höhe" bzw. „max. N m") ordnet nur die Etappe zu (±1 m);
  passt sie zu keiner, ist das ein Befund. Diese Zuordnung wird nur geprüft, wenn eine der Spalten
  `0°Line`/`SnowL` in der Mail steht. Kennt die Konfiguration keine Höhe, darf keine der Spalten
  `0°Line`/`SnowL` getönt sein. Kennt die Konfiguration Höhen, nennt die Mail aber keine, bleibt eine
  getönte Spalte ein Befund, eine ungetönte nicht. Beide Kacheln müssen die Form „Höhe(n) über dem Meer
  in m, optional Uhrzeit" haben (`kachel_formfehler`), in HTML, Klartext und Kompakt.
- **Orte (`email_spec_validator.py`):** `pruefe_bezug_orte` vergleicht jede Zelle mit der Ortshöhe aus
  `--orte` (`elevation_m`). Ein Ort ohne Höhe darf nicht getönt sein. Gibt es eine Konfiguration, aber keine
  Ortshöhen, steht je Zeile der Hinweis „nicht prüfbar", kein Befund; ganz ohne Konfiguration nichts.
- Die frühere relative Form („−50 m unter Ortshöhe (1750 m)", „+250 m über höchster Stelle (2650 m)") und
  der Hinweis „keine Höhe bekannt" sind in beiden Validatoren ein Befund.

**Kein Wert „–“ (seit #3936, 2026-12-23):** Eine getönte Zelle „–“ in Nullgrad- oder Schneefallgrenze ist ein Befund, auch
bei bekannter Höhe, in den Stundentabellen der Trip- und Orte-Mail sowie in der Orte-Übersicht. Ungetönt ist sie
kein Befund. Der Ausblick wird dafür nicht geprüft; dort belegen die Kern-Tests `tests/tdd/test_3936_schneefallgrenze_null.py`.

**Alarm-Mail (`deviation_alert_mail_validator.py`, seit #3948, 2026-12-26):** Bei Nullgrad- und Schneefallgrenze muss die
Kopfzeile beide Werte mit Einheit `m` tragen (andere Einheit = Befund). Im Trip zählt nur die Etappe, deren Datum dem
Ortstag der Alarmprüfung entspricht; die Höhe einer anderen Etappe passt nicht. Ohne Etappe an diesem Datum bleiben alle Etappen im Spiel.

## 3. `renderer_mail_gate.py` — Commit-Gate für Mail-Renderer (seit #811)

> **„Un-überspringbar" ist eine überprüfbare Behauptung — und sie stimmte bis
> 2026-08-04 nicht** (#1431). Das Gate entschied per Teilstring `"git commit"`, ob es
> überhaupt prüft; jede Form mit etwas zwischen `git` und Unterbefehl
> (`git -C /pfad commit`, `git -c k=v commit`, `git --no-pager commit`) umging es
> **still**. Real passiert: ein Commit mit zwei gestagten Mail-Renderer-Dateien lief,
> ohne dass das Gate startete — die Aufrufform war nicht absichtlich gewählt.
> Seit #1431 entscheidet eine tokenbasierte Erkennung (`hook_utils.is_git_subcommand`,
> agent-os-openspec ≥ 3.10.0) mit umgedrehter Frage: nicht „erkenne ich einen Aufruf?",
> sondern „bin ich sicher, dass hier keiner drinsteckt?". Wer sich auf diese Zusicherung
> stützt, prüft sie am laufenden Stand nach, statt sie zu glauben.

Commit-Hook (PreToolUse→Bash-Kette nach `pre_commit_gate.py`). Macht die
Validator-„PFLICHT" technisch **un-überspringbar**: Sobald ein `git commit` eine
Mail-Inhalts-Datei staged (`src/output/renderers/email/*.py`,
`src/output/renderers/{trip_report,sms_trip,compact_summary}.py`, `src/output/renderers/alert/*.py`,
`src/output/channels/email.py`), **blockiert der Commit (Exit 2)**, bis im aktiven Workflow
**beide** Nachweise vorliegen:

1. der **Modus-Matrix-Vertragstest** (`tests/tdd/test_issue_811_mode_matrix.py`)
   lief grün — er rendert die echte Mail über
   `{full,compact}×{Einfach,Roh}×{briefing,alert}` und erzwingt, dass der Roh-Modus
   Zahlen statt Ampelpunkte zeigt (deckt **Briefing- UND Alert/„Update"-Mail** ab,
   da gemeinsamer `render_email`-Pfad);
2. ein erfolgreicher **`briefing_mail_validator.py`**-Lauf
   (`*_briefing_validation.yaml` mit `passed: true`).

**Anti-Stale:** Der Matrix-Nachweis bindet an einen sha256 der Mail-Dateien, der
Validator-Nachweis an seine `validated_at`-Frische — jede neue Renderer-Änderung
invalidiert beide → Test + Validator müssen erneut laufen. **Kein globaler/ENV-
Bypass.** Verhindert stille Mail-Format-Defekte vor dem Merge (Issue #810-Klasse).

**Abhilfe bei Blockade** (kein Override): Vertragstest laufen lassen
(`uv run pytest tests/tdd/test_issue_811_mode_matrix.py` — der Lauf schreibt den
Matrix-Nachweis automatisch) und den `briefing_mail_validator.py` gegen die
zugestellte Staging-Mail grün bekommen.

**Alarm-Nachweise (#3627, #3628):** Ist ein Alarm-Renderer (`alert/*.py` außer
`official_alerts.py`) gestaged, verlangt das Gate zusätzlich den Radar- und den
Abweichungs-Nachweis (§5, §6). Für Radar und Warn gilt zudem: Der jüngste Lauf muss
`einstellung_geprueft: true` tragen, also mit `--konfig` gegen die Einstellung abgeglichen
haben (§4, §5). Den Prüfaufruf liefert `scripts/send_gate_test_mails.py --only radar|official`
(bzw. `radar-compare`, `official-compare`).

## 4. `official_alert_mail_validator.py` — amtliche Standalone-Warn-Mail (seit #1197)

**Geltungsbereich:** kanonischer Acceptance-Validator für die eigenständige
amtliche Warn-Mail (Trip- **und** Compare-Pfad), gerendert von
`src/output/renderers/alert/official_alerts.py::render_official_alert_html`
(bzw. `render_warn_block(variant="standalone", ...)`). Dispatcht über den
Marker-Header `X-GZ-Mail-Type: official-alert` — fremder oder fehlender
Mailtyp ist seit #3627 **kein Bestehen** (Exit 1, Log `passed: false`,
Grundsatz #1282; früher stilles No-Op mit Exit 0). Bis #1197 deckte **kein**
Validator diesen Mailtyp ab; `radar_alert_mail_validator.py` ist für die
**Nowcast**-Mail zuständig (`X-GZ-Mail-Type: radar-alert`) und lehnt
`official-alert`-Mails ab.

```bash
uv run python3 .claude/hooks/official_alert_mail_validator.py
```

Struktur-Prüfung über `html.parser.HTMLParser` (stdlib): gesammelt werden nur
tatsächlich als `class="..."`-Attributwert auftauchende CSS-Klassen-Tokens
(kein Substring-Fund auf den Rohtext). Text-Plausibilität separat auf dem
extrahierten Klartext/HTML-Fallback.

| Regel | Prüft | Konsequenz |
|---|---|---|
| S-0 | HTML-Body mit `html.parser` parsbar | kaputtes HTML ist ein echter Befund (fail-closed) |
| S-1 | Pflichtklassen `{"verdict", "warn", "body-foot"}` im HTML-Body | fehlt eine, Fehlermeldung nennt die fehlenden Klassen |
| **S-1b** (neu, Issue #1744 A2, AC-14) | Quellenangabe als **eine von zwei** gültigen Formen: CSS-Klasse `src` (Bestand, `#1233` Slice B) **ODER** eine Datenzeile `Quelle: …` im Text (Regex `^\s*Quelle:\s*\S`, MULTILINE) | **additiv** zu S-1 ergänzt, nicht ersetzt — `src` bleibt gültig; A2 löst die eigene `.src`-Box zur Datenzeile im gemeinsamen Datenzeilen-Block auf, ohne dass der Wächter eine sachlich korrekte Mail ablehnt. Eine Mail **ohne** jede Quellenangabe fällt weiterhin durch (S-1b und zusätzlich P-4) |
| S-2 | Warnstufen-Träger: Leiter (`stufe-line`, uniforme Stufe) **oder** Eskalations-Meter (`stacked`+`meter`, gemischte Stufen) | fehlt beides, Fehlermeldung nennt die gefundenen Klassen |
| P-1 | Verdict-Zeile `„{N} amtliche Warnung(en)"` mit `N>=1` | |
| P-2 | Warnstufen-Wort (`GELB`/`ORANGE`/`ROT`) im Text | |
| P-3 (Issue #1240) | jede vorhandene `„Gültig:"`-Zeile trägt einen echten Zeitraum (Wochentag + Datum) | Warnungen ohne bekannten Zeitraum tragen zu Recht **gar keine** `„Gültig:"`-Zeile (Präfektur-Zugangssperren, Waldbrand-Tagesstufen, PO-Entscheidung #1238) — Anwesenheit allein ist kein Kriterium, nur der Inhalt, falls die Zeile da ist |
| P-4 | Literale `„Quelle:"` **und** `„abgerufen bei"` im Text | unabhängig von S-1b — beide Prüfungen bleiben in Kraft |
| P-5 | Literal `„Stand: heute"` im Text | |

Exit codes wie bei `radar_alert_mail_validator.py`: `0` = bestanden,
`1` = Spec-Verletzung mit Fehlerliste, `2` = technischer Fehler (IMAP nicht
erreichbar). IMAP-Fetch gegen dasselbe Test-Postfach, `GZ_TEST_IMAP_*` vor
`GZ_IMAP_*` priorisiert (Pattern wie `radar_alert_mail_validator.py`).

**Einstellungs-Abgleich `--konfig PFAD --kontext trip|vergleich` (seit #3628, Scheibe S4 von
Epic #3585).** Optional; ohne `--konfig` läuft nur die Strukturprüfung oben, stderr meldet
„Einstellungs-Abgleich nicht geprüft", das Log trägt `einstellung_geprueft: false`. Mit
`--konfig` prüft der Validator zusätzlich gegen ein Soll als Handtabelle im Validator (T6,
ADR-0127, Wortlaute aus dem Katalog abgeschrieben, kein Import aus `src/`), Sprache aus
`X-GZ-Lang`; das Log trägt `einstellung_geprueft: true`:

| Kontext | Soll |
|---|---|
| `trip` | Betreff-Klammer = Trip-Name; Fußzeile Zeile 1 = „{Trip-Name} · Amtliche Warnung" (EN „… · Official warning") |
| `vergleich` | Betreff-Klammer = Vergleichsname; Fußzeile Zeile 1 = „Orte · Amtliche Warnung" (EN „Locations · Official warning"), ausdrücklich **nicht** der Vergleichsname (Regel #1241); im Body genannte Ortsnamen sind Teilmenge der `locations` des Vergleichs, mindestens einer ist genannt |

Exit 1 nennt Soll, Ist und die Stelle (Betreff bzw. Fußzeile). Exit 2 bei unlesbarem
Konfig-JSON oder `--konfig` ohne `--kontext`; `--kontext` ohne `--konfig` ist eine reine
Strukturprüfung (`einstellung_geprueft: false`). Die Fußzeile steht im Klartext-Teil in einer
Zeile mit der Quelle („Name · Amtliche Warnung · GeoSphere Austria"), im HTML in zwei
getrennten Elementen; der Abgleich gilt für beide Formen.

**Renderer-Gate:** der Warn-Nachweis zählt nur mit `einstellung_geprueft: true` (§3). Die
Testmails mit fertigem Prüfaufruf liefert `scripts/send_gate_test_mails.py --only official`
bzw. `--only official-compare` (Soll-Fixtures `tests/fixtures/alarm_soll/trip.json` und
`vergleich.json`, `ALARM_SOLL_FIXTURES`).

**Nur bei Exit 0** darfst du „E2E bestanden" für diesen Mailtyp sagen.

## 5. `radar_alert_mail_validator.py` — Radar-/Nowcast-Alarm-Mail (seit #830)

Kurzeintrag (Audit 2026-10-21 — bis dahin nur als Vorbild in §2/§4 erwähnt). Kanonischer
Acceptance-Validator für die Radar-Alarm-Mail: holt die zuletzt zugestellte Mail aus dem
Test-Postfach, dispatcht über `X-GZ-Mail-Type: radar-alert` (fremder oder fehlender Mailtyp ⇒
seit #3627 kein Bestehen: Exit 1, Log `passed: false`, „No-Op ist kein Bestehen")
und prüft Plausibilität (u. a. Beginn-Uhrzeit `HH:MM`, bekannte Intensitätsstufe aus
`radar_service.py`). Exit `0` = bestanden, `1` = Spec-Verletzung, `2` = technischer Fehler.
Das Renderer-Gate verlangt für Alarm-Renderer (`alert/*.py` außer `official_alerts.py`) neben
diesem Nachweis seit #3627 auch den Abweichungs-Nachweis (Abschnitt 6).
Detailregeln stehen im Kopf von `.claude/hooks/radar_alert_mail_validator.py`.
P-1 (Ortsangabe) besteht mit einer Segment-Form (Etappe, Segment, km, Ziel) oder, für
Ortsvergleich-Radar-Mails, mit einem Ortsnamen aus der Betreff-Klammer an Ortsposition
(ganzes Element bzw. zusammenhängende Elementfolge, #2902); Nachweis-Mails mit einem und
zwei Orten sendet `scripts/send_gate_test_mails.py --only radar-compare`.

```bash
uv run python3 .claude/hooks/radar_alert_mail_validator.py
```

**Einstellungs-Abgleich `--konfig PFAD --kontext trip|vergleich` (seit #3628).** Wie §4:
ohne `--konfig` stderr „Einstellungs-Abgleich nicht geprüft" und Log
`einstellung_geprueft: false`; mit `--konfig` Soll aus der Handtabelle im Validator und Log
`einstellung_geprueft: true`.

- **Ruhezeit** (`alert_cooldown_minutes`): Vielfaches von 60 ⇒ DE „N Stunde"/„N Stunden",
  EN „N hour"/„N hours"; sonst DE „N Minuten", EN „N minutes" (1 Minute EN „1 minute").
  Geprüft wird der Text unmittelbar nach „höchstens einmal in" bzw. „at most once in".
  Ruhezeit fehlend oder `null` ⇒ Soll 120 Minuten („2 Stunden"/„2 hours", Standard wie
  `effective_cooldown_minutes`); Ruhezeit 0 (Altbestand, keine Drossel) ⇒ Soll „kein
  Cooldown-Satz in der Mail": jede Fundstelle des Präfixes ist ein Fehler, P-4 entfällt (#3720).
  Andere Werte (negativ, kein Ganzzahlwert) ⇒ Exit 2 „Soll nicht definiert".
- **Trip:** Betreff-Klammer = Trip-Name.
- **Vergleich:** jedes Element der Betreff-Klammer ist ein Ort aus `locations` des Vergleichs
  und steht an der Ortsposition im Body (`_ortsname_treffer`).

Exit 1 nennt Soll und Ist; Exit 2 bei unlesbarem Konfig-JSON oder `--konfig` ohne
`--kontext`. Das Renderer-Gate (§3) lässt den Radar-Nachweis nur mit
`einstellung_geprueft: true` gelten; der jüngste Lauf zählt. Testmails mit fertigem
Prüfaufruf: `scripts/send_gate_test_mails.py --only radar` bzw. `--only radar-compare`.

**Nur bei Exit 0** darfst du „E2E bestanden" für diesen Mailtyp sagen.

## 6. `deviation_alert_mail_validator.py` — Abweichungs-Alarm-Mail (seit #3625)

Prüft die Mail `X-GZ-Mail-Type: deviation-alert` (Trip und Orts-Vergleich teilen den
Typ) **gegen die Einstellung** des Nutzers. Spec:
`docs/specs/modules/feat_3585_s1_deviation_alert_validator.md` (Epic #3585, Scheibe S1).

```bash
uv run python3 .claude/hooks/deviation_alert_mail_validator.py --konfig <trip-oder-vergleich.json> \
    [--kontext trip|vergleich] [--lang de|en] [--to-contains TEXT] [--subject-contains TEXT] [--eml PFAD]
```

- **`--konfig` ist Pflicht** (Persistenzformat des Trips bzw. Vergleichs). `--kontext`
  fehlt ⇒ aus dem Betreff (`[Name] Segment|Etappe|Stage|Ziel|km …` = Trip, sonst Vergleich).
- **Vier Prüfgruppen**, je HTML- und Textteil:
  1. **Struktur:** je Ereignis Kopfzeile; Stundenzeilen `HH:MM | alt → neu` höchstens 6,
     zeitlich aufsteigend (seit 2026-12-25, #3954: ein Rücksprung über Mitternacht, z. B.
     `23:00 → 00:00`, ist erlaubt, Schrittweiten rechnen modulo 24 h; mehr als ein Rücksprung,
     eine doppelte Uhrzeit oder ein Rückgang um weniger als 12 h bleibt Unordnung); bei Kappung (6 Zeilen mit ungleichen Abständen) die Hinweiszeile
     „betroffen HH:MM–HH:MM“; Überschrift „Stunden (vorher → jetzt)“ genau dann, wenn eine
     Zeile einen Vorher-Wert trägt.
  2. **Form je Metrik:** Trip wie der Versandpfad (`_alert_format_modes`): Einfach gibt es an
     der E-Mail-Stelle nur für Böen, Wind, Niederschlag, Regenwahrscheinlichkeit, und nur, wenn
     die Metrik in der Grundauswahl `metrics` an ist (Morgen oder Abend; `enabled: null` = aus).
     Mit Tabelle `placements` gilt die E-Mail-Zelle der Zeile (Zeile fehlt oder anderer Wert =
     Roh, `rows: []` = alles Roh); ohne Tabelle (Altbestand) `format_mode` vor
     `use_friendly_format=False`, ohne Angabe oder mit unbekanntem `format_mode` Einfach.
     Das Format gilt je Metrik, nicht je Briefing. HTML Einfach = Ampelpunkt, Roh = Zahl ohne
     Punkt; Text Einfach = Wort, Roh = Zahl. **Gewitter** zeigt Stufenwörter; im Trip-HTML
     steht stattdessen der Ampelpunkt, außer die E-Mail-Zelle (bzw. der Altbestand) sagt
     ausdrücklich Roh (fehlende Zeile = Punkt); Text und Orte immer Wort. Orte sonst heute
     immer Roh ohne Punkt (bis #3260 AC-2.3). Fehlt die Grundauswahl, gilt der Standard des
     Ladepfads (`metrics` leer/fehlt oder `display_config: null` = Registerstandard mit Böen,
     Wind, Niederschlag, Temperatur, Gewitter, Sicht; Schlüssel `display_config` fehlt ganz =
     Modell-Standard ohne Gewitter und Sicht).
  3. **Kopfzeilen-Ampel:** Farbpaar „gelb → orange“ gegen die **Handtabelle im Prüfer**
     (Vorlage × Metrik, Rückfall `ampel.template` → `preset_name` → `profil` (nur Orts-Vergleich;
     ein Trip ohne Vorlage fällt auf `allgemein`, `aggregation.profile` zählt nicht) → `allgemein`,
     Abo-Abweichungen `ampel.metrics[mid].lower/upper`), oben `>=`, unten `<`; die
     Farbwörter im Satz müssen zum Paar passen (auch „weiter rot,“ beim Sprung und
     „Entwarnung …: von orange auf grün“). Zahlen mit Tausenderzeichen je Sprache
     („5.000 m“ / „5,000 m“). Gewitter (Stufe) wird nicht gefärbt geprüft.
     Seit 2026-12-25 (#3954): Ein Farbpaar gilt, wenn das nachgebildete Produkt es für einen
     Rohwert im Rundungsbereich des angezeigten Werts liefern kann (Puffer/Hysterese je Metrik,
     Tabelle `_PUFFER`; Nachkommastellen `_STELLEN`); keine pauschale Toleranz. Die Einzel-Karte
     mit Label „Temp“/„Temp · °C“ (DE/EN) zählt wie Tagestief bzw. Tageshöchst; die Seite steht
     im Alarm-Satz, nicht in der Pfeilrichtung.
  4. **Ereignis-Menge (gemessen am Versandpfad, `ampel_alarm.alarmfaehige_felder`):** ein
     Ereignis gibt es nur zu einer Metrik, deren **„Alarm ab“ nicht „nie“** ist
     (`ampel.metrics[mid].alarm_ab` vor Vorlage; Vorlage überall orange, UV-Index nie,
     Neuschnee in `wintersport` nie) **und** die in der Grundauswahl aktiv ist. Trip: Eintrag
     mit `enabled` in `display_config.metrics` (Tagestief: `temperature` oder
     `temperature_cold`, ein `temperature_cold` mit `enabled: false` wählt es verbindlich ab),
     dazu eine offene Alarmquelle (Ampel-Abo, `alert_preset` ≠ `deaktiviert`,
     aktive `alert_rules`-Regel oder `report_config.alert_on_changes` nicht aus; die alten
     Stufen `metric_alert_levels` zählen seit #3960 nicht mehr). Orte: `active_metrics` fehlt =
     jede Metrik, sonst nur die gewählten Schlüssel (`gust_max_kmh`, `precip_sum_mm`,
     `temp_min_c` … oder `{metric_id, aggregation}`).
     `alert_rules` und `metric_alert_levels` schalten **keine** Ampel-Metrik ein oder aus.
     Seit 2026-12-25 (#3954): Ungültige Einträge in `display_config.metrics` (z. B. ohne gültige
     `metric_id`) verwirft der Prüfer wie der Lader (`_gueltige_metrik_eintraege`); bleibt nichts
     übrig, ist die Liste leer.
     HTML- und Textteil tragen dieselben Ereignisse (Satz, Farbpaar, Stunden); „N Änderungen
     seit dem Briefing“ (Betreff, HTML, Text) nennt genau ihre Zahl, „N über Schwelle“ bzw.
     „N Werte über der Alarm-Schwelle“ höchstens sie; eine Mail ohne Ereignis besteht nie.
     Eine Ampel, die das Produkt als ungültig verwirft (z. B. Gewitter „Alarm ab“ gelb), bildet
     der Prüfer nicht nach (bekannte Grenze).
- **Schneehöhe und Nacht-Tiefsttemperatur (#3951):** Die Handtabelle führt beide („Schneehöhe“/„Snow
  depth“ für Trip und Orte, „Nacht“/„Night“ nur Trip); eine Stundenzeile darunter ist ein Befund.
  Fehlt die Nacht in einer eigenen Größenauswahl, folgt sie wie im Produkt der Temperatur.
- **T6 (ADR-0127):** das Soll steht in der Handtabelle des Prüfers; kein Import aus
  `src/` (Katalog, `AMPEL_TEMPLATES`, `resolve_ampel`) außer dem Altbestand `app.loader` (Abschnitt „Soll aus der gespeicherten Konfiguration“). Ändert sich eine Vorlage, wird die
  Tabelle von Hand nachgezogen; die Tests vergleichen Handtabelle, „Alarm ab“, Aktivierung
  und Form mit dem Produkt (`test_f012_…`, `test_f011_aktivierung_und_form_…`) und werden
  bei Abweichung rot.
- **Exit:** `0` = „E2E bestanden“; `1` = Verletzung mit Ereignis, Metrik, Ist und Soll, auch
  fremder Mailtyp oder fehlender Typ-Kopf (No-Op ist kein Bestehen), ebenso keine Mail im
  Postfach (leer oder nur fremde Mailtypen: „keine Abweichungs-Alarm-Mail geprüft“, Log
  `passed: false`); `2` = ungültiger Aufruf (`--kontext` unbekannt, `--konfig` fehlt oder
  unlesbar, `--eml` nicht lesbar), fremder Absender oder zu alte Mail (`_mail_trust`, wie
  Radar und Briefing; auch wenn die einzige Abweichungs-Alarm-Mail deshalb verworfen wurde).
- **Log:** `*_deviation_alert_validation.yaml` (`validator`, `passed`, `lang`, `errors`,
  `warnings`) über `_validator_log.place_exclusively`. Gate-Abnehmer folgt in S3 (#3627).
- **Grenzen:** Stundenpunkt-Farbe bei Einfach ist nicht prüfbar (Punkt ohne Wert);
  Stundenwerte nur auf Form und Struktur.
- **Sendewege für `deviation-alert` (#3626, S2):**
  1. **Staging-Werkzeug** `python3 .claude/tools/staging_mail_pruefen.py --typ deviation`
     (`deviation-trip`, `deviation-compare`; `--lang en`): Wegwerf-Nutzer bzw. Nutzer `en`, Test-Alarm
     über die Go-API mit dessen Sitzung (`kind=route|vergleich`), Prüfer mit dem frisch gelesenen
     Objekt als `--konfig` (privater Ordner 0700), `--kontext`, `--subject-contains "GZM <tag>"`,
     `--to-contains +<tag>@` bzw. `--lang en --to-contains +en@`. Antwort ohne `email` in
     `sent_channels` ⇒ Exit 1 „Versand abgelehnt“ ohne Prüferlauf.
  2. **Gate-Skript** `uv run python3 scripts/send_gate_test_mails.py --only deviation [--lang en]`:
     synthetischer Trip- und Vergleichs-Alarm aus `tests/fixtures/deviation_gate/*.json` (Soll für
     Sende- und Prüferseite); druckt Token und fertige Prüfaufrufe mit `--konfig <fixture>`.
     Nicht im Standardlauf ohne `--only`. Seit #3692 vier Mails in fester Reihenfolge:
     Trip-Ampel, Vergleich-Ampel, Trip-Schwelle, Vergleich-Schwelle (Statuszeilen
     `Abweichungs-Alarm trip|vergleich|trip-schwelle|vergleich-schwelle gesendet: …`). Die
     Schwellen-Mails tragen Ereignisse wie der Test-Alarm (#3441, `|neu − alt| = 1,2 × Schwelle`,
     ohne Ampel-Art) aus `trip_schwelle.json` (`alert_rules`: Böen 50 → Einzel-Karte) bzw.
     `vergleich_schwelle.json` (`active_metrics`: Böen und Gewitter, zwei Orte); so wird der
     Kern-Test rot, wenn der Prüfer den Schwellen-Aufbau der Staging-Mail nicht mehr kennt.

### Schwellen-Zweig (seit #3691, Paket #3692)

Spec: `docs/specs/modules/fix_3691_deviation_pruefer_schwellen_aufbau.md`. Der Test-Alarm und
Regeln mit Schwelle erzeugen **Schwellen-Ereignisse** (Änderung gegen Alarm-Schwelle, ohne
Ampel-Art). Parser und Kernprüfungen stehen in `.claude/hooks/_deviation_schwelle.py`; der Prüfer
entscheidet **je Ereignis**: trifft die Kopfzeile ein Schwellen-Muster, gilt der Schwellen-Zweig,
sonst wie bisher der Ampel-Zweig. Eine Kopfzeile, die keines der beiden trifft, bleibt
„Kopfzeile ohne bekannte Metrik“ (kein stiller Rückfall). Eine **Mischmail** aus Ampel- und
Schwellen-Ereignissen ist erlaubt; jedes Ereignis wird nach seinem Zweig geprüft.

- **Formen:** Einzel-Karte (genau ein Ereignis) mit drei Pflichtzeilen `Böen · km/h` /
  `40 km/h ↑ 100 km/h`, `Änderung 60 km/h` / `über Alarm-Schwelle 50 km/h ✗` (über = ✗,
  unter = ✓) und `Wo & wann` / `…` (EN `Change`, `alert threshold`, `Where & when`);
  Mehrfach über Schwelle `[Ort · ]Label[ · wo] · Änderung Δ · Schwelle S` / `alt ↑|↓ neu
  [Einheit] über` (EN `Change`, `Threshold`, `above`); Mehrfach unter Schwelle
  `[Ort · ]Label[ · wo] · unter Schwelle` / `alt → neu [Einheit]` (EN `below threshold`).
  Text-Teil: `Kopf: Wert`, getrennt am ersten `: `.
- **Kernprüfungen:** Pfeil passt zur Richtung alt → neu (unter Schwelle: `→`); Δ = |neu − alt|;
  Urteil über genau dann, wenn Δ ≥ Schwelle (Seitenwort und ✓/✗); Einheit je Metrik (Gewitter
  Stufenwörter, Δ/Schwelle in `Stufe(n)`/`level(s)`; im Mehrfach-Aufbau km/h, mm usw. nur am
  neuen Wert, in der Einzel-Karte an jedem Wert); Orts-Präfix nur im Vergleich und nur ein Ort
  aus Betreff/Stand-Zeile der Mail (die Einstellung trägt nur `location_ids`); Einzel-Karte
  vollständig; „N über Schwelle“ zählt genau die Schwellen-Ereignisse mit Urteil über (Ampel
  zählt nicht); in einer Mail mit Schwellen-Ereignissen nennt „N Werte über der Alarm-Schwelle“
  („N values above the alert threshold“) genau die Zahl aller Ereignisse (auch unter Schwelle),
  in einer reinen Ampel-Mail bleibt sie eine Obergrenze (S1).
- **Alarmfähigkeit:** Trip: Metrik in einer aktiven Regel `alert_rules`; ohne aktive Regel ist
  nur Böen erlaubt (Rückfall-Schwelle 50). Vergleich: Metrik mit Standardschwelle
  (`STANDARD_LEVELS`) und, falls `active_metrics` eine Liste ist, dort gewählt; ohne Liste gelten
  alle. Die alten Stufen `metric_alert_levels` wirken nicht, auch `off` nicht (#3960).
- **T6:** Wortlaute DE/EN, Einheiten, Stufenwörter, Regel-Zuordnung und Rückfall stehen von Hand
  in `_deviation_schwelle.py`, kein Import aus `src/`.
- **Grenze:** Schwellen-Ereignisse werden auf Form, Pfeil, Betrag, Urteil, Einheit und Alarmfähigkeit
  geprüft, nicht auf die absoluten Wetterwerte. Der Prüfer liest nur die E-Mail.

**Nur bei Exit 0** darfst du „E2E bestanden" für diesen Mailtyp sagen.

## Strukturelle Render-Checks im briefing_mail_validator (Issue #833)

Der Trip-Briefing-Validator prüft die `full`-Mail nicht mehr nur als MIME-String,
sondern **rendert** den HTML-Part headless (Playwright/Chromium) bei **≤390px** und
**≥1000px** und bewertet das gerenderte Artefakt. Fehlt Playwright/der Browser, wird
**Exit 2** (technischer Fehler) signalisiert — **nie** Exit 1 (kein False-Negative).

Erzwungene Invarianten (alle hart, Exit 1):

| Check | Funktion | Was rot wird |
|---|---|---|
| **Viewport-Render** (AC-1) | `_check_rendered` | Bei einer Breite ist keine Wetter-Tabelle sichtbar **oder** der für die Breite falsche Block ist sichtbar (≤390px → `.desktop-only`; ≥1000px → `.mobile-compact`) — Dual-Render/#794-Klasse. Konditional: flache Tabellen ohne responsive Wrapper bleiben gültig. |
| **Ebenen-Konsistenz** (AC-3) | `_check_layer_consistency` | Pill-Spitzenwert ≠ Tabellen-Spalten-Max (> ±3 km/h), Mapping über th-Spaltenindex (#807). |
| **Metrik-Plausibilität** (AC-4) | `_check_metric_plausibility` | „Sonne X.Xh" ≠ Σ Sonnenstunden (±5 min, nur Roh-Tabelle; Pille seit #1998 in Stunden statt Minuten); „kein Regen" bei Regensumme ≥ 0.1 mm (#808). |
| **Lokalisierung** (AC-5) | `_check_localization` | Englische Spaltenköpfe (Gust/Rain/Sun/Feels/Cloud/Thunder/Visib/Humid) in der deutschen Mail; Homograph „Wind" ausgenommen (#94). |

Der Mobile-Vertrag (#831) wird zusätzlich im Matrix-Test über `_data_cells_mobile()`
in **beiden** Auflösungen geprüft. Selbsttest: `tests/tdd/test_issue_833_gate.py`
füttert bewusst defekte Mails und beweist, dass das Gate sie rot meldet (kein Mock,
echte MIME-Artefakte).

- 2026-11-30 (#3342): `email_spec_validator.py` (Orte, mit `--konfig`) prüft den Block „Vergleich zum Vortag“ im HTML- und Klartext-Teil gegen `display_config.show_yesterday_comparison` (`VORTAG:`-Meldungen); der Titel gilt nicht als alter Bereichsname.
