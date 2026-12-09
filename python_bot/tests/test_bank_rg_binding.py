import hashlib
import json
import unittest
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from python_bot.cogs.bank_hub import BankHub
from python_bot.cogs.bank_operations import legacy_rg_binding, personal_account, repair_legacy_rg_binding
from python_bot.cogs.rg import CharacterError
from python_bot.cogs.rg_photo import slot_key
from python_bot.config import GUILD_ID
from python_bot.tests.test_cogs import MemoryStore

OWNER = 111111111111111111
FIRST, SECOND = slot_key(OWNER, 1), slot_key(OWNER, 2)
FINGERPRINT = hashlib.sha256(
    json.dumps([FIRST, "BANCO-1", "RG-ANTIGO", "RG-ATUAL"], separators=(",", ":")).encode()
).hexdigest()


def snapshot():
    return {
        "rgs": {FIRST: {"numero": "RG-ATUAL", "nome": "Primeiro", "status": "aprovado"},
                SECOND: {"numero": "RG-2", "nome": "Segundo", "status": "aprovado"}},
        "economia": {"contas": {
            FIRST: {"numero": "BANCO-1", "uid": FIRST, "nome": "Primeiro", "rg": "RG-ANTIGO", "saldo": 1000, "pix": "PIX-1"},
            SECOND: {"numero": "BANCO-2", "uid": SECOND, "nome": "Segundo", "rg": "RG-2", "saldo": 2000},
        }, "movimentos": [{"id": "TX-1", "tipo": "saldo_inicial", "uid": FIRST, "conta": "BANCO-1", "valor": 1000}]},
    }


class BankRGBindingTests(unittest.IsolatedAsyncioTestCase):
    async def test_exact_repair_preserves_other_data_and_creates_backup_once(self):
        initial = snapshot()
        store = MemoryStore(initial)
        with patch("python_bot.cogs.bank_operations.VERIFIED_RG_REBIND", FINGERPRINT):
            self.assertTrue(await repair_legacy_rg_binding(store, await store.read()))
            self.assertFalse(await repair_legacy_rg_binding(store, await store.read()))
        expected = deepcopy(initial)
        expected["economia"]["contas"][FIRST]["rg"] = "RG-ATUAL"
        self.assertEqual(expected, store.state)
        self.assertEqual(store.backups, [initial])
        self.assertEqual(personal_account(store.state, FIRST, "BANCO-1")["saldo"], 1000)

    def test_other_account_or_ambiguous_registration_is_rejected(self):
        state = snapshot()
        with self.assertRaisesRegex(CharacterError, "RG está aprovado"):
            personal_account(state, FIRST)
        with patch("python_bot.cogs.bank_operations.VERIFIED_RG_REBIND", FINGERPRINT):
            self.assertIsNone(legacy_rg_binding(state, SECOND))
            state["rgs"][SECOND]["numero"] = "RG-ATUAL"
            self.assertIsNone(legacy_rg_binding(state, FIRST))
            state["rgs"][SECOND]["numero"] = "RG-2"
            state["rgs"][FIRST]["status"] = "processando"
            self.assertIsNone(legacy_rg_binding(state, FIRST))

    async def test_bank_picker_reconciles_target_before_opening_first_account(self):
        store = MemoryStore(snapshot())
        hub = BankHub(SimpleNamespace(bot=None, store=store))
        response = SimpleNamespace(is_done=lambda: True)
        i = SimpleNamespace(user=SimpleNamespace(id=OWNER, roles=[]), guild_id=GUILD_ID, response=response,
                            edit_original_response=AsyncMock())
        with patch("python_bot.cogs.bank_operations.VERIFIED_RG_REBIND", FINGERPRINT):
            await hub.characters(i)
            view = i.edit_original_response.await_args.kwargs["view"]
            access = next(child for child in view.walk_children()
                          if getattr(child, "label", "") == "Acessar personagem 1")
            await access.callback(i)
        panels = i.edit_original_response.await_args_list
        self.assertEqual(len(panels), 2)
        self.assertIn("🏦 Conta digital", str(panels[-1].kwargs["view"].to_components()))
