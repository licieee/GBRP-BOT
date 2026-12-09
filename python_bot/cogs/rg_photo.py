import asyncio
import io
import logging
import time
from uuid import uuid4

import discord
from discord import app_commands
from discord.ext import commands, tasks

from ..config import GUILD_ID, RG_DEADLINE, RG_REVIEW_CHANNEL, RG_REVIEW_ROLE
from ..runtime_logging import LOG, LoggedModal, LoggedView, log_discord_failure
from ..storage import MySQLStorage
from .rg_views import (
    identity_card, link_replacement, message_photo, publication_ids, rg_staff, update_publication,
)

log = logging.getLogger(__name__)
DEADLINE_MS = int(RG_DEADLINE.timestamp() * 1000)
DEADLINE_TEXT = "20/12/2026 às 17h (horário de Brasília)"
MAX_BYTES = 8 * 1024 * 1024


class CampaignError(Exception):
    pass


def timestamp() -> int:
    return time.time_ns() // 1_000_000


def slot_key(owner: int, slot: int) -> str:
    return str(owner) if slot == 1 else f"99{owner:020d}"


def owner_and_slot(key: str) -> tuple[int, int]:
    if len(key) == 22 and key.startswith("99"):
        return int(key[2:]), 2
    return int(key), 1


def eligible(record) -> bool:
    return bool(record and record.get("numero") and record.get("status", "aprovado") == "aprovado"
                and not record.get("excluindoV38"))


def campaign_entry(state, key):
    entry = state.get("campanhaFotoRG", {}).get("entries", {}).get(key)
    record = state["rgs"].get(key)
    if entry and eligible(record) and record["numero"] == entry["numero"]:
        return entry
    return None


def image_ext(data: bytes) -> str:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if data.startswith((b"GIF89a", b"GIF87a")):
        return ".gif"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return ".webp"
    raise CampaignError("Envie uma imagem PNG, JPG, GIF ou WEBP.")


def rg_card(record, key, title, **options):
    return identity_card(record, *owner_and_slot(key), title, **options)


class ReviewReason(LoggedModal):
    motivo = discord.ui.TextInput(
        label="Motivo da decisão", style=discord.TextStyle.paragraph, max_length=500
    )

    def __init__(self, cog, action, key, request_id, message):
        super().__init__(title="Aprovar foto" if action == "aprovar" else "Declinar foto")
        self.cog = cog
        self.action = action
        self.key = key
        self.request_id = request_id
        self.message = message

    async def on_submit(self, interaction: discord.Interaction):
        try:
            self.cog.check_staff(interaction)
            reason = self.motivo.value.strip()
            if not reason:
                raise CampaignError("Informe o motivo da decisão.")
            await interaction.response.defer(ephemeral=True, thinking=True)
            await self.cog.decide(interaction, self.action, self.key, self.request_id, self.message, reason)
        except CampaignError as error:
            await self.cog.respond(interaction, str(error))


class ReviewButton(
    discord.ui.DynamicItem[discord.ui.Button],
    template=r"rgfoto:(?P<action>aprovar|negar):(?P<key>\d{15,22}):(?P<request>[a-f0-9-]{36})",
):
    def __init__(self, action, key, request_id):
        self.action, self.key, self.request_id = action, key, request_id
        super().__init__(discord.ui.Button(
            custom_id=f"rgfoto:{action}:{key}:{request_id}",
            label="Aprovar" if action == "aprovar" else "Declinar",
            style=discord.ButtonStyle.success if action == "aprovar" else discord.ButtonStyle.danger,
        ))

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(match["action"], match["key"], match["request"])

    async def callback(self, interaction: discord.Interaction):
        cog = interaction.client.get_cog("RGPhoto")
        if cog is None:
            return
        try:
            cog.check_staff(interaction)
            message = interaction.message
            if not message:
                raise CampaignError("Não foi possível identificar o pedido.")
            cog.pending(await cog.store.read(), self.key, self.request_id, message.id)
            await interaction.response.send_modal(
                ReviewReason(cog, self.action, self.key, self.request_id, message)
            )
        except CampaignError as error:
            await cog.respond(interaction, str(error))


@app_commands.guilds(discord.Object(id=GUILD_ID))
class RGPhoto(commands.GroupCog, group_name="atualizar", group_description="Atualização temporária do RG"):
    def __init__(self, bot: commands.Bot, store: MySQLStorage):
        self.bot = bot
        self.store = store
        self._lock = asyncio.Lock()
        self._attempts = {}

    async def cog_load(self):
        state = await self.store.read()
        if timestamp() < DEADLINE_MS and "campanhaFotoRG" not in state:
            def initialize(data):
                data.setdefault("campanhaFotoRG", {"deadline": DEADLINE_MS, "entries": {
                    key: {"numero": row["numero"], "status": "aguardando"}
                    for key, row in data["rgs"].items() if eligible(row)
                }})
            await self.store.update(initialize)
        self.bot.add_dynamic_items(ReviewButton)
        self.campaign_clock.start()

    def cog_unload(self):
        self.campaign_clock.cancel()
        self.bot.remove_dynamic_items(ReviewButton)

    @staticmethod
    async def respond(interaction, message):
        if interaction.response.is_done():
            await interaction.edit_original_response(content=message)
        else:
            await interaction.response.send_message(message, ephemeral=True)

    @staticmethod
    def require_open():
        if timestamp() >= DEADLINE_MS:
            raise CampaignError(f"O prazo encerrou em {DEADLINE_TEXT}.")

    @classmethod
    def check_staff(cls, interaction):
        if (
            interaction.guild_id != GUILD_ID or interaction.channel_id != RG_REVIEW_CHANNEL
            or not (rg_staff(interaction) or any(
                role.id == RG_REVIEW_ROLE for role in getattr(interaction.user, "roles", ())
            ))
        ):
            raise CampaignError("Somente a staff autorizada pode analisar essas fotos.")
        cls.require_open()

    @staticmethod
    def pending(state, key, request_id, message_id):
        entry = campaign_entry(state, key)
        if (
            not entry or entry["status"] != "pendente" or entry["requestId"] != request_id
            or str(entry["messageId"]) != str(message_id)
        ):
            raise CampaignError("Este pedido já foi analisado ou deixou de corresponder ao RG.")
        return entry

    @app_commands.command(name="rg", description="Envia nova foto para um RG já existente")
    @app_commands.describe(foto="Nova foto PNG, JPG, GIF ou WEBP (até 8 MB)", personagem="Qual RG do jogador?")
    @app_commands.choices(personagem=[
        app_commands.Choice(name="Personagem 1", value=1),
        app_commands.Choice(name="Personagem 2", value=2),
    ])
    async def atualizar_rg(
        self, interaction: discord.Interaction, foto: discord.Attachment,
        personagem: app_commands.Choice[int] | None = None,
    ):
        try:
            self.require_open()
            if interaction.guild_id != GUILD_ID:
                raise CampaignError("Comando exclusivo do Gramado Brasil Roleplay.")
            if not 0 < foto.size <= MAX_BYTES:
                raise CampaignError("A foto deve ter até 8 MB.")
            await interaction.response.defer(ephemeral=True)
            initial = await self.store.read()
            keys = [slot_key(interaction.user.id, slot) for slot in (1, 2)]
            existing = [key for key in keys if key in initial["rgs"]]
            if personagem is None and len(existing) > 1:
                raise CampaignError("Selecione o personagem que deseja atualizar.")
            key = keys[personagem.value - 1] if personagem else (existing or keys)[0]
            content = await foto.read()
            if not 0 < len(content) <= MAX_BYTES or len(content) != foto.size:
                raise CampaignError("Anexo incompleto ou maior que 8 MB.")
            await self.submit(interaction, key, content)
        except CampaignError as error:
            await self.respond(interaction, str(error))

    async def submit(self, interaction, key, content):
        async with self._lock:
            self.require_open()
            state = await self.store.read()
            entry = campaign_entry(state, key)
            if not entry or entry["status"] not in {"aguardando", "negado"}:
                raise CampaignError("O RG está fora da campanha ou já tem pedido enviado.")
            filename = "foto" + image_ext(content)
            request_id = str(uuid4())
            photo_id = "rg:" + request_id
            channel = interaction.guild.get_channel(RG_REVIEW_CHANNEL)
            if not channel or channel.permissions_for(interaction.guild.default_role).view_channel:
                raise CampaignError("O canal de revisão de RG precisa estar disponível e ser privado.")
            card = rg_card(state["rgs"][key], key, "Atualização de foto do RG", image=f"attachment://{filename}")
            view = LoggedView(timeout=None)
            for action in ("aprovar", "negar"):
                view.add_item(ReviewButton(action, key, request_id))
            await self.store.save_attachment(photo_id, content)
            message = None
            try:
                message = await channel.send(
                    file=discord.File(io.BytesIO(content), filename), embed=card, view=view,
                    allowed_mentions=discord.AllowedMentions.none(),
                )

                def enqueue(data):
                    self.require_open()
                    current = campaign_entry(data, key)
                    if not current or current["status"] not in {"aguardando", "negado"}:
                        raise CampaignError("O RG mudou durante o envio.")
                    current.update(
                        status="pendente", requestId=request_id, photoId=photo_id,
                        filename=filename, messageId=str(message.id), enviadoEm=timestamp(),
                    )

                await self.store.update(enqueue)
            except Exception:
                await self.remove_attachment(photo_id)
                if message:
                    with log_discord_failure(LOG, "Falha em operação secundária de Identidade civil."):
                        await message.delete()
                raise
            await self.respond(interaction, f"Foto enviada. A aprovação precisa ocorrer até {DEADLINE_TEXT}.")

    async def remove_attachment(self, key):
        if key:
            try:
                await self.store.remove_attachment(key)
            except Exception:
                log.warning("Não foi possível limpar um anexo da campanha.", exc_info=True)

    async def decide(self, interaction, action, key, request_id, message, reason):
        approve = action == "aprovar"
        async with self._lock:
            state = await self.store.read()
            pending = self.pending(state, key, request_id, message.id)
            if approve and not await self.store.read_attachment(pending["photoId"]):
                raise CampaignError("Foto ausente do banco. Decline o pedido para permitir novo envio.")

            def save_decision(data):
                self.require_open()
                entry = self.pending(data, key, request_id, message.id)
                entry.update(
                    status="aprovado" if approve else "negado",
                    motivo=reason, staff=str(interaction.user.id), decididoEm=timestamp(),
                )
                if approve:
                    record = data["rgs"][key]
                    old = record.get("fotoAnexo")
                    record.update(foto=entry["filename"], fotoAnexo=entry["photoId"])
                    record.pop("arquivo", None)
                    entry["publicar"] = True
                    return old
                return entry["photoId"]

            old = await self.store.update(save_decision)
            await self.remove_attachment(old)
        decision = "aprovada" if approve else "declinada"
        with log_discord_failure(LOG, "Falha em operação secundária de Identidade civil."):
            card = rg_card(
                state["rgs"][key], key, "Atualização de foto do RG", image=message_photo(message),
                decision=("Aprovado" if approve else "Negado", interaction.user.id, reason),
            )
            replacement = await update_publication(message, card)
            await link_replacement(message, replacement)
        owner, slot = owner_and_slot(key)
        with log_discord_failure(LOG, "Falha em operação secundária de Identidade civil."):
            member = await self.bot.fetch_user(owner)
            await member.send(f"A foto do personagem {slot} foi {decision}. Motivo: {reason}")
        await self.respond(interaction, f"Foto {decision}. Decisão registrada no banco.")

    async def expire(self):
        async with self._lock:
            state = await self.store.read()
            campaign = state.get("campanhaFotoRG")
            if timestamp() < DEADLINE_MS or not campaign or campaign.get("encerradoEm"):
                return

            def close(data):
                campaign = data["campanhaFotoRG"]
                pending = []
                for key, entry in campaign["entries"].items():
                    if entry["status"] == "aprovado":
                        continue
                    if entry["status"] == "pendente":
                        pending.append(entry["photoId"])
                    if campaign_entry(data, key):
                        del data["rgs"][key]
                        entry["status"] = "excluido"
                campaign["encerradoEm"] = timestamp()
                return pending

            for photo_id in await self.store.update(close, backup="antes_prazo_rg"):
                await self.remove_attachment(photo_id)

    async def publish(self, key, entry):
        record = (await self.store.read())["rgs"].get(key)
        message = replacement = None
        if record and record.get("fotoAnexo") == entry["photoId"] and record["numero"] == entry["numero"]:
            channel_id, message_id = publication_ids(record)
            if channel_id and message_id:
                try:
                    channel = await self.bot.fetch_channel(int(channel_id))
                    message = await channel.fetch_message(int(message_id))
                except discord.NotFound:
                    pass
                if message is not None:
                    content = await self.store.read_attachment(entry["photoId"])
                    if not content:
                        raise CampaignError("Foto aprovada ausente do banco.")
                    card = rg_card(record, key, None, image="attachment://" + entry["filename"])
                    replacement = await update_publication(
                        message, card, attachments=[discord.File(io.BytesIO(content), entry["filename"])],
                    )

        moved = replacement is not None and replacement.id != message.id

        def published(data):
            current = data["campanhaFotoRG"]["entries"][key]
            if current.get("photoId") != entry["photoId"]:
                raise CampaignError("O pedido de foto mudou antes da publicação.")
            if moved:
                rg = data["rgs"].get(key)
                if rg != record:
                    raise CampaignError("O RG mudou antes da atualização da publicação.")
                rg.update(canal_id=str(replacement.channel.id), msg_id=str(replacement.id))
            current["publicar"] = False

        try:
            await self.store.update(published)
        except Exception:
            if moved:
                with log_discord_failure(LOG, "Não foi possível remover a publicação substituta do RG."):
                    await replacement.delete()
            raise
        if moved:
            await link_replacement(message, replacement)

    @tasks.loop(seconds=15)
    async def campaign_clock(self):
        try:
            await self.expire()
            state = await self.store.read()
            entries = state.get("campanhaFotoRG", {}).get("entries", {})
            pending = [
                (key, entry) for key, entry in entries.items()
                if entry.get("publicar") and self._attempts.get(key, 0) <= timestamp()
            ]
            for key, entry in pending[:5]:
                try:
                    await self.publish(key, entry)
                    self._attempts.pop(key, None)
                except (discord.HTTPException, CampaignError):
                    self._attempts[key] = timestamp() + 300_000
                    log.warning("Falha ao publicar a foto do RG.", exc_info=True)
        except Exception:
            log.exception("Falha ao verificar a campanha de fotos.")

    @campaign_clock.before_loop
    async def wait_for_discord(self):
        await self.bot.wait_until_ready()
