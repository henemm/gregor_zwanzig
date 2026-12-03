# Kontext: feat-3657-orte-hilfe-willkommen

## Request Summary

Issue #3657 (Rest aus #3639/PR #3649, Epic #2791 S6): Hilfetexte (`hilfe.*`) und der Willkommen-Text
der Startseite (`onboarding.willkommen.text`) nennen den Bereich noch „Ortsvergleich“ /
„location comparison“. Nach ADR-0124 Nr. 10 heißt er „Orte“ / *Locations*, ein einzelnes Abo in
Sätzen „Orte-Abo“ / *locations subscription* (Glossar `docs/reference/i18n_glossar.md`). Kein Text
setzt mehrere Orte voraus.

## Betroffene Katalogschlüssel (genau drei, je DE/EN)

| Schlüssel | Datei | Fundstelle heute |
|---|---|---|
| `hilfe.briefing.morgens` | `frontend/src/lib/i18n/messages/{de,en}/hilfe.json:4` | „…für die Orte deines Ortsvergleichs…“ / „…locations of your location comparison…“ |
| `hilfe.briefing.abends` | `…/{de,en}/hilfe.json:5` | „…deines Trips bzw. Ortsvergleichs.“ / „…your trip or location comparison.“ |
| `onboarding.willkommen.text` | `…/{de,en}/home.json:105` | „…Trips und Ortsvergleichen… einen Ortsvergleich anlegen…“ |

Weitere Restnamen (nicht Teil dieses Issues): `home.cockpit.nebenher.*`, `home.planung.*`,
`vergleich.hub.nicht_gefunden`, `onboarding.leer.beschreibung` → #3734; außerdem
`onboarding.checkliste.trip_oder_vergleich`, `start.was.*`, `funktionen.*`, `fehler.*`,
`versand.naechstes.beendet.vergleich`, `wetter.gesperrt.grund` → als Nebenbefund an #3734 melden.

## Tests, die diese Texte festhalten (müssen mitgezogen werden)

- `frontend/src/lib/i18n/__tests__/deutsch_unveraendert.test.ts` — alle drei Schlüssel sind
  Bestandsschlüssel im Golden `fixtures/de_katalog_vor_i18n.json`; bewusste Änderungen stehen in
  `GEAENDERT` (Zeile ~719, `hilfe.briefing.abends` steht dort schon mit altem Wert aus #2794).
  Fixture selbst bleibt unverändert (Regel im Test-Kommentar).
- `frontend/src/routes/hilfe/__tests__/fixtures/hilfe.de.html` — byte-genaues DE-Render der Hilfeseite
  (`hilfe_zweisprachig.test.ts`); neu erzeugen.
- `frontend/src/routes/_home/__tests__/fixtures/onboarding.de.html` — byte-genaues DE-Render der
  Willkommen-Karte (`onboarding_zweisprachig.test.ts`); neu erzeugen. #3639 hat es ebenso gemacht.
- `frontend/src/lib/i18n/__tests__/glossar_konformitaet_de_en.test.ts` Zeile 104 und 145: erwarten
  „location comparison“ in `hilfe.briefing.morgens` (Messaufbau-Gegenprobe aus #3639) — umstellen auf
  einen Schlüssel, der den alten Namen nach diesem Issue noch trägt, bzw. Beispiel auf „locations“.
- Beide Frontend-Fixtures liegen NICHT unter `tests/golden/` → keine Golden-Freigabe nach #1996 nötig.

## Existing Patterns

- #3639 (`frontend/src/lib/i18n/__tests__/orte_bereichsname_oberflaeche_3639.test.ts`): SOLL-Tabelle
  mit festen Literalen DE/EN + `doesNotMatch(/vergleich|comparison/i)` + SSR-Render der echten
  Komponente (Prüfstand `routes/__tests__/onboardingSsr.ts`). Gleiches Muster für #3657.
- Glossar-Zeile „Ortsvergleich“ (`docs/reference/i18n_glossar.md:28`) nennt „Reste: Hilfe- und
  Erklärtexte“ → nachziehen.

## Dependencies / Dependents

Nur Anzeige: `routes/hilfe/+page.svelte` und Willkommen-Karte (`EmptyKachel.svelte` / Startseite).
Keine Python-, Go- oder Mail-Wirkung.

## Risks

- Englischer Katalogtest „kein deutsches Wort“ (`hilfe_zweisprachig.test.ts` Regex `DEUTSCH`) — neue
  EN-Texte enthalten kein deutsches Wort.
- Glossar-Konformität: DE ohne „Ortsvergleich“ ⇒ keine Pflicht für „location comparison“ in EN.
- Pluralfalle (ADR-0124 Nr. 10): Formulierung mit „Orte-Abo“ statt „deine Orte“ vermeidet Mehrzahl.

## Analyse / Ansatz

Drei Katalogwerte je DE/EN ändern; Sollwortlaut:

- `hilfe.briefing.morgens` DE: „Morgens kommt ein Briefing mit dem Wetter für die Etappe des Tages bzw. für dein Orte-Abo (Standard: 07:00 Uhr).“
  EN: „In the morning, a briefing arrives with the weather for the day's stage or for your locations subscription (default: 07:00).“
- `hilfe.briefing.abends` DE: „… Die Zeiten stehen im Reiter Zustellung deines Trips bzw. Orte-Abos.“
  EN: „… The times are set in the Delivery tab of your trip or locations subscription.“
- `onboarding.willkommen.text` DE: „Gregor schickt dir morgens und abends ein Briefing zu deinen Trips und Orte-Abos und meldet Alarme, wenn sich das Wetter ändert. Du kannst einen Trip oder ein Orte-Abo anlegen und vorab eine Testmail an deine bestätigte Adresse senden.“
  EN: „Gregor sends you a briefing every morning and evening for your trips and locations subscriptions and reports alerts when the weather changes. You can create a trip or a locations subscription and send a test email to your verified address beforehand.“

Neuer Test `frontend/src/lib/i18n/__tests__/orte_hilfe_willkommen_3657.test.ts` (Katalog-Literale +
SSR-Render Hilfeseite und Willkommen-Karte DE/EN ohne „Ortsvergleich“/„comparison“). Danach
bestehende Prüfstände (GEAENDERT, zwei DE-Fixtures, Glossar-Test-Gegenprobe) nachziehen.
Umfang: ~7 Dateien, < 80 LoC ohne Fixtures.

## Analysis

- **Type:** Feature (Umbenennung von Anzeigetexten, ADR-0124 Nr. 10); Summe 1 → Kontext und Analyse kombiniert.
- **Affected Files:**
  - MODIFY `frontend/src/lib/i18n/messages/de/hilfe.json`, `en/hilfe.json`, `de/home.json`, `en/home.json` (3 Werte je Sprache)
  - CREATE `frontend/src/lib/i18n/__tests__/orte_hilfe_willkommen_3657.test.ts`
  - MODIFY `frontend/src/lib/i18n/__tests__/deutsch_unveraendert.test.ts` (`GEAENDERT`: 3 Einträge)
  - MODIFY `frontend/src/lib/i18n/__tests__/glossar_konformitaet_de_en.test.ts` (Beispiel + Gegenprobe)
  - MODIFY (neu erzeugt) `frontend/src/routes/hilfe/__tests__/fixtures/hilfe.de.html`, `frontend/src/routes/_home/__tests__/fixtures/onboarding.de.html`
  - MODIFY `docs/reference/i18n_glossar.md` (Zeile „Ortsvergleich“: Hilfe/Willkommen umgestellt)
- **Scope/Risk:** ~9 Dateien, < 100 LoC ohne Fixtures; Risiko niedrig (nur Text, keine Logik, kein Kanal-Ausgang).
- **Technical Approach:** siehe „Analyse / Ansatz“ oben (Sollwortlaut fest). Test-first: neuer Test rot, dann Kataloge, dann Prüfstände nachziehen.
- **Dependencies:** keine Code-Abhängigkeit; nur Hilfeseite und Willkommen-Karte rendern die Schlüssel.
- **Open Questions:** keine (Wortlaut nach Glossar „Orte-Abo“, Formatfragen delegiert).
