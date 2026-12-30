"""Δ-Anker-Store für Compare-Orte (Issue #1169, Scheibe 2/3, Epic #1095).

Persistiert `PointWeatherData` je Preset/Ort unter
`data/users/<user_id>/compare_weather_snapshots/`, keyed
`"{preset_id}__{location_id}"`. Analog zu `WeatherSnapshotService`, aber
location-generisch (kein `TripSegment`-Bezug). Wird von
`send_one_compare_preset()` nach erfolgreichem Report-Versand geschrieben; der
Alert-Check liest nur (ADR-0009). Serialisierung teilt die Summary-/
Timeseries-(De)serialisierungs-Helfer aus `weather_snapshot.py` (ADR-0021:
kein Duplikat der Enum-/Hourly-Logik).

SPEC: docs/specs/modules/issue_1169_compare_alert_consumer.md
"""
from __future__ import annotations

import json
import logging
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import List

from app.loader import get_data_dir
from services.file_lock import atomic_write_json
from services.point_weather import PointWeatherData
from services.weather_snapshot import (
    _deserialize_summary,
    _deserialize_timeseries,
    _serialize_hourly_point,
    _serialize_summary,
)

logger = logging.getLogger("compare_weather_snapshot")


class CompareWeatherSnapshotService:
    """Lädt/speichert den Δ-Anker-Snapshot je Compare-Preset/Ort (mandantengetrennt).

    Jeder Key (`preset_id__location_id`) besitzt eine exklusive Datei — ein
    Read-Modify-Write anderer Felder ist hier nicht nötig, da `save()` die
    einzige Quelle dieser Datei ist (kein Client-editierbares Schema).
    """

    def __init__(self, user_id: str) -> None:
        self._user_id = user_id
        self._dir = get_data_dir(user_id) / "compare_weather_snapshots"

    def _key(self, preset_id: str, location_id: str) -> str:
        return f"{preset_id}__{location_id}"

    def _path(self, preset_id: str, location_id: str) -> Path:
        return self._dir / f"{self._key(preset_id, location_id)}.json"

    def _alarm_path(self, preset_id: str, location_id: str, channel: str) -> Path:
        """Issue #1987 S2: Kanal-Merker -- Praefix `{preset}__` bleibt, damit
        `delete()` und der Go-Cleanup die Datei mit erfassen."""
        return self._dir / f"{self._key(preset_id, location_id)}__alarm_{channel}.json"

    def save(self, preset_id: str, location_id: str, point: PointWeatherData) -> None:
        """Persist a single `PointWeatherData` as the Δ-anchor for this key."""
        self._write(self._path(preset_id, location_id), point, f"{preset_id}/{location_id}")

    def save_alarm_anchor(
        self, preset_id: str, location_id: str, point: PointWeatherData, channel: str,
    ) -> None:
        """Issue #1987 S2: Alarm-Merker EINES Kanals (zugestellter Stand).
        Gleiches Format wie `save()`; Schreibfehler fail-soft geloggt."""
        self._write(
            self._alarm_path(preset_id, location_id, channel), point,
            f"{preset_id}/{location_id}/alarm_{channel}",
        )

    def _write(self, path: Path, point: PointWeatherData, label: str) -> None:
        try:
            self._dir.mkdir(parents=True, exist_ok=True)
            entry: dict = {
                "id": point.id,
                "name": point.name,
                "lat": point.lat,
                "lon": point.lon,
                "fetched_at": point.fetched_at.isoformat(),
                "provider": point.provider,
                "aggregated": _serialize_summary(point.aggregated),
            }
            # Issue #1661 (B1): additiv — nur geschrieben, wenn gesetzt.
            # Dateiname und Ablageort bleiben unveraendert, es entsteht kein
            # neues Schema und keine Migration; Altbestand ohne das Feld
            # verhaelt sich exakt wie vorher.
            if point.target_date is not None:
                entry["target_date"] = point.target_date.isoformat()
            if point.timeseries is not None:
                entry["hourly"] = [
                    _serialize_hourly_point(dp) for dp in point.timeseries.data
                ]
            atomic_write_json(path, entry)
        except OSError as e:
            logger.error(f"Failed to save compare snapshot {label}: {e}")

    # ------------------------------------------------------------------
    # Issue #3342: datierter Vortag-Stand je Abo/Ort (Tagesaggregat; #4194: plus Stunden)
    # ------------------------------------------------------------------
    _VORTAG_RE = re.compile(r"__vortag_(\d{4}-\d{2}-\d{2})\.json$")
    VORTAG_TAGE = 7

    def _vortag_path(self, preset_id: str, location_id: str, tag: date) -> Path:
        return self._dir / f"{self._key(preset_id, location_id)}__vortag_{tag.isoformat()}.json"

    def save_vortag(
        self, preset_id: str, location_id: str, tag: date, summary, *, hourly=None,
    ) -> None:
        """Tagesaggregat (`SegmentWeatherSummary`) des Zieltags `tag` ablegen,
        dazu die Stundenwerte `hourly` (#4194, additiv). Fail-soft (Log). Raeumt danach Dateien dieses Abos aelter als 7 Tage
        vor `tag` weg (auch von nicht mehr gefuehrten Orten)."""
        try:
            self._dir.mkdir(parents=True, exist_ok=True)
            entry: dict = {
                "target_date": tag.isoformat(),
                "saved_at": datetime.now(timezone.utc).isoformat(),
                "aggregated": _serialize_summary(summary),
            }
            if hourly:
                entry["hourly"] = [_serialize_hourly_point(dp) for dp in hourly]
            atomic_write_json(self._vortag_path(preset_id, location_id, tag), entry)
        except OSError as e:
            logger.error(f"Failed to save vortag snapshot {preset_id}/{location_id}: {e}")
            return
        self._prune_vortag(preset_id, tag)

    def load_vortag(self, preset_id: str, location_id: str, tag: date):
        """Aggregat fuer genau `tag` oder `None` (fehlt/unlesbar; unlesbar mit Warnung)."""
        path = self._vortag_path(preset_id, location_id, tag)
        if not path.is_file():
            return None
        try:
            return _deserialize_summary(json.loads(path.read_text())["aggregated"])
        except (json.JSONDecodeError, KeyError, TypeError, ValueError, AttributeError, OSError) as e:
            logger.warning(f"Vortag-Stand {path.name} unlesbar (#3342): {e}")
            return None

    def load_vortag_stunden(self, preset_id: str, location_id: str, tag: date):
        """Issue #4194: Stundenwerte (`ForecastDataPoint`-Liste) fuer genau `tag`
        oder `None` (fehlt, Altbestand ohne Stunden, unlesbar mit Warnung)."""
        path = self._vortag_path(preset_id, location_id, tag)
        if not path.is_file():
            return None
        try:
            # Anbieter steht nur in den Meta-Daten, die hier niemand liest.
            reihe = _deserialize_timeseries(json.loads(path.read_text()), "openmeteo")
            return reihe.data if reihe else None
        except (json.JSONDecodeError, KeyError, TypeError, ValueError, AttributeError, OSError) as e:
            logger.warning(f"Vortag-Stunden {path.name} unlesbar (#4194): {e}")
            return None

    def _prune_vortag(self, preset_id: str, tag: date) -> None:
        grenze = tag - timedelta(days=self.VORTAG_TAGE)
        prefix = f"{preset_id}__"
        try:
            for path in self._dir.iterdir():
                m = self._VORTAG_RE.search(path.name)
                if not (m and path.name.startswith(prefix)):
                    continue
                if date.fromisoformat(m.group(1)) < grenze:
                    path.unlink(missing_ok=True)
        except (OSError, ValueError) as e:
            logger.warning(f"Vortag-Aufraeumen {preset_id} fehlgeschlagen: {e}")

    def delete(self, preset_id: str) -> tuple[int, int]:
        """Entfernt alle Snapshots `"{preset_id}__*.json"` DIESES Nutzers
        (Issue #2237). Exakter Präfix `"{preset_id}__"`, damit `cp-1` nicht
        `cp-10__x` trifft. Gibt `(removed, failed)` zurück (Hausnorm wie
        `run_briefing_dispatch()`): `failed` zählt je Datei einen `OSError`
        (bereits verschwundene Datei zählt nicht), ein Listing-Fehler zählt
        als 1. Fehlender Ordner = `(0, 0)`. Fehler werden geloggt wie bei
        `save()`."""
        if not self._dir.is_dir():
            return 0, 0
        removed = 0
        failed = 0
        prefix = f"{preset_id}__"
        try:
            for path in self._dir.iterdir():
                if not (path.name.startswith(prefix) and path.name.endswith(".json")):
                    continue
                try:
                    path.unlink()
                    removed += 1
                except FileNotFoundError:
                    continue
                except OSError as e:
                    failed += 1
                    logger.error(f"Failed to delete compare snapshot {path.name}: {e}")
        except OSError as e:
            failed += 1
            logger.error(f"Failed to list compare snapshots for {preset_id}: {e}")
        return removed, failed

    def load(self, preset_id: str, location_id: str) -> List[PointWeatherData]:
        """Return `[PointWeatherData]` (0 or 1 entries — list-Form, damit
        `DeviationAlertEngine.evaluate()` mit leerem `cached=[]` im
        Bootstrap-Fall (kein Snapshot) ohne Sonderfall auskommt)."""
        return self._read(self._path(preset_id, location_id), f"{preset_id}/{location_id}")

    def load_alarm_anchor(
        self, preset_id: str, location_id: str, channel: str,
    ) -> List[PointWeatherData]:
        """Issue #1987 S2: Alarm-Merker EINES Kanals, 0/1 Eintraege wie `load()`."""
        return self._read(
            self._alarm_path(preset_id, location_id, channel),
            f"{preset_id}/{location_id}/alarm_{channel}",
        )

    def _read(self, path: Path, label: str) -> List[PointWeatherData]:
        if not path.is_file():
            return []
        try:
            data = json.loads(path.read_text())
            provider = data.get("provider", "unknown")
            timeseries = _deserialize_timeseries(data, provider)
            # Issue #1661 (B1): fehlendes Feld -> None (Altbestand). Ein
            # unlesbarer Wert darf den Anker nicht wertlos machen, deshalb
            # ebenfalls None statt Ausnahme.
            raw_target_date = data.get("target_date")
            try:
                target_date = date.fromisoformat(str(raw_target_date)) if raw_target_date else None
            except ValueError:
                logger.warning(
                    "Unlesbares target_date im Compare-Anker %s: %r", label, raw_target_date,
                )
                target_date = None
            point = PointWeatherData(
                id=data["id"], name=data["name"], lat=data["lat"], lon=data["lon"],
                timeseries=timeseries,
                aggregated=_deserialize_summary(data["aggregated"]),
                fetched_at=datetime.fromisoformat(data["fetched_at"]),
                provider=provider,
                target_date=target_date,
            )
            return [point]
        except (json.JSONDecodeError, ValueError, KeyError, OSError) as e:
            logger.warning(f"Corrupt compare snapshot {label}: {e}")
            return []
