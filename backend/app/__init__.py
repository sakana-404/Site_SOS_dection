"""Flask application factory."""

from pathlib import Path

from flask import Flask
from flask_cors import CORS
from flask_socketio import SocketIO

from config import Config
socketio = SocketIO(cors_allowed_origins="*", async_mode="threading")

from .api.edge_api import edge_api
from .api.web_api import web_api
from .models import Database


def create_app(test_config: dict | None = None) -> Flask:
    """Create and configure the Flask application.

    Args:
        test_config: Optional Flask configuration override.

    Returns:
        Configured Flask application instance.
    """
    app = Flask(
        __name__,
        template_folder=str(Path(__file__).parent / "templates"),
        static_folder=str(Path(__file__).parent / "static"),
    )
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    CORS(app, origins=app.config["CORS_ORIGINS"])
    app.extensions["database"] = Database(app.config)

    app.register_blueprint(edge_api)
    app.register_blueprint(web_api)
    socketio.init_app(app, cors_allowed_origins="*")

    @app.after_request
    def security_headers(response):
        """Add basic browser security headers.

        Args:
            response: Flask response object.

        Returns:
            Modified Flask response.
        """
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        return response

    return app