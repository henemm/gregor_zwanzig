# Kontext: fix-3381 — Verlassen-Flush überholt laufende Schreibvorgänge

Issue #3381 (Epic #2791). Nachgeholter Workflow (Plugin war beim Bau nicht geladen).

## Analysis

### Type
Bug

### Root Cause
Der Verlassen-Flush (keepalive) umgeht Warteschlange und If-Match (`frontend/src/lib/api.ts`). Der Reiter Wetter schreibt zwei PUTs nacheinander; der Flush ändert dazwischen den Server-Stempel, der zweite Wetter-PUT bekommt 412.

### Affected Files (with changes)
| File | Change Type | Description |
|------|-------------|-------------|
| frontend/src/lib/api.ts | MODIFY | Flush startet sofort, Barriere für Folgevorgänge, Stempel übernehmen |
| frontend/src/lib/etagRegistry.ts | MODIFY | hatOffeneSchreibvorgaenge, haengeBarriereAn |
| frontend/src/lib/__tests__/trip_verlassen_flush_barriere_3381.test.ts | CREATE | Barriere, zweiter Nutzer, Flush-Fehler |
| frontend/src/lib/components/trip-detail/__tests__/trip_wetter_zustellung_ein_controller.test.ts | MODIFY | todo entfernt |

### Scope Assessment
- Files: 4, LoC: ca. +120 inkl. Tests
