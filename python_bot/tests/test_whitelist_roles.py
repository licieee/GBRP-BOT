import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import discord

from python_bot.cogs.whitelist import UNVERIFIED, VERIFIED, Whitelist, review_embed
from python_bot.tests.test_cogs import MemoryStore

OWNER = "111111111111111111"


class WhitelistRoleTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.store = MemoryStore({"pendentes": {OWNER: "7"}})
        self.cog = Whitelist(None, self.store)
        self.verified = SimpleNamespace(id=VERIFIED, name="Verificado")
        self.new_unverified = SimpleNamespace(id=8, name="Não Verificado")
        self.old_unverified = SimpleNamespace(id=UNVERIFIED, name="Aguardando verificação")
        self.whitelist = SimpleNamespace(id=9, name="Whitelist")
        self.member = SimpleNamespace(id=int(OWNER), roles=[self.new_unverified, self.old_unverified, self.whitelist],
                                      send=AsyncMock())
        self.member.get_role = lambda role_id: next((role for role in self.member.roles if role.id == role_id), None)

        async def add(role, **kwargs):
            self.member.roles.append(role)

        async def remove(*roles, **kwargs):
            for role in roles:
                self.member.roles.remove(role)

        self.member.add_roles = AsyncMock(side_effect=add)
        self.member.remove_roles = AsyncMock(side_effect=remove)
        self.interaction = SimpleNamespace(
            guild=SimpleNamespace(get_role=lambda _: self.verified, fetch_member=AsyncMock(return_value=self.member)),
            message=SimpleNamespace(id=7, flags=discord.MessageFlags(), embeds=[review_embed(OWNER, ["Resposta"])],
                                    edit=AsyncMock()),
            user=SimpleNamespace(mention="<@123>"),
            response=SimpleNamespace(defer=AsyncMock(), is_done=lambda: True),
            edit_original_response=AsyncMock(),
        )

    async def test_approval_replaces_unverified_but_keeps_other_roles(self):
        with patch("python_bot.cogs.whitelist.is_staff", return_value=True):
            from python_bot.cogs.whitelist import REVIEW_CHANNEL
            self.interaction.channel_id = REVIEW_CHANNEL
            await self.cog.decide(self.interaction, True)
        self.assertEqual(self.member.roles, [self.whitelist, self.verified])
        self.assertEqual(self.store.state["pendentes"], {})
        self.member.send.assert_awaited_once()

    async def test_discord_failure_preserves_request_and_retry_finishes_role_change(self):
        remove = self.member.remove_roles.side_effect
        self.member.remove_roles.side_effect = discord.Forbidden(Mock(status=403), {"code": 50013, "message": "Missing Permissions"})
        with patch.object(self.cog, "review_identity", return_value=(OWNER, self.interaction.message)):
            with self.assertLogs("GBRP", level="WARNING"):
                await self.cog.decide(self.interaction, True)
            self.assertEqual(self.store.state["pendentes"], {OWNER: "7"})
            self.member.send.assert_not_awaited()
            self.member.remove_roles.side_effect = remove
            await self.cog.decide(self.interaction, True)
        self.member.add_roles.assert_awaited_once()
        self.assertEqual(self.member.roles, [self.whitelist, self.verified])
        self.assertEqual(self.store.state["pendentes"], {})
