import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

import discord

from python_bot.cogs.rg import ReviewRG
from python_bot.cogs.rg_photo import ReviewButton, rg_card
from python_bot.cogs.rg_views import edit_card, rg_staff
from python_bot.config import GUILD_ID, RG_REVIEW_CHANNEL, RG_STAFF_ROLES


class RGViewsTests(unittest.IsolatedAsyncioTestCase):
    async def test_card_uses_native_media_gallery_and_keeps_review_ids(self):
        card = rg_card({"numero": "RP-1", "nome": "Cidadão"}, "111111111111111111",
                       "Atualização de foto do RG", image="attachment://foto.png")
        card.legacy_controls(ReviewRG(SimpleNamespace()))
        components = card.to_components()[0]["components"]
        self.assertTrue(card.has_components_v2())
        self.assertIn("[IDENTIDADE CIVIL]", components[0]["content"])
        self.assertIn("RP-1", components[0]["content"])
        self.assertIn("Nº do RG", components[2]["content"])
        media = next(part for part in components if part["type"] == 12)
        self.assertEqual(media["items"][0]["media"]["url"], "attachment://foto.png")
        buttons = next(part for part in components if part["type"] == 1)["components"]
        self.assertEqual([button["custom_id"] for button in buttons], ["rg_aprovar", "rg_negar"])
        update = ReviewButton("aprovar", "111111111111111111", "12345678-0000-0000-0000-000000000000")
        self.assertTrue(update.custom_id.startswith("rgfoto:aprovar:"))

    async def test_migrates_legacy_message_and_preserves_the_attachment(self):
        card = rg_card({"numero": "RP-1"}, "111111111111111111", "Registro Geral")
        attachments = [SimpleNamespace(id=321)]
        message = SimpleNamespace(flags=discord.MessageFlags(), attachments=attachments, edit=AsyncMock())
        await edit_card(message, card)
        first = message.edit.await_args.kwargs
        self.assertIs(first["view"], card)
        self.assertEqual(first["attachments"], attachments)
        self.assertEqual(first["embeds"], [])
        self.assertIsNone(first["content"])
        message.flags.components_v2 = True
        await edit_card(message, card)
        self.assertNotIn("embeds", message.edit.await_args.kwargs)
        self.assertNotIn("content", message.edit.await_args.kwargs)

    async def test_roles_are_scoped_to_the_rg_module_and_server(self):
        i = SimpleNamespace(guild_id=GUILD_ID, channel_id=RG_REVIEW_CHANNEL,
                            user=SimpleNamespace(roles=[]))
        for id_ in RG_STAFF_ROLES:
            i.user.roles = [SimpleNamespace(id=id_)]
            self.assertTrue(rg_staff(i))
        i.guild_id = 1
        self.assertFalse(rg_staff(i))
        i.guild_id = GUILD_ID
        i.user.roles = [SimpleNamespace(id=1529658692004479127)]
        source = ReviewRG(SimpleNamespace(decide=AsyncMock()))
        msg = object()
        i.message = msg
        card = rg_card({"numero": "RP-1"}, "111111111111111111", "Cadastro")
        card.legacy_controls(source)
        approve = next(item for item in card.walk_children() if getattr(item, "label", "") == "Aprovar")
        await approve.callback(i)
        source.cog.decide.assert_awaited_once_with(i, msg)
