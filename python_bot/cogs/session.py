"""Session panel, notices and voting."""

import asyncio
import re
import time
from contextlib import suppress
from datetime import timedelta
from decimal import Decimal

import discord
from discord import app_commands
from discord.ext import commands, tasks

from ..config import GUILD_ID, SSU_CHANNEL, SSU_PING_ROLE, STAFF_ROLES, VOTE_CHANNEL
from ..panel_ui import send_panel
from ..runtime_logging import LOG, LoggedView
from .economy import Form, in_roles
from .rg import CharacterError
from .session_cards import BALLOT_EMOJIS, EMBED_VERSION, FOOTER, LEGACY_FOOTER, action_card, notice_card, panel_card
from .ssu import parse_hours

STAFF_ONLY = "O uso deste painel é exclusivo para membros da equipe."
CHANNELS = {"sessao": SSU_CHANNEL, "votacao": VOTE_CHANNEL}
SESSION_ROLE_MENTIONS = discord.AllowedMentions(everyone=False, users=False,
                                               roles=[discord.Object(SSU_PING_ROLE)], replied_user=False)
NO_MENTIONS = discord.AllowedMentions.none()


def guild_logo(guild):
    icon = getattr(guild, "icon", None)
    return icon.url if icon else None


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


def prepare_notice(current, destination, kind):
    previous = current["avisos"].get(destination, {}).get("versao", 0)
    current["avisos"][destination] = {
        "tipo": kind, "versao": max(time.time_ns() // 1_000_000, previous + 1),
    }


def notification_content(kind, destination):
    if (kind, destination) in {("votacao", "votacao"), ("online", "sessao")}:
        return f"🔔 <@&{SSU_PING_ROLE}>"
    return None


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
        prepare_notice(current, "votacao", action)


class SessionBallot(LoggedView):
    def __init__(self, cog, hours=None):
        super().__init__(timeout=None)
        self.cog = cog
        for index, emoji in enumerate(BALLOT_EMOJIS):
            label = hours[index] if hours else f"Horário {index + 1}"
            button = discord.ui.Button(label=label, emoji=emoji, style=discord.ButtonStyle.primary,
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

        await interaction.response.send_modal(Form("Votação de horário · Sessão", (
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

    @app_commands.command(name="sessao", description="Abre o painel de sessão da equipe")
    @app_commands.guilds(GUILD_ID)
    async def open_panel(self, interaction: discord.Interaction):
        if not in_roles(interaction, STAFF_ROLES):
            return await interaction.response.send_message(STAFF_ONLY, ephemeral=True)
        await interaction.response.defer(ephemeral=True)
        current = session(await self.store.read())
        card = panel_card(current, logo=guild_logo(interaction.guild))
        await send_panel(interaction, card, SessionPanel(self))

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
        card = action_card(action, synced=synced, logo=guild_logo(interaction.guild))
        await send_panel(interaction, card)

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
            voter = str(interaction.user.id)
            if poll["votos"].get(voter) != option:
                poll["votos"][voter] = option
                poll["versaoVotos"] = poll.get("versaoVotos", 0) + 1
            return poll["horarios"][option]

        try:
            hour = await self.store.update(save)
        except CharacterError as error:
            await interaction.edit_original_response(content=str(error))
        else:
            try:
                await interaction.edit_original_response(content=f"✅ Seu voto em **{hour}** foi registrado.")
            finally:
                # Announcements and edits share the lock so an old tally cannot overwrite a newer one.
                async with self.lock:
                    try:
                        await self.sync()
                    except Exception:
                        LOG.exception("[SESSÃO] Voto salvo. A atualização da contagem será retomada.")

    async def sync(self):
        current = session(await self.store.read())
        complete = True
        for destination, channel_id in CHANNELS.items():
            previous = current["publicados"].get(destination, {})
            pending = notice_pending(current, destination)
            is_ballot = current["avisos"].get(destination, {}).get("tipo") == "votacao"
            refresh = previous.get("id") and (
                previous.get("versaoVisual") != EMBED_VERSION
                or (is_ballot and previous.get("versaoVotos") != current["votacao"].get("versaoVotos", 0))
            )
            if not pending and not refresh and not current["remocoes"].get(destination):
                continue
            try:
                channel = self.bot.get_channel(channel_id) or await self.bot.fetch_channel(channel_id)
                if not isinstance(channel, discord.TextChannel) or channel.guild.id != GUILD_ID:
                    raise CharacterError(f"Canal de sessão inválido ({channel_id}).")
                if pending:
                    await self.publish(channel, current, destination, previous)
                elif refresh:
                    await self.refresh_notice(channel, current, destination, previous)
                for old in current["remocoes"].get(destination, ()):
                    with suppress(discord.NotFound):
                        await channel.get_partial_message(int(old)).delete()
                    await self.store.update(lambda state: session(state)["remocoes"][destination].remove(old))
            except (CharacterError, discord.HTTPException):
                complete = False
                LOG.exception("[SESSÃO] Falha ao atualizar canal %s. Haverá nova tentativa.", channel_id)
        return complete

    def notice_view(self, current, destination):
        if current["avisos"][destination]["tipo"] == "votacao":
            return SessionBallot(self, current["votacao"]["horarios"])
        return None

    async def refresh_notice(self, channel, current, destination, posted):
        view = self.notice_view(current, destination)
        message = channel.get_partial_message(int(posted["id"]))
        try:
            await message.edit(
                content=notification_content(current["avisos"][destination]["tipo"], destination),
                embed=notice_card(current, destination, logo=guild_logo(channel.guild)), view=view,
                allowed_mentions=NO_MENTIONS,
            )
        except discord.NotFound as error:
            if error.code != 10008:
                raise
            LOG.info("[SESSÃO] Aviso removido antes da atualização visual | mensagem=%s", posted["id"])
        rendered = {"versaoVisual": EMBED_VERSION}
        if view is not None:
            rendered["versaoVotos"] = current["votacao"].get("versaoVotos", 0)
        await self.store.update(lambda state: session(state)["publicados"][destination].update(rendered))

    async def publish(self, channel, current, destination, previous):
        desired = current["avisos"][destination]
        card = notice_card(current, destination, logo=guild_logo(channel.guild))
        content = notification_content(desired["tipo"], destination)
        view = self.notice_view(current, destination)
        receipt = {"versao": desired["versao"]}
        after = card.timestamp - timedelta(seconds=5)
        # Adopt an announcement the bot sent before a lost response or a restart.
        async for message in channel.history(limit=50, after=after):
            if message.author.id == self.bot.user.id and any(
                item.footer.text in {FOOTER, LEGACY_FOOTER} and item.timestamp == card.timestamp
                for item in message.embeds
            ):
                break
        else:
            message = await channel.send(
                content=content, embed=card, view=view,
                allowed_mentions=SESSION_ROLE_MENTIONS if content else NO_MENTIONS,
                nonce=f"st:{destination}:{desired['versao']}",
            )
            receipt["versaoVisual"] = EMBED_VERSION
            if view is not None:
                receipt["versaoVotos"] = current["votacao"].get("versaoVotos", 0)
        message_id = str(message.id)

        def remember(state):
            saved = session(state)
            saved["publicados"][destination] = {**receipt, "id": message_id}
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
