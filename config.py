from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values, load_dotenv

BOT_TOKEN_RE = re.compile(r"^\d+:[A-Za-z0-9_-]+$")
ENV_PATH = Path(__file__).resolve().parent / ".env"


@dataclass(frozen=True)
class Settings:
    bot_token: str | None
    admin_id: int | None
    admin_ids: tuple[int, ...]
    manager_username: str
    db_path: Path
    env_path: Path
    env_exists: bool
    errors: tuple[str, ...] = ()

    @property
    def is_ready(self) -> bool:
        return not self.errors and self.bot_token is not None and bool(self.admin_ids)


def load_settings() -> Settings:
    env_exists = ENV_PATH.exists()
    load_dotenv(dotenv_path=ENV_PATH, override=True)
    env_values = dotenv_values(ENV_PATH) if env_exists else {}

    bot_token = (env_values.get("BOT_TOKEN") or "").strip() or None
    admin_id_raw = (env_values.get("ADMIN_ID") or "").strip()
    admin_ids_raw = (env_values.get("ADMIN_IDS") or "").strip()
    manager_username = (env_values.get("MANAGER_USERNAME") or "username").strip().lstrip("@")
    db_path = Path((env_values.get("DB_PATH") or "data/balloons_bot.sqlite3").strip()).expanduser()
    errors: list[str] = []

    if not bot_token:
        errors.append("BOT_TOKEN is missing. Create .env from .env.example and add a Telegram bot token.")
    elif not BOT_TOKEN_RE.match(bot_token):
        errors.append("BOT_TOKEN INVALID FORMAT")

    admin_id: int | None = None
    admin_ids: tuple[int, ...] = ()
    if admin_id_raw and not admin_id_raw.isdigit():
        errors.append("ADMIN_ID must be a numeric Telegram user id.")
    elif admin_id_raw:
        admin_id = int(admin_id_raw)

    if admin_ids_raw:
        parsed_admin_ids: list[int] = []
        for raw_id in admin_ids_raw.split(","):
            value = raw_id.strip()
            if not value:
                continue
            if not value.isdigit():
                errors.append("ADMIN_IDS must contain only numeric Telegram user ids separated by commas.")
                parsed_admin_ids = []
                break
            parsed_admin_ids.append(int(value))
        admin_ids = tuple(dict.fromkeys(parsed_admin_ids))
    elif admin_id is not None:
        admin_ids = (admin_id,)
    else:
        errors.append("ADMIN_ID or ADMIN_IDS is missing. Add at least one numeric Telegram admin id to .env.")

    return Settings(
        bot_token=bot_token,
        admin_id=admin_id,
        admin_ids=admin_ids,
        manager_username=manager_username,
        db_path=db_path,
        env_path=ENV_PATH,
        env_exists=env_exists,
        errors=tuple(errors),
    )
