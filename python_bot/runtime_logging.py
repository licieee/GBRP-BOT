"""Discloud console formatting and centralized interaction errors."""

import asyncio
import logging
import os
import re
import sys
from contextlib import contextmanager
from datetime import datetime
from urllib.parse import unquote, urlsplit
from zoneinfo import ZoneInfo

import discord

LOG = logging.getLogger("GBRP")
ZONE = ZoneInfo("America/Sao_Paulo")
MYSQL_URL = re.compile(r"(?i)(mysql(?:\+[\w-]+)?://[^\s:/@]+:)[^\s]+@")
OPTIONAL_CLIENT_MESSAGES = frozenset(
    f"{package} is not installed, voice will NOT be supported" for package in ("PyNaCl", "davey")
)


class ConsoleFormatter(logging.Formatter):
    def __init__(self, environment):
        super().__init__("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
        url = environment.get("DATABASE_URL", "")
        try:
            password = unquote(urlsplit(url).password or "")
        except ValueError:
            password = ""
        self.secrets = sorted(
            {value for value in (environment.get("DISCORD_TOKEN"), url, password)
             if value and len(value) >= 4}, key=len, reverse=True,
        )

    def formatTime(self, record, datefmt=None):
        return datetime.fromtimestamp(record.created, ZONE).strftime("%Y-%m-%d %H:%M:%S %z")

    def format(self, record):
        text = super().format(record)
        text = MYSQL_URL.sub(r"\1****@", text)
        for value in self.secrets:
            text = text.replace(value, "****")
        return text


def configure_logging():
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(ConsoleFormatter(os.environ))
    handler.addFilter(lambda entry: not (
        entry.name == "discord.client" and entry.getMessage() in OPTIONAL_CLIENT_MESSAGES
    ))
    logging.basicConfig(level=logging.INFO, handlers=[handler], force=True)
    logging.getLogger("mysql.connector").setLevel(logging.WARNING)


def console_block(logger, title, rows):
    line = "═" * 64
    text = [line, title, line]
    text.extend(f"• {label:<20} : {value}" for label, value in rows)
    text.append(line)
    logger.info("\n%s", "\n".join(text))


def install_asyncio_logger(loop: asyncio.AbstractEventLoop):
    def log_loop_error(_loop, context):
        error = context.get("exception")
        LOG.error(
            "[ASYNC] %s", context.get("message", "Falha em tarefa assíncrona"),
            exc_info=(type(error), error, error.__traceback__) if error else None,
        )
    loop.set_exception_handler(log_loop_error)


def report_interaction(interaction, error, location):
    cause = getattr(error, "original", error)
    LOG.error(
        "[DISCORD] %s | interação=%s | guilda=%s | canal=%s",
        location, interaction.id, interaction.guild_id, interaction.channel_id,
        exc_info=(type(cause), cause, cause.__traceback__),
    )


async def interaction_failure(interaction, error, location):
    report_interaction(interaction, error, location)
    text = f"Não foi possível concluir esta ação. Protocolo: `{interaction.id}`."
    try:
        if interaction.response.is_done():
            await interaction.followup.send(text, ephemeral=True)
        else:
            await interaction.response.send_message(text, ephemeral=True)
    except discord.HTTPException:
        LOG.warning("Não foi possível responder à interação %s.", interaction.id, exc_info=True)


class LoggedView(discord.ui.View):
    async def on_error(self, interaction, error, item):
        await interaction_failure(interaction, error, f"{type(self).__name__}.{type(item).__name__}")


class LoggedModal(discord.ui.Modal):
    async def on_error(self, interaction, error):
        await interaction_failure(interaction, error, type(self).__name__)


@contextmanager
def log_discord_failure(logger, operation):
    """Log a best-effort Discord operation that callers can safely continue without."""
    try:
        yield
    except discord.HTTPException:
        logger.warning("%s", operation, exc_info=True)
