import asyncio
import io
import re
from uuid import uuid4

import discord
from discord import app_commands
from discord.ext import commands, tasks

from ..config import GUILD_ID, RG_REVIEW_ROLE, STAFF_ROLES
from ..presentation import ACCENTS, display_time, embed_card
from ..runtime_logging import LOG, LoggedModal, LoggedView
from ..storage import MySQLStorage
from .rg_photo import MAX_BYTES, timestamp
from .whitelist import respond

DISCIPLINE_ROLES = (
    STAFF_ROLES - {1531410607939649568, 1531410769223221289}
) | {1530234372370993355, 1518606544348909710, 1529658692004479127, 1529614749082456104, 1570076982635667476}
TYPES = {
    "verbal": "Advertência verbal", "escrita": "Advertência escrita",
    "suspensao": "Suspensão", "banimento": "Comunicado de banimento", "expulsao": "Expulsão temporária (legado)",
}


def disciplinary_access(interaction):
    return interaction.guild_id == GUILD_ID and any(
        role.id in DISCIPLINE_ROLES for role in getattr(interaction.user, "roles", ())
    )


def management_access(interaction):
    return has_rules(interaction, STAFF_ROLES | DISCIPLINE_ROLES | {RG_REVIEW_ROLE})


def visible_history(data, owner):
    records = [
        record for record in data.get("disciplina", {}).get("registros", {}).values()
        if str(record.get("alvo")) == str(owner)
    ]
    records.sort(key=lambda record: record.get("criadoEm") or 0, reverse=True)
    old = data.get("punicoes", {}).get(str(owner), [])
    return records, old if isinstance(old, list) else []


def status(record):
    for field, label in (("revogada", "Revogada"), ("arquivada", "Arquivada"), ("encerradaEm", "Cumprida")):
        if record.get(field):
            return label
    return {"erro": "Falha na aplicação", "preparando": "Em processamento"}.get(record.get("estado"), "Ativa")


def penalty_label(record):
    if record.get("tipo") == "banimento" and not record.get("duracaoMs"):
        return "Banimento permanente (legado)"
    return TYPES.get(record.get("tipo"), "Punição")


def written_quantity(record):
    value = record.get("quantidade")
    return value if type(value) is int and 1 <= value <= 4 else 1


class HistoryView(LoggedView):
    def __init__(self, cog, viewer, person, rows, page=0):
        super().__init__(timeout=300)
        self.cog, self.viewer, self.person, self.page = cog, viewer, person, page
        if rows:
            options = [
                discord.SelectOption(
                    label=f"{record['id']} • {penalty_label(record)}"[:100],
                    description=str(record.get("motivo") or "—")[:100], value=str(record["id"]),
                )
                for record in rows
            ]
            select = discord.ui.Select(placeholder="Consultar registro", options=options)
            select.callback = self.detail
            self.select = select
            self.add_item(select)

    async def interaction_check(self, interaction):
        if interaction.user.id == self.viewer and management_access(interaction):
            return True
        await interaction.response.send_message("Histórico restrito à staff que abriu a consulta.", ephemeral=True)
        return False

    async def detail(self, interaction):
        rows, _ = visible_history(await self.cog.store.read(), self.person)
        record = next((item for item in rows if str(item.get("id")) == self.select.values[0]), None)
        if not record:
            return await interaction.response.send_message("Registro indisponível.", ephemeral=True)
        member = interaction.guild.get_member(int(record["alvo"]))
        embed = punishment_card(record, member.display_avatar.url if member else None)
        files = []
        for evidence in record.get("evidencias", [])[:8]:
            if evidence.startswith("arquivo:"):
                name = evidence[8:]
                if data := await self.cog.store.read_attachment("prova:" + name):
                    files.append(discord.File(io.BytesIO(data), filename=name))
            elif evidence.startswith(("https://", "http://")):
                embed.add_field(name="Prova", value=evidence[:1000], inline=False)
        await interaction.response.send_message(embed=embed, files=files, ephemeral=True)

    @discord.ui.button(label="Anterior", style=discord.ButtonStyle.secondary)
    async def previous(self, interaction, _):
        await self.cog.render(interaction, self.person, self.page - 1, update=True)

    @discord.ui.button(label="Próxima", style=discord.ButtonStyle.secondary)
    async def next(self, interaction, _):
        await self.cog.render(interaction, self.person, self.page + 1, update=True)


class Discipline(commands.Cog):
    def __init__(self, bot: commands.Bot, store: MySQLStorage):
        self.bot, self.store = bot, store
        self.lock = asyncio.Lock()
        self.duration_waiters = set()

    async def cog_load(self):
        self.reconcile.start()

    def cog_unload(self):
        self.reconcile.cancel()

    async def render(self, interaction, owner, page, update=False):
        rows, old = visible_history(await self.store.read(), owner)
        pages = max(1, (len(rows) + 19) // 20)
        page = max(0, min(page, pages - 1))
        current = rows[page * 20:(page + 1) * 20]
        active = sum(
            written_quantity(row) for row in rows if row.get("tipo") == "escrita"
            and row.get("estado") == "ativa" and not row.get("arquivada") and not row.get("revogada")
        )
        lines = [f"**{record['id']}** — {penalty_label(record)} • {status(record)}" for record in current]
        embed = embed_card(section="Registro disciplinar", title="Histórico Disciplinar", description=(
            f"**Jogador:** <@{owner}>\n**Advertências escritas ativas:** {active}/4\n"
            f"**Registros novos:** {len(rows)}\n**Advertências antigas:** {len(old)}\n\n"
            + ("\n".join(lines) if lines else "Nenhum registro.")
        ))
        embed.set_footer(text=f"Página {page + 1}/{pages}")
        view = HistoryView(self, interaction.user.id, owner, current, page)
        view.previous.disabled = page == 0
        view.next.disabled = page == pages - 1
        if old:
            filename = "advertencias-legadas.txt"
            text = "\n\n".join(
                f"Registro #{index}\n{entry.get('motivo') or 'Advertência antiga'}"
                for index, entry in enumerate(old, 1) if isinstance(entry, dict)
            )
            files = [discord.File(io.BytesIO(text.encode()), filename=filename)]
        else:
            files = []
        if update:
            await interaction.response.edit_message(embed=embed, view=view)
        else:
            await interaction.edit_original_response(embed=embed, view=view, attachments=files)

    @app_commands.guilds(discord.Object(id=GUILD_ID))
    @app_commands.default_permissions()
    @app_commands.command(name="historico", description="Consultar histórico disciplinar (somente staff)")
    @app_commands.describe(pessoa="Selecione o jogador")
    async def history(self, interaction: discord.Interaction, pessoa: discord.User):
        if not management_access(interaction):
            return await interaction.response.send_message(
                "Você não possui um cargo autorizado para o Sistema Disciplinar.", ephemeral=True,
            )
        await interaction.response.defer(ephemeral=True)
        await self.render(interaction, pessoa.id, 0)

    async def dashboard(self, interaction):
        if not management_access(interaction):
            return await respond(interaction, "Acesso disciplinar negado.")
        records = (await self.store.read()).get("disciplina", {}).get("registros", {})
        card = embed_card(section="Registro disciplinar", title="⚖️ Central de punições",
                          description="Registros oficiais da equipe de moderação.")
        for label in ("Ativa", "Arquivada", "Revogada", "Cumprida"):
            card.add_field(name=label, value=str(sum(status(row) == label for row in records.values())))
        view = DisciplinePanel(self, interaction.user.id, can_apply=disciplinary_access(interaction))
        await interaction.response.send_message(embed=card, view=view, ephemeral=True)

    async def confirm_penalty(self, interaction, expected, evidence_files):
        if not allowed_type(interaction, expected["tipo"]):
            return await respond(interaction, "Seu cargo não permite esta penalidade.")
        await interaction.response.defer(ephemeral=True)
        async with self.lock:
            if expected["tipo"] == "suspensao":
                target = await interaction.guild.fetch_member(int(expected["alvo"]))
                role = interaction.guild.get_role(SUSPENDED)
                if not role or target.get_role(SUSPENDED) or target.top_role >= interaction.guild.me.top_role:
                    return await respond(interaction, "Confira o cargo Suspenso e a hierarquia do membro.")
            locations = []
            try:
                for name, content in evidence_files:
                    await self.store.save_attachment("prova:" + name, content)
                    locations.append("arquivo:" + name)
                def save(state):
                    section = discipline(state)
                    written = [
                        item for item in section["registros"].values()
                        if str(item["alvo"]) == expected["alvo"] and item["tipo"] == "escrita"
                        and item["estado"] == "ativa" and not item.get("revogada") and not item.get("arquivada")
                    ]
                    if expected["tipo"] == "escrita" and sum(map(written_quantity, written)) + expected["quantidade"] > 4:
                        raise DisciplineError("O total não pode exceder quatro advertências ativas.")
                    if expected["tipo"] == "suspensao" and any(
                        str(item["alvo"]) == expected["alvo"] and item["tipo"] == "suspensao"
                        and item["estado"] in {"ativa", "preparando"} and not item.get("encerradaEm") and not item.get("revogada")
                        for item in section["registros"].values()
                    ):
                        raise DisciplineError("Já existe uma suspensão ativa para este membro.")
                    next_id = section["proximoId"] + 1
                    while f"PUN-{next_id:06d}" in section["registros"]:
                        next_id += 1
                    section["proximoId"] = next_id
                    code = f"PUN-{next_id:06d}"
                    now = timestamp()
                    row = dict(
                        **expected, id=code, responsavel=str(interaction.user.id),
                        cargo=interaction.user.top_role.name, criadoEm=now, evidencias=locations,
                        prazoEm=now+expected["duracaoMs"] if expected["duracaoMs"] else None,
                        estado="preparando" if expected["tipo"] == "suspensao" else "ativa",
                        guild=str(GUILD_ID), autor=str(interaction.user.id), mensagemPublica=None, revogada=False, arquivada=False,
                    )
                    section["registros"][code] = row
                    return row
                row = await self.store.update(save)
            except Exception as error:
                for key in locations:
                    try:
                        await self.store.remove_attachment("prova:" + key[8:])
                    except Exception:
                        LOG.exception("Falha na limpeza de uma prova após rejeição da punição.")
                if isinstance(error, DisciplineError):
                    return await respond(interaction, str(error))
                raise
            if row["tipo"] == "suspensao":
                try:
                    await target.add_roles(role, reason=f"GBRP • {row['id']}")
                except discord.HTTPException as error:
                    await self.store.update(lambda state: discipline(state)["registros"][row["id"]].update(
                        estado="erro", aplicacaoErro=f"Discord HTTP {error.status}",
                    ))
                    raise
                await self.store.update(lambda state: discipline(state)["registros"][row["id"]].update(estado="ativa"))
                row["estado"] = "ativa"
            if row["tipo"] == "escrita":
                await self.sync_warning_roles(interaction.guild, row["alvo"])
            LOG.info("[DISCIPLINA] Registrada %s | responsável=%s", row["id"], interaction.user.id)
            await self.publish_penalty(interaction.guild, row)
        await interaction.edit_original_response(
            content="Comunicado de banimento publicado."
            if row["tipo"] == "banimento" else "Punição registrada.",
            embed=punishment_card(row), view=None,
        )

    async def sync_warning_roles(self, guild, owner):
        rows, _ = visible_history(await self.store.read(), owner)
        count = min(4, sum(written_quantity(row) for row in rows if row["tipo"] == "escrita" and status(row) == "Ativa"))
        member = await guild.fetch_member(int(owner))
        markers = [guild.get_role(role) for role in WARNING_ROLES]
        if not all(markers) or member.top_role >= guild.me.top_role or any(role >= guild.me.top_role for role in markers):
            LOG.error("Cargos de advertência indisponíveis por configuração ou hierarquia | membro=%s", owner)
            return
        desired = markers[count - 1] if count else None
        if desired and desired not in member.roles:
            await member.add_roles(desired, reason="GBRP • Marcador de advertência")
        for marker in markers:
            if marker != desired and marker in member.roles:
                await member.remove_roles(marker, reason="GBRP • Atualização disciplinar")

    async def publish_penalty(self, guild, row):
        archive_id = PENALTIES_BAN if row["tipo"] in {"suspensao", "banimento", "expulsao"} else PENALTIES_WARN
        channel = guild.get_channel(archive_id) or await guild.fetch_channel(archive_id)
        member = guild.get_member(int(row["alvo"]))
        card = punishment_card(row, member.display_avatar.url if member else None)
        if row.get("mensagemPublica"):
            try:
                message = await channel.fetch_message(int(row["mensagemPublica"]))
                await message.edit(embed=card)
                return
            except discord.NotFound:
                pass
        async for message in channel.history(limit=100):
            if message.author.id == self.bot.user.id and any(
                (embed.footer.text or "").endswith(f" • {row['id']}") for embed in message.embeds
            ):
                await message.edit(embed=card)
                await self.remember_publication(row["id"], channel.id, message.id)
                return
        files = await self.proofs(row)
        message = await channel.send(embed=card, files=files)
        await self.remember_publication(row["id"], channel.id, message.id)

    async def remember_publication(self, record, channel, message):
        await self.store.update(lambda state: discipline(state)["registros"][record].update(
            canalPublico=str(channel), mensagemPublica=str(message),
        ))

    async def proofs(self, row):
        files = []
        for evidence in row.get("evidencias", []):
            if isinstance(evidence, str) and evidence.startswith("arquivo:"):
                name = evidence[8:]
                if data := await self.store.read_attachment("prova:" + name):
                    files.append(discord.File(io.BytesIO(data), filename=name))
        return files[:8]

    async def manage_form(self, interaction, action):
        if not management_access(interaction):
            return await respond(interaction, "Apenas a staff pode gerenciar punições.")
        from .economy import Form
        async def manage(i, fields):
            if not management_access(i):
                raise DisciplineError("Acesso negado.")
            async with self.lock:
                data = await self.store.read()
                code = fields["codigo"].upper()
                row = discipline(data)["registros"].get(code)
                if not row or status(row) not in {"Ativa", "Cumprida"}:
                    return await respond(i, "Punição indisponível para essa ação.")
                suspension = row["tipo"] == "suspensao" and status(row) == "Ativa"
                if action == "archive" and suspension:
                    return await respond(i, "Encerre a suspensão antes de arquivar.")
                if suspension:
                    await self.remove_suspension(i.guild, row)
                now, author = timestamp(), str(i.user.id)
                def change(state):
                    record = discipline(state)["registros"][code]
                    if action == "archive":
                        record.update(arquivada=True, arquivadaEm=now, arquivadaPor=author, motivoArquivamento=fields["motivo"])
                    else:
                        record.update(revogada=True, revogadaEm=now, revogadaPor=author, motivoRevogacao=fields["motivo"])
                    return record
                row = await self.store.update(change, backup="disciplina_" + action)
                LOG.info("[DISCIPLINA] %s | protocolo=%s | responsável=%s", action, code, author)
                if row["tipo"] == "escrita":
                    await self.sync_warning_roles(i.guild, row["alvo"])
                await self.publish_penalty(i.guild, row)
                await i.edit_original_response(embed=punishment_card(row))
        async def checked(i, fields):
            try:
                await manage(i, fields)
            except DisciplineError as error:
                await respond(i, str(error))
        await interaction.response.send_modal(Form("Gerenciar punição", (
            ("codigo", "Código do registro", 30, 1), ("motivo", "Motivo da ação", 700, 8),
        ), checked))

    @staticmethod
    async def remove_suspension(guild, row):
        try:
            member = await guild.fetch_member(int(row["alvo"]))
        except discord.NotFound:
            return
        role = guild.get_role(SUSPENDED)
        if role and member.get_role(role.id):
            await member.remove_roles(role, reason=f"GBRP • {row['id']} • encerramento")

    @tasks.loop(seconds=60)
    async def reconcile(self):
        guild = self.bot.get_guild(GUILD_ID)
        if not guild:
            return
        async with self.lock:
            current = discipline(await self.store.read())["registros"]
            for row in current.values():
                if row.get("estado") != "ativa":
                    continue
                try:
                    expires = row.get("prazoEm") or row.get("terminaEm") or row.get("encerraEm")
                    if row["tipo"] == "suspensao" and status(row) == "Ativa" and expires and expires <= timestamp():
                        await self.remove_suspension(guild, row)
                        now = timestamp()
                        await self.store.update(lambda state: discipline(state)["registros"][row["id"]].update(
                            encerradaEm=now,
                        ))
                        row["encerradaEm"] = now
                        await self.publish_penalty(guild, row)
                    elif not row.get("mensagemPublica"):
                        await self.publish_penalty(guild, row)
                except Exception:
                    LOG.exception("Falha ao reconciliar punição %s.", row.get("id"))

    @reconcile.before_loop
    async def wait_for_discord(self):
        await self.bot.wait_until_ready()


MANAGERS = {1517622790620975285, 1530234859812032532, 1529614704891138129, 1529986893121454211}
SUSPENSION_ROLES = MANAGERS | {1570077425440923699, 1529987798470492160, 1530234582639841330, 1518606544348909710}
WRITTEN_ROLES = DISCIPLINE_ROLES - {1529614749082456104, 1570076982635667476}
SUSPENDED = 1531872121561681950
WARNING_ROLES = (1531415654484152341, 1531415634875908147, 1531415597567447190, 1531415253756280966)
PENALTIES_WARN = 1529707527049187410
PENALTIES_BAN = 1529707868129984522


class DisciplineError(Exception):
    pass


def has_rules(interaction, roles):
    return interaction.guild_id == GUILD_ID and any(role.id in roles for role in getattr(interaction.user, "roles", []))


def allowed_type(interaction, kind):
    return has_rules(interaction, {
        "verbal": DISCIPLINE_ROLES, "escrita": WRITTEN_ROLES, "suspensao": SUSPENSION_ROLES, "banimento": MANAGERS,
    }.get(kind, set()))


def discipline(state):
    section = state.setdefault("disciplina", {})
    section.setdefault("registros", {})
    section.setdefault("logsPendentes", [])
    section.setdefault("proximoId", 0)
    return section


def punishment_card(record, avatar=None):
    label = status(record)
    colour = {
        "Ativa": ACCENTS["danger"], "Em processamento": ACCENTS["warning"],
        "Falha na aplicação": ACCENTS["danger"], "Cumprida": ACCENTS["success"],
    }.get(label, ACCENTS["neutral"])
    card = embed_card(section="Registro disciplinar", title=f"⚖️ PUNIÇÃO DISCIPLINAR • {record['id']}",
                      protocol=record["id"], description="Registro oficial da equipe de moderação.",
                      colour=colour, thumbnail=avatar)
    for name, value, inline in (
        ("🆔 ID da punição", f"`{record['id']}`", False),
        ("📌 Situação", f"**{label.upper()}**", True),
        ("⚖️ Penalidade", penalty_label(record), True),
        ("📅 Aplicada em", display_time(record.get("criadoEm")), True),
        ("👤 Membro", f"<@{record.get('alvo')}>\nID: `{record.get('alvo')}`", True),
        ("🛡️ Responsável", f"<@{record.get('responsavel')}>", True),
        ("📋 Motivo", str(record.get("motivo") or "—")[:1000], False),
    ):
        card.add_field(name=name, value=value, inline=inline)
    if record.get("tipo") == "banimento" and record.get("duracaoMs"):
        card.add_field(name="⏳ Duração comunicada", value=f"**{record.get('duracao') or 'Temporário'}**")
        if record.get("prazoEm"):
            card.add_field(name="Prazo final", value=display_time(record["prazoEm"]))
    if record.get("tipo") == "escrita":
        card.add_field(name="📝 Quantidade", value=str(written_quantity(record)))
    if record.get("evidencias"):
        values = [f"[Visualizar prova {i}]({value})" if value.startswith(("http://", "https://"))
                  else f"Prova {i} • anexo do registro"
                  for i, value in enumerate(record["evidencias"][:8], 1) if isinstance(value, str)]
        card.add_field(name="📎 Provas", value="\n".join(values)[:1000] or "—", inline=False)
    card.set_footer(text=f"Gramado Brasil Roleplay • Registro disciplinar • {record['id']}")
    return card


def evidence_type(blob):
    from .rg_photo import CampaignError, image_ext
    try:
        return image_ext(blob)
    except CampaignError:
        if len(blob) >= 12 and blob[4:8] == b"ftyp":
            return ".mp4"
        if blob.startswith(b"\x1a\x45\xdf\xa3"):
            return ".webm"
        raise DisciplineError("Use PNG, JPG, GIF, WEBP, MP4 ou WEBM.") from None


BAN_PRESETS = (1, 2, 3, 7)
DAY_MS = 86_400_000
DURATION_WORDS = {
    "um": 1, "uma": 1, "dois": 2, "duas": 2, "três": 3, "tres": 3, "quatro": 4,
    "cinco": 5, "seis": 6, "sete": 7, "oito": 8, "nove": 9, "dez": 10,
}


def ban_duration(text):
    match = re.fullmatch(
        r"([1-9][0-9]{0,3}|[a-zê]+)\s*(d|dias?|s|semanas?|m|m[eê]s|meses)",
        text.strip().casefold(),
    )
    if not match:
        raise DisciplineError("Use uma duração como 7d, 2s, 1m, 7 dias ou duas semanas.")
    number, unit = match.groups()
    amount = int(number) if number.isascii() and number.isdecimal() else DURATION_WORDS.get(number)
    if not amount:
        raise DisciplineError("Informe uma quantidade válida de dias, semanas ou meses.")
    if unit.startswith("s"):
        multiplier, singular, plural = 7, "semana", "semanas"
    elif unit.startswith("m"):
        multiplier, singular, plural = 30, "mês", "meses"
    else:
        multiplier, singular, plural = 1, "dia", "dias"
    return amount * multiplier * DAY_MS, f"{amount} {singular if amount == 1 else plural}"


class ApplyModal(LoggedModal):
    def __init__(self, cog, member, kind):
        super().__init__(title="Relatório disciplinar GBRP", timeout=300)
        self.cog, self.member, self.kind = cog, member, kind
        self.reason = discord.ui.TextInput(max_length=700, min_length=8, style=discord.TextStyle.paragraph)
        self.add_item(discord.ui.Label(text="Infração e motivo", component=self.reason))
        self.extra = None
        self.selection = None
        if kind == "suspensao":
            self.extra = discord.ui.TextInput(max_length=20)
            self.add_item(discord.ui.Label(text="Duração (ex.: 12 horas, 3 dias)", component=self.extra))
        elif kind == "escrita":
            self.selection = discord.ui.Select(options=[
                discord.SelectOption(label=str(amount), value=str(amount)) for amount in (1, 2, 3, 4)
            ])
            self.add_item(discord.ui.Label(text="Quantidade", component=self.selection))
        elif kind == "banimento":
            self.selection = discord.ui.Select(options=[
                *(discord.SelectOption(label=f"{days} {'dia' if days == 1 else 'dias'}", value=str(days)) for days in BAN_PRESETS),
                discord.SelectOption(label="Escolha quantos dias", value="personalizado"),
            ])
            self.add_item(discord.ui.Label(text="Duração do banimento", component=self.selection))
            self.extra = discord.ui.TextInput(
                required=False, max_length=40, placeholder="7d, 2s, 1m, 7 dias… ou digite no chat depois",
            )
            self.add_item(discord.ui.Label(text="Prazo personalizado (opcional)", component=self.extra))
        self.files = discord.ui.FileUpload(required=True, min_values=1, max_values=8)
        self.add_item(discord.ui.Label(text="Provas (imagens e vídeos, até 8 MB no total)", component=self.files))

    async def on_submit(self, interaction):
        if not allowed_type(interaction, self.kind):
            return await respond(interaction, "Acesso disciplinar negado.")
        await interaction.response.defer(ephemeral=True, thinking=True)
        try:
            await self.preview(interaction)
        except DisciplineError as error:
            await respond(interaction, str(error))

    async def preview(self, interaction):
        total = sum(item.size for item in self.files.values)
        if not 0 < total <= MAX_BYTES:
            raise DisciplineError("Anexe provas de até 8 MB no total.")
        duration, duration_label, quantity = 0, None, 1
        if self.kind == "suspensao":
            match = re.fullmatch(r"(\d{1,4})\s*(h|hora|horas|d|dia|dias)", self.extra.value.strip().lower())
            hours = int(match[1]) * (24 if match[2].startswith("d") else 1) if match else 0
            if not 1 <= hours <= 8760:
                raise DisciplineError("Informe entre 1 hora e 365 dias.")
            duration = hours * 3_600_000
        if self.kind == "escrita":
            raw = next(iter(self.selection.values), "")
            if raw not in {"1", "2", "3", "4"}:
                raise DisciplineError("Selecione uma quantidade de 1 a 4.")
            quantity = int(raw)
        elif self.kind == "banimento":
            raw = next(iter(self.selection.values), "")
            if raw == "personalizado":
                value = self.extra.value.strip() or await self.read_duration_in_chat(interaction)
            elif raw in {str(days) for days in BAN_PRESETS}:
                value = f"{raw}d"
            else:
                raise DisciplineError("Selecione a duração do banimento.")
            duration, duration_label = ban_duration(value)
        proof = []
        for item in self.files.values:
            payload = await item.read()
            if len(payload) != item.size:
                raise DisciplineError("Uma das provas está incompleta.")
            proof.append((uuid4().hex + evidence_type(payload), payload))
        reason = self.reason.value.strip()
        if len(reason) < 8:
            raise DisciplineError("Informe um motivo com pelo menos 8 caracteres.")
        expected = dict(alvo=str(self.member.id), tipo=self.kind, motivo=reason,
                        quantidade=quantity, duracaoMs=duration)
        if duration_label:
            expected["duracao"] = duration_label
        view = LoggedView(timeout=180)
        button = discord.ui.Button(
            label="Confirmar e publicar" if self.kind == "banimento" else "Confirmar punição",
            style=discord.ButtonStyle.danger,
        )
        owner = interaction.user.id
        async def confirm(i):
            if i.user.id != owner or not allowed_type(i, self.kind) or view.is_finished():
                return await respond(i, "Confirmação indisponível.")
            view.stop()
            await self.cog.confirm_penalty(i, expected, proof)
        button.callback = confirm
        view.add_item(button)

        async def cancel(i):
            if i.user.id != owner or view.is_finished():
                return await respond(i, "Confirmação indisponível.")
            view.stop()
            await i.response.edit_message(content="Publicação cancelada.", embed=None, view=None)

        cancel_button = discord.ui.Button(label="Cancelar", style=discord.ButtonStyle.secondary)
        cancel_button.callback = cancel
        view.add_item(cancel_button)
        detail = f"**Duração:** {duration_label}\n" if duration_label else (
            f"**Quantidade:** {quantity}\n" if self.kind == "escrita" else ""
        )
        await interaction.edit_original_response(content=None, embed=embed_card(
            section="Registro disciplinar", title="Confirmar publicação" if duration_label else "Confirmar punição",
            description=f"**Membro:** <@{self.member.id}>\n**Penalidade:** {TYPES[self.kind]}\n"
                        f"{detail}**Motivo:** {expected['motivo']}\n**Provas anexadas:** {len(proof)}",
        ), view=view)

    async def read_duration_in_chat(self, interaction):
        key = interaction.user.id, interaction.channel_id
        if key in self.cog.duration_waiters:
            raise DisciplineError("Já há um comunicado aguardando sua duração neste canal.")
        self.cog.duration_waiters.add(key)
        try:
            def same_channel(message):
                if (message.author.id, message.channel.id) != key:
                    return False
                try:
                    ban_duration(message.content)
                except DisciplineError:
                    return False
                return True

            waiter = asyncio.create_task(self.cog.bot.wait_for("message", check=same_channel, timeout=60))
            try:
                await respond(interaction, "Informe a duração neste chat em até 60 segundos. Ex.: `7d`, `2s` ou `1 mês`.")
                message = await waiter
            except TimeoutError:
                raise DisciplineError("Tempo esgotado. Abra o formulário novamente para informar a duração.") from None
            finally:
                if not waiter.done():
                    waiter.cancel()
            return message.content
        finally:
            self.cog.duration_waiters.discard(key)


class DisciplinePanel(LoggedView):
    def __init__(self, cog, owner, can_apply):
        super().__init__(timeout=300)
        self.cog, self.owner = cog, owner
        self.begin.disabled = not can_apply

    async def interaction_check(self, interaction):
        if interaction.user.id == self.owner and management_access(interaction):
            return True
        await respond(interaction, "Painel de outra pessoa ou sem permissão.")
        return False

    @discord.ui.button(label="Aplicar punição", style=discord.ButtonStyle.primary)
    async def begin(self, interaction, _):
        if not disciplinary_access(interaction):
            return await respond(interaction, "Seu cargo não pode aplicar punições.")
        view = LoggedView(timeout=300)
        control = discord.ui.UserSelect(placeholder="Selecione o membro")
        async def member_selected(i):
            if i.user.id != self.owner or not disciplinary_access(i):
                return await respond(i, "Acesso negado.")
            member = control.values[0]
            if member.bot or member.id == i.user.id:
                return await respond(i, "Escolha outro membro.")
            kinds = [kind for kind in TYPES if allowed_type(i, kind)]
            choose = discord.ui.Select(placeholder="Selecione a penalidade", options=[
                discord.SelectOption(label=TYPES[kind], value=kind) for kind in kinds
            ])
            selection = LoggedView(timeout=300)
            async def type_selected(j):
                if j.user.id != self.owner or not allowed_type(j, choose.values[0]):
                    return await respond(j, "Acesso negado.")
                await j.response.send_modal(ApplyModal(self.cog, member, choose.values[0]))
            choose.callback = type_selected
            selection.add_item(choose)
            await i.response.edit_message(content="Selecione a penalidade.", view=selection)
        control.callback = member_selected
        view.add_item(control)
        await interaction.response.send_message("Escolha o membro para o novo registro.", view=view, ephemeral=True)

    @discord.ui.button(label="Histórico de punições", emoji="📚", style=discord.ButtonStyle.secondary)
    async def history(self, interaction, _):
        view = LoggedView(timeout=300)
        control = discord.ui.UserSelect(placeholder="Selecione o membro para consultar")

        async def member_selected(i):
            if i.user.id != self.owner or not management_access(i):
                return await respond(i, "Histórico restrito à staff que abriu a consulta.")
            await i.response.defer(ephemeral=True, thinking=True)
            await self.cog.render(i, control.values[0].id, 0)

        control.callback = member_selected
        view.add_item(control)
        await interaction.response.send_message("Selecione o membro cujo histórico deseja consultar.", view=view, ephemeral=True)

    @discord.ui.button(label="Revogar", style=discord.ButtonStyle.danger)
    async def revoke(self, interaction, _):
        await self.cog.manage_form(interaction, "revoke")

    @discord.ui.button(label="Arquivar")
    async def archive(self, interaction, _):
        await self.cog.manage_form(interaction, "archive")
