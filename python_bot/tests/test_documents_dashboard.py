import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

import discord

from python_bot.cogs.documents import DOCUMENT_ADMIN_ROLES, Documents
from python_bot.cogs.economy import PF
from python_bot.cogs.rg import CharacterError
from python_bot.config import GUILD_ID
from python_bot.tests.test_cogs import MemoryStore

OWNER = 111111111111111111


class DocumentsDashboardTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.store = MemoryStore({
            "rgs": {str(OWNER): {"numero": "RG1", "nome": "Helena"}},
            "documentos": {"FUNC-1": {
                "id": "FUNC-1", "tipo": "funcional", "uid": str(OWNER), "rg": "RG1",
                "v41Instituicao": "PF", "status": "ativo",
            }},
        })
        self.audit = AsyncMock()
        self.cog = Documents(SimpleNamespace(get_cog=lambda _: SimpleNamespace(audit=self.audit)), self.store)

    def interaction(self, *role_ids):
        return SimpleNamespace(
            guild_id=GUILD_ID, user=SimpleNamespace(id=222, roles=[SimpleNamespace(id=r) for r in role_ids]),
            response=SimpleNamespace(send_message=AsyncMock(), send_modal=AsyncMock(), edit_message=AsyncMock(),
                                     is_done=lambda: False),
            message=None,
            edit_original_response=AsyncMock(),
        )

    def panel_text(self, interaction):
        view = interaction.response.send_message.await_args.kwargs["view"]
        return "\n".join(item.content for item in view.walk_children() if isinstance(item, discord.ui.TextDisplay))

    async def test_panel_keeps_document_permissions(self):
        admin = self.interaction(next(iter(DOCUMENT_ADMIN_ROLES)))
        await self.cog.dashboard(admin)
        self.assertIn("Identidades funcionais", self.panel_text(admin))
        self.assertIn("Portes RP", self.panel_text(admin))
        police = self.interaction(PF)
        await self.cog.dashboard(police)
        self.assertNotIn("**Identidades funcionais**", self.panel_text(police))
        self.assertIn("Portes RP", self.panel_text(police))
        outsider = self.interaction()
        await self.cog.dashboard(outsider)
        outsider.response.send_message.assert_awaited_once_with(
            "Sem autorização para administrar documentos.", ephemeral=True,
        )

    async def test_permit_selection_binds_the_exact_rg_until_commit(self):
        police = self.interaction(PF)
        await self.cog.select_permit_profile(police, OWNER)
        payload = police.response.edit_message.await_args.kwargs
        self.assertEqual(payload["view"].children[0].accent_colour.value, 0x1F3A70)
        choose = next(item for item in payload["view"].walk_children()
                      if isinstance(item, discord.ui.Button) and item.label.startswith("Personagem 1"))
        await choose.callback(police)
        modal = police.response.send_modal.await_args.args[0]
        self.assertEqual(set(modal.fields), {"dias", "motivo"})
        self.store.state["rgs"][str(OWNER)]["numero"] = "RG2"
        with self.assertRaisesRegex(CharacterError, "aprovado e atual"):
            await modal.callback(police, {"dias": "30", "motivo": "Fundamentação RP"})
        self.assertEqual(len(self.store.state["documentos"]), 1)

    async def test_permit_issue_and_status_change_register_audit(self):
        police = self.interaction(PF)
        await self.cog.open_issue_form(police)
        issue = police.response.send_modal.await_args.args[0]
        police.response.is_done = lambda: True
        await issue.callback(police, {"titular": f"{OWNER} 1", "dias": "30", "motivo": "Fundamentação RP"})
        permit = next(row for row in self.store.state["documentos"].values() if row["tipo"] == "porte")
        self.audit.assert_awaited_once()
        police.edit_original_response.assert_awaited_once()

        await self.cog.open_manage_form(police)
        manage = police.response.send_modal.await_args.args[0]
        with self.assertRaisesRegex(CharacterError, "sem autorização"):
            await manage.callback(police, {"codigo": "FUNC-1", "acao": "suspender", "dias": "3", "motivo": "Teste RP"})
        await manage.callback(police, {"codigo": permit["id"], "acao": "suspender", "dias": "3", "motivo": "Teste RP"})
        self.assertEqual(self.store.state["documentos"][permit["id"]]["status"], "suspenso")
        self.assertEqual(self.audit.await_count, 2)
