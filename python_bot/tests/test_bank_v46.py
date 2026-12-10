import asyncio
import unittest
from copy import deepcopy
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import discord

from python_bot.cogs.bank_hub import BankHub, initialize
from python_bot.cogs.bank_markets import (
    DAY, apply_fixed, fixed_value, markets, portfolio, redemption_value, trade_coin, trade_shares, update_quotes,
)
from python_bot.cogs.bank_operations import (
    close_account, decide_dividend, list_asset, pay_fine, pay_salary, register_company,
    request_dividend, start_conversion, tick,
)
from python_bot.cogs.casino import begin
from python_bot.cogs.economy import ECON_ADMIN, FACTION, ZONE, bank_history, economy, open_account, perform_pix
from python_bot.cogs.rg import CharacterError
from python_bot.cogs.rg_photo import slot_key, timestamp
from python_bot.config import GUILD_ID
from python_bot.tests.test_cogs import MemoryStore

OWNER = 111111111111111111
OTHER = 222222222222222222
A, B, SECOND = str(OWNER), str(OTHER), slot_key(OWNER, 2)


def example():
    state = {"rgs": {key: {"numero": number, "nome": name} for key, number, name in (
        (A, "RG1", "Helena"), (B, "RG2", "Miguel"), (SECOND, "RG3", "Marina"),
    )}}
    initialize(state)
    for key, rg in state["rgs"].items():
        open_account(state, key, rg["numero"])
    return state


class BankTransactions(unittest.TestCase):
    def setUp(self):
        self.state = example()
        self.e = economy(self.state)
        self.a, self.b = self.e["contas"][A], self.e["contas"][B]
        self.number = self.a["numero"]
        self.now = timestamp()

    def test_company_pix_conserves_balances_and_rejects_a_nonpositive_amount(self):
        business = register_company(self.e, B, "Transportadora", "Logística", "media")
        before = self.a["saldo"]
        tx = perform_pix(self.state, A, self.number, business["pix"], 1500, "one", "Serviço de RP")
        self.assertEqual((self.a["saldo"], business["saldo"]), (before - 1500, 1500))
        self.assertEqual(self.e["movimentos"][-1]["ref"], tx["id"])
        with self.assertRaises(CharacterError):
            perform_pix(self.state, A, self.number, business["pix"], -100, "two", "Inválido")
        perform_pix(self.state, business["id"], business["numero"], self.a["pix"], 1000, "three",
                    "Estorno", company=True)
        self.assertEqual((self.a["saldo"], business["saldo"]), (before - 500, 500))

    def test_fixed_compounds_at_contract_rate_and_waits_for_unlock(self):
        tx = apply_fixed(self.e, A, self.number, "CDB", 7, 50_000, 50, self.now)
        p = markets(self.e)["renda"][tx["aplicacao"]]
        self.assertEqual(fixed_value(p, self.now+DAY), 50_250)
        self.assertEqual(redemption_value(p, self.now+DAY), 50_000)
        mature = 50_000 * 10_050**7 // 10_000**7
        self.assertEqual(fixed_value(p, self.now+7*DAY), mature)
        self.a["judicialBlock"] = {"active": True}
        tick(self.state, self.now+8*DAY)
        self.assertEqual(p["status"], "ativa")
        self.a["judicialBlock"]["active"] = False
        tick(self.state, self.now+8*DAY)
        self.assertEqual(self.a["saldo"], 150_000+mature)
        tick(self.state, self.now+8*DAY)
        self.assertEqual(self.a["saldo"], 150_000+mature)

    def test_shares_inventory_quotes_and_dividends(self):
        c = register_company(self.e, A, "Comercial", "Lojas", "media")
        c["saldo"] = 1000
        list_asset(self.e, c["id"], "BVG3", 10, 1000, 5000)
        number = self.b["numero"]
        trade_shares(self.e, B, number, "BVG3", True, 3, 1000)
        self.assertEqual(self.e["ativos"]["BVG3"]["sistema"], 2)
        with self.assertRaises(CharacterError):
            trade_shares(self.e, B, number, "BVG3", True, 3, 1000)
        with self.assertRaises(CharacterError):
            trade_shares(self.e, B, number, "BVG3", False, 1, 999)
        trade_shares(self.e, B, number, "BVG3", False, 1, 1000)
        self.assertEqual(portfolio(self.e, B, self.now)["shares"]["BVG3"]["q"], 2)
        req = request_dividend(self.e, c["id"], 1000, A)
        decide_dividend(self.e, req["id"], True, A)
        tick(self.state, self.now)
        self.assertEqual(self.b["saldo"], 198_200)
        self.assertEqual(c["saldo"], 300)
        self.assertEqual(c["reservado"], 0)
        tick(self.state, self.now)
        self.assertEqual(self.b["saldo"], 198_200)

    def test_window_limits_quotes_in_both_directions(self):
        c = register_company(self.e, A, "Comercio", "Lojas", "media")
        list_asset(self.e, c["id"], "BVG3", 100, 10_000, 5000)
        asset = self.e["ativos"]["BVG3"]
        anchor = asset["ultima"]
        for direction in (0, 99):
            asset.update(preco=10_000, ultima=anchor, v43Quotes=[dict(em=anchor, preco=10_000)])
            rng = SimpleNamespace(randrange=lambda _: direction, randint=lambda low, high: high)
            for n in range(1, 7):
                update_quotes(self.e, anchor + n*300_000, rng)
            self.assertTrue(9500 <= asset["preco"] <= 10_500)
            self.assertNotEqual(asset["preco"], 10_000)

    def test_crypto_uses_six_decimals_and_never_uses_a_reopened_destination(self):
        z = markets(self.e)
        price = z["coins"]["GRC"]["preco"]
        trade_coin(self.e, A, self.number, "GRC", "compra", 1_250_100, price, 50)
        trade_coin(self.e, A, self.number, "GRC", "transferencia", 500_000, price, 50, (B, self.b["numero"]))
        self.assertEqual(z["wallets"][A]["GRC"]["q"], 750_100)
        self.assertEqual(z["wallets"][B]["GRC"]["q"], 500_000)
        with self.assertRaises(CharacterError):
            trade_coin(self.e, B, self.b["numero"], "GRC", "venda", 500_001, price, 50)
        old = self.b["numero"]
        close_account(self.state, B, old, A, "Teste de encerramento")
        current = open_account(self.state, B, "RG2")
        with self.assertRaises(CharacterError):
            trade_coin(self.e, A, self.number, "GRC", "transferencia", 1_000, price, 50, (B, old))
        self.assertEqual(current["saldo"], 200_000)
        self.assertEqual([r["tipo"] for r in bank_history(self.e, B)], ["saldo_inicial"])

    def test_removal_preserves_other_character_and_pays_fine_once(self):
        self.state["policial"] = {"registros": {"REG-1": dict(uid=SECOND, rg_numero="RG3", id="REG-1",
                                                              tipo="multa", situacao="ativo", valor_centavos=800)}}
        second = self.e["contas"][SECOND]
        with self.assertRaises(CharacterError):
            pay_fine(self.state, A, self.number, "REG-1", 800)
        close_account(self.state, A, self.number, B, "Justificativa de teste")
        self.assertIn(A, self.state["rgs"])
        pay_fine(self.state, SECOND, second["numero"], "REG-1", 800)
        self.assertEqual(second["saldo"], 199_200)
        with self.assertRaises(CharacterError):
            pay_fine(self.state, SECOND, second["numero"], "REG-1", 800)

    def test_weekly_salary_prefers_highest_and_is_idempotent_after_restart(self):
        cfg = markets(self.e)["salarios"]
        cfg.update(ativo=True, dia=3, hora="17:00", cargos={"1": {"valor": 1000}, "2": {"valor": 2000}})
        now = int(datetime(2026, 12, 9, 18, tzinfo=ZONE).timestamp())*1000
        self.assertEqual(pay_salary(self.state, A, {"1", "2"}, now)["valor"], 2000)
        restored = deepcopy(self.state)
        self.assertIsNone(pay_salary(restored, A, {"1", "2"}, now+DAY, manual=True))
        self.assertIsNone(pay_salary(restored, SECOND, {"1", "2"}, now+DAY, manual=True))
        self.assertEqual(pay_salary(restored, A, {"1"}, now+7*DAY)["valor"], 1000)

    def test_faction_processing_waits_and_resumes_without_repeating_credits(self):
        c = register_company(self.e, A, "Eventos", "Eventos RP", "media")
        self.a["sujo"] = 10_000
        job = start_conversion(self.state, A, self.number, c["id"], 10_000, A, self.now)
        self.a["judicialBlock"] = {"active": True}
        tick(self.state, self.now+300_000)
        self.assertEqual(job["status"], "retido")
        self.a["judicialBlock"]["active"] = False
        tick(self.state, self.now+900_000)
        self.assertEqual((job["status"], job["creditado"], self.a["saldo"], c["saldo"]), ("concluido", 8500, 208_500, 1500))
        tick(self.state, self.now+900_000)
        self.assertEqual(self.a["saldo"], 208_500)

    def test_free_casino_round_does_not_use_bank_balance(self):
        with patch("python_bot.cogs.casino.casino_result", return_value=(2, "Vitória")):
            row = begin(self.state, A, "dice", 1000, "", "123", free=True, account_number=self.number)
        self.assertTrue(row["recreativa"])
        self.assertEqual(row["entrada"], 0)
        self.assertEqual(self.a["saldo"], 200_000)
        self.assertEqual(self.state["cassinoRecreativo"]["jogadores"][A]["pontos"], 2)


class BankViews(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.store = MemoryStore(example())
        cog = SimpleNamespace(bot=None, store=self.store, audit=AsyncMock())
        self.hub = BankHub(cog)
        self.number = self.store.state["economia"]["contas"][A]["numero"]

    def interaction(self, id=1, roles=()):
        response = SimpleNamespace(is_done=lambda: False, send_message=AsyncMock(), edit_message=AsyncMock(),
                                   send_modal=AsyncMock(), defer=AsyncMock(), type=None)
        return SimpleNamespace(
            id=id, guild_id=GUILD_ID, user=SimpleNamespace(id=OWNER, roles=[SimpleNamespace(id=r) for r in roles]),
            response=response, message=None, edit_original_response=AsyncMock(),
        )

    def view(self, interaction):
        return interaction.response.send_message.await_args.kwargs["view"]

    def validate(self, view):
        layout = view.to_components()
        self.assertEqual(layout[0]["type"], 17)
        components = list(view.walk_children())
        self.assertLessEqual(len(components), 40)
        ids = [c.custom_id for c in components if getattr(c, "custom_id", None)]
        self.assertEqual(len(set(ids)), len(ids))
        self.assertLessEqual(sum(len(c.content) for c in components if isinstance(c, discord.ui.TextDisplay)), 4000)

    async def test_personal_and_admin_layouts_and_revoked_role(self):
        player = self.interaction()
        await self.hub.personal(player, A, self.number)
        self.validate(self.view(player))
        admin = self.interaction(2, ECON_ADMIN)
        await self.hub.staff(admin)
        view = self.view(admin)
        self.validate(view)
        self.assertFalse(await view.interaction_check(self.interaction(3)))
        self.assertTrue(self.hub.public_card().is_persistent())
        self.assertTrue(self.hub.public_view().is_persistent())

    async def test_original_pix_menu_and_statement_payload(self):
        ctx = self.interaction()
        await self.hub.pix_targets(ctx, A, self.number)
        menu = self.view(ctx)
        self.validate(menu)
        rows = [row.children for row in menu.children[0].children if isinstance(row, discord.ui.ActionRow)]
        self.assertEqual([[button.label for button in row] for row in rows],
                         [["Transferir para pessoa", "Transferir para empresa"], ["Digitar chave PIX", "Voltar"]])
        self.assertEqual(menu.to_components()[0]["accent_color"], 0x00569B)
        recipient = self.interaction()
        await rows[0][0].callback(recipient)
        list_panel = self.view(recipient)
        self.validate(list_panel)
        selector = next(item for item in list_panel.walk_children() if isinstance(item, discord.ui.Select))
        self.assertEqual([choice.value for choice in selector.options], [B])
        statement = self.interaction()
        await self.hub.personal_history(statement, A, self.number)
        payload = statement.response.send_message.await_args.kwargs
        self.validate(payload["view"])
        self.assertIn(payload["file"].filename, str(payload["view"].to_components()))
        payload["file"].close()

    async def test_original_investment_sections_and_buttons(self):
        for method, colour, headings in (
            (self.hub.fixed, 0x0759A1, ("## 💰 Meu patrimônio", "## 📋 Produtos disponíveis", "## 💼 Minhas aplicações")),
            (self.hub.investments, 0x0759A1, ("## 💼 Meu patrimônio", "## 🏦 Aplicações bancárias", "## 🪙 Criptomoedas")),
        ):
            with self.subTest(function=method.__name__):
                i = self.interaction()
                await method(i, A, self.number)
                view = self.view(i)
                self.validate(view)
                self.assertEqual(view.to_components()[0]["accent_color"], colour)
                text = [item.content.split("\n", 1)[0] for item in view.walk_children()
                        if isinstance(item, discord.ui.TextDisplay)]
                for heading in headings:
                    self.assertTrue(any(line.startswith(heading) for line in text))

    async def test_ranking_paginates_and_keeps_the_viewers_position(self):
        accounts = self.store.state["economia"]["contas"]
        for index in range(12):
            accounts[str(345678901234567890 + index)] = {
                **accounts[A], "nome": f"Classificado {index:02}", "saldo": 100_000_000 + index,
            }
        first = self.interaction()
        await self.hub.ranking(first, A, self.number)
        first_view = self.view(first)
        self.validate(first_view)
        next_page = next(item for item in first_view.walk_children()
                         if isinstance(item, discord.ui.Button) and item.label == "Próxima")
        second = self.interaction()
        await next_page.callback(second)
        second_view = self.view(second)
        self.validate(second_view)
        body = "\n".join(item.content for item in second_view.walk_children()
                         if isinstance(item, discord.ui.TextDisplay))
        self.assertIn("Página 2/2", body)
        self.assertIn("Classificado 00", body)
        self.assertIn(f"<@{OWNER}>", body)
        self.assertIn("**Sua posição:** #", body)
        self.assertNotIn("Classificado 11", body)

    async def test_confirmation_is_atomic_with_two_concurrent_clicks(self):
        prepare = self.interaction()
        calls = []
        def change(i, state):
            calls.append(i.id)
            return {"id": "TX-1234", "valor": 100}
        await self.hub.confirm(prepare, "Banrisul RP", "Confirmar", "Teste", change)
        view = self.view(prepare)
        button = next(c for c in view.walk_children() if getattr(c, "label", None) == "Confirmar")
        left, right = self.interaction(2), self.interaction(3)
        await asyncio.gather(button.callback(left), button.callback(right))
        self.assertEqual(len(calls), 1)
        self.assertEqual(self.store.state["economia"]["confirmacoesPython"], {"1": "TX-1234"})

    async def test_faction_event_confirmation_registers_credits_and_rejects_a_repeated_event(self):
        self.hub.member_roles = AsyncMock(return_value={str(FACTION)})
        admin = self.interaction(id=101, roles=ECON_ADMIN)
        admin.guild = SimpleNamespace(id=GUILD_ID)
        await self.hub.faction_rewards()(admin)
        modal = admin.response.send_modal.await_args.args[0]
        other_number = self.store.state["economia"]["contas"][B]["numero"]
        fields = {
            "tipo": "evento", "evento": "teste-evento", "valor": "3,01",
            "contas": f"{self.number} {other_number}", "motivo": "Teste de evento RP",
        }
        await modal.callback(admin, fields)
        button = next(c for c in self.view(admin).walk_children() if getattr(c, "label", None) == "Confirmar")
        await button.callback(admin)
        e = self.store.state["economia"]
        self.assertEqual([e["contas"][uid]["sujo"] for uid in (A, B)], [151, 150])
        event, = e["eventosRp"].values()
        self.assertTrue(event["id"].startswith("EVT-"))
        self.assertEqual(event["referencia"], "TESTE-EVENTO")
        self.assertEqual(len(event["recibos"]), 2)
        self.assertEqual(e["movimentos"][-1]["evento"], event["id"])
        retry = self.interaction(id=102, roles=ECON_ADMIN)
        retry.guild = admin.guild
        await modal.callback(retry, fields)
        repeated = next(c for c in self.view(retry).walk_children() if getattr(c, "label", None) == "Confirmar")
        await repeated.callback(retry)
        self.assertEqual(len(self.store.state["economia"]["eventosRp"]), 1)
        self.assertEqual(self.store.state["economia"]["contas"][A]["sujo"], 151)

    async def test_pix_stays_in_recipient_statement_when_discord_refuses_the_dm(self):
        receipt = await self.store.update(lambda state: perform_pix(
            state, A, self.number, state["economia"]["contas"][B]["pix"], 1500, "one", "Teste de PIX",
        ))
        recipient = SimpleNamespace(send=AsyncMock())
        self.hub.bot = SimpleNamespace(get_user=lambda _: recipient)
        for code in (50278, 50007):
            with self.subTest(code=code):
                recipient.send.side_effect = discord.Forbidden(Mock(status=403), {"code": code, "message": "DM blocked"})
                with self.assertLogs("GBRP", level="INFO") as logs:
                    await self.hub.notify(OTHER, "PIX recebido", receipt)
                self.assertEqual(logs.records[0].levelname, "INFO")
                self.assertIsNone(logs.records[0].exc_info)
                self.assertIn(str(code), logs.output[0])
        history = bank_history(self.store.state["economia"], B)
        self.assertTrue(any(row.get("ref") == receipt["id"] for row in history))
