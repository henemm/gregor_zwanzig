---
entity_id: fix_3879_dwd_totalausfall
type: bugfix
created: 2026-12-16
updated: 2026-12-16
status: implemented
workflow: dwd-ausfall-erkennen-3879
supersedes: []
superseded_by: [feat_3888_gewitter_kurzform (AC-8), feat_3903_gewitter_ausfall_sichtbar (Ort der Hinweiszeile)]
version: "1.0"
tags: [gewitter, dwd, ausfall, fallback, betrieb, adr-0047, adr-0140]
---

# DWD-Totalausfall der Gewitterquelle als Ausfall erkennen (#3879)

## Approval

- [ ] Approved

## Purpose

Fällt die Gewitterquelle komplett aus (Dezemberfall: DWD-Ablage abgeschaltet, `de_direct` und `eu_direct` liefern nur 404), bucht Gregor heute „ok, kein Gewitter": keine Vertretung, kein Hinweis im Bericht, kein Betriebssignal. Diese Spec macht den Ausfall in allen drei Direktquellen erkennbar, lässt die Vertretung greifen, nennt einen verbleibenden Ausfall im Bericht und macht einen andauernden Ausfall im Betrieb sichtbar, ohne bei selten befragten Quellen Fehlalarm auszulösen.

## Source

- **File:** `src/providers/dwd.py`, `src/providers/dwd_eu.py`, `src/providers/meteofrance.py`, `src/providers/thunder_enrichment.py`
- **Identifier:** `DwdProvider._thunder_point` / `fetch_thunder_signals_named`, `DwdEuProvider._thunder_point` / `fetch_thunder_signals_named`, `MeteoFranceProvider._fetch_coverage_signals_multi`, `_fetch_primaerquelle`, `enrich_thunder`, `select_fallback_meta`, `build_fallback_lines`, `aggregateEnrichmentCalls` (Go)

> **Schicht-Hinweis:** Python-Core (`src/providers/`, `src/app/`, `src/output/renderers/`, `src/i18n/`) für Erkennung und Hinweis; Go-API (`internal/scheduler/`) nur für das Statusfeld `failing_since`. Kein Frontend. Die Betriebsauswertung liegt in `henemm-infra` (eigenes Issue dort).

> **Querschnitts-Prüfpunkte:**
> - **Trip/Ortsvergleich-Teilung:** Der Hinweis entsteht ausschließlich in `fallback_notice.py` (`build_fallback_lines`), `build_compare_fallback_lines` reicht ihn je Ort durch. Keine neue Komponente mit Pendant, keine einseitige Neuanlage.
> - **Mandantentrennung:** Es werden keine Nutzerdaten bewegt oder gespeichert. Die Gewitterquellen werden je Ort und Zeitfenster abgerufen, das Journal `enrichment_calls.jsonl` ist ein systemweites Betriebsjournal ohne Nutzerbezug (Pfad, Ergebnis, Quellenname). Die neue Markierung `thunder_unavailable` lebt nur im flüchtigen `ForecastMeta` eines Berichts. Ein Zwei-Nutzer-Test entfällt deshalb.
> - **Kanäle:** Betroffen sind Mail (HTML, Text, Kompakt), Telegram-Langform und der Orte-Bericht (Hinweis). SMS, Premium-SMS und Telegram-Kurzform tragen weiterhin keinen Herkunftshinweis (S2b AC-7), ihr Inhalt ändert sich nicht.

## Scope

- **LoC:** ca. 160 App-Code (zuzüglich Tests)
- **Files:** rund 10 Code-Dateien plus Doku (über der üblichen Grenze von 4 bis 5, durch den Auftrag Erkennung + Hinweis + Betrieb vorgegeben, siehe Kontext)
- **Effort:** medium

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `providers.base.ThunderSourceUnavailableError` | exception | Ausfallsignal der Anbieter an den gemeinsamen Anschluss |
| `providers.thunder_routing.thunder_vertretung_for` | function | de/fr → eu, eu → keine Vertretung |
| `providers.enrichment_health.log_enrichment_call` | function | einziger Schreibweg des Journals |
| `output.renderers.fallback_notice` | module | einziger Ort der Hinweistexte |
| `i18n` (`mail.json` de/en) | catalog | Wortlaut des neuen Hinweises |
| `internal/scheduler/enrichment_health.go` | go | Aggregat je Pfad für `/api/scheduler/status` |
| `henemm-infra/scripts/check-gregor20.sh` (Abschnitt 2e-e) | extern | Betriebsalarm nach 48 h, wertet `failing_since` aus (eigenes Issue dort) |
| ADR-0047, ADR-0018, ADR-0138 | adr | Vertretung, nicht kaschieren, neue DWD-Ablage |
| `feat_1492_s2a_thunder_vertretung.md`, `feat_1492_s2b_fallback_sichtbarkeit.md` | spec | Vorgänger; S2a Known Limitation 1 wird hier teilweise abgelöst |

## Implementation Details

Befund (nachgestellt am 2026-12-16, alle Dateien 404): `de_direct` 57, `eu_direct` 26, `fr_direct` 8 Abrufe ohne Ausfallmeldung, `enrich_thunder` bucht `thunder: ok`, Meta leer.

Ursachen: (1) der 404-Rückfall auf einen älteren Lauf erhöht nur `versucht`, nie `fehlgeschlagen`, deshalb wird `fehlgeschlagen == versucht` in `dwd.py` und `meteofrance.py` nie wahr; (2) `dwd_eu.py` zählt nicht und meldet nie einen Ausfall (ADR-0047 Entscheidung 1), obwohl beim selben Dienst wie `de_direct`; (3) die zwei Budget-Ausstiege in `meteofrance.py` geben `ergebnis` ohne Ausfallprüfung zurück, ein hängender Dienst verbraucht das Budget mit einem Abruf; (4) `_fetch_primaerquelle` bucht `ok`, wenn die Vertretung keine Werte liefert; (5) Pfad `thunder` mischt alle Gebiete, ein Erfolg in Frankreich verdeckt den DWD-Ausfall.

1. **Einheitliche Ausfallregel** in allen drei Anbietern: mindestens ein endgültiger Fehlschlag und keine einzige gelieferte Antwort ⇒ `ThunderSourceUnavailableError`. Der Rückfall auf einen älteren Lauf ist kein endgültiger Fehlschlag.
   - `dwd.py`: neues Zustandsmerkmal `geliefert` (lesbares Fenster oder Cache-Treffer). Unlesbare Datei (`_decode_window` = None) ist Fehlschlag. Ort außerhalb des Gitters (Füllwert) ist gültige Antwort. `bestaetigt` bleibt unverändert (steuert den parallelen Abruf).
   - `dwd_eu.py`: dieselbe Zählung neu eingeführt (`geliefert`, endgültige Fehlschläge). Unlesbare Datei und Koordinatenfehler sind Fehlschlag, Ort außerhalb des Gitters gültige Antwort. Der Anbieter wirft nach der Schleife (außerhalb des generischen `except Exception`), `fetch_thunder_signals` reicht die Ausnahme durch.
   - `meteofrance.py`: Bedingung `fehlgeschlagen > 0 and downloads == 0`, auch an den zwei Budget-Ausstiegen. Ein Budget-Ausstieg innerhalb des Lauf-Rückfalls (nur 404, noch kein endgültiger Fehlschlag) wertet den abgebrochenen Versuch als Fehlschlag. Budget schon vor dem ersten Abruf erschöpft: kein Ausfall. Ein Cache-Treffer zählt weiterhin weder als Versuch noch als Lieferung (bestehender Test `test_meteofrance_zwischenspeicher_treffer_zaehlt_nicht_als_versuch`).
   - `meteofrance.py`, Horizontgrenze (für AC-6 nötig): neue Konstante `THUNDER_MAX_TIMESTEP = 51`. Stunden mehr als 51 h nach dem gerade genutzten Lauf werden wie beim DWD ohne Abruf zu `None` und zählen nicht als Versuch. Am echten Dienst gemessen am 2026-12-16 (Läufe 21, 00 und 03 UTC, Blitzdichte und Hagel): +51 h liefert, ab +52 h antwortet er mit 404, also genauso wie bei einem fehlenden Lauf. Ohne die Grenze gälte jede Etappe ab übermorgen in Frankreich als Ausfall.
2. **`thunder_enrichment.py`:** Fällt die Primärquelle aus und fehlt die Vertretung, fällt sie selbst aus oder liefert sie keinen einzigen Wert, gilt: Journal `unavailable` und `ForecastMeta.thunder_unavailable = True` (neues bool-Feld, Standard `False`). Primärquelle gültig, aber leer: weiterhin `ok`, kein Hinweis. Der äußere Fang in `enrich_thunder` setzt die Markierung ebenfalls.
3. **Journal je Quelle** (`thunder_de_direct`, `thunder_eu_direct`, `thunder_fr_direct`), geschrieben im gemeinsamen Anschluss, nicht im Anbieter: mindestens ein Wert ungleich `None` ⇒ `ok`, Ausfall ⇒ `unavailable`, sonst keine Zeile (Fenster jenseits des Horizonts und Orte außerhalb des Gitters belegen nichts). Der Anschluss bleibt quellenblind (Pfadname aus dem Quellennamen gebildet), das Vorwärmen erzeugt keine Zeilen. Der Pfad `thunder` bleibt bestehen (Horizont-Fenster und Orte außerhalb des Gitters buchen dort wie bisher `ok`).
4. **Hinweis im Bericht** nur über `fallback_notice.py`, Katalogschlüssel in `src/i18n/messages/{de,en}/mail.json`:
   - de: „Gewitterdaten fehlen: Quelle nicht erreichbar, Einschätzung nur aus der Grundvorhersage“
   - en: “Thunderstorm data missing: source unreachable, assessment based on the general forecast only”
   `select_fallback_meta` kennt `thunder_unavailable` als eigene Auswahlbedingung, auch ohne gesetztes `fallback_*`, und lässt den Hinweis eines späteren Segments nicht hinter der Markierung eines früheren verschwinden. `build_fallback_lines` bekommt einen eigenen Zweig, unabhängig von `fallback_model`. SMS und Telegram-Kurzform bleiben ohne Hinweis.
   Befund am Code: `email/html.py` (`_render_footer`) und `narrow.py` (`_datenhinweise`) rufen `build_fallback_lines` ohne `lang` auf, der Ersatzquellen-Hinweis erscheint dort also auch für englische Nutzer deutsch. Beide reichen künftig die Sprache des Nutzers durch, sonst wäre AC-2 auf Englisch nicht erfüllbar.
5. **Betrieb:** Go-Feld `failing_since` je Pfad in `/api/scheduler/status` (ältester Eintrag nach dem letzten `ok`, der selbst kein `ok` ist, also auch `fallback` und `self_throttled`; `null`, wenn der jüngste Stand ein Erfolg ist). `fallback` muss mitzählen, sonst verstummte der bestehende Alarm bei dauerhafter Vertretung (#1647). Das Ergebnis hängt nicht von der Lesereihenfolge der zwei Journal-Generationen ab. `check-gregor20.sh` meldet erst, wenn zusätzlich `failing_since` älter als 48 h ist. Fehlt das Feld, gilt die bisherige Regel. Kanal bleibt EXT. Die Skriptänderung (samt Test `tests/test_check_gregor20_enrichment_health.py`) liefert ein eigenes Issue in `henemm-infra`, VOR dem Gregor-Deploy.
6. **ADR-0140** (neu) ändert ADR-0047 Entscheidung 1: `eu_direct` meldet Ausfälle, Ausfallregel „nichts geliefert“, Budget-Ausstieg bei `fr_direct` als Ausfall (weicht von S2a Known Limitation 1 ab), Cache-Treffer bei `fr_direct` zählt nicht als Lieferung (Unterschied zu `de_direct`; wirft der Anbieter, liefert `eu_direct` das ganze Fenster). ADR-0139 gehört #3877. ADR-0047 bekommt einen Verweis, `docs/adr/README.md` den Indexeintrag, `docs/reference/api_contract.md` das Feld `failing_since` und die neuen Pfade.

Alternative (verworfen): nur den Zähler beim Rückfall erhöhen. Kleiner, aber `eu_direct` bliebe stumm (Dezemberfall unsichtbar), der hängende Dienst bei Météo-France ebenso, und ein Fenster am Horizont mit fehlendem jüngsten Lauf gälte fälschlich als Ausfall.

## Expected Behavior

- **Input:** Abruf der Gewittersignale für einen Ort und ein Zeitfenster; Quelle antwortet nicht, nur mit 404, hängt, oder liefert gültig.
- **Output:** Ausfall ⇒ Vertretung; fällt auch sie aus oder bleibt leer ⇒ Hinweis im Bericht (Mail, Telegram-Langform, Orte-Bericht) und Journal `unavailable`. Gültige Antwort ohne Gewitter ⇒ `ok`, kein Hinweis.
- **Side effects:** zusätzliche Journalzeilen `thunder_<quelle>`; ein Totalausfall kostet zusätzlich den Vertretungsabruf (bis 25 s, ADR-0047 Entscheidung 6); neues Feld `failing_since` im Go-Status.

Bewusst anzupassende Bestandstests: `test_l2_kein_zweiter_abruf_wenn_eu_direct_keine_vertretung_hat` (eu_direct wirft jetzt bei Totalausfall) die Tests mit altem Soll in `test_dwd_neue_ablage.py` und `test_dwd_thunder_raster_cache.py`, und die AC-3-Tests in `test_dwd_eu_*` („wirft nie“ gilt nicht mehr bei Totalausfall; weiterhin gilt: nie bei Teilausfall oder gültiger Antwort). Renderer-Commit-Gate: Der Mail-Hinweis braucht Modus-Matrix-Test und Validator frisch grün. Snapshot-Läufe tragen schon heute keine `fallback_*`-Angaben, unverändert.

## Acceptance Criteria

- **AC-1:** Given die neue DWD-Ablage antwortet für `de_direct` auf jede Datei mit 404 und `eu_direct` liefert Werte / When ein Bericht für einen Ort in Deutschland erzeugt wird / Then springt die Vertretung `eu_direct` ein, der bestehende Hinweis auf die Ersatzquelle steht im Bericht und das Journal führt `thunder_de_direct` mit „unavailable“, `thunder_eu_direct` mit „ok“ sowie den Pfad `thunder` mit „fallback“ statt „ok“.
  - Test: de_direct-Transport antwortet überall 404, eu_direct mit gültigen Werten; Bericht enthält die Ersatzquellen-Zeile, Journal zeigt die drei genannten Zeilen, unter `thunder` kein „ok“.

- **AC-2:** Given beide DWD-Quellen sind tot (Dezemberfall: `de_direct` und `eu_direct` liefern nur 404) / When ein Bericht erzeugt wird / Then enthält er den Hinweis „Gewitterdaten fehlen: Quelle nicht erreichbar, Einschätzung nur aus der Grundvorhersage“ (englisch: „Thunderstorm data missing: source unreachable, assessment based on the general forecast only“) in Mail (HTML, Text und Kompakt), Telegram-Langform und Orte-Bericht, und das Journal führt `thunder` mit „unavailable“.
  - Test: beide Transporte antworten 404; die fünf Ausgaben je Sprache enthalten den Wortlaut wörtlich, Journal zeigt „unavailable“, nicht „ok“.

- **AC-3:** Given `fr_direct` antwortet auf jede Datei mit 404 / When ein Bericht für einen Ort in Frankreich erzeugt wird / Then gilt die Quelle als ausgefallen und `eu_direct` übernimmt als Vertretung, mit Hinweis im Bericht.
  - Test: fr_direct-Transport antwortet überall 404; Ausnahme `ThunderSourceUnavailableError` entsteht, Vertretung füllt Werte, Ersatzquellen-Hinweis erscheint.

- **AC-4:** Given der Météo-France-Dienst hängt und verbraucht mit einem einzigen Abruf das gesamte Zeitbudget / When der Gewitterabruf endet / Then gilt das als Ausfall (nicht als leere Antwort) und die Vertretung greift; ist das Budget dagegen schon abgelaufen, bevor überhaupt abgefragt wurde, gibt es keinen Ausfall.
  - Test: Transport blockiert bis Budgetende, dann Ausfall und Vertretung; Zeitbudget schon bei Start null ⇒ kein Ausfall, keine „unavailable“-Zeile.

- **AC-5:** Given die Primärquelle ist ausgefallen und die Vertretung antwortet gültig, liefert aber nur leere Werte / When ein Bericht erzeugt wird / Then führt das Journal „unavailable“ (nicht „ok“) und der Bericht trägt den Hinweis auf fehlende Gewitterdaten.
  - Test: Vertretung antwortet mit lauter `None`; Meta-Markierung `thunder_unavailable` gesetzt, Hinweis im Bericht, Journal „unavailable“.

- **AC-6:** Given der jüngste Modelllauf fehlt noch (404), der Lauf davor liefert / When ein Bericht erzeugt wird / Then gibt es keinen Hinweis, keine Vertretung und keine „unavailable“-Zeile; ebenso bei einer gültigen Antwort ohne Gewitter, bei einem Ort außerhalb des Modellgitters und bei einem Zeitfenster jenseits des Modellhorizonts.
  - Test: vier Fälle (Rückfall auf älteren Lauf, gültige Antwort ohne Gewitter, Ort außerhalb des Gitters, Fenster jenseits des Horizonts); kein Hinweis, Journal ohne „unavailable“, für Horizont-Fenster und Ort außerhalb des Gitters keine Zeile je Quelle.

- **AC-7:** Given ein Trip mit mehreren Etappen, auf einer früheren Etappe trägt die Zeitreihe eine Ersatzquellen-Markierung, auf einer späteren fehlen die Gewitterdaten ganz / When der Bericht erzeugt wird / Then enthält er beide Aussagen: die Vertretung und den Hinweis auf fehlende Gewitterdaten.
  - Test: zwei Segmente mit unterschiedlichen Markierungen; `select_fallback_meta` und die Ausgabe zeigen den Hinweis des späteren Segments trotz Markierung des früheren (auch ohne gesetztes `fallback_model`).

- **AC-8:** Given der Hinweis auf fehlende Gewitterdaten gilt für den Bericht / When SMS, Premium-SMS und Telegram-Kurzform erzeugt werden / Then bleiben sie unverändert ohne Hinweis und die SMS innerhalb von 160 Zeichen (S2b AC-7).
  - **Abgelöst durch #3888** (`feat_3888_gewitter_kurzform.md`): die Kurzformen kennzeichnen den Ausfall am Gewitterwert (`TH:?`, `TH:M@14(H@16)?`).
  - Test: Bericht mit gesetzter Markierung; die drei Kurzformen enthalten keinen Hinweistext, SMS-Länge ≤ 160.

- **AC-9:** Given der Dienst arbeitet in Frankreich normal, die DWD-Quellen sind tot / When Berichte für Orte in beiden Gebieten laufen / Then führt das Journal je Quelle eigene Pfade (`thunder_de_direct`, `thunder_eu_direct`, `thunder_fr_direct`), und der Erfolg in Frankreich verdeckt den DWD-Ausfall nicht.
  - Test: gemischter Lauf; `thunder_fr_direct` „ok“, `thunder_de_direct` und `thunder_eu_direct` „unavailable“, Vorwärmen erzeugt keine Zeilen.

- **AC-10:** Given das Journal enthält je Pfad „ok“- und „unavailable“-Zeilen / When der Betriebsstatus abgefragt wird / Then nennt er je Pfad `failing_since` als ältesten Versuch ohne Erfolg (auch Betrieb über die Vertretung) nach dem letzten Erfolg, und `null`, wenn danach keiner folgte.
  - Test: Go-Test mit Journal (Erfolg, dann zwei Fehlversuche; Fehlversuch, dann Erfolg; reine Erfolge; Dauerbetrieb nur über Vertretung; Einträge verteilt auf zwei Journal-Generationen) prüft das Feld im Status.

- **AC-11:** Given eine selten befragte Quelle hat einen einzelnen Fehlversuch ohne Erfolg in den letzten 48 h / When die Betriebsprüfung läuft / Then löst das keinen Alarm aus; bei durchgehendem Ausfall über 48 h löst sie Alarm aus, und fehlt `failing_since` im Status, gilt die bisherige Regel.
  - Test: Betriebsprüfungs-Test in `henemm-infra` (`tests/test_check_gregor20_enrichment_health.py`), eigenes Issue dort, vor dem Gregor-Deploy ausgeliefert; Gregor-seitig liefert AC-10 die Eingabe.

## Test Plan

### Automated Tests (TDD RED)
- [ ] Kern (ohne Netz, lokaler HTTP-Server statt Mocks): Nachstellung je Anbieter mit durchgehend 404, hängender Dienst, unlesbare Datei; zuerst rot (heute `ok` ohne Hinweis), dann grün (AC-1 bis AC-5).
- [ ] Gegenproben ohne Fehlalarm (AC-6) und Bestandstests der Anbieter.
- [ ] Bericht: Hinweis je Ausgabe in Deutsch und Englisch, mehrere Segmente, Kurzformen ohne Hinweis (AC-2, AC-7, AC-8).
- [ ] Journal je Quelle (AC-9), Go-Status (AC-10), Betriebsprüfung in `henemm-infra#745` (AC-11).
- [ ] Staging: echt zugestellte Mail mit dem zuständigen Validator.

## Definition of Done

- [ ] AC-1 bis AC-10 durch Kern-Tests belegt (zuerst rot, dann grün), Adversary mit Mutations-Gegenprobe ohne offenen Befund
- [ ] AC-11 in `henemm-infra#745` ausgeliefert, bevor Gregor nach Produktion geht
- [ ] Staging-Nachweis und Selbsttest in Produktion grün; im Betriebsstatus erscheinen die neuen Pfade mit `failing_since`
- [ ] ADR-0140, Verweis in ADR-0047, ADR-Index und `api_contract.md` aktualisiert

## Known Limitations

- **Behoben (#3892): Open-Meteo komplett tot, `de_direct`/`fr_direct` liefert die Grundvorhersage.** Damals überging die Ausfallstelle in `openmeteo.py` die Gewitterquelle (`bereits_befragt`), Gewitterdaten fehlten still. Seit #3892 läuft der gemeinsame Anschluss samt Vertretung und Hinweis auch dann, siehe `fix_3892_gewitter_openmeteo_ausfall.md`.
- **Cache-Treffer bei `fr_direct`** zählt weder als Versuch noch als Lieferung (bestehender Test); wirft der Anbieter, liefert `eu_direct` das ganze Fenster. Unterschied zu `de_direct`, in ADR-0140 festgehalten.
- **Fenster, die nur der jüngste Lauf erreicht** (Beginn mehr als rund 33 bis 36 h voraus, ältere Läufe reichen nicht so weit): fehlt der jüngste Lauf, ist nicht entscheidbar, ob er nur noch aussteht oder der Dienst tot ist. Es gilt nicht als Ausfall; die früheren Etappen desselben Berichts tragen den Hinweis.
- **Kompakt-Mail ist reines ASCII:** dort steht der Hinweis mit „Einschaetzung“ statt „Einschätzung“.
- **Unlesbare Datei bei `fr_direct`** bleibt vom Ausfall ausgenommen.
- Tragen mehrere Segmente unterschiedliche Vertretungen, gewinnt weiterhin die erste Fallback-Markierung; der Hinweis „Gewitterdaten fehlen“ kommt aber zusätzlich hinzu (AC-7). Etappengenaue Zuordnung bleibt eigene Produktentscheidung.
- Ein Totalausfall kostet zusätzlich den Vertretungsabruf (bis 25 s, ADR-0047 Entscheidung 6).
- Der Alarm nach 48 h hängt an einer Änderung in `henemm-infra`; bis sie ausgeliefert ist, gilt die alte Regel (Gregor-Deploy erst danach).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** ADR-0140 (neu, ändert ADR-0047 Entscheidung 1; 0139 gehört #3877)
- **Rationale:** `eu_direct` liegt beim selben Dienst wie `de_direct`; ohne Ausfallmeldung ginge die Ersatzquelle im Dezemberfall still als „ok“ durch. Ausfallregel „nichts geliefert“, Budget-Ausstieg bei `fr_direct` als Ausfall und Cache-Treffer-Unterschied gehören als Entscheidung dokumentiert (ADR-0018: Ausfälle nicht kaschieren).

## Changelog

- 2026-12-16: Horizontgrenze `fr_direct` (gemessen), zwei Known Limitations ergänzt; ACs unverändert
- 2026-12-16: Initial spec created (Entwurf, zur Freigabe)
