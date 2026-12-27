"""Erzeugt ``tests/fixtures/api_metrics_4020.json`` aus der ECHTEN ``GET /api/metrics``-Antwort (#4020 B2).

Quelle ist ``api.routers.config.get_metrics()`` — dieselbe Funktion, die den Endpoint im Betrieb
beantwortet. Frontend-Tests und E2E-Helfer beziehen die Kind→Elter-Paare aus dieser Fixture statt aus
einer Frontend-Kopie (Spec ``docs/specs/modules/ausnahmeliste_frontend_scheibe_b2.md``). Ein
Gleichlauf-Test (``ableitungsregeln_aus_api_4020.test.ts``) wird rot, sobald die Fixture von der
echten Antwort abweicht; dann neu erzeugen.

Aufruf aus dem Repo-Wurzelverzeichnis::

    uv run python -m tests.helpers.api_metrics_fixture_4020
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ZIEL = REPO / "tests" / "fixtures" / "api_metrics_4020.json"


def erzeuge() -> dict:
    for pfad in (str(REPO / "src"), str(REPO)):
        if pfad not in sys.path:
            sys.path.insert(0, pfad)
    from api.routers.config import get_metrics

    return {
        "_hinweis": (
            "Echte GET /api/metrics-Antwort (api.routers.config.get_metrics), erzeugt mit "
            "`uv run python -m tests.helpers.api_metrics_fixture_4020`; nicht von Hand ändern (#4020 B2)."
        ),
        "metrics": get_metrics(),
    }


def main() -> None:
    ZIEL.write_text(json.dumps(erzeuge(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"geschrieben: {ZIEL.relative_to(REPO)}")


if __name__ == "__main__":
    main()
