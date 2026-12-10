import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import discord

from main import GBRPBot, COGS, GUILD, python_command_keys, registered_command_keys
from python_bot.cogs.police import Police


class StartupTests(unittest.IsolatedAsyncioTestCase):
    def test_python_keys_match_registered_cogs(self):
        self.assertEqual(python_command_keys(), {
            ("atualizar", "rg"), ("painel", "whitelist"), ("sessao",),
            ("funcional",), ("rg",), ("rg-editar",), ("rg-apagar",), ("rg-verificar",), ("painel-rg",), ("historico",),
            ("banco", "consultar"), ("cassino",), ("comunicado", "criar"), ("empresa", "banco"),
            ("faccao", "consultar"), ("painel", "policiais"),
            ("judicial", "bloquear-conta"), ("judicial", "desbloquear-conta"), ("judicial", "processos"),
            ("painel", "adm"), ("painel", "banco", "staff"), ("painel", "documentos"),
            ("painel", "punicao"), ("painel", "ticket"),
        })
        sub = SimpleNamespace(name="ticket", type=discord.AppCommandOptionType.subcommand, options=[])
        panel = SimpleNamespace(name="painel", type=discord.AppCommandType.chat_input, options=[sub])
        self.assertEqual(registered_command_keys([panel]), {("painel", "ticket")})

    async def test_startup_preserves_legacy_commands_and_mixed_groups(self):
        legacy = SimpleNamespace(name="legado", type=discord.AppCommandType.chat_input, options=[])
        sub = SimpleNamespace(name="pendente", type=discord.AppCommandOptionType.subcommand, options=[])
        panel = SimpleNamespace(name="painel", type=discord.AppCommandType.chat_input, options=[sub])
        await self.check_startup([legacy, panel], {path[0] for path in python_command_keys()} - {"painel"})

    async def test_startup_loads_and_syncs_python_cogs(self):
        await self.check_startup([], {path[0] for path in python_command_keys()})

    async def test_old_police_group_is_removed_only_after_the_new_panel_is_published(self):
        sub = SimpleNamespace(name="consultar", type=discord.AppCommandOptionType.subcommand, options=[])
        group = SimpleNamespace(name="policial", type=discord.AppCommandType.chat_input,
                                options=[sub], delete=AsyncMock())
        store = AsyncMock()
        store.read.return_value = {"rgs": {}}
        actions = []

        async def publish(_, __, payload):
            if payload["name"] == "painel":
                self.assertIn("policiais", {option["name"] for option in payload["options"]})
                actions.append("publish")

        async def retire():
            actions.append("delete")

        group.delete.side_effect = retire
        async with GBRPBot(store) as bot:
            with patch.object(bot.tree, "fetch_commands", AsyncMock(return_value=[group])), patch.object(
                bot.http, "upsert_guild_command", AsyncMock(side_effect=publish),
            ):
                await bot.setup_hook()
        self.assertEqual(actions, ["publish", "delete"])

    async def test_old_police_group_survives_new_panel_sync_failure(self):
        sub = SimpleNamespace(name="consultar", type=discord.AppCommandOptionType.subcommand, options=[])
        group = SimpleNamespace(name="policial", type=discord.AppCommandType.chat_input,
                                options=[sub], delete=AsyncMock())
        store = AsyncMock()
        store.read.return_value = {"rgs": {}}

        async def publish(_, __, payload):
            if payload["name"] == "painel":
                raise discord.HTTPException(Mock(status=503), "Discord indisponível")

        async with GBRPBot(store) as bot:
            with patch.object(bot.tree, "fetch_commands", AsyncMock(return_value=[group])), patch.object(
                bot.http, "upsert_guild_command", AsyncMock(side_effect=publish),
            ), self.assertLogs("GBRP.Bot", level="ERROR"):
                await bot.setup_hook()
        group.delete.assert_not_awaited()

    async def test_session_sync_retires_only_the_expected_groups_after_publish(self):
        for failure in (False, True):
            with self.subTest(sync_failure=failure):
                retired = []

                def group(name, *paths):
                    options = [SimpleNamespace(name=path, type=discord.AppCommandOptionType.subcommand, options=[])
                               for path in paths]
                    return SimpleNamespace(name=name, type=discord.AppCommandType.chat_input,
                                           options=options, delete=AsyncMock())

                old_ssu = group("ssu", "on", "off")
                old_vote = group("votacao", "manual", "cancelar")
                unrelated = group("legado", "outro")

                async def publish(_, __, payload):
                    if payload["name"] == "sessao":
                        if failure:
                            raise discord.HTTPException(Mock(status=503), "Discord indisponível")
                        retired.append("sessao")

                async def delete():
                    retired.append("delete")

                for command in (old_ssu, old_vote):
                    command.delete.side_effect = delete

                store = AsyncMock()
                store.read.return_value = {"rgs": {}}
                async with GBRPBot(store) as bot:
                    with patch.object(bot.tree, "fetch_commands", AsyncMock(side_effect=[[old_ssu, old_vote, unrelated], []])), patch.object(
                        bot.http, "upsert_guild_command", AsyncMock(side_effect=publish),
                    ), self.assertLogs("GBRP.Bot", level="INFO"):
                        await bot.setup_hook()
                self.assertEqual(retired, [] if failure else ["sessao", "delete", "delete"])
                unrelated.delete.assert_not_awaited()

    async def test_startup_checks_global_session_groups_and_preserves_unrelated_options(self):
        def option(name):
            return SimpleNamespace(name=name, type=discord.AppCommandOptionType.subcommand, options=[])

        keep = option("status")
        old_ssu = SimpleNamespace(name="ssu", type=discord.AppCommandType.chat_input, guild_id=None,
                                  options=[option("on"), option("off"), keep], delete=AsyncMock(), edit=AsyncMock())
        old_vote = SimpleNamespace(name="votacao", type=discord.AppCommandType.chat_input, guild_id=None,
                                   options=[option("manual"), option("cancelar")], delete=AsyncMock())
        unrelated = SimpleNamespace(name="painel", type=discord.AppCommandType.chat_input, guild_id=None,
                                    options=[option("rg")], delete=AsyncMock(), edit=AsyncMock())
        fetch = AsyncMock(side_effect=[[], [old_ssu, old_vote, unrelated]])
        store = AsyncMock()
        store.read.return_value = {"rgs": {}}
        async with GBRPBot(store) as bot:
            with patch.object(bot.tree, "fetch_commands", fetch), patch.object(bot.http, "upsert_guild_command", AsyncMock()):
                await bot.setup_hook()

        self.assertEqual(fetch.await_args_list[0].kwargs, {"guild": GUILD})
        self.assertEqual(fetch.await_args_list[1].kwargs, {})
        old_ssu.edit.assert_awaited_once_with(options=[keep])
        old_ssu.delete.assert_not_awaited()
        old_vote.delete.assert_awaited_once()
        unrelated.delete.assert_not_awaited()
        unrelated.edit.assert_not_awaited()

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
                with self.assertLogs("GBRP.Bot", level="INFO") as captured:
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
