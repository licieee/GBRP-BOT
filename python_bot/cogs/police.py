import asyncio
import io
import logging
import re
import time
from uuid import uuid4

import discord
from discord import app_commands
from discord.ext import commands, tasks

from ..config import GUILD_ID
from ..presentation import ACCENTS, display_time, embed_card
from ..runtime_logging import LoggedModal, LoggedView
from ..storage import MySQLStorage
from .rg import CharacterError, SLOTS, choose_slot, mention_character
from .rg_photo import eligible

log = logging.getLogger(__name__)
ROLES = frozenset({1529990606506692678, 1529988637956112574, 1529990696256405656, 1529990770491392091})
TYPES = {
    "bo": "Boletim de ocorrência", "multa": "Multa", "prisao": "Prisão",
    "mandado": "Mandado", "antecedente": "Antecedente", "procurado": "Procurado",
}
PUBLIC_CHANNELS = {"multa": 1572027842177405228, "prisao": 1572027860955439175}
AUDIT_CHANNEL = 1572047204246356028
SITUATIONS = {"ativo", "encerrado", "cancelado"}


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


def record_for(state, code):
    row = police_section(state)["registros"].get(code.strip().upper())
    if not row:
        raise CharacterError("Registro policial não encontrado. Use o código POL000001.")
    rg = state["rgs"].get(str(row["uid"]))
    if not eligible(rg) or row["rg_numero"] != rg["numero"]:
        raise CharacterError("Registro de RG antigo; operação negada.")
    return row, rg


def police_history(state, key, number):
    return sorted(
        [r for r in police_section(state)["registros"].values()
         if str(r.get("uid")) == key and r.get("rg_numero") == number],
        key=lambda r: (r.get("criado_em") or 0, r.get("id") or ""), reverse=True,
    )


def fine_cents(value):
    text = value.strip()
    if not re.fullmatch(r"\d{1,12}(?:[,.]\d{1,2})?", text, flags=re.ASCII):
        raise CharacterError("Informe um valor de multa válido, como 250,00.")
    whole, _, fraction = text.replace(",", ".").partition(".")
    amount = int(whole) * 100 + int(fraction.ljust(2, "0"))
    if amount < 1:
        raise CharacterError("O valor da multa precisa ser maior que zero.")
    return amount


def public_embed(record, rg):
    situation = str(record["situacao"]).lower()
    status_label, colour = {
        "ativo": ("🔵 ATIVO", None), "encerrado": ("🟢 ENCERRADO", ACCENTS["success"]),
        "cancelado": ("⚪ CANCELADO", ACCENTS["neutral"]),
    }.get(situation, (situation.upper(), None))
    card = embed_card(
        section="Registro policial", title=f"🚓 {TYPES[record['tipo']]} • RP", protocol=record["id"],
        description=f"**Cidadão:** {discord.utils.escape_markdown(str(rg.get('nome') or '—')[:120])}",
        colour=colour,
    )
    for name, value in (
        ("📌 Situação", f"**{status_label}**"), ("🪪 Nº do RG", f"`{record['rg_numero']}`"),
        ("📅 Registro", display_time(record.get("criado_em"), milliseconds=False)),
    ):
        card.add_field(name=name, value=value)
    card.add_field(name="📋 Descrição", value=str(record.get("descricao") or "—")[:1024], inline=False)
    for name, value in (
        ("📍 Local", record.get("local")), ("🛡️ Registrado por", mention_character(str(record["autor_id"]))),
    ):
        card.add_field(name=name, value=str(value or "—")[:1024])
    if record.get("valor_centavos"):
        whole, fraction = divmod(record["valor_centavos"], 100)
        card.add_field(name="💰 Multa", value=f"**R$ {whole},{fraction:02}**")
    if record.get("extra"):
        card.add_field(name="Informação adicional", value=str(record["extra"])[:1024], inline=False)
    return card.set_footer(text=f"Gramado RP • {record['id']} • registro de personagem")


class PoliceModal(LoggedModal):
    def __init__(self, cog, key, number, kind, existing=None):
        super().__init__(title=f"{'Editar' if existing else 'Registrar'} {TYPES[kind]}"[:45], timeout=300)
        self.cog, self.key, self.number, self.kind, self.existing = cog, key, number, kind, existing
        prior = existing or {}
        self.fields = {}
        for field, label, limit, required in (
            ("descricao", "Descrição do fato (RP)", 1000, True),
            ("local", "Local da ocorrência", 100, False),
            ("extra", "Detalhes adicionais", 300, False),
            ("situacao", "Situação: ativo, encerrado ou cancelado", 10, True),
        ):
            item = discord.ui.TextInput(
                label=label, default=prior.get(field) or ("ativo" if field == "situacao" else None),
                max_length=limit, required=required, min_length=8 if field == "descricao" else None,
                style=discord.TextStyle.paragraph if limit > 100 else discord.TextStyle.short,
            )
            self.fields[field] = item
            self.add_item(item)
        if kind == "multa":
            whole, frac = divmod(prior.get("valor_centavos") or 0, 100)
            self.amount = discord.ui.TextInput(label="Valor da multa em R$", max_length=30,
                                               default=f"{whole},{frac:02}" if whole or frac else None)
            self.add_item(self.amount)

    async def on_submit(self, interaction):
        if not await self.cog.allow(interaction):
            return
        try:
            data = {key: item.value.strip() for key, item in self.fields.items()}
            data["situacao"] = data["situacao"].lower()
            if data["situacao"] not in SITUATIONS or len(data["descricao"]) < 8:
                raise CharacterError("Informe uma situação válida e uma descrição com pelo menos 8 caracteres.")
            if self.kind == "multa":
                data["valor_centavos"] = fine_cents(self.amount.value)
        except CharacterError as error:
            return await interaction.response.send_message(str(error), ephemeral=True)

        await interaction.response.defer(ephemeral=True, thinking=True)
        def mutate(state):
            section = police_section(state)
            rg = state["rgs"].get(self.key)
            if not eligible(rg) or rg["numero"] != self.number:
                raise CharacterError("O RG mudou durante o preenchimento.")
            if self.existing:
                row, _ = record_for(state, self.existing["id"])
                if row != self.existing:
                    raise CharacterError("Registro alterado. Abra o formulário novamente.")
                row.update(data, atualizado_em=time.time())
            else:
                counter = section.get("proximo_id", 0) + 1
                while f"POL{counter:06d}" in section["registros"]:
                    counter += 1
                code = f"POL{counter:06d}"
                section["proximo_id"] = counter
                row = {
                    **data, "id": code, "tipo": self.kind, "uid": self.key,
                    "rg_numero": self.number, "cpf": rg.get("cpf") or "",
                    "autor_id": str(interaction.user.id), "criado_em": time.time(), "mensagem_id": None,
                }
                section["registros"][code] = row
            self.cog.add_audit(state, interaction, "Registro atualizado" if self.existing else "Registro criado", row)
            return row.copy()
        try:
            row = await self.cog.store.update(mutate)
        except CharacterError as error:
            return await interaction.edit_original_response(content=str(error))
        synced = await self.cog.try_publish(row["id"])
        note = "" if synced else " A publicação ainda está pendente. Use /policial sincronizar."
        await interaction.edit_original_response(content=f"Registro salvo como **{row['id']}**.{note}")


class PoliceDelete(LoggedView):
    def __init__(self, cog, user_id, record):
        super().__init__(timeout=180)
        self.cog, self.user_id, self.record = cog, user_id, record

    async def interaction_check(self, interaction):
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("Confirmação de outro usuário.", ephemeral=True)
            return False
        return await self.cog.allow(interaction)

    @discord.ui.button(label="Confirmar exclusão", style=discord.ButtonStyle.danger)
    async def confirm(self, interaction, _):
        await interaction.response.defer()
        def mutate(state):
            row, _ = record_for(state, self.record["id"])
            if row != self.record:
                raise CharacterError("O registro foi alterado. Confira antes de excluir.")
            section = police_section(state)
            del section["registros"][row["id"]]
            if row["tipo"] in PUBLIC_CHANNELS:
                section["exclusoes_pendentes"].append({
                    field: row[field] for field in ("id", "uid", "tipo", "mensagem_id") if field in row
                })
            self.cog.add_audit(state, interaction, "Registro excluído", row)
        try:
            async with self.cog.publish_lock:
                await self.cog.store.update(mutate, backup="policial_excluir")
        except CharacterError as error:
            return await interaction.edit_original_response(content=str(error), view=None)
        await interaction.edit_original_response(content=f"Registro **{self.record['id']}** excluído.", view=None)

    @discord.ui.button(label="Cancelar", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction, _):
        await interaction.response.edit_message(content="Exclusão cancelada.", view=None)


class Police(commands.Cog):
    policial = app_commands.Group(
        name="policial", description="Registros policiais do roleplay", guild_ids=[GUILD_ID],
        default_permissions=discord.Permissions.none(),
    )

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
        await interaction.response.send_message("Apenas PC, BM, PRF ou PF podem usar este sistema.", ephemeral=True)
        return False

    @staticmethod
    def add_audit(state, interaction, action, record):
        police_section(state)["logs_pendentes"].append({
            "id": str(uuid4()), "quando": time.time(), "guild_id": str(GUILD_ID),
            "autor_id": str(interaction.user.id), "origem_canal_id": str(interaction.channel_id),
            "acao": action, "status": "Concluído", "alvo_id": str(record.get("uid") or ""),
            "codigo": record.get("id"),
        })

    async def audit(self, interaction, action, record):
        await self.store.update(lambda state: self.add_audit(state, interaction, action, record))

    @policial.command(name="consultar", description="Consulta histórico policial de um RG")
    @app_commands.choices(personagem=SLOTS)
    async def consult(self, interaction: discord.Interaction, pessoa: discord.User, personagem: int | None = None):
        if not await self.allow(interaction):
            return
        await interaction.response.defer(ephemeral=True)
        state = await self.store.read()
        try:
            key = choose_slot(state["rgs"], pessoa.id, personagem)
            rg = state["rgs"].get(key)
            if not eligible(rg):
                raise CharacterError("Este personagem não possui RG aprovado.")
        except CharacterError as error:
            return await interaction.edit_original_response(content=str(error))
        rows = police_history(state, key, rg["numero"])
        await self.audit(interaction, "Consulta de histórico policial", {"uid": key})
        text = "\n\n".join(
            f"{r['id']} — {TYPES.get(r['tipo'], r['tipo'])} ({r['situacao']})\n"
            f"{r['descricao']}\nLocal: {r.get('local') or '—'}\nDetalhes: {r.get('extra') or '—'}\n"
            f"Responsável: {r.get('autor_id') or '—'}"
            for r in rows
        )
        card = embed_card(section="Registro policial", title="🚓 Histórico policial", description=(
            f"{mention_character(key)} • {rg.get('nome', '—')}\n"
            f"RG: `{rg['numero']}` • CPF RP: `{rg.get('cpf') or 'RG antigo'}`\n"
            f"Total de registros: {len(rows)}"
        ))
        await interaction.edit_original_response(embed=card, attachments=[
            discord.File(io.BytesIO(text.encode()), filename="historico-policial.txt")
        ] if rows else [])

    @policial.command(name="procurados", description="Lista procurados e mandados ativos")
    async def wanted(self, interaction: discord.Interaction):
        if not await self.allow(interaction):
            return
        await interaction.response.defer(ephemeral=True)
        state = await self.store.read()
        rows = []
        for r in police_section(state)["registros"].values():
            rg = state["rgs"].get(str(r.get("uid")))
            if (r.get("tipo") in {"mandado", "procurado"} and r.get("situacao") == "ativo" and
                    eligible(rg) and rg["numero"] == r.get("rg_numero")):
                rows.append(f"{mention_character(str(r['uid']))} — {r['id']} — {TYPES[r['tipo']]} — {r['descricao'][:80]}")
        await self.audit(interaction, "Consulta de procurados", {})
        if not rows:
            return await interaction.edit_original_response(content="Não há procurados com registros ativos.")
        await interaction.edit_original_response(content=f"🚨 {len(rows)} registro(s) ativo(s).", attachments=[
            discord.File(io.BytesIO("\n".join(rows).encode()), filename="procurados_rp.txt"),
        ])

    @policial.command(name="financeiro", description="Comunicados e extratos autorizados PC/PF")
    async def financial(self, interaction: discord.Interaction):
        cog = self.bot.get_cog("Economy")
        if not cog:
            log.error("Inteligência financeira indisponível: cog Economy não carregado.")
            return await interaction.response.send_message("Central financeira indisponível.", ephemeral=True)
        await cog.police_panel(interaction)

    @policial.command(name="registrar", description="Registra ocorrência policial")
    @app_commands.choices(personagem=SLOTS, tipo=[app_commands.Choice(name=name, value=kind) for kind, name in TYPES.items()])
    async def register(self, interaction: discord.Interaction, pessoa: discord.User, tipo: str, personagem: int | None = None):
        if not await self.allow(interaction):
            return
        records = (await self.store.read())["rgs"]
        try:
            key = choose_slot(records, pessoa.id, personagem)
            rg = records.get(key)
            if not eligible(rg) or tipo not in TYPES:
                raise CharacterError("RG aprovado ou tipo de ocorrência indisponível.")
        except CharacterError as error:
            return await interaction.response.send_message(str(error), ephemeral=True)
        await interaction.response.send_modal(PoliceModal(self, key, rg["numero"], tipo))

    @policial.command(name="editar", description="Edita registro policial")
    @app_commands.describe(codigo="Ex.: POL000001")
    async def edit(self, interaction: discord.Interaction, codigo: str):
        if not await self.allow(interaction):
            return
        try:
            row, rg = record_for(await self.store.read(), codigo)
            if row["tipo"] not in TYPES:
                raise CharacterError("Tipo antigo de registro indisponível para edição.")
        except CharacterError as error:
            return await interaction.response.send_message(str(error), ephemeral=True)
        await interaction.response.send_modal(PoliceModal(self, str(row["uid"]), rg["numero"], row["tipo"], row))

    @policial.command(name="excluir", description="Exclui registro policial")
    @app_commands.describe(codigo="Código do registro")
    async def delete(self, interaction: discord.Interaction, codigo: str):
        if not await self.allow(interaction):
            return
        try:
            row, _ = record_for(await self.store.read(), codigo)
        except CharacterError as error:
            return await interaction.response.send_message(str(error), ephemeral=True)
        await interaction.response.send_message(
            f"Confirma a exclusão permanente de **{row['id']}**?",
            view=PoliceDelete(self, interaction.user.id, row), ephemeral=True,
        )

    @policial.command(name="sincronizar", description="Sincroniza publicação de multa ou prisão")
    @app_commands.describe(codigo="Código do registro")
    async def synchronize(self, interaction: discord.Interaction, codigo: str):
        if not await self.allow(interaction):
            return
        await interaction.response.defer(ephemeral=True)
        try:
            row, _ = record_for(await self.store.read(), codigo)
        except CharacterError as error:
            return await interaction.edit_original_response(content=str(error))
        await self.audit(interaction, "Sincronização de publicação policial", row)
        if row["tipo"] not in PUBLIC_CHANNELS:
            return await interaction.edit_original_response(content="Esse registro é privado e não usa canal.")
        ok = await self.try_publish(row["id"])
        await interaction.edit_original_response(content="Publicação sincronizada." if ok else "Publicação pendente.")

    async def find_post(self, channel, row):
        if row.get("mensagem_id"):
            try:
                return await channel.fetch_message(int(row["mensagem_id"]))
            except discord.NotFound:
                pass
        async for message in channel.history(limit=250):
            if message.author.id == self.bot.user.id and any(
                f"• {row['id']} •" in (embed.footer.text or "") for embed in message.embeds
            ):
                return message
        return None

    async def try_publish(self, code):
        async with self.publish_lock:
            try:
                row, rg = record_for(await self.store.read(), code)
                channel_id = PUBLIC_CHANNELS.get(row["tipo"])
                if not channel_id:
                    return True
                channel = await self.bot.fetch_channel(channel_id)
                message = await self.find_post(channel, row)
                card = public_embed(row, rg)
                if message:
                    await message.edit(embed=card, allowed_mentions=discord.AllowedMentions.none())
                else:
                    message = await channel.send(embed=card, allowed_mentions=discord.AllowedMentions.none())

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
