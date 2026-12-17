# Context: Fehlende oder lückenhafte Gewitterdaten sichtbar machen (#3903)

## Request Summary
Fehlen Gewitterdaten ganz, teilweise oder nur für Folgetage, muss das in Trip- und Orte-Berichten ohne Aufklappen erkennbar sein, in allen vier Kanälen gleich. Grundlage: `?` am Gewitterwert (PO 17.12.2026, #3888).

## Ursachen mit Codestelle
1. Orte-Telegram: `comparison.py:901` hängt `build_fallback_lines` an `rest` (aufklappbarer Block). Trip-Telegram: `narrow.py:1545` `_datenhinweise` ebenso aufklappbar. Tabelle und Ausblick lesen das Merkmal nicht. Orte-Mail `compare_html.py:1019` (sichtbar, unter der Übersicht), Trip-Mail `html.py:298` (kleine graue Zeile im Fuß).
2. Teilausfall: `dwd.py:866`, `dwd_eu.py:445`, `meteofrance.py:718` werfen nur, wenn gar nichts kam. Budget-Ende (`abgebrochen`) und einzelne Fehlschläge gehen verloren; `thunder_enrichment.py` `_fetch_primaerquelle` bucht „ok".
3. Trip-Folge-Etappe: Merkmal liegt seit #3888 in der Trendzeile (`trip_report_scheduler.py:3218`, `row["thunder_unavailable"]`) und in `thunder_forecast["+1"]`, Mail und Telegram-Langform lesen es nicht.
4. Reichweite: ICON-D2 und ICON-EU enden im Code bei +48 h (`THUNDER_MAX_TIMESTEP`), AROME bei +51 h.

## Messung 17.12.2026 (DWD-Ablage)
- ICON-EU `LPI_CON_MAX` und `CIN_ML`: Läufe 00/06/12/18 UTC stündlich bis +78 h, dann dreistündig bis +120 h; Läufe 03/09/15/21 nur bis +51 h. Der Kommentar in `dwd_eu.py:148` („darüber nur dreistündig") stimmt für die Hauptläufe nicht.
- Damit sind alle drei Ausblickstage mit echtem Blitzpotenzial belegbar (Abendbericht 17.12., Lauf 06 UTC + 120 h = 22.12. 06 UTC).

## Existing Patterns
- `?`-Regel der Kurzformen: `builder.py` `_mit_gewitterausfall`; Auswahl `select_fallback_meta`.
- Zellbau Gewitter im Ausblick: `email/thunder_branch.py` (`thunder_cell_html/_plain/_telegram`), Orte `compare_html._fmt_thunder`.
- Stille Ergänzung hinter dem Modellende: ADR-0141; LPI-Leiter folgt liefernder Quelle: ADR-0065.

## Existing Specs / ADRs
`feat_3888_gewitter_kurzform.md`, `fix_3879_dwd_totalausfall.md`, `feat_1492_s2b_fallback_sichtbarkeit.md`, `telegram_orte_nachpruefung_3869.md`; ADR-0018, 0047, 0065, 0095, 0140, 0141.

## Risks & Considerations
- `None` heißt auch „außerhalb des Gitters" oder „hinter der Reichweite": beides ist kein Ausfall, darf nicht als Lücke zählen.
- Scheduler importiert nichts aus `output`.
- Orte-Meldung je Ort, ein Ausfall an einem Ort kennzeichnet nur diesen.
- Umfang über 250 Zeilen möglich: Reichweite (Punkt 4) ist als eigenes Issue abtrennbar.

## Auftrag (Wortlaut der Leitung wAQ, gilt für die Nachfolge-Sitzung)
- Vor der Spec Henning per AskUserQuestion die Darstellung vorlegen: Vorschau als Bild („Heute" neben „Entwurf", hell und dunkel, mindestens eine Alternative), auch den Umgang mit Punkt 4. Die Entscheidung aus #3888 ist Grundlage und wird nicht neu gefragt. Die Frage trägt den Kontext in Alltagssprache selbst.
- Eigener Worktree, Server-Checkout nicht anfassen. Keinen Volllauf starten, während ein anderer läuft (#3884).
- Nach Abschluss Ergebnis an die Leitung wAQ (Agent `gzleitung`) melden und den eigenen Bereich schließen.

## Vorschlag für die Vorlage an Henning (noch nicht gefragt)
- **A (Empfehlung):** `?` am Gewitterwert in Tabelle, Stundenverlauf und Ausblick, dazu ein sichtbarer Satz direkt unter den Werten („Gewitterdaten fehlen …" bzw. „Gewitterdaten lückenhaft …" mit betroffenen Stunden oder Tagen).
- **B (Alternative):** nur das `?` am Wert, die Erklärung bleibt im aufklappbaren Teil bzw. im Mailfuß.
- **Punkt 4, Empfehlung:** hinter der Reichweite des feinen Modells das Blitzpotenzial aus ICON-EU ergänzen (00/06/12/18-UTC-Läufe, bis +120 h), still wie ADR-0141; eigenes Issue, falls die Umfangsgrenze reißt. Alternativen: `?` an jedem Ausblickstag (stünde jeden Abend da und stumpft ab) oder unverändert lassen. Zu prüfen: Zusatzzeit je Bericht, LPI-Leiter der liefernden Quelle (ADR-0065), Bedeutung des Dreistundenwerts.
- Lücke = Stunde im Berichtsfenster innerhalb der Reichweite ohne gelieferten Wert; Ort außerhalb des Gitters und Reichweite-Ende zählen nicht.

## Werkzeug für die Vorschau
- „Heute" aus den echten Renderern: `tests/helpers/gewitterquellen.py` (`alle_ausgaben`, `trip_ausgaben`, `orte_ergebnis`), Telegram-Optik: `docs/artifacts/orte-telegram-nachpruefung-3869/render_ios.py` (`seite`).
- Bild rendern mit dem Playwright-Chromium auf dem Server (`~/.cache/ms-playwright`). Ablage `docs/artifacts/feat-3903-gewitter-luecken-sichtbar/`.

## Analysis

### Type
Bug (falsche Entwarnung bei fehlenden oder lückenhaften Gewitterdaten).

### Zusätzlicher Befund
Die Orte-Mail zeigt in der Übersicht bei ausgefallener Quelle einen **grünen Punkt** am Gewitter (Ist-Bild `mail-vergleich.png`), der Satz darunter widerspricht ihm.

### Technischer Ansatz
1. Herkunft: Anbieter melden je Reihe die Stunden innerhalb ihrer Reichweite, deren Abruf scheiterte oder wegen des Zeitbudgets entfiel. Leere Werte außerhalb des Gitters oder hinter der Reichweite zählen nicht. `thunder_enrichment.py` legt sie am `meta` der Reihe ab, `thunder_unavailable` bleibt für den Totalausfall.
2. Darstellung: eine geteilte Regel für Werte mit Lücke (`?` statt `–`, sonst Wert mit `?`) für Tabelle, Stundenverlauf, Ausblick, Trip und Orte. Satz aus `fallback_notice.py`, eine Formulierung für alle Kanäle.
3. Trip-Folge-Etappe: Mail und Telegram-Langform lesen das seit #3888 vorhandene Merkmal.
4. Reichweite (Punkt 4): eigenes Issue, da neue Datenbeschaffung mit eigener Laufzeit- und Leiterfrage.

### Vorschau
`docs/artifacts/feat-3903-gewitter-luecken-sichtbar/` (Ist aus den echten Renderern, Werte erfunden, Entwurf A/B aus `vorschau.py` und `vorschau_mail.py`).

### Open Questions
- [x] Darstellung: A (PO 2026-12-17, Wortlaut im Issue-Kommentar)
- [x] Punkt 4: Europa-Modell still ergänzen, eigenes Issue #3908

### Bewertung und Schnitt (Plan-Agent, 2026-12-17)
- Gesamtumfang rund 280 Zeilen in rund 20 Dateien. Schnitt: **#3903 = Totalausfall samt Folge-Etappe** (ca. 150 Zeilen, 10 bis 12 Dateien), #3909 = Teilausfall, #3908 = Reichweite.
- Merkmal `thunder_gap` je Datenpunkt plus Tagesmerkmal in `SegmentWeatherSummary` (`weather_metrics.py`, gleiche Punkte wie `thunder_level_max`). Nicht persistieren: `NICHT_PERSISTIERTE_FELDER` in `weather_snapshot.py:65`. Verworfen: Stundenliste an `ForecastMeta` (geht beim Laden verloren, `select_fallback_meta` nimmt nur die erste Reihe).
- `_melde_ausfall` (`thunder_enrichment.py:479`) markiert alle Punkte. `meta.thunder_unavailable` bleibt für Kurzformen und Journal.
- Geteilte Regel `mit_luecke(text, luecke)` in `app/thunder_scale.py`, übernimmt `_mit_gewitterausfall` (`builder.py:245`).
- Renderstellen: `email/helpers.py:135,188,800-833`; `html.py:585,1111`; `plain.py:366`; `compare_html.py:220,263,931,1288`; `compare_outlook_metric_ids.py:451`; `thunder_branch.py:150-203,258`; `narrow.py:380-393,799-830,895,926,1069`; Scheduler `trip_report_scheduler.py:3218,3559,3909`.
- Satz sichtbar unter die Werte: `html.py:298`, `plain.py:447`, `compact.py:339`, `compare_html.py:1027`, `comparison.py:902`, `narrow.py:1545/1555`.
- Vorsicht: `has_gap` (`narrow.py:383,805,823`, `notification_service.py:453`) setzt schon `?` für Zeitlücken aller Größen; der Satz nennt nur die Gewitterlücke. `meteofrance.py:982-1008` fängt den Ausfall als Hauptanbieter ohne Markierung, gehört in den Umfang.
- Alarme lesen `thunder_level`, das unverändert bleibt; Ende-zu-Ende noch zu belegen.
- Zeilenangaben vom Plan-Agenten, vor der Umsetzung nachprüfen.
