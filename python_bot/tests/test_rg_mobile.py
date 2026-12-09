import io
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import discord
from PIL import Image

from python_bot.cogs.rg_photo import MAX_BYTES, RGPhoto, slot_key
from python_bot.config import GUILD_ID
from python_bot.tests.test_cogs import MemoryStore

USER = 111111111111111111
KEY = slot_key(USER, 2)
CHARACTER = discord.app_commands.Choice(name="Personagem 2", value=2)
with io.BytesIO() as fixture:
    Image.new("RGB", (20, 20), "blue").save(fixture, "PNG")
    PNG = fixture.getvalue()


class MobileRGTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.store = MemoryStore({
            "rgs": {KEY: {"numero": "RG-2", "nome": "Personagem"}},
            "campanhaFotoRG": {"entries": {KEY: {"numero": "RG-2", "status": "aguardando"}}},
        })
        self.store.save_attachment = AsyncMock()
        self.review = SimpleNamespace(
            permissions_for=lambda _: SimpleNamespace(view_channel=False),
            send=AsyncMock(return_value=SimpleNamespace(id=30)),
        )
        self.guild = SimpleNamespace(get_channel=lambda _: self.review, default_role=object(), fetch_member=AsyncMock())
        self.dm = SimpleNamespace(id=11, send=AsyncMock())
        self.user = SimpleNamespace(id=USER, bot=False, send=AsyncMock(return_value=SimpleNamespace(id=22, channel=self.dm)))
        self.i = SimpleNamespace(user=self.user, guild_id=GUILD_ID, guild=self.guild,
                                 response=SimpleNamespace(defer=AsyncMock(), is_done=lambda: True),
                                 edit_original_response=AsyncMock())
        self.cog = RGPhoto(SimpleNamespace(get_guild=lambda _: self.guild, get_cog=lambda _: None), self.store)
        self.clock = patch("python_bot.cogs.rg_photo.timestamp", return_value=1)
        self.clock.start()
        self.addCleanup(self.clock.stop)

    def message(self, size=len(PNG), prompt=22):
        return SimpleNamespace(guild=None, author=self.user, channel=self.dm, reference=SimpleNamespace(message_id=prompt),
                               content="", attachments=[SimpleNamespace(size=size, id=51, read=AsyncMock(return_value=PNG))])

    async def test_dm_accepts_photo_without_reply_and_rejects_other_prompt(self):
        callback = self.cog.atualizar_rg.callback
        await callback(self.cog, self.i, personagem=CHARACTER)
        self.i.response.defer.assert_awaited_once_with(ephemeral=True)
        self.user.send.assert_awaited_once()
        self.assertIn("Personagem 2", self.user.send.await_args.args[0])
        self.assertIn("Enviei as instruções na DM", self.i.edit_original_response.await_args.kwargs["content"])
        self.assertEqual(self.store.state["campanhaFotoRG"]["entries"][KEY]["status"], "aguardando")
        await self.cog.on_message(self.message(prompt=99))
        self.review.send.assert_not_awaited()
        await self.cog.on_message(self.message(size=MAX_BYTES + 1))
        self.review.send.assert_not_awaited()
        self.assertIn(USER, self.cog._uploads)
        valid = self.message()
        valid.reference = None
        await self.cog.on_message(valid)
        self.review.send.assert_awaited_once()
        self.assertEqual(self.guild.fetch_member.await_count, 2)
        self.guild.fetch_member.assert_awaited_with(USER)
        self.assertNotIn(USER, self.cog._uploads)
        self.assertEqual(self.store.state["campanhaFotoRG"]["entries"][KEY]["status"], "pendente")
        self.assertIn("aprovação", self.dm.send.await_args.args[0])

    async def test_command_only_requires_character_and_ignores_photo_in_server(self):
        parameters = self.cog.atualizar_rg.parameters
        self.assertEqual([(p.name, p.required) for p in parameters], [("personagem", True)])
        await self.cog.atualizar_rg.callback(self.cog, self.i, personagem=CHARACTER)
        message = self.message()
        message.guild = self.guild
        await self.cog.on_message(message)
        message.attachments[0].read.assert_not_awaited()
        self.review.send.assert_not_awaited()

    async def test_closed_dm_returns_private_guidance_and_invalidates_previous_prompt(self):
        await self.cog.atualizar_rg.callback(self.cog, self.i, personagem=CHARACTER)
        self.user.send.side_effect = discord.Forbidden(SimpleNamespace(status=403, reason="Forbidden"),
                                                      {"code": 50007, "message": "Cannot send messages to this user"})
        with self.assertLogs("python_bot.cogs.rg_photo", level="WARNING"):
            await self.cog.atualizar_rg.callback(self.cog, self.i, personagem=CHARACTER)
        self.i.response.defer.assert_awaited_with(ephemeral=True)
        guidance = self.i.edit_original_response.await_args.kwargs["content"]
        self.assertIn("Mensagens diretas", guidance)
        self.assertIn("/atualizar rg", guidance)
        self.assertNotIn(USER, self.cog._uploads)
        self.assertEqual(self.store.state["campanhaFotoRG"]["entries"][KEY]["status"], "aguardando")

    async def test_pending_dm_cannot_update_a_replaced_rg(self):
        await self.cog.atualizar_rg.callback(self.cog, self.i, personagem=CHARACTER)
        self.store.state["rgs"][KEY]["numero"] = "RG-NOVO"
        self.store.state["campanhaFotoRG"]["entries"][KEY]["numero"] = "RG-NOVO"
        await self.cog.on_message(self.message())
        self.review.send.assert_not_awaited()
        self.assertIn("mudou", self.dm.send.await_args.args[0])

    async def test_accepts_valid_photo_with_different_discord_metadata_size(self):
        await self.cog.atualizar_rg.callback(self.cog, self.i, personagem=CHARACTER)
        with self.assertLogs("python_bot.cogs.rg_photo", level="INFO") as captured:
            await self.cog.on_message(self.message(size=len(PNG) + 30))
        self.assertIn("Imagem válida com tamanho diferente", "\n".join(captured.output))
        self.review.send.assert_awaited_once()

    async def test_retries_cached_photo_when_original_is_truncated(self):
        item = self.message().attachments[0]
        item.url, item.proxy_url = "https://example.com/source", "https://example.com/cache"
        item.read.side_effect = [PNG[:45], PNG]
        with self.assertLogs("python_bot.cogs.rg_photo", level="WARNING") as captured:
            self.assertEqual(await self.cog.read_photo(item), PNG)
        self.assertIn("Imagem rejeitada", "\n".join(captured.output))
        self.assertEqual([call.kwargs for call in item.read.await_args_list], [{"use_cached": False}, {"use_cached": True}])

    async def test_corrupt_image_stays_out_of_review_and_is_logged(self):
        await self.cog.atualizar_rg.callback(self.cog, self.i, personagem=CHARACTER)
        message = self.message()
        message.attachments[0].read.return_value = PNG[:45]
        with self.assertLogs("python_bot.cogs.rg_photo", level="WARNING") as captured:
            await self.cog.on_message(message)
        self.assertIn("recebido=45", "\n".join(captured.output))
        self.assertIn("danificada", self.dm.send.await_args.args[0])
        self.review.send.assert_not_awaited()

    async def test_active_evidence_draft_requires_explicit_reply_for_rg(self):
        await self.cog.atualizar_rg.callback(self.cog, self.i, personagem=CHARACTER)
        self.cog.bot.get_cog = lambda _: SimpleNamespace(evidence=SimpleNamespace(captures=lambda _: True))
        item = self.message()
        item.reference = None
        self.assertFalse(self.cog.captures_upload(item))
        self.assertTrue(self.cog.captures_upload(self.message()))
