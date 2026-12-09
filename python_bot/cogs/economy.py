import io
import re
from datetime import datetime, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

import discord
from discord import app_commands
from discord.ext import commands

from ..config import GUILD_ID, STAFF_ROLES
from ..presentation import ACCENTS, display_time, embed_card
from ..runtime_logging import LOG, LoggedModal, LoggedView, log_discord_failure
from .discipline import DISCIPLINE_ROLES
from .rg import CharacterError, SLOTS, choose_slot, mention_character
from .rg_photo import eligible, owner_and_slot, slot_key, timestamp
from .whitelist import respond

ECON_ADMIN = {1531425079920037988, 1531410769223221289, 1531410607939649568}
JUDGES = {1531421996473385091, 1531421767950930041, 1531420294474891264, 1531420673233260686}
PC, PF = 1529990606506692678, 1529990770491392091
ENTREPRENEUR, FACTION = 1531416178793381929, 1531416010328899755
BANK_AUDIT = 1575286296094572544
STAFF = ECON_ADMIN | STAFF_ROLES | DISCIPLINE_ROLES
ZONE = ZoneInfo("America/Sao_Paulo")
MAX_BALANCE = 2**53 - 1
START_BALANCE = 200_000


def in_roles(interaction, roles):
    return interaction.guild_id == GUILD_ID and any(
        role.id in roles for role in getattr(interaction.user, "roles", ())
    )


def economy(state):
    out = state.setdefault("economia", {})
    for name in ("contas", "empresas", "config", "autorizacoesBancarias", "alertasFinanceiros", "casos"):
        out.setdefault(name, {})
    out.setdefault("movimentos", [])
    return out


def identifier(prefix):
    return f"{prefix}-{uuid4().hex[:10].upper()}"


def funds(value):
    whole, small = divmod(abs(value), 100)
    digits = f"{whole:,}".replace(",", ".")
    return f"{'-' if value < 0 else ''}R$ {digits},{small:02}"


def cents(value):
    value = re.sub(r"\s+", "", str(value).removeprefix("R$").strip())
    if re.fullmatch(r"[0-9]{1,3}(?:\.[0-9]{3})+(?:,[0-9]{1,2})?", value):
        value = value.replace(".", "")
    match = re.fullmatch(r"([0-9]{1,14})(?:[,.]([0-9]{1,2}))?", value)
    if not match:
        raise CharacterError("Valor inválido. Exemplo: 250,00.")
    amount = int(match[1]) * 100 + int((match[2] or "").ljust(2, "0"))
    if not 0 < amount <= MAX_BALANCE:
        raise CharacterError("Valor fora do limite.")
    return amount


def locked(account):
    return bool(account.get("judicialBlock", {}).get("active"))


def available(account):
    return 0 if locked(account) else max(0, account.get("saldo", 0) - account.get("bloqueado", 0) - account.get("reservado", 0))


def ledger(e, kind, key, amount, **extra):
    transaction = dict(id=identifier("TX"), tipo=kind, uid=key, valor=amount, em=timestamp(), **extra)
    e["movimentos"].append(transaction)
    if len(e["movimentos"]) > 20000:
        del e["movimentos"][:-20000]
    return transaction


def open_account(state, key, number):
    e = economy(state)
    if key in e["contas"]:
        return e["contas"][key]
    rg = state["rgs"].get(key)
    if not eligible(rg) or rg["numero"] != number:
        raise CharacterError("Este personagem precisa de RG aprovado.")
    recovered = e.get("creditosPendentesExclusao", {}).pop(key, {})
    initial = START_BALANCE + (recovered.get("saldo") or 0)
    if not 0 <= initial <= MAX_BALANCE:
        raise CharacterError("Saldo inicial fora do limite.")
    account = dict(uid=key, rg=number, nome=rg["nome"], agencia="0001", numero=uuid4().hex[:10].upper(),
                   pix=identifier("GRP"), saldo=initial, bloqueado=0, reservado=0,
                   sujo=recovered.get("sujo") or 0, criado=timestamp(), bonusAbertura=START_BALANCE)
    e["contas"][key] = account
    ledger(e, "saldo_inicial", key, START_BALANCE, conta=account["numero"], motivo="Crédito inicial de abertura Banrisul RP")
    return account


def account_for(e, key, expected=None):
    account = e["contas"].get(key)
    if not account or expected is not None and str(account["numero"]) != expected:
        raise CharacterError("Conta indisponível ou substituída. Abra o painel de novo.")
    return account


def perform_pix(state, key, account_number, pix, amount, interaction_id, reason, expected_target=None):
    e = economy(state)
    if any(r.get("interaction") == interaction_id and r.get("tipo") in {"pix", "pix_envio"} for r in e["movimentos"][-200:]):
        raise CharacterError("Este PIX já foi registrado.")
    sender = account_for(e, key, account_number)
    matches = [(uid, account) for uid, account in e["contas"].items() if str(account.get("pix", "")).casefold() == pix.casefold()]
    if len(matches) != 1:
        raise CharacterError("Chave PIX RP pessoal não encontrada.")
    target, receiver = matches[0]
    if expected_target is not None and (target, receiver.get("numero")) != expected_target:
        raise CharacterError("A conta de destino mudou durante a confirmação.")
    if owner_and_slot(target)[0] == owner_and_slot(key)[0]:
        raise CharacterError("O PIX entre seus próprios personagens não é permitido.")
    if locked(sender) or locked(receiver) or available(sender) < amount or receiver["saldo"] + amount > MAX_BALANCE:
        raise CharacterError("A transferência não pode ser concluída. Confira saldos e bloqueios.")
    sender["saldo"] -= amount
    receiver["saldo"] += amount
    receipt = ledger(e, "pix", key, -amount, conta=account_number, para=target, motivo=reason, interaction=interaction_id)
    ledger(e, "pix_recebido", target, amount, conta=receiver["numero"], de=key, motivo=reason, ref=receipt["id"])
    if amount >= 5_000_000:
        alert = dict(id=identifier("ALR"), uid=key, empresa=None, valor=amount,
                     evento="Transferência PIX de valor atípico", em=timestamp(),
                     origem="monitoramento_pix", transacao=receipt["id"])
        e["alertasFinanceiros"][alert["id"]] = alert
    return receipt


def bank_history(e, key):
    cutoff = e.get("v38HistoryCutoff", {}).get(key) or 0
    return [row for row in e["movimentos"] if str(row.get("uid")) == key and (row.get("em") or 0) >= cutoff]


def fines_for(state, key, number):
    return [
        row for row in state.get("policial", {}).get("registros", {}).values()
        if str(row.get("uid")) == key and row.get("rg_numero") == number
        and row.get("tipo") == "multa" and row.get("situacao") == "ativo"
    ]


def is_active_warrant(warrant):
    return bool(warrant and warrant.get("ativo") and not warrant.get("revogadoEm")
                and isinstance(warrant.get("ate"), (int, float)) and timestamp() < warrant["ate"])


def authorization_allows(interaction, warrant):
    if not is_active_warrant(warrant) or not in_roles(interaction, {PC, PF}):
        return False
    authorized = warrant.get("policialAutorizado")
    if authorized and str(authorized) != str(interaction.user.id):
        return False
    corp = warrant.get("corporacao")
    return (corp == "AMBAS" or corp == "PC" and in_roles(interaction, {PC})
            or corp == "PF" and in_roles(interaction, {PF}))


def parse_period(text):
    try:
        start, end = re.split(r"\s+(?:a|até)\s+", text.strip(), flags=re.I)
        first = datetime.strptime(start, "%d/%m/%Y").replace(tzinfo=ZONE)
        last = datetime.strptime(end, "%d/%m/%Y").replace(tzinfo=ZONE) + timedelta(days=1)
    except ValueError:
        raise CharacterError("Use um período como 01/11/2026 a 27/11/2026.") from None
    if not 0 < (last - first).days <= 366:
        raise CharacterError("O período deve ter entre 1 e 366 dias.")
    return int(first.timestamp() * 1000), int(last.timestamp() * 1000) - 1


def statement_rows(e, warrant):
    source = e["movimentos"] if warrant["tipo"] == "empresa" else bank_history(e, str(warrant["alvo"]))
    result = []
    for row in source:
        date = row.get("em") or 0
        if not warrant["inicioPeriodo"] <= date <= warrant["fimPeriodo"]:
            continue
        if warrant["tipo"] == "empresa":
            if str(row.get("empresa")) == str(warrant["alvo"]):
                result.append(row)
        elif row.get("tipo") not in {"assalto", "lavagem_reservada"} and (
            not row.get("empresa") or row.get("tipo") == "lavagem_parcela"
        ):
            result.append(row)
    return result


def statement_file(rows, filename):
    lines = [
        f"{r.get('id', '—')} | {datetime.fromtimestamp((r.get('em') or 0) / 1000, ZONE):%d/%m/%Y %H:%M} | "
        f"{r.get('tipo', '—')} | {funds(r.get('valor') or 0)} | {r.get('motivo') or '—'}"
        for r in reversed(rows)
    ]
    return discord.File(io.BytesIO("\n".join(lines).encode() or b"Nenhum registro."), filename=filename)


class OwnedView(LoggedView):
    def __init__(self, owner):
        super().__init__(timeout=420)
        self.owner = owner

    async def interaction_check(self, interaction):
        if interaction.guild_id == GUILD_ID and interaction.user.id == self.owner:
            return True
        await respond(interaction, "Este painel pertence a outro usuário.")
        return False


class Form(LoggedModal):
    def __init__(self, title, fields, callback, *, edit_source=False):
        super().__init__(title=title, timeout=300)
        self.callback = callback
        self.edit_source = edit_source
        self.fields = {}
        self.limits = {}
        for name, label, maximum, minimum in fields:
            field = discord.ui.TextInput(max_length=maximum, min_length=minimum)
            self.add_item(discord.ui.Label(text=label, component=field))
            self.fields[name] = field
            self.limits[name] = (minimum, maximum, label)

    async def on_submit(self, interaction):
        message = interaction.message
        edit_source = self.edit_source and message is not None and not message.flags.components_v2
        # A modal opened by a component otherwise defers an edit of the source message.
        await interaction.response.defer(ephemeral=True, thinking=not edit_source)
        try:
            values = {key: field.value.strip() for key, field in self.fields.items()}
            for key, (minimum, maximum, label) in self.limits.items():
                if not minimum <= len(values[key]) <= maximum:
                    raise CharacterError(f"Confira o campo {label}.")
            await self.callback(interaction, values)
        except CharacterError as error:
            await respond(interaction, str(error))


class BankView(OwnedView):
    def __init__(self, cog, owner, key, account, fines):
        super().__init__(owner)
        self.cog, self.key, self.number = cog, key, str(account["numero"])
        self.pay.disabled = locked(account) or not fines
        self.pix.disabled = locked(account)

    @discord.ui.button(label="Extrato", emoji="📜")
    async def history(self, interaction, _):
        state = economy(await self.cog.store.read())
        account_for(state, self.key, self.number)
        await interaction.response.send_message(
            embed=embed_card(section="Banrisul RP", title="Extrato da conta", protocol=self.number),
            file=statement_file(bank_history(state, self.key)[-200:], "extrato-banrisul.txt"), ephemeral=True,
        )

    @discord.ui.button(label="PIX pessoal", emoji="💸")
    async def pix(self, interaction, _):
        async def transfer(i, fields):
            amount = cents(fields["valor"])
            e = economy(await self.cog.store.read())
            account_for(e, self.key, self.number)
            matches = [(key, row) for key, row in e["contas"].items()
                       if str(row.get("pix", "")).casefold() == fields["pix"].casefold()]
            if len(matches) != 1:
                raise CharacterError("Chave PIX RP pessoal não encontrada.")
            key, recipient = matches[0]
            expected = (key, recipient["numero"])
            confirmation = OwnedView(i.user.id)
            confirm = discord.ui.Button(label="Confirmar PIX", style=discord.ButtonStyle.success)
            cancel = discord.ui.Button(label="Cancelar", style=discord.ButtonStyle.secondary)

            async def send(j):
                if confirmation.is_finished():
                    return await respond(j, "A confirmação já foi usada.")
                confirmation.stop()
                await j.response.defer()
                try:
                    receipt = await self.cog.store.update(lambda state: perform_pix(
                        state, self.key, self.number, fields["pix"], amount, str(i.id), fields["motivo"], expected,
                    ))
                except CharacterError as error:
                    return await j.edit_original_response(content=str(error), embed=None, view=None)
                await j.edit_original_response(embed=embed_card(
                    section="Banrisul RP", title="PIX realizado", protocol=receipt["id"],
                    description=f"Transferência de **{funds(amount)}** registrada.",
                ), view=None)

            async def dismiss(j):
                confirmation.stop()
                await j.response.edit_message(content="PIX cancelado.", embed=None, view=None)

            confirm.callback, cancel.callback = send, dismiss
            confirmation.add_item(confirm)
            confirmation.add_item(cancel)
            await i.edit_original_response(embed=embed_card(
                section="Banrisul RP", title="Confirme o PIX",
                description=f"**Beneficiário:** {recipient.get('nome') or mention_character(key)}\n"
                            f"**Valor:** {funds(amount)}",
            ), view=confirmation)
        await interaction.response.send_modal(Form("Transferência PIX pessoal", (
            ("pix", "Chave PIX RP", 50, 1), ("valor", "Valor em R$", 30, 1), ("motivo", "Descrição", 150, 1),
        ), transfer))

    @discord.ui.button(label="Pagar multa", emoji="🚨")
    async def pay(self, interaction, _):
        async def settle(i, fields):
            def change(state):
                e = economy(state)
                account = account_for(e, self.key, self.number)
                row = next((r for r in fines_for(state, self.key, account["rg"]) if r["id"] == fields["codigo"].upper()), None)
                if not row or not isinstance(row.get("valor_centavos"), int) or row["valor_centavos"] <= 0:
                    raise CharacterError("Multa ativa com valor válido não encontrada neste personagem.")
                if available(account) < row["valor_centavos"]:
                    raise CharacterError("Saldo insuficiente ou conta bloqueada.")
                account["saldo"] -= row["valor_centavos"]
                row.update(situacao="encerrado", pago_em=timestamp())
                return ledger(e, "multa", self.key, -row["valor_centavos"], codigo=row["id"])
            receipt = await self.cog.store.update(change)
            await i.edit_original_response(embed=embed_card(section="Banrisul RP", title="Multa paga", protocol=receipt["id"]))
        await interaction.response.send_modal(Form("Pagar multa", (("codigo", "Código da multa", 20, 3),), settle))

    @discord.ui.button(label="Ver multas", emoji="📋")
    async def list_fines(self, interaction, _):
        state = await self.cog.store.read()
        account = account_for(economy(state), self.key, self.number)
        lines = [
            f"`{row['id']}` • {funds(row.get('valor_centavos') or 0)} • {str(row.get('descricao', ''))[:100]}"
            for row in fines_for(state, self.key, account["rg"])[:20]
        ]
        await interaction.response.send_message(embed=embed_card(
            section="Banrisul RP", title="Multas pendentes", description="\n".join(lines) or "Nenhuma multa ativa.",
        ), ephemeral=True)


class Economy(commands.Cog):
    banco = app_commands.Group(name="banco", description="Banrisul RP", guild_ids=[GUILD_ID])
    empresa = app_commands.Group(name="empresa", description="Empresas RP", guild_ids=[GUILD_ID],
                                 default_permissions=discord.Permissions.none())
    faccao = app_commands.Group(name="faccao", description="Painel exclusivo de faccionados", guild_ids=[GUILD_ID],
                                default_permissions=discord.Permissions.none())
    judicial = app_commands.Group(name="judicial", description="Medidas financeiras judiciais RP", guild_ids=[GUILD_ID],
                                  default_permissions=discord.Permissions.none())

    def __init__(self, bot, store):
        self.bot, self.store = bot, store

    async def audit(self, interaction, title, detail):
        LOG.info("[AUDITORIA RP] %s | executor=%s | %s", title, interaction.user.id, detail)
        with log_discord_failure(LOG, "Auditoria financeira não publicada."):
            channel = await self.bot.fetch_channel(BANK_AUDIT)
            if channel.permissions_for(channel.guild.default_role).view_channel:
                LOG.error("Auditoria financeira não enviada: canal visível a @everyone.")
                return
            await channel.send(embed=embed_card(
                section="Administração", title=title, description=f"Responsável: <@{interaction.user.id}>\n{detail}",
            ))

    async def show_account(self, interaction, key, opening=False):
        state = await self.store.read()
        account = economy(state)["contas"].get(key)
        if not account and opening:
            rg = state["rgs"].get(key)
            if not eligible(rg):
                raise CharacterError("Este personagem precisa de RG aprovado.")
            account = await self.store.update(lambda data: open_account(data, key, rg["numero"]))
        if not account:
            raise CharacterError("Conta indisponível.")
        fines = fines_for(state, key, account["rg"])
        card = embed_card(
            section="Banrisul RP", title="🏦 Conta digital", protocol=str(account["numero"]),
            description=f"**{account.get('nome', 'Cidadão')}** • {mention_character(key)}",
            colour=ACCENTS["danger"] if locked(account) else None,
        )
        card.add_field(name="💰 Saldo disponível", value=f"**{funds(available(account))}**", inline=False)
        for label, value in (
            ("📌 Situação", "🔴 Bloqueada judicialmente" if locked(account) else "🟢 Ativa"),
            ("💵 Saldo total", funds(account.get("saldo", 0))), ("🔒 Reservas", funds(account.get("reservado", 0))),
            ("🪪 RG", f"`{account.get('rg', '—')}`"), ("🏦 Agência", f"`{account.get('agencia', '0001')}`"),
            ("🚨 Multas pendentes", str(len(fines))),
        ):
            card.add_field(name=label, value=value)
        card.add_field(name="🔑 Chave PIX RP", value=f"`{account.get('pix', '—')}`", inline=False)
        await interaction.edit_original_response(embed=card, view=BankView(self, interaction.user.id, key, account, fines))

    @banco.command(name="consultar", description="Consultar conta bancária privada")
    async def bank(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        state = await self.store.read()
        e = economy(state)
        view = OwnedView(interaction.user.id)
        card = embed_card(section="Banrisul RP", title="Escolha o personagem", description="Cada personagem possui uma conta própria.")
        for slot in (1, 2):
            key = slot_key(interaction.user.id, slot)
            rg, account = state["rgs"].get(key), e["contas"].get(key)
            card.add_field(name=f"Personagem {slot}", value=(
                f"Conta `{account['numero']}`" if account else "Disponível para abertura" if eligible(rg) else "RG pendente"
            ))
            if account or eligible(rg):
                control = discord.ui.Button(label=f"{'Acessar' if account else 'Abrir'} conta {slot}")
                async def select(i, key=key):
                    await i.response.defer()
                    try:
                        await self.show_account(i, key, opening=True)
                    except CharacterError as error:
                        await respond(i, str(error))
                control.callback = select
                view.add_item(control)
        await interaction.edit_original_response(embed=card, view=view if view.children else None)

    @empresa.command(name="banco", description="Consultar banco empresarial")
    async def companies(self, interaction: discord.Interaction):
        if not in_roles(interaction, STAFF | {ENTREPRENEUR}):
            return await respond(interaction, "Acesso exclusivo a empresários e staff.")
        e = economy(await self.store.read())
        uid = str(interaction.user.id)
        card = embed_card(section="Empresas RP", title="🏢 Central empresarial")
        entries = [
            row for row in e["empresas"].values() if not row.get("excluidoEm") and
            (str(row.get("owner")) == uid or uid in (row.get("membros") or []) or in_roles(interaction, STAFF))
        ]
        for row in entries[:20]:
            owned = str(row["owner"]) == uid
            name = f"{row.get('nome', 'Empresa')} • {row.get('id', '—')}"
            detail = f"Setor: {row.get('setor', '—')}\nBVG: {row.get('ticker') or 'Não listada'}"
            if owned:
                detail += f"\nDisponível: {funds(available(row))}\nPIX: `{row.get('pix', '—')}`"
            card.add_field(name=name[:256], value=detail[:1024], inline=False)
        if not entries:
            card.add_field(name="Conta empresarial", value="Nenhuma empresa autorizada.")
        await interaction.response.send_message(embed=card, ephemeral=True)

    @faccao.command(name="consultar", description="Consultar carteira RP")
    async def faction(self, interaction: discord.Interaction):
        if not in_roles(interaction, STAFF | {FACTION}):
            return await respond(interaction, "Acesso exclusivo a faccionados registrados e staff.")
        e = economy(await self.store.read())
        card = embed_card(section="Facções RP", title="Carteira de facção")
        uid = str(interaction.user.id)
        account = e["contas"].get(uid)
        if in_roles(interaction, {FACTION}) and account and not account.get("carteiraFaccaoRemovidaEm"):
            card.add_field(name="Créditos de facção", value=funds(account.get("sujo", 0)))
            card.add_field(name="Taxa de operação", value=f"{e['config'].get('taxaLavagem', 15)}%")
        elif in_roles(interaction, STAFF):
            card.add_field(name="Carteiras cadastradas", value=str(sum(
                bool(a.get("sujo") or a.get("carteiraFaccaoAtivadaEm")) and not a.get("carteiraFaccaoRemovidaEm")
                for a in e["contas"].values()
            )))
        else:
            card.add_field(name="Situação", value="Carteira indisponível. Confira seu cadastro bancário.")
        await interaction.response.send_message(embed=card, ephemeral=True)

    async def staff_panel(self, interaction):
        if not in_roles(interaction, ECON_ADMIN):
            return await respond(interaction, "Somente a administração financeira pode acessar.")
        e = economy(await self.store.read())
        card = embed_card(section="Banrisul RP", title="Administração bancária")
        for name, val in (("Contas", len(e["contas"])), ("Empresas", len(e["empresas"])),
                          ("Bloqueios integrais", sum(locked(a) for a in e["contas"].values())),
                          ("Movimentações", len(e["movimentos"]))):
            card.add_field(name=name, value=str(val))
        view = OwnedView(interaction.user.id)
        async def credit(i):
            if not in_roles(i, ECON_ADMIN):
                return await respond(i, "Acesso negado.")
            async def grant(j, fields):
                if not in_roles(j, ECON_ADMIN):
                    raise CharacterError("Acesso negado.")
                amount = cents(fields["valor"])
                def change(state):
                    e = economy(state)
                    found = [(key, a) for key, a in e["contas"].items() if str(a["numero"]) == fields["conta"]]
                    if len(found) != 1:
                        raise CharacterError("Número da conta não encontrado.")
                    key, a = found[0]
                    if locked(a) or a["saldo"] + amount > MAX_BALANCE:
                        raise CharacterError("Conta bloqueada ou saldo fora do limite.")
                    a["saldo"] += amount
                    return ledger(e, "credito_admin", key, amount, conta=a["numero"], admin=str(j.user.id), motivo=fields["motivo"])
                receipt = await self.store.update(change)
                await respond(j, f"Crédito registrado. Recibo `{receipt['id']}`.")
                await self.audit(j, "Crédito administrativo", receipt["id"])
            await i.response.send_modal(Form("Crédito administrativo RP", (
                ("conta", "Número da conta", 30, 1), ("valor", "Valor em R$", 25, 1), ("motivo", "Justificativa", 200, 5),
            ), grant))
        button = discord.ui.Button(label="Crédito administrativo")
        button.callback = credit
        view.add_item(button)
        await interaction.response.send_message(embed=card, view=view, ephemeral=True)

    @judicial.command(name="bloquear-conta", description="Bloquear integralmente a conta bancária")
    @app_commands.choices(personagem=SLOTS)
    async def freeze(self, interaction: discord.Interaction, pessoa: discord.User, personagem: int | None = None):
        await self.open_freeze(interaction, pessoa, personagem, True)

    @judicial.command(name="desbloquear-conta", description="Desbloquear integralmente a conta bancária")
    @app_commands.choices(personagem=SLOTS)
    async def unfreeze(self, interaction: discord.Interaction, pessoa: discord.User, personagem: int | None = None):
        await self.open_freeze(interaction, pessoa, personagem, False)

    async def open_freeze(self, interaction, person, slot, freeze):
        if not in_roles(interaction, JUDGES | ECON_ADMIN):
            return await respond(interaction, "Exclusivo do Judiciário e da administração financeira.")
        e = economy(await self.store.read())
        try:
            key = choose_slot(e["contas"], person.id, slot)
            number = str(account_for(e, key)["numero"])
        except CharacterError as error:
            return await respond(interaction, str(error))
        async def decide(i, fields):
            if not in_roles(i, JUDGES | ECON_ADMIN):
                raise CharacterError("Acesso negado.")
            def change(state):
                e = economy(state)
                a = account_for(e, key, number)
                if (freeze and locked(a)) or (not freeze and not locked(a) and not a.get("bloqueado")):
                    raise CharacterError("A conta já está no estado solicitado.")
                a["judicialBlock"] = dict(active=freeze, processo=fields["processo"], motivo=fields["motivo"],
                                           juiz=str(i.user.id), em=timestamp())
                if not freeze:
                    a["bloqueado"] = 0
                return ledger(e, ("bloqueio" if freeze else "desbloqueio") + "_judicial_integral", key, 0,
                              processo=fields["processo"], motivo=fields["motivo"], juiz=str(i.user.id), saldo=a["saldo"])
            receipt = await self.store.update(change)
            await respond(i, f"Decisão registrada. Saldo preservado. Recibo `{receipt['id']}`.")
            await self.audit(i, "Decisão judicial", f"Processo {fields['processo']} • {mention_character(key)}")
            with log_discord_failure(LOG, "Falha ao avisar o titular da conta."):
                await person.send(f"Sua conta RP foi {'bloqueada' if freeze else 'desbloqueada'}. Processo: {fields['processo']}.")
        await interaction.response.send_modal(Form("Bloqueio judicial" if freeze else "Desbloqueio judicial", (
            ("processo", "Número do processo RP", 90, 1), ("motivo", "Justificativa", 250, 5)
        ), decide))

    @judicial.command(name="processos", description="Registra mandados bancários já concedidos no RP")
    async def warrants(self, interaction: discord.Interaction):
        if not in_roles(interaction, JUDGES | ECON_ADMIN):
            return await respond(interaction, "Acesso exclusivo do Judiciário e da administração financeira.")
        e = economy(await self.store.read())
        rows = sorted(e["autorizacoesBancarias"].values(), key=lambda row: row.get("em", 0), reverse=True)
        card = embed_card(section="Judiciário", title="Autorizações bancárias", description=(
            "Registro de mandados concedidos em RP. As consultas obedecem à conta, ao período e à corporação autorizada."
        ))
        for row in rows[:12]:
            card.add_field(name=f"{row['numero']} • {row['corporacao']}"[:256], value=(
                f"{row.get('periodoTexto', '—')} • {'Vigente até ' + display_time(row.get('ate')) if is_active_warrant(row) else 'Inativo'}"
            ), inline=False)
        view = OwnedView(interaction.user.id)
        if in_roles(interaction, JUDGES):
            issue = discord.ui.Button(label="Registrar mandado")
            revoke = discord.ui.Button(label="Revogar mandado", style=discord.ButtonStyle.danger)
            issue.callback = self.warrant_form
            revoke.callback = self.revoke_form
            view.add_item(issue)
            view.add_item(revoke)
        await interaction.response.send_message(embed=card, view=view if view.children else None, ephemeral=True)

    async def warrant_form(self, interaction):
        if not in_roles(interaction, JUDGES):
            return await respond(interaction, "Somente juízes podem registrar mandados.")
        async def issue(i, fields):
            if not in_roles(i, JUDGES):
                raise CharacterError("Acesso negado.")
            spec = fields["acesso"].upper().split()
            corp, hours = spec if len(spec) == 2 else ("", "")
            if corp not in {"PC", "PF", "AMBAS"} or not hours.isascii() or not hours.isdigit() or not 1 <= int(hours) <= 720:
                raise CharacterError("Informe PC, PF ou AMBAS e a validade em horas (1 a 720).")
            first, last = parse_period(fields["periodo"])
            target = fields["alvo"].upper()
            def change(state):
                e = economy(state)
                company = e["empresas"].get(target)
                accounts = [key for key, a in e["contas"].items() if str(a["numero"]).upper() == target]
                if company and not company.get("excluidoEm") and not accounts:
                    kind, key = "empresa", target
                elif len(accounts) == 1 and not company:
                    kind, key = "pessoa", accounts[0]
                else:
                    raise CharacterError("Conta ou empresa ativa não encontrada pelo código informado.")
                if any(fields["numero"].casefold() == str(row["numero"]).casefold() for row in e["autorizacoesBancarias"].values()):
                    raise CharacterError("Mandado já registrado.")
                now = timestamp()
                row = dict(id=identifier("AUT"), numero=fields["numero"], juiz=str(i.user.id),
                           tipo=kind, alvo=key, corporacao=corp, inicioPeriodo=first, fimPeriodo=last,
                           periodoTexto=fields["periodo"], em=now, ate=now + int(hours)*3_600_000, ativo=True, motivo=fields["motivo"])
                e["autorizacoesBancarias"][row["id"]] = row
                return row
            row = await self.store.update(change)
            await respond(i, f"Mandado registrado. Protocolo `{row['id']}`.")
            await self.audit(i, "Mandado registrado", row["id"])
        await interaction.response.send_modal(Form("Registrar mandado do RP", (
            ("numero", "Número do mandado", 90, 3), ("alvo", "Número da conta ou ID da empresa", 60, 1),
            ("periodo", "Período: DD/MM/AAAA a DD/MM/AAAA", 35, 21),
            ("acesso", "Corporação e validade em horas (PC 48)", 20, 4), ("motivo", "Fundamentação RP", 300, 10),
        ), issue))

    async def revoke_form(self, interaction):
        if not in_roles(interaction, JUDGES):
            return await respond(interaction, "Somente juízes podem revogar mandados.")
        async def revoke(i, fields):
            if not in_roles(i, JUDGES):
                raise CharacterError("Acesso negado.")
            def change(state):
                rows = economy(state)["autorizacoesBancarias"]
                row = next((r for r in rows.values() if fields["codigo"].upper() in {r["id"].upper(), r["numero"].upper()}), None)
                if not is_active_warrant(row):
                    raise CharacterError("Mandado vigente não encontrado.")
                row.update(ativo=False, revogadoEm=timestamp(), revogadoPor=str(i.user.id), motivoRevogacao=fields["motivo"])
                return row["id"]
            code = await self.store.update(change)
            await respond(i, f"Mandado `{code}` revogado.")
            await self.audit(i, "Mandado revogado", code)
        await interaction.response.send_modal(Form("Revogar mandado", (
            ("codigo", "Protocolo ou número do mandado", 90, 2), ("motivo", "Justificativa", 300, 10)
        ), revoke))

    async def police_panel(self, interaction):
        if not in_roles(interaction, {PC, PF} | ECON_ADMIN):
            return await respond(interaction, "Acesso exclusivo da PC/PF e administração.")
        e = economy(await self.store.read())
        warrants = [row for row in e["autorizacoesBancarias"].values() if authorization_allows(interaction, row)]
        card = embed_card(section="Registro policial", title="Inteligência financeira",
                          description="Os extratos exigem mandado vigente para sua corporação.")
        card.add_field(name="Mandados disponíveis", value=str(len(warrants)))
        card.add_field(name="Comunicados financeiros", value=str(len(e["alertasFinanceiros"])))
        view = OwnedView(interaction.user.id)
        if warrants:
            control = discord.ui.Select(placeholder="Consultar extrato autorizado", options=[
                discord.SelectOption(label=str(row["numero"])[:100], value=row["id"]) for row in warrants[:25]
            ])
            async def report(i):
                await i.response.defer(ephemeral=True)
                current = economy(await self.store.read())
                row = current["autorizacoesBancarias"].get(control.values[0])
                if not authorization_allows(i, row):
                    return await respond(i, "Mandado expirado, revogado ou sem permissão.")
                records = statement_rows(current, row)
                await i.edit_original_response(
                    embed=embed_card(section="Registro policial", title="Extrato autorizado", protocol=row["numero"],
                                     description=f"{len(records)} movimentações no período autorizado."),
                    attachments=[statement_file(records, "extrato-judicial.txt")],
                )
                await self.audit(i, "Consulta de extrato judicial", row["id"])
            control.callback = report
            view.add_item(control)
        await interaction.response.send_message(embed=card, view=view if view.children else None, ephemeral=True)
