"""REST API endpoints for edge devices."""

from flask import Blueprint, current_app, jsonify, request

from ..services.event_handler import EventHandler


edge_api = Blueprint("edge_api", __name__)


def _edge_payload() -> dict:
    """Build a normalized payload from JSON and authentication headers.

    Args:
        None.

    Returns:
        Payload dictionary containing JSON fields and authentication headers.

    Raises:
        ValueError: When request content is not valid JSON.
    """
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise ValueError("Request body must be a JSON object")

    camera_id = (
        request.headers.get("X-Camera-ID")
        or request.headers.get("X-Sensor-ID")
        or request.headers.get("X-Device-ID")
    )
    api_key = (
        request.headers.get("X-Verification-Key")
        or request.headers.get("X-API-Key")
    )
    authorization = request.headers.get("Authorization", "")
    if not api_key and authorization.lower().startswith("bearer "):
        api_key = authorization.split(" ", 1)[1].strip()

    if camera_id:
        payload.setdefault("camera_id", camera_id)
    if api_key:
        payload.setdefault("verification_key", api_key)
    return payload


def _create_event(event_type: str):
    """Process an edge event and return a standardized JSON response.

    Args:
        event_type: 環境異常, 人員異常, or 人員墜落.

    Returns:
        Flask JSON response tuple.

    Raises:
        None; exceptions are converted to HTTP JSON responses.
    """
    try:
        payload = _edge_payload()
        event = EventHandler().handle_edge_event(event_type, payload)
        if event is None:
            return jsonify(
                {
                    "success": True,
                    "duplicate": True,
                    "message": "Duplicate fall alert ignored.",
                }
            ), 200
        return jsonify({"success": True, "event": event}), 201
    except ValueError as error:
        return jsonify({"success": False, "error": str(error)}), 400
    except Exception as error:
        current_app.logger.exception("Edge API operation failed: %s", error)
        return jsonify({"success": False, "error": "Database operation failed"}), 500


@edge_api.post("/api/edge/environment")
@edge_api.post("/api/environment")
@edge_api.post("/api/events/environment")
def environment_event():
    """Receive environment anomaly events.

    Example:
        POST /api/edge/environment
        X-Camera-ID: CAM-TEST-001
        X-Verification-Key: TESTKEY00000001
        {"latitude": 25.033, "longitude": 121.565, "details": "Smoke detected"}
    """
    return _create_event("環境異常")


@edge_api.post("/api/edge/human")
@edge_api.post("/api/human")
@edge_api.post("/api/events/human")
def human_event():
    """Receive person anomaly events.

    Example:
        POST /api/edge/human
        X-Camera-ID: CAM-TEST-001
        X-Verification-Key: TESTKEY00000001
        {"details": "SOS gesture detected"}
    """
    return _create_event("人員異常")


@edge_api.post("/api/edge/fall")
@edge_api.post("/api/fall")
@edge_api.post("/api/events/fall")
def fall_event():
    """Receive person-fall events.

    Example:
        POST /api/edge/fall
        X-Camera-ID: CAM-TEST-001
        X-Verification-Key: TESTKEY00000001
        {"latitude": 25.033, "longitude": 121.565}
    """
    return _create_event("人員墜落")


@edge_api.post("/api/edge/test")
def system_test_event():
    """Receive a system connectivity test event from an Edge device.

    Example:
        POST /api/edge/test
        X-Camera-ID: CAM-TEST-001
        X-Verification-Key: TESTKEY000000001
        {"details": "ESP32 USB periodic connection test"}
    """
    return _create_event("系統測試")