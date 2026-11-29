"""Backend configuration loaded from environment variables.

Required in production:
    DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME
    LINE_CHANNEL_ACCESS_TOKEN (for LINE Push API)

Optional:
    LINE_TARGET_ID
    SSL_CERT_PATH
    SSL_KEY_PATH
    CORS_ORIGINS
"""

import os
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    """Application configuration."""

    SECRET_KEY = os.getenv("SECRET_KEY", "change-this-secret-key")
    JSON_SORT_KEYS = False

    DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
    DB_PORT = int(os.getenv("DB_PORT", "3306"))
    DB_USER = os.getenv("DB_USER", "root")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")
    DB_NAME = os.getenv("DB_NAME", "site_sos")

    LINE_CHANNEL_ACCESS_TOKEN = os.getenv("LINE_CHANNEL_ACCESS_TOKEN", "")
    LINE_TARGET_ID = os.getenv("LINE_TARGET_ID", "")

    SSL_CERT_PATH = os.getenv("SSL_CERT_PATH", str(BASE_DIR / "certs" / "cert.pem"))
    SSL_KEY_PATH = os.getenv("SSL_KEY_PATH", str(BASE_DIR / "certs" / "key.pem"))
    CORS_ORIGINS = os.getenv("CORS_ORIGINS", "*")