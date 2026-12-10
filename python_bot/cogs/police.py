import asyncio
import hashlib
import logging
import re
import time
from uuid import uuid4

import discord
from discord.ext import commands, tasks

from ..config import GUILD_ID
from ..presentation import ACCENTS, display_time, embed_card
from ..runtime_logging import LoggedModal
from ..storage import MySQLStorage
from .bank_ui import BankCard, DANGER, PRIMARY, SUCCESS, navigation, paginate, present, text_value
from .economy import POLICE_FINANCE_ROLES, funds, in_roles
from .police_views import PoliceSession, character_documents, document_line, private_error, record_date
from .rg import CharacterError, mention_character
from .rg_photo import eligible, owner_and_slot, slot_key

log = logging.getLogger(__name__)
ROLES = frozenset({1529990606506692678, 1529988637956112574, 1529990696256405656, 1529990770491392091})
TYPES = {
    "bo": "Boletim de ocorrência", "multa": "Multa", "prisao": "Prisão",
    "mandado": "Mandado", "antecedente": "Antecedente", "procurado": "Procurado",
}
PUBLIC_CHANNELS = {"multa": 1572027842177405228, "prisao": 1572027860955439175}
AUDIT_CHANNEL = 1572047204246356028
SITUATIONS = {"ativo", "encerrado", "cancelado"}
CATEGORIES = {
    "ocorrencias": ("📋 Ocorrências e prisões", {"bo", "prisao"}),
    "antecedentes": ("⚖️ Antecedentes", {"antecedente"}),
    "multas": ("💵 Multas", {"multa"}),
    "mandados": ("🚨 Mandados e procurados", {"mandado", "procurado"}),
}
ACTION_TITLES = {"integral": "🚓 Consulta policial • Histórico integral", "edit": "Editar registro", "delete": "Excluir registro", "sync": "Sincronizar publicação"}
PERSON_ACTIONS = (
    ("consult", "Consultar histórico", "🔎"), ("register", "Registrar ocorrência", "📝"),
    ("edit", "Editar registro", "✏️"), ("delete", "Excluir registro", "🗄️"),
    ("sync", "Sincronizar publicação", "🔄"),
)


def police_access(interaction):
    return interaction.guild_id == GUILD_ID and any(
        role.id in ROLES for role in getattr(interaction.user, "roles", ())
    )


def police_section(state):
    section = state.setdefault("policial", {})
    section.setdefault("registros", {})
    section.setdefault("exclusoes_pendentes", [])
    section.setdefault("logs_pendentes", [])
    return section


def record_for(state, code, *, target=None):
    row = police_section(state)["registros"].get(code)
    if not row:
        raise CharacterError("Registro policial não encontrado. Atualize a seleção.")
    rg = state["rgs"].get(str(row["uid"]))
    if not eligible(rg) or str(row["rg_numero"]) != str(rg["numero"]):
        raise CharacterError("Registro de RG antigo; operação negada.")
    if target and (str(row["uid"]), str(row["rg_numero"])) != target:
        raise CharacterError("O registro não pertence ao personagem selecionado.")
    return row, rg


def police_history(state, key, number):
    return sorted(
        [r for r in police_section(state)["registros"].values()
         if str(r.get("uid")) == key and str(r.get("rg_numero")) == str(number)],
        key=lambda r: (r.get("criado_em") or 0, r.get("id") or ""), reverse=True,
    )


def character_rg(state, key, number):
    rg = state["rgs"].get(key)
    if not eligible(rg) or str(rg["numero"]) != str(number):
        raise CharacterError("O RG foi substituído ou está indisponível. Selecione o personagem novamente.")
    return rg


def fine_paid(row):
    return row.get("tipo") == "multa" and bool(row.get("pago_em") or row.get("recibo"))


def describe_record(row):
    amount = row.get("valor_centavos")
    details = [
        f"**Tipo** {TYPES.get(row['tipo'], 'Registro legado')}",
        f"**Situação** {'Paga' if fine_paid(row) else str(row.get('situacao') or '—').capitalize()}",
        f"**Data** {display_time(row.get('criado_em'), milliseconds=False)}",
        f"**Local** {text_value(row.get('local') or '—', 120)}",
    ]
    if row.get("autor_id"):
        details.append(f"**Registrado por** <@{row['autor_id']}>")
    if row.get("editor_id"):
        details.append(f"**Última edição** <@{row['editor_id']}>")
    if isinstance(amount, int) and amount > 0:
        details.append(f"**Valor** `{funds(amount)}`")
    details.append(f"\n## Descrição\n{discord.utils.escape_markdown(str(row.get('descricao') or '—'))[:1400]}")
    if row.get("extra"):
        details.append(f"\n## Detalhes adicionais\n{text_value(row['extra'], 390)}")
    return "\n".join(details)


def record_option(row):
    label = f"{TYPES.get(row['tipo'], 'Registro legado')} • {record_date(row)} — "
    description = " ".join(str(row.get("descricao") or "Sem descrição").split())
    return str(row["id"]), (label + description)[:100], "Paga" if fine_paid(row) else row.get("situacao", "—")


def fine_cents(value):
    text = value.strip()
    if not re.fullmatch(r"\d{1,12}(?:[,.]\d{1,2})?", text, flags=re.ASCII):
        raise CharacterError("Informe um valor de multa válido, como 250,00.")
    whole, _, fraction = text.replace(",", ".").partition(".")
    amount = int(whole) * 100 + int(fraction.ljust(2, "0"))
    if amount < 1:
        raise CharacterError("O valor da multa precisa ser maior que zero.")
    return amount


def publication_markers(code):
    digest = hashlib.blake2s(str(code).encode(), digest_size=8).digest()
    limit = 2**31 - 2
    first = int.from_bytes(digest[:4], "big") % limit + 1
    second = int.from_bytes(digest[4:], "big") % limit + 1
    return first, second if first != second else second + 1


def public_record_card(record, rg):
    situation = str(record["situacao"]).lower()
    colour = {"encerrado": ACCENTS["success"], "cancelado": ACCENTS["neutral"]}.get(situation, 0x0759A1)
    visible = {key: value for key, value in record.items() if key != "editor_id"}
    card = BankCard(None, "Registro policial", f"🚓 {TYPES[record['tipo']]} • RP",
                    f"**Cidadão** {text_value(rg.get('nome') or '—', 120)} • RG `{record['rg_numero']}`\n"
                    + describe_record(visible), colour=colour)
    # Discord component IDs are invisible in the message and recover its binding if the MySQL write fails.
    card.container.id, card.footer.id = publication_markers(record["id"])
    return card


def matches_publication(message, code):
    if any(f"• {code} •" in (embed.footer.text or "") for embed in message.embeds):
        return True
    first, second = publication_markers(code)
    return any(component.type == discord.ComponentType.container and component.id == first and any(
        child.type == discord.ComponentType.text_display and child.id == second for child in component.children
    ) for component in message.components)


class PoliceModal(LoggedModal):
    def __init__(self, cog, session, key, number, kind, existing=None, back=None):
        super().__init__(title=f"{'Editar' if existing else 'Registrar'} {TYPES[kind]}"[:45], timeout=300)
        self.cog, self.session, self.key, self.number = cog, session, key, number
        self.kind, self.existing, self.back = kind, existing, back
        prior = existing or {}
        self.fields = {}
        for field, label, limit, required in (
            ("descricao", "Descrição do fato (RP)", 1000, True),
            ("local", "Local da ocorrência", 100, False),
            ("extra", "Detalhes adicionais", 300, False),
            ("situacao", "Situação: ativo, encerrado ou cancelado", 10, True),
        ):
            item = discord.ui.TextInput(
                default=prior.get(field) or ("ativo" if field == "situacao" else None),
                max_length=limit, required=required, min_length=8 if field == "descricao" else None,
                style=discord.TextStyle.paragraph if limit > 100 else discord.TextStyle.short,
            )
            self.fields[field] = item
            self.add_item(discord.ui.Label(text=label, component=item))
        if kind == "multa":
            whole, frac = divmod(prior.get("valor_centavos") or 0, 100)
            self.amount = discord.ui.TextInput(max_length=30, default=f"{whole},{frac:02}" if whole or frac else None)
            self.add_item(discord.ui.Label(text="Valor da multa em R$", component=self.amount))

    async def on_submit(self, interaction):
        try:
            self.session.check(interaction)
            data = {key: item.value.strip() for key, item in self.fields.items()}
            data["situacao"] = data["situacao"].lower()
            if data["situacao"] not in SITUATIONS or len(data["descricao"]) < 8:
                raise CharacterError("Informe uma situação válida e uma descrição com pelo menos 8 caracteres.")
            if self.kind == "multa":
                data["valor_centavos"] = fine_cents(self.amount.value)
            if fine_paid(self.existing or {}) and (
                data["situacao"] != self.existing["situacao"] or data["valor_centavos"] != self.existing.get("valor_centavos")
            ):
                raise CharacterError("O valor e a situação de uma multa paga precisam manter o recibo original.")
            await self.cog.review_change(interaction, self.session, self.key, self.number, self.kind,
                                         data, self.existing, self.back)
        except CharacterError as error:
            await private_error(interaction, str(error))


class PoliceDeleteReason(LoggedModal, title="Justificativa da exclusão"):
    reason = discord.ui.TextInput(label="Justificativa", min_length=8, max_length=400,
                                  style=discord.TextStyle.paragraph)

    def __init__(self, cog, session, key, number, record, back):
        super().__init__(timeout=300)
        self.cog, self.session, self.key, self.number = cog, session, key, number
        self.record, self.back = record, back

    async def on_submit(self, interaction):
        try:
            self.session.check(interaction)
            reason = self.reason.value.strip()
            if len(reason) < 8:
                raise CharacterError("Informe uma justificativa com pelo menos oito caracteres.")
            await self.cog.review_change(interaction, self.session, self.key, self.number, self.record["tipo"],
                                         {}, self.record, self.back, reason=reason)
        except CharacterError as error:
            await private_error(interaction, str(error))


class Police(commands.Cog):
    def __init__(self, bot: commands.Bot, store: MySQLStorage):
        self.bot, self.store = bot, store
        self.publish_lock = asyncio.Lock()

    async def cog_load(self):
        self.maintenance.start()

    def cog_unload(self):
        self.maintenance.cancel()

    async def allow(self, interaction):
        if police_access(interaction):
            return True
        await private_error(interaction, "Apenas PC, BM, PRF ou PF podem usar este sistema.")
        return False

    @staticmethod
    def add_audit(state, interaction, action, record, detail=None):
        police_section(state)["logs_pendentes"].append({
            "id": str(uuid4()), "quando": time.time(), "guild_id": str(GUILD_ID),
            "autor_id": str(interaction.user.id), "origem_canal_id": str(interaction.channel_id),
            "acao": action, "status": "Concluído", "alvo_id": str(record.get("uid") or ""),
            "codigo": record.get("id"), "detalhes": detail,
        })

    async def audit(self, interaction, action, record):
        await self.store.update(lambda state: self.add_audit(state, interaction, action, record))

    async def dashboard(self, interaction):
        def allowed(i):
            return police_access(i) or in_roles(i, POLICE_FINANCE_ROLES)

        if not allowed(interaction):
            return await private_error(interaction, "Seu cargo não autoriza o acesso à central policial.")
        access = police_access(interaction)
        summary = "Acesse os extratos autorizados pelo Judiciário."
        if access:
            section = (await self.store.read()).get("policial", {})
            records = tuple(section.get("registros", {}).values())
            wanted = sum(row.get("situacao") == "ativo" and row.get("tipo") in CATEGORIES["mandados"][1] for row in records)
            fines = sum(row.get("situacao") == "ativo" and row.get("tipo") == "multa" and not fine_paid(row) for row in records)
            summary = (
                f"### Panorama da operação\n**{len(records)}** registros · **{wanted}** mandados e procurados ativos · "
                f"**{fines}** multas pendentes\n\n"
                "As consultas e alterações são registradas na auditoria policial."
            )
        session = PoliceSession(interaction.user.id, allowed)
        card = session.card(interaction, "🚔 Central de operações policiais", summary)
        if access:
            for actions in (PERSON_ACTIONS[:2], PERSON_ACTIONS[2:]):
                card.new_row()
                for action, label, emoji in actions:
                    card.button(label, lambda i, a=action, title=label: self.select_person(i, a, title), emoji=emoji)
            card.new_row()
            card.button("Procurados e mandados", self.wanted, emoji="🚨")
        if in_roles(interaction, POLICE_FINANCE_ROLES):
            card.button("Inteligência financeira", self.financial, emoji="💳")
        await present(interaction, card, edit=True)

    async def select_person(self, interaction, action, title):
        if not await self.allow(interaction):
            return
        session = PoliceSession(interaction.user.id, police_access)
        card = session.card(interaction, title, "Selecione o membro. Se ele tiver dois RGs aprovados, escolha o personagem na etapa seguinte.")
        menu = discord.ui.UserSelect(placeholder="Selecione o membro")

        async def back(i):
            await self.select_person(i, action, title)

        async def pick(i):
            session.check(i)
            owner = menu.values[0].id
            if action != "register":
                return await self.choose_character(i, session, owner, action, back=back)

            async def show_types(j):
                select_type = session.card(j, "📝 Selecione o tipo de registro", f"**Titular** <@{owner}>")
                select_type.select(
                    [(key, label, None) for key, label in TYPES.items()],
                    lambda k, kind: self.choose_character(k, session, owner, action, kind=kind, back=show_types),
                    placeholder="Selecione o tipo de registro",
                )
                select_type.button("Voltar", back, emoji="↩️")
                await present(j, select_type, edit=True)

            await show_types(i)

        menu.callback = pick
        card.add_controls(menu, separate=True)
        card.button("Voltar ao painel", self.dashboard, emoji="↩️")
        await present(interaction, card, edit=True)

    async def wanted(self, interaction: discord.Interaction):
        if not await self.allow(interaction):
            return
        await interaction.response.defer()
        await self.audit(interaction, "Consulta de procurados", {})
        await self.wanted_page(interaction, PoliceSession(interaction.user.id, police_access), back=self.dashboard)

    async def financial(self, interaction: discord.Interaction):
        cog = self.bot.get_cog("Economy")
        if not cog:
            log.error("Inteligência financeira indisponível: cog Economy não carregado.")
            return await interaction.response.send_message("Central financeira indisponível.", ephemeral=True)
        await interaction.response.defer()
        await cog.police_panel(interaction, back=self.dashboard)

    async def choose_character(self, i, session, owner, action, *, slot=None, kind=None, back=None):
        session.check(i)
        if not i.response.is_done():
            await i.response.defer()
        state = await self.store.read()
        choices = [(num, slot_key(owner, num)) for num in (1, 2) if slot is None or slot == num]
        profiles = [(num, key, state["rgs"][key]) for num, key in choices if eligible(state["rgs"].get(key))]

        async def pick(j, selected_key, selected_rg):
            session.check(j)
            number = str(selected_rg["numero"])
            if action == "consult":
                current = await self.store.read()
                character_rg(current, selected_key, number)
                await self.audit(j, "Consulta de histórico policial", {"uid": selected_key})
                return await self.overview(j, session, selected_key, number, switch if has_alternative else None, back=back)
            if action == "register":
                return await self.register_panel(j, session, selected_key, number, kind, switch if has_alternative else back)
            await self.record_list(j, session, selected_key, number, action, 0, switch if has_alternative else back)

        async def switch(j):
            await self.choose_character(j, session, owner, action, kind=kind, back=back)

        has_alternative = all(eligible(state["rgs"].get(slot_key(owner, n))) for n in (1, 2))
        if len(profiles) == 1:
            _, key, rg = profiles[0]
            return await pick(i, key, rg)
        card = session.card(i, "🪪 Selecione o personagem",
                            f"**Titular** <@{owner}>\n" +
                            ("Escolha o RG que deseja acessar." if profiles else "Este personagem não possui RG aprovado."))
        for num, key, rg in profiles:
            label = f"Personagem {num} • {text_value(rg.get('nome') or 'Cidadão', 55)}"
            card.button(label, lambda j, k=key, r=rg: pick(j, k, r), style=PRIMARY, emoji="🪪")
        card.button("Atualizar", switch, emoji="🔄")
        if back:
            card.button("Voltar", back, emoji="↩️")
        await present(i, card, edit=True)

    async def overview(self, i, session, key, number, switch=None, *, back=None):
        session.check(i)
        state = await self.store.read()
        rg = character_rg(state, key, number)
        rows = police_history(state, key, number)
        docs = character_documents(state, key, number)
        count = {kind: sum(r.get("tipo") == kind for r in rows) for kind in TYPES}
        active_warrants = sum(r["tipo"] in CATEGORIES["mandados"][1] and r.get("situacao") == "ativo" for r in rows)
        fines = sum(r["tipo"] == "multa" and r.get("situacao") == "ativo" and not fine_paid(r) for r in rows)
        member, slot = owner_and_slot(key)
        reports = "\n".join(document_line(row) for row in docs[:5]) or "Nenhum documento vinculado."
        if len(docs) > 5:
            reports += f"\n-# Mais {len(docs) - 5} documento(s) na consulta completa."
        card = session.card(i, "🚔 Sistema de Inteligência Policial", (
            f"**Nome** {text_value(rg.get('nome') or 'Cidadão', 100)}\n**Titular** <@{member}> • Personagem {slot}\n"
            f"**RG:** `{number}` • **CPF do personagem:** `{rg.get('cpf') or 'RG antigo'}`\n"
            f"**Total de registros deste personagem:** {len(rows)}\n**Situação** "
            f"{str(active_warrants) + ' registro(s) de mandado ou procurado ativo(s)' if active_warrants else 'Sem mandados ou procurados ativos'}\n\n"
            f"## Registros policiais\nBoletins de ocorrência `{count['bo']}` • Antecedentes `{count['antecedente']}`\n"
            f"Multas pendentes `{fines}` • Prisões registradas `{count['prisao']}`\n\n"
            f"## Documentos\n{reports}"
        ))

        async def refresh(j):
            await self.overview(j, session, key, number, switch, back=back)

        for action, label, icon in (("ocorrencias", "Ocorrências", "📋"), ("antecedentes", "Antecedentes", "⚖️"),
                                     ("multas", "Multas", "💵"), ("mandados", "Mandados", "🚨")):
            card.button(label, lambda j, a=action: self.record_list(j, session, key, number, a, 0, refresh), emoji=icon)
        card.new_row()
        card.button("Documentos", lambda j: self.documents(j, session, key, number, 0, refresh), emoji="🪪")
        card.button("Histórico integral", lambda j: self.record_list(j, session, key, number, "integral", 0, refresh), emoji="📜")
        card.button("Atualizar", refresh, emoji="🔄")
        if switch:
            card.button("Trocar personagem", switch, emoji="👥")
        if back:
            card.button("Voltar", back, emoji="↩️")
        await present(i, card, edit=True)

    async def documents(self, i, session, key, number, page, back):
        session.check(i)
        state = await self.store.read()
        character_rg(state, key, number)
        docs, page, last = paginate(character_documents(state, key, number), page, 10)
        lines = [document_line(doc, detailed=True) for doc in docs]
        card = session.card(i, "🪪 Documentos do personagem",
                            ("\n".join(lines) or "Nenhum documento vinculado.") + f"\n-# Página {page+1}/{last+1}")
        navigation(card, lambda j, p: self.documents(j, session, key, number, p, back), back, page, last)
        await present(i, card, edit=True)

    async def register_panel(self, i, session, key, number, kind, back):
        session.check(i)
        rg = character_rg(await self.store.read(), key, number)
        if kind not in TYPES:
            raise CharacterError("Tipo de registro indisponível.")
        card = session.card(i, "📝 Registrar ocorrência",
                            f"**{text_value(rg.get('nome') or 'Cidadão')}** • {mention_character(key)}\n"
                            f"RG `{number}` • {TYPES[kind]}")

        async def open_form(j):
            session.check(j)
            character_rg(await self.store.read(), key, number)
            await j.response.send_modal(PoliceModal(self, session, key, number, kind, back=back))
        card.button("Preencher formulário", open_form, style=PRIMARY, emoji="📝")
        if back:
            card.button("Voltar", back, emoji="↩️")
        await present(i, card, edit=True)

    async def record_list(self, i, session, key, number, action, page, back):
        session.check(i)
        state = await self.store.read()
        rg = character_rg(state, key, number)
        rows = police_history(state, key, number)
        if action in CATEGORIES:
            rows = [r for r in rows if r["tipo"] in CATEGORIES[action][1]]
        elif action == "sync":
            rows = [r for r in rows if r["tipo"] in PUBLIC_CHANNELS]
        elif action == "edit":
            rows = [r for r in rows if r["tipo"] in TYPES]
        page_rows, page, last = paginate(rows, page, 25)
        title = ACTION_TITLES.get(action) or CATEGORIES[action][0]
        card = session.card(i, title, (
            f"**{text_value(rg.get('nome') or 'Cidadão')}** • {mention_character(key)} • RG `{number}`\n"
            f"{f'{len(rows)} registro(s). Selecione pela data e descrição.' if rows else 'Nenhum registro disponível.'}\n"
            f"-# Página {page+1}/{last+1}"
        ))

        async def list_back(j):
            await self.record_list(j, session, key, number, action, page, back)

        async def select(j, code):
            session.check(j)
            if not any(str(r["id"]) == code for r in page_rows):
                raise CharacterError("Este registro não pertence à página selecionada.")
            if action == "sync":
                await j.response.defer(ephemeral=True, thinking=True)
            row, _ = record_for(await self.store.read(), code, target=(key, number))
            session.check(j)
            if action == "edit":
                if row["tipo"] not in TYPES:
                    raise CharacterError("Este tipo de registro está disponível apenas para consulta e exclusão.")
                await j.response.send_modal(PoliceModal(self, session, key, number, row["tipo"], row.copy(), list_back))
            elif action == "delete":
                await j.response.send_modal(PoliceDeleteReason(self, session, key, number, row.copy(), list_back))
            elif action == "sync":
                if row["tipo"] not in PUBLIC_CHANNELS:
                    raise CharacterError("Somente multas e prisões possuem publicação.")
                await self.audit(j, "Sincronização de publicação policial", row)
                ok = await self.try_publish(code, target=(key, number))
                result = session.card(j, "🔄 Sincronização", "Publicação sincronizada." if ok else "Publicação pendente.")
                result.button("Voltar", list_back, emoji="↩️")
                await present(j, result)
            else:
                await self.record_detail(j, session, row, list_back)

        if page_rows:
            card.select([record_option(r) for r in page_rows], select, placeholder="Selecione um registro")
        navigation(card, lambda j, p: self.record_list(j, session, key, number, action, p, back), back, page, last)
        await present(i, card, edit=True)

    async def record_detail(self, i, session, row, back):
        card = session.card(i, "📋 Registro policial", f"{mention_character(str(row['uid']))} • RG `{row['rg_numero']}`\n"
                            + describe_record(row))
        card.button("Voltar", back, emoji="↩️")
        await present(i, card, edit=True)

    async def wanted_page(self, i, session, page=0, *, back=None):
        session.check(i)
        state = await self.store.read()
        rows = []
        for row in police_section(state)["registros"].values():
            rg = state["rgs"].get(str(row.get("uid")))
            if (row.get("tipo") in CATEGORIES["mandados"][1] and row.get("situacao") == "ativo"
                    and eligible(rg) and str(rg["numero"]) == str(row.get("rg_numero"))):
                rows.append((row, rg))
        rows.sort(key=lambda item: item[0].get("criado_em") or 0, reverse=True)
        current, page, last = paginate(rows, page, 12)
        lines = [f"**{text_value(rg.get('nome') or 'Cidadão')}** • {mention_character(str(row['uid']))} • {TYPES[row['tipo']]}"
                 for row, rg in current]
        card = session.card(i, "🚨 Procurados e mandados ativos", ("\n".join(lines) or "Nenhum registro ativo.") +
                            f"\n-# Página {page+1}/{last+1}")

        async def select(j, code):
            session.check(j)
            chosen = next((r for r, _ in current if str(r["id"]) == code), None)
            if not chosen:
                raise CharacterError("Registro fora da seleção.")
            row, _ = record_for(await self.store.read(), code, target=(str(chosen["uid"]), str(chosen["rg_numero"])))
            if row.get("situacao") != "ativo":
                raise CharacterError("Este registro já foi encerrado. Atualize a lista.")
            await self.record_detail(j, session, row, lambda k: self.wanted_page(k, session, page, back=back))

        if current:
            card.select([(row["id"], f"{text_value(rg.get('nome') or 'Cidadão', 45)} • {TYPES[row['tipo']]}",
                          record_option(row)[1]) for row, rg in current], select, placeholder="Consultar registro ativo")
        navigation(card, lambda j, p: self.wanted_page(j, session, p, back=back), back, page=page, last=last)
        await present(i, card, edit=True)

    async def review_change(self, i, session, key, number, kind, values, existing, back, *, reason=None):
        session.check(i)
        await i.response.defer(ephemeral=True, thinking=True)
        state = await self.store.read()
        rg = character_rg(state, key, number)
        if existing:
            self.current_version(state, existing, key, number)
        row = {**(existing or {}), **values, "tipo": kind}
        title = "🗑️ Confirmar exclusão" if reason else "📋 Confirmar edição" if existing else "📋 Confirmar registro"
        text = f"**{text_value(rg.get('nome') or 'Cidadão')}** • {mention_character(key)} • RG `{number}`\n"
        if reason:
            text += f"**Justificativa da exclusão** {text_value(reason, 430)}\n\n"
        card = session.card(i, title, text + describe_record(row))

        async def confirm(j):
            session.check(j)
            if card.is_finished():
                raise CharacterError("Esta confirmação já foi encerrada.")
            card.stop()
            await j.response.defer()
            await self.save_change(j, session, key, number, kind, values, existing, back, reason=reason)

        async def cancel(j):
            session.check(j)
            if card.is_finished():
                raise CharacterError("Esta confirmação já foi encerrada.")
            card.stop()
            result = session.card(j, "Operação cancelada", "O histórico foi preservado.")
            if back:
                result.button("Voltar", back, emoji="↩️")
            await present(j, result, edit=True)

        card.button("Confirmar exclusão" if reason else "Confirmar", confirm, emoji="✅", style=DANGER if reason else SUCCESS)
        card.button("Cancelar", cancel, emoji="✖️")
        await present(i, card)

    @staticmethod
    def current_version(state, existing, key, number):
        row, _ = record_for(state, existing["id"], target=(key, number))
        if {k: v for k, v in row.items() if k != "mensagem_id"} != {k: v for k, v in existing.items() if k != "mensagem_id"}:
            raise CharacterError("O registro foi alterado. Atualize o painel e revise novamente.")
        return row

    async def save_change(self, i, session, key, number, kind, values, existing, back, *, reason=None):
        session.check(i)

        def mutate(state):
            rg = character_rg(state, key, number)
            section = police_section(state)
            if existing:
                row = self.current_version(state, existing, key, number)
                if reason:
                    del section["registros"][row["id"]]
                    if row["tipo"] in PUBLIC_CHANNELS:
                        section["exclusoes_pendentes"].append({
                            field: row[field] for field in ("id", "uid", "tipo", "mensagem_id") if field in row
                        })
                    action = "Registro excluído"
                else:
                    row.update(values, atualizado_em=time.time(), editor_id=str(i.user.id))
                    action = "Registro atualizado"
            else:
                counter = section.get("proximo_id", 0) + 1
                while f"POL{counter:06d}" in section["registros"]:
                    counter += 1
                code = f"POL{counter:06d}"
                section["proximo_id"] = counter
                row = {**values, "id": code, "tipo": kind, "uid": key, "rg_numero": rg["numero"],
                       "cpf": rg.get("cpf") or "", "autor_id": str(i.user.id), "criado_em": time.time(),
                       "mensagem_id": None}
                section["registros"][code] = row
                action = "Registro criado"
            self.add_audit(state, i, action, row, reason)
            return row.copy()

        try:
            async with self.publish_lock:
                row = await self.store.update(mutate, backup="policial_excluir" if reason else None)
        except CharacterError as error:
            result = session.card(i, "Operação indisponível", str(error))
        else:
            synced = not reason and await self.try_publish(row["id"])
            note = "Sua alteração aparece no histórico do personagem."
            if reason and row["tipo"] in PUBLIC_CHANNELS:
                note = "A publicação vinculada será removida do canal pela fila policial."
            elif not reason and not synced:
                note = "A publicação está pendente. Use **Sincronizar publicação** no `/painel policiais` para tentar novamente."
            result = session.card(i, "Registro excluído" if reason else "✅ Registro salvo", note)
        if back:
            result.button("Voltar", back, emoji="↩️")

        async def switch_history(j):
            await self.choose_character(j, session, owner_and_slot(key)[0], "consult")

        result.button("Abrir histórico", lambda j: self.overview(j, session, key, number, switch_history), emoji="📋")
        await present(i, result)

    async def find_post(self, channel, row):
        if row.get("mensagem_id"):
            try:
                message = await channel.fetch_message(int(row["mensagem_id"]))
                if message.author.id == self.bot.user.id:
                    return message
            except discord.NotFound:
                pass
        async for message in channel.history(limit=250):
            if message.author.id == self.bot.user.id and matches_publication(message, row["id"]):
                return message
        return None

    async def try_publish(self, code, *, target=None):
        async with self.publish_lock:
            try:
                row, rg = record_for(await self.store.read(), code, target=target)
                channel_id = PUBLIC_CHANNELS.get(row["tipo"])
                if not channel_id:
                    return True
                channel = await self.bot.fetch_channel(channel_id)
                message = await self.find_post(channel, row)
                card = public_record_card(row, rg)
                options = dict(view=card, allowed_mentions=discord.AllowedMentions.none())
                if message:
                    if not message.flags.components_v2:
                        options.update(content=None, embeds=[], attachments=message.attachments)
                    await message.edit(**options)
                else:
                    message = await channel.send(nonce=code, **options)

                def mark(state):
                    current, _ = record_for(state, code)
                    current["mensagem_id"] = str(message.id)

                await self.store.update(mark)
                return True
            except (CharacterError, discord.HTTPException):
                log.warning("Publicação policial pendente para %s.", code, exc_info=True)
                return False

    @tasks.loop(seconds=60)
    async def maintenance(self):
        for operation in (self.flush_audit, self.remove_publications):
            try:
                await operation()
            except Exception:
                log.exception("Falha na manutenção dos registros policiais.")

    @maintenance.before_loop
    async def wait_for_discord(self):
        await self.bot.wait_until_ready()

    async def flush_audit(self):
        queued = police_section(await self.store.read())["logs_pendentes"][:15]
        if not queued:
            return
        channel = await self.bot.fetch_channel(AUDIT_CHANNEL)
        if channel.permissions_for(channel.guild.default_role).view_channel:
            log.error("Auditoria policial não enviada: canal visível a @everyone.")
            return
        for entry in queued:
            card = embed_card(section="Registro policial", title=f"🚓 Auditoria policial • {entry.get('status', 'Concluído')}", description=(
                f"**Ação:** {entry.get('acao')}\n**Policial:** <@{entry.get('autor_id')}>\n"
                f"**Registro:** {entry.get('codigo') or '—'}\n**Alvo:** {entry.get('alvo_id') or '—'}\n"
                f"**Detalhes:** {entry.get('detalhes') or '—'}"
            ))
            await channel.send(embed=card, allowed_mentions=discord.AllowedMentions.none())
            await self.store.update(lambda state: police_section(state).update(logs_pendentes=[
                item for item in police_section(state)["logs_pendentes"] if item["id"] != entry["id"]
            ]))

    async def remove_publications(self):
        async with self.publish_lock:
            queued = police_section(await self.store.read())["exclusoes_pendentes"][:20]
            for entry in queued:
                channel_id = PUBLIC_CHANNELS.get(entry["tipo"])
                if channel_id:
                    channel = await self.bot.fetch_channel(channel_id)
                    message = await self.find_post(channel, entry)
                    if message:
                        try:
                            await message.delete()
                        except discord.NotFound:
                            pass
                await self.store.update(lambda state: police_section(state).update(exclusoes_pendentes=[
                    item for item in police_section(state)["exclusoes_pendentes"] if item["id"] != entry["id"]
                ]))
