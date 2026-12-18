"""MySQL database connection and data access helpers."""

from datetime import datetime, timedelta
from secrets import token_urlsafe
from typing import Any, Iterable

import pymysql
from pymysql.cursors import DictCursor


class Database:
    """Encapsulate MySQL connections and CRUD operations."""

    def __init__(self, config: dict[str, Any]) -> None:
        """Initialize database settings.

        Args:
            config: Flask application configuration.

        Returns:
            None.
        """
        self.config = config

    def connect(self) -> pymysql.Connection:
        """Create a configured PyMySQL connection.

        Args:
            None.

        Returns:
            A new PyMySQL connection.

        Raises:
            pymysql.MySQLError: When a connection cannot be established.
        """
        return pymysql.connect(
            host=self.config["DB_HOST"],
            port=self.config["DB_PORT"],
            user=self.config["DB_USER"],
            password=self.config["DB_PASSWORD"],
            database=self.config["DB_NAME"],
            charset="utf8mb4",
            cursorclass=DictCursor,
            autocommit=True,
        )

    def create_camera(
        self,
        camera_id: str,
        latitude: float,
        longitude: float,
        verification_key: str | None = None,
        joined_at: datetime | None = None,
    ) -> dict[str, Any]:
        """Register a camera and return its database record.

        Args:
            camera_id: Unique camera/sensor identifier.
            latitude: Camera latitude.
            longitude: Camera longitude.
            verification_key: Optional exactly 16-character key.
            joined_at: Optional registration time.

        Returns:
            The inserted camera dictionary.

        Raises:
            ValueError: When the verification key is invalid.
            pymysql.MySQLError: When database operation fails.
        """
        key = verification_key or token_urlsafe(12).replace("_", "")[:16]
        key = "".join(character for character in key if character.isalnum())[:16]
        if len(key) != 16:
            raise ValueError("verification_key must contain exactly 16 characters")

        sql = """
            INSERT INTO cameras
                (camera_id, latitude, longitude, joined_at, verification_key)
            VALUES (%s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                latitude = VALUES(latitude),
                longitude = VALUES(longitude),
                is_active = TRUE
        """
        with self.connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    sql,
                    (camera_id, latitude, longitude, joined_at or datetime.now(), key),
                )

        return self.get_camera(camera_id)

    def get_camera(self, camera_id: str) -> dict[str, Any] | None:
        """Fetch a camera by ID.

        Args:
            camera_id: Camera/sensor identifier.

        Returns:
            Camera dictionary, or None when not found.
        """
        with self.connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT * FROM cameras WHERE camera_id = %s", (camera_id,)
                )
                return cursor.fetchone()

    def authenticate_camera(self, camera_id: str, verification_key: str) -> bool:
        """Verify that a camera ID and key belong to an active camera.

        Args:
            camera_id: Camera/sensor identifier.
            verification_key: Key sent by the edge device.

        Returns:
            True if authentication succeeds, otherwise False.
        """
        camera = self.get_camera(camera_id)
        return bool(
            camera
            and camera["is_active"]
            and camera["verification_key"] == verification_key
        )

    def list_cameras(self) -> list[dict[str, Any]]:
        """List all registered cameras.

        Args:
            None.

        Returns:
            A list of camera dictionaries.
        """
        with self.connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT * FROM cameras ORDER BY joined_at DESC"
                )
                return cursor.fetchall()

    def create_event(
        self,
        camera_id: str,
        latitude: float,
        longitude: float,
        event_type: str,
        details: str | None = None,
        reported_at: datetime | None = None,
    ) -> dict[str, Any]:
        """Insert a historical event record.

        Args:
            camera_id: Sensor/camera identifier.
            latitude: Event latitude.
            longitude: Event longitude.
            event_type: Environmental anomaly, person anomaly, or person fall.
            details: Optional event detail text.
            reported_at: Optional source timestamp.

        Returns:
            The newly inserted event dictionary.

        Raises:
            pymysql.MySQLError: When database operation fails.
        """
        sql = """
            INSERT INTO event_records
                (reported_at, camera_id, latitude, longitude, event_type, event_status, details)
            VALUES (%s, %s, %s, %s, %s, '已通報', %s)
        """
        with self.connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    sql,
                    (
                        reported_at or datetime.now(),
                        camera_id,
                        latitude,
                        longitude,
                        event_type,
                        details,
                    ),
                )
                event_id = cursor.lastrowid

        event = self.get_event(event_id)
        if event is None:
            raise RuntimeError("Event could not be read after insertion")
        return event

    def create_event_if_not_recent(
        self,
        camera_id: str,
        latitude: float,
        longitude: float,
        event_type: str,
        details: str | None,
        reported_at: datetime,
        window_seconds: int,
    ) -> dict[str, Any] | None:
        """Insert an event unless the same device recently reported that type.

        Args:
            camera_id: Sensor/camera identifier.
            latitude: Camera latitude.
            longitude: Camera longitude.
            event_type: Event type to check for duplicates.
            details: Optional event detail text.
            reported_at: Event timestamp used for the duplicate window.
            window_seconds: Duration in which a matching event is a duplicate.

        Returns:
            The inserted event, or None when a recent duplicate exists.

        Raises:
            ValueError: When window_seconds is not positive.
            RuntimeError: When the inserted event cannot be read.
            pymysql.MySQLError: When a database operation fails.
        """
        if window_seconds <= 0:
            raise ValueError("window_seconds must be positive")

        cutoff = reported_at - timedelta(seconds=window_seconds)
        connection = self.connect()
        try:
            connection.begin()
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT camera_id FROM cameras WHERE camera_id = %s FOR UPDATE",
                    (camera_id,),
                )
                if cursor.fetchone() is None:
                    raise ValueError("Unknown camera")

                cursor.execute(
                    """
                    SELECT event_id
                    FROM event_records
                    WHERE camera_id = %s
                      AND event_type = %s
                      AND reported_at > %s
                      AND reported_at <= %s
                    ORDER BY reported_at DESC, event_id DESC
                    LIMIT 1
                    """,
                    (camera_id, event_type, cutoff, reported_at),
                )
                if cursor.fetchone() is not None:
                    connection.rollback()
                    return None

                cursor.execute(
                    """
                    INSERT INTO event_records
                        (reported_at, camera_id, latitude, longitude, event_type,
                         event_status, details)
                    VALUES (%s, %s, %s, %s, %s, '已通報', %s)
                    """,
                    (
                        reported_at,
                        camera_id,
                        latitude,
                        longitude,
                        event_type,
                        details,
                    ),
                )
                event_id = cursor.lastrowid
                cursor.execute(
                    "SELECT * FROM event_records WHERE event_id = %s", (event_id,)
                )
                event = cursor.fetchone()
                if event is None:
                    raise RuntimeError("Event could not be read after insertion")

            connection.commit()
            return event
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def get_event(self, event_id: int) -> dict[str, Any] | None:
        """Fetch one event.

        Args:
            event_id: Event primary key.

        Returns:
            Event dictionary, or None.
        """
        with self.connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT * FROM event_records WHERE event_id = %s", (event_id,)
                )
                return cursor.fetchone()

    def list_events(
        self, limit: int = 100, status: str | None = None
    ) -> list[dict[str, Any]]:
        """List events, newest first.

        Args:
            limit: Maximum number of records.
            status: Optional status filter.

        Returns:
            A list of event dictionaries.
        """
        limit = max(1, min(limit, 1000))
        sql = "SELECT * FROM event_records"
        params: tuple[Any, ...] = ()
        if status:
            sql += " WHERE event_status = %s"
            params = (status,)
        sql += " ORDER BY reported_at DESC, event_id DESC LIMIT %s"
        params += (limit,)

        with self.connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(sql, params)
                return cursor.fetchall()

    def update_event(
        self,
        event_id: int,
        status: str | None = None,
        details: str | None = None,
    ) -> dict[str, Any] | None:
        """Update event status and/or post-event details.

        Args:
            event_id: Event primary key.
            status: One of 已通報, 處理中, or 處理完畢.
            details: Administrator-entered text.

        Returns:
            Updated event dictionary, or None if it does not exist.

        Raises:
            ValueError: When status is outside the allowed values.
        """
        allowed = {"已通報", "處理中", "處理完畢"}
        if status is not None and status not in allowed:
            raise ValueError("Invalid event status")

        assignments: list[str] = []
        params: list[Any] = []
        if status is not None:
            assignments.append("event_status = %s")
            params.append(status)
        if details is not None:
            assignments.append("details = %s")
            params.append(details)
        if not assignments:
            return self.get_event(event_id)

        params.append(event_id)
        with self.connect() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    f"UPDATE event_records SET {', '.join(assignments)} "
                    "WHERE event_id = %s",
                    tuple(params),
                )
        return self.get_event(event_id)