---
entity_id: fix_3643_probe_utc_tag
type: test-fix
created: 2026-12-01
status: draft
workflow: fix-3643-probe-utc-tag
issue: 3643
---

# Mini-Spec: Probe-Test vergleicht den Weltzeit-Tag (#3643)

## Ursache (belegt)

- Der Produktivcode stempelt den Verfügbarkeits-Cache mit dem **Weltzeit-Tag**
  (`src/providers/openmeteo.py:408`, `datetime.now(timezone.utc).date()`) und prüft
  das Alter ebenfalls in Weltzeit (`:365`).
- Der Test vergleicht dagegen mit `date.today()`, also dem Tag der **Prozess-Zeitzone**
  (`tests/tdd/test_openmeteo_availability_probe_single.py:103`). Die Test-Prozesszone ist
  per Root-`conftest.py` `America/St_Johns` (UTC−3:30).
- Zwischen 00:00 und 03:30 UTC liegt der Prozesstag einen Tag hinter dem Weltzeit-Tag,
  der Vergleich scheitert mit „Cache nach den Abrufen nicht gültig“. Beleg: CI-Lauf auf
  main für 829a2a82 scheiterte um 00:23 UTC genau so; lokal nachgestellt mit
  `GZ_TEST_PROCESS_TZ=Pacific/Pago_Pago` (rot), ohne Variable tagsüber grün.
- Kein Wettlauf: die Probe lief in dem Lauf genau einmal (die vorherige Zusicherung war grün).
- Der zweite im Issue genannte Lauf (cdab6c3e) scheiterte an anderen Tests (Telegram-Timeline),
  nicht an diesem.

## Was ändert sich

- Der Test vergleicht `probe_date` mit dem Weltzeit-Tag (`datetime.now(timezone.utc).date()`),
  wie der Produktivcode ihn schreibt. Nur die Testdatei ändert sich.

## Was darf sich nicht ändern

- Produktivcode (`src/providers/openmeteo.py`) bleibt unverändert.
- Die Zusicherung „Probe genau einmal“ bleibt unverändert.

## Acceptance Criteria

**AC-1:** Given die Test-Prozesszone liegt einen Kalendertag hinter der Weltzeit (z. B. `GZ_TEST_PROCESS_TZ=Pacific/Pago_Pago` am Vormittag UTC) / When der Probe-Test läuft / Then ist er grün, weil er den Cache-Tag mit dem Weltzeit-Tag vergleicht.

**AC-2:** Given die Standard-Prozesszone (`America/St_Johns`) außerhalb des Nachtfensters / When der Probe-Test läuft / Then ist er weiterhin grün und die Probe läuft genau einmal.

## Inline-Test

- [ ] Testdatei mit `GZ_TEST_PROCESS_TZ=Pacific/Pago_Pago` vorher rot, nachher grün
- [ ] Testdatei ohne Variable grün
