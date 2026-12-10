import gzip
import io
import re
from datetime import datetime, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

import discord
from discord import app_commands
from discord.ext import commands

from ..config import GUILD_ID
from ..presentation import display_time
from ..runtime_logging import LOG, LoggedModal, LoggedView
from .rg import CharacterError, SLOTS, choose_slot
from .rg_photo import eligible, owner_and_slot, timestamp
from .whitelist import respond

ECON_ADMIN = {1531425079920037988, 1531410769223221289, 1531410607939649568}
JUDGES = {1531421996473385091, 1531421767950930041, 1531420294474891264, 1531420673233260686}
PC, PF = 1529990606506692678, 1529990770491392091
POLICE_FINANCE_ROLES = {PC, PF} | ECON_ADMIN
ENTREPRENEUR, FACTION = 1531416178793381929, 1531416010328899755
BANK_OPEN = 1575286184886804771
BANK_INTELLIGENCE = 1575286242902548622
BANK_AUDIT = 1575286296094572544
BANK_QUOTES = 1575286341850234880
ZONE = ZoneInfo("America/Sao_Paulo")
MAX_BALANCE = 2**53 - 1
START_BALANCE = 200_000


def in_roles(interaction, roles):
    return interaction.guild_id == GUILD_ID and any(
        role.id in roles for role in getattr(interaction.user, "roles", ())
    )


def economy(state):
    out = state.setdefault("economia", {})
    for name in (
        "contas", "empresas", "config", "autorizacoesBancarias", "alertasFinanceiros", "casos",
        "ativos", "ativosEncerrados", "ordens", "pendencias", "contasEncerradas", "lavagens", "eventosRp",
    ):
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
    return bool((account.get("judicialBlock") or {}).get("active"))


def available(account):
    return 0 if locked(account) else max(0, account.get("saldo", 0) - account.get("bloqueado", 0) - account.get("reservado", 0))


def ledger(e, kind, key, amount, **extra):
    transaction = dict(id=identifier("TX"), tipo=kind, uid=key, valor=amount, em=timestamp(), **extra)
    e["movimentos"].append(transaction)
    return transaction


def open_account(state, key, number):
    e = economy(state)
    rg = state["rgs"].get(key)
    if not eligible(rg) or str(rg["numero"]) != str(number):
        raise CharacterError("Este personagem precisa de RG aprovado.")
    if key in e["contas"]:
        current = e["contas"][key]
        if str(current["rg"]) != str(number):
            raise CharacterError("Existe uma conta vinculada a outro RG neste personagem. Procure a administração.")
        return current
    recovered = e.get("creditosPendentesExclusao", {}).pop(key, {})
    initial = START_BALANCE + (recovered.get("saldo") or 0)
    if not 0 <= initial <= MAX_BALANCE:
        raise CharacterError("Saldo inicial fora do limite.")
    existing = [*e["contas"].values(), *e["contasEncerradas"].values(), *e["empresas"].values()]
    seen_numbers = {str(row.get("numero")) for row in existing}
    seen_pix = {str(row.get("pix")).upper() for row in existing}
    code, pix = uuid4().hex[:10].upper(), identifier("GRP")
    while code in seen_numbers or pix in seen_pix:
        code, pix = uuid4().hex[:10].upper(), identifier("GRP")
    if key in e["contasEncerradas"]:
        e.setdefault("v38HistoryCutoff", {})[key] = timestamp()
    account = dict(uid=key, rg=number, nome=rg.get("nome_completo") or rg.get("nome") or "Cidadão", agencia="0001", numero=code,
                   pix=pix, saldo=initial, bloqueado=0, reservado=0,
                   sujo=recovered.get("sujo") or 0, criado=timestamp(), bonusAbertura=START_BALANCE)
    e["contas"][key] = account
    ledger(e, "saldo_inicial", key, START_BALANCE, conta=account["numero"], motivo="Crédito inicial de abertura Banrisul RP")
    return account


def account_for(e, key, expected=None):
    account = e["contas"].get(key)
    if not account or expected is not None and str(account["numero"]) != expected:
        raise CharacterError("Conta indisponível ou substituída. Abra o painel de novo.")
    return account


def company_status(company):
    if not company or company.get("excluidoEm"):
        return "encerrada"
    if locked(company) or company.get("statusRp") == "interditada":
        return "interditada"
    if company.get("statusRp") == "suspensa":
        return "suspensa"
    if company.get("dividaManutencao", 0):
        return "manutenção pendente"
    return "ativa"


def pix_destinations(e):
    yield from (("pessoa", key, row) for key, row in e["contas"].items() if row.get("pix"))
    yield from (("empresa", key, row) for key, row in e["empresas"].items()
                if company_status(row) in {"ativa", "manutenção pendente"} and row.get("pix"))


def find_pix(e, pix):
    matches = [ref for ref in pix_destinations(e) if str(ref[2]["pix"]).casefold() == pix.casefold()]
    if len(matches) != 1:
        raise CharacterError("Chave PIX RP não encontrada ou indisponível.")
    return matches[0]


def debit(account, amount):
    if not isinstance(amount, int) or not 0 < amount <= available(account):
        raise CharacterError("Saldo insuficiente, valor inválido ou conta bloqueada.")
    account["saldo"] -= amount


def credit(account, amount):
    if locked(account) or not isinstance(amount, int) or not 0 <= amount <= MAX_BALANCE - account["saldo"]:
        raise CharacterError("Conta bloqueada ou limite de saldo atingido.")
    account["saldo"] += amount


def perform_pix(state, key, account_number, pix, amount, interaction_id, reason,
                expected_target=None, *, company=False):
    e = economy(state)
    if any(str(r.get("interaction")) == interaction_id and r.get("tipo") in {"pix", "pix_envio", "pix_empresa"}
           for r in e["movimentos"]):
        raise CharacterError("Este PIX já foi registrado.")
    if company:
        sender = e["empresas"].get(key)
        if company_status(sender) != "ativa" or str(sender.get("numero", key)) != account_number:
            raise CharacterError("Conta empresarial indisponível.")
    else:
        sender = account_for(e, key, account_number)
    kind, target, receiver = find_pix(e, pix)
    number = receiver.get("numero", target)
    if expected_target is not None and (target, str(number)) != (expected_target[0], str(expected_target[1])):
        raise CharacterError("A conta de destino mudou durante a confirmação.")
    if not company and kind == "pessoa" and owner_and_slot(target)[0] == owner_and_slot(key)[0]:
        raise CharacterError("O PIX entre seus próprios personagens não é permitido.")
    if company and key == target:
        raise CharacterError("A conta de origem e destino são iguais.")
    if not isinstance(amount, int) or not 0 < amount <= available(sender):
        raise CharacterError("Saldo insuficiente ou conta bloqueada.")
    credit(receiver, amount)
    debit(sender, amount)
    outgoing = {"empresa": key} if company else {"conta": account_number}
    incoming = {"empresa": target} if kind == "empresa" else {"conta": number}
    receipt = ledger(e, "pix_empresa" if company else "pix", str(sender["owner"]) if company else key, -amount,
                     **outgoing, para=target, motivo=reason, interaction=interaction_id)
    ledger(e, "pix_empresa_recebido" if kind == "empresa" else "pix_recebido",
           str(receiver["owner"]) if kind == "empresa" else target, amount, **incoming, de=key,
           motivo=reason, ref=receipt["id"])
    if amount >= 5_000_000:
        alert = dict(id=identifier("ALR"), uid=receipt["uid"], empresa=key if company else None, valor=amount,
                     evento="Transferência PIX de valor atípico", em=timestamp(),
                     origem="monitoramento_pix", transacao=receipt["id"], avisarInteligencia=True)
        e["alertasFinanceiros"][alert["id"]] = alert
    return receipt


def bank_history(e, key):
    current = e["contas"].get(key, {})
    cutoff = e.get("v38HistoryCutoff", {}).get(key) or 0
    return [row for row in e["movimentos"] if str(row.get("uid")) == key and (row.get("em") or 0) >= cutoff
            and not (row.get("conta") and current and str(row["conta"]) != str(current["numero"]))]


def fines_for(state, key, number):
    return [
        row for row in state.get("policial", {}).get("registros", {}).values()
        if str(row.get("uid")) == key and str(row.get("rg_numero")) == str(number)
        and row.get("tipo") == "multa" and row.get("situacao") == "ativo" and not (row.get("pago_em") or row.get("recibo"))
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
        if warrant.get("conta") and row.get("conta") and str(row["conta"]) != str(warrant["conta"]):
            continue
        if warrant["tipo"] == "empresa":
            if str(row.get("empresa")) == str(warrant["alvo"]):
                result.append(row)
        elif row.get("moeda") != "suja" and row.get("tipo") not in {"assalto", "lavagem_reservada", "evento_faccao"} and (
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
    payload = "\n".join(lines).encode() or b"Nenhum registro."
    if len(payload) > 7_500_000:
        payload = gzip.compress(payload)
        filename += ".gz"
    return discord.File(io.BytesIO(payload), filename=filename)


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
    def __init__(self, title, fields, callback, *, edit_source=False, selects=()):
        super().__init__(title=title, timeout=300)
        self.callback = callback
        self.edit_source = edit_source
        self.fields = {}
        self.limits = {}
        self.selects = selects
        for _, label, select in self.selects:
            self.add_item(discord.ui.Label(text=label, component=select))
        for name, label, maximum, minimum in fields:
            field = discord.ui.TextInput(max_length=maximum, min_length=minimum,
                                         style=discord.TextStyle.paragraph if maximum > 160 else discord.TextStyle.short)
            self.add_item(discord.ui.Label(text=label[:45], component=field))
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
            for key, label, select in self.selects:
                if len(select.values) != 1:
                    raise CharacterError(f"Confira a seleção em {label}.")
                selected = select.values[0]
                if isinstance(select, (discord.ui.UserSelect, discord.ui.RoleSelect)) and not hasattr(selected, "id"):
                    raise CharacterError(f"A seleção em {label} está indisponível. Abra o formulário novamente.")
                values[key] = selected
            await self.callback(interaction, values)
        except CharacterError as error:
            await respond(interaction, str(error))


class Economy(commands.Cog):
    banco = app_commands.Group(name="banco", description="Banrisul RP", guild_ids=[GUILD_ID])
    empresa = app_commands.Group(name="empresa", description="Empresas RP", guild_ids=[GUILD_ID])
    faccao = app_commands.Group(name="faccao", description="Painel exclusivo de faccionados", guild_ids=[GUILD_ID])
    judicial = app_commands.Group(name="judicial", description="Medidas financeiras judiciais RP", guild_ids=[GUILD_ID])

    def __init__(self, bot, store):
        self.bot, self.store = bot, store

    async def audit(self, interaction, title, detail):
        await self.audit_event(interaction.user.id, title, detail)

    async def audit_event(self, actor, title, detail):
        from .bank_ui import BankCard, NO_MENTIONS, text_value

        LOG.info("[AUDITORIA RP] %s | executor=%s", title, actor)
        try:
            e = economy(await self.store.read())
            channel = await self.hub.fetch_text_channel(e["config"].get("canalAuditoria") or BANK_AUDIT, restricted=True)
            view = BankCard(None, "Administração bancária", title, f"**Responsável** `{actor}`\n{detail[:2800]}")
            await channel.send(view=view, allowed_mentions=NO_MENTIONS)
        except (discord.HTTPException, CharacterError):
            LOG.exception("[ECONOMIA] Auditoria Discord indisponível para %s.", text_value(title))

    async def cog_load(self):
        from .bank_hub import BankHub

        self.hub = BankHub(self)
        self.bot.add_view(self.hub.public_view())
        self.hub.start()

    def cog_unload(self):
        self.hub.stop()

    @banco.command(name="consultar", description="Consultar conta bancária privada")
    async def bank(self, interaction: discord.Interaction):
        await self.hub.characters(interaction)

    @empresa.command(name="banco", description="Consultar banco empresarial")
    async def companies(self, interaction: discord.Interaction):
        await self.hub.companies(interaction)

    @faccao.command(name="consultar", description="Consultar carteira RP")
    async def faction(self, interaction: discord.Interaction):
        await self.hub.faction_characters(interaction)

    async def staff_panel(self, interaction):
        await self.hub.staff(interaction)

    @judicial.command(name="bloquear-conta", description="Bloquear integralmente a conta bancária")
    @app_commands.choices(personagem=SLOTS)
    async def freeze(self, interaction: discord.Interaction, pessoa: discord.User | None = None,
                     personagem: int | None = None, empresa: str | None = None):
        await self.open_freeze(interaction, pessoa, personagem, True, empresa)

    @judicial.command(name="desbloquear-conta", description="Desbloquear integralmente a conta bancária")
    @app_commands.choices(personagem=SLOTS)
    async def unfreeze(self, interaction: discord.Interaction, pessoa: discord.User | None = None,
                       personagem: int | None = None, empresa: str | None = None):
        await self.open_freeze(interaction, pessoa, personagem, False, empresa)

    async def open_freeze(self, interaction, person, slot, freeze, company_id=None):
        from .bank_operations import company_for
        from .bank_ui import notice, text_value

        roles = JUDGES | ECON_ADMIN
        if not in_roles(interaction, roles):
            return await notice(interaction, "Acesso restrito", "Medida exclusiva do Judiciário e da administração financeira.")
        if bool(person) == bool(company_id) or company_id and slot is not None:
            return await notice(interaction, "Informe o alvo", "Escolha uma pessoa e seu personagem, ou informe o ID de uma empresa.")
        e = economy(await self.store.read())
        try:
            key = company_id.strip().upper() if company_id else choose_slot(e["contas"], person.id, slot)
            row = company_for(e, key) if company_id else account_for(e, key)
            number = str(row.get("numero", key))
        except CharacterError as error:
            return await notice(interaction, "Conta indisponível", str(error))
        title = "Bloqueio judicial" if freeze else "Desbloqueio judicial"

        async def decide(i, fields):
            async def inform(actor, receipt):
                owner = row["owner"] if company_id else person.id
                await self.hub.notify(owner, f"⚖️ {title} • {text_value(fields['processo'], 60)}", receipt)

            def change(actor, state):
                e = economy(state)
                a = company_for(e, key) if company_id else account_for(e, key, number)
                if (freeze and locked(a)) or (not freeze and not locked(a) and not a.get("bloqueado")):
                    raise CharacterError("A conta já está no estado solicitado.")
                a["judicialBlock"] = dict(active=freeze, processo=fields["processo"], motivo=fields["motivo"],
                                          juiz=str(actor.user.id), em=timestamp())
                if not freeze:
                    a["bloqueado"] = 0
                uid = str(a["owner"]) if company_id else key
                reference = {"empresa": key} if company_id else {"conta": number}
                tx = ledger(e, ("bloqueio" if freeze else "desbloqueio") + "_judicial_integral", uid, 0,
                            processo=fields["processo"], motivo=fields["motivo"], juiz=str(actor.user.id),
                            saldo=a["saldo"], **reference)
                e["casos"][tx["id"]] = dict(id=tx["id"], uid=uid, evento=tx["tipo"], processo=fields["processo"],
                    motivo=fields["motivo"], responsavel=str(actor.user.id), quando=tx["em"], **reference)
                return tx
            await self.hub.confirm(i, "Judiciário", title,
                                   f"**{text_value(row['nome'])}** • `{number}` • Processo `{text_value(fields['processo'])}`\n"
                                   f"**Motivo:** {text_value(fields['motivo'], 250)}", change,
                                   roles=roles, destructive=freeze, after=inform)
        await self.hub.form(title, (("processo", "Número do processo RP", 90, 1),
                                   ("motivo", "Justificativa", 250, 5)), decide, roles=roles)(interaction)

    @judicial.command(name="processos", description="Registra mandados bancários já concedidos no RP")
    async def warrants(self, interaction: discord.Interaction):
        await self.warrants_panel(interaction)

    async def warrants_panel(self, interaction, page=0):
        from .bank_ui import DANGER, SUCCESS, navigation, notice, paginate, present, text_value

        roles = JUDGES | ECON_ADMIN
        if not in_roles(interaction, roles):
            return await notice(interaction, "Acesso restrito", "Painel exclusivo da administração financeira e do Judiciário.")
        e = economy(await self.store.read())
        warrants = sorted(e["autorizacoesBancarias"].values(), key=lambda row: row.get("em") or 0, reverse=True)
        rows, page, last = paginate(warrants, page)
        lines = []
        for row in rows:
            status = f"Vigente até {display_time(row['ate'])}" if is_active_warrant(row) else "Inativo"
            lines.append(f"**{text_value(row.get('numero', '—'))}** • {text_value(row.get('corporacao', '—'))} • {status}\n"
                         f"-# {text_value(row.get('periodoTexto', '—'))}")
        card = self.hub.card(interaction, "Judiciário", "⚖️ Judiciário RP | Autorizações bancárias", (
            "Registre aqui **somente mandados já concedidos durante o RP**.\n"
            f"`{len(e['casos'])}` processos e decisões no histórico • `{len(warrants)}` autorizações\n\n"
            "## Autorizações recentes\n"
            + ("\n".join(lines) or "Nenhuma autorização cadastrada.") + f"\n-# Página {page+1}/{last+1}"
        ), roles=roles, colour=0x524C70)
        if in_roles(interaction, JUDGES):
            card.button("Registrar mandado", self.warrant_form, style=SUCCESS, emoji="📝")
            card.button("Revogar mandado", self.revoke_form, style=DANGER, emoji="⛔")

        async def decisions(i, p=0):
            current = economy(await self.store.read())
            cases, p, max_page = paginate(sorted(current["casos"].values(),
                                                   key=lambda r: (r.get("quando") or 0), reverse=True), p)
            items = [f"**{text_value(r.get('processo') or r.get('id', '—'))}** • {display_time(r.get('quando'))}\n"
                     f"-# {text_value(r.get('evento', '—'))} • {text_value(r.get('motivo', '—'), 110)}" for r in cases]
            view = self.hub.card(i, "Judiciário", "📜 Histórico de processos", "\n".join(items) or "Sem decisões registradas.", roles=roles)
            navigation(view, decisions, self.warrants_panel, p, max_page)
            await present(i, view, edit=True)

        card.button("Histórico de processos", decisions, emoji="📜")
        navigation(card, self.warrants_panel, page=page, last=last)
        await present(interaction, card, edit=True)

    async def warrant_form(self, interaction, *, target=None):
        if not in_roles(interaction, JUDGES):
            return await respond(interaction, "Somente juízes podem registrar mandados.")
        if target is None:
            async def choose(i, key, number, company):
                await self.warrant_form(i, target=(key, number, company))

            return await self.hub.account_targets(interaction, "Judiciário", "⚖️ Selecionar alvo do mandado", choose,
                                                  roles=JUDGES, back=self.warrants_panel)
        key, number, company = target

        async def issue(i, fields):
            if not in_roles(i, JUDGES):
                raise CharacterError("Acesso negado.")
            spec = fields["acesso"].upper().split()
            corp, hours = spec if len(spec) == 2 else ("", "")
            if corp not in {"PC", "PF", "AMBAS"} or not hours.isascii() or not hours.isdigit() or not 1 <= int(hours) <= 720:
                raise CharacterError("Informe PC, PF ou AMBAS e a validade em horas (1 a 720).")
            first, last = parse_period(fields["periodo"])
            def change(state):
                e = economy(state)
                if company:
                    row = e["empresas"].get(key)
                    if company_status(row) == "encerrada" or str(row.get("numero", key)) != number:
                        raise CharacterError("Empresa indisponível ou substituída. Abra o painel de novo.")
                else:
                    account_for(e, key, number)
                if any(fields["numero"].casefold() == str(row["numero"]).casefold() for row in e["autorizacoesBancarias"].values()):
                    raise CharacterError("Mandado já registrado.")
                now = timestamp()
                row = dict(id=identifier("AUT"), numero=fields["numero"], juiz=str(i.user.id),
                           tipo="empresa" if company else "pessoa", alvo=key, conta=None if company else number,
                           corporacao=corp, inicioPeriodo=first, fimPeriodo=last,
                           periodoTexto=fields["periodo"], em=now, ate=now + int(hours)*3_600_000, ativo=True, motivo=fields["motivo"])
                e["autorizacoesBancarias"][row["id"]] = row
                return row
            row = await self.store.update(change)
            await self.hub.receipt(i, "Judiciário", row, back=self.warrants_panel)
            await self.audit(i, "Mandado registrado", row["id"])
        await interaction.response.send_modal(Form("Registrar mandado do RP", (
            ("numero", "Número do mandado", 90, 3),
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
            await self.hub.receipt(i, "Judiciário", {"id": code}, back=self.warrants_panel)
            await self.audit(i, "Mandado revogado", code)
        await interaction.response.send_modal(Form("Revogar mandado", (
            ("codigo", "Protocolo ou número do mandado", 90, 2), ("motivo", "Justificativa", 300, 10)
        ), revoke))

    async def police_panel(self, interaction, page=0, *, back=None):
        from .bank_ui import navigation, notice, paginate, present, text_value

        roles = POLICE_FINANCE_ROLES
        if not in_roles(interaction, roles):
            return await notice(interaction, "Acesso restrito", "Inteligência financeira exclusiva da PC/PF autorizada.")
        e = economy(await self.store.read())
        warrants = [row for row in e["autorizacoesBancarias"].values() if authorization_allows(interaction, row)]
        rows, page, last = paginate(warrants, page, 12)
        card = self.hub.card(interaction, "Registro policial", "🔎 Inteligência financeira",
                            f"**Mandados vigentes para sua corporação** `{len(warrants)}`\n"
                            f"Selecione uma autorização para consultar o período concedido.\n-# Página {page+1}/{last+1}", roles=roles, colour=0x0759A1)

        async def report(i, code, index=0):
            if not i.response.is_done():
                await i.response.defer(thinking=True, ephemeral=True)
            current = economy(await self.store.read())
            row = current["autorizacoesBancarias"].get(code)
            if not authorization_allows(i, row):
                return await notice(i, "Mandado indisponível", "Mandado expirado, revogado ou sem permissão.")
            if row.get("conta") and str(current["contas"].get(str(row["alvo"]), {}).get("numero")) != str(row["conta"]):
                return await notice(i, "Conta indisponível", "A conta original deste mandado foi encerrada.")
            records = statement_rows(current, row)
            entries, index, end = paginate(list(reversed(records)), index, 8)
            lines = [f"**{display_time(entry.get('em'))} • {text_value(entry.get('tipo') or 'Lançamento', 60)}**\n"
                     f"`{funds(entry.get('valor') or 0)}` • Registro `{entry.get('id') or '—'}`"
                     for entry in entries]
            result = self.hub.card(i, "Registro policial", "Banrisul RP | Extrato protegido",
                                   f"**Mandado judicial:** {text_value(row['numero'])}\n"
                                   f"**Período autorizado:** {text_value(row.get('periodoTexto') or '—')}\n"
                                   f"**Acesso até:** {display_time(row.get('ate'))}\n"
                                   f"**Página:** {index + 1}/{end + 1} • {len(records)} registro(s)\n\n"
                                   + ("\n\n".join(lines) or "Nenhum lançamento encontrado no período autorizado."),
                                   roles={PC, PF}, colour=0x0759A1)
            navigation(result, lambda j, p: report(j, code, p), lambda j: self.police_panel(j, page, back=back), index, end)
            await present(i, result, file=statement_file(records, "extrato-judicial.txt"))
            await self.audit(i, "Consulta de extrato judicial", f"Mandado `{text_value(row['id'])}`")

        if rows:
            card.select([(r["id"], r["numero"], r.get("periodoTexto")) for r in rows], report)
        navigation(card, lambda j, p: self.police_panel(j, p, back=back), back, page, last)
        await present(interaction, card, edit=True)
