import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import discord

from python_bot.cogs.document_dashboard import DENIED, PANEL_FOOTER, PANEL_STATE, dashboard_card
from python_bot.cogs.documents import INSTITUTIONS, Documents, register_functional
from python_bot.cogs.economy import PF
from python_bot.cogs.rg import CharacterError
from python_bot.cogs.rg_photo import slot_key
from python_bot.config import DOCUMENT_PANEL_CHANNEL_ID, FUNCTIONAL_CHANNEL_ID, GUILD_ID, HIGH_COMMAND_ROLE, STAFF_ROLES
from python_bot.panel_ui import panel_layout
from python_bot.tests.test_cogs import MemoryStore

OWNER = 111111111111111111
OPERATOR = 222222222222222222


class DocumentsDashboardTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.store = MemoryStore({
            "rgs": {str(OWNER): {"numero": "RG1", "nome": "Helena"}},
            "documentos": {},
        })
        self.roles = [SimpleNamespace(id=INSTITUTIONS["PF"][0]), SimpleNamespace(id=INSTITUTIONS["PC"][0])]
        self.guild = SimpleNamespace(id=GUILD_ID, fetch_member=AsyncMock(return_value=SimpleNamespace(bot=False, roles=self.roles)))
        self.audit = AsyncMock()
        self.channel = Mock(spec=discord.TextChannel)
        self.channel.id = DOCUMENT_PANEL_CHANNEL_ID
        self.channel.guild = self.guild
        self.message = SimpleNamespace(id=345, channel=self.channel, pinned=False, flags=discord.MessageFlags(components_v2=True),
                                       jump_url="https://discord.com/channels/1/2/345", edit=AsyncMock(), pin=AsyncMock())
        self.channel.send = AsyncMock(return_value=self.message)
        self.channel.fetch_message = AsyncMock(return_value=self.message)
        self.bot = SimpleNamespace(get_cog=lambda _: SimpleNamespace(audit=self.audit), add_view=Mock(),
                                   fetch_channel=AsyncMock(return_value=self.channel), user=SimpleNamespace(id=999))
        self.cog = Documents(self.bot, self.store)

    def interaction(self, *role_ids, user=OPERATOR, source=None, guild_id=GUILD_ID):
        return SimpleNamespace(
            guild=self.guild, guild_id=guild_id, channel_id=source.channel.id if source else DOCUMENT_PANEL_CHANNEL_ID,
            user=SimpleNamespace(id=user, roles=[SimpleNamespace(id=r) for r in role_ids]),
            response=SimpleNamespace(send_message=AsyncMock(), send_modal=AsyncMock(), edit_message=AsyncMock(),
                                     defer=AsyncMock(), is_done=lambda: False),
            message=source, edit_original_response=AsyncMock(),
        )

    async def test_automatic_publication_is_persistent_and_updates_same_message(self):
        await self.cog.cog_load()
        self.bot.add_view.assert_called_once_with(self.cog.panel)
        await asyncio.gather(self.cog.on_ready(), self.cog.on_ready())
        self.channel.send.assert_awaited_once()
        self.message.pin.assert_awaited_once()
        card = self.channel.send.await_args.kwargs["view"]
        self.assertEqual(card.to_components()[0]["accent_color"], 0x1F3A70)
        self.assertTrue(card.is_persistent())
        labels = {c.label for c in card.walk_children() if isinstance(c, discord.ui.Button)}
        self.assertEqual(labels, {"Emitir porte", "Emitir funcional", "Cadastrar", "Gerenciar documentos",
                                  "Consultar cadastros", "Atualizar", "Instruções"})
        self.assertEqual(self.store.state[PANEL_STATE]["mensagem"], str(self.message.id))
        restarted = Documents(self.bot, self.store)
        await restarted.on_ready()
        actor = self.interaction(HIGH_COMMAND_ROLE, source=self.message)
        await restarted.dashboard(actor)
        self.channel.send.assert_awaited_once()
        self.message.edit.assert_awaited_once()
        actor.response.defer.assert_awaited_once_with(ephemeral=True, thinking=True)

    async def test_previous_panel_is_retired_after_replacement_is_saved(self):
        old_channel = Mock(spec=discord.TextChannel)
        old_channel.id, old_channel.guild = FUNCTIONAL_CHANNEL_ID, self.guild
        old_layout = panel_layout(dashboard_card(), self.cog.panel)
        old = SimpleNamespace(id=888, author=self.bot.user, channel=old_channel, pinned=True,
                              flags=discord.MessageFlags(components_v2=True),
                              components=[discord.components.Container(old_layout.to_components()[0], None)],
                              edit=AsyncMock(), unpin=AsyncMock())
        old_channel.fetch_message = AsyncMock(return_value=old)
        self.bot.fetch_channel.side_effect = lambda code: self.channel if code == self.channel.id else old_channel
        self.store.state[PANEL_STATE] = {"canal": str(old_channel.id), "mensagem": str(old.id), "tentativa": True}

        async def verify_redirect(**kwargs):
            self.assertEqual(self.store.state[PANEL_STATE]["destino"], str(DOCUMENT_PANEL_CHANNEL_ID))
            self.assertIn(f"<#{DOCUMENT_PANEL_CHANNEL_ID}>", str(kwargs["view"].to_components()))
            self.assertFalse(any(isinstance(part, discord.ui.Button) for part in kwargs["view"].walk_children()))

        old.edit.side_effect = verify_redirect
        await self.cog.on_ready()
        self.channel.send.assert_awaited_once()
        old.unpin.assert_awaited_once()
        old.edit.assert_awaited_once()
        self.assertFalse(await self.cog.panel.interaction_check(self.interaction(HIGH_COMMAND_ROLE, source=old)))
        self.assertTrue(await self.cog.panel.interaction_check(self.interaction(HIGH_COMMAND_ROLE, source=self.message)))
        await self.cog.on_ready()
        self.channel.send.assert_awaited_once()

    async def test_forum_creates_one_pinned_topic_and_refreshes_its_starter(self):
        forum, thread = Mock(spec=discord.ForumChannel), Mock(spec=discord.Thread)
        forum.id, forum.guild = DOCUMENT_PANEL_CHANNEL_ID, self.guild
        forum.flags = SimpleNamespace(require_tag=False)
        thread.id, thread.parent_id, thread.archived = 543, forum.id, False
        thread.flags = SimpleNamespace(pinned=False)
        thread.edit, thread.fetch_message = AsyncMock(), AsyncMock(return_value=self.message)
        self.message.channel = thread
        self.bot.fetch_channel.side_effect = lambda code: forum if code == forum.id else thread
        forum.create_thread = AsyncMock(return_value=SimpleNamespace(message=self.message))
        await self.cog.on_ready()
        self.assertTrue(forum.create_thread.await_args.kwargs["view"].is_persistent())
        thread.edit.assert_awaited_once_with(pinned=True, reason="Central de documentos GBRP")
        await self.cog.dashboard(self.interaction(HIGH_COMMAND_ROLE))
        forum.create_thread.assert_awaited_once()
        self.message.edit.assert_awaited_once()

    async def test_recovers_the_message_when_discord_sent_it_before_database_commit(self):
        await self.cog.on_ready()
        self.store.state[PANEL_STATE] = {"tentativaDestino": str(DOCUMENT_PANEL_CHANNEL_ID)}
        view = panel_layout(dashboard_card(), self.cog.panel)
        self.message.author = self.bot.user
        self.message.components = [discord.components.Container(view.to_components()[0], None)]
        self.assertTrue(any(getattr(part, "content", "") == f"-# {PANEL_FOOTER}"
                            for part in self.message.components[0].children))

        async def history(**_):
            yield self.message

        self.channel.history = history
        await Documents(self.bot, self.store).on_ready()
        self.channel.send.assert_awaited_once()
        self.message.edit.assert_awaited_once()
        self.assertEqual(self.store.state[PANEL_STATE]["mensagem"], "345")

    async def test_only_high_command_can_use_buttons_and_forms(self):
        denied = [(PF,), (next(iter(STAFF_ROLES)),), ()]
        await self.cog.on_ready()
        panel = self.cog.panel
        for roles in denied:
            with self.subTest(roles=roles):
                outsider = self.interaction(*roles, source=self.message)
                await self.cog.dashboard(outsider)
                outsider.response.send_message.assert_awaited_once_with(DENIED, ephemeral=True)
                self.assertFalse(await panel.interaction_check(outsider))
        self.assertFalse(await panel.interaction_check(self.interaction(HIGH_COMMAND_ROLE, source=self.message, guild_id=0)))
        authorized = self.interaction(HIGH_COMMAND_ROLE, source=self.message)
        self.assertTrue(await panel.interaction_check(authorized))
        await panel.permit.callback(authorized)
        sent = authorized.response.send_message.await_args.kwargs
        self.assertTrue(sent["ephemeral"])
        authorized.response.edit_message.assert_not_awaited()
        original = panel_layout(dashboard_card(), panel)
        self.assertIn("Emitir funcional", str(original.to_components()))
        authorized.user.roles.clear()
        self.assertFalse(await sent["view"].interaction_check(authorized))

    async def test_permit_selection_binds_the_exact_rg_until_commit(self):
        actor = self.interaction(HIGH_COMMAND_ROLE)
        await self.cog.select_permit_profile(actor, OWNER)
        view = actor.response.edit_message.await_args.kwargs["view"]
        choose = next(item for item in view.walk_children()
                      if isinstance(item, discord.ui.Button) and item.label.startswith("Personagem 1"))
        await choose.callback(actor)
        modal = actor.response.send_modal.await_args.args[0]
        self.assertEqual(set(modal.fields), {"dias", "motivo"})
        select = next(item for item in modal.walk_children() if isinstance(item, discord.ui.Select))
        self.assertEqual((select.min_values, select.max_values, select.required), (1, 2, True))
        self.assertEqual([option.label for option in select.options], ["Colt M1911", "Beretta M9"])
        select._values = ["beretta_m9"]
        self.store.state["rgs"][str(OWNER)]["numero"] = "RG2"
        with self.assertRaisesRegex(CharacterError, "aprovado e atual"):
            await modal.callback(actor, {"dias": "30", "motivo": "Fundamentação RP"})
        self.assertFalse(self.store.state["documentos"])
        self.store.state["rgs"][str(OWNER)]["numero"] = "RG1"
        await modal.callback(actor, {"dias": "30", "motivo": "Fundamentação RP"})
        permit, = self.store.state["documentos"].values()
        self.assertEqual(permit["armas"], ["beretta_m9"])

    async def test_permit_issue_and_status_change_register_audit(self):
        actor = self.interaction(HIGH_COMMAND_ROLE)
        await self.cog.open_issue_form(actor, target=(str(OWNER), "RG1"))
        issue = actor.response.send_modal.await_args.args[0]
        actor.response.is_done = lambda: True
        values = {"dias": "30", "motivo": "Fundamentação RP"}
        with self.assertRaisesRegex(CharacterError, "Selecione um ou os dois modelos"):
            await issue.callback(actor, values)
        self.assertFalse(self.store.state["documentos"])
        payload = issue.to_dict()["components"]
        fields = {field.custom_id: values[name] for name, field in issue.fields.items()}
        for label in payload:
            component = label["component"]
            if component["type"] == 3:
                component["values"] = ["beretta_m9", "colt_m1911"]
            else:
                component["value"] = fields[component["custom_id"]]
        await issue._scheduled_task(actor, payload, {})
        permit = next(row for row in self.store.state["documentos"].values() if row["tipo"] == "porte")
        self.assertEqual(permit["armas"], ["colt_m1911", "beretta_m9"])
        self.audit.assert_awaited_once()
        actor.edit_original_response.assert_awaited_once()
        self.assertIn("Colt M1911, Beretta M9", str(actor.edit_original_response.await_args.kwargs["view"].to_components()))

        await self.cog.open_manage_form(actor, selected=(permit["id"], "suspender"))
        manage = actor.response.send_modal.await_args.args[0]
        actor.user.roles.clear()
        with self.assertRaisesRegex(CharacterError, "sem autorização"):
            await manage.callback(actor, {"dias": "3", "motivo": "Teste RP"})
        actor.user.roles.append(SimpleNamespace(id=HIGH_COMMAND_ROLE))
        await manage.callback(actor, {"dias": "3", "motivo": "Teste RP"})
        self.assertEqual(self.store.state["documentos"][permit["id"]]["status"], "suspenso")
        self.assertEqual(self.store.state["documentos"][permit["id"]]["armas"], ["colt_m1911", "beretta_m9"])
        self.assertEqual(self.audit.await_count, 2)

    async def test_register_and_issue_use_one_role_one_rg_and_one_record(self):
        uid = slot_key(OWNER, 2)
        self.store.state["rgs"][uid] = {"numero": "RG2", "nome": "Joana"}
        actor = self.interaction(HIGH_COMMAND_ROLE)
        await self.cog.open_functional_form(actor, OWNER, "PF", uid, "RG2", "register")
        register = actor.response.send_modal.await_args.args[0]
        await register.callback(actor, {"motivo": "Vínculo voluntário RP"})
        self.assertEqual(self.store.state["v41Institucional"][str(OWNER)]["escolhas"]["PF"]["uid"], uid)
        self.assertFalse(self.store.state["documentos"])

        await self.cog.open_functional_form(actor, OWNER, "PF", uid, "RG2", "functional")
        issue = actor.response.send_modal.await_args.args[0]
        self.roles.pop(0)
        with self.assertRaisesRegex(CharacterError, "cargo institucional"):
            await issue.callback(actor, {"motivo": "Emissão no RP"})
        self.roles.append(SimpleNamespace(id=PF))
        await issue.callback(actor, {"motivo": "Emissão no RP"})
        await issue.callback(actor, {"motivo": "Emissão repetida"})
        record, = self.store.state["documentos"].values()
        self.assertEqual((record["uid"], record["rg"], record["emissor"]), (uid, "RG2", str(OPERATOR)))
        self.audit.assert_awaited_once()
        self.assertEqual(self.store.backups[-1]["documentos"][record["id"]]["uid"], uid)

    async def test_register_cannot_move_a_live_legacy_functional_to_the_second_character(self):
        self.store.state["rgs"][slot_key(OWNER, 2)] = {"numero": "RG2", "nome": "Joana"}
        self.store.state["documentos"]["OLD"] = {
            "id": "OLD", "uid": str(OWNER), "rg": "RG1", "tipo": "funcional",
            "instituicao": "Polícia Federal", "status": "ativo",
        }
        with self.assertRaisesRegex(CharacterError, "outro personagem"):
            await self.store.update(lambda state: register_functional(
                state, OWNER, {PF}, "PF", slot_key(OWNER, 2), "RG2", str(OPERATOR), "Teste", issue=True,
            ))
        self.assertEqual(list(self.store.state["documentos"]), ["OLD"])
