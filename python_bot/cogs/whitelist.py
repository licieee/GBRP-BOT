import asyncio
import io
import time

import discord
from discord.ext import commands, tasks

from ..config import GUILD_ID, STAFF_ROLES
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


def is_staff(interaction):
    return (
        interaction.guild_id == GUILD_ID
        and isinstance(interaction.user, discord.Member)
        and any(role.id in STAFF_ROLES for role in interaction.user.roles)
    )


def question(index):
    _, text, limit = QUESTIONS[index]
    return embed_card(section="Whitelist", title=f"Pergunta {index + 1}/{len(QUESTIONS)}", description=text).set_footer(
        text=f"Limite: {limit} caracteres • Digite cancelar para desistir"
    )


def review_embed(user_id, answers, title="Novo pedido de whitelist"):
    embed = embed_card(section="Whitelist", title=title)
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
            button = discord.ui.Button(label=label, style=style, custom_id=f"wl_{action}")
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
        embed = embed_card(section="Whitelist", title="🌲Whitelist Gramado Brasil Roleplay", description=(
            "Antes de começar sua jornada, responda às perguntas sobre sua experiência com roleplay.\n\n"
            "**⚠️ Informações importantes**\n"
            "・Responda todas as perguntas com atenção.\n・Aguarde a análise da equipe.\n・Prazo de até 48 horas."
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
        await interaction.channel.send(embed=embed, view=self.views["panel"], files=files)
        await respond(interaction, f"Painel de whitelist enviado em <#{interaction.channel_id}>!")

    async def start(self, interaction):
        if interaction.guild_id != GUILD_ID or not isinstance(interaction.user, discord.Member):
            raise WhitelistError("Use o painel no servidor.")
        if interaction.user.get_role(VERIFIED):
            raise WhitelistError("Você já está na whitelist!")
        await interaction.response.defer(ephemeral=True)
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
                await interaction.user.send(
                    f"📋 Whitelist Gramado Brasil Roleplay. Você tem 24 horas para responder {len(QUESTIONS)} perguntas. "
                    "Digite **cancelar** para desistir.", embed=question(0),
                )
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
                return await message.channel.send(embed=embed, view=self.views["confirm"])
            await message.channel.send(embed=question(index + 1))

    async def confirm(self, interaction, restart):
        if interaction.guild_id is not None:
            raise WhitelistError("Confirme o envio pelo privado.")
        await interaction.response.defer(ephemeral=True)
        uid = str(interaction.user.id)
        async with self.lock:
            state = await self.store.read()
            session = state.get("sessoes", {}).get(uid)
            if not session or session["estado"] != "confirmando" or expired(session):
                raise WhitelistError("Este formulário não está mais ativo.")
            if restart:
                await self.store.update(lambda data: data["sessoes"].update({uid: start_session()}))
                await interaction.channel.send("Vamos recomeçar!", embed=question(0))
                text = "Formulário reiniciado."
            else:
                channel = await self.review_channel()
                request = await channel.send(
                    embed=review_embed(uid, session["respostas"]), view=self.views["staff"],
                    allowed_mentions=discord.AllowedMentions.none(),
                )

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
            await interaction.message.edit(view=None)
        await respond(interaction, text)

    @staticmethod
    def review_identity(interaction):
        if not is_staff(interaction) or interaction.channel_id != REVIEW_CHANNEL:
            raise WhitelistError("Só a staff pode analisar a whitelist no canal de revisão.")
        message = interaction.message
        if not message or not message.embeds:
            raise WhitelistError("Pedido sem ID do jogador.")
        footer = message.embeds[0].footer.text or ""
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
                    role = interaction.guild.get_role(VERIFIED)
                    if not role or member is None:
                        raise WhitelistError("Jogador ou cargo de verificado indisponível.")
                    await member.add_roles(role, reason="Whitelist aprovada")
                    member = await interaction.guild.fetch_member(int(user_id))
                    if not member.get_role(VERIFIED):
                        raise WhitelistError("Cargo não foi atribuído. Pedido mantido.")
                    if unverified := member.get_role(UNVERIFIED):
                        with log_discord_failure(LOG, "Falha em operação secundária de Whitelist."):
                            await member.remove_roles(unverified, reason="Whitelist aprovada")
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
            embed = recolour_card(
                message.embeds[0], section="Whitelist", colour=ACCENTS["success" if approve else "danger"],
            )
            embed.add_field(name="📌 Resultado", value=f"**{result.upper()}** • {interaction.user.mention}", inline=False)
            if reason:
                embed.add_field(name="Motivo da negativa", value=reason)
            with log_discord_failure(LOG, "Falha em operação secundária de Whitelist."):
                await message.edit(embed=embed, view=None, allowed_mentions=discord.AllowedMentions.none())
            with log_discord_failure(LOG, "Falha em operação secundária de Whitelist."):
                user = member or await self.bot.fetch_user(int(user_id))
                text = f"Seu pedido de whitelist foi **{result}**."
                if reason:
                    text += f"\n**Motivo:** {reason}\nVocê poderá tentar de novo em 24h."
                await user.send(text)
            await respond(interaction, f"Pedido {result}.")
        except WhitelistError as error:
            await respond(interaction, str(error))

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
