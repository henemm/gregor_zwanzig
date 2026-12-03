# Context: fix-3642-gehzeit-label

Issue #3642 (Epic #2791, Meilenstein Going Live). Folge aus #3091 (PO-Entscheidung 2026-11-30:
Tagesfenster gilt für alle Überblickswerte, ADR-0035-Nachtrag).

## Request Summary

Vier Metrik-Bezeichnungen tragen den Zusatz „(Gehzeit)“ / „(walking hours)“, obwohl ihre Werte seit
#3091 aus dem Tagesfenster stammen. Der Zusatz ist inhaltlich falsch und soll weg, DE und EN.

**Korrektur zum Issue-Text:** Das Issue nennt „Temperatur, Wolken, Feuchte …“. Tatsächlich betroffen
sind genau die vier Temperatur-Tageswerte:

| Kennung | label_de heute | label_en heute |
|---|---|---|
| `temperature_day_low` | Tages-Tiefsttemperatur (Gehzeit) | Daytime low (walking hours) |
| `temperature_day_high` | Tages-Höchsttemperatur (Gehzeit) | Daytime high (walking hours) |
| `wind_chill_day_low` | Gefühlte Tages-Tiefsttemperatur (Gehzeit) | Feels-like daytime low (walking hours) |
| `wind_chill_day_high` | Gefühlte Tages-Höchsttemperatur (Gehzeit) | Feels-like daytime high (walking hours) |

Vorschlag neu: Zusatz ersatzlos streichen („Tages-Tiefsttemperatur“, „Daytime low“ usw.). Keine
Kollision mit anderen Labels (`temperature_night` = „Tiefsttemperatur Nacht“, `temperature_cold` =
„Tiefsttemperatur-Alarm“).

## Wo die Bezeichnung wirkt (Single Source)

- `src/app/metric_catalog.py:222,250,325,337` — `label_de` (+ Kommentare „Label-Suffix historisch“
  bei 217-219, 246, 321, 333 nachziehen)
- `src/app/metric_catalog.py:995-1000` — `_ENGLISH_NAMES` (label_en)
- Leser: Editor (Wetter-Reiter, über `/api/metrics` label_de/label_en), Inbound-Hilfetext
  (SMS/Telegram „Hilfe“, Kürzel-Legende), `get_alert_label` (Rückfall auf label).

## Abhängige Tests / Daten (müssen mitziehen)

Python:
- `tests/unit/test_metric_catalog_englische_namen.py:17-22,53-60` — Soll-Tabelle DE/EN
- `tests/unit/test_gehzeit_metriken_bleiben_trip_exklusiv.py` — **AC-4 verlangt „(Gehzeit)“** (Z. 265-290)
  und **F002 leitet die bewachte Menge aus dem Label-Zusatz ab** (`_register_gehzeit_ids`, Z. 412-455).
  Beides muss umgebaut werden: AC-4 umkehren (kein Label trägt mehr „(Gehzeit)“/„walking hours“),
  F002 braucht einen neuen Register-Anker für die Trip-Exklusivität (Kandidat: Ableitung über
  `HOURLY_EXCLUDED_METRIC_IDS` ∩ Register oder ein anderes Daten-Merkmal; kein Namensmuster, siehe
  Kommentar Z. 51-54). Spec `feat_1848_c_waechter_gehzeit_trip_exklusiv.md` AC-4 wird abgelöst.
- `tests/golden/inbound/hilfe_trip.de.txt:25-30`, `hilfe_trip.en.txt:25-30` — Golden-Hilfetexte
- `tests/test_2913_c2_besitzerliste.py:164` — nur Kommentar

Frontend:
- `frontend/src/lib/components/shared/weather-metrics-tab/__tests__/fixtures/metric_catalog_selectable.json`,
  `f5_register_namen.json` — Register-Schnappschüsse für Tests (prüfen, ob gegen Live-Register
  abgeglichen; dann neu erzeugen)
- Kommentare: `nicht_im_briefing_kontextkatalog.test.ts:5`, `elementliste_uebersicht_2969.test.ts:67,79`

Mockup (Soll-Vorlage, ADR-0112):
- `docs/context/einstellungen_neu/seiten/mockup-hub-fassung4.html:338-343` — Metrik-Zeilen
- `docs/context/einstellungen_neu/daten/metrik_namen.json`, `metriknamen.json` — Katalog-Schnappschuss
- `docs/context/einstellungen_neu/elementliste.json` — ERZEUGT per `scripts/elementliste_aus_mockup.ts`,
  per Prüfsumme an das Mockup gebunden (`elementliste_aktuell.test.ts`) → nach Mockup-Änderung neu erzeugen
- `frontend/e2e/feat3154_karte_abgleich.test.ts:274-281,387-394` — Literal-Listen der Fensterzeilen
- `frontend/e2e/feat3204_elementliste_anzeige_metriken.test.ts` — liest Namen aus metrik_namen.json

Doku:
- `docs/reference/i18n_glossar.md:90` — Glossar-Eintrag „Gehzeit → walking hours, Tageswerte“
- `docs/reference/sms_format.md`, `sms_briefing_overview.md` — nennen die Metriknamen mit „(Gehzeit)“
  in Token-Tabellen (nachziehen, Historie-Zeilen unverändert lassen)

Nicht betroffen: „Gehzeit“ als echte Etappen-Gehzeit (Naismith/DAV, Etappenliste „Gehzeit 4:12“,
Mockup Z. 713/800/807) — das ist korrekt und bleibt.

## Existing Patterns

- Umbenennung über Register + `_ENGLISH_NAMES` (#2662); Namen nie im Frontend duplizieren (ADR-0104).
- Mockup-Änderung → Elementliste neu erzeugen (Muster #3204, #3250).

## Risks

- Scope: ~10-14 Dateien, aber fast nur mechanische Textersetzung (<150 LoC). Über dem 4-5-Datei-Limit
  durch erzwungene Mitzieh-Stellen (Schnappschüsse, Golden, Mockup) — in der Spec begründen.
- Guard-Umbau F002: ohne neuen Anker verliert die Trip-Exklusivitäts-Wache ihre Mengen-Ableitung.
- Gespeicherte Nutzerdaten enthalten nur Kennungen, keine Labels → keine Datenmigration.

## Hinweis Arbeitsordner

Im Worktree liegen uncommittete Doku-Änderungen aus #2799 (`docs/reference/mail_validators.md`,
`renderer_email_spec.md`), die nicht auf main sind. Nicht Teil dieses Tickets: nicht stagen.

## Analysis

**Type:** Bugfix (nutzersichtbarer Text inhaltlich falsch seit #3091), Art laut Einordnung `bug`.

**Neue Bezeichnungen (Zusatz ersatzlos gestrichen):**
DE „Tages-Tiefsttemperatur“, „Tages-Höchsttemperatur“, „Gefühlte Tages-Tiefsttemperatur“,
„Gefühlte Tages-Höchsttemperatur“ · EN „Daytime low“, „Daytime high“, „Feels-like daytime low“,
„Feels-like daytime high“. Nach der Änderung Eindeutigkeit aller label_de/label_en im Register prüfen.

**Affected Files (Change Type):**
| Datei | Change |
|---|---|
| `src/app/metric_catalog.py` | MODIFY: 4× label_de, 4× `_ENGLISH_NAMES`, Kommentare, neues Feld `trip_exklusiv: bool = False` auf `MetricDefinition`, gesetzt auf den vier |
| `tests/unit/test_gehzeit_metriken_bleiben_trip_exklusiv.py` | MODIFY: AC-4 umkehren (kein Label trägt „(Gehzeit)“/„walking hours“), F002 `_register_gehzeit_ids` liest `trip_exklusiv`; Gegenproben auf Flag-Kopie |
| `tests/unit/test_metric_catalog_englische_namen.py` | MODIFY: Soll-Tabellen |
| `tests/golden/inbound/hilfe_trip.{de,en}.txt` | MODIFY: Hilfetext SMS/Telegram |
| `docs/context/einstellungen_neu/daten/metriknamen.json` | MODIFY (Drift-Test `tests/test_2968_metriknamen_schnappschuss.py` gegen `_METRICS`) |
| `docs/context/einstellungen_neu/daten/metrik_namen.json` | MODIFY (nur von e2e gelesen) |
| `docs/context/einstellungen_neu/seiten/mockup-hub-fassung4.html` | MODIFY Z. 338/339/342/343 |
| `docs/context/einstellungen_neu/elementliste.json` | REGENERATE per `scripts/elementliste_aus_mockup.ts` (sha256-Bindung `elementliste_aktuell.test.ts`) |
| Frontend-Fixtures `f5_register_namen.json`, `metric_catalog_selectable.json` | MODIFY |
| `frontend/e2e/feat3154_karte_abgleich.test.ts`, ggf. `feat3204_*` | MODIFY Literal-Listen |
| `docs/reference/i18n_glossar.md:90`, `sms_format.md`, `sms_briefing_overview.md` | MODIFY Doku (Historien-Zeilen bleiben) |
| `docs/specs/modules/feat_1848_c_waechter_gehzeit_trip_exklusiv.md` | Vermerk: AC-4 abgelöst durch #3642 |

**Scope/Risk:** ~14 Dateien, <150 LoC, fast ausschließlich mechanisch. Überschreitung des 4-5-Datei-Limits
erzwungen durch Schnappschüsse/Golden/Mockup. Risiko niedrig: Nutzerdaten speichern nur Kennungen,
keine Migration. Hauptrisiko: eine übersehene Drift-Stelle → `npm run elementliste:abgleich` laufen lassen.

**Technical Approach — Anker der Trip-Exklusivitäts-Wache (Variantenvergleich):**
| Variante | Anker | Urteil |
|---|---|---|
| (a) neues Feld `trip_exklusiv` | Registerdatum, kein Namensmuster, ~6 LoC | **gewählt** |
| (b) `HOURLY_EXCLUDED_METRIC_IDS` | handgepflegtes Literal, Obermenge (sunshine, *_night) | verworfen |
| (c) `col_key`/`dp_field`/Kürzel | nicht eindeutig bzw. Namensmuster | verworfen |
| (d) nur Literal, F002 streichen | verliert Schrumpf-Schutz | verworfen |

**Reihenfolge:** RED (Flag-F002, AC-4 invertiert, EN/DE-Tabellen, Golden) → Register → Schnappschüsse/
Fixtures → Mockup + Elementliste neu erzeugen → Doku + e2e-Literale → Tests (benannte Dateien) + Abgleich.

**Dependencies:** Inbound-Hilfe, Editor (/api/metrics), Mockup-Abgleich-Kette (#3154/#3204/#3250/#3419).

**Open Questions:** keine (Wortwahl = Zusatz streichen; PO delegiert Formatdetails).
