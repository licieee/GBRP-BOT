import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from python_bot.cogs.discipline import ApplyModal, DAY_MS, Discipline, DisciplineError, DisciplinePanel, ban_duration
from python_bot.config import GUILD_ID

MANAGER = 1517622790620975285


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

    async def test_ban_preview_needs_confirmation_before_publication(self):
        role = SimpleNamespace(id=MANAGER)
        member = SimpleNamespace(id=123, roles=[role])
        proof = b"\x89PNG\r\n\x1a\nproof"
        cog = SimpleNamespace(confirm_penalty=AsyncMock())
        interaction = SimpleNamespace(user=member, guild_id=GUILD_ID, edit_original_response=AsyncMock())
        modal = ApplyModal(cog, SimpleNamespace(id=321), "banimento")
        modal.selection._values = ["7"]
        modal.reason._value = "Motivo do comunicado temporário"
        modal.files._values = [SimpleNamespace(size=len(proof), read=AsyncMock(return_value=proof))]

        await modal.preview(interaction)
        cog.confirm_penalty.assert_not_awaited()
        preview = interaction.edit_original_response.call_args.kwargs
        self.assertIn("7 dias", preview["embed"].description)
        confirm = next(item for item in preview["view"].children if item.label == "Confirmar e publicar")
        await confirm.callback(interaction)
        cog.confirm_penalty.assert_awaited_once()
        self.assertEqual(cog.confirm_penalty.call_args.args[1]["duracaoMs"], 7 * DAY_MS)

    def test_management_panel_includes_history_even_without_apply(self):
        panel = DisciplinePanel(Discipline(None, None), owner=1, can_apply=False)
        self.assertTrue(panel.begin.disabled)
        self.assertFalse(panel.history.disabled)

    async def test_confirmation_persists_notice_without_calling_discord_ban(self):
        data = {}

        async def update(transform):
            return transform(data)

        cog = Discipline(None, SimpleNamespace(update=update, save_attachment=AsyncMock()))
        cog.publish_penalty = AsyncMock()
        discord_guild = SimpleNamespace(ban=AsyncMock(), fetch_member=AsyncMock())
        interaction = SimpleNamespace(
            user=SimpleNamespace(id=123, roles=[SimpleNamespace(id=MANAGER)], top_role=SimpleNamespace(name="Direção")),
            guild_id=GUILD_ID, guild=discord_guild, response=SimpleNamespace(defer=AsyncMock()),
            edit_original_response=AsyncMock(),
        )
        await cog.confirm_penalty(
            interaction,
            dict(alvo="321", tipo="banimento", motivo="Motivo do comunicado temporário",
                 quantidade=1, duracaoMs=7 * DAY_MS, duracao="7 dias"),
            [("prova.png", b"imagem")],
        )
        discord_guild.ban.assert_not_awaited()
        discord_guild.fetch_member.assert_not_awaited()
        cog.publish_penalty.assert_awaited_once()
        row = cog.publish_penalty.call_args.args[1]
        self.assertEqual(row["prazoEm"] - row["criadoEm"], 7 * DAY_MS)
        self.assertEqual(row["duracao"], "7 dias")
