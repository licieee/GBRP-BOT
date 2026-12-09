import asyncio
import json
import unittest
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import discord
from discord.webhook.async_ import interaction_message_response_params

from python_bot.cogs.announcement_payload import (
    DEFAULT_COLOUR, AnnouncementError, announcement_payload, new_spec, validate_url,
)
from python_bot.cogs.announcements import DRAFT_TTL, MAX_DRAFTS, AnnouncementModal, Announcements, Draft
from python_bot.config import GUILD_ID

ADMIN = 1530234582639841330
ROLE = 1529614704891138129
PNG = b"\x89PNG\r\n\x1a\nTEST"


class AnnouncementTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.bot_member = object()
        self.permissions = discord.Permissions(view_channel=True, send_messages=True, attach_files=True,
                                               mention_everyone=True)
        self.bot_permissions = discord.Permissions(view_channel=True, send_messages=True, attach_files=True,
                                                   mention_everyone=True)
        self.role = SimpleNamespace(id=ROLE, mentionable=False)
        self.guild = SimpleNamespace(id=GUILD_ID, me=self.bot_member, get_role=lambda key: self.role if key == ROLE else None)
        self.message = SimpleNamespace(id=987, jump_url="https://discord.com/channels/1/2/987")
        self.channel = SimpleNamespace(
            id=789, guild=self.guild, type=discord.ChannelType.news,
            permissions_for=lambda member: self.bot_permissions if member is self.bot_member else self.permissions,
            send=AsyncMock(return_value=self.message),
        )
        self.guild.fetch_channel = AsyncMock(return_value=self.channel)
        self.guild.get_channel = lambda key: self.channel if key == self.channel.id else None
        self.saved = {"comunicadosOficiais": {"legado": {"id": "legado", "message": "9"}}}
        self.files = {}

        async def update(fn, *, attachments=None):
            updated = deepcopy(self.saved)
            fn(updated)
            self.saved = updated
            self.files.update(attachments or {})

        self.store = SimpleNamespace(update=AsyncMock(side_effect=update))
        self.cog = Announcements(None, self.store)

    def interaction(self, *, roles=(ADMIN,), user=10, guild=GUILD_ID):
        response = SimpleNamespace(send_message=AsyncMock(), edit_message=AsyncMock(), defer=AsyncMock(),
                                   send_modal=AsyncMock())
        response.is_done = lambda: bool(response.defer.await_count)
        return SimpleNamespace(
            user=SimpleNamespace(id=user, roles=[SimpleNamespace(id=role) for role in roles]),
            guild=self.guild, guild_id=guild, response=response, followup=SimpleNamespace(send=AsyncMock()),
            edit_original_response=AsyncMock(),
        )

    async def open(self, *, banner=None):
        i = self.interaction()
        await self.cog.create.callback(self.cog, i, self.channel, banner)
        draft = next(iter(self.cog.drafts.values()))
        return draft, i

    async def edit(self, draft, action, fields):
        i = self.interaction()
        await self.cog.submit(i, draft.key, draft.revision, action, fields)
        return i

    async def test_private_editor_exact_rows_and_modal_prefill(self):
        draft, i = await self.open()
        i.response.defer.assert_awaited_once_with(ephemeral=True, thinking=True)
        editor = i.edit_original_response.await_args.kwargs
        self.assertEqual(editor["embed"].title, "📢 Editor de comunicados | Gramado")
        self.assertIn("**Cor:** #107D1F", editor["embed"].description)
        self.assertEqual([[b["label"] for b in row["components"]] for row in editor["view"].to_components()], [
            ["Título e texto", "Banner / cor / menção", "Adicionar seção", "Divisor"],
            ["Adicionar botão", "Desfazer seção/divisor", "Remover último botão"],
            ["Pré-visualizar", "Publicar", "Cancelar"],
        ])
        i = await self.edit(draft, "title", {"title": "Aviso", "body": "Leia com atenção."})
        self.assertEqual(draft.revision, 1)
        self.assertIn("**Título:** Aviso", i.response.edit_message.await_args.kwargs["embed"].description)
        modal = AnnouncementModal(self.cog, draft, "title")
        self.assertEqual(modal.inputs["title"].default, "Aviso")
        self.assertEqual(modal.inputs["body"].default, "Leia com atenção.")
        self.channel.send.assert_not_awaited()

    async def test_editor_buttons_dispatch_and_reject_stale_revisions(self):
        draft, opened = await self.open()
        view = opened.edit_original_response.await_args.kwargs["view"]
        divider = next(item for item in view.children if item.action == "divider")
        i = self.interaction()
        i.client = SimpleNamespace(get_cog=lambda _: self.cog)
        await divider.callback(i)
        self.assertEqual(draft.spec["blocks"], [{"type": "divider"}])
        revision = draft.revision
        await divider.callback(i)
        self.assertIn("desatualizado", i.response.send_message.await_args.args[0])
        self.assertEqual(draft.revision, revision)
        new = i.response.edit_message.await_args.kwargs["view"]
        title = next(item for item in new.children if item.action == "title")
        await title.callback(i)
        self.assertEqual(i.response.send_modal.await_args.args[0].custom_id, f"comv2:title:{draft.key}:{revision}")

    async def test_payload_v2_banner_order_dividers_footer_flags_and_controlled_ping(self):
        role_mention = f"<@&{ROLE}>"
        spec = new_spec() | dict(title="Aviso", body=f"Corpo @everyone {role_mention}", mention=str(ROLE),
                               blocks=[dict(type="section", title="Abertura", body="Um"),
                                       dict(type="section", title="Avisos", body="Dois"), dict(type="divider")],
                               links=[dict(label="Detalhes", url="https://example.com")])
        result = announcement_payload(spec, (PNG, ".png"), preview=True)
        top = result["view"].to_components()
        self.assertEqual(result["allowed_mentions"].to_dict(), {"parse": []})
        self.assertEqual(top[0], {"type": 10, "content": role_mention})
        self.assertEqual(top[1]["accent_color"], DEFAULT_COLOUR)
        components = top[1]["components"]
        self.assertEqual([component["type"] for component in components], [12, 10, 10, 10, 14, 1, 14, 10])
        self.assertEqual(components[0]["items"][0]["media"]["url"], "attachment://banner.png")
        self.assertNotIn(role_mention, components[1]["content"])
        self.assertNotIn("@everyone", components[1]["content"])
        self.assertEqual(components[5]["components"][0]["style"], 5)
        self.assertNotIn("custom_id", components[5]["components"][0])
        params = interaction_message_response_params(
            type=4, flags=discord.MessageFlags(ephemeral=True), view=result["view"],
            files=result["files"], allowed_mentions=result["allowed_mentions"],
        )
        envelope = next(item["value"] for item in params.multipart if item["name"] == "payload_json")
        data = json.loads(envelope)["data"]
        self.assertEqual(data["flags"], 32768 | 64)
        self.assertNotIn("embeds", data)
        self.assertNotIn("content", data)
        result["files"][0].close()
        result = announcement_payload(spec, None)
        self.assertEqual(result["allowed_mentions"].to_dict(), {"roles": [ROLE], "parse": []})

    async def test_appearance_preserves_replaces_and_clears_banner(self):
        banner = SimpleNamespace(size=len(PNG), read=AsyncMock(return_value=PNG))
        draft, _ = await self.open(banner=banner)
        appearance = dict(bannerUrl="", color="#123456", mention=f"<@&{ROLE}>", footer="Fundação GBRP")
        await self.edit(draft, "appearance", appearance)
        self.assertEqual(draft.media, (PNG, ".png"))
        self.assertEqual(draft.spec["color"], 0x123456)
        self.assertEqual(draft.spec["mention"], str(ROLE))
        await self.edit(draft, "appearance", appearance | {"bannerUrl": "https://example.com/banner.png"})
        self.assertIsNone(draft.media)
        self.assertEqual(draft.spec["bannerUrl"], "https://example.com/banner.png")
        await self.edit(draft, "appearance", appearance | {"bannerUrl": "", "footer": ""})
        self.assertEqual(draft.spec["bannerUrl"], "")
        self.assertEqual(draft.spec["footer"], "")
        draft.media = (PNG, ".png")
        await self.edit(draft, "appearance", appearance | {"bannerUrl": "REMOVER"})
        self.assertIsNone(draft.media)

    async def test_permission_and_size_rejections(self):
        for guild, roles, channel in ((None, (ADMIN,), self.channel), (GUILD_ID, (), self.channel),
                                      (GUILD_ID, (ADMIN,), SimpleNamespace(type=discord.ChannelType.voice))):
            i = self.interaction(guild=guild, roles=roles)
            await self.cog.create.callback(self.cog, i, channel)
            i.response.send_message.assert_awaited_once()
        i = self.interaction()
        bad = SimpleNamespace(size=len(PNG), read=AsyncMock(return_value=b"errado"))
        await self.cog.create.callback(self.cog, i, self.channel, bad)
        self.assertIn("incompleto", i.edit_original_response.await_args.kwargs["content"])
        self.assertFalse(self.cog.drafts)
        self.bot_permissions.attach_files = False
        i = self.interaction()
        await self.cog.create.callback(self.cog, i, self.channel, bad)
        self.assertIn("Anexar arquivos", i.response.send_message.await_args.args[0])
        with self.assertRaises(AnnouncementError):
            validate_url("https://user:password@example.com")
        with self.assertRaises(AnnouncementError):
            validate_url("http://example.com/banner.png", https_only=True)
        with self.assertRaises(AnnouncementError):
            validate_url("https://example.com/" + "x" * 500)
        self.assertTrue(validate_url("https://example.com/" + "x" * 1500, https_only=True))

    async def test_undo_remove_preview_and_confirmation_back(self):
        draft, _ = await self.open()
        await self.edit(draft, "title", dict(title="Aviso", body="Texto"))
        await self.edit(draft, "section", dict(section_title="Novidades", section_body="Segunda linha"))
        await self.cog.dispatch(self.interaction(), draft.key, draft.revision, "divider")
        await self.cog.dispatch(self.interaction(), draft.key, draft.revision, "undo")
        self.assertEqual([block["type"] for block in draft.spec["blocks"]], ["section"])
        await self.edit(draft, "link", dict(label="Portal", url="https://example.com/portal"))
        await self.cog.dispatch(self.interaction(), draft.key, draft.revision, "remove-link")
        self.assertEqual(draft.spec["links"], [])
        i = self.interaction()
        await self.cog.dispatch(i, draft.key, draft.revision, "preview")
        self.assertTrue(i.followup.send.await_args.kwargs["ephemeral"])
        i.response.edit_message.assert_not_awaited()
        await self.cog.dispatch(self.interaction(), draft.key, draft.revision, "publish")
        self.assertTrue(draft.confirming)
        self.channel.send.assert_not_awaited()
        await self.cog.dispatch(self.interaction(), draft.key, draft.revision, "back")
        self.assertFalse(draft.confirming)
        self.assertEqual(draft.spec["title"], "Aviso")

    async def test_draft_limits_and_stale_or_foreign_controls(self):
        draft, _ = await self.open()
        await self.edit(draft, "title", dict(title="Aviso", body="a" * 3000))
        with self.assertRaisesRegex(AnnouncementError, "4000"):
            await self.edit(draft, "section", dict(section_title="Seção", section_body="b" * 1000))
        self.assertFalse(draft.spec["blocks"])
        for _ in range(8):
            await self.cog.dispatch(self.interaction(), draft.key, draft.revision, "divider")
        with self.assertRaisesRegex(AnnouncementError, "limite"):
            await self.cog.dispatch(self.interaction(), draft.key, draft.revision, "divider")
        for _ in range(5):
            await self.edit(draft, "link", dict(label="Portal", url="https://example.com"))
        with self.assertRaisesRegex(AnnouncementError, "limite"):
            await self.edit(draft, "link", dict(label="Portal", url="https://example.com"))
        with self.assertRaisesRegex(AnnouncementError, "desatualizado"):
            await self.cog.dispatch(self.interaction(), draft.key, 0, "cancel")
        with self.assertRaisesRegex(AnnouncementError, "outro administrador"):
            await self.cog.dispatch(self.interaction(user=15), draft.key, draft.revision, "cancel")
        with self.assertRaisesRegex(AnnouncementError, "autorizada"):
            await self.cog.submit(self.interaction(roles=()), draft.key, draft.revision, "title", {})
        old_time = draft.touched + DRAFT_TTL
        with patch("python_bot.cogs.announcements.monotonic", return_value=old_time):
            with self.assertRaisesRegex(AnnouncementError, "expirou"):
                await self.cog.dispatch(self.interaction(), draft.key, draft.revision, "cancel")
        self.cog.drafts.update({f"{n:016x}": Draft(f"{n:016x}", 1, GUILD_ID, self.channel.id) for n in range(MAX_DRAFTS)})
        i = self.interaction()
        await self.cog.create.callback(self.cog, i, self.channel)
        self.assertIn("20 editores", i.response.send_message.await_args.args[0])

    async def test_successful_confirmation_serializes_and_persists_once(self):
        draft, _ = await self.open(banner=SimpleNamespace(size=len(PNG), read=AsyncMock(return_value=PNG)))
        await self.edit(draft, "title", dict(title="Aviso", body="Texto @everyone"))
        await self.edit(draft, "appearance", dict(bannerUrl="", color="#107D1F", mention="@everyone", footer="Fundação"))
        await self.cog.dispatch(self.interaction(), draft.key, draft.revision, "publish")
        start, finish = asyncio.Event(), asyncio.Event()

        async def send(**kwargs):
            start.set()
            await finish.wait()
            return self.message

        self.channel.send.side_effect = send
        first = self.interaction()
        task = asyncio.create_task(self.cog.dispatch(first, draft.key, draft.revision, "confirm"))
        await start.wait()
        try:
            with self.assertRaisesRegex(AnnouncementError, "processando"):
                await self.cog.dispatch(self.interaction(), draft.key, draft.revision, "confirm")
        finally:
            finish.set()
            await task
        self.channel.send.assert_awaited_once()
        params = self.channel.send.await_args.kwargs
        self.assertEqual(params["allowed_mentions"].to_dict(), {"parse": ["everyone"]})
        self.assertEqual(params["nonce"], draft.key)
        self.store.update.assert_awaited_once()
        row = self.saved["comunicadosOficiais"][draft.key]
        self.assertEqual(set(self.saved["comunicadosOficiais"]), {"legado", draft.key})
        self.assertEqual(row["spec"]["body"], "Texto @everyone")
        self.assertEqual(row["message"], "987")
        self.assertEqual(self.files["comunicado:" + row["media"]], PNG)
        self.assertIn(self.message.jump_url, first.edit_original_response.await_args.kwargs["content"])
        self.assertFalse(self.cog.drafts)

    async def test_lost_permissions_restore_editor_and_db_failure_never_resends(self):
        draft, _ = await self.open()
        await self.edit(draft, "title", dict(title="Aviso", body="Texto"))
        await self.edit(draft, "appearance", dict(bannerUrl="", color="107D1F", mention=f"<@&{ROLE}>", footer=""))
        await self.cog.dispatch(self.interaction(), draft.key, draft.revision, "publish")
        self.bot_permissions.mention_everyone = False
        i = self.interaction()
        await self.cog.dispatch(i, draft.key, draft.revision, "confirm")
        self.assertIn("mencionar", i.followup.send.await_args.args[0])
        self.assertFalse(draft.confirming)
        self.channel.send.assert_not_awaited()
        self.bot_permissions.mention_everyone = True
        await self.cog.dispatch(self.interaction(), draft.key, draft.revision, "publish")
        self.store.update.side_effect = RuntimeError("Erro simulado")
        i = self.interaction()
        with self.assertLogs("GBRP", level="ERROR"):
            await self.cog.dispatch(i, draft.key, draft.revision, "confirm")
        answer = i.edit_original_response.await_args.kwargs["content"]
        self.assertIn("987", answer)
        self.assertIn("Não publique novamente", answer)
        self.assertFalse(self.cog.drafts)
        with self.assertRaises(AnnouncementError):
            await self.cog.dispatch(self.interaction(), draft.key, draft.revision, "confirm")
        self.channel.send.assert_awaited_once()

    async def test_cancel_discards_draft_without_publishing(self):
        draft, _ = await self.open()
        i = self.interaction()
        await self.cog.dispatch(i, draft.key, draft.revision, "cancel")
        self.assertEqual(i.response.edit_message.await_args.kwargs["content"], "Editor cancelado.")
        self.assertIsNone(i.response.edit_message.await_args.kwargs["view"])
        self.assertFalse(self.cog.drafts)
        self.channel.send.assert_not_awaited()
