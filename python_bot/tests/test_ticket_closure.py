import unittest
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import discord

from python_bot.cogs.rg import CharacterError
from python_bot.cogs.tickets import (
    CLOSE_DELAY_MS, DEVELOPER_ID, FOUNDER_ROLE, RATINGS, TicketDashboard, TicketReviewButton, TicketReviewSelect, Tickets,
    can_manage_panel, closure_runs_at, get_ticket, pending_reviews, save_review, schedule_closure, scheduled_closures,
)
from python_bot.config import GUILD_ID
from python_bot.presentation import embed_card

OWNER = 111111111111111111
STAFF = 222222222222222222


def example_state():
    return {"ticketsV42": {"items": {
        "42": {"id": "42", "owner": str(OWNER), "state": "open", "channel": "123", "cat": "denuncia"},
    }}}


def ctx(user_id, *roles, guild=GUILD_ID, channel=123):
    return SimpleNamespace(
        guild_id=guild, channel_id=channel,
        user=SimpleNamespace(id=user_id, roles=[SimpleNamespace(id=role) for role in roles]),
        response=SimpleNamespace(send_message=AsyncMock(), send_modal=AsyncMock(), is_done=lambda: False),
    )


class TicketClosureTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.state = example_state()

        async def update(transform):
            return deepcopy(transform(self.state))

        async def read():
            return deepcopy(self.state)

        self.cog = Tickets(None, SimpleNamespace(read=read, update=update))
        self.channel = SimpleNamespace(delete=AsyncMock(), send=AsyncMock(return_value=SimpleNamespace(id=789)))
        self.cog.channel = AsyncMock(return_value=self.channel)
        self.cog.transcript = AsyncMock()
        self.cog.toggle_writing = AsyncMock()

    async def test_five_seconds_starts_at_notice_delivery(self):
        row = schedule_closure(self.state, "42", STAFF, "Encerrado", 100)
        self.assertEqual(CLOSE_DELAY_MS, 5000)
        self.assertEqual(closure_runs_at(row), 0)
        with patch("python_bot.cogs.tickets.timestamp", return_value=200):
            await self.cog.finalize_closure(row)
        notice = self.channel.send.call_args.kwargs["view"]
        body = "\n".join(item.content for item in notice.walk_children() if isinstance(item, discord.ui.TextDisplay))
        self.assertIn("5 segundos", body)
        self.assertIn("Encerrado", body)
        self.channel.delete.assert_not_awaited()
        row = scheduled_closures(self.state)[0]
        self.assertEqual(closure_runs_at(row), 5200)
        with patch("python_bot.cogs.tickets.timestamp", return_value=5199):
            await self.cog.finalize_closure(row)
        self.channel.delete.assert_not_awaited()

    async def test_archival_failure_keeps_channel_and_retry_uses_persisted_job(self):
        schedule_closure(self.state, "42", STAFF, "Encerrado", 100)
        self.state["ticketsV42"]["items"]["42"]["closeNotice"] = "789"
        row = scheduled_closures(self.state)[0]
        self.cog.transcript.side_effect = RuntimeError("arquivo indisponível")
        with patch("python_bot.cogs.tickets.timestamp", return_value=5100):
            with self.assertRaisesRegex(RuntimeError, "arquivo indisponível"):
                await self.cog.finalize_closure(row)
            self.channel.delete.assert_not_awaited()
            self.assertFalse(self.state["ticketsV42"]["items"]["42"]["archived"])
            self.cog.transcript.side_effect = None
            self.cog.transcript.reset_mock()

            async def delete_after_transcript(**_):
                self.cog.transcript.assert_awaited_once()
                self.assertTrue(self.state["ticketsV42"]["items"]["42"]["archived"])

            self.channel.delete.side_effect = delete_after_transcript
            await self.cog.finalize_closure(scheduled_closures(self.state)[0])
        self.channel.delete.assert_awaited_once()
        saved = self.state["ticketsV42"]["items"]["42"]
        self.assertEqual(saved["state"], "closed")
        self.assertEqual(saved["deletedAt"], 5100)
        self.assertEqual(saved["closedBy"], str(STAFF))
        self.assertEqual(saved["reviewHandler"], str(STAFF))
        self.assertEqual(saved["review"], {"invite": "pending"})
        self.assertFalse(scheduled_closures(self.state))

    async def test_only_founders_or_dev_can_close_from_panel(self):
        self.assertTrue(can_manage_panel(ctx(10, FOUNDER_ROLE)))
        self.assertTrue(can_manage_panel(ctx(DEVELOPER_ID)))
        self.assertFalse(can_manage_panel(ctx(DEVELOPER_ID, guild=0)))
        staff = ctx(STAFF, 1531410769223221289, channel=999)
        with self.assertRaisesRegex(CharacterError, "fundadores"):
            await self.cog.check_close(staff, "42", from_panel=True)
        self.assertEqual(
            (await self.cog.check_close(ctx(DEVELOPER_ID, channel=999), "42", from_panel=True))["id"], "42",
        )
        self.assertEqual(
            (await self.cog.check_close(ctx(STAFF, 1531410769223221289), "42", from_panel=False))["id"], "42",
        )
        schedule_closure(self.state, "42", STAFF, "Motivo", 100)
        with self.assertRaisesRegex(CharacterError, "agendado"):
            await self.cog.check_close(ctx(DEVELOPER_ID), "42", from_panel=True)

    async def test_restart_completes_closure_when_channel_is_already_gone(self):
        schedule_closure(self.state, "42", STAFF, "Encerrado", 100)
        self.cog.channel.side_effect = discord.NotFound(
            Mock(status=404), {"code": 10003, "message": "Unknown Channel"},
        )
        row = scheduled_closures(self.state)[0]
        with patch("python_bot.cogs.tickets.CHANNEL_CHECK_DELAYS", (0, 0, 0)):
            await self.cog.finalize_closure(row)
        self.assertEqual(self.cog.channel.await_count, 3)
        saved = self.state["ticketsV42"]["items"]["42"]
        self.assertEqual(saved["state"], "closed")
        self.assertEqual(saved["closeReason"], "Encerrado")
        self.assertTrue(saved["closeChannelMissing"])
        self.assertFalse(saved["archived"])
        self.assertFalse(scheduled_closures(self.state))
        self.cog.transcript.assert_not_awaited()

    async def test_dashboard_paginates_all_open_tickets(self):
        rows = [dict(id=str(i), owner=str(OWNER), cat="outros") for i in range(1, 53)]
        view = TicketDashboard(
            self.cog, DEVELOPER_ID, embed_card(section="Central de atendimento"), rows,
        )
        self.assertEqual(len(view.selector.options), 25)
        view.page = 2
        view.update_controls()
        self.assertEqual([item.value for item in view.selector.options], ["51", "52"])

    async def test_ticket_admin_ranking_reads_both_rating_formats(self):
        founder = ctx(STAFF, FOUNDER_ROLE)
        rows = self.state["ticketsV42"]["items"]
        rows["42"].update(state="closed", closedAt=60_000, created=10_000, handler=str(STAFF),
                          review={"stars": 5})
        rows["43"] = {**rows["42"], "id": "43", "review": None, "rating": {"stars": 3}}
        await self.cog.staff_ranking(founder)
        view = founder.response.send_message.await_args.kwargs["view"]
        self.assertEqual(view.children[0].accent_colour.value, 0x35A66F)
        text = "\n".join(item.content for item in view.walk_children() if isinstance(item, discord.ui.TextDisplay))
        self.assertIn(f"<@{STAFF}>", text)
        self.assertIn("2 avaliação", text)
        self.assertIn("⭐ 4.00", text)

    async def test_review_invite_and_result_survive_restart_and_keep_the_claiming_staff(self):
        handler = 333333333333333333
        get_ticket(self.state, "42")["handler"] = str(handler)
        row = schedule_closure(self.state, "42", STAFF, "Encerrado", 100)
        await self.cog.complete_closure(row)
        saved = get_ticket(self.state, "42")
        self.assertEqual(saved["reviewHandler"], str(handler))
        self.assertTrue(self.cog.reviews_changed.is_set())

        async def no_history(**kwargs):
            for message in ():
                yield message

        dm = SimpleNamespace(history=no_history, send=AsyncMock(return_value=SimpleNamespace(id=940)))
        edit = AsyncMock()
        existing = SimpleNamespace(id=950, flags=SimpleNamespace(components_v2=True), edit=edit)
        ratings = SimpleNamespace(history=no_history, send=AsyncMock(return_value=existing),
                                  fetch_message=AsyncMock(return_value=existing))
        owner = SimpleNamespace(dm_channel=dm)
        bot = SimpleNamespace(get_user=lambda user_id: owner if user_id == OWNER else None)
        restarted = Tickets(bot, self.cog.store)
        restarted.channel = AsyncMock(return_value=ratings)
        await restarted.process_reviews()
        view = dm.send.await_args.kwargs["view"]
        self.assertTrue(view.is_persistent())
        menu = next(item for item in view.walk_children() if isinstance(item, TicketReviewSelect))
        self.assertEqual(menu.item.custom_id, "t42:review:42")
        self.assertEqual([option.value for option in menu.item.options], ["1", "2", "3", "4", "5"])
        self.assertEqual(view.to_components()[0]["accent_color"], 0x2AA66E)
        header = view.children[0].children[0].content
        self.assertIn("FICHA DE AVALIAÇÃO", header)
        self.assertIn(f"**Solicitante:** <@{OWNER}>", header)
        self.assertIn(f"**Atendido por:** <@{handler}>", header)
        self.assertEqual(saved["review"]["inviteMessage"], "940")
        self.assertEqual(saved["review"]["channelInviteMessage"], "950")
        self.assertTrue(ratings.send.await_args.kwargs["view"].is_persistent())
        self.assertEqual(ratings.send.await_args.kwargs["allowed_mentions"].to_dict(), {"parse": []})
        self.assertNotIn("content", ratings.send.await_args.kwargs)

        wrong = ctx(STAFF, channel=RATINGS)
        wrong.client = SimpleNamespace(get_cog=lambda _: restarted)
        await TicketReviewButton("42", 4).callback(wrong)
        wrong.response.send_modal.assert_not_awaited()
        wrong.response.send_message.assert_awaited_once_with(
            "Somente quem abriu o ticket pode avaliar o atendimento.", ephemeral=True,
        )

        misplaced = ctx(OWNER, channel=123)
        with self.assertRaisesRegex(CharacterError, "canal de avaliações"):
            await restarted.review_form(misplaced, "42", 4)
        interaction = ctx(OWNER, channel=RATINGS)
        interaction.client = wrong.client
        menu.item._values = ["4"]
        await menu.callback(interaction)
        form = interaction.response.send_modal.await_args.args[0]
        with self.assertRaisesRegex(CharacterError, "motivo"):
            await form.callback(interaction, {"motivo": "   "})
        await form.callback(interaction, {"motivo": " Orientação clara. "})
        with self.assertRaisesRegex(CharacterError, "já foi registrada"):
            await form.callback(interaction, {"motivo": "Outra nota"})
        self.assertEqual(saved["review"]["reason"], "Orientação clara.")
        self.assertEqual(saved["review"]["stars"], 4)
        self.assertEqual(saved["reviewHandler"], str(handler))

        await restarted.process_reviews()
        await restarted.process_reviews()
        self.assertEqual([args.args for args in restarted.channel.await_args_list], [(RATINGS,), (RATINGS,)])
        ratings.send.assert_awaited_once()
        ratings.fetch_message.assert_awaited_once_with(950)
        edit.assert_awaited_once()
        self.assertNotIn("embed", edit.await_args.kwargs)
        card = edit.await_args.kwargs["view"]
        self.assertFalse(any(isinstance(item, TicketReviewSelect) for item in card.walk_children()))
        texts = [item.content for item in card.walk_children() if isinstance(item, discord.ui.TextDisplay)]
        self.assertIn("⭐⭐⭐⭐ `4/5`", texts[0])
        self.assertIn(">>> Orientação clara.", texts[1])
        self.assertEqual(saved["review"]["message"], "950")

    async def test_replaces_legacy_pending_invite_without_posting_another_message(self):
        row = schedule_closure(self.state, "42", STAFF, "Encerrado", 100)
        await self.cog.complete_closure(row)
        saved = get_ticket(self.state, "42")
        saved["review"].update(invite="sent", channelInviteMessage="950")
        existing = SimpleNamespace(id=950, flags=SimpleNamespace(components_v2=False), edit=AsyncMock())
        ratings = SimpleNamespace(send=AsyncMock(), fetch_message=AsyncMock(return_value=existing))
        self.cog.channel = AsyncMock(return_value=ratings)
        await self.cog.process_reviews()
        ratings.send.assert_not_awaited()
        self.assertEqual(saved["review"]["channelInviteMessage"], "950")
        self.assertTrue(saved["review"]["channelInviteV2"])
        options = existing.edit.await_args.kwargs
        self.assertIsNone(options["embed"])
        self.assertIsNone(options["content"])
        self.assertTrue(options["view"].is_persistent())

    async def test_closed_dms_are_logged_without_blocking_ticket_closure(self):
        row = schedule_closure(self.state, "42", STAFF, "Encerrado", 100)
        await self.cog.complete_closure(row)
        owner = SimpleNamespace(dm_channel=None, create_dm=AsyncMock(
            side_effect=discord.Forbidden(Mock(status=403), "Cannot send messages to this user"),
        ))
        self.cog.bot = SimpleNamespace(get_user=lambda _: owner)
        async def no_history(**kwargs):
            for message in ():
                yield message

        ratings = SimpleNamespace(history=no_history, send=AsyncMock(return_value=SimpleNamespace(id=950)))
        self.cog.channel = AsyncMock(return_value=ratings)
        with self.assertLogs("GBRP", level="WARNING"):
            await self.cog.process_reviews()
        saved = get_ticket(self.state, "42")
        self.assertEqual(saved["state"], "closed")
        self.assertEqual(saved["review"]["invite"], "undeliverable")
        self.assertEqual(saved["review"]["channelInviteMessage"], "950")
        self.assertFalse(list(pending_reviews(self.state, saved["closedAt"])))
        with self.assertRaisesRegex(CharacterError, "1 a 5"):
            save_review(self.state, "42", OWNER, 6, "Nota fora da escala")

    async def test_review_previously_blocked_in_dm_is_published_in_ratings_channel(self):
        row = schedule_closure(self.state, "42", STAFF, "Encerrado", 100)
        await self.cog.complete_closure(row)
        saved = get_ticket(self.state, "42")
        saved["review"]["invite"] = "undeliverable"
        self.assertEqual([(record["id"], step) for record, step in pending_reviews(self.state, saved["closedAt"])],
                         [("42", "channel")])
