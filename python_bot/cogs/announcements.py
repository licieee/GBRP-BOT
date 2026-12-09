import asyncio
import io
from urllib.parse import urlsplit
from uuid import uuid4

import discord
from discord import app_commands
from discord.ext import commands

from ..config import GUILD_ID, STAFF_ROLES
from ..presentation import embed_card
from ..runtime_logging import LOG, log_discord_failure
from .economy import Form, OwnedView, in_roles
from .rg import CharacterError
from .rg_photo import CampaignError, MAX_BYTES, image_ext, timestamp
from .whitelist import respond

ADMIN_ROLES = STAFF_ROLES - {1531410607939649568, 1531410769223221289}


def supported_link(value):
    try:
        url = urlsplit(value)
        return (url.scheme in {"http", "https"} and bool(url.hostname) and
                not url.username and not url.password and not any(c.isspace() for c in value))
    except ValueError:
        return False


class DraftView(OwnedView):
    def __init__(self, cog, interaction, channel, media):
        super().__init__(interaction.user.id)
        self.timeout = 900
        self.cog, self.channel, self.media = cog, channel, media
        self.lock = asyncio.Lock()
        self.published = False
        self.spec = {
            "title": "", "body": "", "blocks": [], "links": [], "bannerUrl": "", "color": 0x478CD9,
            "mention": "", "footer": "Gramado Brasil Roleplay • Fundação",
        }

    async def interaction_check(self, interaction):
        if not await super().interaction_check(interaction):
            return False
        if not in_roles(interaction, ADMIN_ROLES) or self.published:
            await respond(interaction, "Editor encerrado ou sem permissão.")
            return False
        return True

    def card(self, preview=True):
        text = self.spec["body"]
        if not text:
            text = f"Canal: {self.channel.mention}\nPreencha título e conteúdo. Use a prévia antes de publicar."
        card = embed_card(section="Comunicado oficial", title=self.spec["title"] or "Editor de comunicado",
                          description=text, colour=self.spec["color"])
        for block in self.spec["blocks"]:
            card.add_field(name=block["title"], value=block["body"], inline=False)
        if self.spec["links"]:
            card.add_field(name="Links", value="\n".join(
                f"[{link['label']}]({link['url']})" for link in self.spec["links"]
            )[:1000], inline=False)
        card.set_footer(text=self.spec["footer"])
        if self.media and not preview:
            card.set_image(url="attachment://banner" + self.media[1])
        elif self.spec["bannerUrl"]:
            card.set_image(url=self.spec["bannerUrl"])
        return card

    @discord.ui.button(label="Título e conteúdo", style=discord.ButtonStyle.primary, emoji="✏️")
    async def edit(self, interaction, _):
        async def save(i, fields):
            if not in_roles(i, ADMIN_ROLES) or self.published:
                raise CharacterError("Editor encerrado ou sem permissão.")
            self.spec.update(title=fields["titulo"], body=fields["texto"])
            await i.edit_original_response(embed=self.card(), view=self)
        await interaction.response.send_modal(Form("Título e conteúdo", (
            ("titulo", "Título", 150, 1), ("texto", "Conteúdo", 3000, 1),
        ), save, edit_source=True))

    @discord.ui.button(label="Adicionar seção", emoji="📑")
    async def section(self, interaction, _):
        async def add(i, fields):
            if not in_roles(i, ADMIN_ROLES) or self.published or len(self.spec["blocks"]) >= 8:
                raise CharacterError("Editor encerrado, sem permissão ou no limite de seções.")
            self.spec["blocks"].append({"type": "section", "title": fields["titulo"], "body": fields["texto"]})
            await i.edit_original_response(embed=self.card(), view=self)
        await interaction.response.send_modal(Form("Adicionar seção", (
            ("titulo", "Título", 120, 1), ("texto", "Conteúdo da seção", 950, 1),
        ), add, edit_source=True))

    @discord.ui.button(label="Adicionar link", emoji="🔗")
    async def link(self, interaction, _):
        async def add(i, fields):
            if not in_roles(i, ADMIN_ROLES) or self.published or len(self.spec["links"]) >= 5:
                raise CharacterError("Editor encerrado, sem permissão ou no limite de links.")
            if not supported_link(fields["url"]):
                raise CharacterError("Informe uma URL HTTP(S) sem credenciais.")
            self.spec["links"].append({"label": fields["rotulo"], "url": fields["url"]})
            await i.edit_original_response(embed=self.card(), view=self)
        await interaction.response.send_modal(Form("Adicionar link", (
            ("rotulo", "Rótulo do link", 70, 1), ("url", "URL", 190, 1),
        ), add, edit_source=True))

    @discord.ui.button(label="Ver prévia", emoji="👁️")
    async def preview(self, interaction, _):
        card, files = self.payload()
        if len(card) > 6000:
            return await respond(interaction, "O conteúdo excede o tamanho permitido. Reduza as seções.")
        await interaction.response.send_message(embed=card, files=files, ephemeral=True)

    def payload(self):
        card = self.card(preview=False)
        files = [discord.File(io.BytesIO(self.media[0]), filename="banner" + self.media[1])] if self.media else []
        return card, files

    @discord.ui.button(label="Publicar", style=discord.ButtonStyle.success, emoji="📣")
    async def publish(self, interaction, _):
        async with self.lock:
            if self.published or not self.spec["title"] or not self.spec["body"]:
                return await respond(interaction, "Preencha título e conteúdo ou abra um novo comunicado.")
            if not self.channel.permissions_for(interaction.user).send_messages:
                return await respond(interaction, "Você não pode publicar no canal escolhido.")
            card, files = self.payload()
            if len(card) > 6000:
                return await respond(interaction, "O conteúdo excede o tamanho permitido.")
            await interaction.response.defer()
            code = uuid4().hex[:16]
            media_key = None
            if self.media:
                media_key = code + self.media[1]
                await self.cog.store.save_attachment("comunicado:" + media_key, self.media[0])
            message = None
            try:
                message = await self.channel.send(embed=card, files=files, allowed_mentions=discord.AllowedMentions.none())
                await self.cog.store.update(lambda state: state.setdefault("comunicadosOficiais", {}).update({
                    code: dict(id=code, guild=str(interaction.guild_id), channel=str(self.channel.id), message=str(message.id),
                               spec=self.spec, media=media_key, author=str(interaction.user.id), editor=str(interaction.user.id),
                               created=timestamp(), updated=timestamp(), revision=1)
                }))
            except Exception:
                if message:
                    with log_discord_failure(LOG, "Não foi possível desfazer publicação de comunicado."):
                        await message.delete()
                if media_key:
                    await self.cog.store.remove_attachment("comunicado:" + media_key)
                raise
            self.published = True
            await interaction.edit_original_response(content=f"Comunicado publicado em {message.jump_url}.", embed=None, view=None)
            self.stop()


class Announcements(commands.Cog):
    comunicado = app_commands.Group(name="comunicado", description="Editor de comunicados oficiais",
                                    guild_ids=[GUILD_ID], default_permissions=discord.Permissions.none())

    def __init__(self, bot, store):
        self.bot, self.store = bot, store

    @comunicado.command(name="criar", description="Abre o editor de um novo comunicado")
    @app_commands.describe(canal="Canal de publicação", banner="Imagem opcional (até 8 MB)")
    async def create(self, interaction: discord.Interaction, canal: discord.TextChannel, banner: discord.Attachment | None = None):
        if not in_roles(interaction, ADMIN_ROLES) or not canal.permissions_for(interaction.user).send_messages:
            return await respond(interaction, "Seu cargo precisa ter acesso de publicação nesse canal.")
        await interaction.response.defer(ephemeral=True)
        media = None
        if banner:
            if not 0 < banner.size <= MAX_BYTES:
                return await respond(interaction, "O banner deve ter até 8 MB.")
            data = await banner.read()
            try:
                media = (data, image_ext(data))
            except CampaignError as error:
                return await respond(interaction, str(error))
        view = DraftView(self, interaction, canal, media)
        await interaction.edit_original_response(embed=view.card(), view=view)
