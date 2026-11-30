# Kontext: feat-3572-kanal-pruefung-vergleich (Issue #3572, S2 von Epic #3090)

## Request Summary

S1 (#3571, geschlossen) hat geliefert: Staging-Mitschrift ausgehender Kurznachrichten,
`kanal_validator.py` (SMS/Premium-SMS **Trip**) und das Werkzeug `staging_kanal_pruefen.py`
(Wegwerf-Nutzer, Testversand, Mitschrift lesen, Validator, Aufräumen). S2 erweitert Validator und
Werkzeug auf den **Orts-Vergleich**: Auswahl, Reihenfolge, Roh/Einfach je Ort; Kürzung erst
gleichmäßig über die Listenzeilen aller Orte, dann ganze Orte ohne Warnung (` +k Orte`),
amtliche Warnungen zuletzt (#3047 AC-23); Premium-SMS Grenze 153.

## Related Files

- `.claude/hooks/kanal_validator.py` (451 Z.): `lade_soll` → `_soll_aus_konfiguration.sms_soll`
  (nur Trip, braucht `display_config.placements.rows`, sonst `ValueError`); `pruefe_struktur`
  (Länge, Register-Kürzel, Schlussblock-Rang, Auswahl, Roh/Einfach, Bereich, Reihenfolge,
  Fehlen nur vom Listenende + Platznot `_MAX_WERT`); `kuerze` (Premium-Neukürzung §6, Trip);
  `pruefe_premium` (Premium == SMS oder Neukürzung auf 153); CLI `--kanal --konfig
  (--text-datei|--mitschrift) [--sms-text-datei] [--lang] [--log-dir]`, Exit 0/1/2, YAML-Log.
- `.claude/hooks/_kanal_parser.py` (225 Z.): `sms_tokens` — **erstes Wort = Kopf**, weitere
  Kopfwörter `_KOPF_WORT` nur direkt am Anfang. Orte-Text `O1 … O2 …` und `+k Orte` sind heute
  nicht berücksichtigt: `O2` und `Orte`/`+3` würden als `unbekannt` gemeldet. Hand-Register
  `SMS_KUERZEL_EINZELN/MEHRFACH`, Drift-Test `tests/test_kanal_parser_register_drift.py`.
- `.claude/hooks/_soll_aus_konfiguration.py`: `sms_soll(trip)` `:1220`; `orte_soll(preset)` `:1037`
  (Mail-Soll, nutzt `_mit_grundauswahl_tabelle(dc, "compare")`, `orte_standardzeilen()` bei „nie
  eingestellt“, `warnungen_an(preset)`); `soll_aus_daten` erkennt Orte an `location_ids`/`kind`.
- `.claude/tools/staging_kanal_pruefen.py` (388 Z.): `fuehre_lauf`, `_pruefe_kanal`,
  `baue_trip`, `_kanal_api_klasse` (`hole_trip`, `sende_test(trip_id, kanal)` mit `kind=route`).
- Vorbild Compare-Anlage: `.claude/tools/staging_mail_pruefen.py` `baue_orte` `:98`,
  `baue_preset` `:104`, `lege_ort_an`/`lege_preset_an`/`lies_objekt`/`loesche_ort`/
  `loesche_preset`, `_bereite_compare` `:302`.
- Testversand: `POST /api/briefings/{id}/send?kind=vergleich&channel=sms|premium_sms`
  (`api/routers/briefings_send.py`).
- Renderer (Ist, nur zum Verstehen, nie als Soll-Quelle): `src/output/renderers/comparison.py:1140`
  `render_compare_sms(max_chars=ORTE_SMS_MAX_ZEICHEN)`, `src/output/renderers/orte_sms.py`
  (`orte_metric_specs` ohne `N`/`FN`/`TH+:`/`TF`, `orte_kennung` `O{n}`, `orte_ortsteil`),
  Kürzung `output/tokens/render.py::_drop_last_list_row`; Premium
  `compare_briefing_aufbau.compare_premium_sms_rendern`.
- Tests S1: `tests/tdd/test_3571_staging_kanal_pruefen.py`, `tests/tdd/test_3571_*`.
- Doku: `docs/reference/mail_validators.md` (Kurzkanal-Abschnitt), `docs/reference/sms_format.md`
  §5b (Orte-SMS), §6 (Kürzung inkl. Orts-Überlauf), `premium_sms_format.md` §1.
- Spec S1: `docs/specs/modules/feat_3571_kanal_pruefung_s1.md`.

## Format-Regeln Orte-SMS (Soll, `sms_format.md` §5b/§6)

- Kein Kopf, kein Datum, keine Ortsnamen. Ortsteil `O{n} {Token…}`, `n` = Stelle in
  `location_ids` (über alle Orte, auch ohne Daten), ändert sich beim Kürzen nie.
- Ort ohne Daten: `O2 n/a`. Leere SMS-Liste: `O1 O2`.
- Auswahl/Folge/Roh-Einfach aus SMS-Spalte der Tabelle; „nie eingestellt“ = Vergleichstabelle der
  Mail (Registerfolge `D W R PR TH SU CT UV VS SD NS L G …`). Bereich Tief/Hoch wie Trip.
- `N`/`FN`/`TH+:` (und `TF`) entfallen bei Orten. Wintersport ohne Wert entfällt (kein `SD?`).
- Amtliche Warnungen als `!`-Block am Ende des jeweiligen Ortsteils; `X?` einmal am Nachrichtenende.
- Kürzung (>160): (1) Listenzeilen aller gezeigten Orte gleichmäßig vom Ende bis je Ort nur die
  erste Zeile; (2) ganze Orte vom Ende, ohne Warnung zuerst, ` +k Orte`; Orte mit Warnung bleiben
  samt `!`-Block, Nummern bleiben; (3) bei nur noch Orten mit Warnung bzw. einem Ort darf auch die
  erste Listenzeile fallen. `X?` nie.
- Premium-SMS: derselbe Text, wenn ≤153; sonst derselbe Renderer mit 153 (nicht: Neukürzung des
  SMS-Textes nach Trip-Regel — für Orte gilt die Orts-Überlaufregel).

## Existing Patterns

- Soll nur aus rohem JSON + statischem Register, nie Produkt-Resolver/Renderer (Spiegel-Test-Verbot,
  ADR-0127). Validator eigenständig unter `.claude/hooks/`, Exit 0/1/2, Log über `_validator_log`.
- Werkzeug-Ränder injizierbar (`api`, `mitschrift_leser`, `validator_runner`) → Kern-Tests ohne Netz.
- Aufräumen im `finally`, private Dateien 0600 in 0700-Ordner, Mitschrift-Lesen als `gregor-staging`.

## Dependencies / Dependents

- Abhängig: S1-Infrastruktur (Mitschrift aktiv auf Staging), Compare-Preset-Schema
  (`display_config.placements.rows`, `location_ids`, Warn-Schalter), Testversand `kind=vergleich`.
- Abnehmer: `/e2e-verify` (Kurzkanal-Schritt), `mail_validators.md`; S3 (Telegram) folgt im Epic.

## Risks

- Parser-Änderung (`O{n}` als Ortskopf, `n/a`, `+k Orte`) darf Trip-Pfad nicht verändern
  (Trip-Kopf `E3`, `GR221 km0-11`); Kern-Tests beider Kontexte.
- Gleichmäßigkeit der Kürzung nachweisen: alle gezeigten Orte mit Daten tragen gleich viele
  Listenzeilen; Platznot-Nachweis analog Trip (eine Zeile mehr je Ort hätte nicht gepasst).
- Echte Staging-Daten haben selten amtliche Warnungen → Warn-Regeln nur in der Kern-Schicht
  (fixierte Texte) prüfbar; im Live-Lauf ehrlich als „nicht vorgekommen“ ausweisen.
- Orte ohne Daten (`n/a`) und „nie eingestellt“ müssen eigene Soll-Ableitung haben.
- Rate-Limit Registrierungen auf Staging (429 nach 5): Trip- und Orte-Lauf mit EINEM Wegwerf-Nutzer.

## Analysis

**Type:** Feature (Prüfwerkzeug, kein Produktcode)

### Befunde (Plan-Agent, belegt)

- **Produkt-Quelle Orte-SMS:** `report_config_resolver.py:287-300` → `view.sms`
  (`channel_list_resolver.py:165`, `metrics_at(rows,"sms")`); `orte_metric_specs` (`orte_sms.py:96-125`),
  `_IMMER_AUS={N,FN,TH+:,TF}`; nie eingestellt → `_NIE_EINGESTELLT_IDS` (`comparison.py:585`).
- **Befund A (Roh/Einfach):** `sms` ist keine Format-Stelle (`placements.py:41` `FORMAT_STELLEN`,
  nicht in `STELLEN_ZWEI_FORMEN`) → Orte-SMS-Wolken immer **Roh** (`CT84@16`). Trip-`sms_soll`
  setzt Registerstandard (Einfach) → Wiederverwendung gäbe Falschbefunde. Spec schreibt Roh fest.
- **Befund B:** `_tabellen_folge(dc, ids, "sms", "compare")` koppelt Nicht-E-Mail-Stellen an `email_an`;
  Produkt koppelt nur hourly/outlook (`placements.py:150-157`) → für SMS ohne E-Mail-Kopplung.
- Orte-Zeilen sind Katalog-Paare (metric_id, Aggregation): `temperature` → D/L, `wind_chill` → FD/FL;
  Auswahl = `places.sms is not False` ∩ Grundauswahl `active_metrics`; ohne rows Grundauswahl-Tabelle.
- `+k Orte` ist fester String ohne i18n (`comparison.py:1231-1236`) → DE = EN.
- Orts-Überlauf `_sms_fit_locations` (`comparison.py:1105-1137`): gleiche Zeilenzahl = größte, bei
  der alle passen; dann Orte ohne Warnung vom Ende weg; 0 Zeilen nur bei einem Ort / nur
  gewarnten Orten; Kürzung mit `max_chars-3` wegen `X?`; Degenerationsfall `...` (`:1216`).
- **Premium Orte nicht rekonstruierbar:** Renderer rechnet bei 153 aus vollen Daten neu
  (`compare_briefing_aufbau.py:156-163`) → keine Neukürzung aus SMS-Text (Trip-`kuerze` gilt nicht).

### Affected Files

| Datei | Change | LoC |
|---|---|---|
| `.claude/hooks/_kanal_parser.py` | MODIFY: `orte_teile(text)` (X?, `+k Orte`, `O{n}`-Teile, `n/a`), `sms_tokens` unverändert | +45 |
| `.claude/hooks/_soll_aus_konfiguration.py` | MODIFY: `orte_sms_soll(preset)`, Helfer `_sms_einheiten` aus `sms_soll` extrahiert | +90 |
| `.claude/hooks/kanal_validator.py` | MODIFY: `--kontext auto/trip/orte`, `pruefe_orte`, Premium-Orte | +200 |
| `.claude/tools/staging_kanal_pruefen.py` | MODIFY: Orte-Lauf (Orte+Preset, `kind=vergleich`), `--kontext`, Aufräumen | +120 |
| `docs/reference/mail_validators.md`, `.claude/commands/e2e-verify.md`, `sms_format.md` §5b (Roh-Klarstellung) | MODIFY | +35 |
| `tests/tdd/test_3572_kanal_validator_orte.py` | CREATE | ~330 |
| `tests/tdd/test_3572_staging_kanal_pruefen_orte.py` | CREATE | ~160 |

### Scope / Risk

Ca. 450 LoC Code + 490 LoC Tests; Risiko niedrig fürs Produkt (nur Prüfwerkzeuge), mittel für den
Trip-Validator (Extraktion `_sms_einheiten`: S1-Tests müssen grün bleiben).

### Technical Approach (Variante B+D)

1. `orte_teile` zerlegt den Text; je Ortsteil `sms_tokens` (Kopf `O{n}`) → Trip-Pfad bit-identisch.
2. `orte_sms_soll` → gleiches Einheiten-Format wie `sms_soll` (immer aus N/FN/TH+:/TF, einfach=False).
3. `pruefe_orte`: je Ort `pruefe_struktur(teil, soll, inf, platznot_pruefen=False)`; global: Nummern
   aufsteigend ≤ len(location_ids), ohne `+k` lückenlos; k = N − gezeigte; entfallene Nummern > jede
   gezeigte ungewarnte; Gleichmäßigkeit (Ausnahme nur optionale Wintersport-Zeilen); mit `+k` genau
   1 Zeile (0 nur Stufe 3); Platznot einseitig („sicher noch Platz“ = Verstoß); `X?` einmal am Ende;
   Länge 160/153; `...` = Verstoß; übersetztes „locations“ = Verstoß.
4. Premium Orte: Orte-Regeln mit 153; Nummern ⊆ SMS-Nummern; SMS ≤153 ⇒ strukturgleich
   (Orte, Kürzel, Form), Wertabweichung nur Hinweis.
5. Werkzeug: ein Wegwerf-Nutzer für Trip und Orte (429-Limit); Orte-Läufe mit 3 Orten (Stufe 1) und
   8 Orten (Stufe 2, `+k Orte`); `baue_orte` auf 8 Koordinaten; Aufräumen Orte/Preset/Trip/Nutzer im finally.
6. Warn-Regeln nur in der Kern-Schicht (fixierte Texte); der Live-Lauf weist „nicht vorgekommen“ aus.

### Dependencies

S1-Infrastruktur (Mitschrift Staging), `staging_mail_pruefen` (Orte/Preset-Helfer), Testversand `kind=vergleich`.

### Open Questions

Keine Produktfrage. Technisch offen (in Phase 5/6 messen): Abruf-Quote bei 8 Orten auf Staging,
Kombinierbarkeit der Api-Klassen von Mail- und Kanal-Werkzeug.
