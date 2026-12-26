---
entity_id: validator_soll_konfig_mailtrust_4016
type: fast
created: 2026-12-26
status: implemented
supersedes: []
---

# Mini-Spec: Validator-Soll ohne Produktimport – Konfig-Auflösung und Mail-Vertrauen (#4016)

**Issue #4016**, Teil von #3825 (Ratsche „ein Katalog, eine Verarbeitung" auf
null, AC-P1 aus #3260), Fortsetzung von #4015. Grundsatz ADR-0127 Nr. 5: Ein
Prüfwerkzeug führt sein Soll von Hand; eine Grenzfall-Meldung der Ratsche wird
durch Umbau oder Umbenennung aufgelöst, nicht durch eine Ausnahme
(ADR-0127, Konsequenzen).

## Ist

Fund-Art `VALIDATOR_IMPORT`, 14 Funde, je importiertem Namen einer:

- `.claude/hooks/_soll_aus_konfiguration.py` (11): die Ausblick-Regel je
  Briefing (`ausblick_briefings`, `trip_ausblick_briefings`,
  `orte_ausblick_briefings`) und die Grundauswahl-Tabelle ohne `rows`
  (`_hat_tabelle`, `_mit_grundauswahl_tabelle`) rufen das Produkt:
  `services.placements` (`read_placements` ×3, `placements_aus_grundauswahl` ×2,
  `resolve_outlook_reports`, `outlook_applies`, `resolve_rows`),
  `services.channel_list_resolver.grundauswahl`,
  `services.report_config_resolver.trip_enabled_reports`,
  `services.compare_slot_scheduler.resolve_preset_slots`; dazu (nicht gezählt)
  `app.loader.load_trip_from_dict`. Die Tabellen-Folge (`_tabellen_folge`,
  #3242) ist schon eine Handregel; nur Ausblick-Entscheidung und
  Vorgabe-Tabelle spiegeln noch das Produkt – genau das, was ein Prüfer nicht
  darf (#3255: der Spiegel sieht den Produktfehler nicht).
- `.claude/hooks/_mail_trust.py` (3): RFC-8601-Auswertung der
  `Authentication-Results` aus `services.inbound_email_reader`
  (`parse_authentication_results_segments`, `_alignment_accepts`,
  `_norm_domain`). Kein Metrik-Wissen; gezählt, weil der Scanner jedes
  `services.*` verbietet. Die Entscheidung #2961 „dieselbe Auswertung wie der
  Produktions-Eingang, keine eigene Kopie" gilt weiter (zwei Sicherheits-Parser
  würden still auseinanderlaufen).

## Soll

**Entscheidung (Tech Lead):**

1. **Konfig-Auflösung: Handregel im Prüfer** (nicht Ausnahme). Neue Handregeln
   in `_soll_aus_konfiguration.py`, abgeschrieben aus Spec #3122 Nr. 4/6/7
   und #3237, ohne Import aus `app.*`/`services.*`/`output.*`:
   - Tabelle lesen (`rows` als Liste, erste Zeile je Metrik, `outlook_reports`
     nur bekannte Briefings in Folge morning, evening) – erweitert das
     vorhandene `_gespeicherte_zeilen`.
   - Ausblick-Briefings (Nr. 6): gespeichert, sonst Abend; ist nur das
     Morgen-Briefing eingeschaltet, Morgen.
   - Ausblick gilt für ein Briefing, wenn es in den Ausblick-Briefings steht und
     mindestens eine Metrik laut `_tabellen_folge(…, "outlook", …)` der
     Grundauswahl dieses Briefings gilt.
   - Vorgabe-Tabelle ohne `rows` („was heute ohne Einstellung erscheint"):
     Trip = Grundauswahl Abend, dahinter nur-morgens, Haken überall, Ausblick
     nur für Größen eines Ausblick-Briefings, Form aus `format_mode`/
     `use_friendly_format`, sonst Trip-E-Mail-Ampelgrößen Einfach, sonst
     Register-Standard (`_soll_register`), Ausblick/Stundenverlauf Roh.
     Orte = Roh; nie eingestellt: Ausblick nur die sechs festen Spalten
     (temperature, precipitation, rain_probability, wind, gust, thunder),
     Stundenverlauf = Grundauswahl ∩ stündlich wählbar (`STUNDEN_WAEHLBAR`).
   - Eingeschaltete Briefings: Trip nach `slot_aktiv` (ohne report_config
     beide; `enabled: false` schaltet beide ab; sonst Einzel-Schalter, fehlend =
     an), roh aus dem Dict ohne Loader. Orte nach `resolve_preset_slots`
     (`morning_time` fehlt: `schedule == "daily_evening"` → nur Abend, sonst nur
     Morgen; sonst `morning_enabled` Vorgabe an, `evening_enabled` Vorgabe aus).
   Fehlende Fakten (z. B. Ampelgrößen der Trip-E-Mail, feste Ausblick-Spalten)
   kommen als Literale ins Handregister `_soll_register.py` und unter den
   vorhandenen Drift-Wächter `tests/test_soll_register_drift.py`.
2. **Gleichlauf-Wächter** `tests/test_soll_ausblick_gleichlauf.py` (pytest,
   ohne Mock): vergleicht Handregel und Produkt (`services.placements`,
   `channel_list_resolver`, `report_config_resolver`, `compare_slot_scheduler`)
   über eine feste Fall-Matrix: Trip und Orte; mit/ohne `rows`; Marke
   `outlook_reports` gesetzt/fehlend/leer; nur Morgen/nur Abend/beide/keins
   eingeschaltet; Ausblick-Haken überall aus; Alt-Preset ohne `morning_time`
   (`daily_evening`, `daily`). Ergebnis je Fall: Ausblick je Briefing und die
   Vorgabe-Tabelle (Haken je Stelle, Form je Stelle).
3. **Mail-Vertrauen: Umbau statt Ausnahme.** Die RFC-8601-Auswertung
   (`AuthResultSegment`, Tokenizer, `parse_authentication_results_segments`,
   `parse_authentication_results`, `_norm_domain`, `_domain_aligned`,
   `_alignment_accepts`) zieht unverändert in das neutrale Modul
   `src/utils/authentication_results.py` (Vorbild `utils/mail_tls.py`).
   `services.inbound_email_reader` importiert sie von dort (alle bisherigen
   Namen bleiben dort erreichbar), `_mail_trust.py` ebenso. Eine Kopie, ein
   Parser; die Scanner-Regel bleibt unverändert streng.
4. **Ratsche mitsenken:** beide Einträge in `tests/unit/ein_katalog_ausnahmen.json`
   entfallen; `hoechststand` und `HOECHSTSTAND` 344 → 330 (−14) mit Vermerk
   `#4016`. Die Bestandsliste in `test_bekannte_fundstellen_der_bestandsaufnahme_werden_erkannt`
   verliert den Eintrag `_soll_aus_konfiguration.py`; `test_jede_art_findet_im_bestand_mindestens_eine_stelle`
   bekommt für `VALIDATOR_IMPORT` die schon vorhandene synthetische Prüfung
   (`test_validator_mit_produktimport_meldet_den_import`) als Beleg statt des Bestands.
5. **Doku:** Modul-Docstring von `_soll_aus_konfiguration.py` (Absatz
   „3-Tages-Ausblick je Briefing": bisher „bewusst die echten Funktionen")
   und Kopf von `_mail_trust.py` nachziehen; ADR-0127 bekommt einen kurzen
   Nachtrag „#4016: Validator-Soll vollständig ohne Produktimport; die
   Ausnahme aus Spec #3155 B4 AC-12 (Ausblick-Regel des Produkts im Prüfer) ist
   abgelöst, Gleichlauf bewacht pytest".

## Was darf sich nicht ändern

- Soll und Meldungen aller Mail-Prüfer bleiben für heutige Konfigurationen gleich.
- Annahme/Ablehnung eingehender Mails (Produktions-Eingang und Prüfer) bleibt
  bitgleich; kein Nutzer sieht eine Änderung.
- Keine Änderung an `VERBOTENE_MODULE` oder sonst an der Scanner-Regel.

## Scope

- Geändert: `.claude/hooks/_soll_aus_konfiguration.py`, `.claude/hooks/_mail_trust.py`,
  `.claude/hooks/_soll_register.py` (wenige Literale),
  `src/services/inbound_email_reader.py` (Auswertung ausgelagert, Import zurück).
- Neu: `src/utils/authentication_results.py` (verschobener Code, kein neuer).
- Tests: neu `tests/test_soll_ausblick_gleichlauf.py`; geändert
  `tests/unit/ein_katalog_ausnahmen.json`,
  `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py`,
  ggf. `tests/test_soll_register_drift.py`.
- Doku: `docs/adr/0127-ein-katalog-eine-verarbeitung.md` (Nachtrag).
- Nicht dabei: übrige Kategorien der Ausnahmeliste (Frontend, Go, Schwellen).

## Test Plan

- RED: Ratsche mit Höchststand 330 und geschrumpfter Liste rot (Ist 344);
  Gleichlauf-Wächter rot, solange die Handregel fehlt (Aufruf der neuen
  Hand-Funktion schlägt fehl).
- GREEN: `uv run pytest tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py
  tests/test_soll_ausblick_gleichlauf.py tests/test_soll_register_drift.py
  tests/tdd/test_3277_altfelder_entfernen.py tests/tdd/test_einstellung_gleich_mail_soll_placements.py
  tests/tdd/test_einstellung_gleich_mail_soll_auswahl.py tests/tdd/test_3574_telegram_orte_validator.py
  tests/tdd/test_authentication_results_parsing.py tests/tdd/test_inbound_email_sender_authentication.py
  tests/tdd/test_mail_validator_absender_vertrauen.py tests/tdd/test_mail_trust_eine_absenderadresse.py`.
- Gegenprobe: je eine verfälschte Handregel (Vorbelegung Morgen statt Abend,
  `evening_enabled`-Vorgabe an, eine feste Ausblick-Spalte weniger) macht den
  Gleichlauf-Wächter rot.
- Nachgelagert: Orte-Mail- und Briefing-Validator gegen echte Staging-Mail.

## Acceptance Criteria

- **AC-1:** Given die Prüfer `_soll_aus_konfiguration.py` und `_mail_trust.py`, When der Katalog-Scan (`scanne_validatoren`) über `.claude/hooks/` läuft, Then meldet er keinen `VALIDATOR_IMPORT`-Fund mehr, die Ausnahmeliste enthält beide Dateien nicht mehr, und die Ratsche ist mit Höchststand 330 grün.
- **AC-2:** Given die Fall-Matrix (Trip und Orte, mit und ohne Tabelle, Marke gesetzt/fehlend, nur Morgen/nur Abend/beide/keins eingeschaltet, Alt-Preset ohne Uhrzeit), When der Gleichlauf-Wächter Handregel und Produkt vergleicht, Then stimmen Ausblick je Briefing und Vorgabe-Tabelle (Haken und Form je Stelle) in jedem Fall überein.
- **AC-3:** Given eine verfälschte Handregel in einer Kopie (z. B. Vorbelegung des Ausblicks Morgen statt Abend oder eine feste Ausblick-Spalte weniger), When der Gleichlauf-Wächter läuft, Then wird er rot und nennt den abweichenden Fall – das Prüfer-Soll wandert nicht mehr still mit dem Produkt mit.
- **AC-4:** Given die bestehenden Tests der Prüfer (Ausblick je Briefing, Grundauswahl-Tabelle, Orte-Telegram, Altfelder), When sie nach dem Umbau laufen, Then sind sie unverändert grün.
- **AC-5:** Given die bestehenden Tests der Echtheitsprüfung (Parser, Absender-Authentisierung des Eingangs, Absender-Vertrauen der Prüfer), When sie nach dem Umzug der Auswertung laufen, Then sind sie unverändert grün, und Produktions-Eingang und Prüfer nutzen dasselbe Modul `utils.authentication_results`.
- **AC-6 (nachgelagert):** Given eine echt zugestellte Staging-Mail (Orte-Mail und Trip-Briefing), When `email_spec_validator.py` bzw. `briefing_mail_validator.py` nach dem Umbau dagegen laufen, Then bestehen sie wie vorher (Exit 0), inklusive Absender- und Authentisierungsprüfung.

## Definition of Done

- AC-1 bis AC-5 durch Tests belegt, AC-6 nach Deploy per `workflow.py nachweis`.
- Alle 6 CI-Checks grün; Issue #4016 mit Beleg kommentiert und geschlossen; #3825 Stand vermerkt.
