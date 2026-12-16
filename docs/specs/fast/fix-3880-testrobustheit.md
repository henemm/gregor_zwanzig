---
entity_id: fix_3880_testrobustheit
type: test
created: 2026-12-16
updated: 2026-12-16
status: implemented
version: "1.0"
tags: [tests, robustheit]
supersedes: []
---

# Zwei störanfällige Tests unabhängig von Serverlast und Plugin-Aktualisierung (#3880)

## Approval

- [ ] Approved

## Purpose

Zwei Tests lassen Vollläufe auf dem Server scheitern, obwohl am Produkt nichts falsch ist: einer misst
Wandzeit mit engen Obergrenzen, der andere vergleicht mit dem Plugin-Stand vom Testbeginn. Beide sollen
dieselbe Zusicherung weiter prüfen, aber nicht mehr von Last oder Plugin-Wechsel abhängen.

## Source

- `tests/tdd/test_selftest_bot_menu_retry.py` (`test_f003_pause_schedule_measured_at_server`)
- `tests/tdd/test_workflow_deploy_status_sidebar.py` (`test_f001_setup_block_laeuft_in_bash_und_zsh`)

Kein Produktcode, keine Änderung an Nutzerausgaben, Daten oder Kanälen.

## Scope

Nur die zwei genannten Testfunktionen samt Hilfen in denselben Dateien. Nicht: Produktcode, `prod_selftest.py`,
`70-deploy.md`, andere Tests dieser Dateien.

## Estimated Scope

- **LoC:** ~70 (nur Testcode) · **Files:** 2 · **Effort:** low

## Implementation Details

1. **Pausenplan:** Der echte lokale HTTP-Server bleibt. Die Uhr des Prüfmoduls wird durch eine ersetzt, die
   jede angeforderte Pause mit Dauer in dieselbe Ereignisfolge schreibt wie der Server seine Anfragen. Geprüft
   wird die exakte Folge Anfrage, Pause 0,2 s, Anfrage, Pause 0,4 s, Anfrage statt gemessener Wandzeit.
   Das Zeitlimit je Versuch wird in diesem Test groß gesetzt, damit Last keinen Versuch abbricht.
   Bekannte Grenze: Eine *zusätzliche* Pause, die gar nicht über `time.sleep` des Moduls läuft, sähe der Test
   nicht; wandert eine erwartete Pause dorthin ab, fehlt sie in der Folge und der Test wird rot.
2. **Plugin-Pfad:** Der Test legt ein eigenes Heimatverzeichnis mit eigener Plugin-Liste und einer Kopie der
   echten Plugin-Hooks an. Der Setup-Block läuft unverändert in bash und zsh dagegen. Ein vorangestellter
   Eintrag mit anderem Geltungsbereich und eine fremde Plugin-Zeile zeigen auf falsche Ordner.

## Acceptance Criteria

- **AC-1:** Given der Server antwortet dreimal sofort mit 429 / When das Bot-Menü geprüft wird / Then ist die Ereignisfolge exakt Anfrage, Pause 0,2 s, Anfrage, Pause 0,4 s, Anfrage, ohne Pause davor oder danach.
- **AC-2:** Given eine Mutation der Wiederholung (Pause vor dem ersten Versuch, keine Verdopplung, zusätzliche Pause am Ende) / When der Pausentest läuft / Then wird er in jedem der drei Fälle rot.
- **AC-3:** Given eine Plugin-Liste mit mehreren Einträgen / When der Setup-Block in bash und in zsh läuft / Then nennt er genau den Pfad des Eintrags für den Nutzer und `deploy-config` meldet `DEPLOY_CONFIGURED=yes`.
- **AC-4:** Given eine Mutation des Setup-Blocks, die einen falschen Pfad wählt / When der Setup-Test läuft / Then wird er in jeder vorhandenen Shell rot.
- **AC-5:** Given künstliche CPU-Last und ein Wechsel des installierten Plugin-Pfads mitten im Lauf / When beide Tests wiederholt laufen / Then sind alle Durchläufe grün, ohne Überspringen, Wiederholen bei Rot oder hochgesetzte Zeitgrenzen.

## Test Plan

- Beide Testdateien vollständig laufen lassen (AC-1, AC-3).
- Mutationen an Kopien bzw. per String-Ersetzung mit Sicherung, je Mutation rot (AC-2, AC-4).
- Beide Tests wiederholt unter CPU-Last, dabei die Plugin-Liste im Heimatverzeichnis des Testlaufs umschalten;
  der alte Stand muss unter derselben Probe rot werden (AC-5).

## Definition of Done

- Alle ACs belegt, CI grün, Änderung auf `main`, Nachweis im Issue, #3877 informiert.

## Verworfene Alternative

Zeitgrenzen hochsetzen oder bei Rot wiederholen: verdeckt echte Fehler und bleibt lastabhängig.

## Changelog

- 2026-12-16: Erstfassung (#3880)
