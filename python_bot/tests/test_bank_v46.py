import asyncio
import unittest
from copy import deepcopy
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import discord
from discord.app_commands.namespace import ResolveKey

from python_bot.cogs.bank_hub import BankHub, initialize
from python_bot.cogs.bank_markets import (
    DAY, apply_fixed, cancel_order, fixed_value, market_move, markets, place_order, portfolio, redeem_fixed, redemption_value, trade_coin, trade_shares, update_quotes,
)
from python_bot.cogs.bank_operations import (
    close_account, decide_dividend, list_asset, pay_fine, pay_salary, register_company,
    request_dividend, start_conversion, tick,
)
from python_bot.cogs.casino import begin
from python_bot.cogs.economy import ECON_ADMIN, FACTION, JUDGES, MAX_BALANCE, ZONE, Economy, bank_history, economy, open_account, perform_pix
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
        markets(self.e)["taxas"]["CDB"] = 90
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

    def test_original_market_probabilities(self):
        for threshold, expected in ((55, (55, 40, 5)), (57, (57, 38, 5))):
            results = []
            for roll in range(100):
                rolls = iter((roll, 99))
                rng = SimpleNamespace(randrange=lambda _: next(rolls), randint=lambda lo, hi: hi)
                results.append(market_move(10_000, 10_000, threshold, 35, 0, rng))
            self.assertEqual(tuple(sum((value > 0, value < 0, value == 0)[i] for value in results)
                                   for i in range(3)), expected)

    def test_orders_match_partially_cancel_and_expire_without_reusing_reserves(self):
        company = register_company(self.e, A, "Comercio", "Lojas", "media")
        list_asset(self.e, company["id"], "BVG3", 10, 1000, 5000)
        asset = self.e["ativos"]["BVG3"]
        asset["ultima"] = self.now + 2 * DAY
        buy = place_order(self.e, B, self.b["numero"], "BVG3", "compra", 4, 930, "1D", self.now)["ordem"]
        sell = place_order(self.e, A, self.number, "BVG3", "venda", 2, 900, "7D", self.now + 1)["ordem"]
        with self.assertRaisesRegex(CharacterError, "livre"):
            trade_shares(self.e, A, self.number, "BVG3", False, 4, 1000)
        tick(self.state, self.now + 1)
        self.assertEqual(self.e["ordens"][sell]["status"], "executada")
        self.assertEqual(self.e["ordens"][buy]["resto"], 2)
        self.assertEqual(self.b["reservado"], 1860)
        self.assertEqual(self.b["saldo"], 198140)
        self.assertEqual(self.e["contas"][A]["saldo"] + self.b["saldo"], 400000)
        tick(self.state, self.now + 2)
        self.assertEqual(self.b["saldo"], 198140)
        cancel_order(self.e, B, self.b["numero"], buy)
        self.assertEqual(self.b["reservado"], 0)
        expiring = place_order(self.e, B, self.b["numero"], "BVG3", "compra", 1, 800, "1D", self.now)["ordem"]
        indefinite = place_order(self.e, B, self.b["numero"], "BVG3", "compra", 1, 800, "ATC", self.now)["ordem"]
        restored = deepcopy(self.state)
        tick(restored, self.now + DAY)
        tick(restored, self.now + DAY)
        rebuilt = economy(restored)
        self.assertEqual(rebuilt["ordens"][expiring]["status"], "expirada")
        self.assertEqual(rebuilt["ordens"][indefinite]["status"], "aberta")
        self.assertEqual(rebuilt["contas"][B]["reservado"], 800)

    def test_legacy_orders_are_preserved_and_account_rg_is_revalidated(self):
        company = register_company(self.e, A, "Comercio", "Lojas", "media")
        list_asset(self.e, company["id"], "BVG3", 10, 1000, 5000)
        order_id = place_order(self.e, B, self.b["numero"], "BVG3", "compra", 2, 1000, "ATC", self.now)["ordem"]
        self.state["rgs"][B]["numero"] = "SUBSTITUIDO"
        tick(self.state, self.now)
        self.assertEqual(self.e["ordens"][order_id]["resto"], 2)
        self.state["rgs"][B]["numero"] = "RG2"
        self.e["ordens"][order_id].pop("ordemPython")
        tick(self.state, self.now)
        self.assertEqual(self.e["ordens"][order_id]["resto"], 2)
        cancel_order(self.e, B, self.b["numero"], order_id)
        self.assertEqual(self.b["reservado"], 0)

    def test_window_limits_quotes_in_both_directions(self):
        c = register_company(self.e, A, "Comercio", "Lojas", "media")
        list_asset(self.e, c["id"], "BVG3", 100, 10_000, 5000)
        asset = self.e["ativos"]["BVG3"]
        anchor = asset["ultima"]
        for direction in (0, 94):
            asset.update(preco=10_000, ultima=anchor, v43Quotes=[dict(em=anchor, preco=10_000)])
            rng = SimpleNamespace(randrange=lambda _: direction, randint=lambda low, high: high)
            for n in range(1, 7):
                update_quotes(self.e, anchor + n*300_000, rng)
            self.assertTrue(9500 <= asset["preco"] <= 10_500)
            self.assertNotEqual(asset["preco"], 10_000)

    def test_bank_quotes_reach_without_crossing_the_rolling_window_boundary(self):
        c = register_company(self.e, A, "Comercio", "Lojas", "media")
        list_asset(self.e, c["id"], "BVG3", 100, 10_000, 5000)
        asset = self.e["ativos"]["BVG3"]
        for previous, roll, expected in ((10_495, 0, 10_500), (9_505, 70, 9_500)):
            asset.update(preco=previous, ultima=self.now, v43Anchor=previous,
                         v43Quotes=[dict(em=self.now - 300_000, preco=10_000), dict(em=self.now, preco=previous)])
            rolls = iter((roll, 0))
            coins = markets(self.e)["coins"]
            for coin in coins.values():
                coin["ultima"] = self.now + DAY
            rng = SimpleNamespace(randrange=lambda _: next(rolls), randint=lambda lo, hi: hi)
            update_quotes(self.e, self.now + 300_000, rng)
            self.assertEqual(asset["preco"], expected)

    def test_early_redemption_and_savings_have_different_rules(self):
        fixed = apply_fixed(self.e, A, self.number, "LCI", 15, 10_000, 40, self.now)
        savings = apply_fixed(self.e, A, self.number, "POUP", 0, 10_000, 30, self.now)
        early = redeem_fixed(self.e, A, self.number, fixed["aplicacao"], self.now + DAY)
        liquid = redeem_fixed(self.e, A, self.number, savings["aplicacao"], self.now + DAY)
        self.assertEqual((early["valor"], early["rendimento"]), (10_000, 0))
        self.assertEqual((liquid["valor"], liquid["rendimento"]), (10_030, 30))
        with self.assertRaises(CharacterError):
            redeem_fixed(self.e, A, self.number, savings["aplicacao"], self.now + DAY)

    def test_dividend_preserves_record_date_while_payment_is_pending(self):
        c = register_company(self.e, A, "Comercio", "Lojas", "media")
        c["saldo"] = 1_000
        list_asset(self.e, c["id"], "BVG3", 10, 1000, 5000)
        trade_shares(self.e, B, self.b["numero"], "BVG3", True, 5, 1000)
        row = request_dividend(self.e, c["id"], 1_000, A)
        decide_dividend(self.e, row["id"], True, A)
        self.b["judicialBlock"] = {"active": True}
        tick(self.state, self.now)
        self.assertEqual(row["dataBase"], self.now)
        self.assertEqual(row["status"], "agendado")
        restored = deepcopy(self.state)
        e = economy(restored)
        receiver = e["contas"][B]
        receiver["judicialBlock"]["active"] = False
        quote = e["ativos"]["BVG3"]["preco"]
        trade_shares(e, B, receiver["numero"], "BVG3", False, 2, quote)
        before = receiver["saldo"]
        tick(restored, self.now + 1)
        tick(restored, self.now + 1)
        self.assertEqual(receiver["saldo"], before + 500)
        self.assertEqual(e["pendencias"][row["id"]]["status"], "distribuido")

    def test_crypto_uses_six_decimals_and_never_uses_a_reopened_destination(self):
        z = markets(self.e)
        price = z["coins"]["GRC"]["preco"]
        trade_coin(self.e, A, self.number, "GRC", "compra", 1_250_100, price, 50)
        after_buy = self.e["contas"][A]["saldo"]
        with self.assertRaisesRegex(CharacterError, "destino"):
            trade_coin(self.e, A, self.number, "GRC", "transferencia", 500_000, price, 0,
                       (SECOND, self.e["contas"][SECOND]["numero"]))
        receipt = trade_coin(self.e, A, self.number, "GRC", "transferencia", 500_000, price, 0, (B, self.b["numero"]))
        self.assertEqual(receipt["taxa"], 0)
        self.assertEqual(self.e["contas"][A]["saldo"], after_buy)
        self.assertEqual(z["wallets"][A]["GRC"]["q"], 750_100)
        self.assertEqual(z["wallets"][B]["GRC"]["q"], 500_000)
        with self.assertRaises(CharacterError):
            trade_coin(self.e, B, self.b["numero"], "GRC", "venda", 500_001, price, 50)
        old = self.b["numero"]
        close_account(self.state, B, old, A, "Teste de encerramento")
        current = open_account(self.state, B, "RG2")
        with self.assertRaises(CharacterError):
            trade_coin(self.e, A, self.number, "GRC", "transferencia", 1_000, price, 0, (B, old))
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
            guild=SimpleNamespace(id=GUILD_ID), response=response, message=None, edit_original_response=AsyncMock(),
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

    async def test_bank_home_matches_reference_button_rows_and_emojis(self):
        i = self.interaction()
        await self.hub.personal(i, A, self.number)
        view = self.view(i)
        self.validate(view)
        rows = [row.children for row in view.children[0].children if isinstance(row, discord.ui.ActionRow)]
        self.assertEqual([[(b.label, str(b.emoji)) for b in row] for row in rows], [
            [("Transferir PIX", "💸"), ("Meu extrato", "📜"), ("Atualizar", "🔄")],
            [("Investimentos", "📈"), ("Central de multas", "🚨"), ("Salários", "💵")],
            [("Ranking financeiro", "🏆"), ("Trocar personagem", "🔄")],
        ])

    async def test_order_can_be_created_through_v2_buttons_and_form(self):
        e = self.store.state["economia"]
        company = register_company(e, B, "Comercio", "Lojas", "media")
        list_asset(e, company["id"], "BVG3", 10, 1000, 5000)
        async def click(view, label):
            action = next(item for item in view.walk_children() if getattr(item, "label", None) == label)
            i = self.interaction()
            await action.callback(i)
            return i

        ctx = self.interaction()
        await self.hub.stock(ctx, A, self.number)
        orders = await click(self.view(ctx), "Minhas ordens")
        book = await click(self.view(orders), "Ordem de compra")
        selector = next(item for item in self.view(book).walk_children() if isinstance(item, discord.ui.Select))
        selector._values = ["BVG3"]
        modal_ctx = self.interaction()
        await selector.callback(modal_ctx)
        modal = modal_ctx.response.send_modal.await_args.args[0]
        confirm = self.interaction()
        await modal.callback(confirm, dict(quantidade="3", limite="9,00", prazo="7D"))
        await click(self.view(confirm), "Confirmar")
        order, = self.store.state["economia"]["ordens"].values()
        self.assertEqual((order["uid"], order["prazo"], order["resto"]), (A, "7D", 3))
        self.assertEqual(self.store.state["economia"]["contas"][A]["reservado"], 2700)
        self.assertFalse(await self.view(book).interaction_check(SimpleNamespace(
            guild_id=GUILD_ID, user=SimpleNamespace(id=OTHER, roles=[]),
            response=SimpleNamespace(type=None, is_done=lambda: False, send_message=AsyncMock()), message=None,
        )))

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
        member = self.control(recipient, discord.ui.UserSelect)
        member._values = [SimpleNamespace(id=OTHER, bot=False)]
        filtered = self.interaction()
        await member.callback(filtered)
        self.assertIn(f"<@{OTHER}>", self.card_text(filtered))
        self.assertEqual([choice.value for choice in self.control(filtered, discord.ui.Select).options], [B])
        statement = self.interaction()
        await self.hub.personal_history(statement, A, self.number)
        payload = statement.response.send_message.await_args.kwargs
        self.validate(payload["view"])
        self.assertIn(payload["file"].filename, str(payload["view"].to_components()))
        payload["file"].close()

    async def test_original_investment_sections_and_buttons(self):
        for method, colour, headings in (
            (self.hub.fixed, 0x248046, ("## 💰 Meu patrimônio", "## 📋 Produtos disponíveis", "## 💼 Minhas aplicações")),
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

    def control(self, i, control_type, *, label=None):
        return next(item for item in self.view(i).walk_children()
                    if isinstance(item, control_type) and (label is None or item.label == label))

    def card_text(self, i):
        return "\n".join(item.content for item in self.view(i).walk_children()
                         if isinstance(item, discord.ui.TextDisplay))

    async def test_company_registration_uses_discord_member_and_keeps_activity_internal(self):
        self.hub.member_roles = AsyncMock(return_value=set())
        admin = self.interaction(201, ECON_ADMIN)
        await self.hub.companies(admin)
        await self.control(admin, discord.ui.Button, label="Cadastrar empresa").callback(admin)
        modal = admin.response.send_modal.await_args.args[0]
        self.assertEqual(list(modal.fields), ["nome", "setor"])
        controls = modal.to_dict()["components"]
        member = controls[0]["component"]
        self.assertEqual(member["type"], discord.ComponentType.user_select.value)
        member["values"] = [B]
        controls[1]["component"]["value"] = "Transportadora"
        controls[2]["component"]["value"] = "Logística"
        await modal._scheduled_task(admin, controls, {ResolveKey.any_with(B): SimpleNamespace(id=OTHER)})
        self.assertIn(f"<@{OTHER}>", self.card_text(admin))
        await self.control(admin, discord.ui.Button, label="Confirmar").callback(admin)
        company, = self.store.state["economia"]["empresas"].values()
        self.assertEqual((company["owner"], company["atividadeRp"]), (B, "media"))

        company["atividadeRp"] = "alta"
        await self.hub.edit_company(company["id"])(admin)
        edit = admin.response.send_modal.await_args.args[0]
        self.assertEqual(list(edit.fields), ["situacao", "motivo"])
        await edit.callback(admin, {"situacao": "suspensa", "motivo": "Teste RP"})
        current = self.store.state["economia"]["empresas"][company["id"]]
        self.assertEqual((current["statusRp"], current["atividadeRp"]), ("suspensa", "alta"))

    async def test_company_can_select_members_and_remove_a_player_who_left_the_server(self):
        company = register_company(self.store.state["economia"], A, "Transportadora", "Logística")
        self.hub.member_roles = AsyncMock(return_value=set())
        self.hub.bot = SimpleNamespace(get_user=lambda _: None)
        admin = self.interaction(202, ECON_ADMIN)
        admin.guild.get_member = lambda _: None
        await self.hub.company_members(admin, company["id"])
        await self.control(admin, discord.ui.Button, label="Adicionar membros").callback(admin)
        add = admin.response.send_modal.await_args.args[0]
        self.assertIsInstance(add.selects[0][2], discord.ui.UserSelect)
        await add.callback(admin, {"membro": SimpleNamespace(id=OTHER)})
        self.assertIn(f"<@{OTHER}>", self.card_text(admin))
        current = self.store.state["economia"]["empresas"][company["id"]]
        self.assertEqual(current["membros"], [B])
        await self.hub.company_members(admin, company["id"])
        await self.control(admin, discord.ui.Button, label="Remover membros").callback(admin)
        remove = admin.response.send_modal.await_args.args[0]
        self.assertEqual([option.value for option in remove.selects[0][2].options], [B])
        await remove.callback(admin, {"membro": B})
        self.assertFalse(self.store.state["economia"]["empresas"][company["id"]]["membros"])

    async def test_admin_debit_binds_the_account_selected_under_a_discord_profile(self):
        admin = self.interaction(203, ECON_ADMIN)
        await self.hub.staff(admin)
        await self.control(admin, discord.ui.Button, label="Debitar dinheiro").callback(admin)
        menu = self.control(admin, discord.ui.UserSelect)
        menu._values = [SimpleNamespace(id=OWNER, bot=False)]
        await menu.callback(admin)
        characters = self.control(admin, discord.ui.Select)
        self.assertEqual([option.value for option in characters.options], [A, SECOND])
        characters._values = [SECOND]
        await characters.callback(admin)
        modal = admin.response.send_modal.await_args.args[0]
        self.assertEqual(list(modal.fields), ["valor", "motivo"])
        await modal.callback(admin, {"valor": "3,01", "motivo": "Teste RP"})
        self.assertIn(f"<@{OWNER}> (personagem 2)", self.card_text(admin))
        await self.control(admin, discord.ui.Button, label="Confirmar").callback(admin)
        balances = self.store.state["economia"]["contas"]
        self.assertEqual((balances[A]["saldo"], balances[SECOND]["saldo"], balances[B]["saldo"]), (200000, 199699, 200000))

    async def test_warrant_picker_records_the_chosen_character_account(self):
        cog = Economy(None, self.store)
        cog.hub, cog.audit = self.hub, AsyncMock()
        judge = self.interaction(204, JUDGES)
        await cog.warrant_form(judge)
        members = self.control(judge, discord.ui.UserSelect)
        members._values = [SimpleNamespace(id=OWNER, bot=False)]
        await members.callback(judge)
        select = self.control(judge, discord.ui.Select)
        select._values = [SECOND]
        await select.callback(judge)
        modal = judge.response.send_modal.await_args.args[0]
        self.assertEqual(set(modal.fields), {"numero", "periodo", "acesso", "motivo"})
        await modal.callback(judge, {"numero": "2026-01", "periodo": "01/12/2026 a 10/12/2026",
                                    "acesso": "PC 48", "motivo": "Fundamentação de teste RP"})
        e = self.store.state["economia"]
        warrant, = e["autorizacoesBancarias"].values()
        self.assertEqual((warrant["alvo"], warrant["conta"]), (SECOND, e["contas"][SECOND]["numero"]))

    async def choose_credit_profiles(self, admin, slot):
        select = self.control(admin, discord.ui.UserSelect)
        select._values = [SimpleNamespace(id=uid, bot=False) for uid in (OWNER, OTHER)]
        await select.callback(admin)
        self.assertIn(f"<@{OWNER}>", self.card_text(admin))
        characters = self.control(admin, discord.ui.Select)
        self.assertEqual([option.label for option in characters.options], ["Helena", "Marina"])
        characters._values = [slot]
        await characters.callback(admin)
        self.assertIn(f"<@{OTHER}>", self.card_text(admin))
        await self.control(admin, discord.ui.Button, label="Informar valor").callback(admin)
        modal = admin.response.send_modal.await_args.args[0]
        self.assertEqual(list(modal.fields), ["valor"])
        return modal

    async def test_assalto_splits_total_and_confirmation_is_idempotent(self):
        admin = self.interaction(id=101, roles=ECON_ADMIN)
        admin.guild = SimpleNamespace(id=GUILD_ID, fetch_member=AsyncMock(return_value=SimpleNamespace(
            bot=False, roles=[SimpleNamespace(id=FACTION)],
        )))
        await self.hub.staff(admin)
        await self.control(admin, discord.ui.Button, label="Pagar assalto RP").callback(admin)
        types = self.control(admin, discord.ui.Select)
        types._values = ["assalto"]
        await types.callback(admin)
        self.assertEqual(self.control(admin, discord.ui.UserSelect).min_values, 1)
        modal = await self.choose_credit_profiles(admin, SECOND)
        with self.assertRaisesRegex(CharacterError, r"pelo menos R\$ 0,01"):
            await modal.callback(admin, {"valor": "0,01"})
        await modal.callback(admin, {"valor": "3,01"})
        self.validate(self.view(admin))
        self.assertIn(f"<@{OWNER}> (personagem 2) • **Marina** • `R$ 1,51`", self.card_text(admin))
        self.assertIn(f"<@{OTHER}> • **Miguel** • `R$ 1,50`", self.card_text(admin))
        button = self.control(admin, discord.ui.Button, label="Confirmar")
        retry = self.interaction(id=102, roles=ECON_ADMIN)
        retry.guild = admin.guild
        await asyncio.gather(button.callback(admin), button.callback(retry))
        e = self.store.state["economia"]
        self.assertEqual([e["contas"][uid].get("sujo", 0) for uid in (A, SECOND, B)], [0, 151, 150])
        event, = e["eventosRp"].values()
        self.assertTrue(event["id"].startswith("EVT-"))
        self.assertEqual(event["referencia"], event["id"])
        self.assertEqual(event["tipo"], "assalto")
        self.assertEqual(event["valor"], 301)
        self.assertEqual(len(event["recibos"]), 2)
        self.assertEqual(e["movimentos"][-1]["evento"], event["id"])
        self.assertIn(event["id"], self.card_text(admin))
        self.assertEqual(admin.guild.fetch_member.await_count, 2)

    async def test_solo_assalto_and_multi_recipient_event_pay_the_full_entered_amount(self):
        self.hub.member_roles = AsyncMock(return_value={str(FACTION)})
        solo = self.interaction(106, ECON_ADMIN)
        await self.hub.credit_profiles(solo, "assalto")
        members = self.control(solo, discord.ui.UserSelect)
        members._values = [SimpleNamespace(id=OTHER, bot=False)]
        await members.callback(solo)
        await self.control(solo, discord.ui.Button, label="Informar valor").callback(solo)
        solo_modal = solo.response.send_modal.await_args.args[0]
        self.assertEqual(solo_modal.limits["valor"][2], "Valor total em R$")
        await solo_modal.callback(solo, {"valor": "3,01"})
        await self.control(solo, discord.ui.Button, label="Confirmar").callback(solo)
        self.assertEqual(self.store.state["economia"]["contas"][B]["sujo"], 301)

        event = self.interaction(107, ECON_ADMIN)
        await self.hub.credit_profiles(event, "evento")
        event_modal = await self.choose_credit_profiles(event, A)
        self.assertEqual(event_modal.limits["valor"][2], "Valor por destinatário em R$")
        await event_modal.callback(event, {"valor": "0,01"})
        self.assertIn("**Valor total** `R$ 0,02`", self.card_text(event))
        await self.control(event, discord.ui.Button, label="Confirmar").callback(event)
        e = self.store.state["economia"]
        self.assertEqual([e["contas"][key]["sujo"] for key in (A, B)], [1, 302])
        self.assertEqual([row["valor"] for row in e["eventosRp"].values()], [301, 2])

    async def test_staff_personal_credit_pays_each_recipient_and_rolls_back_on_balance_limit(self):
        admin = self.interaction(103, ECON_ADMIN)
        await self.hub.staff(admin)
        await self.control(admin, discord.ui.Button, label="Adicionar dinheiro").callback(admin)
        await self.control(admin, discord.ui.Button, label="Creditar pessoas").callback(admin)
        modal = await self.choose_credit_profiles(admin, A)
        self.hub.member_roles = AsyncMock(return_value=set())
        await modal.callback(admin, {"valor": "4,01"})
        accounts = self.store.state["economia"]["contas"]
        accounts[B]["saldo"] = MAX_BALANCE
        snapshot = deepcopy(self.store.state)
        await self.control(admin, discord.ui.Button, label="Confirmar").callback(admin)
        self.assertEqual(self.store.state, snapshot)

        accounts[B]["saldo"] = accounts[A]["saldo"]
        retry = self.interaction(104, ECON_ADMIN)
        await modal.callback(retry, {"valor": "4,01"})
        await self.control(retry, discord.ui.Button, label="Confirmar").callback(retry)
        e = self.store.state["economia"]
        self.assertEqual([e["contas"][key]["saldo"] for key in (A, B, SECOND)], [200401, 200401, 200000])
        total, = e["creditosAdministrativos"].values()
        self.assertEqual(total["valor"], 802)
        self.assertEqual(len(total["recibos"]), 2)

    async def test_staff_company_credit_selects_by_name_and_uses_company_balance(self):
        e = self.store.state["economia"]
        company = register_company(e, A, "Transportadora", "Logística", "media")
        blocked = register_company(e, B, "Segurança", "Serviços", "media")
        blocked["judicialBlock"] = {"active": True}
        admin = self.interaction(105, ECON_ADMIN)
        await self.hub.add_money(admin)
        await self.control(admin, discord.ui.Button, label="Creditar empresa").callback(admin)
        menu = self.control(admin, discord.ui.Select)
        self.assertEqual([(option.label, option.description) for option in menu.options], [("Transportadora", "Logística")])
        menu._values = [company["id"]]
        await menu.callback(admin)
        modal = admin.response.send_modal.await_args.args[0]
        self.assertEqual(list(modal.fields), ["valor"])
        await modal.callback(admin, {"valor": "1.250,50"})
        await self.control(admin, discord.ui.Button, label="Confirmar").callback(admin)
        current = self.store.state["economia"]
        self.assertEqual(current["empresas"][company["id"]]["saldo"], 125050)
        self.assertEqual(current["contas"][A]["saldo"], e["contas"][A]["saldo"])
        self.assertIn("**Empresa** Transportadora", self.card_text(admin))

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
