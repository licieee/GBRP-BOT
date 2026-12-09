"""Start the native Python GBRP bot."""

import asyncio
import logging
import os

import discord
from discord.ext import commands

from python_bot.cogs.rg_photo import RGPhoto
from python_bot.cogs.ssu import SSU
from python_bot.cogs.whitelist import Whitelist
from python_bot.config import DatabaseSettings, GUILD_ID
from python_bot.storage import MySQLStorage

GUILD = discord.Object(id=GUILD_ID)
COGS = (RGPhoto, SSU, Whitelist)
log = logging.getLogger(__name__)


def python_command_keys():
    keys = set()
    for cog in COGS:
        group = cog.__cog_group_name__
        if cog.__cog_is_app_commands_group__:
            keys.update((group, command.name) for command in cog.__cog_app_commands__)
        else:
            for command in cog.__cog_app_commands__:
                if isinstance(command, discord.app_commands.Group):
                    keys.update((command.name, child.name) for child in command.commands)
                else:
                    keys.add((command.name,))
    return keys


def registered_command_keys(commands):
    keys = set()

    def visit(prefix, options):
        children = [opt for opt in options if opt.type in {
            discord.AppCommandOptionType.subcommand, discord.AppCommandOptionType.subcommand_group,
        }]
        if not children:
            keys.add(prefix)
        for option in children:
            visit((*prefix, option.name), getattr(option, "options", ()))

    for command in commands:
        if command.type is discord.AppCommandType.chat_input:
            visit((command.name,), command.options)
        else:
            keys.add((command.name,))
    return keys


class GBRPBot(commands.Bot):
    def __init__(self, store: MySQLStorage):
        intents = discord.Intents.default()
        intents.members = True
        intents.message_content = True
        super().__init__(
            command_prefix=commands.when_mentioned, intents=intents,
            help_command=None, allowed_mentions=discord.AllowedMentions.none(),
        )
        self.store = store

    async def setup_hook(self):
        active = registered_command_keys(await self.tree.fetch_commands(guild=GUILD))
        missing = active - python_command_keys()
        if missing:
            names = ", ".join("/" + " ".join(command) for command in sorted(missing))
            raise RuntimeError(f"Esta versão ainda não cobre os comandos ativos: {names}. Sincronização cancelada.")
        for cog in COGS:
            await self.add_cog(cog(self, self.store), guild=GUILD)
        synced = await self.tree.sync(guild=GUILD)
        log.info("%d comandos registrados na guilda GBRP.", len(synced))

    async def on_ready(self):
        log.info("Bot conectado como %s.", self.user)


async def run():
    token = os.environ.get("DISCORD_TOKEN")
    if not token:
        raise ValueError("Configure DISCORD_TOKEN nas variáveis de ambiente.")
    settings = DatabaseSettings.from_url(os.environ.get("DATABASE_URL", ""))
    async with MySQLStorage(settings) as store:
        async with GBRPBot(store) as bot:
            await bot.start(token)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    try:
        asyncio.run(run())
    except (ValueError, RuntimeError) as error:
        raise SystemExit(str(error)) from None
