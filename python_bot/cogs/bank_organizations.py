"""Company accounts and the separate event-credit wallet."""

import discord

from ..presentation import display_time
from .bank_operations import (
    CONVERTING, cancel_conversion, company_access, company_for, conversion_company_access, faction_suspended,
    personal_account, request_dividend, start_conversion,
)
from .bank_ui import BankCard, DANGER, PRIMARY, SUCCESS, navigation, notice, paginate, present, text_value
from .economy import ECON_ADMIN, ENTREPRENEUR, FACTION, available, bank_history, cents, company_status, economy, funds, in_roles, ledger, locked, statement_file
from .rg import CharacterError
from .rg_photo import eligible, owner_and_slot, slot_key, timestamp


FACTION_STATUS = {
    "processando": "Em andamento", "retido": "Retida", "aguardando_desbloqueio": "Aguardando desbloqueio",
    "aguardando_empresa": "Aguardando liberação da empresa", "concluido": "Concluída",
    "cancelado": "Cancelada", "cancelada": "Cancelada", "cancelada_exclusao_conta": "Cancelada",
}
FACTION_CREDITS = {
    "assalto": "Recompensa de evento RP", "evento_faccao": "Crédito de evento RP",
    "lavagem": "Conversão de créditos RP", "lavagem_parcela": "Parcela creditada no Banrisul",
    "operacao_rp_cancelada": "Restituição de créditos RP",
}


def faction_profiles(state, owner):
    entries = []
    accounts = economy(state)["contas"]
    for slot in (1, 2):
        key = slot_key(owner, slot)
        rg, a = state["rgs"].get(key), accounts.get(key)
        if eligible(rg) and a and str(rg["numero"]) == str(a["rg"]):
            entries.append((slot, key, a))
    return entries


def faction_jobs(e, key, account):
    number = str(account["numero"])
    cutoff = e.get("v38HistoryCutoff", {}).get(key) or 0
    return [r for r in e["lavagens"].values() if str(r["uid"]) == key and (
        str(r["conta"]) == number if r.get("conta") is not None else (r.get("inicio") or 0) >= cutoff
    )]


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
        card = self.card(i, "Empresas RP", "🏢 BANRISUL RP | Central Empresarial",
                         ("\n".join(lines) or "Nenhuma empresa autorizada.") + f"\n-# Página {page+1}/{last+1}",
                         roles=ECON_ADMIN | {ENTREPRENEUR}, colour=0x125C91)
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
                f"Situação **{status.capitalize()}**\n"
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
            card.button("Gerenciar membros", lambda j: self.company_members(j, cid), emoji="👥")
            card.button("Pedir dividendos", self.dividend_form(cid), emoji="📈",
                        disabled=not c.get("ticker") or status != "ativa")
        if in_roles(i, ECON_ADMIN):
            card.button("Configurar empresa", self.edit_company(cid), emoji="⚙️")
            card.button("Encerrar empresa", self.close_company(cid), emoji="🗄️", style=DANGER)
        navigation(card, lambda j, _: self.company(j, cid), self.companies)
        await present(i, card, edit=True)

    async def company_members(self, i, cid):
        e = economy(await self.store.read())
        c = self.company_permission(i, e, cid, sensitive=True)
        members = c.get("membros") or []
        lines = "\n".join(f"{index}. <@{uid}>" for index, uid in enumerate(members, 1))
        card = self.card(i, "Empresas RP", "Empresa RP | Membros da organização", (
            f"**Empresa:** {text_value(c['nome'])}\n**Proprietário:** <@{c['owner']}>\n"
            f"**Membros cadastrados:** {len(members)}/25\n\n"
            + (lines or "Nenhum membro cadastrado.") + "\n\n"
            "## Permissões\nMembros autorizados podem participar de operações RP. "
            "As permissões de PIX empresarial e gestão pertencem ao proprietário."
        ), colour=0x245A83, roles=ECON_ADMIN | {ENTREPRENEUR})
        card.button("Adicionar membros", lambda j: self.open_company_member_form(j, cid, add=True), emoji="➕", style=SUCCESS)
        card.button("Remover membros", lambda j: self.open_company_member_form(j, cid, add=False),
                    emoji="➖", style=DANGER, disabled=not members)
        card.new_row()
        card.button("Outras empresas", self.companies, emoji="🏢")
        card.button("Voltar", lambda j: self.company(j, cid), emoji="↩️")
        await present(i, card, edit=True)

    async def open_company_member_form(self, i, cid, *, add):
        company = self.company_permission(i, economy(await self.store.read()), cid, sensitive=True)
        if add:
            select = discord.ui.UserSelect(placeholder="Selecione pelo perfil do Discord")
        else:
            options = []
            for uid in map(str, (company.get("membros") or [])[:25]):
                member = i.guild.get_member(int(uid)) or self.bot.get_user(int(uid))
                name = member.display_name if member else f"Usuário {uid}"
                options.append(discord.SelectOption(label=name[:100], value=uid,
                                                    description=member.name if member else None))
            if not options:
                raise CharacterError("A empresa não tem membros cadastrados.")
            select = discord.ui.Select(placeholder="Selecione um membro cadastrado", options=options)
        action = "adicionar" if add else "remover"

        async def change(i, fields):
            uid = str(fields["membro"].id) if add else fields["membro"]
            if add:
                await self.member_roles(i.guild, uid, required=True)

            def update(state):
                e = economy(state)
                row = self.company_permission(i, e, cid, sensitive=True)
                members = list(map(str, row.get("membros") or ()))
                if uid == str(row["owner"]) or (add and (uid in members or len(members) >= 25)):
                    raise CharacterError("Membro já autorizado ou limite de 25 atingido.")
                if not add and uid not in members:
                    raise CharacterError("Membro não encontrado.")
                if add:
                    members.append(uid)
                else:
                    members.remove(uid)
                row["membros"] = members
                return ledger(e, "empresa_membro_" + action, str(i.user.id), 0, empresa=cid, nomeEmpresa=row["nome"], membro=uid)
            receipt = await self.store.update(update)
            await self.receipt(i, "Empresas RP", receipt, back=lambda j: self.company(j, cid))
            await self.audit_receipt(i, receipt)

        await self.form(f"{action.capitalize()} membro", (), change, roles=ECON_ADMIN | {ENTREPRENEUR},
                        selects=(("membro", "Membro", lambda: select),))(i)

    def dividend_form(self, cid):
        async def prepare(i, fields):
            amount = cents(fields["valor"])
            hour = fields.get("horario")

            def create(actor, state):
                e = economy(state)
                self.company_permission(actor, e, cid, sensitive=True)
                row = request_dividend(e, cid, amount, str(actor.user.id), hour=hour)
                return ledger(e, "dividendo_solicitado", str(actor.user.id), 0, empresa=cid,
                              solicitacao=row["id"], motivo=f"Pedido de {funds(amount)}")

            await self.confirm(i, "Empresas RP", "Solicitar dividendos",
                               f"Empresa `{cid}` • Distribuição `{funds(amount)}` • Horário `{hour or 'após aprovação'}` (Brasília).",
                               create, back=lambda j: self.company(j, cid))
        return self.form("Solicitar dividendos", (("valor", "Valor em R$", 25, 1),
                                                  ("horario", "Horário de Brasília (HH:MM)", 5, 5)), prepare)

    async def faction_characters(self, i, *, choose=False):
        if not in_roles(i, {FACTION}):
            reason = f"Para acessar a carteira pessoal, sua conta no Discord precisa do cargo <@&{FACTION}>."
            if in_roles(i, ECON_ADMIN):
                reason += "\n\n**Consulta administrativa**\nAbra **/painel banco staff → Carteiras de facção**."
            card = BankCard(i.user.id, "Facções RP", "🎭 Carteira pessoal • cargo necessário", reason)
            return await present(i, card, edit=True)
        state = await self.store.read()
        profiles = faction_profiles(state, i.user.id)
        wallets = [(slot, key, a) for slot, key, a in profiles if not a.get("carteiraFaccaoRemovidaEm")]
        if len(wallets) == 1 and not choose:
            _, key, a = wallets[0]
            return await self.faction(i, key, str(a["numero"]))
        if not wallets:
            if profiles:
                body = "A administração removeu a carteira de facção vinculada ao seu personagem."
            else:
                body = "Vincule uma conta Banrisul ao seu RG aprovado pelo comando **/banco consultar**."
            if in_roles(i, ECON_ADMIN):
                body += "\nA área administrativa fica em **/painel banco staff → Carteiras de facção**."
            card = self.card(i, "Facções RP", "🎭 Carteira pessoal indisponível", body, roles={FACTION})
        else:
            card = self.card(i, "Facções RP", "🎭 Selecione o personagem",
                             "Escolha o personagem cuja carteira deseja consultar.", roles={FACTION})
            for slot, key, a in wallets:
                label = f"Personagem {slot} • {text_value(a.get('nome') or 'Cidadão', 55)}"
                card.button(label, lambda j, k=key, n=str(a["numero"]): self.faction(j, k, n), emoji="🪪", style=PRIMARY)
        card.button("Atualizar", self.faction_characters, emoji="🔄")
        await present(i, card, edit=True)

    def check_faction_account(self, actor, state, key, number):
        self.require(actor, {FACTION})
        if owner_and_slot(key)[0] != actor.user.id:
            raise CharacterError("Esta carteira pertence a outro personagem.")
        a = personal_account(state, key, number)
        if a.get("carteiraFaccaoRemovidaEm"):
            raise CharacterError("Carteira encerrada pela administração.")
        return a

    async def faction(self, i, key, number):
        self.require(i, {FACTION})
        state = await self.store.read()
        a = self.check_faction_account(i, state, key, number)
        e = economy(state)
        owner, slot = owner_and_slot(key)
        jobs = faction_jobs(e, key, a)
        active = [r for r in jobs if r.get("status") in CONVERTING]
        fee = e["config"].get("taxaLavagem", 15)
        suspended = faction_suspended(state, key, timestamp())
        blocked = locked(a) or suspended
        progress = "Nenhuma operação em andamento."
        if active:
            row = active[-1]
            progress = (f"**{FACTION_STATUS.get(row['status'], 'Em andamento')}** • "
                        f"`{funds(row.get('creditado') or 0)}` de `{funds(row['liquido'])}` creditados.")
        card = self.card(i, "Facções RP", "🎭 Carteira de facção", (
            f"-# Gramado Brasil Roleplay • Área privada\n\n"
            f"**Personagem {slot}** • {text_value(a.get('nome') or 'Cidadão')}\n\n## Carteira RP\n"
            f"**Saldo disponível** `{funds(a.get('sujo') or 0)}`\n"
            f"**Saldo limpo disponível no Banrisul** `{funds(available(a))}`\n"
            f"**Situação** {'Suspensa no RP' if suspended else 'Bloqueada judicialmente' if locked(a) else 'Ativa'}\n\n"
            f"## Processamentos financeiros RP\n{progress}"
        ), roles={FACTION}, colour=0x0759A1, footer="Gramado Brasil Roleplay • Carteira privada")

        async def home(j):
            await self.faction(j, key, number)

        if active:
            card.button("Acompanhar operação", lambda j: self.faction_progress(j, key, number), emoji="⏳", style=PRIMARY)
        else:
            card.button("Lavagem RP", lambda j: self.faction_conversion_companies(j, key, number),
                        emoji="💸", style=SUCCESS, disabled=blocked)

        async def instructions(j):
            self.check_faction_account(j, await self.store.read(), key, number)
            help_card = self.card(j, "Facções RP", "📘 Créditos de eventos RP",
                                  f"As recompensas são registradas pela staff. A conversão usa apenas créditos internos do RP. "
                                  f"A taxa atual neste painel é {fee}%. Selecione uma empresa em que você seja titular ou membro. "
                                  "Etapas pendentes ficam retidas enquanto houver bloqueio ou suspensão.", roles={FACTION})
            help_card.button("Voltar", home, emoji="↩️")
            await present(j, help_card, edit=True)

        card.button("Histórico", lambda j: self.faction_history(j, key, number), emoji="📜")
        card.button("Instruções", instructions, emoji="ℹ️")
        card.button("Atualizar", home, emoji="🔄")
        if sum(not item.get("carteiraFaccaoRemovidaEm") for _, _, item in faction_profiles(state, owner)) > 1:
            card.button("Trocar personagem", lambda j: self.faction_characters(j, choose=True), emoji="🪪")
        await present(i, card, edit=True)

    def check_conversion_wallet(self, actor, state, key, number):
        account = self.check_faction_account(actor, state, key, number)
        if locked(account) or faction_suspended(state, key, timestamp()):
            raise CharacterError("Esta carteira está bloqueada para novas operações.")
        if any(row.get("status") in CONVERTING for row in faction_jobs(economy(state), key, account)):
            raise CharacterError("Já existe uma operação em andamento. Atualize seu painel.")
        return account

    async def faction_conversion_companies(self, i, key, number, page=0):
        state = await self.store.read()
        account = self.check_conversion_wallet(i, state, key, number)
        entries = [
            (cid, company["nome"], access.capitalize())
            for cid, company in economy(state)["empresas"].items()
            if (access := conversion_company_access(company, i.user.id))
        ]
        rows, page, last = paginate(sorted(entries, key=lambda entry: (entry[1].casefold(), entry[0])), page, 25)
        details = (f"Escolha uma empresa pelo nome. Página {page + 1}/{last + 1}." if rows
                   else "Nenhuma empresa ativa vinculada a você como titular ou membro.")
        card = self.card(i, "Facções RP", "🏢 Escolher empresa para conversão RP",
                         f"**Saldo disponível** `{funds(account.get('sujo') or 0)}`\n\n{details}", roles={FACTION})
        if rows:
            card.select(rows, lambda j, cid: self.faction_conversion_form(key, number, cid)(j),
                        placeholder="Selecione a empresa pelo nome")
        navigation(card, lambda j, p: self.faction_conversion_companies(j, key, number, p),
                   lambda j: self.faction(j, key, number), page, last)
        await present(i, card, edit=True)

    def faction_conversion_form(self, key, number, cid):
        async def prepare(i, fields):
            amount = cents(fields["valor"])
            state = await self.store.read()
            account = self.check_conversion_wallet(i, state, key, number)
            e = economy(state)
            company = e["empresas"].get(cid)
            if not conversion_company_access(company, i.user.id):
                raise CharacterError("A empresa selecionada está indisponível para conversão RP.")
            if amount > (account.get("sujo") or 0):
                raise CharacterError("Créditos de facção insuficientes.")
            fee = e["config"].get("taxaLavagem", 15)

            def create(actor, current):
                self.check_faction_account(actor, current, key, number)
                live = economy(current)
                if live["config"].get("taxaLavagem", 15) != fee:
                    raise CharacterError("A taxa da carteira mudou. Atualize o painel.")
                row = start_conversion(current, key, number, cid, amount, str(actor.user.id), timestamp())
                return ledger(live, "operacao_rp_iniciada", key, 0, conta=number, operacao=row["id"],
                              empresa=cid, nomeEmpresa=row["empresaNome"], motivo=f"Processamento RP de {funds(amount)}")

            await self.confirm(i, "Facções RP", "Confirmar conversão RP",
                               f"**Empresa** {text_value(company['nome'])}\n**Créditos** `{funds(amount)}` • **Taxa** {fee}%\n"
                               f"Crédito virtual previsto `{funds(amount * (100-fee)//100)}` em 3 etapas.",
                               create, roles={FACTION}, back=lambda j: self.faction(j, key, number))

        return self.form("Conversão de créditos RP", (("valor", "Valor em créditos RP", 25, 1),), prepare, roles={FACTION})

    async def faction_progress(self, i, key, number):
        state = await self.store.read()
        a = self.check_faction_account(i, state, key, number)
        e = economy(state)
        active = [row for row in faction_jobs(e, key, a) if row.get("status") in CONVERTING]
        row = active[-1] if active else None
        body = "Nenhum processamento ativo. Consulte o histórico para ver os lançamentos."
        if row:
            name = text_value(row.get("empresaNome") or "Organização RP", 100)
            body = (
                f"**Organização** {name}\n**Início** {display_time(row.get('inicio'))}\n"
                f"**Situação** {FACTION_STATUS.get(row['status'], 'Em andamento')}\n"
                f"**Créditos em processamento** `{funds(row['valor'])}`\n"
                f"**Crédito recebido** `{funds(row.get('creditado') or 0)}` de `{funds(row['liquido'])}`\n"
                f"**Etapas concluídas** {row.get('parcelasPagas') or 0}/{row.get('totalParcelas') or 6}"
            )
        card = self.card(i, "Facções RP", "⏳ Acompanhar operação", body, roles={FACTION})
        if row and not locked(a) and not faction_suspended(state, key, timestamp()):
            code = row["id"]

            async def cancel(j):
                def change(actor, data):
                    live = self.check_faction_account(actor, data, key, number)
                    now = timestamp()
                    if locked(live) or faction_suspended(data, key, now):
                        raise CharacterError("Esta carteira está bloqueada para operações.")
                    current_e = economy(data)
                    operation = next((r for r in faction_jobs(current_e, key, live) if r["id"] == code), None)
                    if not operation:
                        raise CharacterError("Esta operação não pertence à carteira atual.")
                    return cancel_conversion(current_e, operation, now, str(actor.user.id))

                await self.confirm(j, "Facções RP", "Cancelar processamento",
                                   "Os créditos das etapas pendentes voltam à mesma carteira.",
                                   change, roles={FACTION}, destructive=True, back=lambda actor: self.faction(actor, key, number))

            card.button("Cancelar operação", cancel, emoji="✖️", style=DANGER)
        navigation(card, lambda j, _: self.faction_progress(j, key, number), lambda j: self.faction(j, key, number))
        await present(i, card, edit=True)

    async def faction_history(self, i, key, number, page=0):
        state = await self.store.read()
        a = self.check_faction_account(i, state, key, number)
        e = economy(state)
        jobs = [
            (r.get("inicio") or 0, "Conversão de créditos RP", r["valor"], FACTION_STATUS.get(r.get("status"), "Registrada"))
            for r in faction_jobs(e, key, a)
        ]
        entries = [
            (r.get("em") or 0, FACTION_CREDITS[r["tipo"]], r["valor"], "Registrado")
            for r in bank_history(e, key) if r["tipo"] in FACTION_CREDITS
        ]
        rows, page, last = paginate(sorted([*jobs, *entries], key=lambda r: r[0], reverse=True), page, 10)
        lines = [f"**{label}** • `{funds(amount)}`\n-# {display_time(stamp)} • {status}"
                 for stamp, label, amount, status in rows]
        card = self.card(i, "Facções RP", "📜 Histórico da carteira", (
            ("\n".join(lines) or "Ainda não há operações registradas nesta carteira.") +
            f"\n-# Página {page+1}/{last+1}"
        ), roles={FACTION})
        navigation(card, lambda j, p: self.faction_history(j, key, number, p),
                   lambda j: self.faction(j, key, number), page, last)
        await present(i, card, edit=True)
