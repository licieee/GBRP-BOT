import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from python_bot.cogs.economy import Form


class FormResponseTests(unittest.IsolatedAsyncioTestCase):
    async def test_defer_uses_new_response_for_legacy_components_panel(self):
        callback = AsyncMock()
        form = Form("Ticket", (("motivo", "Motivo", 800, 8),), callback)
        form.fields["motivo"]._value = "Problema no atendimento"
        response = SimpleNamespace(defer=AsyncMock())
        interaction = SimpleNamespace(
            response=response, message=SimpleNamespace(flags=SimpleNamespace(components_v2=True)),
        )
        await form.on_submit(interaction)
        response.defer.assert_awaited_once_with(ephemeral=True, thinking=True)
        callback.assert_awaited_once_with(interaction, {"motivo": "Problema no atendimento"})

    async def test_announcement_can_edit_its_existing_embed_editor(self):
        for components_v2, thinking in ((False, False), (True, True)):
            form = Form("Editor", (), AsyncMock(), edit_source=True)
            response = SimpleNamespace(defer=AsyncMock())
            await form.on_submit(SimpleNamespace(
                response=response, message=SimpleNamespace(flags=SimpleNamespace(components_v2=components_v2)),
            ))
            response.defer.assert_awaited_once_with(ephemeral=True, thinking=thinking)
