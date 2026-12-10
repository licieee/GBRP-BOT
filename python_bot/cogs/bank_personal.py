"""Personal accounts and investment navigation."""

from .bank_markets import (
    DAY, ORDER_TERMS, PRODUCTS, SCALE, TERMS, apply_fixed, asset_inventory, cancel_order, coin_total, fixed_value,
    integer, markets, place_order, portfolio, qty_text, quantity, redeem_fixed, redemption_value, reserved_shares, trade_coin, trade_shares,
)
from .bank_operations import legacy_rg_binding, pay_fine, personal_account, repair_legacy_rg_binding, salary_cycle, salary_offer
from .bank_ui import DANGER, PRIMARY, SECONDARY, SUCCESS, navigation, paginate, present, text_value
from .economy import bank_history, cents, economy, fines_for, funds, locked, available, statement_file
from .rg import CharacterError, mention_character
from .rg_photo import eligible, owner_and_slot, slot_key, timestamp
from ..presentation import display_time


def quote_change(row, previous):
    before = row.get(previous) or row["preco"]
    delta = (row["preco"] - before) / before * 100
    return f"{delta:+.2f}%".replace(".", ",")


class PersonalBank:
    async def characters(self, interaction, *, edit=False):
        state = await self.store.read()
        first = slot_key(interaction.user.id, 1)
        if legacy_rg_binding(state, first):
            await repair_legacy_rg_binding(self.store, state, first)
            state = await self.store.read()
        e = economy(state)
        entries = []
        for slot in (1, 2):
            key = slot_key(interaction.user.id, slot)
            rg = state["rgs"].get(key)
            if not eligible(rg):
                continue
            a = e["contas"].get(key)
            linked = not a or str(a.get("rg")) == str(rg["numero"])
            entries.append((key, a, text_value(rg.get("nome_completo") or rg.get("nome") or "Cidadão"), slot, linked))
        if len(entries) == 1 and entries[0][1] and entries[0][4] and not edit:
            key, a, _, _, _ = entries[0]
            return await self.personal(interaction, key, str(a["numero"]))
        sections = []
        for key, account, name, slot, linked in entries:
            status = "Conta ainda não aberta"
            if account:
                status = (f"Conta: `{account['numero']}` • {'Bloqueada' if locked(account) else 'Ativa'}" if linked else
                          "Conta vinculada a outro número de RG. Procure a administração.")
            sections.append(f"## 🪪 Personagem {slot} • {name}\nRG: `{state['rgs'][key]['numero']}`\n{status}")
        body = ("Cada personagem tem sua própria conta. Selecione o RG para consultar ou abrir uma conta.\n\n"
                + "\n\n".join(sections)) if sections else "Você precisa de um RG aprovado para abrir uma conta."
        card = self.card(interaction, "Banrisul RP", "🏦 Banrisul RP | Escolher personagem", body, colour=0x0759A1)
        for key, a, _, slot, linked in entries:
            if not linked:
                continue
            if a:
                async def access(i, key=key, number=str(a["numero"])):
                    await self.personal(i, key, number)
                card.button(f"Acessar personagem {slot}", access, emoji="💳", style=PRIMARY)
            else:
                async def opening(i, key=key, number=state["rgs"][key]["numero"]):
                    from .economy import open_account

                    await i.response.defer(thinking=True, ephemeral=True)
                    account = await self.store.update(lambda d: open_account(d, key, number))
                    await self.personal(i, key, str(account["numero"]))
                card.button(f"Abrir conta {slot}", opening, emoji="➕", style=SUCCESS)
        await present(interaction, card, edit=edit)

    async def personal_state(self, interaction, key, number):
        if interaction.user.id != owner_and_slot(key)[0]:
            raise CharacterError("Conta de outro titular.")
        state = await self.store.read()
        return state, economy(state), personal_account(state, key, number)

    async def personal(self, i, key, number):
        state, e, a = await self.personal_state(i, key, number)
        pos = portfolio(e, key, timestamp())
        fines = fines_for(state, key, a["rg"])
        status = "🔴 Bloqueada judicialmente" if locked(a) else "🟢 Ativa"
        blocked = max(0, a["saldo"] - a.get("reservado", 0)) if locked(a) else a.get("bloqueado", 0)
        pending = sum(r.get("valor_centavos") or 0 for r in fines)
        card = self.card(i, "Banrisul RP", "🏦 BANRISUL RP", (
            f"-# Conta digital • Gramado Brasil Roleplay • Personagem {owner_and_slot(key)[1]}\n"
            f"**{text_value(a['nome'])}** • {mention_character(key)}\n"
            f"RG `{a['rg']}` • Agência `{a.get('agencia', '0001')}` • Conta `{number}`\n"
            f"**Chave PIX RP** `{a['pix']}`\n\n"
            f"## 💳 Saldo disponível\n`{funds(available(a))}`\n"
            f"Bloqueado `{funds(blocked)}` • Reservado `{funds(a.get('reservado', 0))}`\n"
            f"-# {status}\n\n"
            f"## 📈 Investimentos BVG\nAções `{funds(pos['stocks'])}` • Não realizado `{funds(pos['unrealized'])}`\n"
            f"Resultado total `{funds(pos['result'])}`{' • histórico parcial' if pos['partial'] else ''}\n\n"
            f"## 🪙 Outros investimentos\nAplicações `{funds(pos['savings'])}` • Criptomoedas `{funds(pos['crypto'])}`\n\n"
            f"## 🚨 Multas pendentes\n{len(fines)} registro(s) • `{funds(pending)}`"
        ), colour=0xB43138 if locked(a) else 0x0759A1,
            footer="Banrisul RP • Conta GBRP • Painel privado • Gramado Brasil Roleplay")

        if not locked(a):
            card.button("Transferir PIX", lambda j: self.pix_targets(j, key, number), emoji="💸", style=PRIMARY)
        card.button("Consultar extrato" if locked(a) else "Meu extrato",
                    lambda j: self.personal_history(j, key, number), emoji="📜")
        if locked(a):
            card.button("Ver multas", lambda j: self.fines(j, key, number), emoji="🚨")
            card.new_row()
        card.button("Atualizar", lambda j: self.personal(j, key, number), emoji="🔄")
        if not locked(a):
            card.new_row()
        card.button("Investimentos", lambda j: self.investments(j, key, number), emoji="📈")
        if not locked(a):
            card.button("Central de multas", lambda j: self.fines(j, key, number), emoji="🚨")
        card.button("Salários", lambda j: self.salary(j, key, number), emoji="💵")
        card.new_row()
        card.button("Ranking financeiro", lambda j: self.ranking(j, key, number), emoji="🏆")
        card.button("Trocar personagem", lambda j: self.characters(j, edit=True), emoji="🔄")
        await present(i, card, edit=True)

    async def personal_history(self, i, key, number, investments=False, page=0, *, market=None):
        _, e, _ = await self.personal_state(i, key, number)
        rows = [r for r in bank_history(e, key) if not r.get("empresa") and r.get("moeda") != "suja"
                and r["tipo"] != "assalto"]
        if investments:
            rows = [r for r in rows if r["tipo"].startswith(("aplicacao", "cripto", "salario", "ordem_")) or
                    r["tipo"] in {"compra_bvg", "venda_bvg", "dividendo"}]
        if market:
            prefix = {"fixed": "aplicacao_", "crypto": "cripto_"}[market]
            rows = [r for r in rows if r["tipo"].startswith(prefix)]
        entries, page, last = paginate(list(reversed(rows)), page, 8)
        lines = [
            f"`{row.get('id', '—')}` • **{text_value(row['tipo'].replace('_', ' ').capitalize(), 70)}** • "
            f"`{funds(row.get('valor') or 0)}`\n-# {display_time(row.get('em'))}"
            for row in entries
        ]
        title = "📜 Histórico de investimentos e salários" if investments else "📜 Extrato Banrisul RP"
        card = self.card(i, "Banrisul RP", title,
                         f"**{len(rows)} lançamentos** • Página {page + 1}/{last + 1} • Horário de Brasília\n\n"
                         + ("\n\n".join(lines) or "Sem registros."), protocol=number)
        back = {"fixed": self.fixed, "crypto": self.crypto}.get(market, self.investments if investments else self.personal)
        navigation(card, lambda j, p: self.personal_history(j, key, number, investments, p, market=market),
                   lambda j: back(j, key, number), page, last)
        await present(i, card, file=statement_file(rows, f"extrato-{number}.txt"), edit=True)

    async def fines(self, i, key, number, page=0):
        state, _, a = await self.personal_state(i, key, number)
        rows, page, last = paginate(fines_for(state, key, a["rg"]), page, 10)
        lines = [f"`{row['id']}` • `{funds(row.get('valor_centavos') or 0)}` • "
                 f"{text_value(row.get('motivo') or row.get('descricao') or 'Multa policial')}" for row in rows]
        card = self.card(i, "Banrisul RP", "🚨 Central de multas",
                         ("\n".join(lines) or "Nenhuma multa pendente.") + f"\n-# Página {page+1}/{last+1}")

        async def choose(j, code):
            row = next(r for r in rows if str(r["id"]) == code)
            amount = row["valor_centavos"]
            await self.confirm(j, "Banrisul RP", "Pagar multa",
                               f"Multa `{code}` • Valor `{funds(amount)}`",
                               lambda actor, state: pay_fine(state, key, number, code, amount),
                               back=lambda actor: self.fines(actor, key, number, page))

        options = [(r["id"], str(r["id"]), funds(r["valor_centavos"])) for r in rows
                   if isinstance(r.get("valor_centavos"), int) and r["valor_centavos"] > 0]
        if options and not locked(a):
            card.select(options, choose, placeholder="Selecione a multa para pagar")
        navigation(card, lambda j, p: self.fines(j, key, number, p), lambda j: self.personal(j, key, number), page, last)
        await present(i, card, edit=True)

    async def ranking(self, i, key, number, wealth=False, page=0):
        _, e, _ = await self.personal_state(i, key, number)
        scores = []
        histories = {}
        if wealth:
            for row in e["movimentos"]:
                histories.setdefault(str(row["uid"]), []).append(row)
        now = timestamp()
        for k, a in e["contas"].items():
            value = available(a)
            if wealth:
                cutoff = e.get("v38HistoryCutoff", {}).get(k) or 0
                history = [r for r in histories.get(k, []) if (r.get("em") or 0) >= cutoff
                           and (not r.get("conta") or str(r["conta"]) == str(a["numero"]))]
                p = portfolio(e, k, now, history)
                value = a["saldo"] + p["stocks"] + p["savings"] + p["crypto"]
            scores.append((value, k, a))
        scores.sort(key=lambda row: (-row[0], row[1]))
        rows, page, last = paginate(scores, page, 10)
        medals = {1: "🥇", 2: "🥈", 3: "🥉"}
        lines = [
            f"{medals.get(n, f'**{n}º**')} **{text_value(a['nome'])}** • Personagem {owner_and_slot(k)[1]}\n"
            f"👤 <@{owner_and_slot(k)[0]}> • `{funds(value)}`"
            for n, (value, k, a) in enumerate(rows, page * 10 + 1)
        ]
        own = next((f"**Sua posição:** #{n} • `{funds(value)}`"
                    for n, (value, k, _) in enumerate(scores, 1) if k == key), "Sua conta está fora da classificação.")
        criterion = "Patrimônio total" if wealth else "Saldo disponível"
        card = self.card(i, "Banrisul RP", "🏆 Ranking financeiro",
                         f"-# Banrisul RP • Os mais ricos de Gramado\n**{criterion}** • Página {page + 1}/{last + 1}\n\n"
                         + "\n".join(lines or ["Nenhuma conta para classificar."]) + f"\n\n{own}")
        card.button("Ranking de saldo", lambda j: self.ranking(j, key, number), emoji="💵", disabled=not wealth)
        card.button("Ranking de patrimônio", lambda j: self.ranking(j, key, number, True), emoji="📊", disabled=wealth)
        card.new_row()
        navigation(card, lambda j, p: self.ranking(j, key, number, wealth, p),
                   lambda j: self.personal(j, key, number), page, last)
        await present(i, card, edit=True)

    async def salary(self, i, key, number):
        _, e, _ = await self.personal_state(i, key, number)
        config = markets(e)["salarios"]
        main = owner_and_slot(key)[1] == 1
        role, pay = salary_offer(config, {str(r.id) for r in i.user.roles}) if main else (None, 0)
        last = config["registros"].get(key)
        next_run = salary_cycle(config, timestamp()) + 7 * DAY
        body = (f"Cargo remunerado: {f'<@&{role}>' if role else '—'}\nSalário previsto: `{funds(pay)}`\n"
                f"Folha {'ativa • próximo ciclo ' + display_time(next_run) if config['ativo'] else 'desativada'}\n"
                f"Último pagamento: {display_time(last['em']) if last else '—'}") if main else (
                    "A folha é vinculada à conta do primeiro personagem.")
        card = self.card(i, "Banrisul RP", "💵 Folha semanal", body)
        navigation(card, lambda j, _: self.salary(j, key, number), lambda j: self.personal(j, key, number))
        await present(i, card, edit=True)

    async def investments(self, i, key, number):
        _, e, a = await self.personal_state(i, key, number)
        p = portfolio(e, key, timestamp())
        total_invested = p["stocks"] + p["savings"] + p["crypto"]
        realized = p["realized"] + p["dividends"] + p["fixed_realized"] + p["crypto_realized"]
        unrealized = p["unrealized"] + p["fixed_profit"] + p["crypto_unrealized"]
        card = self.card(i, "Banrisul RP", "📊 Central de Investimentos", (
            "-# Conta digital • Gramado Brasil Roleplay\n\n"
            f"## 💼 Meu patrimônio\n**Saldo disponível** `{funds(available(a))}`\n"
            f"**Patrimônio total investido** `{funds(total_invested)}`\n"
            f"**Patrimônio financeiro** `{funds(a['saldo'] + total_invested)}`\n"
            f"**Resultado acumulado** `{funds(realized + unrealized)}` • "
            f"Realizado `{funds(realized)}` • Não realizado `{funds(unrealized)}`"
            + ("\n⛔ Conta bloqueada: somente consulta." if locked(a) else "") +
            f"\n\n## 🏦 Aplicações bancárias\n**Patrimônio:** `{funds(p['savings'])}`\n"
            "-# Poupança, CDB, LCI, LCA e Tesouro Municipal.\n\n"
            f"## 📈 Bolsa de Valores de Gramado\n**Patrimônio em ações:** `{funds(p['stocks'])}`\n"
            f"**Resultado:** `{funds(p['result'])}`{' • histórico parcial' if p['partial'] else ''}\n\n"
            f"## 🪙 Criptomoedas\n**Patrimônio digital:** `{funds(p['crypto'])}`\n"
            f"**Resultado não realizado:** `{funds(sum(x['value'] - x['cost'] for x in p['coins'].values()))}`"
        ), colour=0x0759A1, footer="Banrisul RP • Central de Investimentos • Painel privado")
        card.button("Aplicações bancárias", lambda j: self.fixed(j, key, number), emoji="🏦", style=PRIMARY)
        card.button("Bolsa de Valores", lambda j: self.stock(j, key, number), emoji="📈", style=PRIMARY)
        card.button("Criptomoedas", lambda j: self.crypto(j, key, number), emoji="🪙", style=PRIMARY)
        card.new_row()
        card.button("Histórico", lambda j: self.personal_history(j, key, number, True), emoji="📜")
        card.button("Atualizar", lambda j: self.investments(j, key, number), emoji="🔄")
        card.button("Voltar ao banco", lambda j: self.personal(j, key, number), emoji="↩️")
        await present(i, card, edit=True)

    async def fixed(self, i, key, number, page=0):
        _, e, a = await self.personal_state(i, key, number)
        z = markets(e)
        now = timestamp()
        positions = portfolio(e, key, now)
        rows, page, last = paginate(positions["fixed"], page, 5)
        catalog = "\n".join(
            f"**{label}** • `{z['taxas'][code]/100:.2f}% ao dia` • "
            f"{'liquidez diária' if code == 'POUP' else '7 a 90 dias'}"
            for code, (label, _) in PRODUCTS.items()
        )
        lines = "\n\n".join(
            f"**{PRODUCTS.get(row['produto'], (row['produto'],))[0]}** • `{row['id']}`\n"
            f"Aplicado `{funds(row['valor'])}` • Atualizado `{funds(fixed_value(row, now))}`\n"
            f"{display_time(row['em'] + row['dias'] * DAY) if row['dias'] else 'Liquidez diária'}"
            for row in rows
        )
        card = self.card(i, "Banrisul RP", "🏦 Aplicações bancárias", (
            "-# Central de Investimentos • Banrisul RP\n\n"
            f"## 💰 Meu patrimônio\n**Saldo disponível** `{funds(available(a))}`\n"
            f"**Patrimônio em aplicações** `{funds(positions['savings'])}`"
            + ("\n⛔ Conta bloqueada: somente consulta." if locked(a) else "") +
            f"\n\n## 📋 Produtos disponíveis\n{catalog}\n\n"
            f"## 💼 Minhas aplicações • {len(positions['fixed'])} ativa(s)\n"
            f"{lines or 'Nenhuma aplicação ativa.'}\n-# Página {page + 1}/{last + 1}\n\n"
            "## ℹ️ Condições\nPoupança: rendimento por dia completo, até 365 dias por aplicação. "
            "Demais produtos: resgate antecipado devolve apenas o principal. "
            "Vencimentos são creditados automaticamente quando a conta estiver desbloqueada."
        ), colour=0x248046, footer="Banrisul RP • Aplicações • Painel privado")

        async def choose_product(j, product, bps):
            label, _ = PRODUCTS[product]

            async def apply(actor, fields):
                days = 0 if product == "POUP" else integer(fields["prazo"], 7, 90)
                if product != "POUP" and days not in TERMS:
                    raise CharacterError("Escolha 7, 15, 30, 60 ou 90 dias.")
                amount = cents(fields["valor"])
                start = timestamp()
                projection = fixed_value(dict(valor=amount, dias=days, bps=bps, em=start), start + (days or 30) * DAY)
                deadline = display_time(start + days * DAY) if days else "Liquidez diária"
                await self.confirm(actor, "Aplicações bancárias", "Confirmar aplicação",
                                   f"**{label}** • Principal `{funds(amount)}`\n"
                                   f"Taxa `{bps/100:.2f}%` ao dia • {deadline}\n"
                                   f"**Projeção em {days or 30} dias:** `{funds(projection)}`",
                                   lambda _, data: apply_fixed(economy(data), key, number, product, days, amount, bps, timestamp()),
                                   back=lambda member: self.fixed(member, key, number), personal=(key, number))

            fields = [("valor", "Valor em R$", 25, 1)]
            if product != "POUP":
                fields.append(("prazo", "Prazo (7, 15, 30, 60 ou 90 dias)", 2, 1))
            await self.form(f"Aplicar • {label}", fields, apply)(j)

        async def products(j):
            _, current, account = await self.personal_state(j, key, number)
            if locked(account):
                raise CharacterError("Conta bloqueada judicialmente.")
            rates = markets(current)["taxas"]
            choices = self.card(j, "Banrisul RP", "💰 Escolher aplicação",
                                "Selecione a modalidade para consultar taxa, prazo e projeção.", colour=0x248046)
            choices.select([(code, label, f"{rates[code]/100:.2f}% ao dia") for code, (label, _) in PRODUCTS.items()],
                           lambda actor, product: choose_product(actor, product, rates[product]), placeholder="Selecione a modalidade")
            choices.button("Voltar", lambda member: self.fixed(member, key, number, page), emoji="↩️")
            await present(j, choices, edit=True)

        async def redeem(j, code):
            row = next(x for x in rows if x["id"] == code)
            amount = redemption_value(row, timestamp())
            await self.confirm(j, "Aplicações bancárias", "Confirmar resgate", f"`{code}` • `{funds(amount)}`",
                               lambda _, data: redeem_fixed(economy(data), key, number, code, timestamp(), amount),
                               back=lambda actor: self.fixed(actor, key, number, page), personal=(key, number))

        card.button("Aplicar", products, emoji="➕", style=SUCCESS, disabled=locked(a))
        card.button("Histórico", lambda j: self.personal_history(j, key, number, True, market="fixed"), emoji="📜")
        if rows and not locked(a):
            card.select([(r["id"], r["id"], funds(redemption_value(r, now))) for r in rows], redeem, placeholder="Resgatar")
        navigation(card, lambda j, p: self.fixed(j, key, number, p), lambda j: self.investments(j, key, number), page, last)
        await present(i, card, edit=True)

    async def stock(self, i, key, number, page=0, mode="market"):
        _, e, a = await self.personal_state(i, key, number)
        assets = sorted(e["ativos"].items())
        p = portfolio(e, key, timestamp())
        back = lambda j: self.stock(j, key, number)
        if mode == "wallet":
            rows, page, last = paginate(list(p["shares"].items()), page, 10)
            lines = []
            for ticker, row in rows:
                price = funds(e["ativos"][ticker]["preco"])
                average = f" • Preço médio `{funds(row['cost'] // row['q'])}`" if row["q"] else ""
                cost = ("Histórico parcial" if row["partial"] else
                        f"Custo `{funds(row['cost'])}`{average} • Resultado `{funds(row['value']-row['cost'])}`")
                lines.append(f"**{ticker}** • {row['q']} ações • `{price}` por ação\nValor `{funds(row['value'])}` • {cost}")
            summary = f"Realizado `{funds(p['realized'])}` • Dividendos `{funds(p['dividends'])}` • Total `{funds(p['result'])}`"
            card = self.card(i, "BVG", "💼 Minha carteira BVG",
                             f"**Valor atual das ações:** `{funds(p['stocks'])}`\n{summary}\n\n"
                             + "\n\n".join(lines or ["Carteira vazia."]), colour=0x0759A1)
        elif mode == "orders":
            all_orders = [(code, r) for code, r in e["ordens"].items()
                          if str(r.get("uid")) == key and str(r.get("conta", number)) == number and r["status"] == "aberta"]
            rows, page, last = paginate(all_orders, page)
            lines = [
                f"`{code}` • **{r['ticker']}** • {r['lado'].capitalize()} • Prazo `{r.get('prazo') or 'Legada'}`\n"
                f"Pendente: **{r['resto']}** a `{funds(r['preco'])}` por ação"
                + (f" • Vence {display_time(r['expira'])}" if r.get("expira") else "")
                for code, r in rows
            ]
            card = self.card(i, "BVG", "📑 Minhas ordens",
                             ("\n\n".join(lines) or "Nenhuma ordem em aberto.")
                             + f"\n\n-# Página {page + 1}/{last + 1}", colour=0x0759A1)

            async def cancel(j, code):
                await self.confirm(j, "BVG", "Cancelar ordem", f"Ordem `{code}` • A reserva da parte pendente será liberada.",
                                   lambda _, state: cancel_order(economy(state), key, number, code),
                                   back=lambda actor: self.stock(actor, key, number, page, mode),
                                   destructive=True, personal=(key, number))
            if rows:
                card.select([(code, code, r["ticker"]) for code, r in rows], cancel, placeholder="Selecione a ordem para cancelar")
            if not locked(a):
                card.button("Ordem de compra", lambda j: self.stock(j, key, number, mode="order_buy"), emoji="🛒", style=SUCCESS)
                card.button("Ordem de venda", lambda j: self.stock(j, key, number, mode="order_sell"), emoji="💰", style=DANGER)
        elif mode == "dividends":
            dividends = [r for r in reversed(bank_history(e, key)) if r["tipo"] == "dividendo"]
            rows, page, last = paginate(dividends, page)
            lines = [f"**{r.get('ticker') or 'BVG'}** • `{funds(r['valor'])}` • {display_time(r.get('em'))}" for r in rows]
            card = self.card(i, "BVG", "💵 Dividendos recebidos", (
                f"**Total recebido** `{funds(p['dividends'])}` • Página {page + 1}/{last + 1}\n\n"
                + ("\n".join(lines) or "Nenhum dividendo recebido.")
            ), colour=0x0759A1)
        elif mode == "help":
            last = page = 0
            card = self.card(i, "BVG", "📘 Como negociar", (
                "As compras e vendas são imediatas e exigem confirmação. O estoque e o caixa limitam as "
                "negociações. As cotações RP são atualizadas a cada cinco minutos. As ordens limitadas podem executar parcialmente e vencem em 1 dia, 7 dias ou ficam abertas até o cancelamento."
            ), colour=0x0759A1)
        else:
            if mode == "buy":
                assets = [(t, r) for t, r in assets if not r.get("suspenso") and asset_inventory(r) > 0]
            if mode == "order_buy":
                assets = [(t, r) for t, r in assets if not r.get("suspenso")]
            if mode in {"sell", "order_sell"}:
                assets = [(t, r) for t, r in assets if not r.get("suspenso")
                          and r.get("holders", {}).get(key, 0) > reserved_shares(e, key, number, t)]
            rows, page, last = paginate(assets, page, 10)
            lines = [f"**{ticker}** • {text_value(row['nome'], 50)} • `{funds(row['preco'])}`\n"
                     f"-# {f'Estoque {asset_inventory(row)} • Posição {row.get('holders', {}).get(key, 0)} • {quote_change(row, "precoAnterior")}' if not row.get('suspenso') else 'Suspenso'}"
                     for ticker, row in rows]
            title = {"buy": "🛒 Comprar ações", "sell": "💰 Vender ações", "order_buy": "🛒 Ordem de compra",
                     "order_sell": "💰 Ordem de venda"}.get(mode, "📈 Bolsa de Valores de Gramado")
            body = ("\n\n".join(lines) or "Nenhum ativo disponível.") + f"\n-# Página {page + 1}/{last + 1}"
            if mode == "market":
                body = (
                    f"-# Mercado de capitais • Banrisul RP • Atualização a cada 5 minutos\n"
                    f"**Saldo disponível** `{funds(available(a))}`\n\n"
                    f"## 💼 Minha posição na bolsa\n**Valor atual das ações** • `{funds(p['stocks'])}`\n"
                    f"**Vendas realizadas** • `{funds(p['realized'])}`\n"
                    f"**Dividendos recebidos** • `{funds(p['dividends'])}`\n\n"
                    f"## Cotações atuais\n{body}"
                )
            card = self.card(i, "BVG", title, body, colour=0x0759A1, footer="Cotações e saldos GBRP • Gramado Brasil Roleplay")
            if mode == "market":
                for label, screen, emoji in (("Comprar ações", "buy", "🛒"), ("Vender ações", "sell", "💰"),
                                               ("Minha carteira", "wallet", "💼"), ("Instruções", "help", "📘"),
                                               ("Minhas ordens", "orders", "📑"), ("Dividendos", "dividends", "💵")):
                    if screen in {"buy", "sell"} and locked(a):
                        continue
                    if screen == "wallet":
                        card.new_row()
                    card.button(label, lambda j, s=screen: self.stock(j, key, number, mode=s), emoji=emoji,
                                style={"buy": SUCCESS, "sell": DANGER}.get(screen, SECONDARY))
                back = lambda j: self.investments(j, key, number)
            elif rows and not locked(a):
                async def choose(j, ticker):
                    asset = dict(rows)[ticker]

                    async def prepare(actor, fields):
                        units = integer(fields["quantidade"], 1, 10_000_000)
                        if mode in {"order_buy", "order_sell"}:
                            limit, term = cents(fields["limite"]), fields["prazo"].upper()
                            if term not in ORDER_TERMS:
                                raise CharacterError("Use 1D, 7D ou ATC.")
                            side = "compra" if mode == "order_buy" else "venda"
                            await self.confirm(actor, "BVG", title,
                                               f"**{ticker}** • {units} ações • Limite `{funds(limit)}` por ação\n"
                                               f"Validade `{term}` • Total no limite `{funds(units * limit)}`",
                                               lambda _, state: place_order(economy(state), key, number, ticker, side,
                                                                            units, limit, term, timestamp()),
                                               back=lambda who: self.stock(who, key, number, mode="orders"), personal=(key, number))
                            return
                        quote = asset["preco"]
                        await self.confirm(actor, "BVG", title,
                                           f"**{ticker}** • {units} ações × `{funds(quote)}`\n"
                                           f"Total `{funds(quote*units)}` • Estoque atual {asset_inventory(asset)}",
                                           lambda _, state: trade_shares(economy(state), key, number, ticker, mode == "buy", units, quote),
                                           back=back, personal=(key, number))

                    fields = [("quantidade", "Quantidade de ações", 8, 1)]
                    if mode in {"order_buy", "order_sell"}:
                        fields.extend((("limite", "Preço limite por ação em R$", 25, 1),
                                       ("prazo", "Validade (1D, 7D ou ATC)", 3, 2)))
                    await self.form(title[2:], fields, prepare)(j)
                card.select([(t, t, funds(r["preco"])) for t, r in rows], choose)
        navigation(card, lambda j, p: self.stock(j, key, number, p, mode), back, page, last)
        await present(i, card, edit=True)

    async def crypto(self, i, key, number, page=0, mode="market"):
        _, e, a = await self.personal_state(i, key, number)
        z = markets(e)
        bag = portfolio(e, key, timestamp())["coins"]
        coins = sorted(z["coins"].items())
        if mode == "wallet":
            coins = [(t, r) for t, r in coins if t in bag]
        if mode in {"compra", "venda", "transferencia"}:
            coins = [(t, r) for t, r in coins if not r.get("suspenso") and (mode == "compra" or t in bag)]
        rows, page, last = paginate(coins, page, 8)
        lines = []
        for t, c in rows:
            row = f"**{t}** • {text_value(c['nome'], 50)} • `{funds(c['preco'])}`"
            if mode == "wallet":
                p = bag[t]
                row += (f"\n{qty_text(p['q'])} unidades • Valor `{funds(p['value'])}`\n"
                        f"Custo `{funds(p['cost'])}` • Preço médio `{funds(p['cost']*SCALE//p['q'])}`\n"
                        f"Resultado não realizado `{funds(p['value']-p['cost'])}`")
            elif c.get("suspenso"):
                row += " • Suspensa"
            else:
                row += f" • {quote_change(c, 'anterior')}"
            lines.append(row)
        title = {"wallet": "💼 Minha carteira digital", "compra": "Comprar cripto", "venda": "Vender cripto",
                 "transferencia": "Transferir cripto", "chart": "📉 Evolução de preços"}.get(mode, "🪙 Mercado de Criptomoedas")
        card = self.card(i, "Banrisul RP", title, (
            (f"-# Mercado digital • Gramado Brasil Roleplay\n\n## 💼 Meu patrimônio\n"
             f"Saldo disponível `{funds(available(a))}` • Patrimônio digital `{funds(sum(r['value'] for r in bag.values()))}`\n\n"
             f"## 📊 Mercado\nTaxa de compra/venda `{z['fee']/100:.2f}%` • Atualização: 5 minutos\n\n"
             if mode == "market" else "") +
            ("\n".join(lines) or "Nenhuma moeda nesta página.") +
            f"\n\n-# Carteira CRIPTO-{number} • Taxa {z['fee']/100:.2f}% • Página {page+1}/{last+1}"
        ), colour=0xD49B27, footer="Banrisul RP • Mercado digital • Painel privado")
        back = lambda j: self.crypto(j, key, number)
        if mode == "market":
            for label, screen, icon in (("Comprar", "compra", "🛒"),
                                         ("Vender", "venda", "💰"), ("Transferir", "transferencia", "💸"),
                                         ("Minha carteira", "wallet", "💼"), ("Cotações históricas", "chart", "📉")):
                if screen == "wallet":
                    card.new_row()
                card.button(label, lambda j, s=screen: self.crypto(j, key, number, mode=s), emoji=icon,
                            disabled=locked(a) and screen in {"compra", "venda", "transferencia"})
            card.button("Histórico", lambda j: self.personal_history(j, key, number, True, market="crypto"), emoji="📜")
            back = lambda j: self.investments(j, key, number)
        elif mode != "wallet" and rows:
            async def choose(j, ticker):
                coin = dict(rows)[ticker]
                if mode == "chart":
                    return await self.crypto_quotes(j, key, number, ticker, market_page=page)

                async def prepare(actor, fields):
                    units = quantity(fields["quantidade"])
                    quote = coin["preco"]
                    bps = z.get("transferFee", 0) if mode == "transferencia" else z["fee"]
                    target = None
                    if mode == "transferencia":
                        _, current, __ = await self.personal_state(actor, key, number)
                        requested = fields["destino"].upper().removeprefix("CRIPTO-")
                        matches = [(k, str(row["numero"]), row["nome"]) for k, row in current["contas"].items()
                                   if str(row["numero"]).upper() == requested]
                        if len(matches) != 1:
                            raise CharacterError("Carteira de destino não encontrada.")
                        dest, target_number, name = matches[0]
                        if owner_and_slot(dest)[0] == owner_and_slot(key)[0]:
                            raise CharacterError("Transferência entre personagens do mesmo titular não é permitida.")
                        target = dest, target_number
                        fee = ((quote * units // SCALE) * bps + 9999) // 10_000
                        cost = f"Destino **{text_value(name)}** • Taxa debitada `{funds(fee)}`"
                    else:
                        total, fee = coin_total(quote, units, bps, mode == "compra")
                        cost = f"Valor final `{funds(total)}` • Taxa `{funds(fee)}`"
                    def commit(_, state):
                        if target:
                            personal_account(state, *target)
                        return trade_coin(economy(state), key, number, ticker, mode, units, quote, bps, target)

                    await self.confirm(actor, "Criptomoedas", title,
                                       f"**{qty_text(units)} {ticker}** • Cotação `{funds(quote)}`\n{cost}",
                                       commit, back=back, personal=(key, number))
                fields = [("quantidade", "Quantidade (até seis casas decimais)", 16, 1)]
                if mode == "transferencia":
                    fields.append(("destino", "Carteira CRIPTO ou número da conta", 42, 1))
                await self.form(title, fields, prepare)(j)
            card.select([(t, t, funds(c["preco"])) for t, c in rows], choose)
        navigation(card, lambda j, p: self.crypto(j, key, number, p, mode), back, page, last)
        await present(i, card, edit=True)

    async def crypto_quotes(self, i, key, number, ticker, page=0, *, market_page=0):
        _, e, _ = await self.personal_state(i, key, number)
        coin = markets(e)["coins"].get(ticker)
        if coin is None:
            raise CharacterError("Criptomoeda indisponível.")
        rows, page, last = paginate(list(reversed(coin.get("historico", []))), page, 15)
        lines = [f"{display_time(r['em'])} • `{funds(r['preco'])}`" for r in rows]
        card = self.card(i, "Criptomoedas", f"📉 Histórico • {ticker}",
                         ("\n".join(lines) or "Aguardando cotação.") + f"\n\n-# Página {page + 1}/{last + 1}")
        navigation(card, lambda j, p: self.crypto_quotes(j, key, number, ticker, p, market_page=market_page),
                   lambda j: self.crypto(j, key, number, market_page, "chart"), page, last)
        await present(i, card, edit=True)
