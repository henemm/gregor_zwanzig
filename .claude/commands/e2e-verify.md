# E2E-Verifikation (Post-Push auf Staging)

Sichere Acceptance-Stage-Verifikation, dass der neue Code auf der **Staging**-Umgebung
tatsaechlich funktioniert. Sie ersetzt die fruehere lokale Prod-Verifikation
(Issue #339): kein Eingriff in den Live-Server, keine Mails an echte Nutzer.

## Wann ausfuehren

NACHDEM der PR gemergt ist (PR-Liefer-Workflow, PO-go 2026-08-05 — Direkt-Push
auf `main` ist abgeschafft) und VOR `deploy-gregor-prod.sh`.

**KEIN passives Warten!** Staging könnte bereits aktuell sein — sofort prüfen.
Der Poll-Loop in Schritt 1 läuft so lang wie nötig (0 bis 150 Sek), kein manuelles "5 Minuten warten".

Ablauf:
1. Branch pushen → PR mit grüner CI-Ampel mergen (`gh pr create --fill` … `gh pr merge --merge --delete-branch`)
2. Sofort `/e2e-verify` starten — Schritt 1 prüft Staging-Status und wartet aktiv
3. `deploy-gregor-prod.sh`

## Ziel-Umgebung

- **Basis-URL:** `https://staging.gregor20.henemm.com`
- **Override:** `GZ_SVELTE_BASE` bzw. `GZ_VALIDATION_URL` (z. B. fuer einen anderen
  Staging-Host). Niemals auf die Live-Produktions-URL umstellen.

## Schritt 1: Staging-Aktualität sicherstellen + Smoke

**Keine Ankündigung "ich warte X Minuten". Sofort ausführen:**

```bash
BASE="${GZ_SVELTE_BASE:-https://staging.gregor20.henemm.com}"
EXPECTED=$(git rev-parse HEAD)
# #3854: commit liefert /api/health nur mit X-GZ-Status-Token (Token aus .env).
GZ_STATUS_TOKEN="${GZ_STATUS_TOKEN:-$(grep -E '^GZ_STATUS_TOKEN=' .env 2>/dev/null | head -1 | cut -d= -f2- | tr -d "\"'")}"
STAGING=$(curl -s -H "X-GZ-Status-Token: $GZ_STATUS_TOKEN" "$BASE/api/health" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('commit','?'))" 2>/dev/null)
echo "Staging: ${STAGING:0:7} | Erwartet: ${EXPECTED:0:7}"
if [ "${STAGING:0:7}" != "${EXPECTED:0:7}" ]; then
  echo "→ Deploy triggern..."
  bash /home/hem/henemm-infra/scripts/auto-deploy-gregor-staging.sh
  for i in 1 2 3 4 5; do
    sleep 30
    STAGING=$(curl -s -H "X-GZ-Status-Token: $GZ_STATUS_TOKEN" "$BASE/api/health" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('commit','?'))" 2>/dev/null)
    echo "Versuch $i: ${STAGING:0:7}"
    [ "${STAGING:0:7}" = "${EXPECTED:0:7}" ] && break
  done
fi
echo "Staging-Status: ${STAGING:0:7}"
curl -s -o /dev/null -w "ROOT %{http_code}\n" "$BASE/"
curl -s -o /dev/null -w "HEALTH %{http_code}\n" "$BASE/api/health"
```

**STOP wenn:** ROOT nicht `200`/`302` oder HEALTH nicht `200` oder Staging-Commit nach 5 Versuchen falsch.

## Schritt 2: Scope bestimmen

Die zu pruefende Tiefe haengt vom Aenderungs-Scope ab (Logik aus `e2e_commit_gate.py::detect_scope`,
Issue #86):

- **frontend-only** → nur visuelle Pruefung auf Staging, KEIN Mailversand.
- **backend** / **full-stack** → Test-Trip auf Staging anlegen + Briefing
  ausschliesslich an diesen Test-Trip senden, danach IMAP-Pruefung.

```bash
python3 .claude/hooks/e2e_commit_gate.py <<< '{"tool_input":{"command":"git commit"}}' 2>&1 || true
```

(Der Aufruf gibt nur den erkannten Scope als Hinweis aus — er blockt nichts.)

## Schritt 3a: frontend-only — visuelle Pruefung

**Alternativ (empfohlen):** `staging-validator` Agent (Aufruf aus `/50-implement` bzw. `/70-deploy`) — loggt sich automatisch in Staging ein, prüft alle ACs aus der Spec via Playwright und schreibt `.claude/e2e_verified/<sha>.json` mit `verified_commit` (aktueller HEAD-SHA). Voraussetzung: aktiver Workflow mit genehmigter Spec mit AC-Format `**AC-N:** Given.../When.../Then...`.

Manuell (Fallback):

Playwright/Screenshot gegen Staging. Die Basis-URL kommt aus `GZ_SVELTE_BASE`:

```bash
GZ_SVELTE_BASE="${GZ_SVELTE_BASE:-https://staging.gregor20.henemm.com}" \
  uv run python3 .claude/hooks/e2e_browser_test.py browser --check "Feature" --url "/" --lang de
GZ_SVELTE_BASE="${GZ_SVELTE_BASE:-https://staging.gregor20.henemm.com}" \
  uv run python3 .claude/hooks/e2e_browser_test.py browser --check "<englischer Text>" --url "/" --lang en
# Sprachwechsel-Spec (F12) gegen Staging:
cd frontend && npx playwright test --config playwright.sprachwechsel.staging.config.ts
```

**Zweisprachig (Issue #2681):** `--lang` setzt den Cookie `gz_lang`; beide Sprachen
pruefen, je mit dem Text der jeweiligen Sprache.

Screenshot visuell pruefen: ist die Aenderung auf Staging sichtbar und korrekt?
KEINE Mail in diesem Scope.

## Schritt 3b: backend / full-stack — Test-Trip + Test-Mail

Trip- und Compare-Mail werden **wirklich ueber Staging zugestellt** und mit dem
pfadrichtigen Validator geprueft — ein Aufruf, ohne manuelle Zwischenschritte (#2774):

```bash
python3 .claude/tools/staging_mail_pruefen.py --typ trip      # Trip-Briefing
python3 .claude/tools/staging_mail_pruefen.py --typ compare   # Orts-Vergleich
python3 .claude/tools/staging_mail_pruefen.py --typ beide     # beides (mehrere Minuten)
# optional: --report-type morning|evening  --format full|compact  --timeout 300  --ohne-cleanup
```

Was das Werkzeug tut (Zugangsdaten aus `/home/hem/gregor_zwanzig_staging/.env`, nie im Klartext):

1. Legt einen **Wegwerf-Nutzer** mit der eindeutigen Plus-Adresse `gregor-test+<tag>@henemm.com`
   an und bestaetigt ihn ueber das Helfer-Konto (`GZ_AUTH_USER`/`GZ_AUTH_PASS`). Nie einen
   Produktiv-Trip, nie das Konto `default`, nie Daten bestehender Nutzer.
2. Trip (Name `GZM <tag>`) bzw. drei Orte + Compare-Preset (`schedule: manual`, Name mit Tag)
   anlegen und **nur dieses eine Objekt** per Einzelversand am Kern ausloesen:
   `POST http://127.0.0.1:8001/api/scheduler/trips/<id>/send?user_id=..&report_type=..` bzw.
   `.../compare-presets/<id>/send?user_id=..` — Aufrufe an Port 8001 brauchen seit #2142 den
   Header `X-GZ-Core-Auth` (Secret `GZ_CORE_SHARED_SECRET`), sonst HTTP 401. Zeitlimit 300 s.
3. Wartet, bis die Mail mit dem Tag im Betreff im Test-Postfach liegt, und laesst dann den
   **unveraenderten** Validator mit `--subject-contains <Tag-Betreff>` auf genau diese Mail los.
4. Raeumt im `finally` auf (Preset, Orte, Trip, Nutzer); scheitert das, nennt es die Nutzer-Kennung.

**Warum nicht `gregor-test@henemm.com` als Empfaenger:** Diese Adresse taugt **nicht** als
Empfaenger eines Test-Trips — Go lehnt sie als `email_taken` ab. Die Plus-Adresse landet im
selben Postfach; die Validatoren lesen das ganze Postfach, eindeutig wird die Mail erst ueber
`--subject-contains` mit dem Lauf-Tag (ohne Filter kann eine fremde Mail geprueft werden).

Zuordnung Validator zu Mail-Typ (falscher Validator auf einen Pfad ist strukturell nie
bestehbar — `docs/reference/mail_validators.md`):

| Pfad | `X-GZ-Mail-Type` | Validator |
|---|---|---|
| Trip (`full`/`compact`) | `trip-briefing` | `briefing_mail_validator.py --mail-type trip-briefing --subject-contains <Tag-Betreff>` |
| Orts-Vergleich | `compare` | `email_spec_validator.py --mail-type compare --subject-contains <Tag-Betreff>` |

Exit-Codes:
- **Exit 0** — alle gewaehlten Pfade zugestellt und Validator Exit 0.
- **Exit 1** — Mail nicht zugestellt, Versand abgelehnt (`smtp_not_configured`, `send_failed`)
  oder Validator-Befund. Ein abgelehnter Versand gilt nie als Erfolg.
- **Exit 2** — Umgebungs-/Aufruffehler: Zugangsdaten oder Core-Secret fehlen, Kern HTTP 401,
  Registrierung abgelehnt (z. B. 429, 5 Versuche/IP/Stunde, #117), Aufraeumen gescheitert.

`compact`: `--format compact` setzt `report_config.email_format` des Test-Trips; beim Orts-Vergleich
(`--typ compare`) setzt es `display_config.email_format` des Presets und schaltet `--konfig` fuer
diesen Pfad automatisch ein, sodass der Orts-Validator das Format gegen das Soll prueft
(ausfuehrliche Mail bei Soll compact = Exit 1, #3354). Belegt ist das
nur lokal gegen das Ersatz-Staging der Kerntests (Trip-Body traegt `compact`); ob Staging daraus
wirklich eine compact-Mail macht, ist live noch nicht nachgewiesen — dafuer zaehlt allein der
Validator-Befund (`X-GZ-Format`).

**Grenze „Ausblick ohne Winddaten“:** Das Szenario aus #1670 AC-5 (Wind-Zelle „–“ statt „0“
bei fehlenden Winddaten) ist auf Staging **nicht herstellbar** — die echten Provider liefern
Wind, der Seed-Endpoint setzt keine Wetterdaten. Der Fall ist per **lokalem** Render-Test
belegt (abgedeckt in #1670). Es gibt dafuer keinen Eingriff in Wetterdaten und keine
Ersatzkonstruktion.

**STOP wenn:** das Werkzeug nicht Exit 0 meldet.

**Zweisprachig (Issue #2681, Pflicht):** Schritt 3b laeuft **zweimal** — einmal mit dem
Standard-Testnutzer (`de`, Basispostfach `gregor-test@henemm.com`) und einmal mit dem
Staging-Nutzer `en` (Anmeldung mit `GZ_E2E_EN_USER`/`GZ_E2E_EN_PASS`, Empfaenger die
Subadresse `gregor-test+en@henemm.com`). Anlegen/Absichern des Nutzers `en`:
`python3 scripts/staging_e2e_user_en.py` (Runbook `docs/runbooks/staging_e2e_nutzer_en.md`).

Trip- und Compare-Mail auf Englisch (#2830) — derselbe Werkzeug-Aufruf mit `--lang en`:

```bash
python3 .claude/tools/staging_mail_pruefen.py --typ beide --lang en   # Trip + Compare, Nutzer en
```

Mit `--lang en` meldet das Werkzeug den festen Nutzer `en` an (keine Registrierung, kein
Helfer-Konto; Pflicht: `GZ_E2E_EN_USER`/`GZ_E2E_EN_PASS`, sonst Exit 2 ohne Netzzugriff) und
prueft mit `--lang en --to-contains "+en@"`. Der Nutzer `en` wird dabei nie geloescht, nur die
selbst angelegten Objekte (Tag im Namen); bleiben welche uebrig, nennt es deren Kennungen
(Exit != 0). `staging_gate.py --write-verdict` verlangt `--langs de,en`, deshalb ist je Sprache
ein eigener Aufruf noetig (ohne `--lang` = `de`, einmal mit `--lang en`; `--lang de,en` wird
abgelehnt).

Fuer Trip- und Compare-Mail ist das Werkzeug oben (`staging_mail_pruefen.py`, ohne und mit
`--lang en`) der **Hauptweg**; es ruft den Validator selbst mit dem Tag-Betreff auf. Die
direkten Validator-Aufrufe fuer Trip/Compare sind nur ein **Nebenweg zur Fehlersuche** (z. B.
nach `--ohne-cleanup`) und immer mit dem Tag-Betreff des Laufs, sonst greift der Validator
die neueste Mail im geteilten Postfach:

```bash
uv run python3 .claude/hooks/briefing_mail_validator.py --lang de --mail-type trip-briefing --subject-contains "<Tag-Betreff>"
uv run python3 .claude/hooks/briefing_mail_validator.py --lang en --to-contains "+en@" --mail-type trip-briefing --subject-contains "<Tag-Betreff>"
uv run python3 .claude/hooks/email_spec_validator.py --lang de --mail-type compare --subject-contains "<Tag-Betreff>"
uv run python3 .claude/hooks/email_spec_validator.py --lang en --to-contains "+en@" --mail-type compare --subject-contains "<Tag-Betreff>"
```

Diese Tag-Betreff-Mails stammen aus einem echten Staging-Trip und haben kein festes Soll;
`--windrichtung` gehoert deshalb nicht an diese Aufrufe, sondern in den Abschnitt
„Windrichtungs-Faerbung“ unten.

Die Alarm-Pfade laufen nicht ueber das Werkzeug; hier ist der direkte Aufruf der regulaere Weg:

```bash
# Alarm-Pfade (official-alert, radar-alert) je Sprache, Soll aus tests/fixtures/alarm_soll/ (#3628).
# Das Skript gibt je Mail den fertigen Pruefaufruf aus (Zeile "Pruefaufruf: ..."), z. B.:
uv run python3 scripts/send_gate_test_mails.py --lang en --only official   # bzw. official-compare
uv run python3 .claude/hooks/official_alert_mail_validator.py --konfig tests/fixtures/alarm_soll/trip.json --kontext trip --subject-contains "[<Trip-Name der Fixture>]" --lang en --max-age-minutes 30 --to-contains "+en@"
uv run python3 scripts/send_gate_test_mails.py --lang en --only radar      # bzw. radar-compare
uv run python3 .claude/hooks/radar_alert_mail_validator.py --konfig tests/fixtures/alarm_soll/trip.json --kontext trip --subject-contains "[<Trip-Name der Fixture>]" --lang en --max-age-minutes 30 --to-contains "+en@"
```

Bei den Alarm-Pfaden ist `--subject-contains` die Betreff-Klammer mit dem Trip-, Vergleichs-
bzw. Ortsnamen der Fixture (#3628); die Frische sichert `--max-age-minutes`. Nur ein Lauf
mit `--konfig` schreibt `einstellung_geprueft: true` und zaehlt fuer das Renderer-Gate.
Bei den anderen Pfaden ist `<token>` der Wert aus der Zeile `Token fuer diesen Lauf: …` von
`send_gate_test_mails.py` (#2813). Ohne `--subject-contains` nimmt der Validator die neueste
Mail des Typs im geteilten Postfach, das kann eine fremde oder aeltere sein. Findet er keine
passende Mail: Exit 2.
Aus einem Worktree bricht `send_gate_test_mails.py --lang en` vor dem Versand mit Exit 3 ab.

**`send_gate_test_mails.py` NUR aus dem Staging-Checkout starten**
(`cd /home/hem/gregor_zwanzig_staging && uv run python3 scripts/send_gate_test_mails.py …`): In einem
Worktree stellt die Herkunftssperre (#1476) den Empfaenger auf `gregor-test@henemm.com` um, die
Subadresse `+en@` geht verloren und `--to-contains "+en@"` findet nie eine Mail (Befund #2681).
Briefing-Validator bei Alarm-/Vergleichsmails mit `--mail-type trip-briefing` aufrufen, sonst
nimmt er die juengste Mail irgendeines Typs. Der Telegram-Live-Test (Schritt 3c) laeuft ebenfalls
aus dem Staging-Checkout, mit `-m live` und den Werten aus dessen `.env`.

### Windrichtungs-Faerbung (#3232, Pflicht, DE und EN)

Das Soll fuer die Faerbung der Windrichtung (#3228) druckt nur `send_gate_test_mails.py`, als
Zeile `Soll Windrichtung: …`, fuer die Gate-Mails `[GATE1233 <token>] Etappe 1 Morgen-Briefing`
und `[GATE1233 <token>] Orts-Vergleich`. Regulaerer Weg je Sprache (aus dem Staging-Checkout,
siehe oben): Mail senden, dann den Validator mit dem `<token>` der Zeile
`Token fuer diesen Lauf: …` und dem JSON der Zeile `Soll Windrichtung: …` aufrufen
(`--lang en` an die Subadresse `+en@`, wie bei den Alarm-Pfaden):

```bash
uv run python3 scripts/send_gate_test_mails.py --only briefing
uv run python3 .claude/hooks/briefing_mail_validator.py --lang de --mail-type trip-briefing --subject-contains <token> --windrichtung '<Soll Windrichtung Briefing>'
uv run python3 scripts/send_gate_test_mails.py --lang en --only briefing
uv run python3 .claude/hooks/briefing_mail_validator.py --lang en --to-contains "+en@" --mail-type trip-briefing --subject-contains <token> --windrichtung '<Soll Windrichtung Briefing>'
uv run python3 scripts/send_gate_test_mails.py --only compare
uv run python3 .claude/hooks/email_spec_validator.py --lang de --mail-type compare --subject-contains <token> --windrichtung '<Soll Windrichtung Vergleich>'
uv run python3 scripts/send_gate_test_mails.py --lang en --only compare
uv run python3 .claude/hooks/email_spec_validator.py --lang en --to-contains "+en@" --mail-type compare --subject-contains <token> --windrichtung '<Soll Windrichtung Vergleich>'
```

Erwartung: je Aufruf Exit 0. `<Soll Windrichtung …>` ist das JSON aus der Ausgabe des
Sendeskripts (Briefing: `wind_zellen`, Vergleich: `orte`); es steht ausdruecklich im
Sendeskript und wird vom Validator nicht nachgerechnet. Ungueltiges JSON endet mit Exit 2
(`FEHLER: --windrichtung ungueltig: …`); ohne den Schalter bleibt die Pruefung wie bisher
(andere Mailpfade, alte Gate-Mails).

Der Kopf `X-GZ-Lang` ist Pflicht: fehlt er, endet jeder Validator mit Exit 1. Die Auswahl
nimmt nur Mails der gewaehlten Sprache **und** ihres Empfaengers (`de`: To ohne `+en@`,
`en`: To mit `+en@`); eine Mail des anderen Nutzers erfuellt den Lauf nie.
Der Staging-Mailweg fuer Trip und Compare ist mit `staging_mail_pruefen.py` geloest (#2774, `en`: #2830).

### Abweichungs-Alarm (#3626, Pflicht bei Aenderungen am Abweichungs-Alarm, DE und EN)

**Hauptweg: Staging-Werkzeug.** Es legt einen Wegwerf-Nutzer an (`en`: fester Nutzer `en`,
nie geloescht), legt Trip bzw. Orts-Vergleich an, loest den Test-Alarm ueber die Go-API mit der
Sitzung dieses Nutzers aus (`POST /api/briefings/{id}/test-alert?kind=route|vergleich`, nie am
Kern vorbei), wartet auf die Mail `X-GZ-Mail-Type: deviation-alert` mit dem Marker `GZM <tag>` im
Betreff und prueft sie mit `deviation_alert_mail_validator.py` gegen das frisch gelesene,
gespeicherte Objekt (`--konfig`, `--kontext trip|vergleich`). Aufraeumen immer im `finally`.

```bash
python3 .claude/tools/staging_mail_pruefen.py --typ deviation
python3 .claude/tools/staging_mail_pruefen.py --typ deviation --lang en
```

`--typ deviation-trip` bzw. `--typ deviation-compare` fahren nur einen der beiden Pfade.
Exit 0 = beide Pruefer-Laeufe „E2E bestanden“; Exit 1 = Pruefer-Befund, keine Mail in der
Wartezeit oder Versand abgelehnt (Antwort ohne `email` in `sent_channels`, etwa
`keine_alarm_kanaele` oder Mengenbremse der Go-Route); Exit 2 = Aufruf-/Umgebungsfehler
(Zugangsdaten, Registrierung, Aufraeumen). Ein frischer Wegwerf-Nutzer je Lauf trifft die
Mengenbremse nicht; wiederholte Laeufe mit dem Nutzer `en` koennen sie treffen.

**Gate-Weg (synthetisch, aus dem Staging-Checkout):** feste Soll-Einstellung aus
`tests/fixtures/deviation_gate/trip.json` und `vergleich.json` (Ampel) sowie
`trip_schwelle.json` und `vergleich_schwelle.json` (Schwelle, #3692), Versand ueber den echten
Alarmpfad an das Test-Postfach, vier Mails in dieser Reihenfolge. Das Skript druckt
`Token fuer diesen Lauf: …` und je Fall den fertigen Pruefaufruf
(`--konfig <fixture> --kontext … --subject-contains <fallgenauer Filter> --lang …`).
**Den gedruckten Aufruf verwenden:** alle vier Mails tragen denselben Token, der Pruefer nimmt
die neueste passende Mail; das bloße Token trifft daher immer nur die letzte (Vergleich-Schwelle)
und die Trip-Aufrufe scheitern scheinbar (#3708). Fallgenaue Filter:

```bash
uv run python3 scripts/send_gate_test_mails.py --only deviation
uv run python3 .claude/hooks/deviation_alert_mail_validator.py --konfig tests/fixtures/deviation_gate/trip.json --kontext trip --subject-contains '[GATE3626 <token>]' --lang de
uv run python3 .claude/hooks/deviation_alert_mail_validator.py --konfig tests/fixtures/deviation_gate/vergleich.json --kontext vergleich --subject-contains 'GATE3626 <token> Ort' --lang de
uv run python3 .claude/hooks/deviation_alert_mail_validator.py --konfig tests/fixtures/deviation_gate/trip_schwelle.json --kontext trip --subject-contains '[GATE3692 <token>]' --lang de
uv run python3 .claude/hooks/deviation_alert_mail_validator.py --konfig tests/fixtures/deviation_gate/vergleich_schwelle.json --kontext vergleich --subject-contains 'GATE3692 <token> Ort' --lang de
```

`--lang en` geht nur aus dem Staging-Checkout (sonst Exit 3, Herkunftssperre #2813); dann
zusaetzlich `--to-contains "+en@"`. Der Pruefer endet mit Exit 0 (bestanden), Exit 1
(Verletzung oder keine Abweichungs-Alarm-Mail) oder Exit 2 (ungueltiger Aufruf, fremder
Absender, zu alte Mail). Im Standardlauf ohne `--only` sendet das Skript keinen Abweichungs-Alarm.

### Rezept: Befehl per echtem Mail-Eingang auf Staging

Fuer Aenderungen an E-Mail-Befehlen (`status`, `heute`, Ruhetag, Startdatum;
`trip_command_processor.py`, `inbound_email_reader.py`) prueft dieses Werkzeug den
ECHTEN Zustellweg. Testmails ueber die angemeldete Einlieferung (Port 587) tragen nie den
Absender-Echtheitsvermerk und werden vom Eingang zu Recht verworfen (#2143). Das Werkzeug
liefert deshalb anonym ueber Port 25 ein (der eigene Server ist fuer `henemm.com`
sendeberechtigt), legt einen Wegwerf-Nutzer `gregor-test+<tag>@henemm.com` samt Trips an,
stoesst den Poll ueber den Kern (Port 8001, `X-GZ-Core-Auth`) an und liest die Antwortmail
per IMAP (nur `BODY.PEEK`, nur eigene Plus-Adresse). Im `finally` wird alles geloescht.
Voraussetzung: ein bestaetigtes Helfer-Konto (`GZ_AUTH_USER`/`GZ_AUTH_PASS` in
`/home/hem/gregor_zwanzig_staging/.env`) holt das Bestaetigungs-Token des neuen Nutzers
(Henne-Ei, #2271); es wird nie veraendert oder geloescht. Fehlen die Werte: Exit 2 vor jeder Registrierung.

```bash
python3 .claude/tools/staging_befehl_pruefen.py --szenario status        # eine status-Mail (Trip B)
python3 .claude/tools/staging_befehl_pruefen.py --szenario heute         # status + heute (Trip A)
python3 .claude/tools/staging_befehl_pruefen.py --szenario verschiebung  # Ruhetag + Startdatum (D, D2)
python3 .claude/tools/staging_befehl_pruefen.py --szenario alle          # A, B, C, D, D2
```

- **Exit 0:** alle gewaehlten Szenarien bestanden (je Szenario eine `PASS`-Zeile).
- **Exit 1:** Antwort ausgeblieben (Mail vermutlich verworfen) oder Inhalt falsch.
- **Exit 2:** Aufruf-/Umgebungsfehler (Relay-Sperre, fehlende Zugangsdaten, Registrierung
  abgelehnt oder 429 — 5 Versuche pro IP und Stunde, Lauf nahe Mitternacht Ortszeit).
- **Erfolg = Antwortmail, nicht count:** Hat der Cron die Mail schon verarbeitet, meldet der
  Poll `count=0`, obwohl alles funktioniert. `count` ist nur Diagnose; eine ausbleibende
  Antwortmail ist immer ein Fehler (der Eingang markiert verworfene Mails still als gelesen).
- Scheitert das Aufraeumen, steht die Kennung des uebrig gebliebenen Nutzers in der Ausgabe.
- **Kurzkanaele (#3571):** Trip-SMS und Trip-Premium-SMS prueft
  `python3 .claude/tools/staging_kanal_pruefen.py --kanal beide --lang de` (und `--lang en`)
  gegen die gespeicherte Konfiguration: Wegwerf-Nutzer, "Test schicken" je Kanal,
  Staging-Mitschrift lesen, `kanal_validator.py` (Exit 0/1/2, Details
  `docs/reference/mail_validators.md`).
- **Orte-SMS und Orte-Premium-SMS (#3572):** dasselbe Werkzeug, Standard `--kontext beide`
  (ein Wegwerf-Nutzer, Trip plus Orts-Vergleiche mit 3 und 8 Orten, `kind=vergleich`);
  nicht vorgekommene Warn-Regeln stehen als "nicht vorgekommen" in der Ausgabe, nie als
  bestanden.
- **Telegram Trip (#3573):** `python3 .claude/tools/staging_kanal_pruefen.py --kanal telegram --lang de`
  (und `--lang en`, optional `--stil kurzform`; `--kanal alle` = SMS, Premium-SMS und Telegram)
  verbindet den Wegwerf-Nutzer mit einer erfundenen Chat-ID, loest "Test schicken" mit
  `channel=telegram` aus und prueft alle Mitschrift-Bubbles des Nutzers mit
  `kanal_validator.py --kanal telegram`. Live-Lauf gegen Staging: offen (Server), bis ein
  Lauf mit Exit 0 fuer DE und EN dokumentiert ist.
- **Telegram Orte (#3574):** `python3 .claude/tools/staging_kanal_pruefen.py --kanal telegram --kontext orte --lang de`
  (und `--lang en`; `--kanal alle` = SMS, Premium-SMS und Telegram; nur Stil `rich`): derselbe
  Orte-Lauf wie #3572 (Orts-Vergleiche mit 3 und 8 Orten) verbindet Telegram, loest "Test schicken"
  mit `kind=vergleich&channel=telegram` aus und prueft die juengste Mitschrift-Nachricht des Nutzers
  mit `kanal_validator.py --kanal telegram --kontext orte` (gleichwertig `--kontext vergleich`),
  gespeichertem Preset, Ortsnamen (`--orte`) und Konto-Sprache. Live-Lauf gegen Staging:
  offen (Server), bis ein Lauf mit Exit 0 fuer DE und EN dokumentiert ist; bis dahin bleibt
  der Handy-Nachtest nach dem Prod-Deploy Pflicht.

## Schritt 3c: Telegram-Scope — funktionaler Live-Test

Wenn der Change den Telegram-Pfad berührt (geänderte Dateien mit `telegram` /
`inbound_telegram` / `trip_command_processor` im Pfad, dazu `src/i18n/`), läuft der
funktionale Live-Test mit genau einem Aufruf (#2541), sobald der Staging-Checkout
auf dem zu prüfenden Commit steht:

```bash
python3 .claude/tools/staging_telegram_live.py
```

Das Werkzeug liest die Zugangsdaten selbst aus der Staging-`.env` (der Agent braucht
und liest sie nicht), startet beide Live-Dateien mit `-m live` und `GZ_TELEGRAM_LIVE=1`
im Staging-Checkout und gibt nur Testnamen, Zähler und Fehlerklasse aus.

- **Exit 0:** alle Soll-Live-Tests PASSED, nichts übersprungen, zweiter Test-Nutzer
  unverändert. Der Nachweis `.claude/e2e_telegram_live/<staging-HEAD>.json` liegt vor.
- **Exit 1:** Befund (0 Tests bzw. pytest meldet `0 selected`, etwa weil `-m live` fehlt
  (#2813), SKIPPED, Failure, Teardown-Error des Wächters #2226,
  fehlender Soll-Test oder veränderte Daten des zweiten Test-Nutzers). Kein Nachweis.
- **Exit 2:** Umgebungsfehler (Checkout, `uv` oder `.env` fehlt, pytest startet nicht).
  Kein Nachweis. Meldet es „anderer Telegram-Live-Lauf aktiv" (#3647), läuft schon ein
  Nachweis auf demselben Staging-Checkout: warten, bis er endet, dann erneut starten.

Ein SKIPPED Telegram-Live-Test zählt **nicht** als grün. Das
`staging_gate.py --write-verdict`-Gate erzwingt das: berührt der committete Scope
(HEAD~1..HEAD) Telegram und fehlt ein gültiger Nachweis für genau diesen Commit,
verweigert es das Verdict (Exit ≠ 0). Eine Chat-ID im Environment ersetzt den
Nachweis nicht (#686 AC-5, #2541).

## Schritt 3d: Warnquellen-Scope — Live-Probe der Zonenabdeckung (#3852)

Wenn der Change `src/services/official_alerts/` berührt, prüft die Live-Probe auf dem Server,
ob jede Warnzelle des aktuellen Gesamtfeeds in der eingecheckten Zonenkarte steht. Abgerufen
werden nur Warnquellen, deren Host auf Staging erreichbar ist (`egress_guard.INVENTORY` =
`TEST_ACCESS`, heute nur DWD `opendata.dwd.de`); die Probe schreibt nichts ins Warn-Journal.

```bash
uv run python3 .claude/tools/warnquellen_probe.py
```

- **Exit 0:** keine unbekannte Zelle — Nutzernachweis, als Finding aufnehmen.
- **Exit 1:** unbekannte Zelle(n), die Ausgabe nennt sie. Zonen-Drift wie #3848: Zonenkarte
  bzw. Ausnahmen in der Quelle nachziehen, kein Nachweis.
- **Exit 2:** Netz-/Abruffehler — Zonenprüfung nicht erbracht. Erneut versuchen; bleibt es
  dabei, im Finding vermerken (der Prod-Wächter `check-gregor20.sh` 2d bleibt der Schutz).

`--write-verdict` führt dieselbe Probe selbst aus (Untergate `_warnquellen_probe_gate`): ein
Befund verweigert das Verdict, ein Abruffehler warnt nur laut. Das gilt auch beim Aufruf mit dem
System-`python3`: fehlen dort die Projekt-Pakete, startet das Gate die Probe mit dem
Projekt-Interpreter (`uv run` bzw. `.venv/bin/python`). Notausgang nur im echten
Notfall: `GZ_SKIP_WARNQUELLEN_PROBE=1` (exakt `1`, laut als ungeprüft geloggt). Details:
`docs/reference/gates_und_ratschen.md`, Abschnitt „Warnquellen-Probe-Gate".

## Schritt 4: Test-Trip aufraeumen

Den auf Staging angelegten Test-Trip wieder loeschen, damit Staging sauber bleibt.

## Schritt 5: Nachweis schreiben

NUR wenn alle relevanten Schritte erfolgreich waren — als Nachweis fuer den
Pre-Prod-Schritt. Die Datei MUSS die Felder `verified_commit`, `staging_verdict` und strukturierte `findings` enthalten (Issue #521):

Die Attestation wird **commit-getaggt** unter `.claude/e2e_verified/<HEAD>.json`
abgelegt (Issue #662) — so überschreiben parallele Sessions sich nicht mehr. Den
Pfad löst `staging_gate.py` selbst aus dem aktuellen HEAD ab; kein dupliziertes
Pfad-Wissen mehr.

```bash
# Findings als JSON-Array vorbereiten (was auf Staging geprüft wurde). #2961: in ein
# eigenes, nur für dich lesbares Verzeichnis (mktemp -d), nie ein fester /tmp-Pfad;
# den ganzen Block in EINEM Bash-Aufruf ausführen (sonst ist D im nächsten Aufruf leer).
D=$(mktemp -d)
cat > "$D/e2e_findings.json" <<'EOF'
[
  {"ac": "AC-1", "status": "PASS", "url": "/", "evidence": "HIER BESCHREIBEN WAS GEPRÜFT WURDE"}
]
EOF

# Attestation commit-getaggt schreiben (.claude/e2e_verified/<HEAD>.json):
python3 .claude/hooks/staging_gate.py \
  --write-verdict "VERIFIED: <kurze Begründung>" \
  --findings-json "$D/e2e_findings.json" \
  --langs de,en
rm -rf "$D"
```

**`--langs de,en` ist Pflicht (Issue #2681)** ausser bei Scope `docs-only`: ohne beide
Sprachen verweigert `--write-verdict` das Artefakt (Exit 1), und `--check` (Deploy-Gate)
blockt jeden Nachweis ohne `"langs": ["de","en"]`.

⚠️ **Die Findings-Datei muss eine JSON-LISTE sein, jedes Element ein Objekt** — die
äußeren eckigen Klammern oben sind Pflicht, nicht Verzierung. Seit #1689 weist
`--write-verdict` jede andere Form **hart** ab: Exit ≠ 0, kein Artefakt, und die
Meldung nennt den vorgefundenen Typ (`gefunden: dict statt list`) bzw. Index und Typ
des ersten unbrauchbaren Elements. Abhilfe: Datei korrigieren, Aufruf wiederholen.
Ebenso hart (#2773): fehlt die mit `--findings-json` genannte Datei oder fehlt
`--findings-json` ganz, entsteht kein Artefakt (Exit ≠ 0) — ein Nachweis ohne Belege
ist keiner. Die Findings-Datei also **vor** dem Aufruf schreiben.

**Exit ≠ 0 heißt also zweierlei** — entweder das Verdict war BROKEN, oder die
Findings-Datei hatte die falsche Form. Die Meldung lesen, bevor man auf BROKEN
schließt. Vor #1689 lief der zweite Fall **still** durch: Wer ein JSON-Objekt statt
einer Liste übergab, dessen Schlüssel landeten als nackte Zeichenketten im Nachweis
(Exit 0, keine Meldung), und der Pflicht-Selftest stürzte Stunden später daran ab —
zweimal am 2026-08-10 (#1653, #1677).

**Veröffentlichung (#3289, ADR-0129):** `--write-verdict` hängt den Nachweis danach als
Git-Note `refs/notes/e2e-verified` an den Commit und pusht sie nach `origin`; daran erkennt
der Server-Timer, dass er Prod ausliefern darf. Scheitert die Veröffentlichung, endet der
Befehl mit Exit ≠ 0 („Nachweis … NICHT veröffentlicht“) — dann gilt der Nachweis als nicht
erbracht: Ursache (Netz, Push-Recht) beheben und den Befehl wiederholen.

## Außerhalb des Servers (iMac, Cloud)

Die Staging-Werkzeuge brauchen Server-Ressourcen (Staging-`.env`, Kern auf
`127.0.0.1:8001`, Staging-Checkout, Test-Postfach). Außerhalb des Servers laufen die
Abnahmeschritte deshalb ausschließlich über den festen Prüfzugang `ssh henemm-pruefen`
(henemm-infra#487, Befehlsformen: `henemm-infra/docs/imac-pruefzugang.md`). Der Server
nimmt darüber nur eine feste Liste von Prüfbefehlen an; sie arbeiten im Staging-Checkout
`~/gregor_zwanzig_staging`, der nach dem Staging-Deploy auf genau dem zu prüfenden Commit
steht. Freie `ssh henemm '…'`-Befehle sind in der Abnahme nicht vorgesehen: jeder braucht
ein Okay des PO, und der Nachweis-Schritt wird vom Zustandsdatei-Schutz gesperrt
(#3402, #3415).

### Schritt → Prüfbefehl

**Schritt 1 (Staging-Aktualität):** Commit des Staging-Checkouts mit dem eigenen
Ziel-Commit vergleichen. Steht Staging nicht darauf, den Deploy anstoßen und danach erneut
`rev` prüfen. Der Smoke läuft weiter per `curl` gegen `https://staging.gregor20.henemm.com`
wie in Schritt 1.

```bash
ssh henemm-pruefen rev gregor-staging
ssh henemm-pruefen staging-deploy
ssh henemm-pruefen rev gregor-staging
```

**Schritt 3a (Playwright gegen Staging):** eingecheckte Abnahme-Config und -Spec aus
`frontend/` des Staging-Checkouts, je Sprache ein Lauf (`abnahme` steht für den Namen
der eigenen Abnahme-Dateien).

```bash
ssh henemm-pruefen spec-run playwright.abnahme.staging.config.ts e2e/abnahme.staging.spec.ts
ssh henemm-pruefen spec-run playwright.abnahme.staging.config.ts e2e/abnahme.staging.spec.ts --lang en
```

Prüfkonto-Specs (`hub-test-alarm`, `hub-send-menue`, `elementliste-abgleich`, `wsw-abnahme-3037`)
laufen über `spec-run` ohne `ELEMENTLISTE_*`-Variablen: sie wählen Prüfkonto und Seed-IDs selbst
(`frontend/e2e/pruefkontoZugang.ts`, auch bei `--lang en`). Der Seed muss dafür einmalig auf dem
Server gelaufen sein (Runbook `docs/runbooks/staging_pruefkonto_seed.md`), sonst bricht der Lauf mit Hinweis ab.

**Schritt 3b (Mail):** Reihenfolge fest `<typ> [de|en] [morning|evening]`, mit `<typ>` =
`trip`, `compare` oder `beide`. Den Report-Typ `morning|evening` nimmt der Prüfzugang nur
nach einer Sprache an (`mail-pruefen trip evening` wird abgelehnt, richtig ist
`mail-pruefen trip de evening`).

```bash
ssh henemm-pruefen mail-pruefen beide
ssh henemm-pruefen mail-pruefen trip en evening
```

Abweichungs-Alarme: `<typ>` = `deviation`, `deviation-trip` oder `deviation-compare`, Sprache nur als
`--lang de|en`, keine Positionsargumente und kein Report-Typ. `deviation` prüft beide Arten
nacheinander. Ein Lauf darf bis zu 1900 s dauern: im Hintergrund starten, nicht abbrechen.

```bash
ssh henemm-pruefen mail-pruefen deviation
ssh henemm-pruefen mail-pruefen deviation-trip --lang en
```

**Schritt 3c (Telegram-Live):** ohne Argumente; verschickt echte Testnachrichten über den
Staging-Zugang, nie über Produktion. Exit 0 legt den Nachweis für den Staging-Stand an, den
`write-verdict` liest. Laufzeitgrenze 1900 s.

```bash
ssh henemm-pruefen telegram-live
```

**Schritt 5 (Nachweis):** die Findings-Datei (JSON-Array, höchstens 1 MB) lokal anlegen,
z. B. im Sitzungs-Scratchpad, und als Eingabe übergeben. Verdict-Wort und Begründung sind
getrennte Argumente, die Begründung ist ein Argument mit höchstens 500 Zeichen; optional
`--scope frontend-only|backend|full-stack|docs-only`. Der Prüfzugang ruft dort
`staging_gate.py --write-verdict` auf, der den Nachweis schreibt und die Git-Note
veröffentlicht.

```bash
ssh henemm-pruefen "write-verdict VERIFIED 'AC-1 bis AC-3 auf Staging gemessen' --langs de,en" < findings.json
```

Der Ablageort der Nachweis-Datei ist egal: maßgeblich ist die veröffentlichte Git-Note
`e2e-verified` auf `origin`, die der Prod-Server vor seinem Gate holt. Kontrolle von der
Sitzung aus:

```bash
git fetch origin '+refs/notes/e2e-verified:refs/notes/e2e-verified'
git notes --ref e2e-verified show <ziel-sha>
```

### Abnahme-Dateien einchecken

`spec-run` führt nur Dateien aus, die im Staging-Checkout git-verfolgt und unverändert
sind. Eine eigene Abnahme-Config (`frontend/playwright.*.staging.config.ts`) und
Abnahme-Spec (`frontend/e2e/*.spec.ts`) deshalb im selben PR wie die Änderung einchecken;
nach Merge und Staging-Deploy liegen sie im Checkout. Ad-hoc-Dateien in `/tmp` oder im
Staging-Checkout gehen nicht, und `frontend/` im Staging-Checkout muss sauber sein (keine
geänderten oder untracked Dateien). `spec-run` reicht keine Umgebungsvariablen durch
(z. B. `ABNAHME_KONTEXTE`), einzige Zusatzoption ist `--lang en`; die Spec muss mit ihren
Standardwerten laufen.

### Grenzen

Nicht über den Prüfzugang gehen: Befehl per Mail-Eingang (`staging_befehl_pruefen.py`),
Premium-SMS-Empfang, Staging-API-Seeds,
`e2e_browser_test.py` und die Zusatzflags von `mail-pruefen` (`--format`, `--timeout`,
`--ohne-cleanup`). Diese Schritte macht eine Server-Sitzung. Cloud-Sitzungen haben
keinen Prüfzugang (der Schlüssel ist an den iMac gebunden); dort übernimmt eine Server-
oder iMac-Sitzung die Abnahme.

Die Sitzung misst weiterhin selbst („wer attestiert, misst selbst“): sie startet die
Prüfbefehle per `ssh henemm-pruefen` und liest deren Ergebnis; keine Test-Postfach-
Zugangsdaten auf dem eigenen Rechner. Danach weiter mit `/70-deploy` (Abschnitt
„außerhalb des Servers“).

## VERBOTEN

- Den lokalen Produktiv-API-Port (8090) beenden oder beschiessen.
- Die Go-API lokal als eigenen Prozess hochfahren, um gegen `localhost` zu testen.
- Einen Sammel-Versand ueber alle aktiven Touren ausloesen — nur der eine Test-Trip
  darf eine Mail erhalten, Empfaenger ausschliesslich das Test-Postfach `gregor-test@henemm.com`
  (beim Mailweg ueber die Plus-Adresse `gregor-test+<tag>@henemm.com` des Wegwerf-Nutzers, weil
  die nackte Adresse als Trip-Empfaenger an `email_taken` scheitert).
- IMAP gegen ein Gmail-Postfach pruefen — Stalwart (`mail.henemm.com`) ist die Quelle.
- In einen laufenden Systemd-Prozess von Live oder Staging eingreifen
  (stoppen/starten/neu starten).
- Produktiv-Trips fuer den Test verwenden.
- Den Nachweis schreiben, ohne die relevanten Schritte tatsaechlich durchlaufen zu haben.
