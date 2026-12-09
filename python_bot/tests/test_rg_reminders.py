import unittest
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from python_bot.cogs.rg_photo import DEADLINE_MS, slot_key
from python_bot.cogs.rg_reminders import RGReminders, pending_recipients
from python_bot.config import DEVELOPER_ID, GUILD_ID

NOW = DEADLINE_MS - 3600_000
OWNER, APPROVED, SENT, REPLACED = (111111111111111111, 222222222222222222, 333333333333333333, 444444444444444444)


def fixture():
    first, second = slot_key(OWNER, 1), slot_key(OWNER, 2)
    rows = {
        first: dict(numero="R1", status="aguardando"),
        second: dict(numero="R2", status="negado"),
        str(APPROVED): dict(numero="R3", status="aprovado"),
        str(SENT): dict(numero="R4", status="pendente"),
        str(REPLACED): dict(numero="R5", status="aguardando"),
    }
    records = {key: dict(numero=row["numero"], status="aprovado") for key, row in rows.items()}
    records[str(REPLACED)]["numero"] = "NOVO-RG"
    return {"rgs": records, "campanhaFotoRG": {"entries": rows}}


class RGReminderTests(unittest.IsolatedAsyncioTestCase):
    async def test_dm_only_dev_and_only_pending_rg_once_per_owner(self):
        state = fixture()
        user = SimpleNamespace(bot=False, send=AsyncMock())
        bot = SimpleNamespace(get_user=Mock(return_value=user), fetch_user=AsyncMock())

        async def update(fn):
            return fn(state)

        store = SimpleNamespace(read=AsyncMock(side_effect=lambda: deepcopy(state)), update=update)
        cog = RGReminders(bot, store)
        progress = SimpleNamespace(edit=AsyncMock())
        ctx = SimpleNamespace(
            author=SimpleNamespace(id=OWNER), guild=SimpleNamespace(id=GUILD_ID), reply=AsyncMock(return_value=progress),
        )
        with patch("python_bot.cogs.rg_reminders.timestamp", return_value=NOW):
            await cog.remind.callback(cog, ctx)
            user.send.assert_not_awaited()
            store.read.assert_not_awaited()
            ctx.author.id = DEVELOPER_ID
            await cog.remind.callback(cog, ctx)
            user.send.assert_awaited_once()
            bot.get_user.assert_called_once_with(OWNER)
            card = user.send.call_args.kwargs["embed"]
            self.assertIn("só a foto do RG", card.description)
            self.assertIn("/atualizar rg", card.fields[0].value)
            self.assertIn("R1", card.fields[1].value)
            self.assertIn("R2", card.fields[1].value)
            await cog.remind.callback(cog, ctx)
            user.send.assert_awaited_once()

    def test_closed_or_expired_campaign_is_not_messaged(self):
        state = fixture()
        self.assertEqual(pending_recipients(state, DEADLINE_MS), {})
        state["campanhaFotoRG"]["encerradoEm"] = NOW
        self.assertEqual(pending_recipients(state, NOW), {})
