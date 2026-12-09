import unittest
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import patch

from python_bot.cogs.casino import blackjack_value, begin, poker_rank
from python_bot.cogs.economy import PC, PF, authorization_allows, funds, open_account, perform_pix, statement_rows
from python_bot.cogs.rg import CharacterError
from python_bot.cogs.rg_photo import slot_key
from python_bot.config import GUILD_ID

A, B = "111111111111111111", "222222222222222222"


class FinanceTests(unittest.TestCase):
    def setUp(self):
        self.state = {"rgs": {
            A: {"numero": "RG1", "nome": "Personagem A"},
            B: {"numero": "RG2", "nome": "Personagem B"},
        }}
        self.sender = open_account(self.state, A, "RG1")
        self.receiver = open_account(self.state, B, "RG2")

    def test_pix_has_balanced_ledger_and_prevents_replay(self):
        receipt = perform_pix(self.state, A, self.sender["numero"], self.receiver["pix"], 250, "1", "RP")
        self.assertEqual(self.sender["saldo"], 199750)
        self.assertEqual(self.receiver["saldo"], 200250)
        sent, received = self.state["economia"]["movimentos"][-2:]
        self.assertEqual(receipt["tipo"], "pix")
        self.assertEqual(sent["valor"] + received["valor"], 0)
        self.assertEqual(received["ref"], receipt["id"])
        with self.assertRaisesRegex(CharacterError, "já foi registrado"):
            perform_pix(self.state, A, self.sender["numero"], self.receiver["pix"], 250, "1", "RP")

    def test_pix_confirmation_guards_replaced_account_and_own_characters(self):
        first = deepcopy(self.state)
        with self.assertRaisesRegex(CharacterError, "destino mudou"):
            perform_pix(self.state, A, self.sender["numero"], self.receiver["pix"], 250, "1", "RP", (B, "ancienne"))
        self.assertEqual(self.state, first)
        own_slot = slot_key(int(A), 2)
        self.state["rgs"][own_slot] = {"numero": "RG3", "nome": "Mesmo titular"}
        account = open_account(self.state, own_slot, "RG3")
        with self.assertRaisesRegex(CharacterError, "próprios personagens"):
            perform_pix(self.state, A, self.sender["numero"], account["pix"], 250, "2", "RP")

    def test_mandate_is_scoped_to_the_officer_corporation_target_and_period(self):
        warrant = dict(ativo=True, ate=2000, tipo="pessoa", alvo=A, corporacao="PC", inicioPeriodo=1000, fimPeriodo=1900)
        def officer(role):
            return SimpleNamespace(guild_id=GUILD_ID, user=SimpleNamespace(id=int(B), roles=[SimpleNamespace(id=role)]))
        with patch("python_bot.cogs.economy.timestamp", return_value=1500):
            self.assertTrue(authorization_allows(officer(PC), warrant))
            self.assertFalse(authorization_allows(officer(PF), warrant))
            self.assertFalse(authorization_allows(officer(PC), {**warrant, "policialAutorizado": "333333333333333333"}))
        self.state["economia"]["movimentos"] = [
            dict(id=1, uid=A, em=1500, tipo="pix"), dict(id=2, uid=B, em=1500, tipo="pix"),
            dict(id=3, uid=A, em=2000, tipo="pix"), dict(id=4, uid=A, em=1500, tipo="lavagem_reservada"),
        ]
        self.assertEqual([row["id"] for row in statement_rows(self.state["economia"], warrant)], [1])

    def test_casino_retains_legacy_amounts_and_round_history(self):
        with patch("python_bot.cogs.casino.casino_result", return_value=(2000, "Vitória")):
            row = begin(self.state, A, "dice", 1000, "", "10")
        self.assertEqual(row["entrada"], 1000)
        self.assertEqual(row["premio"], 2000)
        self.assertEqual(self.sender["saldo"], 201000)
        self.assertEqual(self.state["cassinoRecreativo"]["jogadores"][A]["partidas"], 1)
        self.assertEqual(funds(-123456789), "-R$ 1.234.567,89")
        with self.assertRaises(CharacterError):
            begin(self.state, A, "dice", 1000, "", "10")

    def test_cards_handle_ace_low_and_blackjack_multiple_aces(self):
        self.assertEqual(blackjack_value([{"r": 14}, {"r": 14}, {"r": 9}]), 21)
        self.assertEqual(blackjack_value([{"r": 14}, {"r": 13}, {"r": 12}]), 21)
        self.assertEqual(poker_rank([{"r": rank, "s": "♠"} for rank in (14, 2, 3, 4, 5)]), (8, 5))
