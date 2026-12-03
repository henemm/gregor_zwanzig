# Adversary Dialog (Mac-Runde) — feat-3184-sms-km-bereich
Spec: docs/specs/modules/feat_3184_sms_km_bereich.md
Datum: 2026-12-03
Geprueft: HEAD 9449552ab gegenueber origin/main. Testlauf: docs/artifacts/feat-3184-sms-km-bereich/test-adversary-mac-20261203.txt (alle benannten Tests gruen, 0 failed: 3184, 3174, ascii_folding, gsm7_charset, 3373, test_token_builder).

## Runde 3 (Mac)
**Adversary:**
Verdict VERIFIED mit Befunden (MEDIUM/LOW), keine AC verletzt.

Mutationen (String-Ersetzung, Sicherungskopie im Scratchpad, danach per diff identisch):
- M1 `\b` entfernt: gefangen (test_ac3_km_hinter_buchstabe_oder_ziffer...)
- M2 km-Zweig in `_sms_stage_prefix` aus: gefangen (test_3174)
- M3 Namensteil [:10] -> [:20] im Builder: gefangen (test_ac3_km_bereich_mit_leerzeichen)
- M4 `.rstrip(":")` im km-Zweig von `_sms_stage_prefix` entfernt: NICHT gefangen (aequivalent, `_sanitize_stage_name` strippt erneut)
- M5 `\d` -> `\w` in KM_RANGE_RE: NICHT gefangen (F-M1)
- M6 km_part gekappt: gefangen (test_stage_name_km_with_colon)
- M7 End-rstrip(":") im Builder entfernt: gefangen
- M8 `re.I` (Grossschreibung "KM 5-9"): NICHT gefangen (F-L2, Verhalten undokumentiert)
- M9 fold_ascii im Praefix entfernt: gefangen (test_trip_sms_gsm7_charset)
- M10 Nicht-km-Zweig [:10] -> [:12]: NICHT gefangen (aequivalent, Builder kuerzt erneut auf 10)

Sondierung Randfaelle: "Tour km"/"Tour km:" -> "Tour km" (kein Bereich, normale Kuerzung), "KM 5-9" bleibt unveraendert (kein Bereich, 10-Zeichen-Regel), "Etappe 3 km0-11" -> "E3" (Etappe-N-Regel gewinnt, laut Spec), "Tour km 5 bis 9" -> "Tour km 5", Unicode ("km²5" -> "km25", "km٣" -> "km3", vollbreites "Ｋm5") wird gefaltet und verhaelt sich konsistent. Andere Aufrufer (`placements_view_service.py:579`, Tests 3373) nutzen dieselbe Kombination und sind unveraendert gruen. Premium-SMS/Telegram-Kurzform teilen den Kopf; bei max_length=160 kuerzt `render._truncate` Token weg (Gesamtlaenge bis 159 geprueft bei km-Token bis 150 Zeichen).

Finding:
  ID: F-M1
  Severity: MEDIUM
  Category: edge_case
  Code reference: src/output/tokens/builder.py:44
  Description: `\S*` in `KM_RANGE_RE` ist unbegrenzt; der km-Teil wird ungekuerzt in den Kopf uebernommen. Name "Tour km0-" + 300 Ziffern (ein Wort ohne Leerzeichen) laesst `format_sms` mit `ValueError: Cannot truncate token line below 160 characters` (src/output/tokens/render.py:89) abbrechen. Vor dem Fix wurde der Kopf auf 10 Zeichen gekuerzt, der Name war nie gefaehrlich.
  Spec requirement: AC-1 (km-Bereich bleibt vollstaendig) ohne Verletzung der 160-Zeichen-Grenze.
  Conflict: Ein pathologisch langer km-Token ohne Leerzeichen bricht den Versand (Regression ggue. main). Realistisch selten, aber Nutzer-Freitext.
  Remediation: km-Teil auf Zahlenbereich begrenzen, z. B. `km\s*\d[\d.,\-–]*` oder `\S{0,12}`, plus Test mit 300-Zeichen-Token.

Finding:
  ID: F-M2
  Severity: LOW
  Category: edge_case
  Code reference: tests/tdd/test_3184_sms_km_bereich.py:41
  Description: Kein Test verlangt, dass nach "km" eine Ziffer folgt (M5 `\d`->`\w` bleibt gruen). "Tour km Rundweg" wuerde bei dieser Verfaelschung als km-Bereich behandelt.
  Spec requirement: AC-3 — nur "km" direkt vor einer Zahl zaehlt.
  Conflict: Teil von AC-3 ungeschuetzt.
  Remediation: Test "Tour km Rundweg" -> beginnt mit "Tour km Ru".

Finding:
  ID: F-L2
  Severity: LOW
  Category: edge_case
  Code reference: src/output/tokens/builder.py:44
  Description: Regex ist gross/klein-sensitiv; "KM 5-9" bleibt kein km-Bereich (wird auf 10 Zeichen gekuerzt). Spec nennt nur "km"; kein Test haelt das fest (M8 gruen).
  Spec requirement: AC-3 (unscharf).
  Conflict: Verhalten nicht festgelegt.
  Remediation: Entscheiden und per Test festschreiben.

## Confirmations
- AC-1: src/output/renderers/sms_trip.py:56, `GR221 Mall km0-11 ` im echten Versandweg gruen, M2/M3 rot.
- AC-2: sms_trip.py:50-59, "Ballone La " / "E3 " gruen.
- AC-3: builder.py:44, Okmulgee/Parkmuseum/Marathon10km5 gruen, M1 rot.

VERDICT: VERIFIED (mit F-M1 MEDIUM zur Nachbesserung empfohlen)
