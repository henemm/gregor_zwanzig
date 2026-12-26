# Mutations-Gegenprobe — prod_restart_gate.py (#3998)

Ablauf: Sicherungskopie der Hook-Datei per `cp` ins Scratchpad; je Mutation eine Edit-Änderung an
`.claude/hooks/prod_restart_gate.py`, Lauf `uv run pytest tests/tdd/test_prod_restart_gate.py -q`,
Edit zurück. Abschluss: `diff` gegen die Sicherung ist leer.

| # | Mutation | Ergebnis | Fangende Tests (Auszug) |
|---|---|---|---|
| M1 | `lexer.commenters = "#"` | rot (2) | `test_adversary_umgehungen_blocken[# Rollback\nsudo systemctl restart gregor-api]`, `[echo a # c\n…]` |
| M2 | `_strip_heredocs` neutralisiert (`return command, []`) | rot (4) | `test_adversary_kommentar_und_heredoc_frei[cat <<'EOF'…]`, `[cat <<-EOF…]`, `[cat <<EOF > notiz.md…]` |
| M3 | `_KEYWORDS = set()` | rot (8) | `test_adversary_umgehungen_blocken[if true; then …]`, `[{ systemctl …; }]`, `[! systemctl …]` |
| M4a | ESCAPE-Zweig in `main` invertiert (`not …startswith(ESCAPE)`) | rot (86) | `test_ac1_…`, `test_ac2_…` |
| M4b | ESCAPE-Zweig im Teilbefehl invertiert (`tok != ESCAPE`) | rot (1) | `test_ac6_falscher_notausweg_wert_blockt` |
| M4c | Notausweg im Teilbefehl entfernt (`pass`) | erst grün, nach neuem Test rot (2) | neu: `test_ac6_notausweg_erlaubt[cd ~/gregor_zwanzig && PROD_NEUSTART=ja …]`, `[ssh henemm PROD_NEUSTART=ja …]` |
| M5 | `kill` aus `VERBS` entfernt | rot (8) | `test_ac2_jedes_verb_jeder_dienst_blockt[kill-…]` |
| M6a | ValueError-Fallback entfernt (`return []`) | rot (1) | `test_adversary_umgehungen_blocken[echo "offen\nsystemctl restart gregor-api]` |
| M6b | Regex-Fallback je Zeile entfernt (`pass`) | erst grün, nach neuem Test rot (2) | neu: `test_adversary_umgehungen_blocken[sudo systemctl restart gregor-api # don't]`, `[cd ~/x && systemctl stop gregor-python # it's ok]` |
| M7 | Shell-Rekursion für Heredoc entfernt (`if False and _feeds_shell…`) | rot (6) | `test_adversary_runde2_umgehungen_blocken[bash <<EOF…]`, `[sh <<'EOF'…]`, `[ssh henemm <<EOF…]` |
| M8 | `gregor-frontend` aus `PROTECTED` entfernt | rot (16) | `test_ac2_jedes_verb_jeder_dienst_blockt[*-gregor-frontend-*]` |
| M9 | F009-Satzzeichen-Trennung entfernt (nur `tok in _SEPARATORS`) | rot (1) | `test_adversary_runde2_umgehungen_blocken[echo $((1<<2)); systemctl stop gregor-api]` |

Ergebnis: Alle 12 Mutationen werden gefangen. Für zwei Mutationen (M4c, M6b), die zunächst grün blieben,
kamen neue Tests dazu. `diff` der Hook-Datei gegen die Sicherungskopie: leer.
