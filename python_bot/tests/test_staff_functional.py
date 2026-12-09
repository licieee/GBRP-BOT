import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from python_bot.cogs.discipline import Discipline, DisciplinePanel, disciplinary_access, management_access
from python_bot.cogs.documents import FunctionalView, functional_cards
from python_bot.config import GUILD_ID, RG_REVIEW_ROLE

OWNER = 111111111111111111


def interaction(roles, guild_id=GUILD_ID):
    return SimpleNamespace(
        guild_id=guild_id, user=SimpleNamespace(id=OWNER, roles=[SimpleNamespace(id=role) for role in roles]),
        response=SimpleNamespace(send_modal=AsyncMock(), send_message=AsyncMock(), is_done=lambda: False),
    )


class StaffFunctionalTests(unittest.IsolatedAsyncioTestCase):
    async def test_official_staff_can_open_both_forms_without_gaining_apply_permission(self):
        cog = Discipline(None, None)
        ctx = interaction({RG_REVIEW_ROLE})
        self.assertTrue(management_access(ctx))
        self.assertFalse(disciplinary_access(ctx))
        panel = DisciplinePanel(cog, OWNER, can_apply=False)
        self.assertTrue(panel.begin.disabled)
        self.assertFalse(panel.archive.disabled)
        self.assertFalse(panel.revoke.disabled)
        self.assertTrue(await panel.interaction_check(ctx))
        for action in ("revoke", "archive"):
            await cog.manage_form(ctx, action)
        self.assertEqual(ctx.response.send_modal.await_count, 2)
        self.assertFalse(management_access(interaction(set())))
        self.assertFalse(management_access(interaction({RG_REVIEW_ROLE}, 0)))

    async def test_functional_keeps_each_record_on_a_page_with_its_status(self):
        key = str(OWNER)
        records = {
            code: dict(id=code, uid=key, rg="RP-1", tipo="funcional", v41Instituicao=code,
                       v41Vinculo=True, status=status, instituicao=title, matricula=code)
            for code, title, status in (("PC", "Polícia Civil", "ativo"), ("PF", "Polícia Federal", "suspenso"))
        }
        profiles = {key: {"numero": "RP-1", "nome": "Personagem RP"}}
        cards = functional_cards(OWNER, profiles, records, thumbnail="https://example.com/avatar.png")
        view = FunctionalView(None, OWNER, OWNER, cards, [], profiles)
        self.assertEqual(len(cards), 2)
        self.assertIn("Polícia Civil", view.current().title)
        self.assertIn("1/2", view.current().footer.text)
        self.assertTrue(view.previous.disabled)
        view.page = 1
        self.assertIn("Polícia Federal", view.current().title)
        self.assertEqual(view.current().fields[1].value, "**🟡 SUSPENSA**")
        self.assertTrue(view.next.disabled)
