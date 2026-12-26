# Adversary Dialog — fix-4022-top-ort-letzter-versand
Spec: docs/specs/fast/fix-4022-top-ort-letzter-versand.md
Datum: 2026-12-26 07:14

## Checkliste
- [x] **AC-1:** Given ein Orte-Abo eines Nutzers mit Empfängern / When es versendet wird (Zeitplan oder „Jetzt senden“) / Then die Briefing-Datei trägt danach einen aktualisierten `letzter_versand`, aber keinen Schlüssel `top_ort_letzter_versand`, und alle übrigen Felder der Datei sind unverändert erhalten. — Beleg: nach dem echten Versandpfad
- [x] **AC-2:** Given eine Briefing-Datei, die noch `top_ort_letzter_versand` und ein dem Modell unbekanntes Fremdfeld trägt / When Python sie speichert (Versandstatus oder Änderung über den Loader) / Then `top_ort_letzter_versand` ist entfernt, das Fremdfeld und alle übrigen Felder bleiben erhalten. — Beleg: M2 Name aus ALTFELDER entfernt -> 5 Tests rot
- [x] **AC-3:** Given zwei Nutzer A und B mit je einem Orte-Abo, deren Dateien `top_ort_letzter_versand` tragen / When der Datenlauf `migrate_3277_altfelder.py --ausfuehren` läuft / Then bei beiden Nutzern ist das Feld aus Briefings und Altdatei `compare_presets.json` entfernt, eine Sicherung liegt vor, übrige Inhalte sind byte-gleich bis auf den entfernten Schlüssel, und `--nachzaehlen` endet mit Exit 0. — Beleg: Datenlauf zwei Nutzer
- [x] **AC-4:** Given ein Client sendet beim Anlegen oder Ändern eines Orte-Abos über die Go-API ein Feld `top_ort_letzter_versand` / When der Server speichert und antwortet / Then der Client-Wert landet weder in der Datei noch in der Antwort; ein noch vorhandener Altwert in der Datei wird durch den Go-Pfad nicht verändert (Bereinigung erfolgt über Python-Speichern bzw. Datenlauf). — Beleg: Go-Pfad veraendert Altwert nicht
- [x] **AC-5:** Given der Feldnamen-Wächter / When irgendwo in Python-Code der Schlüssel `top_ort_letzter_versand` als Literal oder in Go als JSON-Tag neu auftaucht (außer der Entfernungsliste und Wächter/Tests) / Then der Wächtertest schlägt fehl. — Beleg: test_ac7_kein_go_code
- [x] **AC-6:** Given dieselben Orte-Abos vor und nach der Änderung / When Mail, Telegram, SMS und Premium-SMS erzeugt werden / Then die Kanal-Ausgaben sind zeichengleich (keine sichtbare Änderung). — Beleg: Altfeld-Golden-Test
- [ ] **AC-7 (nachgelagert):** Given der Code ist auf Staging und danach auf Prod ausgeliefert / When der Datenlauf mit Sicherung auf Staging und danach auf Prod läuft / Then `--nachzaehlen` meldet auf beiden Umgebungen Exit 0 und kein Altfeld übrig; die Zahlen (Dateien, Nutzer, Sicherungspfad) stehen als Kommentar im Issue. — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** Runde 1. Gelesen und geprueft: frontend/src/lib/types.ts:717 (Feld entfernt), internal/handler/compare_preset.go:207 (Nil-Setzen weg, Client-Wert faellt beim Decode weg), internal/handler/compare_preset.go:346 (Restore weg), internal/model/compare_preset.go:30 (Feld weg), internal/store/compare_preset.go:158 (nur Kommentar), src/app/loader.py:147 (ALTFELDER, 11. Eintrag), src/app/models.py:1228 (Feld weg), src/services/scheduler_dispatch_service.py:651 (_mutate schreibt nur letzter_versand; altfelder_entfernen in _rmw_compare_preset Zeile 606). Tests: Go handler/store/model ok; pytest 125 passed, 1 xfailed (benannte Dateien). Mutationen: M1 Schreibzeile in _mutate wieder eingefuegt -> nur Waechter test_ac7_kein_python_backend_code_nennt_ein_altfeld rot, Verhaltenstests gruen, weil altfelder_entfernen im selben Speicherpfad das Feld entfernt; M2 Name aus ALTFELDER entfernt -> 5 Tests rot (Datenlauf zwei Nutzer, Versandpfad, Loader-RMW, Waechter); M3 Go-Feld mit JSON-Tag wieder im Modell -> Go-Handlertests (Anlegen, Aendern) und Waechter test_ac7_kein_go_code rot. Alle Dateien nach Mutation per diff identisch zur externen Sicherung, git diff --stat unveraendert (33 Dateien).
**Implementierer:** Bekannter Hinweis M1 (doppelte Sicherung).

### Runde 2
**Adversary:** Runde 2, Bewertung M1: keine echte Luecke. Die Zusicherung AC-1/AC-2 (Schluessel nach dem Versand nicht in der Datei) wird am Wirkort geprueft, der echten Briefing-Datei nach dem echten Versandpfad (tests/unit/test_compare_versand_parallel.py::test_ac3_...); dass die Datei sauber bleibt, ist durch die zentrale Entfernung garantiert, die ihrerseits durch M2 gefangen wird. Ein Wiedereinfuegen der Schreibzeile ist zudem ohne Wirkung auf Nutzer und wird vom Literal-Waechter (AC-5) gefangen. Weitere Pruefung: Go-Pfad veraendert Altwert nicht (Test mit zwei Nutzern, Datei B byte-gleich); AC-6 Kanalausgaben: Feld wurde nie gelesen (grep ohne Treffer in src/api/internal ausser ALTFELDER), Altfeld-Golden-Test in tests/tdd/test_3277_altfelder_entfernen.py:54. AC-7: Datenlauf scripts/migrate_3277_altfelder.py nutzt ALTFELDER, damit erfasst; Live-Lauf nachgelagert.
**Implementierer:** Keine Einwaende.


### Confirmations
Confirmation: AC-1 CONFIRMED
Code reference: src/services/scheduler_dispatch_service.py:651
Confirmation: AC-2 CONFIRMED
Code reference: src/app/loader.py:147
Confirmation: AC-2 Modell
Code reference: src/app/models.py:1228
Confirmation: AC-4 CONFIRMED
Code reference: internal/handler/compare_preset.go:207
Code reference: internal/handler/compare_preset.go:346
Code reference: internal/model/compare_preset.go:30
Code reference: internal/store/compare_preset.go:158
Confirmation: AC-6 Lesestelle entfernt, nie gelesen
Code reference: frontend/src/lib/types.ts:717

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict

VERDICT: VERIFIED

Keine Findings. Tests: Go ok, pytest 125 passed 1 xfailed. Mutationen M1-M3 gefangen (M1 nur vom Literal-Waechter, ohne Nutzerwirkung).

## Geprüfte Dateien

- sha256:f396caf6b548aec87b7f804e9fcd90e0705dfd08e1c67b2b98888b2b874f797b  frontend/src/lib/types.ts
- sha256:7799e9b406999e4b53707281046c3dbcc77bf2b0213f093249dace235fd9b071  internal/handler/compare_preset.go
- sha256:c17966da0e4dfcc0cfe0f3b2fc40b7bc2559bafa91f629cea5fcb6ec7726d2f9  internal/model/compare_preset.go
- sha256:8080ecf3f81ae1072d53acb395ac495cd549d7de9dd10283c42b4094b8ad9159  internal/store/compare_preset.go
- sha256:4a31e88aa10742a81618ea39062ddf13b0af809856daad4ed97a2dbc2b12055e  src/app/loader.py
- sha256:65752fe153839306013bc71e184c6666202f61fd1da399ead5dd457aa30bcf27  src/app/models.py
- sha256:14a1bec8d61f90810487b07ba55506cdb05164d74cfb9324130012f4e3563a4d  src/services/scheduler_dispatch_service.py

## Prüfbasis

- base: 7b34131e97a1c3857889a4a82a3b2762eaeb5050
- blob:465aa9a5f98c3457d76c4326b45c0db4b46328fe  frontend/src/lib/types.ts
- blob:ed9b4edaab763881cd370fb07297937a42255dd6  internal/handler/compare_preset.go
- blob:39f64906fd42299474d1584cc96150febece34df  internal/model/compare_preset.go
- blob:16f35a5a1da5a295fbe0c38e94328fa40187d273  internal/store/compare_preset.go
- blob:a2d05fbb1e27f4d88adf5fc91d53898e19884048  src/app/loader.py
- blob:2092aa5dabe710d414ded3479de33196d95d4e62  src/app/models.py
- blob:6f64176c0729d63f5d9c697c3f5feca99f364f5f  src/services/scheduler_dispatch_service.py
- fp:52fd9b0a7ded8df44ebf42eb224dff9ea651febe5e9830125cff524090ab3116  frontend/src/lib/types.ts
- fp:0f118c55ae0ac250a5f4e6af6d6a7617f8cb93fc07ad33f7537f51ae65de7b86  internal/handler/compare_preset.go
- fp:d757bf7d5ac04357a7057683e7e60a7f0f37f0f5e70b459bc0a1bc60f26515b6  internal/model/compare_preset.go
- fp:15afcb58247097d84f32aa5e15e05392321746e65d7044cfdf39ae161b9f1b47  internal/store/compare_preset.go
- fp:809f1e1cb3d1d6f8aee45b9a68e3bf911ea03c29fcb858346bbac49301fe7742  src/app/loader.py
- fp:f62ef9a69c86f78226ce3656fe8ffdf79e191ed8dcad9745bab3361bd05599b2  src/app/models.py
- fp:104ff8c36c261a158e289ac0c5be2d13483b1cb4c3a1fbd513c9d07b5127d31e  src/services/scheduler_dispatch_service.py

## Geprüfte Dateien

- sha256:f396caf6b548aec87b7f804e9fcd90e0705dfd08e1c67b2b98888b2b874f797b  frontend/src/lib/types.ts
- sha256:7799e9b406999e4b53707281046c3dbcc77bf2b0213f093249dace235fd9b071  internal/handler/compare_preset.go
- sha256:c17966da0e4dfcc0cfe0f3b2fc40b7bc2559bafa91f629cea5fcb6ec7726d2f9  internal/model/compare_preset.go
- sha256:8080ecf3f81ae1072d53acb395ac495cd549d7de9dd10283c42b4094b8ad9159  internal/store/compare_preset.go
- sha256:4a31e88aa10742a81618ea39062ddf13b0af809856daad4ed97a2dbc2b12055e  src/app/loader.py
- sha256:65752fe153839306013bc71e184c6666202f61fd1da399ead5dd457aa30bcf27  src/app/models.py
- sha256:14a1bec8d61f90810487b07ba55506cdb05164d74cfb9324130012f4e3563a4d  src/services/scheduler_dispatch_service.py

## Prüfbasis

- base: 7b34131e97a1c3857889a4a82a3b2762eaeb5050
- blob:465aa9a5f98c3457d76c4326b45c0db4b46328fe  frontend/src/lib/types.ts
- blob:ed9b4edaab763881cd370fb07297937a42255dd6  internal/handler/compare_preset.go
- blob:39f64906fd42299474d1584cc96150febece34df  internal/model/compare_preset.go
- blob:16f35a5a1da5a295fbe0c38e94328fa40187d273  internal/store/compare_preset.go
- blob:a2d05fbb1e27f4d88adf5fc91d53898e19884048  src/app/loader.py
- blob:2092aa5dabe710d414ded3479de33196d95d4e62  src/app/models.py
- blob:6f64176c0729d63f5d9c697c3f5feca99f364f5f  src/services/scheduler_dispatch_service.py
- fp:52fd9b0a7ded8df44ebf42eb224dff9ea651febe5e9830125cff524090ab3116  frontend/src/lib/types.ts
- fp:0f118c55ae0ac250a5f4e6af6d6a7617f8cb93fc07ad33f7537f51ae65de7b86  internal/handler/compare_preset.go
- fp:d757bf7d5ac04357a7057683e7e60a7f0f37f0f5e70b459bc0a1bc60f26515b6  internal/model/compare_preset.go
- fp:15afcb58247097d84f32aa5e15e05392321746e65d7044cfdf39ae161b9f1b47  internal/store/compare_preset.go
- fp:809f1e1cb3d1d6f8aee45b9a68e3bf911ea03c29fcb858346bbac49301fe7742  src/app/loader.py
- fp:f62ef9a69c86f78226ce3656fe8ffdf79e191ed8dcad9745bab3361bd05599b2  src/app/models.py
- fp:104ff8c36c261a158e289ac0c5be2d13483b1cb4c3a1fbd513c9d07b5127d31e  src/services/scheduler_dispatch_service.py
