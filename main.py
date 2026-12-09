"""Start the native Python GBRP bot."""

import asyncio
import logging
import os

import discord
from discord.ext import commands

from python_bot.cogs.discipline import Discipline
from python_bot.cogs.documents import Documents
from python_bot.cogs.police import Police
from python_bot.cogs.rg import RG
from python_bot.cogs.rg_photo import RGPhoto
from python_bot.cogs.ssu import SSU
from python_bot.cogs.whitelist import Whitelist
from python_bot.config import DatabaseSettings, GUILD_ID
from python_bot.storage import MySQLStorage

GUILD = discord.Object(id=GUILD_ID)
COGS = (RG, RGPhoto, SSU, Whitelist, Police, Discipline, Documents)
log = logging.getLogger(__name__)


def command_paths(command, prefix=()):
    path = (*prefix, command.name)
    if isinstance(command, discord.app_commands.Group):
        return {key for child in command.commands for key in command_paths(child, path)}
    return {path}


def python_command_keys():
    return {
        path
        for cog in COGS
        for command in cog.__cog_app_commands__
        for path in command_paths(
            command, (cog.__cog_group_name__,) if cog.__cog_is_app_commands_group__ else ()
        )
    }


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


class GBRPCommandTree(discord.app_commands.CommandTree):
    async def on_error(self, interaction, error):
        if isinstance(error, discord.app_commands.CommandNotFound) and interaction.guild_id == GUILD_ID:
            if not interaction.response.is_done():
                await interaction.response.send_message(
                    "Este comando ainda não está disponível na versão Python do bot.",
                    ephemeral=True,
                )
            return
        await super().on_error(interaction, error)


class GBRPBot(commands.Bot):
    def __init__(self, store: MySQLStorage):
        intents = discord.Intents.default()
        intents.members = True
        intents.message_content = True
        super().__init__(
            command_prefix=commands.when_mentioned, intents=intents,
            help_command=None, allowed_mentions=discord.AllowedMentions.none(), tree_cls=GBRPCommandTree,
        )
        self.store = store

    async def setup_hook(self):
        log.info("Inicializando GBRP. MySQL conectado.")
        self.failed_cogs = []
        for cog in COGS:
            try:
                await self.add_cog(cog(self, self.store), guild=GUILD)
            except Exception:
                self.failed_cogs.append(cog.__name__)
                log.exception("Falha ao carregar cog %s.", cog.__name__)
            else:
                log.info("Cog carregado: %s.", cog.__name__)
        if not self.cogs:
            raise RuntimeError("Nenhum cog foi carregado. Confira os erros de inicialização no log.")

        local = self.tree.get_commands(guild=GUILD, type=discord.AppCommandType.chat_input)
        available = {path for command in local for path in command_paths(command)}
        active = registered_command_keys(await self.tree.fetch_commands(guild=GUILD))
        missing = active - available
        protected_groups = {path[0] for path in missing}
        if missing:
            names = ", ".join("/" + " ".join(command) for command in sorted(missing))
            log.warning("Comandos ainda sem implementação Python, preservados no Discord: %s.", names)

        synced = 0
        for command in local:
            if command.name in protected_groups:
                continue
            try:
                await self.http.upsert_guild_command(self.application_id, GUILD.id, command.to_dict(self.tree))
            except discord.HTTPException:
                log.exception("Falha ao sincronizar /%s.", command.name)
            else:
                synced += 1
        log.info("%d comandos Python sincronizados. Grupos legados preservados.", synced)

    async def on_ready(self):
        log.info(
            "GBRP inicializado como %s. Cogs ativos: %s. Falhas de carregamento: %s.",
            self.user, ", ".join(self.cogs), ", ".join(self.failed_cogs) or "nenhuma",
        )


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
