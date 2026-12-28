---
entity_id: datenschutzseite_app_4133
type: fast
created: 2026-12-28
status: draft
supersedes: []
---

# Mini-Spec: Datenschutzseite in der App (#4133)

**Issue #4133**, Teil von #4125 (PWA-Standard, Kennung PWA-20; Vorbild
`frieda-reist:engine/anmeldung.py#datenschutz_inhalt`). Vorschau Heute/Entwurf
im Issue-Kommentar (Entwurf A gewählt).

## Ist

- Footer-Link „Datenschutz" (`AppFooter.svelte`) und der Hinweis auf
  `/register` führen auf `https://www.henemm.com/legal/gregor-zwanzig/privacy-policy/`
  (neuer Tab). Gregor hat keine eigene Rechtstext-Route (#2268).
- Öffentlich ohne Sitzung sind nur `/`, die Funktionsseiten und die Auth-Pfade
  (`hooks.server.ts`); das Layout rendert sie ohne Sidebar mit Footer
  (`isLogin`).

## Soll

Neue Route `/datenschutz`, ohne Anmeldung erreichbar, ohne Sidebar, mit Footer;
Texte aus dem Katalog (neue Bereichsdatei `datenschutz.json`, DE und EN),
Sprache wie überall (Profil, sonst Cookie/Accept-Language). Aufbau: „← Zurück"
(Ziel `/`), Titel, Einleitung mit Stand, Abschnitte als Karten (Muster der
Hilfe-Seite), je Abschnitt Titel und Text:
Konto · Planungen · Wetterdaten (nur Koordinaten) · Zustellung (E-Mail, Telegram,
SMS, Premium-SMS) · Cookies und Gerätespeicher (kein Tracking) · Weitergabe
(konkrete Empfänger, siehe unten) ·
Rechte (Konto unter „Konto" löschen; Auskunft, Berichtigung, Datenkopie über den
Kontakt im Impressum, Link nach henemm.com). Das Impressum bleibt extern.
Footer-Link „Datenschutz" und der Hinweis auf `/register` zeigen auf
`/datenschutz` (gleicher Tab, kein `target=_blank`, interne Navigation). Der
Wortlaut ist PO-Vorgabe-Text aus der Vorschau; die Rechtsgrundlage
(Art. 6 Abs. 1 lit. b DSGVO, #2268) bleibt unverändert.

### Empfänger im Abschnitt „Weitergabe" (belegt aus dem Code)

Quelle: Host-Inventar `src/app/egress_guard.py`, `internal/egress/inventory.go`,
Kanäle `src/output/channels/`. Der Abschnitt nennt nur Dienste, die Gregor im
Betrieb wirklich aufruft, je mit dem, was dorthin geht:

- **E-Mail-Versand:** Versanddienst Resend (Produktion, `src/app/config.py`)
  — Empfängeradresse und Mailinhalt.
- **Telegram:** `api.telegram.org` — Telegram-Kennung und Nachrichtentext.
- **SMS und Premium-SMS (Garmin inReach):** `gateway.seven.io` (seven.io) —
  Telefonnummer bzw. inReach-Adresse und Nachrichtentext.
- **Wetterdienste, nur Koordinaten (kein Name, keine Adresse):** Open-Meteo
  (inkl. Luftqualität, Ensemble), GeoSphere Austria, Deutscher Wetterdienst
  (opendata.dwd.de, Bright Sky), Météo-France.
- **Warndienste, nur Koordinaten/Region:** MeteoAlarm, Lawinenlagebericht
  (avalanche.report, SLF), Waldbrandwarnung Frankreich
  (risque-prevention-incendie.fr).
- **Ortssuche und Höhen:** Nominatim/OpenStreetMap (Suchtext des Ortes),
  Open-Elevation (Koordinaten); Tour-Import: Komoot und Google-Maps-Links nur
  für die Adresse, die der Nutzer selbst eingibt.
- **Anmeldung mit Google (nur wenn der Nutzer sie wählt):** Google.
- Nicht genannt, weil keine Nutzerdaten fließen: Betriebsüberwachung
  (BetterStack-Heartbeat).

Ratsche gegen Veralten: ein Test liest die Hostliste des Codes und vergleicht
sie mit den Abschnittstexten (fehlt ein genutzter Dienst oder steht ein
ungenutzter darin, ist das ein Fehler).

## Scope

Betroffene Dateien (App-Code):


`routes/datenschutz/+page.svelte` (neu), `hooks.server.ts` (Pfad öffentlich),
`routes/+layout.svelte` (Pfad wie öffentliche Seite rendern),
`lib/components/shared/AppFooter.svelte`, `routes/register/+page.svelte`,
Katalog `datenschutz.json` (de, en) samt Eintrag in beiden `index.ts`.
Keine neuen Berechtigungen, keine Speicherschlüssel, keine Abhängigkeiten.

## Acceptance Criteria

- **AC-1:** Given ein Besucher ohne Sitzung / When er `/datenschutz` aufruft / Then antwortet die App mit 200 (keine Umleitung auf `/login`) und zeigt Titel „Datenschutz" mit allen sieben Abschnitten.
- **AC-2:** Given Sprache Englisch (Cookie `gz_lang=en`) / When `/datenschutz` geladen wird / Then stehen Titel und alle Abschnittstexte auf Englisch, bei Deutsch auf Deutsch; beide Kataloge haben dieselben Schlüssel.
- **AC-3:** Given ein angemeldeter Nutzer / When er `/datenschutz` öffnet / Then erscheint dieselbe Seite ohne Sidebar mit „← Zurück" nach `/`; Fremdpfade wie `/datenschutz/x` bleiben geschützt (Umleitung auf `/login`).
- **AC-4:** Given der Footer auf einer beliebigen Seite und die Registrierungsseite / When der Nutzer „Datenschutz" antippt / Then führt der Link nach `/datenschutz` im selben Tab; das Impressum im Footer bleibt unverändert extern.
- **AC-5:** Given die Seite im Browser (Handy 390 px und Desktop) / When sie gerendert wird / Then ist sie ohne waagerechtes Scrollen lesbar und Kontrast und Tippflächen entsprechen dem Footer-Standard (WCAG-AA, 44 px).
- **AC-6:** Given der Abschnitt „Rechte" / When er gelesen wird / Then nennt er das Löschen des Kontos unter „Konto" und verweist für Auskunft, Berichtigung und Datenkopie auf das Impressum (Link nach henemm.com).

- **AC-7:** Given der Abschnitt „Weitergabe" / When er gelesen wird / Then nennt er Resend, Telegram, seven.io (SMS und Premium-SMS), Open-Meteo, GeoSphere Austria, Deutschen Wetterdienst und Météo-France namentlich, und jeder dieser Hosts kommt im Host-Inventar des Codes vor.

## Test Plan

Unit (Node): Seite serverseitig rendern, beide Sprachen, Abschnittsliste, Abschnitt „Rechte" (AC-6: Löschen unter „Konto", Link zum Impressum),
Katalog-Parität; Auth-Hook: `/datenschutz` öffentlich, `/datenschutz/x` nicht;
Footer- und Register-Test auf neues Ziel umgestellt. Browser-Nachweis (AC-1,
AC-5) über CI-e2e bzw. `/e2e-verify` auf Staging, nie lokal auf dem MacBook.

## Definition of Done

Neue und angepasste Tests grün, CI mit allen sechs Prüfungen grün, Staging
zeigt `/datenschutz` ohne Anmeldung auf DE und EN, Deploy nach Produktion mit
Selbsttest, Beleg im Issue.
