import asyncio
import unittest
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import discord

from python_bot.cogs.discipline import (
    ApplyModal, DAY_MS, Discipline, DisciplineError, DisciplinePanel, EvidenceDownloads, ban_duration,
)
from python_bot.cogs.discipline_evidence import EvidenceDraft, EvidenceInbox, extract_links
from python_bot.cogs.discipline_files import EvidenceFile, download_evidence
from python_bot.cogs.whitelist import Whitelist
from python_bot.config import GUILD_ID

MANAGER = 1517622790620975285
PENALTY = dict(alvo="321", tipo="banimento", motivo="Motivo do comunicado temporário",
               quantidade=1, duracaoMs=7 * DAY_MS, duracao="7 dias", rascunhoDM="teste")


def layout_button(view, label):
    return next(item for item in view.walk_children() if getattr(item, "label", None) == label)


class PenaltyFormTests(unittest.IsolatedAsyncioTestCase):
    def test_duration_formats_and_choices(self):
        for text, days in (("7d", 7), ("8d", 8), ("9d", 9), ("1s", 7), ("2s", 14),
                           ("1m", 30), ("7 dias", 7), ("duas semanas", 14), ("1 mês", 30)):
            with self.subTest(text=text):
                self.assertEqual(ban_duration(text)[0], days * DAY_MS)
        with self.assertRaises(DisciplineError):
            ban_duration("0d")
        written = ApplyModal(None, SimpleNamespace(id=10), "escrita")
        quantity = next(item for item in written.to_dict()["components"] if item["label"] == "Quantidade")
        self.assertEqual([option["value"] for option in quantity["component"]["options"]], ["1", "2", "3", "4"])
        ban = ApplyModal(None, SimpleNamespace(id=10), "banimento")
        self.assertEqual([option.value for option in ban.selection.options], ["1", "2", "3", "7", "personalizado"])

    def test_management_panel_includes_history_even_without_apply(self):
        panel = DisciplinePanel(Discipline(None, None), owner=1, can_apply=False)
        self.assertTrue(panel.begin.disabled)
        self.assertFalse(panel.history.disabled)

    async def test_confirmation_persists_notice_without_calling_discord_ban(self):
        data = {}
        files = {}

        async def update(transform, *, attachments):
            row = transform(data)
            files.update({key: stream.read() for key, stream in attachments.items()})
            return row

        moderator = SimpleNamespace(roles=[SimpleNamespace(id=MANAGER)], top_role=SimpleNamespace(name="Direção"))
        guild = SimpleNamespace(ban=AsyncMock(), fetch_member=AsyncMock(return_value=moderator))
        cog = Discipline(SimpleNamespace(get_guild=lambda _: guild), SimpleNamespace(update=update))
        cog.publish_penalty = AsyncMock()
        with BytesIO(b"imagem") as stream:
            row, message = await cog.confirm_penalty(
                123, PENALTY, [EvidenceFile("prova.png", 6, stream)], ["https://example.com/prova"],
            )
        guild.ban.assert_not_awaited()
        guild.fetch_member.assert_awaited_once_with(123)
        cog.publish_penalty.assert_awaited_once_with(guild, row)
        self.assertEqual(row["prazoEm"] - row["criadoEm"], 7 * DAY_MS)
        self.assertEqual(row["duracao"], "7 dias")
        self.assertEqual(row["evidencias"], ["https://example.com/prova", "arquivo:prova.png"])
        self.assertEqual(row["evidenciasTamanhos"], {"prova.png": 6})
        self.assertEqual(files, {"prova:prova.png": b"imagem"})
        self.assertIn("publicado", message)
        with self.assertRaisesRegex(DisciplineError, "já foi registrado"):
            await cog.confirm_penalty(123, PENALTY, [], ["https://example.com/prova"])
        moderator.roles.clear()
        with self.assertRaisesRegex(DisciplineError, "cargo atual"):
            await cog.confirm_penalty(123, PENALTY, [], ["https://example.com/other"])
        self.assertEqual(len(data["disciplina"]["registros"]), 1)


class PenaltyEvidenceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.channel = SimpleNamespace(id=456, send=AsyncMock())
        self.staff = SimpleNamespace(id=123, bot=False, roles=[SimpleNamespace(id=MANAGER)],
                                     create_dm=AsyncMock(return_value=self.channel))
        self.cog = SimpleNamespace(confirm_penalty=AsyncMock(return_value=({"id": "PUN-000001"}, "Publicado.")))
        self.inbox = EvidenceInbox(self.cog)
        self.cog.evidence = self.inbox

    def interaction(self, *, guild=None, user=None):
        return SimpleNamespace(guild_id=guild, channel_id=self.channel.id, user=user or self.staff,
                               edit_original_response=AsyncMock(),
                               response=SimpleNamespace(defer=AsyncMock(), send_message=AsyncMock(), is_done=lambda: True),
                               followup=SimpleNamespace(send=AsyncMock()))

    def message(self, text="", *, attachment=None, guild=None, author=None):
        return SimpleNamespace(content=text, attachments=[attachment] if attachment else [], guild=guild,
                               author=author or self.staff, channel=self.channel)

    async def test_modal_postpones_publication_until_dm_review_and_confirmation(self):
        interaction = self.interaction(guild=GUILD_ID)
        modal = ApplyModal(self.cog, SimpleNamespace(id=321), "banimento")
        modal.selection._values = ["7"]
        modal.reason._value = PENALTY["motivo"]
        await modal.on_submit(interaction)
        view = self.channel.send.await_args.kwargs["view"]
        self.assertIsInstance(view, discord.ui.LayoutView)
        self.assertIn("7 dias", view.controls.card().description)
        self.assertIn("DM", interaction.edit_original_response.await_args.kwargs["view"].children[0].children[0].content)
        self.cog.confirm_penalty.assert_not_awaited()
        review = self.interaction()
        await layout_button(view, "Revisar provas").callback(review)
        review.followup.send.assert_awaited_once()
        review.edit_original_response.assert_not_awaited()
        photo = SimpleNamespace(id=1001, filename="comprovante.pdf")
        clip = SimpleNamespace(id=1002, filename="video.mov")
        streams = [BytesIO(b"%PDF"), BytesIO(b"clip")]
        with patch("python_bot.cogs.discipline_evidence.download_evidence", side_effect=[
            EvidenceFile(photo.filename, 4, streams[0]), EvidenceFile(clip.filename, 4, streams[1]),
        ]) as download:
            await self.inbox.receive(self.message("Prova: <https://example.com/video>", attachment=photo))
            await self.inbox.receive(self.message(attachment=clip))
            await self.inbox.receive(self.message("https://example.com/video", attachment=photo))
        self.assertEqual(download.await_count, 2)
        await layout_button(view, "Revisar provas").callback(review)
        preview = review.edit_original_response.await_args.kwargs
        review_view = preview["view"]
        preview_text = "\n".join(item.content for item in review_view.walk_children() if isinstance(item, discord.ui.TextDisplay))
        self.assertIn("Arquivos:** 2", preview_text)
        self.assertIn("<https://example.com/video>", preview_text)
        await self.inbox.receive(self.message("https://example.com/outro"))
        self.assertIn("Clique em **Voltar**", self.channel.send.await_args.args[0])
        self.cog.confirm_penalty.assert_not_awaited()
        left, right = self.interaction(), self.interaction()
        await asyncio.gather(layout_button(review_view, "Confirmar e publicar").callback(left), layout_button(review_view, "Confirmar e publicar").callback(right))
        self.cog.confirm_penalty.assert_awaited_once()
        owner, expected, files, links = self.cog.confirm_penalty.await_args.args
        self.assertEqual(owner, 123)
        self.assertEqual(expected["duracaoMs"], DAY_MS * 7)
        self.assertEqual(links, ["https://example.com/video"])
        self.assertEqual([item.name for item in files], [photo.filename, clip.filename])
        self.assertTrue(all(stream.closed for stream in streams))
        self.assertFalse(self.inbox.drafts)

    async def test_only_draft_owner_dm_routes_here_and_whitelist_leaves_it_alone(self):
        await self.inbox.open(self.interaction(guild=GUILD_ID), PENALTY, "Comunicado de banimento")
        view = self.channel.send.await_args.kwargs["view"]
        self.assertIsInstance(view, discord.ui.LayoutView)
        self.assertFalse(await view.interaction_check(self.interaction(user=SimpleNamespace(id=999))))
        self.assertFalse(self.inbox.captures(self.message("https://example.com", guild=GUILD_ID)))
        self.assertFalse(self.inbox.captures(self.message("https://example.com", author=SimpleNamespace(id=999))))
        store = SimpleNamespace(read=AsyncMock())
        whitelist = Whitelist(SimpleNamespace(get_cog=lambda name: self.cog if name == "Discipline" else None), store)
        await whitelist.on_message(self.message("https://example.com"))
        store.read.assert_not_awaited()
        with self.assertRaisesRegex(DisciplineError, "em andamento"):
            await self.inbox.open(self.interaction(guild=GUILD_ID), PENALTY, "Comunicado de banimento")
        await layout_button(view, "Cancelar").callback(self.interaction())
        self.assertFalse(self.inbox.drafts)
        self.cog.confirm_penalty.assert_not_awaited()

    async def test_large_attachment_is_accepted_and_expiry_closes_file(self):
        draft = EvidenceDraft(self.staff.id, self.channel.id, PENALTY)
        self.inbox.drafts[draft.owner] = draft
        large = SimpleNamespace(id=1001, filename="video.mov", size=12 * 1024 * 1024)
        stream = BytesIO(b"x" * large.size)
        with patch("python_bot.cogs.discipline_evidence.download_evidence",
                   return_value=EvidenceFile(large.filename, large.size, stream)):
            await self.inbox.receive(self.message("https://example.com", attachment=large))
        self.assertEqual(draft.files[large.id].size, large.size)
        self.assertEqual(draft.links, ["https://example.com"])
        self.assertIn("Provas recebidas", self.channel.send.await_args.args[0])
        draft.expires = 0
        self.assertFalse(self.inbox.captures(self.message("https://example.com")))
        self.inbox.expire()
        self.assertFalse(self.inbox.drafts)
        self.assertTrue(stream.closed)

    def test_extracts_only_valid_web_links(self):
        self.assertEqual(list(extract_links(
            "Link <https://example.com/foto> e [vídeo](https://site.example/watch(a)); "
            "ignorados ftp://example.com, https:// e https://user:pass@site.example."
        )), ["https://example.com/foto", "https://site.example/watch(a)"])


class EvidenceFileTests(unittest.IsolatedAsyncioTestCase):
    async def test_partial_transport_retries_and_completed_size_can_differ(self):
        async def incomplete(_):
            yield b"incomplete"
            raise aiohttp.ClientPayloadError("truncated HTTP body")

        async def complete(_):
            yield b"video"
            yield b" data"

        primary, proxy = MagicMock(), MagicMock()
        for request, chunks in ((primary, incomplete), (proxy, complete)):
            request.__aenter__.return_value = SimpleNamespace(
                status=200, content=SimpleNamespace(iter_chunked=chunks),
            )
        attachment = SimpleNamespace(
            id=11, size=50, url="https://cdn.discordapp.com/attachments/1/2/video.mov",
            proxy_url="https://media.discordapp.net/attachments/1/2/video.mov",
        )
        session = SimpleNamespace(get=MagicMock(side_effect=[primary, proxy]))
        received = await download_evidence(session, attachment, "video.mov")
        with received.data as data:
            self.assertEqual(data.read(), b"video data")
            self.assertEqual(received.size, 10)
        self.assertEqual(session.get.call_count, 2)

    async def test_publish_keeps_legacy_proofs_and_defers_large_files_to_history(self):
        row = {
            "id": "PUN-000001",
            "evidencias": ["arquivo:grande.mp4", "arquivo:antiga.png"],
            "evidenciasTamanhos": {"grande.mp4": 7},
        }
        store = SimpleNamespace(read_attachment=AsyncMock(return_value=b"old"), copy_attachment_range=AsyncMock())
        cog = Discipline(None, store)
        async with cog.proofs(row, 4) as files:
            self.assertEqual([file.filename for file in files], ["antiga.png"])
            self.assertEqual(files[0].fp.read(), b"old")
        self.assertTrue(files[0].fp.closed)
        store.copy_attachment_range.assert_not_awaited()

    async def test_large_file_is_delivered_in_private_parts(self):
        data = b"0123456789"
        row = {"id": "PUN-000001", "evidenciasTamanhos": {"prova.mov": len(data)}}
        downloads = []
        streams = []

        async def copy(_, stream, start, end):
            stream.write(data[start:end])
            return True

        async def edit(**kwargs):
            file = kwargs["attachments"][0]
            downloads.append((file.filename, file.fp.read()))
            streams.append(file.fp)

        interaction = SimpleNamespace(
            guild_id=GUILD_ID, filesize_limit=4,
            user=SimpleNamespace(id=1, roles=[SimpleNamespace(id=MANAGER)]),
            response=SimpleNamespace(defer=AsyncMock(), send_message=AsyncMock(), is_done=lambda: True),
            edit_original_response=AsyncMock(side_effect=edit),
        )
        cog = Discipline(None, SimpleNamespace(copy_attachment_range=copy))
        view = EvidenceDownloads(cog, 1, row)
        self.assertTrue(await view.interaction_check(interaction))
        await view.send_part(interaction, "prova.mov", 0)
        next_button = layout_button(interaction.edit_original_response.await_args.kwargs["view"], "Próxima parte")
        await next_button.callback(interaction)
        await layout_button(interaction.edit_original_response.await_args.kwargs["view"], "Próxima parte").callback(interaction)
        self.assertEqual([name for name, _ in downloads], [f"prova.mov.parte-{i:04}" for i in range(1, 4)])
        self.assertEqual(b"".join(content for _, content in downloads), data)
        self.assertTrue(all(stream.closed for stream in streams))
        self.assertTrue(layout_button(interaction.edit_original_response.await_args.kwargs["view"], "Próxima parte").disabled)
        interaction.response.defer.assert_awaited_with(ephemeral=True, thinking=True)
        interaction.user.roles.clear()
        self.assertFalse(await view.interaction_check(interaction))
