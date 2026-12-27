"""Unit tests for utils.geo — haversine_km.

Issue #1027: single source of truth for the great-circle distance. The compass
tests moved to ``tests/unit/test_himmelsrichtung_4076.py`` (#4076).
"""
from __future__ import annotations

from utils.geo import haversine_km


class TestHaversineKm:
    """Great-circle distance in kilometres."""

    def test_zero_distance(self):
        assert haversine_km(47.0, 11.0, 47.0, 11.0) == 0.0

    def test_known_distance_roughly(self):
        # Innsbruck ~ Bregenz is roughly 130 km
        dist = haversine_km(47.2682, 11.3923, 47.5034, 9.7448)
        assert 120 < dist < 140
