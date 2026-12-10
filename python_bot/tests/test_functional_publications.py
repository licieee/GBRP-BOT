import unittest
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import discord

from python_bot.cogs.functional_publications import FunctionalPublications, character_title, footer_marker
from python_bot.config import FUNCTIONAL_CHANNEL_ID, GUILD_ID, PERMIT_FORUM_ID


class PublicationTests(unittest.IsolatedAsyncioTestCase):
    def fixture(self):
        state = {"documentos": {
            "id-later": {"tipo": "funcional", "nome": "Segundo", "em": 2000, "status": "ativo"},
            "id-first": {"tipo": "funcional", "nome": "Primeiro", "em": 1000, "status": "ativo"},
            "porte": {"tipo": "porte", "em": 3000},
        }}
        store = SimpleNamespace(
            read=AsyncMock(side_effect=lambda: deepcopy(state)),
            update=AsyncMock(side_effect=lambda mutate: mutate(state)),
        )
        channel = SimpleNamespace(id=10)
        cog = FunctionalPublications(None, store)
        cog.destination = AsyncMock(return_value=channel)
        cog.recover_messages = AsyncMock(return_value={})
        published = {}

        async def publish(_, name, card):
            msg = SimpleNamespace(id=len(published) + 1, channel=channel, embeds=[card], edit=AsyncMock(), name=name)
            published[card.title] = msg
            return msg

        cog.publish = AsyncMock(side_effect=publish)
        cog.get_message = AsyncMock(side_effect=lambda reference: next(
            msg for msg in published.values() if str(msg.id) == reference["mensagem"]
        ))
        return state, store, cog, published

    async def test_backfill_uses_issue_order_and_restart_skips_unchanged_posts(self):
        state, store, cog, published = self.fixture()
        await cog.reconcile()
        self.assertEqual(list(published), ["FUNCIONAL #0001", "FUNCIONAL #0002"])
        self.assertEqual([post.name for post in published.values()], ["Primeiro", "Segundo"])
        self.assertEqual(published["FUNCIONAL #0001"].embeds[0].footer.text, footer_marker("id-first"))
        new_process = FunctionalPublications(None, store)
        new_process.destination = AsyncMock()
        new_process.get_message = AsyncMock()
        await new_process.reconcile()
        new_process.destination.assert_not_called()
        new_process.get_message.assert_not_called()
        self.assertNotIn("porte", state["publicacoesFuncionais"]["registros"])

    async def test_status_or_removal_edits_original_message_and_keeps_title(self):
        state, _, cog, published = self.fixture()
        await cog.reconcile()
        first = published["FUNCIONAL #0001"]
        state["documentos"]["id-first"]["status"] = "revogado"
        await cog.reconcile()
        card = first.edit.await_args.kwargs["embed"]
        self.assertEqual(card.title, "FUNCIONAL #0001")
        self.assertIn("REVOGADA", [field.value.strip("*") for field in card.fields])
        del state["documentos"]["id-first"]
        await cog.reconcile()
        card = first.edit.await_args.kwargs["embed"]
        self.assertIn("ARQUIVADA", [field.value.strip("*") for field in card.fields])
        self.assertEqual(cog.publish.await_count, 2)

    async def test_retries_a_saved_attempt_without_creating_duplicate(self):
        state, _, cog, published = self.fixture()
        await cog.reconcile()
        first = published["FUNCIONAL #0001"]
        ref = state["publicacoesFuncionais"]["registros"]["id-first"]
        ref.pop("mensagem")
        cog.recover_messages = AsyncMock(return_value={footer_marker("id-first"): first})
        await cog.reconcile()
        self.assertEqual(cog.publish.await_count, 2)
        self.assertEqual(ref["mensagem"], str(first.id))


    async def test_existing_functional_topic_is_renamed_once_without_editing_its_card(self):
        state, store, cog, published = self.fixture()
        await cog.reconcile()
        msg = published["FUNCIONAL #0001"]
        thread = Mock(spec=discord.Thread)
        thread.id, thread.parent_id, thread.name, thread.archived = msg.id, FUNCTIONAL_CHANNEL_ID, "FUNCIONAL #0001", True
        thread.guild = SimpleNamespace(id=GUILD_ID)
        thread.edit = AsyncMock()
        msg.channel, msg.author = thread, SimpleNamespace(id=999)
        cog.bot = SimpleNamespace(user=msg.author)
        previous = state["publicacoesFuncionais"]["registros"]["id-first"]
        previous.pop("nomeTopico")
        await cog.reconcile()
        self.assertEqual([call.kwargs for call in thread.edit.await_args_list],
                         [{"archived": False}, {"name": "Primeiro"}, {"archived": True}])
        msg.edit.assert_not_awaited()
        self.assertEqual(msg.embeds[0].title, "FUNCIONAL #0001")
        await cog.reconcile()
        self.assertEqual(thread.edit.await_count, 3)
        self.assertEqual(cog.publish.await_count, 2)

    async def test_existing_permit_by_legacy_protocol_is_reused_and_new_permits_are_published(self):
        state, store, cog, _ = self.fixture()
        code = "PORTE-10001"
        edited = discord.Embed(title=f"Porte de arma RP • {code}")
        edited.set_footer(text=footer_marker(code))
        forum, thread = Mock(spec=discord.ForumChannel), Mock(spec=discord.Thread)
        forum.id, forum.guild = PERMIT_FORUM_ID, SimpleNamespace(id=GUILD_ID, me=None,
                                                                 active_threads=AsyncMock(return_value=[thread]))
        forum.flags = SimpleNamespace(require_tag=True)
        tag = SimpleNamespace(name="Registros de porte", moderated=False)
        forum.available_tags = [SimpleNamespace(name="Geral", moderated=False), tag]
        thread.id, thread.parent_id, thread.name, thread.archived = 17, forum.id, "Porte antigo", False
        thread.guild = forum.guild
        thread.edit = AsyncMock()
        legacy = SimpleNamespace(id=thread.id, channel=thread, embeds=[edited], author=SimpleNamespace(id=999), edit=AsyncMock())
        thread.fetch_message = AsyncMock(return_value=legacy)

        async def archived(**kwargs):
            for _ in ():
                yield _

        forum.archived_threads = archived
        state["documentos"] = {
            code: {"tipo": "porte", "nome": "Personagem RP", "status": "ativo", "motivo": "justificativa privada"},
            "PORTE-10002": {"tipo": "porte", "nome": "Outro Personagem", "status": "revogado",
                            "armas": ["colt_m1911", "beretta_m9"]},
        }
        cog = FunctionalPublications(SimpleNamespace(user=legacy.author, fetch_channel=AsyncMock(return_value=forum)), store)
        next_thread = SimpleNamespace(id=18)
        next_msg = SimpleNamespace(id=18, channel=next_thread, edit=AsyncMock())

        async def send(**options):
            next_msg.embeds = [options["embed"]]
            return SimpleNamespace(message=next_msg)

        forum.create_thread = AsyncMock(side_effect=send)
        await cog.reconcile("porte")
        thread.edit.assert_awaited_once_with(name="Personagem RP")
        self.assertEqual(legacy.edit.await_args.kwargs["embed"].title, edited.title)
        self.assertNotIn("justificativa privada", str(legacy.edit.await_args.kwargs["embed"].to_dict()))
        self.assertNotIn("Modelos autorizados no RP", str(legacy.edit.await_args.kwargs["embed"].to_dict()))
        cog.bot.fetch_channel.assert_awaited_once_with(PERMIT_FORUM_ID)
        self.assertEqual(forum.create_thread.await_args.kwargs["name"], "Outro Personagem")
        self.assertEqual(forum.create_thread.await_args.kwargs["applied_tags"], [tag])
        self.assertIn("REVOGADA", forum.create_thread.await_args.kwargs["embed"].fields[0].value)
        self.assertEqual(forum.create_thread.await_args.kwargs["embed"].fields[-1].value, "Colt M1911, Beretta M9")
        self.assertEqual(state["publicacoesPortes"]["registros"][code]["canal"], "17")
        await cog.reconcile("porte")
        forum.create_thread.assert_awaited_once()
        cog.get_message = AsyncMock(return_value=next_msg)
        state["documentos"]["PORTE-10002"]["arquivadoEm"] = 123
        await cog.reconcile("porte")
        self.assertIn("ARQUIVADA", next_msg.edit.await_args.kwargs["embed"].fields[0].value)
        self.assertEqual(next_msg.edit.await_args.kwargs["embed"].fields[-1].value, "Colt M1911, Beretta M9")
        forum.create_thread.assert_awaited_once()

    async def test_shared_channel_is_never_renamed(self):
        _, _, cog, _ = self.fixture()
        channel = Mock(spec=discord.Thread)
        channel.id, channel.parent_id, channel.archived = 999, FUNCTIONAL_CHANNEL_ID, False
        channel.edit = AsyncMock()
        card = discord.Embed(title="FUNCIONAL #0001")
        message = SimpleNamespace(id=1000, channel=channel, edit=AsyncMock())
        await cog.edit_message(message, card, thread_name="Personagem")
        channel.edit.assert_not_awaited()
        message.edit.assert_awaited_once()

    def test_character_title_fits_native_forum_limit(self):
        self.assertEqual(character_title("  Nome\n do\t personagem  "), "Nome do personagem")
        self.assertEqual(character_title("a" + "😀" * 52), "a" + "😀" * 49)
