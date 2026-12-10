"""Private editor for the /comunicado criar command."""

import asyncio
import re
from copy import deepcopy
from dataclasses import dataclass, field
from secrets import token_hex
from time import monotonic

import discord
from discord import app_commands
from discord.ext import commands, tasks

from ..config import ANNOUNCEMENT_ADMIN_LEVELS, GUILD_ID
from ..runtime_logging import LOG, LoggedModal, interaction_failure
from .announcement_payload import (
    MAX_BANNER_URL, MAX_BLOCKS, MAX_BUTTON_URL, MAX_LINKS, NO_PINGS, AnnouncementError, announcement_payload,
    mention_text, new_spec, neutral_text, normalize_mention, validate_spec, validate_url,
)
from .rg_photo import CampaignError, MAX_BYTES, image_ext, timestamp

DRAFT_TTL = 30 * 60
MAX_DRAFTS = 20
CHANNEL_TYPES = {discord.ChannelType.text, discord.ChannelType.news}

SECONDARY = discord.ButtonStyle.secondary
PRIMARY = discord.ButtonStyle.primary
SUCCESS = discord.ButtonStyle.success
DANGER = discord.ButtonStyle.danger
EDITOR_CONTROLS = (
    (("title", "Título e texto", PRIMARY), ("appearance", "Banner / cor / menção", SECONDARY),
     ("section", "Adicionar seção", SECONDARY), ("divider", "Divisor", SECONDARY)),
    (("link", "Adicionar botão", SECONDARY), ("undo", "Desfazer seção/divisor", SECONDARY),
     ("remove-link", "Remover último botão", SECONDARY)),
    (("preview", "Pré-visualizar", PRIMARY), ("publish", "Publicar", SUCCESS), ("cancel", "Cancelar", DANGER)),
)
CONFIRM_CONTROLS = ((("confirm", "Confirmar", SUCCESS), ("back", "Voltar", SECONDARY)),)
CONTROL_EMOJIS = {
    "title": "📝", "appearance": "🎨", "section": "➕", "divider": "➖", "link": "🔗", "undo": "↶",
    "remove-link": "🗑️", "preview": "👁️", "publish": "📢", "cancel": "✖️", "confirm": "✅", "back": "↩️",
}
MODAL_FIELDS = {
    "title": ("Título e conteúdo", (
        ("title", "Título", 150, True, False), ("body", "Conteúdo", 3000, True, True),
    )),
    "section": ("Adicionar seção", (
        ("section_title", "Título da seção", 120, True, False), ("section_body", "Texto da seção", 1500, True, True),
    )),
    "link": ("Adicionar botão de link", (
        ("label", "Nome do botão", 80, True, False), ("url", "Link HTTP(S)", MAX_BUTTON_URL, True, False),
    )),
    "appearance": ("Aparência e menção", (
        ("bannerUrl", "URL HTTPS ou REMOVER", MAX_BANNER_URL, False, False),
        ("color", "Cor hexadecimal", 7, True, False),
        ("mention", "everyone, here ou ID de cargo", 40, False, False),
        ("footer", "Rodapé", 150, False, False),
    )),
}


@dataclass
class Draft:
    key: str
    owner: int
    guild: int
    channel: int
    spec: dict = field(default_factory=new_spec)
    media: tuple[bytes, str] | None = None
    revision: int = 0
    confirming: bool = False
    touched: float = field(default_factory=monotonic)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


def authorized(interaction):
    level = max((ANNOUNCEMENT_ADMIN_LEVELS.get(role.id, 0) for role in getattr(interaction.user, "roles", ())), default=0)
    if interaction.guild_id != GUILD_ID or level < 2:
        raise AnnouncementError("O editor é exclusivo da administração autorizada do servidor GBRP.")


def check_channel(interaction, channel, *, attached=False, mention=""):
    if channel is None or channel.type not in CHANNEL_TYPES or channel.guild.id != interaction.guild_id:
        raise AnnouncementError("Selecione um canal de texto ou de anúncios do servidor GBRP.")
    user = channel.permissions_for(interaction.user)
    bot_member = channel.guild.me
    if not user.view_channel:
        raise AnnouncementError("Você precisa ter permissão para visualizar o canal escolhido.")
    if not bot_member:
        raise AnnouncementError("Não consegui conferir as permissões do bot neste canal.")
    bot = channel.permissions_for(bot_member)
    if not bot.view_channel or not bot.send_messages:
        raise AnnouncementError("O bot precisa visualizar o canal e enviar mensagens nele.")
    if attached and not bot.attach_files:
        raise AnnouncementError("O bot precisa da permissão Anexar arquivos no canal para publicar o banner.")
    if mention:
        if mention in {"everyone", "here"}:
            needs_permission = True
        else:
            role = channel.guild.get_role(int(mention))
            if role is None:
                raise AnnouncementError("O cargo escolhido para a menção não existe neste servidor.")
            needs_permission = role.id == channel.guild.id or not role.mentionable
        if needs_permission and not (user.mention_everyone and bot.mention_everyone):
            raise AnnouncementError("Você e o bot precisam da permissão de mencionar todos e todos os cargos nesse canal.")
    return channel


async def private_notice(interaction, text):
    if interaction.response.is_done():
        await interaction.followup.send(text, ephemeral=True, allowed_mentions=NO_PINGS)
    else:
        await interaction.response.send_message(text, ephemeral=True, allowed_mentions=NO_PINGS)


def editor_embed(draft):
    spec = draft.spec
    banner = "Imagem anexada" if draft.media else ("Link configurado" if spec["bannerUrl"] else "Nenhum")
    mention = mention_text(spec["mention"]) or "Nenhuma"
    if spec["mention"] in {"everyone", "here"}:
        mention = f"`{mention}`"
    title = neutral_text(spec["title"]) if spec["title"] else "Não definido"
    return discord.Embed(title="📢 Editor de comunicados | Gramado", colour=spec["color"], description=(
        f"**Canal:** <#{draft.channel}>\n**Modo:** Novo comunicado\n**Título:** {title}\n"
        f"**Banner:** {banner}\n**Seções/divisores:** {len(spec['blocks'])}/{MAX_BLOCKS} • **Botões:** {len(spec['links'])}/{MAX_LINKS}\n"
        f"**Cor:** #{spec['color']:06X} • **Menção:** {mention}\n\n"
        "Use os botões abaixo. A prévia é privada e o comunicado só será enviado ao confirmar."
    ))


class AnnouncementButton(
    discord.ui.DynamicItem[discord.ui.Button],
    template=r"comv2:(?P<action>[a-z-]+):(?P<key>[0-9a-f]{16}):(?P<revision>[0-9]+)",
):
    def __init__(self, action, key, revision, button):
        self.action, self.key, self.revision = action, key, revision
        super().__init__(button)

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(match["action"], match["key"], int(match["revision"]), item)

    async def callback(self, interaction):
        cog = interaction.client.get_cog("Announcements")
        if cog is None:
            return await private_notice(interaction, "Editor indisponível.")
        try:
            await cog.dispatch(interaction, self.key, self.revision, self.action)
        except AnnouncementError as error:
            await private_notice(interaction, str(error))
        except Exception as error:
            await interaction_failure(interaction, error, f"Comunicados.{self.action}")


def editor_view(draft, revision, *, confirming=False):
    view = discord.ui.View(timeout=DRAFT_TTL)
    rows = CONFIRM_CONTROLS if confirming else EDITOR_CONTROLS
    for row, controls in enumerate(rows):
        for action, label, style in controls:
            view.add_item(AnnouncementButton(action, draft.key, revision, discord.ui.Button(
                label=label, style=style, emoji=CONTROL_EMOJIS[action], row=row, custom_id=f"comv2:{action}:{draft.key}:{revision}",
            )))
    return view


class AnnouncementModal(LoggedModal):
    def __init__(self, cog, draft, action):
        title, fields = MODAL_FIELDS[action]
        super().__init__(title=title, timeout=DRAFT_TTL, custom_id=f"comv2:{action}:{draft.key}:{draft.revision}")
        self.cog, self.key, self.revision, self.action = cog, draft.key, draft.revision, action
        self.inputs = {}
        for name, label, maximum, required, paragraph in fields:
            default = draft.spec.get(name, "")
            if name == "color":
                default = f"#{default:06x}"
            control = discord.ui.TextInput(
                default=default or None, required=required, max_length=maximum, min_length=1 if required else 0,
                style=discord.TextStyle.paragraph if paragraph else discord.TextStyle.short,
            )
            self.add_item(discord.ui.Label(text=label, component=control))
            self.inputs[name] = control

    async def on_submit(self, interaction):
        try:
            await self.cog.submit(interaction, self.key, self.revision, self.action,
                                  {key: control.value.strip() for key, control in self.inputs.items()})
        except AnnouncementError as error:
            await private_notice(interaction, str(error))


class Announcements(commands.Cog):
    comunicado = app_commands.Group(name="comunicado", description="Editor de comunicados oficiais",
                                    guild_ids=[GUILD_ID], default_permissions=discord.Permissions.none())

    def __init__(self, bot, store):
        self.bot, self.store = bot, store
        self.drafts = {}

    async def cog_load(self):
        self.bot.add_dynamic_items(AnnouncementButton)
        self.expire_drafts.start()

    def cog_unload(self):
        self.expire_drafts.cancel()
        self.bot.remove_dynamic_items(AnnouncementButton)
        self.drafts.clear()

    def prune(self):
        now = monotonic()
        for key, draft in list(self.drafts.items()):
            if not draft.lock.locked() and now >= draft.touched + DRAFT_TTL:
                del self.drafts[key]

    @tasks.loop(minutes=1)
    async def expire_drafts(self):
        self.prune()

    def get_draft(self, interaction, key, revision):
        authorized(interaction)
        self.prune()
        draft = self.drafts.get(key)
        if draft is None:
            raise AnnouncementError("O editor expirou ou foi encerrado. Abra outro com /comunicado criar.")
        if draft.owner != interaction.user.id or draft.guild != interaction.guild_id:
            raise AnnouncementError("Este editor pertence a outro administrador.")
        if draft.revision != revision:
            raise AnnouncementError("Este painel está desatualizado. Use os botões da versão mais recente.")
        if draft.lock.locked():
            raise AnnouncementError("O editor está processando outra ação. Aguarde e tente novamente.")
        draft.touched = monotonic()
        return draft

    def current_channel(self, interaction, draft, *, final=False):
        channel = interaction.guild.get_channel(draft.channel)
        return check_channel(interaction, channel, attached=bool(draft.media),
                             mention=draft.spec["mention"] if final else "")

    @staticmethod
    async def transition(interaction, draft, *, confirming=False):
        revision = draft.revision + 1
        options = dict(
            view=editor_view(draft, revision, confirming=confirming), allowed_mentions=NO_PINGS,
            content=f"Confirmar a publicação em <#{draft.channel}>?" if confirming else None,
            embed=None if confirming else editor_embed(draft),
        )
        if interaction.response.is_done():
            await interaction.edit_original_response(**options)
        else:
            await interaction.response.edit_message(**options)
        draft.revision, draft.confirming = revision, confirming

    async def dispatch(self, interaction, key, revision, action):
        draft = self.get_draft(interaction, key, revision)
        valid = CONFIRM_CONTROLS if draft.confirming else EDITOR_CONTROLS
        if action not in {entry[0] for row in valid for entry in row}:
            raise AnnouncementError("Esta ação não está disponível nesta etapa do editor.")
        async with draft.lock:
            if action in MODAL_FIELDS:
                self.check_room(draft, action)
                return await interaction.response.send_modal(AnnouncementModal(self, draft, action))
            if action == "preview":
                payload = announcement_payload(draft.spec, draft.media, preview=True)
                await interaction.response.defer(ephemeral=True, thinking=True)
                return await interaction.followup.send(ephemeral=True, **payload)
            if action == "publish":
                validate_spec(draft.spec, require_text=True)
                self.current_channel(interaction, draft, final=True)
                return await self.transition(interaction, draft, confirming=True)
            if action == "back":
                return await self.transition(interaction, draft)
            if action == "confirm":
                return await self.publish(interaction, draft)
            if action == "cancel":
                await interaction.response.edit_message(content="Editor cancelado.", embed=None, view=None,
                                                        allowed_mentions=NO_PINGS)
                self.drafts.pop(key, None)
                return
            spec = deepcopy(draft.spec)
            if action == "divider":
                self.check_room(draft, action)
                spec["blocks"].append({"type": "divider"})
            elif action == "undo":
                if not spec["blocks"]:
                    raise AnnouncementError("Ainda não há seção ou divisor para desfazer.")
                spec["blocks"].pop()
            elif action == "remove-link":
                if not spec["links"]:
                    raise AnnouncementError("Ainda não há botão para remover.")
                spec["links"].pop()
            await self.apply_edit(interaction, draft, spec, draft.media)

    @staticmethod
    def check_room(draft, action):
        if action in {"divider", "section"} and len(draft.spec["blocks"]) >= MAX_BLOCKS:
            raise AnnouncementError(f"Você já atingiu o limite de {MAX_BLOCKS} seções e divisores.")
        if action == "link" and len(draft.spec["links"]) >= MAX_LINKS:
            raise AnnouncementError(f"Você já atingiu o limite de {MAX_LINKS} botões.")

    async def submit(self, interaction, key, revision, action, values):
        draft = self.get_draft(interaction, key, revision)
        if draft.confirming:
            raise AnnouncementError("Volte ao editor para alterar o comunicado.")
        async with draft.lock:
            self.check_room(draft, action)
            for name, label, maximum, required, _ in MODAL_FIELDS[action][1]:
                value = values[name]
                if (required and not value) or len(value) > maximum:
                    raise AnnouncementError(f"Confira o campo {label}. O máximo é de {maximum} caracteres.")
            spec, media = deepcopy(draft.spec), draft.media
            if action == "title":
                spec.update(title=values["title"], body=values["body"])
            elif action == "section":
                spec["blocks"].append(dict(type="section", title=values["section_title"], body=values["section_body"]))
            elif action == "link":
                spec["links"].append(dict(label=values["label"], url=validate_url(values["url"])))
            elif action == "appearance":
                banner = values["bannerUrl"]
                if banner and banner.casefold() != "remover":
                    spec["bannerUrl"], media = validate_url(banner, https_only=True), None
                else:
                    spec["bannerUrl"] = ""
                    if banner:
                        media = None
                if not re.fullmatch(r"#?[0-9a-fA-F]{6}", values["color"]):
                    raise AnnouncementError("Informe uma cor hexadecimal de seis dígitos, como #107D1F.")
                mention = normalize_mention(values["mention"])
                spec.update(mention=mention, color=int(values["color"].removeprefix("#"), 16), footer=values["footer"])
                if mention and mention not in {"everyone", "here"} and not interaction.guild.get_role(int(mention)):
                    raise AnnouncementError("O cargo informado não existe no servidor.")
            await self.apply_edit(interaction, draft, spec, media)

    async def apply_edit(self, interaction, draft, spec, media):
        validate_spec(spec)
        previous_spec, previous_media = draft.spec, draft.media
        draft.spec, draft.media = spec, media
        try:
            await self.transition(interaction, draft)
        except BaseException:
            draft.spec, draft.media = previous_spec, previous_media
            raise

    async def publish(self, interaction, draft):
        await interaction.response.defer()
        try:
            # Fetch again on confirmation so channel overwrites and channel deletion are reflected.
            channel = await interaction.guild.fetch_channel(draft.channel)
            check_channel(interaction, channel, attached=bool(draft.media), mention=draft.spec["mention"])
            message = await channel.send(nonce=draft.key, **announcement_payload(draft.spec, draft.media))
        except (AnnouncementError, discord.HTTPException) as error:
            if isinstance(error, discord.HTTPException):
                LOG.warning("[COMUNICADOS] Falha ao publicar %s | canal=%s | HTTP=%s", draft.key, draft.channel,
                            error.status, exc_info=True)
                if error.status >= 500:
                    return await private_notice(interaction, "O Discord não confirmou o envio. Confira o canal antes de tentar novamente.")
                text = "O Discord recusou a publicação. Confira as permissões no canal e tente novamente."
            else:
                text = str(error)
            await self.transition(interaction, draft)
            return await private_notice(interaction, text)

        # Once Discord has a message ID the draft can never resend, even if MySQL or the reply fails.
        self.drafts.pop(draft.key, None)
        media_key = token_hex(8) + draft.media[1] if draft.media else None
        attachments = {"comunicado:" + media_key: draft.media[0]} if draft.media else None
        now = timestamp()
        record = dict(id=draft.key, guild=str(draft.guild), channel=str(draft.channel), message=str(message.id),
                      spec=deepcopy(draft.spec), media=media_key, author=str(draft.owner), editor=str(draft.owner),
                      created=now, updated=now, revision=1)

        def save(state):
            records = state.setdefault("comunicadosOficiais", {})
            if draft.key in records:
                raise RuntimeError("Código de comunicado já utilizado.")
            records[draft.key] = record

        try:
            await self.store.update(save, attachments=attachments)
        except Exception:
            LOG.exception("[COMUNICADOS] Mensagem enviada sem registro no MySQL | código=%s | canal=%s | mensagem=%s",
                          draft.key, draft.channel, message.id)
            text = (f"O comunicado foi enviado em [ver mensagem]({message.jump_url}) (ID `{message.id}`), "
                    "mas o registro no MySQL falhou. Não publique novamente.")
        else:
            text = (f"Comunicado `{draft.key}` publicado em [ver mensagem]({message.jump_url}). "
                    f"ID da mensagem `{message.id}`.")
        await interaction.edit_original_response(content=text, embed=None, view=None, allowed_mentions=NO_PINGS)

    @comunicado.command(name="criar", description="Abre o editor de um novo comunicado")
    @app_commands.describe(canal="Canal de texto ou de anúncios", banner="Imagem opcional (até 8 MB)")
    async def create(self, interaction: discord.Interaction, canal: discord.TextChannel, banner: discord.Attachment | None = None):
        try:
            authorized(interaction)
            check_channel(interaction, canal, attached=banner is not None)
            self.prune()
            if len(self.drafts) >= MAX_DRAFTS:
                raise AnnouncementError(f"Já há {MAX_DRAFTS} editores abertos. Aguarde um deles ser concluído.")
            if banner and not 0 < banner.size <= MAX_BYTES:
                raise AnnouncementError("O banner deve ter até 8 MB.")
        except AnnouncementError as error:
            return await private_notice(interaction, str(error))

        draft = Draft(token_hex(8), interaction.user.id, interaction.guild_id, canal.id)
        self.drafts[draft.key] = draft
        opened = False
        try:
            await interaction.response.defer(ephemeral=True, thinking=True)
            if banner:
                data = await banner.read()
                if len(data) != banner.size or not 0 < len(data) <= MAX_BYTES:
                    raise AnnouncementError("O banner chegou incompleto ou excede 8 MB.")
                draft.media = data, image_ext(data)
            await interaction.edit_original_response(embed=editor_embed(draft),
                                                     view=editor_view(draft, draft.revision), allowed_mentions=NO_PINGS)
            opened = True
        except (AnnouncementError, CampaignError) as error:
            await interaction.edit_original_response(content=str(error), allowed_mentions=NO_PINGS)
        finally:
            if not opened:
                self.drafts.pop(draft.key, None)
