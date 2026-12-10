"""Start the native Python GBRP bot."""

import asyncio
import logging
import os

import discord
from discord.ext import commands

from python_bot.cogs.announcements import Announcements
from python_bot.cogs.casino import Casino
from python_bot.cogs.discipline import Discipline, PENALTIES_BAN, PENALTIES_WARN
from python_bot.cogs.documents import Documents
from python_bot.cogs.economy import Economy
from python_bot.cogs.functional_publications import FunctionalPublications
from python_bot.cogs.image_reader import ImageReader
from python_bot.cogs.panels import Panels
from python_bot.cogs.police import Police
from python_bot.cogs.rg import RG
from python_bot.cogs.rg_photo import RGPhoto
from python_bot.cogs.rg_reminders import RGReminders
from python_bot.cogs.session import Session
from python_bot.cogs.tickets import Tickets, SUPPORT
from python_bot.cogs.whitelist import Whitelist
from python_bot.config import DatabaseSettings, GUILD_ID
from python_bot.storage import MySQLStorage
from python_bot.presentation import COMMUNITY
from python_bot.runtime_logging import configure_logging, console_block, install_asyncio_logger, interaction_failure

GUILD = discord.Object(id=GUILD_ID)
COGS = (RG, RGPhoto, RGReminders, Session, ImageReader, Whitelist, Police, Discipline, Documents, FunctionalPublications, Economy, Casino, Announcements, Tickets, Panels)
log = logging.getLogger("GBRP.Bot")
REPLACED_GROUPS = {
    "policial": (("painel", "policiais"), frozenset(
        (("policial", name) for name in ("consultar", "registrar", "editar", "excluir", "financeiro", "procurados", "sincronizar"))
    )),
    "ssu": (("sessao",), {("ssu", "on"), ("ssu", "off")}),
    "votacao": (("sessao",), {("votacao", "manual"), ("votacao", "cancelar")}),
}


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
            log.warning("[SLASH] Rota desconhecida: %s.", error)
            if not interaction.response.is_done():
                message = ("Este comando foi substituído por **/sessao**."
                           if error.name in {"ssu", "votacao"} else
                           "Este comando ainda não está disponível na versão Python do bot.")
                await interaction.response.send_message(message, ephemeral=True)
            return
        command = getattr(interaction.command, "qualified_name", "desconhecido")
        await interaction_failure(interaction, error, f"/{command}")


class GBRPBot(commands.Bot):
    def __init__(self, store: MySQLStorage):
        intents = discord.Intents(
            guilds=True, members=True, guild_messages=True, dm_messages=True,
            message_content=True, guild_reactions=True, dm_reactions=True,
        )
        super().__init__(
            command_prefix=commands.when_mentioned_or("$"), intents=intents,
            help_command=None, allowed_mentions=discord.AllowedMentions.none(), tree_cls=GBRPCommandTree,
        )
        self.store = store
        self.failed_cogs = []
        self.available_slash = 0
        self.synced_groups = 0

    async def setup_hook(self):
        log.info("Inicializando GBRP. MySQL conectado.")
        self.failed_cogs.clear()
        for cog in COGS:
            try:
                await self.add_cog(cog(self, self.store), guild=GUILD)
            except Exception:
                self.failed_cogs.append(cog.__name__)
                log.exception("Falha ao carregar cog %s.", cog.__name__)
            else:
                log.info("✓ Cog carregado: %s (%s).", cog.__name__, cog.__module__)
        if not self.cogs:
            raise RuntimeError("Nenhum cog foi carregado. Confira os erros de inicialização no log.")

        local = self.tree.get_commands(guild=GUILD, type=discord.AppCommandType.chat_input)
        available = {path for command in local for path in command_paths(command)}
        remote = await self.tree.fetch_commands(guild=GUILD)
        active = registered_command_keys(remote)
        replacements = []
        missing = active - available
        for command in remote:
            if command.type != discord.AppCommandType.chat_input or command.name not in REPLACED_GROUPS:
                continue
            replacement, expected = REPLACED_GROUPS[command.name]
            paths = registered_command_keys([command])
            obsolete = paths & expected
            if replacement in available and obsolete and (replacement == ("sessao",) or paths <= expected):
                replacements.append((command, replacement, obsolete))
                missing -= obsolete
        protected_groups = {path[0] for path in missing}
        if missing:
            names = ", ".join("/" + " ".join(command) for command in sorted(missing))
            log.warning("Comandos ainda sem implementação Python, preservados no Discord: %s.", names)

        registered = active.copy()
        synced = 0
        published = set()
        for command in local:
            if command.name in protected_groups:
                continue
            try:
                await self.http.upsert_guild_command(self.application_id, GUILD.id, command.to_dict(self.tree))
            except discord.HTTPException:
                log.exception("Falha ao sincronizar /%s.", command.name)
            else:
                paths = command_paths(command)
                registered = {path for path in registered if path[0] != command.name}
                registered.update(paths)
                synced += 1
                published.update(paths)
        for old_command, replacement, old_paths in replacements:
            if replacement in published and await self.retire_command(old_command, old_paths, scope="servidor"):
                registered -= old_paths
        if ("sessao",) in published:
            await self.retire_global_session_commands()
        self.synced_groups = synced
        self.available_slash = len(available & registered)
        log.info("%d grupos/comandos sincronizados, %d rotas Python registradas.", synced, self.available_slash)

    async def retire_command(self, command, obsolete, *, scope):
        paths = registered_command_keys([command])
        try:
            if paths == obsolete:
                await command.delete()
            else:
                options = [option for option in command.options if (command.name, option.name) not in obsolete]
                await command.edit(options=options)
        except discord.NotFound:
            return True
        except discord.HTTPException:
            log.exception("[SLASH] Falha ao remover rotas de /%s no escopo %s.", command.name, scope)
            return False
        for path in sorted(obsolete):
            log.info("[SLASH] /%s removido do escopo %s.", " ".join(path), scope)
        return True

    async def retire_global_session_commands(self):
        try:
            remote = await self.tree.fetch_commands()
        except discord.HTTPException:
            log.exception("[SLASH] Falha ao consultar comandos globais legados da sessão.")
            return
        for command in remote:
            if command.type != discord.AppCommandType.chat_input or command.name not in {"ssu", "votacao"}:
                continue
            obsolete = registered_command_keys([command]) & REPLACED_GROUPS[command.name][1]
            if obsolete:
                await self.retire_command(command, obsolete, scope="global")

    async def on_ready(self):
        latency = self.latency
        console_block(log, "🟢 GBRP inicializado no Discord", [
            ("Conectado como", self.user),
            ("Comunidade", COMMUNITY),
            ("Servidores", len(self.guilds)),
            ("Rotas slash online", self.available_slash),
            ("Latência", f"{latency * 1000:.0f} ms" if latency < float("inf") else "aguardando"),
            ("Cogs ativos", ", ".join(self.cogs)),
            ("Falhas nos cogs", ", ".join(self.failed_cogs) or "nenhuma"),
            ("Canais disciplinares", f"{PENALTIES_WARN} / {PENALTIES_BAN}"),
            ("Canal de suporte", SUPPORT),
        ])

    async def on_error(self, event, *args, **kwargs):
        log.exception("[EVENTO] Falha ao processar %s.", event)


async def run():
    install_asyncio_logger(asyncio.get_running_loop())
    token = os.environ.get("DISCORD_TOKEN")
    if not token:
        raise ValueError("Configure DISCORD_TOKEN nas variáveis de ambiente.")
    settings = DatabaseSettings.from_url(os.environ.get("DATABASE_URL", ""))
    async with MySQLStorage(settings) as store:
        state = await store.read()
        console_block(logging.getLogger("GBRP.Database"), "💾 MYSQL CONECTADO", [
            ("Motor", f"MySQL {await store.server_version()}"),
            ("Host / porta", f"{settings.host}:{settings.port}"),
            ("Base de dados", settings.database),
            ("Personagens", len(state.get("rgs", {}))),
            ("Contas bancárias", len(state.get("economia", {}).get("contas", {}))),
            ("Punições", len(state.get("disciplina", {}).get("registros", {}))),
        ])
        async with GBRPBot(store) as bot:
            await bot.start(token)


if __name__ == "__main__":
    configure_logging()
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        log.info("Encerramento solicitado.")
    except Exception:
        log.exception("[INICIALIZAÇÃO] O processo do bot foi encerrado por uma falha.")
        raise SystemExit(1) from None
