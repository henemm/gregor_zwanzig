# Adversary Dialog — fix-3756-orte-ohne-wert
Spec: docs/specs/modules/fix_3756_orte_telegram_ohne_wert.md
Datum: 2026-12-04 05:29

## Checkliste
- [x] **Input:** Orte-Vergleich mit Telegram-Briefing (rich), ein Ort hat für eine ausgewählte Größe keinen Wert.
- [x] **Output:** Nie eingestellt: keine Zeile "ohne Wert: ..." / "no value: ...". Gespeicherte Auswahl: Hinweis mit genau den fehlenden Größen.
- [x] **Side effects:** keine.
- [x] **AC-1:** Given ein Orts-Vergleich, für den der Nutzer nie eine Werte-Auswahl gespeichert hat, und ein Ort ohne Wert für eine Größe (z. B. Niederschlagsart) / When das Orte-Telegram (rich) auf Deutsch und auf Englisch gebaut wird / Then enthält die Nachricht keinen Hinweis "ohne Wert" bzw. "no value", die fehlenden Zeilen entfallen stillschweigend.
- [x] **AC-2:** Given ein Orts-Vergleich mit gespeicherter Werte-Auswahl, bei der für einen Ort ein ausgewählter Wert fehlt / When das Orte-Telegram (rich) gebaut wird / Then bleibt der Hinweis "ohne Wert: ..." (EN "no value: ...") bestehen und nennt genau die fehlenden Größen, nicht mehr und nicht weniger.
- [x] **AC-3:** Given Randfälle der gespeicherten Auswahl / When die Orte-Telegram-Nachricht gebaut wird / Then gelten eine leere Liste, eine Liste nur mit unauflösbaren Einträgen und die Objektform als gespeichert (Hinweis bleibt), eine Nicht-Liste (z. B. Text) und ein fehlender Wert als nie eingestellt (kein Hinweis), genau wie im Prüfer.
- [x] **AC-4:** Given dieselbe Orts-Vergleich-Konfiguration wie in AC-1 und AC-2 / When die Mail und die SMS (inkl. Premium-SMS) gebaut werden / Then ist deren Inhalt unverändert gegenüber vorher (Mail ohne Hinweis bei nie eingestellt, SMS unberührt).
- [-] **AC-5:** Given der Fix liegt auf Staging / When die Staging-Abnahme `staging_kanal_pruefen.py --kanal telegram --kontext orte` für `--lang de` und `--lang en` läuft / Then enden beide Läufe mit Exit 0, und der anschließende Gesamtlauf aller Kanäle ist ebenfalls grün.

## Dialog

### Runde 1
**Adversary:**
Code reference: src/services/report_config_resolver.py:323 (auswahl_eingestellt = not basis.nie_eingestellt, Quelle grundauswahl, Zeile 307)
Code reference: src/services/compare_briefing_aufbau.py:275 (zaehle_fehlende=opts.auswahl_eingestellt, einziger Produktiv-Aufrufer)
Code reference: src/output/renderers/comparison.py:825 (None -> enabled_metrics is not None, sonst direkter Wert; Zeile 835 reicht an _telegram_ort_nachricht durch)
Tests (benannt): 4 AC-4-Bestandsdateien + neuer Test + Umfeld (compare_briefing_aufbau, 3710, goldens): alle gruen (Artefakte pytest-*.txt).
Golden-Pruefung: Diff der 3 Goldens entfernt ausschliesslich "ohne Wert"/"no value"-Zeilen (nur das schliessende </blockquote> rueckt auf die Vorzeile). Fixtures ohne active_metrics. Entspricht AC-1. Mutation M1 stellt alte Ausgabe wieder her und macht die Goldens rot.
Mutationen (String-Ersetzung, Sicherung im Scratchpad, danach identisch):
- M1 auswahl_eingestellt=True -> rot (AC-1, AC-3, Golden)
- M2 `not` entfernt -> rot (AC-1, AC-2, AC-3)
- M3 Durchreichen entfernt -> rot (AC-1, Golden)
- M5 Renderer ignoriert Parameter -> rot
- M7 None-Ableitung -> False -> rot (test_selection_conservation AC-6/AC-8)
- M4 None-Ableitung -> True -> KEIN Test rot (Finding F001, LOW)
- M6 Dataclass-Default True -> False -> KEIN Test rot (Finding F002, LOW; Produktion setzt Feld immer)
**Implementierer:** Vom Orchestrator zu beantworten; beide Luecken betreffen keinen Nutzerpfad.

### Runde 2
**Adversary:**
Zweite Runde, Randfaelle: [] / ["unbekannt_xyz"] / Objektform = gespeichert, "kaputt" / None = nie eingestellt; test_ac3 vergleicht direkt mit dem Pruefer (_telegram_pruefung_orte.telegram_orte_soll), M1/M2 rot. Mail/SMS: kein Code in diesen Pfaden geaendert (Diff beruehrt nur Telegram-Renderer, Optionsfeld, Aufrufer); AC-4-Tests gruen. Zwei Nutzer je Fall getestet (zwei_nutzer). Echter Weg (Aufbau/Versand), nicht nur Renderer: M3 beweist, dass das Durchreichen wirkt.
Code reference: src/output/renderers/comparison.py:825
Code reference: src/services/report_config_resolver.py:246
Code reference: src/services/compare_briefing_aufbau.py:275
AC-5 (Staging) nicht Teil dieser Phase: nach Push in /e2e-verify, kein Defekt.
Findings: F001 LOW (comparison.py:826, None-Ableitung ungeschuetzt), F002 LOW (report_config_resolver.py:246, Default ungeschuetzt).
**Implementierer:** offen, beide LOW, nicht blockierend.

### Runde 3
**Adversary:**
Nachrunde zu F001/F002 (nur Testdatei ergaenzt, src unveraendert, per git diff --stat -- src geprueft). Mutationen per String-Ersetzung mit Sicherung, danach identisch zurueckgespielt:
- M4 None-Ableitung -> True: jetzt rot (test_renderer_ohne_auswahl_leitet_kein_hinweis_ab[de/en]) -> F001 behoben.
- M7 None-Ableitung -> False: weiterhin rot (u. a. test_selection_conservation AC-6/AC-8 und der neue Test).
- M6 Default auswahl_eingestellt True -> False: jetzt rot (test_render_options_default_auswahl_eingestellt_ist_true) -> F002 behoben.
Code reference: src/output/renderers/comparison.py:826
Code reference: src/services/report_config_resolver.py:246
Code reference: src/services/compare_briefing_aufbau.py:275
Neuer Teststand test_3756: alle gruen (12 Punkte, keine F).
AC-5 (Live-Schicht, Staging nach Push in /e2e-verify) ist per Spec und Test Plan ausdruecklich nicht Teil dieser Phase und mit `- [-]` markiert (Projektkonvention); kein Defekt.
**Implementierer:** keine offenen Punkte.

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict

VERDICT: VERIFIED
Begruendung: AC-1 bis AC-4 bewiesen; alle Mutationen M1-M7 rot, F001/F002 behoben und durch Mutation bestaetigt. AC-5 (Staging) ist Live-Schicht nach Push in /e2e-verify, daher `- [-]`, nicht unbewiesen im Sinn eines Defekts.

## Geprüfte Dateien

- sha256:b5fa43a966af9111d46510c239dbf1531c561aff05d6787c11f816eedadfbf03  src/output/renderers/comparison.py
- sha256:51de37d29c00b99c0c3f7544986a8086cf8245e3d064dae16cbf6e754570f39e  src/services/compare_briefing_aufbau.py
- sha256:1ce8c0052bf5694d0c88ee636c6c98a6d8c224cf1e3865b087b70c5b8320a564  src/services/report_config_resolver.py

## Prüfbasis

- base: fe414497f45c3c4f40cc898bdf9602087f36176c
- blob:d377f9d3d8aef85b208609828b7d27af71ddbb6d  src/output/renderers/comparison.py
- blob:420e38bee81421b0727437f8315f6322c59b2025  src/services/compare_briefing_aufbau.py
- blob:d84cc48c536ba2a9307cfcfa2a7b646c7cbe254d  src/services/report_config_resolver.py
- fp:85af9793b58a79306fce45d43b2dc3f03f99213c57862b3ee5a4807e4f82da5b  src/output/renderers/comparison.py
- fp:45f91b4f85e57173a06b92833bb8476472f765b246529685ea443136a1d2e034  src/services/compare_briefing_aufbau.py
- fp:77262f38f938469be6a4468b321bf7a031de24e8bd0ca00d73566a93e62690c9  src/services/report_config_resolver.py
