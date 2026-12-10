"""Restricted staff actions for the RP economy."""

import re

import discord

from .bank_markets import DAY, PRODUCTS, WEEK, basis_points, integer, markets, new_coin, portfolio
from .bank_operations import (
    CONVERTING, LEVELS, cancel_conversion, close_account, company_for, decide_dividend, delist,
    has_dividends, list_asset, pay_salary, register_company, salary_cycle,
)
from .bank_ui import DANGER, PRIMARY, SUCCESS, navigation, notice, paginate, present, text_value
from .economy import (
    BANK_OPEN, ECON_ADMIN, FACTION, MAX_BALANCE, available, cents, company_status, credit, debit, economy,
    funds, identifier, in_roles, ledger, locked, statement_file,
)
from .rg import CharacterError, mention_character
from .rg_photo import eligible, owner_and_slot, timestamp
from ..presentation import display_time

ADMIN = "Administração bancária"


def account_by_number(e, value):
    matches = [(key, row) for key, row in e["contas"].items() if str(row["numero"]).upper() == value.upper()]
    if len(matches) != 1:
        raise CharacterError("Conta pessoal não encontrada pelo número informado.")
    return matches[0]


def member_id(value):
    match = re.fullmatch(r"(?:<@!?)?([0-9]{15,20})>?", value)
    if not match:
        raise CharacterError("Informe um ID Discord ou menção válida.")
    return match[1]


class AdminBank:
    async def staff(self, i, page=0):
        if not in_roles(i, ECON_ADMIN):
            return await notice(i, "Acesso restrito", "Somente a administração econômica pode acessar.")
        d = await self.store.read()
        e = economy(d)
        fines = sum(r.get("tipo") == "multa" and r.get("situacao") == "ativo"
                    for r in d.get("policial", {}).get("registros", {}).values())
        pending = sum(r.get("tipo") == "dividendo" and r.get("status") in {"pendente", "agendado"}
                      for r in e["pendencias"].values())
        count = sum(company_status(c) != "encerrada" for c in e["empresas"].values())
        company_channel = e["config"].get("canalEmpresas")
        card = self.card(i, ADMIN, "🛡️ BANRISUL RP | Central Administrativa", (
            "💙 **Bem-vindo ao gerenciamento da economia de Gramado.**\n"
            "Todos os recursos administrativos estão organizados abaixo. Cada ação é restrita à staff, "
            "registrada em auditoria e realizada com saldos do servidor.\n\n"
            f"**👤 Contas cadastradas** • **{len(e['contas'])}** contas\n"
            f"**🏢 Empresas registradas** • **{count}** empresas\n**📈 Ativos na BVG** • **{len(e['ativos'])}** listados\n"
            f"**🚔 Multas em aberto** • **{fines}** registros\n**🪙 Dividendos pendentes** • **{pending}** solicitações\n"
            f"**🔒 Alertas financeiros** • **{len(e['alertasFinanceiros'])}** comunicados novos\n\n"
            f"## 📢 Publicação de registros\n**Abertura bancária:** <#{e['config'].get('canalAbertura') or BANK_OPEN}>\n"
            f"**Cadastro de empresas:** {f'<#{company_channel}>' if company_channel else '⚠️ Canal ainda não configurado.'}\n\n"
            "## 🧭 Navegação\n**Empresas:** cadastro, BVG e dividendos em **Ver empresas**.\n"
            "**Tesouraria:** acompanhe débitos, recompensas RP e operações por conta.\n"
            "**Inteligência:** comunicados em gerenciamento individual. Logs no canal de auditoria."
        ), roles=ECON_ADMIN, footer="Equipe administrativa • Gramado Brasil Roleplay • Logs obrigatórios")
        for row in (
            (("Publicar banco", "🏦", self.publish_bank, PRIMARY), ("Ver empresas", "🏢", self.companies, PRIMARY),
             ("Consultar contas", "🔎", self.staff_accounts, PRIMARY)),
            (("Pagar assalto RP", "🎭", self.faction_rewards(), PRIMARY), ("Adicionar dinheiro", "➕", self.adjust_form(True), SUCCESS),
             ("Remover conta", "🗄️", lambda j: self.staff_accounts(j, closing=True), DANGER)),
            (("Gerenciar comunicados", "📢", self.bank_notices, PRIMARY), ("Atualizar painel", "🔄", self.staff, discord.ButtonStyle.secondary)),
            (("Gerenciar investimentos", "📈", self.staff_markets, PRIMARY), ("Gerenciar salários", "💵", self.staff_salary, PRIMARY),
             ("Gerenciar cassino", "🎰", self.staff_casino, PRIMARY)),
            (("Debitar dinheiro", "➖", self.adjust_form(False), DANGER),
             ("Carteiras de facção", "💼", lambda j: self.staff_accounts(j, faction=True), PRIMARY),
             ("Configurar canais e taxa RP", "⚙️", self.channel_form(), PRIMARY)),
        ):
            card.new_row()
            for label, icon, action, style in row:
                card.button(label, action, emoji=icon, style=style)
        await present(i, card, edit=True)

    async def staff_accounts(self, i, page=0, faction=False, *, closing=False):
        self.require(i, ECON_ADMIN)
        e = economy(await self.store.read())
        accounts = sorted(e["contas"].items(), key=lambda item: (str(item[1]["nome"]).casefold(), item[0]))
        if faction:
            accounts = [(k, a) for k, a in accounts if not a.get("carteiraFaccaoRemovidaEm")
                        and (a.get("sujo") or a.get("carteiraFaccaoAtivadaEm"))]
        rows, page, last = paginate(accounts, page, 8)
        lines = [f"**{text_value(a['nome'])}** • {mention_character(key)} • `{a['numero']}`\n"
                 f"-# Personagem {owner_and_slot(key)[1]} • `{funds(a.get('sujo', 0) if faction else available(a))}`"
                 for key, a in rows]
        title = "🎭 Carteiras de facção" if faction else (
            "Banrisul RP | Remover conta" if closing else "Banrisul RP | Consultar contas"
        )
        description = "Selecione a conta que deseja encerrar. Será exigida justificativa e confirmação." if closing else (
            "Selecione um titular para visualizar o saldo bancário e a carteira de facção, separadamente."
        )
        card = self.card(i, ADMIN, title,
                         f"**{len(accounts)} conta(s) aberta(s)** • Página {page + 1}/{last + 1}\n{description}\n\n"
                         + ("\n".join(lines) or "Nenhum jogador possui conta bancária cadastrada."),
                         roles=ECON_ADMIN, colour=0x244D86)
        if rows:
            choices = dict(rows)

            async def choose(j, key):
                number = str(choices[key]["numero"])
                if closing:
                    await self.remove_account_form(target=(key, number))(j)
                else:
                    await self.inspect_account(j, key, number, faction)

            card.select([(key, account["nome"], f"Conta {account['numero']} • Personagem {owner_and_slot(key)[1]} • RG {account['rg']}")
                         for key, account in rows], choose, placeholder="Escolha uma conta cadastrada")
        navigation(card, lambda j, p: self.staff_accounts(j, p, faction, closing=closing), self.staff, page, last)
        await present(i, card, edit=True)

    async def inspect_account(self, i, key, number, faction=False):
        self.require(i, ECON_ADMIN)
        e = economy(await self.store.read())
        actual_key, a = account_by_number(e, number)
        if actual_key != key:
            raise CharacterError("Conta indisponível.")
        pos = portfolio(e, key, timestamp())
        card = self.card(i, ADMIN, "💳 Detalhes da conta", (
            f"**{text_value(a['nome'])}** • {mention_character(key)}\nRG `{a['rg']}` • Conta `{number}`\n"
            f"Saldo `{funds(a['saldo'])}` • Disponível `{funds(available(a))}`\n"
            f"Reservas `{funds(a.get('reservado', 0))}` • Facção `{funds(a.get('sujo', 0))}`\n"
            f"Aplicações `{funds(pos['savings'])}` • Ações `{funds(pos['stocks'])}` • Cripto `{funds(pos['crypto'])}`"
        ), roles=ECON_ADMIN, protocol=number)
        async def extract(j):
            from .economy import bank_history

            now = economy(await self.store.read())
            account_by_number(now, number)
            back = self.card(j, ADMIN, "📜 Extrato para auditoria", f"Conta `{number}` • {mention_character(key)}", roles=ECON_ADMIN)
            back.button("Voltar", lambda actor: self.inspect_account(actor, key, number, faction), emoji="↩️")
            await present(j, back, file=statement_file([r for r in bank_history(now, key) if not r.get("empresa")],
                                                       f"auditoria-{number}.txt"), edit=True)
            await self.cog.audit(j, "Consulta de conta pessoal", f"Conta {number} • {mention_character(key)}")

        async def positions_screen(j, page=0):
            current = economy(await self.store.read())
            active_key, _ = account_by_number(current, number)
            if active_key != key:
                raise CharacterError("Conta substituída.")
            p = portfolio(current, key, timestamp())
            positions = [
                f"**Aplicação {r['id']}** • {r['produto']} • Principal `{funds(r['valor'])}`"
                for r in p["fixed"]
            ]
            positions.extend(f"**Ações {ticker}** • {r['q']} • Valor `{funds(r['value'])}`"
                             for ticker, r in p["shares"].items())
            positions.extend(f"**Cripto {ticker}** • Valor `{funds(r['value'])}` • Custo `{funds(r['cost'])}`"
                             for ticker, r in p["coins"].items())
            rows, page, last = paginate(positions, page)
            detail = self.card(j, ADMIN, "📈 Carteira de investimentos", ("\n".join(rows) or "Sem posições abertas.") +
                               f"\n-# Página {page+1}/{last+1}", roles=ECON_ADMIN, protocol=number)
            navigation(detail, positions_screen, lambda actor: self.inspect_account(actor, key, number, faction), page, last)
            await present(j, detail, edit=True)

        card.button("Extrato", extract, emoji="📜")
        card.button("Investimentos", positions_screen, emoji="📈")
        card.button("Remover carteira de facção", self.remove_faction_form(key, number), emoji="🗄️", style=DANGER)
        navigation(card, lambda j, _: self.inspect_account(j, key, number, faction),
                   lambda j: self.staff_accounts(j, faction=faction))
        await present(i, card, edit=True)

    def adjust_form(self, add):
        title = "Crédito administrativo" if add else "Débito administrativo"

        async def prepare(i, fields):
            amount, reason = cents(fields["valor"]), fields["motivo"]
            snapshot = economy(await self.store.read())
            target = fields["conta"].upper()
            if target in snapshot["empresas"]:
                row = company_for(snapshot, target)
                company = True
                key = target
            else:
                key, row = account_by_number(snapshot, target)
                company = False
            name = row["nome"]

            def adjust(actor, data):
                e = economy(data)
                current = company_for(e, key) if company else account_by_number(e, target)[1]
                if company and company_status(current) in {"interditada", "suspensa"}:
                    raise CharacterError("Empresa indisponível para movimentação.")
                (credit if add else debit)(current, amount)
                reference = {"empresa": key} if company else {"conta": str(current["numero"])}
                return ledger(e, "credito_admin" if add else "debito_admin", str(current["owner"]) if company else key,
                              amount if add else -amount, **reference, admin=str(actor.user.id), motivo=reason)

            await self.confirm(i, ADMIN, title, f"**{text_value(name)}** • `{target}` • `{funds(amount)}`\n"
                               f"**Motivo:** {text_value(reason, 250)}", adjust, roles=ECON_ADMIN,
                               back=self.staff, destructive=not add)
        return self.form(title, (("conta", "Conta pessoal ou ID da empresa", 35, 1),
                                 ("valor", "Valor em R$", 25, 1), ("motivo", "Justificativa", 250, 5)), prepare, roles=ECON_ADMIN)

    def remove_account_form(self, *, target=None):
        async def prepare(i, fields):
            key, a = account_by_number(economy(await self.store.read()), target[1] if target else fields["conta"])
            number, reason = str(a["numero"]), fields["motivo"]
            if target and target != (key, number):
                raise CharacterError("A conta selecionada mudou. Atualize o painel.")
            await self.confirm(i, ADMIN, "Encerrar conta pessoal",
                               f"**{text_value(a['nome'])}** • `{number}` • Saldo `{funds(a['saldo'])}`\n"
                               f"Saldos, posições e operações da conta serão encerrados. O RG e os recibos serão preservados.\n"
                               f"**Motivo:** {text_value(reason, 250)}",
                               lambda actor, state: close_account(state, key, number, str(actor.user.id), reason),
                               roles=ECON_ADMIN, back=self.staff, destructive=True, backup="encerramento de conta RP")
        fields = [("motivo", "Motivo do encerramento", 250, 5)]
        if not target:
            fields.insert(0, ("conta", "Número da conta pessoal", 30, 1))
        return self.form("Encerrar conta pessoal", fields, prepare, roles=ECON_ADMIN)

    def remove_faction_form(self, key, number):
        async def prepare(i, fields):
            reason = fields["motivo"]

            def remove(actor, data):
                e = economy(data)
                actual, account = account_by_number(e, number)
                if actual != key or account.get("carteiraFaccaoRemovidaEm") or locked(account):
                    raise CharacterError("Carteira indisponível ou conta bloqueada.")
                for row in e["lavagens"].values():
                    if str(row["uid"]) == key and row["status"] in CONVERTING:
                        cancel_conversion(e, row, timestamp(), str(actor.user.id), refund=False)
                removed = account.get("sujo", 0)
                account.update(sujo=0, carteiraFaccaoRemovidaEm=timestamp())
                return ledger(e, "remocao_carteira_faccao", key, -removed, conta=number, motivo=reason, moeda="suja")

            await self.confirm(i, "Facções RP", "Encerrar carteira de facção",
                               f"Conta `{number}` • {mention_character(key)}\n**Motivo:** {text_value(reason, 250)}",
                               remove, roles=ECON_ADMIN, back=lambda j: self.staff_accounts(j, faction=True),
                               destructive=True, backup="encerramento carteira facção")
        return self.form("Encerrar carteira de facção", (("motivo", "Justificativa", 250, 5),), prepare, roles=ECON_ADMIN)

    def faction_rewards(self):
        async def prepare(i, fields):
            data = await self.store.read()
            e = economy(data)
            keys = [account_by_number(e, value) for value in re.split(r"[\s,]+", fields["contas"])]
            total, reason, event_id = cents(fields["valor"]), fields["motivo"], fields["evento"].strip().upper()
            is_heist = fields["tipo"].casefold() == "assalto"
            if fields["tipo"].casefold() not in {"evento", "assalto"}:
                raise CharacterError("Informe evento ou assalto.")
            owners = [str(owner_and_slot(key)[0]) for key, _ in keys]
            if not (4 if is_heist else 1) <= len(keys) <= 25 or len(owners) != len(set(owners)) or total < len(keys):
                raise CharacterError("Informe contas de 1 a 25 membros distintos. Assaltos RP exigem pelo menos quatro.")
            numbers = [str(a["numero"]) for _, a in keys]
            shares, remainder = divmod(total, len(keys))

            async def roles_check(actor):
                for uid in owners:
                    if str(FACTION) not in await self.member_roles(actor.guild, uid, required=True):
                        raise CharacterError(f"O membro {uid} não possui o cargo de facção.")

            await roles_check(i)

            def grant(actor, state):
                e = economy(state)
                if any(str(r.get("referencia", "")).upper() == event_id for r in e["eventosRp"].values()):
                    raise CharacterError("Esse evento RP já foi remunerado.")
                code = identifier("EVT")
                registered = []
                for index, number in enumerate(numbers):
                    key, a = account_by_number(e, number)
                    rg = state["rgs"].get(key)
                    amount = shares + int(index < remainder)
                    if not eligible(rg) or str(rg["numero"]) != str(a["rg"]) or locked(a):
                        raise CharacterError("Um participante perdeu acesso à conta selecionada.")
                    a["sujo"] = integer(a.get("sujo", 0) + amount, 1, MAX_BALANCE)
                    a.pop("carteiraFaccaoRemovidaEm", None)
                    a["carteiraFaccaoAtivadaEm"] = timestamp()
                    tx = ledger(e, "assalto" if is_heist else "evento_faccao", key, amount, conta=number,
                                evento=code, admin=str(actor.user.id), motivo=reason, moeda="suja")
                    registered.append(tx["id"])
                e["eventosRp"][code] = dict(id=code, referencia=event_id, tipo=fields["tipo"].casefold(),
                                            valor=total, em=timestamp(), participantes=numbers, recibos=registered)
                return ledger(e, "evento_faccao_staff", str(actor.user.id), total, evento=code, motivo=reason)

            await self.confirm(i, "Facções RP", "Confirmar créditos de evento",
                               f"Evento `{text_value(event_id)}` • {len(keys)} participantes\n**Total:** `{funds(total)}`",
                               grant, roles=ECON_ADMIN, back=self.staff, preflight=roles_check)
        return self.form("Créditos de evento RP", (
            ("tipo", "Tipo: evento ou assalto", 8, 6), ("evento", "Protocolo do evento aprovado", 45, 3),
            ("contas", "Números das contas separados por espaço", 600, 1), ("valor", "Valor total em R$", 25, 1),
            ("motivo", "Justificativa", 250, 5),
        ), prepare, roles=ECON_ADMIN)

    def create_company(self):
        async def prepare(i, fields):
            owner = member_id(fields["titular"])
            await self.member_roles(i.guild, owner, required=True)
            name, sector = fields["nome"], fields["setor"]
            level = fields["nivel"].casefold().replace("é", "e")

            def create(actor, state):
                e = economy(state)
                c = register_company(e, owner, name, sector, level)
                return ledger(e, "empresa_cadastrada", owner, 0, empresa=c["id"], admin=str(actor.user.id))

            await self.confirm(i, "Empresas RP", "Cadastrar empresa",
                               f"**{text_value(name)}** • {text_value(sector)}\nTitular <@{owner}> • Nível {text_value(level)}",
                               create, roles=ECON_ADMIN, back=self.companies)
        return self.form("Cadastro empresarial", (
            ("titular", "ID Discord do titular", 23, 15), ("nome", "Nome da empresa", 70, 3),
            ("setor", "Setor", 45, 3), ("nivel", "Atividade: baixa, media ou alta", 5, 4),
        ), prepare, roles=ECON_ADMIN)

    def edit_company(self, cid):
        async def change(i, fields):
            level = fields["nivel"].casefold().replace("é", "e")
            status = fields["situacao"].casefold()
            if level not in LEVELS or status not in {"ativa", "suspensa"}:
                raise CharacterError("Informe atividade baixa, media ou alta e situação ativa ou suspensa.")

            def update(state):
                e = economy(state)
                company = company_for(e, cid)
                company.update(atividadeRp=level, statusRp=status)
                return ledger(e, "empresa_configurada", str(company["owner"]), 0,
                              empresa=cid, motivo=fields["motivo"], admin=str(i.user.id))
            receipt = await self.store.update(update)
            await self.receipt(i, "Empresas RP", receipt, back=lambda j: self.company(j, cid))
            await self.audit_receipt(i, receipt)
        return self.form("Configurar empresa", (
            ("nivel", "Atividade: baixa, media ou alta", 5, 4), ("situacao", "Situação: ativa ou suspensa", 8, 5),
            ("motivo", "Justificativa", 250, 5),
        ), change, roles=ECON_ADMIN)

    def close_company(self, cid):
        async def prepare(i, fields):
            def close(actor, state):
                e = economy(state)
                c = company_for(e, cid)
                if (any(c.get(k) for k in ("saldo", "reservado", "bloqueado", "dividaManutencao", "ticker")) or locked(c)
                   or has_dividends(e, cid) or any(r["empresa"] == cid and r["status"] in CONVERTING for r in e["lavagens"].values())):
                    raise CharacterError("Regularize caixa, bloqueios, operações e listagem antes de encerrar a empresa.")
                c.update(excluidoEm=timestamp(), excluidoPor=str(actor.user.id), exclusaoMotivo=fields["motivo"])
                return ledger(e, "empresa_encerrada", str(c["owner"]), 0, empresa=cid,
                              motivo=fields["motivo"], admin=str(actor.user.id))

            await self.confirm(i, "Empresas RP", "Encerrar empresa", f"Cadastro `{cid}`\n**Motivo:** {text_value(fields['motivo'], 250)}",
                               close, roles=ECON_ADMIN, back=self.companies, destructive=True, backup="encerramento empresarial")
        return self.form("Encerrar empresa", (("motivo", "Justificativa", 250, 5),), prepare, roles=ECON_ADMIN)

    async def staff_markets(self, i, page=0):
        self.require(i, ECON_ADMIN)
        e = economy(await self.store.read())
        z = markets(e)
        rows, page, last = paginate(list(e["ativos"].items()), page, 8)
        lines = [f"**{t}** • `{funds(row['preco'])}` • {'Suspenso' if row.get('suspenso') else 'Ativo'}" for t, row in rows]
        card = self.card(i, ADMIN, "📈 Gestão de investimentos", (
            f"**Aplicações:** {len(z['renda'])} registros • **Moedas:** {len(z['coins'])}/15 • **Taxa cripto:** {z['fee']/100:.2f}%\n\n"
            f"## Ativos BVG\n" + ("\n".join(lines) or "Nenhum ativo listado.") + f"\n-# Página {page+1}/{last+1}"
        ), roles=ECON_ADMIN)
        for label, action, icon in (
            ("Configurar taxas", self.rates_form(), "⚙️"), ("Gerenciar moedas", self.staff_coins, "🪙"),
            ("Listar ativo BVG", self.list_asset_form(), "➕"), ("Configurar ativo", self.asset_form(), "📈"),
            ("Dividendos pendentes", self.staff_dividends, "💵"), ("Consultar carteiras", self.staff_accounts, "🔍"),
        ):
            card.button(label, action, emoji=icon, style=PRIMARY)
        navigation(card, self.staff_markets, self.staff, page, last)
        await present(i, card, edit=True)

    def admin_form(self, title, fields, mutate, *, back=None, destructive=False):
        async def change(i, values):
            await self.confirm(i, ADMIN, title,
                               "\n".join(f"**{label}** • {text_value(values[name], 180)}" for name, label, _, _ in fields),
                               lambda actor, state: self.apply_admin(actor, state, values, mutate, title),
                               roles=ECON_ADMIN, back=back or self.staff, destructive=destructive)
        return self.form(title, fields, change, roles=ECON_ADMIN)

    @staticmethod
    def apply_admin(actor, data, fields, mutate, title):
        e = economy(data)
        result = mutate(actor, data, e, fields)
        if result is not None:
            return result
        return ledger(e, "configuracao_admin", str(actor.user.id), 0, motivo=title,
                      parametros={k: v for k, v in fields.items()})

    def rates_form(self):
        def apply(i, state, e, fields):
            product = fields["produto"].upper()
            rate = basis_points(fields["taxa"])
            z = markets(e)
            if product in {"CRIPTO", "TRANSF"}:
                key = "fee" if product == "CRIPTO" else "transferFee"
                previous = z.get(key, 0)
                z[key] = rate
            elif product in PRODUCTS:
                previous = z["taxas"][product]
                z["taxas"][product] = rate
            else:
                raise CharacterError("Use POUP, CDB, LCI, LCA, TES, CRIPTO ou TRANSF.")
            return ledger(e, "configuracao_admin", str(i.user.id), 0, produto=product,
                          taxaAnterior=previous, taxaAtual=rate, motivo=fields["motivo"])
        return self.admin_form("Configurar taxa", (("produto", "Produto, CRIPTO ou TRANSF", 6, 3),
                                                 ("taxa", "Taxa percentual (até 10%)", 7, 1),
                                                 ("motivo", "Justificativa", 250, 5)), apply, back=self.staff_markets)

    def list_asset_form(self):
        def change(i, state, e, f):
            list_asset(e, f["empresa"].upper(), f["ticker"].upper(), integer(f["total"], 2, 10_000_000),
                       cents(f["preco"]), basis_points(f["float"], 7500))
        return self.admin_form("Listar ação na BVG", (
            ("empresa", "ID da empresa", 30, 4), ("ticker", "Ticker", 8, 3), ("total", "Total de ações", 8, 1),
            ("preco", "Cotação inicial em R$", 25, 1), ("float", "Percentual em mercado (até 75%)", 6, 1),
        ), change, back=self.staff_markets)

    def asset_form(self):
        def change(i, state, e, f):
            ticker, action = f["ticker"].upper(), f["acao"].casefold()
            a = e["ativos"].get(ticker)
            if not a:
                raise CharacterError("Ativo não encontrado.")
            previous = {key: a.get(key) for key in ("suspenso", "dividendoAutomatico", "intervaloDivMs", "proximoDiv")}
            if action == "deslistar":
                delist(e, ticker)
            elif action in {"dividendo", "diario"}:
                interval = DAY if action == "diario" else WEEK
                a.update(dividendoAutomatico=0 if f["valor"] == "0" else cents(f["valor"]),
                         intervaloDivMs=interval, proximoDiv=timestamp()+interval)
            elif action in {"suspender", "reativar"}:
                a["suspenso"] = action == "suspender"
                a["motivoSuspensao"] = f["motivo"] if a["suspenso"] else None
            else:
                raise CharacterError("Use suspender, reativar, deslistar, dividendo ou diario.")
            current = {key: a.get(key) for key in previous} if action != "deslistar" else None
            return ledger(e, "configuracao_bvg", str(i.user.id), 0, ticker=ticker,
                          acao=action, antes=previous, depois=current, motivo=f["motivo"])
        return self.admin_form("Configurar ativo BVG", (
            ("ticker", "Ticker", 8, 3), ("acao", "Suspender/reativar/deslistar/dividendo/diario", 12, 6),
            ("valor", "Dividendo em R$ ou 0", 25, 1), ("motivo", "Justificativa", 250, 5),
        ), change, back=self.staff_markets)

    async def staff_coins(self, i, page=0):
        self.require(i, ECON_ADMIN)
        e = economy(await self.store.read())
        coins = markets(e)["coins"]
        rows, page, last = paginate(sorted(coins.items()), page)
        lines = [f"**{ticker}** • {text_value(c['nome'])} • `{funds(c['preco'])}` • {'Suspensa' if c['suspenso'] else 'Ativa'}"
                 for ticker, c in rows]
        card = self.card(i, ADMIN, "🪙 Administração de criptomoedas", "\n".join(lines) or "Nenhuma moeda.", roles=ECON_ADMIN)

        def change(j, state, e, f):
            coins = markets(e)["coins"]
            ticker, action = f["ticker"].upper(), f["acao"].casefold()
            if action == "criar":
                if ticker in coins or len(coins) >= 15 or not re.fullmatch(r"[A-Z][A-Z0-9]{1,7}", ticker):
                    raise CharacterError("Ticker inválido, já utilizado ou limite de 15 moedas atingido.")
                coins[ticker] = new_coin(f["nome"], cents(f["preco"]))
            elif ticker in coins and action in {"suspender", "reativar"}:
                coins[ticker]["suspenso"] = action == "suspender"
            else:
                raise CharacterError("Moeda ou operação inválida.")

        card.button("Configurar moeda", self.admin_form("Configurar moeda RP", (
            ("acao", "Criar, suspender ou reativar", 10, 4), ("ticker", "Ticker da moeda", 8, 2),
            ("nome", "Nome da moeda (ou -)", 55, 1), ("preco", "Cotação inicial em R$ (ou -)", 25, 1),
        ), change, back=self.staff_coins), emoji="⚙️")
        navigation(card, self.staff_coins, self.staff_markets, page, last)
        await present(i, card, edit=True)

    async def staff_dividends(self, i, page=0):
        self.require(i, ECON_ADMIN)
        e = economy(await self.store.read())
        rows, page, last = paginate([(k, r) for k, r in e["pendencias"].items()
                                     if r.get("tipo") == "dividendo" and r.get("status") in {"agendado", "pendente"}], page)
        lines = [f"`{k}` • **{r['ticker']}** • `{funds(r['valor'])}` • {r['status']}" for k, r in rows]
        card = self.card(i, ADMIN, "💵 Dividendos", ("\n".join(lines) or "Sem dividendos pendentes."), roles=ECON_ADMIN)
        if rows:
            async def choose(j, code):
                def change(actor, state, e, f):
                    action = f["acao"].casefold()
                    if action not in {"aprovar", "cancelar"}:
                        raise CharacterError("Digite aprovar ou cancelar.")
                    row = decide_dividend(e, code, action == "aprovar", str(actor.user.id))
                    return ledger(e, "dividendo_" + action, str(actor.user.id), 0, empresa=row["empresa"],
                                  solicitacao=code, motivo=f["motivo"])
                await self.admin_form("Decidir dividendo", (("acao", "Aprovar ou cancelar", 8, 7),
                                                          ("motivo", "Justificativa", 250, 5)), change, back=self.staff_dividends)(j)
            card.select([(k, k, r["ticker"]) for k, r in rows], choose)
        navigation(card, self.staff_dividends, self.staff_markets, page, last)
        await present(i, card, edit=True)

    async def staff_salary(self, i, page=0):
        self.require(i, ECON_ADMIN)
        e = economy(await self.store.read())
        cfg = markets(e)["salarios"]
        rows, page, last = paginate(sorted(cfg["cargos"].items(), key=lambda x: -x[1]["valor"]), page)
        days = ("dom", "seg", "ter", "qua", "qui", "sex", "sáb")
        lines = [f"<@&{role}> • `{funds(row['valor'])}`" for role, row in rows]
        next_run = salary_cycle(cfg, timestamp()) + WEEK
        card = self.card(i, ADMIN, "💵 Administração salarial",
                         f"Folha **{'ativa' if cfg['ativo'] else 'desativada'}** • {days[cfg['dia']]} às {cfg['hora']}\n"
                         f"Próximo ciclo {display_time(max(next_run, cfg['inicio'] or 0))} • Página {page+1}/{last+1}\n\n"
                         + ("\n".join(lines) or "Nenhum cargo remunerado."), roles=ECON_ADMIN)

        def role_change(j, state, e, f):
            role = member_id(f["cargo"].replace("<@&", "<@"))
            if not j.guild.get_role(int(role)):
                raise CharacterError("Cargo não encontrado no servidor.")
            cfg = markets(e)["salarios"]
            if f["valor"] == "0":
                cfg["cargos"].pop(role, None)
            else:
                cfg["cargos"][role] = {"valor": cents(f["valor"])}

        def schedule(j, state, e, f):
            status = f["estado"].casefold()
            if status not in {"ativar", "pausar"} or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", f["hora"]):
                raise CharacterError("Informe ativar ou pausar e um horário HH:MM.")
            cfg = markets(e)["salarios"]
            now = timestamp()
            cfg.update(dia=integer(f["dia"], 0, 6), hora=f["hora"], ativo=status == "ativar", alteradoEm=now)
            cfg["inicio"] = salary_cycle(cfg, now) + WEEK

        async def manual(j, f):
            uid = member_id(f["membro"])
            current_roles = await self.member_roles(j.guild, uid, required=True)

            async def refresh(actor):
                nonlocal current_roles
                current_roles = await self.member_roles(actor.guild, uid, required=True)

            def pay(actor, data):
                receipt = pay_salary(data, uid, current_roles, timestamp(), manual=True)
                if not receipt:
                    raise CharacterError("Sem salário elegível para esta conta neste ciclo.")
                receipt.update(admin=str(actor.user.id), motivo=f["motivo"])
                return receipt
            await self.confirm(j, ADMIN, "Pagar salário manualmente",
                               f"Titular <@{uid}> • Conta do primeiro personagem\n**Motivo:** {text_value(f['motivo'])}",
                               pay, roles=ECON_ADMIN, back=self.staff_salary, preflight=refresh)

        async def salary_history(j):
            e = economy(await self.store.read())
            lines = [r for r in e["movimentos"] if r["tipo"] == "salario_semanal"]
            detail = self.card(j, ADMIN, "📜 Histórico da folha", f"{len(lines)} pagamentos registrados.", roles=ECON_ADMIN)
            detail.button("Voltar", self.staff_salary, emoji="↩️")
            await present(j, detail, file=statement_file(lines, "folha-semanal.txt"), edit=True)

        card.button("Configurar cargo", self.admin_form("Salário por cargo", (
            ("cargo", "ID do cargo", 23, 15), ("valor", "Salário em R$ (0 para remover)", 25, 1),
        ), role_change, back=self.staff_salary), emoji="👥")
        card.button("Configurar folha", self.admin_form("Agenda da folha semanal", (
            ("estado", "Ativar ou pausar", 6, 5), ("dia", "Dia (0 domingo a 6 sábado)", 1, 1),
            ("hora", "Horário de Brasília (HH:MM)", 5, 5),
        ), schedule, back=self.staff_salary), emoji="🗓️")
        card.button("Pagar manualmente", self.form("Pagar salário", (("membro", "ID Discord do membro", 23, 15),
                                                                    ("motivo", "Justificativa", 250, 5)), manual, roles=ECON_ADMIN), emoji="💵")
        card.button("Histórico da folha", salary_history, emoji="📜")
        navigation(card, self.staff_salary, self.staff, page, last)
        await present(i, card, edit=True)

    def channel_form(self):
        async def change(i, fields):
            kind, value = fields["tipo"].casefold(), fields["valor"]
            names = {"abertura": "canalAbertura", "auditoria": "canalAuditoria", "bolsa": "canalBolsa",
                     "inteligencia": "canalInteligencia", "empresas": "canalEmpresas"}
            if kind == "taxa":
                name, value = "taxaLavagem", integer(value, 0, 95)
            elif kind in names:
                name, value = names[kind], int(member_id(value.replace("<#", "<@")))
                await self.fetch_text_channel(value, restricted=kind in {"auditoria", "inteligencia"})
            else:
                raise CharacterError("Use abertura, auditoria, bolsa, inteligencia, empresas ou taxa.")

            def modify(actor, data):
                e = economy(data)
                e["config"][name] = value
                return ledger(e, "configuracao_admin", str(actor.user.id), 0, motivo=fields["motivo"], configuracao=name)
            await self.confirm(i, ADMIN, "Atualizar configuração",
                               f"**{text_value(kind)}** • `{value}`\n{ text_value(fields['motivo'])}",
                               modify, roles=ECON_ADMIN, back=self.staff)
        return self.form("Configuração econômica", (("tipo", "Abertura/auditoria/bolsa/inteligencia/empresas/taxa", 14, 4),
                     ("valor", "ID do canal, ou taxa RP em %", 23, 1), ("motivo", "Justificativa", 250, 5)), change, roles=ECON_ADMIN)
