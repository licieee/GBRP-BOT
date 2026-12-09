import asyncio
import io
import re
import unicodedata
from contextlib import suppress
from datetime import datetime, timezone

import discord
from discord.ext import commands

from ..config import GUILD_ID
from ..presentation import ACCENTS, embed_card
from ..runtime_logging import LOG, LoggedView, log_discord_failure
from .discipline import DISCIPLINE_ROLES
from .economy import Form, OwnedView, in_roles
from .rg import CharacterError
from .rg_photo import timestamp
from .whitelist import respond

CATEGORY, SUPPORT, RATINGS, ARCHIVE = 1579370340969357472, 1529857773775360251, 1529645518471303259, 1579370630804017212
SUPPORT_ROLES = {1531410769223221289, 1531410607939649568, 1531410484652408892}
TICKET_STAFF = DISCIPLINE_ROLES | SUPPORT_ROLES
CATEGORIES = {"denuncia": "🚨 Denúncias", "apelacao": "⚖️ Apelações", "tecnico": "🔧 Suporte técnico", "outros": "📋 Outros assuntos"}


TICKET_COLOURS = {"denuncia": 0xF06469, "apelacao": 0xEDB858, "tecnico": 0x579EF5, "outros": 0x3ABDF1}
CATEGORY_PREFIX = {"denuncia": "report", "apelacao": "apelacao", "tecnico": "suporte", "outros": "outros"}
CATEGORY_GUIDE = {
    "denuncia": "Informe os envolvidos, descreva o ocorrido e anexe prints ou vídeos relevantes.",
    "apelacao": "Informe qual decisão deseja recorrer e apresente o contexto e as evidências.",
    "tecnico": "Informe o comando ou recurso afetado e como reproduzir o erro. Guarde senhas e tokens em privado.",
    "outros": "Descreva o que você precisa e anexe materiais que ajudem a equipe a entender a solicitação.",
}


def tickets(state):
    return state.setdefault("ticketsV42", {"next": 0, "items": {}, "panel": None})


def protocol(row):
    return f"GBRP-{int(row['id']):04}"


def channel_name(kind, user_name, fallback):
    prefix = CATEGORY_PREFIX[kind]
    clean = unicodedata.normalize("NFKD", user_name).encode("ascii", "ignore").decode().lower()
    slug = re.sub(r"[^a-z0-9]+", "-", clean).strip("-") or str(fallback)
    return f"{prefix}-{slug[:100 - len(prefix) - 1].rstrip('-')}"


def reserve_ticket(state, owner, kind, reason):
    data = tickets(state)
    existing = next((row for row in data["items"].values() if str(row.get("owner")) == owner
                     and row.get("cat") == kind and row.get("state") != "failed"), None)
    if existing:
        reference = protocol(existing)
        location = f" (<#{existing['channel']}>)" if existing.get("channel") and existing["state"] == "open" else ""
        raise CharacterError(
            f"Você já abriu um ticket nessa categoria: `{reference}`{location}. "
            "Se precisar retomar o assunto, peça à staff para reabrir o atendimento."
        )
    counter = max(int(data.get("next", 0)), max((int(key) for key in data["items"] if key.isdigit()), default=0)) + 1
    data["next"] = counter
    row = dict(id=str(counter), owner=owner, state="creating", cat=kind, created=timestamp(),
               reason=reason, handler=None, participants=[], history=[], priority="normal", channel=None)
    data["items"][str(counter)] = row
    return row


def ticket_card(row, avatar=None):
    kind = row.get("cat")
    category = CATEGORIES.get(kind, CATEGORIES["outros"])
    _, label = category.split(" ", 1)
    opening = row["state"] == "open"
    status = {"open": "🔵 Em atendimento" if row.get("handler") else "🟡 Aguardando a staff",
              "closed": "🟢 Encerrado", "closing": "🟡 Encerrando"}.get(row["state"], row["state"])
    colour = TICKET_COLOURS.get(kind, TICKET_COLOURS["outros"]) if opening else ACCENTS["success"]
    if row["state"] == "closing":
        colour = ACCENTS["warning"]
    title_icon = category.split(" ", 1)[0]
    card = embed_card(
        section="Central de atendimento", title=f"{title_icon} CENTRAL DE ATENDIMENTO • {label.upper()}",
        protocol=protocol(row), colour=colour, thumbnail=avatar,
        timestamp=datetime.fromtimestamp(row["created"] / 1000, timezone.utc) if row.get("created") else None,
        description=(
            f"> **Cidadão:** <@{row['owner']}>\n> **ID Discord:** `{row['owner']}`"
            + (f"\n\n{CATEGORY_GUIDE.get(kind, CATEGORY_GUIDE['outros'])}\n"
               "A equipe de suporte responderá por aqui." if opening else "")
        ),
    )
    card.add_field(name="📌 Situação", value=f"**{status}**")
    card.add_field(name="🛡️ Responsável", value=f"<@{row['handler']}>" if row.get("handler") else "A definir")
    card.add_field(name="📄 Solicitação", value=str(row.get("reason") or row.get("motivo") or "—")[:1000], inline=False)
    if row.get("result"):
        card.add_field(name="Resultado", value=str(row["result"])[:1000], inline=False)
    return card


class PublicPanel(LoggedView):
    def __init__(self, cog):
        super().__init__(timeout=None)
        self.cog = cog
        choices = [discord.SelectOption(label=name, value=key) for key, name in CATEGORIES.items()]
        self.control = discord.ui.Select(custom_id="t42:category", placeholder="Selecione a categoria", options=choices)
        self.control.callback = self.open
        self.add_item(self.control)

    async def open(self, interaction):
        if interaction.guild_id != GUILD_ID or interaction.channel_id != SUPPORT:
            return await respond(interaction, "Use o painel oficial de suporte.")
        category = self.control.values[0]
        async def create(i, fields):
            row = await self.cog.open_ticket(i, category, fields["motivo"])
            await respond(i, f"Atendimento `{protocol(row)}` aberto em <#{row['channel']}>.")
        await interaction.response.send_modal(Form("Descreva o atendimento", (
            ("motivo", "Assunto do atendimento", 800, 8),
        ), create))


class TicketButton(
    discord.ui.DynamicItem[discord.ui.Button],
    template=r"t42:(?P<action>rename|claim|close|reopen|retry):(?P<ticket>[0-9]+)",
):
    LABELS = {"rename": "Renomear ticket", "claim": "Assumir ticket", "close": "Fechar ticket",
              "reopen": "Reabrir", "retry": "Sincronizar"}
    ICONS = {"rename": "✏️", "claim": "🛡️", "close": "🔒", "reopen": "🔓", "retry": "🔄"}

    def __init__(self, action, ticket_id):
        self.action, self.ticket_id = action, ticket_id
        super().__init__(discord.ui.Button(
            custom_id=f"t42:{action}:{ticket_id}", label=self.LABELS[action], emoji=self.ICONS[action],
            style=discord.ButtonStyle.danger if action == "close" else discord.ButtonStyle.secondary,
        ))

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(match["action"], match["ticket"])

    async def callback(self, interaction):
        cog = interaction.client.get_cog("Tickets")
        if not cog:
            return await respond(interaction, "Central de tickets indisponível.")
        try:
            await cog.action(interaction, self.ticket_id, self.action)
        except CharacterError as error:
            await respond(interaction, str(error))


class Tickets(commands.Cog):
    def __init__(self, bot, store):
        self.bot, self.store = bot, store
        self.panel_view = PublicPanel(self)
        self.lock = asyncio.Lock()

    async def cog_load(self):
        self.bot.add_view(self.panel_view)
        self.bot.add_dynamic_items(TicketButton)

    def cog_unload(self):
        self.panel_view.stop()
        self.bot.remove_dynamic_items(TicketButton)

    def controls(self, row):
        view = LoggedView(timeout=None)
        for action in (("rename", "claim", "close") if row["state"] == "open" else ("reopen", "retry")):
            view.add_item(TicketButton(action, str(row["id"])))
        return view

    async def channel(self, channel_id):
        channel = await self.bot.fetch_channel(int(channel_id))
        if not isinstance(channel, discord.TextChannel) or channel.guild.id != GUILD_ID:
            raise CharacterError("Canal de atendimento indisponível.")
        return channel

    async def checked_row(self, interaction, ticket_id):
        row = tickets(await self.store.read())["items"].get(ticket_id)
        if not in_roles(interaction, TICKET_STAFF) or not row or int(row.get("channel") or 0) != interaction.channel_id:
            raise CharacterError("Use os controles com a staff, no canal do atendimento correspondente.")
        return row

    async def open_ticket(self, interaction, kind, reason):
        if interaction.guild_id != GUILD_ID or interaction.channel_id != SUPPORT or kind not in CATEGORIES:
            raise CharacterError("Painel de atendimento inválido.")
        guild = interaction.guild
        category = guild.get_channel(CATEGORY)
        if not isinstance(category, discord.CategoryChannel):
            raise CharacterError("A categoria privada de tickets não está configurada.")
        async with self.lock:
            owner = str(interaction.user.id)
            row = await self.store.update(lambda state: reserve_ticket(state, owner, kind, reason))
            channel = None
            try:
                access = discord.PermissionOverwrite(view_channel=True, send_messages=True, attach_files=True,
                                                     read_message_history=True, send_messages_in_threads=False)
                overwrites = {guild.default_role: discord.PermissionOverwrite(view_channel=False, send_messages=False),
                              interaction.user: access, guild.me: access}
                overwrites.update({role: access for role in guild.roles if role.id in TICKET_STAFF})
                channel = await guild.create_text_channel(
                    channel_name(kind, interaction.user.name, owner), category=category, overwrites=overwrites,
                    topic=f"{protocol(row)} • {CATEGORIES[kind]}", reason="Atendimento GBRP",
                )
                row.update(channel=str(channel.id), state="open")
                message = await channel.send(
                    content=f"🔔 <@{owner}>", embed=ticket_card(row, interaction.user.display_avatar.url),
                    view=self.controls(row),
                    allowed_mentions=discord.AllowedMentions(users=[interaction.user], roles=False, everyone=False),
                )
                row["panel"] = str(message.id)
                await self.store.update(lambda state: tickets(state)["items"].update({str(row["id"]): row}))
            except Exception:
                if channel:
                    with log_discord_failure(LOG, "Falha ao remover canal após erro de criação do ticket."):
                        await channel.delete()
                await self.store.update(lambda state: tickets(state)["items"][str(row["id"])].update(state="failed"))
                raise
            return row

    async def refresh(self, channel, row):
        message_id = row.get("panel") or row.get("panelMessage")
        message = None
        if message_id:
            with suppress(discord.NotFound):
                message = await channel.fetch_message(int(message_id))
        member = channel.guild.get_member(int(row["owner"]))
        avatar = member.display_avatar.url if member else None
        if not avatar and message and message.embeds:
            avatar = message.embeds[0].thumbnail.url
        card = ticket_card(row, avatar)
        # A mensagem antiga pode usar Components V2, que não aceita embed.
        if message and not message.flags.components_v2:
            await message.edit(embed=card, view=self.controls(row))
            return
        sent = await channel.send(embed=card, view=self.controls(row))
        await self.store.update(lambda state: tickets(state)["items"][str(row["id"])].update(panel=str(sent.id)))

    async def transcript(self, channel, row):
        archive = await self.channel(ARCHIVE)
        if archive.permissions_for(archive.guild.default_role).view_channel:
            raise CharacterError("Proteja o canal de transcrições: ele está visível a @everyone.")
        batch = bytearray()
        part = 1
        async for message in channel.history(limit=None, oldest_first=True):
            details = " ".join(a.url for a in message.attachments)
            line = f"{message.created_at.isoformat()} | {message.author.id} | {message.clean_content} {details}\n".encode()
            if len(batch) + len(line) > 4_000_000:
                await self.transcript_part(archive, row, part, batch)
                part += 1
                batch.clear()
            batch.extend(line)
        await self.transcript_part(archive, row, part, batch)

    @staticmethod
    async def transcript_part(archive, row, part, data):
        await archive.send(embed=embed_card(section="Central de atendimento", title="Transcrição de atendimento",
                                            protocol=protocol(row)),
                           file=discord.File(io.BytesIO(data), filename=f"{protocol(row)}-{part}.txt"))

    async def action(self, interaction, ticket_id, action):
        row = await self.checked_row(interaction, ticket_id)
        if action == "rename":
            if row["state"] != "open":
                raise CharacterError("O atendimento precisa estar aberto para renomear o canal.")

            async def rename(i, fields):
                async with self.lock:
                    latest = await self.checked_row(i, ticket_id)
                    if latest["state"] != "open":
                        raise CharacterError("O atendimento foi encerrado.")
                    kind = latest["cat"]
                    new_name = channel_name(kind, fields["nome"], latest["owner"])
                    channel = await self.channel(latest["channel"])
                    await channel.edit(name=new_name, reason=f"GBRP • {protocol(latest)} • staff {i.user.id}")
                await respond(i, f"Canal renomeado para `{new_name}`.")

            return await interaction.response.send_modal(Form("Renomear ticket", (
                ("nome", "Nome curto após o prefixo da categoria", 80, 1),
            ), rename))
        if action == "close":
            if str(row["owner"]) == str(interaction.user.id) or row["state"] != "open":
                raise CharacterError("Outro membro da staff precisa encerrar um ticket aberto.")
            async def close(i, fields):
                async with self.lock:
                    latest = await self.checked_row(i, ticket_id)
                    if latest["state"] != "open" or str(latest["owner"]) == str(i.user.id):
                        raise CharacterError("Já encerrado ou sem autorização.")
                    channel = await self.channel(latest["channel"])
                    await self.transcript(channel, latest)
                    await self.toggle_writing(channel, latest, False)
                    latest.update(state="closed", closedAt=timestamp(), closedBy=str(i.user.id), archived=True,
                                  reviewHandler=latest.get("handler") or str(i.user.id),
                                  closeReason=fields["motivo"], result=fields["resultado"])
                    await self.store.update(lambda data: tickets(data)["items"].update({ticket_id: latest}))
                    await self.refresh(channel, latest)
                    await respond(i, "Atendimento encerrado e transcrição arquivada.")
            return await interaction.response.send_modal(Form("Encerrar atendimento", (
                ("motivo", "Motivo do encerramento", 800, 1), ("resultado", "Resultado", 100, 1),
            ), close))
        await interaction.response.defer(ephemeral=True, thinking=True)
        async with self.lock:
            row = await self.checked_row(interaction, ticket_id)
            channel = await self.channel(row["channel"])
            if action == "claim":
                if row["state"] != "open" or row.get("handler"):
                    raise CharacterError("O ticket já tem responsável ou foi encerrado.")
                row["handler"] = str(interaction.user.id)
            elif action == "reopen":
                if row["state"] != "closed":
                    raise CharacterError("O ticket precisa estar encerrado.")
                await self.toggle_writing(channel, row, True)
                row.update(state="open", reopenedAt=timestamp(), reopenedBy=str(interaction.user.id))
            elif action != "retry":
                raise CharacterError("Ação inválida.")
            await self.store.update(lambda state: tickets(state)["items"].update({ticket_id: row}))
            await self.refresh(channel, row)
        await respond(interaction, "Atendimento atualizado.")

    @staticmethod
    async def toggle_writing(channel, row, allowed):
        for member_id in (row["owner"], *row.get("participants", row.get("members", []))):
            member = channel.guild.get_member(int(member_id))
            if member:
                access = channel.overwrites_for(member)
                access.update(send_messages=allowed, attach_files=allowed)
                await channel.set_permissions(member, overwrite=access)

    async def dashboard(self, interaction):
        if not in_roles(interaction, TICKET_STAFF):
            return await respond(interaction, "Acesso exclusivo à staff.")
        entries = list(tickets(await self.store.read())["items"].values())
        card = embed_card(section="Central de atendimento", title="🎫 Administração de tickets")
        card.add_field(name="Abertos", value=str(sum(row["state"] == "open" for row in entries)))
        card.add_field(name="Encerrados", value=str(sum(row["state"] == "closed" for row in entries)))
        for row in entries[-10:][::-1]:
            card.add_field(name=protocol(row), value=f"{row['state']} • <@{row['owner']}>", inline=False)
        view = OwnedView(interaction.user.id)
        control = discord.ui.Button(label="Publicar painel de suporte")
        control.callback = self.publish_panel
        view.add_item(control)
        await interaction.response.send_message(embed=card, view=view, ephemeral=True)

    async def publish_panel(self, interaction):
        if not in_roles(interaction, TICKET_STAFF):
            return await respond(interaction, "Acesso exclusivo à staff.")
        await interaction.response.defer(ephemeral=True)
        channel = await self.channel(SUPPORT)
        card = embed_card(section="Central de atendimento", title="🎫 Central de suporte",
                          description="Selecione a categoria abaixo. O atendimento é privado e cada pessoa pode abrir um ticket por categoria.")
        async with self.lock:
            message_id = tickets(await self.store.read()).get("panel")
            message = None
            if message_id:
                with suppress(discord.NotFound):
                    message = await channel.fetch_message(int(message_id))
            if message and not message.flags.components_v2:
                await message.edit(embed=card, view=self.panel_view)
            else:
                message = await channel.send(embed=card, view=self.panel_view)
                await self.store.update(lambda state: tickets(state).update(panel=str(message.id)))
        await respond(interaction, f"Painel disponível em {message.jump_url}.")
