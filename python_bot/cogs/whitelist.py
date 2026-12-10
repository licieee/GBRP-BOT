import asyncio
import io
import time
import unicodedata

import discord
from discord.ext import commands, tasks

from ..config import GUILD_ID, STAFF_ROLES
from ..panel_ui import NO_MENTIONS, panel_layout, panel_payload
from ..presentation import ACCENTS, embed_card, recolour_card
from ..runtime_logging import LOG, LoggedModal, LoggedView, log_discord_failure
from ..storage import MySQLStorage
from .rg_photo import CampaignError, image_ext

REVIEW_CHANNEL = 1571353463189803230
VERIFIED = 1529601068307316848
UNVERIFIED = 1530628223793818
DAY = 86400
QUESTIONS = (
    ("Usuário do Roblox", "Qual é o seu **usuário do Roblox**?", 50),
    ("Idade", "Qual é a sua **idade**?", 20),
    ("Experiência com roleplay", "Qual é a sua **experiência com roleplay**?\nHá quanto tempo joga ERLC ou outros jogos de RP? Em quais servidores já esteve?", 400),
    ("Função na cidade", "Qual **função** você quer exercer na cidade?\nCivil, polícia, bombeiro, paramédico... e por quê?", 300),
    ("Por que quer entrar", "**Por que você quer entrar** no nosso servidor?", 450),
    ("Regra importante", "**Cite uma regra importante** do servidor.\nDiga qual regra e explique por que ela é importante.", 400),
    ("RDM e VDM", "**O que são RDM e VDM?**\nDescreva com as suas palavras.", 400),
    ("Abordagem policial", "**Você é abordado pela polícia. O que faz?**\nDescreva como agiria em um roleplay de abordagem policial.", 500),
    ("Acidente", "**Você presencia um acidente. O que faz?**\nDescreva, passo a passo, como agiria em um roleplay de acidente.", 500),
    ("Quebra de regras", "**Você viu alguém quebrando as regras. Como age?**\nExplique o que faria dentro e fora do jogo.", 450),
)


class WhitelistError(Exception):
    pass


def unverified_roles(member):
    return [role for role in member.roles if role.id == UNVERIFIED or
            unicodedata.normalize("NFKD", role.name.casefold()).encode("ascii", "ignore").decode().strip() == "nao verificado"]


def resolved_review_layout(message):
    view = discord.ui.LayoutView.from_message(message)
    containers = [item for item in view.children if isinstance(item, discord.ui.Container)]
    for container in containers:
        rows = [item for item in container.children if isinstance(item, discord.ui.ActionRow)]
        if rows and container is not containers[0]:
            view.remove_item(container)
        else:
            for row in rows:
                container.remove_item(row)
    return view, containers[0]


def is_staff(interaction):
    return (
        interaction.guild_id == GUILD_ID
        and isinstance(interaction.user, discord.Member)
        and any(role.id in STAFF_ROLES for role in interaction.user.roles)
    )


def question(index):
    _, text, limit = QUESTIONS[index]
    return embed_card(section="Whitelist", title=f"Pergunta {index + 1}/{len(QUESTIONS)}", description=text, colour=0x5865F2).set_footer(
        text=f"Limite: {limit} caracteres • Digite cancelar para desistir"
    )


def review_embed(user_id, answers, title="Novo pedido de whitelist"):
    embed = embed_card(section="Whitelist", title=title, colour=0x5865F2)
    embed.add_field(name="Discord", value=f"<@{user_id}>", inline=False)
    for index, (answer, (label, _, _)) in enumerate(zip(answers, QUESTIONS), start=1):
        embed.add_field(name=f"{index}. {label}", value=answer, inline=False)
    return embed.set_footer(text=f"ID: {user_id}")


def start_session():
    return {"inicio": time.time(), "respostas": [], "estado": "respondendo"}


def expired(session):
    return session.get("inicio", 0) + DAY < time.time()


async def respond(interaction, text):
    if interaction.response.is_done():
        if (getattr(interaction.response, "type", None) == discord.InteractionResponseType.deferred_message_update
                and interaction.message and interaction.message.flags.components_v2):
            await interaction.followup.send(text, ephemeral=True, allowed_mentions=NO_MENTIONS)
        else:
            await interaction.edit_original_response(content=text)
    else:
        await interaction.response.send_message(text, ephemeral=True)


class DenyReason(LoggedModal, title="Motivo da negativa"):
    reason = discord.ui.TextInput(label="Motivo", style=discord.TextStyle.paragraph, max_length=500)

    def __init__(self, cog):
        super().__init__()
        self.cog = cog

    async def on_submit(self, interaction):
        await self.cog.decide(interaction, False, self.reason.value.strip())


class WhitelistView(LoggedView):
    def __init__(self, cog, kind):
        super().__init__(timeout=None)
        options = {
            "panel": [("iniciar", "Responder Whitelist", discord.ButtonStyle.primary)],
            "confirm": [("enviar", "Enviar", discord.ButtonStyle.success), ("refazer", "Refazer", discord.ButtonStyle.secondary)],
            "staff": [("aprovar", "Aprovar", discord.ButtonStyle.success), ("negar", "Negar", discord.ButtonStyle.danger)],
        }
        for action, label, style in options[kind]:
            icon = {"iniciar": "📥", "enviar": "✅", "refazer": "🔄"}.get(action)
            button = discord.ui.Button(label=label, style=style, emoji=icon, custom_id=f"wl_{action}")
            button.callback = self.callback(cog, action)
            self.add_item(button)

    @staticmethod
    def callback(cog, action):
        async def handle(interaction):
            try:
                if action == "iniciar":
                    await cog.start(interaction)
                elif action in {"enviar", "refazer"}:
                    await cog.confirm(interaction, action == "refazer")
                elif action == "negar":
                    cog.review_identity(interaction)
                    await interaction.response.send_modal(DenyReason(cog))
                else:
                    await cog.decide(interaction, True)
            except WhitelistError as error:
                await respond(interaction, str(error))
        return handle


class Whitelist(commands.Cog):
    def __init__(self, bot: commands.Bot, store: MySQLStorage):
        self.bot = bot
        self.store = store
        self.lock = asyncio.Lock()
        self.views = {kind: WhitelistView(self, kind) for kind in ("panel", "confirm", "staff")}

    async def cog_load(self):
        for view in self.views.values():
            self.bot.add_view(view)
        self.clean_sessions.start()

    def cog_unload(self):
        self.clean_sessions.cancel()
        for view in self.views.values():
            view.stop()

    async def review_channel(self):
        channel = self.bot.get_channel(REVIEW_CHANNEL) or await self.bot.fetch_channel(REVIEW_CHANNEL)
        if (
            not isinstance(channel, discord.TextChannel) or channel.guild.id != GUILD_ID
            or channel.permissions_for(channel.guild.default_role).view_channel
        ):
            raise WhitelistError("O canal de análise da whitelist precisa ser privado.")
        return channel

    async def panel(self, interaction: discord.Interaction, banner: discord.Attachment | None = None):
        if not is_staff(interaction):
            return await respond(interaction, "Só a staff pode usar este recurso.")
        await interaction.response.defer(ephemeral=True)
        embed = embed_card(section="Whitelist", title="🌲Whitelist Gramado Brasil Roleplay", colour=0x5865F2,
                           description="Antes de começar sua jornada em nossa cidade, você deverá passar pelo processo de seleção. "
                                       "Queremos conhecer melhor você e sua experiência com roleplay.\n\n"
                                       "Suas respostas serão analisadas pela equipe administrativa.")
        embed.add_field(name="⚠️ Informações Importantes", inline=False, value=(
            "・Responda todas as perguntas com atenção.\n"
            "・Evite respostas sem sentido ou incompletas.\n"
            f"・Responda às {len(QUESTIONS)} perguntas por DM em até **24 horas**.\n"
            "・Aguarde a análise da equipe. Prazo de até **48 horas**.\n"
            "・Após a aprovação, o bot atribui o cargo Verificado."
        ))
        files = []
        if banner:
            if not 0 < banner.size <= 8 * 1024 * 1024:
                return await respond(interaction, "A imagem precisa ter no máximo 8 MB.")
            content = await banner.read()
            try:
                filename = "banner" + image_ext(content)
            except CampaignError as error:
                return await respond(interaction, str(error))
            embed.set_image(url="attachment://" + filename)
            files = [discord.File(io.BytesIO(content), filename)]
        await interaction.channel.send(view=panel_layout(embed, self.views["panel"], files=files),
                                       files=files, allowed_mentions=NO_MENTIONS)
        await respond(interaction, f"Painel de whitelist enviado em <#{interaction.channel_id}>!")

    async def start(self, interaction):
        if interaction.guild_id != GUILD_ID or not isinstance(interaction.user, discord.Member):
            raise WhitelistError("Use o painel no servidor.")
        if interaction.user.get_role(VERIFIED):
            raise WhitelistError("Você já está na whitelist!")
        await interaction.response.defer(ephemeral=True, thinking=True)
        uid = str(interaction.user.id)
        async with self.lock:
            state = await self.store.read()
            pending = state.get("pendentes", {}).get(uid)
            if pending:
                channel = await self.review_channel()
                try:
                    await channel.fetch_message(int(pending))
                except discord.NotFound:
                    await self.store.update(lambda data: data["pendentes"].pop(uid, None))
                else:
                    raise WhitelistError("Você já tem pedido em análise. Aguarde.")
            denied = state.get("negados", {}).get(uid)
            if denied and denied + DAY > time.time():
                raise WhitelistError(f"Você poderá tentar novamente <t:{int(denied + DAY)}:R>.")
            session = state.get("sessoes", {}).get(uid)
            if session and not expired(session):
                raise WhitelistError("Você já tem uma whitelist em andamento no privado.")
            await self.store.update(lambda data: data.setdefault("sessoes", {}).update({uid: start_session()}))
            try:
                intro = f"📋 Você tem 24 horas para responder {len(QUESTIONS)} perguntas da whitelist."
                await interaction.user.send(view=panel_layout(question(0), notice=intro), allowed_mentions=NO_MENTIONS)
            except discord.HTTPException as error:
                await self.store.update(lambda data: data["sessoes"].pop(uid, None))
                raise WhitelistError("Habilite mensagens diretas do servidor e tente novamente.") from error
        await respond(interaction, "📬 Enviei as perguntas para seu **privado**!")

    @commands.Cog.listener()
    async def on_message(self, message):
        if message.guild or message.author.bot:
            return
        rg_photo = self.bot.get_cog("RGPhoto")
        if rg_photo and rg_photo.captures_upload(message):
            return
        discipline = self.bot.get_cog("Discipline")
        if discipline and discipline.evidence.captures(message):
            return
        uid = str(message.author.id)
        async with self.lock:
            state = await self.store.read()
            session = state.get("sessoes", {}).get(uid)
            if not session or session["estado"] != "respondendo":
                return
            text = message.content.strip()
            if expired(session) or text.casefold() == "cancelar":
                await self.store.update(lambda data: data["sessoes"].pop(uid, None))
                return await message.channel.send("Whitelist encerrada. Volte ao painel para recomeçar.")
            if not text:
                return await message.channel.send("Envie uma resposta em **texto**.")
            index = len(session["respostas"])
            if index >= len(QUESTIONS):
                return
            limit = QUESTIONS[index][2]
            if len(text) > limit:
                return await message.channel.send(f"Sua resposta tem {len(text)} caracteres; limite {limit}.")
            session["respostas"].append(text)
            complete = len(session["respostas"]) == len(QUESTIONS)
            if complete:
                session["estado"] = "confirmando"
            await self.store.update(lambda data: data["sessoes"].update({uid: session}))
            if complete:
                embed = review_embed(uid, session["respostas"], "📝 Revise suas respostas")
                view, files = panel_payload(embed, self.views["confirm"])
                return await message.channel.send(view=view, files=files, allowed_mentions=NO_MENTIONS)
            await message.channel.send(view=panel_layout(question(index + 1)), allowed_mentions=NO_MENTIONS)

    async def confirm(self, interaction, restart):
        if interaction.guild_id is not None:
            raise WhitelistError("Confirme o envio pelo privado.")
        await interaction.response.defer(ephemeral=True, thinking=True)
        uid = str(interaction.user.id)
        async with self.lock:
            state = await self.store.read()
            session = state.get("sessoes", {}).get(uid)
            if not session or session["estado"] != "confirmando" or expired(session):
                raise WhitelistError("Este formulário não está mais ativo.")
            if restart:
                await self.store.update(lambda data: data["sessoes"].update({uid: start_session()}))
                await interaction.channel.send(view=panel_layout(question(0), notice="Vamos recomeçar!"),
                                               allowed_mentions=NO_MENTIONS)
                text = "Formulário reiniciado."
            else:
                channel = await self.review_channel()
                view, files = panel_payload(review_embed(uid, session["respostas"]), self.views["staff"])
                request = await channel.send(view=view, files=files, allowed_mentions=NO_MENTIONS)

                def submitted(data):
                    data["sessoes"].pop(uid)
                    data.setdefault("pendentes", {})[uid] = str(request.id)

                try:
                    await self.store.update(submitted)
                except Exception:
                    with log_discord_failure(LOG, "Falha em operação secundária de Whitelist."):
                        await request.delete()
                    raise
                text = "✅ Pedido enviado! Aguarde a análise da staff."
        with log_discord_failure(LOG, "Falha em operação secundária de Whitelist."):
            message = interaction.message
            if message.flags.components_v2:
                view, _ = resolved_review_layout(message)
                await message.edit(view=view, allowed_mentions=NO_MENTIONS)
            else:
                await message.edit(view=None)
        await respond(interaction, text)

    @staticmethod
    def review_identity(interaction):
        if not is_staff(interaction) or interaction.channel_id != REVIEW_CHANNEL:
            raise WhitelistError("Só a staff pode analisar a whitelist no canal de revisão.")
        message = interaction.message
        if not message:
            raise WhitelistError("Pedido sem ID do jogador.")
        if message.flags.components_v2:
            footer = next((
                item.content.removeprefix("-# ") for container in message.components
                if isinstance(container, discord.components.Container)
                for item in container.children
                if isinstance(item, discord.components.TextDisplay) and item.content.startswith("-# ID: ")
            ), "")
        else:
            footer = (message.embeds[0].footer.text or "") if message.embeds else ""
        user_id = footer.removeprefix("ID: ")
        if not user_id.isascii() or not user_id.isdigit() or not 15 <= len(user_id) <= 20:
            raise WhitelistError("Pedido sem ID do jogador.")
        return user_id, message

    async def decide(self, interaction, approve, reason=None):
        try:
            user_id, message = self.review_identity(interaction)
            if not approve and not reason:
                raise WhitelistError("Informe o motivo da negativa.")
            await interaction.response.defer(ephemeral=True, thinking=True)
            async with self.lock:
                state = await self.store.read()
                if str(state.get("pendentes", {}).get(user_id)) != str(message.id):
                    raise WhitelistError("Este pedido não está mais pendente.")
                try:
                    member = await interaction.guild.fetch_member(int(user_id))
                except discord.NotFound:
                    member = None
                if approve:
                    member = await self.verify_member(interaction.guild, member)
                elif member and member.get_role(VERIFIED):
                    raise WhitelistError("O jogador já tem whitelist.")

                def record_decision(data):
                    data["pendentes"].pop(user_id)
                    denied = data.setdefault("negados", {})
                    if approve:
                        denied.pop(user_id, None)
                    else:
                        denied[user_id] = time.time()

                await self.store.update(record_decision)
            result = "aprovado" if approve else "negado"
            with log_discord_failure(LOG, "Falha em operação secundária de Whitelist."):
                colour = ACCENTS["success" if approve else "danger"]
                if message.flags.components_v2:
                    view, container = resolved_review_layout(message)
                    container.accent_colour = colour
                    summary = f"**📌 Resultado** · **{result.upper()}** • {interaction.user.mention}"
                    attachments = list(message.attachments)
                    if reason and view.content_length() + len(summary) + len(reason) + 25 > 3900:
                        attachments.append(discord.File(io.BytesIO(reason.encode("utf-8")), "motivo.txt"))
                        container.add_item(discord.ui.File("attachment://motivo.txt"))
                    elif reason:
                        summary += f"\n**Motivo da negativa**\n{reason}"
                    container.add_item(discord.ui.TextDisplay(summary))
                    await message.edit(view=view, attachments=attachments, allowed_mentions=NO_MENTIONS)
                else:
                    embed = recolour_card(message.embeds[0], section="Whitelist", colour=colour)
                    embed.add_field(name="📌 Resultado", value=f"**{result.upper()}** • {interaction.user.mention}", inline=False)
                    if reason:
                        embed.add_field(name="Motivo da negativa", value=reason)
                    await message.edit(embed=embed, view=None, allowed_mentions=NO_MENTIONS)
            with log_discord_failure(LOG, "Falha em operação secundária de Whitelist."):
                user = member or await self.bot.fetch_user(int(user_id))
                text = f"Seu pedido de whitelist foi **{result}**."
                if reason:
                    text += f"\n**Motivo:** {reason}\nVocê poderá tentar de novo em 24h."
                await user.send(text)
            await respond(interaction, f"Pedido {result}.")
        except WhitelistError as error:
            await respond(interaction, str(error))

    async def verify_member(self, guild, member):
        verified = guild.get_role(VERIFIED)
        if verified is None or member is None:
            raise WhitelistError("Jogador ou cargo Verificado indisponível. Pedido mantido em análise.")
        try:
            if not member.get_role(VERIFIED):
                await member.add_roles(verified, reason="Whitelist aprovada")
                member = await guild.fetch_member(member.id)
            if not member.get_role(VERIFIED):
                raise WhitelistError("O Discord ainda não confirmou o cargo Verificado. Pedido mantido em análise.")
            if roles := unverified_roles(member):
                await member.remove_roles(*roles, reason="Whitelist aprovada")
                member = await guild.fetch_member(member.id)
        except discord.HTTPException as error:
            LOG.warning("[WHITELIST] Falha ao atualizar cargos | membro=%s | HTTP=%s | código=%s",
                        member.id, error.status, error.code, exc_info=True)
            raise WhitelistError(
                "A atualização dos cargos falhou. Confira a hierarquia e a permissão Gerenciar Cargos do bot. "
                "O pedido continua em análise e pode ser aprovado novamente."
            ) from error
        if not member.get_role(VERIFIED) or unverified_roles(member):
            raise WhitelistError("O Discord ainda não confirmou a troca de cargos. Pedido mantido em análise.")
        return member

    @tasks.loop(minutes=5)
    async def clean_sessions(self):
        async with self.lock:
            state = await self.store.read()
            old = [uid for uid, session in state.get("sessoes", {}).items() if expired(session)]
            if not old:
                return

            def clear(data):
                for uid in old:
                    data["sessoes"].pop(uid, None)

            await self.store.update(clear)
        for uid in old:
            with log_discord_failure(LOG, "Falha em operação secundária de Whitelist."):
                user = await self.bot.fetch_user(int(uid))
                await user.send("⏰ Sua whitelist expirou. Para recomeçar, utilize o painel.")

    @clean_sessions.before_loop
    async def wait_for_discord(self):
        await self.bot.wait_until_ready()
