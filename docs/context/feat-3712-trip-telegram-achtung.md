# Kontext: feat-3712-trip-telegram-achtung (Issue #3712, Scheibe C aus #3710)

## Request Summary

Trip-Telegram (Stil `rich`): Kopf, amtliche Warnung und Kurzübersicht in **einer** Nachricht.
Oben „Achtung“-Block (Ampelpunkt, schlimmster Wert, Uhrzeit, Segmente) oder „✅ nichts Auffälliges“,
darunter ein Wert je Zeile mit Symbol, Fett/Ampelpunkt nur ab gelb, Datenhinweise aufklappbar,
Ausblick als `<pre>`-Tabelle. Stundentabellen je Segment bleiben. PO-Entscheidung 2 vom 02.12.2026 (#3710).
Konzeptbeispiele (wörtlich aus der Bibliothek): `docs/artifacts/feat-3712-trip-telegram-achtung/konzept-trip-beispiele.md`.

## Related Files

| Datei | Rolle |
|---|---|
| `src/output/renderers/narrow.py:837-1114` | `render_telegram_bubbles_mit_ampel`: Kopf (:915-931), „nicht abrufbar“ (:935), Starkregen (:942), Warn-Bubble `_official_alert_bubble` (:486), Kurzübersicht (:952-1068, `_overview_line` :574), Segmente, Ausblick `_outlook_lines` (:754), Aktionen |
| `src/output/renderers/telegram_blocks.py` | geteilte Bausteine aus #3710: `wert_zeile`, `aufklappbar`, `pre_tabelle`, `stunde`, `AMPEL_PUNKT` |
| `src/output/renderers/comparison.py:843-960` | Orte-Vorlage: `_telegram_kopf`, `_telegram_wertzeilen`, `_telegram_symbol` (Katalog-`symbol`), `_telegram_warn_zeilen` |
| `src/app/ampel.py:440-492` | `ampel_stufe`, `gelb_oder_schlechter`, `ampel_schaerfe`, `schlimmster_index` |
| `src/app/metric_catalog.py` | Feld `symbol` je Metrik (#3710) |
| `src/output/renderers/trip_report.py:351-384` | einziger Produktiv-Aufrufer → `report.telegram_bubbles` |
| `src/services/notification_service.py:970, 2590` | Versand je Bubble; `_prepend_hint` vor `telegram_bubbles[0]` |
| `src/services/placements_view_service.py:730-745` | `_telegram_kurzuebersicht` sucht Bubble mit erster Zeile = Kurzübersicht-Kopf → bricht |
| `.claude/hooks/_telegram_pruefung.py:86-263` | Staging-Prüfung Trip: `_uebersicht` verlangt Kopf in Zeile 0, `_eintraege` liest Kürzelzeilen, `_pruefe_hinweis` → Umbau nötig (Infrastruktur-Gate, PO-override) |
| `.claude/hooks/kanal_validator.py:723/767`, `.claude/tools/staging_kanal_pruefen.py:242` | rufen `pruefe_telegram(…, "route")` |

## Existing Patterns

- Orte-Steckbrief (ADR-0134): `<b>📍 Name</b>`, Warnzeilen `{Punkt} <b>{Name}</b> · {Zeitraum}`, Wertzeilen „Symbol Label Wert“, Rest in einem `<blockquote expandable>`.
- „Schlimmster Wert“: `ampel.schlimmster_index` (Stufe, Abstand, früheste Stunde), Mail `email/helpers.py:_first_and_worst`.
- Datenhinweise: `_tg_day_footer`, `build_fallback_lines`, `_tg_vortag_line`, `telegram_metric_notice`.

## Dependencies / Dependents

- Tests mit Bubble-Index/Kopf: `tests/golden/test_telegram_briefing_golden.py` (+ `tests/golden/telegram_briefing/*`), `test_issue_1001_telegram_bubbles.py`, `test_channel_metric_matrix.py`, `test_fix_3591_tg_kopf_datum.py`, `test_fix_3048_altbestand_telegram_kopf.py`, `test_telegram_metric_notice.py`, `test_3098_telegram_resolver.py`, `test_3047_*`, `test_telegram_briefing_zweisprachig.py`, `test_2784_skalenwoerter_lang.py`, `test_telegram_footer_metric_gating.py`, `test_s1c4b_fixloop1_findings.py`, `test_telegram_official_alert_bubble.py`, `test_telegram_trip_unavailable_hint.py`, `test_starkregen_kurzfristhinweis.py`, `test_3573_telegram_validator.py`, `test_3573_staging_kanal_pruefen.py`.
- Kurzform (`kurzform`-Stil) unberührt (SMS-Text, #3706).

## Existing Specs / ADRs

- ADR-0014 (Multi-Bubble Trip) — wird für den Trip-Kopf teilweise abgelöst → neues ADR nötig.
- ADR-0134 (Orte), ADR-0012 (HTML-Escaping), ADR-0095 (Kanal-Parität), ADR-0124 (Was steht wo).
- Specs: `feat_1001_telegram_redesign.md`, `telegram_orte_steckbrief.md`, `fix_1741_telegram_kappungshinweis.md`.

## Risks

1. Staging-Prüfwerkzeug in `.claude/hooks/` muss mit (Infrastruktur-Gate → PO-`override`).
2. Breite Testlandschaft mit festen Indizes → viel Testnachzug; Paritäts-/Inhaltsaussagen in voller Stärke erhalten.
3. „Achtung“ und „Auf einen Blick“ dürfen sich nicht widersprechen (Prototyp tat es: Böen 91@16 vs. 90@15) → eine Quelle.
4. Segmentzuordnung des schlimmsten Werts: kein vorhandener Helfer (Tagesfenster-Punkte ohne segment_id).
5. Hinweis-Voranstellung (`_prepend_hint`) und Format-Beispiel (`placements_view_service`) hängen an der Struktur.
6. EN: alle neuen Texte über Katalog (ADR-0104).

## Analysis

**Type:** Feature (Darstellungsumbau Trip-Telegram, Stil `rich`; Kurzform unberührt)

### Vorgeschlagener technischer Ansatz (Tech-Lead-Entwurf)

1. **Erste Nachricht = Kopf + Hinweise + Achtung + Auf einen Blick + aufklappbare Datenhinweise.**
   `<b>🥾 {Trip}</b>` / `{Briefing-Art} · {Datum}` (+ ` · Wetterlage: {Label}` statt eigener `WL:`-Zeile, Katalog DE/EN) /
   Leerzeile / ggf. „amtliche Warnungen nicht abrufbar“-Zeile / ggf. Starkregen-Kurzfristhinweis /
   `<b>Achtung</b>` + Zeilen ODER `✅ nichts Auffälliges` (EN `✅ nothing notable`) / Leerzeile /
   `<b>Auf einen Blick</b>` (EN `At a glance`) + je Wert eine Zeile / `<blockquote expandable><b>Hinweise zu den Daten</b>` mit
   Tages-Fußzeile (`_tg_day_footer`), Ersatzquellen (`build_fallback_lines`), Vortag-Zeile, Kappungshinweis, Quelle der amtlichen Warnung.
   Die eigenen Bubbles Kopf / nicht-abrufbar / Starkregen / Warnung / Kurzübersicht entfallen.
2. **Wertzeilen „Auf einen Blick“:** Wert bleibt aus `_overview_line` (eine Quelle, Parität mit SMS/Mail unverändert),
   Darstellung über `telegram_blocks.wert_zeile`: `{Symbol} {Label} {Wert}`, `@h` → „ · 14 Uhr“, ab gelb Ampelpunkt + Fett.
   Symbol aus `metric_catalog` (`symbol`), Label wie im Orte-Steckbrief (lokalisiert, ausgeschrieben).
   Stufe je Zeile: schlechtere der beiden Hälften (lo/hi) nach `ampel_stufe`/`ampel_schaerfe`; Gewitter über Gewitterstufe.
3. **Achtung-Block:** genau die Wertzeilen mit Stufe ≥ gelb (derselbe Text wie in „Auf einen Blick“ → kein Widerspruch,
   Prototyp-Fehler Böen 91@16 vs. 90@15 ausgeschlossen), sortiert nach Schärfe, ergänzt um „ · {Segmente}“ = Segmente, deren
   Stundenzeilen (`seg_tables`) für diese Größe ≥ gelb erreichen; danach je amtlicher Warnung (Trip-Schwelle wie heute)
   eine Zeile `{Punkt} <b>{Ereignis}</b> · {Zeitraum}` (Muster `comparison._telegram_warn_zeilen`).
   Weder Wert ≥ gelb noch Warnung → `✅ nichts Auffälliges`.
4. **Ausblick** als Kopf + `<pre>`-Block aus demselben Zeilenbau wie Orte (`comparison._ausblick_tageszeilen` →
   nach `narrow.py` verlegen, Orte importieren von dort). Zustandszeile (kein Ausblick verfügbar) unverändert.
5. **Unverändert:** Segment-Bubbles (Stundentabellen), Aktionen-Bubble mit Tastatur, Kurzform, Mail, SMS, Premium-SMS.
6. **Nachzug:** `placements_view_service._telegram_kurzuebersicht` (sucht neuen Kopf), Staging-Prüfung
   `.claude/hooks/_telegram_pruefung.py` (Übersicht innerhalb der ersten Nachricht finden, Wertzeilen „Symbol Label Wert“ über
   die Orte-Parser-Helfer lesen, Datenhinweise im aufklappbaren Block) — braucht PO-`override` (Infrastruktur-Gate).
7. **Neues ADR-0136:** Trip-Telegram erste Nachricht zusammengelegt (löst ADR-0014 nur für Kopf/Warnung/Kurzübersicht ab).

### Affected Files (Change Type)

- MODIFY `src/output/renderers/narrow.py` (Kopf-Nachricht, Wertzeilen, Achtung, Ausblick-Zeilenbau)
- MODIFY `src/output/renderers/comparison.py` (Import des verlegten Ausblick-Zeilenbaus)
- MODIFY `src/output/renderers/telegram_blocks.py` (ggf. Helfer Warnzeile)
- MODIFY `src/i18n/messages/*` (Achtung, nichts Auffälliges, Auf einen Blick, Hinweise zu den Daten, Wetterlage)
- MODIFY `src/services/placements_view_service.py`
- MODIFY `.claude/hooks/_telegram_pruefung.py` (+ ggf. `_kanal_parser.py`) — override
- CREATE `docs/adr/0136-…md`, MODIFY `docs/reference/telegram_format.md`
- MODIFY Goldens `tests/golden/telegram_briefing/*` + ca. 15 Bestandstestdateien (Index-/Kopf-Orakel)

### Scope / Risk

- Produktcode ca. 200–250 LoC, Testnachzug deutlich mehr; Risiko Mittel (nur Telegram-Darstellung, aber Staging-Prüfung und viele Tests).

### Open Questions

- keine Produktfrage offen (Konzept + PO-Entscheidung 2 vorhanden); Route-Zeile und Segment-Zeitfenster aus dem Prototyp sind **nicht** Teil von #3712 (eigene Folge-Idee, kein Issue-Text dafür).

### Strategische Bewertung (Plan-Agent) und Entscheidung

Varianten: A Entwurf wörtlich (Stufe neu aus lo/hi → zweiter Rechenweg, Widerspruchsrisiko hoch) ·
**B Rückgabe-Refaktor (gewählt):** `_overview_line` liefert intern (Label, Wert, Stufe, Schärfe); Stufe entsteht dort, wo `lo_num/hi_num`
bzw. Gewitter-Ordinal/Sonnen-Tageswert schon vorliegen; String-Hülle für Altaufrufer bleibt (ca. 280–330 LoC Produkt) ·
C ohne Segmentnamen (Konzeptabweichung) · D nur Kopf+Achtung (verfehlt Konzept 2/3).

Festlegungen:
- Achtung-Text = exakt die „Auf einen Blick“-Zeile (eine Quelle); Segmentliste ist reine Zusatzangabe aus `seg_tables` nach
  `gelb_oder_schlechter`; leer → kein Zusatz (nie ein Segment erfinden; Tagesfenster 04–19 Uhr reicht über die Gehzeit hinaus).
- Kategorie-Metriken: Gewitter über `thunder_color`/`_SEV_TO_THUNDER_LEVEL`; Bewölkung Stufe aus Zahl, Anzeige aus Text;
  Sonnenstunden über `_sonnen_tageswert`; Größen ohne Schwellen → keine Stufe.
- HTML-Wertzeilen nicht durch `_wrap` schicken (Tags). Maximalfall-Test (alle Größen, ≥3 Warnungen, Ersatzquellen, Vortag) < 4096 Zeichen.
- Reihenfolge: (1) `_overview_line` zerlegen, (2) Ausblick-Zeilenbau nach narrow.py verlegen, (3) erste Nachricht, (4) Katalog,
  (5) placements_view_service + Hook-Prüfung + Tests (Hook und Renderer im selben PR), (6) ADR-0136 + telegram_format.md.
- `_prepend_hint` setzt Hinweise weiter vor die erste Nachricht (Test sichert das).
