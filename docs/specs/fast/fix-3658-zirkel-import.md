---
created: 2026-12-01
issue: 3658
---
# Mini-Spec: fix-3658-zirkel-import

Issue #3658 (Teil von #1196 Testsuite). Reiner Lade-Reihenfolge-Fix, keine Verhaltensänderung.

## Ursache (nachgestellt)
`src/services/trip_command_processor.py:49` importiert auf Modulebene
`from output.renderers.briefing_typ import briefing_typ`. Das lädt zuerst das Paket
`output.renderers` (`__init__` → `email` → `plain` → `command_block`), und `command_block.py:13`
importiert `command_rows` aus dem noch halb geladenen `services.trip_command_processor` → `ImportError`.
Im Gesamtlauf fällt das nur wegen der zufälligen Import-Reihenfolge nicht auf.

## Was ändert sich
- Der Import von `briefing_typ` wandert aus der Modulebene in die einzige Verwendungsstelle
  `_report_reply_body` (lokaler Import mit Verweis auf #3658).
- Neuer Test startet einen **frischen** Python-Prozess (ohne vorgeladene Module) und importiert
  `services.trip_command_processor` als Erstes; ebenso den Einstieg über
  `output.renderers.email.command_block`. Beide müssen fehlerfrei laden.

## Was darf sich nicht ändern
- Antworttexte auf den `report`-Befehl bleiben byte-identisch (DE/EN).
- `command_block` liest `command_rows` weiter aus `services.trip_command_processor` (eine Quelle).

## Acceptance Criteria
- **AC-1:** Given ein frischer Python-Prozess ohne vorgeladene Module, When als Erstes `services.trip_command_processor` importiert wird, Then lädt das Modul ohne `ImportError` und stellt `command_rows` bereit.
- **AC-2:** Given ein frischer Python-Prozess, When als Erstes `output.renderers.email.command_block` importiert wird, Then lädt das Modul ohne Fehler (Rückfallschutz: dieser Einstieg funktionierte schon vorher).
- **AC-3:** Given die bisher betroffenen Testdateien `tests/tdd/test_strecke_km_argument.py`, `tests/tdd/test_befehlsblock_trip_und_vergleich_mail.py` und `tests/test_i18n_doku_vollstaendig.py`, When jede einzeln gestartet wird, Then scheitert keine mehr bei der Collection.
- **AC-4:** Given die Mutation „Import zurück auf Modulebene“, When der neue Test läuft, Then wird er rot (Mutations-Gegenprobe).
- **AC-5:** Given die bestehenden Tests zur Antwort auf den `report`-Befehl (`tests/tdd/test_briefing_art_in_nutzersprache.py`), When sie nach dem Fix laufen, Then sind sie grün (Antworttexte unverändert).

## Manuelle Test-Schritte
1. Neuen Test einzeln ausführen → grün.
2. Mutation (lokalen Import wieder nach oben) → Test rot; zurücksetzen.

## Inline-Test (wird während Implementierung geschrieben)
- [ ] `tests/tdd/test_isolierter_modulimport.py`
