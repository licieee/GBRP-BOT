"""Private staff workflows for RP event awards and account credits."""

from dataclasses import dataclass

import discord

from .bank_markets import integer
from .bank_operations import company_for, personal_account
from .bank_ui import PRIMARY, SUCCESS, navigation, paginate, present, text_value
from .economy import ECON_ADMIN, FACTION, MAX_BALANCE, cents, company_status, credit, economy, funds, identifier, ledger, locked
from .rg import CharacterError, mention_character
from .rg_photo import owner_and_slot, slot_key, timestamp

SECTION = "Administração bancária"
CREDIT_TITLES = {
    "credito": "Crédito administrativo",
    "evento": "Evento RP",
    "assalto": "Assalto RP",
}


@dataclass(frozen=True)
class Destination:
    key: str
    number: str
    name: str

    def label(self):
        # A full selection must fit in one Components V2 card, including names with emoji.
        name = text_value(self.name, 60).encode("utf-16-le")[:120].decode("utf-16-le", errors="ignore")
        return f"{mention_character(self.key)} • **{name}**"


def member_accounts(state, owner):
    accounts = economy(state)["contas"]
    choices = []
    for slot in (1, 2):
        key = slot_key(owner, slot)
        row = accounts.get(key)
        if not row or not row.get("numero") or locked(row):
            continue
        try:
            personal_account(state, key, str(row["numero"]))
        except CharacterError:
            continue
        choices.append(Destination(key, str(row["numero"]), row["nome"]))
    if not choices:
        raise CharacterError(f"<@{owner}> não tem conta disponível vinculada a um RG aprovado.")
    return tuple(choices)


def member_allocations(amount, destinations, kind):
    owners = {owner_and_slot(target.key)[0] for target in destinations}
    if not 1 <= len(destinations) <= 25 or len(owners) != len(destinations):
        raise CharacterError("Selecione de 1 a 25 membros distintos.")
    if kind != "assalto":
        return [(target, amount) for target in destinations]
    if amount < len(destinations):
        raise CharacterError("O valor total deve permitir pelo menos R$ 0,01 para cada participante.")
    share, remainder = divmod(amount, len(destinations))
    return [(target, share + (index < remainder)) for index, target in enumerate(destinations)]


def allocations_text(allocations):
    return "\n".join(f"{target.label()} • `{funds(value)}`" for target, value in allocations)


def apply_member_credits(state, actor, kind, amount, destinations):
    allocations = member_allocations(amount, destinations, kind)
    total = sum(value for _, value in allocations)
    accounts = [(target, value, personal_account(state, target.key, target.number)) for target, value in allocations]
    if any(locked(account) for _, _, account in accounts):
        raise CharacterError("Uma das contas foi bloqueada. Revise os destinatários.")
    e = economy(state)
    event = kind != "credito"
    code = identifier("EVT" if event else "CRD")
    reason = CREDIT_TITLES[kind]
    receipts = []
    for target, value, account in accounts:
        if event:
            account["sujo"] = integer(account.get("sujo", 0) + value, 1, MAX_BALANCE)
            account.pop("carteiraFaccaoRemovidaEm", None)
            account["carteiraFaccaoAtivadaEm"] = timestamp()
            receipt = ledger(e, "assalto" if kind == "assalto" else "evento_faccao", target.key, value,
                             conta=target.number, evento=code, admin=actor, motivo=reason, moeda="suja")
        else:
            credit(account, value)
            receipt = ledger(e, "credito_admin", target.key, value, conta=target.number, motivo=reason, admin=actor, lote=code)
        receipts.append(receipt)

    if event:
        e["eventosRp"][code] = dict(id=code, referencia=code, tipo=kind, valor=total, em=timestamp(),
                                    participantes=[target.number for target in destinations],
                                    recibos=[receipt["id"] for receipt in receipts], admin=actor)
        result = ledger(e, "evento_faccao_staff", actor, total, evento=code, motivo=reason, moeda="suja")
    elif len(receipts) == 1:
        result = receipts[0]
    else:
        result = dict(id=code, tipo="credito_admin_lote", uid=actor, valor=total, motivo=reason, em=timestamp(),
                      recibos=[receipt["id"] for receipt in receipts])
        e.setdefault("creditosAdministrativos", {})[code] = result
    return {**result, "destinatarios": allocations_text(allocations)}


def company_destination(e, key, number):
    row = company_for(e, key)
    if str(row.get("numero") or key) != number or locked(row) or company_status(row) in {"interditada", "suspensa"}:
        raise CharacterError("A conta da empresa mudou ou está indisponível para créditos.")
    return row


class StaffCredits:
    async def faction_rewards(self, i):
        self.require(i, ECON_ADMIN)
        card = self.card(i, "Facções RP", "🎭 Pagar assalto ou evento RP",
                         "No Assalto RP, o valor total é repartido entre os participantes. "
                         "No Evento RP, cada participante recebe o valor informado.",
                         roles=ECON_ADMIN)
        card.select([("assalto", "Assalto RP", "Valor total para um ou mais participantes"),
                     ("evento", "Evento RP", "Valor integral por participante")],
                    self.credit_profiles, placeholder="Selecione o tipo de evento")
        card.button("Voltar", self.staff, emoji="↩️")
        await present(i, card, edit=True)

    async def add_money(self, i):
        self.require(i, ECON_ADMIN)
        card = self.card(i, SECTION, "➕ Adicionar dinheiro",
                         "Escolha se o crédito será enviado a contas pessoais ou ao caixa de uma empresa.",
                         roles=ECON_ADMIN)
        card.button("Creditar pessoas", lambda j: self.credit_profiles(j, "credito"), emoji="👥", style=PRIMARY)
        card.button("Creditar empresa", self.credit_companies, emoji="🏢", style=PRIMARY)
        card.button("Voltar", self.staff, emoji="↩️")
        await present(i, card, edit=True)

    async def credit_profiles(self, i, kind):
        self.require(i, ECON_ADMIN)
        title = CREDIT_TITLES[kind]
        card = self.card(i, SECTION if kind == "credito" else "Facções RP", f"👥 {title} • Participantes",
                         "Selecione os perfis do Discord. Se um membro tiver dois personagens com conta, escolha o personagem na próxima etapa.",
                         roles=ECON_ADMIN)
        menu = discord.ui.UserSelect(placeholder="Selecione os perfis dos participantes", min_values=1, max_values=25)

        async def choose(j):
            self.require(j, ECON_ADMIN)
            members = tuple(menu.values)
            owners = {member.id for member in members}
            if not 1 <= len(members) <= 25 or len(owners) != len(members):
                raise CharacterError("Selecione de 1 a 25 membros distintos.")
            if any(member.bot for member in members):
                raise CharacterError("Escolha perfis de membros do servidor.")
            await j.response.defer()
            state = await self.store.read()
            options = tuple(member_accounts(state, member.id) for member in members)
            await self.credit_characters(j, kind, options)

        menu.callback = choose
        card.add_controls(menu, separate=True)
        card.button("Voltar", self.add_money if kind == "credito" else self.faction_rewards, emoji="↩️")
        await present(i, card, edit=True)

    async def credit_characters(self, i, kind, options, chosen=()):
        self.require(i, ECON_ADMIN)
        while len(chosen) < len(options) and len(options[len(chosen)]) == 1:
            chosen += options[len(chosen)]

        async def back(j):
            await self.credit_profiles(j, kind)

        section = SECTION if kind == "credito" else "Facções RP"
        if len(chosen) < len(options):
            accounts = {account.key: account for account in options[len(chosen)]}
            owner = owner_and_slot(next(iter(accounts)))[0]
            card = self.card(i, section, "🪪 Selecione o personagem",
                             f"<@{owner}> tem duas contas elegíveis. Escolha qual personagem vai receber o crédito.",
                             roles=ECON_ADMIN)
            card.select([(key, row.name, f"Personagem {owner_and_slot(key)[1]}") for key, row in accounts.items()],
                        lambda j, key: self.credit_characters(j, kind, options, chosen + (accounts[key],)),
                        placeholder="Selecione o personagem")
        else:
            note = ("Informe o valor total do assalto." if kind == "assalto"
                    else "Informe o valor a creditar para cada destinatário.")
            card = self.card(i, section, f"👥 {CREDIT_TITLES[kind]} • Destinatários",
                             "\n".join(row.label() for row in chosen) + f"\n\n{note}",
                             roles=ECON_ADMIN)
            card.button("Informar valor", self.member_credit_form(kind, chosen), emoji="💵", style=SUCCESS)
        card.button("Trocar participantes", back, emoji="↩️")
        await present(i, card, edit=True)

    def member_credit_form(self, kind, destinations):
        title = CREDIT_TITLES[kind]
        section = SECTION if kind == "credito" else "Facções RP"
        label = "Valor total em R$" if kind == "assalto" else "Valor por destinatário em R$"

        async def prepare(i, fields):
            amount = cents(fields["valor"])
            allocations = member_allocations(amount, destinations, kind)
            total = sum(value for _, value in allocations)

            async def verify_members(actor):
                for target in destinations:
                    owner, _ = owner_and_slot(target.key)
                    roles = await self.member_roles(actor.guild, owner, required=True)
                    if kind != "credito" and str(FACTION) not in roles:
                        raise CharacterError(f"<@{owner}> não tem o cargo de facção.")

            await self.confirm(i, section, f"Confirmar • {title}",
                               f"**Valor total** `{funds(total)}` • {len(destinations)} participante(s)\n\n"
                               + allocations_text(allocations),
                               lambda actor, state: apply_member_credits(state, str(actor.user.id), kind, amount, destinations),
                               roles=ECON_ADMIN, back=lambda j: self.credit_profiles(j, kind), preflight=verify_members)

        return self.form(title, (("valor", label, 25, 1),), prepare, roles=ECON_ADMIN)

    async def credit_companies(self, i, page=0):
        self.require(i, ECON_ADMIN)
        e = economy(await self.store.read())
        companies = sorted(
            ((key, row) for key, row in e["empresas"].items() if not locked(row)
             and company_status(row) not in {"encerrada", "interditada", "suspensa"}),
            key=lambda pair: (pair[1]["nome"].casefold(), pair[0]),
        )
        rows, page, last = paginate(companies, page, 25)
        description = (f"Selecione a empresa pelo nome. Página {page + 1}/{last + 1}."
                       if rows else "Nenhuma empresa disponível para crédito.")
        card = self.card(i, SECTION, "🏢 Crédito para empresa", description, roles=ECON_ADMIN)
        if rows:
            choices = dict(rows)

            async def choose(j, key):
                row = choices[key]
                target = Destination(key, str(row.get("numero") or key), row["nome"])
                await self.company_credit_form(target)(j)

            card.select([(key, row["nome"], row.get("setor")) for key, row in rows], choose,
                        placeholder="Selecione a empresa")
        navigation(card, self.credit_companies, self.add_money, page, last)
        await present(i, card, edit=True)

    def company_credit_form(self, target):
        async def prepare(i, fields):
            total = cents(fields["valor"])

            def apply(actor, state):
                e = economy(state)
                company = company_destination(e, target.key, target.number)
                credit(company, total)
                return ledger(e, "credito_admin", str(company["owner"]), total, empresa=target.key,
                              nomeEmpresa=company["nome"], admin=str(actor.user.id), motivo="Crédito administrativo")

            await self.confirm(i, SECTION, "Confirmar crédito para empresa",
                               f"**Empresa** {text_value(target.name)}\n**Valor** `{funds(total)}`",
                               apply, roles=ECON_ADMIN, back=self.credit_companies)

        return self.form("Crédito para empresa", (("valor", "Valor total em R$", 25, 1),), prepare, roles=ECON_ADMIN)
