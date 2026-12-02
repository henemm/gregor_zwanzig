# Kontext: fix-3362-null-blockschalter

Issue #3362 (Epic #2791): Im Reiter Wetter zeigt ein gespeichertes `null` bei den Blockschaltern „an“, die Mail wertet es als „aus“.

## Analysis

### Type
Bug (reines Frontend)

### Affected Files (with changes)
| File | Change Type | Description |
|------|-------------|-------------|
| frontend/src/lib/components/shared/wetter-tab/wasStehtWoSpeicherung.ts | MODIFY | `felderAusAntwort`: null gilt als aus (Hilfsfunktion `an`) |
| frontend/src/lib/components/shared/wetter-tab/__tests__/rework_3036_bloecke_speicherung.test.ts | MODIFY | `todo` am Fall entfernt |
| docs/specs/modules/fix_3362_null_blockschalter.md | CREATE | Spec |

### Root Cause
`felderAusAntwort` verglich nur `!== false`; `null` (vom Renderer als None = aus gewertet, von der Antwort durchgereicht, placements_view_service.py) wurde damit als an gelesen.

### Fix
Fehlend = an (Vorgabe des Python-Kerns), `false` und `null` = aus.

### Scope
~6 LoC Produktivcode, kein Datenpfad, keine Mandantenfrage, Kanäle unverändert.

## Mac-Abnahme (2026-12-02, Sammelauftrag #3648)

- Ursache am aktuellen `main` erneut belegt: `report_config_resolver.py` reicht `getattr(rc, f, True)` durch, ein gespeichertes `None` wird im Renderer falsy (= aus); der Editor las es bisher als an.
- Einziger Leser der Blockschalter im Frontend ist `felderAusAntwort` (drei Aufrufe in `WasStehtWoKarte.svelte`); keine weitere Stelle mit `!== false` / `?? true` für diese fünf Schalter.
- Risiko niedrig: reine Anzeige-Ableitung, kein Datenpfad, keine Mandantenfrage.
