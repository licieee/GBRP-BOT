import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import discord

from python_bot.cogs.rg import CharacterError
from python_bot.cogs.tickets import GUILD_ID, SUPPORT, TicketButton, Tickets, channel_name, reserve_ticket, ticket_card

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
        with self.assertRaisesRegex(CharacterError, "GBRP-0019"):
            reserve_ticket(state, OWNER, "denuncia", "Mesmo assunto")
        row = reserve_ticket(state, OWNER, "outros", "Outro assunto")
        self.assertEqual(row["id"], "20")
        with self.assertRaisesRegex(CharacterError, "GBRP-0020"):
            reserve_ticket(state, OWNER, "outros", "Envio simultâneo")
        row["state"] = "failed"
        self.assertEqual(reserve_ticket(state, OWNER, "outros", "Tentativa recuperada")["id"], "21")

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


class TicketOpeningTests(unittest.IsolatedAsyncioTestCase):
    async def test_each_ticket_opens_in_its_own_private_category(self):
        state = {}

        async def update(transform):
            return transform(state)

        categories = {
            1580243524643721437: Mock(spec=discord.CategoryChannel),
            1580243901200081078: Mock(spec=discord.CategoryChannel),
            1580244051444375552: Mock(spec=discord.CategoryChannel),
            1580244175490650232: Mock(spec=discord.CategoryChannel),
        }
        channel = SimpleNamespace(id=123, send=AsyncMock(return_value=SimpleNamespace(id=456)))
        guild = SimpleNamespace(
            get_channel=categories.get, create_text_channel=AsyncMock(return_value=channel),
            default_role=Mock(), me=Mock(), roles=[],
        )
        user = Mock(id=int(OWNER), display_avatar=SimpleNamespace(url=None))
        user.name = "Arthur"
        interaction = SimpleNamespace(guild_id=GUILD_ID, channel_id=SUPPORT, guild=guild, user=user)
        cog = Tickets(None, SimpleNamespace(update=update))
        for kind, category_id in (
            ("denuncia", 1580243524643721437), ("apelacao", 1580243901200081078),
            ("tecnico", 1580244051444375552), ("outros", 1580244175490650232),
        ):
            with self.subTest(kind=kind):
                row = await cog.open_ticket(interaction, kind, "Solicitação")
                options = guild.create_text_channel.await_args.kwargs
                self.assertIs(options["category"], categories[category_id])
                self.assertFalse(options["overwrites"][guild.default_role].view_channel)
                self.assertTrue(options["overwrites"][user].view_channel)
                self.assertEqual(row["cat"], kind)
                self.assertEqual(row["state"], "open")

        categories.clear()
        guild.create_text_channel.reset_mock()
        with self.assertLogs("GBRP", level="ERROR"), self.assertRaisesRegex(CharacterError, "indisponível"):
            await cog.open_ticket(interaction, "denuncia", "Solicitação")
        guild.create_text_channel.assert_not_awaited()
