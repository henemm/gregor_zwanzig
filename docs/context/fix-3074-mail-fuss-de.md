# Context: fix-3074-mail-fuss-de (Issue #3074)

## Request Summary
Nebenbefund aus #3047: In deutschen Mails stehen englische Nutzertexte.
- Trip-Mail Klartext (Voll- und Kurzformat): Fußzeile `Generated: …` und `Data: …`.
- „Risk“-Legende im HTML: Vergleichs-Mail (`compare_html.py:1739`, Literal `Risk`) und Trip-HTML-Mail (`html.py:~1541`, Literal `RISK`).
- Der dritte Teil des Issues („ORT“ in EN-Orte-Mail) ist durch #2923 (PR #3507, live a2c29bec5) bereits behoben → kein Scope mehr.

ADR-0104: Nutzertexte nur über den Katalog. Golden-Dateien einzeln freigeben (nicht pauschal neu einfrieren, vgl. #3047 AC-11/AC-17).

## Related Files
| Datei | Stelle | Inhalt |
|---|---|---|
| `src/output/renderers/email/plain.py` | 423, 425 | `Generated:` / `Data:` Fuß der Voll-Klartextmail |
| `src/output/renderers/email/compact.py` | 170, 318, 320 | `Generated:` (Guard + Normalfall), `Data:`; Body muss ASCII bleiben (`_ascii`) |
| `src/output/renderers/email/compare_html.py` | 1739 | Legenden-Präfix `Risk` |
| `src/output/renderers/email/html.py` | ~1541 | Legenden-Präfix `RISK` (Trip-HTML, CSS uppercase) |
| `src/i18n/messages/{de,en}/mail.json` | `mail.legende.*`, `mail.fusszeile.*` | Katalog; `mail.tabelle.risiko` = Risiko/Risk existiert schon |
| `.claude/hooks/briefing_mail_validator.py` | 685-686 | Kurzformat-Prüfung verlangt wörtlich `Generated:` → muss DE-Wort akzeptieren |
| `tests/helpers/mail_zeitstempel.py` | `_GENERATED_RE` | Zeitstempel-Maske nur für `Generated:`; nackte ISO-Maske fängt Rest |
| `tests/golden/email/conftest.py`, `test_email_plain_golden.py` | Normalisierung `^Generated: …` | Golden-Normalisierung muss DE-Präfix kennen |
| `tests/golden/email/*.txt` (DE), `tests/golden/vergleichs_mail/*.de.html`, `tests/golden/amtliche_warnungen/*.de.html`, `tests/golden/compare_briefing_aufbau/*.html` | | Goldens, die sich in DE ändern; EN bleiben byte-gleich |

## Existing Patterns
- `t("mail.legende.risk_gruen", lang)` usw. für Stufenwörter (#2666); `t("mail.tabelle.risiko", lang)` für Tabellenkopf (#3047 AC-17).
- Kompaktmail: deutsche Wörter laufen durch `_ascii()` (Umlaut-Faltung).

## Dependencies / Dependents
- Briefing-Mail-Validator (Hook) prüft Footer des Kurzformats.
- Zeitstempel-Masken in Tests und Golden-Konftest.
- Kein Telegram/SMS-Pfad betroffen (nur Mail-Renderer). Katalog-Änderung in `mail.json` — prüfen, ob Scope-Erkennung sie als Telegram zählt (vgl. #2923).

## Existing Specs
- `docs/specs/modules/` Mail-Renderer-Specs; i18n-Regeln `docs/reference/i18n_konventionen.md`.

## Risks
- Viele Tests matchen `Generated:` wörtlich; DE-Fälle werden rot → nur dort anpassen, wo die Zusicherung DE betrifft.
- Validator-Änderung = Hook-Code → Adversary-Risiko hoch (2 Runden).
- Renderer-Mail-Gate: Commit an Mail-Renderer braucht Modus-Matrix-Test + echte Staging-Mail-Prüfung (seit #3503 auf iMac per `record-compare-lokal` / Prüfzugang erfüllbar).

## Analysis

**Type:** Bug (ADR-0104-Verstoß: fest verdrahtete englische Nutzertexte in deutscher Mail).

**Aufteilung:** Strategische Bewertung (Plan-Agent) ergab ~45 Golden-Dateien + ~16 Testdateien für alles zusammen. Daher Split:
- **Dieser Workflow (#3074):** Klartext-Fuß `Generated:`/`Data:` in Voll- (`plain.py`) und Kurzformat (`compact.py`) der Trip-Mail + Briefing-Validator.
- **#3576 (abgespalten):** Legende `Risk`/`RISK` in Vergleichs- und Trip-HTML-Mail (`mail.tabelle.risiko` wiederverwenden, `.upper()` in html.py).
- „ORT“-Teil: bereits erledigt durch #2923.

### Affected Files (Change Type)
| Datei | Change |
|---|---|
| `src/i18n/messages/de/mail.json`, `en/mail.json` | MODIFY: neue Keys `mail.fusszeile.erstellt` (DE „Erstellt: {zeit}“, EN „Generated: {zeit}“), `mail.fusszeile.daten` (DE „Daten: {provider} ({modell})“, EN „Data: {provider} ({modell})“) |
| `src/output/renderers/email/plain.py` 423/425 | MODIFY: Fuß über `t()` |
| `src/output/renderers/email/compact.py` 170/318/320 | MODIFY: Fuß über `t()` (Guard + Normalfall), weiter ASCII |
| `.claude/hooks/briefing_mail_validator.py` 685/686 | MODIFY: Fuß-Präfix sprachabhängig über `_ml().erwartet("mail.fusszeile.erstellt", lang, …)` |
| `tests/helpers/mail_zeitstempel.py` | MODIFY: Maske für beide Präfixe (Präfix erhalten) + gemeinsamer Zeilenfilter-Helper |
| Tests mit `startswith("Generated:")`-Filter (7 Dateien: test_3197_kanal_paritaet, test_ziel_segment_anzeige_invarianz, test_einstellung_gleich_mail_trip, test_kompakt_mail_schalter_runde7, test_thunder_origin_preview, test_thunder_origin_outlook, test_kompaktmail_ausblick_tagesfenster) | MODIFY: Helper nutzen (sonst still flaky an Minutengrenzen) |
| `tests/golden/email/test_email_plain_golden.py`, `tests/tdd/test_trip_renderer_characterization.py`, `tests/tdd/test_bug_397_output_localtime.py` | MODIFY: Normalisierung/Anker beide Präfixe |
| `tests/tdd/test_issue_733_briefing_mail_validator.py`, `tests/tdd/test_orte_kompakt_validator_3059.py` | MODIFY: Fixtures sprachpassend; Negativtest in 3059 (ersetzt Fuß durch „Erstellt für Sie:“) muss weiterhin den Fuß wirklich entfernen |
| `tests/fixtures/mail/briefing_compact_de.eml` | MODIFY: Fuß DE |
| Goldens DE: `tests/golden/email/*-{plain,compact}.txt` (DE), `tests/golden/trip_briefing_aufbau/*.email_text.txt`, `tests/golden/FREIGABE.json` | MODIFY: einzeln freigeben; EN-Goldens unverändert (Hash) |

### Scope / Risk
- Handgeschrieben ~150 LoC über 5 Quelldateien + ~12 Testdateien; mechanisch ~130 Zeilen Goldens/FREIGABE. Überschreitet die 4-5-Dateien-Grenze nur durch mechanische Test-/Golden-Nachzüge — akzeptiert nach Split.
- Risiko hoch (Hook-Code) → Adversary 2 Runden.
- EN byte-gleich: EN-Katalogtext reproduziert alte Zeile exakt; EN-Golden-Hashes dürfen sich nicht ändern.

### Technical Approach
Katalog-Keys mit Platzhaltern; Zeitstempel-Format `%Y-%m-%d %H:%M UTC` bleibt (nackte ISO-Maske greift weiter). Validator liest Präfix aus dem Katalog. Test-Helper zentralisiert Präfix-Erkennung.

### Open Questions
Keine PO-Frage: DE-Wortlaut „Erstellt:“/„Daten:“ ist Formatdetail (PO delegiert).
