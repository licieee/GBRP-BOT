import asyncio
import io
import re
import unicodedata
from contextlib import suppress
from datetime import datetime, timezone
from itertools import islice
from uuid import uuid4
from zoneinfo import ZoneInfo

import discord
from discord.ext import commands

from ..config import DEVELOPER_ID, GUILD_ID
from ..panel_ui import NO_MENTIONS, legacy_panel_fields, panel_layout, send_panel
from ..presentation import ACCENTS, COMMUNITY, display_time, embed_card
from ..runtime_logging import LOG, LoggedView
from .bank_ui import paginate
from .discipline import DISCIPLINE_ROLES
from .economy import Form, in_roles
from .rg import CharacterError
from .rg_photo import timestamp
from .ssu import BRAZAO
from .whitelist import respond

SUPPORT, RATINGS, ARCHIVE = 1529857773775360251, 1529645518471303259, 1579370630804017212
TICKET_ALERT_ROLES = (1531410607939649568, 1531410769223221289)
SUPPORT_ROLES = {*TICKET_ALERT_ROLES, 1531410484652408892}
FOUNDER_ROLE = 1531425079920037988
TICKET_STAFF = DISCIPLINE_ROLES | SUPPORT_ROLES | {FOUNDER_ROLE}
CLOSE_DELAY_MS = 5_000
CLOSE_RETRY_MS = 30_000
CLOSE_JOB_BATCH = 10
REVIEW_RETRY_MS = 60_000
CHANNEL_CHECK_DELAYS = (0, 0.5, 1)
TICKET_ZONE = ZoneInfo("America/Sao_Paulo")
PRIORITIES = ("Baixa", "Normal", "Alta", "Urgente")
ACTIVE_TICKET_STATES = {"creating", "open", "closing"}
CATEGORIES = {"denuncia": "🚨 Denúncias", "apelacao": "⚖️ Apelações", "tecnico": "🔧 Suporte técnico", "outros": "📋 Outros assuntos"}
CATEGORY_CHANNELS = {
    "denuncia": 1580243524643721437,
    "apelacao": 1580243901200081078,
    "tecnico": 1580244051444375552,
    "outros": 1580244175490650232,
}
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


def can_manage_panel(interaction):
    return interaction.guild_id == GUILD_ID and (
        interaction.user.id == DEVELOPER_ID or in_roles(interaction, {FOUNDER_ROLE})
    )


def get_ticket(state, ticket_id):
    row = tickets(state)["items"].get(str(ticket_id))
    if not row:
        raise CharacterError("Ticket não encontrado.")
    return row


def closure_runs_at(row):
    return max(row["closeDueAt"] if row.get("closeNotice") else 0, row.get("closeRetryAt") or 0)


def scheduled_closures(state):
    return sorted(
        (row for row in tickets(state)["items"].values() if row.get("state") == "closing" and row.get("closeDueAt")),
        key=closure_runs_at,
    )


def schedule_closure(state, ticket_id, author, reason, now, *, from_panel=False):
    row = get_ticket(state, ticket_id)
    if row["state"] != "open":
        raise CharacterError("O ticket já foi encerrado ou tem fechamento agendado.")
    if str(row["owner"]) == str(author) and not from_panel:
        raise CharacterError("Outro membro da staff precisa fechar o seu ticket.")
    row.update(
        state="closing", closeReason=reason, closeRequestedBy=str(author), closeDueAt=now + CLOSE_DELAY_MS,
        closeJobId=uuid4().hex, closeNotice=None, closeRetryAt=0, closeTranscriptStarted=False, archived=False,
    )
    return row.copy()


def protocol(row):
    return f"GBRP-{int(row['id']):04}"


def staff_review(state, ticket_id, reviewer):
    row = get_ticket(state, ticket_id)
    if str(row.get("owner")) != str(reviewer):
        raise CharacterError("Somente quem abriu o ticket pode avaliar o atendimento.")
    if row["state"] != "closed" or not row.get("review") or not row.get("reviewHandler"):
        raise CharacterError("A avaliação deste atendimento está indisponível.")
    if "stars" in row["review"]:
        raise CharacterError("Sua avaliação já foi registrada.")
    return row


def save_review(state, ticket_id, reviewer, stars, reason):
    row = staff_review(state, ticket_id, reviewer)
    reason = reason.strip()
    if not 1 <= stars <= 5 or not 1 <= len(reason) <= 1000:
        raise CharacterError("Selecione de 1 a 5 estrelas e informe o motivo.")
    row["review"].update(stars=stars, reason=reason, submittedAt=timestamp(), retryAt=0)
    return row


def ticket_stars(row):
    for key in ("review", "rating"):
        rating = row.get(key)
        if isinstance(rating, dict) and type(rating.get("stars")) is int and 1 <= rating["stars"] <= 5:
            return rating["stars"]
    return None


def pending_reviews(state, now):
    for row in tickets(state)["items"].values():
        review = row.get("review")
        if row["state"] != "closed" or not review:
            continue
        if "stars" in review:
            if not review.get("message") and review.get("retryAt", 0) <= now:
                yield row, "result"
        else:
            if not review.get("channelInviteV2") and review.get("channelRetryAt", 0) <= now:
                yield row, "channel"
            if review.get("invite") == "pending" and review.get("retryAt", 0) <= now:
                yield row, "invite"


def review_layout(row, *, result=False):
    view = discord.ui.LayoutView(timeout=None)
    info = f"**Solicitante:** <@{row['owner']}>\n**Atendido por:** <@{row['reviewHandler']}>"
    footer = f"-# {COMMUNITY} • Central de Suporte • {protocol(row)}"
    if result:
        review = row["review"]
        stars = review["stars"]
        info += f"\n**Avaliação:** {'⭐' * stars} `{stars}/5`"
        footer = f"-# {display_time(review['submittedAt'])} • {COMMUNITY} • {protocol(row)}"
    card = discord.ui.Container(
        discord.ui.TextDisplay(f"# {BRAZAO} FICHA DE AVALIAÇÃO\n{info}"),
        discord.ui.Separator(),
        accent_colour=0x2AA66E,
    )
    if result:
        reason = discord.utils.escape_markdown(review["reason"])
        card.add_item(discord.ui.TextDisplay(f"**Comentário do solicitante**\n>>> {reason}"))
    else:
        card.add_item(discord.ui.TextDisplay(
            "Como foi sua experiência? Selecione uma nota e justifique sua avaliação. Não inclua informações privadas."
        ))
        card.add_item(discord.ui.ActionRow(TicketReviewSelect(row["id"])))
    card.add_item(discord.ui.TextDisplay(footer))
    view.add_item(card)
    return view, footer


async def edit_review_layout(message, view):
    clear_legacy = {} if message.flags.components_v2 else {"content": None, "embed": None, "attachments": []}
    await message.edit(view=view, allowed_mentions=discord.AllowedMentions.none(), **clear_legacy)


def channel_name(kind, user_name, fallback):
    prefix = CATEGORY_PREFIX[kind]
    clean = unicodedata.normalize("NFKD", user_name).encode("ascii", "ignore").decode().lower()
    slug = re.sub(r"[^a-z0-9]+", "-", clean).strip("-") or str(fallback)
    return f"{prefix}-{slug[:100 - len(prefix) - 1].rstrip('-')}"


def active_tickets(state, owner, kind):
    return [
        row for row in tickets(state)["items"].values()
        if str(row.get("owner")) == owner and row.get("cat") == kind and row.get("state") in ACTIVE_TICKET_STATES
    ]


def require_no_active_ticket(state, owner, kind):
    existing = next(iter(active_tickets(state, owner, kind)), None)
    if existing:
        reference = protocol(existing)
        if existing["state"] == "closing":
            raise CharacterError(f"O ticket `{reference}` está sendo encerrado. Aguarde para abrir outro.")
        location = f" (<#{existing['channel']}>)" if existing.get("channel") else ""
        raise CharacterError(f"Você já tem um ticket aberto nessa categoria: `{reference}`{location}.")


def reserve_ticket(state, owner, kind, reason):
    require_no_active_ticket(state, owner, kind)
    data = tickets(state)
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
    if row["state"] == "closing" and row.get("closeDueAt"):
        card.add_field(name="⏳ Fechamento agendado", value=display_time(row["closeDueAt"]), inline=False)
    if row.get("result"):
        card.add_field(name="Resultado", value=str(row["result"])[:1000], inline=False)
    return card


def transcript_component_text(components):
    for component in components:
        if isinstance(component, discord.components.TextDisplay):
            yield component.content
        yield from transcript_component_text(getattr(component, "children", ()))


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
        view = TicketOpeningConfirmation(self.cog, interaction.user.id, category)
        card = embed_card(section="Central de atendimento", title=f"Central de atendimento • {CATEGORIES[category]}",
                          colour=TICKET_COLOURS[category], description="Gramado Brasil Roleplay • Central de Suporte")
        card.add_field(name="📑 Informações necessárias", value=CATEGORY_GUIDE[category], inline=False)
        card.add_field(name="Deseja prosseguir com seu atendimento?",
                       value="Seu ticket será privado e analisado pela equipe responsável.", inline=False)
        await send_panel(interaction, card, view)


class TicketOpeningConfirmation(LoggedView):
    def __init__(self, cog, owner, category):
        super().__init__(timeout=300)
        self.cog, self.owner, self.category = cog, owner, category

    async def interaction_check(self, interaction):
        if interaction.user.id == self.owner and interaction.guild_id == GUILD_ID and interaction.channel_id == SUPPORT:
            return True
        await respond(interaction, "Abra seu próprio atendimento no painel oficial.")
        return False

    @discord.ui.button(label="Abrir ticket", emoji="🎫", style=discord.ButtonStyle.success)
    async def confirm(self, interaction, _):
        async def create(i, fields):
            row = await self.cog.open_ticket(i, self.category, fields["motivo"])
            await respond(i, f"Atendimento `{protocol(row)}` aberto em <#{row['channel']}>.")
        await interaction.response.send_modal(Form("Descreva o atendimento", (
            ("motivo", "Assunto do atendimento", 800, 8),
        ), create))

    @discord.ui.button(label="Cancelar", emoji="↩️")
    async def cancel(self, interaction, _):
        card = embed_card(section="Central de atendimento", title="Abertura cancelada",
                          description="Você pode iniciar um atendimento pelo painel de suporte.")
        await send_panel(interaction, card, edit=True)


class TicketButton(
    discord.ui.DynamicItem[discord.ui.Button],
    template=r"t42:(?P<action>rename|claim|close|reopen|retry|manage):(?P<ticket>[0-9]+)",
):
    LABELS = {"rename": "Renomear ticket", "claim": "Assumir ticket", "close": "Fechar ticket",
              "reopen": "Reabrir", "retry": "Sincronizar", "manage": "Gerenciar"}
    ICONS = {"rename": "✏️", "claim": "🛡️", "close": "🔒", "reopen": "🔓", "retry": "🔄", "manage": "⚙️"}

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


class TicketReviewButton(
    discord.ui.DynamicItem[discord.ui.Button],
    template=r"t42:rate:(?P<ticket>[0-9]+):(?P<stars>[1-5])",
):
    def __init__(self, ticket_id, stars):
        self.ticket_id, self.stars = ticket_id, stars
        super().__init__(discord.ui.Button(
            custom_id=f"t42:rate:{ticket_id}:{stars}", emoji="⭐",
            label=f"{stars} estrela" if stars == 1 else f"{stars} estrelas",
            style=discord.ButtonStyle.secondary,
        ))

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(match["ticket"], int(match["stars"]))

    async def callback(self, interaction):
        await open_ticket_review(interaction, self.ticket_id, self.stars)


class TicketReviewSelect(
    discord.ui.DynamicItem[discord.ui.Select],
    template=r"t42:review:(?P<ticket>[0-9]+)",
):
    def __init__(self, ticket_id, item=None):
        self.ticket_id = ticket_id
        super().__init__(item if item is not None else discord.ui.Select(
            custom_id=f"t42:review:{ticket_id}", placeholder="Selecione sua avaliação",
            options=[discord.SelectOption(label=f"{stars} {'estrela' if stars == 1 else 'estrelas'}",
                                          emoji="⭐", value=str(stars)) for stars in range(1, 6)],
        ))

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(match["ticket"], item)

    async def callback(self, interaction):
        if len(self.item.values) != 1 or self.item.values[0] not in {"1", "2", "3", "4", "5"}:
            return await respond(interaction, "Selecione uma nota de 1 a 5 estrelas.")
        await open_ticket_review(interaction, self.ticket_id, int(self.item.values[0]))


async def open_ticket_review(interaction, ticket_id, stars):
    cog = interaction.client.get_cog("Tickets")
    if not cog:
        return await respond(interaction, "Central de tickets indisponível.")
    try:
        await cog.review_form(interaction, ticket_id, stars)
    except CharacterError as error:
        await respond(interaction, str(error))


class Tickets(commands.Cog):
    def __init__(self, bot, store):
        self.bot, self.store = bot, store
        self.panel_view = PublicPanel(self)
        self.lock = asyncio.Lock()
        self.closure_changed = asyncio.Event()
        self.closing_worker = None
        self.reviews_changed = asyncio.Event()
        self.review_worker = None

    async def cog_load(self):
        self.bot.add_view(self.panel_view)
        self.bot.add_dynamic_items(TicketButton, TicketReviewButton, TicketReviewSelect)
        self.closing_worker = asyncio.create_task(self.run_closures(), name="gbrp-ticket-closures")
        self.review_worker = asyncio.create_task(self.run_reviews(), name="gbrp-ticket-reviews")

    def cog_unload(self):
        if self.closing_worker is not None:
            self.closing_worker.cancel()
        if self.review_worker is not None:
            self.review_worker.cancel()
        self.panel_view.stop()
        self.bot.remove_dynamic_items(TicketButton, TicketReviewButton, TicketReviewSelect)

    def controls(self, row):
        view = LoggedView(timeout=None)
        actions = {"open": ("rename", "claim", "close", "manage"), "closed": ("reopen", "retry")}
        for action in actions.get(row["state"], ()):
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

    async def verify_ticket_channel(self, row, guild=None):
        """Confirm a missing channel across several checks against the Discord API."""
        last_error = None
        topic = f"{protocol(row)} • {CATEGORIES[row['cat']]}" if not row.get("channel") else None
        for delay in CHANNEL_CHECK_DELAYS:
            if delay:
                await asyncio.sleep(delay)
            try:
                if topic is None:
                    return await self.channel(row["channel"])
                if guild is None:
                    guild = self.bot.get_guild(GUILD_ID)
                    if guild is None:
                        raise CharacterError("Servidor de atendimento indisponível.")
                channel = next((item for item in await guild.fetch_channels()
                                if isinstance(item, discord.TextChannel) and item.topic == topic), None)
                if channel is not None:
                    return channel
            except discord.NotFound:
                if topic is not None:
                    raise
            except discord.HTTPException as error:
                last_error = error
        if last_error is not None:
            raise last_error
        return None

    async def reconcile_active_tickets(self, guild, owner, kind):
        for row in active_tickets(await self.store.read(), owner, kind):
            try:
                channel = await self.verify_ticket_channel(row, guild)
                if channel is None:
                    await self.record_missing_channel(row)
                elif row["state"] == "creating":
                    await self.store.update(lambda state: get_ticket(state, row["id"]).update(channel=str(channel.id)))
                    await self.refresh(channel, {**row, "state": "open"})
                    await self.store.update(lambda state: get_ticket(state, row["id"]).update(state="open"))
            except (discord.HTTPException, CharacterError, TimeoutError):
                LOG.exception("Falha ao verificar o canal do ticket %s.", protocol(row))
                raise CharacterError("Não consegui verificar seus tickets agora. Tente novamente em instantes.") from None

    async def record_missing_channel(self, row):
        if row["state"] == "creating":
            await self.store.update(lambda state: get_ticket(state, row["id"]).update(state="failed"))
        else:
            await self.complete_closure(row, channel_missing=True)
            if row["state"] == "closing" and not row.get("archived"):
                LOG.warning("Canal do ticket %s desapareceu antes de a transcrição ser arquivada.", protocol(row))
        LOG.info("Canal ausente confirmado no Discord | ticket=%s | estado anterior=%s",
                 protocol(row), row["state"])

    async def open_ticket(self, interaction, kind, reason):
        if interaction.guild_id != GUILD_ID or interaction.channel_id != SUPPORT or kind not in CATEGORIES:
            raise CharacterError("Painel de atendimento inválido.")
        guild = interaction.guild
        category_id = CATEGORY_CHANNELS[kind]
        category = guild.get_channel(category_id)
        if not isinstance(category, discord.CategoryChannel):
            LOG.error("[TICKETS] Categoria do Discord indisponível | tipo=%s | categoria=%s", kind, category_id)
            raise CharacterError(f"A categoria {CATEGORIES[kind]} está indisponível. Avise a staff.")
        async with self.lock:
            owner = str(interaction.user.id)
            await self.reconcile_active_tickets(guild, owner, kind)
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
                await self.store.update(lambda state: get_ticket(state, row["id"]).update(channel=str(channel.id)))
                row = {**row, "channel": str(channel.id), "state": "open"}
                staff_mentions = " • ".join(f"<@&{role}>" for role in TICKET_ALERT_ROLES)
                message = await channel.send(
                    view=panel_layout(ticket_card(row, interaction.user.display_avatar.url), self.controls(row),
                                      notice=f"🔔 <@{owner}> • {staff_mentions}"),
                    allowed_mentions=discord.AllowedMentions(
                        users=[interaction.user], roles=[discord.Object(id=role) for role in TICKET_ALERT_ROLES],
                        everyone=False, replied_user=False,
                    ),
                )
                row["panel"] = str(message.id)
                await self.store.update(lambda state: tickets(state)["items"].update({str(row["id"]): row}))
            except Exception:
                if channel:
                    try:
                        with suppress(discord.NotFound):
                            await channel.delete()
                    except discord.HTTPException:
                        LOG.exception("Falha ao remover canal após erro de criação do ticket %s.", protocol(row))
                    else:
                        await self.store.update(lambda state: get_ticket(state, row["id"]).update(state="failed"))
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
        view = panel_layout(card, self.controls(row))
        if message:
            await message.edit(view=view, allowed_mentions=NO_MENTIONS, **legacy_panel_fields(message))
            return
        sent = await channel.send(view=view, allowed_mentions=NO_MENTIONS)
        await self.store.update(lambda state: tickets(state)["items"][str(row["id"])].update(panel=str(sent.id)))

    async def transcript(self, channel, row):
        archive = await self.channel(ARCHIVE)
        if archive.permissions_for(archive.guild.default_role).view_channel:
            raise CharacterError("Proteja o canal de transcrições: ele está visível a @everyone.")
        deadline = datetime.fromtimestamp(row["closeDueAt"] / 1000, timezone.utc)
        after = datetime.fromtimestamp((row["closeDueAt"] - CLOSE_DELAY_MS) / 1000, timezone.utc)
        marker = f"{protocol(row)} • fechamento {row['closeJobId']} • "
        sent = set()
        if row.get("closeTranscriptStarted"):
            async for previous in archive.history(after=after, limit=None):
                if previous.author.id == self.bot.user.id:
                    sent.update(
                        card.footer.text for card in previous.embeds if (card.footer.text or "").startswith(marker)
                    )
        else:
            await self.store.update(lambda state: get_ticket(state, row["id"]).update(closeTranscriptStarted=True))

        async def send_part(part, content):
            part_marker = marker + str(part)
            if part_marker in sent:
                return
            card = embed_card(
                section="Central de atendimento", title="Transcrição de atendimento", protocol=protocol(row),
                description=f"**Solicitante:** <@{row['owner']}>\n**Encerrado por:** <@{row['closeRequestedBy']}>"
                            f"\n**Motivo:** {row['closeReason']}",
            ).set_footer(text=part_marker)
            await archive.send(
                embed=card, file=discord.File(io.BytesIO(content), filename=f"{protocol(row)}-{part}.txt"),
                allowed_mentions=discord.AllowedMentions.none(),
            )

        header = f"{protocol(row)} | Fechamento: {deadline.isoformat()} | Motivo: {row['closeReason']}\n\n"
        batch = bytearray(header.encode())
        part = 1
        async for message in channel.history(
            limit=None, oldest_first=True, before=discord.Object(id=discord.utils.time_snowflake(deadline, high=True)),
        ):
            body = [message.clean_content, *transcript_component_text(getattr(message, "components", ()))]
            for card in getattr(message, "embeds", ()):
                body.extend(value for value in (card.title, card.description) if value)
                body.extend(f"{field.name} • {field.value}" for field in card.fields)
            body.extend(attachment.url for attachment in message.attachments)
            details = "\n".join(piece for piece in body if piece)
            line = f"{message.created_at.isoformat()} | {message.author.id} | {details}\n".encode()
            if len(batch) + len(line) > 4_000_000:
                await send_part(part, batch)
                part += 1
                batch.clear()
            batch.extend(line)
        await send_part(part, batch)

    async def check_close(self, interaction, ticket_id, from_panel):
        if from_panel:
            if not can_manage_panel(interaction):
                raise CharacterError("O painel é exclusivo dos fundadores e do DEV.")
            row = get_ticket(await self.store.read(), ticket_id)
        else:
            row = await self.checked_row(interaction, ticket_id)
            if str(row["owner"]) == str(interaction.user.id):
                raise CharacterError("Outro membro da staff precisa fechar o seu ticket.")
        if row["state"] != "open":
            raise CharacterError("O ticket já foi encerrado ou tem fechamento agendado.")
        return row

    async def close_form(self, interaction, ticket_id, *, from_panel=False):
        await self.check_close(interaction, ticket_id, from_panel)

        async def schedule(i, fields):
            async with self.lock:
                latest = await self.check_close(i, ticket_id, from_panel)
                channel = await self.channel(latest["channel"])
                row = await self.store.update(lambda state: schedule_closure(
                    state, ticket_id, i.user.id, fields["motivo"], timestamp(), from_panel=from_panel,
                ))
                self.closure_changed.set()
                try:
                    await self.notify_closure(channel, row)
                except discord.HTTPException:
                    LOG.exception("Falha ao enviar aviso de fechamento do ticket %s. Aviso será tentado novamente.", ticket_id)
                    return await respond(i, "Fechamento enfileirado. A contagem começa quando o aviso for publicado.")
            await send_panel(i, embed_card(
                section="Central de atendimento", title="⏳ Fechamento agendado", protocol=protocol(row),
                colour=ACCENTS["warning"], description="O canal será fechado em **5 segundos**.",
            ))

        await interaction.response.send_modal(Form("Fechar atendimento em 5 segundos", (
            ("motivo", "Motivo do encerramento", 800, 1),
        ), schedule))

    async def notify_closure(self, channel, row):
        card = embed_card(
            section="Central de atendimento", title="⏳ Fechamento agendado", protocol=protocol(row),
            colour=ACCENTS["warning"],
            description=f"Este ticket será fechado e excluído em **5 segundos**.\n\n**Motivo:** {row['closeReason']}",
        )
        message = await channel.send(view=panel_layout(card), allowed_mentions=NO_MENTIONS)
        # Count the grace period from delivery, including time spent in Discord rate limits.
        when = timestamp() + CLOSE_DELAY_MS
        await self.store.update(lambda state: get_ticket(state, row["id"]).update(
            closeNotice=str(message.id), closeDueAt=when, closeRetryAt=0,
        ))

    async def finalize_closure(self, row):
        if row["state"] != "closing" or closure_runs_at(row) > timestamp():
            return
        ticket_id = row["id"]
        channel = await self.verify_ticket_channel(row)
        if channel is None:
            await self.record_missing_channel(row)
            return
        if not row.get("closeNotice"):
            await self.notify_closure(channel, row)
            return
        if not row.get("archived"):
            await self.toggle_writing(channel, row, False)
            await self.transcript(channel, row)
            await self.store.update(lambda state: get_ticket(state, ticket_id).update(archived=True))
        with suppress(discord.NotFound):
            await channel.delete(reason=f"GBRP • Encerramento agendado de {protocol(row)}")
        await self.complete_closure(row)
        LOG.info("Ticket %s encerrado e excluído após arquivar a transcrição.", protocol(row))

    async def complete_closure(self, row, *, channel_missing=False):
        def close(state):
            current = get_ticket(state, row["id"])
            if current["state"] not in {"open", "closing"}:
                return
            author = current.get("closeRequestedBy")
            review_pending = current["state"] == "closing" and bool(author)
            now = timestamp()
            current.update(state="closed", closedAt=now, deletedAt=now, closedBy=author,
                           reviewHandler=current.get("handler") or author, closeRetryAt=0)
            if channel_missing:
                current["closeChannelMissing"] = True
            if review_pending:
                current.setdefault("review", {"invite": "pending"})
            return review_pending
        if await self.store.update(close):
            self.reviews_changed.set()

    async def review_form(self, interaction, ticket_id, stars):
        def check_channel(i):
            if i.guild_id is not None and (i.guild_id != GUILD_ID or i.channel_id != RATINGS):
                raise CharacterError("Use o convite no canal de avaliações ou na DM do bot.")

        check_channel(interaction)
        row = staff_review(await self.store.read(), ticket_id, interaction.user.id)

        async def submit(i, fields):
            check_channel(i)
            reviewed = await self.store.update(lambda state: save_review(
                state, ticket_id, i.user.id, stars, fields["motivo"],
            ))
            self.reviews_changed.set()
            LOG.info("[TICKETS] Avaliação registrada | ticket=%s | atendente=%s | estrelas=%s",
                     protocol(reviewed), reviewed["reviewHandler"], stars)
            await respond(i, f"Obrigado! Sua avaliação de **{stars}/5** foi registrada para `{protocol(reviewed)}`.")

        await interaction.response.send_modal(Form(
            f"{protocol(row)} · {stars}/5 estrelas", (("motivo", "Por que você deu essa nota?", 1000, 1),), submit,
        ))

    async def send_review_notice(self, row, kind):
        result = kind == "result"
        try:
            if kind != "invite":
                channel = await self.channel(RATINGS)
            else:
                user_id = int(row["owner"])
                owner = self.bot.get_user(user_id) or await self.bot.fetch_user(user_id)
                channel = owner.dm_channel or await owner.create_dm()
            view, footer = review_layout(row, result=result)
            message = None
            if kind != "invite" and (invite_id := row["review"].get("channelInviteMessage")):
                with suppress(discord.NotFound):
                    existing = await channel.fetch_message(int(invite_id))
                    await edit_review_layout(existing, view)
                    message = existing
            if message is None:
                message = await self.find_or_send_review(channel, row, kind, view, footer)
        except (discord.Forbidden, discord.NotFound):
            if kind != "invite":
                raise
            await self.store.update(lambda state: get_ticket(state, row["id"])["review"].update(
                invite="undeliverable",
            ))
            LOG.warning("[TICKETS] DM de avaliação indisponível | ticket=%s", protocol(row))
            return
        fields = {
            "result": {"message": str(message.id)},
            "channel": {"channelInviteMessage": str(message.id), "channelInviteV2": True},
            "invite": {"invite": "sent", "inviteMessage": str(message.id)},
        }[kind]
        await self.store.update(lambda state: get_ticket(state, row["id"])["review"].update(fields))

    async def find_or_send_review(self, channel, row, kind, view, footer):
        start = row["review"]["submittedAt"] if kind == "result" else row["closedAt"]
        after = datetime.fromtimestamp((start - 5000) / 1000, timezone.utc)
        previous_label = "Convite de avaliação" if kind == "channel" else "Avaliação"
        previous_footer = f"{COMMUNITY} • {previous_label} {protocol(row)}"
        # Reuse a notification sent before an interrupted database write.
        async for message in channel.history(limit=50, after=after):
            if message.author.id != self.bot.user.id:
                continue
            if any(
                isinstance(item, discord.components.TextDisplay) and item.content == footer
                for top in message.components if isinstance(top, discord.components.Container)
                for item in top.children
            ):
                return message
            if any(embed.footer.text == previous_footer for embed in message.embeds):
                await edit_review_layout(message, view)
                return message
        return await channel.send(
            view=view, allowed_mentions=discord.AllowedMentions.none(),
            nonce=f"rv2:{kind}:{row['id']}",
        )

    async def process_reviews(self):
        entries = pending_reviews(await self.store.read(), timestamp())
        for row, kind in islice(entries, CLOSE_JOB_BATCH):
            try:
                await self.send_review_notice(row, kind)
            except Exception:
                LOG.exception("[TICKETS] Falha ao enviar avaliação %s | etapa=%s", protocol(row), kind)
                retry_field = "channelRetryAt" if kind == "channel" else "retryAt"
                await self.store.update(lambda state: get_ticket(state, row["id"])["review"].update(
                    {retry_field: timestamp() + REVIEW_RETRY_MS},
                ))

    async def run_reviews(self):
        await self.bot.wait_until_ready()
        while not self.bot.is_closed():
            self.reviews_changed.clear()
            try:
                await self.process_reviews()
            except Exception:
                LOG.exception("[TICKETS] Falha ao consultar avaliações pendentes.")
            with suppress(TimeoutError):
                await asyncio.wait_for(self.reviews_changed.wait(), timeout=30)

    async def run_closures(self):
        await self.bot.wait_until_ready()
        while not self.bot.is_closed():
            self.closure_changed.clear()
            next_check = 30
            try:
                rows = scheduled_closures(await self.store.read())
                now = timestamp()
                ready = [row for row in rows if closure_runs_at(row) <= now][:CLOSE_JOB_BATCH]
                if ready:
                    for row in ready:
                        # Wait for any in-flight staff action, then release the lock before Discord I/O.
                        async with self.lock:
                            current = get_ticket(await self.store.read(), row["id"])
                        try:
                            await self.finalize_closure(current)
                        except Exception:
                            LOG.exception("Falha no fechamento automático do ticket %s. Haverá nova tentativa.", row["id"])
                            await self.store.update(lambda state: get_ticket(state, current["id"]).update(
                                closeRetryAt=timestamp() + CLOSE_RETRY_MS,
                            ))
                    continue
                if rows:
                    next_check = min(next_check, max(0, (closure_runs_at(rows[0]) - now) / 1000))
            except Exception:
                LOG.exception("Falha ao consultar a fila de fechamento de tickets.")
            with suppress(TimeoutError):
                await asyncio.wait_for(self.closure_changed.wait(), timeout=next_check)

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
            return await self.close_form(interaction, ticket_id)
        if action == "manage":
            return await self.management_panel(interaction, ticket_id)
        if row["state"] == "closing":
            raise CharacterError("O fechamento já está agendado.")
        await interaction.response.defer(ephemeral=True, thinking=True)
        async with self.lock:
            row = await self.checked_row(interaction, ticket_id)
            if row["state"] == "closing":
                raise CharacterError("O fechamento já está agendado.")
            channel = await self.channel(row["channel"])
            if action == "claim":
                if row["state"] != "open" or row.get("handler"):
                    raise CharacterError("O ticket já tem responsável ou foi encerrado.")
                if str(row["owner"]) == str(interaction.user.id):
                    raise CharacterError("Outro membro da staff precisa assumir o atendimento.")
                row.update(handler=str(interaction.user.id), claimedAt=timestamp())
            elif action == "reopen":
                if row["state"] != "closed" or row.get("deletedAt"):
                    raise CharacterError("Apenas um ticket encerrado com canal existente pode ser reaberto.")
                owner, kind = str(row["owner"]), row["cat"]
                await self.reconcile_active_tickets(interaction.guild, owner, kind)
                require_no_active_ticket(await self.store.read(), owner, kind)
                await self.toggle_writing(channel, row, True)
                row.update(state="open", reopenedAt=timestamp(), reopenedBy=str(interaction.user.id))
                row.pop("closeTranscriptStarted", None)
            elif action != "retry":
                raise CharacterError("Ação inválida.")
            await self.store.update(lambda state: tickets(state)["items"].update({ticket_id: row}))
            await self.refresh(channel, row)
        await send_panel(interaction, embed_card(
            section="Central de atendimento", title="✅ Atendimento atualizado", protocol=protocol(row),
            description=f"Consulte os controles atualizados em <#{row['channel']}>.", colour=ACCENTS["success"],
        ))

    async def management_panel(self, interaction, ticket_id):
        row = await self.checked_row(interaction, ticket_id)
        if row["state"] != "open":
            raise CharacterError("O atendimento foi encerrado.")
        if str(row["owner"]) == str(interaction.user.id):
            raise CharacterError("Outro membro da staff precisa gerenciar o seu atendimento.")
        view = LoggedView(timeout=300)
        owner = interaction.user.id

        async def check(i):
            if i.user.id == owner and in_roles(i, TICKET_STAFF):
                return True
            await respond(i, "Gerenciamento reservado à staff que abriu o painel.")
            return False

        view.interaction_check = check
        card = embed_card(section="Central de atendimento", title="⚙️ Gerenciamento de atendimento",
                          protocol=protocol(row), colour=0x35A66F,
                          description=f"**Categoria:** {CATEGORIES[row['cat']]}\n"
                                      f"**Prioridade:** {row.get('priority') or 'Normal'}\n"
                                      f"**Responsável:** {f'<@{row["handler"]}>' if row.get('handler') else 'A definir'}")
        priority = discord.ui.Select(placeholder="Alterar prioridade", row=0, options=[
            discord.SelectOption(label=value) for value in PRIORITIES
        ])
        priority.callback = lambda i: self.update_assignment(i, ticket_id, priority=priority.values[0])
        transfer = discord.ui.UserSelect(placeholder="Transferir para um membro da staff", row=1)
        transfer.callback = lambda i: self.update_assignment(i, ticket_id, member_id=transfer.values[0].id)
        release = discord.ui.Button(label="Liberar", emoji="🔓", row=2, disabled=not row.get("handler"))
        release.callback = lambda i: self.update_assignment(i, ticket_id)
        rename = discord.ui.Button(label="Renomear", row=2, emoji="✏️")
        rename.callback = lambda i: self.action(i, ticket_id, "rename")
        close = discord.ui.Button(label="Encerrar atendimento", emoji="🔒", row=2, style=discord.ButtonStyle.danger)
        close.callback = lambda i: self.close_form(i, ticket_id)
        for item in (priority, transfer, release, rename, close):
            view.add_item(item)
        await send_panel(interaction, card, view)

    async def update_assignment(self, interaction, ticket_id, *, priority=None, member_id=None):
        await interaction.response.defer(ephemeral=True, thinking=True)
        async with self.lock:
            row = await self.checked_row(interaction, ticket_id)
            if row["state"] != "open":
                raise CharacterError("O atendimento foi encerrado.")
            if str(row["owner"]) == str(interaction.user.id):
                raise CharacterError("Outro membro da staff precisa gerenciar o seu atendimento.")
            if member_id is not None:
                member = await interaction.guild.fetch_member(member_id)
                if member.bot or str(member_id) == str(row["owner"]) or not any(
                    role.id in TICKET_STAFF for role in member.roles
                ):
                    raise CharacterError("Selecione outro membro autorizado da staff.")
            if priority is not None:
                if priority not in PRIORITIES:
                    raise CharacterError("Prioridade inválida.")
                change = dict(priority=priority)
            else:
                change = dict(handler=str(member_id) if member_id is not None else None,
                              claimedAt=timestamp() if member_id is not None else None)
            await self.store.update(lambda state: get_ticket(state, ticket_id).update(change))
            row.update(change)
            await self.refresh(await self.channel(row["channel"]), row)
        await self.management_panel(interaction, ticket_id)

    @staticmethod
    async def toggle_writing(channel, row, allowed):
        for member_id in (row["owner"], *row.get("participants", row.get("members", []))):
            member = channel.guild.get_member(int(member_id))
            if member:
                access = channel.overwrites_for(member)
                access.update(send_messages=allowed, attach_files=allowed)
                await channel.set_permissions(member, overwrite=access)

    async def dashboard(self, interaction):
        if not can_manage_panel(interaction):
            return await respond(interaction, "O painel é exclusivo dos fundadores e do DEV.")
        entries = list(tickets(await self.store.read())["items"].values())
        card = embed_card(
            section="Central de atendimento", title="🎫 Administração de tickets",
            description="Selecione um ticket aberto para informar o motivo e agendar o fechamento.",
        )
        active = sorted((row for row in entries if row["state"] == "open"),
                        key=lambda row: int(row["id"]), reverse=True)
        card.colour = 0x35A66F
        card.add_field(name="📊 Visão geral", value=(
            f"**Abertos:** `{len(active)}` • **Aguardando:** `{sum(not row.get('handler') for row in active)}`\n"
            f"**Em atendimento:** `{sum(bool(row.get('handler')) for row in active)}` • "
            f"**Encerrando:** `{sum(row['state'] == 'closing' for row in entries)}`\n"
            f"**Encerrados:** `{sum(row['state'] in {'closed', 'deleted'} for row in entries)}` • "
            f"**Avaliações:** `{sum(ticket_stars(row) is not None for row in entries)}`"
        ), inline=False)
        if active:
            card.add_field(name="📋 Abertos por categoria", value="\n".join(
                f"{label} · **{sum(row.get('cat') == kind for row in active)}**"
                for kind, label in CATEGORIES.items()
            ), inline=False)
        view = TicketDashboard(self, interaction.user.id, card, active)
        await send_panel(interaction, view.card(), view)

    async def staff_ranking(self, interaction, page=0, *, edit=False, monthly=False):
        if not can_manage_panel(interaction):
            return await respond(interaction, "O ranking é exclusivo dos fundadores e do DEV.")
        month = datetime.now(TICKET_ZONE).strftime("%Y-%m")
        stats = {}
        for row in tickets(await self.store.read())["items"].values():
            staff = row.get("reviewHandler") or row.get("handler") or row.get("closedBy")
            closed = row.get("closedAt")
            if not staff or not closed:
                continue
            if monthly and datetime.fromtimestamp(closed / 1000, TICKET_ZONE).strftime("%Y-%m") != month:
                continue
            score = stats.setdefault(str(staff), {"closed": 0, "stars": [], "minutes": []})
            score["closed"] += 1
            if start := row.get("claimedAt") or row.get("created"):
                score["minutes"].append(max(0, closed - start) / 60_000)
            stars = ticket_stars(row)
            if stars:
                score["stars"].append(stars)
        scores = []
        for staff, stat in stats.items():
            notes, minutes = stat["stars"], stat["minutes"]
            scores.append((staff, stat["closed"], sum(notes) / len(notes) if notes else 0,
                           len(notes), sum(minutes) / len(minutes) if minutes else None))
        scores.sort(key=lambda item: (-item[1], -item[2], item[0]))
        rows, page, last = paginate(scores, page, 8)
        lines = [
            f"**{index}.** <@{staff}> • **{closed}** atendimento(s)\n"
            f"-# {'⭐ ' + format(mean, '.2f') if count else 'Sem avaliações'} • "
            f"{count} avaliação(ões) • {'Tempo médio: ' + str(round(minutes)) + ' min' if minutes is not None else 'Tempo indisponível'}"
            for index, (staff, closed, mean, count, minutes) in enumerate(rows, page * 8 + 1)
        ]
        card = embed_card(section="Central de atendimento", title="🏆 Ranking de atendimento", colour=0x35A66F,
                          description=f"**{'Este mês' if monthly else 'Todo o período'}** • Página {page + 1}/{last + 1}")
        card.add_field(name="Atendimentos por staff", value="\n\n".join(lines) or "Nenhum atendimento registrado.", inline=False)
        view = TicketAdminResults(interaction.user.id)
        for label, new_page in (("Anterior", page - 1), ("Próxima", page + 1)):
            if 0 <= new_page <= last:
                view.button(label, lambda i, target=new_page: self.staff_ranking(i, target, edit=True, monthly=monthly))
        view.button("Todo o período" if monthly else "Este mês",
                    lambda i: self.staff_ranking(i, edit=True, monthly=not monthly))
        await send_panel(interaction, card, view, edit=edit)

    async def history(self, interaction, page=0, *, edit=False):
        if not can_manage_panel(interaction):
            return await respond(interaction, "O histórico é exclusivo dos fundadores e do DEV.")
        entries = sorted((row for row in tickets(await self.store.read())["items"].values()
                          if row.get("state") in {"closed", "deleted"}),
                         key=lambda row: (row.get("closedAt") or 0, int(row["id"])), reverse=True)
        rows, page, last = paginate(entries, page, 8)
        card = embed_card(section="Central de atendimento", title="📁 Histórico de tickets", colour=0x35A66F,
                          description=f"**{len(entries)} encerrados** • Página {page + 1}/{last + 1}")
        for row in rows:
            staff = row.get("reviewHandler") or row.get("handler") or row.get("closedBy")
            channel = f"<#{row['channel']}>" if row.get("channel") and not (row.get("deletedAt") or row.get("state") == "deleted") else "Canal excluído"
            card.add_field(name=f"{protocol(row)} • {CATEGORIES.get(row.get('cat'), 'Atendimento')}",
                           value=f"<@{row['owner']}> • {channel}\n"
                                 + (f"**Responsável:** <@{staff}> • " if staff else "")
                                 + (f"**{display_time(row['closedAt'])}**" if row.get("closedAt") else "Sem data"), inline=False)
        if not rows:
            card.add_field(name="Encerramentos", value="Nenhum ticket encerrado.", inline=False)
        view = TicketAdminResults(interaction.user.id)
        for label, new_page in (("Anterior", page - 1), ("Próxima", page + 1)):
            if 0 <= new_page <= last:
                view.button(label, lambda i, target=new_page: self.history(i, target, edit=True))
        await send_panel(interaction, card, view, edit=edit)

    async def publish_panel(self, interaction):
        if not can_manage_panel(interaction):
            return await respond(interaction, "O painel é exclusivo dos fundadores e do DEV.")
        await interaction.response.defer(ephemeral=True)
        channel = await self.channel(SUPPORT)
        card = embed_card(section="Central de atendimento", title="Gramado Brasil Roleplay", colour=0x35A66F,
                          description="## 🎫 Central de Suporte\nNossa equipe está à disposição para analisar solicitações e resolver problemas.")
        card.add_field(name="📂 Categorias de atendimento", value="\n".join(
            f"> **{label}** — {CATEGORY_GUIDE[kind]}" for kind, label in CATEGORIES.items()
        ), inline=False)
        card.add_field(name="📢 Orientações de atendimento", value=(
            "> • Escolha a categoria correspondente à sua solicitação.\n"
            "> • Descreva a situação com clareza e envie anexos quando necessário.\n"
            "> • O atendimento é privado e cada pessoa pode manter um ticket aberto por categoria."
        ), inline=False)
        card.set_footer(text="Gramado Brasil Roleplay • Central de Suporte")
        async with self.lock:
            message_id = tickets(await self.store.read()).get("panel")
            message = None
            if message_id:
                with suppress(discord.NotFound):
                    message = await channel.fetch_message(int(message_id))
            view = panel_layout(card, self.panel_view)
            if message:
                await message.edit(view=view, allowed_mentions=NO_MENTIONS, **legacy_panel_fields(message))
            else:
                message = await channel.send(view=view, allowed_mentions=NO_MENTIONS)
                await self.store.update(lambda state: tickets(state).update(panel=str(message.id)))
        await respond(interaction, f"Painel disponível em {message.jump_url}.")


class TicketAdminResults(LoggedView):
    def __init__(self, owner):
        super().__init__(timeout=300)
        self.owner = owner

    async def interaction_check(self, interaction):
        if interaction.user.id == self.owner and can_manage_panel(interaction):
            return True
        await respond(interaction, "Painel exclusivo dos fundadores e do DEV.")
        return False

    def button(self, label, callback):
        emoji = {"Anterior": "⬅️", "Próxima": "➡️", "Todo o período": "🗂️", "Este mês": "📅"}[label]
        item = discord.ui.Button(label=label, emoji=emoji)
        item.callback = callback
        self.add_item(item)


class TicketDashboard(LoggedView):
    def __init__(self, cog, owner, summary, active):
        super().__init__(timeout=300)
        self.cog, self.owner, self.summary, self.active = cog, owner, summary, active
        self.page = 0
        self.page_count = max(1, (len(active) + 24) // 25)
        self.selector = discord.ui.Select(
            placeholder="Escolher ticket aberto para fechar", options=[], row=0,
        )
        self.selector.callback = self.select
        if active:
            self.add_item(self.selector)
        if self.page_count == 1:
            self.remove_item(self.previous)
            self.remove_item(self.next)
        self.update_controls()

    def current_rows(self):
        return self.active[self.page * 25:(self.page + 1) * 25]

    def update_controls(self):
        self.previous.disabled = self.page == 0
        self.next.disabled = self.page + 1 == self.page_count
        self.selector.options = [
            discord.SelectOption(
                label=f"{protocol(row)} • {CATEGORIES.get(row['cat'], 'Outros assuntos')}"[:100],
                description=f"Solicitante: {row['owner']}", value=str(row["id"]),
            )
            for row in self.current_rows()
        ]

    def card(self):
        card = self.summary.copy()
        if not self.active:
            card.add_field(name="Lista de atendimento", value="Nenhum ticket aberto.", inline=False)
        else:
            card.set_footer(text=f"Gramado Brasil Roleplay • Tickets abertos {self.page + 1}/{self.page_count}")
        return card

    async def interaction_check(self, interaction):
        if interaction.user.id == self.owner and can_manage_panel(interaction):
            return True
        await respond(interaction, "Painel exclusivo dos fundadores e do DEV.")
        return False

    async def select(self, interaction):
        try:
            await self.cog.close_form(interaction, self.selector.values[0], from_panel=True)
        except CharacterError as error:
            await respond(interaction, str(error))

    @discord.ui.button(label="Anterior", emoji="⬅️", row=1)
    async def previous(self, interaction, _):
        self.page = max(0, self.page - 1)
        self.update_controls()
        await send_panel(interaction, self.card(), self, edit=True)

    @discord.ui.button(label="Próxima", emoji="➡️", row=1)
    async def next(self, interaction, _):
        self.page = min(self.page_count - 1, self.page + 1)
        self.update_controls()
        await send_panel(interaction, self.card(), self, edit=True)

    @discord.ui.button(label="Publicar painel de suporte", emoji="📢", row=1)
    async def publish(self, interaction, _):
        await self.cog.publish_panel(interaction)

    @discord.ui.button(label="Ranking de atendimento", emoji="🏆", row=1)
    async def ranking(self, interaction, _):
        await self.cog.staff_ranking(interaction)


    @discord.ui.button(label="Histórico", emoji="📁", row=1)
    async def history(self, interaction, _):
        await self.cog.history(interaction)
