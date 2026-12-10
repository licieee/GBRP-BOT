import unittest
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import discord

from python_bot.cogs.rg import CharacterError
from python_bot.cogs.session import BALLOT_OPEN, STAFF_ONLY, Session, SessionPanel, change_session, poll_fields, weather
from python_bot.cogs.session_cards import CLOSED_RED, EMBED_VERSION, OPEN_GREEN, VOTING_BLUE
from python_bot.config import DEVELOPER_ID, GUILD_ID, SSU_CHANNEL, SSU_PING_ROLE, STAFF_ROLES, VOTE_CHANNEL

POLL_INPUT = {"hora1": "19", "hora2": "20h30", "hora3": "21:30", "temperatura": "8,5"}


class SessionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.state = {"ssu": {"mensagem_id": "10"}, "votacao": {"atual": {"mensagem_id": "20"}}}
        self.initial = deepcopy(self.state)
        self.messages = {SSU_CHANNEL: {}, VOTE_CHANNEL: {}}
        self.edits = AsyncMock()
        self.messages[SSU_CHANNEL][10] = SimpleNamespace(id=10, author=SimpleNamespace(id=100), embeds=[])
        self.messages[VOTE_CHANNEL][20] = SimpleNamespace(id=20, author=SimpleNamespace(id=100), embeds=[])
        self.channels = {id_: self.fake_channel(id_) for id_ in self.messages}
        self.bot = SimpleNamespace(user=SimpleNamespace(id=100), get_channel=self.channels.get)
        self.store = SimpleNamespace(read=self.read, update=self.update)
        self.cog = Session(self.bot, self.store)

    async def read(self):
        return deepcopy(self.state)

    async def update(self, mutate):
        copy = deepcopy(self.state)
        result = mutate(copy)
        self.state = copy
        return result

    def fake_channel(self, channel_id):
        messages = self.messages[channel_id]

        async def send(**kwargs):
            number = max(messages) + 1
            message = SimpleNamespace(id=number, author=SimpleNamespace(id=100), embeds=[kwargs["embed"]])
            messages[number] = message
            return message

        async def history(**kwargs):
            for message in list(messages.values()):
                yield message

        def partial(message_id):
            async def delete():
                messages.pop(message_id)

            async def edit(**kwargs):
                await self.edits(message_id, **kwargs)
                messages[message_id].embeds = [kwargs["embed"]]

            return SimpleNamespace(delete=delete, edit=edit)

        channel = Mock(spec=discord.TextChannel)
        channel.id = channel_id
        channel.guild = SimpleNamespace(id=GUILD_ID, icon=SimpleNamespace(url="https://cdn.example/brasao.png"),
                                        me=SimpleNamespace(id=100),
                                        get_role=Mock(return_value=SimpleNamespace(mentionable=True)))
        channel.history = history
        channel.send = AsyncMock(side_effect=send)
        channel.get_partial_message = Mock(side_effect=partial)
        return channel

    def interaction(self, *, staff=False, member_id=5, message=None):
        return SimpleNamespace(
            guild_id=GUILD_ID, guild=self.channels[VOTE_CHANNEL].guild, channel_id=VOTE_CHANNEL, message=message,
            user=SimpleNamespace(id=member_id, bot=False,
                                 roles=[SimpleNamespace(id=next(iter(STAFF_ROLES)))] if staff else []),
            response=SimpleNamespace(defer=AsyncMock(), send_message=AsyncMock(), send_modal=AsyncMock(), is_done=lambda: True),
            edit_original_response=AsyncMock(),
        )

    async def test_staff_panel_denies_other_members_and_contains_all_controls(self):
        denied = self.interaction(member_id=DEVELOPER_ID)
        await Session.open_panel.callback(self.cog, denied)
        denied.response.send_message.assert_awaited_once_with(STAFF_ONLY, ephemeral=True)
        allowed = self.interaction(staff=True)
        await Session.open_panel.callback(self.cog, allowed)
        allowed.response.defer.assert_awaited_once_with(ephemeral=True)
        sent = allowed.edit_original_response.await_args.kwargs
        panel = sent["view"]
        self.assertEqual(panel.children[0].accent_colour.value, VOTING_BLUE)
        self.assertIn("📡 Central da equipe", panel.children[0].children[0].children[0].content)
        buttons = {item.label: item for item in panel.walk_children() if isinstance(item, discord.ui.Button)}
        self.assertEqual(len(buttons), 5)
        self.assertFalse(await panel.interaction_check(denied))
        await buttons["Abrir votação"].callback(allowed)
        modal = allowed.response.send_modal.await_args.args[0]
        self.assertEqual(set(modal.fields), {"hora1", "hora2", "hora3", "temperatura"})
        await modal.callback(denied, POLL_INPUT)
        denied.edit_original_response.assert_awaited_with(content=STAFF_ONLY)
        self.assertEqual(self.state, self.initial)

    async def test_stale_panel_rejects_an_open_vote_before_showing_the_modal(self):
        panel = SessionPanel(self.cog)
        staff = self.interaction(staff=True)
        change_session(self.state, "votacao", poll_fields(POLL_INPUT))

        await panel.open_poll.callback(staff)

        staff.response.send_message.assert_awaited_once_with(BALLOT_OPEN, ephemeral=True)
        staff.response.send_modal.assert_not_awaited()
        self.channels[VOTE_CHANNEL].send.assert_not_awaited()

    async def test_vote_opened_while_modal_is_displayed_cannot_be_replaced(self):
        panel = SessionPanel(self.cog)
        staff = self.interaction(staff=True)
        await panel.open_poll.callback(staff)
        modal = staff.response.send_modal.await_args.args[0]
        first = poll_fields({**POLL_INPUT, "hora1": "18:00"})
        await self.cog.apply_action(self.interaction(staff=True), "votacao", first)

        await modal.callback(staff, POLL_INPUT)

        staff.edit_original_response.assert_awaited_once_with(content=BALLOT_OPEN)
        self.assertEqual(self.state["sessaoTeste"]["votacao"]["horarios"], first["horarios"])
        self.channels[VOTE_CHANNEL].send.assert_awaited_once()

    async def test_open_vote_survives_restart_and_replaces_the_previous_vote_from_same_member(self):
        staff = self.interaction(staff=True)
        await self.cog.apply_action(staff, "votacao", poll_fields(POLL_INPUT))
        call = self.channels[VOTE_CHANNEL].send.await_args.kwargs
        self.assertEqual(call["content"], f"🔔 <@&{SSU_PING_ROLE}>")
        self.assertEqual(call["allowed_mentions"].to_dict(), {"parse": [], "roles": [SSU_PING_ROLE]})
        self.assertEqual([item.label for item in call["view"].children], ["19:00", "20:30", "21:30"])
        self.assertTrue(all("**0%** · 0 votos" in item.value for item in call["embed"].fields))
        self.assertEqual(call["embed"].colour.value, VOTING_BLUE)
        self.assertIn("🥶", call["embed"].description)
        self.assertEqual(call["embed"].thumbnail.url, "https://cdn.example/brasao.png")
        self.assertTrue(call["view"].is_persistent())
        poll = self.messages[VOTE_CHANNEL][21]
        self.cog = Session(self.bot, self.store)
        await self.cog.ballot.children[0].callback(self.interaction(message=poll))
        self.assertIn("**100%** · 1 voto", poll.embeds[0].fields[0].value)
        await self.cog.ballot.children[2].callback(self.interaction(message=poll))
        self.assertIn("**0%** · 0 votos", poll.embeds[0].fields[0].value)
        self.assertIn("**100%** · 1 voto", poll.embeds[0].fields[2].value)
        await self.cog.ballot.children[2].callback(self.interaction(member_id=6, message=poll))
        await self.cog.ballot.children[1].callback(self.interaction(member_id=7, message=poll))
        self.assertIn("**3 votos no total**", poll.embeds[0].description)
        self.assertIn("**33%** · 1 voto", poll.embeds[0].fields[1].value)
        self.assertIn("**67%** · 2 votos", poll.embeds[0].fields[2].value)
        self.assertEqual(self.edits.await_count, 4)
        self.assertEqual(self.edits.await_args.args, (poll.id,))
        self.assertEqual(self.edits.await_args.kwargs["allowed_mentions"].to_dict(), {"parse": []})
        self.channels[VOTE_CHANNEL].send.assert_awaited_once()
        await self.cog.apply_action(staff, "resultado")
        card = self.channels[VOTE_CHANNEL].send.await_args.kwargs["embed"]
        self.assertEqual(card.colour.value, VOTING_BLUE)
        self.assertIn("**67%** · 2 votos", card.fields[2].value)
        self.assertIn("21:30", card.fields[-1].value)
        self.assertNotIn(poll.id, self.messages[VOTE_CHANNEL])
        old_vote = self.interaction(message=poll)
        await self.cog.ballot.children[1].callback(old_vote)
        self.assertIn("encerrada", old_vote.edit_original_response.await_args.kwargs["content"])

    async def test_restart_updates_existing_poll_and_retries_a_failed_tally_edit(self):
        await self.cog.apply_action(self.interaction(staff=True), "votacao", poll_fields(POLL_INPUT))
        poll = self.messages[VOTE_CHANNEL][21]
        saved = self.state["sessaoTeste"]
        saved["publicados"]["votacao"].pop("versaoVotos")
        saved["votacao"]["votos"] = {"5": 0}
        restarted = Session(self.bot, self.store)
        self.assertTrue(await restarted.sync())
        self.assertIn("**100%** · 1 voto", poll.embeds[0].fields[0].value)

        self.edits.side_effect = discord.HTTPException(Mock(status=503), "Unavailable")
        click = self.interaction(member_id=6, message=poll)
        with self.assertLogs("GBRP", level="ERROR"):
            await restarted.ballot.children[1].callback(click)
        click.edit_original_response.assert_awaited_once_with(content="✅ Seu voto em **20:30** foi registrado.")
        self.assertIn("**1 voto no total**", poll.embeds[0].description)
        self.edits.side_effect = None
        self.assertTrue(await restarted.sync())
        self.assertIn("**2 votos no total**", poll.embeds[0].description)
        self.assertIn("**50%** · 1 voto", poll.embeds[0].fields[1].value)
        self.channels[VOTE_CHANNEL].send.assert_awaited_once()

    async def test_start_and_close_replace_only_test_announcements(self):
        staff = self.interaction(staff=True)
        await self.cog.apply_action(staff, "votacao", poll_fields(POLL_INPUT))
        await self.cog.apply_action(staff, "online")
        self.assertEqual(list(self.messages[VOTE_CHANNEL]), [20, 22])
        self.assertIn("Sessão iniciada", self.messages[VOTE_CHANNEL][22].embeds[0].title)
        for channel, message_id in ((SSU_CHANNEL, 11), (VOTE_CHANNEL, 22)):
            self.assertEqual(self.messages[channel][message_id].embeds[0].colour.value, OPEN_GREEN)
        self.assertEqual(staff.edit_original_response.await_args.kwargs["view"].children[0].accent_colour.value, OPEN_GREEN)
        self.assertIsNone(self.channels[VOTE_CHANNEL].send.await_args.kwargs["content"])
        self.assertEqual(self.channels[SSU_CHANNEL].send.await_args.kwargs["content"], f"🔔 <@&{SSU_PING_ROLE}>")
        await self.cog.apply_action(staff, "offline")
        self.assertEqual(list(self.messages[SSU_CHANNEL]), [10, 12])
        self.assertEqual(list(self.messages[VOTE_CHANNEL]), [20, 23])
        self.assertIn("Sessão encerrada", self.messages[SSU_CHANNEL][12].embeds[0].title)
        self.assertIn("Sessão offline", self.messages[VOTE_CHANNEL][23].embeds[0].title)
        for channel, message_id in ((SSU_CHANNEL, 12), (VOTE_CHANNEL, 23)):
            self.assertEqual(self.messages[channel][message_id].embeds[0].colour.value, CLOSED_RED)
        self.assertEqual(staff.edit_original_response.await_args.kwargs["view"].children[0].accent_colour.value, CLOSED_RED)
        for channel_id in (SSU_CHANNEL, VOTE_CHANNEL):
            notice = self.channels[channel_id].send.await_args.kwargs
            self.assertIsNone(notice["content"])
            self.assertEqual(notice["allowed_mentions"].to_dict(), {"parse": []})
        self.assertIn("em breve", self.messages[VOTE_CHANNEL][23].embeds[0].description)
        self.assertEqual({key: self.state[key] for key in self.initial}, self.initial)

    async def test_session_starts_even_when_vote_channel_publication_is_unavailable(self):
        staff = self.interaction(staff=True)
        send_vote_notice = self.channels[VOTE_CHANNEL].send.side_effect
        self.channels[VOTE_CHANNEL].send.side_effect = discord.HTTPException(Mock(status=503), "Unavailable")
        with self.assertLogs("GBRP", level="ERROR"):
            await self.cog.apply_action(staff, "votacao", poll_fields(POLL_INPUT))
            await self.cog.apply_action(staff, "online")

        notice = self.channels[SSU_CHANNEL].send.await_args.kwargs
        self.assertEqual(notice["content"], f"🔔 <@&{SSU_PING_ROLE}>")
        self.assertEqual(notice["allowed_mentions"].to_dict(), {"parse": [], "roles": [SSU_PING_ROLE]})
        self.assertEqual(self.channels[VOTE_CHANNEL].send.await_count, 2)
        self.assertIsNone(self.channels[VOTE_CHANNEL].send.await_args.kwargs["content"])
        self.assertNotIn("votacao", self.state["sessaoTeste"])

        self.channels[VOTE_CHANNEL].send.side_effect = send_vote_notice
        await self.cog.apply_action(staff, "online")
        staff.edit_original_response.assert_awaited_with(content="A sessão já está aberta.")
        self.channels[SSU_CHANNEL].send.assert_awaited_once()

    async def test_start_removes_an_unacknowledged_ballot_without_republishing_it(self):
        staff = self.interaction(staff=True)
        original = self.update

        async def fail_second_write(mutate):
            if self.store.update.await_count == 2:
                raise RuntimeError("database offline")
            return await original(mutate)

        self.store.update = AsyncMock(side_effect=fail_second_write)
        with self.assertRaisesRegex(RuntimeError, "database offline"):
            await self.cog.apply_action(staff, "votacao", poll_fields(POLL_INPUT))
        self.store.update = original

        await self.cog.apply_action(staff, "online")
        self.assertEqual(list(self.messages[VOTE_CHANNEL]), [20, 22])
        self.assertEqual(self.channels[VOTE_CHANNEL].send.await_count, 2)
        self.assertIsNone(self.channels[VOTE_CHANNEL].send.await_args.kwargs["content"])

    async def test_restart_applies_new_embed_to_both_existing_status_notices(self):
        await self.cog.apply_action(self.interaction(staff=True), "online")
        for posted in self.state["sessaoTeste"]["publicados"].values():
            posted.pop("versaoVisual")
        restarted = Session(self.bot, self.store)
        self.assertTrue(await restarted.sync())
        for posted in self.state["sessaoTeste"]["publicados"].values():
            self.assertEqual(posted["versaoVisual"], EMBED_VERSION)
        self.assertEqual(self.edits.await_count, 2)
        for channel in self.channels.values():
            channel.send.assert_awaited_once()
        self.assertTrue(await restarted.sync())
        self.assertEqual(self.edits.await_count, 2)

    async def test_server_start_up_is_the_only_mention_even_if_role_is_not_mentionable(self):
        channel = self.channels[VOTE_CHANNEL]
        channel.guild.get_role.return_value.mentionable = False
        channel.permissions_for.return_value.mention_everyone = False
        staff = self.interaction(staff=True, member_id=DEVELOPER_ID)
        with self.assertLogs("GBRP", level="WARNING") as logs:
            await self.cog.apply_action(staff, "votacao", poll_fields(POLL_INPUT))
        channel.guild.get_role.assert_called_once_with(SSU_PING_ROLE)
        self.assertIn(str(SSU_PING_ROLE), logs.output[0])
        payload = channel.send.await_args.kwargs
        self.assertEqual(payload["content"], f"🔔 <@&{SSU_PING_ROLE}>")
        self.assertEqual(payload["allowed_mentions"].to_dict(), {"parse": [], "roles": [SSU_PING_ROLE]})

    async def test_pending_legacy_closure_ignores_old_dev_ping_flag(self):
        change_session(self.state, "offline")
        self.state["sessaoTeste"]["avisos"]["sessao"]["mencionar_dev"] = True
        self.assertTrue(await self.cog.sync())
        for channel in self.channels.values():
            self.assertIsNone(channel.send.await_args.kwargs["content"])
            self.assertEqual(channel.send.await_args.kwargs["allowed_mentions"].to_dict(), {"parse": []})

    async def test_cancel_ends_the_poll_without_a_result(self):
        staff = self.interaction(staff=True)
        await self.cog.apply_action(staff, "votacao", poll_fields(POLL_INPUT))
        await self.cog.apply_action(staff, "cancelada")
        self.assertEqual(list(self.messages[VOTE_CHANNEL]), [20, 22])
        self.assertIn("Votação cancelada", self.messages[VOTE_CHANNEL][22].embeds[0].title)
        self.assertNotIn("votacao", self.state["sessaoTeste"])
        self.assertIsNone(self.channels[VOTE_CHANNEL].send.await_args.kwargs["view"])

    async def test_restart_recovers_notice_sent_before_database_ack(self):
        staff = self.interaction(staff=True)
        original = self.update
        async def fail_second_write(mutate):
            if self.store.update.await_count == 2:
                raise RuntimeError("database offline")
            return await original(mutate)

        self.store.update = AsyncMock(side_effect=fail_second_write)
        with self.assertRaisesRegex(RuntimeError, "database offline"):
            await self.cog.apply_action(staff, "votacao", poll_fields(POLL_INPUT))
        self.store.update = original
        restarted = Session(self.bot, self.store)
        self.assertTrue(await restarted.sync())
        self.channels[VOTE_CHANNEL].send.assert_awaited_once()
        self.assertEqual(self.state["sessaoTeste"]["publicados"]["votacao"]["id"], "21")
        self.assertEqual(self.edits.await_args.kwargs["content"], f"🔔 <@&{SSU_PING_ROLE}>")
        self.assertEqual(self.edits.await_args.kwargs["allowed_mentions"].to_dict(), {"parse": []})

    def test_weather_and_exactly_one_hour_per_field(self):
        for temperature, emoji in (("-2 °C", "❄️"), ("8,5", "🥶"), ("21.5", "🌤️"), ("32", "🔥")):
            self.assertTrue(weather(temperature).startswith(emoji))
        with self.assertRaises(CharacterError):
            weather("NaN")
        with self.assertRaises(CharacterError):
            poll_fields({**POLL_INPUT, "hora1": "19 20", "hora2": "19"})
