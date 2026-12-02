# Kontext: Luftdruck-Zeile im Reiter Wetter widerspricht sich (#3086)

## Befund

Luftdruck (`pressure`) ist zugleich Vorbote (`is_precursor`) und reine Anzeige (`display_only`, keine Ampel,
nicht alarmfähig). Die Zeile im Reiter Wetter (Trip und Orte, gleiche Komponente `MetrikZeile.svelte`) zeigt:

- Mitte: Marke „keine Ampel, nur Anzeige“ (`wetter.zeile.nur_anzeige`), die Ampelleiste entfällt;
- darunter der Erklärsatz „Nur im Briefing gefärbt. Vorboten lösen keinen Alarm aus.“ (`wetter.erklaer.vorbote`).

Beides zusammen widerspricht sich: Luftdruck hat keine Ampel, wird also nirgends „gefärbt“.

## Ursache

`erklaersatz()` in `frontend/src/lib/components/shared/wetter-tab/ampelModell.ts` prüft den Vorbote-Fall
(`!alertable && is_precursor`) vor dem Anzeige-Fall (`display_only`). Der Vorbote-Satz ist für Vorboten mit
Ampel gedacht (Gefühlte Temperatur, Bewölkung, Taupunkt), die im Briefing gefärbt werden.

## Entscheidung (Tech Lead, Wortlaut laut Issue frei zu formulieren)

Eigener Erklärsatz für Vorboten ohne Ampel: neuer Katalogschlüssel `wetter.erklaer.vorbote_anzeige`
(de + en). Reihenfolge in `erklaersatz()`: Vorbote UND `display_only` zuerst. Untertitel („Vorbote, kein
Alarm“) und rechte Beschriftung („kein Alarm (Vorbote)“) bleiben (AC-1 #2955). Vorboten mit Ampel unverändert.

## Betroffen

- `frontend/src/lib/components/shared/wetter-tab/ampelModell.ts` (Auswahl des Satzes, Typ `ErklaerArt`)
- `frontend/src/lib/i18n/messages/{de,en}/wetter.json` (neuer Schlüssel)
- Tests: `fix2955_metrik_inhalte.test.ts` (Luftdruck erwartet nun den neuen Satz), `deutsch_unveraendert.test.ts`,
  E2E-Staging-Spec `fix2955-metrik-inhalte.staging.spec.ts`.

Keine Änderung an Python-Katalog, Go, Datenmodell, Alarm-Erzeugung oder Briefing. Ein Code für Trip und Orte.

## Mac-Abnahme (Sammelauftrag #3648, 2026-12-02)

- Cloud-PR #3634 (Branch `claude/3086-luftdruck-erklaersatz`) konfliktfrei auf `origin/main` f216beb zusammengeführt
  (enthält bereits #3381, #3378, #3362, #3367, #3368 aus demselben Editor).
- `erklaersatz()` und die Kataloge wurden auf main seit dem Cloud-Stand nicht verändert; Abschnittsname „Was steht wo“
  (`wetter.wsw.titel`) unverändert, der neue Satz verweist also weiter korrekt.
- Offen am Mac: RED auf main-Stand nachweisen, GREEN auf Merge-Stand, Adversary + Mutations-Gegenprobe, Staging-Abnahme
  (E2E-Spec `fix2955-metrik-inhalte.staging.spec.ts` prüft Luftdruck mit dem neuen Satz, DE+EN, Trip+Orte).

## Analysis

- **Type:** Bugfix (widersprüchlicher Anzeigetext), reines Frontend.
- **Affected Files:** `ampelModell.ts` (MODIFY, 2 Zeilen), `messages/{de,en}/wetter.json` (MODIFY, je 1 Schlüssel),
  Tests `fix3086_luftdruck_erklaersatz.test.ts` (CREATE), `fix2955_metrik_inhalte.test.ts`, `wetter_tab_i18n.test.ts`,
  `deutsch_unveraendert.test.ts`, E2E `fix2955-metrik-inhalte.staging.spec.ts` (MODIFY).
- **Wirkungsbereich geprüft (Mac, 2026-12-02):** In `_REITER_WETTER` (`src/app/metric_catalog.py`) ist nur `pressure`
  zugleich `is_precursor` und `display_only`. Die übrigen Anzeige-Größen (wind_chill_night/day_*, temperature_day_*,
  wind_direction, precip_type, cloud_mid/high) sind keine Vorboten → behalten den Anzeige-Satz. Vorboten mit Ampel
  (wind_chill, humidity, dewpoint, rain_probability, cloud_total) behalten den Vorbote-Satz.
- **Scope/Risk:** ~10 LoC Produktivcode, Risiko niedrig (nur Text-Auswahl, keine Daten, kein Alarm, kein Briefing).
- **Technical Approach:** Fall „Vorbote UND display_only“ in `erklaersatz()` vor dem Vorbote-Fall; neuer Katalogschlüssel.
- **Dependencies:** `MetrikZeile.svelte` (Trip + Orte), `/api/metrics` liefert `is_precursor`/`display_only`/`alertable`.
- **Open Questions:** keine.
