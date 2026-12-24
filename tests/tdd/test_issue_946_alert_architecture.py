"""Issue #946: Alert-Architektur — metric_alert_levels als einzige Quelle.

Geprüfte ACs:
- AC-8: `expand_per_metric_levels()` verarbeitet `freezing_level` und erzeugt korrekte Regel.
- AC-2: Migrations-Skript konvertiert alert_preset → metric_alert_levels.

AC-1/AC-3/AC-7 prüften die Detektor-Wahl des Trips über das volle alte
Regelwerk. Es ist mit #3946 entfallen; was davon noch wirkt (ohne Stufen und
ohne Metrik-Auswahl kein Beginn-Alarm, `alert_preset` erzeugt keinen, aktive
Metrik alarmiert), steht in `test_3946_alt_alarmlogik_abbau.py` und
`test_2794_teil3_alarmquelle.py` am echten Prüfweg.

SPEC: docs/specs/modules/ (fix-946-alert-single-source)
"""
from __future__ import annotations

from app.models import AlertMetric


# ───────────────────────── AC-8 — freezing_level ──────────────────

class TestAC8FreezingLevelExpansion:
    """AC-8: expand_per_metric_levels verarbeitet freezing_level korrekt."""

    def test_freezing_level_produces_a_rule(self):
        """
        expand_per_metric_levels({'freezing_level':'standard'}) muss mindestens
        eine AlertRule erzeugen.

        RED heute: liefert [] — freezing_level ist nicht in der _PRESET_TABLE
        (dort heißt die verwandte Metrik snow_line).
        """
        from services.alert_preset import expand_per_metric_levels

        rules = expand_per_metric_levels({"freezing_level": "standard"})
        assert len(rules) >= 1, (
            "freezing_level muss eine Alert-Regel erzeugen, "
            f"expand_per_metric_levels lieferte aber {rules!r}."
        )

    def test_freezing_level_rule_has_positive_threshold(self):
        """Die erzeugte freezing_level-Regel hat metric='freezing_level' und threshold > 0."""
        from services.alert_preset import expand_per_metric_levels

        rules = expand_per_metric_levels({"freezing_level": "standard"})
        assert len(rules) >= 1, f"Keine Regel erzeugt: {rules!r}"
        rule = rules[0]
        assert str(rule.metric) in ("freezing_level", getattr(AlertMetric, "FREEZING_LEVEL", "freezing_level")), (
            f"Regel-Metrik muss freezing_level sein, ist {rule.metric!r}."
        )
        assert rule.threshold > 0, (
            f"freezing_level-Schwelle muss > 0 sein, ist {rule.threshold!r}."
        )

    def test_freezing_level_off_produces_no_rule(self):
        """freezing_level='off' → keine Regel (konsistent mit anderen Metriken)."""
        from services.alert_preset import expand_per_metric_levels

        rules = expand_per_metric_levels({"freezing_level": "off"})
        assert rules == [], f"level='off' darf keine Regel erzeugen, got {rules!r}."


# ───────────────────────── AC-2 — Migrations-Skript ───────────────

class TestAC2MigrationScript:
    """AC-2: scripts/migrate_946_alert_levels.py konvertiert alert_preset → metric_alert_levels."""

    def test_migration_module_is_importable(self):
        """
        Das Migrations-Skript muss existieren und importierbar sein.

        RED heute: ModuleNotFoundError — Skript existiert noch nicht.
        """
        import importlib

        mod = importlib.import_module("scripts.migrate_946_alert_levels")
        assert hasattr(mod, "migrate_trip"), (
            "Migrations-Skript muss eine Funktion migrate_trip(trip_json: dict) -> dict haben."
        )

    def test_migrate_trip_converts_preset_to_metric_levels(self):
        """
        migrate_trip mit alert_preset='standard' (ohne metric_alert_levels) →
        befüllt metric_alert_levels aus dem Preset.

        RED heute: Skript existiert nicht (ImportError im import).
        """
        from scripts.migrate_946_alert_levels import migrate_trip

        trip_json = {
            "id": "tdd-946-migrate",
            "display_config": {
                "alert_preset": "standard",
                "metric_alert_levels": None,
            },
        }
        result = migrate_trip(trip_json)
        levels = result["display_config"]["metric_alert_levels"]
        assert isinstance(levels, dict) and levels, (
            f"metric_alert_levels muss nach Migration ein nicht-leeres dict sein, ist {levels!r}."
        )

    def test_migrate_standard_preset_yields_all_13_metrics(self):
        """
        alert_preset='standard' → alle 13 Metriken im Ergebnis, jede mit level='standard'.

        RED heute: Skript existiert nicht.
        """
        from scripts.migrate_946_alert_levels import migrate_trip

        trip_json = {
            "id": "tdd-946-13",
            "display_config": {"alert_preset": "standard", "metric_alert_levels": None},
        }
        result = migrate_trip(trip_json)
        levels = result["display_config"]["metric_alert_levels"]
        assert len(levels) == 13, (
            f"Preset 'standard' muss 13 Metriken erzeugen, sind aber {len(levels)}: {list(levels)!r}."
        )
        assert all(v == "standard" for v in levels.values()), (
            f"Jede Metrik muss level='standard' haben, got {levels!r}."
        )

    def test_migrate_leaves_existing_metric_levels_untouched(self):
        """
        Trip hat bereits metric_alert_levels → Migration überschreibt sie NICHT.

        RED heute: Skript existiert nicht.
        """
        from scripts.migrate_946_alert_levels import migrate_trip

        existing = {"wind_gust": "sensibel"}
        trip_json = {
            "id": "tdd-946-keep",
            "display_config": {
                "alert_preset": "standard",
                "metric_alert_levels": dict(existing),
            },
        }
        result = migrate_trip(trip_json)
        assert result["display_config"]["metric_alert_levels"] == existing, (
            "Bestehende metric_alert_levels dürfen von der Migration nicht überschrieben werden."
        )
