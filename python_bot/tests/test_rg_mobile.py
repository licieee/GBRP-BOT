import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import discord

from python_bot.cogs.rg_photo import MAX_BYTES, RGPhoto, slot_key
from python_bot.config import GUILD_ID
from python_bot.tests.test_cogs import MemoryStore

USER = 111111111111111111
KEY = slot_key(USER, 2)
PNG = b"\x89PNG\r\n\x1a\nTEST"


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
        self.cog = RGPhoto(SimpleNamespace(get_guild=lambda _: self.guild), self.store)
        self.clock = patch("python_bot.cogs.rg_photo.timestamp", return_value=1)
        self.clock.start()
        self.addCleanup(self.clock.stop)

    def message(self, size=len(PNG), prompt=22):
        return SimpleNamespace(guild=None, author=self.user, channel=self.dm, reference=SimpleNamespace(message_id=prompt),
                               attachments=[SimpleNamespace(size=size, read=AsyncMock(return_value=PNG))])

    async def test_dm_accepts_only_reply_to_prompt_and_keeps_review_flow(self):
        callback = self.cog.atualizar_rg.callback
        await callback(self.cog, self.i, personagem=discord.app_commands.Choice(name="Personagem 2", value=2))
        self.user.send.assert_awaited_once()
        self.assertIn("Personagem 2", self.user.send.await_args.args[0])
        self.assertEqual(self.store.state["campanhaFotoRG"]["entries"][KEY]["status"], "aguardando")
        await self.cog.on_message(self.message(prompt=99))
        self.review.send.assert_not_awaited()
        await self.cog.on_message(self.message(size=MAX_BYTES + 1))
        self.review.send.assert_not_awaited()
        self.assertIn(USER, self.cog._uploads)
        await self.cog.on_message(self.message())
        self.review.send.assert_awaited_once()
        self.assertEqual(self.guild.fetch_member.await_count, 2)
        self.guild.fetch_member.assert_awaited_with(USER)
        self.assertNotIn(USER, self.cog._uploads)
        self.assertEqual(self.store.state["campanhaFotoRG"]["entries"][KEY]["status"], "pendente")
        self.assertIn("aprovação", self.dm.send.await_args.args[0])

    async def test_direct_attachment_still_works(self):
        await self.cog.atualizar_rg.callback(self.cog, self.i, foto=self.message().attachments[0])
        self.user.send.assert_not_awaited()
        self.review.send.assert_awaited_once()
        self.assertEqual(self.store.state["campanhaFotoRG"]["entries"][KEY]["status"], "pendente")

    async def test_pending_dm_cannot_update_a_replaced_rg(self):
        await self.cog.atualizar_rg.callback(self.cog, self.i)
        self.store.state["rgs"][KEY]["numero"] = "RG-NOVO"
        self.store.state["campanhaFotoRG"]["entries"][KEY]["numero"] = "RG-NOVO"
        await self.cog.on_message(self.message())
        self.review.send.assert_not_awaited()
        self.assertIn("mudou", self.dm.send.await_args.args[0])
