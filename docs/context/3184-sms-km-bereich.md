# Context: 3184-sms-km-bereich

(Nachgeholter Workflow-Eintrag: Umsetzung lag vor dem Workflow-State vor, Inhalt aus Spec und Diff.)

## Request Summary

Issue #3184: Etappenname "GR221 Mallorca km0-11" wird in der Trip-SMS zu "GR221 Mall"; der km-Bereich geht verloren, obwohl `docs/reference/sms_format.md` §3.1 ihn bewahren will.

## Related Files

| File | Relevance |
|------|-----------|
| `src/output/renderers/sms_trip.py` (`_sms_stage_prefix`) | kuerzte den gefalteten Namen auf 10 Zeichen, bevor der km-Teil bewahrt werden konnte (Ursache) |
| `src/output/tokens/builder.py` (`_sanitize_stage_name`) | bewahrt den km-Bereich; erkannte "km" als Teilstring (z. B. "Okmulgee") |
| `tests/tdd/test_3174_trip_sms_ohne_doppelpunkt.py` | Kopf-Erwartung mit km-Bereich nachgezogen |
| `docs/reference/sms_format.md` §3.1 | Regel + Beispiel |

## Existing Patterns

`fold_ascii` vor jeder Kuerzung (#1253); Regel "Etappe N" wird `EN` bleibt unveraendert.

## Risks

km-Erkennung nur als eigenes Wort "km" direkt vor einer Zahl (`\bkm\s*\d`), sonst falsche Treffer in Wortteilen.
