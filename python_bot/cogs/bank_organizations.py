"""Company accounts and the separate event-credit wallet."""

from .bank_operations import CONVERTING, cancel_conversion, company_access, company_for, request_dividend, start_conversion
from .bank_ui import DANGER, PRIMARY, SUCCESS, navigation, notice, paginate, present, text_value
from .economy import ECON_ADMIN, ENTREPRENEUR, FACTION, available, cents, company_status, economy, funds, in_roles, ledger, locked, statement_file
from .rg import CharacterError, mention_character
from .rg_photo import slot_key, timestamp


class OrganizationBank:
    async def companies(self, i, page=0):
        if not in_roles(i, ECON_ADMIN | {ENTREPRENEUR}):
            return await notice(i, "Acesso restrito", "Central disponível para empresários autorizados e administração.")
        e = economy(await self.store.read())
        entries = sorted((key, row) for key, row in e["empresas"].items() if company_status(row) != "encerrada"
                         and (in_roles(i, ECON_ADMIN) or company_access(row, str(i.user.id))))
        rows, page, last = paginate(entries, page)
        lines = [f"**{text_value(c['nome'])}** • `{k}`\n-# {company_status(c).capitalize()} • "
                 f"{company_access(c, str(i.user.id)) or 'Administração'}" for k, c in rows]
        card = self.card(i, "Empresas RP", "🏢 Central empresarial",
                         ("\n".join(lines) or "Nenhuma empresa autorizada.") + f"\n-# Página {page+1}/{last+1}",
                         roles=ECON_ADMIN | {ENTREPRENEUR})
        if rows:
            card.select([(k, c["nome"], k) for k, c in rows], self.company)
        if in_roles(i, ECON_ADMIN):
            card.button("Cadastrar empresa", self.create_company(), style=SUCCESS, emoji="➕")
        navigation(card, self.companies, self.staff if in_roles(i, ECON_ADMIN) else None, page, last)
        await present(i, card, edit=True)

    @staticmethod
    def company_permission(i, e, cid, sensitive=False):
        row = company_for(e, cid)
        if in_roles(i, ECON_ADMIN) and not sensitive:
            return row
        level = company_access(row, str(i.user.id)) if in_roles(i, {ENTREPRENEUR} | ECON_ADMIN) else None
        if not level or sensitive and level != "titular":
            raise CharacterError("Acesso reservado ao proprietário desta empresa.")
        return row

    async def company(self, i, cid):
        e = economy(await self.store.read())
        c = self.company_permission(i, e, cid)
        can_manage = str(c["owner"]) == str(i.user.id)
        financial = can_manage or in_roles(i, ECON_ADMIN)
        status = company_status(c)
        members = [f"<@{uid}>" for uid in (c.get("membros") or [])[:25]]
        body = (f"**{text_value(c['nome'])}** • {text_value(c['setor'])}\n"
                f"Titular <@{c['owner']}> • `{cid}`\n"
                f"Situação **{status.capitalize()}** • Atividade **{c.get('atividadeRp', 'media')}**\n"
                f"BVG `{c.get('ticker') or 'Não listada'}`\n"
                f"**Membros autorizados ({len(members)}/25)**\n{' '.join(members) or '—'}")
        if financial:
            body += (f"\n\n## 💳 Conta empresarial\nAgência `{c.get('agencia', '0001')}` • Conta `{c.get('numero', cid)}`\n"
                     f"PIX `{c.get('pix', '—')}`\nDisponível `{funds(available(c))}` • "
                     f"Reservado `{funds(c.get('reservado', 0))}`\nManutenção `{funds(c.get('dividaManutencao', 0))}`")
        card = self.card(i, "Empresas RP", "🏢 Conta empresarial", body, protocol=cid, roles=ECON_ADMIN | {ENTREPRENEUR})

        async def report(j):
            current = economy(await self.store.read())
            company = self.company_permission(j, current, cid, sensitive=not in_roles(j, ECON_ADMIN))
            rows = [r for r in current["movimentos"] if r.get("empresa") == cid and r["tipo"] != "lavagem_reservada"]
            total = sum(r["valor"] for r in rows if not r.get("moeda") == "suja")
            document = self.card(j, "Empresas RP", "📜 Relatório financeiro",
                                 f"**{text_value(company['nome'])}**\n{len(rows)} lançamentos • Líquido histórico `{funds(total)}`", protocol=cid)
            document.button("Voltar", lambda k: self.company(k, cid), emoji="↩️")
            await present(j, document, file=statement_file(rows, f"extrato-{cid}.txt"), edit=True)

        if financial:
            card.button("Extrato e relatório", report, emoji="📜")
        if can_manage:
            card.button("Transferir PIX", lambda j: self.pix_targets(j, cid, str(c.get("numero", cid)), company=True),
                        emoji="💸", style=PRIMARY, disabled=status != "ativa")
            card.button("Gerenciar membros", self.members_form(cid), emoji="👥")
            card.button("Solicitar dividendos", self.dividend_form(cid), emoji="📈",
                        disabled=not c.get("ticker") or status != "ativa")
        if in_roles(i, ECON_ADMIN):
            card.button("Configurar empresa", self.edit_company(cid), emoji="⚙️")
            card.button("Encerrar empresa", self.close_company(cid), emoji="🗄️", style=DANGER)
        navigation(card, lambda j, _: self.company(j, cid), self.companies)
        await present(i, card, edit=True)

    def members_form(self, cid):
        async def change(i, fields):
            action = fields["acao"].casefold()
            uid = fields["membro"].removeprefix("<@").removeprefix("!").removesuffix(">")
            if action not in {"adicionar", "remover"} or not uid.isascii() or not uid.isdigit() or not 15 <= len(uid) <= 20:
                raise CharacterError("Informe adicionar ou remover e o ID de um membro do servidor.")
            if action == "adicionar":
                await self.member_roles(i.guild, uid, required=True)

            def update(state):
                e = economy(state)
                row = self.company_permission(i, e, cid, sensitive=True)
                members = list(map(str, row.get("membros") or ()))
                if uid == str(row["owner"]) or (action == "adicionar" and (uid in members or len(members) >= 25)):
                    raise CharacterError("Membro já autorizado ou limite de 25 atingido.")
                if action == "remover" and uid not in members:
                    raise CharacterError("Membro não encontrado.")
                if action == "adicionar":
                    members.append(uid)
                else:
                    members.remove(uid)
                row["membros"] = members
                return ledger(e, "empresa_membro_" + action, str(i.user.id), 0, empresa=cid, membro=uid)
            receipt = await self.store.update(update)
            await self.receipt(i, "Empresas RP", receipt, back=lambda j: self.company(j, cid))
            await self.audit_receipt(i, receipt)

        return self.form("Membros autorizados", (
            ("acao", "Digite adicionar ou remover", 10, 5), ("membro", "ID Discord do membro", 23, 15),
        ), change)

    def dividend_form(self, cid):
        async def prepare(i, fields):
            amount = cents(fields["valor"])

            def create(actor, state):
                e = economy(state)
                self.company_permission(actor, e, cid, sensitive=True)
                row = request_dividend(e, cid, amount, str(actor.user.id))
                return ledger(e, "dividendo_solicitado", str(actor.user.id), 0, empresa=cid,
                              solicitacao=row["id"], motivo=f"Pedido de {funds(amount)}")

            await self.confirm(i, "Empresas RP", "Solicitar dividendos",
                               f"Empresa `{cid}` • Distribuição `{funds(amount)}`. Aguardará aprovação da administração.",
                               create, back=lambda j: self.company(j, cid))
        return self.form("Solicitar dividendos", (("valor", "Valor em R$", 25, 1),), prepare)

    async def faction_characters(self, i, page=0):
        if not in_roles(i, {FACTION} | ECON_ADMIN):
            return await notice(i, "Acesso restrito", "Carteira exclusiva para membros de facções registradas.")
        state = await self.store.read()
        accounts = economy(state)["contas"]
        if not in_roles(i, {FACTION}):
            return await self.staff_accounts(i, page, faction=True)
        card = self.card(i, "Facções RP", "🎭 Selecione o personagem",
                         "Créditos de eventos RP são registrados em uma carteira por personagem.", roles={FACTION})
        for slot in (1, 2):
            key = slot_key(i.user.id, slot)
            row = accounts.get(key)
            if row and not row.get("carteiraFaccaoRemovidaEm"):
                card.button(f"Personagem {slot}", lambda j, k=key, n=str(row["numero"]): self.faction(j, k, n), emoji="🪪")
        if in_roles(i, ECON_ADMIN):
            card.button("Consultar carteiras", lambda j: self.staff_accounts(j, faction=True), emoji="🔍")
        await present(i, card, edit=True)

    async def faction(self, i, key, number, page=0):
        if not in_roles(i, {FACTION}):
            raise CharacterError("Seu cargo de facção não está ativo.")
        _, e, a = await self.personal_state(i, key, number)
        if a.get("carteiraFaccaoRemovidaEm"):
            raise CharacterError("Carteira encerrada pela administração.")
        rows, page, last = paginate([r for r in reversed(list(e["lavagens"].values()))
                                     if str(r["uid"]) == key and str(r.get("conta", number)) == number], page, 8)
        lines = [f"`{r['id']}` • **{str(r['status']).replace('_', ' ')}**\n"
                 f"Processado `{funds(r.get('creditado', 0))}` de `{funds(r['liquido'])}`" for r in rows]
        fee = e["config"].get("taxaLavagem", 15)
        card = self.card(i, "Facções RP", "🎭 Carteira de facção",
                         f"**{text_value(a['nome'])}** • {mention_character(key)}\n"
                         f"Créditos de eventos (dinheiro sujo) `{funds(a.get('sujo', 0))}`\n"
                         f"Saldo pessoal disponível `{funds(available(a))}` • Taxa `{fee}%`\n\n"
                         f"## Operações RP\n" + ("\n".join(lines) or "Nenhuma conversão registrada.") +
                         f"\n-# Página {page+1}/{last+1}", protocol=number, roles={FACTION})

        async def prepare(j, fields):
            cid, amount = fields["empresa"].upper(), cents(fields["valor"])

            def create(actor, state):
                e = economy(state)
                if e["config"].get("taxaLavagem", 15) != fee:
                    raise CharacterError("A taxa da carteira mudou. Atualize o painel.")
                row = start_conversion(state, key, number, cid, amount, str(actor.user.id), timestamp())
                return ledger(e, "operacao_rp_iniciada", key, 0, conta=number, operacao=row["id"],
                              empresa=cid, motivo=f"Processamento RP de {funds(amount)}")

            await self.confirm(j, "Facções RP", "Confirmar conversão RP",
                               f"Empresa `{cid}` • Créditos `{funds(amount)}` • Taxa {fee}%\n"
                               f"Crédito estimado `{funds(amount*(100-fee)//100)}` em 3 etapas.",
                               create, roles={FACTION}, back=lambda actor: self.faction(actor, key, number))

        async def cancel(j, code):
            def change(actor, state):
                e = economy(state)
                operation = e["lavagens"].get(code)
                if not operation or str(operation["uid"]) != key or str(operation.get("conta", number)) != number:
                    raise CharacterError("Operação de outra conta.")
                return cancel_conversion(e, operation, timestamp(), str(actor.user.id))

            await self.confirm(j, "Facções RP", "Cancelar processamento",
                               f"Operação `{code}`. Os créditos das etapas pendentes voltam à carteira.",
                               change, roles={FACTION}, destructive=True, back=lambda actor: self.faction(actor, key, number))

        async def instructions(j):
            help_card = self.card(j, "Facções RP", "📘 Créditos de eventos RP",
                                  "As recompensas são registradas pela staff. Use o ID de uma empresa RP em que você "
                                  "seja titular ou membro autorizado. Etapas pendentes ficam retidas durante bloqueios.", roles={FACTION})
            help_card.button("Voltar", lambda actor: self.faction(actor, key, number), emoji="↩️")
            await present(j, help_card, edit=True)

        card.button("Converter créditos", self.form("Conversão de evento RP", (
            ("empresa", "ID da empresa RP", 30, 4), ("valor", "Valor em créditos RP", 25, 1),
        ), prepare, roles={FACTION}), emoji="🔄", style=PRIMARY, disabled=locked(a))
        card.button("Instruções", instructions, emoji="📘")
        actions = [(r["id"], r["id"], None) for r in rows if r["status"] in CONVERTING]
        if actions:
            card.select(actions, cancel, placeholder="Cancelar operação")
        navigation(card, lambda j, p: self.faction(j, key, number, p), self.faction_characters, page, last)
        await present(i, card, edit=True)
