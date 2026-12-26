#!/usr/bin/env python3
"""Issue #3998 — Gate: Prod-Neustart-Sperre (PreToolUse:Bash).

Blockt `systemctl stop|restart|try-restart|kill|disable|mask` auf den
Produktionsdiensten gregor-api, gregor-python, gregor-frontend (auch mit
`.service`, Listen, Muster `gregor-*`/`gregor-{api,python}`), auch hinter
`sudo`, `ssh <host>`, `sh -c "..."` und in verketteten Befehlen. Gezaehlt
wird nur ein Teilbefehl, dessen Programm systemctl ist; Textfundstellen in
grep/echo/gh/git bleiben frei. Staging, status, start, journalctl und
deploy-gregor-prod.sh bleiben frei.

Notausweg: dem Befehl vorangestelltes `PROD_NEUSTART=ja`.
Fehlertolerant: ungueltige Eingabe oder interner Fehler -> Exit 0.
Spec: docs/specs/fast/gate_3998_prod_neustart_sperre.md
Exit-Codes: 0 = erlaubt, 2 = blockiert.
"""
from __future__ import annotations

import fnmatch
import json
import re
import shlex
import sys
from pathlib import Path

VERBS = {"stop", "restart", "try-restart", "kill", "disable", "mask"}
PROTECTED = ("gregor-api", "gregor-python", "gregor-frontend")
ESCAPE = "PROD_NEUSTART=ja"
_SEPARATORS = {";", "&&", "||", "|", "&", "(", ")", "|&", ";;"}
_WRAPPERS = {"sudo", "doas", "env", "nohup", "nice", "time", "command", "exec", "timeout"}
# Kurzoptionen je Wrapper, die ein Argument nehmen (auch zusammengesetzt: `-nu root`).
_WRAPPER_ARG_LETTERS = {"sudo": "ughpCDRTU", "doas": "uC", "timeout": "sk", "nice": "n", "env": "uC"}
_WRAPPER_LONG_ARG_OPTS = {"--user", "--group", "--signal", "--kill-after", "--adjustment",
                          "--unset", "--chdir", "--prompt", "--host"}
# Shell-Schluesselwoerter vor dem eigentlichen Befehl (if/for/while, Gruppen, Negation).
_KEYWORDS = {"then", "do", "else", "elif", "if", "while", "until", "{", "}", "!", "builtin"}
_SSH_ARG_FLAGS = set("bcDEeFIiJLlmOoPpQRSWw")
_SYSTEMCTL_ARG_OPTS = {"-H", "-M", "-t", "-p", "-s", "-n", "-o", "--host",
                       "--machine", "--type", "--property", "--signal", "--lines", "--output"}
_SHELLS = {"sh", "bash", "zsh", "dash", "ksh", "su"}
_ASSIGN_RE = re.compile(r"^[A-Za-z_]\w*=")
_SUBST_RE = re.compile(r"\$\(([^()]*)\)|`([^`]*)`")
_BRACE_RE = re.compile(r"^(.*?)\{([^{}]*,[^{}]*)\}(.*)$")
_HEREDOC_RE = re.compile(r"(?<!<)<<(-?)\s*(['\"]?)([A-Za-z_]\w*)\2")
_FALLBACK_SPLIT_RE = re.compile(r"&&|\|\||[;&|()]")


def _feeds_shell(prefix: str) -> bool:
    """True, wenn vor `<<` eine Shell oder ssh steht: dann ist der Heredoc ein Befehl (F008)."""
    return any(Path(t).name in _SHELLS | {"ssh"} for t in re.split(r"[\s;&|()'\"]+", prefix) if t)


def _strip_heredocs(command: str) -> tuple[str, list[str]]:
    """Entfernt Heredoc-Koerper samt Endmarke (`<<EOF`, `<<'EOF'`, `<<-EOF`): Text an cat/gh/git
    ist Eingabe, kein Befehl. Koerper an eine Shell/ssh kommen zur Pruefung zurueck. Ohne
    gefundene Endmarke wird ab dort nichts gestrichen (F009)."""
    lines, out, shell_bodies, i = command.split("\n"), [], [], 0
    while i < len(lines):
        out.append(lines[i])
        matches = list(_HEREDOC_RE.finditer(lines[i]))
        line, i = lines[i], i + 1
        for m in matches:
            end = next((j for j in range(i, len(lines)) if lines[j].strip() == m.group(3)), None)
            if end is None:
                return "\n".join(out + lines[i:]), shell_bodies
            if _feeds_shell(line[: m.start()]):
                shell_bodies.append("\n".join(lines[i:end]))
            i = end + 1
    return "\n".join(out), shell_bodies


def _segments(command: str) -> list[list[str]]:
    lexer = shlex.shlex(command.replace("\n", ";"), posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    lexer.commenters = ""  # `#` nicht als Kommentar: sonst verschwinden Folgezeilen (F001)
    segments, current = [], []
    for tok in lexer:
        # shlex verschmilzt Satzzeichen (`));` aus `$((1<<2));`): jedes reine Satzzeichen-Token
        # mit Trenner trennt (F009).
        if tok in _SEPARATORS or (not tok.strip(";&|()<>") and set(tok) & set(";&|()")):
            segments.append(current)
            current = []
        else:
            current.append(tok)
    segments.append(current)
    return [s for s in segments if s]


def _segments_tolerant(command: str) -> list[list[str]]:
    """Bei nicht tokenisierbarem Befehl (offenes Quote, Apostroph) zeilenweise weiterpruefen,
    statt den ganzen Befehl durchzulassen (F002)."""
    try:
        return _segments(command)
    except ValueError:
        pass
    segments = []
    for line in command.split("\n"):
        try:
            segments += _segments(line)
        except ValueError:
            segments += [part.split() for part in _FALLBACK_SPLIT_RE.split(line) if part.split()]
    return segments


def _wrapper_option_width(wrapper: str, tok: str) -> int:
    if tok in _WRAPPER_LONG_ARG_OPTS:
        return 2
    letters = _WRAPPER_ARG_LETTERS.get(wrapper, "")
    if not tok.startswith("--") and len(tok) >= 2 and tok[-1] in letters:
        return 2
    return 1


def _skip_ssh_options(tokens: list[str], i: int) -> int:
    while i < len(tokens) and tokens[i].startswith("-"):
        if tokens[i] == "--":
            return i + 1
        i += 2 if len(tokens[i]) == 2 and tokens[i][1] in _SSH_ARG_FLAGS else 1
    return i


def _hits_protected(unit: str) -> bool:
    m = _BRACE_RE.match(unit)
    units = [m.group(1) + alt + m.group(3) for alt in m.group(2).split(",")] if m else [unit]
    return any(
        fnmatch.fnmatchcase(p, u) or fnmatch.fnmatchcase(p + ".service", u)
        for u in units for p in PROTECTED
    )


def _systemctl_violation(args: list[str]) -> bool:
    rest, i = [], 0
    while i < len(args):
        if args[i] in _SYSTEMCTL_ARG_OPTS:
            i += 2
            continue
        if not args[i].startswith("-"):
            rest.append(args[i])
        i += 1
    return bool(rest) and rest[0] in VERBS and any(_hits_protected(u) for u in rest[1:])


def _segment_violation(tokens: list[str], depth: int) -> bool:
    i = 0
    while i < len(tokens):
        tok, name = tokens[i], Path(tokens[i]).name
        if _ASSIGN_RE.match(tok):
            if tok == ESCAPE:
                return False
            i += 1
        elif tok in _KEYWORDS:
            i += 1
        elif name in _WRAPPERS:
            i += 1
            while i < len(tokens) and (tokens[i].startswith("-") or tokens[i][:1].isdigit()):
                i += _wrapper_option_width(name, tokens[i]) if tokens[i].startswith("-") else 1
        elif name == "ssh":
            i = _skip_ssh_options(tokens, i + 1) + 1  # Optionen, dann der Host
            i = _skip_ssh_options(tokens, i)  # OpenSSH nimmt Optionen auch nach dem Host
            return find_violation(" ".join(tokens[i:]), depth + 1)
        elif name in _SHELLS:
            for j in range(i + 1, len(tokens)):
                if tokens[j].startswith("--command="):
                    return find_violation(tokens[j].split("=", 1)[1], depth + 1)
                if j + 1 < len(tokens) and tokens[j].startswith("-") and "c" in tokens[j]:
                    return find_violation(tokens[j + 1], depth + 1)
            return False
        else:
            return name == "systemctl" and _systemctl_violation(tokens[i + 1:])
    return False


def find_violation(command: str, depth: int = 0) -> bool:
    """True, wenn der Befehl einen Produktionsdienst stoppen/neu starten wuerde."""
    if depth > 5 or not command.strip():
        return False
    command, shell_bodies = _strip_heredocs(command.replace("\\\n", ""))
    if any(find_violation(body, depth + 1) for body in shell_bodies):
        return True
    for m in _SUBST_RE.finditer(command):
        if find_violation(m.group(1) or m.group(2) or "", depth + 1):
            return True
    return any(_segment_violation(seg, depth) for seg in _segments_tolerant(command))


def main() -> None:
    try:
        payload = json.loads(sys.stdin.read() or "{}")
        command = payload.get("tool_input", {}).get("command", "")
        if not isinstance(command, str) or command.lstrip().startswith(ESCAPE + " "):
            sys.exit(0)
        blocked = find_violation(command)
    except Exception:
        sys.exit(0)
    if blocked:
        print(
            "BLOCKED - Prod-Neustart-Sperre (#3998): der Befehl wuerde einen "
            "Produktionsdienst (gregor-api/-python/-frontend) stoppen oder neu starten.\n"
            "Staging heisst gregor-*-staging; ausgeliefert wird mit deploy-gregor-prod.sh.\n"
            f"Ist der Prod-Eingriff wirklich gewollt (Rollback, Restore): dem Befehl "
            f"'{ESCAPE} ' voranstellen.",
            file=sys.stderr,
        )
        sys.exit(2)
    sys.exit(0)


if __name__ == "__main__":
    main()
