import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import discord

from python_bot.cogs.whitelist import REVIEW_CHANNEL, Whitelist, respond, review_embed
from python_bot.panel_ui import panel_layout, panel_payload, send_panel
from python_bot.presentation import embed_card
from python_bot.runtime_logging import LoggedView


class PanelUITests(unittest.IsolatedAsyncioTestCase):
    async def test_layout_keeps_select_values_access_check_and_error_handler(self):
        controls = LoggedView(timeout=None)
        controls.interaction_check = AsyncMock(return_value=False)
        controls.on_error = AsyncMock()
        choice = discord.ui.Select(custom_id="test:select", options=[discord.SelectOption(label="Um", value="1")])
        callback = AsyncMock()

        async def handle(interaction):
            await callback(interaction, choice.values[0])

        choice.callback = handle
        controls.add_item(choice)
        layout = panel_layout(embed_card(section="Administração", title="Painel"), controls)
        self.assertTrue(layout.is_persistent())
        content, = layout.children
        self.assertEqual(content.children[0].content, "# Painel")
        self.assertIsInstance(content.children[-2], discord.ui.Separator)
        self.assertIsInstance(content.children[-3], discord.ui.ActionRow)
        select = next(item for item in layout.walk_children() if isinstance(item, discord.ui.Select))
        self.assertIsNot(select, choice)
        interaction = SimpleNamespace()
        self.assertFalse(await layout.interaction_check(interaction))
        controls.interaction_check.assert_awaited_once_with(interaction)
        select._values = ["1"]
        await select.callback(interaction)
        callback.assert_awaited_once_with(interaction, "1")
        error = RuntimeError()
        await layout.on_error(interaction, error, select)
        controls.on_error.assert_awaited_once_with(interaction, error, select)

    def test_original_conversion_preserves_order_currency_and_media(self):
        card = discord.Embed(title="Banrisul RP", description="Saldo **R$ 1.234,50**\n━━━━━━━━━━", colour=0x00569B)
        card.add_field(name="Conta", value="`0001`", inline=True)
        card.add_field(name="Multas", value="Nenhuma", inline=False)
        card.set_image(url="https://example.org/banner.png")
        card.set_footer(text="Área privada")
        view = panel_layout(card)
        container, = view.to_components()
        self.assertEqual(container["accent_color"], 0x00569B)
        self.assertEqual([part["type"] for part in container["components"]], [10, 10, 14, 10, 14, 10, 12, 14, 10])
        self.assertEqual([part["content"] for part in container["components"] if part["type"] == 10],
                         ["# Banrisul RP", "Saldo `R$ 1.234,50`", "**Conta** • `0001`",
                          "## Multas\nNenhuma", "-# Área privada"])

    async def test_edit_upgrades_a_legacy_panel_and_uses_view_only_afterwards(self):
        for already_v2 in (False, True):
            with self.subTest(already_v2=already_v2):
                response = SimpleNamespace(is_done=lambda: False, edit_message=AsyncMock())
                message = SimpleNamespace(flags=discord.MessageFlags(components_v2=already_v2))
                interaction = SimpleNamespace(message=message, response=response)
                await send_panel(interaction, embed_card(section="Administração", title="Nova aba"), edit=True)
                payload = response.edit_message.await_args.kwargs
                self.assertIsInstance(payload.pop("view"), discord.ui.LayoutView)
                payload.pop("allowed_mentions")
                self.assertEqual(payload, {} if already_v2 else {"content": None, "embed": None, "attachments": []})

    async def test_text_reply_to_deferred_v2_control_does_not_edit_the_panel(self):
        interaction = SimpleNamespace(
            response=SimpleNamespace(is_done=lambda: True, type=discord.InteractionResponseType.deferred_message_update),
            message=SimpleNamespace(flags=discord.MessageFlags(components_v2=True)),
            followup=SimpleNamespace(send=AsyncMock()), edit_original_response=AsyncMock(),
        )
        await respond(interaction, "Aviso privado")
        self.assertTrue(interaction.followup.send.await_args.kwargs["ephemeral"])
        interaction.edit_original_response.assert_not_awaited()

    def test_long_panel_keeps_all_details_as_a_visible_attachment(self):
        card = embed_card(section="Registro disciplinar", title="Provas", description="Detalhes")
        for index in range(5):
            card.add_field(name=str(index), value="x" * 1000, inline=False)
        view, files = panel_payload(card)
        self.assertLessEqual(view.content_length(), 3900)
        self.assertTrue(any(isinstance(item, discord.ui.File) for item in view.walk_children()))
        file, = files
        self.assertEqual(file.fp.read().count(b"x"), 5000)
        file.close()
        file.fp.close()

    def test_whitelist_review_resolves_requester_from_the_v2_footer(self):
        owner = "111111111111111111"
        view = panel_layout(review_embed(owner, ["Resposta"]))
        message = SimpleNamespace(
            flags=discord.MessageFlags(components_v2=True),
            components=[discord.components.Container(view.to_components()[0], None)],
        )
        with patch("python_bot.cogs.whitelist.is_staff", return_value=True):
            self.assertEqual(Whitelist.review_identity(SimpleNamespace(channel_id=REVIEW_CHANNEL, message=message)),
                             (owner, message))
