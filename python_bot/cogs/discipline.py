import asyncio
import io
import re
from contextlib import ExitStack, asynccontextmanager
from tempfile import TemporaryFile

import discord
from discord import app_commands
from discord.ext import commands, tasks

from ..config import GUILD_ID, RG_REVIEW_ROLE, STAFF_ROLES
from ..panel_ui import send_panel
from ..presentation import ACCENTS, display_time, embed_card
from ..runtime_logging import LOG, LoggedModal, LoggedView
from ..storage import MySQLStorage
from .discipline_evidence import DisciplineError, EvidenceInbox, INLINE_LINK_LENGTH, MAX_PROOFS, display_filename
from .rg_photo import timestamp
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
        await interaction.response.defer(ephemeral=True, thinking=True)
        rows, _ = visible_history(await self.cog.store.read(), self.person)
        record = next((item for item in rows if str(item.get("id")) == self.select.values[0]), None)
        if not record:
            return await respond(interaction, "Registro indisponível.")
        member = interaction.guild.get_member(int(record["alvo"]))
        embed = punishment_card(record, member.display_avatar.url if member else None)
        downloads = EvidenceDownloads(self.cog, self.viewer, record) if record.get("evidenciasTamanhos") else None
        async with self.cog.proofs(record, upload_budget(interaction)) as files:
            await send_panel(interaction, embed, downloads, files=files)

    @discord.ui.button(label="Anterior", emoji="⬅️", style=discord.ButtonStyle.secondary)
    async def previous(self, interaction, _):
        await self.cog.render(interaction, self.person, self.page - 1, update=True)

    @discord.ui.button(label="Próxima", emoji="➡️", style=discord.ButtonStyle.secondary)
    async def next(self, interaction, _):
        await self.cog.render(interaction, self.person, self.page + 1, update=True)


def upload_budget(destination):
    # Leave room for multipart overhead under Discord's 25 MiB request limit.
    return min(destination.filesize_limit, 24 * 1024 * 1024)


class EvidenceDownloads(LoggedView):
    def __init__(self, cog, viewer, row, *, name=None, part=0, budget=None):
        super().__init__(timeout=300)
        self.cog, self.viewer, self.row = cog, viewer, row
        if name is None:
            select = discord.ui.Select(placeholder="Baixar prova do MySQL", options=[
                discord.SelectOption(label=display_filename(key), value=key)
                for key in row["evidenciasTamanhos"]
            ])

            async def choose(i):
                await self.send_part(i, select.values[0], 0)

            select.callback = choose
            self.add_item(select)
        else:
            for label, target in (("Parte anterior", part - 1), ("Próxima parte", part + 1)):
                disabled = target < 0 or target * budget >= row["evidenciasTamanhos"][name]
                button = discord.ui.Button(label=label, emoji="⬅️" if target < part else "➡️", disabled=disabled)

                async def download(i, target=target):
                    await self.send_part(i, name, target, budget=budget)

                button.callback = download
                self.add_item(button)

    async def interaction_check(self, interaction):
        if interaction.user.id == self.viewer and management_access(interaction):
            return True
        await interaction.response.send_message("Acesso às provas restrito à staff autorizada.", ephemeral=True)
        return False

    async def send_part(self, interaction, name, part, *, budget=None):
        size = self.row["evidenciasTamanhos"].get(name)
        current_budget = upload_budget(interaction)
        if budget and budget > current_budget:
            return await interaction.response.send_message(
                "O limite de upload do servidor mudou. Selecione a prova novamente para baixar as partes.",
                ephemeral=True,
            )
        budget = budget or current_budget
        if not size or part < 0 or part * budget >= size:
            return await interaction.response.send_message("Parte indisponível.", ephemeral=True)
        await interaction.response.defer(ephemeral=True, thinking=True)
        start, end = part * budget, min((part + 1) * budget, size)
        total = (size + budget - 1) // budget
        filename = display_filename(name)
        with ExitStack() as stack:
            stream = stack.enter_context(TemporaryFile())
            if not await self.cog.store.copy_attachment_range("prova:" + name, stream, start, end):
                LOG.error("[DISCIPLINA] Trecho da prova ausente | registro=%s | arquivo=%s", self.row["id"], name)
                return await respond(interaction, "Esta prova está indisponível no banco.")
            stream.seek(0)
            view, content, upload_name = None, None, filename
            if total > 1:
                view = EvidenceDownloads(self.cog, self.viewer, self.row, name=name, part=part, budget=budget)
                content = (
                    f"`{filename}` • Parte {part + 1}/{total}\n"
                    "Baixe todas as partes. Para recuperar o arquivo original, junte-as em modo binário na ordem numérica."
                )
                upload_name = f"{filename}.parte-{part + 1:04}"
            file = discord.File(stream, upload_name)
            stack.callback(file.close)
            card = embed_card(section="Registro disciplinar", title="📎 Prova do registro",
                              protocol=self.row.get("id"), description=content)
            await send_panel(interaction, card, view, files=[file])


class Discipline(commands.Cog):
    def __init__(self, bot: commands.Bot, store: MySQLStorage):
        self.bot, self.store = bot, store
        self.lock = asyncio.Lock()
        self.duration_waiters = set()
        self.evidence = EvidenceInbox(self)

    async def cog_load(self):
        self.reconcile.start()

    def cog_unload(self):
        self.reconcile.cancel()
        for draft in list(self.evidence.drafts.values()):
            if not draft.lock.locked():
                self.evidence.discard(draft)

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
        await send_panel(interaction, embed, view, edit=update, files=files)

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

    async def dashboard(self, interaction, *, edit=False):
        if not management_access(interaction):
            return await respond(interaction, "Acesso disciplinar negado.")
        records = (await self.store.read()).get("disciplina", {}).get("registros", {})
        card = embed_card(section="Registro disciplinar", title="⚖️ Central de punições", colour=0x285C82,
                          description="## Visão geral\nAcompanhe as punições e consulte o histórico por membro.")
        for label in ("Ativa", "Arquivada", "Revogada", "Cumprida"):
            card.add_field(name=label, value=str(sum(status(row) == label for row in records.values())))
        card.add_field(name="Gerenciamento • Provas e protocolo", value="As provas de novos registros são recebidas na DM do bot. "
                       "Para revogar ou arquivar, use o protocolo exibido no histórico.", inline=False)
        view = DisciplinePanel(self, interaction.user.id, can_apply=disciplinary_access(interaction))
        card.set_footer(text="Gramado Brasil Roleplay • Sistema disciplinar")
        await send_panel(interaction, card, view, edit=edit)

    @commands.Cog.listener()
    async def on_message(self, message):
        rg_photo = self.bot.get_cog("RGPhoto")
        if not rg_photo or not rg_photo.captures_upload(message):
            await self.evidence.receive(message)

    async def confirm_penalty(self, owner, expected, evidence_files, evidence_links):
        guild = self.bot.get_guild(GUILD_ID)
        if guild is None:
            raise DisciplineError("O servidor GBRP está indisponível. Tente novamente.")
        if not evidence_files and not evidence_links:
            raise DisciplineError("Envie pelo menos uma prova antes de confirmar.")

        locations = [*evidence_links, *(f"arquivo:{item.name}" for item in evidence_files)]
        attachments = {f"prova:{item.name}": item.data for item in evidence_files}
        evidence_sizes = {item.name: item.size for item in evidence_files}

        async with self.lock:
            try:
                moderator = await guild.fetch_member(owner)
            except discord.NotFound:
                raise DisciplineError("Seu acesso ao servidor GBRP não está mais ativo.") from None
            if not may_apply(moderator, expected["tipo"]):
                raise DisciplineError("Seu cargo atual não permite esta penalidade.")
            if expected["tipo"] == "suspensao":
                try:
                    target = await guild.fetch_member(int(expected["alvo"]))
                except discord.NotFound:
                    raise DisciplineError("O membro não está mais no servidor.") from None
                role = guild.get_role(SUSPENDED)
                if not role or target.get_role(SUSPENDED) or target.top_role >= guild.me.top_role:
                    raise DisciplineError("Confira o cargo Suspenso e a hierarquia do membro.")

            def save(state):
                section = discipline(state)
                records = section["registros"]
                reference = expected.get("rascunhoDM")
                if reference:
                    previous = next((item for item in records.values() if item.get("rascunhoDM") == reference), None)
                    if previous:
                        raise DisciplineError(f"Este rascunho já foi registrado como `{previous['id']}`.")
                if expected["tipo"] == "escrita":
                    written = sum(
                        written_quantity(item) for item in records.values()
                        if str(item.get("alvo")) == expected["alvo"] and item.get("tipo") == "escrita"
                        and item.get("estado") == "ativa" and status(item) == "Ativa"
                    )
                    if written + expected["quantidade"] > 4:
                        raise DisciplineError("O total não pode exceder quatro advertências ativas.")
                if expected["tipo"] == "suspensao" and any(
                    str(item.get("alvo")) == expected["alvo"] and item.get("tipo") == "suspensao"
                    and status(item) in {"Ativa", "Em processamento"} for item in records.values()
                ):
                    raise DisciplineError("Já existe uma suspensão ativa para este membro.")
                next_id = section["proximoId"] + 1
                while f"PUN-{next_id:06d}" in records:
                    next_id += 1
                section["proximoId"] = next_id
                code = f"PUN-{next_id:06d}"
                now = timestamp()
                row = dict(
                    **expected, id=code, responsavel=str(owner), cargo=moderator.top_role.name,
                    criadoEm=now, evidencias=locations, evidenciasTamanhos=evidence_sizes,
                    prazoEm=now + expected["duracaoMs"] if expected["duracaoMs"] else None,
                    estado="preparando" if expected["tipo"] == "suspensao" else "ativa",
                    guild=str(GUILD_ID), autor=str(owner), mensagemPublica=None, revogada=False, arquivada=False,
                )
                records[code] = row
                return row

            row = await self.store.update(save, attachments=attachments)
            LOG.info("[DISCIPLINA] Registrada %s | responsável=%s", row["id"], owner)
            if row["tipo"] == "suspensao":
                try:
                    await target.add_roles(role, reason=f"GBRP • {row['id']}")
                except discord.HTTPException as error:
                    failure = f"Discord HTTP {error.status}"
                    await self.store.update(lambda state: discipline(state)["registros"][row["id"]].update(
                        estado="erro", aplicacaoErro=failure,
                    ))
                    LOG.exception("Falha ao aplicar suspensão %s.", row["id"])
                    return row, "O registro e as provas foram salvos. O Discord recusou a aplicação da suspensão."
                await self.store.update(lambda state: discipline(state)["registros"][row["id"]].update(estado="ativa"))
                row["estado"] = "ativa"
            if row["tipo"] == "escrita":
                try:
                    await self.sync_warning_roles(guild, row["alvo"])
                except discord.HTTPException:
                    LOG.exception("Falha ao atualizar marcadores de advertência de %s.", row["id"])
            try:
                await self.publish_penalty(guild, row)
            except discord.HTTPException:
                LOG.exception("Falha ao publicar punição %s.", row["id"])
                return row, "Punição e provas salvas. O bot tentará publicar no canal disciplinar novamente."
        return row, "Comunicado de banimento publicado." if row["tipo"] == "banimento" else "Punição registrada e publicada."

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
        async with self.proofs(row, upload_budget(guild)) as files:
            message = await channel.send(embed=card, files=files, allowed_mentions=discord.AllowedMentions.none())
        await self.remember_publication(row["id"], channel.id, message.id)

    async def remember_publication(self, record, channel, message):
        await self.store.update(lambda state: discipline(state)["registros"][record].update(
            canalPublico=str(channel), mensagemPublica=str(message),
        ))

    @asynccontextmanager
    async def proofs(self, row, remaining):
        files, long_links = [], []
        with ExitStack() as stack:
            def attach(stream, filename):
                file = discord.File(stream, filename=filename)
                stack.callback(file.close)
                files.append(file)

            for evidence in (row.get("evidencias") or [])[:MAX_PROOFS]:
                if not isinstance(evidence, str):
                    continue
                if evidence.startswith("arquivo:"):
                    name = evidence[8:]
                    key = "prova:" + name
                    size = row.get("evidenciasTamanhos", {}).get(name)
                    if size is not None:
                        if not 0 < size <= remaining:
                            continue
                        stream = stack.enter_context(TemporaryFile())
                        if not await self.store.copy_attachment_range(key, stream, 0, size):
                            LOG.error("[DISCIPLINA] Prova ausente | registro=%s | arquivo=%s", row["id"], name)
                            continue
                        stream.seek(0)
                        attach(stream, display_filename(name))
                        remaining -= size
                    else:
                        data = await self.store.read_attachment(key)
                        if data and len(data) <= remaining:
                            attach(stack.enter_context(io.BytesIO(data)), display_filename(name))
                            remaining -= len(data)
                elif evidence.startswith(("http://", "https://")) and len(evidence) > INLINE_LINK_LENGTH:
                    long_links.append(evidence)
            if long_links:
                attach(stack.enter_context(io.BytesIO("\n".join(long_links).encode())), "links-das-provas.txt")
            yield files

    async def manage_form(self, interaction, action, *, target=None):
        if not management_access(interaction):
            return await respond(interaction, "Apenas a staff pode gerenciar punições.")
        from .economy import Form
        async def manage(i, fields):
            if not management_access(i):
                raise DisciplineError("Acesso negado.")
            async with self.lock:
                data = await self.store.read()
                code, owner = target or (fields["codigo"].upper(), None)
                row = discipline(data)["registros"].get(code)
                if not row or (owner is not None and str(row.get("alvo")) != str(owner)) or status(row) not in {"Ativa", "Cumprida"}:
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
                await send_panel(i, punishment_card(row))
        async def checked(i, fields):
            try:
                await manage(i, fields)
            except DisciplineError as error:
                await respond(i, str(error))
        fields = [("motivo", "Motivo da ação", 700, 8)]
        if not target:
            fields.insert(0, ("codigo", "Código do registro", 30, 1))
        label = "Arquivar" if action == "archive" else "Revogar"
        await interaction.response.send_modal(Form(f"{label} punição", fields, checked))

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
        self.evidence.expire()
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


def has_rules(interaction, roles):
    return interaction.guild_id == GUILD_ID and any(role.id in roles for role in getattr(interaction.user, "roles", []))


def may_apply(member, kind):
    roles = {
        "verbal": DISCIPLINE_ROLES, "escrita": WRITTEN_ROLES, "suspensao": SUSPENSION_ROLES, "banimento": MANAGERS,
    }.get(kind, ())
    return any(role.id in roles for role in getattr(member, "roles", ()))


def allowed_type(interaction, kind):
    return interaction.guild_id == GUILD_ID and may_apply(interaction.user, kind)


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
        lines = []
        for i, value in enumerate(record["evidencias"][:MAX_PROOFS], 1):
            if not isinstance(value, str):
                continue
            if value.startswith(("http://", "https://")) and len(value) <= INLINE_LINK_LENGTH:
                line = f"[Visualizar prova {i}](<{value}>)"
            elif value.startswith(("http://", "https://")):
                line = f"Prova {i} • Link no arquivo `links-das-provas.txt`"
            elif value.startswith("arquivo:"):
                line = f"Prova {i} • `{display_filename(value[8:])[:100]}`"
            else:
                line = f"Prova {i} • Consulte o registro original."
            lines.append(line)
        if record.get("evidenciasTamanhos"):
            lines.append("-# A staff pode baixar os arquivos completos pelo histórico disciplinar.")
        block = ""
        name = "📎 Provas"
        for line in lines:
            if len(block) + len(line) + 1 > 1000:
                card.add_field(name=name, value=block, inline=False)
                name, block = "📎 Mais provas", ""
            block = f"{block}\n{line}" if block else line
        if block:
            card.add_field(name=name, value=block, inline=False)
    card.set_footer(text=f"Gramado Brasil Roleplay • Registro disciplinar • {record['id']}")
    return card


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

    async def on_submit(self, interaction):
        if not allowed_type(interaction, self.kind):
            return await respond(interaction, "Acesso disciplinar negado.")
        await interaction.response.defer(ephemeral=True, thinking=True)
        try:
            await self.preview(interaction)
        except DisciplineError as error:
            await send_panel(interaction, embed_card(
                section="Registro disciplinar", title="Operação indisponível", description=str(error),
                colour=ACCENTS["warning"],
            ))

    async def preview(self, interaction):
        duration, duration_label, quantity = 0, None, 1
        if self.kind == "suspensao":
            match = re.fullmatch(r"(\d{1,4})\s*(h|hora|horas|d|dia|dias)", self.extra.value.strip().lower())
            hours = int(match[1]) * (24 if match[2].startswith("d") else 1) if match else 0
            if not 1 <= hours <= 8760:
                raise DisciplineError("Informe entre 1 hora e 365 dias.")
            duration = hours * 3_600_000
            duration_label = f"{hours} {'hora' if hours == 1 else 'horas'}"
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
        reason = self.reason.value.strip()
        if len(reason) < 8:
            raise DisciplineError("Informe um motivo com pelo menos 8 caracteres.")
        expected = dict(alvo=str(self.member.id), tipo=self.kind, motivo=reason,
                        quantidade=quantity, duracaoMs=duration)
        if duration_label:
            expected["duracao"] = duration_label
        await self.cog.evidence.open(interaction, expected, TYPES[self.kind])
        await send_panel(interaction, embed_card(
            section="Registro disciplinar", title="📬 Provas pela DM",
            description="Abra a DM do bot. Envie pelo menos uma prova e use **Revisar provas** para conferir antes de publicar.",
        ))

    async def read_duration_in_chat(self, interaction):
        key = interaction.user.id, interaction.channel_id
        if key in self.cog.duration_waiters:
            raise DisciplineError("Já há um comunicado aguardando sua duração neste canal.")
        self.cog.duration_waiters.add(key)
        try:
            def same_channel(message):
                if message.author.bot or (message.author.id, message.channel.id) != key:
                    return False
                try:
                    ban_duration(message.content)
                except DisciplineError:
                    return False
                return True

            waiter = asyncio.create_task(self.cog.bot.wait_for("message", check=same_channel, timeout=60))
            try:
                await send_panel(interaction, embed_card(
                    section="Registro disciplinar", title="⏳ Duração do banimento",
                    description="Informe a duração neste chat em até 60 segundos. Ex.: 7d, 2s ou 1 mês.",
                ))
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

    @discord.ui.button(label="Aplicar punição", emoji="⚖️", style=discord.ButtonStyle.primary)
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
            await send_panel(i, embed_card(section="Registro disciplinar", title="⚖️ Tipo de penalidade",
                                           description=f"Selecione a penalidade para <@{member.id}>."),
                             selection, edit=True)
        control.callback = member_selected
        view.add_item(control)
        await send_panel(interaction, embed_card(section="Registro disciplinar", title="👤 Aplicar punição",
                                                 description="Escolha o membro para o novo registro."), view)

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
        await send_panel(interaction, embed_card(section="Registro disciplinar", title="📚 Consultar histórico",
                                                 description="Selecione o membro cujo histórico deseja consultar."), view)

    async def choose_record(self, interaction, action, *, edit=False):
        if not management_access(interaction) or interaction.user.id != self.owner:
            return await respond(interaction, "Painel de outra pessoa ou sem permissão.")
        view = LoggedView(timeout=300)
        view.interaction_check = self.interaction_check
        user = discord.ui.UserSelect(placeholder="Selecione o membro")
        user.callback = lambda i: self.record_choices(i, user.values[0].id, action)
        view.add_item(user)
        code = discord.ui.Button(label="Gerenciar por protocolo", emoji="🔎")
        code.callback = lambda i: self.cog.manage_form(i, action)
        view.add_item(code)
        label = "Arquivar punição" if action == "archive" else "Revogar punição"
        card = embed_card(section="Registro disciplinar", colour=0x285C82, title=f"👤 {label}",
                          description="Escolha a pessoa para continuar.")
        await send_panel(interaction, card, view, edit=edit)

    async def record_choices(self, interaction, owner, action, page=0):
        from .bank_ui import paginate

        if not management_access(interaction) or interaction.user.id != self.owner:
            return await respond(interaction, "Painel de outra pessoa ou sem permissão.")
        records, _ = visible_history(await self.cog.store.read(), owner)
        valid = [row for row in records if status(row) in {"Ativa", "Cumprida"}
                 and not (action == "archive" and row.get("tipo") == "suspensao" and status(row) == "Ativa")]
        rows, page, last = paginate(valid, page, 15)
        view = LoggedView(timeout=300)
        view.interaction_check = self.interaction_check
        if rows:
            menu = discord.ui.Select(placeholder="Selecione a punição", options=[
                discord.SelectOption(label=f"{row['id']} • {penalty_label(row)}"[:100], value=str(row["id"]),
                                     description=str(row.get("motivo") or "—")[:100])
                for row in rows
            ])
            menu.callback = lambda i: self.cog.manage_form(i, action, target=(menu.values[0], owner))
            view.add_item(menu)
        for label, dest in (("Anterior", page - 1), ("Próxima", page + 1)):
            if 0 <= dest <= last:
                button = discord.ui.Button(label=label, emoji="⬅️" if dest < page else "➡️")
                button.callback = lambda i, p=dest: self.record_choices(i, owner, action, p)
                view.add_item(button)
        back = discord.ui.Button(label="Voltar", emoji="↩️")
        back.callback = lambda i: self.choose_record(i, action, edit=True)
        view.add_item(back)
        text = "\n".join(f"`{row['id']}` • {penalty_label(row)} • {status(row)}" for row in rows)
        card = embed_card(section="Registro disciplinar", colour=0x285C82, title="⚖️ Selecionar punição",
                          description=f"**Membro:** <@{owner}> • Página {page + 1}/{last + 1}\n\n"
                                      + (text or "Nenhuma punição disponível para esta ação."))
        await send_panel(interaction, card, view, edit=True)

    @discord.ui.button(label="Revogar", emoji="↩️", style=discord.ButtonStyle.danger)
    async def revoke(self, interaction, _):
        await self.choose_record(interaction, "revoke")

    @discord.ui.button(label="Arquivar", emoji="🗄️")
    async def archive(self, interaction, _):
        await self.choose_record(interaction, "archive")

    @discord.ui.button(label="Atualizar", emoji="🔄")
    async def refresh(self, interaction, _):
        await self.cog.dashboard(interaction, edit=True)
