from __future__ import annotations

import asyncio
import json
import logging
import os
import socket
import sys
from collections.abc import Awaitable, Callable
from typing import TypeVar

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession, SERVER_SOFTWARE, USER_AGENT
from aiogram import __version__ as aiogram_version
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramAPIError, TelegramNetworkError, TelegramServerError
from aiohttp import ClientError, ClientSession, ClientTimeout, TCPConnector

from app.database.connection import Database
from app.handlers import setup_handlers
from config import Settings, load_settings

logger = logging.getLogger(__name__)

NETWORK_LIMIT = 50
NETWORK_TOTAL_TIMEOUT_SECONDS = 90
NETWORK_CONNECT_TIMEOUT_SECONDS = 60
NETWORK_SOCK_READ_TIMEOUT_SECONDS = 60
NETWORK_TTL_DNS_CACHE_SECONDS = 300
NETWORK_RETRIES = 5
NETWORK_RETRY_DELAY_SECONDS = 5
POLLING_TIMEOUT_SECONDS = 30

T = TypeVar("T")


class StartupStop(Exception):
    pass


class TelegramUnauthorizedStop(StartupStop):
    pass


class ProductionAiohttpSession(AiohttpSession):
    def __init__(self) -> None:
        super().__init__(
            limit=NETWORK_LIMIT,
            timeout=NETWORK_TOTAL_TIMEOUT_SECONDS,
        )
        self._client_timeout = ClientTimeout(
            total=NETWORK_TOTAL_TIMEOUT_SECONDS,
            connect=NETWORK_CONNECT_TIMEOUT_SECONDS,
            sock_connect=NETWORK_CONNECT_TIMEOUT_SECONDS,
            sock_read=NETWORK_SOCK_READ_TIMEOUT_SECONDS,
        )
        self._connector_init.update(
            {
                "force_close": True,
                "enable_cleanup_closed": True,
                "family": socket.AF_INET,
                "limit": NETWORK_LIMIT,
                "ttl_dns_cache": NETWORK_TTL_DNS_CACHE_SECONDS,
            }
        )

    async def create_session(self):
        if self._should_reset_connector:
            await self.close()

        if self._session is None or self._session.closed:
            self._session = ClientSession(
                connector=self._connector_type(**self._connector_init),
                headers={
                    USER_AGENT: f"{SERVER_SOFTWARE} aiogram/{aiogram_version}",
                },
                timeout=self._client_timeout,
                trust_env=True,
            )
            self._should_reset_connector = False

        return self._session


def get_env_proxy_url() -> str | None:
    return (
        os.getenv("HTTPS_PROXY")
        or os.getenv("https_proxy")
        or os.getenv("ALL_PROXY")
        or os.getenv("all_proxy")
        or os.getenv("HTTP_PROXY")
        or os.getenv("http_proxy")
    )


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


def log_configuration_errors(settings: Settings) -> bool:
    if settings.is_ready:
        return False

    for error in settings.errors:
        logger.error("Configuration error: %s", error)
    logger.error("Bot polling was not started because configuration is incomplete.")
    return True


def is_network_error(exception: BaseException) -> bool:
    return isinstance(
        exception,
        (
            TelegramNetworkError,
            TelegramServerError,
            ClientError,
            TimeoutError,
            asyncio.TimeoutError,
            OSError,
        ),
    )


def log_token_diagnostics(settings: Settings) -> None:
    token = settings.bot_token or ""
    print(f"ENV FILE USED: {settings.env_path}")
    print(f"BOT_TOKEN LENGTH: {len(token)}")
    print(f"BOT_TOKEN PREFIX: {token[:10]!r}")
    logger.info(
        "ENV SOURCE: path=%s exists=%s",
        settings.env_path,
        settings.env_exists,
    )
    logger.info("BOT_TOKEN DEBUG: length=%s prefix=%r", len(token), token[:10])
    logger.info(
        "BOT_TOKEN DEBUG: has_spaces=%s has_quotes=%s has_newline=%s",
        any(char.isspace() and char not in "\r\n" for char in token),
        '"' in token or "'" in token,
        "\n" in token or "\r" in token,
    )


def truncate_response_body(body: str, limit: int = 1000) -> str:
    if len(body) <= limit:
        return body
    return f"{body[:limit]}...<truncated>"


async def verify_get_me_direct_http(token: str) -> bool:
    url = f"https://api.telegram.org/bot{token}/getMe"
    timeout = ClientTimeout(
        total=NETWORK_TOTAL_TIMEOUT_SECONDS,
        connect=NETWORK_CONNECT_TIMEOUT_SECONDS,
        sock_connect=NETWORK_CONNECT_TIMEOUT_SECONDS,
        sock_read=NETWORK_SOCK_READ_TIMEOUT_SECONDS,
    )
    connector = TCPConnector(
        family=socket.AF_INET,
        force_close=True,
        enable_cleanup_closed=True,
        ttl_dns_cache=NETWORK_TTL_DNS_CACHE_SECONDS,
    )

    async with ClientSession(timeout=timeout, connector=connector, trust_env=True) as session:
        async with session.get(url) as response:
            body = await response.text()
            logger.info("DIRECT GET_ME HTTP STATUS: %s", response.status)
            logger.info("DIRECT GET_ME HTTP BODY: %s", truncate_response_body(body))

            if response.status == 401:
                logger.error("Unauthorized from direct Telegram getMe. This is a token/env loading problem.")
                raise TelegramUnauthorizedStop

            try:
                payload = json.loads(body)
            except json.JSONDecodeError:
                payload = {}

            if payload.get("ok") is False and payload.get("error_code") == 401:
                logger.error("Unauthorized from direct Telegram getMe. This is a token/env loading problem.")
                raise TelegramUnauthorizedStop

            return response.status == 200 and payload.get("ok") is True


async def retry_network_call(
    label: str,
    call: Callable[[], Awaitable[T]],
    *,
    attempts: int = NETWORK_RETRIES,
    delay_seconds: int = NETWORK_RETRY_DELAY_SECONDS,
) -> T | None:
    for attempt in range(1, attempts + 1):
        try:
            return await call()
        except StartupStop:
            raise
        except Exception as exc:
            if isinstance(exc, TelegramAPIError) and not is_network_error(exc):
                logger.error("%s failed with Telegram API error: %s", label, exc)
                return None

            if not is_network_error(exc):
                logger.exception("%s failed with a non-network error", label)
                return None

            logger.warning(
                "%s network error on attempt %s/%s: %r",
                label,
                attempt,
                attempts,
                exc,
            )
            if attempt < attempts:
                await asyncio.sleep(delay_seconds)

    logger.error("%s failed after %s attempts. Telegram API is unavailable.", label, attempts)
    return None


def create_bot(settings: Settings) -> Bot:
    if settings.bot_token is None:
        raise RuntimeError("BOT_TOKEN is missing")

    return Bot(
        token=settings.bot_token,
        session=ProductionAiohttpSession(),
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )


def create_dispatcher(database: Database, settings: Settings) -> Dispatcher:
    dispatcher = Dispatcher()
    dispatcher["database"] = database
    dispatcher["settings"] = settings
    setup_handlers(dispatcher)
    return dispatcher


async def run_polling_with_retry(dispatcher: Dispatcher, bot: Bot) -> None:
    allowed_updates = dispatcher.resolve_used_update_types()
    for attempt in range(1, NETWORK_RETRIES + 1):
        try:
            logger.info("BOT ENTERED POLLING")
            await dispatcher.start_polling(
                bot,
                allowed_updates=allowed_updates,
                polling_timeout=POLLING_TIMEOUT_SECONDS,
            )
            logger.warning("BOT POLLING STOPPED")
            return
        except Exception as exc:
            if isinstance(exc, TelegramAPIError) and not is_network_error(exc):
                logger.error("Polling stopped with Telegram API error: %s", exc)
                return

            if not is_network_error(exc):
                logger.exception("Polling failed with a non-network error")
                return

            logger.warning(
                "Polling network error on attempt %s/%s: %r",
                attempt,
                NETWORK_RETRIES,
                exc,
            )
            if attempt < NETWORK_RETRIES:
                await asyncio.sleep(NETWORK_RETRY_DELAY_SECONDS)

    logger.error("Polling was not started after %s network attempts.", NETWORK_RETRIES)


async def main() -> None:
    configure_logging()
    logger.info("BOT STARTING")

    database: Database | None = None
    bot: Bot | None = None

    try:
        if sys.version_info < (3, 11):
            logger.error("Python 3.11+ is required, current version is %s", sys.version.split()[0])
            return

        settings = load_settings()
        logger.info("CONFIG LOADED")
        if log_configuration_errors(settings):
            return
        log_token_diagnostics(settings)
        proxy_url = get_env_proxy_url()
        if proxy_url:
            logger.info("TELEGRAM NETWORK: using proxy from environment: %s", proxy_url)
        else:
            logger.warning("TELEGRAM NETWORK: no proxy found in environment; direct TCP 443 must be available.")

        database = Database(settings.db_path)
        await database.init()
        logger.info("DB INIT OK: %s", settings.db_path)

        bot = create_bot(settings)
        dispatcher = create_dispatcher(database, settings)

        bot_info = await retry_network_call("bot.get_me", bot.get_me)
        if bot_info is None:
            logger.error("Bot polling was not started because Telegram API is unavailable.")
            return
        logger.info("GET_ME SUCCESS: id=%s username=@%s", bot_info.id, bot_info.username)

        webhook_deleted = await retry_network_call(
            "bot.delete_webhook",
            lambda: bot.delete_webhook(drop_pending_updates=True),
        )
        if webhook_deleted is None:
            logger.error("Bot polling was not started because webhook cleanup failed.")
            return
        logger.info("WEBHOOK CLEARED")

        await run_polling_with_retry(dispatcher, bot)
    except Exception as exc:
        if isinstance(exc, TelegramUnauthorizedStop):
            logger.error("EXIT SAFE: Unauthorized means BOT_TOKEN is invalid or loaded from the wrong env source.")
        elif isinstance(exc, StartupStop):
            logger.error("EXIT SAFE")
        elif isinstance(exc, TelegramAPIError):
            logger.error("Bot startup stopped with Telegram API error: %s", exc)
        elif is_network_error(exc):
            logger.error("Bot startup stopped with network error: %r", exc)
        else:
            logger.exception("Bot startup failed with an unexpected error")
    finally:
        if database is not None:
            await database.close()
            logger.info("DATABASE CLOSED")
        if bot is not None:
            await bot.session.close()
            logger.info("BOT SESSION CLOSED")


if __name__ == "__main__":
    asyncio.run(main())
