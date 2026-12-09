import unittest
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock

from python_bot.cogs.functional_publications import FunctionalPublications, footer_marker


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
        published = {}

        async def publish(_, title, card):
            msg = SimpleNamespace(id=len(published) + 1, channel=channel, embeds=[card], edit=AsyncMock())
            published[title] = msg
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
