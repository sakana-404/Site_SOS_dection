"""Core event validation and database integration."""

from datetime import datetime
from typing import Any

from flask import current_app

from .line_notifier import LineNotifier
from .socket_service import SocketService


VALID_EVENT_TYPES = {"環境異常", "人員異常", "人員墜落", "系統測試"}


class EventHandler:
    """Validate edge payloads, persist events, and notify subscribers."""

    def handle_edge_event(
        self,
        event_type: str,
        payload: dict[str, Any],
    ) -> dict[str, Any] | None:
        """Process one edge-device event.

        Args:
            event_type: One of 環境異常, 人員異常, or 人員墜落.
            payload: Edge device JSON object.

        Returns:
            Stored event dictionary, or None when a recent fall duplicate is ignored.

        Raises:
            ValueError: When required fields or authentication data are invalid.
            RuntimeError: When database operation fails.
        """
        if event_type not in VALID_EVENT_TYPES:
            raise ValueError("Unsupported event type")

        camera_id = str(
            payload.get("camera_id")
            or payload.get("sensor_id")
            or payload.get("device_id")
            or ""
        ).strip()
        verification_key = str(
            payload.get("verification_key")
            or payload.get("api_key")
            or payload.get("key")
            or ""
        ).strip()

        if not camera_id:
            raise ValueError("camera_id/sensor_id/device_id is required")
        if len(verification_key) != 16:
            raise ValueError("verification_key must contain exactly 16 characters")

        database = current_app.extensions["database"]
        if not database.authenticate_camera(camera_id, verification_key):
            raise ValueError("Camera authentication failed")

        camera = database.get_camera(camera_id)
        if camera is None:
            raise ValueError("Unknown camera")

        latitude = float(camera["latitude"])
        longitude = float(camera["longitude"])
        reported_at = self._reported_at(payload)
        details = self._details(payload)

        if event_type == "人員墜落":
            event = database.create_event_if_not_recent(
                camera_id=camera_id,
                latitude=latitude,
                longitude=longitude,
                event_type=event_type,
                details=details,
                reported_at=reported_at,
                window_seconds=5,
            )
            if event is None:
                return None
        else:
            event = database.create_event(
                camera_id=camera_id,
                latitude=latitude,
                longitude=longitude,
                event_type=event_type,
                details=details,
                reported_at=reported_at,
            )

        serialized = serialize_event(event)
        SocketService.broadcast_event_created(serialized)
        if event_type != "系統測試":
            LineNotifier(current_app.config).notify_event(serialized)
        return serialized

    @staticmethod
    def _coordinates(
        payload: dict[str, Any],
        camera: dict[str, Any],
    ) -> tuple[float, float]:
        """Resolve coordinates from payload or the registered camera.

        Args:
            payload: Edge JSON object.
            camera: Registered camera dictionary.

        Returns:
            Latitude and longitude pair.

        Raises:
            ValueError: When coordinate values are invalid.
        """
        coordinate = payload.get("coordinate") or payload.get("coordinates")
        if isinstance(coordinate, dict):
            latitude = coordinate.get("latitude", coordinate.get("lat"))
            longitude = coordinate.get("longitude", coordinate.get("lng"))
        elif isinstance(coordinate, (list, tuple)) and len(coordinate) >= 2:
            latitude, longitude = coordinate[0], coordinate[1]
        else:
            latitude = payload.get("latitude", payload.get("lat"))
            longitude = payload.get("longitude", payload.get("lng"))

        if latitude is None:
            latitude = camera["latitude"]
        if longitude is None:
            longitude = camera["longitude"]

        try:
            latitude_float = float(latitude)
            longitude_float = float(longitude)
        except (TypeError, ValueError) as error:
            raise ValueError("Invalid latitude/longitude") from error

        if not -90 <= latitude_float <= 90:
            raise ValueError("Latitude must be between -90 and 90")
        if not -180 <= longitude_float <= 180:
            raise ValueError("Longitude must be between -180 and 180")
        return latitude_float, longitude_float

    @staticmethod
    def _reported_at(payload: dict[str, Any]) -> datetime:
        """Parse an edge timestamp or use the server time.

        Args:
            payload: Edge JSON object.

        Returns:
            Python datetime object.
        """
        raw = payload.get("reported_at") or payload.get("timestamp")
        if not raw:
            return datetime.now()
        if isinstance(raw, datetime):
            return raw

        text = str(raw).strip().replace("Z", "+00:00")
        for candidate in (
            text,
            text.replace("T", " "),
            text[:19],
        ):
            try:
                parsed = datetime.fromisoformat(candidate)
                return parsed.replace(tzinfo=None)
            except ValueError:
                continue
        try:
            return datetime.strptime(text, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            return datetime.now()

    @staticmethod
    def _details(payload: dict[str, Any]) -> str | None:
        """Extract optional event details.

        Args:
            payload: Edge JSON object.

        Returns:
            Detail text or None.
        """
        details = payload.get("details") or payload.get("detail") or payload.get("message")
        if details is None:
            return None
        text = str(details).strip()
        return text or None


def serialize_event(event: dict[str, Any]) -> dict[str, Any]:
    """Convert database event values into JSON-safe values.

    Args:
        event: Database event dictionary.

    Returns:
        JSON-safe event dictionary.
    """
    serialized = dict(event)
    for key in ("reported_at", "created_at", "updated_at"):
        if isinstance(serialized.get(key), datetime):
            serialized[key] = serialized[key].isoformat(timespec="seconds")
    for key in ("latitude", "longitude"):
        if serialized.get(key) is not None:
            serialized[key] = float(serialized[key])
    return serialized