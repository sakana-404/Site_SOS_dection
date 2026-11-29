"""Run the local HTTPS and WebSocket server."""

import os
from pathlib import Path

from app import create_app, socketio


app = create_app()

if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    cert_path = Path(app.config["SSL_CERT_PATH"])
    key_path = Path(app.config["SSL_KEY_PATH"])

    ssl_context = None
    if cert_path.is_file() and key_path.is_file() and cert_path.stat().st_size > 0:
        ssl_context = (str(cert_path), str(key_path))

    if ssl_context is None:
        print("Warning: TLS certificate/key not configured; starting HTTP server.")

    socketio.run(
        app,
        host=os.getenv("HOST", "0.0.0.0"),
        port=port,
        ssl_context=ssl_context,
        allow_unsafe_werkzeug=True,
    )