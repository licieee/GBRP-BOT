"""Discord integration and scheduled jobs for the economy."""

import asyncio
from urllib.parse import urlsplit

import discord
from discord.ext import tasks

from ..config import GUILD_ID
from ..runtime_logging import LOG, LoggedView, log_discord_failure
from .bank_admin import ADMIN, AdminBank
from .bank_markets import markets
from .bank_operations import pay_salary, personal_account, repair_legacy_rg_binding, salary_cycle, tick
from .bank_organizations import OrganizationBank
from .bank_personal import PersonalBank
from .bank_ui import BankCard, DANGER, NO_MENTIONS, PRIMARY, SUCCESS, navigation, notice, paginate, present, text_value
from .economy import (
    BANK_INTELLIGENCE, BANK_OPEN, BANK_QUOTES, ECON_ADMIN, ENTREPRENEUR, Form, cents, economy,
    available, company_status, find_pix, funds, in_roles, ledger, locked, perform_pix, pix_destinations,
)
from .rg import CharacterError, mention_character
from .rg_photo import owner_and_slot, timestamp

DM_REJECTIONS = {50007: "DM indisponível para o usuário", 50278: "usuário sem servidor em comum com o bot"}


def initialize(state):
    e = economy(state)
    for cid, c in e["empresas"].items():
        c.setdefault("id", cid)
        c.setdefault("numero", cid)
        c.setdefault("agencia", "0001")
    z = markets(e)
    for entry in z["renda"].values():
        a = e["contas"].get(str(entry["uid"]))
        if "conta" not in entry and a and entry["em"] >= (a.get("criado") or 0):
            entry["conta"] = str(a["numero"])
    for name, statuses in (("lavagens", {"processando", "aguardando_desbloqueio", "aguardando_empresa", "retido"}),
                           ("ordens", {"aberta"})):
        for entry in e[name].values():
            if entry.get("status") in statuses and "conta" not in entry:
                a = e["contas"].get(str(entry["uid"]))
                opened = entry.get("inicio") or entry.get("criado") or 0
                if a and opened >= (a.get("criado") or 0):
                    entry["conta"] = str(a["numero"])
                else:
                    entry.update(status="cancelado" if name == "lavagens" else "cancelada",
                                 motivoCancelamento="Vínculo bancário anterior ao cadastro da conta atual")
    e["pythonEconomiaV46"] = 1


class OpenBank(LoggedView):
    def __init__(self, hub):
        super().__init__(timeout=None)
        self.hub = hub

    @discord.ui.button(label="Abrir minha conta", emoji="💳", style=SUCCESS, custom_id="gbrp:bank:open:v1")
    async def open(self, i, _):
        if i.guild_id != GUILD_ID:
            return await notice(i, "Acesso restrito", "Abra o banco no servidor GBRP.")
        await i.response.defer(ephemeral=True, thinking=True)
        await self.hub.characters(i)


class BankHub(PersonalBank, OrganizationBank, AdminBank):
    def __init__(self, cog):
        self.cog = cog
        self.bot, self.store = cog.bot, cog.store
        self.public_lock = asyncio.Lock()
        self.quotes_pending = True

    def start(self):
        self.periodic.start()
        self.payroll.start()

    def stop(self):
        self.periodic.cancel()
        self.payroll.cancel()

    @staticmethod
    def require(i, roles):
        if i.guild_id != GUILD_ID or roles is not None and not in_roles(i, roles):
            raise CharacterError("Seu cargo atual não autoriza esta operação.")

    def card(self, i, section, title, body="", *, roles=None, **options):
        self.require(i, roles)
        return BankCard(i.user.id, section, title, body, guard=lambda j: roles is None or in_roles(j, roles), **options)

    def form(self, title, fields, prepare, *, roles=None, selects=()):
        async def open_form(i):
            self.require(i, roles)
            owner = i.user.id

            async def on_submit(j, values):
                self.require(j, roles)
                if j.user.id != owner:
                    raise CharacterError("Formulário de outro usuário.")
                await prepare(j, values)
            controls = [(key, label, create()) for key, label, create in selects]
            await i.response.send_modal(Form(title[:45], fields, on_submit, selects=controls))
        return open_form

    async def confirm(self, i, section, title, body, action, *, roles=None, back=None, destructive=False, backup=None,
                      preflight=None, after=None, personal=None):
        card = self.card(i, section, title, body + "\n\n-# Esta confirmação expira em dois minutos.", roles=roles)
        card.timeout = 120
        lock = asyncio.Lock()
        request = str(i.id)

        async def approve(j):
            self.require(j, roles)
            await j.response.defer()
            async with lock:
                if card.is_finished():
                    return await notice(j, "Confirmação encerrada", "Abra uma nova operação para continuar.")
                card.stop()
            try:
                if preflight:
                    await preflight(j)

                def commit(state):
                    if personal:
                        personal_account(state, *personal)
                    e = economy(state)
                    processed = e.setdefault("confirmacoesPython", {})
                    if request in processed:
                        raise CharacterError("Esta confirmação já foi processada.")
                    receipt = action(j, state)
                    processed[request] = receipt["id"]
                    return receipt

                receipt = await self.store.update(commit, backup=backup)
            except CharacterError as error:
                result = self.card(j, section, "Operação indisponível", str(error), roles=roles)
                if back:
                    result.button("Voltar", back, emoji="↩️")
                return await present(j, result)
            await self.receipt(j, section, receipt, back=back)
            await self.audit_receipt(j, receipt)
            if receipt.get("tipo") == "salario_semanal":
                await self.notify(owner_and_slot(str(receipt["uid"]))[0], "💵 Salário recebido", receipt)
            if after:
                await after(j, receipt)

        async def cancel(j):
            self.require(j, roles)
            async with lock:
                if card.is_finished():
                    return await notice(j, "Confirmação encerrada", "Abra uma nova operação para continuar.")
                card.stop()
            result = self.card(j, section, "Operação cancelada", roles=roles)
            if back:
                result.button("Voltar", back, emoji="↩️")
            await present(j, result, edit=True)

        card.button("Confirmar", approve, emoji="✅", style=DANGER if destructive else SUCCESS)
        card.button("Cancelar", cancel, emoji="↩️")
        await present(i, card, edit=True)

    async def receipt(self, i, section, receipt, *, back=None):
        body = f"**Valor do lançamento** `{funds(receipt.get('valor') or 0)}`"
        if receipt.get("motivo"):
            body += f"\n**Descrição** {text_value(receipt['motivo'], 150)}"
        if receipt.get("nomeEmpresa"):
            body += f"\n**Empresa** {text_value(receipt['nomeEmpresa'])}"
        elif receipt.get("empresa"):
            body += f"\n**Empresa** `{receipt['empresa']}`"
        if receipt.get("membro"):
            body += f"\n**Membro** <@{receipt['membro']}>"
        if receipt.get("evento"):
            body += f"\n**Evento RP** `{receipt['evento']}`"
        if receipt.get("operacao"):
            body += f"\n**Operação** `{receipt['operacao']}`"
        if receipt.get("solicitacao"):
            body += f"\n**Pedido** `{receipt['solicitacao']}`"
        if receipt.get("ordem"):
            body += f"\n**Ordem BVG** `{receipt['ordem']}`"
        if receipt.get("destinatarios"):
            body += f"\n\n## Destinatários\n{receipt['destinatarios']}"
        title = "✅ Comprovante PIX" if str(receipt.get("tipo")).startswith("pix") else "✅ Operação registrada"
        card = self.card(i, section, title, body, protocol=receipt["id"])
        if back:
            card.button("Voltar", back, emoji="↩️")
        await present(i, card, edit=True)

    async def notify(self, uid, title, receipt):
        with log_discord_failure(LOG, f"[ECONOMIA] Notificação Discord do recibo {receipt['id']} não entregue."):
            person = self.bot.get_user(int(uid)) or await self.bot.fetch_user(int(uid))
            body = f"**Valor** `{funds(abs(receipt['valor']))}`\n**Recibo** `{receipt['id']}`"
            try:
                await person.send(view=BankCard(None, "Banrisul RP", title, body), allowed_mentions=NO_MENTIONS)
            except discord.Forbidden as error:
                if error.code not in DM_REJECTIONS:
                    raise
                LOG.info("[ECONOMIA] DM do recibo %s indisponível | Discord %s | %s.",
                         receipt["id"], error.code, DM_REJECTIONS[error.code])

    async def audit_receipt(self, actor, receipt):
        uid = receipt.get("uid")
        detail = (f"Titular {uid} • Conta {receipt.get('conta') or receipt.get('empresa') or '—'}\n"
                  f"Valor {funds(receipt.get('valor') or 0)} • Recibo {receipt['id']}\n"
                  f"Motivo: {text_value(receipt.get('motivo') or '—', 260)}")
        if receipt.get("evento"):
            detail += f"\nEvento RP `{receipt['evento']}`"
        if receipt.get("destinatarios"):
            detail += f"\n\n## Destinatários\n{receipt['destinatarios']}"
        await self.cog.audit(actor, receipt.get("tipo", "Operação financeira").replace("_", " ").capitalize(),
                             detail)

    async def fetch_text_channel(self, channel_id, *, restricted=False):
        channel = self.bot.get_channel(int(channel_id)) or await self.bot.fetch_channel(int(channel_id))
        if not isinstance(channel, discord.TextChannel) or channel.guild.id != GUILD_ID:
            raise CharacterError("Selecione um canal de texto do servidor GBRP.")
        if restricted and channel.permissions_for(channel.guild.default_role).view_channel:
            raise CharacterError("O canal precisa estar restrito a cargos autorizados.")
        return channel

    async def member_roles(self, guild, uid, *, required=False):
        if guild is None or guild.id != GUILD_ID:
            raise CharacterError("Servidor indisponível.")
        try:
            member = await guild.fetch_member(int(uid))
        except discord.NotFound:
            if required:
                raise CharacterError("Membro não encontrado no servidor.") from None
            return set()
        if member.bot:
            if required:
                raise CharacterError("Usuário precisa ser um membro humano.")
            return set()
        return {str(role.id) for role in member.roles}

    async def account_targets(self, i, section, title, choose, *, roles, back, business=False, owner=None, page=0):
        self.require(i, roles)
        e = economy(await self.store.read())
        if business:
            entries = [(key, row) for key, row in e["empresas"].items() if company_status(row) != "encerrada"]
        else:
            entries = [(key, row) for key, row in e["contas"].items() if owner is None or owner_and_slot(key)[0] == owner]
        rows, page, last = paginate(sorted(entries, key=lambda pair: (str(pair[1]["nome"]).casefold(), pair[0])), page, 25)
        details = "Selecione a empresa pelo nome." if business else (
            f"**Membro selecionado** <@{owner}>\nEscolha a conta do personagem." if owner else
            "Selecione o perfil do Discord ou escolha a conta na lista de personagens."
        )
        card = self.card(i, section, title,
                         f"{details}\n**{len(entries)} conta(s)** • Página {page + 1}/{last + 1}", roles=roles)

        async def show(j, *, target_business=business, member=None, index=0):
            await self.account_targets(j, section, title, choose, roles=roles, back=back,
                                       business=target_business, owner=member, page=index)

        if not business:
            card.user_select(lambda j, member: show(j, member=member))
        if rows:
            choices = dict(rows)

            async def selected(j, key):
                await choose(j, key, str(choices[key].get("numero", key)), business)

            card.select([(key, row["nome"], row.get("setor") if business else f"Personagem {owner_and_slot(key)[1]}")
                         for key, row in rows], selected, placeholder="Selecione a empresa" if business else "Selecione o personagem")
        if owner is not None:
            card.button("Todas as contas", show, emoji="👥")
        card.button("Contas pessoais" if business else "Empresas", lambda j: show(j, target_business=not business),
                    emoji="👤" if business else "🏢")
        navigation(card, lambda j, p: show(j, member=owner, index=p), back, page, last)
        await present(i, card, edit=True)

    async def pix_targets(self, i, key, number, page=0, company=False, target_kind=None, *, owner=None):
        if company:
            self.require(i, ECON_ADMIN | {ENTREPRENEUR})
            e = economy(await self.store.read())
            source = self.company_permission(i, e, key, sensitive=True)
        else:
            _, e, source = await self.personal_state(i, key, number)
        if locked(source):
            raise CharacterError("Conta bloqueada judicialmente.")
        section = "Empresas RP" if company else "Banrisul RP"
        roles = ECON_ADMIN | {ENTREPRENEUR} if company else None
        back = (lambda j: self.company(j, key)) if company else (lambda j: self.personal(j, key, number))
        balance = f"**Saldo disponível:** `{funds(available(source))}`"

        def open_transfer(preset=None):
            async def prepare(j, fields):
                pix = preset or fields["chave"]
                amount, reason = cents(fields["valor"]), fields["motivo"]
                current = economy(await self.store.read())
                kind, target, row = find_pix(current, pix)
                expected = target, row.get("numero", target)
                recipient = str(row["owner"]) if kind == "empresa" else owner_and_slot(target)[0]

                def transfer(actor, state):
                    c = economy(state)
                    if company:
                        self.company_permission(actor, c, key, sensitive=True)
                    if kind == "pessoa":
                        personal_account(state, target, str(expected[1]))
                    return perform_pix(state, key, number, pix, amount, str(j.id), reason, expected, company=company)

                async def sent(actor, receipt):
                    await self.notify(recipient, "💸 PIX recebido", receipt)
                    await self.notify(actor.user.id, "💸 PIX enviado", receipt)

                beneficiary = "Empresa" if kind == "empresa" else mention_character(target)
                await self.confirm(j, section, "Confirme a transferência",
                                   f"**Beneficiário** {text_value(row['nome'])} • {beneficiary}\n"
                                   f"**Valor** `{funds(amount)}`\n**Descrição** {text_value(reason, 150)}",
                                   transfer, roles=roles, back=back, after=sent, personal=None if company else (key, number))

            fields = [("valor", "Valor em R$", 25, 1), ("motivo", "Descrição da transferência", 150, 1)]
            if preset is None:
                fields.insert(0, ("chave", "Chave PIX RP", 50, 1))
            return self.form("Transferência PIX", fields, prepare, roles=roles)

        if target_kind is None:
            card = self.card(i, section, "💸 Banrisul RP | Transferir PIX",
                             f"{balance}\nEscolha o tipo de destinatário.", roles=roles)
            card.button("Transferir para pessoa", lambda j: self.pix_targets(j, key, number, company=company, target_kind="pessoa"),
                        emoji="👤", style=PRIMARY)
            card.button("Transferir para empresa", lambda j: self.pix_targets(j, key, number, company=company, target_kind="empresa"),
                        emoji="🏢", style=PRIMARY)
            card.new_row()
            card.button("Digitar chave PIX", open_transfer(), emoji="🔑")
            card.button("Voltar", back, emoji="↩️")
        else:
            target_list = [(code, row) for kind, code, row in pix_destinations(e)
                           if kind == target_kind and code != key
                           and (kind == "empresa" or ((company or owner_and_slot(code)[0] != i.user.id)
                                                       and (owner is None or owner_and_slot(code)[0] == owner)))]
            target_list.sort(key=lambda pair: (str(pair[1]["nome"]).casefold(), pair[0]))
            rows, page, last = paginate(target_list, page, 25)
            business = target_kind == "empresa"
            title = "🏢 PIX para empresas" if business else "💸 BANRISUL RP | Transferir PIX"
            body = (f"{balance}\n\n**{len(target_list)} destinatário(s)** • Página {page + 1}/{last + 1}\n"
                    "Escolha o titular da conta abaixo. Depois, informe o valor e confirme a transferência.")
            if not rows:
                body = balance + "\nNenhuma conta disponível para receber PIX."
            if owner is not None:
                body += f"\n**Membro selecionado** <@{owner}>"
            card = self.card(i, section, title, body, roles=roles)
            choices = dict(rows)

            async def choose(j, code):
                await open_transfer(choices[code]["pix"])(j)

            if not business:
                card.user_select(lambda j, member: self.pix_targets(j, key, number, company=company,
                                                                    target_kind="pessoa", owner=member))
            if rows:
                card.select([(code, row["nome"], row.get("setor") if business else f"Conta {row['numero']}")
                             for code, row in rows], choose,
                            placeholder="Selecione a empresa" if business else "Selecione o destinatário")
            card.button("Digitar chave PIX", open_transfer(), emoji="🔑")
            navigation(card, lambda j, p: self.pix_targets(j, key, number, p, company, target_kind, owner=owner),
                       lambda j: self.pix_targets(j, key, number, company=company), page, last)
        await present(i, card, edit=True)

    def public_view(self):
        return OpenBank(self)

    def public_card(self):
        card = BankCard(None, "Banrisul RP", "🏦 Abra sua conta Banrisul RP",
                        "## Conta digital do Gramado Brasil Roleplay\n"
                        "Abra uma conta para cada RG aprovado e receba `R$ 2.000,00` de crédito inicial.\n"
                        "Acesse PIX, extrato, multas, folha salarial e investimentos pela sua conta privada.")
        card.timeout = None
        button = card.button("Abrir minha conta", self.public_view().open.callback, emoji="💳", style=SUCCESS)
        button.custom_id = "gbrp:bank:open:v1"
        return card

    async def publish_bank(self, i):
        self.require(i, ECON_ADMIN)
        await i.response.defer(thinking=True, ephemeral=True)
        async with self.public_lock:
            await self.upsert_bank()
        await notice(i, "✅ Banco publicado", "O painel de abertura está disponível no canal configurado.")

    async def upsert_bank(self, *, existing_only=False):
        e = economy(await self.store.read())
        cfg = e["config"]
        cid = cfg.get("canalAbertura") or BANK_OPEN
        if existing_only and (not e.get("registroMsg") or cfg.get("aberturaPython") == str(e["registroMsg"])):
            return
        channel = await self.fetch_text_channel(cid)
        view = self.public_card()
        message = None
        if e.get("registroMsg"):
            try:
                message = await channel.fetch_message(int(e["registroMsg"]))
                if not message.flags.components_v2:
                    await message.edit(content=None, embeds=[], view=view, allowed_mentions=NO_MENTIONS)
                else:
                    await message.edit(view=view, allowed_mentions=NO_MENTIONS)
            except discord.NotFound:
                message = None
        if message is None:
            message = await channel.send(view=view, allowed_mentions=NO_MENTIONS)

        def persist(state):
            e = economy(state)
            e["registroMsg"] = str(message.id)
            e["config"]["aberturaPython"] = str(message.id)

        await self.store.update(persist)

    async def bank_notices(self, i, page=0):
        self.require(i, ECON_ADMIN)
        e = economy(await self.store.read())
        rows, page, last = paginate(list(reversed(list(e.get("comunicadosBanco", {}).values()))), page, 8)
        lines = [f"**{text_value(row['titulo'])}** • `{row['id']}` • {'Arquivado' if row.get('arquivado') else 'Publicado'}" for row in rows]
        card = self.card(i, ADMIN, "📢 Comunicados do banco", "\n".join(lines) or "Nenhum comunicado bancário publicado.", roles=ECON_ADMIN)

        async def publish(actor, fields):
            cfg = economy(await self.store.read())["config"]
            channel = await self.fetch_text_channel(cfg.get("canalAbertura") or BANK_OPEN)
            if not channel.permissions_for(actor.user).send_messages:
                raise CharacterError("Seu cargo não pode publicar neste canal.")
            image = fields["banner"] if fields["banner"] != "-" else None
            if image:
                try:
                    url = urlsplit(image)
                except ValueError:
                    raise CharacterError("O banner precisa ser um endereço HTTPS de imagem.") from None
                if url.scheme != "https" or not url.hostname or any(c.isspace() for c in image):
                    raise CharacterError("O banner precisa ser um endereço HTTPS de imagem.")
            view = BankCard(None, "Banrisul RP", text_value(fields["titulo"]), fields["conteudo"], image=image)
            message = await channel.send(view=view, allowed_mentions=NO_MENTIONS)

            def save(state):
                from .economy import identifier

                e = economy(state)
                code = identifier("COM")
                e.setdefault("comunicadosBanco", {})[code] = dict(
                    id=code, titulo=fields["titulo"], conteudo=fields["conteudo"], canal=str(channel.id),
                    mensagem=str(message.id), em=timestamp(), autor=str(actor.user.id), banner=image,
                )
                return ledger(e, "comunicado_banco_publicado", str(actor.user.id), 0, comunicado=code)

            try:
                receipt = await self.store.update(save)
            except Exception:
                with log_discord_failure(LOG, "[ECONOMIA] Publicação órfã de comunicado bancário."):
                    await message.delete()
                raise
            await self.receipt(actor, ADMIN, receipt, back=self.bank_notices)
            await self.audit_receipt(actor, receipt)

        async def archive(j, code):
            old = next(row for row in rows if row["id"] == code)

            async def submit(actor, fields):
                channel = await self.fetch_text_channel(old["canal"])
                if not channel.permissions_for(actor.user).send_messages:
                    raise CharacterError("Seu cargo não pode editar neste canal.")
                message = await channel.fetch_message(int(old["mensagem"]))
                is_archive = fields["acao"].casefold() == "arquivar"
                if not is_archive and fields["acao"].casefold() != "editar":
                    raise CharacterError("Digite editar ou arquivar.")
                content = "Comunicado arquivado." if is_archive else fields["conteudo"]
                view = BankCard(None, "Banrisul RP", text_value(old["titulo"]), content, image=None if is_archive else old.get("banner"))
                await message.edit(view=view, allowed_mentions=NO_MENTIONS)

                def save(state):
                    e = economy(state)
                    row = e["comunicadosBanco"][code]
                    row.update(conteudo=fields["conteudo"] if not is_archive else row["conteudo"],
                               arquivado=is_archive, editado=timestamp(), editor=str(actor.user.id))
                    return ledger(e, "comunicado_banco_" + fields["acao"].casefold(), str(actor.user.id), 0, comunicado=code)

                receipt = await self.store.update(save)
                await self.receipt(actor, ADMIN, receipt, back=self.bank_notices)
                await self.audit_receipt(actor, receipt)
            await self.form("Atualizar comunicado", (
                ("acao", "Editar ou arquivar", 8, 6), ("conteudo", "Novo conteúdo (ou - para arquivar)", 1800, 1)
            ), submit, roles=ECON_ADMIN)(j)

        card.button("Publicar comunicado", self.form("Comunicado do Banrisul RP", (
            ("titulo", "Título do comunicado", 80, 3), ("conteudo", "Mensagem para o canal do banco", 1800, 10),
            ("banner", "Link HTTPS do banner ou -", 500, 1),
        ), publish, roles=ECON_ADMIN), emoji="📢", style=SUCCESS)
        if rows:
            card.select([(row["id"], row["titulo"], None) for row in rows], archive, placeholder="Editar ou arquivar comunicado")
        navigation(card, self.bank_notices, self.staff, page, last)
        await present(i, card, edit=True)

    async def staff_casino(self, i, page=0):
        from .casino import GAMES, casino_state

        cfg = casino_state(await self.store.read())
        lines = [f"{label} • {'Ativo' if cfg['jogos'].get(game, True) else 'Desativado'}" for game, label in GAMES.items()]
        card = self.card(i, "Cassino RP", "🎰 Administração do Royal Casino",
                         f"**Situação:** {'Aberto' if cfg['aberto'] else 'Fechado'}\n" + "\n".join(lines), roles=ECON_ADMIN)

        async def change(j, target):
            def update(actor, state):
                cfg = casino_state(state)
                if target == "cassino":
                    cfg["aberto"] = not cfg["aberto"]
                else:
                    cfg["jogos"][target] = not cfg["jogos"].get(target, True)
                return ledger(economy(state), "cassino_configurado", str(actor.user.id), 0, motivo=target)
            await self.confirm(j, "Cassino RP", "Alterar disponibilidade", f"Controle: `{target}`",
                               update, roles=ECON_ADMIN, back=self.staff_casino)

        card.button("Fechar cassino" if cfg["aberto"] else "Abrir cassino", lambda j: change(j, "cassino"),
                    style=DANGER if cfg["aberto"] else SUCCESS, emoji="🎰")
        card.select([(game, name, None) for game, name in GAMES.items()], change, placeholder="Ativar ou desativar jogo")
        navigation(card, self.staff_casino, self.staff)
        await present(i, card, edit=True)

    async def publish_quotes(self):
        e = economy(await self.store.read())
        cfg = e["config"]
        channel = await self.fetch_text_channel(cfg.get("canalBolsa") or BANK_QUOTES)
        assets = sorted(e["ativos"].items())
        rows = [f"**{t}** • `{funds(a['preco'])}` • "
                f"{'Suspenso' if a.get('suspenso') else funds(a['preco']-(a.get('precoAnterior') or a['preco']))}"
                for t, a in assets[:18]]
        card = BankCard(None, "BVG", "📈 Cotações da Bolsa de Gramado",
                        ("\n".join(rows) or "Nenhum ativo listado.") + f"\n-# Até 18 de {len(assets)} ativos • Mercado completo no banco",
                        colour=0x12537C)
        msg = None
        if e.get("quoteMsg"):
            try:
                msg = await channel.fetch_message(int(e["quoteMsg"]))
                if not msg.flags.components_v2:
                    await msg.edit(content=None, embeds=[], view=card, allowed_mentions=NO_MENTIONS)
                else:
                    await msg.edit(view=card, allowed_mentions=NO_MENTIONS)
            except discord.NotFound:
                msg = None
        if msg is None:
            msg = await channel.send(view=card, allowed_mentions=NO_MENTIONS)
            await self.store.update(lambda state: economy(state).update(quoteMsg=str(msg.id)))

    async def publish_intelligence(self):
        e = economy(await self.store.read())
        events = [r for r in e["eventosRp"].values() if r.get("avisarInteligencia") and not r.get("avisoEm")][:6]
        alerts = [r for r in e["alertasFinanceiros"].values() if r.get("avisarInteligencia") and not r.get("avisoEm")][:6]
        if not (events or alerts):
            return
        cid = e["config"].get("canalInteligencia") or BANK_INTELLIGENCE
        channel = await self.fetch_text_channel(cid, restricted=True)
        for kind, rows in (("eventosRp", events), ("alertasFinanceiros", alerts)):
            for row in rows:
                view = BankCard(None, "Registro policial", "📋 Evento para revisão",
                                f"`{row['id']}` • {text_value(row.get('tipo') or row.get('evento'), 130)}\n"
                                "-# Registro de RP para triagem. Extratos exigem autorização judicial.")
                await channel.send(view=view, allowed_mentions=NO_MENTIONS)

                def record(state):
                    economy(state)[kind][row["id"]]["avisoEm"] = timestamp()
                await self.store.update(record)

    @tasks.loop(seconds=60)
    async def periodic(self):
        try:
            def process(state):
                if not state.get("economia", {}).get("pythonEconomiaV46"):
                    return False, []
                return tick(state, timestamp())

            state = await self.store.read()
            if not state.get("economia", {}).get("pythonEconomiaV46"):
                await self.store.update(initialize, backup="migração economia V46")
                LOG.info("[ECONOMIA] Registros V46 preservados e migração concluída.")
            updated, receipts = await self.store.update(process)
            for receipt in receipts:
                LOG.info("[ECONOMIA] %s • recibo %s", receipt["tipo"], receipt["id"])
                if receipt["tipo"] in {"aplicacao_resgate", "dividendo"}:
                    await self.cog.audit_event("sistema", receipt["tipo"],
                                               f"Conta {receipt.get('conta')} • Valor {funds(receipt['valor'])} • Recibo {receipt['id']}")
                    await self.notify(owner_and_slot(str(receipt["uid"]))[0], "💳 Crédito automático", receipt)
            self.quotes_pending |= updated
            if self.quotes_pending:
                await self.publish_quotes()
                self.quotes_pending = False
            await self.publish_intelligence()
        except Exception:
            LOG.exception("[ECONOMIA] Falha no processamento periódico. O próximo ciclo fará uma nova tentativa.")

    @periodic.before_loop
    async def prepare_periodic(self):
        await self.bot.wait_until_ready()
        for attempt in range(3):
            try:
                state = await self.store.read()
                if not state.get("economia", {}).get("pythonEconomiaV46"):
                    await self.store.update(initialize, backup="migração economia V46")
                    LOG.info("[ECONOMIA] Registros V46 preservados e migração concluída.")
                if await repair_legacy_rg_binding(self.store, state):
                    LOG.info("[ECONOMIA] Vínculo de RG corrigido em uma conta legada.")
                await self.upsert_bank(existing_only=True)
                return
            except Exception:
                LOG.exception("[ECONOMIA] Falha ao preparar a economia, tentativa %s.", attempt + 1)
                if attempt < 2:
                    await asyncio.sleep(10)

    @tasks.loop(seconds=60)
    async def payroll(self):
        try:
            await self.process_payroll()
        except Exception:
            LOG.exception("[ECONOMIA] Falha na folha. O próximo ciclo fará uma nova tentativa.")

    async def process_payroll(self):
        guild = self.bot.get_guild(GUILD_ID)
        if guild is None:
            return
        e = economy(await self.store.read())
        cfg = markets(e)["salarios"]
        now = timestamp()
        if not cfg["ativo"] or not cfg["cargos"] or now < (cfg["inicio"] or 0):
            return
        cycle = salary_cycle(cfg, now)
        candidates = [key for key, a in e["contas"].items() if owner_and_slot(key)[1] == 1
                      and not a.get("judicialBlock", {}).get("active") and cfg["registros"].get(key, {}).get("ciclo") != cycle
                      and now - cfg["tentativas"].get(key, {}).get("em", 0) >= 300_000]
        candidates.sort(key=lambda key: cfg["tentativas"].get(key, {}).get("em", 0))
        for uid in candidates[:10]:
            try:
                roles = await self.member_roles(guild, uid)

                def update(state):
                    now = timestamp()
                    cfg = markets(economy(state))["salarios"]
                    receipt = pay_salary(state, uid, roles, now)
                    cfg["tentativas"][uid] = dict(ciclo=salary_cycle(cfg, now), em=now)
                    return receipt

                receipt = await self.store.update(update)
                if receipt:
                    LOG.info("[ECONOMIA] Salário semanal • titular %s • recibo %s", uid, receipt["id"])
                    await self.cog.audit_event("sistema", "Salário semanal",
                                               f"Titular {uid} • Conta {receipt['conta']} • {funds(receipt['valor'])} • {receipt['id']}")
                    await self.notify(uid, "💵 Salário semanal recebido", receipt)
            except (CharacterError, discord.HTTPException):
                LOG.exception("[ECONOMIA] Folha do membro %s indisponível.", uid)

    @payroll.before_loop
    async def wait_for_payroll(self):
        await self.bot.wait_until_ready()
