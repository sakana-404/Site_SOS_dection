"""WebSocket real-time broadcast helpers."""

from typing import Any

from flask_socketio import emit

from .. import socketio


class SocketService:
    """Manage server-to-browser Socket.IO events."""

    @staticmethod
    def broadcast_event_created(event: dict[str, Any]) -> None:
        """Broadcast a new event to all connected clients.

        Args:
            event: JSON-safe event dictionary.

        Returns:
            None.
        """
        socketio.emit("event_created", event)
        socketio.emit("events_update", {"events": [event]})

    @staticmethod
    def broadcast_event_updated(event: dict[str, Any]) -> None:
        """Broadcast an event status update to all connected clients.

        Args:
            event: JSON-safe event dictionary.

        Returns:
            None.
        """
        socketio.emit("event_updated", event)

    @staticmethod
    def join_room(room: str) -> None:
        """Join the current client to a Socket.IO room.

        Args:
            room: Room name.

        Returns:
            None.
        """
        emit("status", {"joined": room})