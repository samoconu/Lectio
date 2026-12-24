from __future__ import annotations

import base64
import re
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[4]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(REPO_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql+psycopg://lectio:lectio_dev_password@localhost:5432/lectio"
    moodle_base_url: str = "https://moodle.concordia.ca/moodle"
    moodle_token: str = ""
    sync_interval_minutes: int = 60
    file_storage_dir: str = str(REPO_ROOT / "data" / "files")
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"

    # Milestone 4: Optional single-user authentication (leave password blank for local dev)
    lectio_access_password: str = ""
    lectio_session_secret: str = "lectio-dev-session-secret-change-in-prod"
    ical_feed_token: str = ""
    cookie_secure: bool = False

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def resolved_moodle_token(self) -> str:
        """Return a 32-char Moodle token, auto-decoding moodlemobile:// base64 payloads."""
        val = self.moodle_token.strip()
        if not val:
            return ""
        if val.startswith("moodlemobile://token="):
            val = val.split("moodlemobile://token=", 1)[1]
        if re.fullmatch(r"[0-9a-fA-F]{32}", val):
            return val
        try:
            padded = val + "=" * (-len(val) % 4)
            decoded = base64.b64decode(padded).decode("utf-8", errors="ignore")
            parts = decoded.split(":::")
            if len(parts) >= 2 and re.fullmatch(r"[0-9a-fA-F]{32}", parts[1].strip()):
                return parts[1].strip()
        except Exception:
            pass
        return val


@lru_cache
def get_settings() -> Settings:
    return Settings()
