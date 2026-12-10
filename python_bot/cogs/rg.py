import asyncio
import io
import logging
import math
import re
from collections import defaultdict
from contextlib import suppress
from datetime import date, datetime
from secrets import randbelow
from uuid import uuid4

import discord
from discord import app_commands
from discord.ext import commands
from ..panel_ui import panel_layout, send_panel

from ..config import GUILD_ID, RG_REVIEW_CHANNEL
from ..runtime_logging import LOG, LoggedModal, LoggedView, log_discord_failure
from ..storage import MySQLStorage
from .rg_photo import CampaignError, MAX_BYTES, image_ext, owner_and_slot, rg_card, slot_key, timestamp
from .rg_views import (
    NO_PINGS, detail, link_replacement, message_photo, panel_embed, publication_ids, rg_staff, update_publication,
)
from .whitelist import VERIFIED, is_staff, respond

log = logging.getLogger(__name__)
GUILD = discord.Object(id=GUILD_ID)
SLOTS = [app_commands.Choice(name=f"Personagem {slot}", value=slot) for slot in (1, 2)]
PHOTO = re.compile(r"foto\.(png|jpg|gif|webp)")


class CharacterError(Exception):
    pass


def choose_slot(records, owner, slot):
    if slot is not None:
        return slot_key(owner, slot)
    keys = [slot_key(owner, candidate) for candidate in (1, 2)]
    found = [key for key in keys if key in records]
    if len(found) > 1:
        raise CharacterError("Este jogador possui dois personagens. Selecione o personagem no comando.")
    return (found or keys)[0]


def mention_character(key):
    owner, slot = owner_and_slot(key)
    return f"<@{owner}>" + (" (personagem 2)" if slot == 2 else "")


async def locate_publication(bot, record):
    thread = record.get("thread_id")
    channel_id, message_id = publication_ids(record)
    if not channel_id or not message_id:
        return None, "sem referência"
    try:
        channel = await bot.fetch_channel(int(channel_id))
        if thread and not isinstance(channel, discord.Thread):
            return None, "inacessível"
        return await channel.fetch_message(int(message_id)), "ok"
    except discord.NotFound:
        return None, "ausente"
    except (AttributeError, ValueError, discord.HTTPException):
        return None, "inacessível"


PUBLIC_CHANNEL = 1571661647414694089
BLOOD = {"A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"}
FIELDS = (
    ("nome", "Nome completo do personagem", 60), ("nascimento", "Nascimento (DD/MM/AAAA)", 10),
    ("genero", "Gênero", 20), ("nacionalidade", "Nacionalidade", 30), ("estado_civil", "Estado civil", 20),
)


def valid_birth(value):
    try:
        result = datetime.strptime(value, "%d/%m/%Y").date()
    except ValueError:
        raise CharacterError("Data de nascimento inválida. Use DD/MM/AAAA.") from None
    if result >= date.today():
        raise CharacterError("A data de nascimento precisa estar no passado.")
    return result.strftime("%d/%m/%Y")


def unique_cpf(data):
    def digit(value):
        rem = sum(int(char) * weight for char, weight in zip(value, range(len(value) + 1, 1, -1))) % 11
        return str(11 - rem if rem >= 2 else 0)
    used = {row.get("cpf") for row in data["rgs"].values()}
    used.update(row.get("dados", {}).get("cpf") for row in data.get("rg_pendentes", {}).values())
    for _ in range(10000):
        base = f"{randbelow(10**9):09d}"
        if len(set(base)) == 1:
            continue
        base += digit(base)
        base += digit(base)
        value = f"{base[:3]}.{base[3:6]}.{base[6:9]}-{base[9:]}"
        if value not in used:
            return value
    raise CharacterError("Não foi possível gerar um CPF RP único.")


def unique_number(data):
    used = {row.get("numero") for row in data["rgs"].values()}
    for _ in range(10000):
        number = str(randbelow(90_000_000) + 10_000_000)
        value = f"{number[:2]}.{number[2:5]}.{number[5:]}-{sum(map(int, number)) % 10}"
        if value not in used:
            return value
    raise CharacterError("Não foi possível gerar um número de RG único.")


def form_allowed(interaction, edit):
    if edit:
        return rg_staff(interaction)
    return (
        interaction.guild_id == GUILD_ID and isinstance(interaction.user, discord.Member)
        and interaction.user.get_role(VERIFIED) is not None
    )


class PersonFields(LoggedModal):
    def __init__(self, cog, key, original=None):
        super().__init__(title="Seu RG (1/2)", timeout=300)
        self.cog, self.key, self.original = cog, key, original
        self.inputs = {}
        for field, label, length in FIELDS:
            item = discord.ui.TextInput(label=label, max_length=length, default=(original or {}).get(field))
            self.inputs[field] = item
            self.add_item(item)

    async def on_submit(self, interaction):
        if not form_allowed(interaction, self.original is not None):
            return await respond(interaction, "Você não tem permissão para alterar este RG.")
        values = {name: item.value.strip() for name, item in self.inputs.items()}
        if not all(values.values()):
            return await respond(interaction, "Preencha todos os campos.")
        try:
            values["nascimento"] = valid_birth(values["nascimento"])
        except CharacterError as error:
            return await respond(interaction, str(error))
        await interaction.response.send_message(
            "Continue para informar o tipo sanguíneo e enviar a foto do personagem.",
            view=ContinueRG(self.cog, self.key, self.original, values, interaction.user.id),
            ephemeral=True,
        )


class ContinueRG(LoggedView):
    def __init__(self, cog, key, original, values, owner):
        super().__init__(timeout=300)
        self.cog, self.key, self.original, self.values, self.owner = cog, key, original, values, owner

    @discord.ui.button(label="Continuar", emoji="➡️", style=discord.ButtonStyle.primary)
    async def proceed(self, interaction, _):
        if interaction.user.id != self.owner or not form_allowed(interaction, self.original is not None):
            return await respond(interaction, "Formulário de outro usuário ou sem permissão.")
        await interaction.response.send_modal(PhotoFields(self.cog, self.key, self.original, self.values))


class PhotoFields(LoggedModal):
    def __init__(self, cog, key, original, values):
        super().__init__(title="Seu RG (2/2)", timeout=300)
        self.cog, self.key, self.original, self.values = cog, key, original, values
        self.blood = discord.ui.TextInput(max_length=3, default=(original or {}).get("sangue"))
        self.add_item(discord.ui.Label(text="Tipo sanguíneo", component=self.blood))
        self.photo = discord.ui.FileUpload(required=original is None, max_values=1)
        self.add_item(discord.ui.Label(text="Foto do personagem", component=self.photo))

    async def on_submit(self, interaction):
        if not form_allowed(interaction, self.original is not None):
            return await respond(interaction, "Você não tem permissão para alterar este RG.")
        await interaction.response.defer(ephemeral=True, thinking=True)
        try:
            data = {**self.values, "sangue": self.blood.value.strip().upper()}
            if data["sangue"] not in BLOOD:
                raise CharacterError("Tipo sanguíneo inválido.")
            photo = filename = None
            if self.photo.values:
                item = self.photo.values[0]
                if not 0 < item.size <= MAX_BYTES:
                    raise CharacterError("A foto deve ter até 8 MB.")
                photo = await item.read()
                if len(photo) != item.size:
                    raise CharacterError("Foto incompleta.")
                filename = "foto" + image_ext(photo)
            if self.original is None:
                if not photo:
                    raise CharacterError("Anexe a foto do personagem.")
                await self.cog.new_request(self.key, data, photo, filename)
                await respond(interaction, "Pedido de RG enviado para a staff.")
            else:
                await self.cog.save_edit(self.key, self.original, data, photo, filename)
                await respond(interaction, "RG atualizado.")
        except (CharacterError, CampaignError) as error:
            await respond(interaction, str(error))


class RGPanel(LoggedView):
    def __init__(self, cog):
        super().__init__(timeout=None)
        self.cog = cog

    @discord.ui.button(label="Fazer RG", emoji="🪪", style=discord.ButtonStyle.primary, custom_id="rg_iniciar")
    async def open(self, interaction, _):
        if not form_allowed(interaction, False):
            return await respond(interaction, "Você precisa estar na whitelist para fazer um RG.")
        data = await self.cog.store.read()
        view = LoggedView(timeout=300)
        lines, buttons = [], []
        for slot in (1, 2):
            key = slot_key(interaction.user.id, slot)
            pending = data.get("rg_pendentes", {}).get(key)
            registered = data["rgs"].get(key)
            if registered:
                summary = f"{discord.utils.escape_markdown(str(registered.get('nome') or 'Cidadão'))[:100]} • RG `{registered['numero']}`"
            else:
                summary = "Pedido em análise" if pending else "Disponível para cadastro"
            lines.append(f"**Personagem {slot}** — {summary}")
            if not registered and not pending:
                button = discord.ui.Button(label=f"Fazer RG {slot}", emoji="🪪", style=discord.ButtonStyle.primary)
                button.callback = self.cog.start_slot(interaction.user.id, key)
                buttons.append(button)
        for button in buttons:
            view.add_item(button)
        card = panel_embed("🪪 Registro de personagens",
                           "\n\n".join(lines) + "\n\nCada personagem possui RG e CPF próprios. Use somente dados do RP.")
        await send_panel(interaction, card, view)


class ReviewRG(LoggedView):
    def __init__(self, cog):
        super().__init__(timeout=None)
        self.cog = cog

    async def interaction_check(self, interaction):
        if rg_staff(interaction) and interaction.channel_id == RG_REVIEW_CHANNEL:
            return True
        await respond(interaction, "Análise de RG restrita à staff no canal de revisão.")
        return False

    @discord.ui.button(label="Aprovar", emoji="✅", style=discord.ButtonStyle.success, custom_id="rg_aprovar")
    async def approve(self, interaction, _):
        await self.cog.decide(interaction, interaction.message)

    @discord.ui.button(label="Negar", emoji="❌", style=discord.ButtonStyle.danger, custom_id="rg_negar")
    async def deny(self, interaction, _):
        await interaction.response.send_modal(RGDeny(self.cog, interaction.message))


class RGDeny(LoggedModal, title="Motivo da negativa"):
    reason = discord.ui.TextInput(label="Motivo", style=discord.TextStyle.paragraph, max_length=500)

    def __init__(self, cog, message):
        super().__init__(timeout=300)
        self.cog, self.message = cog, message

    async def on_submit(self, interaction):
        await self.cog.decide(interaction, self.message, self.reason.value.strip())


class RG(commands.Cog):
    def __init__(self, bot: commands.Bot, store: MySQLStorage):
        self.bot, self.store = bot, store
        self.lock = asyncio.Lock()
        self.panel_view = RGPanel(self)
        self.review_view = ReviewRG(self)

    async def cog_load(self):
        self.bot.add_view(self.panel_view)
        self.bot.add_view(self.review_view)

    def cog_unload(self):
        self.panel_view.stop()
        self.review_view.stop()

    def start_slot(self, member, key):
        async def callback(interaction):
            if interaction.user.id != member or not form_allowed(interaction, False):
                return await respond(interaction, "Escolha de personagem indisponível.")
            await interaction.response.send_modal(PersonFields(self, key))
        return callback

    @app_commands.guilds(GUILD)
    @app_commands.default_permissions()
    @app_commands.command(name="painel-rg", description="Envia painel de RG (staff)")
    @app_commands.describe(banner="Imagem opcional")
    async def panel(self, interaction: discord.Interaction, banner: discord.Attachment | None = None):
        if not rg_staff(interaction):
            return await respond(interaction, "Só a staff pode usar este recurso.")
        await interaction.response.defer(ephemeral=True)
        card = panel_embed("🪪 RG | Gramado Brasil Roleplay",
                           "**Cadastre seu personagem**\nCidadãos aprovados na whitelist podem cadastrar até dois personagens. "
                           "Preencha as duas etapas, envie a foto e aguarde a revisão. Use apenas dados do RP.")
        files = []
        if banner:
            if not 0 < banner.size <= MAX_BYTES:
                return await respond(interaction, "O banner deve ter até 8 MB.")
            content = await banner.read()
            if len(content) != banner.size:
                return await respond(interaction, "O banner chegou incompleto.")
            try:
                name = "banner" + image_ext(content)
            except CampaignError as error:
                return await respond(interaction, str(error))
            card.set_image(url=f"attachment://{name}")
            files.append(discord.File(io.BytesIO(content), name))
        await interaction.channel.send(view=panel_layout(card, self.panel_view, files=files), files=files,
                                       allowed_mentions=NO_PINGS)
        await respond(interaction, "Painel de RG enviado.")

    async def new_request(self, key, details, photo, filename):
        async with self.lock:
            state = await self.store.read()
            if key in state["rgs"] or key in state.get("rg_pendentes", {}):
                raise CharacterError("Já existe RG ou pedido em análise para este personagem.")
            details["cpf"] = unique_cpf(state)
            photo_id = "rg:" + str(uuid4())
            channel = await self.bot.fetch_channel(RG_REVIEW_CHANNEL)
            if channel.permissions_for(channel.guild.default_role).view_channel:
                raise CharacterError("O canal de análise precisa ser privado.")
            await self.store.save_attachment(photo_id, photo)
            card = rg_card({**details, "numero": "Em análise"}, key, "Novo pedido de RG", image=f"attachment://{filename}")
            message = None
            try:
                message = await channel.send(
                    files=[discord.File(io.BytesIO(photo), filename)], embed=card, view=self.review_view, allowed_mentions=NO_PINGS,
                )
                await self.store.update(lambda data: data.setdefault("rg_pendentes", {}).update({
                    key: {"msg_id": str(message.id), "dados": details, "foto": filename, "fotoAnexo": photo_id}
                }))
            except Exception:
                if message:
                    with log_discord_failure(LOG, "Falha em operação secundária de Identidade civil."):
                        await message.delete()
                await self.store.remove_attachment(photo_id)
                raise

    async def decide(self, interaction, message, reason=None):
        if not rg_staff(interaction) or interaction.channel_id != RG_REVIEW_CHANNEL:
            return await respond(interaction, "Análise de RG restrita à staff no canal de revisão.")
        if reason == "":
            return await respond(interaction, "Informe o motivo.")
        await interaction.response.defer(ephemeral=True, thinking=True)
        async with self.lock:
            data = await self.store.read()
            found = next(((key, row) for key, row in data.get("rg_pendentes", {}).items()
                          if str(row.get("msg_id")) == str(message.id)), None)
            if not found:
                return await respond(interaction, "Pedido já analisado.")
            key, request = found
            if key in data["rgs"]:
                return await respond(interaction, "O personagem já tem RG registrado; o pedido foi preservado.")
            if reason is None:
                content = await self.store.read_attachment(request["fotoAnexo"]) if request.get("fotoAnexo") else None
                if not content and message.attachments:
                    with log_discord_failure(LOG, "Falha em operação secundária de Identidade civil."):
                        content = await message.attachments[0].read()
                if not content:
                    return await respond(interaction, "Foto indisponível. Negue o pedido para permitir novo envio.")
                filename = "foto" + image_ext(content)
                photo_id = request.get("fotoAnexo")
                if not photo_id:
                    photo_id = "rg:" + str(uuid4())
                    await self.store.save_attachment(photo_id, content)
                record = {
                    **request["dados"], "numero": unique_number(data), "foto": filename,
                    "status": "aprovado", "fotoAnexo": photo_id,
                }
                channel = await self.bot.fetch_channel(PUBLIC_CHANNEL)
                published = await channel.send(
                    embed=rg_card(record, key, None, image=f"attachment://{filename}"),
                    allowed_mentions=NO_PINGS,
                    file=discord.File(io.BytesIO(content), filename),
                )
                record.update(canal_id=str(channel.id), msg_id=str(published.id))
                def approve(state):
                    if key in state["rgs"]:
                        raise CharacterError("RG já cadastrado.")
                    state["rgs"][key] = record
                    state["rg_pendentes"].pop(key)
                try:
                    await self.store.update(approve)
                except Exception:
                    with log_discord_failure(LOG, "Falha em operação secundária de Identidade civil."):
                        await published.delete()
                    raise
            else:
                await self.store.update(lambda state: state["rg_pendentes"].pop(key))
                if request.get("fotoAnexo"):
                    await self.store.remove_attachment(request["fotoAnexo"])
        text = "RG aprovado." if reason is None else f"RG negado. Motivo: {reason}"
        with log_discord_failure(LOG, "Falha em operação secundária de Identidade civil."):
            review = rg_card(
                record if reason is None else {**request["dados"], "numero": "—"}, key, "Revisão de cadastro",
                image=message_photo(message),
                decision=("Aprovado" if reason is None else "Negado", interaction.user.id, reason),
            )
            replacement = await update_publication(message, review)
            await link_replacement(message, replacement)
        with log_discord_failure(LOG, "Falha em operação secundária de Identidade civil."):
            owner, _ = owner_and_slot(key)
            member = await self.bot.fetch_user(owner)
            await member.send(text)
        await respond(interaction, text)

    @app_commands.guilds(GUILD)
    @app_commands.default_permissions()
    @app_commands.command(name="rg-editar", description="Edita RG de alguém (staff)")
    @app_commands.choices(personagem=SLOTS)
    async def edit(self, interaction: discord.Interaction, pessoa: discord.User, personagem: int | None = None):
        if not rg_staff(interaction):
            return await respond(interaction, "Só a staff pode usar este recurso.")
        records = (await self.store.read())["rgs"]
        try:
            key = choose_slot(records, pessoa.id, personagem)
        except CharacterError as error:
            return await respond(interaction, str(error))
        original = records.get(key)
        if not original or original.get("status") == "processando" or original.get("excluindoV38"):
            return await respond(interaction, "RG inexistente ou em processamento.")
        await interaction.response.send_modal(PersonFields(self, key, original))

    async def save_edit(self, key, original, values, photo, filename):
        async with self.lock:
            data = await self.store.read()
            if data["rgs"].get(key) != original:
                raise CharacterError("O RG mudou. Abra o formulário novamente.")
            message, status = await locate_publication(self.bot, original)
            if not message:
                raise CharacterError(f"Publicação {status}. Os dados foram preservados.")
            record = {**original, **values}
            if not record.get("cpf"):
                record["cpf"] = unique_cpf(data)
            original_image = message_photo(message)
            old_attachments = list(message.attachments)
            attachments = None
            rollback_attachments = None
            rollback_image = original_image
            if photo:
                old = next((att for att in old_attachments if att.url == original_image), None)
                retained = [att for att in old_attachments if att is not old]
                rollback_attachments = retained.copy()
                if old and not message.flags.components_v2:
                    rollback_attachments.append(await old.to_file())
                    rollback_image = f"attachment://{old.filename}"
                identifier = "rg:" + str(uuid4())
                await self.store.save_attachment(identifier, photo)
                record.update(foto=filename, fotoAnexo=identifier)
                attachments = [discord.File(io.BytesIO(photo), filename), *retained]
            image = f"attachment://{filename}" if photo else original_image
            card = rg_card(record, key, None, image=image)
            updated = None
            try:
                updated = await update_publication(message, card, attachments=attachments)
                if updated.id != message.id:
                    record.update(canal_id=str(updated.channel.id), msg_id=str(updated.id))

                def persist(state):
                    if state["rgs"].get(key) != original:
                        raise CharacterError("O RG mudou durante a edição.")
                    state["rgs"][key] = record
                    account = state.get("economia", {}).get("contas", {}).get(key)
                    if account and account.get("rg") == record["numero"]:
                        account["nome"] = record["nome"]
                await self.store.update(persist)
            except Exception:
                if updated is not None:
                    with log_discord_failure(LOG, "Falha ao reverter a publicação de RG."):
                        if updated.id != message.id:
                            await updated.delete()
                        else:
                            await message.edit(
                                embed=rg_card(original, key, None, image=rollback_image),
                                **({"attachments": rollback_attachments} if photo else {}),
                                allowed_mentions=NO_PINGS,
                            )
                if photo:
                    await self.store.remove_attachment(record["fotoAnexo"])
                raise
            finally:
                for item in rollback_attachments or ():
                    if isinstance(item, discord.File):
                        item.close()
            await link_replacement(message, updated)

    @app_commands.guilds(GUILD)
    @app_commands.default_permissions()
    @app_commands.command(name="rg-apagar", description="Exclui RG e histórico policial (staff)")
    @app_commands.choices(personagem=SLOTS)
    async def delete(self, interaction: discord.Interaction, pessoa: discord.User, personagem: int | None = None):
        if not is_staff(interaction):
            return await respond(interaction, "Só a staff pode usar este recurso.")
        await interaction.response.defer(ephemeral=True)
        try:
            async with self.lock:
                records = (await self.store.read())["rgs"]
                key = choose_slot(records, pessoa.id, personagem)
                original = records.get(key)
                if not original:
                    raise CharacterError("Este membro não tem RG.")
                message, status = await locate_publication(self.bot, original)
                if status in {"inacessível", "sem referência"}:
                    raise CharacterError("Não foi possível verificar a publicação do RG. Dados preservados.")
                def reserve(state):
                    if state.get("economia", {}).get("contas", {}).get(key):
                        raise CharacterError("Encerre a conta bancária desse personagem antes de excluir o RG.")
                    if state["rgs"].get(key) != original:
                        raise CharacterError("O RG mudou durante a operação.")
                    state["rgs"][key]["excluindoV38"] = True
                await self.store.update(reserve, backup="rg_apagar")
                try:
                    if message:
                        with suppress(discord.NotFound):
                            if original.get("thread_id"):
                                await message.channel.delete()
                            else:
                                await message.delete()
                    def remove(state):
                        record = state["rgs"].get(key)
                        if not record or record.get("numero") != original["numero"] or not record.get("excluindoV38"):
                            raise CharacterError("O RG mudou durante a operação.")
                        del state["rgs"][key]
                        when = timestamp()
                        for doc in state.get("documentos", {}).values():
                            if str(doc.get("uid")) == key and doc.get("rg") == original["numero"]:
                                doc.update(arquivadoEm=when, arquivadoPor=str(interaction.user.id))
                        if economy := state.get("economia"):
                            economy.setdefault("v38HistoryCutoff", {})[key] = when
                            economy.get("creditosPendentesExclusao", {}).pop(key, None)
                        removed = 0
                        section = state.get("policial", {})
                        rows = section.get("registros", {})
                        queue = section.setdefault("exclusoes_pendentes", [])
                        for code, row in list(rows.items()):
                            if str(row.get("uid")) == key:
                                removed += 1
                                del rows[code]
                                if row.get("tipo") in {"multa", "prisao"} and not any(item["id"] == code for item in queue):
                                    queue.append(dict(id=code, uid=key, tipo=row["tipo"], mensagem_id=row.get("mensagem_id")))
                        return removed
                    count = await self.store.update(remove)
                except Exception:
                    def release(state):
                        record = state["rgs"].get(key)
                        if record and record.get("numero") == original["numero"]:
                            record.pop("excluindoV38", None)
                    await self.store.update(release)
                    raise
        except CharacterError as error:
            return await respond(interaction, str(error))
        await respond(interaction, f"RG excluído. {count} registro(s) policial(is) removido(s).")

    @app_commands.guilds(GUILD)
    @app_commands.command(name="rg", description="Consulta RG de um cidadão")
    @app_commands.describe(pessoa="Cidadão", personagem="Qual RG do jogador?")
    @app_commands.choices(personagem=SLOTS)
    async def consult(self, interaction: discord.Interaction, pessoa: discord.User, personagem: int | None = None):
        await interaction.response.defer()
        records = (await self.store.read())["rgs"]
        try:
            key = choose_slot(records, pessoa.id, personagem)
        except CharacterError:
            card = panel_embed("🪪 Registros do cidadão",
                               f"Titular <@{pessoa.id}> • Use a opção **personagem** em /rg para ver a ficha e a foto.")
            for slot in (1, 2):
                record = records[slot_key(pessoa.id, slot)]
                card.add_field(name=f"Personagem {slot}", value=f"{detail(record.get('nome'))}\nRG `{detail(record.get('numero'))}`")
            return await interaction.edit_original_response(embed=card, allowed_mentions=NO_PINGS)
        record = records.get(key)
        if not record:
            return await interaction.edit_original_response(content=f"{mention_character(key)} ainda não tem RG.")
        if record.get("status") == "processando":
            return await interaction.edit_original_response(content="RG ainda em processamento.")
        image = None
        filename = record.get("foto") or ""
        files = []
        if record.get("fotoAnexo") and PHOTO.fullmatch(filename):
            photo = await self.store.read_attachment(record["fotoAnexo"])
            if photo:
                image = f"attachment://{filename}"
                files.append(discord.File(io.BytesIO(photo), filename))
        message, _ = await locate_publication(self.bot, record)
        if message and not image:
            image = message_photo(message)
        card = rg_card(record, key, None, image=image)
        options = {}
        if message:
            options["view"] = discord.ui.View().add_item(discord.ui.Button(label="Abrir publicação do RG", emoji="🔗", url=message.jump_url))
        await interaction.edit_original_response(embed=card, attachments=files, allowed_mentions=NO_PINGS, **options)

    @app_commands.guilds(GUILD)
    @app_commands.default_permissions()
    @app_commands.command(name="rg-verificar", description="Verifica RGs incompletos ou sem publicação (staff)")
    @app_commands.describe(pagina="Página, 40 RGs por vez")
    async def verify(self, interaction: discord.Interaction, pagina: app_commands.Range[int, 1] = 1):
        if not rg_staff(interaction):
            return await interaction.response.send_message("Só a staff pode usar este recurso.", ephemeral=True)
        await interaction.response.defer(ephemeral=True)
        entries = list((await self.store.read())["rgs"].items())
        count = max(1, math.ceil(len(entries) / 40))
        page = min(pagina, count)
        issues = defaultdict(list)
        for key, record in entries[(page - 1) * 40:page * 40]:
            if record.get("status") == "processando":
                status = "processando"
            else:
                _, status = await locate_publication(self.bot, record)
            if status != "ok":
                issues[status].append(mention_character(key))
        card = panel_embed(f"Verificação de RG • página {page}/{count}")
        for status in ("processando", "ausente", "inacessível", "sem referência"):
            rows = issues[status]
            value = ", ".join(rows) or "Nenhum"
            for start in range(0, len(value), 1000):
                card.add_field(name=f"{status.capitalize()} • {len(rows)}", value=value[start:start+1000], inline=False)
        await interaction.edit_original_response(embed=card, allowed_mentions=NO_PINGS)
