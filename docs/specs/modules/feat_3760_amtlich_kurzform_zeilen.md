---
entity_id: feat_3760_amtlich_kurzform_zeilen
type: feature
created: 2026-12-05
updated: 2026-12-05
status: draft
supersedes: []
workflow: feat-3760-amtlich-zeilen
version: "1.0"
tags: [telegram, kurzform, sms, amtliche-warnung, entwarnung, darstellung, "#3760", "#3706"]
---

# Telegram-Kurzform der amtlichen Warnung und Entwarnung: ein Wertepaar je Zeile (#3760, Scheibe C aus #3706)

## Approval

- [ ] Approved

## Purpose

Letzte Folge-Scheibe C der freigegebenen Spec `feat_3706_telegram_kurzform_zeilen.md` (PO-Entscheidung
2026-12-02, #3710). Amtliche Warnungen und Entwarnungen (Trip und Orte) erscheinen bei Nutzern mit
Telegram-Kurzform heute als eine lange Zeile (der amtliche SMS-Text). Danach: Kopf in einer eigenen Zeile,
jede Warnung (Kürzel, Stufe, Zeit, Ort) in einer eigenen Zeile, jede Entwarnung in einer eigenen Zeile mit dem
`+` am ersten Entwarn-Token, Auslassungsmarker `+k` in einer eigenen Zeile. Inhalt Zeichen für Zeichen wie die
amtliche SMS. Briefings (A1, A2) und Änderungs-/Radar-Alarme (B) sind schon so umgesetzt.

## Source

- **File:** `src/output/renderers/alert/official_alerts.py`, `src/services/alert_channel_texts.py`,
  `src/services/notification_service.py`
- **Identifier:** `_sms_pack`, `_word_boundary_truncate`, `_sms_pack_with_fallback`, `render_official_alert_sms`,
  `render_official_allclear_sms_block`, `render_official_alert_sms_with_allclears`, `official_telegram_text`,
  `NotificationService.send_official_alert`

> **Schicht:** ausschließlich Python-Core. Kein Go, kein Frontend, keine Persistenz.
> **Kanäle:** E-Mail unverändert · SMS und Premium-SMS byte-gleich (Default-Trenner `" "`) · Telegram: nur die
> Kurzform ändert die Darstellung, Langform unverändert. Alle vier Kanäle behalten denselben Inhalt (ADR-0095).
> **Trip/Ortsvergleich:** derselbe amtliche SMS-Baustein für Trip und Orte (Versand und Vorschau), kein neuer
> Baustein mit Pendant.
> **Mandantentrennung:** keine Nutzerdaten bewegt; nur gerenderter Text.

## Scope

- **LoC:** ~120-220 (Produktiv ~50-90, Rest Testumstellungen/Doku)
- **Files:** 3 Produktivdateien, dazu Tests, 2 Doku-Dateien
- **Effort:** medium
- **Nicht im Scope:** Telegram-Langform der amtlichen Warnung (#3714, geliefert), Entwarn-Kanalwahl (unverändert:
  die Kurzform trägt die Entwarnung genau dann, wenn die SMS sie trägt).

## Definition of Done

- Amtliche Warnung und Entwarnung (Trip + Orte, Versand + Vorschau) erscheinen in der Telegram-Kurzform
  mehrzeilig (AC-1 bis AC-5 grün).
- SMS, Premium-SMS, E-Mail und Telegram-Langform byte-gleich (AC-6); kein Golden neu freigegeben
  (`tests/golden/amtliche_warnungen` enthält keine Telegram-Kurzform).
- Vorher/Nachher-Beispiel als Kommentar im Issue #3760.
- `telegram_format.md` und `sms_format.md` fortgeschrieben.
- Staging-Nachweis grün (AC-7), alle 6 CI-Checks grün, Prod-Deploy mit Selftest Exit 0.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `feat_3706_telegram_kurzform_zeilen.md` | Spec | Zeilenregeln 1-7, Ansatz V1, Kriterien Scheibe C |
| `tests/helpers/kurzform_zeilen.py` | Test-Helfer | `normalisiere`, `zeilen`, `pruefe_paritaet_mehrzeilig` |
| `tests/helpers/amtliche_warnungen_fixture.py` | Test-Fixture | deterministische Warn- und Entwarn-Objekte |
| `compare_alert_preview_service.py`, `notification_service.py` (Orte) | Verbraucher | nutzen `official_telegram_text`, erben die Änderung |
| ADR-0095, ADR-0104 | ADR | Kanal-Parität, Sprachunabhängigkeit der Kurzform |

## Implementation Details

Ansatz V1 der Mutter-Spec (Trenner-Parameter), Default = SMS (byte-gleich), wie Scheibe B:

- Neuer Keyword-Parameter `sep: str = " "` (genau ein Zeichen) durch `_sms_pack`, `_sms_pack_with_fallback`,
  `render_official_alert_sms`, `render_official_allclear_sms_block` und
  `render_official_alert_sms_with_allclears`. `sep` ersetzt jedes **Trenn**-Leerzeichen: nach dem Kopf, zwischen
  Token, vor dem Auslassungsmarker `+k`, vor dem Entwarnblock und zwischen Entwarn-Token. Innere Leerzeichen
  bleiben: Warn-Token mit Zeit und Ort (`HT:L Do01-23:59 alleOrte`), Entwarn-Token mit Ort (`+TS:M>- Seg 1`),
  Etappen-Präfix vor dem Ortskopf (`S5 Seg 3:`).
- Kopf: `"{scope}:" + sep`; ohne einheitlichen Umfang ist der Kopf nur das Etappen-Präfix (`"S5" + sep`) oder leer.
  Nur-Entwarnung: Kopf `"{scope}:" + sep`, dann Entwarnblock.
- Beide Trenner haben die Länge 1 → Kürzung, Fallback-Leiter und Entwarn-Entscheidung (`entwarnung_enthalten`)
  sind in SMS und Telegram identisch (Parität per Konstruktion). `_word_boundary_truncate` schneidet an der
  letzten Stelle von `" "` oder `sep` (sonst identische Position wie in der SMS).
- `official_telegram_text(style="kurzform")` ruft mit `sep="\n"` (Orte-Versand und Orte-Vorschau).
- Trip-Versand (`send_official_alert`): die Kurzform sendet einen eigenen Text mit `sep="\n"` statt `sms_body`;
  SMS/Premium-SMS senden weiter `sms_body`. Die Entwarn-Kanalwahl bleibt an `sms_has_allclear` gebunden.
- Kein Blockmarker: amtliche Texte haben keine Orts-Blöcke, also keine Leerzeilen.
- Bestehende Tests mit Byte-Gleichheit „amtliche Telegram-Kurzform == SMS“ werden auf
  `normalisiere(tg) == sms` plus Mehrzeiligkeit umgestellt (Inhaltsaussage bleibt voll erhalten).
- Doku: `telegram_format.md` (Variantenzeile amtliche Kurzform + Historie), `sms_format.md` Hinweis.

**Vorher/Nachher (Orte, Warnung mit Entwarnung):**

Vorher: `nur Hyeres: !WG:M Do23-Fr04 RA:M Fr07-13 +TS:M>- Seg 1 HT:M>0 Route`

Nachher:
```
nur Hyeres:
!WG:M Do23-Fr04
RA:M Fr07-13
+TS:M>- Seg 1
HT:M>0 Route
```

## Expected Behavior

- **Input:** amtliche Warnung und/oder Entwarnung (Trip oder Orte, Versand oder Vorschau) an einen Nutzer mit
  Telegram-Kurzform, DE oder EN.
- **Output:** eine Telegram-Nachricht ohne parse_mode, mehrzeilig nach den Zeilenregeln; normalisiert ==
  amtliche SMS.
- **Side effects:** keine; SMS, Premium-SMS, E-Mail, Telegram-Langform unverändert.

## Test Plan

### Automated Tests (TDD RED)

- [ ] `tests/tdd/test_3706_c_amtlich_zeilen.py` (liegt als `xfail(strict=True)` vor) – xfail-Marker entfällt mit GREEN
- [ ] Ergänzende RED-Tests: Nur-Entwarnung (Kopf + Entwarnblock), Überlast mit `+k` als eigene Zeile und gleicher
  Kürzung wie die SMS, Etappen-Präfix im Kopf bleibt eine Zeile, DE == EN, Orte-Vorschau == Versand
- [ ] Bestehende SMS-/Premium-/Mail-/Langform-Tests und Goldens unverändert grün (AC-6)

### Manuelle/Staging-Prüfung

- [ ] `/e2e-verify`: echte amtliche Warnung mit Entwarnung über den echten Versandpfad auf Staging an einen
  Wegwerf-Nutzer mit Telegram-Kurzform; Mitschrift mehrzeilig, normalisiert == SMS (AC-7)

## Acceptance Criteria

- **AC-1:** Given eine amtliche Warnung eines Orts-Vergleichs mit mehreren Warnungen an verschiedenen Orten /
  When die Telegram-Kurzform erzeugt wird / Then steht jede Warnung samt Zeit und Ort in genau einer eigenen
  Zeile, und der Text ergibt normalisiert Zeichen für Zeichen die amtliche SMS.
  - Test: Fixture `gemischte_stufen` → Zeilen `!AB nur Toulon`, `FR:M nur Bastia`, `HT:L Do01-23:59 alleOrte`.

- **AC-2:** Given eine amtliche Warnung mit gemeinsamem Ort und eine Entwarnung (Orte) / When die
  Telegram-Kurzform erzeugt wird / Then steht der Kopf allein in der ersten Zeile, jede Warnung und jede
  Entwarnung in einer eigenen Zeile, das `+` am ersten Entwarn-Token, und normalisiert ist der Text die SMS.
  - Test: Fixture `ortsvergleich_nur` mit Entwarnung → `nur Hyeres:`, `!WG:M Do23-Fr04`, `RA:M Fr07-13`,
    `+TS:M>- Seg 1`, `HT:M>0 Route`.

- **AC-3:** Given eine amtliche Warnung mit Entwarnung im Trip-Versand an einen Nutzer mit Telegram-Kurzform und
  SMS / When der Alarm über den echten Versandpfad zugestellt wird / Then ist die Telegram-Nachricht mehrzeilig,
  normalisiert gleich der zugestellten SMS, und genau eine Zeile beginnt mit `+` gefolgt vom ersten Entwarn-Token.
  - Test: `send_official_alert` mit lokalen Aufzeichnungs-Servern für Telegram und SMS.

- **AC-4:** Given eine amtliche Warnung, deren Token die SMS-Grenze überschreiten / When SMS und
  Telegram-Kurzform erzeugt werden / Then entfallen in beiden dieselben Token (gleiche Fallback-Entscheidung), und
  der Auslassungsmarker `+k` steht im Telegram in einer eigenen letzten Zeile.
  - Test: Überlast-Fixture; normalisierte Telegram-Form gleich der gekürzten SMS, letzte Zeile `+k`.

- **AC-5:** Given dieselbe amtliche Warnung mit Entwarnung für einen Nutzer mit Sprache Deutsch und einen mit
  Englisch / When die Telegram-Kurzform erzeugt wird / Then sind Text und Zeilenstruktur identisch (ADR-0104).
  - Test: DE- und EN-Aufruf von `official_telegram_text(style="kurzform")` liefern denselben Text.

- **AC-6:** Given bestehende amtliche SMS, Premium-SMS, E-Mail und Telegram-Langform / When eine amtliche Warnung
  oder Entwarnung gerendert wird / Then sind diese Texte byte-gleich zum Stand vor der Änderung.
  - Test: `tests/golden/test_amtliche_warnungen_golden.py` und bestehende SMS-/Langform-Tests laufen ohne neuen
    Freigabe-Vermerk grün.

- **AC-7:** Given ein Wegwerf-Nutzer mit Telegram-Kurzform auf Staging / When eine amtliche Warnung mit
  Entwarnung über den echten Versandpfad zugestellt wird / Then zeigt die Staging-Mitschrift einen mehrzeiligen
  Telegram-Text, der normalisiert dem zugestellten SMS-Text entspricht; die bestehende Kanalprüfung
  `staging_kanal_pruefen --kanal telegram --stil kurzform` besteht weiterhin (Exit 0).
  - Test: Staging-Lauf in `/e2e-verify`.

## Known Limitations

- Die Zeilenstruktur prüft die Staging-Kanalprüfung nicht (sie normalisiert); sie ist durch Python-Tests gesichert.
- Wird die Entwarnung aus Platzgründen nicht in die SMS aufgenommen, fehlt sie auch in der Telegram-Kurzform
  (unverändertes Verhalten, AC-12 aus #1441).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** reine Darstellungsänderung der Kurzform innerhalb der freigegebenen Spec #3706; Inhalt bleibt
  SMS-gleich (ADR-0104 unberührt), dokumentiert in `telegram_format.md`.

## Changelog

- 2026-12-05: Initial spec (Scheibe C aus `feat_3706_telegram_kurzform_zeilen.md`, Issue #3760).
