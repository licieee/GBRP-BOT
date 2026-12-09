import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import discord

from main import GBRPBot, GUILD, python_command_keys, registered_command_keys


class StartupTests(unittest.IsolatedAsyncioTestCase):
    def test_python_keys_match_registered_cogs(self):
        self.assertEqual(python_command_keys(), {
            ("atualizar", "rg"), ("painel", "whitelist"), ("ssu", "on"),
            ("ssu", "off"), ("votacao", "manual"), ("votacao", "cancelar"),
        })
        sub = SimpleNamespace(name="ticket", type=discord.AppCommandOptionType.subcommand, options=[])
        panel = SimpleNamespace(name="painel", type=discord.AppCommandType.chat_input, options=[sub])
        self.assertEqual(registered_command_keys([panel]), {("painel", "ticket")})

    async def test_startup_preserves_legacy_commands(self):
        legacy = SimpleNamespace(name="banco", type=discord.AppCommandType.chat_input, options=[])
        bot = GBRPBot(None)
        with patch.object(bot.tree, "fetch_commands", AsyncMock(return_value=[legacy])), patch.object(
            bot.tree, "sync", AsyncMock()
        ) as sync:
            with self.assertRaisesRegex(RuntimeError, "/banco"):
                await bot.setup_hook()
            sync.assert_not_awaited()

    async def test_startup_loads_and_syncs_python_cogs(self):
        bot = GBRPBot(None)
        with patch.object(bot.tree, "fetch_commands", AsyncMock(return_value=[])), patch.object(
            bot.tree, "sync", AsyncMock(return_value=[])
        ) as sync, patch.object(bot, "add_cog", AsyncMock()) as add_cog:
            await bot.setup_hook()
            self.assertEqual([type(args.args[0]).__name__ for args in add_cog.await_args_list], [
                "RGPhoto", "SSU", "Whitelist",
            ])
            sync.assert_awaited_once_with(guild=GUILD)
