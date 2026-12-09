import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from python_bot.cogs.discipline import ApplyModal, DAY_MS, Discipline, DisciplineError, DisciplinePanel, ban_duration
from python_bot.cogs.discipline_evidence import EvidenceDraft, EvidenceInbox, MAX_BYTES, extract_links
from python_bot.cogs.whitelist import Whitelist
from python_bot.config import GUILD_ID

MANAGER = 1517622790620975285
PENALTY = dict(alvo="321", tipo="banimento", motivo="Motivo do comunicado temporário",
               quantidade=1, duracaoMs=7 * DAY_MS, duracao="7 dias", rascunhoDM="teste")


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
            files.update(attachments)
            return row

        moderator = SimpleNamespace(roles=[SimpleNamespace(id=MANAGER)], top_role=SimpleNamespace(name="Direção"))
        guild = SimpleNamespace(ban=AsyncMock(), fetch_member=AsyncMock(return_value=moderator))
        cog = Discipline(SimpleNamespace(get_guild=lambda _: guild), SimpleNamespace(update=update))
        cog.publish_penalty = AsyncMock()
        row, message = await cog.confirm_penalty(
            123, PENALTY, [("prova.png", b"imagem")], ["https://example.com/prova"],
        )
        guild.ban.assert_not_awaited()
        guild.fetch_member.assert_awaited_once_with(123)
        cog.publish_penalty.assert_awaited_once_with(guild, row)
        self.assertEqual(row["prazoEm"] - row["criadoEm"], 7 * DAY_MS)
        self.assertEqual(row["duracao"], "7 dias")
        self.assertEqual(row["evidencias"], ["https://example.com/prova", "arquivo:prova.png"])
        self.assertEqual(files, {"prova:prova.png": b"imagem"})
        self.assertIn("publicado", message)
        with self.assertRaisesRegex(DisciplineError, "já foi registrado"):
            await cog.confirm_penalty(123, PENALTY, [("prova.png", b"imagem")], [])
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
                               response=SimpleNamespace(defer=AsyncMock(), send_message=AsyncMock()),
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
        self.assertIn("7 dias", view.card().description)
        self.assertIn("DM", interaction.edit_original_response.await_args.kwargs["embed"].title)
        self.cog.confirm_penalty.assert_not_awaited()
        review = self.interaction()
        await view.review.callback(review)
        review.followup.send.assert_awaited_once()
        review.edit_original_response.assert_not_awaited()
        photo = SimpleNamespace(id=1001, filename="comprovante.pdf", size=4, read=AsyncMock(return_value=b"%PDF"))
        clip = SimpleNamespace(id=1002, filename="video.mov", size=4, read=AsyncMock(return_value=b"clip"))
        await self.inbox.receive(self.message("Prova: <https://example.com/video>", attachment=photo))
        await self.inbox.receive(self.message(attachment=clip))
        await self.inbox.receive(self.message("https://example.com/video", attachment=photo))
        photo.read.assert_awaited_once()
        clip.read.assert_awaited_once()
        await view.review.callback(review)
        preview = review.edit_original_response.await_args.kwargs
        self.assertIn("Arquivos:** 2", preview["embed"].description)
        self.assertEqual(preview["embed"].fields[0].value, "<https://example.com/video>")
        review_view = preview["view"]
        await self.inbox.receive(self.message("https://example.com/outro"))
        self.assertIn("Clique em **Voltar**", self.channel.send.await_args.args[0])
        self.cog.confirm_penalty.assert_not_awaited()
        left, right = self.interaction(), self.interaction()
        await asyncio.gather(review_view.confirm.callback(left), review_view.confirm.callback(right))
        self.cog.confirm_penalty.assert_awaited_once()
        owner, expected, files, links = self.cog.confirm_penalty.await_args.args
        self.assertEqual(owner, 123)
        self.assertEqual(expected["duracaoMs"], DAY_MS * 7)
        self.assertEqual(links, ["https://example.com/video"])
        self.assertEqual([data for _, data in files], [b"%PDF", b"clip"])
        self.assertFalse(self.inbox.drafts)

    async def test_only_draft_owner_dm_routes_here_and_whitelist_leaves_it_alone(self):
        await self.inbox.open(self.interaction(guild=GUILD_ID), PENALTY, "Comunicado de banimento")
        view = self.channel.send.await_args.kwargs["view"]
        self.assertFalse(await view.interaction_check(self.interaction(user=SimpleNamespace(id=999))))
        self.assertFalse(self.inbox.captures(self.message("https://example.com", guild=GUILD_ID)))
        self.assertFalse(self.inbox.captures(self.message("https://example.com", author=SimpleNamespace(id=999))))
        store = SimpleNamespace(read=AsyncMock())
        whitelist = Whitelist(SimpleNamespace(get_cog=lambda name: self.cog if name == "Discipline" else None), store)
        await whitelist.on_message(self.message("https://example.com"))
        store.read.assert_not_awaited()
        with self.assertRaisesRegex(DisciplineError, "em andamento"):
            await self.inbox.open(self.interaction(guild=GUILD_ID), PENALTY, "Comunicado de banimento")
        await view.cancel.callback(self.interaction())
        self.assertFalse(self.inbox.drafts)
        self.cog.confirm_penalty.assert_not_awaited()

    async def test_attachment_limits_and_expiry_do_not_leak_into_another_draft(self):
        draft = EvidenceDraft(self.staff.id, self.channel.id, PENALTY)
        self.inbox.drafts[draft.owner] = draft
        too_large = SimpleNamespace(id=1001, size=MAX_BYTES + 1, read=AsyncMock())
        await self.inbox.receive(self.message("https://example.com", attachment=too_large))
        too_large.read.assert_not_awaited()
        self.assertFalse(draft.links)
        draft.expires = 0
        self.assertFalse(self.inbox.captures(self.message("https://example.com")))
        self.inbox.expire()
        self.assertFalse(self.inbox.drafts)

    def test_extracts_only_valid_web_links(self):
        self.assertEqual(list(extract_links(
            "Link <https://example.com/foto> e [vídeo](https://site.example/watch(a)); "
            "ignorados ftp://example.com, https:// e https://user:pass@site.example."
        )), ["https://example.com/foto", "https://site.example/watch(a)"])
