"""HTTP endpoints and pages for the local monitoring website."""

from datetime import datetime

from flask import Blueprint, current_app, jsonify, render_template, request

from ..services.event_handler import serialize_event
from ..services.socket_service import SocketService


web_api = Blueprint("web_api", __name__)


SAMPLE_EVENTS = [
    {
        "event_id": 1,
        "reported_at": "2026-11-23T01:30:00",
        "camera_id": "CAM-TEST-001",
        "latitude": 24.1817778,
        "longitude": 120.6465278,
        "event_type": "人員異常",
        "event_status": "已通報",
        "details": "測試資料：偵測到 SOS 手勢",
    },
    {
        "event_id": 2,
        "reported_at": "2026-11-23T01:20:00",
        "camera_id": "CAM-TEST-001",
        "latitude": 24.1782778,
        "longitude": 120.6500833,
        "event_type": "人員墜落",
        "event_status": "處理中",
        "details": "測試資料：等待確認",
    },
]

SAMPLE_CAMERAS = [
    {
        "camera_id": "CAM-TEST-001",
        "latitude": 24.1817778,
        "longitude": 120.6465278,
        "joined_at": "2026-11-23T01:00:00",
        "is_active": True,
    }
]


def _serialize_database_values(rows: list[dict]) -> list[dict]:
    """Convert database rows into JSON-safe dictionaries.

    Args:
        rows: Rows returned by PyMySQL.

    Returns:
        JSON-safe dictionaries.
    """
    result = []
    for row in rows:
        item = dict(row)
        for key, value in list(item.items()):
            if isinstance(value, datetime):
                item[key] = value.isoformat(timespec="seconds")
            elif key in ("latitude", "longitude") and value is not None:
                item[key] = float(value)
        result.append(item)
    return result


@web_api.get("/")
def index():
    """Render the main monitoring page.

    Args:
        None.

    Returns:
        Rendered index.html template.
    """
    try:
        database = current_app.extensions["database"]
        events = [serialize_event(item) for item in database.list_events(100)]
        cameras = _serialize_database_values(database.list_cameras())
    except Exception as error:
        current_app.logger.warning("Database unavailable for index data: %s", error)
        events = SAMPLE_EVENTS
        cameras = SAMPLE_CAMERAS
    active_events = [
        event for event in events
        if event.get("event_status") in {"已通報", "處理中"}
    ]

    return render_template(
        "index.html",
        events=events,
        active_events=active_events,
        cameras=cameras,
        database_available=bool(events),
    )


@web_api.get("/api/health")
def health():
    """Return backend reachability information for edge-device checks.

    Args:
        None.

    Returns:
        JSON health object with HTTP 200.
    """
    return jsonify({"success": True, "service": "Site SOS backend", "status": "ready"})


@web_api.get("/history")
def history():
    """Render the historical event log page.

    Args:
        None.

    Returns:
        Rendered history.html template.
    """
    try:
        events = [serialize_event(item) for item in current_app.extensions["database"].list_events(100)]
    except Exception as error:
        current_app.logger.warning("Database unavailable for history data: %s", error)
        events = SAMPLE_EVENTS
    return render_template("history.html", events=events)


@web_api.get("/api/events")
def get_events():
    """Return historical event records.

    Query Parameters:
        limit: Maximum 1000 records (default 100).
        status: Optional status filter.

    Returns:
        JSON object containing a success flag and event list.
    """
    try:
        limit = int(request.args.get("limit", "100"))
    except ValueError:
        limit = 100
    status = request.args.get("status")
    try:
        rows = current_app.extensions["database"].list_events(limit, status)
        events = [serialize_event(row) for row in rows]
        return jsonify({"success": True, "events": events})
    except Exception as error:
        current_app.logger.warning("Database unavailable for event API: %s", error)
        return jsonify({"success": True, "events": SAMPLE_EVENTS, "test_data": True})


@web_api.get("/api/cameras")
def get_cameras():
    """Return registered cameras and their coordinates.

    Args:
        None.

    Returns:
        JSON object containing camera records.
    """
    try:
        rows = current_app.extensions["database"].list_cameras()
        cameras = _serialize_database_values(rows)
        return jsonify({"success": True, "cameras": cameras})
    except Exception as error:
        current_app.logger.warning("Database unavailable for camera API: %s", error)
        return jsonify({"success": True, "cameras": SAMPLE_CAMERAS, "test_data": True})


@web_api.patch("/api/events/<int:event_id>")
def update_event(event_id: int):
    """Update event status and/or management details.

    Args:
        event_id: Event primary key.

    Request JSON:
        status: 已通報, 處理中, or 處理完畢.
        details: Administrator-entered details.

    Returns:
        JSON event object or an error response.
    """
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify({"success": False, "error": "Request body must be a JSON object"}), 400

    status = body.get("status")
    details = body.get("details")
    try:
        event = current_app.extensions["database"].update_event(
            event_id, status=status, details=details
        )
        if event is None:
            return jsonify({"success": False, "error": "Event not found"}), 404
        serialized = serialize_event(event)
        SocketService.broadcast_event_updated(serialized)
        return jsonify({"success": True, "event": serialized})
    except ValueError as error:
        return jsonify({"success": False, "error": str(error)}), 400
    except Exception as error:
        current_app.logger.exception("Event update failed: %s", error)
        return jsonify({"success": False, "error": "Database operation failed"}), 500