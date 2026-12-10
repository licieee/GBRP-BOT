"""Persistent channel panel for the Alto Comando's institutional workflows."""

import asyncio

import discord

from ..config import DOCUMENT_PANEL_CHANNEL_ID, FUNCTIONAL_CHANNEL_ID, GUILD_ID, HIGH_COMMAND_ROLE, PERMIT_FORUM_ID
from ..panel_ui import NO_MENTIONS, legacy_panel_fields, panel_layout, send_panel
from ..presentation import embed_card
from ..runtime_logging import LOG, LoggedView, log_discord_failure
from .economy import OwnedView, in_roles
from .rg import CharacterError
from .whitelist import respond

PANEL_STATE = "painelDocumentos"
PANEL_THREAD = "🪪 Central de documentos"
PANEL_FOOTER = "Gramado Brasil Roleplay • Alto Comando • Central de documentos"
DENIED = "A Central de Documentos é exclusiva do Alto Comando."

GUIDE = (
    ("📋 Emitir porte", "Selecione o membro e o personagem. Escolha Colt M1911, Beretta M9 ou os dois modelos. "
                       "Informe a validade em dias e a fundamentação RP. "
                       f"O registro é sincronizado com <#{PERMIT_FORUM_ID}>."),
    ("🪪 Emitir funcional", "Selecione o membro, a instituição indicada pelos cargos do Discord e o RG aprovado. "
                           f"Justifique a emissão. O bot sincroniza o documento com <#{FUNCTIONAL_CHANNEL_ID}>."),
    ("🗂️ Cadastrar", "Vincule um personagem à instituição do membro. Depois, use Emitir funcional para concluir pelo painel."),
    ("⚙️ Gerenciar documentos", "Selecione o membro e o documento. Escolha uma ação disponível e informe a justificativa."),
    ("📑 Consultar cadastros", "Selecione o membro para consultar os documentos e a situação de cada personagem."),
    ("🔄 Atualizar", "Recarrega a mensagem fixa no canal. Para acompanhar um documento, abra a consulta novamente."),
)


def document_access(interaction):
    return in_roles(interaction, {HIGH_COMMAND_ROLE})


def forum_post_options(channel, *keywords):
    if not channel.flags.require_tag:
        return {}
    tags = channel.available_tags
    if channel.guild.me is not None and channel.permissions_for(channel.guild.me).manage_threads:
        eligible_tags = tags
    else:
        eligible_tags = [tag for tag in tags if not tag.moderated]
    if not eligible_tags:
        raise CharacterError("O fórum exige uma etiqueta disponível para o bot publicar.")
    tag = next((item for item in eligible_tags if any(word in item.name.casefold() for word in keywords)), eligible_tags[0])
    return {"applied_tags": [tag]}


def dashboard_card(*, instructions=False):
    if instructions:
        card = embed_card(section="Registro institucional", title="📘 Instruções da Central de Documentos",
                          colour=0x1F3A70, description="Tenha em mãos o membro e o personagem corretos. "
                          "Emissões e alterações ficam registradas no histórico do documento.")
    else:
        card = embed_card(section="Registro institucional", title=PANEL_THREAD, colour=0x1F3A70,
                          description="**Alto Comando • Gramado Brasil Roleplay**\n"
                          "Use os botões para administrar portes, identidades funcionais e vínculos institucionais. "
                          "As etapas com dados do personagem abrem em uma resposta privada.")
    for index, (label, tip) in enumerate(GUIDE, 1):
        card.add_field(name=f"{index}. {label}" if instructions else label, value=tip, inline=False)
    return card.set_footer(text=PANEL_FOOTER)


class DocumentView(OwnedView):
    async def interaction_check(self, interaction):
        if not document_access(interaction):
            await respond(interaction, DENIED)
            return False
        return await super().interaction_check(interaction)


class DocumentsPanel(LoggedView):
    def __init__(self, cog):
        super().__init__(timeout=None)
        self.cog = cog
        self.publish_lock = asyncio.Lock()

    async def interaction_check(self, interaction):
        if not document_access(interaction):
            await respond(interaction, DENIED)
            return False
        record = (await self.cog.store.read()).get(PANEL_STATE, {})
        if (not interaction.message or str(interaction.message.id) != record.get("mensagem")
                or str(interaction.channel_id) != record.get("canal")):
            await respond(interaction, f"Use a Central de Documentos atual em <#{DOCUMENT_PANEL_CHANNEL_ID}>.")
            return False
        return True

    @discord.ui.button(label="Emitir porte", emoji="📋", style=discord.ButtonStyle.primary,
                       row=0, custom_id="gbrp:docs:permit")
    async def permit(self, interaction, _):
        await self.cog.lookup_documents(interaction, mode="issue")

    @discord.ui.button(label="Emitir funcional", emoji="🪪", style=discord.ButtonStyle.success,
                       row=0, custom_id="gbrp:docs:issue")
    async def issue(self, interaction, _):
        await self.cog.lookup_documents(interaction, mode="functional")

    @discord.ui.button(label="Cadastrar", emoji="🗂️", style=discord.ButtonStyle.primary,
                       row=0, custom_id="gbrp:docs:register")
    async def register(self, interaction, _):
        await self.cog.lookup_documents(interaction, mode="register")

    @discord.ui.button(label="Gerenciar documentos", emoji="⚙️", row=1, custom_id="gbrp:docs:manage")
    async def manage(self, interaction, _):
        await self.cog.lookup_documents(interaction, mode="manage")

    @discord.ui.button(label="Consultar cadastros", emoji="📑", row=1, custom_id="gbrp:docs:lookup")
    async def lookup(self, interaction, _):
        await self.cog.lookup_documents(interaction)

    @discord.ui.button(label="Atualizar", emoji="🔄", row=2, custom_id="gbrp:docs:refresh")
    async def refresh(self, interaction, _):
        await self.cog.dashboard(interaction)

    @discord.ui.button(label="Instruções", emoji="📘", row=2, custom_id="gbrp:docs:guide")
    async def guide(self, interaction, _):
        await send_panel(interaction, dashboard_card(instructions=True))

    async def publish(self, *, initial=False):
        async with self.publish_lock:
            bot, store = self.cog.bot, self.cog.store
            record = (await store.read()).get(PANEL_STATE, {})
            target = str(DOCUMENT_PANEL_CHANNEL_ID)
            at_destination = record.get("destino", record.get("canal")) == target
            if initial and record.get("mensagem") and at_destination:
                await self.retire_previous(record.get("anterior"))
                return None
            destination = await bot.fetch_channel(DOCUMENT_PANEL_CHANNEL_ID)
            if not isinstance(destination, (discord.TextChannel, discord.ForumChannel, discord.Thread)) or destination.guild.id != GUILD_ID:
                raise CharacterError("O canal configurado para a Central de Documentos está indisponível.")
            message = None
            if record.get("mensagem") and at_destination:
                try:
                    channel = destination if str(destination.id) == record["canal"] else await bot.fetch_channel(int(record["canal"]))
                    if channel.id == destination.id or (
                        isinstance(channel, discord.Thread) and channel.parent_id == destination.id
                    ):
                        message = await channel.fetch_message(int(record["mensagem"]))
                except discord.NotFound:
                    pass
            if message is None and (record.get("tentativaDestino") == target or at_destination and record.get("tentativa")):
                message = await self.recover(destination)
            view = panel_layout(dashboard_card(), self)
            if message is None:
                await store.update(lambda state: state.setdefault(PANEL_STATE, {}).update(tentativaDestino=target))
                if isinstance(destination, discord.ForumChannel):
                    post = await destination.create_thread(name=PANEL_THREAD, view=view, allowed_mentions=NO_MENTIONS,
                                                           **forum_post_options(destination, "painel", "documento"))
                    message = post.message
                else:
                    message = await destination.send(view=view, allowed_mentions=NO_MENTIONS)
            else:
                if isinstance(message.channel, discord.Thread) and message.channel.archived:
                    await message.channel.edit(archived=False)
                await message.edit(view=view, allowed_mentions=NO_MENTIONS, **legacy_panel_fields(message))
            def remember(state):
                saved = state.setdefault(PANEL_STATE, {})
                if record.get("mensagem") and not at_destination:
                    saved["anterior"] = {key: record[key] for key in ("canal", "mensagem")}
                saved.update(tentativa=True, destino=target, canal=str(message.channel.id), mensagem=str(message.id))
                return saved.get("anterior")

            previous = await store.update(remember)
            await self.pin(message, destination)
            await self.retire_previous(previous)
            LOG.info("[DOCUMENTOS] Painel institucional disponível | canal=%s | mensagem=%s", message.channel.id, message.id)
            return message

    def matches(self, message):
        return message.author.id == self.cog.bot.user.id and any(
            isinstance(item, discord.components.Container) and any(
                isinstance(part, discord.components.TextDisplay) and part.content == f"-# {PANEL_FOOTER}"
                for part in item.children
            ) for item in message.components
        )

    async def retire_previous(self, previous):
        if not previous:
            return
        bot, store = self.cog.bot, self.cog.store
        try:
            channel = await bot.fetch_channel(int(previous["canal"]))
            old = await channel.fetch_message(int(previous["mensagem"]))
            if self.matches(old):
                message = embed_card(section="Registro institucional", title="Central de Documentos transferida",
                                     colour=0x1F3A70, description=f"Acesse o painel atual em <#{DOCUMENT_PANEL_CHANNEL_ID}>.")
                archived = isinstance(channel, discord.Thread) and channel.archived
                if archived:
                    await channel.edit(archived=False)
                try:
                    if isinstance(channel, discord.Thread) and old.id == channel.id and channel.flags.pinned:
                        await channel.edit(pinned=False)
                    elif old.pinned:
                        await old.unpin(reason="Central de Documentos transferida")
                    await old.edit(view=panel_layout(message), allowed_mentions=NO_MENTIONS, **legacy_panel_fields(old))
                finally:
                    if archived:
                        await channel.edit(archived=True)
        except discord.NotFound:
            pass
        except discord.HTTPException:
            LOG.exception("[DOCUMENTOS] Não foi possível desativar o painel anterior.")
            return
        await store.update(lambda state: state[PANEL_STATE].pop("anterior", None))

    async def recover(self, destination):
        if not isinstance(destination, discord.ForumChannel):
            async for message in destination.history(limit=None):
                if self.matches(message):
                    return message
            return None

        async def starter(thread):
            if thread.parent_id == destination.id and thread.name == PANEL_THREAD:
                try:
                    message = await thread.fetch_message(thread.id)
                except discord.NotFound:
                    return None
                if self.matches(message):
                    return message
            return None

        for thread in await destination.guild.active_threads():
            if message := await starter(thread):
                return message
        async for thread in destination.archived_threads(limit=None):
            if message := await starter(thread):
                return message
        return None

    @staticmethod
    async def pin(message, destination):
        with log_discord_failure(LOG, "[DOCUMENTOS] O painel foi publicado, mas não foi possível fixá-lo."):
            if isinstance(destination, discord.ForumChannel):
                if not message.channel.flags.pinned:
                    await message.channel.edit(pinned=True, reason="Central de documentos GBRP")
            elif not message.pinned:
                await message.pin(reason="Central de documentos GBRP")
