import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import discord

from main import GBRPBot, COGS, GUILD, python_command_keys, registered_command_keys
from python_bot.cogs.police import Police


class StartupTests(unittest.IsolatedAsyncioTestCase):
    def test_python_keys_match_registered_cogs(self):
        self.assertEqual(python_command_keys(), {
            ("atualizar", "rg"), ("painel", "whitelist"), ("ssu", "on"),
            ("ssu", "off"), ("votacao", "manual"), ("votacao", "cancelar"),
            ("funcional",), ("rg",), ("rg-editar",), ("rg-apagar",), ("rg-verificar",), ("painel-rg",), ("historico",),
            ("policial", "consultar"), ("policial", "editar"), ("policial", "excluir"),
            ("policial", "procurados"), ("policial", "registrar"), ("policial", "sincronizar"),
        })
        sub = SimpleNamespace(name="ticket", type=discord.AppCommandOptionType.subcommand, options=[])
        panel = SimpleNamespace(name="painel", type=discord.AppCommandType.chat_input, options=[sub])
        self.assertEqual(registered_command_keys([panel]), {("painel", "ticket")})

    async def test_startup_preserves_legacy_commands_and_mixed_groups(self):
        legacy = SimpleNamespace(name="banco", type=discord.AppCommandType.chat_input, options=[])
        sub = SimpleNamespace(name="ticket", type=discord.AppCommandOptionType.subcommand, options=[])
        panel = SimpleNamespace(name="painel", type=discord.AppCommandType.chat_input, options=[sub])
        await self.check_startup([legacy, panel], {"atualizar", "ssu", "votacao", "historico", "policial", "funcional",
                                                   "rg", "painel-rg", "rg-editar", "rg-apagar", "rg-verificar"})

    async def test_startup_loads_and_syncs_python_cogs(self):
        await self.check_startup([], {"atualizar", "ssu", "votacao", "painel", "historico", "policial", "funcional",
                                      "rg", "painel-rg", "rg-editar", "rg-apagar", "rg-verificar"})

    async def test_unported_command_gets_ephemeral_reply(self):
        bot = GBRPBot(None)
        response = SimpleNamespace(is_done=lambda: False, send_message=AsyncMock())
        interaction = SimpleNamespace(guild_id=GUILD.id, response=response)
        error = discord.app_commands.CommandNotFound("banco", [])
        await bot.tree.on_error(interaction, error)
        response.send_message.assert_awaited_once_with(
            "Este comando ainda não está disponível na versão Python do bot.", ephemeral=True,
        )

    async def test_cog_failure_is_logged_and_remaining_cogs_start(self):
        store = AsyncMock()
        store.read.return_value = {"rgs": {}, "campanhaFotoRG": {"entries": {}}}
        async with GBRPBot(store) as bot:
            with patch.object(bot.tree, "fetch_commands", AsyncMock(return_value=[])), patch.object(
                bot.http, "upsert_guild_command", AsyncMock()
            ) as upsert, patch.object(Police, "cog_load", AsyncMock(side_effect=RuntimeError("falha de teste"))):
                with self.assertLogs("main", level="INFO") as captured:
                    await bot.setup_hook()
                    await bot.on_ready()
                self.assertIn("Falha ao carregar cog Police", "\n".join(captured.output))
                self.assertIn("GBRP inicializado", "\n".join(captured.output))
                self.assertEqual(bot.failed_cogs, ["Police"])
                self.assertIn("RG", bot.cogs)
                self.assertNotIn("policial", {call.args[2]["name"] for call in upsert.await_args_list})

    async def check_startup(self, existing, published):
        store = AsyncMock()
        store.read.return_value = {"rgs": {}, "campanhaFotoRG": {"entries": {}}}
        async with GBRPBot(store) as bot:
            with patch.object(bot.tree, "fetch_commands", AsyncMock(return_value=existing)), patch.object(
                bot.tree, "sync", AsyncMock()
            ) as bulk_sync, patch.object(bot.http, "upsert_guild_command", AsyncMock()) as upsert:
                await bot.setup_hook()
                self.assertEqual({call.args[2]["name"] for call in upsert.await_args_list}, published)
                self.assertEqual(set(bot.cogs), {cog.__name__ for cog in COGS})
                bulk_sync.assert_not_awaited()
