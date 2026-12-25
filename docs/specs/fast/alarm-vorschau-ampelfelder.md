---
entity_id: alarm-vorschau-ampelfelder
type: feature
created: 2026-12-25
status: implemented
workflow: alarm-vorschau-ampelfelder
issue: 2875
supersedes: []
---

# Mini-Spec: Alarm-Vorschau trägt den Ampel-Farbwechsel (#2875)

## Problem

Die Prüfwege `POST /api/trips/{id}/alert-preview` und
`POST /api/briefings/{id}/alert-preview` (beide `kind`) bauen `WeatherChange` ohne
`art`, `stufe_von`, `stufe_bis`:

- Trip-Zweig: `ChangePayload` (`api/routers/validator.py:127`) kennt die Felder nicht,
  pydantic verwirft sie still; `render_alert_preview` (`src/services/validator_render_service.py:222`)
  setzt sie nicht.
- Vergleich-Zweig: `_deviation` (`src/services/compare_alert_preview_service.py:115`) liest sie
  nicht aus dem Body.

Folge: Die Vorschau rendert immer den Δ-Text, nie den Ampel-Satz („Wind von gelb auf orange
verschärft: …“) und nie das SMS-Farbpaar `:Y>O`. Der echte Versand trägt die Felder
(`src/services/ampel_alarm.py:310`). Das Bedienfeld der Vorschau ist seit #3458 entfernt; die
Wege bleiben Prüfwerkzeug (Validatoren, Staging, `alarm_testeinspeisung.md`).

## Scope

- Geändert: `api/routers/validator.py` (`ChangePayload` + Eingangsprüfung),
  `src/services/validator_render_service.py` (Felder durchreichen, gemeinsame Prüffunktion),
  `src/services/compare_alert_preview_service.py` (Felder durchreichen + Prüfung),
  `src/i18n/messages/{de,en}/api.json` (ein Fehlertext), `docs/reference/api_contract.md`
  (Section 22.5 + Changelog). Geschätzt ±60 Zeilen App-Code.
- Neu: Kern-Test `tests/tdd/test_alarm_vorschau_ampelfelder_2875.py`.
- Nicht geändert: Renderer, Projektion, Versandpfad, Go-Proxy (reicht den Körper unverändert durch).

## Lösungsweg

- `ChangePayload` bekommt additiv `art: str | None = None`, `stufe_von: str | None = None`,
  `stufe_bis: str | None = None` (Muster der übrigen additiven Felder, Default = heutiges Verhalten).
- Beide Zweige setzen die drei Felder am `WeatherChange`; Projektion (`_ampel_fields`) und
  Renderer übernehmen sie wie im Versand.
- Eine geteilte Prüffunktion (neben `validate_change_severity`): `art` ∈
  {verschaerfung, sprung, entwarnung}, Stufen ∈ {green, yellow, orange, red}; ist `art` gesetzt,
  sind beide Stufen Pflicht; Stufen ohne `art` sind unzulässig. Verstoß ⇒ `422` mit
  `code = ampel_feld_ungueltig`, Text in Kontosprache (DE/EN), nie `500`. Muster #2219.

## Acceptance Criteria

- **AC-1:** Given ein Trip des Nutzers und ein `changes`-Eintrag mit `art=verschaerfung`, `stufe_von=yellow`, `stufe_bis=orange` / When `POST /api/trips/{id}/alert-preview` aufgerufen wird / Then zeigen Betreff, Mail (HTML und Text), Telegram und SMS denselben Text, den der Renderer für denselben `WeatherChange` aus dem Versandweg erzeugt: Ampel-Satz „… von gelb auf orange verschärft …“ und SMS-Farbpaar `:Y>O` (Orakel: Projektion + Renderer mit dem Änderungsobjekt, wie `ampel_alarm` es baut).
- **AC-2:** Given derselbe Körper über `POST /api/briefings/{id}/alert-preview?kind=route` und ein entsprechender `changes`-Eintrag (mit `location_id`) über `?kind=vergleich` für einen Orts-Vergleich / When die Vorschau gerendert wird / Then trägt die Antwort in beiden Fällen den Ampel-Satz und das Farbpaar, gleich dem Renderer-Orakel aus AC-1.
- **AC-3:** Given Einträge mit `art=sprung` (orange → orange) und `art=entwarnung` (orange → yellow) / When die Vorschau gerendert wird / Then erscheinen der Sprung-Satz („weiter orange, großer Sprung“) bzw. der Entwarnungs-Satz („Entwarnung …“) mit den passenden SMS-Farbpaaren, auf Deutsch und auf Englisch je nach Kontosprache.
- **AC-4:** Given ein `changes`-Eintrag ohne die drei Felder / When die Vorschau gerendert wird / Then ist die Antwort byte-gleich zur heutigen (Δ-Text ohne Farbpaar); die bestehenden Vorschau-Tests bleiben grün.
- **AC-5:** Given ein Eintrag mit unbekannter `art`, unbekannter Stufe, `art` ohne beide Stufen oder Stufen ohne `art` / When eine der Vorschau-Routen (Trip, `kind=route`, `kind=vergleich`) aufgerufen wird / Then antwortet sie mit `422` und `code=ampel_feld_ungueltig`, Text in Kontosprache, nie mit `500` und nie mit stillem Δ-Rückfall.
- **AC-6:** Given zwei verschiedene Nutzer mit je eigenem Trip / When Nutzer B die Vorschau mit Ampel-Feldern für den Trip von Nutzer A anfordert / Then bleibt es bei `404` wie heute; die neuen Felder öffnen keinen Weg zu fremden Daten.

## Was darf sich nicht ändern

- Versandpfad, Renderer und Projektion bleiben unverändert (keine Datei unter `src/output/`,
  kein `ampel_alarm.py`).
- Vorschau ohne Ampel-Felder bleibt byte-gleich (AC-4).
- Protokoll-Token (`art`, Stufennamen, Farbbuchstaben) werden nicht übersetzt.

## Nicht dabei

- Kein neues Bedienfeld im Frontend (Vorschau-Oberfläche ist mit #3458 entfernt).
- Test-Alarm (#3441, `alert_test_service`) bleibt, wie er ist.

## Test Plan

- Kern-Test `tests/tdd/test_alarm_vorschau_ampelfelder_2875.py` über den echten FastAPI-Router
  (TestClient, echte Trip-/Vergleichsdateien je Test-Nutzer, kein Mock): AC-1 bis AC-6; Orakel ist
  `output.renderers.alert` mit einem `WeatherChange` mit Ampel-Feldern.
- Kurzlauf der betroffenen Bestandstests: `tests/tdd/test_fix_2219_alarm_vorschau_eingaben.py`,
  `tests/tdd/test_alert_preview_compare_paritaet.py`, `tests/integration/test_alert_preview_kind_isolation.py`,
  `tests/test_i18n_api_katalog_paritaet.py`, `tests/test_api_contract_drift.py`.
- Staging (`/e2e-verify`): Trip-Route mit Ampel-Feldern liefert Farbsatz und `:Y>O`.

## Definition of Done

- AC-1 bis AC-6 durch den Kern-Test belegt, zuerst rot, dann grün.
- Betroffene Bestandstests grün, CI grün.
- `docs/reference/api_contract.md` Section 22.5 und Changelog nachgeführt.
- Staging-Aufruf belegt, Issue #2875 geschlossen.

## Manuelle Test-Schritte

1. Entfällt (keine manuellen Tests); Nachweis über Kern-Test und Staging-Aufruf der Route in `/e2e-verify`.

## Inline-Test (wird während Implementierung geschrieben)

- [ ] Trip-Route mit Ampel-Feldern = Renderer-Orakel (AC-1, AC-3)
- [ ] `kind=route` und `kind=vergleich` (AC-2)
- [ ] Rückwärtsgleichheit ohne Felder (AC-4)
- [ ] 422-Fälle in allen drei Wegen, DE/EN (AC-5)
- [ ] Zwei-Nutzer-Isolation (AC-6)
