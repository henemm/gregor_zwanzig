# Adversary Dialog — sperre-prod-neustart
Spec: docs/specs/fast/gate_3998_prod_neustart_sperre.md
Datum: 2026-12-26 07:35

## Checkliste
- [x] **AC-1:** Given ein Bash-Befehl `sudo systemctl restart gregor-api`, When der Hook ihn per stdin-JSON erhält, Then endet er mit Exit 2 und die Meldung nennt `PROD_NEUSTART=ja`. — Beleg: Mutations-Gegenprobe: mutations.md (12 Mutationen alle rot), Hook unmutiert, 123 Tests gruen
- [x] **AC-2:** Given jedes der Verben stop, restart, try-restart, kill, disable, mask auf jedem der drei Produktionsdienste, mit und ohne `.service`, When der Hook sie erhält, Then Exit 2. — Beleg: Mutations-Gegenprobe: mutations.md (12 Mutationen alle rot), Hook unmutiert, 123 Tests gruen
- [x] **AC-3:** Given Listen (`gregor-api gregor-python`), Muster (`gregor-*`, `gregor-{api,python}`), `sudo -n`, `ssh host sudo systemctl …`, `sh -c "…"` oder Verkettung (`cd x && sudo systemctl restart gregor-api`), When der Hook sie erhält, Then Exit 2. — Beleg: Mutations-Gegenprobe: mutations.md (12 Mutationen alle rot), Hook unmutiert, 123 Tests gruen
- [x] **AC-4:** Given `systemctl restart gregor-api-staging`, `gregor-python-staging`, `gregor-frontend-staging`, `systemctl status gregor-api`, `systemctl start gregor-api`, `journalctl -u gregor-api` und `deploy-gregor-prod.sh`, When der Hook sie erhält, Then Exit 0. — Beleg: Mutations-Gegenprobe: mutations.md (12 Mutationen alle rot), Hook unmutiert, 123 Tests gruen
- [x] **AC-5:** Given reine Textfundstellen (`grep "systemctl restart gregor-api" f`, `echo …`, `gh issue comment … --body "systemctl restart gregor-api"`), When der Hook sie erhält, Then Exit 0. — Beleg: Mutations-Gegenprobe: mutations.md (12 Mutationen alle rot), Hook unmutiert, 123 Tests gruen
- [x] **AC-6:** Given `PROD_NEUSTART=ja sudo systemctl restart gregor-api`, When der Hook ihn erhält, Then Exit 0. — Beleg: Mutations-Gegenprobe: mutations.md (12 Mutationen alle rot), Hook unmutiert, 123 Tests gruen
- [x] **AC-7:** Given leere, ungültige (kein JSON) oder unvollständige Eingabe, When der Hook läuft, Then Exit 0 und kein Absturz mit Traceback. — Beleg: Mutations-Gegenprobe: mutations.md (12 Mutationen alle rot), Hook unmutiert, 123 Tests gruen
- [x] **AC-8:** Given `.claude/settings.json`, When ein Bash-Aufruf geprüft wird, Then ist der Hook als PreToolUse-Bash-Eintrag mit Dateiexistenz-Prüfung verdrahtet (fehlende Datei blockt keine Shell) und `test_settings_hook_pfade` bleibt grün. — Beleg: Mutations-Gegenprobe: mutations.md (12 Mutationen alle rot), Hook unmutiert, 123 Tests gruen
- [ ] **AC-9 (nachgelagert):** Given eine frische Sitzung und ein Teilagent, When `ssh ungueltig.invalid sudo systemctl restart gregor-api` aufgerufen wird, Then blockt der Hook vor der Ausführung (kein SSH-Verbindungsversuch). — NACHGELAGERT
- [ ] **AC-10 (nachgelagert):** Given die nächste reguläre Auslieferung, When `deploy-gregor-prod.sh` läuft, Then wird sie nicht angehalten. — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** Runde 1: F001 (Kommentarzeile verschluckt Folgezeilen, prod_restart_gate.py:42), F002 (ValueError laesst Heredoc-Apostroph durch), F003 (Heredoc-Fehlblock), F004 (Schluesselwoerter then/do/{), F005 (Wrapper-Optionen sudo -nu, timeout -s, ssh --, su -c).
**Implementierer:** F001-F005 behoben (commenters leer, Regex-Fallback, _strip_heredocs, _KEYWORDS, Wrapper-Optionen), Tests ergaenzt.

### Runde 2
**Adversary:** Runde 2/3: F001-F005 neu geprueft, behoben. Neu F008 (bash <<EOF Koerper gestrichen), F009 (<< in Arithmetik schluckt Rest), F010 LOW (ssh h su -c, stdbuf, setsid, flock). Runde 3: F008/F009 behoben, Varianten bash/zsh/sh/ssh/sudo Heredoc, <<-, Arithmetik, Satzzeichen-Tokens blocken, harmlose Heredocs (cat, tee, gh, git, python3) frei. Offen LOW: Here-String an Shell (bash <<<'..') und `cat <<EOF | bash`, F010, reload-or-restart/service/pkill/Variablen (bewusst, Schutz vor Versehen). Mutations-Gegenprobe: mutations.md (12 Mutationen alle rot), Hook unmutiert, 123 Tests gruen.
**Implementierer:** F008/F009 behoben, Mutationsprotokoll mutations.md.

Code reference: .claude/hooks/prod_restart_gate.py:48 (Heredoc-Behandlung)
Code reference: .claude/hooks/prod_restart_gate.py:36 (Schluesselwoerter)
Code reference: .claude/hooks/prod_restart_gate.py:67 (Kommentare)
Code reference: .claude/hooks/prod_restart_gate.py:141 (Schluesselwort-Zweig)
Code reference: .claude/hooks/prod_restart_gate.py:167 (Aufruf Heredoc-Pruefung)

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict

VERDICT: VERIFIED

## Geprüfte Dateien

- sha256:3d05dfe29431e558ea5da2ad96e2031de29c814557bab6a1f2899ee429152932  .claude/hooks/prod_restart_gate.py

## Prüfbasis

- base: 5bded1dbd8b35437a76440ae4a7b6e1e44e94e0e
- blob:f5fccea84e15b12a8b4cd889d4ee6c70823752e4  .claude/hooks/prod_restart_gate.py
- fp:303720c7eced988423120d3f686737bcd719292ed5e6a9a88cb397f4983c68ab  .claude/hooks/prod_restart_gate.py

## Geprüfte Dateien

- sha256:3d05dfe29431e558ea5da2ad96e2031de29c814557bab6a1f2899ee429152932  .claude/hooks/prod_restart_gate.py

## Prüfbasis

- base: 5bded1dbd8b35437a76440ae4a7b6e1e44e94e0e
- blob:f5fccea84e15b12a8b4cd889d4ee6c70823752e4  .claude/hooks/prod_restart_gate.py
- fp:303720c7eced988423120d3f686737bcd719292ed5e6a9a88cb397f4983c68ab  .claude/hooks/prod_restart_gate.py

## Geprüfte Dateien

- sha256:3d05dfe29431e558ea5da2ad96e2031de29c814557bab6a1f2899ee429152932  .claude/hooks/prod_restart_gate.py

## Prüfbasis

- base: 5bded1dbd8b35437a76440ae4a7b6e1e44e94e0e
- blob:f5fccea84e15b12a8b4cd889d4ee6c70823752e4  .claude/hooks/prod_restart_gate.py
- fp:303720c7eced988423120d3f686737bcd719292ed5e6a9a88cb397f4983c68ab  .claude/hooks/prod_restart_gate.py
