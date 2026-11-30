#!/usr/bin/env bash
# #3574 (S4): Hook-Dateien und Orakel-Verlegung einspielen.
#
# Der Entwickler-Agent durfte `.claude/hooks/` nicht schreiben (Infrastruktur-Gate:
# "Aenderungen an Gates/Agenten brauchen eine ausdrueckliche Freigabe"). Dieses Verzeichnis
# traegt die fertigen, getesteten Dateien; nach der Freigabe ('override') im Repo-Stamm:
#
#     bash tools/hook_patches/3574/apply.sh
#
# Danach gruen: tests/tdd/test_3574_*.py, test_3573_*, test_3571_*, Orakel-Kettentests,
# tests/test_kanal_parser_register_drift.py. Das Verzeichnis kann dann geloescht werden.
set -euo pipefail
HIER="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HIER/../../.." && pwd)"
cp "$HIER/_telegram_pruefung_orte.py.txt" "$ROOT/.claude/hooks/_telegram_pruefung_orte.py"
cp "$HIER/_kanal_parser.py.txt" "$ROOT/.claude/hooks/_kanal_parser.py"
cp "$HIER/kanal_validator.py.txt" "$ROOT/.claude/hooks/kanal_validator.py"
cp "$HIER/einstellung_auslieferung_orakel.py.txt" "$ROOT/tests/helpers/einstellung_auslieferung_orakel.py"
echo "eingespielt: 3 Hook-Dateien und das Orakel"
