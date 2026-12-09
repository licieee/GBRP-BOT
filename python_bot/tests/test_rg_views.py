import io
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import discord

from python_bot.cogs.rg import RG, ReviewRG
from python_bot.cogs.rg_photo import RGPhoto, ReviewButton, rg_card
from python_bot.cogs.rg_views import publication_ids, rg_staff, update_publication
from python_bot.config import GUILD_ID, RG_REVIEW_CHANNEL, RG_STAFF_ROLES
from python_bot.tests.test_cogs import MemoryStore

KEY = "111111111111111111"
PHOTO = b"\x89PNG\r\n\x1a\nTEST"


class RGViewsTests(unittest.IsolatedAsyncioTestCase):
    async def test_identity_matches_classic_field_order_and_photo(self):
        card = rg_card({"numero": "RP-1", "nome": "Cidadão"}, KEY, None, image="attachment://foto.png")
        self.assertIsInstance(card, discord.Embed)
        self.assertIsNone(card.title)
        self.assertIsNone(card.footer.text)
        self.assertIn("[IDENTIDADE CIVIL]", card.description)
        self.assertIn("RP-1", card.description)
        self.assertIn("**Cidadão**", card.description)
        self.assertEqual([field.name for field in card.fields], [
            "🪪 Nº do RG", "🔢 CPF RP", "📅 Nascimento", "Gênero", "Nacionalidade", "Estado civil", "🩸 Tipo sanguíneo",
        ])
        self.assertTrue(all(field.inline for field in card.fields))
        self.assertEqual(card.image.url, "attachment://foto.png")

    async def test_reuses_existing_classic_publication(self):
        card = rg_card({"numero": "RP-1"}, KEY, None)
        message = SimpleNamespace(id=123, flags=discord.MessageFlags(), edit=AsyncMock())
        self.assertIs(await update_publication(message, card), message)
        self.assertIs(message.edit.await_args.kwargs["embed"], card)
        self.assertNotIn("attachments", message.edit.await_args.kwargs)

    async def test_reposts_v2_message_and_uploads_photo_as_classic_attachment(self):
        card = rg_card({"numero": "RP-1"}, KEY, None, image="https://cdn.example/foto.png")
        attachment = SimpleNamespace(url=card.image.url, filename="foto.png",
                                     to_file=AsyncMock(return_value=discord.File(io.BytesIO(PHOTO), filename="foto.png")))
        channel = SimpleNamespace(send=AsyncMock(return_value=SimpleNamespace(id=456)))
        message = SimpleNamespace(flags=discord.MessageFlags(components_v2=True),
                                  attachments=[attachment], channel=channel, edit=AsyncMock())
        self.assertEqual((await update_publication(message, card)).id, 456)
        self.assertEqual(card.image.url, "attachment://foto.png")
        self.assertNotIn("view", channel.send.await_args.kwargs)
        message.edit.assert_not_awaited()

    async def test_edit_rebinds_v2_publication_and_keeps_thread(self):
        original = dict(numero="RP-1", nome="Cidadão", cpf="100", thread_id="123", canal_id="124", msg_id="123")
        self.assertEqual(publication_ids(original), ("123", "123"))
        store = MemoryStore({"rgs": {KEY: original.copy()}})
        channel = SimpleNamespace(id=123)
        new = SimpleNamespace(id=456, channel=channel, jump_url="https://discord.com/channels/1/123/456")
        channel.send = AsyncMock(return_value=new)
        old = SimpleNamespace(id=123, channel=channel, components=[], embeds=[], attachments=[],
                              flags=discord.MessageFlags(components_v2=True), edit=AsyncMock())
        cog = RG(None, store)
        with patch("python_bot.cogs.rg.locate_publication", AsyncMock(return_value=(old, "ok"))):
            await cog.save_edit(KEY, original, {"nome": "Novo nome"}, None, None)
        saved = store.state["rgs"][KEY]
        self.assertEqual((saved["nome"], saved["thread_id"]), ("Novo nome", "123"))
        self.assertEqual(publication_ids(saved), ("123", "456"))
        self.assertIn(new.jump_url, old.edit.await_args.kwargs["view"].to_components()[0]["content"])

    async def test_approved_photo_rebinds_existing_v2_message(self):
        entry = dict(numero="RP-1", photoId="photo:1", filename="foto.png", publicar=True)
        store = MemoryStore({"rgs": {KEY: dict(numero="RP-1", nome="Cidadão", fotoAnexo="photo:1",
                                             canal_id="12", msg_id="123")},
                             "campanhaFotoRG": {"entries": {KEY: entry}}})
        store.read_attachment = AsyncMock(return_value=PHOTO)
        channel = SimpleNamespace(id=12)
        new = SimpleNamespace(id=456, channel=channel, jump_url="https://discord.com/channels/1/12/456")
        channel.send = AsyncMock(return_value=new)
        old = SimpleNamespace(id=123, channel=channel, flags=discord.MessageFlags(components_v2=True), edit=AsyncMock())
        channel.fetch_message = AsyncMock(return_value=old)
        cog = RGPhoto(SimpleNamespace(fetch_channel=AsyncMock(return_value=channel)), store)
        await cog.publish(KEY, entry)
        self.assertEqual(store.state["rgs"][KEY]["msg_id"], "456")
        self.assertFalse(store.state["campanhaFotoRG"]["entries"][KEY]["publicar"])
        self.assertEqual(channel.send.await_args.kwargs["embed"].image.url, "attachment://foto.png")

    async def test_review_buttons_and_staff_permissions_are_preserved(self):
        i = SimpleNamespace(guild_id=GUILD_ID, channel_id=RG_REVIEW_CHANNEL,
                            user=SimpleNamespace(roles=[]), message=object())
        for role_id in RG_STAFF_ROLES:
            i.user.roles = [SimpleNamespace(id=role_id)]
            self.assertTrue(rg_staff(i))
        i.guild_id = 1
        self.assertFalse(rg_staff(i))
        i.guild_id = GUILD_ID
        i.user.roles = [SimpleNamespace(id=1529658692004479127)]
        source = ReviewRG(SimpleNamespace(decide=AsyncMock()))
        self.assertTrue(await source.interaction_check(i))
        self.assertEqual([item.custom_id for item in source.children], ["rg_aprovar", "rg_negar"])
        await source.approve.callback(i)
        source.cog.decide.assert_awaited_once_with(i, i.message)
        update = ReviewButton("aprovar", KEY, "12345678-0000-0000-0000-000000000000")
        self.assertTrue(update.custom_id.startswith("rgfoto:aprovar:"))
