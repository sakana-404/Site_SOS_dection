"""LINE Messaging API emergency notification integration."""

from typing import Any

import requests


class LineNotifier:
    """Send emergency event notifications through LINE Push API."""

    def __init__(self, config: dict[str, Any]) -> None:
        """Initialize LINE settings.

        Args:
            config: Flask application configuration.
        """
        self.access_token = config.get("LINE_CHANNEL_ACCESS_TOKEN", "")
        self.target_id = config.get("LINE_TARGET_ID", "")

    def notify_event(self, event: dict[str, Any]) -> bool:
        """Send an emergency alert for a newly created event.

        Args:
            event: JSON-safe event dictionary.

        Returns:
            True when LINE accepted the notification, otherwise False.
        """
        if not self.access_token or not self.target_id:
            return False

        message = (
            "【工地緊急通報】\n"
            f"時間：{event.get('reported_at')}\n"
            f"編號：{event.get('camera_id')}\n"
            f"事件：{event.get('event_type')}\n"
            f"座標：{event.get('latitude')}, {event.get('longitude')}"
        )
        try:
            response = requests.post(
                "https://api.line.me/v2/bot/message/push",
                headers={
                    "Authorization": f"Bearer {self.access_token}",
                    "Content-Type": "application/json",
                },
                json={"to": self.target_id, "messages": [{"type": "text", "text": message}]},
                timeout=5,
            )
            return response.ok
        except requests.RequestException:
            return False