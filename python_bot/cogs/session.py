"""Experimental session controls, independent from the original SSU commands."""

import asyncio
import re
import time
from contextlib import suppress
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import discord
from discord import app_commands
from discord.ext import commands, tasks

from ..config import DEVELOPER_ID, GUILD_ID, SSU_CHANNEL, STAFF_ROLES, VOTE_CHANNEL
from ..presentation import ACCENTS, COMMUNITY, embed_card
from ..runtime_logging import LOG, LoggedView
from .economy import Form, in_roles
from .rg import CharacterError
from .ssu import parse_hours

SECTION = "Sessão de teste"
FOOTER = f"{COMMUNITY} • {SECTION}"
STAFF_ONLY = "O uso deste painel é exclusivo para membros da equipe."
CHANNELS = {"sessao": SSU_CHANNEL, "votacao": VOTE_CHANNEL}
BALLOT_EMOJIS = ("1️⃣", "2️⃣", "3️⃣")
DEV_ONLY = discord.AllowedMentions(everyone=False, roles=False, users=[discord.Object(DEVELOPER_ID)], replied_user=False)
NO_MENTIONS = discord.AllowedMentions.none()


def session(state):
    return state.setdefault("sessaoTeste", {"avisos": {}, "publicados": {}, "remocoes": {}})


def weather(raw):
    if not re.fullmatch(r"[+-]?[0-9]{1,3}(?:[.,][0-9]{1,2})?(?:\s*°\s*C?)?", raw, re.IGNORECASE):
        raise CharacterError("Informe a temperatura em °C. Exemplos: `8`, `21,5` ou `-2`.")
    number = Decimal(re.sub(r"[\s°c]", "", raw, flags=re.IGNORECASE).replace(",", "."))
    emoji, label = (
        ("❄️", "Congelante") if number <= 0 else
        ("🥶", "Frio") if number <= 10 else
        ("🔥", "Calor") if number >= 28 else
        ("🌤️", "Ameno")
    )
    value = format(number.normalize(), "f").replace(".", ",")
    return f"{emoji} **{value} °C** · {label}"


def poll_fields(fields):
    entries = [fields[f"hora{index}"].strip() for index in range(1, 4)]
    hours = parse_hours(" ".join(entries)) if all(re.fullmatch(r"[^\s,]+", entry) for entry in entries) else None
    if not hours or len(hours) != 3:
        raise CharacterError("Informe três horários diferentes. Exemplo: `19:00`, `20:00` e `21:30`.")
    return {"horarios": hours, "clima": weather(fields["temperatura"]), "votos": {}}


def prepare_notice(current, destination, kind, *, notify=True):
    previous = current["avisos"].get(destination, {}).get("versao", 0)
    current["avisos"][destination] = {
        "tipo": kind, "versao": max(time.time_ns() // 1_000_000, previous + 1), "mencionar_dev": notify,
    }


def notice_pending(current, destination):
    return (current["avisos"].get(destination, {}).get("versao")
            != current["publicados"].get(destination, {}).get("versao"))


def change_session(state, action, poll=None):
    current = session(state)
    active = current["avisos"].get("votacao", {}).get("tipo") == "votacao"
    if action == "votacao":
        if active:
            raise CharacterError("Já existe uma votação aberta. Encerre ou cancele a votação atual.")
        current["votacao"] = poll
        prepare_notice(current, "votacao", action)
    elif action in {"resultado", "cancelada"}:
        if not active:
            raise CharacterError("Não há votação aberta neste painel.")
        if action == "cancelada":
            current.pop("votacao", None)
        prepare_notice(current, "votacao", action)
    else:
        current.pop("votacao", None)
        prepare_notice(current, "sessao", action)
        prepare_notice(current, "votacao", action, notify=False)


def notice_card(current, destination):
    notice = current["avisos"][destination]
    kind = notice["tipo"]
    timestamp = datetime.fromtimestamp(notice["versao"] / 1000, timezone.utc)
    if kind in {"votacao", "resultado"}:
        poll = current["votacao"]
        opened = kind == "votacao"
        card = embed_card(
            section=SECTION, timestamp=timestamp, colour=0x8D7CF6 if opened else ACCENTS["warning"],
            title="🗳️ Votação de horário" if opened else "📊 Resultado da votação",
            description=("Horários de Brasília. Escolha a opção que funciona para você. "
                         "Você pode mudar seu voto até a equipe encerrar a votação."
                         if opened else "A votação foi encerrada pela equipe. Horários de Brasília."),
        )
        count = [0, 0, 0]
        for index in poll["votos"].values():
            count[index] += 1
        for index, (emoji, hour) in enumerate(zip(BALLOT_EMOJIS, poll["horarios"])):
            card.add_field(name=f"{emoji} Horário {index + 1}",
                           value=f"**{hour}**" + ("" if opened else f"\n{count[index]} voto(s)"))
        card.add_field(name="🌡️ Temperatura prevista", value=poll["clima"], inline=False)
        if not opened:
            winners = [hour for hour, votes in zip(poll["horarios"], count) if votes == max(count)]
            if not any(count):
                result = "Nenhum voto registrado."
            elif len(winners) == 1:
                result = f"🏆 **{winners[0]}** foi o horário mais votado."
            else:
                result = "⚖️ Empate entre **" + "** e **".join(winners) + "**. A equipe vai decidir o horário."
            card.add_field(name="Apuração", value=result, inline=False)
        return card
    if kind == "online":
        card = embed_card(
            section=SECTION, title="🟢 Sessão iniciada", timestamp=timestamp, colour=ACCENTS["success"],
            description="A sessão de Gramado Brasil Roleplay já começou. Prepare seu personagem e entre na cidade!",
        )
        if destination == "sessao":
            card.add_field(name="🔑 Código de acesso", value="`RPGB`")
        else:
            card.add_field(name="📣 Avisos da sessão", value=f"<#{SSU_CHANNEL}>")
        return card
    if kind == "cancelada":
        return embed_card(section=SECTION, title="🚫 Votação cancelada", timestamp=timestamp,
                          colour=ACCENTS["neutral"], description="A equipe cancelou a votação de horário.")
    return embed_card(section=SECTION, title="🔴 Sessão encerrada" if destination == "sessao" else "🔴 Sessão offline",
                      timestamp=timestamp, colour=ACCENTS["danger"],
                      description="A cidade está offline no momento. Teremos outra sessão em breve.")


class SessionBallot(LoggedView):
    def __init__(self, cog):
        super().__init__(timeout=None)
        self.cog = cog
        for index, emoji in enumerate(BALLOT_EMOJIS):
            button = discord.ui.Button(label=f"Horário {index + 1}", emoji=emoji, style=discord.ButtonStyle.primary,
                                       custom_id=f"gbrp:sessao-teste:voto:{index}")

            async def select(interaction, option=index):
                await self.cog.vote(interaction, option)

            button.callback = select
            self.add_item(button)


class SessionPanel(LoggedView):
    def __init__(self, cog):
        super().__init__(timeout=300)
        self.cog = cog

    async def interaction_check(self, interaction):
        if in_roles(interaction, STAFF_ROLES):
            return True
        await interaction.response.send_message(STAFF_ONLY, ephemeral=True)
        return False

    @discord.ui.button(label="Abrir votação", emoji="🗳️", style=discord.ButtonStyle.primary, row=0)
    async def open_poll(self, interaction, _):
        async def submit(i, fields):
            if not in_roles(i, STAFF_ROLES):
                return await i.edit_original_response(content=STAFF_ONLY)
            try:
                poll = poll_fields(fields)
            except CharacterError as error:
                return await i.edit_original_response(content=str(error))
            await self.cog.apply_action(i, "votacao", poll)

        await interaction.response.send_modal(Form("Votação de horário · Sessão de teste", (
            ("hora1", "Horário 1", 8, 1), ("hora2", "Horário 2", 8, 1), ("hora3", "Horário 3", 8, 1),
            ("temperatura", "Temperatura em °C", 12, 1),
        ), submit))

    @discord.ui.button(label="Encerrar e apurar", emoji="📊", row=0)
    async def finish_poll(self, interaction, _):
        await interaction.response.defer(ephemeral=True, thinking=True)
        await self.cog.apply_action(interaction, "resultado")

    @discord.ui.button(label="Cancelar votação", emoji="✖️", row=0)
    async def cancel_poll(self, interaction, _):
        await interaction.response.defer(ephemeral=True, thinking=True)
        await self.cog.apply_action(interaction, "cancelada")

    @discord.ui.button(label="Iniciar sessão", emoji="▶️", style=discord.ButtonStyle.success, row=1)
    async def start_session(self, interaction, _):
        await interaction.response.defer(ephemeral=True, thinking=True)
        await self.cog.apply_action(interaction, "online")

    @discord.ui.button(label="Fechar sessão", emoji="⏹️", style=discord.ButtonStyle.danger, row=1)
    async def end_session(self, interaction, _):
        await interaction.response.defer(ephemeral=True, thinking=True)
        await self.cog.apply_action(interaction, "offline")


class Session(commands.Cog):
    def __init__(self, bot, store):
        self.bot, self.store = bot, store
        self.lock = asyncio.Lock()
        self.ballot = SessionBallot(self)

    async def cog_load(self):
        self.bot.add_view(self.ballot)
        self.retry_publications.start()

    def cog_unload(self):
        self.ballot.stop()
        self.retry_publications.cancel()

    @app_commands.command(name="sessao", description="Abre o painel de teste de sessão da equipe")
    @app_commands.guilds(GUILD_ID)
    async def open_panel(self, interaction: discord.Interaction):
        if not in_roles(interaction, STAFF_ROLES):
            return await interaction.response.send_message(STAFF_ONLY, ephemeral=True)
        card = embed_card(section=SECTION, title="📡 Painel de sessão", description=(
            "Abra uma votação com três horários ou publique o status da cidade. "
            "A votação fica aberta até uma ação da equipe."
        ))
        card.add_field(name="🗳️ Votação", value=f"<#{VOTE_CHANNEL}>")
        card.add_field(name="📣 Status da sessão", value=f"<#{SSU_CHANNEL}>")
        card.add_field(name="🔔 Modo de teste", value=f"Os avisos mencionam apenas <@{DEVELOPER_ID}>.", inline=False)
        await interaction.response.send_message(embed=card, view=SessionPanel(self), ephemeral=True)

    async def apply_action(self, interaction, action, poll=None):
        if not in_roles(interaction, STAFF_ROLES):
            return await interaction.edit_original_response(content=STAFF_ONLY)
        async with self.lock:
            destinations = CHANNELS if action in {"online", "offline"} else ("votacao",)
            current = session(await self.store.read())
            if any(notice_pending(current, name) for name in destinations):
                await self.sync()
                current = session(await self.store.read())
                if any(notice_pending(current, name) for name in destinations):
                    return await interaction.edit_original_response(
                        content="Há um aviso anterior aguardando publicação. Tente novamente em instantes.",
                    )
            try:
                await self.store.update(lambda state: change_session(state, action, poll))
            except CharacterError as error:
                return await interaction.edit_original_response(content=str(error))
            LOG.info("[SESSÃO] %s | responsável=%s", action, interaction.user.id)
            synced = await self.sync()
        destination = "sessao" if action in {"online", "offline"} else "votacao"
        title = {
            "votacao": "Votação aberta", "resultado": "Votação apurada", "cancelada": "Votação cancelada",
            "online": "Sessão iniciada", "offline": "Sessão encerrada",
        }[action]
        card = embed_card(section=SECTION, title=f"✅ {title}" if synced else "⏳ Atualização pendente",
                          colour=ACCENTS["success"] if synced else ACCENTS["warning"],
                          description=(f"Confira o aviso em <#{CHANNELS[destination]}>." if synced else
                                       "A ação foi registrada. O bot tentará concluir a publicação e a limpeza novamente."))
        await interaction.edit_original_response(embed=card)

    async def vote(self, interaction, option):
        if (interaction.guild_id != GUILD_ID or interaction.channel_id != VOTE_CHANNEL
                or interaction.user.bot or not interaction.message):
            return await interaction.response.send_message("Vote no canal oficial de votação.", ephemeral=True)
        await interaction.response.defer(ephemeral=True, thinking=True)

        def save(state):
            current = session(state)
            desired = current["avisos"].get("votacao", {})
            posted = current["publicados"].get("votacao", {})
            if (desired.get("tipo") != "votacao" or posted.get("versao") != desired["versao"]
                    or posted.get("id") != str(interaction.message.id)):
                raise CharacterError("Esta votação foi encerrada ou substituída.")
            poll = current["votacao"]
            poll["votos"][str(interaction.user.id)] = option
            return poll["horarios"][option]

        try:
            hour = await self.store.update(save)
        except CharacterError as error:
            await interaction.edit_original_response(content=str(error))
        else:
            await interaction.edit_original_response(content=f"✅ Seu voto em **{hour}** foi registrado.")

    async def sync(self):
        current = session(await self.store.read())
        complete = True
        for destination, channel_id in CHANNELS.items():
            previous = current["publicados"].get(destination, {})
            pending = notice_pending(current, destination)
            if not pending and not current["remocoes"].get(destination):
                continue
            try:
                channel = self.bot.get_channel(channel_id) or await self.bot.fetch_channel(channel_id)
                if not isinstance(channel, discord.TextChannel) or channel.guild.id != GUILD_ID:
                    raise CharacterError(f"Canal de sessão inválido ({channel_id}).")
                if pending:
                    await self.publish(channel, current, destination, previous)
                for old in current["remocoes"].get(destination, ()):
                    with suppress(discord.NotFound):
                        await channel.get_partial_message(int(old)).delete()
                    await self.store.update(lambda state: session(state)["remocoes"][destination].remove(old))
            except (CharacterError, discord.HTTPException):
                complete = False
                LOG.exception("[SESSÃO] Falha ao atualizar canal %s. Haverá nova tentativa.", channel_id)
        return complete

    async def publish(self, channel, current, destination, previous):
        desired = current["avisos"][destination]
        card = notice_card(current, destination)
        notified = desired["mencionar_dev"]
        view = self.ballot if desired["tipo"] == "votacao" else None
        after = card.timestamp - timedelta(seconds=5)
        # Adopt an announcement the bot sent before a lost response or a restart.
        async for message in channel.history(limit=50, after=after):
            if message.author.id == self.bot.user.id and any(
                item.footer.text == FOOTER and item.title == card.title and item.timestamp == card.timestamp
                for item in message.embeds
            ):
                break
        else:
            message = await channel.send(
                content=f"🔔 <@{DEVELOPER_ID}>" if notified else None, embed=card, view=view,
                allowed_mentions=DEV_ONLY if notified else NO_MENTIONS,
                nonce=f"st:{destination}:{desired['versao']}",
            )
        message_id = str(message.id)

        def remember(state):
            saved = session(state)
            saved["publicados"][destination] = {"versao": desired["versao"], "id": message_id}
            if previous.get("id") and previous["id"] != message_id:
                saved["remocoes"].setdefault(destination, []).append(previous["id"])

        await self.store.update(remember)
        if previous.get("id") and previous["id"] != message_id:
            current["remocoes"].setdefault(destination, []).append(previous["id"])

    @tasks.loop(seconds=30)
    async def retry_publications(self):
        async with self.lock:
            try:
                await self.sync()
            except Exception:
                LOG.exception("[SESSÃO] Falha ao retomar publicações do painel de teste.")

    @retry_publications.before_loop
    async def wait_for_discord(self):
        await self.bot.wait_until_ready()
