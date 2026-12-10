import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import discord

from python_bot.cogs.rg import CharacterError
from python_bot.cogs.tickets import (
    GUILD_ID, SUPPORT, PublicPanel, TicketButton, Tickets, channel_name, reserve_ticket, ticket_card,
    tickets, transcript_component_text,
)
from python_bot.panel_ui import panel_layout

OWNER = "111111111111111111"


class TicketTests(unittest.TestCase):
    def test_names_use_category_prefix_and_safe_username(self):
        self.assertEqual(channel_name("denuncia", "Àrthur RP!", OWNER), "report-arthur-rp")
        self.assertEqual(channel_name("outros", "user", OWNER), "outros-user")
        self.assertEqual(channel_name("tecnico", "🎮", OWNER), f"suporte-{OWNER}")
        self.assertLessEqual(len(channel_name("apelacao", "word " * 50, OWNER)), 100)

    def test_limit_uses_existing_data_and_allows_other_categories(self):
        state = {"ticketsV42": {"next": 19, "items": {
            "19": {"id": "19", "owner": int(OWNER), "cat": "denuncia", "state": "closed"},
        }}}
        row = reserve_ticket(state, OWNER, "outros", "Outro assunto")
        self.assertEqual(row["id"], "20")
        with self.assertRaisesRegex(CharacterError, "GBRP-0020"):
            reserve_ticket(state, OWNER, "outros", "Envio simultâneo")
        row["state"] = "failed"
        self.assertEqual(reserve_ticket(state, OWNER, "outros", "Tentativa recuperada")["id"], "21")
        self.assertEqual(reserve_ticket(state, OWNER, "denuncia", "Nova denúncia")["id"], "22")
        self.assertEqual(tickets(state)["items"]["19"]["state"], "closed")

    def test_opening_card_has_category_identity_and_staff_controls(self):
        row = reserve_ticket({}, OWNER, "denuncia", "Motivo da denúncia")
        row.update(state="open")
        card = ticket_card(row)
        self.assertIn("DENÚNCIAS", card.title)
        self.assertIn(f"`{OWNER}`", card.description)
        self.assertIn("prints ou vídeos", card.description)
        self.assertEqual({field.name: field.value for field in card.fields}["📄 Solicitação"], "Motivo da denúncia")
        resolved = ticket_card({**row, "state": "closed"})
        self.assertNotEqual(resolved.colour, card.colour)
        self.assertEqual(resolved.title, card.title)
        self.assertIsNotNone(card.timestamp)
        self.assertTrue(TicketButton("rename", row["id"]).item.custom_id.startswith("t42:rename:"))


    def test_transcript_keeps_the_visible_component_text(self):
        card = discord.Embed(title="Atendimento", description="Solicitação")
        card.set_thumbnail(url="https://example.com/usuario.png")
        card.add_field(name="Status", value="Aberto")
        layout = panel_layout(card)
        received = [discord.components.Container(layout.to_components()[0], None)]
        self.assertEqual(list(transcript_component_text(received)),
                         ["# Atendimento", "Solicitação", "**Status** • Aberto"])


class TicketOpeningTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.state = {}

        async def update(transform):
            return transform(self.state)

        self.categories = {
            1580243524643721437: Mock(spec=discord.CategoryChannel),
            1580243901200081078: Mock(spec=discord.CategoryChannel),
            1580244051444375552: Mock(spec=discord.CategoryChannel),
            1580244175490650232: Mock(spec=discord.CategoryChannel),
        }
        channel = SimpleNamespace(id=123, send=AsyncMock(return_value=SimpleNamespace(id=456)))
        self.guild = SimpleNamespace(
            get_channel=self.categories.get, create_text_channel=AsyncMock(return_value=channel),
            default_role=Mock(), me=Mock(), roles=[],
        )
        user = Mock(id=int(OWNER), display_avatar=SimpleNamespace(url=None))
        user.name = "Arthur"
        self.interaction = SimpleNamespace(guild_id=GUILD_ID, channel_id=SUPPORT, guild=self.guild, user=user)
        self.cog = Tickets(None, SimpleNamespace(update=update, read=AsyncMock(return_value=self.state)))
        check_delays = patch("python_bot.cogs.tickets.CHANNEL_CHECK_DELAYS", (0, 0, 0))
        check_delays.start()
        self.addCleanup(check_delays.stop)

    async def test_public_category_waits_for_confirmation_before_opening_the_form(self):
        panel = PublicPanel(self.cog)
        panel.control._values = ["denuncia"]
        self.interaction.response = SimpleNamespace(
            is_done=lambda: False, send_message=AsyncMock(), send_modal=AsyncMock(),
        )
        await panel.open(self.interaction)
        self.guild.create_text_channel.assert_not_awaited()
        self.interaction.response.send_modal.assert_not_awaited()
        payload = self.interaction.response.send_message.await_args.kwargs
        self.assertTrue(payload["ephemeral"])
        self.assertTrue(await payload["view"].interaction_check(self.interaction))
        button = next(item for item in payload["view"].walk_children()
                      if isinstance(item, discord.ui.Button) and item.label == "Abrir ticket")
        await button.callback(self.interaction)
        self.interaction.response.send_modal.assert_awaited_once()
        self.guild.create_text_channel.assert_not_awaited()

    async def test_each_ticket_opens_in_its_own_private_category(self):
        for kind, category_id in (
            ("denuncia", 1580243524643721437), ("apelacao", 1580243901200081078),
            ("tecnico", 1580244051444375552), ("outros", 1580244175490650232),
        ):
            with self.subTest(kind=kind):
                row = await self.cog.open_ticket(self.interaction, kind, "Solicitação")
                options = self.guild.create_text_channel.await_args.kwargs
                self.assertIs(options["category"], self.categories[category_id])
                self.assertFalse(options["overwrites"][self.guild.default_role].view_channel)
                self.assertTrue(options["overwrites"][self.interaction.user].view_channel)
                welcome = self.guild.create_text_channel.return_value.send.await_args.kwargs
                allowed = welcome["allowed_mentions"].to_dict()
                expected_roles = [1531410607939649568, 1531410769223221289]
                self.assertEqual(allowed["roles"], expected_roles)
                self.assertNotIn("everyone", allowed["parse"])
                for role_id in expected_roles:
                    self.assertIn(f"<@&{role_id}>", welcome["view"].children[0].content)
                self.assertEqual(row["cat"], kind)
                self.assertEqual(row["state"], "open")

        self.categories.clear()
        self.guild.create_text_channel.reset_mock()
        with self.assertLogs("GBRP", level="ERROR"), self.assertRaisesRegex(CharacterError, "indisponível"):
            await self.cog.open_ticket(self.interaction, "denuncia", "Solicitação")
        self.guild.create_text_channel.assert_not_awaited()

    async def test_missing_channel_releases_an_open_ticket_after_three_checks(self):
        old = reserve_ticket(self.state, OWNER, "denuncia", "Antigo")
        old.update(state="open", channel="222")
        missing = discord.NotFound(Mock(status=404), {"code": 10003, "message": "Unknown Channel"})
        self.cog.channel = AsyncMock(side_effect=missing)
        new = await self.cog.open_ticket(self.interaction, "denuncia", "Solicitação")
        self.assertEqual(self.cog.channel.await_count, 3)
        self.assertEqual(old["state"], "closed")
        self.assertTrue(old["closeChannelMissing"])
        self.assertEqual(new["id"], "2")

    async def test_retry_finds_live_channel_and_prevents_duplicate(self):
        old = reserve_ticket(self.state, OWNER, "denuncia", "Antigo")
        old.update(state="open", channel="222")
        missing = discord.NotFound(Mock(status=404), {"code": 10003, "message": "Unknown Channel"})
        self.cog.channel = AsyncMock(side_effect=[missing, SimpleNamespace(id=222)])
        with self.assertRaisesRegex(CharacterError, "<#222>"):
            await self.cog.open_ticket(self.interaction, "denuncia", "Solicitação")
        self.guild.create_text_channel.assert_not_awaited()
        self.assertEqual(old["state"], "open")

    async def test_restart_recovers_channel_created_before_id_was_saved(self):
        old = reserve_ticket(self.state, OWNER, "denuncia", "Antigo")
        channel = Mock(spec=discord.TextChannel, id=222, topic="GBRP-0001 • 🚨 Denúncias")
        self.guild.fetch_channels = AsyncMock(return_value=[channel])
        self.cog.refresh = AsyncMock()
        with self.assertRaisesRegex(CharacterError, "<#222>"):
            await self.cog.open_ticket(self.interaction, "denuncia", "Solicitação")
        self.assertEqual(old["state"], "open")
        self.assertEqual(old["channel"], "222")
        self.cog.refresh.assert_awaited_once()
        self.guild.create_text_channel.assert_not_awaited()

    async def test_discord_permission_error_preserves_the_existing_ticket(self):
        old = reserve_ticket(self.state, OWNER, "denuncia", "Antigo")
        old.update(state="open", channel="222")
        self.cog.channel = AsyncMock(side_effect=discord.Forbidden(Mock(status=403), "Missing Access"))
        with self.assertLogs("GBRP", level="ERROR"), self.assertRaisesRegex(CharacterError, "verificar"):
            await self.cog.open_ticket(self.interaction, "denuncia", "Solicitação")
        self.assertEqual(old["state"], "open")
        self.guild.create_text_channel.assert_not_awaited()
