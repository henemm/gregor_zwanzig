# Context: fix-3718-reiter-ohne-anzeige (Issue #3718)

## Request Summary

Reiter Wetter zeigt für einen Trip **ohne** `display_config` bzw. mit `display_config` **nur aus `placements`**
(entsteht beim ersten Speichern der Tabelle „Was steht wo“, #3122 B2b) eine andere Grundauswahl als Karte und Mail.
Ziel: Reiter = Karte = Mail. Ausnahme `BEFUND_B9` im Frontend-Test entfernen. Epic #2791, abgespalten aus #3367.

## Die drei Fälle und wer was ausgibt (Ist)

| Gespeichert | Python-Lader (Mail, Karte) | Reiter Wetter (`standAusAbo` → `auswahlLesen`) |
|---|---|---|
| `display_config` fehlt | `weather_config`-Migration, sonst **Profil-Vorlage** `WEATHER_TEMPLATES[aggregation.profile]` (Rückfall `allgemein`), #111 | Register-Standard (`registerStandard(eig)`) |
| `display_config == {placements:{…}}` | wie „fehlt“ (`_nur_placements`, loader.py:636/1061), placements werden übernommen | Register-Standard |
| `display_config == {}` / `metrics: []` / `null` | Register-Standard (`trip_standard_bei_leer=True`) | Register-Standard ✔ |

Register-Standard ≠ Profil-Vorlage (z. B. `allgemein`: temperature, temperature_night, wind, gust, precipitation,
rain_probability, cloud_total, sunshine; Register-Standard: temperature, wind, gust, precipitation, thunder,
freezing_level, visibility, day_low/high).

## Related Files

- `src/app/loader.py:627-656` — Fallunterscheidung, `_nur_placements` (1061), Profil-Default via
  `app.metric_catalog.build_default_display_config_for_profile` (metric_catalog.py:1716), `_migrate_weather_config`.
- `src/app/metric_catalog.py:~1600-1690` — `WEATHER_TEMPLATES` (Profil-Vorlagen).
- `frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts:93` — `standAusAbo` (Erst-Hydration Reiter).
- `frontend/src/lib/components/shared/wetter-tab/ampelModell.ts:420` — `auswahlLesen`, `MAIL_STANDARD`, `AUSWAHL_QUELLE`.
- `frontend/src/lib/components/shared/wetter-tab/__tests__/editor_standard_gleich_ausgabe_3020.test.ts:95` — `BEFUND_B9`.
- `tests/fixtures/einstellung_gleich_mail/editor_standard.json` — Zustand `altbestand_ohne_metrics` (`{}`), Weg `tabelle` erzeugt `{placements}`.
- `.claude/hooks/_soll_aus_konfiguration.py` — Validator-Soll spiegelt bereits die Loader-Regel (#3273).
- Speicherweg Reiter: `wetterTabSpeicherung.ts` (`tripNutzlast`) — was speichert der Reiter beim ersten Speichern eines solchen Trips?

## Existing Patterns / Entscheidungen

- **#3122 B2b:** Tabelle speichern ist keine Anzeige-Einstellung, Grundauswahl „nie eingestellt“ bleibt die des fehlenden Schlüssels (Profil). Produktregel = Loader.
- **#3273:** Validator-Soll wurde auf die Loader-Regel (Profil) gezogen, „das Produkt nimmt das Profil“.
- **#3047 E1:** Reiter-Standard „nie eingestellt“ = Mail-Standard. Der Mail-Standard für fehlendes `display_config` ist laut Loader das Profil → Reiter muss für diese Fälle dem Profil folgen.
- Tabellen statt Kontext-Weichen (Ratsche `context_herkunft_zweige_eingefroren`) in `ampelModell.ts`.
- Trip/Vergleich-Code-Teilung: Änderung nur im route-Zweig, Vergleich unberührt (dort kein `_nur_placements`-Fall).

## Dependencies / Dependents

- Reiter braucht Profil (`aggregation.profile`) und ggf. `weather_config` des Trips sowie die Profil-Vorlagen
  (bereits als `VORLAGEN` aus `/api/templates` geladen, `aufgeloest.vorlage_id` vom Server).
- Karte „Was steht wo“ nutzt die Python-Antwort → bereits richtig.
- Alle vier Kanäle lesen dieselbe Python-Grundauswahl → unberührt.

## Risks

- Speichern aus dem Reiter darf bei diesen Trips nicht still die Grundauswahl wechseln (Datenregel Read-Modify-Write).
- `weather_config`-Altbestand (Feature 2.6) muss im Reiter ebenso abgebildet werden oder bewusst über Server-Antwort kommen.
- Alternative (Loader ändern auf Register-Standard) würde Mails bestehender Trips ändern → widerspricht #3122/#3273; nicht bevorzugt.

## Analysis

**Type:** Bugfix (Reiter ≠ Mail; zusätzlich stiller Datenwechsel beim ersten Bearbeiten).

**Root Cause (bug-intake, verifiziert):** `standAusAbo` (wetterZustand.ts:100) bildet `abo?.display_config ?? {}` und verwischt „Schlüssel fehlt“ vs `{}`; `auswahlLesen` (ampelModell.ts:420-437) nimmt ohne `metrics` immer `registerStandard`. Der Reiter nutzt weder `aggregation.profile` noch `weather_config`. Die Ampel-Vorlage (`aufgeloest.vorlage_id`, POST /api/ampel/aufloesung; `eintragAusAbo` sendet für Trips `profil: null` → `allgemein`) ist KEINE Ersatzquelle: `AMPEL_TEMPLATES` ≠ `WEATHER_TEMPLATES` (allgemein: thunder vs temperature_night).
Reproduziert: ohne `BEFUND_B9` wird nur `trip_tabellen/altbestand_ohne_metrics/tabelle` rot (Karte = allgemein-Profil, Reiter = Register-Standard).
**Folgeschaden:** jede Änderung im Reiter speichert über `tripNutzlast`/`tripMetriken` (wetterTabSpeicherung.ts:68, ampelSchreiben.ts:67-90) eine volle `metrics`-Liste aus der falschen Auswahl → Mail-Grundauswahl wechselt still.

**Varianten (Plan-Agent):**

| | A1 Karten-Zeilen zurückrechnen | **A2 Server-Feld Grundauswahl** | B Frontend spiegelt WEATHER_TEMPLATES | C Loader ändern |
|---|---|---|---|---|
| Quelle | indirekt | Loader direkt | zweite Tabelle (ADR-0127) | Loader |
| LoC | ~140 | ~45 + Tests | ~150 + Ratsche | ~-15 |
| Mails bestehender Trips ändern sich | nein | nein | nein | **ja** (gegen #3122/#3273) |
| Risiko | mittel | niedrig-mittel | hoch (Drift) | hoch |

**Entscheidung (Tech Lead): A2.** Python liefert die vom Loader aufgelöste Grundauswahl als eigenes Feld (Vorschlag: `grundauswahl: {quelle: "display_config"|"weather_config"|"profil", metrics: [ids]}`) an der Antwort `GET /api/briefings/{id}/placements` (`placements_view_service.py`, `api/routers/placements.py`), die der Reiter für die Karte ohnehin lädt. Der Reiter nimmt sie im route-Zweig nur, wenn das Trip-Objekt keine eigene `metrics`-Liste trägt und `display_config` fehlt oder nur aus `placements` besteht (Tabelle statt Weiche, `AuswahlQuellen` erweitern). Fehlt die Antwort/scheitert der Abruf: ehrlich Fehler/Ladezustand, kein stiller Rückfall auf den Register-Standard.

**Affected Files:**
- MODIFY `src/services/placements_view_service.py` (Feld `grundauswahl` aus Loader-Ergebnis + Quelle; Fallunterscheidung über `_nur_placements`/Schlüssel-Prüfung im Loader-Modul wiederverwenden, nicht duplizieren)
- MODIFY `api/routers/placements.py` (Feld durchreichen; Go-Proxy prüfen, dass er die Antwort unverändert durchreicht)
- MODIFY `frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts` (`standAusAbo`: fehlt vs `{}` unterscheiden, Server-Grundauswahl als Quelle)
- MODIFY `frontend/src/lib/components/shared/wetter-tab/ampelModell.ts` (`AuswahlQuellen`, `auswahlLesen` route)
- MODIFY `frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte` (:137 Erst-Hydration, :174 `neuGeladen`) und ggf. `wetterTabLaden.ts`
- PRÜFEN `frontend/src/lib/components/shared/hub-uebersicht/hubUebersichtModell.ts:151` (Alarm-Zähler nutzt `standAusAbo`; zählt er über die Auswahl, braucht er dieselbe Quelle)
- MODIFY Test `editor_standard_gleich_ausgabe_3020.test.ts` (B9 raus), Fixtures `tests/fixtures/einstellung_gleich_mail/editor_standard.json` (neue Fälle), Python-Test `tests/tdd/test_einstellung_gleich_mail_editor_standard.py`
- MODIFY `docs/reference/api_contract.md` (neues Antwortfeld)

**Scope/Risk:** ~6-8 Dateien, ~150 LoC inkl. Tests; Risiko mittel (Speicherweg Trip-Grundauswahl). Anlege-Kette (`alsVorlage`) und Vergleich unberührt. Loader unverändert.

**Testplan:** Fälle (je Weg roh/Tabelle): `display_config` fehlt · nur `placements` · `weather_config` vorhanden · Profil ≠ allgemein (z. B. wandern/wintersport) · `{}`/`metrics: []`/`null` (Register-Standard, quelle display_config). Zwei Nutzer (fremder Trip → 404). Speichern: Trip ohne display_config, eine Größe ändern → gespeicherte metrics = Profil-Grundauswahl ± genau diese Größe, `placements` unverändert; Öffnen ohne Änderung speichert nichts.

**Nebenbefund (eigenes Issue, nicht hier):** `ActivityProfile.SUMMER_TREKKING.value` = "summer_trekking", Schlüssel in `WEATHER_TEMPLATES` = "alpen-trekking" → Loader fällt still auf `allgemein`. Mit A2 bleibt der Reiter trotzdem gleich zur Mail.

**Open Questions:** keine Produktfrage (Produktregel = Loader, entschieden in #3122/#3273).
